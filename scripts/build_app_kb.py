# -*- coding: utf-8 -*-
"""把知识库编译成 App 内置资源（app/QGChatCoach/Resources/kb/）。

为什么不直接把 kb/*.json 拷进去：
  1. cases_clean.jsonl 里还有 note（讲师批注）与 slide（课件行）轮，App 只需要 talk。
     拷整份 = 让 2.5MB 里 40% 的噪声进包，还留着被误读的风险。
  2. 索引必须与 App 侧的语料逐字一致。直接拷 case_index.json 也是可以的，但那样
     App 与 Python 之间只靠「没人动过」维持一致；这里重算一遍并对 df/avgdl 做断言，
     差异立刻炸出来。

产物（全部进 bundle，总计 <900KB）：
  case_index.json      talk-only 语料重建的 BM25 索引
  cases.jsonl          talk-only 案例（id/source/turns）
  rules.json           20 意图（瘦身：去掉 title/purpose/sources 说明）
  signal_weights.json  权重与分数段
  stages.json          S0–S9
  failure_modes.json   50 条失误
  build_meta.json      版本、时间、语料统计、与 kb/ 的一致性摘要

用法：
    python scripts/build_app_kb.py
    python scripts/build_app_kb.py --check   # 只校验 App 资源是否已过期
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_index as BI  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
KB = BASE / "kb"
OUT = BASE / "app" / "QGChatCoach" / "Resources" / "kb"


def slim_intents(rules: dict) -> dict:
    keep = ("code", "name", "patterns", "her_state", "wants", "strategy", "lines", "avoid")
    return {
        "version": rules.get("version"),
        "intents": [{k: it.get(k, [] if k in ("patterns", "strategy", "lines", "avoid") else "") for k in keep}
                    for it in rules["intents"]],
        "global_rules": rules.get("global_rules", []),
        "tone_rules": rules.get("tone_rules", []),
    }


def slim_fm(fm: dict) -> dict:
    return {"version": fm.get("version"),
            "modes": [{k: m.get(k, "") for k in ("id", "name", "scene", "consequence", "fix")}
                      for m in fm["modes"]]}


def build():
    cases = BI.load_cases()
    docs, tf_list, slim_cases = [], [], []
    df = BI.Counter()
    for c in cases:
        text = BI.case_text(c)
        tf = BI.Counter(BI.tokens(text))
        tf_list.append(tf)
        df.update(tf.keys())
        docs.append({
            "id": c.get("id"),
            "source": c.get("source", ""),
            "module": (c.get("source", "").split("/")[1] if "/" in c.get("source", "") else ""),
            "kind": BI.case_kind(c.get("source", "")),
            "n_turns": c.get("n_turns"),
            "length": len(text),
            "stats": BI.stats_of(c),
            "her_first": (c.get("turns") or [{}])[0].get("text", "")[:40],
        })
        slim_cases.append({
            "id": c.get("id"),
            "source": c.get("source", ""),
            "turns": [t for t in c.get("turns", [])
                      if t.get("kind", "talk") == "talk" and t.get("side") in ("her", "me")],
        })

    n = len(docs)
    avgdl = round(sum(d["length"] for d in docs) / max(1, n), 1)
    postings: dict[str, list] = {}
    for i, tf in enumerate(tf_list):
        for tok, f in tf.items():
            postings.setdefault(tok, []).append([i, f])

    index = {
        "meta": {"n_docs": n, "avgdl": avgdl, "k1": 1.5, "b": 0.75, "ngram": "cjk-bigram"},
        "docs": docs,
        "df": dict(df),
        "postings": postings,
    }

    # 一致性断言：与 kb/case_index.json 必须逐值相等。不等说明有人改了 cases_clean
    # 却没重建索引，或者 case_text 的实现分叉了。
    ref_path = KB / "case_index.json"
    notes = []
    if ref_path.exists():
        ref = json.loads(ref_path.read_text(encoding="utf-8"))
        same_df = ref.get("df") == index["df"]
        same_avg = abs(float(ref["meta"]["avgdl"]) - avgdl) < 0.05
        notes.append({"kb_df_equal": same_df, "kb_avgdl_equal": same_avg,
                      "kb_avgdl": ref["meta"]["avgdl"], "app_avgdl": avgdl})
        if not (same_df and same_avg):
            print("!! App 索引与 kb/case_index.json 不一致 —— 先重建 kb 索引")
            print(f"   df 相同={same_df} avgdl {ref['meta']['avgdl']} vs {avgdl}")
            return None

    meta = {
        "built_at": "2026-12-10",
        "n_cases": n,
        "n_tokens_postings": len(postings),
        "avgdl": avgdl,
        "talk_turns_total": sum(len(c["turns"]) for c in slim_cases),
        "source_sha256": hashlib.sha256(
            (KB / "cases_clean.jsonl").read_bytes()).hexdigest()[:16],
        "consistency": notes,
    }
    return {
        "case_index.json": index,
        "cases.jsonl": None,
        "rules.json": slim_intents(json.loads((KB / "rules.json").read_text(encoding="utf-8"))),
        "signal_weights.json": json.loads((KB / "signal_weights.json").read_text(encoding="utf-8")),
        "stages.json": json.loads((KB / "stages.json").read_text(encoding="utf-8")),
        "failure_modes.json": slim_fm(json.loads((KB / "failure_modes.json").read_text(encoding="utf-8"))),
        "build_meta.json": meta,
        # 原样拷贝：检索索引由 build_reply_pairs.py 产（244 对 + postings + anchor_df），
        # 重排一次不会有任何收益，反而可能和 Python 侧对不上
        "reply_index.json": "__raw__",
    }, slim_cases


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    built = build()
    if not built:
        return 1
    payload, slim_cases = built
    OUT.mkdir(parents=True, exist_ok=True)
    total = 0
    for name, obj in payload.items():
        p = OUT / name
        if obj == "__raw__":
            body = (KB / name).read_text(encoding="utf-8")
        elif obj is None:
            body = "\n".join(json.dumps(c, ensure_ascii=False, separators=(",", ":")) for c in slim_cases)
        else:
            body = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
        if a.check:
            ok = p.exists() and p.read_text(encoding="utf-8") == body
            print(f"{'OK  ' if ok else 'STALE'} {name}  {len(body.encode('utf-8'))/1024:.0f}KB")
        else:
            p.write_text(body, encoding="utf-8")
            total += len(body.encode("utf-8"))
            print(f"  {name}  {len(body.encode('utf-8'))/1024:.0f}KB")
    if a.check:
        return 0
    print(f"\n→ {OUT}  合计 {total/1024:.0f}KB")
    print(f"   案例 {payload['build_meta.json']['n_cases']} / talk 轮 "
          f"{payload['build_meta.json']['talk_turns_total']} / avgdl {payload['build_meta.json']['avgdl']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
