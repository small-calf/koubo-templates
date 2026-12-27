"""口播模板库的统一入口：agent 和人都只记这一个命令。

    python engine/koubo.py <命令> [参数]

  doctor       查环境：ffmpeg、Python 依赖、字体、抠图模型、转录密钥
  model        下载抠图模型（T1–T3 用；T4–T7 不用）
  init         按模板生成内容模块骨架（填好字幕全文和分条，画面文字留给 agent 填）
  transcribe   词级转录
  matte        抠图（T1–T3）
  plates       底片（T1 / T2）
  check        内容模块自检
  render       渲染成片或版式拼图
  verify       成片体检
  run          一条命令跑完：转录 → 抠图 → 底片 → 自检 → 渲染 → 体检（已完成的步骤会跳过）；
               加 --sheet 只出版式拼图（预览用，不出成片）

每个命令的参数见 <命令> --help。
"""
import argparse
import importlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True          # 不在仓库里留 __pycache__

TEMPLATE_DIRS = {"T1": "t1-card", "T2": "t2-bomb", "T3": "t3-stage", "T4": "t4-split", "T5": "t5-clean",
                 "T6": "t6-quote", "T7": "t7-chat"}
TEMPLATE_NAMES = {"T1": "卡片讲解流", "T2": "重点轰炸流", "T3": "剧场流", "T4": "分屏讲解流", "T5": "极简字幕流",
                  "T6": "金句大字流", "T7": "对话问答流"}
NEEDS_MATTE = ("T1", "T2", "T3")
NEEDS_PLATES = ("T1", "T2")
STRONG = set("。！？；.!?;\n")


def call(mod_name, argv):
    """按命令行参数调用 engine/<mod_name>.py 的 main()，返回退出码。"""
    sys.argv = [mod_name + ".py"] + list(argv)
    mod = importlib.import_module(mod_name)
    try:
        rc = mod.main()
    except SystemExit as e:
        rc = e.code
    return 0 if rc is None else (rc if isinstance(rc, int) else 1)


def template_of(content_path):
    """内容模块里的 TEMPLATE = "T1"。"""
    if not Path(content_path).exists():
        raise SystemExit("内容模块不存在：%s" % content_path)
    m = re.search(r"^TEMPLATE\s*=\s*[\"'](T[1-7])[\"']", Path(content_path).read_text(encoding="utf-8"), re.M)
    if not m:
        raise SystemExit("%s 里没找到 TEMPLATE = \"T1\" 这样的行" % content_path)
    return m.group(1)


# ---------------------------------------------------------------- doctor
def doctor(argv):
    import importlib.util
    import platform
    import fetch_model
    ok = True
    print("Python %s  %s" % (platform.python_version(), sys.executable))
    for name in ("ffmpeg", "ffprobe"):
        if shutil.which(name):
            v = subprocess.run([name, "-version"], capture_output=True, text=True, errors="replace").stdout.splitlines()
            print("  OK  %-14s %s" % (name, v[0] if v else ""))
        else:
            print("  !!  %-14s 不在 PATH：装好 ffmpeg 后重开终端（macOS: brew install ffmpeg；Windows: winget install Gyan.FFmpeg）" % name)
            ok = False
    for mod, why in (("numpy", "必需"), ("PIL", "必需"), ("scipy", "必需")):
        if importlib.util.find_spec(mod):
            print("  OK  %-14s %s" % (mod, why))
        else:
            print("  !!  %-14s %s：pip install -r requirements.txt" % (mod, why))
            ok = False
    for mod, why in (("requests", "云端转录（elevenlabs）用"), ("onnxruntime", "T1–T3 抠图用"),
                     ("faster_whisper", "本地转录用")):
        if importlib.util.find_spec(mod):
            print("  OK  %-14s %s" % (mod, why))
        else:
            print("  --  %-14s %s（没装，需要时再装）" % (mod, why))
    fonts = ROOT / "assets" / "fonts"
    for f, why in (("NotoSansSC-VF.ttf", "全部模板的正文和字幕"), ("LXGWMarkerGothic_400Regular.ttf", "T4 标题和便签"),
                   ("LongCang-Regular.ttf", "T4 手写")):
        if (fonts / f).exists():
            print("  OK  字体 %s" % f)
        else:
            print("  !!  字体 %s 不在 assets/fonts（%s）" % (f, why))
            ok = False
    if fetch_model.MODEL_PATH.exists() and fetch_model.MODEL_PATH.stat().st_size == fetch_model.MODEL_SIZE:
        print("  OK  抠图模型 %s" % fetch_model.MODEL_PATH.name)
    else:
        print("  --  抠图模型没下载（T1–T3 第一次跑会自动下，或先跑 python engine/koubo.py model）")
    print("  --  转录：%s" % ("已设 ELEVENLABS_API_KEY，用云端 Scribe" if os.environ.get("ELEVENLABS_API_KEY")
                           else "没设 ELEVENLABS_API_KEY，用本地 whisper（要装 faster-whisper）"))
    print("环境 %s" % ("可用" if ok else "有问题：先按上面 !! 的提示处理"))
    return 0 if ok else 1


