"""剪辑时间线：把原片时间映射到成片时间。

两种片段：
  play  原片里连续的一段画面和声音
  hold  定格某一帧若干秒（声音留空，给音效）
没有剪辑时就是一条 play：成片时间和原片时间一样。
"""
FPS = 30


def snap(t):
    """对齐到帧。"""
    return round(t * FPS) / FPS


def jump_cuts(words, dur, max_gap=0.30, keep=0.10, head=0.20, tail=0.45):
    """把词间超过 max_gap 的停顿剪到 keep 秒；片头片尾各留一点。返回 [(t0, t1), ...]。"""
    if not words:
        return [(0.0, dur)]
    segs, cur = [], max(0.0, words[0]["start"] - head)
    for a, b in zip(words, words[1:]):
        if b["start"] - a["end"] > max_gap:
            cut0, cut1 = a["end"] + keep / 2, b["start"] - keep / 2
            if cut1 - cut0 >= 2 / FPS:
                segs.append((cur, cut0))
                cur = cut1
    segs.append((cur, min(dur, words[-1]["end"] + tail)))
    out = []
    for t0, t1 in segs:
        t0, t1 = snap(t0), snap(t1)
        if t1 - t0 >= 2 / FPS:
            out.append((t0, min(t1, dur)))
    return out or [(0.0, dur)]


class Timeline:
    def __init__(self, dur, plays=None):
        """plays：保留的原片片段 [(t0, t1), ...]；不给就是整条。"""
        self.src_dur = dur
        self.segs = [{"kind": "play", "t0": snap(a), "t1": snap(b)} for a, b in (plays or [(0.0, dur)])]
        self._lay()

    def _lay(self):
        o = 0.0
        for s in self.segs:
            s["o0"] = o
            s["o1"] = o + (s["t1"] - s["t0"] if s["kind"] == "play" else s["dur"])
            o = s["o1"]
        self.out_dur = o

    def add_holds(self, holds):
        """holds：[(原片时间, 秒数)]。在每个时间点定格（从这一帧的前一帧开始）。返回放进去的个数。"""
        done = 0
        for at, dur in sorted(holds):
            at = snap(at)
            for i, s in enumerate(self.segs):
                if s["kind"] == "play" and s["t0"] < at <= s["t1"] - 1 / FPS:
                    self.segs[i:i + 1] = [{"kind": "play", "t0": s["t0"], "t1": at},
                                          {"kind": "hold", "at": at - 1 / FPS, "dur": snap(dur)},
                                          {"kind": "play", "t0": at, "t1": s["t1"]}]
                    done += 1
                    break
        self._lay()
        return done

    def to_out(self, t):
        """原片时间 → 成片时间（落在被剪掉的部分里时，取下一段的开头）。"""
        for s in self.segs:
            if s["kind"] == "play" and t < s["t1"]:
                return s["o0"] + max(0.0, t - s["t0"])
        return self.out_dur

    def plan(self):
        """成片每一帧对应的原片帧号（定格段重复同一帧）。"""
        out = []
        for s in self.segs:
            if s["kind"] == "play":
                out.extend(range(int(round(s["t0"] * FPS)), int(round(s["t1"] * FPS))))
            else:
                out.extend([int(round(s["at"] * FPS))] * int(round(s["dur"] * FPS)))
        return out

    def holds(self):
        """[(成片开始时间, 成片结束时间, 原片时间)]。"""
        return [(s["o0"], s["o1"], s["at"]) for s in self.segs if s["kind"] == "hold"]
