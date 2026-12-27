"""T5 手账亲和风：小头像讲解画面。米色点阵纸、站酷快乐体标题 + 龙藏体便签、贴纸 / 便签 / 印章、手绘红圈、整页滑动转场。

技法包（锁死）：
  转场节奏  整页滑动（上一页往左推走）/ 便签弹出 / 印章盖下
  动效文字  站酷快乐体标题 + 波浪线 / 龙藏体便签 + 纸胶带 / 手绘红圈圈住当前便签 / 贴纸 / 印章 / 页码点
  声音      pop / 纸张翻动 / 盖章音

内容模块：
T5 = {
    "kicker": "AI 上字幕的坑",                            # 左上小标（固定词，不要求出自文案）
    "pages": [                                           # 一页一个主题；第一页不写 at（一开场就在）
        {"title": ["AI一键上字幕", "真的靠谱吗？"]},
        {"at": "今天说说我在字幕上踩过的", "title": ["踩过的一些坑"], "notes": [
            {"at": "第一种", "text": "同音字", "color": "y"},
            {"at": "第二种", "text": "人名", "color": "p"},
            {"at": "第三种", "text": "专业词汇", "color": "b"}]},
        {"at": "那如何避免这种问题呢", "title": ["如何避免"], "notes": [
            {"at": "你别让它自己识别", "text": "别让它自己识别", "color": "y"},
            {"at": "你把你的稿子直接丢给它", "text": "把稿子直接丢给它", "color": "p"},
            {"at": "字幕就是你的稿子呀", "text": "字幕就是你的稿子", "color": "b"}],
         "stamp": "不会错", "stamp_at": "你一个字都不会错"},
        {"at": "评论区告诉我", "title": ["评论区告诉我", "你是怎么用AI上字幕的"]},
    ],
}
color：y 黄 / p 粉 / b 蓝 / g 绿。标题最多 3 行，每页便签最多 3 张。
"""
import math

from PIL import Image, ImageDraw

import kit
from kit import H, W, ease_back, ease_io, ease_out, prog
from tpl_base import Template

PAPER = (247, 239, 221)
DOT = (214, 200, 174)
INK = (74, 59, 42)
ACC = (239, 159, 39)
WHITE = (255, 255, 255)
NOTES = {"y": (255, 226, 122), "p": (255, 194, 199), "b": (191, 227, 245), "g": (205, 232, 181)}
STAMP = (226, 84, 44)
KICK_XY = (90, 136)
AV_D, AV_XY = 300, (676, 100)
TITLE_X, TITLE_Y, TITLE_SIZE, TITLE_LH = 90, 480, 100, 126
NOTE_Y0, NOTE_STEP, NOTE_H, NOTE_FONT = 740, 250, 200, 96
NOTE_X = (90, 150, 110)
NOTE_ROT = (-3.0, 2.5, -2.0)
STAMP_X, DOTS_Y = 700, 1700
SLIDE = 0.45


