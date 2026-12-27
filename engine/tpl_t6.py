"""T6 金句大字流：画面压暗，原话一个字一个字出现在下半屏。

不抠图、不做底片、不配音效，只依赖 ffmpeg + Pillow。
画面：原片压暗；一句一页，大字左对齐排在脸的下半屏，说到哪个字哪个字出现，高亮的几个字是黄色；
左上角一条橙色竖线，右上角是页码。字幕就是大字本身，不再另压一行。

内容模块里的 T6 = {
    "pages": [                                  # 一句一页，2~10 页；text 必须是文案原文，hl 是 text 里要高亮的几个字
        {"text": "真的靠谱吗", "hl": "靠谱"},
        {"text": "出错的概率还是很大的", "hl": "很大"},
    ],
    "dim": 0.42,                                # 画面压暗到多亮（可省，默认 0.42）
}
"""
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from tpl_core import ACCENT, H, W, WHITE, YELLOW, clamp01, font, paste, text_img, with_opacity

BAR_X, TEXT_X, TEXT_MAXW = 48, 84, 924
BLOCK_CY = 1400
SIZE_MAX, SIZE_MIN, LINE_K = 112, 64, 1.32
MAX_LINES = 3
SOFT = 26
FADE = 0.15
BLUR = 3
COUNT_SIZE = 40
PAD = 8
NO_HEAD = set("，。！？；：、”）》,.!?;:)")
MAX_PAGES = 10


def wrap(text, f, max_w):
    """按字宽折行；标点不放行首。"""
    lines, cur = [], ""
    for ch in text:
        if cur and f.getlength(cur + ch) > max_w and ch not in NO_HEAD:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


