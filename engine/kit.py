"""绘图工具箱：字体、文字图、卡片、贴纸、进度环、缓动、推近。只依赖 Pillow + numpy。"""
import math
import random
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = ROOT / "assets" / "fonts"
FONT_FILES = {
    "sans": "NotoSansSC-VF.ttf",          # 思源黑体，可变字重（Thin / Light / Regular / Medium / Bold / Black）
    "hand": "ZCOOLKuaiLe-Regular.ttf",    # 站酷快乐体：圆润、可爱
    "pen": "LongCang-Regular.ttf",        # 龙藏体：手写
    "serif": "ZCOOLXiaoWei-Regular.ttf",  # 站酷小薇体：宋体味
}
NO_HEAD = set("，。！？；：、”）》,.!?;:)")


# ------------------------------------------------------------------ 缓动
def clamp01(x):
    return 0.0 if x < 0 else 1.0 if x > 1 else x


def prog(t, t0, dur):
    """t0 开始、持续 dur 的动画进度（0~1）。"""
    if dur <= 0:
        return 1.0 if t >= t0 else 0.0
    return clamp01((t - t0) / dur)


def ease_out(p):
    return 1 - (1 - p) ** 3


def ease_io(p):
    return p * p * (3 - 2 * p)


def ease_back(p, s=1.70158):
    p -= 1
    return p * p * ((s + 1) * p + s) + 1


def bump(p):
    """0 → 1 → 0 的一次起伏。"""
    return math.sin(math.pi * clamp01(p))


# ------------------------------------------------------------------ 字体与文字
@lru_cache(maxsize=512)
def font(size, face="sans", weight="Bold"):
    f = ImageFont.truetype(str(FONT_DIR / FONT_FILES[face]), int(size))
    if face == "sans":
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
    return f


_MEASURE = ImageDraw.Draw(Image.new("L", (8, 8)))


def text_w(txt, f):
    return _MEASURE.textbbox((0, 0), txt, font=f)[2]


def fit(txt, size, max_w, face="sans", weight="Bold", floor=24):
    """字号从 size 往下收，直到文字宽度不超过 max_w。"""
    while size > floor and text_w(txt, font(size, face, weight)) > max_w:
        size -= 2
    return size


def wrap(txt, f, max_w, no_head=NO_HEAD):
    """按字宽折行；标点不放行首。"""
    lines, cur = [], ""
    for ch in txt:
        if cur and f.getlength(cur + ch) > max_w and ch not in no_head:
            lines.append(cur)
            cur = ch
        else:
            cur += ch
    if cur:
        lines.append(cur)
    return lines


def _pad(stroke=0, shadow=None):
    return stroke + (shadow[3] * 2 + max(abs(shadow[0]), abs(shadow[1])) if shadow else 6)


def text_img(txt, size, fill, face="sans", weight="Bold", stroke=0, stroke_fill=None, shadow=None):
    """一行字，返回紧贴文字的 RGBA 图。shadow = (dx, dy, rgba, blur)。"""
    f = font(size, face, weight)
    bb = _MEASURE.textbbox((0, 0), txt, font=f, stroke_width=stroke)
    pad = _pad(stroke, shadow)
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


