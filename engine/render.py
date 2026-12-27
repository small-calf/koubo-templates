"""渲染入口：口播视频 + 内容模块 → 成片（或几帧拼图）。

    python engine/koubo.py render --content content_xxx.py --base <口播视频> --transcript <词级转录.json> --out <成片.mp4>
    python engine/koubo.py render ... --sheet 2.0,8.5,20 --sheet-out verify/sheet.jpg     # 只渲染这几帧拼一张图
    python engine/koubo.py render ... --all --sheet 1 --sheet-out verify/all.jpg          # 不管时间，所有元素都在（看完整版式）
    python engine/koubo.py render ... --static                                            # 拼图：不要入场动画
    python engine/koubo.py render ... --bgm music.mp3                                     # 背景音乐（不给就只放音效）
    python engine/koubo.py render ... --start 10 --limit 8 --out part.mp4                 # 只渲染成片里的一段（预览用）

成片：1080x1920、30fps、H.264 High、bt709、关键帧间隔 2 秒、faststart；响度 -14 LUFS、真峰值不超过 -1 dBTP。
"""
import argparse
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from PIL import Image  # noqa: E402

import audio  # noqa: E402
import content  # noqa: E402
from kit import FPS, H, W  # noqa: E402


def open_decoder(path):
    """原片逐帧解码成 1080x1920 RGB。不做任何调色：原片是什么色调，成片就是什么色调。"""
    return subprocess.Popen(["ffmpeg", "-v", "error", "-i", str(path), "-vf", "scale=%d:%d" % (W, H),
                             "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)


class Frames:
    """按时间线取帧：plan 是成片每一帧对应的原片帧号（只增不减）。"""

    def __init__(self, path, plan):
        self.dec = open_decoder(path)
        self.plan = plan
        self.i = -1
        self.cur = None
        self.size = W * H * 3

    def get(self, k):
        want = self.plan[min(k, len(self.plan) - 1)]
        while self.i < want:
            buf = self.dec.stdout.read(self.size)
            if len(buf) < self.size:            # 原片比时间线短：停在前一帧
                break
            self.cur = Image.frombytes("RGB", (W, H), buf)
            self.i += 1
        return self.cur

    def close(self):
        self.dec.kill()


def sheet(shots, path, crop=None):
    if crop:
        c = tuple(int(v) for v in crop.split(","))
        shots = [(t, im.crop(c)) for t, im in shots]
        tw = 540
        th = int(tw * (c[3] - c[1]) / (c[2] - c[0]))
        cols = min(4, len(shots))
    elif len(shots) == 1:
        tw, th, cols = W, H, 1                          # 一帧：原尺寸，完整版式每个字都看得清
    elif len(shots) <= 4:
        tw, th, cols = 540, 960, 2                      # 2~4 帧：半分辨率
    else:
        tw, th, cols = 270, 480, min(4, len(shots))     # 再多就 1/4：看小字加 --crop 放大
    rows = (len(shots) + cols - 1) // cols
    out = Image.new("RGB", (cols * tw, rows * th), (255, 255, 255))
    for i, (t, im) in enumerate(shots):
        out.paste(im.resize((tw, th), Image.LANCZOS), ((i % cols) * tw, (i // cols) * th))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    out.save(path, quality=92)
    print("sheet: %s  每帧 %dx%d  frames: %s" % (path, tw, th, [round(t, 2) for t, _ in shots]))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", required=True, help="内容模块（init 生成、填好画面文字的 .py）")
    ap.add_argument("--base", required=True, help="口播视频（1080x1920、30fps、无烧录字幕）")
    ap.add_argument("--transcript", required=True, help="词级转录 JSON")
    ap.add_argument("--out", help="成片路径")
    ap.add_argument("--sheet", help="只出拼图：逗号分隔的成片时间点（秒）")
    ap.add_argument("--sheet-out", help="拼图路径（配合 --sheet）")
    ap.add_argument("--crop", help="拼图只截这一块 x0,y0,x1,y1（放大看小字）")
    ap.add_argument("--all", action="store_true", help="拼图：不管时间，所有元素都在（看完整版式）")
    ap.add_argument("--static", action="store_true", help="拼图：不要入场动画")
    ap.add_argument("--dump", action="store_true", help="只打印元素 / 字幕时间表")
    ap.add_argument("--bgm", help="背景音乐文件；人声出现时自动压低")
    ap.add_argument("--crf", default="18")
    ap.add_argument("--start", type=float, default=0.0, help="成片时间：从第几秒开始渲染（预览用）")
    ap.add_argument("--limit", type=float, help="成片时间：只渲染多少秒（预览用）")
    args = ap.parse_args(argv)
    if args.sheet and not args.sheet_out:
        raise SystemExit("--sheet 要配 --sheet-out")
    if not args.sheet and not args.out and not args.dump:
        raise SystemExit("渲染要 --out，或用 --sheet 出拼图，或用 --dump 看时间表")

    S = content.Setup(args.content, args.transcript, args.base, final_only=args.all, bgm=args.bgm)
    tpl = S.tpl
    motion = not args.static
    if S.tl is not None:
        plan = S.tl.plan()
    else:
        n = content.probe_frames(args.base) or int(S.dur * FPS)
        plan = list(range(n))
    print("模板 %s %s  成片 %.2f 秒 / %d 帧" % (S.kind, tpl.NAME, len(plan) / FPS, len(plan)), flush=True)

    if args.dump:
        for group, name, t0 in S.schedule():
            print("  EL  %7.2f  %s" % (t0, name))
        for s in S.subs:
            print("  SUB %6.2f-%6.2f %s%s" % (s["start"], s["end"], s["text"], "（不压）" if s.get("hide") else ""))
        for t0, name, db in S.sfx:
            print("  SFX %6.2f  %-7s %+.0f dB" % (t0, name, db))
        return 0

    if args.sheet:
        want = sorted(float(x) for x in args.sheet.split(","))
        fr = Frames(args.base, plan)
        shots = []
        for w in want:
            k = min(len(plan) - 1, max(0, int(round(w * FPS))))
            shots.append((k / FPS, tpl.render(fr.get(k), k, k / FPS, motion)))
        fr.close()
        if not shots:
            raise SystemExit("一个时间点都没取到")
        sheet(shots, args.sheet_out, args.crop)
        return 0

    k0 = max(0, int(round(args.start * FPS)))
    k1 = len(plan) if not args.limit else min(len(plan), k0 + int(round(args.limit * FPS)))
    if k1 <= k0:
        raise SystemExit("--start 超过了成片长度")

    # ---- 声音：原声按时间线切片 + 音效 + BGM，响度归一
    wav = Path(tempfile.gettempdir()) / ("koubo_mix_%d.wav" % os.getpid())
    try:
        voice = audio.load(args.base)
        bgm = audio.load(args.bgm) if args.bgm else None
        mix = audio.build(S.tl, voice, S.sfx, bgm, S.bed)
        res = audio.finish(mix, wav)
        if res:
            print("混音 %.1f LUFS / 真峰值 %.1f dBFS → 增益 %+.2f dB → %.1f LUFS%s" % (
                res[0], res[1], res[2], res[3], "（有 BGM，人声处自动压低）" if bgm is not None else ""), flush=True)

        # ---- 画面：RGB→YUV 用 bt709 矩阵并打标、关键帧间隔 2 秒、moov 前置
        cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
               "-r", str(FPS), "-i", "-"]
        if k0 or k1 < len(plan):
            cmd += ["-ss", "%.3f" % (k0 / FPS), "-t", "%.3f" % ((k1 - k0) / FPS)]
        cmd += ["-i", str(wav), "-map", "0:v", "-map", "1:a",
                "-vf", "scale=out_color_matrix=bt709:out_range=tv,"
                       "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
                "-c:v", "libx264", "-profile:v", "high", "-level", "4.0", "-preset", "medium",
                "-crf", args.crf, "-pix_fmt", "yuv420p", "-g", str(FPS * 2), "-bf", "2",
                "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart"]
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        cmd.append(args.out)
        fr = Frames(args.base, plan)
        enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        t0 = time.time()
        for k in range(k0, k1):
            enc.stdin.write(tpl.render(fr.get(k), k, k / FPS, True).tobytes())
            if (k - k0 + 1) % 150 == 0:
                el = time.time() - t0
                print("  %d 帧  %.2f fps  已用 %.0fs" % (k - k0 + 1, (k - k0 + 1) / el, el), flush=True)
        enc.stdin.close()
        enc.wait()
        fr.close()
    finally:
        wav.unlink(missing_ok=True)
    if enc.returncode != 0:
        raise SystemExit("编码失败（ffmpeg 退出码 %d）" % enc.returncode)
    print("rendered %d frames (%.2fs) -> %s" % (k1 - k0, (k1 - k0) / FPS, args.out))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
