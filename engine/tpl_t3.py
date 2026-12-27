"""T3 极简科技风：小头像讲解画面。深色底 + 蓝色强调；标题 + 数据行（当前行套细线卡片）、头像面板 + 声波、细进度线（带刻度）。

技法包（锁死）：
  转场节奏  硬切（收尾时数据行直接退场）/ 淡入（0.4 秒）/ 低动效（没有弹跳、没有缩放）
  动效文字  标题 + 序号数据行 / 当前行套细线卡片（其余变暗）/ 头像面板 + 声波 / 细进度线（带刻度）
  声音      tick / click

内容模块：
T3 = {
    "kicker": "AI 上字幕 · 避坑",                       # 左上小标（固定词，不要求出自文案）
    "title": "AI 上字幕的坑",                            # 大标题（固定词）
    "lead": {"at": "出错的概率", "text": "出错的概率还是很大"},       # 标题下的一句引子（可省）
    "rows": [                                           # 数据行，最多 4 行；讲到哪行出哪行
        {"at": "第一种", "text": "同音字", "text_at": "同音字", "note": "“登录” → “灯镀”", "note_at": "它给你识别成"},
        {"at": "第二种", "text": "人名", "text_at": "人名", "note": "比较出名的那种人", "note_at": "如果你不是比较出名"},
        {"at": "第三种", "text": "专业词汇", "text_at": "专业词汇", "note": "没法跟你的上下文去判断", "note_at": "AI没法跟你的上下文"},
    ],
    "end": {"at": "你一个字都不会错", "text": "一个字都不会错"},      # 收尾一句话（可省）：出现时数据行退场
}
"""
import math

from PIL import Image, ImageDraw

import kit
from kit import H, W, ease_out, prog
from tpl_base import Template

ACC = (133, 183, 235)
TXT = (236, 241, 247)
MUT = (134, 148, 166)
BG_TOP, BG_BOT = (15, 20, 28), (9, 12, 17)
X0, X1 = 90, 990
KICK_Y, TITLE_Y = 168, 232
ROW_H, ROW_MAX, LEAD_H = 208, 4, 124
END_Y = 760
PANEL = (60, 1410, 1020, 1806)      # 头像面板（左上 x、y，右下 x、y）
AV_D, AV_XY = 300, (90, 1458)
WAVE_X, WAVE_N, WAVE_W, WAVE_GAP = 440, 18, 12, 14


