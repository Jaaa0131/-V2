# -*- coding: utf-8 -*-
"""第二轮一致性修复（幂等）。

修的是第二轮回归测试找出来的七处：跨文件矛盾 + 检索层缺情境特征 + 悬空引用。
每处都做存在性判断，重复跑不会叠加。
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
KB = BASE / "kb"


def load(name):
    return json.loads((KB / name).read_text(encoding="utf-8-sig"))


def save(name, data):
    (KB / name).write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def fix_stages():
    d = load("stages.json")
    signs = d["signals"]

    # 1) test_probe 里混进了「你多大了」——那是了解，不是废测（与 rules.json 的 not_test 对撞）
    old = signs["pos"].get("test_probe", "")
    if "你多大了" in old:
        signs["pos"]["test_probe"] = (
            "抛废测（你是不是对谁都这样／你身边那么多女生／你哪里值得我花时间）"
            "——本质是筛选，是兴趣的另一种形态"
        )
    signs["pos"]["basic_info_probe"] = (
        "问你年龄、城市、职业、住哪一片——她在建立你的基本信息模型，是正常了解，"
        "**不是废测**，照实答，不要用打压回"
    )

    # 2) excuse_stack 口径必须与 signal_weights 的 override 一致：单次给几个理由都只算一次
    for bucket in ("neg",):
        for k, v in signs[bucket].items():
            if k == "excuse_stack":
                signs[bucket][k] = (
                    "同一次里给出的推脱（这周忙、要加班、家里有事）——**无论几条都只算一次**；"
                    "只有隔了一轮新对话又给新理由，才重新计"
                )
    save("stages.json", d)
    print("stages.json 已修：test_probe 去「你多大了」/ 新增 basic_info_probe / excuse_stack 单次只算一次")


def fix_rules():
    p = KB / "rules.json"
    raw = p.read_text(encoding="utf-8")
    before = raw
    raw = raw.replace(
        "行，那这次先欠着，你哪天方便说一声",
        "行，那你先忙这段，等你这阵过去了我再问你一次",
    )
    if raw != before:
        p.write_text(raw, encoding="utf-8")
        print("rules.json 已修：删掉「先欠着」债务框架推荐句")
    else:
        print("rules.json：债务框架句子已不存在（跳过）")
    json.loads(p.read_text(encoding="utf-8"))


def fix_bands():
    d = load("signal_weights.json")
    adds = [
        {
            "when": "深夜（23:00–03:00）且高分只由 EMO_DEEP / 情绪类信号撑着",
            "effect": "分数段判定整体降一档再取动作：中高按中处理、高按中高处理；"
                      "夜里不邀约、不定计划，只接情绪，第二天白天再收口",
        },
        {
            "when": "她主动提见面（invite_initiative）但当晚情绪信号同时在场",
            "effect": "先接情绪、次日落地时间；当场把情绪转成约会会被她第二天后悔",
        },
    ]
    seen = {o["when"] for o in d["overrides"]}
    for o in adds:
        if o["when"] not in seen:
            d["overrides"].append(o)
    save("signal_weights.json", d)
    print(f"signal_weights.json：overrides {len(d['overrides'])} 条（时段门控已联动分数段）")


def fix_failure_modes():
    d = load("failure_modes.json")
    items = d if isinstance(d, list) else d.get("modes", [])
    ids = {i["id"] for i in items}
    new = [
        {
            "id": "FM-CH-21",
            "name": "泛夸（她发自拍只回「好看」）",
            "scene": "她主动发照片/自拍/生活照，这是投入信号，她把展示面递给你了",
            "consequence": "「好看」「真漂亮」等于没看见她，她得到的是通用反馈，"
                           "下一步她没有理由继续给你递东西；多来两次她就不发了",
            "fix": "只抓一个具体细节 + 给一个她没预料到的角度："
                   "「这张你笑得有点得意，是不是刚赢了一局」／「背景那家店我认得，你常去？」"
                   "——具体即关注，角度即你这个人",
            "source": "chat",
        },
        {
            "id": "FM-CH-22",
            "name": "把她的了解当废测打回去",
            "scene": "刚加上她问「你多大了」「做什么工作的」",
            "consequence": "用打压/反问回，她会当场判定你在防她，之后不再问任何私人问题——"
                           "兴趣在她问第一句的时候是最高的，被你亲手掐掉",
            "fix": "照实答 + 一句自带信息量的补充（「27，做后端，最近在折腾一个自己的小工具」），"
                   "答完把话头递回去一句",
            "source": "chat",
        },
    ]
    added = 0
    for n in new:
        if n["id"] not in ids:
            items.append(n)
            added += 1
    payload = items if isinstance(d, list) else {**d, "modes": items}
    save("failure_modes.json", payload)
    print(f"failure_modes.json：新增 {added} 条，共 {len(items)} 条")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    fix_stages()
    fix_rules()
    fix_bands()
    fix_failure_modes()
    for f in ("stages.json", "rules.json", "signal_weights.json", "failure_modes.json"):
        json.loads((KB / f).read_text(encoding="utf-8-sig"))
    print("四份 JSON 全部校验通过")


if __name__ == "__main__":
    main()
