"""音效：全部用 numpy 现场合成，不带任何音频文件。

    python engine/sfx.py <输出目录>      # 把每个音效写成 wav，方便试听

每套模板能用的音效是锁死的（见各模板的 sfx()）：whoosh / pop / impact / click / tick / chime / paper / stamp。
"""
import sys
from pathlib import Path

import numpy as np

SR = 48000


def _t(dur):
    return np.arange(int(SR * dur), dtype=np.float64) / SR


def _fade(x, a=0.003, r=0.01):
    n = len(x)
    na, nr = min(n, int(SR * a)), min(n, int(SR * r))
    y = x.copy()
    if na > 1:
        y[:na] *= np.linspace(0, 1, na)
    if nr > 1:
        y[-nr:] *= np.linspace(1, 0, nr)
    return y


def _band(x, lo=None, hi=None):
    """频域整形：lo 以下、hi 以上按 4 阶滚降。"""
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1.0 / (1.0 + (lo / np.maximum(f, 1e-3)) ** 4)
    if hi:
        g *= 1.0 / (1.0 + (f / hi) ** 4)
    y = np.fft.irfft(X * g, len(x))
    return y / (np.abs(y).max() + 1e-9)


def _noise(n, seed):
    return np.random.default_rng(seed).standard_normal(n)


def _norm(x, peak=1.0):
    return x * (peak / (np.abs(x).max() + 1e-9))


def _sweep(f):
    """按频率数组（Hz）生成正弦。"""
    return np.sin(2 * np.pi * np.cumsum(f) / SR)


def whoosh(dur=0.36):
    """转场 / 推近：噪声从低频扫到高频。"""
    n = int(SR * dur)
    p = np.linspace(0, 1, n)
    y = (1 - p) * _band(_noise(n, 1), 250, 1400) + p * _band(_noise(n, 2), 1200, 7000)
    return _norm(_fade(y * np.sin(np.pi * p ** 0.8) ** 2, 0.01, 0.03))


def pop():
    """弹出：短促的下滑音。"""
    t = _t(0.13)
    y = _sweep(360 + 420 * np.exp(-t / 0.018)) * np.exp(-t / 0.032)
    k = int(SR * 0.002)
    y[:k] += 0.3 * _noise(k, 3)
    return _norm(_fade(y, 0.001, 0.02))


def impact():
    """重音：低频一顿 + 一声脆响。"""
    t = _t(0.5)
    body = _sweep(46 + 80 * np.exp(-t / 0.05)) * np.exp(-t / 0.13)
    crack = _band(_noise(len(t), 4), 300, 3500) * np.exp(-t / 0.018)
    return _norm(_fade(np.tanh(1.6 * (body + 0.55 * crack)), 0.001, 0.05))


def click():
    """按键声。"""
    t = _t(0.05)
    y = np.sin(2 * np.pi * 1900 * t) * np.exp(-t / 0.006)
    y += 0.5 * _band(_noise(len(t), 5), 2500, None) * np.exp(-t / 0.003)
    return _norm(_fade(y, 0.0005, 0.01))


def tick():
    """轻一点的提示音。"""
    t = _t(0.07)
    y = (np.sin(2 * np.pi * 3100 * t) + 0.4 * np.sin(2 * np.pi * 4650 * t)) * np.exp(-t / 0.011)
    return _norm(_fade(y, 0.0005, 0.01))


def chime():
    """清脆的铃音。"""
    t = _t(1.1)
    y = np.zeros_like(t)
    for mult, amp, tau in ((1.0, 1.0, 0.34), (2.0, 0.38, 0.22), (2.76, 0.22, 0.16), (5.4, 0.07, 0.08)):
        y += amp * np.sin(2 * np.pi * 1046.5 * mult * t) * np.exp(-t / tau)
    return _norm(_fade(y, 0.002, 0.1))


def paper():
    """纸张滑动 / 翻动。"""
    n = int(SR * 0.42)
    p = np.linspace(0, 1, n)
    flut = _band(_noise(n, 6), None, 28)
    flut = 0.55 + 0.45 * flut / (np.abs(flut).max() + 1e-9)
    return _norm(_fade(_band(_noise(n, 7), 900, 8000) * flut * np.sin(np.pi * p) ** 1.5, 0.01, 0.05))


def stamp():
    """盖章：闷闷的一下。"""
    t = _t(0.28)
    y = _sweep(70 + 90 * np.exp(-t / 0.03)) * np.exp(-t / 0.055)
    y += 0.6 * _band(_noise(len(t), 8), 200, 1500) * np.exp(-t / 0.022)
    return _norm(_fade(np.tanh(1.5 * y), 0.001, 0.04))


def room(dur):
    """环境音铺底：低频为主的柔和底噪（房间里的空气声）。"""
    n = int(SR * dur)
    y = _band(np.cumsum(_noise(n, 9)), 70, 420)
    lfo = 0.8 + 0.2 * np.sin(2 * np.pi * 0.11 * _t(dur)[:n])
    return _norm(_fade(y * lfo, 0.6, 0.8))


SOUNDS = {"whoosh": whoosh, "pop": pop, "impact": impact, "click": click, "tick": tick, "chime": chime,
          "paper": paper, "stamp": stamp}


def main(argv=None):
    import wave
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1:
        raise SystemExit(__doc__)
    out = Path(argv[0])
    out.mkdir(parents=True, exist_ok=True)
    for name, fn in SOUNDS.items():
        x = fn()
        with wave.open(str(out / (name + ".wav")), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
        print("%-8s %.2fs" % (name, len(x) / SR))
    x = room(6.0)
    with wave.open(str(out / "room.wav"), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    print("room     6.00s")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
