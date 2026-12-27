"""口播模板渲染入口（T1–T7）：口播视频 + 抠图 + 底片 + 内容模块 → 成片（或几帧拼图）。

    python render.py --content content_xxx.py --base <口播视频> --transcript <词级转录.json> \
        --matte <matte.mkv> --plates <底片目录> --out <成片.mp4>
    python render.py ... --sheet 2.0,8.5,20 --sheet-out verify/sheet.jpg     # 只渲染这几帧拼一张图
    python render.py ... --dump                                              # 只打印元素 / 字幕时间表
    python render.py ... --all --sheet 1 --sheet-out verify/all.jpg          # 不管时间，所有元素都在（看完整版式）
    python render.py ... --static                                            # 不要入场动画（版式审核）

内容模块要提供：TEMPLATE（"T1" … "T7"）、USER_TEXT、SUB_CUES，以及和 TEMPLATE 同名的那套内容（见 content_example.py）。
T4 分屏讲解流 / T5 极简字幕流 / T6 金句大字流 / T7 对话问答流：不用 --matte / --plates，不配音效。
可选：ROW0 / ROW1（半身取景的原片行范围）、PAD（肩膀补边）、POSE = {"T1": (S, X, Y, STROKE, FADE), ...}。
成片：1080x1920、30fps、H.264 High、bt709、关键帧间隔 2 秒、faststart；原声保留，响度归到 -14 LUFS、真峰值不超过 -1 dBTP。
"""
import argparse
import math
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from PIL import Image  # noqa: E402

import content  # noqa: E402
from tpl_core import (FPS, H, W, WHITE, MatteReader, Person, bump, fit_size, lerp, paste,  # noqa: E402
                      text_img, with_opacity)

_BIG = {}


def big_sub(text):
    """T2 中间的大字幕：全片最大的字，白色 Black，压在深色条上。"""
    if text not in _BIG:
        _BIG[text] = text_img(text, fit_size(text, 104, 950, "Black", floor=56), WHITE, "Black",
                              shadow=(0, 6, (0, 0, 0, 140), 8))
    return _BIG[text]


def draw_sub(canvas, s, t, S, motion):
    fade = max(0.0, min(1.0, (t - s["start"]) / 0.12, (s["end"] - t) / 0.12))
    if fade <= 0.004:
        return
    if S.kind == "T5":
        img = S.tpl.sub_img(s, t)
        paste(canvas, with_opacity(img, fade), 540 - img.width / 2, S.tpl.SUB_CY - img.height / 2)
        return
    if S.kind != "T2":
        paste(canvas, with_opacity(s["img"], fade), 540 - s["img"].width / 2, S.tpl.SUB_CY - s["img"].height / 2)
        return
    img, sc, dx, dy = big_sub(s["text"]), 1.0, 0.0, 0.0
    if motion:
        if "pulse" in S.cues and t >= S.cues["pulse"]:
            sc *= 1 + 0.14 * bump((t - S.cues["pulse"]) / 0.55)
        if "slam" in S.cues and t >= S.cues["slam"]:
            u = t - S.cues["slam"]
            if u < 0.2:
                sc *= lerp(1.55, 1.0, (u / 0.2) ** 2)
            elif u < 0.6:
                k = 1 - (u - 0.2) / 0.4
                dx, dy = 9 * math.sin((u - 0.2) * 40) * k, 6 * math.cos((u - 0.2) * 34) * k
    if abs(sc - 1) > 1e-3:
        img = img.resize((max(2, int(img.width * sc)), max(2, int(img.height * sc))), Image.LANCZOS)
    paste(canvas, with_opacity(img, fade), 540 - img.width / 2 + dx, S.tpl.SUB_CY - img.height / 2 + dy)


def compose(frame, n, t, S, person, matte, motion):
    canvas = S.tpl.render(frame, matte.get(n) if matte else None, t, motion, person)
    for s in S.subs:
        if not s.get("hide") and s["start"] <= t <= s["end"]:
            draw_sub(canvas, s, t, S, motion)
    return canvas.convert("RGB")


def open_decoder(path, start=0.0):
    cmd = ["ffmpeg", "-v", "error"]
    if start > 0:
        cmd += ["-ss", "%.3f" % max(0.0, start - 0.001)]      # 减 1ms：保证第 start*FPS 帧被包含进来
    cmd += ["-i", str(path), "-vf", "scale=%d:%d" % (W, H), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE)