def char_row(txt, size, fills, face="sans", weight="Bold", stroke=0, stroke_fill=None):
    """一行字，逐字上色。返回 (图, [(x0, x1), ...] 每个字左右边, pad)。"""
    f = font(size, face, weight)
    asc, desc = f.getmetrics()
    pad = _pad(stroke)
    spans, x = [], 0.0
    for ch in txt:
        w = f.getlength(ch)
        spans.append((x, x + w))
        x += w
    img = Image.new("RGBA", (int(math.ceil(x)) + pad * 2, asc + desc + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if stroke:                                  # 先整行描边，再整行填色：逐字描边会盖住相邻字的笔画
        for ch, (x0, _) in zip(txt, spans):
            d.text((pad + x0, pad), ch, font=f, fill=stroke_fill, stroke_width=stroke, stroke_fill=stroke_fill)
    for ch, (x0, _), fill in zip(txt, spans, fills):
        d.text((pad + x0, pad), ch, font=f, fill=fill)
    return img, [(a + pad, b + pad) for a, b in spans], pad


def text_block(txt, size, fill, max_w, face="sans", weight="Bold", line_h=1.3, align="left",
               stroke=0, stroke_fill=None, shadow=None):
    """多行文字块（自动折行）。返回 (图, pad, 行列表)。"""
    f = font(size, face, weight)
    lines = wrap(txt, f, max_w)
    asc, desc = f.getmetrics()
    lh = int(size * line_h)
    pad = _pad(stroke, shadow)
    widths = [f.getlength(ln) for ln in lines] or [0]
    img = Image.new("RGBA", (int(math.ceil(max(widths))) + pad * 2, lh * len(lines) + pad * 2), (0, 0, 0, 0))
    if shadow:
        sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ds = ImageDraw.Draw(sh)
        for i, ln in enumerate(lines):
            x = pad + (0 if align == "left" else (max(widths) - widths[i]) / 2)
            ds.text((x + shadow[0], pad + i * lh + (lh - asc - desc) / 2 + shadow[1]), ln, font=f, fill=shadow[2],
                    stroke_width=stroke, stroke_fill=shadow[2])
        img = Image.alpha_composite(img, sh.filter(ImageFilter.GaussianBlur(shadow[3])))
    d = ImageDraw.Draw(img)
    for i, ln in enumerate(lines):
        x = pad + (0 if align == "left" else (max(widths) - widths[i]) / 2)
        d.text((x, pad + i * lh + (lh - asc - desc) / 2), ln, font=f, fill=fill,
               stroke_width=stroke, stroke_fill=stroke_fill)
    return img, pad, lines


# ------------------------------------------------------------------ 形状
def rrect(w, h, r, fill, outline=None, width=0):
    img = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, int(w) - 1, int(h) - 1], r, fill=fill, outline=outline, width=width)
    return img


def disc(d, fill, outline=None, width=0):
    img = Image.new("RGBA", (int(d), int(d)), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([0, 0, int(d) - 1, int(d) - 1], fill=fill, outline=outline, width=width)
    return img


def shadowed(img, blur=18, alpha=60, dy=10, color=(20, 16, 12)):
    """给 RGBA 图加软阴影，返回 (新图, pad)。"""
    pad = blur * 2
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, color + (0,))
    sh.putalpha(img.getchannel("A").point(lambda v: int(v * alpha / 255)))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)), (pad, pad + dy))
    out.alpha_composite(img, (pad, pad))
    return out, pad


