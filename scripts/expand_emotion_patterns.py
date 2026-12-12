# -*- coding: utf-8 -*-
"""扩充情绪类 patterns —— 修兜底吞掉情绪句的问题。

实测：「今天好累啊，加班到现在」被兜底判成 NEUTRAL_TALK。
兜底只看「有没有实质内容」，不看内容是什么，所以情绪句也被吞。
中性接话的回复是「顺着聊、不升级」，用在情绪句上就是冷处理。

做法：情绪走词表（可泛化），不靠整句 pattern（不可泛化）。
- EMOTIONAL  今天不顺：累 / 烦 / 委屈 / 生气 / 被骂
- EMO_DEEP   往下沉：撑不住 / 没意思 / 想哭 / 不想说话 / 失眠

两个类不重叠：EMOTIONAL 是「有事让她不爽」，EMO_DEEP 是「她自己在往下掉」。
用法：python scripts/expand_emotion_patterns.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "kb" / "rules.json"

EMOTIONAL_ADD = [
    "好累", "很累", "太累", "累死", "累成狗", "疲惫", "心累", "没力气",
    "烦死", "好烦", "很烦", "烦躁", "郁闷", "憋屈", "糟心", "不爽",
    "难过", "委屈", "生气", "气死", "被气", "不开心", "心情差", "状态不好",
    "压力大", "加班到", "被骂", "被批", "挨骂", "扣钱", "背锅",
]

EMO_DEEP_ADD = [
    "撑不住", "扛不住", "没意思", "没劲", "空落落", "不想说话", "不想理人",
    "想哭", "哭了一场", "失眠", "睡不着", "半夜醒", "醒了好几次",
    "活着没意思", "好孤独", "一个人待着", "没人懂", "自我怀疑", "我不行",
]

# EMO_DEEP 原有的宽词会让两类重复命中，挪走
MOVE_OUT_OF_DEEP = ["好累", "烦", "难受"]


def main():
    d = json.loads(RULES.read_text(encoding="utf-8"))
    got = {}
    for e in d["intents"]:
        if e["code"] == "EMOTIONAL":
            base = [p for p in e["patterns"]]
            for w in EMOTIONAL_ADD:
                if w not in base:
                    base.append(w)
            e["patterns"] = base
            got["EMOTIONAL"] = len(base)
        elif e["code"] == "EMO_DEEP":
            keep = [p for p in e["patterns"] if p not in MOVE_OUT_OF_DEEP]
            for w in EMO_DEEP_ADD:
                if w not in keep:
                    keep.append(w)
            e["patterns"] = keep
            got["EMO_DEEP"] = len(keep)
    RULES.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("EMOTIONAL %d 条 pattern / EMO_DEEP %d 条" % (got["EMOTIONAL"], got["EMO_DEEP"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
