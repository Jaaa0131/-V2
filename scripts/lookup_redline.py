"""红线自检：他打算做的动作 / 他说的话，是否命中「不可用部分」36 条。

用法：
    python scripts/lookup_redline.py --text "她说不想上楼，我说就坐一会儿"
    python scripts/lookup_redline.py --text "..." --top 5 --json

设计：复用 chains.py 的分词（中文 bigram），不另造检索器。
匹配信号两路叠加：
  1) match_hints 逐条子串命中（动作级的硬信号，命中一次 +3.0）
  2) 全字段 BM25（title/practice/mechanism/quote 的 bigram）
分数 <4 视为没命中——和案例库同一条口径，避免低分噪声被当成警告。
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chains import tokens  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "kb" / "unusable.json"
K1, B = 1.2, 0.6
HINT_BONUS = 3.0
FLOOR = 6.0
STRONG = 10.0


def load():
    with open(DATA, encoding="utf-8") as f:
        return json.load(f)["items"]


def doc_text(it) -> str:
    w = it.get("why_wrong") or {}
    parts = [it.get("title", ""), it.get("practice", ""), it.get("mechanism", ""),
             it.get("quote", ""), it.get("keep_judgment", ""), it.get("today", ""),
             w.get("fact", ""), w.get("boundary", ""), w.get("cost", ""),
             " ".join(it.get("match_hints") or [])]
    return "\n".join(p for p in parts if p)


def build_index(items):
    docs = [tokens(doc_text(it)) for it in items]
    df = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / max(n, 1)
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    return docs, avgdl, idf


def search(text: str, top: int = 3):
    items = load()
    docs, avgdl, idf = build_index(items)
    q = tokens(text)
    q = [t for t in q if t in idf]
    if not q:
        return []
    hits = []
    for it, d in zip(items, docs):
        tf = {}
        for t in d:
            tf[t] = tf.get(t, 0) + 1
        s = 0.0
        hints_hit = 0
        dl = len(d)
        for t in q:
            f = tf.get(t, 0)
            if not f:
                continue
            s += idf[t] * (f * (K1 + 1)) / (f + K1 * (1 - B + B * dl / avgdl))
        for h in it.get("match_hints") or []:
            if h and h in text:
                s += HINT_BONUS
                hints_hit += 1
        if s > 0:
            hits.append((s, hints_hit, it))
    hits.sort(key=lambda x: -x[0])
    return hits[:top]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    hits = search(a.text, a.top)
    strong = [(s, hh, it) for s, hh, it in hits if (hh >= 1 and s >= FLOOR) or s >= STRONG]

    if a.json:
        print(json.dumps({
            "query": a.text,
            "matched": bool(strong),
            "items": [{
                "id": it["id"], "cat": it["cat"], "title": it["title"],
                "severity": it.get("severity"), "score": round(s, 2), "hints": hh,
                "boundary": (it.get("why_wrong") or {}).get("boundary", ""),
                "fact": (it.get("why_wrong") or {}).get("fact", ""),
                "cost": (it.get("why_wrong") or {}).get("cost", ""),
                "today": it.get("today", ""),
            } for s, hh, it in strong],
        }, ensure_ascii=False, indent=2))
        return 0

    if not strong:
        print(f"未命中红线（最高分 {hits[0][0]:.2f}，未过门槛 {FLOOR} 或缺少动作级线索）"
              if hits else "未命中红线（无候选）")
        return 0

    print(f"命中 {len(strong)} 条红线：\n")
    for s, hh, it in strong:
        w = it.get("why_wrong") or {}
        why = w.get("boundary") or w.get("fact") or w.get("cost") or ""
        print(f"[{it['id']}] {it['cat']} · {it['title']}  严重度 {it.get('severity')}  分 {s:.2f}（动作线索 {hh}）")
        print(f"   原做法：{it.get('practice','')}")
        print(f"   不能用：{why}")
        print(f"   替代：{it.get('today','')}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
