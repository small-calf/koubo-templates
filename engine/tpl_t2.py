"""T2 重点轰炸流：上中下三段。人物（描边）在上，大字幕在中间，下面留白放讲解动画。

内容模块里的 T2 = {
    "kw": [("上中下", "L", 0, "y"), ("加描边", "L", 1, "w"), ("配背景", "R", 0, "w"), ("关键字", "R", 1, "y")],
                                            # (文字, 侧 L/R, 档位 0/1, 颜色 y 黄 / w 白)；每侧最多两个
    "kw_at": "头顶两边放",
    "blank": "留白", "blank_at": "下面留白",
    "anim": "讲解动画", "anim_at": "放讲解动画",
    "items": [                                  # 下面的讲解动画：卡片两列排，胶囊独占一行；最多两行
        {"at": "这套适合观点输出", "kind": "card", "icon": "bubble", "text": "观点输出"},
        {"at": "对错对比", "kind": "card", "icon": "vs", "text": "对错对比"},
        {"at": "一句话戳人的那种内容", "kind": "chip", "text": "一句话戳人"},
    ],
    "pulse_at": "是全片最大的",                  # 可省：中间大字幕放大一下
    "slam_at": "就得砸在这儿",                   # 可省：中间大字幕砸下来
}
"""
from PIL import Image, ImageDraw

from tpl_base import TemplateBase
from tpl_core import (ACCENT, CREAM, H, INK, W, WHITE, YELLOW, chip, dashed_h, draw_el, font, rcard)

BLANK_BOX = (70, 1196, 1010, 1640)       # 留白框
BLANK_CROP = (30, 1150, 1050, 1690)      # 留白框这一层只留这一块，逐帧合成更省
ITEM_Y, ITEM_ROW, ITEM_COLS = 1240, 190, (100, 560)
KW_Y = (226, 398)                        # 关键字两个档位
MAX_ITEM_ROWS = 2


