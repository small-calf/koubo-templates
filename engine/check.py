"""内容模块自检：模板 / cue 短语 / 字幕分条 / 版式溢出 / 画面文字。跑不过就别渲染。

    python check.py --content content_xxx.py --transcript <词级转录.json>

报 !! 是问题（要改内容模块）；报 · 是提示（字号收小 / 画面文字重复 / 概括词），自己判断。
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import content  # noqa: E402

LABELS = (("tag", "小标签"), ("badge", "徽标"), ("blank", "留白标签"), ("anim", "动画标签"),
          ("panel", "面板标题"), ("sub_tag", "右下标签"))


def _first(v):
    """(文字, cue) / (文字, 侧, 档位, 颜色) 这样的元组取第一项；本来就是字符串就原样返回。"""
    return v[0] if isinstance(v, (list, tuple)) and v else v


def onscreen_texts(kind, d):
    """内容模块里要上画面的文字：[(名称, 文字, 是不是内容文字)]。

    内容文字（标题 / 行 / 胶囊 / 关键字 / 讲解动画）要用文案原文里的词；
    标签类（小标签 / 徽标 / 留白标签 / 动画标签 / 面板标题 / 行首标签 / 划掉的那行）是固定词，不要求出自文案。
    """
    out = []

    def add(name, txt, is_content=True):
        if isinstance(txt, str) and content.align.strip_punct(txt):
            out.append((name, txt, is_content))

    if kind == "T1":
        add("标题", d.get("title"))
        for i, row in enumerate(d.get("rows") or []):
            if not isinstance(row, dict):
                continue
            add("第 %d 行标签" % (i + 1), row.get("label"), False)
            add("第 %d 行文字" % (i + 1), row.get("text"))
            for j, ch in enumerate(row.get("chips") or []):
                add("第 %d 行胶囊 %d" % (i + 1, j + 1), _first(ch))
        add("划掉的一行", (d.get("ghost") or {}).get("text"), False)
    elif kind == "T2":
        for i, k in enumerate(d.get("kw") or []):
            add("关键字 %d" % (i + 1), _first(k))
        for i, it in enumerate(d.get("items") or []):
            add("讲解动画 %d" % (i + 1), it.get("text") if isinstance(it, dict) else None)
    elif kind == "T4":
        for i, sec in enumerate(d.get("sections") or []):
            if not isinstance(sec, dict):
                continue
            n = "第 %d 段" % (i + 1)
            add(n + "标签", sec.get("label"), False)
            add(n + "标题", sec.get("title"))
            for j, ln in enumerate(sec.get("lines") or []):
                add("%s第 %d 行" % (n, j + 1), _first(ln))
    elif kind == "T6":
        for i, pg in enumerate(d.get("pages") or []):
            if not isinstance(pg, dict):
                continue
            add("第 %d 页" % (i + 1), pg.get("text"))
    elif kind == "T7":
        for i, q in enumerate(d.get("q") or []):
            add("问题 %d" % (i + 1), q)
    elif kind == "T5":
        add("标题", d.get("title"))
        for i, k in enumerate(d.get("kw") or []):
            add("重点词 %d" % (i + 1), _first(k))
        for i, p in enumerate(d.get("hl") or []):
            add("高亮短语 %d" % (i + 1), _first(p))
    else:
        add("标题", d.get("title"))
        for i, k in enumerate(d.get("kw") or []):
            add("关键字 %d" % (i + 1), _first(k))
        for i, r in enumerate(d.get("rows") or []):
            add("面板第 %d 行" % (i + 1), _first(r))
        for i, c in enumerate(d.get("chips") or []):
            add("面板胶囊 %d" % (i + 1), _first(c))
    for key, name in LABELS:
        if key == "blank" and d.get("items") and "blank" not in d:
            continue                       # 框里有讲解动画、标签又是默认的"留白"：模板不画它
        add(name, d.get(key), False)
    return out


def text_hints(kind, d, user_text, warnings=()):
    """画面文字的两类提示（不是问题）：同一句话放了两处；内容文字不是文案原文里的连续几个字。"""
    texts = [t for t in onscreen_texts(kind, d) if t[2] and not t[0].startswith("高亮短语")]   # 高亮短语是字幕样式，不算重复
    flat = content.align.strip_punct(user_text)
    warned = "".join(content.align.strip_punct(w) for w in warnings)      # 模板已经报过问题的文字不再重复提示
    out = []
    for i, (n1, t1, _) in enumerate(texts):
        a1 = content.align.strip_punct(t1)
        for n2, t2, _ in texts[i + 1:]:
            a2 = content.align.strip_punct(t2)
            if a1 in a2 or a2 in a1:
                out.append("画面文字重复：%s「%s」和 %s「%s」是同一句话，观众会看两遍：二选一" % (n1, t1, n2, t2))
    for name, txt, _ in texts:
        if content.align.strip_punct(txt) not in flat and content.align.strip_punct(txt) not in warned:
            out.append("%s「%s」不是文案原文里的连续几个字（是概括出来的）：能用原文就用原文" % (name, txt))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", required=True)
    ap.add_argument("--transcript", required=True)
    args = ap.parse_args()
    bad = 0
    try:
        S = content.Setup(args.content, args.transcript)
    except (ValueError, SystemExit) as e:
        print("!! %s" % e)
        raise SystemExit(1)
    C, tpl = S.C, S.tpl
    print("模板 %s %s  字幕对齐 %d%%（直接对上转录的字）" % (S.kind, content.NAMES[S.kind], round(S.ct.matched * 100)))
    if S.ct.matched < 0.8:
        print("  !! 字幕和转录对上的字不到八成：USER_TEXT 是不是这条视频的全文？转录是不是这条视频的？")
        bad += 1

    # 字幕分条：每条都能按顺序在全文里找到；去标点后拼起来等于全文；单条不超过 15 个字
    cur = 0
    for i, cue in enumerate(C.SUB_CUES):
        pos = C.USER_TEXT.find(cue, cur)
        if pos < 0:
            print("  !! 第 %d 条字幕在全文里找不到（或顺序不对）：%s" % (i + 1, cue))
            bad += 1
            continue
        cur = pos + len(cue)
    if content.align.strip_punct("".join(C.SUB_CUES)) != content.align.strip_punct(C.USER_TEXT):
        print("  !! SUB_CUES 拼起来和 USER_TEXT 对不上（去标点后）：有句子漏了或重复了")
        bad += 1
    for cue in C.SUB_CUES:
        n = len(content.align.strip_punct(cue))
        if n > 15:
            print("  !! 字幕 %r 有 %d 个字，超过 15 个：拆开或并进相邻一条" % (cue, n))
            bad += 1

    hints = list(tpl.notes)
    for n in tpl.notes:
        print("  ·  " + n)
    for h in text_hints(S.kind, S.data, C.USER_TEXT, tpl.warnings):
        print("  ·  " + h)
        hints.append(h)
    for w in tpl.warnings:
        print("  !! " + w)
        bad += 1

    groups = {}
    for group, name, t0 in S.schedule():
        print("  EL  %7.2f  %s" % (t0, name))
        if group:
            groups.setdefault(group, []).append((name, t0))
    for group, items in groups.items():
        for (n1, t1), (n2, t2) in zip(items, items[1:]):
            if t2 < t1 - 1e-6:
                print("  !! %s 的时间顺序和画面顺序对不上：%s（%.2f）排在 %s（%.2f）后面" % (group, n2, t2, n1, t1))
                bad += 1
    for s in S.subs:
        print("  SUB %6.2f-%6.2f %s" % (s["start"], s["end"], s["text"]))
    for a, b in zip(S.subs, S.subs[1:]):
        if a["end"] > b["start"]:
            print("  !! 字幕重叠：%s（到 %.2f）压住下一条 %s（%.2f 开始）" % (a["text"], a["end"], b["text"], b["start"]))
            bad += 1
    if S.subs and S.dur and S.subs[-1]["end"] > S.dur + 0.5:
        print("  !! 最后一条字幕到 %.2f 秒，超过视频时长 %.2f 秒：转录可能对错了" % (S.subs[-1]["end"], S.dur))
        bad += 1
    print("自检 %s%s" % ("通过" if not bad else "有 %d 处问题" % bad,
                       "（另有 %d 条提示）" % len(hints) if hints else ""))
    if bad:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
