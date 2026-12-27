"""T4 清爽知识风：小头像讲解画面。亮底 + 青绿强调；章节圆形划像、要点卡片 + 擦除揭示、荧光笔涂重点、打勾、分段进度。

技法包（锁死）：
  转场节奏  圆形划像（每条要点一张章节卡，再缩回成序号圆点）/ 淡入 / 结论条滑入
  动效文字  要点卡片 + 擦除揭示 / 荧光笔涂当前要点 / 打勾（讲完一条勾一条）/ 分段进度 / 序号圆点
  声音      chime / tick / click

内容模块：
T4 = {
    "kicker": "AI 上字幕 · 避坑",                       # 头像旁的小标（固定词，不要求出自文案）
    "title": "AI一键上字幕真的靠谱吗",                    # 大标题
    "lead": {"at": "出错的概率", "text": "出错的概率还是很大"},       # 标题下的一句引子（可省）
    "points": [                                         # 要点，最多 4 条；讲到哪条出哪条
        {"at": "第一种", "text": "同音字", "note": "“登录” → “灯镀”", "note_at": "它给你识别成"},
        {"at": "第二种", "text": "人名", "note": "比较出名的那种人", "note_at": "如果你不是比较出名"},
        {"at": "第三种", "text": "专业词汇", "note": "没法跟你的上下文去判断", "note_at": "AI没法跟你的上下文"},
    ],
    "end": {"at": "把稿子直接丢给它", "text": "把稿子直接丢给它"},      # 结论条（可省）
}
"""
import math

from PIL import Image, ImageDraw

import kit
from kit import H, W, ease_io, ease_out, prog
from tpl_base import Template

ACC = (93, 202, 165)
HL = (158, 230, 203)              # 荧光笔
TXT = (22, 33, 30)
MUT = (104, 120, 115)
DONE = (168, 182, 177)
TRACK = (218, 228, 225)
BG = (245, 248, 247)
WHITE = (255, 255, 255)
X0, X1 = 90, 990
AV_D, AV_XY = 260, (90, 140)
TITLE_Y = 470
PTS_Y, PTS_H, PTS_MAX = 690, 200, 4
BANNER_Y = 1500
SEG_Y = 262
EXPAND, HOLD, SHRINK = 0.42, 0.73, 0.36        # 圆形划像：展开 / 停留 / 缩回
SEG_W, SEG_GAP = 60, 10


