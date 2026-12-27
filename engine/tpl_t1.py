"""T1 卡片讲解流：人物（描边）缩在左下角 + 和环境 / 服装搭的底片 + 大圆角卡片讲解。

卡片是主角：占画面上半部大半；人物和整个下半部分都缩小，给卡片让位。
卡片正文最多三行，一行一个重点，讲到哪一行出哪一行；字幕夹在卡片和人物之间。

内容模块里的 T1 = {
    "tag": "模板 01", "title": "卡片讲解流", "badge": "3 行",
    "card_at": "前面叠一张圆角卡片",          # 卡片入场（可省 = 一开场就在）
    "rows": [                                  # 最多 3 行
        {"at": "重点全写在卡片上讲", "text": "重点全写在卡片上"},
        {"at": "这类适合什么", "label": "适合", "chips": [("教程", "教程"), ("步骤", "步骤"), ("干货清单", "干货清单")]},
        {"at": "整个风格就俩字", "label": "风格", "text": "简约", "big": True, "text_at": "简约"},
    ],
    "ghost": {"at": "多了没人看", "text": "再多一行？", "strike_at": "多了没人看"},   # 可省：被划掉的第 4 行
    "nums_at": "卡片上的字别超过三行",          # 可省：行号圆点 + 右上角徽标
}
"""
from PIL import Image, ImageDraw

from tpl_base import TemplateBase
from tpl_core import (ACCENT, INK, MUTED, WHITE, chip, draw_el, font, rcard, text_img, text_w)

CARD_X, CARD_Y, CARD_W, CARD_H = 60, 100, 960, 1050
ROW_TOP, ROW_BOTTOM = 215, 1010     # 卡片正文区（相对卡片顶边）
TXT_X, LAB_X, LAB_GAP = 130, 240, 10  # 没有标签 / 有标签时正文的左边距（相对卡片左边）；标签超过两个字就按实际宽度往右让
MAX_ROWS = 3


def _chip_items(r):
    """chips 的每一项 → (文字, cue)；cue 省略时按行内顺序排在 at 之后。"""
    return [(it[0], it[1]) if isinstance(it, (list, tuple)) else (it, None) for it in r["chips"]]


def _chips_w(items, size):
    f = font(size, "Bold")
    return sum(text_w(t, f) + 68 for t, _ in items) + 18 * (len(items) - 1)


