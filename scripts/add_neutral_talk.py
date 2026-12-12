# -*- coding: utf-8 -*-
"""给 rules.json 补第 21 类：NEUTRAL_TALK（中性接话）。

由来：50 条评测集暴露，真实对话里约 1/3 是她正常接话 —— 有内容、不敷衍、
也不给梯度。这类原来没有归属，被硬塞进 EXPLORE 或 TOPIC_DEAD，
模型照着错标去回应就会走两个极端：当冷淡救场（点破、降频）、或当窗口硬升级。
两种都会把正常聊天推死。

用法：python scripts/add_neutral_talk.py
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "kb" / "rules.json"

ENTRY = {
    "code": "NEUTRAL_TALK",
    "name": "中性接话",
    "patterns": [],
    "her_state": "她在正常参与：接你的话、给信息、甚至顺着聊，但没有情绪起伏，也没给你梯度。"
                 "这不是冷淡，也不是窗口 —— 是「有连接、没张力」。两种可能："
                 "①她把你当正常人在聊，还没进入男女那条线；②她在等你带，但你没带。",
    "wants": "不是更多信息，是情绪上的起伏。她要的是「和你聊有点不一样」，不是「和你聊得更多」。",
    "strategy": [
        "别加信息量。聊得越正经越平淡 —— 她感觉你这个人很平",
        "每一句都得为展示价值或升级服务；否则就是消耗她的耐心",
        "她只回浅层日常（吃了吗、在上班吗）→ 判她还不会自我暴露，换浅中深三层，别在同一层磨",
        "她给的是事实（我想养猫、我做饭难吃）→ 接情绪不接事实：她说猫，你接「那你家以后得有个主子」，不是「养猫要注意什么」",
        "她顺着聊但没反问 → 这一轮主动给一个自己的判断或小故事，让她有东西接；给完就停，不追问",
        "别把中性当冷淡去救场（改话术、降频、点破「你好敷衍」）—— 那是给冷淡用的药，用错会把她推远",
        "也别把中性当窗口去升级（突然叫宝贝、突然约）—— 她没给梯度，升级就是跳档，跳档会被读成急",
        "判据：她回的长度稳定、有具体信息、不敷衍 → 这是好状态，只是没火花；下一句要给她一个能笑或能顶回来的东西",
    ],
    "strategy_src": [
        "ch-0027｜01_和女生快速升级关系的方法思维扩展篇",
        "ch-0485｜03_理论课程聊天应该如何正确的去开场",
        "ch-0138｜02_思维拓展篇深度解析女神核心需求快速吸引女神",
        "ch-0653｜05_第三术引诱术",
        "ch-0416｜03_理论课程30分钟提升你的聊天技巧必学课",
        "ch-0177｜02_聊天技巧篇三个步骤走进女人心的聊天技巧",
        "ch-0025｜01_和女生快速升级关系的方法思维扩展篇",
        "ch-0138｜02_思维拓展篇深度解析女神核心需求快速吸引女神",
    ],
    "lines": [],
    "avoid": [
        "加信息量（越聊越像百科）",
        "追问细节",
        "硬升级（叫她宝贝、直接约）",
        "当冷淡救场（点破、降频、改话术）",
        "把「嗯」和「我想养猫」归成一类",
    ],
}

# 每条策略只挂一个 ch-id：都是转述，不是跨条合并
KIND = ["转述"] * 8


def main():
    d = json.loads(RULES.read_text(encoding="utf-8"))
    codes = [x["code"] for x in d["intents"]]
    if "NEUTRAL_TALK" in codes:
        print("已存在，跳过")
        return 0
    e = dict(ENTRY)
    e["strategy_kind"] = KIND
    d["intents"].append(e)
    RULES.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已加 NEUTRAL_TALK，现共 %d 类" % len(d["intents"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