class T2(TemplateBase):
    ZONES = [(0, 800), (800, 1150), (1150, 1920)]
    S, X, Y, STROKE, FADE = 0.6, 96.0, 56.0, 9.0, 0.0
    SUB_CY = 975
    TOP_A, TOP_B = (46, 84, 73), (27, 54, 47)
    MID = (17, 36, 31)
    DEFAULT = {"kw": [], "blank": "留白", "anim": "讲解动画", "items": []}

    def _vcard(self, txt, icon):
        im, p = rcard(420, 160, radius=32, fill=(255, 255, 255, 255), blur=20, alpha=50, dy=10)
        d = ImageDraw.Draw(im)
        tx = p + 150
        if icon == "bubble":
            d.rounded_rectangle([p + 40, p + 42, p + 112, p + 96], 16, fill=ACCENT + (255,))
            d.polygon([(p + 58, p + 94), (p + 84, p + 94), (p + 62, p + 118)], fill=ACCENT + (255,))
        elif icon == "vs":
            d.ellipse([p + 34, p + 44, p + 78, p + 88], fill=(72, 160, 110, 255))
            d.line([p + 45, p + 67, p + 54, p + 77, p + 69, p + 56], fill=WHITE, width=6, joint="curve")
            d.ellipse([p + 84, p + 76, p + 128, p + 120], fill=(214, 84, 70, 255))
            d.line([p + 96, p + 88, p + 116, p + 108], fill=WHITE, width=6)
            d.line([p + 116, p + 88, p + 96, p + 108], fill=WHITE, width=6)
        else:
            tx = p + 44
        size = self.fit("讲解卡片", txt, 54, 420 - (tx - p) - 24, "Bold", floor=36)
        d.text((tx, p + 44), txt, font=font(size, "Bold"), fill=INK)
        return im, p

    def _build(self):
        c = self.c
        z = Image.new("RGB", (W, H), CREAM)
        d = ImageDraw.Draw(z)
        y1 = self.ZONES[0][1]
        for y in range(y1):
            k = y / (y1 - 1)
            d.line([0, y, W, y], fill=tuple(int(a + (b - a) * k) for a, b in zip(self.TOP_A, self.TOP_B)))
        d.rectangle([0, self.ZONES[1][0], W, self.ZONES[1][1]], fill=self.MID)
        top = self.plates.get("p2")
        if top is not None:
            z.paste(top.convert("RGB"), (0, 0))
        self.bg = z
        self.mid_band = Image.new("RGBA", (W, self.ZONES[1][1] - self.ZONES[1][0]), self.MID + (255,))

        self.kw = []
        used = set()
        t_kw = self.t(c.get("kw_at"))
        for i, (txt, side, slot, kind) in enumerate(c.get("kw", [])):
            side, slot = str(side).upper(), int(slot)
            if (side, slot) in used:
                self.warn("关键字 %r 和别的关键字占了同一个位置（%s 侧第 %d 档）" % (txt, side, slot + 1))
            used.add((side, slot))
            bg, fg = (YELLOW + (255,), INK) if kind == "y" else (WHITE + (255,), INK)
            # 关键字只放得下人物头部两侧的空位（280 px，约 5 个字）：再长就压到头上了
            size = self.fit("关键字", txt, 46, 280, "Bold", floor=38)
            img, p = chip(txt, size, bg, fg, pad_x=26, pad_y=14)
            img = img.rotate(-3 if side == "L" else 3, expand=True, resample=Image.BICUBIC)
            x = 60 - p if side == "L" else 940 - (img.width - p)
            self.kw.append((img, x, KW_Y[slot] - p, t_kw + 0.32 * i))

        # 下面：留白框 + 讲解动画
        x0, y0, x1, y1b = BLANK_BOX
        bx0, by0, bx1, by1 = BLANK_CROP
        blank = Image.new("RGBA", (bx1 - bx0, by1 - by0), (0, 0, 0, 0))
        bd = ImageDraw.Draw(blank)
        col = (208, 200, 188, 255)
        dashed_h(bd, y0 - by0, x0 - bx0, x1 - bx0, col, 3, 18, 14)
        dashed_h(bd, y1b - by0, x0 - bx0, x1 - bx0, col, 3, 18, 14)
        for xx in (x0 - bx0, x1 - bx0):
            yy = y0 - by0
            while yy < y1b - by0:
                bd.line([xx, yy, xx, min(yy + 18, y1b - by0)], fill=col, width=3)
                yy += 32
        self.blank, self.blank_pos = blank, (bx0, by0)
        # 左上角的标签：框里有讲解动画时，"留白"两个字和内容矛盾——内容模块没显式给 blank 就不画
        self.blank_tag = None
        if not (c.get("items") and "blank" not in self.given):
            tg, _ = chip(c["blank"], 30, ACCENT + (255,), WHITE, pad_x=18, pad_y=9, shadow=False)
            self.blank_tag = (tg, x0 + 24, y0 - tg.height // 2)      # (图, x, y)：和 draw_el 的参数顺序一致
        ag, ap = chip("    " + c["anim"], 30, INK + (255,), WHITE, pad_x=18, pad_y=9, shadow=False)
        tri = Image.new("RGBA", (22, 26), (0, 0, 0, 0))
        ImageDraw.Draw(tri).polygon([(3, 3), (3, 23), (20, 13)], fill=WHITE + (255,))
        ag.alpha_composite(tri, (ap + 14, ap + (ag.height - 2 * ap - 26) // 2))
        self.anim_tag, self.anim_tag_pos = ag, (x1 - 24 - ag.width, y0 - ag.height // 2)

        self.items = []
        col_i, row = 0, 0
        for it in c.get("items", []):
            t0 = self.t(it.get("at"))
            if it.get("kind") == "chip":
                if col_i:
                    row, col_i = row + 1, 0
                size = self.fit("讲解胶囊", it["text"], 60, 880, "Bold", floor=40)
                img, p = chip(it["text"], size, ACCENT + (255,), WHITE, pad_x=46, pad_y=20)
                self.items.append((img, 540 - (img.width - 2 * p) // 2 - p, ITEM_Y + row * ITEM_ROW + 50 - p,
                                   t0, "pop", 0.35))
                row, col_i = row + 1, 0
            else:
                img, p = self._vcard(it["text"], it.get("icon", "bubble"))
                self.items.append((img, ITEM_COLS[col_i] - p, ITEM_Y + row * ITEM_ROW - p, t0, "slide", 0.35))
                col_i += 1
                if col_i == 2:
                    row, col_i = row + 1, 0
        rows_used = row + (1 if col_i else 0)
        if rows_used > MAX_ITEM_ROWS:
            self.warn("下面的讲解动画排了 %d 行，超过留白框（最多 %d 行）" % (rows_used, MAX_ITEM_ROWS))

    def schedule(self):
        out = [("关键字", "关键字 %d" % (i + 1), t0) for i, (img, x, y, t0) in enumerate(self.kw)]
        out.append((None, "留白框", self.cue("blank_at")))
        out.append((None, "讲解动画标签", self.cue("anim_at")))
        for i, (img, x, y, t0, anim, dur) in enumerate(self.items):
            out.append(("讲解动画", "讲解动画 %d" % (i + 1), t0))
        return out

    def elements(self, canvas, t, motion):
        canvas.alpha_composite(self.mid_band, (0, self.ZONES[1][0]))
        for img, x, y, t0 in self.kw:
            draw_el(canvas, img, x, y, t, t0, 0.32, "pop", motion)
        draw_el(canvas, self.blank, *self.blank_pos, t, self.cue("blank_at"), 0.4, "fade", motion)
        if self.blank_tag:
            draw_el(canvas, *self.blank_tag, t, self.cue("blank_at"), 0.4, "fade", motion)
        draw_el(canvas, self.anim_tag, *self.anim_tag_pos, t, self.cue("anim_at"), 0.3, "pop", motion)
        for img, x, y, t0, anim, dur in self.items:
            draw_el(canvas, img, x, y, t, t0, dur, anim, motion)
