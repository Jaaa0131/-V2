"""把 00_学习总览.md §5 从「三条典型」升级成 36 条六类索引表（幂等）。

读 kb/unusable.json；保留原文的判死说明与三条硬线，替换中间部分。
"""
import io
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OVR = BASE / "notes" / "00_学习总览.md"
UNUSABLE = BASE / "kb" / "unusable.json"
CATS = ["成瘾链条", "创伤锚定", "边界瓦解", "成本转移", "人格贬损", "信息控制"]
CAT_LINE = {
    "成瘾链条": "把痛感做成引擎，让她越陷越深。",
    "创伤锚定": "拿她已有的伤口当施工材料。",
    "边界瓦解": "把「她还在场」当同意。",
    "成本转移": "风险与代价全推给她。",
    "人格贬损": "用打分、打压、分级来定义她。",
    "信息控制": "伪造身份、轨迹与履历。",
}
NEW_BODY = """## 5. 已被判死的部分（为什么必须有这一节）

`_merged/不可用部分.md` 里 36 条不是「过时的技巧」，是**不能用的技术**。逐条拆解在 **`notes/35_红线与黑名单_详解.md`**（每条：原做法 / 原话 / 他的逻辑 / 为什么今天不成立 / 判断层能留什么 / 今天怎么替代），机器层在 `kb/unusable.json`，自检用 `scripts/lookup_redline.py`。

**判死的是动作层，不是判断层**：她这么做的含义、谁在投资、窗口在哪——这些仍然成立，是 1663 条判断链的来源；不能用的是动作。三层判据分别是事实错（机制本身站不住）、越界违法（同意、欺诈、隐私）、反噬自己（今天的可核验环境里先毁掉你的信誉）。

{table}

**为什么留档而不是删掉**：因为要能识别。这 36 条给了识别清单 12 条、自检 8 条——你在别人身上、在自己身上看到这些动作，能立刻命名它。删除等于让它们隐形。

**今天的三条硬线**（写进所有主题稿与 skill）：
1. 她说清不、起身、离开、发僵 → 立即停，不再解释、不再议价。
2. 每个具体身体动作单独确认，撤退权提前给。
3. 不制造内疚、不制造沉没成本、不编造身份与经历。

"""


def build_table(items):
    by = {}
    for it in items:
        by.setdefault(it.get("cat", ""), []).append(it)
    lines = ["| 编号 | 类别 | 一条话 | 严重度 | 判断层 |", "|---|---|---|---|---|"]
    for c in CATS:
        for it in sorted(by.get(c, []), key=lambda x: x["id"]):
            keep = it.get("keep_judgment", "")
            keep = "可留" if keep and keep.strip() != "无可留" else "无"
            lines.append(f"| {it['id']} | {c} | {it['title']} | {it.get('severity')} | {keep} |")
    return "\n".join(lines)


def main():
    items = json.loads(UNUSABLE.read_text(encoding="utf-8"))["items"]
    doc = OVR.read_text(encoding="utf-8")
    table = build_table(items)
    m = re.search(r"^## 5\..*?(?=^## 6\.)", doc, re.S | re.M)
    if not m:
        raise SystemExit("找不到 §5 区块")
    body = NEW_BODY.replace("{table}", f"**按类看**（{len(items)} 条，类别计数：" +
                            "、".join(f"{c} {len([i for i in items if i.get('cat')==c])}" for c in CATS) + "）：\n\n" + table)
    doc = doc[:m.start()] + body + doc[m.end():]
    OVR.write_text(doc, encoding="utf-8")
    print(f"§5 已替换：{len(items)} 条 → {OVR}")


if __name__ == "__main__":
    main()
