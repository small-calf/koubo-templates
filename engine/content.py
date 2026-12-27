"""内容模块 + 词级转录 → 模板实例、字幕、cue 时间。render.py 和 check.py 都走这里。"""
import importlib.util
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True          # 不在仓库里留 __pycache__

from PIL import Image  # noqa: E402

import align  # noqa: E402
import tpl_core as core  # noqa: E402
from tpl_core import FPS, H, sub_capsule  # noqa: E402
from tpl_t1 import T1  # noqa: E402
from tpl_t2 import T2  # noqa: E402
from tpl_t3 import T3  # noqa: E402
from tpl_t4 import T4  # noqa: E402
from tpl_t5 import T5  # noqa: E402
from tpl_t6 import T6  # noqa: E402
from tpl_t7 import T7  # noqa: E402

TEMPLATES = {"T1": T1, "T2": T2, "T3": T3, "T4": T4, "T5": T5, "T6": T6, "T7": T7}
NAMES = {"T1": "卡片讲解流", "T2": "重点轰炸流", "T3": "剧场流", "T4": "分屏讲解流", "T5": "极简字幕流",
         "T6": "金句大字流", "T7": "对话问答流"}
NO_MATTE = ("T4", "T5", "T6", "T7")           # 不抠图的模板
OWN_SUBS = ("T5", "T6", "T7")                 # 字幕由模板自己画（高亮 / 大字 / 气泡），不压通用胶囊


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
    """content：内容模块路径；transcript：词级转录 JSON；base：口播视频（只用来量时长）；
    plates：底片目录（p0/p1/p2.png，缺哪张就不放）；final_only：不管时间，所有元素一开场就在。"""

    def __init__(self, content, transcript, base=None, plates=None, final_only=False):
        self.C = C = load_module(content)
        kind = getattr(C, "TEMPLATE", None)
        if kind not in TEMPLATES:
            raise SystemExit("内容模块的 TEMPLATE 只能是 %s，现在是 %r" % (" / ".join(TEMPLATES), kind))
        if not getattr(C, "USER_TEXT", "") or not getattr(C, "SUB_CUES", None):
            raise SystemExit("内容模块要有 USER_TEXT（字幕全文）和 SUB_CUES（字幕分条）")
        self.kind = kind
        self.data = dict(getattr(C, kind, None) or {})
        # 每条视频的取景参数（可省）：ROW0 / ROW1 = 半身取景的原片行范围，PAD = 肩膀补边
        for name in ("ROW0", "ROW1", "PAD"):
            if hasattr(C, name):
                setattr(core, name, getattr(C, name))
        core.PADM = int(round(core.PAD * core.MW / core.W))
        if not (0 <= core.ROW0 < core.ROW1 <= core.H):
            raise SystemExit("ROW0 / ROW1 要满足 0 <= ROW0 < ROW1 <= %d，现在是 %d / %d" % (core.H, core.ROW0, core.ROW1))
        self.ct = align.build_char_times(transcript, C.USER_TEXT)
        self.T = lambda phrase, which=0, edge="start": align.t_of(phrase, self.ct, C.USER_TEXT, which, edge)
        imgs = {}
        if plates:
            for k in ("p0", "p1", "p2"):
                f = Path(plates) / (k + ".png")
                if f.exists():
                    imgs[k] = Image.open(f).convert("RGB")
        self.plates = imgs
        n = probe_frames(base) if base else None
        self.dur = n / FPS if n else None
        pose = (getattr(C, "POSE", None) or {}).get(kind)
        self.tpl = TEMPLATES[kind](imgs, None if final_only else self.T, self.data, pose, self.dur)
        self.subs = align.build_subtitles(self.ct, C.USER_TEXT, C.SUB_CUES)
        for s in self.subs:
            s["img"] = None if kind in OWN_SUBS else sub_capsule(s["text"])
        if hasattr(self.tpl, "bind"):
            self.tpl.bind(self.subs, C.USER_TEXT, self.ct)
        self.cues = {}
        if not final_only:
            for k in ("pulse", "slam"):
                if self.data.get(k + "_at"):
                    self.cues[k] = self.T(self.data[k + "_at"])

    def schedule(self):
        return self.tpl.schedule()
