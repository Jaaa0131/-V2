# -*- coding: utf-8 -*-
"""生成「逐集覆盖表」：清单里每集对应的模块、时长、是否已转写、归到哪篇笔记。"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
man = json.loads((BASE / "data" / "asr_manifest_full.json").read_text(encoding="utf-8"))
done = {p.stem for p in (BASE / "data" / "transcripts").glob("*.txt")}

# 模块 → 负责的笔记
NOTE_OF = {
    "3、魅男《撩术》": "notes/12 聊天技术 · notes/13 分类 · notes/16 推进",
    "5、魅男私教【魅男方法】": "notes/12 聊天技术 · notes/13 分类 · notes/16 推进",
    "7、魅男一天聊成女朋友": "notes/16 推进 · notes/17 案例",
    "2、NLP大脑升维": "notes/14 心法",
    "4、速约五术": "notes/16 推进",
    "速约九术新": "notes/13 分类 · notes/16 推进 · notes/17 案例",
    "1魅男通杀绝技": "notes/11 自我建设 · notes/16 推进",
    "10、魅男《直播聊天》": "notes/17 案例",
}

by_mod = {}
for m in man:
    by_mod.setdefault(m["mod"], []).append(m)

lines = ["# 逐集覆盖表（转写与笔记归属）", "",
         "> 自动生成。`✅` 已转写，`⬜` 排队中。这一张表决定「逐集覆盖版笔记」还要补哪些集。", ""]

for mod in sorted(by_mod, key=lambda x: -sum(i["dur_min"] for i in by_mod[x])):
    items = sorted(by_mod[mod], key=lambda i: -i["dur_min"])
    h = sum(i["dur_min"] for i in items) / 60
    fin = sum(1 for i in items if i["id"] in done)
    lines.append(f"## {mod} —— {len(items)} 集 / {h:.1f}h / 已转写 {fin} 集")
    lines.append(f"<sub>归属笔记：{NOTE_OF.get(mod, '—')}</sub>")
    lines.append("")
    lines.append("| | 时长 | 课程 | 转写 id |")
    lines.append("|---|---|---|---|")
    for i in items:
        flag = "✅" if i["id"] in done else "⬜"
        title = i["title"].replace("【更多资料", "").replace("】", "")[:46]
        lines.append(f"| {flag} | {i['dur_min']:.0f}min | {title} | `{i['id']}` |")
    lines.append("")

out = BASE / "02_逐集覆盖表.md"
out.write_text("\n".join(lines), encoding="utf-8")
print(f"written {out}  ({len(lines)} lines)")

# 汇总
tot = len(man)
fin = sum(1 for m in man if m["id"] in done)
print(f"覆盖：{fin}/{tot} 集，{sum(m['dur_min'] for m in man)/60:.1f}h 总时长")
