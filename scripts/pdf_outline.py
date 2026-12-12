# -*- coding: utf-8 -*-
"""从 PDF 纯文本里抽大纲（章/节标题行），用于快速把握结构。"""
import json, re, sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
D = BASE / "data" / "pdf_text"

TARGETS = {
    "迷男方法": "魅男__速约九术新__男魅情感教育《魅惑术》__必看书籍__迷男方法.pdf.txt",
    "撩道1-5全集": "撩道1-5全集 - 舞步学院.pdf.txt",
    "气场修炼术": "魅男__速约九术新__男魅情感教育《魅惑术》__必看书籍__气场修炼术.pdf.txt",
    "1000话题": "和女生1000话题.pdf.txt",
}

HEAD = re.compile(
    r"^\s*(第[一二三四五六七八九十百零〇\d]+[章节讲课部篇]|"
    r"[一二三四五六七八九十]+[、.．]|"
    r"\d{1,2}[、.．]\s*\S|"
    r"[（(][一二三四五六七八九十]+[)）]|"
    r"Chapter\s*\d+|"
    r"【[^】]{2,20}】)"
)

for name, fn in TARGETS.items():
    p = D / fn
    if not p.exists():
        print(f"[MISS] {name}")
        continue
    text = p.read_text(encoding="utf-8")
    lines = [l.strip() for l in text.splitlines()]
    heads = []
    for i, l in enumerate(lines):
        if not l or len(l) > 40:
            continue
        if HEAD.match(l):
            heads.append(l)
    out = BASE / "data" / f"outline_{name}.txt"
    out.write_text("\n".join(heads), encoding="utf-8")
    print(f"\n===== {name} =====  {len(text)} chars, {len(lines)} lines, {len(heads)} heads")
    for h in heads[:70]:
        print("  ", h)