def count_packets(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-count_packets", "-select_streams", "v:0", "-show_entries",
                        "stream=nb_read_packets", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return int(p.stdout.strip().split(",")[0])
    except ValueError:
        return None


def has_audio(path):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=index",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    return bool(p.stdout.strip())


def measure_loudness(path):
    """(综合响度 LUFS, 真峰值 dBFS)；量不出来返回 None。"""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af", "ebur128=peak=true",
                        "-f", "null", "-"], capture_output=True, text=True, encoding="utf-8", errors="replace")
    i = tp = None
    for line in p.stderr.splitlines():
        s = line.strip()
        if s.startswith("I:"):
            m = re.search(r"I:\s+(-?[\d.]+) LUFS", s)
            if m:
                i = float(m.group(1))
        elif s.startswith("Peak:"):
            m = re.search(r"Peak:\s+(-?[\d.]+) dBFS", s)
            if m:
                tp = float(m.group(1))
    return (i, tp) if i is not None and tp is not None else None


def audio_filter(path):
    """原声归到 -14 LUFS、真峰值不超过 -1 dBTP：只动增益，不做动态处理（不会让人声忽大忽小）。"""
    m = measure_loudness(path)
    if m is None:
        return "loudnorm=I=-14:TP=-1.5:LRA=11", None
    i, tp = m
    gain = min(-14.0 - i, -1.0 - tp)
    return ("volume=%.2fdB" % gain if abs(gain) >= 0.05 else "anull"), (i, tp, gain)


