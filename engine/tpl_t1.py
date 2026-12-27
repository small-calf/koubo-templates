"""T1 快剪热浪风：人物全景。跳切 + punch in 放大 + 白闪；逐词弹出字幕、关键词变黄加下划线、关键词处定格配描边大字、头顶贴纸卡 + 马克笔圈。

技法包（锁死）：
  转场节奏  跳切 / punch in 放大 / 白闪 / 关键词定格（停一拍）
  动效文字  逐词弹出字幕 / 白字黑边 / 关键词变黄加下划线 / 定格描边大字 / 头顶贴纸卡 + 马克笔圈 / 左上标签 + 底部进度条（带章节刻度）
  声音      whoosh / pop / impact / BGM ducking

内容模块：
T1 = {
    "tag": "AI 上字幕靠谱吗",                      # 左上角小标签（固定词，不要求出自文案）
    "hook": [("AI一键上字幕", "AI一键上字幕"), ("真的靠谱吗？", "真的靠谱吗")],   # 开场大字报 (文字, cue)，最多 3 行
    "hook_out": "你要真用过就知道",                 # 这句话开头大字报退场（期间不压字幕）
    "kw": ["很大的", "同音字", "人名", "专业词汇", "一个字都不会错"],   # 字幕里变黄加下划线的词（文案原文）
    "freeze": [("同音字", "同音字"), ("人名", "人名"), ("专业词汇", "专业词汇")],   # 定格大字 (文字, cue)，最多 4 个
    "cards": [("同音字", "第一种"), ("人名", "第二种"), ("专业词汇", "第三种")],   # 头顶贴纸卡 (文字, cue)，最多 4 张；讲到下一张时换下一张
}
"""
import math

from PIL import Image, ImageDraw

import align
import kit
from kit import H, W, ease_out, prog
from tpl_base import Template

CORAL = (240, 153, 123)
YELLOW = (255, 214, 64)
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
SUB_Y, SUB_W, SUB_MAX, SUB_MIN = 1452, 1000, 88, 52
HOOK_BOTTOM, HOOK_MAX, HOOK_W = 1500, 118, 960
FREEZE_Y, FREEZE_MAX, FREEZE_W = 1120, 236, 980
TAG_XY = (72, 150)
CARD_Y, CARD_W = 300, 760          # 头顶贴纸卡的中心高度 / 最大宽度
CARD_ROT = (-2.5, 2.0, -2.0, 2.5)
NEAR = 1.13                    # 近景放大倍数
FREEZE_DUR = 0.7               # 定格秒数
JUMP = {"max_gap": 0.20, "keep": 0.08, "head": 0.12, "tail": 0.35}
AFTER = set("的了着呢吧啊嘛哦呀是")
BEFORE = set("我你这他她它那今明如因所但而其就都也还又才不没别要会能可让把被给在从到对为和跟比像按用靠先再最很更已正只每各另")