def ring(d, thick, color, progress=1.0, track=None):
    """进度环：从 12 点方向顺时针画到 progress。"""
    img = Image.new("RGBA", (int(d), int(d)), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    box = [thick / 2, thick / 2, d - 1 - thick / 2, d - 1 - thick / 2]
    if track:
        dr.arc(box, 0, 360, fill=track, width=thick)
    if progress > 0.001:
        dr.arc(box, -90, -90 + 360 * min(1.0, progress), fill=color, width=thick)
    return img


def check(d, color, width=None, p=1.0):
    """对勾；p 是画到哪一步（0~1）。"""
    width = int(width) if width else max(3, int(d // 9))
    img = Image.new("RGBA", (int(d), int(d)), (0, 0, 0, 0))
    if p <= 0:
        return img
    pts = [(d * 0.22, d * 0.53), (d * 0.43, d * 0.73), (d * 0.78, d * 0.30)]
    l1 = math.dist(pts[0], pts[1])
    l2 = math.dist(pts[1], pts[2])
    want = (l1 + l2) * clamp01(p)
    path = [pts[0]]
    if want <= l1:
        k = want / l1
        path.append((pts[0][0] + (pts[1][0] - pts[0][0]) * k, pts[0][1] + (pts[1][1] - pts[0][1]) * k))
    else:
        path.append(pts[1])
        k = (want - l1) / l2
        path.append((pts[1][0] + (pts[2][0] - pts[1][0]) * k, pts[1][1] + (pts[2][1] - pts[1][1]) * k))
    path = [(int(round(x)), int(round(y))) for x, y in path]
    ImageDraw.Draw(img).line(path, fill=color, width=width, joint="curve")
    return img


def arrow(w, color, thick=6, head=18):
    img = Image.new("RGBA", (int(w), head * 2), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.line([(0, head), (int(w - head * 0.6), head)], fill=color, width=thick)
    dr.polygon([(w - 1, head), (w - head, head - head * 0.62), (w - head, head + head * 0.62)], fill=color)
    return img


def bar(w, h, track, fill, progress):
    """进度条：底色 + 已走过的部分。"""
    img = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    dr = ImageDraw.Draw(img)
    dr.rectangle([0, 0, int(w) - 1, int(h) - 1], fill=track)
    if progress > 0:
        dr.rectangle([0, 0, int(w * clamp01(progress)) - 1, int(h) - 1], fill=fill)
    return img


# ------------------------------------------------------------------ 合成
def with_opacity(img, op):
    if op >= 0.995:
        return img
    out = img.copy()
    out.putalpha(img.getchannel("A").point(lambda v: int(v * op)))
    return out


def paste(target, img, x, y, op=1.0):
    """把 RGBA 图贴到 RGBA 画布上，出界部分裁掉。"""
    if op <= 0.004:
        return
    x, y = int(round(x)), int(round(y))
    sx0, sy0 = max(0, -x), max(0, -y)
    sx1, sy1 = min(img.width, target.width - x), min(img.height, target.height - y)
    if sx1 <= sx0 or sy1 <= sy0:
        return
    if (sx0, sy0, sx1, sy1) != (0, 0, img.width, img.height):
        img = img.crop((sx0, sy0, sx1, sy1))
    target.alpha_composite(with_opacity(img, op), (max(0, x), max(0, y)))


def paint(canvas, box, color, a=1.0):
    """在画布上画一块半透明矩形（真正的叠加；ImageDraw 画半透明色只会替换像素）。box = (x0, y0, x1, y1)。"""
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(canvas.width, x1), min(canvas.height, y1)
    if x1 <= x0 or y1 <= y0 or a <= 0.004:
        return
    canvas.alpha_composite(Image.new("RGBA", (x1 - x0, y1 - y0), tuple(color) + (int(255 * clamp01(a)),)), (x0, y0))


def scaled(img, s, anchor=(0.5, 0.5)):
    """按锚点缩放，返回 (新图, 左上角相对原图的偏移)。"""
    if abs(s - 1) < 1e-3:
        return img, (0, 0)
    nw, nh = max(2, int(img.width * s)), max(2, int(img.height * s))
    out = img.resize((nw, nh), Image.LANCZOS)
    return out, (img.width * anchor[0] - nw * anchor[0], img.height * anchor[1] - nh * anchor[1])


def wipe(img, p, soft=40):
    """从左往右擦除揭示：p 是擦到哪（0~1）。"""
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


def punch(frame, s, focus):
    """把一帧按 s 倍放大，focus 附近保持在原位（推近镜头）。"""
    if s <= 1.001:
        return frame
    w, h = frame.size
    cw, ch = w / s, h / s
    x0 = min(max(focus[0] - cw / 2, 0), w - cw)
    y0 = min(max(focus[1] - ch / 2, 0), h - ch)
    return frame.resize((w, h), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))


def tint(img, color, a):
    """整张盖一层颜色（白闪 / 压暗）。"""
    if a <= 0.004:
        return img
    out = img.copy()
    out.alpha_composite(Image.new("RGBA", img.size, tuple(color) + (int(255 * clamp01(a)),)))
    return out


from PIL import ImageChops  # noqa: E402  （wipe 用）

# ------------------------------------------------------------------ 马克笔（手绘）
def marker_ring(w, h, color, width=10, seed=1, p=1.0, pad=16, over=0.10, ss=2):
    """手绘椭圆圈：圈住 w×h 的一块（外扩 pad），左上起笔、收笔压过起点一点；p 是画到哪（0~1）。
    返回 (图, 边距)：图的四边各有 pad + width 的留白，圈住的位置从 (边距, 边距) 开始。"""
    m = int(pad + width)
    W2, H2 = int(w + 2 * m), int(h + 2 * m)
    img = Image.new("RGBA", (W2 * ss, H2 * ss), (0, 0, 0, 0))
    if p > 0.02:
        rnd = random.Random(seed)
        ph = [rnd.uniform(0, 6.283) for _ in range(3)]
        n = 96
        rx, ry = w / 2 + pad, h / 2 + pad
        cx, cy = W2 / 2, H2 / 2
        pts = []
        for i in range(n + 1):
            u = i / n
            a = -2.2 + u * 2 * math.pi * (1 + over)
            k = 1 + 0.035 * math.sin(3 * a + ph[0]) + 0.02 * math.sin(5 * a + ph[1]) + 0.05 * u
            pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a)))
        pts = [(x * ss, y * ss) for x, y in pts[:max(2, int(math.ceil(len(pts) * clamp01(p))))]]
        d = ImageDraw.Draw(img)
        fill = tuple(color) + (255,)
        d.line(pts, fill=fill, width=int(width * ss), joint="curve")
        r = width * ss / 2
        for x, y in (pts[0], pts[-1]):                       # 圆头
            d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
    return img.resize((W2, H2), Image.LANCZOS), m


