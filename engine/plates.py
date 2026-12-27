"""底片：从原片 + 抠图算出干净的房间底图 P0，再派生 T1 的底片 P1 和 T2 顶部的暗底片 P2。

P0  干净底图：每隔 1.5 秒取一帧，只用人物以外的像素取中位数；人物一直挡着的地方
    （洞）用调和延拓补上（墙是纯色，补出来就是一片平滑的墙）。
P1  卡片讲解流的底片：P0 虚化 + 暖调 + 暗角 + 轻微推近（和人物环境一致）。
P2  重点轰炸流顶部底片：P0 虚化压暗、偏墨绿，和墨绿渐变各半。

用法：python plates.py --base <口播视频> --matte <matte.mkv> --out-dir <底片目录>
"""
import argparse
import subprocess
import warnings
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import splu

W, H = 1080, 1920


def read_stream(path, vf, w, h, pix):
    cmd = ["ffmpeg", "-v", "error", "-i", path, "-vf", vf, "-f", "rawvideo", "-pix_fmt", pix, "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    if pix == "gray":
        return np.frombuffer(raw, np.uint8).reshape(-1, h, w)
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)


def harmonic_fill(img, hole):
    """洞内像素用周围已知像素做调和延拓（在 1/4 分辨率上解 Laplace 方程）。"""
    s = 4
    h, w = hole.shape[0] // s, hole.shape[1] // s
    # 降采样时只平均已知像素（洞里是 0，直接平均会在洞的边缘留下一圈暗线）
    known = (~hole).astype(np.float32)

    def box(a):
        return np.asarray(Image.fromarray(a.astype(np.float32)).resize((w, h), Image.BOX), np.float32)

    den = box(known)
    small = np.stack([box(img[..., c] * known) for c in range(3)], axis=-1) / np.maximum(den, 1e-6)[..., None]
    hm = den < 0.6
    idx = -np.ones((h, w), np.int64)
    n = int(hm.sum())
    idx[hm] = np.arange(n)
    ys, xs = np.nonzero(hm)
    i = np.arange(n)
    rows, cols, vals = [i], [i], [np.full(n, 4.0)]
    b = np.zeros((n, 3), np.float32)
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        yy, xx = ys + dy, xs + dx
        ok = (yy >= 0) & (yy < h) & (xx >= 0) & (xx < w)
        j = np.full(n, -1)
        j[ok] = idx[yy[ok], xx[ok]]
        known = ok & (j < 0)
        b[known] += small[yy[known], xx[known]]
        unk = ok & (j >= 0)
        rows.append(i[unk])
        cols.append(j[unk])
        vals.append(np.full(int(unk.sum()), -1.0))
    A = coo_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                   shape=(n, n)).tocsr()
    lu = splu(A.tocsc())
    sol = np.stack([lu.solve(b[:, c]) for c in range(3)], axis=-1)
    filled = small.copy()
    filled[hm] = sol
    up = np.asarray(Image.fromarray(np.clip(filled, 0, 255).astype(np.uint8)).resize(
        (hole.shape[1], hole.shape[0]), Image.BICUBIC), np.float32)
    soft = np.asarray(Image.fromarray((hole * 255).astype(np.uint8)).filter(
        ImageFilter.GaussianBlur(5)), np.float32)[..., None] / 255.0
    soft = np.clip(soft * 1.6, 0, 1)
    out = img * (1 - soft) + up * soft
    out[hole] = up[hole]          # 洞里原本是 0，不能参与混合（否则洞的边缘会留一圈暗线）
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", required=True)
    ap.add_argument("--matte", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)

    vf = "fps=2/3,scale=%d:%d" % (W, H)
    frames = read_stream(args.base, vf, W, H, "rgb24")
    alphas = read_stream(args.matte, vf, W, H, "gray")
    K = min(len(frames), len(alphas))
    print("取样帧：原片 %d，抠图 %d，用 %d" % (len(frames), len(alphas), K))
    # 人物边缘外扩一圈再排除：贴身的阴影 / 头发丝不进底图（外扩得宽一点，墙上的人影也排除掉）
    fg = ndimage.maximum_filter(alphas[:K] >= 8, size=(1, 61, 61))
    stack = frames[:K].astype(np.float32)
    stack[fg] = np.nan
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p0 = np.stack([np.nanmedian(stack[..., c], axis=0) for c in range(3)], axis=-1)
    hole = np.isnan(p0[..., 0])
    print("洞（人物一直挡着的像素）：%.1f%%" % (hole.mean() * 100))
    p0 = harmonic_fill(np.nan_to_num(p0), hole)
    # 人物身后的下半部分原片里看不到：往墙面颜色提亮，避免底片下半截黑成一片
    wall = np.median(p0[100:800, 300:1000].reshape(-1, 3), axis=0)
    k = np.clip((np.arange(H, dtype=np.float32)[:, None, None] - 1150.0) / 450.0, 0, 1) * 0.86
    p0 = p0 * (1 - k) + wall * k
    p0_img = Image.fromarray(np.clip(p0, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(2.2))
    p0_img.save(out / "p0.png")

    # P1：虚化 + 暖调 + 暗角 + 轻微推近
    a = np.asarray(p0_img.filter(ImageFilter.GaussianBlur(15)), np.float32)
    a = a * np.array([1.04, 1.0, 0.925], np.float32) * 0.96 + 7
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    d = np.sqrt(((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2) / np.sqrt(2)
    a *= (1.0 - 0.17 * np.clip(d, 0, 1) ** 2.0)[..., None]
    p1 = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), "RGB")
    z = 1.08
    p1 = p1.crop((0, int(H * 0.035), int(W / z), int(H * 0.035 + H / z))).resize((W, H), Image.LANCZOS)
    p1.save(out / "p1.png")

    # P2：重点轰炸流顶部（1080x800），虚化压暗偏墨绿
    top = p0_img.crop((0, 40, W, 840)).filter(ImageFilter.GaussianBlur(20))
    t = np.asarray(top, np.float32) * np.array([0.34, 0.40, 0.37], np.float32) + 6
    g = np.zeros((800, W, 3), np.float32)
    k = (np.arange(800, dtype=np.float32) / 799.0)[:, None, None]
    g[:] = np.array([46, 84, 73], np.float32) * (1 - k) + np.array([27, 54, 47], np.float32) * k
    p2 = np.clip(g * 0.45 + t * 0.55, 0, 255).astype(np.uint8)
    Image.fromarray(p2, "RGB").save(out / "p2.png")
    print("底片已保存：", out / "p0.png", out / "p1.png", out / "p2.png")


if __name__ == "__main__":
    main()
