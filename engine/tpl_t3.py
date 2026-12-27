"""T3 剧场流：上中下三段。顶部标题 + 关键字，人物（描边）只占左边三分之一，
右边三分之二整块留给讲解动画，字幕压最底下。

内容模块里的 T3 = {
    "title": "剧场流", "title_at": "顶部放标题加关键字",
    "kw": ["上中下", "字幕压底", "标题 + 关键字"],          # 2~3 个胶囊，依次跟在标题下面
    "panel": "讲解动画", "panel_at": "右边整块区域",        # 右侧面板的标题
    "rows": [("观点一", "cue1"), ("观点二", "cue2"), ("观点三", "cue3")],   # 面板里跟着讲解出现的内容，最多 4 行；文字留空就只画一条色条
    "chips": [("带演示", "带演示"), ("带画面", "带画面")],   # 面板下半部分的大胶囊，最多 2 个
    "sub_tag": "字幕压底", "sub_tag_at": "字幕压在最底下",    # 可省：右下角的小标签，出现 2.6 秒后淡掉
    "heavy_at": "这套人物戏份最重",                           # 可省：人物轻轻放大一下
}
"""
import numpy as np
from PIL import Image, ImageDraw

from tpl_base import TemplateBase
from tpl_core import (ACCENT, H, INK, W, WHITE, YELLOW, bump, chip, clamp01, draw_el, font, paste,
                      rcard, text_img, text_w)

MAX_ROWS, MAX_CHIPS = 4, 2


def _kw_w(kws, size):
    f = font(size, "Bold")
    return sum(text_w(t, f) + 48 for t in kws) + 16 * (len(kws) - 1)