class T4(Template):
    KIND = "T4"
    NAME = "清爽知识风"
    FULL = False

    # ------------------------------------------------------------ 素材
    def _build(self):
        c = self.c
        self.bg = Image.new("RGBA", (W, H), BG + (255,))
        self.av_base, self.av_pad = kit.shadowed(kit.disc(AV_D + 16, WHITE + (255,)), blur=14, alpha=55, dy=6,
                                                 color=(20, 40, 34))
        self.av_ring = kit.ring(AV_D + 32, 4, ACC + (255,))
        self.kicker = kit.text_img(c["kicker"], 36, MUT, "sans", "Medium") if c.get("kicker") else None
        self.title = None
        self.title_h = 0
        if c.get("title"):
            size = self.fit("标题", c["title"], 84, X1 - X0, "sans", "Bold", floor=56)
            self.title, _, lines = kit.text_block(c["title"], size, TXT, X1 - X0, "sans", "Bold", line_h=1.24)
            self.title_h = len(lines) * int(size * 1.24)
        self.lead = None
        if (c.get("lead") or {}).get("text"):
            self.lead = kit.text_img(c["lead"]["text"], self.fit("引子", c["lead"]["text"], 42, X1 - X0, "sans", "Regular", floor=32),
                                     MUT, "sans", "Regular")
        pts = list(c.get("points") or [])
        if len(pts) > PTS_MAX:
            self.warn("要点最多 %d 条，现在有 %d 条" % (PTS_MAX, len(pts)))
        self.block_h = min(PTS_H, (BANNER_Y - 40 - PTS_Y) // max(1, len(pts)))
        cw, ch = X1 - X0 + 40, self.block_h - 22
        self.pts = []
        for i, p in enumerate(pts[:PTS_MAX]):
            size = self.fit("要点 %d" % (i + 1), p["text"], 64, X1 - X0 - 100, "sans", "Bold", floor=44)
            num = kit.text_img(str(i + 1), 32, WHITE, "sans", "Bold")

            def row(circle, text):
                img = Image.new("RGBA", (98 + text.width, 96), (0, 0, 0, 0))
                img.alpha_composite(circle, (0, 16))
                img.alpha_composite(text, (98, 8))
                return img

            live_t = kit.text_img(p["text"], size, TXT, "sans", "Bold")
            live = row(kit.disc(64, ACC + (255,)), live_t)
            live.alpha_composite(num, (32 - num.width // 2, 48 - num.height // 2))
            done = row(kit.disc(64, DONE + (255,)), kit.text_img(p["text"], size, DONE, "sans", "Bold"))
            note = None
            if p.get("note"):
                ns = self.fit("要点 %d 注释" % (i + 1), p["note"], 38, X1 - X0 - 100, "sans", "Regular", floor=28)
                note = kit.text_img(p["note"], ns, MUT, "sans", "Regular")
            cs = self.fit("章节卡 %d" % (i + 1), p["text"], 92, 860, "sans", "Bold", floor=56)
            card = Image.new("RGBA", (900, 440), (0, 0, 0, 0))
            big = kit.text_img("%02d" % (i + 1), 230, WHITE, "sans", "Black")
            ct = kit.text_img(p["text"], cs, WHITE, "sans", "Bold")
            card.alpha_composite(big, (450 - big.width // 2, 0))
            card.alpha_composite(ct, (450 - ct.width // 2, 320))
            base, cpad = kit.shadowed(kit.rrect(cw, ch, 22, WHITE + (255,)), blur=16, alpha=45, dy=8,
                                      color=(20, 40, 34))                  # 要点卡片：白底 + 软阴影
            on, _ = kit.shadowed(kit.rrect(cw, ch, 22, WHITE + (255,), outline=ACC + (255,), width=3), blur=16,
                                 alpha=45, dy=8, color=(20, 40, 34))      # 当前这条：加一圈强调色
            self.pts.append({"live": live, "done": done, "note": note, "card": card, "at": p.get("at"),
                             "note_at": p.get("note_at"), "base": base, "on": on, "cpad": cpad,
                             "hl": kit.highlighter(live_t.width + 28, live_t.height * 0.6, HL, seed=31 + i),
                             "tw": live_t.width, "th": live_t.height})
        self.banner = None
        if (c.get("end") or {}).get("text"):
            e = c["end"]
            size = self.fit("结论条", e["text"], 56, 820, "sans", "Bold", floor=40)
            t = kit.text_img(e["text"], size, WHITE, "sans", "Bold")
            img = kit.rrect(X1 - X0, 116, 30, ACC + (255,))
            img.alpha_composite(t, ((img.width - t.width) // 2, (img.height - t.height) // 2))
            self.banner = img

    # ------------------------------------------------------------ 时间
    def _times(self):
        n = len(self.pts)
        self.pt_t = []
        for p in self.pts:
            t0 = self.t(p["at"])
            land = t0 + EXPAND + HOLD + SHRINK - 0.18            # 圆缩回去时，这一行擦出来
            tn = self.t(p["note_at"]) if p["note_at"] else land + 0.5
            self.pt_t.append((t0, land, max(tn, land + 0.1)))
        if self.banner is not None:
            self.end_t = self.t((self.c.get("end") or {}).get("at"))
        else:
            self.end_t = self.tl.out_dur - 1.2 if self.tl else -1e9
        self.lead_t = self.t((self.c.get("lead") or {}).get("at")) if self.lead is not None else None
        self.check_t = [self.pt_t[i + 1][0] if i + 1 < n else self.end_t for i in range(n)]
        self.seg_end = [self.pt_t[i + 1][0] if i + 1 < n else self.end_t for i in range(n)]

    def draw_avatar(self, canvas, frame, n, t, motion):
        pass                                           # 头像在最上层画（盖在圆形划像上面）

    # ------------------------------------------------------------ 画面
    def _draw(self, canvas, n, t, motion):
        if self.title is not None:
            p = prog(t, 0.1, 0.5) if motion else 1.0
            kit.paste(canvas, kit.wipe(self.title, p) if p < 1 else self.title, X0 - 6, TITLE_Y - 6)
        if self.lead is not None:
            p = prog(t, self.lead_t, 0.5) if motion else 1.0
            if p > 0:
                kit.paste(canvas, kit.wipe(self.lead, p) if p < 1 else self.lead, X0 - 6, TITLE_Y + self.title_h + 22)
        d = ImageDraw.Draw(canvas)
        for i, p in enumerate(self.pts):
            t0, land, tn = self.pt_t[i]
            y = PTS_Y + i * self.block_h
            rp = prog(t, land, 0.45) if motion else 1.0                 # 擦除揭示
            if rp <= 0:
                continue
            cp = prog(t, self.check_t[i], 0.3) if motion else 0.0       # 讲完：打勾、变灰
            bx, by = X0 - 20 - p["cpad"], y - 6 - p["cpad"]
            kit.paste(canvas, p["base"], bx, by, min(1.0, rp * 2))      # 要点卡片
            if cp < 1:
                kit.paste(canvas, p["on"], bx, by, (1 - cp) * min(1.0, rp * 2))
            hp = prog(t, land + 0.3, 0.45) if motion else 1.0           # 荧光笔：从左往右涂当前要点
            if hp > 0 and cp < 1:
                hl = p["hl"] if hp >= 1 else kit.highlighter(p["tw"] + 28, p["th"] * 0.6, HL, seed=31 + i, p=hp)
                kit.paste(canvas, hl, X0 + 98 - 14, y + 8 + p["th"] * 0.36, 1 - cp)
            img = kit.wipe(p["live"], rp) if rp < 1 else p["live"]
            kit.paste(canvas, img, X0, y, 1 - cp)
            if cp > 0:
                kit.paste(canvas, p["done"], X0, y, cp)
                kit.paste(canvas, kit.check(40, WHITE, p=cp), X0 + 12, y + 28, min(1.0, cp * 3))
            if p["note"] is not None:
                np_ = prog(t, tn, 0.45) if motion else 1.0
                if np_ > 0:
                    kit.paste(canvas, kit.wipe(p["note"], np_) if np_ < 1 else p["note"], X0 + 92, y + 98)
        if self.tl is not None:                                         # 圆形划像
            for i, p in enumerate(self.pts):
                u = t - self.pt_t[i][0]
                if u < 0 or u >= EXPAND + HOLD + SHRINK:
                    continue
                cx, cy = X0 + 32, PTS_Y + i * self.block_h + 48
                rmax = max(math.hypot(cx - x, cy - y) for x in (0, W) for y in (0, H)) + 20
                if u < EXPAND:
                    r, op = 32 + (rmax - 32) * ease_out(u / EXPAND), prog(u, EXPAND * 0.55, EXPAND * 0.45)
                elif u < EXPAND + HOLD:
                    r, op = rmax, 1.0
                else:
                    r, op = rmax + (32 - rmax) * ease_io((u - EXPAND - HOLD) / SHRINK), 1 - prog(u, EXPAND + HOLD, 0.12)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=ACC + (255,))
                if op > 0:
                    kit.paste(canvas, p["card"], 540 - p["card"].width / 2, 610, op)
        if self.banner is not None:                                     # 结论条：从下面滑上来
            p = prog(t, self.end_t, 0.4) if motion else 1.0
            if p > 0:
                kit.paste(canvas, self.banner, X0, BANNER_Y + 40 * (1 - ease_out(p)), p)
        kit.paste(canvas, self.av_base, AV_XY[0] - 8 - self.av_pad, AV_XY[1] - 8 - self.av_pad)
        kit.paste(canvas, self.avatar(self._frame, AV_D), *AV_XY)
        if motion:                                                      # 说话时头像外圈亮一下
            kit.paste(canvas, self.av_ring, AV_XY[0] - 16, AV_XY[1] - 16, 0.2 + 0.8 * self.level(n))
        if self.kicker is not None:
            kit.paste(canvas, self.kicker, AV_XY[0] + AV_D + 30, AV_XY[1] + AV_D / 2 - self.kicker.height / 2)
        nseg = len(self.pts)                                            # 分段进度
        for i in range(nseg):
            x = X1 - (nseg - i) * (SEG_W + SEG_GAP) + SEG_GAP
            kit.paint(canvas, [x, SEG_Y, x + SEG_W, SEG_Y + 8], TRACK)
            f = prog(t, self.pt_t[i][0], max(0.1, self.seg_end[i] - self.pt_t[i][0])) if motion else 1.0
            if f > 0:
                kit.paint(canvas, [x, SEG_Y, x + SEG_W * f, SEG_Y + 8], ACC)

    def render(self, frame, n, t, motion=True):
        self._frame = frame
        return super().render(frame, n, t, motion)

    # ------------------------------------------------------------ 声音
    def sfx(self):
        if self.tl is None:
            return []
        out = [(t0, "chime", -15) for t0, _, _ in self.pt_t]
        out += [(tn, "tick", -19) for _, _, tn in self.pt_t]
        out += [(tc, "click", -21) for tc in self.check_t]
        if self.banner is not None:
            out.append((self.end_t, "chime", -15))
        return out

    def schedule(self):
        out = []
        if self.lead is not None:
            out.append((None, "引子", self.lead_t))
        out += [("要点", "要点 %d" % (i + 1), self.pt_t[i][0]) for i in range(len(self.pts))]
        if self.banner is not None:
            out.append((None, "结论条", self.end_t))
        return out