class T6:
    S, X, Y, STROKE, FADE = 1.0, 0.0, 0.0, 0.0, 0.0      # 没有人物层：这些只是给 --dump 打印用
    SUB_CY = 0

    def __init__(self, plates=None, T=None, content=None, pose=None, dur=None):
        self.T = T
        self.dur = dur
        self.warnings = []
        self.notes = []
        self.c = dict(content or {})
        self.pages = []
        self._build()

    def warn(self, msg):
        self.warnings.append(msg)

    def note(self, msg):
        self.notes.append(msg)

    def _build(self):
        c = self.c
        dim = float(c.get("dim", 0.42))
        self.lut = [int(v * dim) for v in range(256)] * 3          # RGB 三个通道用同一张亮度表
        raw = list(c.get("pages") or [])
        if not raw:
            self.warn("pages 是空的：至少要有一页")
        if len(raw) > MAX_PAGES:
            self.warn("pages 有 %d 页：只画前 %d 页" % (len(raw), MAX_PAGES))
        self.raw = raw[:MAX_PAGES]
        self.counts = []
        for i, pg in enumerate(self.raw):
            text = pg.get("text") or "" if isinstance(pg, dict) else str(pg)
            hl = pg.get("hl") if isinstance(pg, dict) else None
            if hl and hl not in text:
                self.warn("第 %d 页的高亮 %r 不是这一页文字的一部分" % (i + 1, hl))
                hl = None
            for size in range(SIZE_MAX, SIZE_MIN - 1, -4):
                f = font(size, "Black")
                lines = wrap(text, f, TEXT_MAXW)
                if len(lines) <= MAX_LINES:
                    break
            if len(lines) > MAX_LINES:
                self.warn("第 %d 页 %r 排成 %d 行：拆成两页或缩短" % (i + 1, text, len(lines)))
            if size < SIZE_MAX:
                self.note("第 %d 页 %r 偏长，字号收到 %d" % (i + 1, text, size))
            lh = int(size * LINE_K)
            asc, desc = f.getmetrics()
            h = lh * len(lines)
            img = Image.new("RGBA", (TEXT_MAXW + 2 * PAD, h + 2 * PAD), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            k0 = text.index(hl) if hl else -1
            xs, k = [], 0
            for li, ln in enumerate(lines):
                x = float(PAD)
                y = PAD + li * lh + (lh - (asc + desc)) // 2
                for ch in ln:
                    d.text((x, y), ch, font=f, fill=YELLOW if 0 <= k - k0 < len(hl or "") else WHITE)
                    nx = x + f.getlength(ch)
                    xs.append((li, x, nx))
                    x = nx
                    k += 1
            top = BLOCK_CY - h // 2
            bar = Image.new("RGBA", (10, h), (0, 0, 0, 0))
            ImageDraw.Draw(bar).rounded_rectangle([0, 0, 9, h - 1], radius=5, fill=ACCENT + (255,))
            self.pages.append({"text": text, "img": img, "xs": xs, "lh": lh, "w": img.width, "top": top,
                               "bar": bar, "times": [-1e9] * len(text), "t0": -1e9, "ts": -1e9, "t1": 1e9})
            self.counts.append(text_img("%02d / %02d" % (i + 1, len(self.raw)), COUNT_SIZE, WHITE, "Bold",
                                         shadow=(0, 4, (0, 0, 0, 150), 6)))

    def bind(self, subs, user_text, ct):
        """每一页每个字的时间（Setup 建好字幕后调用）；大字就是字幕，把原字幕行藏掉。"""
        for s in subs:
            s["hide"] = True
        pages = self.pages if self.T is not None else self.pages[:1]      # --all 看完整版式：只显示第一页
        for pg in pages:
            pos = user_text.find(pg["text"])
            if pos < 0:
                self.warn("第 %d 页的文字 %r 不在字幕全文里：每一页都要是文案原文里的连续几个字"
                          % (self.pages.index(pg) + 1, pg["text"]))
                continue
            times, last = [], None
            for i in range(pos, pos + len(pg["text"])):
                if i in ct:
                    last = ct[i]
                times.append(last)
            nxt = None
            for j in range(len(times) - 1, -1, -1):          # 开头是标点：取后面第一个字的时间
                if times[j] is None:
                    times[j] = nxt
                else:
                    nxt = times[j]
            if self.T is None:
                times = [-1e9] * len(times)
            pg["times"] = times
            pg["t0"] = times[0] if times else -1e9
            pg["ts"] = pg["t0"]                      # 这一页从什么时候开始显示（第一页改成从片头）
        for a, b in zip(pages, pages[1:]):
            a["t1"] = b["t0"]
        if pages and self.T is not None:
            pages[0]["ts"] = 0.0

    def _alpha(self, pg, t, motion):
        """说到 t 时刻，这一页露出到哪：返回和文字图同样大小的遮罩。"""
        w, h = pg["img"].size
        if not motion:
            return None
        m = Image.new("L", (w, h), 0)
        d = ImageDraw.Draw(m)
        times, xs, lh = pg["times"], pg["xs"], pg["lh"]
        k = sum(1 for x in times if x <= t)
        if k >= len(times):
            return None
        if k == 0:
            return m
        li, x0, x1 = xs[k - 1]
        te = times[k] if k < len(times) else times[k - 1] + 0.25
        p = clamp01((t - times[k - 1]) / max(1e-3, te - times[k - 1]))
        front = x0 + (x1 - x0) * p
        for j in range(k - 1):                               # 已经说完的行：整行露出
            if xs[j][0] != li:
                d.rectangle([0, PAD + xs[j][0] * lh, w, PAD + (xs[j][0] + 1) * lh], fill=255)
        y0, y1 = PAD + li * lh, PAD + (li + 1) * lh
        d.rectangle([0, y0, max(0, front - SOFT), y1], fill=255)
        for i in range(SOFT):
            xx = int(front - SOFT + i)
            if 0 <= xx < w:
                d.line([xx, y0, xx, y1], fill=int(255 * (i + 1) / SOFT))
        return m

    def schedule(self):
        return [("第 %d 页" % (i + 1), pg["text"], pg["t0"]) for i, pg in enumerate(self.pages)]

    def render(self, frame, am, t, motion, person):
        canvas = frame.filter(ImageFilter.GaussianBlur(BLUR)).point(self.lut).convert("RGBA")
        pages = self.pages if self.T is not None else self.pages[:1]
        for i, pg in enumerate(pages):
            if t < pg["ts"] or t >= pg["t1"]:
                continue
            a = clamp01((t - pg["ts"]) / FADE) if motion else 1.0
            if pg["t1"] < 1e8:
                a = min(a, clamp01((pg["t1"] - t) / FADE))
            img = pg["img"]
            m = self._alpha(pg, t, motion)
            if m is not None:
                img = img.copy()
                img.putalpha(ImageChops.multiply(img.getchannel("A"), m))
            paste(canvas, with_opacity(img, a), TEXT_X - PAD, pg["top"] - PAD)
            paste(canvas, with_opacity(pg["bar"], a), BAR_X, pg["top"])
            cnt = self.counts[i]
            paste(canvas, with_opacity(cnt, a), W - 64 - cnt.width + 16, 150 - 16)      # 16 = 文字图的留边
        return canvas
