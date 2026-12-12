"""把 playbook_part1.json / playbook_part2.json 合并成 kb/playbook.json（幂等）。

字段规格见各 part 的生成要求：
  id cat title practice quote source_file severity match_hints
  why_it_works  steps[{n,do,script}]  her_likely_reaction{high,mid,low}
  if_seen_through  modern_rewrite  operational_risk  combo_with[]

用法：python scripts/merge_playbook.py [--check]
  --check 只校验不写盘
"""
import argparse
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
KB = BASE / "kb"
SRC = [KB / "playbook_part1.json", KB / "playbook_part2.json"]
OUT = KB / "playbook.json"

CATS = ["成瘾链条", "创伤锚定", "边界瓦解", "成本转移", "人格贬损", "信息控制"]
REQUIRED = ["id", "cat", "title", "practice", "quote", "why_it_works", "steps",
            "her_likely_reaction", "if_seen_through", "modern_rewrite", "operational_risk"]


def load_entries(p):
    data = json.loads(p.read_text(encoding="utf-8-sig"))
    return data["entries"] if isinstance(data, dict) else data


def validate(e):
    miss = [k for k in REQUIRED if not e.get(k)]
    if miss:
        return f"缺字段 {miss}"
    st = e["steps"]
    if not isinstance(st, list) or not (3 <= len(st) <= 8):
        return f"steps 步数 {len(st) if isinstance(st, list) else 'N/A'}（要求 3–8）"
    if sum(1 for s in st if s.get("script")) < 2:
        return "带原话的步骤少于 2 个"
    r = e["her_likely_reaction"]
    if not all(r.get(k) for k in ("high", "mid", "low")):
        return "her_likely_reaction 三档不全"
    if len(e.get("match_hints") or []) < 8:
        return f"match_hints 只有 {len(e.get('match_hints') or [])} 个（建议 15）"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    entries, seen, bad = [], set(), []
    for p in SRC:
        if not p.exists():
            bad.append(f"{p.name} 不存在")
            continue
        for e in load_entries(p):
            err = validate(e)
            if err:
                bad.append(f"{e.get('id')}: {err}")
                continue
            if e["id"] in seen:
                bad.append(f"{e['id']}: 重复")
                continue
            seen.add(e["id"])
            entries.append(e)

    entries.sort(key=lambda x: int(re.sub(r"\D", "", x["id"]) or 0))
    counts = {c: sum(1 for e in entries if e["cat"] == c) for c in CATS}
    print(f"合并 {len(entries)} 条 / 期望 36 | 分类 " + " ".join(f"{c}{n}" for c, n in counts.items()))
    if bad:
        print("问题：")
        for b in bad:
            print("  -", b)
    if a.check:
        return 1 if bad else 0

    doc = {
        "meta": {
            "title": "高阶手法库 · 36 条",
            "note": "技术知识库：保留完整执行细节与话术（机制 / 步骤 / 她的反应 / 被识破预案 / 今天版 / 操作风险）",
            "count": len(entries),
            "categories": counts,
            "source": "kb/unusable.json 扩展（原 36 条留档不动）",
        },
        "entries": entries,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"→ {OUT}  {OUT.stat().st_size:,} B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
