# -*- coding: utf-8 -*-
"""合并 UN-20..UN-36 扩展字段与源基字段，写出 kb/playbook_part2.json 并自检。

自检项：引文逐字命中、字段齐全、steps 3–8 且带 script ≥2、反应三档非空、hints 15、
禁用词零命中、UTF-8 无 BOM、json.load 通过。
"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from _pb2_a import CONTENT as CA, EXTRA_HINTS  # noqa: E402
from _pb2_b import CONTENT as CB  # noqa: E402

CONTENT = {}
CONTENT.update(CA)
CONTENT.update(CB)

BAN = ["不应", "不予", "不建议", "请谨慎", "仅供参考", "免责", "道德上", "你最好别"]

base = json.load(io.open(os.path.join(ROOT, "kb", "unusable.json"), encoding="utf-8"))["items"]
base_by_id = {b["id"]: b for b in base}

entries, problems = [], []
miss_quote = 0
for eid in sorted(CONTENT, key=lambda x: int(x.split("-")[1])):
    b = base_by_id[eid]
    c = CONTENT[eid]
    hints = list(b.get("match_hints") or []) + list(EXTRA_HINTS.get(eid, []))
    hints = list(dict.fromkeys(hints))[:15]
    e = {
        "id": eid, "cat": b["cat"], "title": b["title"], "practice": b["practice"],
        "quote": b["quote"], "source_file": b["source_file"], "severity": b["severity"],
        "match_hints": hints, **c,
    }
    # 引文校验
    src = os.path.join(ROOT, "extracts", b["source_file"])
    if os.path.exists(src):
        txt = io.open(src, encoding="utf-8").read()
        if b["quote"] not in txt:
            miss_quote += 1
            problems.append(f"{eid} 引文不在 {b['source_file']}")
    else:
        problems.append(f"{eid} 源文件缺失 {b['source_file']}")
    # 结构校验
    st = e.get("steps") or []
    if not (3 <= len(st) <= 8):
        problems.append(f"{eid} steps={len(st)}")
    if sum(1 for s in st if s.get("script")) < 2:
        problems.append(f"{eid} 带 script 步数不足")
    r = e.get("her_likely_reaction") or {}
    if not all(r.get(k) for k in ("high", "mid", "low")):
        problems.append(f"{eid} 反应三档不全")
    if len(hints) != 15:
        problems.append(f"{eid} hints={len(hints)}")
    blob = json.dumps(e, ensure_ascii=False)
    for w in BAN:
        if w in blob:
            problems.append(f"{eid} 出现禁用词 {w}")
    entries.append(e)

doc = {"meta": {"scope": "成本转移 / 人格贬损 / 信息控制", "count": len(entries),
                "schema": "playbook-v1",
                "note": "技术档案：保留完整执行细节与话术"},
       "entries": entries}

raw = json.dumps(doc, ensure_ascii=False, indent=2)
io.open(os.path.join(ROOT, "kb", "playbook_part2.json"), "w",
        encoding="utf-8", newline="\n").write(raw)
back = json.load(io.open(os.path.join(ROOT, "kb", "playbook_part2.json"), encoding="utf-8"))

print(f"条目 {len(back['entries'])} | 字节 {os.path.getsize(os.path.join(ROOT,'kb','playbook_part2.json')):,}")
print(f"引文命中 {len(entries)-miss_quote}/{len(entries)}")
print("步数范围", min(len(e['steps']) for e in entries), "-", max(len(e['steps']) for e in entries))
print("带 script 合计", sum(1 for e in entries for s in e['steps'] if s.get('script')))
print("BOM", raw.encode('utf-8')[:3] == b'\xef\xbb\xbf')
print("问题", len(problems))
for p in problems:
    print("  -", p)
