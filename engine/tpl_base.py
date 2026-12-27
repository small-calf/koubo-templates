"""模板公共基类。

两种画面：
  FULL = True   人物全景：原片铺满整个画面，模板只往上叠字（T1 / T2）
  FULL = False  讲解画面：模板自己的背景 + 小头像（T3 / T4 / T5）

内容模块里的 cue 短语先由 T(短语) 换成原片时间，再经时间线换成成片时间。
"""
from functools import lru_cache

from PIL import Image, ImageDraw

import kit
from kit import H, W


class Template:
    KIND = "T0"
    NAME = ""
    FULL = True
    AVATAR = (540, 880, 920)      # 头像取景 (中心 x, 中心 y, 边长)，原片像素；内容模块用 AVATAR 覆盖。边长要装得下整个头

    def __init__(self, data, T, opts=None):
        self.c = dict(data or {})
        self._T = T
        self.o = dict(opts or {})
        self.warnings = []         # 排不下 / 超限：check.py 算作问题
        self.notes = []            # 字号被收小：只是提示
        self.tl = None
        self.subs = []
        self.ct = None
        self.user_text = ""
        self.env = None
        self._build()

    # ------------------------------------------------------------ 时间
    def src(self, phrase, which=0, edge="start"):
        """cue 短语 → 原片时间；空短语是 0。"""
        if not phrase:
            return 0.0
        try:
            return self._T(phrase, which, edge)
        except ValueError as e:
            raise SystemExit("%s：%s" % (self.KIND, e))

    def t(self, phrase, which=0, edge="start"):
        """cue 短语 → 成片时间；没给时间线（--all）时是 -1e9，所有元素一开场就在。"""
        if self.tl is None:
            return -1e9
        return self.tl.to_out(self.src(phrase, which, edge))

    def set_timeline(self, tl):
        self.tl = tl
        self._times()

    def set_env(self, env):
        self.env = env

    def level(self, n):
        """第 n 帧的音量 0~1（声波动画用）。"""
        if self.env is None or n < 0 or n >= len(self.env):
            return 0.5
        return float(self.env[n])

    # ------------------------------------------------------------ 子类实现
    def _build(self):
        raise NotImplementedError

    def _times(self):
        pass

    def _bind(self):
        pass

    def _draw(self, canvas, n, t, motion):
        raise NotImplementedError

    def cuts(self):
        """{"jump": 跳切参数或 None, "holds": [(原片时间, 定格秒数), ...]}"""
        return {"jump": None, "holds": []}

    def sfx(self):
        """[(成片时间, 音效名, dB)]"""
        return []

    def bed(self):
        """环境音铺底的电平（dB）；None = 不铺。"""
        return None

    def schedule(self):
        """[(分组, 名称, 时间)]：分组相同的元素在画面上按列表顺序排，时间也该按这个顺序走。"""
        return []

    def bind(self, subs, ct, user_text):
        self.subs, self.ct, self.user_text = subs, ct, user_text
        self._bind()

    # ------------------------------------------------------------ 工具
    def warn(self, msg):
        self.warnings.append(msg)

    def note(self, msg):
        self.notes.append(msg)

    def fit(self, what, txt, size, max_w, face="sans", weight="Bold", floor=28):
        """把文字排进 max_w：先收字号；收到底还排不下就记成问题。返回最终字号。"""
        got = kit.fit(txt, size, max_w, face, weight, floor)
        w = kit.text_w(txt, kit.font(got, face, weight))
        if w > max_w:
            self.warn("%s「%s」排不下（%d px > %d px）：缩短文字" % (what, txt, w, max_w))
        elif got < size:
            self.note("%s「%s」偏长，字号收到 %d" % (what, txt, got))
        return got

    # ------------------------------------------------------------ 画面
    def video(self, frame, n, t, motion):
        """人物全景：这一帧画面（子类可以推近 / 变色）。返回 RGBA。"""
        return frame.convert("RGBA")

    @lru_cache(maxsize=8)
    def _mask(self, d):
        m = Image.new("L", (d * 4, d * 4), 0)
        ImageDraw.Draw(m).ellipse([0, 0, d * 4 - 1, d * 4 - 1], fill=255)
        return m.resize((d, d), Image.LANCZOS)

    def avatar(self, frame, d):
        """从原片里裁出圆形小头像（RGBA，d×d）。"""
        cx, cy, side = self.o.get("avatar") or self.AVATAR
        side = int(min(side, W, H))
        x0 = int(min(max(cx - side / 2, 0), W - side))
        y0 = int(min(max(cy - side / 2, 0), H - side))
        im = frame.crop((x0, y0, x0 + side, y0 + side)).resize((d, d), Image.LANCZOS).convert("RGBA")
        im.putalpha(self._mask(d))
        return im

    def draw_avatar(self, canvas, frame, n, t, motion):
        kit.paste(canvas, self.avatar(frame, self.AVATAR_D), *self.AVATAR_POS)

    def render(self, frame, n, t, motion=True):
        """frame：原片这一帧（RGB，1080×1920，原色调）；n / t：成片帧号 / 成片时间。返回 RGB。"""
        if self.FULL:
            canvas = self.video(frame, n, t, motion)
        else:
            canvas = self.bg.copy()
            self.draw_avatar(canvas, frame, n, t, motion)
        out = self._draw(canvas, n, t, motion)        # 子类可以整屏压暗后返回新画布
        return (out or canvas).convert("RGB")
