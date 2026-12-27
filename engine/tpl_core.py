"""三套口播模板的公共部分：字体 / 文字 / 卡片 / 动效 / 抠图读取 / 人物层（补肩膀 + 描边 + 投影）。

人物层说明
- 抠图 alpha 是 720x1280（RVM 固定尺寸输出），人物颜色直接取原片。
- 原片是近景，肩膀比画面宽：左右各补 PAD 像素，用边缘列的颜色延展，
  轮廓按"肩线继续下斜再转竖直"的曲线补出来，避免模板里出现被画框切掉的竖直边。
- 补肩膀只认肩线（边缘列里从上往下第一段连续 40 行都是深色衣服的位置）：
  手 / 手臂举到画框边缘时不会被延展出去，而是在画框边缘淡出。
- 半身取景只取原片 ROW0..ROW1 行（裁掉胸口印花和偶尔入画的手）；每条视频可以在内容模块里改 ROW0 / ROW1 / PAD。
"""
import math
import subprocess

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage

W, H, FPS = 1080, 1920, 30
MW, MH = 720, 1280            # alpha 尺寸
PAD, PADM = 200, 133          # 左右补边（原片像素 / alpha 像素）
ROW0, ROW1 = 220, 1560        # 半身取景的原片行范围
PADS = 48                     # 人物层四周留给投影的边

def _noto():
    """正文字体：仓库自带 assets/fonts/NotoSansSC-VF.ttf（思源黑体，OFL）；KOUBO_FONT 环境变量可覆盖。"""
    import os
    from pathlib import Path
    for c in (os.environ.get("KOUBO_FONT"),
              str(Path(__file__).resolve().parent.parent / "assets" / "fonts" / "NotoSansSC-VF.ttf"),
              r"C:\Windows\Fonts\NotoSansSC-VF.ttf",
              "/System/Library/Fonts/NotoSansSC-VF.ttf",
              "/usr/share/fonts/opentype/noto/NotoSansCJK-VF.ttc",
              "/usr/share/fonts/truetype/noto/NotoSansCJK-VF.ttc"):
        if c and Path(c).exists():
            return c
    raise SystemExit("找不到思源黑体（Noto Sans SC）：仓库应自带 assets/fonts/NotoSansSC-VF.ttf；"
                     "没有的话用环境变量 KOUBO_FONT 指到一个 .ttf / .ttc 文件")


NOTO = _noto()
INK = (46, 42, 38)
WHITE = (255, 255, 255)
ACCENT = (232, 116, 79)
MUTED = (150, 141, 132)
YELLOW = (255, 206, 92)
PAPER = (255, 253, 248)
CREAM = (247, 244, 239)


# ------------------------------------------------------------------ 缓动
def clamp01(x):
    return max(0.0, min(1.0, x))


def ease_sine(t):
    return 0.5 - 0.5 * math.cos(math.pi * clamp01(t))


def ease_out_cubic(t):
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_out_back(t, s=1.70158):
    t = clamp01(t) - 1
    return t * t * ((s + 1) * t + s) + 1


def lerp(a, b, q):
    return a + (b - a) * q


def bump(p):
    """0 → 1 → 0 的一次起伏，用在"顿一下 / 放大一下"上。"""
    return math.sin(math.pi * clamp01(p))


