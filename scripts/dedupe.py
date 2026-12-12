# -*- coding: utf-8 -*-
"""跨模块去重分析：同一节课在多个模块里重复出现（不同清晰度/切片/旧版），
产出「重复矩阵」，用于决定学习顺序与跳过清单。"""
import json, re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
rows = json.loads((BASE / "data" / "inventory.json").read_text(encoding="utf-8"))

MEDIA = {".mp3", ".mp4"}
KEY = re.compile(r"[\u4e00-\u9fa5A-Za-z0-9]{2,}")


def norm(name: str) -> str:
    n = re.sub(r"【更多资料[^】]*】", "", name)
    n = re.sub(r"【公众号[^】]*】", "", n)
    n = re.sub(r"\.(mp4|mp3)$", "", n, flags=re.I)
    n = re.sub(r"^(0?\d{1,3})[\.\-、课]\s*", "", n)      # 去掉序号前缀
    n = re.sub(r"[《》【】（）()\s\-—_、，,\.。:：!！?？]+", "", n)
    return n.strip()


def module_of(path):
    p = path.split("/")
    return p[1] if len(p) > 1 else "(root)"


groups = defaultdict(list)
for r in rows:
    if r["ext"] not in MEDIA or not r["duration_s"]:
        continue
    n = norm(r["path"].split("/")[-1])
    if len(n) < 6:
        continue
    groups[n].append({
        "module": module_of(r["path"]),
        "path": r["path"],
        "min": round(r["duration_s"] / 60, 1),
        "mb": r["size_mb"],
    })

dups = {k: v for k, v in groups.items() if len({x["module"] for x in v}) > 1 and len(v) > 1}
dups = dict(sorted(dups.items(), key=lambda kv: -len(kv[1])))

print(f"共 {len(groups)} 个唯一标题，跨模块重复 {len(dups)} 组\n")
waste = 0.0
for k, v in list(dups.items())[:40]:
    mods = sorted({x["module"] for x in v})
    dup_min = sum(x["min"] for x in v)
    waste += dup_min - max(x["min"] for x in v)
    print(f"[{len(v)}x] {k[:42]}")
    for x in sorted(v, key=lambda y: y["module"]):
        print(f"      {x['min']:>5}min  {x['module'][:26]:<28} {x['path'].split('/')[-1][:52]}")

tot_dup_min = sum(sum(x["min"] for x in v) for v in dups.values())
uniq_min = sum(max(x["min"] for x in v) for v in dups.values())
print(f"\n重复内容合计 {tot_dup_min/60:.1f} 小时，去重后可省 {waste/60:.1f} 小时（{waste/60/171*100:.0f}%）")

json.dump({k: v for k, v in dups.items()}, open(BASE / "data" / "duplicates.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
