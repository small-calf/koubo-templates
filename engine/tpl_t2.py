"""T2 暖调纪实风：人物全景。不跳切、留白呼吸；宽银幕黑边、整条慢推、人名条、章节小字、结尾宋体金句。

技法包（锁死）：
  转场节奏  不跳切（保留停顿）/ 留白呼吸（章节之间只换小字）/ 整条慢推 5% / 片尾淡出
  动效文字  宽银幕黑边 / 章节小字 / 人名条 / 细字幕 / 结尾宋体金句
  声音      环境音铺底 / 静默留白（不配音效）

内容模块：
T2 = {
    "name": "你的名字", "role": "你的身份",            # 人名条（固定词，不要求出自文案）
    "name_at": "今天说说我在字幕上踩过的",              # 人名条出现的 cue
    "chapters": [("01", "同音字", "第一种"), ("02", "人名", "第二种"), ("03", "专业词汇", "第三种")],   # 章节小字 (序号, 文字, cue)
    "quote": "一个字都不会错", "quote_at": "你一个字都不会错",     # 结尾金句（宋体）
    "quote_by": "稿子给 AI，字幕就是稿子",               # 金句下面的小字（可省）
}
"""
import numpy as np
from PIL import Image, ImageDraw

import align
import kit
from kit import H, W, ease_out, prog
from tpl_base import Template


def _band(w, h, a=0.62, fy=120, fx=200):
    """一条上下、左右都渐隐的深色带：垫在金句后面，不压暗整幅画面。"""
    y = np.clip(np.minimum(np.arange(h), h - 1 - np.arange(h)) / fy, 0, 1)
    x = np.clip(np.minimum(np.arange(w), w - 1 - np.arange(w)) / fx, 0, 1)
    band = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    band.putalpha(Image.fromarray((np.outer(y, x) ** 1.5 * 255 * a).astype(np.uint8)))
    return band

