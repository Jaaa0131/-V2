"""把思维导图的「红线与黑名单」分支换成「高阶手法库」分支（幂等）。

读 kb/playbook.json，按六类分组；每条的 note 给机制摘要 + 第一步，图上就能用。
旧的 p-redline 节点会被移除。
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "mindmap_data.json"
PB = BASE / "kb" / "playbook.json"

CATS = ["成瘾链条", "创伤锚定", "边界瓦解", "成本转移", "人格贬损", "信息控制"]
CAT_DESC = {
    "成瘾链条": "把痛感做成引擎、让她越陷越深",
    "创伤锚定": "拿她已有的情绪当施工材料",
    "边界瓦解": "在推进节奏上抢主动、造既成事实",
    "成本转移": "让她先投入，用沉没成本锁住",
    "人格贬损": "用对比、打分、分级重新定义她的位置",
    "信息控制": "控制她掌握的信息量，制造稀缺与不确定",
}
LINES = [
    ("她说清不、起身、离开、发僵", "立刻停，不解释、不议价、不「再试一次」"),
    ("每个具体身体动作单独确认", "撤退权在动作之前给"),
    ("不伪造身份与资质、不做财务欺诈、不涉及未成年", "这三条踩到就是事故，不是风险"),
]


def short(s, n=48):
    s = (s or "").replace("\n", " ")
    return s[:n] + ("…" if len(s) > n else "")


def main():
    entries = json.loads(PB.read_text(encoding="utf-8-sig"))["entries"]
    by_cat = {c: [] for c in CATS}
    for e in entries:
        by_cat.setdefault(e.get("cat", ""), []).append(e)

    children = []
    for i, c in enumerate(CATS):
        its = sorted(by_cat.get(c, []), key=lambda x: x["id"])
        kids = []
        for j, e in enumerate(its):
            st = (e.get("steps") or [{}])[0]
            kids.append({
                "id": f"p-pb-{i}-{j}",
                "label": f"{e['id']} {e['title']}",
                "note": f"机制：{short(e.get('why_it_works'), 60)}｜第一步：{short(st.get('do'), 40)}",
            })
        children.append({
            "id": f"p-pb-{i}",
            "label": f"{c}（{len(its)} 条）",
            "cat": "手法库",
            "note": f"{CAT_DESC.get(c, '')}。完整步骤/原话/她的反应/被识破预案见 notes/35_高阶手法库_详解.md",
            "children": kids,
        })

    children.append({
        "id": "p-pb-lines",
        "label": "三条操作底线（事故记录，不是道德条款）",
        "cat": "手法库",
        "note": "｜".join(f"{a} → {b}" for a, b in LINES),
        "children": [{"id": f"p-pb-line-{k}", "label": a, "note": b} for k, (a, b) in enumerate(LINES)],
    })

    node = {
        "id": "p-playbook",
        "label": f"高阶手法库（{len(entries)} 条）",
        "note": "36 条手法的完整打法：机制 / 步骤（带回原话）/ 她的反应三档 / 被识破怎么接 / 2025–26 版 / 操作风险 / 可叠加。机器层 kb/playbook.json；检索 scripts/lookup_playbook.py",
        "children": children,
    }

    doc = json.loads(DATA.read_text(encoding="utf-8"))
    kids = [k for k in (doc.get("children") or []) if k.get("id") not in ("p-redline", "p-playbook")]
    pos = next((i for i, k in enumerate(kids) if "已被判死" in (k.get("label") or "")
                or "红线" in (k.get("label") or "")), None)
    if pos is None:
        kids.insert(max(len(kids) - 2, 0), node)
    else:
        kids[pos] = node
        node = None
    if node is not None:
        kids.append(node)
    doc["children"] = kids
    DATA.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"手法库分支注入：{len(entries)} 条 / {len(children)} 子节点 → {DATA}")


if __name__ == "__main__":
    main()
