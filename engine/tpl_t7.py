"""T7 对话问答流：字幕变成聊天气泡，问在左、答在右。

不抠图、不做底片、不配音效，只依赖 ffmpeg + Pillow。
画面：原片全屏；每条字幕是一个气泡——问题靠左（白底墨字，带一个「问」的小圆标），回答靠右（橙底白字）；
新气泡从下面冒出来，旧气泡往上顶，超过三条就淡掉；问到下一个问题时清空重来。字幕就是气泡本身，不再另压一行。

内容模块里的 T7 = {
    "q": ["AI一键上字幕，真的靠谱吗？"],      # 哪些字幕是“问”：写 SUB_CUES 里的原话（最多 3 条）
}
"""
from PIL import Image, ImageDraw

from tpl_core import ACCENT, INK, MUTED, PAPER, W, WHITE, clamp01, ease_out_cubic, fit_text, font, paste, rcard, with_opacity

BASE_Y = 1540
GAP = 18
MAX_VISIBLE = 3
BUBBLE_MAXW, BUBBLE_PADX, BUBBLE_PADY, BUBBLE_R = 760, 30, 18, 40
SIZE, SIZE_FLOOR = 52, 40
AVATAR = 76
FADE = 0.15
IN_DUR, SHIFT_DUR = 0.2, 0.25
MAX_Q = 3


class T7:
    S, X, Y, STROKE, FADE = 1.0, 0.0, 0.0, 0.0, 0.0      # 没有人物层：这些只是给 --dump 打印用
    SUB_CY = 0

    def __init__(self, plates=None, T=None, content=None, pose=None, dur=None):
        self.T = T
        self.dur = dur
        self.warnings = []
        self.notes = []
        self.c = dict(content or {})
        self.groups = []
        qs = [q for q in (self.c.get("q") or []) if q]
        if len(qs) > MAX_Q:
            self.warn("q 有 %d 条：只认前 %d 条" % (len(qs), MAX_Q))
        self.qs = qs[:MAX_Q]

    def warn(self, msg):
        self.warnings.append(msg)

    def note(self, msg):
        self.notes.append(msg)

    def _bubble(self, text, is_q):
        size, ok = fit_text(text, SIZE, BUBBLE_MAXW - 2 * BUBBLE_PADX, "Bold", floor=SIZE_FLOOR)
        if not ok:
            self.warn("气泡 %r 排不下：把这条字幕拆短" % text)
        elif size < SIZE:
            self.note("气泡 %r 偏长，字号收到 %d" % (text, size))
        f = font(size, "Bold")
        asc, desc = f.getmetrics()
        w = int(f.getlength(text)) + 2 * BUBBLE_PADX
        h = asc + desc + 2 * BUBBLE_PADY
        img, pad = rcard(w, h, radius=BUBBLE_R, fill=(PAPER if is_q else ACCENT) + (255,), blur=16, alpha=60, dy=8)
        ImageDraw.Draw(img).text((pad + BUBBLE_PADX, pad + BUBBLE_PADY), text, font=f, fill=INK if is_q else WHITE)
        return img, pad, h

    def _avatar(self):
        im = Image.new("RGBA", (AVATAR, AVATAR), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([0, 0, AVATAR - 1, AVATAR - 1], fill=MUTED + (255,))
        f = font(38, "Black")
        bb = d.textbbox((0, 0), "问", font=f)
        d.text(((AVATAR - (bb[2] - bb[0])) / 2 - bb[0], (AVATAR - (bb[3] - bb[1])) / 2 - bb[1]), "问", font=f, fill=WHITE)
        return im

    def bind(self, subs, user_text, ct):
        """每条字幕一个气泡；按“问”分成几组（Setup 建好字幕后调用）。气泡就是字幕，把原字幕行藏掉。"""
        import align
        for s in subs:
            s["hide"] = True
        qset = set(align.strip_punct(q) for q in self.qs)
        seen, groups, cur = set(), [], None
        for s in subs:
            key = align.strip_punct(s["text"])
            is_q = key in qset
            if is_q and key in seen:
                self.warn("问题 %r 在字幕里出现了两次：只把第一次当“问”" % s["text"])
                is_q = False
            if is_q:
                seen.add(key)
            if is_q or cur is None:
                cur = {"t0": s["start"], "t1": 1e9, "bubbles": []}
                groups.append(cur)
            img, pad, h = self._bubble(s["text"], is_q)
            cur["bubbles"].append({"text": s["text"], "t0": s["start"], "img": img, "pad": pad, "h": h + GAP,
                                   "is_q": is_q, "group": len(groups)})
        for a, b in zip(groups, groups[1:]):
            a["t1"] = b["t0"]
        if self.qs and not seen:
            self.warn("q 里的问题在字幕分条里找不到：q 要写 SUB_CUES 里的原话")
        self.groups = groups
        self.avatar = self._avatar()

    def schedule(self):
        return [("第 %d 组" % b["group"], ("问 " if b["is_q"] else "答 ") + b["text"], b["t0"])
                for g in self.groups for b in g["bubbles"]]

    def render(self, frame, am, t, motion, person):
        canvas = frame.convert("RGBA")
        for g in (self.groups if self.T is not None else self.groups[:1]):
            if t < g["t0"] or t >= g["t1"]:
                continue
            gout = clamp01((g["t1"] - t) / FADE) if g["t1"] < 1e8 else 1.0
            bubbles = g["bubbles"]
            if self.T is None:                              # --all 看完整版式：前三条都摆出来
                for i, b in enumerate(bubbles[:MAX_VISIBLE]):
                    shift = sum(o["h"] for o in bubbles[:MAX_VISIBLE][i + 1:])
                    self._draw(canvas, dict(b, t0=-1e9), shift, 1.0, gout, motion, t)
                continue
            for b in bubbles:
                if t < b["t0"]:
                    continue
                later = [o for o in bubbles if o["t0"] > b["t0"]]
                shift = sum((ease_out_cubic(clamp01((t - o["t0"]) / SHIFT_DUR)) if motion else 1.0) * o["h"]
                            for o in later)
                op = 1.0
                if len(later) >= MAX_VISIBLE:                # 被顶出第三条以后：淡掉
                    o = later[MAX_VISIBLE - 1]
                    op = 1.0 - (ease_out_cubic(clamp01((t - o["t0"]) / SHIFT_DUR)) if motion else 1.0)
                self._draw(canvas, b, shift, op, gout, motion, t)
        return canvas

    def _draw(self, canvas, b, shift, op, gout, motion, t):
        p = clamp01((t - b["t0"]) / IN_DUR) if motion else 1.0
        a = min(op, gout) * p
        if a <= 0.004:
            return
        y = BASE_Y - b["h"] + GAP - shift + 30 * (1 - ease_out_cubic(p))
        if b["is_q"]:
            paste(canvas, with_opacity(self.avatar, a), 48, int(y + (b["h"] - GAP - AVATAR) / 2))
            paste(canvas, with_opacity(b["img"], a), 48 + AVATAR + 16 - b["pad"], int(y) - b["pad"])
        else:
            paste(canvas, with_opacity(b["img"], a), W - 48 - (b["img"].width - 2 * b["pad"]) - b["pad"], int(y) - b["pad"])
