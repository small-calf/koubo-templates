"""词级转录：口播视频 → <edit-dir>/transcripts/<视频名>.json（已有就跳过）。

    python engine/koubo.py transcribe <口播视频> --edit-dir <目录> [--provider auto|elevenlabs|whisper|json]

四种来源（--provider）：
  auto        有环境变量 ELEVENLABS_API_KEY 就用 elevenlabs，否则用 whisper
  elevenlabs  ElevenLabs Scribe 云端转录（中文准；密钥只从环境变量读，不写进任何文件）
  whisper     faster-whisper 本地转录（pip install faster-whisper；第一次运行会下载模型）
  json        已经有词级转录：--json <文件>，转成统一格式

输出统一格式（和 Scribe 一样）：{"words": [{"text": "词", "start": 秒, "end": 秒, "type": "word"}, ...]}
字幕文字一律以用户给的文案为准：转录只用来取每个字的时间，一个字都不改。
"""
import argparse
import json
import os
import socket
import subprocess
import sys
from pathlib import Path

SCRIBE_URL = "https://api.elevenlabs.io/v1/speech-to-text"
ENV_KEY = "ELEVENLABS_API_KEY"


def extract_audio(video, out):
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000",
                    "-c:a", "libmp3lame", "-b:a", "64k", str(out)], check=True)


def normalize(obj):
    """各种词级转录 → 统一格式。认 words、segments[].words，或直接是一个词列表。"""
    if isinstance(obj, dict):
        if "words" in obj:
            items = obj["words"]
        elif "segments" in obj:
            items = [w for s in obj["segments"] for w in (s.get("words") or [])]
        else:
            raise SystemExit("认不出这个转录文件的格式：要有 words，或 segments[].words")
    elif isinstance(obj, list):
        items = obj
    else:
        raise SystemExit("认不出这个转录文件的格式")
    out = []
    for w in items:
        if not isinstance(w, dict):
            continue
        txt = str(w.get("text") or w.get("word") or "").strip()
        if not txt:
            continue
        try:
            st = float(w["start"] if "start" in w else w["start_time"])
            en = float(w["end"] if "end" in w else w["end_time"])
        except (KeyError, TypeError, ValueError):
            continue
        out.append({"text": txt, "start": st, "end": en, "type": "word"})
    if not out:
        raise SystemExit("转录文件里没有可用的词级时间戳（只有整句时间戳的字幕文件不够用）")
    return {"words": out}


def run_elevenlabs(audio, language, trust_env):
    key = os.environ.get(ENV_KEY)
    if not key:
        raise SystemExit("没设 %s：导出这个环境变量，或改用 --provider whisper" % ENV_KEY)
    try:
        import requests
    except ImportError:
        raise SystemExit("没装 requests：pip install requests")
    data = {"model_id": "scribe_v1", "diarize": "true", "tag_audio_events": "true", "timestamps_granularity": "word"}
    if language:
        data["language_code"] = language
    session = requests.Session()
    session.trust_env = trust_env           # 默认绕过系统代理：走代理长上传容易被重置
    with open(audio, "rb") as f:
        resp = session.post(SCRIBE_URL, headers={"xi-api-key": key},
                            files={"file": (audio.name, f, "audio/mpeg")}, data=data, timeout=900)
    if resp.status_code != 200:
        raise SystemExit("Scribe 返回 %d：%s" % (resp.status_code, resp.text[:400]))
    return normalize(resp.json())


def _hf_endpoint(mirror):
    """whisper 模型从 Hugging Face 下载；直连不上（国内常见）就换 hf-mirror.com。"""
    if os.environ.get("HF_ENDPOINT"):
        return
    if mirror:
        os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
        return
    if os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy"):
        return
    try:
        socket.create_connection(("huggingface.co", 443), timeout=4).close()
    except OSError:
        os.environ["HF_ENDPOINT"] = "https://hf-mirror.com"
        print("连不上 huggingface.co，模型改从 hf-mirror.com 下载", flush=True)


def run_whisper(audio, model_name, language, prompt, mirror):
    _hf_endpoint(mirror)
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        raise SystemExit("没装 faster-whisper：pip install faster-whisper（或设 %s 用云端转录）" % ENV_KEY)
    model = WhisperModel(model_name, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(audio), language=language or "zh", word_timestamps=True, vad_filter=True,
                                   initial_prompt=prompt or None, beam_size=5, condition_on_previous_text=False)
    words = []
    for seg in segments:
        for w in (seg.words or []):
            txt = (w.word or "").strip()
            if txt:
                words.append({"text": txt, "start": round(float(w.start), 3), "end": round(float(w.end), 3),
                              "type": "word"})
    return {"words": words}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--edit-dir", required=True)
    ap.add_argument("--provider", default="auto", choices=["auto", "elevenlabs", "whisper", "json"])
    ap.add_argument("--json", help="已有词级转录文件（--provider json）")
    ap.add_argument("--text", help="字幕文案文件：whisper 用它的开头做提示，转录更贴原文（可选）")
    ap.add_argument("--language", default=None)
    ap.add_argument("--model", default="small", help="whisper 模型名（small / medium / large-v3）")
    ap.add_argument("--mirror", action="store_true", help="whisper 模型从 hf-mirror.com 下载")
    ap.add_argument("--trust-env", action="store_true", help="elevenlabs：走系统代理（默认绕过）")
    args = ap.parse_args(argv)

    video = Path(args.video).resolve()
    edit_dir = Path(args.edit_dir).resolve()
    out = edit_dir / "transcripts" / (video.stem + ".json")
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        print("已有转录，直接用：%s" % out)
        return 0

    provider = args.provider
    if provider == "auto":
        provider = "elevenlabs" if os.environ.get(ENV_KEY) else "whisper"
    if provider == "json":
        if not args.json:
            raise SystemExit("--provider json 要给 --json <转录文件>")
        payload = normalize(json.loads(Path(args.json).read_text(encoding="utf-8")))
    else:
        audio = edit_dir / "_asr_audio.mp3"
        extract_audio(video, audio)
        try:
            if provider == "elevenlabs":
                payload = run_elevenlabs(audio, args.language, args.trust_env)
            else:
                prompt = Path(args.text).read_text(encoding="utf-8")[:200] if args.text else ""
                payload = run_whisper(audio, args.model, args.language, prompt, args.mirror)
        finally:
            audio.unlink(missing_ok=True)
    if not payload["words"]:
        raise SystemExit("没转出任何词：检查视频有没有声音")
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("转录完成（%s）：%d 个词 → %s" % (provider, len(payload["words"]), out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