AFTER = set("的了着呢吧啊嘛哦呀是")
BEFORE = set("我你这他她它那今明如因所但而其就都也还又才不没别要会能可让把被给在从到对为和跟比像按用靠先再最很更已正只每各另")


def _natural_cut(s, hard):
    """一句没有标点又超过 hard 个字：在靠近上限的地方找一个断得自然的位置（落在"的 / 了"后面，或"我 / 你 / 就"前面）。"""
    for k in range(hard, hard - 5, -1):
        if k < 3 or len(s) - k < 3:
            continue
        if s[k - 1] in AFTER or s[k] in BEFORE:
            return k
    return hard if len(s) - hard >= 3 else len(s) - 3


# ---------------------------------------------------------------- init
def split_cues(text, soft=12, hard=15):
    """把文案按标点切成字幕分条：每条 ≤ 15 个字，去标点后拼起来等于全文。

    很短的引导句（"第一，"）并进后面一句；完整的一句不接在别的句子后面；长句在逗号处断开。
    """
    import align
    P = align.PUNCT

    def n(s):
        return len(align.strip_punct(s))

    clauses, cur = [], ""
    for ch in text:
        cur += ch
        if ch in P:
            clauses.append(cur)
            cur = ""
    if cur:
        clauses.append(cur)
    units, i = [], 0
    while i < len(clauses):                 # 很短的引导句（"第一，"）先和后一句绑在一起
        u = clauses[i]
        if (n(u) <= 3 and i + 1 < len(clauses) and u[-1] not in STRONG
                and n(u) + n(clauses[i + 1]) <= hard):
            u += clauses[i + 1]
            i += 1
        units.append(u)
        i += 1
    cues, buf = [], ""
    for u in units:
        if not buf:
            buf = u
            continue
        nb, nu = n(buf), n(u)
        if nu <= 3 and u[-1] in STRONG and nb + nu <= hard:   # 短句收尾（"是不是？"）：接在前一句后面
            buf += u
            continue
        fits = nb + nu <= soft
        lead = nu <= 4 and nb >= 6                          # 短引导句不往长句后面接
        sent = u[-1] in STRONG and nu > 4                    # 完整的一句不接在别的句子后面
        if fits and not lead and not sent:
            buf += u
        else:
            cues.append(buf)
            buf = u
    if buf:
        cues.append(buf)
    out = []
    for c in cues:
        while n(c) > hard:                              # 整句没标点又超长：挑一个断得自然的位置
            cut = _natural_cut(c, hard)
            out.append(c[:cut])
            c = c[cut:]
        out.append(c)
    return [c.strip().rstrip("".join(P)) for c in out if align.strip_punct(c)]     # 字幕尾巴上的标点不带进画面


def _py_lines(items, indent="    "):
    return "\n".join(indent + json.dumps(x, ensure_ascii=False) for x in items)


