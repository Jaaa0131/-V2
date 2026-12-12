# -*- coding: utf-8 -*-
"""按上下文校准 eval_set 标注。

第一版标错的根因：单句判意图。「是大一点点」「我想养猫」离开上下文全是噪声。
补了 ctx 之后逐条看，13 条要改。改的三类：

1) 中性接话 → NEUTRAL_TALK（她正常接、有信息、没梯度）
2) 自曝/分享 → IOI（她主动给你信息 = 轻 IOI，不是提问）
3) 称呼/称呼升级 → FLIRT（升级窗口，不是了解你）

用法：python scripts/relabel_eval.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "kb" / "eval_set.json"

FIX = {
    # id: (新标签, 理由)
    "ev01": ("FLIRT", "互报姓名后她问「那我叫你啥」= 称呼升级窗口，不是了解你"),
    "ev04": ("NEUTRAL_TALK", "她在接年龄差这件事，有信息没梯度"),
    "ev10": ("NEUTRAL_TALK", "她接「喝了两杯水有啥特别」说「水不是随时备着嘛」，正常接话带点调侃"),
    "ev20": ("NEUTRAL_TALK", "她接「我不喜欢胖子」说「所以啊，减肥」，立场接话，不是情绪"),
    "ev21": ("IOI", "她追问「为什么？」= 她要理由，说明她在投入"),
    "ev23": ("IOI", "她自曝「我做饭很难吃」= 主动给你缺点信息，轻 IOI"),
    "ev24": ("NEUTRAL_TALK", "她接「我特别懂事不会吵不会闹」补一句「也不会哭」，顺着聊"),
    "ev25": ("IOI", "她问你出差去哪 = 关心你的行程，轻 IOI"),
    "ev30": ("IOI", "她主动说「我想养猫」= 分享生活，轻 IOI"),
    "ev31": ("IOI", "她说「我的是恐怖小说」= 接住共同话题并补自己的，轻 IOI"),
    "ev32": ("NEUTRAL_TALK", "她答「上班啊」后补「今天有客户啊」，补充信息，中性"),
    "ev44": ("IOI", "她追问「现在还有么」= 在意你的答案，轻 IOI"),
    "ev49": ("NEUTRAL_TALK", "「哈哈哈哈哈哈哈」= 笑，正常接，无信号"),
}


def main():
    d = json.loads(EVAL.read_text(encoding="utf-8"))
    n = 0
    for it in d["items"]:
        if it["id"] in FIX:
            new, why = FIX[it["id"]]
            if it["intent"] != new:
                it["intent_v1"] = it["intent"]
                it["intent"] = new
                it["label_note"] = why
                n += 1
    EVAL.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("改动 %d 条" % n)
    from collections import Counter
    c = Counter(x["intent"] for x in d["items"])
    for k, v in c.most_common():
        print("  %-14s %d" % (k, v))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
