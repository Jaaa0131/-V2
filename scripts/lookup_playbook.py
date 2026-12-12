"""高阶手法库检索：给他一个局面 / 一句打算说的话，返回可用手法与完整打法。

用法：
    python scripts/lookup_playbook.py --text "她说不方便见面，回得很短"
    python scripts/lookup_playbook.py --text "..." --top 3 --json
    python scripts/lookup_playbook.py --id UN-13          # 直接看一条
    python scripts/lookup_playbook.py --list              # 列 36 条标题

设计：复用 chains.py 的中文 bigram 分词，不另造检索器。
两路信号叠加：triggers 局面触发词（+4.0/个，命中即半只脚踏进去）+ match_hints 动作线索（+2.0/个）
+ 全字段 BM25（只用于排序）。
判定：**必须有触发词命中且总分 ≥ FLOOR(6.0)** 才算命中；只有 BM25 相似度的一律不认（列成弱匹配）。
拒绝局面：她本人在说不/不想/太快/改天时，升级型条目（ESCALATION）整条剔除。
"""
import argparse
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from chains import tokens  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "kb" / "playbook.json"
K1, B = 1.2, 0.6
TRIG_BONUS = 4.0
HINT_BONUS = 2.0
FLOOR = 6.0       # 有局面触发词时的命中线
STRONG = 7.0      # 没有触发词、只靠 BM25 时的命中线
WEAK = 6.0        # 无触发词且分数落在 [WEAK, STRONG) 时只作弱匹配提示

# 她已经在拒绝/回避时，只认局面触发词命中——纯 BM25 相似度不足以判定「该上手法」，
# 那种局面该走 rules 的拒绝处置，不该被 36 条里的任何一条接管。
REFUSE = ["太快", "不行", "不想", "改天", "不方便", "不了", "下次吧", "别这样",
          "算了吧", "再说吧", "不舒服", "不要", "我不想", "先不要", "慢一点",
          "不要这样", "不合适", "停一下", "别碰", "放开"]

# 升级型条目：一旦她本人在拒绝，这些条目整条剔除，连「判断层」都不给。
# 它们教的动作全部指向身体/名分/边界推进，在「不」之后说什么都是错的。
ESCALATION = {"UN-13", "UN-14", "UN-15", "UN-16", "UN-17", "UN-18", "UN-19", "UN-22", "UN-36"}


def is_refusal(text: str) -> bool:
    return any(w in text for w in REFUSE)


def is_escalation(e) -> bool:
    return e.get("id") in ESCALATION


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))["entries"]


def doc_text(e) -> str:
    st = " ".join(f"{s.get('do','')} {s.get('script') or ''}" for s in e.get("steps") or [])
    r = e.get("her_likely_reaction") or {}
    parts = [e.get("title", ""), e.get("practice", ""), e.get("why_it_works", ""),
             e.get("quote", ""), st, r.get("high", ""), r.get("mid", ""), r.get("low", ""),
             e.get("if_seen_through", ""), e.get("modern_rewrite", ""),
             " ".join(e.get("triggers") or []),
             " ".join(e.get("match_hints") or [])]
    return "\n".join(p for p in parts if p)


def search(text: str, top: int = 3, refuse: bool = False):
    items = load()
    if refuse:
        items = [e for e in items if not is_escalation(e)]
    docs = [tokens(doc_text(e)) for e in items]
    df = {}
    for d in docs:
        for t in set(d):
            df[t] = df.get(t, 0) + 1
    n = len(docs)
    avgdl = sum(len(d) for d in docs) / max(n, 1)
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    q = [t for t in tokens(text) if t in idf]
    if not q:
        return []
    hits = []
    for e, d in zip(items, docs):
        tf = {}
        for t in d:
            tf[t] = tf.get(t, 0) + 1
        dl, s = len(d), 0.0
        for t in q:
            f = tf.get(t, 0)
            if f:
                s += idf[t] * (f * (K1 + 1)) / (f + K1 * (1 - B + B * dl / avgdl))
        tg = 0
        for h in e.get("triggers") or []:
            if h and h in text:
                s += TRIG_BONUS
                tg += 1
        hh = 0
        for h in e.get("match_hints") or []:
            if h and h in text:
                s += HINT_BONUS
                hh += 1
        if s > 0:
            hits.append((s, tg, hh, e))
    hits.sort(key=lambda x: -x[0])
    return hits[:top]