class T3(Template):
    KIND = "T3"
    NAME = "极简科技风"
    FULL = False
    AVATAR_D, AVATAR_POS = AV_D, AV_XY

    # ------------------------------------------------------------ 素材
    def _build(self):
        c = self.c
        bg = Image.new("RGB", (W, H), BG_BOT)
        d = ImageDraw.Draw(bg)
        for y in range(H):
            k = y / (H - 1)
            d.line([0, y, W, y], fill=tuple(int(a + (b - a) * k) for a, b in zip(BG_TOP, BG_BOT)))
        bg = bg.convert("RGBA")
        grid = Image.new("RGBA", (W, H), (255, 255, 255, 0))          # 很淡的网格
        gd = ImageDraw.Draw(grid)
        for x in range(0, W, 120):
            gd.line([x, 0, x, H], fill=(255, 255, 255, 9))
        for y in range(0, H, 120):
            gd.line([0, y, W, y], fill=(255, 255, 255, 9))
        bg.alpha_composite(grid)
        panel = kit.rrect(PANEL[2] - PANEL[0], PANEL[3] - PANEL[1], 28, (255, 255, 255, 10),
                          outline=(255, 255, 255, 34), width=2)       # 头像面板
        bg.alpha_composite(panel, (PANEL[0], PANEL[1]))
        self.bg = bg
        self.kicker = None
        if c.get("kicker"):
            t = kit.text_img(c["kicker"], 30, ACC, "sans", "Medium")
            img = Image.new("RGBA", (30 + t.width, max(40, t.height)), (0, 0, 0, 0))
            ImageDraw.Draw(img).rectangle([0, img.height // 2 - 7, 13, img.height // 2 + 6], fill=ACC + (255,))
            img.alpha_composite(t, (30, (img.height - t.height) // 2))
            self.kicker = img
        self.title = None
        self.div_y = TITLE_Y + 60
        if c.get("title"):
            size = self.fit("标题", c["title"], 88, X1 - X0, "sans", "Bold", floor=56)
            self.title, _, lines = kit.text_block(c["title"], size, TXT, X1 - X0, "sans", "Bold", line_h=1.24)
            self.div_y = TITLE_Y + len(lines) * int(size * 1.24) + 40
        self.lead = None
        if (c.get("lead") or {}).get("text"):
            t = kit.text_img(c["lead"]["text"], self.fit("引子", c["lead"]["text"], 52, X1 - X0 - 40, "sans", "Bold", floor=36),
                             TXT, "sans", "Bold")
            img = Image.new("RGBA", (26 + t.width, max(64, t.height)), (0, 0, 0, 0))
            ImageDraw.Draw(img).rectangle([0, img.height // 2 - 28, 5, img.height // 2 + 27], fill=ACC + (255,))
            img.alpha_composite(t, (26, (img.height - t.height) // 2))
            self.lead = img
        rows = list(c.get("rows") or [])
        if len(rows) > ROW_MAX:
            self.warn("数据行最多 %d 行，现在有 %d 行" % (ROW_MAX, len(rows)))
        self.rows = []
        for i, r in enumerate(rows[:ROW_MAX]):
            num = kit.text_img("%02d" % (i + 1), 40, ACC, "sans", "Medium")
            size = self.fit("第 %d 行" % (i + 1), r["text"], 70, X1 - X0 - 110, "sans", "Bold", floor=44)
            txt = kit.text_img(r["text"], size, TXT, "sans", "Bold")
            note = None
            if r.get("note"):
                ns = self.fit("第 %d 行注释" % (i + 1), r["note"], 38, X1 - X0 - 110, "sans", "Regular", floor=28)
                note = kit.text_img(r["note"], ns, MUT, "sans", "Regular")
            self.rows.append({"num": num, "text": txt, "note": note, "at": r.get("at"),
                              "text_at": r.get("text_at"), "note_at": r.get("note_at")})
        self.end = None
        if (c.get("end") or {}).get("text"):
            e = c["end"]
            size = self.fit("收尾", e["text"], 96, X1 - X0, "sans", "Bold", floor=56)
            self.end = kit.text_img(e["text"], size, TXT, "sans", "Bold")
            self.end_at = e.get("at")
        self.ring_img = kit.ring(AV_D + 20, 4, ACC + (170,), track=ACC + (60,))

    # ------------------------------------------------------------ 时间
    def _times(self):
        self.row_t = []
        for r in self.rows:
            t0 = self.t(r["text_at"] or r["at"])
            self.row_t.append((t0, self.t(r["note_at"]) if r["note_at"] else None))
        self.lead_t = self.t((self.c.get("lead") or {}).get("at")) if self.lead is not None else None
        self.end_t = self.t(self.end_at) if self.end is not None else 1e9
        self.count = [kit.text_img("%02d / %02d" % (i + 1, len(self.rows)), 30, MUT, "sans", "Medium")
                      for i in range(len(self.rows))]
        y0 = self.div_y + 46 + (LEAD_H if self.lead is not None else 0)
        self.row_h = min(ROW_H, (AV_XY[1] - 40 - y0) // max(1, len(self.rows)))
        self.row_card = kit.rrect(X1 - X0 + 56, self.row_h - 22, 22, (255, 255, 255, 13),
                                  outline=ACC + (120,), width=2)        # 当前行的细线卡片

    # ------------------------------------------------------------ 画面
    def draw_avatar(self, canvas, frame, n, t, motion):
        kit.paste(canvas, self.ring_img, AV_XY[0] - 10, AV_XY[1] - 10)
        kit.paste(canvas, self.avatar(frame, AV_D), *AV_XY)

    def _draw(self, canvas, n, t, motion):
        if self.kicker is not None:
            kit.paste(canvas, self.kicker, X0, KICK_Y - self.kicker.height / 2, prog(t, 0.0, 0.4) if motion else 1.0)
        if self.title is not None:
            p = prog(t, 0.1, 0.5) if motion else 1.0
            kit.paste(canvas, self.title, X0 - 6, TITLE_Y - 6 + 12 * (1 - ease_out(p)), p)
        kit.paint(canvas, [X0, self.div_y, X1, self.div_y + 2], (255, 255, 255), 0.1)
        gone = prog(t, self.end_t, 0.35) if motion else (1.0 if self.end is not None else 0.0)   # 收尾：数据行退场
        first = self.row_t[0][0] if self.row_t else 1e9
        cur = -1
        for i, (t0, _) in enumerate(self.row_t):
            if t >= t0:
                cur = i
        y = self.div_y + 46
        if self.lead is not None:                                         # 引子：第一行出现后变暗
            p = prog(t, self.lead_t, 0.4) if motion else 1.0
            op = (1 - 0.58 * (prog(t, first, 0.4) if motion else 0.0)) * (1 - gone)
            if p > 0 and op > 0:
                kit.paste(canvas, self.lead, X0, y + 14 * (1 - ease_out(p)), p * op)
            y += LEAD_H
        row_h = self.row_h
        for i, (r, (t0, tn)) in enumerate(zip(self.rows, self.row_t)):
            nxt = self.row_t[i + 1][0] if i + 1 < len(self.rows) else 1e9
            dim = prog(t, nxt, 0.4) if motion else 0.0                 # 下一行出现后，这一行变暗
            op = (1 - 0.58 * dim) * (1 - gone)
            a = (prog(t, t0, 0.35) if motion else (1.0 if i == cur else 0.0)) * (1 - dim) * (1 - gone)
            if a > 0:                                                   # 当前行：细线卡片 + 左侧强调条
                kit.paste(canvas, self.row_card, X0 - 28, y - 6, a)
                kit.paint(canvas, [X0 - 28, y + 16, X0 - 22, y + row_h - 50], ACC, a)   # 两头收在圆角以内
            if op > 0:
                p = prog(t, t0, 0.4) if motion else 1.0
                rise = 14 * (1 - ease_out(p))
                if p > 0:
                    kit.paste(canvas, r["num"], X0, y + 16 + rise, p * op)
                    kit.paste(canvas, r["text"], X0 + 106, y + rise, p * op)
                    kit.paint(canvas, [X0, y + row_h - 22, X1, y + row_h - 20], (255, 255, 255), 0.1 * op)
                if r["note"] is not None and tn is not None:
                    q = prog(t, tn, 0.4) if motion else 1.0
                    if q > 0:
                        kit.paste(canvas, r["note"], X0 + 106, y + 102 + 8 * (1 - ease_out(q)), q * op)
            y += row_h
        if cur >= 0 and gone < 1:                                      # 右上角：第几行 / 共几行
            kit.paste(canvas, self.count[cur], X1 - self.count[cur].width, KICK_Y - self.count[cur].height / 2,
                      (1 - gone) * (prog(t, self.row_t[cur][0], 0.4) if motion else 1.0))
        if self.end is not None:                                       # 收尾一句话
            p = prog(t, self.end_t + 0.15, 0.5) if motion else 1.0
            if p > 0:
                rise = 14 * (1 - ease_out(p))
                kit.paste(canvas, self.end, 540 - self.end.width / 2, END_Y - self.end.height / 2 + rise, p)
                kit.paint(canvas, [540 - 60, END_Y + 92 + rise, 540 + 60, END_Y + 99 + rise], ACC, p)
        lvl = self.level(n) if motion else 0.5                         # 声波：跟着音量起伏
        cy = AV_XY[1] + AV_D / 2
        for i in range(WAVE_N):
            w = 0.5 + 0.5 * math.sin(n * (0.31 + 0.05 * i) + i * 2.1)
            h = 10 + 120 * lvl * w
            x = WAVE_X + i * (WAVE_W + WAVE_GAP)
            kit.paint(canvas, [x, cy - h / 2, x + WAVE_W, cy + h / 2], ACC, 0.45 + 0.55 * lvl)
        if self.tl is not None:                                         # 细进度线 + 每行一个刻度
            kit.paint(canvas, [0, H - 6, W, H - 2], (255, 255, 255), 0.1)
            kit.paint(canvas, [0, H - 6, W * min(1.0, t / self.tl.out_dur), H - 2], ACC)
            for t0, _ in self.row_t:
                if t0 > 0:
                    x = W * t0 / self.tl.out_dur
                    kit.paint(canvas, [x - 2, H - 16, x + 2, H - 2], (255, 255, 255), 0.45)

    # ------------------------------------------------------------ 声音
    def sfx(self):
        if self.tl is None:
            return []
        out = [(t0, "tick", -17) for t0, _ in self.row_t]
        if self.end is not None:
            out.append((self.end_t + 0.15, "click", -15))
        return out

    def schedule(self):
        out = []
        if self.lead is not None:
            out.append((None, "引子", self.lead_t))
        out += [("数据行", "数据行 %d" % (i + 1), self.row_t[i][0]) for i in range(len(self.rows))]
        if self.end is not None:
            out.append((None, "收尾", self.end_t))
        return out
