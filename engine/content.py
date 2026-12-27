"""内容模块 + 词级转录 → 模板实例、时间线、字幕、cue 时间。render.py 和 check.py 都走这里。"""
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True          # 不在仓库里留 __pycache__

import numpy as np  # noqa: E402

import align  # noqa: E402
import audio  # noqa: E402
from timeline import Timeline, jump_cuts  # noqa: E402
from tpl_t1 import T1  # noqa: E402
from tpl_t2 import T2  # noqa: E402
from tpl_t3 import T3  # noqa: E402
from tpl_t4 import T4  # noqa: E402
from tpl_t5 import T5  # noqa: E402

FPS = 30
TEMPLATES = {"T1": T1, "T2": T2, "T3": T3, "T4": T4, "T5": T5}
NAMES = {"T1": "快剪热浪风", "T2": "暖调纪实风", "T3": "极简科技风", "T4": "清爽知识风", "T5": "手账亲和风"}
DIRS = {"T1": "t1-heat", "T2": "t2-doc", "T3": "t3-tech", "T4": "t4-clean", "T5": "t5-journal"}
SUBTITLES = ("T1", "T2")               # 压字幕的模板；T3–T5 的内容全在画面文字里，不重复上字幕


def load_module(path):
    p = Path(path).resolve()
    if not p.exists():
        raise SystemExit("内容模块不存在：%s" % p)
    spec = importlib.util.spec_from_file_location(p.stem, p)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def probe_frames(path):
    """视频帧数（容器里记的 nb_frames；读不到返回 None）。"""
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames",
                        "-of", "csv=p=0", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        return int(p.stdout.strip().split(",")[0])
    except ValueError:
        return None


class Setup:
    """content：内容模块；transcript：词级转录 JSON；base：口播视频；
    final_only：不管时间，所有元素一开场就在（看完整版式用）；bgm：背景音乐文件（可省）。"""

    def __init__(self, content, transcript, base=None, final_only=False, bgm=None):
        self.C = C = load_module(content)
        kind = getattr(C, "TEMPLATE", None)
        if kind not in TEMPLATES:
            raise SystemExit("内容模块的 TEMPLATE 只能是 %s，现在是 %r" % (" / ".join(TEMPLATES), kind))
        if not getattr(C, "USER_TEXT", "") or not getattr(C, "SUB_CUES", None):
            raise SystemExit("内容模块要有 USER_TEXT（字幕全文）和 SUB_CUES（字幕分条）")
        self.kind = kind
        self.data = dict(getattr(C, kind, None) or {})
        words = align.load_words(transcript)
        self.ct = align.build_char_times(transcript, C.USER_TEXT)
        T = lambda phrase, which=0, edge="start": align.t_of(phrase, self.ct, C.USER_TEXT, which, edge)
        n = probe_frames(base) if base else None
        self.dur = n / FPS if n else (words[-1]["end"] + 0.6 if words else 30.0)
        opts = {"avatar": getattr(C, "AVATAR", None), "face": getattr(C, "FACE", None)}
        self.tpl = TEMPLATES[kind](self.data, T, opts)
        self.tl = None
        if final_only:
            self.tpl.set_timeline(None)
        else:
            cuts = self.tpl.cuts()
            plays = jump_cuts(words, self.dur, **(cuts.get("jump") or {})) if cuts.get("jump") else None
            self.tl = tl = Timeline(self.dur, plays)
            tl.add_holds(cuts.get("holds") or [])
            self.tpl.set_timeline(tl)
        self.subs = align.build_subtitles(self.ct, C.USER_TEXT, C.SUB_CUES)
        if self.tl:
            for s in self.subs:                       # 原片时间 → 成片时间
                s["start"], s["end"] = self.tl.to_out(s["start"]), self.tl.to_out(s["end"])
        self.tpl.bind(self.subs, self.ct, C.USER_TEXT)
        self.sfx = self.tpl.sfx()
        self.bed = self.tpl.bed()
        self.bgm = bgm or getattr(C, "BGM", "") or ""
        env = None
        if base and n:
            try:
                mono = audio.load(base, ch=1, sr=16000)
                if len(mono):
                    env = audio.envelope(mono[:, 0], 16000, FPS, n)
            except SystemExit:
                env = None
        if env is None:
            env = np.full(int(self.dur * FPS) + 1, 0.6, np.float32)
        elif self.tl:
            env = np.array([env[min(k, len(env) - 1)] for k in self.tl.plan()], np.float32)
        self.tpl.set_env(env)

    def schedule(self):
        return self.tpl.schedule()
