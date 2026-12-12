"""给思维导图注入「红线与黑名单」分支（幂等）。

读 kb/unusable.json，按六类分组，生成一个顶层分支 + 六个类别子节点 + 三条硬线节点。
"""
import io
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "mindmap_data.json"
UNUSABLE = BASE / "kb" / "unusable.json"

CATS = ["成瘾链条", "创伤锚定", "边界瓦解", "成本转移", "人格贬损", "信息控制"]
CAT_DESC = {
    "成瘾链条": "把痛感做成引擎、让她越陷越深",
    "创伤锚定": "拿她已有的伤口当施工材料",
    "边界瓦解": "把「她还在场」当同意",
    "成本转移": "风险与代价全推给她",
    "人格贬损": "用打分、打压、分级定义她",
    "信息控制": "伪造身份、轨迹与履历",
}
LINES = [
    ("她说清不、起身、离开、发僵", "立即停，不再解释、不再议价"),
    ("每个具体身体动作单独确认", "撤退权提前给，她用了不复盘"),
    ("不制造内疚、不制造沉没成本、不编造", "身份与经历一律真实"),
]


def main():
    items = json.loads(UNUSABLE.read_text(encoding="utf-8"))["items"]
    by_cat = {c: [] for c in CATS}
    for it in items:
        by_cat.setdefault(it.get("cat", ""), []).append(it)

    children = []
    for c in CATS:
        its = sorted(by_cat.get(c, []), key=lambda x: -(x.get("severity") or 0))
        kids = [{"id": f"p-red-{c}-{i+1}", "label": f"{it['id']} {it['title']}",
                 "note": f"严重度 {it.get('severity')}｜{it.get('practice','')}｜替代：{it.get('today','')}"}
                for i, it in enumerate(its)]
        children.append({
            "id": "p-red-" + CATS.index(c).__str__(),
            "label": f"{c}（{len(its)} 条）",
            "cat": "红线",
            "note": f"{CAT_DESC.get(c,'')}。共 {len(its)} 条，逐条拆解见 notes/35_红线与黑名单_详解.md",
            "children": kids,
        })

    children.append({
        "id": "p-red-lines",
        "label": "三条硬线（可直接抄给 App）",
        "cat": "红线",
        "note": "｜".join(f"{a} → {b}" for a, b in LINES),
        "children": [{"id": f"p-red-line-{i+1}", "label": a, "note": b} for i, (a, b) in enumerate(LINES)],
    })

    node = {
        "id": "p-redline",
        "label": f"红线与黑名单（{len(items)} 条）",
        "cat": "红线",
        "note": "体系内 36 条不可用技术的教材化拆解：原做法 / 原话 / 他的逻辑 / 为什么今天不成立 / 判断层可留什么 / 今天怎么替代。机器层：kb/unusable.json；检索腿三：scripts/lookup_redline.py",
        "children": children,
    }

    doc = json.loads(DATA.read_text(encoding="utf-8"))
    kids = doc.get("children") or []
    kids = [k for k in kids if k.get("id") != "p-redline"]
    # 放在「已被判死的部分」之后、知识库之前
    pos = next((i for i, k in enumerate(kids) if "已被判死" in (k.get("label") or "")), None)
    if pos is None:
        kids.insert(max(len(kids) - 2, 0), node)
    else:
        kids.insert(pos + 1, node)
    doc["children"] = kids
    DATA.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"红线分支注入：{len(items)} 条 / {len(children)} 子节点 → {DATA}")


if __name__ == "__main__":
    main()
