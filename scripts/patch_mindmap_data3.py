# -*- coding: utf-8 -*-
"""导图收口补丁（幂等）：
1. 修两处与合并稿冲突的旧注释（情绪机制、案例库文件名）
2. 新增「全库十条结论」分支（对应 notes/00_学习总览.md §2）
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "mindmap_data.json"

TEN = [
    ("仪表盘是她的投入", "回应长度 / 主动性 / 是否追问。任何打分表、IOI 计数、类型标签都只是辅助量：「秒回但只有一个字」读作她闲，不是她热。"),
    ("顺序大于话术", "对的人在对的阶段说对的话。同一句「今晚出来吗」，她有兴趣时是效率，还没定向时是压力。学的是判阶段，不是记句子。"),
    ("前二十句决定归类", "朋友 / 情人 / 老公。归错极难改——开场不是热身，是定型。"),
    ("拒绝看形态不看内容", "带表情的「不要」多是矜持或议价；干巴的、连续两条无表情是真退。「不」是让你改动作的信号，不是障碍也不是要越过的东西。"),
    ("升级靠她的动能", "她投入 → 她替你合理化 → 她才往前走。你只给台阶、读刻度。动能不足强行升级，遇到的一定是 LD，且关系后退一格。"),
    ("表达层可练，规则具体", "我/你/我们换着用；每句一个反问；陈述句带模糊词更好接；去主语＝试探，加「咱俩」＝升档。但这层只放大真值，不造值。"),
    ("身体推进单独确认", "位置→手→拥抱→吻→说清到哪一步可停。犹豫 / 僵硬 / 沉默超三秒 / 转移话题全部按「不」。撤退权提前给，她用了不复盘。"),
    ("吸引之后的卡点多是安全感", "她开始躲、拖、说太快了，八成在评估「会不会难堪、会不会传出去、拒绝了他会不会翻脸」。这时的问题是她信不信你。"),
    ("世界观不可证伪", "「假性 IOD / 假性拒绝 / 象征性抵抗 / 她其实想要」把每个「不」都吸收。只能当假设库：判断链可用，结论不可信。"),
    ("自我建设＝可验证的小胜", "小胜 + 真实生活密度 + 一个讲得清的身份。包装的成本结构决定它必然反噬：要维护就得加码，穿帮时真的也一起作废。"),
]


def main():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    kids = d.setdefault("children", [])

    for c in kids:
        if c.get("id") == "p1":
            for k in c.get("children") or []:
                if k.get("label", "").startswith("解除大脑封印"):
                    k["note"] = ("情绪只有两个源头：信念与预期不匹配 / 能力不够。处理顺序 命名→抽离→判源头→分头处理；"
                                 "峰值上不做思考（两条脑回路不能并行）。旧稿「情绪由解释决定」已被合并稿推翻。")
        if c.get("id") == "p6":
            for k in c.get("children") or []:
                if "长截图" in k.get("label", ""):
                    k["note"] = ("186 张图里数十张四万像素级长聊天记录，已 OCR 并按左右说话人整理为 "
                                 "kb/cases_clean.jsonl（29 段 / 9389 轮），索引 kb/case_index.json，检索 scripts/retrieve.py。")

    node = {
        "id": "p-ten",
        "label": "全库十条结论",
        "cat": "结论",
        "note": "128 篇提取、9 份合并稿里跨模块一致的十条。其余内容都是这十条的展开或反例。详见 notes/00_学习总览.md §2。",
        "children": [{"id": f"p-ten-{i}", "label": f"{i}. {t}", "note": n} for i, (t, n) in enumerate(TEN, 1)],
    }
    for i, c in enumerate(kids):
        if c.get("id") == node["id"]:
            kids[i] = node
            break
    else:
        kids.insert(0, node)

    DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    def count(n):
        return 1 + sum(count(c) for c in n.get("children") or [])

    print(f"节点 {count(d)} / 顶层 {len(kids)}")


if __name__ == "__main__":
    main()
