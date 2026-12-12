# -*- coding: utf-8 -*-
"""一次性：README 数字与目录说明同步到手法库版本（幂等）。"""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
P = os.path.join(ROOT, "README.md")
t = io.open(P, encoding="utf-8").read()

pairs = [
 ("notes/            人读：00 总览、10–30 主题、35 红线详解、40 题库、_merged/ 逐集深度稿",
  "notes/            人读：00 总览、10–30 主题、35 高阶手法库、40 题库、_merged/ 逐集深度稿"),
 ("- **7 篇**主题笔记（9.6 万字）、**300 题**自测（含 24 题红线识别）",
  "- **7 篇**主题笔记（9.6 万字）、**312 题**自测（含 36 题手法运用）"),
 ("- **36 条**不可用操控手法：教材详解 `notes/35_红线与黑名单_详解.md` + 结构化 `kb/unusable.json` + 原文留档 `notes/_merged/不可用部分.md`",
  "- **36 条**高阶手法（技术档案）：详解 `notes/35_高阶手法库_详解.md` + 结构化 `kb/playbook.json`"
  "（机制／步骤／原话／三档反应／被识破／今天版／风险）+ 检索 `scripts/lookup_playbook.py`；"
  "旧「判死」版留档 `notes/_backup_35_红线与黑名单_详解.md`"),
]
n = 0
for a, b in pairs:
    if a in t:
        t = t.replace(a, b)
        n += 1

io.open(P, "w", encoding="utf-8", newline="\n").write(t)
print("替换", n, "处")
for line in t.split("\n"):
    if "312" in line or "高阶手法库" in line:
        print(" -", line[:90])