def dump(S):
    tpl = S.tpl
    print("模板 %s %s  人物姿态 S=%.2f X=%.0f Y=%.0f 描边=%.0f  成片时长 %s" % (
        S.kind, content.NAMES[S.kind], tpl.S, tpl.X, tpl.Y, tpl.STROKE,
        "%.2fs" % S.dur if S.dur else "未知"))
    for w in tpl.warnings:
        print("  !! " + w)
    for group, name, t0 in S.schedule():
        print("EL  %7.2f  %s" % (t0, name))
    for s in S.subs:
        print("SUB %6.2f-%6.2f %s" % (s["start"], s["end"], s["text"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", required=True, help="内容模块（.py 路径）")
    ap.add_argument("--base", required=True, help="口播视频（1080x1920、30fps、无烧录字幕）")
    ap.add_argument("--transcript", required=True, help="词级转录 JSON")
    ap.add_argument("--matte", help="抠图 alpha 视频（matte.py 出的 matte.mkv）")
    ap.add_argument("--plates", help="底片目录（plates.py 出的 p0/p1/p2.png）")
    ap.add_argument("--out", help="成片路径（渲染模式必填）")
    ap.add_argument("--sheet", help="逗号分隔的时间点（秒）：只渲染这些帧拼成一张图")
    ap.add_argument("--sheet-out", help="拼图路径")
    ap.add_argument("--crop", help="拼图裁切 x0,y0,x1,y1（看细节用）")
    ap.add_argument("--dump", action="store_true", help="只打印元素 / 字幕时间表")
    ap.add_argument("--all", action="store_true", help="不管时间，所有元素一开场就在（看完整版式）")
    ap.add_argument("--static", action="store_true", help="不要入场动画（版式审核）")
    ap.add_argument("--start", type=float, default=0.0, help="从第几秒开始（预览用）")
    ap.add_argument("--limit", type=int, help="只渲染 N 帧（试编码用）")
    ap.add_argument("--crf", default="19")
    ap.add_argument("--allow-short-matte", action="store_true", help="抠图比原片短也照跑（只用于调试）")
    args = ap.parse_args()

    S = content.Setup(args.content, args.transcript, args.base, args.plates, args.all)
    if args.dump:
        return dump(S)
    if not args.matte and S.kind not in content.NO_MATTE:
        raise SystemExit("渲染要 --matte（先跑 matte.py 抠图）；%s 不用抠图" % "、".join(content.NAMES[k] for k in content.NO_MATTE))
    if args.sheet and not args.sheet_out:
        raise SystemExit("--sheet 要配 --sheet-out")
    if not args.sheet and not args.out:
        raise SystemExit("渲染要 --out，或用 --sheet 出拼图")

    motion = not args.static
    person = Person()
    matte = MatteReader(args.matte) if args.matte else None
    base_n = content.probe_frames(args.base)
    matte_n = count_packets(args.matte) if args.matte else None
    if base_n and matte_n and matte_n < base_n and not args.allow_short_matte:
        raise SystemExit("抠图只有 %d 帧，原片 %d 帧：抠图要从第 0 帧开始、覆盖整条（重跑 matte.py，别加 --f1 / --limit）"
                         % (matte_n, base_n))
    for k in ("p1", "p2"):
        need = (S.kind == "T1" and k == "p1") or (S.kind == "T2" and k == "p2")
        if need and k not in S.plates:
            raise SystemExit("%s 要用底片 %s.png：先跑 plates.py（--plates 指向它输出的目录）" % (S.kind, k))

    if args.sheet:
        want = sorted(float(x) for x in args.sheet.split(","))
        last = int(round(want[-1] * FPS))
        dec = open_decoder(args.base, args.start)
        shots, n = [], int(round(args.start * FPS))
        size = W * H * 3
        while n <= last:
            buf = dec.stdout.read(size)
            if len(buf) < size:
                break
            t = n / FPS
            if any(abs(t - w) < 0.5 / FPS for w in want):
                shots.append((t, compose(Image.frombytes("RGB", (W, H), buf), n, t, S, person, matte, motion)))
            n += 1
        dec.kill()
        if matte:
            matte.close()
        if not shots:
            raise SystemExit("一个时间点都没取到：时间点是不是都超过了视频长度？")
        if args.crop:
            c = tuple(int(v) for v in args.crop.split(","))
            shots = [(t, im.crop(c)) for t, im in shots]
            tw = 540
            th = int(tw * (c[3] - c[1]) / (c[2] - c[0]))
            cols = min(4, len(shots))
        elif len(shots) == 1:
            tw, th, cols = W, H, 1                      # 一帧：原尺寸，完整版式每个字都看得清
        elif len(shots) <= 4:
            tw, th, cols = 540, 960, 2                  # 2~4 帧：半分辨率
        else:
            tw, th, cols = 270, 480, min(4, len(shots))  # 再多就 1/4：看小字加 --crop 放大
        rows = (len(shots) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw, rows * th), (255, 255, 255))
        for i, (t, im) in enumerate(shots):
            sheet.paste(im.resize((tw, th), Image.LANCZOS), ((i % cols) * tw, (i // cols) * th))
        Path(args.sheet_out).parent.mkdir(parents=True, exist_ok=True)
        sheet.save(args.sheet_out, quality=92)
        print("sheet: %s  每帧 %dx%d  frames: %s" % (args.sheet_out, tw, th, [round(t, 2) for t, _ in shots]))
        return

    # ---- 成片：RGB→YUV 用 bt709 矩阵并打标、关键帧间隔 2 秒、moov 前置 ----
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H),
           "-r", str(FPS), "-i", "-"]
    if args.start > 0 or args.limit:
        # 只预览一段：原声也只取这一段。必须放在第二个输入前面（放输出前面会把画面也一起丢掉）
        if args.start > 0:
            cmd += ["-ss", "%.3f" % args.start]
        if args.limit:
            cmd += ["-t", "%.3f" % (args.limit / FPS)]
    cmd += ["-i", args.base]
    fc = amap = None
    af = None
    if has_audio(args.base):
        af, m = audio_filter(args.base)
        if m:
            print("原声 %.1f LUFS / 真峰值 %.1f dBFS → 增益 %+.2f dB" % (m[0], m[1], m[2]))
        else:
            print("原声响度量不出来，改用 loudnorm 单遍归一")
        amap = "1:a"
    # 映射和 filter_complex 放在所有输入之后（放在 -i 后面会被 ffmpeg 当成那个输入的选项）
    cmd += ["-map", "0:v"]
    if amap:
        cmd += ["-map", amap]
    if fc:
        cmd += ["-filter_complex", fc]
    cmd += ["-vf", "scale=out_color_matrix=bt709:out_range=tv,"
                   "setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv",
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.0", "-preset", "medium",
            "-crf", args.crf, "-pix_fmt", "yuv420p", "-g", str(FPS * 2), "-bf", "2"]
    if af:
        if not fc:
            cmd += ["-af", af]
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    cmd += ["-shortest", "-movflags", "+faststart"]
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    cmd.append(args.out)

    dec = open_decoder(args.base, args.start)
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    size = W * H * 3
    n = int(round(args.start * FPS))
    done, t0 = 0, time.time()
    while True:
        if args.limit and done >= args.limit:
            break
        buf = dec.stdout.read(size)
        if len(buf) < size:
            break
        enc.stdin.write(compose(Image.frombytes("RGB", (W, H), buf), n, n / FPS, S, person, matte, motion).tobytes())
        n += 1
        done += 1
        if done % 150 == 0:
            el = time.time() - t0
            print("  %d 帧  %.2f fps  已用 %.0fs" % (done, done / el, el), flush=True)
    enc.stdin.close()
    enc.wait()
    dec.kill()
    if matte:
        matte.close()
    print("rendered %d frames (%.2fs) -> %s" % (done, done / FPS, args.out))


if __name__ == "__main__":
    main()
