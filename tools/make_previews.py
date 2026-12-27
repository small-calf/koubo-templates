"""从成片里抽几帧做预览图（页面图集用；维护者用，普通使用不需要）。

    python tools/make_previews.py <成片.mp4> --out-dir docs/previews --prefix t1 --times 1.9,4.6,10.7,36.6

每帧存成 <prefix>-1.jpg、<prefix>-2.jpg……（540x960，JPEG 质量 88）。
"""
import argparse
import io
import subprocess
from pathlib import Path

from PIL import Image


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out-dir", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--times", required=True, help="逗号分隔的成片时间点（秒）")
    args = ap.parse_args(argv)
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for i, t in enumerate((float(x) for x in args.times.split(",")), 1):
        p = subprocess.run(["ffmpeg", "-v", "error", "-ss", "%.3f" % t, "-i", args.video, "-frames:v", "1",
                            "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True)
        if p.returncode != 0 or not p.stdout:
            raise SystemExit("抽帧失败：%s @ %.2f 秒" % (args.video, t))
        im = Image.open(io.BytesIO(p.stdout)).convert("RGB").resize((540, 960), Image.LANCZOS)
        f = out / ("%s-%d.jpg" % (args.prefix, i))
        im.save(f, quality=88)
        print(f)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
