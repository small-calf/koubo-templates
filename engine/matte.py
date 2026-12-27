"""人像抠图：Robust Video Matting（ONNX，固定 720x1280）逐帧推理，输出灰度 alpha 视频。

用法：
  python matte.py --base <口播视频> --out <matte.mkv>
  python matte.py --base <口播视频> --out <matte_test.mkv> --f0 0 --f1 90      # 只抠一段试速度

依赖 onnxruntime：装在 Python 环境里（pip install onnxruntime），或装在同目录 .pydeps，或用环境变量 KOUBO_DEPS 指到别处已装好的目录。
模型不放进仓库（GPL-3.0）：第一次跑会自动下载官方 rvm_mobilenetv3_fp32.onnx 到 models/ 并校验。
只输出 alpha：合成时人物颜色直接取原片（模板里人物有白描边垫底，边缘不会发灰）。
抠图要从原片第 0 帧开始、覆盖整条视频：render.py 开跑前会先对帧数。
CPU 上大约 1 帧/秒，60 秒的口播要跑半小时左右，放后台跑。
"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
try:
    import onnxruntime as ort
except ImportError:                      # 环境里没装：用 KOUBO_DEPS 指到的目录，或 engine/.pydeps
    sys.path.insert(0, os.environ.get("KOUBO_DEPS") or str(HERE / ".pydeps"))
    try:
        import onnxruntime as ort  # noqa: E402
    except ImportError:
        raise SystemExit("没装 onnxruntime（抠图要用）：pip install onnxruntime\n"
                         "不想装进环境：python -m pip install --target engine/.pydeps onnxruntime")

import fetch_model  # noqa: E402

W, H, FPS = 1080, 1920, 30
MW, MH = 720, 1280
DEFAULT_MODEL = HERE.parent / "models" / fetch_model.MODEL_NAME


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default=str(DEFAULT_MODEL))
    ap.add_argument("--f0", type=int, default=None, help="起始帧号（含）；和 --f1 一起用，按帧号精确取一段")
    ap.add_argument("--f1", type=int, default=None, help="结束帧号（不含）")
    ap.add_argument("--warm", type=int, default=0, help="从 --f0 往前多跑几帧预热循环状态，这几帧不输出")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--ratio", type=float, default=0.375, help="downsample_ratio（模型带这个输入时才用；官方通用模型在 720x1280 下用 0.375）")
    ap.add_argument("--info", action="store_true")
    args = ap.parse_args()
    if not Path(args.model).exists():
        if Path(args.model) == DEFAULT_MODEL:
            fetch_model.ensure()                    # 第一次用：现下载官方模型
        else:
            raise SystemExit("抠图模型不存在：%s" % args.model)

    so = ort.SessionOptions()
    so.intra_op_num_threads = args.threads
    so.log_severity_level = 3
    sess = ort.InferenceSession(args.model, so, providers=["CPUExecutionProvider"])
    ins = {i.name: i for i in sess.get_inputs()}
    print("inputs :", [(i.name, i.shape, i.type) for i in sess.get_inputs()])
    print("outputs:", [(o.name, o.shape) for o in sess.get_outputs()])
    if args.info:
        return

    cmd = ["ffmpeg", "-v", "error"]
    if args.f0 is not None and args.f1 is not None:
        a0 = max(0, args.f0 - args.warm)
        # 按帧号取段：select 滤镜不会因为时间戳取整而错位
        flt = "select='between(n,%d,%d)',scale=%d:%d:flags=area" % (a0, args.f1 - 1, MW, MH)
        cmd += ["-i", args.base, "-vf", flt, "-fps_mode", "passthrough",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        skip = args.f0 - a0
    else:
        cmd += ["-i", args.base, "-vf", "scale=%d:%d:flags=area" % (MW, MH), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        skip = 0
    dec = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    enc = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray",
         "-s", "%dx%d" % (MW, MH), "-r", str(FPS), "-i", "-",
         "-c:v", "ffv1", "-level", "3", "-g", "1", "-pix_fmt", "gray", args.out],
        stdin=subprocess.PIPE)
    # 循环状态固定是 1x1：固定尺寸模型在 shape 里给出整数，官方通用模型给的是符号名（'batch_size' 等）
    rec = [np.zeros((1, 1, 1, 1), np.float32) for _ in range(4)]
    n = 0
    t0 = time.time()
    nbytes = MW * MH * 3
    while True:
        buf = dec.stdout.read(nbytes)
        if len(buf) < nbytes:
            break
        src = np.frombuffer(buf, np.uint8).reshape(1, MH, MW, 3).astype(np.float32) / 255.0
        src = np.ascontiguousarray(src.transpose(0, 3, 1, 2))
        feed = {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3]}
        if "downsample_ratio" in ins:
            feed["downsample_ratio"] = np.array([args.ratio], np.float32)
        res = sess.run(None, feed)
        pha, rec = res[1], res[2:6]
        a = np.clip(pha[0, 0] * 255.0 + 0.5, 0, 255).astype(np.uint8)
        if skip > 0:
            skip -= 1
            continue
        enc.stdin.write(a.tobytes())
        n += 1
        if n % 150 == 0:
            el = time.time() - t0
            print("  %d 帧  %.2f fps  已用 %.0fs" % (n, n / el, el), flush=True)
    enc.stdin.close()
    enc.wait()
    dec.kill()
    el = time.time() - t0
    print("matte: %d 帧 -> %s  用时 %.1fs (%.2f fps)" % (n, args.out, el, n / max(el, 1e-6)))


if __name__ == "__main__":
    main()