# ------------------------------------------------------------------ 文字 / 卡片
def font(size, weight="Bold"):
    f = ImageFont.truetype(NOTO, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def text_w(txt, f):
    return ImageDraw.Draw(Image.new("RGBA", (4, 4))).textbbox((0, 0), txt, font=f)[2]


def fit_size(txt, size, max_w, weight="Bold", floor=28):
    """字号从 size 往下收，直到文字宽度不超过 max_w；收到 floor 还超就停在 floor（由调用方报溢出）。"""
    while size > floor and text_w(txt, font(size, weight)) > max_w:
        size -= 2
    return size


def fit_text(txt, size, max_w, weight="Bold", floor=28):
    """同 fit_size，返回 (字号, 排不排得下)。排不下时停在 floor，由调用方报问题。"""
    size = fit_size(txt, size, max_w, weight, floor)
    return size, text_w(txt, font(size, weight)) <= max_w


def text_img(txt, size, fill, weight="Bold", stroke=0, stroke_fill=None, shadow=None, pad=None):
    """一行字。shadow = (dx, dy, rgba, blur)。返回紧贴文字的 RGBA 图。"""
    f = font(size, weight)
    bb = ImageDraw.Draw(Image.new("RGBA", (4, 4))).textbbox((0, 0), txt, font=f, stroke_width=stroke)
    pad = pad if pad is not None else (stroke + (shadow[3] * 2 + max(abs(shadow[0]), abs(shadow[1])) if shadow else 6))
    w, h = bb[2] - bb[0] + pad * 2, bb[3] - bb[1] + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    pos = (pad - bb[0], pad - bb[1])
    if shadow:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).text((pos[0] + shadow[0], pos[1] + shadow[1]), txt, font=f, fill=shadow[2],
                                stroke_width=stroke, stroke_fill=shadow[2])
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(shadow[3])))
    ImageDraw.Draw(img).text(pos, txt, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    return img


def sub_capsule(text, size=54):
    """字幕：深色圆角底条 + 白字（T1 / T3 用）。"""
    f = font(size, "Bold")
    bb = ImageDraw.Draw(Image.new("RGBA", (8, 8))).textbbox((0, 0), text, font=f)
    pad_x, pad_y = 36, 14
    w = bb[2] - bb[0] + pad_x * 2
    h = f.getmetrics()[0] + pad_y * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=INK + (222,))
    d.text((pad_x - bb[0], pad_y), text, font=f, fill=(255, 255, 255, 255))
    return img


def rcard(w, h, radius=36, fill=PAPER, blur=26, alpha=64, dy=12, border=None):
    """圆角卡片 + 软阴影。返回 (img, pad)。"""
    pad = blur * 2 if blur > 0 else 0
    img = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    if blur > 0:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle([pad, pad + dy, pad + w, pad + h + dy], radius,
                                             fill=(30, 24, 18, alpha))
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(blur)))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([pad, pad, pad + w, pad + h], radius, fill=fill)
    if border:
        d.rounded_rectangle([pad, pad, pad + w, pad + h], radius, outline=border, width=2)
    return img, pad


def chip(txt, size, bg, fg, pad_x=30, pad_y=16, radius=None, weight="Bold", shadow=True):
    """胶囊标签。返回 (img, pad)。"""
    f = font(size, weight)
    bb = ImageDraw.Draw(Image.new("RGBA", (4, 4))).textbbox((0, 0), txt, font=f)
    w = bb[2] - bb[0] + pad_x * 2
    h = f.getmetrics()[0] + pad_y * 2
    r = radius if radius is not None else h // 2
    img, pad = rcard(w, h, radius=r, fill=bg, blur=14 if shadow else 0, alpha=46, dy=6)
    ImageDraw.Draw(img).text((pad + pad_x - bb[0], pad + pad_y), txt, font=f, fill=fg)
    return img, pad


def with_opacity(img, op):
    if op >= 0.995:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * op)))
    return out


