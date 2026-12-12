# -*- coding: utf-8 -*-
"""为 kb/cases.jsonl 建 BM25 索引 → kb/case_index.json

中文不分词：用「字二元组（bigram）」当 token，纯标准库，无依赖，召回对短句足够。
同时为每个案例抽情境统计（谁主动、她平均字数、是否追问、邀约被拒次数、结尾走向），
供 retrieve.py 做特征加权而不是只按词面相似。
"""
import json
import math
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CASES = BASE / "kb" / "cases_clean.jsonl"
OUT = BASE / "kb" / "case_index.json"

CJK = re.compile(r"[\u4e00-\u9fff]+")
WORD = re.compile(r"[a-zA-Z]{2,}")

REJECT_WORDS = ("不行", "不要", "不方便", "改天", "再说", "不了", "算了", "下次吧", "太晚", "回家")
INVITE_WORDS = ("出来", "见面", "吃个饭", "喝一杯", "喝点", "来我家", "去你那", "接你", "约", "一起")
MEET_WORDS = ("到了", "在你楼下", "开门", "我到了", "楼下", "上来了", "见到了")


def tokens(text: str):
    """中文 bigram + 英文词。"""
    out = []
    for run in CJK.findall(text):
        if len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i:i + 2] for i in range(len(run) - 1))
    out.extend(w.lower() for w in WORD.findall(text))
    return out


def load_cases():
    cases = []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            cases.append(json.loads(line))
    return cases


def case_text(c: dict) -> str:
    """只索引真实对话（她/我两侧，且 kind=talk）。

    OCR 长截图里混着两类非对话行，都会毒化检索：
      1. 课件字幕条 —— 被归到 mid（"系统"）一侧，按 side 已排除；
      2. **讲师批注** —— kind=note（「有窗口」「建立自己的奖品性」「对方进了框架」），
         坐标落在 her/me 区间，side 就是 her/me。只按 side 过滤会让这些批注进倒排，
         最终被模型当成"她说过的话"引用（spec §10.3 的 bug）。
    """
    return "".join(t.get("text", "") for t in c.get("turns", [])
                   if t.get("side") in ("her", "me") and t.get("kind", "talk") == "talk")


def stats_of(c: dict) -> dict:
    turns = c.get("turns", [])
    talk = [t for t in turns if t.get("kind", "talk") == "talk"]
    her = [t for t in talk if t.get("side") == "her"]
    me = [t for t in talk if t.get("side") == "me"]
    hchars = sum(len(t.get("text", "")) for t in her)
    mchars = sum(len(t.get("text", "")) for t in me)
    her_q = sum(1 for t in her if ("?" in t.get("text", "") or "？" in t.get("text", "")))
    me_q = sum(1 for t in me if ("?" in t.get("text", "") or "？" in t.get("text", "")))
    her_text = "".join(t.get("text", "") for t in her)
    me_text = "".join(t.get("text", "") for t in me)
    return {
        "n_turns": len(turns),
        "her_turns": len(her),
        "me_turns": len(me),
        "her_avg_chars": round(hchars / len(her), 1) if her else 0,
        "me_avg_chars": round(mchars / len(me), 1) if me else 0,
        "her_questions": her_q,
        "me_questions": me_q,
        "her_share": round(len(her) / max(1, len(turns)), 2),
        "invites": sum(1 for w in INVITE_WORDS if w in me_text),
        "rejects": sum(1 for w in REJECT_WORDS if w in her_text),
        "met_signal": any(w in me_text or w in her_text for w in MEET_WORDS),
        "first_side": talk[0].get("side") if talk else None,
        "her_opening": (her[0].get("text") if her else "")[:40],
        "her_last": (her[-1].get("text") if her else "")[:60],
        "me_last": (me[-1].get("text") if me else "")[:60],
        # 对话密度：真实对话轮数占全部轮数的比例。低密度案例里课件字幕多，
        # 检索加权时按它打折，避免台本案例抢到高分。
        "density": round((len(her) + len(me)) / max(1, len(turns)), 2),
    }


def case_kind(source: str) -> str:
    """真实聊天 vs 课件。

    「聊天实战案例～～」和「实战案例篇」是微信/探探真实对话截图，可以直接当
    参考范例；其余（《控心禁术》《第X术》《聊天技巧篇》《撒网术》…）是讲义
    幻灯片的 OCR，行是知识点不是对话。两者混在一起检索，模型会把知识点当
    「她说过的话」照抄。
    """
    if "聊天实战案例" in source or "实战案例篇" in source:
        return "chat"
    return "slide"


def main():
    cases = load_cases()
    docs, tf_list = [], []
    df = Counter()
    for c in cases:
        text = case_text(c)
        tf = Counter(tokens(text))
        tf_list.append(tf)
        df.update(tf.keys())
        docs.append({
            "id": c.get("id"),
            "source": c.get("source", ""),
            "module": c.get("source", "").split("/")[1] if "/" in c.get("source", "") else "",
            "kind": case_kind(c.get("source", "")),
            "n_turns": c.get("n_turns"),
            "length": len(text),
            "stats": stats_of(c),
            "her_first": (c.get("turns") or [{}])[0].get("text", "")[:40],
        })

    n = len(docs)
    avgdl = sum(d["length"] for d in docs) / max(1, n)
    # postings: token -> [[doc_idx, tf], ...]
    postings = {}
    for i, tf in enumerate(tf_list):
        for tok, f in tf.items():
            postings.setdefault(tok, []).append([i, f])

    idx = {
        "meta": {
            "n_docs": n,
            "avgdl": round(avgdl, 1),
            "k1": 1.5,
            "b": 0.75,
            "ngram": "cjk-bigram",
            "built_at": datetime.now().isoformat(timespec="seconds"),
        },
        "docs": docs,
        "df": dict(df),
        "postings": postings,
    }
    OUT.write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    mb = OUT.stat().st_size / 1024 / 1024
    print(f"case_index.json  {n} 案例 / {len(postings)} 个 token / avgdl {avgdl:.0f} / {mb:.2f} MB")

    top = sorted(df.items(), key=lambda kv: -kv[1])[:12]
    print("高频 token:", " ".join(f"{k}:{v}" for k, v in top))


if __name__ == "__main__":
    main()
