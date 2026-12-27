"""词级转录 → 用户字幕每个字的时间；按短语取时间点；字幕分条。

转录文件是 ElevenLabs Scribe 的词级 JSON（words[].text / start / end / type）。
字幕文字一律以用户给的 USER_TEXT 为准：转录只用来取时间，一个字都不改。
"""
import difflib
import json
from pathlib import Path

PUNCT = set("，。：；、—…？！,.?!:; \n\t")


class CharTimes(dict):
    """{USER_TEXT 里的字符下标: 时间}，外加 matched = 直接对上转录的字占全文的比例。"""

    matched = 1.0


QUOTES = set("“”‘’「」『』《》（）()")


def strip_punct(s):
    return "".join(c for c in s if c not in PUNCT)


def strip_all(s):
    """连引号、括号一起去掉（快剪字幕上画面用）。"""
    return "".join(c for c in s if c not in PUNCT and c not in QUOTES)


def load_words(transcript_path):
    """转录里的词：[{text, start, end, type}, ...]。"""
    j = json.loads(Path(transcript_path).read_text(encoding="utf-8"))
    return [w for w in j.get("words", []) if w.get("type") == "word" and strip_punct(w.get("text", ""))]


def build_char_times(transcript_path, user_text):
    """返回 {USER_TEXT 里的字符下标: 时间}（标点不在里面）。"""
    words = load_words(transcript_path)
    asr = []
    for wi, w in enumerate(words):
        txt = strip_punct(w.get("text", ""))
        if not txt:
            continue
        n = len(txt)
        for i, c in enumerate(txt):
            asr.append((c, w["start"] + (w["end"] - w["start"]) * i / n, wi))
    a = "".join(c for c, _, _ in asr)
    user_idx = [i for i, c in enumerate(user_text) if c not in PUNCT]
    b = "".join(user_text[i] for i in user_idx)
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    times = [None] * len(user_idx)
    word_of = [-1] * len(user_idx)
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            times[blk.b + k] = asr[blk.a + k][1]
            word_of[blk.b + k] = asr[blk.a + k][2]
    for i in range(1, len(word_of)):            # 没对上的字跟在前一个字所在的词后面
        if word_of[i] < 0:
            word_of[i] = word_of[i - 1]
    known = [i for i, t in enumerate(times) if t is not None]
    if not known:
        raise ValueError("转录和字幕一个都对不上：%s" % transcript_path)
    # 没对上的字（转录和字幕写法不同）：在前后已知字之间线性插值，两头各取最近的已知字
    first, last = known[0], known[-1]
    for i in range(first):
        times[i] = times[first]
    for i in range(last + 1, len(times)):
        times[i] = times[last]
    i = first
    while i <= last:
        if times[i] is None:
            j = i
            while times[j] is None:
                j += 1
            t0, t1 = times[i - 1], times[j]
            for k in range(i, j):
                times[k] = t0 + (t1 - t0) * (k - (i - 1)) / (j - (i - 1))
            i = j
        else:
            i += 1
    out = CharTimes({user_idx[i]: times[i] for i in range(len(user_idx))})
    out.word_of = {user_idx[i]: word_of[i] for i in range(len(user_idx))}
    out.matched = len(known) / max(1, len(times))
    return out


def t_of(phrase, ct, user_text, which=0, edge="start"):
    """短语在 USER_TEXT 里第 which 次出现的开始（edge=start）或结束（edge=end）时间。"""
    pos = -1
    try:
        for _ in range(which + 1):
            pos = user_text.index(phrase, pos + 1)
    except ValueError:
        raise ValueError("cue 短语 %r 不在字幕全文里（找的是第 %d 次出现）" % (phrase, which + 1))
    idxs = [i for i in range(pos, pos + len(phrase)) if i in ct]
    if not idxs:
        raise ValueError("cue 短语 %r 里没有能对上时间的字" % phrase)
    return ct[idxs[0]] if edge == "start" else ct[idxs[-1]]


def build_subtitles(ct, user_text, cues):
    """字幕分条 → [{text, start, end}]。分条必须按顺序拼出 USER_TEXT。

    每条至少显示 0.5 秒，但绝不压到下一条：短句说到一半下一条就来了时，这一条提前收掉。
    """
    out, cur, spans = [], 0, []
    for cue in cues:
        pos = user_text.index(cue, cur)
        spans.append((pos, pos + len(cue)))
        cur = pos + len(cue)
    idxs = [[i for i in range(a, b) if i in ct] for a, b in spans]
    for k, (a, b) in enumerate(spans):
        st = ct[idxs[k][0]]
        en = max(ct[idxs[k][-1]] + 0.35, st + 0.5)
        if k + 1 < len(spans) and idxs[k + 1]:
            en = min(en, ct[idxs[k + 1][0]] - 0.04)
        out.append({"text": user_text[a:b], "span": (a, b), "start": st, "end": en})
    return out