def marker_line(w, color, width=10, seed=1, p=1.0, amp=3.0, ss=2):
    """手绘横线：从左往右画，带一点抖动和倾斜；p 是画到哪（0~1）。返回 (图, 上下留白)。"""
    m = int(width + amp + 4)
    W2, H2 = int(w), int(2 * m)
    img = Image.new("RGBA", (W2 * ss, H2 * ss), (0, 0, 0, 0))
    if p > 0.02:
        rnd = random.Random(seed)
        ph = [rnd.uniform(0, 6.283) for _ in range(2)]
        lift = rnd.uniform(-0.012, 0.012) * w
        n = max(8, int(w / 14))
        pts = []
        for i in range(n + 1):
            u = i / n
            y = m + amp * (0.6 * math.sin(u * 5.1 + ph[0]) + 0.4 * math.sin(u * 11.3 + ph[1])) + lift * (u - 0.5)
            pts.append((u * w, y))
        pts = [(x * ss, y * ss) for x, y in pts[:max(2, int(math.ceil(len(pts) * clamp01(p))))]]
        d = ImageDraw.Draw(img)
        fill = tuple(color) + (255,)
        d.line(pts, fill=fill, width=int(width * ss), joint="curve")
        r = width * ss / 2
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
    return img.resize((W2, H2), Image.LANCZOS), m


def highlighter(w, h, color, seed=1, p=1.0, alpha=215):
    """荧光笔色块：上下边缘毛糙，从左往右涂；p 是涂到哪（0~1）。返回 w×h 的 RGBA 图。"""
    w, h = max(2, int(w)), max(2, int(h))
    rnd = random.Random(seed)
    ph = [rnd.uniform(0, 6.283) for _ in range(4)]
    xs = np.arange(w, dtype=np.float64)
    ys = np.arange(h, dtype=np.float64)[:, None]
    u = xs / w
    top = 0.08 * h + 0.05 * h * np.sin(u * 7.0 + ph[0]) + 0.025 * h * np.sin(u * 17.0 + ph[1])
    bot = 0.92 * h + 0.05 * h * np.sin(u * 6.0 + ph[2]) + 0.025 * h * np.sin(u * 19.0 + ph[3])
    a = np.clip(np.minimum(ys - top[None, :], bot[None, :] - ys) / 2.5 + 0.5, 0, 1)
    a = a * np.clip((w * clamp01(p) - xs) / 18.0, 0, 1)[None, :]
    out = np.zeros((h, w, 4), np.uint8)
    out[..., :3] = tuple(color)
    out[..., 3] = (a * alpha).astype(np.uint8)
    return Image.fromarray(out)