class T1(Template):
    KIND = "T1"
    NAME = "快剪热浪风"
    FULL = True

    # ------------------------------------------------------------ 素材
    def _build(self):
        c = self.c
        hook = list(c.get("hook") or [])
        if len(hook) > 3:
            self.warn("开场大字报最多 3 行，现在有 %d 行" % len(hook))
        self.hook = []
        y = HOOK_BOTTOM
        for i in range(min(3, len(hook)) - 1, -1, -1):          # 从下往上排，整块底边固定
            txt, cue = hook[i]
            size = self.fit("开场大字", txt, HOOK_MAX, HOOK_W, "sans", "Black", floor=64)
            img = kit.text_img(txt, size, YELLOW if i % 2 else WHITE, "sans", "Black", stroke=10, stroke_fill=BLACK)
            y -= img.height
            self.hook.insert(0, (img, cue, y))
            y -= int(size * 0.06)
        fr = list(c.get("freeze") or [])
        if len(fr) > 4:
            self.warn("定格大字最多 4 个，现在有 %d 个" % len(fr))
        self.freeze = []
        for txt, cue in fr[:4]:
            size = self.fit("定格大字", txt, FREEZE_MAX, FREEZE_W, "sans", "Black", floor=120)
            img = kit.text_img(txt, size, YELLOW, "sans", "Black", stroke=14, stroke_fill=BLACK,
                               shadow=(0, 12, (0, 0, 0, 170), 10))
            self.freeze.append((img, cue))
        self.tag = None
        if c.get("tag"):
            size = self.fit("标签", c["tag"], 38, 700, "sans", "Bold", floor=28)
            self.tag = kit.text_img(c["tag"], size, WHITE, "sans", "Bold", stroke=5, stroke_fill=BLACK)
        cards = list(c.get("cards") or [])
        if len(cards) > 4:
            self.warn("头顶卡片最多 4 张，现在有 %d 张" % len(cards))
        self.cards = []
        for i, (txt, cue) in enumerate(cards[:4]):               # 头顶贴纸卡：白底黑边 + 硬阴影 + 序号色块
            size = self.fit("头顶卡片", txt, 62, CARD_W - 190, "sans", "Black", floor=40)
            t = kit.text_img(txt, size, BLACK, "sans", "Black")
            chip = kit.text_img("%02d" % (i + 1), 34, WHITE, "sans", "Black")
            cw, ch = max(t.width + 170, 330), max(t.height + 60, 124)
            layer = Image.new("RGBA", (cw + 40, ch + 40), (0, 0, 0, 0))
            d = ImageDraw.Draw(layer)
            d.rounded_rectangle([30, 30, 30 + cw, 30 + ch], 24, fill=BLACK + (255,))
            d.rounded_rectangle([20, 20, 20 + cw, 20 + ch], 24, fill=WHITE + (255,), outline=BLACK + (255,), width=7)
            d.rounded_rectangle([44, 20 + ch // 2 - 28, 124, 20 + ch // 2 + 28], 14, fill=CORAL + (255,))
            layer.alpha_composite(chip, (84 - chip.width // 2, 20 + ch // 2 - chip.height // 2))
            tx, ty = 144, 20 + (ch - t.height) // 2
            layer.alpha_composite(t, (tx, ty))
            rot = CARD_ROT[i % len(CARD_ROT)]
            self.cards.append({"img": layer.rotate(rot, expand=True, resample=Image.BICUBIC), "cue": cue, "rot": rot,
                               "size": layer.size, "tw": t.width, "th": t.height, "tx": tx, "ty": ty, "seed": 11 + i})

    # ------------------------------------------------------------ 时间
    def cuts(self):
        return {"jump": JUMP, "holds": [(self.src(cue), FREEZE_DUR) for _, cue in self.freeze]}

    def _times(self):
        self.face = self.o.get("face") or (540, 800)
        self.shots = []                 # (成片开始, 成片结束, 放大倍数, 白闪强度)
        self.holds = []
        self.card_t = [self.t(cd["cue"]) for cd in self.cards] if self.tl is not None else \
            [-1e9] + [1e9] * (len(self.cards) - 1)          # 不管时间（--all）：只看第一张
        if self.tl is None:
            self.shots = [(-1e9, 1e9, NEAR, 0.0)]
            return
        near = True
        segs = self.tl.segs
        for i, s in enumerate(segs):
            if s["kind"] != "play" or (i and segs[i - 1]["kind"] != "play"):
                continue                           # 定格本身不算换镜头
            if i and s["o1"] - s["o0"] < 0.9:      # 太短的镜头不换景别，免得晃
                scale, flash = self.shots[-1][2], 0.0
            else:
                scale, flash = (NEAR, 0.85) if near else (1.0, 0.0)
                near = not near
            self.shots.append((s["o0"], s["o1"], scale, flash))
        self.holds = self.tl.holds()
        self._freeze_at = [(self.src(cue), img) for img, cue in self.freeze]

    def _shot(self, t):
        cur = self.shots[0]
        for s in self.shots:
            if s[0] <= t:
                cur = s
            else:
                break
        return cur

    # ------------------------------------------------------------ 字幕
    def _tokens(self, chars):
        """把一条字幕的字切成"词"：[(下标, 字)] → [[下标, ...], ...]。"""
        cuts = [0]
        for j in range(1, len(chars)):
            i0, c0 = chars[j - 1]
            i1, c1 = chars[j]
            w0, w1 = self.ct.word_of.get(i0, -1), self.ct.word_of.get(i1, -1)
            lat = lambda c: c.isascii() and c.isalnum()
            if (i1 != i0 + 1 or c0 in AFTER or c1 in BEFORE or (w0 != w1 and w0 >= 0 and w1 >= 0)
                    or lat(c0) != lat(c1)):
                cuts.append(j)
        cuts.append(len(chars))
        out = []
        for a, b in zip(cuts, cuts[1:]):
            k = b - a
            m = -(-k // 3)                         # 每段再切成每块不超过 3 个字
            p = a
            for r in range(m):
                sz = k // m + (1 if r < k % m else 0)
                out.append(list(range(p, p + sz)))
                p += sz
        return out

    def _bind(self):
        kws = [k for k in (self.c.get("kw") or []) if k]
        hide0 = self.t(self.hook[0][1]) if self.hook else 1e9
        hide1 = self.t(self.c["hook_out"]) if (self.c.get("hook_out") and self.tl) else 1e9
        for s in self.subs:
            a, b = s["span"]
            s["hide"] = bool(self.hook and hide0 - 0.05 <= s["start"] < hide1 - 0.05)
            chars = [(i, self.user_text[i]) for i in range(a, b)
                     if self.user_text[i] not in align.PUNCT and self.user_text[i] not in align.QUOTES]
            if not chars:
                s["row"] = None
                continue
            hot = set()                                      # 关键词在全文里的下标
            for k in kws:
                p = s["text"].find(k)
                while p >= 0:
                    hot.update(range(a + p, a + p + len(k)))
                    p = s["text"].find(k, p + 1)
            disp = "".join(ch for _, ch in chars)
            size = kit.fit(disp, SUB_MAX, SUB_W, "sans", "Black", floor=SUB_MIN)
            if kit.text_w(disp, kit.font(size, "sans", "Black")) > SUB_W:
                self.warn("字幕「%s」排不下：拆短一点" % disp)
            fills = [YELLOW if i in hot else WHITE for i, _ in chars]
            img, spans, pad = kit.char_row(disp, size, fills, "sans", "Black", stroke=9, stroke_fill=BLACK)
            asc = kit.font(size, "sans", "Black").getmetrics()[0]
            toks = []
            for idxs in self._tokens(chars):
                i0 = chars[idxs[0]][0]
                t0 = self.tl.to_out(self.ct[i0]) if self.tl else 0.0
                tx = "".join(chars[k][1] for k in idxs)
                tf = [YELLOW if chars[k][0] in hot else WHITE for k in idxs]
                timg, _, tpad = kit.char_row(tx, size, tf, "sans", "Black", stroke=9, stroke_fill=BLACK)
                toks.append({"t": t0, "x0": spans[idxs[0]][0], "x1": spans[idxs[-1]][1], "img": timg, "pad": tpad,
                             "kw": any(chars[k][0] in hot for k in idxs)})
            s["row"] = (img, pad, asc, img.width - 2 * pad)
            s["toks"] = toks

    def _subs(self, canvas, t, motion):
        for s in self.subs:
            if s.get("hide") or not s.get("row") or not (s["start"] - 0.02 <= t <= s["end"]):
                continue
            img, pad, asc, cw = s["row"]
            X, Y = 540 - cw / 2 - pad, SUB_Y - img.height / 2
            toks = s["toks"]
            fade = min(1.0, (s["end"] - t) / 0.08) if motion else 1.0
            if not motion or t >= toks[-1]["t"] + 0.15:      # 全部出齐：整行直接贴
                kit.paste(canvas, img, X, Y, fade)
            else:
                for tok in toks:
                    if t < tok["t"]:
                        break
                    p = prog(t, tok["t"], 0.12)
                    if p >= 1:
                        kit.paste(canvas, tok["img"], X + tok["x0"] - tok["pad"], Y, fade)
                    else:                                    # 弹出来：放大到 1.35 倍再落回去
                        im, _ = kit.scaled(tok["img"], 1.35 - 0.35 * ease_out(p))
                        kit.paste(canvas, im, X + (tok["x0"] + tok["x1"]) / 2 - im.width / 2,
                                  Y + img.height / 2 - im.height / 2, p * fade)
            for tok in toks:                                 # 关键词下划线：跟着词画出来
                if tok["kw"] and t >= tok["t"] + 0.04:
                    q = prog(t, tok["t"] + 0.04, 0.22) if motion else 1.0
                    y = Y + pad + asc + 20
                    x0 = X + tok["x0"] + 4
                    kit.paint(canvas, [x0, y, x0 + (tok["x1"] - tok["x0"] - 8) * q, y + 9], YELLOW, fade)

    # ------------------------------------------------------------ 画面
    def video(self, frame, n, t, motion):
        if not motion:
            return frame.convert("RGBA")
        o0, o1, scale, flash = self._shot(t)
        if t < 0.3:                                          # 开场：0.3 秒从宽景推到近景
            scale = 1 + (scale - 1) * ease_out(t / 0.3)
        canvas = kit.punch(frame, scale, self.face).convert("RGBA")   # 定格时画面也原样保留，不变色
        a = 0.0
        if flash and 0 <= t - o0 < 0.14:                     # 切入近景：白闪 4 帧
            a = flash * (1 - (t - o0) / 0.14) ** 2
        for h in self.holds:                                 # 定格结束：白闪切回彩色
            if 0 <= t - h[1] < 0.14:
                a = max(a, 0.9 * (1 - (t - h[1]) / 0.14) ** 2)
        return kit.tint(canvas, WHITE, a)

    def _card(self, canvas, i, t, motion):
        cd = self.cards[i]
        t0 = self.card_t[i]
        t1 = self.card_t[i + 1] if i + 1 < len(self.cards) else 1e9
        if t < t0 or t >= t1:
            return
        img = cd["img"]
        x, y = 540 - img.width / 2, CARD_Y - img.height / 2
        p = prog(t, t0, 0.18) if motion else 1.0
        if p < 1:                                            # 砸下来
            im, (dx, dy) = kit.scaled(img, 1.55 - 0.55 * ease_out(p))
            kit.paste(canvas, im, x + dx, y + dy, min(1.0, p * 2.5))
            return
        kit.paste(canvas, img, x, y)
        q = prog(t, t0 + 0.22, 0.34) if motion else 1.0       # 落定后：马克笔圈住关键词
        if q > 0:
            ring, rm = kit.marker_ring(cd["tw"], cd["th"], YELLOW, width=9, seed=cd["seed"], pad=12, p=q)
            rl = Image.new("RGBA", cd["size"], (0, 0, 0, 0))
            kit.paste(rl, ring, cd["tx"] - rm, cd["ty"] - rm)
            kit.paste(canvas, rl.rotate(cd["rot"], expand=True, resample=Image.BICUBIC), x, y)

    def _draw(self, canvas, n, t, motion):
        if self.tag is not None:
            p = prog(t, 0.15, 0.3) if motion else 1.0
            if p > 0:
                kit.paste(canvas, self.tag, TAG_XY[0] + 24, TAG_XY[1] - self.tag.height / 2, p)
                kit.paint(canvas, [TAG_XY[0], TAG_XY[1] - 24, TAG_XY[0] + 9, TAG_XY[1] + 24], CORAL, p)
        for i in range(len(self.cards)):
            self._card(canvas, i, t, motion)
        if self.hook:
            t_out = self.t(self.c["hook_out"]) if (self.c.get("hook_out") and self.tl) else 1e9
            for img, cue, y in self.hook:
                t0 = self.t(cue)
                if t < t0 or t > t_out + 0.15:
                    continue
                p = prog(t, t0, 0.16) if motion else 1.0
                q = prog(t, t_out, 0.15) if motion else 0.0
                im, (dx, dy) = kit.scaled(img, (1.5 - 0.5 * ease_out(p)) * (1 - 0.25 * q))   # 砸下来
                kit.paste(canvas, im, 540 - im.width / 2 + dx, y + img.height / 2 - im.height / 2 + dy,
                          min(1.0, p * 2) * (1 - q))
        for h in self.holds:                                 # 定格大字
            if not (h[0] <= t < h[1]):
                continue
            img = next((im for at, im in self._freeze_at if abs(at - h[2]) < 1.5 / 30), None)
            if img is None:
                continue
            u = t - h[0]
            s, dx, dy = 1.0, 0.0, 0.0
            if motion and u < 0.16:
                s = 1.6 - 0.6 * ease_out(u / 0.16)
            if motion and u < 0.3:                           # 落定后抖两下
                k = 1 - u / 0.3
                dx, dy = 10 * math.sin(u * 70) * k, 7 * math.cos(u * 55) * k
            im, (ox, oy) = kit.scaled(img, s)
            kit.paste(canvas, im, 540 - img.width / 2 + ox + dx, FREEZE_Y - img.height / 2 + oy + dy)
        self._subs(canvas, t, motion)
        if self.tl is not None:                              # 底部进度条 + 章节刻度
            kit.paint(canvas, [0, H - 8, W, H], WHITE, 0.24)
            kit.paint(canvas, [0, H - 8, W * min(1.0, t / self.tl.out_dur), H], CORAL)
            for t0 in self.card_t:
                if t0 > 0:
                    x = W * t0 / self.tl.out_dur
                    kit.paint(canvas, [x - 2, H - 16, x + 2, H - 8], WHITE, 0.8)

    # ------------------------------------------------------------ 声音
    def sfx(self):
        if self.tl is None:
            return []
        out = [(0.0, "whoosh", -13)]
        out += [(self.t(cue), "impact", -9) for _, cue, _ in self.hook]
        out += [(o0, "whoosh", -15) for o0, _, _, flash in self.shots[1:] if flash]
        for h in self.holds:
            out += [(h[0], "impact", -7), (h[1], "whoosh", -15)]
        out += [(t0, "pop", -17) for t0 in self.card_t if t0 > 0]
        for s in self.subs:                                  # 每条带关键词的字幕响一声 pop
            first = next((tok["t"] for tok in s.get("toks", []) if tok["kw"]), None)
            if first is not None and not s.get("hide"):
                out.append((first, "pop", -19))
        return out

    def schedule(self):
        out = [(None, "标签", 0.15)] if self.tag is not None else []
        out += [("大字报", "大字报 %d" % (i + 1), self.t(cue)) for i, (_, cue, _) in enumerate(self.hook)]
        out += [("定格", "定格 %d" % (i + 1), self.t(cue)) for i, (_, cue) in enumerate(self.freeze)]
        out += [("卡片", "卡片 %d" % (i + 1), self.card_t[i]) for i in range(len(self.cards))]
        return out
