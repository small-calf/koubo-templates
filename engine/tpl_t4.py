"""T4 分屏讲解流：上面是原片窗口，下面是纸面要点。

不抠图、不做底片、不配音效，只依赖 ffmpeg + Pillow。
画面：纸白底；上方一个圆角窗口放原片（按脸的位置裁出上半身），字幕压在窗口底部；
下方纸面一段一个要点：小标签 + 大标题 + 最多三行短句，说到哪行出哪行；讲完一段换下一段。

内容模块里的 T4 = {
    "focus_y": 560,                      # 原片里脸中心的 y（像素）：窗口按它裁上半身（可省，默认 560）
    "sections": [                        # 2~6 段，一段一个要点；第一段的 at 可省 = 一开场
        {"at": "今天教你", "label": "技巧", "title": "三个AI剪辑技巧",
         "lines": [("自动抠像", "自动抠像"), ("智能字幕", "智能字幕"), ("一键成片", "一键成片")]},
        {"at": "第一", "title": "自动抠像", "lines": [("人物和背景直接分开", "人物和背景直接分开")]},
    ],
}
"""
from PIL import Image, ImageDraw, ImageFilter

from tpl_core import ACCENT, H, INK, MUTED, PAPER, W, WHITE, chip, clamp01, draw_el, fit_text, text_img

WIN_X, WIN_Y, WIN_W, WIN_H, WIN_R = 40, 64, 1000, 940, 48
SRC_H = int(round(WIN_H * W / WIN_W))          # 窗口对应原片里多高（按宽度等比缩放）
SUB_CY = 938                                   # 字幕压在窗口底部
PANEL_X = 64
LABEL_Y, TITLE_Y, LINE_Y0, LINE_PITCH = 1060, 1128, 1290, 96
TITLE_SIZE, TITLE_MAXW, TITLE_FLOOR = 84, 952, 56
LINE_SIZE, LINE_MAXW, LINE_FLOOR = 56, 880, 40
LABEL_SIZE, COUNT_SIZE = 38, 40
MAX_SECTIONS, MAX_LINES = 6, 3
FOCUS_K = 0.45                                 # 脸落在窗口高度的 45% 处
TXT_PAD = 6                                    # text_img 四周留的边


