"""成片体检：索引位置、编码参数、时间戳连续性、关键帧间隔、全片解码、响度，最后给结论。

    python engine/koubo.py verify <成片.mp4>

全绿退出码 0，有问题退出码 1（run 会因此停下）。
"""
import json
import os
import re
import struct
import subprocess
import sys


def atoms(path):
    out = []
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        pos = 0
        while pos < size:
            f.seek(pos)
            h = f.read(8)
            if len(h) < 8:
                break
            n, t = struct.unpack(">I4s", h)
            if n == 1:
                n = struct.unpack(">Q", f.read(8))[0]
            out.append((t.decode("latin1"), pos, n))
            if n < 8:
                break
            pos += n
    return out


def run(cmd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, p.stdout, p.stderr


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit("用法：python engine/koubo.py verify <成片.mp4>")
    path = argv[0]
    if not os.path.isfile(path):
        raise SystemExit("文件不存在：%s" % path)
    problems = []

    print("文件 %s  %.1fMB" % (os.path.basename(path), os.path.getsize(path) / 1e6))
    at = atoms(path)
    print("顶层 atom:", " ".join("%s@%.1fMB" % (t, p / 1e6) for t, p, n in at))
    names = [t for t, _, _ in at]
    fast = "moov" in names and "mdat" in names and names.index("moov") < names.index("mdat")
    print("faststart:", "是" if fast else "否（moov 在末尾）")
    if not fast:
        problems.append("moov 不在文件头（播放器要等整段下完）")

    rc, out, err = run(["ffprobe", "-v", "error", "-show_entries",
                        "format=duration,bit_rate:stream=index,codec_type,codec_name,profile,level,pix_fmt,"
                        "width,height,r_frame_rate,avg_frame_rate,nb_frames,duration,color_space,color_primaries,"
                        "color_transfer,color_range,sample_rate,channels,bit_rate",
                        "-of", "json", path])
    info = json.loads(out)
    if not info.get("streams"):
        print("!! 没读到音视频流：文件是空的或没写完")
        return 1
    for s in info["streams"]:
        print("流%d %s %s %s L%s %s %sx%s %s fps  帧数=%s 时长=%s 色彩=%s/%s/%s/%s 码率=%s" % (
            s.get("index"), s.get("codec_type"), s.get("codec_name"), s.get("profile"), s.get("level"),
            s.get("pix_fmt"), s.get("width"), s.get("height"), s.get("avg_frame_rate"), s.get("nb_frames"),
            s.get("duration"), s.get("color_space"), s.get("color_primaries"), s.get("color_transfer"),
            s.get("color_range"), s.get("bit_rate")))
    print("容器时长=%s 总码率=%s" % (info["format"].get("duration"), info["format"].get("bit_rate")))
    v = next((s for s in info["streams"] if s.get("codec_type") == "video"), None)
    a = next((s for s in info["streams"] if s.get("codec_type") == "audio"), None)
    if not v:
        problems.append("没有视频流")
    else:
        if (v.get("width"), v.get("height")) != (1080, 1920):
            problems.append("分辨率是 %sx%s，不是 1080x1920" % (v.get("width"), v.get("height")))
        if v.get("avg_frame_rate") != "30/1":
            problems.append("帧率是 %s，不是 30" % v.get("avg_frame_rate"))
        if v.get("codec_name") != "h264" or v.get("profile") != "High":
            problems.append("视频不是 H.264 High")

    rc, out, err = run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "packet=pts_time,dts_time,flags", "-of", "csv=p=0", path])
    pts, dts, keys = [], [], []
    for line in out.splitlines():
        parts = line.split(",")
        if len(parts) < 3:
            continue
        try:
            p_, d_ = float(parts[0]), float(parts[1])
        except ValueError:
            continue
        pts.append(p_)
        dts.append(d_)
        if "K" in parts[2]:
            keys.append(p_)
    dts_s = sorted(dts)
    gaps = [b - a for a, b in zip(dts_s, dts_s[1:])]
    pts_s = sorted(pts)
    steps = [b - a for a, b in zip(pts_s, pts_s[1:])]
    kgaps = [b - a for a, b in zip(keys, keys[1:])]
    if len(pts) < 2:
        print("视频包只有 %d 个：片子太短，不查时间戳和关键帧间隔" % len(pts))
    else:
        print("视频包 %d 个；PTS 最小步长 %.4fs 最大步长 %.4fs；DTS 最大间隔 %.4fs；首 PTS %.3f 末 PTS %.3f" % (
            len(pts), min(steps), max(steps), max(gaps), pts_s[0], pts_s[-1]))
        if len(keys) > 1:
            print("关键帧 %d 个，间隔 %.2f–%.2fs；最后一个关键帧在 %.2fs" % (
                len(keys), min(kgaps), max(kgaps), keys[-1]))
            if max(kgaps) > 2.2:
                problems.append("关键帧间隔最大 %.2fs，超过 2 秒" % max(kgaps))
        else:
            print("关键帧 %d 个" % len(keys))
        if min(steps) < 0.02 or max(steps) > 0.05:
            problems.append("时间戳不连续（步长 %.4f–%.4fs）" % (min(steps), max(steps)))

    rc, out, err = run(["ffmpeg", "-v", "error", "-i", path, "-f", "null", "-"])
    clean = rc == 0 and not err.strip()
    print("全片解码:", "无错误" if clean else "有错误 rc=%d %s" % (rc, err.strip()[:300]))
    if not clean:
        problems.append("解码有错误")

    lufs = tp = None
    if a:
        rc, out, err = run(["ffmpeg", "-hide_banner", "-nostats", "-i", path, "-af", "ebur128=peak=true",
                            "-f", "null", "-"])
        for line in err.splitlines():
            t = line.strip()
            m = re.match(r"I:\s+(-?[\d.]+) LUFS", t)
            if m:
                lufs = float(m.group(1))
            m = re.match(r"Peak:\s+(-?[\d.]+) dBFS", t)
            if m:
                tp = float(m.group(1))
            if t.startswith("I:") or t.startswith("Peak:"):
                print("响度", t)
        if lufs is None or tp is None:
            problems.append("量不出响度")
        else:
            if lufs > -13.0:
                problems.append("响度 %.1f LUFS 比 -14 响" % lufs)
            elif lufs < -15.0:
                print("  · 响度 %.1f LUFS 比 -14 轻：原声本身轻，只加增益会顶破真峰值上限，保持原样" % lufs)
            if tp > -0.8:
                problems.append("真峰值 %.1f dBTP 超过 -0.8" % tp)

    for p in problems:
        print("  !! " + p)
    print("体检 %s" % ("通过" if not problems else "有 %d 处问题" % len(problems)))
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
