# -*- coding: utf-8 -*-
"""把上一轮误写到 items 的两条失误并回 modes，并修正 patch_kb_v2 的键名（幂等）。"""
import json
import sys
from pathlib import Path

KB = Path(__file__).resolve().parent.parent / "kb"
FM = KB / "failure_modes.json"

d = json.loads(FM.read_text(encoding="utf-8-sig"))
modes = d["modes"]
ids = {m["id"] for m in modes}
moved = 0
for m in d.pop("items", []):
    if m["id"] not in ids:
        modes.append(m)
        moved += 1
FM.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
print(f"failure_modes：并入 {moved} 条，modes 共 {len(modes)} 条，键 {list(d)}")

p = Path(__file__).resolve().parent / "patch_kb_v2.py"
s = p.read_text(encoding="utf-8")
if 'd.get("items"' in s:
    s = s.replace('items = d if isinstance(d, list) else d.get("items", [])',
                  'items = d if isinstance(d, list) else d.get("modes", [])')
    s = s.replace('payload = items if isinstance(d, list) else {**d, "items": items}',
                  'payload = items if isinstance(d, list) else {**d, "modes": items}')
    p.write_text(s, encoding="utf-8")
    print("patch_kb_v2.py 键名已修正为 modes")
