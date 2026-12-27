"""音频：按时间线切原声、叠音效和 BGM（人声一出现就自动压低）、响度归到 -14 LUFS。

只用 numpy + ffmpeg。所有时间都是成片时间。
"""
import re
import subprocess
import wave

import numpy as np

import sfx

SR = sfx.SR
TARGET_LUFS = -14.0          # 成片综合响度
MAX_TP = -1.0                # 真峰值上限 dBTP
BGM_RMS_DB = -21.0           # BGM 归一后的均方根电平（人声间隙里）
BGM_DUCK_DB = -9.0           # 人声出现时 BGM 再压低多少


def load(path, ch=2, sr=SR):
    """任意音视频文件 → (n, ch) float32。"""
    p = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-vn", "-ac", str(ch), "-ar", str(sr),
                        "-f", "f32le", "-"], capture_output=True)
    if p.returncode != 0:
        raise SystemExit("读不出音频：%s\n%s" % (path, p.stderr.decode("utf-8", "replace")[:300]))
    return np.frombuffer(p.stdout, np.float32).reshape(-1, ch).copy()


def envelope(mono, sr, fps, n):
    """每帧一个 0~1 的音量值（给声波动画用）：帧内均方根，按 95 分位归一，起得快落得慢。"""
    spf = sr / fps
    out = np.zeros(n, np.float32)
    for i in range(n):
        seg = mono[int(i * spf):int((i + 1) * spf)]
        if len(seg):
            out[i] = float(np.sqrt(np.mean(seg * seg)))
    ref = float(np.percentile(out, 95)) or 1.0
    out = np.clip(out / ref, 0, 1) ** 0.6
    for i in range(1, n):
        out[i] = max(out[i], out[i - 1] * 0.72)
    return out


def activity(mono, win=0.03, thr_db=-42.0, look=0.08, attack=0.05, release=0.35):
    """人声活动包络 0~1（采样率 SR）：提前 look 秒压下去，放开要慢。"""
    hop = SR // 100                      # 100 Hz 控制率
    k = int(SR * win)
    n = len(mono) // hop
    c = np.concatenate([[0.0], np.cumsum(mono.astype(np.float64) ** 2)])
    idx = np.arange(n) * hop
    rms = np.sqrt(np.maximum(c[np.minimum(idx + k, len(mono))] - c[idx], 0) / k)
    on = (20 * np.log10(rms + 1e-9) > thr_db).astype(np.float64)
    la = int(look * 100)
    pad = np.concatenate([on, np.zeros(la + 1)])
    ahead = np.array([pad[i:i + la + 1].max() for i in range(n)])
    a_up, a_dn = 1 - np.exp(-1 / (attack * 100)), 1 - np.exp(-1 / (release * 100))
    out, y = np.zeros(n), 0.0
    for i, x in enumerate(ahead):
        y += (x - y) * (a_up if x > y else a_dn)
        out[i] = y
    return np.interp(np.arange(len(mono)) / hop, np.arange(n), out)


def build(tl, voice, events, bgm=None, bed_db=None):
    """voice：原声 (n, 2)；events：[(成片时间, 音效名, dB)]；bgm：(n, 2) 或 None；bed_db：环境音铺底的电平。
    返回混音 (m, 2)。"""
    n = int(round(tl.out_dur * SR))
    v = np.zeros((n, 2), np.float32)
    for s in tl.segs:
        if s["kind"] != "play":
            continue                           # 定格段留空
        a, b = int(round(s["o0"] * SR)), min(n, int(round(s["o1"] * SR)))
        sa = int(round(s["t0"] * SR))
        seg = voice[sa:sa + (b - a)]
        if len(seg) < b - a:                   # 原声比画面短：补静音
            seg = np.vstack([seg, np.zeros((b - a - len(seg), 2), np.float32)])
        k = min(len(seg) // 2, int(SR * 0.004))
        if k > 1:                              # 接缝处 4 ms 淡入淡出，避免爆音
            ramp = np.linspace(0, 1, k, dtype=np.float32)[:, None]
            seg = seg.copy()
            seg[:k] *= ramp
            seg[-k:] *= ramp[::-1]
        v[a:b] = seg
    fx = np.zeros(n, np.float32)
    cache = {}
    for t, name, db in events:
        if name not in sfx.SOUNDS:
            raise SystemExit("没有这个音效：%s" % name)
        if name not in cache:
            cache[name] = sfx.SOUNDS[name]()
        a = int(round(t * SR))
        if a < 0 or a >= n:
            continue
        b = min(n, a + len(cache[name]))
        fx[a:b] += (cache[name][:b - a] * (10 ** (db / 20))).astype(np.float32)
    m = v + fx[:, None]
    if bed_db is not None:
        r = sfx.room(tl.out_dur)
        m += (r[:n] * (10 ** (bed_db / 20))).astype(np.float32)[:, None]
    if bgm is not None and len(bgm):
        g = bgm
        while len(g) < n:                      # 不够长就循环
            g = np.vstack([g, bgm])
        g = g[:n].astype(np.float64)
        rms = float(np.sqrt(np.mean(g ** 2))) or 1e-6
        g *= 10 ** (BGM_RMS_DB / 20) / rms
        duck = 10 ** (BGM_DUCK_DB * activity(v.mean(axis=1)) / 20)
        g *= duck[:, None]
        fi, fo = int(SR * 0.4), int(SR * 1.0)  # 开头淡入、结尾淡出
        g[:fi] *= np.linspace(0, 1, fi)[:, None]
        g[-fo:] *= np.linspace(1, 0, fo)[:, None]
        m = m + g.astype(np.float32)
    return m


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype("<i2").tobytes())


def measure(path):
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


def finish(m, wav_path):
    """只动增益：归到 -14 LUFS，真峰值不超过 -1 dBTP（顶破了就少加一点）。
    返回 (原响度, 原真峰值, 增益 dB, 成品响度)；量不出来返回 None。"""
    peak = float(np.abs(m).max())
    if peak > 0.98:
        m = m * (0.98 / peak)
    write_wav(wav_path, m)
    got = measure(wav_path)
    if not got:
        print("  · 响度量不出来，保持原样")
        return None
    i, tp = got
    gain = TARGET_LUFS - i
    if tp + gain > MAX_TP:
        gain = MAX_TP - tp
    write_wav(wav_path, m * (10 ** (gain / 20)))
    return i, tp, gain, i + gain
