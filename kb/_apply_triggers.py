# -*- coding: utf-8 -*-
"""把 _triggers.py 的局面触发词写进 kb/playbook.json（幂等）。"""
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
from _triggers import TRIGGERS  # noqa: E402

P = os.path.join(ROOT, "kb", "playbook.json")
doc = json.load(io.open(P, encoding="utf-8"))
n = 0
for e in doc["entries"]:
    t = TRIGGERS.get(e["id"])
    if t:
        e["triggers"] = list(dict.fromkeys(t))
        n += 1
io.open(P, "w", encoding="utf-8", newline="\n").write(
    json.dumps(doc, ensure_ascii=False, indent=2))
print(f"写入 triggers：{n} 条 / 共 {len(doc['entries'])} 条")
missing = [e["id"] for e in doc["entries"] if not e.get("triggers")]
print("缺 triggers:", missing or "无")
