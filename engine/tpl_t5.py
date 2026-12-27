"""T5 极简字幕流：原片全屏 + 左上标题 + 重点词 + 高亮字幕 + 底部细进度条。

不抠图、不做底片、不配音效，只依赖 ffmpeg + Pillow：出片最快，也是机器弱或装不了抠图依赖时的保底模板。
人物就是原片画面；画面上只有四样东西——标题、重点词（一次一个）、字幕（说到高亮短语时那几个字变黄）、进度条。

内容模块里的 T5 = {
    "title": "三个AI剪辑技巧",              # 左上角标题（可省，≤ 9 字）
    "title_at": "今天教你",                  # 标题入场（可省 = 一开场就在）
    "kw": [("自动抠像", "自动抠像"), ("智能字幕", "智能字幕"), ("一键成片", "一键成片")],
                                              # 重点词（可省）：≤ 6 个，每个 ≤ 6 字；(文字, cue[, 结束 cue])，cue 省略 = 文字本身
    "hl": ["三个AI剪辑技巧", "自动抠像"],    # 字幕里要高亮的短语（可省）：说到它时，字幕里这几个字变黄
    "bar": True,                             # 底部进度条（可省，默认开）
}
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from tpl_core import ACCENT, H, W, WHITE, YELLOW, clamp01, draw_el, fit_text, font

TITLE_X, TITLE_Y = 64, 150
KW_CY = 1215
SUB_CY = 1400
SUB_SIZE, SUB_MAXW, SUB_FLOOR = 64, 940, 46
KW_SIZE, KW_MAXW, KW_FLOOR = 92, 900, 60
TITLE_SIZE, TITLE_MAXW, TITLE_FLOOR = 56, 720, 40
COUNT_SIZE = 44
MAX_KW = 6
SHADOW = (0, 5, (0, 0, 0, 170), 8)
PAD = SHADOW[3] * 2 + max(abs(SHADOW[0]), abs(SHADOW[1]))


def rich_line(runs, size, weight="Bold", shadow=SHADOW):
    """一行多色字：runs = [(文字, 颜色)]，返回带软阴影的 RGBA 图（四周留 PAD 像素）。"""
    f = font(size, weight)
    asc, desc = f.getmetrics()
    widths = [f.getlength(t) for t, _ in runs]
    w = int(math.ceil(sum(widths))) + PAD * 2
    h = asc + desc + PAD * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(sh)
        x = PAD
        for (t, _), tw in zip(runs, widths):
            d.text((x + shadow[0], PAD + shadow[1]), t, font=f, fill=shadow[2], stroke_width=2, stroke_fill=shadow[2])
            x += tw
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(shadow[3])))
    d = ImageDraw.Draw(img)
    x = PAD
    for (t, col), tw in zip(runs, widths):
        d.text((x, PAD), t, font=f, fill=col)
        x += tw
    return img


class T5:
    S, X, Y, STROKE, FADE = 1.0, 0.0, 0.0, 0.0, 0.0      # 没有人物层：这些只是给 --dump 打印用
    SUB_CY = SUB_CY

    def __init__(self, plates=None, T=None, content=None, pose=None, dur=None):
        self.T = T
        self.dur = dur
        self.warnings = []
        self.notes = []
        self.c = dict(content or {})
        self._sub_cache = {}
        self._sub_sizes = {}
        self.sub_spans = {}
        self.hl = []
        self._build()

    def warn(self, msg):
        self.warnings.append(msg)

    def note(self, msg):
        self.notes.append(msg)

    def t(self, phrase):
        """cue 短语 → 时间；没给 cue 或 T 为 None（--all）时返回 -1e9（元素一开场就在）。"""
        if self.T is None or not phrase:
            return -1e9
        return self.T(phrase)

    def _build(self):
        c = self.c
        # 压暗：底部给字幕、顶部给标题
        yy = np.arange(H, dtype=np.float32)
        a = np.interp(yy, [0, 420, 1000, 1300, H - 1], [90, 0, 0, 110, 175]).astype(np.uint8)
        shade = np.zeros((H, W, 4), np.uint8)
        shade[..., 3] = a[:, None]
        self.shade = Image.fromarray(shade, "RGBA")

        title = c.get("title") or ""
        self.title = self.title_bar = None
        if title:
            size, ok = fit_text(title, TITLE_SIZE, TITLE_MAXW, "Black", floor=TITLE_FLOOR)
            if not ok:
                self.warn("标题 %r 排不下：缩短标题" % title)
            elif size < TITLE_SIZE:
                self.note("标题 %r 偏长，字号收到 %d" % (title, size))
            self.title = rich_line([(title, WHITE)], size, "Black")
            bar = Image.new("RGBA", (10, 64), (0, 0, 0, 0))
            ImageDraw.Draw(bar).rounded_rectangle([0, 0, 9, 63], radius=5, fill=ACCENT + (255,))
            self.title_bar = bar
        self.t_title = self.t(c.get("title_at"))

        raw = list(c.get("kw") or [])
        if len(raw) > MAX_KW:
            self.warn("重点词 %d 个：只画前 %d 个" % (len(raw), MAX_KW))
        kws = []
        for k in raw[:MAX_KW]:
            if isinstance(k, (list, tuple)):
                txt = k[0]
                cue = k[1] if len(k) > 1 else None
                end = k[2] if len(k) > 2 else None
            else:
                txt, cue, end = k, None, None
            size, ok = fit_text(txt, KW_SIZE, KW_MAXW, "Black", floor=KW_FLOOR)
            if not ok:
                self.warn("重点词 %r 排不下：缩短到 6 个字以内" % txt)
            elif size < KW_SIZE:
                self.note("重点词 %r 偏长，字号收到 %d" % (txt, size))
            kws.append({"text": txt, "img": rich_line([(txt, YELLOW)], size, "Black"),
                        "t0": self.t(cue or txt), "end": end, "t1": None})
        for a, b in zip(kws, kws[1:]):
            a["t1"] = b["t0"]
        if kws:
            last = kws[-1]
            last["t1"] = self.t(last["end"]) if last["end"] else last["t0"] + 3.0
        if self.T is not None:
            for a, b in zip(kws, kws[1:]):
                if b["t0"] <= a["t0"] + 0.3:
                    self.warn("重点词「%s」和「%s」的时间对不上（cue 短语要按口播顺序写）" % (a["text"], b["text"]))
        if self.T is None:                              # --all 看完整版式：重点词不消失
            for k in kws:
                k["t1"] = 1e9
        self.kws = kws
        self.counts = [rich_line([("%d/%d" % (i + 1, len(kws)), WHITE)], COUNT_SIZE, "Bold") for i in range(len(kws))]

    def bind(self, subs, user_text, ct):
        """字幕分条在全文里的位置 + 高亮短语的出现位置和时间（Setup 建好字幕后调用）。"""
        cur = 0
        for s in subs:
            pos = user_text.index(s["text"], cur)
            self.sub_spans[id(s)] = (pos, pos + len(s["text"]))
            cur = pos + len(s["text"])
        spans = list(self.sub_spans.values())
        for item in (self.c.get("hl") or []):
            ph = item[0] if isinstance(item, (list, tuple)) else item
            if not ph:
                continue
            if ph not in user_text:
                raise ValueError("高亮短语 %r 不在字幕全文里" % ph)
            pos = user_text.find(ph)
            while pos >= 0:
                idx = [i for i in range(pos, pos + len(ph)) if i in ct]
                if idx:
                    self.hl.append((pos, pos + len(ph), ct[idx[0]]))
                    if not any(a <= pos and pos + len(ph) <= b for a, b in spans):
                        self.note("高亮短语 %r 跨了两条字幕：每条里只高亮落在它里面的那几个字" % ph)
                pos = user_text.find(ph, pos + 1)
        self.hl.sort()

    def _sub_size(self, text):
        if text not in self._sub_sizes:
            size, ok = fit_text(text, SUB_SIZE, SUB_MAXW, "Bold", floor=SUB_FLOOR)
            if not ok:
                self.warn("字幕 %r 排不下：把这一条拆短" % text)
            self._sub_sizes[text] = size
        return self._sub_sizes[text]

    def sub_img(self, s, t):
        """这一条字幕在 t 时刻的样子：说到的高亮短语已经变黄。"""
        text = s["text"]
        span = self.sub_spans.get(id(s))
        mask = ()
        if span:
            a, b = span
            mask = tuple((max(h0, a) - a, min(h1, b) - a) for h0, h1, t0 in self.hl if h0 < b and h1 > a and t0 <= t)
        key = (text, mask)
        img = self._sub_cache.get(key)
        if img is None:
            runs, i = [], 0
            for h0, h1 in mask:
                if h0 > i:
                    runs.append((text[i:h0], WHITE))
                runs.append((text[h0:h1], YELLOW))
                i = h1
            if i < len(text):
                runs.append((text[i:], WHITE))
            img = rich_line(runs, self._sub_size(text), "Bold")
            self._sub_cache[key] = img
        return img

    def schedule(self):
        out = []
        if self.title is not None:
            out.append((None, "标题", self.t_title))
        for i, k in enumerate(self.kws):
            out.append(("重点词", "重点词 %d %s" % (i + 1, k["text"]), k["t0"]))
        return out

    def render(self, frame, am, t, motion, person):
        canvas = frame.convert("RGBA")
        canvas.alpha_composite(self.shade)
        if self.title is not None:
            draw_el(canvas, self.title_bar, TITLE_X, TITLE_Y + 4, t, self.t_title, 0.4, "fade", motion)
            draw_el(canvas, self.title, TITLE_X + 30 - PAD, TITLE_Y - PAD, t, self.t_title, 0.45, "slide", motion)
        kws = self.kws if self.T is not None else self.kws[:1]      # --all 看完整版式：重点词一次只显示一个
        for i, k in enumerate(kws):
            if t < k["t0"] or t > k["t1"] + 0.2:
                continue
            op = clamp01((k["t1"] - t) / 0.2)
            draw_el(canvas, k["img"], 540 - k["img"].width / 2, KW_CY - k["img"].height / 2, t, k["t0"], 0.3, "pop",
                    motion, op=op)
            cnt = self.counts[i]
            draw_el(canvas, cnt, W - 64 - cnt.width + PAD, TITLE_Y - PAD, t, k["t0"], 0.3, "fade", motion, op=op)
        if self.c.get("bar", True) and self.dur:
            d = ImageDraw.Draw(canvas)
            d.rectangle([0, H - 6, W, H], fill=(255, 255, 255, 60))
            d.rectangle([0, H - 6, int(W * clamp01(t / self.dur)), H], fill=ACCENT + (255,))
        return canvas