GREEN = (151, 196, 89)
WHITE = (255, 255, 255)
BAR = 150                      # 上下黑边高度
SUB_Y, SUB_MAX, SUB_W = 1548, 46, 940
CH_XY = (72, BAR // 2)
NAME_XY = (72, 1626)
QUOTE_Y = 1180
BED_DB = -40                   # 环境音铺底电平


class T2(Template):
    KIND = "T2"
    NAME = "暖调纪实风"
    FULL = True

    # ------------------------------------------------------------ 素材
    def _build(self):
        c = self.c
        self.chapters = []
        for num, txt, cue in (c.get("chapters") or []):
            n_img = kit.text_img(num, 30, WHITE + (240,), "sans", "Bold")
            t_img = kit.text_img(txt, 30, WHITE + (190,), "sans", "Regular")
            img = Image.new("RGBA", (14 + 14 + n_img.width + 4 + t_img.width, max(n_img.height, t_img.height)), (0, 0, 0, 0))
            h = img.height
            ImageDraw.Draw(img).rectangle([0, h // 2 - 7, 13, h // 2 + 6], fill=GREEN + (255,))
            img.alpha_composite(n_img, (28, (h - n_img.height) // 2))
            img.alpha_composite(t_img, (28 + n_img.width + 4, (h - t_img.height) // 2))
            self.chapters.append((img, cue))
        self.name_bar = None
        if c.get("name"):
            size = self.fit("人名", c["name"], 46, 700, "sans", "Bold", floor=32)
            sh = (0, 3, (0, 0, 0, 150), 6)
            n_img = kit.text_img(c["name"], size, WHITE, "sans", "Bold", shadow=sh)
            r_img = kit.text_img(c["role"], 30, WHITE + (215,), "sans", "Regular", shadow=sh) if c.get("role") else None
            w = 26 + max(n_img.width, r_img.width if r_img else 0)
            img = Image.new("RGBA", (w, 116), (0, 0, 0, 0))
            ImageDraw.Draw(img).rectangle([0, 12, 5, 104], fill=GREEN + (255,))
            img.alpha_composite(n_img, (26, 0))
            if r_img:
                img.alpha_composite(r_img, (26, 66))
            self.name_bar = img
        self.quote = self.quote_by = None
        if c.get("quote"):
            size = self.fit("金句", c["quote"], 104, 900, "serif", floor=60)
            self.quote = kit.text_img(c["quote"], size, WHITE, "serif", shadow=(0, 4, (0, 0, 0, 130), 8))
            if c.get("quote_by"):
                self.quote_by = kit.text_img(c["quote_by"], 36, WHITE + (205,), "sans", "Light",
                                            shadow=(0, 3, (0, 0, 0, 130), 6))
            self.band = _band(W, 520)

    # ------------------------------------------------------------ 时间
    def _times(self):
        ch = self.chapters
        if self.tl is None:
            self.dur = 1e9
            self.ch_t = [(-1e9, 1e9)] * len(ch)
            self.name_t = (-1e9, 1e9)
            self.quote_t = -1e9
            return
        self.dur = self.tl.out_dur
        self.ch_t = []
        for i, (_, cue) in enumerate(ch):
            t1 = self.t(ch[i + 1][1]) - 0.35 if i + 1 < len(ch) else self.dur
            self.ch_t.append((self.t(cue), t1))
        if self.name_bar is not None:
            t0 = self.t(self.c.get("name_at"))
            t1 = min(t0 + 6.0, self.t(ch[0][1]) - 0.4) if ch else t0 + 6.0
            self.name_t = (t0, max(t1, t0 + 2.0))
        self.quote_t = self.t(self.c.get("quote_at")) if self.quote is not None else None

    # ------------------------------------------------------------ 字幕
    def _bind(self):
        for s in self.subs:
            txt = align.strip_all(s["text"])
            size = kit.fit(txt, SUB_MAX, SUB_W, "sans", "Regular", floor=34)
            if kit.text_w(txt, kit.font(size, "sans", "Regular")) > SUB_W:
                self.warn("字幕「%s」排不下：拆短一点" % txt)
            s["img"] = kit.text_img(txt, size, WHITE + (242,), "sans", "Regular", shadow=(0, 3, (0, 0, 0, 180), 6))
            q = align.strip_all(self.c.get("quote") or "")
            s["hide"] = bool(q and q in txt)             # 金句和字幕是同一句话：只留金句

    def _subs(self, canvas, t, motion):
        for s in self.subs:
            if s.get("hide") or not (s["start"] <= t <= s["end"]):
                continue
            a = min(1.0, (t - s["start"]) / 0.15, (s["end"] - t) / 0.15) if motion else 1.0
            kit.paste(canvas, s["img"], 540 - s["img"].width / 2, SUB_Y - s["img"].height / 2, a)

    # ------------------------------------------------------------ 画面
    def video(self, frame, n, t, motion):
        if motion and self.tl is not None:               # 整条慢推 5%
            frame = kit.punch(frame, 1 + 0.05 * min(1.0, t / self.tl.out_dur), self.o.get("face") or (540, 800))
        return frame.convert("RGBA")

    def _draw(self, canvas, n, t, motion):
        d = ImageDraw.Draw(canvas, "RGBA")
        d.rectangle([0, 0, W, BAR], fill=(0, 0, 0, 255))               # 宽银幕黑边
        d.rectangle([0, H - BAR, W, H], fill=(0, 0, 0, 255))
        for (img, _), (t0, t1) in zip(self.chapters, self.ch_t):       # 章节小字：淡入淡出，不抢画面
            p = prog(t, t0, 0.5) * (1 - prog(t, t1 - 0.4, 0.4)) if motion else 1.0
            if p > 0:
                kit.paste(canvas, img, CH_XY[0], CH_XY[1] - img.height / 2, p)
        if self.name_bar is not None:                                  # 人名条：从左边滑进来
            t0, t1 = self.name_t
            p = prog(t, t0, 0.45) if motion else 1.0
            q = prog(t, t1 - 0.4, 0.4) if motion else 0.0
            if p > 0 and q < 1:
                kit.paste(canvas, self.name_bar, NAME_XY[0] - 40 * (1 - ease_out(p)), NAME_XY[1], p * (1 - q))
        if self.quote is not None:                                      # 结尾金句：字慢慢浮上来，后面垫一条深色带
            p = prog(t, self.quote_t, 0.7) if motion else 1.0
            if p > 0:
                rise = 18 * (1 - ease_out(p))
                kit.paste(canvas, self.band, 0, QUOTE_Y + 20 - self.band.height / 2 + rise, p)
                kit.paint(canvas, [540 - 45, QUOTE_Y - 122 + rise, 540 + 45, QUOTE_Y - 118 + rise], GREEN, p)
                kit.paste(canvas, self.quote, 540 - self.quote.width / 2, QUOTE_Y - self.quote.height / 2 + rise, p)
                if self.quote_by is not None:
                    kit.paste(canvas, self.quote_by, 540 - self.quote_by.width / 2,
                              QUOTE_Y + 132 - self.quote_by.height / 2 + rise, p)
        self._subs(canvas, t, motion)
        if motion and self.tl is not None and t > self.dur - 0.6:      # 片尾淡出
            canvas = kit.tint(canvas, (0, 0, 0), min(1.0, (t - (self.dur - 0.6)) / 0.6))
        return canvas

    def bed(self):
        return BED_DB

    def schedule(self):
        out = [("章节", "章节 %d" % (i + 1), self.t(cue)) for i, (_, cue) in enumerate(self.chapters)]
        if self.name_bar is not None:
            out.append((None, "人名条", self.t(self.c.get("name_at"))))
        if self.quote is not None:
            out.append((None, "金句", self.quote_t))
        return out