class T1(TemplateBase):
    S, X, Y, STROKE, FADE = 0.50, -100.0, 1250.0, 8.0, 0.0
    SUB_CY = 1235
    DEFAULT = {"tag": "", "title": "", "badge": "", "rows": []}

    def _build(self):
        c = self.c
        cx, cy, cw, ch = CARD_X, CARD_Y, CARD_W, CARD_H
        card, pad = rcard(cw, ch, radius=56, fill=(255, 253, 248, 248), blur=34, alpha=84, dy=18)
        x = 60
        if c.get("tag"):
            tag, tpad = chip(c["tag"], 38, ACCENT + (255,), WHITE, pad_x=24, pad_y=13, shadow=False)
            card.alpha_composite(tag, (pad + x - tpad, pad + 52 - tpad))
            x += tag.width - 2 * tpad + 24
        badge = None
        if c.get("badge"):
            badge, _ = chip(c["badge"], 46, INK + (255,), WHITE, pad_x=26, pad_y=13, shadow=False)
        title = c.get("title", "")
        if title:
            avail = cw - x - 60 - ((badge.width + 24) if badge else 0)
            size = self.fit("卡片标题", title, 62, avail, "Black", floor=40)
            card.alpha_composite(text_img(title, size, INK, "Black"), (pad + x, pad + 52))
        ImageDraw.Draw(card).line([pad + 60, pad + 160, pad + cw - 60, pad + 160], fill=(236, 230, 220, 255), width=3)
        self.card, self.card_pad = card, pad

        rows = [r for r in c.get("rows", []) if r.get("chips") or r.get("text")]
        if len(rows) > MAX_ROWS:
            self.warn("卡片正文 %d 行：只画前三行（卡片上的字别超过三行）" % len(rows))
            rows = rows[:MAX_ROWS]
        items = [("row", r) for r in rows] + ([("ghost", c["ghost"])] if c.get("ghost") else [])
        lab_w = max([text_w(r["label"], font(50, "Bold")) for kind, r in items if kind == "row" and r.get("label")] or [0])
        built = []
        for kind, r in items:
            if kind == "ghost":
                img = text_img(r["text"], 58, (190, 182, 172), "Bold")
                st = Image.new("RGBA", (img.width + 34, 34), (0, 0, 0, 0))
                ImageDraw.Draw(st).line([6, 23, img.width + 24, 10], fill=ACCENT + (255,), width=10)
                built.append({"kind": "ghost", "h": img.height, "img": img, "strike": st, "r": r})
                continue
            lab = text_img(r["label"], 50, MUTED, "Bold") if r.get("label") else None
            x0 = max(LAB_X, TXT_X + lab_w + LAB_GAP) if lab else TXT_X
            avail = cw - x0 - 40
            b = {"kind": "row", "label": lab, "r": r, "x0": x0}
            if r.get("chips"):
                its = _chip_items(r)
                size = 54
                while size > 36 and _chips_w(its, size) > avail:
                    size -= 2
                if _chips_w(its, size) > avail:
                    self.warn("第 %d 行的胶囊排不下：少放一个或缩短" % (len(built) + 1))
                elif size < 54:
                    self.note("第 %d 行的胶囊偏多，字号收到 %d" % (len(built) + 1, size))
                xx, chips = x0, []
                for txt, cue in its:
                    img, _ = chip(txt, size, (243, 238, 230, 255), INK, pad_x=34, pad_y=18, shadow=False)
                    chips.append((img, xx, cue))
                    xx += img.width + 18
                b["chips"], b["h"] = chips, chips[0][0].height
            else:
                big = bool(r.get("big"))
                size = self.fit("第 %d 行" % (len(built) + 1), r["text"], 150 if big else 80, avail,
                                "Black" if big else "Bold", floor=40 if big else 44)
                b["text"] = text_img(r["text"], size, ACCENT if big else INK, "Black" if big else "Bold")
                b["big"], b["h"] = big, b["text"].height
            if lab:
                b["h"] = max(b["h"], lab.height)
            built.append(b)

        # 正文整块在正文区里上下居中，行距均分（行少时不会全挤在顶上）
        n = len(built)
        if n:
            sum_h = sum(b["h"] for b in built)
            area = ROW_BOTTOM - ROW_TOP
            gap = 0 if n == 1 else min(110, max(40, (area - sum_h) / (n - 1)))
            top = ROW_TOP + max(0.0, (area - sum_h - gap * (n - 1)) / 2)
            for b in built:
                b["top"] = top
                top += b["h"] + gap
            for b in built:
                y0 = cy + b["top"]
                mid = y0 + b["h"] / 2
                r = b["r"]
                b["t0"] = self.t(r.get("at"))
                if b["kind"] == "ghost":
                    b["pos"] = (cx + TXT_X, y0 + (b["h"] - b["img"].height) / 2)
                    b["strike_pos"] = (cx + TXT_X - 14, mid - 17)
                    b["t1"] = self.t(r.get("strike_at")) if r.get("strike_at") else b["t0"] + 0.45
                    continue
                if b["label"] is not None:
                    b["label_pos"] = (cx + TXT_X, mid - b["label"].height / 2)
                if "text" in b:
                    b["text_pos"] = (cx + b["x0"], mid - b["text"].height / 2)
                    b["t1"] = self.t(r.get("text_at") or r.get("at"))
                else:
                    b["chips"] = [(img, cx + xx, mid - img.height / 2,
                                   self.t(cue) if cue else b["t0"] + 0.2 * k)
                                  for k, (img, xx, cue) in enumerate(b["chips"])]
        self.rows = built

        self.nums = []
        if c.get("nums_at"):
            for i, b in enumerate(built):
                if b["kind"] != "row":
                    continue
                im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
                d = ImageDraw.Draw(im)
                d.ellipse([2, 2, 62, 62], fill=INK + (255,))
                f = font(38, "Black")
                bb = d.textbbox((0, 0), str(i + 1), font=f)
                d.text((32 - (bb[2] - bb[0]) / 2 - bb[0], 32 - (bb[3] - bb[1]) / 2 - bb[1]),
                       str(i + 1), font=f, fill=WHITE)
                self.nums.append((im, cx + 52, cy + b["top"] + b["h"] / 2 - 32))
        self.t_card = self.t(c.get("card_at"))
        self.t_nums = self.t(c.get("nums_at"))
        self.badge = badge
        self.badge_pos = (cx + cw - 60 - badge.width, cy + 46) if badge else None
        self.t_badge = (self.t_nums + 0.18 * len(self.nums)) if c.get("nums_at") else self.t_card + 0.3

    def schedule(self):
        out = [(None, "卡片", self.t_card)]
        k = 0
        for b in self.rows:
            r = b["r"]
            if b["kind"] == "ghost":
                out.append((None, "划掉的一行 %s" % r["text"], b["t0"]))
                out.append((None, "  划线", b["t1"]))
                continue
            k += 1
            out.append(("卡片正文", "第 %d 行 %s" % (k, r.get("label") or ""), b["t0"]))
            if "text" in b:
                out.append((None, "  %s" % r["text"], b["t1"]))
            for j, (img, x, y, t0) in enumerate(b.get("chips", [])):
                out.append((None, "  胶囊 %d" % (j + 1), t0))
        if self.nums:
            out.append((None, "行号圆点 + 徽标", self.t_nums))
        return out

    def background(self, t=0.0, motion=True):
        return self.plates["p1"]

    def elements(self, canvas, t, motion):
        draw_el(canvas, self.card, CARD_X - self.card_pad, CARD_Y - self.card_pad, t, self.t_card, 0.5, "drop", motion)
        for b in self.rows:
            if b["kind"] == "ghost":
                draw_el(canvas, b["img"], *b["pos"], t, b["t0"], 0.3, "fade", motion)
                draw_el(canvas, b["strike"], *b["strike_pos"], t, b["t1"], 0.3, "wipe", motion)
                continue
            if b["label"] is not None:
                draw_el(canvas, b["label"], *b["label_pos"], t, b["t0"], 0.3, "fade", motion)
            if "text" in b:
                draw_el(canvas, b["text"], *b["text_pos"], t, b["t1"], 0.4 if b["big"] else 0.45,
                        "pop" if b["big"] else "wipe", motion)
            else:
                for img, x, y, t0 in b["chips"]:
                    draw_el(canvas, img, x, y, t, t0, 0.32, "pop", motion)
        for i, (im, x, y) in enumerate(self.nums):
            draw_el(canvas, im, x, y, t, self.t_nums + 0.18 * i, 0.3, "pop", motion)
        if self.badge is not None:
            draw_el(canvas, self.badge, *self.badge_pos, t, self.t_badge, 0.32, "pop", motion)