def paste(target, img, x, y):
    """把 RGBA 图贴到 RGBA 画布上，出界的部分裁掉（人物层会有一截落在画布外）。"""
    x, y = int(round(x)), int(round(y))
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(img.width, target.width - x), min(img.height, target.height - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    if (sx0, sy0, sx1, sy1) != (0, 0, img.width, img.height):
        img = img.crop((sx0, sy0, sx1, sy1))
    target.alpha_composite(img, (max(0, x), max(0, y)))


def apply_wipe(img, p, soft=44):
    if p >= 1:
        return img
    w, h = img.size
    m = Image.new("L", (w, h), 0)
    d = ImageDraw.Draw(m)
    x = w * p
    d.rectangle([0, 0, max(0, int(x - soft)), h], fill=255)
    for i in range(soft):
        xx = int(x - soft + i)
        if 0 <= xx < w:
            d.line([xx, 0, xx, h], fill=int(255 * i / soft))
    out = img.copy()
    out.putalpha(ImageChops.multiply(img.getchannel("A"), m))
    return out


def draw_el(canvas, img, x, y, t, t0, dur=0.32, anim="pop", motion=True, op=1.0):
    """把元素按入场动画贴到 RGBA 画布上；t < t0 不出现。返回是否画了。"""
    if t < t0:
        return False
    p = 1.0 if not motion else clamp01((t - t0) / dur)
    if p <= 0:
        return False
    a = op
    if anim == "pop":
        a = min(a, min(1.0, p * 2.4))
        sc = 0.82 + 0.18 * ease_out_back(p)
        if p < 1:
            nw, nh = max(2, int(img.width * sc)), max(2, int(img.height * sc))
            x += (img.width - nw) / 2
            y += (img.height - nh) / 2
            img = img.resize((nw, nh), Image.LANCZOS)
    elif anim == "fade":
        a = min(a, p)
    elif anim == "slide":
        a = min(a, min(1.0, p * 2.2))
        y += 40 * (1 - ease_out_cubic(p))
    elif anim == "drop":
        a = min(a, min(1.0, p * 3))
        y -= 70 * (1 - ease_out_back(p, 1.2))
    elif anim == "wipe":
        img = apply_wipe(img, p)
    if a <= 0.004:
        return False
    paste(canvas, with_opacity(img, a), x, y)
    return True


def dashed_h(d, y, x0, x1, color, width=4, dash=26, gap=18):
    x = x0
    while x < x1:
        d.line([x, y, min(x + dash, x1), y], fill=color, width=width)
        x += dash + gap


# ------------------------------------------------------------------ 抠图读取
class MatteReader:
    """顺序读 alpha 视频（ffv1 灰度）。只能往前读。"""

    def __init__(self, path):
        self.path = path
        self.proc = None
        self.n = -1
        self.cur = None
        self.ended = False

    def get(self, n):
        if self.proc is None:
            self.proc = subprocess.Popen(
                ["ffmpeg", "-v", "error", "-i", self.path, "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        if n < self.n:
            raise RuntimeError("MatteReader 只能顺序往前读（请求第 %d 帧，已读到 %d）" % (n, self.n))
        while self.n < n:
            buf = self.proc.stdout.read(MW * MH)
            if len(buf) < MW * MH:
                self.ended = True          # 抠图比原片短：保持最后一帧（render.py 会在开跑前先查帧数）
                break
            self.cur = np.frombuffer(buf, np.uint8).reshape(MH, MW)
            self.n += 1
        return self.cur

    def close(self):
        """收掉读抠图的 ffmpeg 进程（提前结束渲染时用，免得它往 stderr 刷 Broken pipe）。"""
        if self.proc is not None:
            self.proc.kill()
            self.proc = None


# ------------------------------------------------------------------ 人物层
def edge_color(col, size=41):
    """肩膀延展用的边缘列颜色（竖直方向平滑过）。col = (行, 1, 3)。"""
    e = np.concatenate([col[8:], np.repeat(col[-1:], 8, axis=0)], axis=0).astype(np.float32)
    return ndimage.uniform_filter1d(e, size=size, axis=0, mode="nearest")


class Person:
    N = 70                       # 从画框边缘往里看多少列（alpha 像素）
    RUN = 40                     # 连续多少行深色才算衣服
    DARK = 95                    # 亮度低于它算衣服
    FEATHER = 70                 # 画框边缘淡出宽度（alpha 像素）
    U_END, S_END = 105.0, 3.2    # 肩线转竖直的位置 / 末端斜率（alpha 像素）
    STROKE_KEEP = 24             # 肩线往上这么多行不淡出：描边贴在这里，淡了接缝处会缺一截
    SEAM_BLEND = 12              # 延展区起点从当帧真实肩顶过渡到平滑值要多少列（alpha 像素）

    def __init__(self):
        self.sm = {}

    def _edge(self, a, lum, side):
        """肩线：返回 (边缘列的肩顶 y, 向外斜率, 每列的肩顶 y)；这一侧没有肩膀返回 None。"""
        ca = a[:, :self.N] if side == "L" else a[:, -self.N:][:, ::-1]
        cl = lum[:, :self.N] if side == "L" else lum[:, -self.N:][:, ::-1]
        dark = ((ca > 0.5) & (cl < self.DARK)).astype(np.int32)
        c = np.cumsum(1 - dark, axis=0)
        ok = (c[self.RUN:] - c[:-self.RUN]) == 0        # 从这一行起连续 RUN 行都是衣服
        has = ok.any(axis=0)
        first = np.where(has, ok.argmax(axis=0), -1)
        if first[0] < 0:
            return None
        xs, ys = np.arange(self.N)[has][:45], first[has][:45]
        if len(xs) < 12:
            return None
        m, _ = np.polyfit(xs, ys, 1)
        y_e, slope = float(first[0]), float(-m)
        prev = self.sm.get(side)
        if prev is not None:
            y_e = prev[0] + 0.35 * (y_e - prev[0])
            slope = prev[1] + 0.35 * (slope - prev[1])
        self.sm[side] = (y_e, slope)
        return y_e, min(0.85, max(0.15, slope)), first

    def complete(self, am, lum):
        """alpha (MH, MW) uint8 -> (补全后的 alpha, 边缘淡出系数)，都是 (MH, MW + 2*PADM) float32。"""
        a = am.astype(np.float32) / 255.0
        # 去掉悬空的小碎块（快速挥手时抠图偶尔会留一小块）：只保留最大的连通块和它周围一圈软边
        lab, n = ndimage.label(a > 0.2)
        if n > 1:
            sizes = ndimage.sum(a > 0.2, lab, index=np.arange(1, n + 1))
            keep = (lab == (1 + int(np.argmax(sizes)))).astype(np.float32)
            a = a * ndimage.maximum_filter(keep, size=9)
        rows = np.arange(MH, dtype=np.float32)[:, None]
        u = np.arange(PADM, dtype=np.float32)[None, :]
        xin = np.arange(self.N, dtype=np.float32)[None, :]
        f = np.ones((MH, MW + 2 * PADM), np.float32)
        parts = []
        for side in ("L", "R"):
            e = self._edge(a, lum, side)
            if e is None:
                ext = np.zeros((MH, PADM), np.float32)
            else:
                y_e, sl, first = e
                b = (self.S_END - sl) / (2 * self.U_END)
                # 接缝处从当帧真实的肩顶位置（first[0]）起，SEAM_BLEND 列内过渡到平滑后的 y_e：
                # 平滑值和当帧差几行的话，接缝上会冒出一个描边小尖角
                top = y_e + sl * u + b * u * u + (float(first[0]) - y_e) * np.clip(1 - u / self.SEAM_BLEND, 0, 1)
                mask = np.clip(rows - top + 0.5, 0, 1)
                col = a[:, :1] if side == "L" else a[:, -1:]
                ext = col * mask
                # 画框边缘淡出：肩膀线以上、贴近画框的前景（手 / 手臂）往外淡出，不留竖直切边。
                # 淡出从肩线往上 STROKE_KEEP 行才开始、再用 STROKE_KEEP 行渐入：描边紧贴肩线，
                # 连它一起淡的话，接缝右边描边缺一截、左边延展区是完整的，交界处就是一个尖角
                cut = np.where(first >= 0, first, y_e).astype(np.float32)
                w = np.clip((cut[None, :] - self.STROKE_KEEP - rows) / self.STROKE_KEEP, 0, 1)
                fade = (1 - w * (1 - np.clip(xin / self.FEATHER, 0, 1))).astype(np.float32)
                if side == "L":
                    f[:, PADM:PADM + self.N] = fade
                else:
                    f[:, PADM + MW - self.N:PADM + MW] = fade[:, ::-1]
            parts.append(ext[:, ::-1] if side == "L" else ext)
        return np.concatenate([parts[0], a, parts[1]], axis=1), f

    def layer(self, frame, am, s, stroke=0.0, fade=0.0, lower_fade=0.0, feather=0.0):
        """返回 (RGBA 图, pad)。图层内容从 (pad, pad) 开始是 (1080+2*PAD)*s x (H-ROW0)*s。

        图层带原片 ROW0 以下的全部行：人物缩到模板位置时，下半身要么被中段色带盖住（T2），
        要么淡出（T3），不会出现"胸口以下突然没了"的跳变。
        fade        半身下沿（ROW1）往上多少像素渐隐
        lower_fade  ROW1 以下的下半身淡出多少（0 = 保留，1 = 完全淡出）；下沿也跟着降到同一档
        feather     图层最下面一截再渐隐多少像素
        """
        lum = np.asarray(frame.resize((MW, MH), Image.BILINEAR), np.float32) @ \
            np.array([0.299, 0.587, 0.114], np.float32)
        a_pad, f_pad = self.complete(am, lum)
        tw_ = int(round((W + 2 * PAD) * s))
        th_ = int(round((H - ROW0) * s))
        r0, r1 = int(round(ROW0 * MH / H)), MH

        def rs(arr):
            im = Image.fromarray((np.clip(arr, 0, 1) * 255 + 0.5).astype(np.uint8)).crop((0, r0, MW + 2 * PADM, r1))
            return np.asarray(im.resize((tw_, th_), Image.BILINEAR), np.float32) / 255.0

        a = np.clip((rs(a_pad) - 0.5) * 1.7 + 0.5, 0, 1)
        f = rs(f_pad)
        rb = int(round((ROW1 - ROW0) * s))            # 半身下沿在图层里的行
        if fade > 0:
            k = int(min(rb, fade))
            if k >= 1:
                lo = 1 - lower_fade
                ramp = np.clip((rb - np.arange(th_, dtype=np.float32)) / k, 0, 1) ** 1.3
                a = a * (lo + (1 - lo) * ramp[:, None])
        elif lower_fade > 0:
            a[rb:] *= (1 - lower_fade)
        if feather > 0:
            kf = int(min(th_, feather))
            if kf >= 1:
                a[th_ - kf:] *= np.clip((th_ - np.arange(th_ - kf, th_, dtype=np.float32)) / kf, 0, 1)[:, None]

        inner_w = int(round(W * s))
        fc = frame.crop((0, ROW0, W, H)).resize((inner_w, th_), Image.LANCZOS)
        col = np.asarray(fc)
        pw_l = (tw_ - inner_w) // 2
        pw_r = tw_ - inner_w - pw_l
        # 延展区：取边缘列往下 8 行的颜色（避开肩线那一圈半透明像素），越往外越暗。
        # 边缘列先在竖直方向做均值滤波：原片最外一列逐行亮度有抖动，直接横向延展会拉出一道道横条纹。
        if pw_l > 0:
            e = edge_color(col[:, :1])
            k = 1 - 0.32 * (np.arange(pw_l, 0, -1, dtype=np.float32) / pw_l) ** 1.5
            ext = np.repeat(e, pw_l, axis=1)
            col = np.concatenate([(ext * k[None, :, None]).astype(np.uint8), col], axis=1)
        if pw_r > 0:
            e = edge_color(col[:, -1:])
            k = 1 - 0.32 * (np.arange(1, pw_r + 1, dtype=np.float32) / pw_r) ** 1.5
            ext = np.repeat(e, pw_r, axis=1)
            col = np.concatenate([col, (ext * k[None, :, None]).astype(np.uint8)], axis=1)
        person = Image.fromarray(np.dstack([col, (a * f * 255 + 0.5).astype(np.uint8)]), "RGBA")

        out = Image.new("RGBA", (tw_ + 2 * PADS, th_ + 2 * PADS), (0, 0, 0, 0))
        sa = None
        if stroke > 0.5:
            dist = ndimage.distance_transform_edt(~(a > 0.33))
            sa = np.clip(stroke - dist + 0.5, 0, 1) * f
        sh_src = sa if sa is not None else a * f
        sh = Image.fromarray((sh_src * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(14))
        sh_rgba = Image.merge("RGBA", [Image.new("L", sh.size, 26), Image.new("L", sh.size, 20),
                                       Image.new("L", sh.size, 14), sh.point(lambda v: int(v * 0.45))])
        lay = Image.new("RGBA", out.size, (0, 0, 0, 0))
        lay.alpha_composite(sh_rgba, (PADS, PADS + 12))
        out = Image.alpha_composite(out, lay)
        if sa is not None:
            st = Image.merge("RGBA", [Image.new("L", (tw_, th_), 255)] * 3 +
                             [Image.fromarray((sa * 255 + 0.5).astype(np.uint8))])
            out.alpha_composite(st, (PADS, PADS))
        out.alpha_composite(person, (PADS, PADS))
        return out, PADS
