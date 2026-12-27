"""把样片渲染成页面示例图（维护者用，普通使用不需要）。

    python tools/make_previews.py --spec <spec.json>

spec 是一个 JSON（路径写绝对路径，或相对仓库根目录的路径）：

{
  "video": "口播视频",
  "edit_dir": "工作目录（里面有 transcripts/、matte.mkv、plates/）",
  "out_dir": "docs/previews",
  "width": 720,
  "shots": [
    {"content": "edit/sample/content_s1.py", "t": 34.0, "mode": "live",   "out": "t1-1.jpg"},
    {"content": "edit/sample/content_s1.py", "t": 34.0, "mode": "assets", "out": "t1-2.jpg"}
  ]
}

mode：
  live    真人画面：原片 + 人物 + 模板
  assets  纯素材画面：没有人。T1–T3 用模板自己的底片 / 舞台，T4–T7 用虚化底片 p1 当画面
  all     不管时间，所有元素一开场就在（看完整版式用）

每张图是 t 秒那一帧，9:16，宽度默认 720。
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "engine"))
sys.dont_write_bytecode = True          # 不在仓库里留 __pycache__

import numpy as np  # noqa: E402
from PIL import Image  # noqa: E402

import content  # noqa: E402
import render  # noqa: E402
from tpl_base import TemplateBase  # noqa: E402
from tpl_core import FPS, H, MH, MW, PAPER, W, Person  # noqa: E402


def grab(path, t, gray=False):
    """取视频在 t 秒的一帧：RGB (1080x1920) 或灰度 (720x1280，抠图 alpha)。"""
    w, h = (MW, MH) if gray else (W, H)
    cmd = ["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", str(path), "-frames:v", "1"]
    if not gray:
        cmd += ["-vf", "scale=%d:%d" % (W, H)]
    cmd += ["-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24", "-"]
    p = subprocess.run(cmd, capture_output=True)
    size = w * h * (1 if gray else 3)
    if p.returncode != 0 or len(p.stdout) < size:
        raise SystemExit("取不到 %s 在 %.2f 秒的帧：%s" % (path, t, p.stderr.decode("utf-8", "replace")[-300:]))
    return Image.frombytes("L" if gray else "RGB", (w, h), p.stdout[:size])


def compose(S, frame, am, t, mode):
    """和 render.compose 一样合成一帧；assets 模式不放人物。"""
    motion = mode != "all"
    if mode == "assets" and isinstance(S.tpl, TemplateBase):
        canvas = S.tpl.background(t, motion).convert("RGBA")
        S.tpl.elements(canvas, t, motion)
    else:
        canvas = S.tpl.render(frame, am, t, motion, Person())
    for s in S.subs:
        if not s.get("hide") and s["start"] <= t <= s["end"]:
            render.draw_sub(canvas, s, t, S, motion)
    return canvas.convert("RGB")


def main():
    ap = argparse.ArgumentParser(description="把样片渲染成页面示例图")
    ap.add_argument("--spec", required=True, help="spec JSON（格式见文件开头的说明）")
    args = ap.parse_args()
    spec = json.loads(Path(args.spec).read_text(encoding="utf-8"))

    def P(p):
        p = Path(p)
        return p if p.is_absolute() else ROOT / p

    video, edit = P(spec["video"]), P(spec["edit_dir"])
    out_dir = P(spec.get("out_dir", "docs/previews"))
    width = int(spec.get("width", 720))
    transcript = edit / "transcripts" / (video.stem + ".json")
    matte, plates = edit / "matte.mkv", edit / "plates"
    if not transcript.exists():
        raise SystemExit("没有词级转录：%s（先跑 python engine/koubo.py transcribe）" % transcript)
    out_dir.mkdir(parents=True, exist_ok=True)

    setups = {}
    for shot in spec["shots"]:
        mode = shot.get("mode", "live")
        t = float(shot["t"])
        key = (str(P(shot["content"])), mode == "all")
        if key not in setups:
            setups[key] = content.Setup(P(shot["content"]), transcript, video, plates, mode == "all")
        S = setups[key]
        if mode == "assets":
            frame, am = S.plates.get("p1") or Image.new("RGB", (W, H), PAPER), None
        else:
            frame = grab(video, t)
            am = np.asarray(grab(matte, t, gray=True)) if S.kind not in content.NO_MATTE else None
        img = compose(S, frame, am, t, mode)
        if width != W:
            img = img.resize((width, width * H // W), Image.LANCZOS)
        out = out_dir / shot["out"]
        img.save(out, quality=88)
        print("%s  %s %s  t=%.2f  %s  %d KB" % (out.relative_to(ROOT), S.kind, mode, t, shot["out"], out.stat().st_size // 1024))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
