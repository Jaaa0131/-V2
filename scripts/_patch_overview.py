# -*- coding: utf-8 -*-
"""在 00_学习总览 的三层表里补一行「练习层」，幂等。"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
p = Path(r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\notes\00_学习总览.md")
t = p.read_text(encoding="utf-8")
anchor = "| 机器层 |"
row = ("| **练习层** | `notes/40_自测题库.md` | 180 道「她这么做，你怎么处理·为什么」——"
       "遮住答案自己想一遍再对 | 读完一个模块后检验是不是真会了；答不出「因为」就回去补哪一节 |\n")

if "40_自测题库" in t:
    print("已有练习层，跳过")
else:
    i = t.find(anchor)
    assert i > 0, "锚点未找到"
    p.write_text(t[:i] + row + t[i:], encoding="utf-8")
    print("已插入练习层行，文件", len(p.read_text(encoding="utf-8")), "字符")
