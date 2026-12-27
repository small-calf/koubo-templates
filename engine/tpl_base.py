"""模板公共基类：固定姿态的人物层 + 整帧合成。

每套模板的人物姿态（缩放 / 位置 / 描边 / 下沿渐隐）是类常量；原片取景差别大时，
在内容模块里用 POSE = {"T1": (S, X, Y, STROKE, FADE), ...} 覆盖。
内容模块里的 cue 短语由渲染入口传进来的 T(短语) 换成时间；T = None 时所有元素一开场就在（看完整版式用）。
"""
from tpl_core import fit_text, font, paste, text_w


class TemplateBase:
    S = X = Y = 0.0
    STROKE = FADE = 0.0
    LOWER_FADE = 0.0            # 半身下沿以下的下半身淡出多少（0 = 保留，1 = 淡掉）
    DEFAULT = {}

    def __init__(self, plates=None, T=None, content=None, pose=None, dur=None):
        self.plates = plates or {}
        self.T = T
        self.dur = dur
        self.warnings = []            # 排不下 / 超限：check.py 算作问题
        self.notes = []               # 字号被收小：只是提示
        self.c = dict(self.DEFAULT)
        self.given = set(content or {})   # 内容模块里显式给了哪些字段（没给就走 DEFAULT）
        self.c.update(content or {})
        if pose:
            self.S, self.X, self.Y, self.STROKE, self.FADE = pose
        self._build()

    def warn(self, msg):
        self.warnings.append(msg)

    def note(self, msg):
        self.notes.append(msg)

    def fit(self, what, txt, size, max_w, weight="Bold", floor=28):
        """把文字排进 max_w：先收字号；收到底还排不下就记成问题。返回最终字号。"""
        got, ok = fit_text(txt, size, max_w, weight, floor)
        if not ok:
            self.warn("%s %r 排不下（%d px > %d px）：缩短文字" % (what, txt, text_w(txt, font(got, weight)), max_w))
        elif got < size:
            self.note("%s %r 偏长，字号收到 %d" % (what, txt, got))
        return got

    def t(self, phrase):
        """cue 短语 → 时间；没给 cue 或 T 为 None 时返回 -1e9（元素一开场就在）。"""
        if self.T is None or not phrase:
            return -1e9
        return self.T(phrase)

    def cue(self, key):
        """内容模块里 key 这个 cue 短语的时间（没给这个 cue 就一开场就在）。"""
        return self.t(self.c.get(key))

    def pose_at(self, t, motion):
        return (self.S, self.X, self.Y, self.STROKE, self.FADE)

    def background(self, t=0.0, motion=True):
        return self.bg

    def render(self, frame, am, t, motion, person):
        s, x, y, stroke, fade = self.pose_at(t, motion)
        canvas = self.background(t, motion).convert("RGBA")
        img, pad = person.layer(frame, am, s, stroke, fade, self.LOWER_FADE)
        paste(canvas, img, x - pad, y - pad)
        self.elements(canvas, t, motion)
        return canvas

    def schedule(self):
        """[(分组, 名称, 时间)]：分组相同的元素在画面上按列表顺序排，时间也该按这个顺序走。"""
        return []

    def _build(self):
        raise NotImplementedError

    def elements(self, canvas, t, motion):
        raise NotImplementedError
