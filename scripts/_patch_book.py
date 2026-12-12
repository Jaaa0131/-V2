# -*- coding: utf-8 -*-
"""手册小修：正文首行若是 H1，去掉它（避免和文章标题重复）。幂等。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\scripts\build_book.py")
t = p.read_text(encoding="utf-8")
old = '            md = p.read_text(encoding="utf-8")'
new = ('            md = p.read_text(encoding="utf-8")\n'
       '            if md.lstrip().startswith("# "):\n'
       '                md = md.lstrip().split("\\n", 1)[-1]')
if old not in t:
    print("锚点未找到")
else:
    t = t.replace(old, new, 1)
    p.write_text(t, encoding="utf-8")
    print("ok")
