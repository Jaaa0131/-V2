# -*- coding: utf-8 -*-
"""把 extracts/*.md 的「六、接口」汇总成 _index.md

为什么要它：逐集提取是分散的 122 篇，合并进 notes/ 时需要知道
「哪一集指向哪篇笔记的哪一节」，靠人肉翻 122 个文件不现实。
这里按笔记编号聚合，合并完直接照着往下写。
"""
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
EX = BASE / "extracts"
OUT = EX / "_index.md"

NOTE_FILES = {
    "11": "notes/11_自我建设_气场展示面话题.md",
    "12": "notes/12_模块_聊天技术.md",
    "13": "notes/13_模块_女性分类与需求.md",
    "14": "notes/14_模块_心法_NLP.md",
    "16": "notes/16_模块_推进流程.md",
    "17": "notes/17_模块_案例复盘.md",
    "20": "notes/20_真实聊天案例库.md",
    "30": "notes/30_亲密体验_前戏中戏后戏.md",
}

HEADER = re.compile(r"^##\s*一、\s*(.+)$", re.M)
SECTION_SIX = re.compile(r"^##\s*六、\s*接口(.*?)(?=^##\s|\Z)", re.M | re.S)
NOTE_REF = re.compile(r"notes/(\d+)")
BULLET = re.compile(r"^[-*]\s*(.+)$", re.M)


def read_title(text, stem):
    m = HEADER.search(text)
    return m.group(1).strip() if m else stem


def main():
    groups = {k: [] for k in NOTE_FILES}
    unassigned = []
    for p in sorted(EX.glob("*.md")):
        if p.name.startswith("_"):
            continue
        text = p.read_text(encoding="utf-8", errors="ignore")
        title = read_title(text, p.stem)
        m = SECTION_SIX.search(text)
        body = m.group(1) if m else ""
        refs = {}
        for line in BULLET.findall(body):
            hit = NOTE_REF.search(line)
            if not hit:
                continue
            refs.setdefault(hit.group(1), []).append(line.strip())
        if not refs:
            unassigned.append((p.stem, title))
            continue
        for num, items in refs.items():
            groups.setdefault(num, []).append((p.stem, title, items))

    lines = ["# 逐集提取索引", "",
             f"已提取 {sum(len(v) for v in groups.values())} 条接口映射，"
             f"覆盖 {len(set(x[0] for v in groups.values() for x in v))} 集。", ""]
    for num in sorted(groups, key=lambda s: int(s)):
        items = groups[num]
        if not items:
            continue
        lines.append(f"## → {NOTE_FILES.get(num, 'notes/' + num)}（{len(items)} 集）")
        lines.append("")
        for stem, title, ref_items in items:
            lines.append(f"- **{title}**  (`{stem}`)")
            for it in ref_items:
                lines.append(f"  - {it}")
        lines.append("")
    if unassigned:
        lines.append(f"## 未写接口的 {len(unassigned)} 集")
        lines.append("")
        for stem, title in unassigned:
            lines.append(f"- {title}  (`{stem}`)")
        lines.append("")

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"写入 {OUT}：{sum(len(v) for v in groups.values())} 条映射")


if __name__ == "__main__":
    main()
