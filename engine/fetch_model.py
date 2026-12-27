"""下载抠图模型（Robust Video Matting，GPL-3.0）到 models/。

模型权重不进仓库：GPL-3.0 不适合和模板代码一起再分发，用到时现下载、校验。
    python engine/koubo.py model            # 下载 + 校验
    python engine/koubo.py model --check    # 只看模型在不在
下载慢的话用环境变量 KOUBO_MODEL_URL 换一个地址（内容必须和官方文件一致，脚本会校验大小和 SHA-256）。
"""
import hashlib
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL_NAME = "rvm_mobilenetv3_fp32.onnx"
MODEL_URL = "https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/" + MODEL_NAME
MODEL_SIZE = 14975696
MODEL_SHA256 = "88D4531297118F595BF2FD60F6F566AEC2E559393802D1F436C380F0CBBD2828"
MODEL_PATH = ROOT / "models" / MODEL_NAME
LICENSE_NOTE = "Robust Video Matting v1.0.0 (PeterL1n/RobustVideoMatting)，GPL-3.0；仅本地推理使用。"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _bad(tmp, msg):
    tmp.unlink(missing_ok=True)
    raise SystemExit(msg)


def ensure(quiet=False):
    """模型在就返回路径；不在就下载并校验。"""
    path = MODEL_PATH
    if path.exists() and path.stat().st_size == MODEL_SIZE:
        return path
    url = os.environ.get("KOUBO_MODEL_URL") or MODEL_URL
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".part")
    if not quiet:
        print("下载抠图模型 %.1f MB：%s" % (MODEL_SIZE / 1e6, url), flush=True)
    try:
        with urllib.request.urlopen(url, timeout=120) as r, open(tmp, "wb") as f:
            n = 0
            while True:
                chunk = r.read(1 << 20)
                if not chunk:
                    break
                f.write(chunk)
                n += len(chunk)
                if not quiet and n % (4 << 20) < (1 << 20):
                    print("  %.0f%%" % (100.0 * n / MODEL_SIZE), flush=True)
    except Exception as e:                       # 网络问题：说人话，别甩堆栈
        _bad(tmp, "下载失败：%s\n重试一次；还不行就用环境变量 KOUBO_MODEL_URL 换一个能下到的地址" % e)
    if tmp.stat().st_size != MODEL_SIZE:
        _bad(tmp, "下载的文件大小不对（%d 字节，应为 %d）：地址给错了？" % (tmp.stat().st_size, MODEL_SIZE))
    if MODEL_SHA256 and sha256(tmp).lower() != MODEL_SHA256.lower():
        _bad(tmp, "下载的文件校验不过：地址给错了，或文件被改过")
    tmp.replace(path)
    if not quiet:
        print("模型就绪：%s\n%s" % (path, LICENSE_NOTE))
    return path


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if "--check" in argv:
        if MODEL_PATH.exists() and MODEL_PATH.stat().st_size == MODEL_SIZE:
            print("模型在：%s" % MODEL_PATH)
            return 0
        print("模型不在：先跑 python engine/koubo.py model")
        return 1
    ensure()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