class T4:
    S, X, Y, STROKE, FADE = 1.0, 0.0, 0.0, 0.0, 0.0      # 没有人物层：这些只是给 --dump 打印用
    SUB_CY = SUB_CY

    def __init__(self, plates=None, T=None, content=None, pose=None, dur=None):
        self.T = T
        self.dur = dur
        self.warnings = []
        self.notes = []
        self.c = dict(content or {})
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
        # 每帧不变的部分先做好：纸面、窗口的投影、窗口的圆角遮罩、行首的小竖条
        self.bg = Image.new("RGBA", (W, H), PAPER + (255,))
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([WIN_X, WIN_Y + 16, WIN_X + WIN_W, WIN_Y + WIN_H + 16], WIN_R,
                                             fill=(30, 24, 18, 80))
        self.bg.alpha_composite(sh.filter(ImageFilter.GaussianBlur(30)))
        ImageDraw.Draw(self.bg).line([PANEL_X, 1046, W - PANEL_X, 1046], fill=(236, 230, 220, 255), width=3)
        self.mask = Image.new("L", (WIN_W, WIN_H), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle([0, 0, WIN_W - 1, WIN_H - 1], WIN_R, fill=255)
        bar = Image.new("RGBA", (8, 40), (0, 0, 0, 0))
        ImageDraw.Draw(bar).rounded_rectangle([0, 0, 7, 39], radius=4, fill=ACCENT + (255,))
        self.bullet = bar

        raw = list(c.get("sections") or [])
        if not raw:
            self.warn("sections 是空的：至少要有一段")
        if len(raw) > MAX_SECTIONS:
            self.warn("sections 有 %d 段：只画前 %d 段" % (len(raw), MAX_SECTIONS))
        secs = []
        for i, s in enumerate(raw[:MAX_SECTIONS]):
            lab = lab_pad = None
            if s.get("label"):
                lab, lab_pad = chip(s["label"], LABEL_SIZE, ACCENT + (255,), WHITE, pad_x=24, pad_y=12, shadow=False)
            title = s.get("title") or ""
            t_img = None
            if not title:
                self.warn("第 %d 段没有 title" % (i + 1))
            else:
                size, ok = fit_text(title, TITLE_SIZE, TITLE_MAXW, "Black", floor=TITLE_FLOOR)
                if not ok:
                    self.warn("第 %d 段标题 %r 排不下：缩短到 12 个字以内" % (i + 1, title))
                elif size < TITLE_SIZE:
                    self.note("第 %d 段标题 %r 偏长，字号收到 %d" % (i + 1, title, size))
                t_img = text_img(title, size, INK, "Black")
            raw_lines = list(s.get("lines") or [])
            if len(raw_lines) > MAX_LINES:
                self.warn("第 %d 段有 %d 行：只画前 %d 行" % (i + 1, len(raw_lines), MAX_LINES))
            lines = []
            for j, ln in enumerate(raw_lines[:MAX_LINES]):
                txt, cue = (ln[0], ln[1]) if isinstance(ln, (list, tuple)) else (ln, None)
                size, ok = fit_text(txt, LINE_SIZE, LINE_MAXW, "Bold", floor=LINE_FLOOR)
                if not ok:
                    self.warn("第 %d 段第 %d 行 %r 排不下：缩短" % (i + 1, j + 1, txt))
                elif size < LINE_SIZE:
                    self.note("第 %d 段第 %d 行 %r 偏长，字号收到 %d" % (i + 1, j + 1, txt, size))
                lines.append({"text": txt, "img": text_img(txt, size, INK, "Bold"), "t0": self.t(cue or txt)})
            secs.append({"title": title, "t0": self.t(s.get("at")), "label": lab, "label_pad": lab_pad,
                         "title_img": t_img, "lines": lines, "t1": 1e9})
        for a, b in zip(secs, secs[1:]):
            a["t1"] = b["t0"]
        if self.T is None:                              # --all 看完整版式：第一段不消失
            for s in secs:
                s["t1"] = 1e9
        if self.T is not None:
            for k, (a, b) in enumerate(zip(secs, secs[1:])):
                if b["t0"] <= a["t0"] + 0.3:
                    self.warn("第 %d 段和第 %d 段的时间对不上（at 要按口播顺序写）" % (k + 1, k + 2))
            for i, s in enumerate(secs):
                for j, ln in enumerate(s["lines"]):
                    if ln["t0"] >= s["t1"]:
                        self.warn("第 %d 段第 %d 行 %r 的 cue 在这一段结束之后：cue 短语要写在这一段的话里"
                                  % (i + 1, j + 1, ln["text"]))
        self.secs = secs
        self.counts = [text_img("%02d / %02d" % (i + 1, len(secs)), COUNT_SIZE, MUTED, "Bold") for i in range(len(secs))]
        fy = c.get("focus_y", 560)
        self.crop_top = int(min(max(fy - FOCUS_K * SRC_H, 0), H - SRC_H))

    def schedule(self):
        out = []
        for i, s in enumerate(self.secs):
            g = "第 %d 段" % (i + 1)
            out.append((g, s["title"], s["t0"]))
            for ln in s["lines"]:
                out.append((g, "  " + ln["text"], ln["t0"]))
        return out

    def render(self, frame, am, t, motion, person):
        canvas = self.bg.copy()
        win = frame.crop((0, self.crop_top, W, self.crop_top + SRC_H)).resize((WIN_W, WIN_H), Image.LANCZOS)
        canvas.paste(win, (WIN_X, WIN_Y), self.mask)
        secs = self.secs if self.T is not None else self.secs[:1]      # --all 看完整版式：只显示第一段
        for i, s in enumerate(secs):
            if t < s["t0"] or t > s["t1"] + 0.25:
                continue
            op = clamp01((s["t1"] - t) / 0.25)
            if s["label"] is not None:
                draw_el(canvas, s["label"], PANEL_X - s["label_pad"], LABEL_Y - s["label_pad"], t, s["t0"], 0.3,
                        "pop", motion, op=op)
            if s["title_img"] is not None:
                draw_el(canvas, s["title_img"], PANEL_X - TXT_PAD, TITLE_Y - TXT_PAD, t, s["t0"] + 0.08, 0.4,
                        "slide", motion, op=op)
            cnt = self.counts[i]
            draw_el(canvas, cnt, W - PANEL_X - cnt.width + TXT_PAD, LABEL_Y - TXT_PAD, t, s["t0"], 0.3, "fade",
                    motion, op=op)
            for j, ln in enumerate(s["lines"]):
                cy = LINE_Y0 + j * LINE_PITCH + 34
                draw_el(canvas, self.bullet, PANEL_X, cy - 20, t, ln["t0"], 0.3, "pop", motion, op=op)
                draw_el(canvas, ln["img"], PANEL_X + 30 - TXT_PAD, cy - ln["img"].height // 2, t, ln["t0"], 0.35,
                        "wipe", motion, op=op)
        return canvas
