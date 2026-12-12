# -*- coding: utf-8 -*-
"""给 chains.py 加情境特征层（幂等）。跑一次即可。"""
import sys
from pathlib import Path

p = Path(__file__).resolve().parent / "chains.py"
s = p.read_text(encoding="utf-8")

if '"feat": features(' in s:
    print("已有情境特征层，跳过")
    sys.exit(0)

old = '''                "reason": reason,
                "raw": raw,'''
new = '''                "reason": reason,
                "feat": features(scene + action + reason),
                "raw": raw,'''
assert old in s
s = s.replace(old, new)

old2 = '''    order = sorted(range(N), key=lambda i: -scores[i])[:top]'''
new2 = '''    qfeat = set(features(text))
    if qfeat:
        for i, r in enumerate(rows):
            shared = qfeat & set(r.get("feat") or ())
            if shared:
                scores[i] += 4.0 * len(shared)
    order = sorted(range(N), key=lambda i: -scores[i])[:top]'''
assert old2 in s
s = s.replace(old2, new2)
p.write_text(s, encoding="utf-8")
print("chains.py 已打补丁：情境特征层 + 检索加成")
