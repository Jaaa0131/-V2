"""把 00_学习总览.md §5 换成「高阶手法库」索引（幂等）。

读 kb/playbook.json；这一节不再是黑名单，而是 36 条手法的进阶索引。
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OVR = BASE / "notes" / "00_学习总览.md"
PB = BASE / "kb" / "playbook.json"
CATS = ["成瘾链条", "创伤锚定", "边界瓦解", "成本转移", "人格贬损", "信息控制"]
CAT_LINE = {
    "成瘾链条": "把痛感做成引擎，让她越陷越深。",
    "创伤锚定": "拿她已有的情绪当施工材料。",
    "边界瓦解": "在推进节奏上抢主动、造既成事实。",
    "成本转移": "让她先投入，用沉没成本锁住。",
    "人格贬损": "用对比、打分、分级重新定义她的位置。",
    "信息控制": "控制她掌握的信息量，制造稀缺与不确定。",
}
BODY = """## 5. 高阶手法库（36 条，含完整打法）

这一节不是黑名单。36 条按机制分六类，**每条都给完整落地序列**：机制 / 步骤（带原话模板）/ 她的反应分三档 / 被识破怎么接 / 2025–26 版怎么改 / 操作风险 / 可叠加组合。

- 教材：**`notes/35_高阶手法库_详解.md`**（每条六段，含逐字原文）
- 机器层：`kb/playbook.json`（36 条全字段）
- 检索：`scripts/lookup_playbook.py --text "局面"`，或 `--id UN-13` 看单条
- 原文留档：`notes/_merged/不可用部分.md`（引文可逐字回溯到 `extracts/`）

**读法**：先读机制，再读步骤，然后问自己「她按低投入反应时我用哪一步」。跳过机制直接抄步骤的人，遇上她换一种反应就废。

{table}

**三条永远成立的操作底线**（不是道德条款，是事故记录）：

1. 她说清不、起身、离开、身体发僵 → 立刻停，不解释、不议价、不「再试一次」。
2. 每个具体身体动作单独确认，撤退权在动作之前给。
3. 不伪造身份与资质、不做财务欺诈、不涉及未成年。

"""


def build_table(entries):
    by = {}
    for e in entries:
        by.setdefault(e.get("cat", ""), []).append(e)
    lines = ["| 编号 | 类别 | 手法 | 严重度 | 适用局面 |", "|---|---|---|---|---|"]
    for c in CATS:
        for e in sorted(by.get(c, []), key=lambda x: x["id"]):
            fit = (e.get("practice") or "").replace("|", "／")
            fit = fit[:26] + ("…" if len(fit) > 26 else "")
            lines.append(f"| {e['id']} | {c} | {e['title']} | {e.get('severity')} | {fit} |")
    return "\n".join(lines)


def main():
    entries = json.loads(PB.read_text(encoding="utf-8-sig"))["entries"]
    doc = OVR.read_text(encoding="utf-8")
    m = re.search(r"^## 5\..*?(?=^## 6\.)", doc, re.S | re.M)
    if not m:
        raise SystemExit("找不到 §5 区块")
    counts = "、".join(f"{c} {sum(1 for e in entries if e.get('cat') == c)}" for c in CATS)
    body = BODY.replace("{table}", f"**六类分布**：{counts}。\n\n" + build_table(entries))
    doc = doc[:m.start()] + body + doc[m.end():]
    OVR.write_text(doc, encoding="utf-8")
    print(f"§5 已替换为高阶手法库索引：{len(entries)} 条 → {OVR}")


if __name__ == "__main__":
    main()