def _star(d, fill, ow=7):
    """星星贴纸：白边 + 颜色。"""
    pts = []
    for i in range(10):
        r = d / 2 if i % 2 == 0 else d / 2 * 0.46
        a = -math.pi / 2 + i * math.pi / 5
        pts.append((d / 2 + ow + r * math.cos(a), d / 2 + ow + r * math.sin(a)))
    img = Image.new("RGBA", (d + ow * 2, d + ow * 2), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.line(pts + [pts[0], pts[1]], fill=WHITE + (255,), width=ow * 2, joint="curve")
    dr.polygon(pts, fill=fill + (255,))
    return img


def _tape(w, h, color, a):
    img = Image.new("RGBA", (w, h), color + (a,))
    dr = ImageDraw.Draw(img)
    for x in (0, w - 1):                                   # 两头剪成锯齿
        for k in range(0, h, 8):
            dr.polygon([(x, k), (x + (5 if x == 0 else -5), k + 4), (x, k + 8)], fill=(0, 0, 0, 0))
    return img


def _stamp(txt, d, color):
    img = Image.new("RGBA", (d, d), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.ellipse([6, 6, d - 7, d - 7], outline=color + (255,), width=10)
    dr.ellipse([26, 26, d - 27, d - 27], outline=color + (255,), width=3)
    t = kit.text_img(txt, kit.fit(txt, 76, d - 96, "hand", floor=40), color, "hand")
    img.alpha_composite(t, ((d - t.width) // 2, (d - t.height) // 2))
    return img


class T5(Template):
    KIND = "T5"
    NAME = "手账亲和风"
    FULL = False

    # ------------------------------------------------------------ 素材
    def _build(self):
        c = self.c
        bg = Image.new("RGB", (W, H), PAPER)
        d = ImageDraw.Draw(bg)
        for y in range(24, H, 48):                          # 点阵纸
            for x in range(24, W, 48):
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=DOT)
        self.bg = bg.convert("RGBA")
        self.kicker = None
        if c.get("kicker"):
            t = kit.text_img(c["kicker"], kit.fit(c["kicker"], 40, 560, "hand", floor=28), WHITE, "hand")
            img = kit.rrect(t.width + 56, 72, 36, ACC + (255,))
            img.alpha_composite(t, (28, (72 - t.height) // 2))
            self.kicker = img.rotate(-3, expand=True, resample=Image.BICUBIC)
        self.av_base, self.av_pad = kit.shadowed(kit.disc(AV_D + 24, WHITE + (255,)), blur=12, alpha=80, dy=8,
                                                 color=(90, 70, 40))
        self.av_tape = _tape(170, 46, ACC, 190).rotate(-8, expand=True, resample=Image.BICUBIC)
        star, spad = kit.shadowed(_star(84, ACC), blur=8, alpha=70, dy=5, color=(90, 70, 40))
        self.star = star.rotate(12, expand=True, resample=Image.BICUBIC)
        self.star_pad = spad
        self.dot_on = kit.disc(20, ACC + (255,))
        self.dot_off = kit.disc(14, (196, 180, 152) + (255,))
        pages = list(c.get("pages") or [])
        if not pages:
            self.warn("pages 是空的：至少要有一页")
        self.pages = []
        for i, pg in enumerate(pages):
            lines = pg.get("title") or []
            if isinstance(lines, str):
                lines = [lines]
            if len(lines) > 3:
                self.warn("第 %d 页标题最多 3 行，现在有 %d 行" % (i + 1, len(lines)))
            lines = lines[:3]
            layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            y = TITLE_Y
            size = TITLE_SIZE
            for ln in lines:                                # 一页标题用同一个字号：取最长的那行
                size = min(size, self.fit("第 %d 页标题" % (i + 1), ln, TITLE_SIZE, 860, "hand", floor=56))
            for ln in lines:
                layer.alpha_composite(kit.text_img(ln, size, INK, "hand"), (TITLE_X - 6, y - 6))
                y += TITLE_LH
            wd = ImageDraw.Draw(layer)                      # 标题下面的波浪线
            for k in range(0, 300, 4):
                yy = y - 34 + 6 * math.sin(k / 300 * math.pi * 6)
                wd.ellipse([TITLE_X + k - 4, yy - 4, TITLE_X + k + 4, yy + 4], fill=ACC + (255,))
            layer.alpha_composite(self.star, (TITLE_X + 330, y - 96))
            bottom = TITLE_Y + len(lines) * TITLE_LH
            y0 = max(NOTE_Y0, bottom + 70)                  # 便签从标题下面开始排
            notes = list(pg.get("notes") or [])
            if len(notes) > 3:
                self.warn("第 %d 页便签最多 3 张，现在有 %d 张" % (i + 1, len(notes)))
            built, rings = [], []
            for j, nt in enumerate(notes[:3]):
                txt = nt["text"]
                col = NOTES.get(nt.get("color", "y"), NOTES["y"])
                size = self.fit("第 %d 页便签 %d" % (i + 1, j + 1), txt, NOTE_FONT, 780, "pen", floor=46)
                t = kit.text_img(txt, size, INK, "pen")
                w, h = min(900, t.width + 88), NOTE_H
                note = kit.rrect(w, h, 10, col + (255,))
                note.alpha_composite(t, ((w - t.width) // 2, (h - t.height) // 2))
                tape = _tape(130, 40, WHITE, 165).rotate(-4, expand=True, resample=Image.BICUBIC)
                note.alpha_composite(tape, ((w - tape.width) // 2, -tape.height // 2 + 8))
                note, pad = kit.shadowed(note, blur=12, alpha=70, dy=8, color=(90, 70, 40))
                rot = NOTE_ROT[j]
                rings.append({"size": note.size, "tw": t.width, "th": t.height,
                              "tx": pad + (w - t.width) // 2, "ty": pad + (h - t.height) // 2,
                              "rot": rot, "seed": 51 + i * 3 + j})
                note = note.rotate(rot, expand=True, resample=Image.BICUBIC)
                built.append((note, NOTE_X[j] - pad, y0 + j * NOTE_STEP - pad, nt.get("at")))
            stamp = None
            if pg.get("stamp"):
                stamp = _stamp(pg["stamp"], 270, STAMP).rotate(-14, expand=True, resample=Image.BICUBIC)
            self.pages.append({"layer": layer, "notes": built, "rings": rings, "stamp": stamp, "at": pg.get("at"),
                               "stamp_at": pg.get("stamp_at"),
                               "stamp_xy": (STAMP_X, y0 + 2 * NOTE_STEP + NOTE_H - 30 if notes else bottom + 120)})

    # ------------------------------------------------------------ 时间
    def _times(self):
        if self.tl is None and len(self.pages) > 1:          # 不管时间（--all）：看元素最多的那一页
            best = max(range(len(self.pages)), key=lambda i: len(self.pages[i]["notes"]) + (self.pages[i]["stamp"] is not None))
            self.pages = self.pages[:best] + self.pages[best + 1:] + [self.pages[best]]
        self.page_t = [self.t(pg["at"]) for pg in self.pages]
        for pg in self.pages:
            pg["note_t"] = [self.t(cue) for _, _, _, cue in pg["notes"]]
            pg["stamp_t"] = self.t(pg["stamp_at"]) if pg["stamp"] is not None else None

    # ------------------------------------------------------------ 画面
    def draw_avatar(self, canvas, frame, n, t, motion):
        pass                                           # 头像贴纸在最上层画

    def _page(self, canvas, k, t, x, motion):
        pg = self.pages[k]
        kit.paste(canvas, pg["layer"], x, 0)
        n = len(pg["notes"])
        for j, ((img, nx, ny, _), t0) in enumerate(zip(pg["notes"], pg["note_t"])):
            if t < t0:
                continue
            p = prog(t, t0, 0.32) if motion else 1.0
            im, (dx, dy) = kit.scaled(img, 0.55 + 0.45 * ease_back(p))        # 弹出来
            kit.paste(canvas, im, x + nx + dx, ny + dy, min(1.0, p * 2.5))
            g = pg["rings"][j]                                                # 手绘红圈：圈住当前便签的关键词
            q = prog(t, t0 + 0.28, 0.36) if motion else 1.0
            if j + 1 < n:
                t1 = pg["note_t"][j + 1]
            else:
                t1 = self.page_t[k + 1] if k + 1 < len(self.pages) else 1e9
            a = (1 - prog(t, t1, 0.3)) if motion else (1.0 if j == n - 1 else 0.0)
            if q > 0 and a > 0:
                ring, rm = kit.marker_ring(g["tw"], g["th"], STAMP, width=7, seed=g["seed"], pad=14, p=q)
                rl = Image.new("RGBA", g["size"], (0, 0, 0, 0))
                kit.paste(rl, ring, g["tx"] - rm, g["ty"] - rm)
                kit.paste(canvas, rl.rotate(g["rot"], expand=True, resample=Image.BICUBIC), x + nx, ny, a)
        if pg["stamp"] is not None and t >= pg["stamp_t"]:
            p = prog(t, pg["stamp_t"], 0.18) if motion else 1.0
            im, (dx, dy) = kit.scaled(pg["stamp"], 1.9 - 0.9 * ease_out(p))   # 盖下来
            kit.paste(canvas, im, x + pg["stamp_xy"][0] + dx, pg["stamp_xy"][1] + dy, 0.55 + 0.45 * p)

    def _draw(self, canvas, n, t, motion):
        k = 0
        for i, t0 in enumerate(self.page_t):
            if t >= t0:
                k = i
        if k > 0 and motion and t < self.page_t[k] + SLIDE:                 # 整页滑动
            e = ease_io((t - self.page_t[k]) / SLIDE)
            self._page(canvas, k - 1, t, -W * e, motion)
            self._page(canvas, k, t, W * (1 - e), motion)
        else:
            self._page(canvas, k, t, 0, motion)
        if self.kicker is not None:
            kit.paste(canvas, self.kicker, *KICK_XY)
        base = self.av_base.copy()                                          # 头像贴纸：白边 + 纸胶带
        base.alpha_composite(self.avatar(self._frame, AV_D), (self.av_pad + 12, self.av_pad + 12))
        base = base.rotate(6, expand=True, resample=Image.BICUBIC)
        cx, cy = AV_XY[0] + AV_D // 2, AV_XY[1] + AV_D // 2
        kit.paste(canvas, base, cx - base.width // 2, cy - base.height // 2)
        kit.paste(canvas, self.av_tape, cx - self.av_tape.width // 2, cy - AV_D // 2 - 40)
        npg = len(self.pages)                                               # 页码点
        for i in range(npg):
            on = i == k
            d = 20 if on else 14
            x = 540 - (npg - 1) * 22 + i * 44
            kit.paste(canvas, self.dot_on if on else self.dot_off, x - d / 2, DOTS_Y - d / 2)

    def render(self, frame, n, t, motion=True):
        self._frame = frame
        return super().render(frame, n, t, motion)

    # ------------------------------------------------------------ 声音
    def sfx(self):
        if self.tl is None:
            return []
        out = [(t0, "paper", -14) for t0 in self.page_t[1:]]
        for pg in self.pages:
            out += [(t0, "pop", -17) for t0 in pg["note_t"]]
            if pg["stamp"] is not None:
                out.append((pg["stamp_t"], "stamp", -9))
        return out

    def schedule(self):
        out = [("页", "第 %d 页" % (i + 1), t0) for i, t0 in enumerate(self.page_t)]
        for i, pg in enumerate(self.pages):
            out += [("第 %d 页便签" % (i + 1), "便签 %d" % (j + 1), t0) for j, t0 in enumerate(pg["note_t"])]
            if pg["stamp"] is not None:
                out.append((None, "印章", pg["stamp_t"]))
        return out