def init(argv):
    ap = argparse.ArgumentParser(prog="koubo.py init")
    ap.add_argument("--template", required=True, choices=sorted(TEMPLATE_DIRS), help="T1–T7")
    ap.add_argument("--video", required=True, help="口播视频（只用来取默认名字）")
    ap.add_argument("--text", required=True, help="字幕文案文件（UTF-8）；- 表示从标准输入读")
    ap.add_argument("--edit-dir", required=True)
    ap.add_argument("--slug", help="内容模块名字的后半段（默认用视频名）")
    args = ap.parse_args(argv)

    kind = args.template
    text = sys.stdin.read() if args.text == "-" else Path(args.text).read_text(encoding="utf-8")
    text = text.strip()
    if not text:
        raise SystemExit("文案是空的")
    cues = split_cues(text)
    src = (ROOT / "templates" / TEMPLATE_DIRS[kind] / "content_example.py").read_text(encoding="utf-8")
    clauses, cur = [], ""
    for ch in text:
        cur += ch
        if ch in "，。！？；：、,.!?;:\n":
            clauses.append(cur)
            cur = ""
    if cur:
        clauses.append(cur)
    lines, buf = [], ""
    for cl in clauses:
        if buf and len(buf) + len(cl) > 34:
            lines.append(buf)
            buf = ""
        buf += cl
    if buf:
        lines.append(buf)
    body, k1 = re.subn(r"USER_TEXT = \([\s\S]*?\n\)\n", "USER_TEXT = (\n%s\n)\n" % _py_lines(lines), src, count=1)
    body, k2 = re.subn(r"SUB_CUES = \[[\s\S]*?\]\n", "SUB_CUES = [\n%s,\n]\n" % ",\n".join(_py_lines(cues).split("\n")), body, count=1)
    if not (k1 and k2):
        raise SystemExit("模板示例文件坏了：%s" % src)
    slug = re.sub(r"[^\w一-鿿-]+", "-", args.slug or Path(args.video).stem).strip("-") or "video"
    out = Path(args.edit_dir).resolve() / ("content_%s.py" % slug)
    if out.exists():
        raise SystemExit("已经有一份了，不覆盖：%s" % out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(body, encoding="utf-8")
    print("已生成 %s（%s %s）" % (out, kind, TEMPLATE_NAMES[kind]))
    print("字幕分条 %d 条：%s" % (len(cues), " / ".join(cues)))
    print("接下来：把文件里 %s = {...} 的画面文字换成这条视频的——cue 短语必须是文案原文里的连续几个字。" % kind)
    return 0


# ---------------------------------------------------------------- run
def run(argv):
    ap = argparse.ArgumentParser(prog="koubo.py run")
    ap.add_argument("--video", required=True, help="口播视频（1080x1920、30fps、无烧录字幕）")
    ap.add_argument("--content", required=True, help="内容模块（init 生成、填好画面文字的 .py）")
    ap.add_argument("--edit-dir", required=True, help="工作目录：转录、抠图、底片、成片都放这里")
    ap.add_argument("--transcript", help="已有词级转录 JSON（默认找 <edit-dir>/transcripts/<视频名>.json）")
    ap.add_argument("--provider", default="auto", choices=["auto", "elevenlabs", "whisper", "json"])
    ap.add_argument("--json", help="已有词级转录文件（配合 --provider json）")
    ap.add_argument("--text", help="字幕文案文件：whisper 转录时做提示用（可选）")
    ap.add_argument("--sheet", help="只出版式拼图（预览用）：逗号分隔的时间点（秒），不渲染成片")
    ap.add_argument("--sheet-out", help="拼图路径（配合 --sheet）")
    ap.add_argument("--all", action="store_true", help="拼图：不管时间，所有元素都在（看完整版式）")
    ap.add_argument("--static", action="store_true", help="拼图：不要入场动画")
    args = ap.parse_args(argv)

    kind = template_of(args.content)
    video = Path(args.video).resolve()
    edit = Path(args.edit_dir).resolve()
    transcript = Path(args.transcript).resolve() if args.transcript else edit / "transcripts" / (video.stem + ".json")
    matte = edit / "matte.mkv"
    plates = edit / "plates"
    final = edit / "final.mp4"
    steps = []
    if not transcript.exists():
        a = [str(video), "--edit-dir", str(edit), "--provider", args.provider]
        if args.json:
            a += ["--json", args.json]
        if args.text:
            a += ["--text", args.text]
        steps.append(("转录", "transcribe", a))
    if kind in NEEDS_MATTE and not matte.exists():
        steps.append(("抠图", "matte", ["--base", str(video), "--out", str(matte)]))
    if kind in NEEDS_PLATES and not all((plates / (k + ".png")).exists() for k in ("p0", "p1", "p2")):
        steps.append(("底片", "plates", ["--base", str(video), "--matte", str(matte), "--out-dir", str(plates)]))
    steps.append(("自检", "check", ["--content", args.content, "--transcript", str(transcript)]))
    ra = ["--content", args.content, "--base", str(video), "--transcript", str(transcript)]
    if kind in NEEDS_MATTE:
        ra += ["--matte", str(matte)]
    if kind in NEEDS_PLATES:
        ra += ["--plates", str(plates)]
    if args.sheet:
        if not args.sheet_out:
            raise SystemExit("--sheet 要配 --sheet-out")
        ra += ["--sheet", args.sheet, "--sheet-out", args.sheet_out]
        if args.all:
            ra.append("--all")
        if args.static:
            ra.append("--static")
        steps.append(("版式拼图", "render", ra))
    else:
        steps.append(("渲染", "render", ra + ["--out", str(final)]))
        steps.append(("体检", "verify", [str(final)]))

    print("模板 %s %s  →  %s" % (kind, TEMPLATE_NAMES[kind], args.sheet_out if args.sheet else final), flush=True)
    for i, (name, mod, a) in enumerate(steps, 1):
        print("\n== [%d/%d] %s ==" % (i, len(steps), name), flush=True)
        rc = call(mod, a)
        if rc != 0:
            print("\n!! %s 没通过（退出码 %d）：先解决上面报的问题，再重跑同一条命令（已完成的步骤会跳过）" % (name, rc))
            return rc
    print("\n完成：%s" % final)
    return 0


# ---------------------------------------------------------------- main
SIMPLE = {"transcribe": "transcribe", "matte": "matte", "plates": "plates", "check": "check",
          "render": "render", "verify": "verify"}


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    try:
        if cmd in SIMPLE:
            return call(SIMPLE[cmd], rest)
        if cmd == "doctor":
            return doctor(rest)
        if cmd == "model":
            import fetch_model
            return fetch_model.main(rest)
        if cmd == "init":
            return init(rest)
        if cmd == "run":
            return run(rest)
    except SystemExit as e:
        return 0 if e.code is None else (e.code if isinstance(e.code, int) else 1)
    print("没有这个命令：%s\n%s" % (cmd, __doc__))
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
