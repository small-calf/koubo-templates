"""内容模块自检：模板 / cue 短语 / 字幕分条 / 版式溢出 / 画面文字。跑不过就别渲染。

    python engine/koubo.py check --content content_xxx.py --transcript <词级转录.json> [--base <口播视频>]

报 !! 是问题（要改内容模块）；报 · 是提示（字号收小 / 画面文字重复 / 概括词），自己判断。
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import align  # noqa: E402
import content  # noqa: E402


def onscreen_texts(kind, d):
    """内容模块里要上画面的文字：[(名称, 文字, 是不是内容文字)]。

    内容文字（大字报 / 定格 / 金句 / 行 / 注释 / 便签）要用文案原文里的连续几个字；
    标签类（小标签 / 小标 / 标题 / 人名 / 身份 / 印章）是固定词或概括词，不要求出自文案。
    """
    out = []

    def add(name, txt, is_content=True):
        if isinstance(txt, str) and align.strip_all(txt):
            out.append((name, txt, is_content))

    if kind == "T1":
        add("标签", d.get("tag"), False)
        for i, it in enumerate(d.get("hook") or []):
            add("大字报 %d" % (i + 1), it[0] if isinstance(it, (list, tuple)) else None)
        for i, it in enumerate(d.get("freeze") or []):
            add("定格 %d" % (i + 1), it[0] if isinstance(it, (list, tuple)) else None)
    elif kind == "T2":
        add("人名", d.get("name"), False)
        add("身份", d.get("role"), False)
        for i, it in enumerate(d.get("chapters") or []):
            add("章节 %d" % (i + 1), it[1] if isinstance(it, (list, tuple)) and len(it) > 1 else None)
        add("金句", d.get("quote"))
        add("金句小字", d.get("quote_by"), False)
    elif kind in ("T3", "T4"):
        add("小标", d.get("kicker"), False)
        add("标题", d.get("title"), False)
        add("引子", (d.get("lead") or {}).get("text"))
        for i, r in enumerate(d.get("rows" if kind == "T3" else "points") or []):
            if isinstance(r, dict):
                add("第 %d 行" % (i + 1), r.get("text"))
                add("第 %d 行注释" % (i + 1), r.get("note"))
        add("收尾", (d.get("end") or {}).get("text"))
    elif kind == "T5":
        add("小标", d.get("kicker"), False)
        for i, pg in enumerate(d.get("pages") or []):
            if not isinstance(pg, dict):
                continue
            lines = pg.get("title") or []
            for j, ln in enumerate(lines if isinstance(lines, list) else [lines]):
                add("第 %d 页标题 %d" % (i + 1, j + 1), ln, False)
            for j, nt in enumerate(pg.get("notes") or []):
                add("第 %d 页便签 %d" % (i + 1, j + 1), nt.get("text") if isinstance(nt, dict) else None)
            add("第 %d 页印章" % (i + 1), pg.get("stamp"), False)
    return out


def text_hints(kind, d, user_text, warnings=()):
    """画面文字的两类提示（不是问题）：同一句话放了两处；内容文字不是文案原文里的连续几个字。"""
    texts = [t for t in onscreen_texts(kind, d) if t[2]]
    flat = align.strip_all(user_text)
    warned = "".join(align.strip_all(w) for w in warnings)      # 模板已经报过问题的文字不再重复提示
    out = []
    for i, (n1, t1, _) in enumerate(texts):
        a1 = align.strip_all(t1)
        for n2, t2, _ in texts[i + 1:]:
            a2 = align.strip_all(t2)
            if a1 in a2 or a2 in a1:
                out.append("画面文字重复：%s「%s」和 %s「%s」是同一句话，观众会看两遍：二选一" % (n1, t1, n2, t2))
    for name, txt, _ in texts:
        if align.strip_all(txt) not in flat and align.strip_all(txt) not in warned:
            out.append("%s「%s」不是文案原文里的连续几个字（是概括出来的）：能用原文就用原文" % (name, txt))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--content", required=True)
    ap.add_argument("--transcript", required=True)
    ap.add_argument("--base", help="口播视频（可省；给了就多查一项：最后一条字幕有没有超出片长）")
    args = ap.parse_args(argv)
    bad = 0
    try:
        S = content.Setup(args.content, args.transcript, args.base)
    except (ValueError, SystemExit) as e:
        print("!! %s" % e)
        return 1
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
    if align.strip_punct("".join(C.SUB_CUES)) != align.strip_punct(C.USER_TEXT):
        print("  !! SUB_CUES 拼起来和 USER_TEXT 对不上（去标点后）：有句子漏了或重复了")
        bad += 1
    for cue in C.SUB_CUES:
        n = len(align.strip_punct(cue))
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
    if S.tl is not None and getattr(tpl, "freeze", None) and len(S.tl.holds()) < len(tpl.freeze):
        print("  !! 有定格没放进去（cue 正好落在剪辑点上）：把 cue 短语换成它前面几个字")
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
    if S.kind in content.SUBTITLES:
        for s in S.subs:
            print("  SUB %6.2f-%6.2f %s%s" % (s["start"], s["end"], s["text"], "（不压）" if s.get("hide") else ""))
        for a, b in zip(S.subs, S.subs[1:]):
            if a["end"] > b["start"] + 1e-6:
                print("  !! 字幕重叠：%s（到 %.2f）压住下一条 %s（%.2f 开始）" % (a["text"], a["end"], b["text"], b["start"]))
                bad += 1
        if S.subs and args.base and S.subs[-1]["end"] > S.dur + 0.5:
            print("  !! 最后一条字幕到 %.2f 秒，超过视频时长 %.2f 秒：转录可能对错了" % (S.subs[-1]["end"], S.dur))
            bad += 1
    print("自检 %s%s" % ("通过" if not bad else "有 %d 处问题" % bad,
                       "（另有 %d 条提示）" % len(hints) if hints else ""))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