class T3(TemplateBase):
    ZONES = [(0, 400), (400, 1440), (1440, 1920)]
    S, X, Y, STROKE, FADE = 0.27, -44.0, 697.0, 6.0, 80.0
    LOWER_FADE = 1.0               # 人物不在画面底边：胸口以下淡掉
    SUB_CY = 1570
    PX, PY, PW, PH = 392, 440, 648, 920
    DEFAULT = {"title": "", "kw": [], "panel": "讲解动画", "rows": [], "chips": []}

    def _build(self):
        c = self.c
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        # 追光打在左边人物身上，右边留给面板
        d = np.sqrt(((xx - 150) / 620.0) ** 2 + ((yy - 880) / 800.0) ** 2)
        glow = np.clip(1 - d, 0, 1) ** 1.7
        base = np.zeros((H, W, 3), np.float32)
        base[:] = (27, 26, 25)
        for i, v in enumerate((112, 94, 68)):
            base[..., i] += glow * (v - 27)
        self.theater = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB")
        self.theater_hot = Image.fromarray(np.clip(base + glow[..., None] * 34, 0, 255).astype(np.uint8), "RGB")
        self.bg = self.theater

        title = c.get("title", "")
        size = self.fit("标题", title, 104, 952 - 44, "Black", floor=64)
        self.title = text_img(title, size, WHITE, "Black", shadow=(0, 6, (0, 0, 0, 150), 8))
        self.title_pos = (64, 148)
        t_title = self.t(c.get("title_at"))
        kws = list(c.get("kw", []))
        if len(kws) > 3:
            self.warn("标题下面的关键字 %d 个：只放前 3 个" % len(kws))
            kws = kws[:3]
        ksize = 40
        while ksize > 30 and _kw_w(kws, ksize) > 952:
            ksize -= 2
        if _kw_w(kws, ksize) > 952:
            self.warn("标题下面的关键字排不下：缩短文字")
        elif ksize < 40:
            self.note("标题下面的关键字偏长，字号收到 %d" % ksize)
        x = 64
        self.kw = []
        for i, txt in enumerate(kws):
            bg = YELLOW + (255,) if i == 0 else (255, 255, 255, 236)
            img, p = chip(txt, ksize, bg, INK, pad_x=24, pad_y=13)
            self.kw.append((img, x - p, 312 - p, t_title + 0.32 * (i + 1)))
            x += img.width - 2 * p + 16

        # 右侧讲解动画面板（占右边三分之二）
        px, py, pw, ph = self.PX, self.PY, self.PW, self.PH
        pan, p = rcard(pw, ph, radius=40, fill=(50, 48, 45, 240), blur=26, alpha=90, dy=14,
                       border=(96, 90, 82, 255))
        d = ImageDraw.Draw(pan)
        d.ellipse([p + 40, p + 38, p + 96, p + 94], fill=YELLOW + (255,))
        d.polygon([(p + 60, p + 51), (p + 60, p + 81), (p + 83, p + 66)], fill=INK)
        d.text((p + 114, p + 36), c["panel"], font=font(self.fit("面板标题", c["panel"], 46, pw - 114 - 40, "Bold"), "Bold"),
               fill=(240, 236, 228))
        sx, sy, sw, sh = p + 36, p + 130, pw - 72, 330
        d.rounded_rectangle([sx, sy, sx + sw, sy + sh], 24, fill=(24, 23, 22, 255),
                            outline=(96, 90, 82, 255), width=2)
        ty = p + 850
        d.line([sx, ty, sx + sw, ty], fill=(96, 90, 82, 255), width=6)      # 进度条底轨
        self.panel, self.panel_pos = pan, (px - p, py - p)
        self.t_panel = self.t(c.get("panel_at"))
        self.prog = (px + 36, py + 850, sw)

        cols = ((240, 236, 228, 255), YELLOW + (255,), (150, 144, 136, 255), (240, 236, 228, 255))
        widths = (420, 320, 230, 260)
        rows = list(c.get("rows", []))
        if len(rows) > MAX_ROWS:
            self.warn("面板里的内容 %d 行：只画前 %d 行" % (len(rows), MAX_ROWS))
            rows = rows[:MAX_ROWS]
        self.rows = []
        for i, it in enumerate(rows):
            txt, cue = it if isinstance(it, (list, tuple)) else (it, None)
            colr = cols[i % 4]
            if txt:
                size = self.fit("面板内容", txt, 40, sw - 72 - 28 - 20, "Bold", floor=30)
                bar = Image.new("RGBA", (12, 34), colr)
                tx = text_img(txt, size, colr, "Bold")
                row = Image.new("RGBA", (28 + tx.width, max(34, tx.height)), (0, 0, 0, 0))
                row.alpha_composite(bar, (0, (row.height - 34) // 2))
                row.alpha_composite(tx, (28, (row.height - tx.height) // 2))
            else:
                row = Image.new("RGBA", (widths[i % 4], 34), colr)
            self.rows.append((row, px + 72, py + 204 + i * 74, self.t(cue)))

        chips = list(c.get("chips", []))
        if len(chips) > MAX_CHIPS:
            self.warn("面板下半部分的胶囊 %d 个：只画前 %d 个" % (len(chips), MAX_CHIPS))
            chips = chips[:MAX_CHIPS]
        self.chips = []
        for i, it in enumerate(chips):
            txt, cue = it if isinstance(it, (list, tuple)) else (it, None)
            size = self.fit("面板胶囊", txt, 58, pw - 100, "Bold", floor=40)
            img, cp = chip(txt, size, (YELLOW if i == 0 else WHITE) + (255,), INK, pad_x=34, pad_y=20)
            self.chips.append((img, px + (pw - (img.width - 2 * cp)) // 2 - cp, py + 520 + i * 150 - cp, self.t(cue)))

        self.sub_tag = None
        if c.get("sub_tag"):
            tg, _ = chip(c["sub_tag"], 34, ACCENT + (255,), WHITE, pad_x=20, pad_y=10, shadow=False)
            self.sub_tag, self.sub_tag_pos = tg, (W - 70 - tg.width, 1478)
            self.t_sub = self.t(c.get("sub_tag_at"))

    def schedule(self):
        out = [(None, "标题", self.cue("title_at"))]
        out += [("关键字", "  关键字 %d" % (i + 1), t0) for i, (img, x, y, t0) in enumerate(self.kw)]
        out.append((None, "右侧面板", self.t_panel))
        out += [("面板内容", "  面板内容 %d" % (i + 1), t0) for i, (row, x, y, t0) in enumerate(self.rows)]
        out += [("面板胶囊", "  面板胶囊 %d" % (i + 1), t0) for i, (img, x, y, t0) in enumerate(self.chips)]
        if self.sub_tag is not None:
            out.append((None, "字幕标签", self.t_sub))
        return out

    def background(self, t=0.0, motion=True):
        if motion and self.T is not None and self.c.get("heavy_at"):
            t0 = self.cue("heavy_at")
            if t >= t0:
                return Image.blend(self.theater, self.theater_hot, bump((t - t0) / 1.3))
        return self.theater

    def pose_at(self, t, motion):
        p = (self.S, self.X, self.Y, self.STROKE, self.FADE)
        if motion and self.T is not None and self.c.get("heavy_at"):
            t0 = self.cue("heavy_at")
            if t >= t0:
                # 以头部为中心轻轻放大一下
                k = 1 + 0.06 * bump((t - t0) / 0.8)
                p = (p[0] * k, p[1] - 710 * p[0] * (k - 1), p[2] - 450 * p[0] * (k - 1), p[3], p[4])
        return p

    def elements(self, canvas, t, motion):
        draw_el(canvas, self.panel, *self.panel_pos, t, self.t_panel, 0.45, "slide", motion)
        for row, x, y, t0 in self.rows:
            draw_el(canvas, row, x, y, t, t0, 0.4, "wipe", motion)
        if t >= self.t_panel:
            # 进度条：跟着成片进度走（像在播一段演示）
            k = 0.45 if not self.dur else clamp01(t / self.dur)
            x0, y0, sw = self.prog
            ov = Image.new("RGBA", (sw + 40, 40), (0, 0, 0, 0))
            d = ImageDraw.Draw(ov)
            d.line([0, 20, sw, 20], fill=YELLOW + (255,), width=6)
            kx = int(sw * k)
            d.ellipse([kx - 16, 4, kx + 16, 36], fill=WHITE + (255,))
            paste(canvas, ov, x0, y0 - 20)
        for img, x, y, t0 in self.chips:
            draw_el(canvas, img, x, y, t, t0, 0.32, "pop", motion)
        draw_el(canvas, self.title, *self.title_pos, t, self.cue("title_at"), 0.45, "drop", motion)
        for img, x, y, t0 in self.kw:
            draw_el(canvas, img, x, y, t, t0, 0.32, "pop", motion)
        if self.sub_tag is not None:
            op = 1.0
            if self.T is not None and self.dur is not None:
                op = 1 - clamp01((t - (self.t_sub + 2.6)) / 0.4)
            if op > 0.004:
                draw_el(canvas, self.sub_tag, *self.sub_tag_pos, t, self.t_sub, 0.3, "pop", motion, op)