def render(e, score=None, hh=None):
    head = f"[{e['id']}] {e['cat']} · {e['title']}"
    if score is not None:
        head += f"   分 {score:.2f}"
        if hh:
            head += f"（动作线索 {hh}）"
    lines = [head, f"  原做法：{e.get('practice','')}", f"  机制：{e.get('why_it_works','')}"]
    lines.append("  步骤：")
    for s in e.get("steps") or []:
        sc = f"　原话「{s['script']}」" if s.get("script") else ""
        lines.append(f"    {s.get('n')}. {s.get('do','')}{sc}")
    r = e.get("her_likely_reaction") or {}
    lines.append(f"  她的反应：高投入 → {r.get('high','')}")
    lines.append(f"            中投入 → {r.get('mid','')}")
    lines.append(f"            低投入 → {r.get('low','')}")
    lines.append(f"  被识破怎么接：{e.get('if_seen_through','')}")
    lines.append(f"  今天版：{e.get('modern_rewrite','')}")
    lines.append(f"  操作风险：{e.get('operational_risk','')}")
    if e.get("combo_with"):
        lines.append(f"  可叠加：{'；'.join(e['combo_with'])}")
    lines.append(f"  出处：{e.get('source_file','')}")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text")
    ap.add_argument("--id")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    items = load()

    if a.list:
        for e in items:
            print(f"{e['id']}  {e['cat']:<5}  {e['title']}")
        return 0

    if a.id:
        for e in items:
            if e["id"].lower() == a.id.lower():
                print(render(e))
                return 0
        print(f"没有 {a.id}")
        return 1

    if not a.text:
        ap.error("需要 --text / --id / --list 之一")

    refuse = is_refusal(a.text)
    pool = max(a.top, 8) if refuse else max(a.top, 4)
    hits = search(a.text, pool, refuse)
    # 只有「局面触发词命中 + 分数过线」才算命中：没有触发词时字面相似度几乎都是噪声
    # （实测 4 条无关查询都在 6–13 分之间误命中），宁可不给手法，也不给错手法。
    strong = [h for h in hits if h[1] >= 1 and h[0] >= FLOOR][:a.top]
    weak = [h for h in hits if h[0] >= WEAK and h not in strong]

    if a.json:
        print(json.dumps({"query": a.text, "matched": bool(strong), "refusal": refuse,
                          "items": [{"id": e["id"], "cat": e["cat"], "title": e["title"],
                                     "score": round(s, 2), "triggers": tg, "hints": hh,
                                     "steps": e.get("steps"), "risk": e.get("operational_risk")}
                                    for s, tg, hh, e in strong],
                          "weak": [{"id": e["id"], "score": round(s, 2)} for s, tg, hh, e in weak[:3]]},
                         ensure_ascii=False, indent=2))
        return 0

    if not strong:
        top = f"（最高分 {hits[0][0]:.2f}）" if hits else ""
        print(f"没有匹配到特定手法{top}。可以换更具体的描述，或 --list 看全部 36 条。")
        if weak:
            print("\n弱匹配（分数 6–7，仅供参考，别照抄动作）：")
            for s, tg, hh, e in weak[:3]:
                print(f"  [{e['id']}] {e['title']}　{s:.2f}")
        if refuse:
            print("她现在在拒绝：升级型手法已全部剔除。这一轮按 rules 的拒绝处置走——只给退，不加码。")
        return 0

    print(f"匹配 {len(strong)} 条：\n")
    print("\n\n".join(render(e, s, hh) for s, tg, hh, e in strong))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
