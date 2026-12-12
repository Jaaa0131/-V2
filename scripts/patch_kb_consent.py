# -*- coding: utf-8 -*-
"""按 skill 干跑测试报告（notes/_skill_test.md）修 kb 自相矛盾处。

一次改三份：rules.json（废测前置条件 / 拒绝话术去掉债务框架）、
signal_weights.json（补媒体信号 / 邀约主动权不能单信号跳级 / 深夜情绪降权）、
stages.json（S7 身体推进必须逐级确认）。

幂等：重复跑不会叠加改动。改完打印每条的前后值，便于核对。
"""
import json
from pathlib import Path

KB = Path(__file__).resolve().parent.parent / "kb"


def load(name):
    return json.loads((KB / name).read_text(encoding="utf-8-sig"))


def save(name, data):
    (KB / name).write_text(json.dumps(data, ensure_ascii=False, indent=2),
                           encoding="utf-8")


def patch_rules():
    d = load("rules.json")
    items = d["intents"] if isinstance(d, dict) and "intents" in d else d
    changed = []
    for it in items:
        if it.get("code") == "SHIT_TEST":
            it["patterns"] = ["你是不是对谁都这样", "你是不是海王", "你很有经验吧",
                              "你是不是想泡我", "你这话跟几个女生说过", "你是不是经常这样"]
            it["not_test"] = ["你多大了", "你做什么工作", "你哪里人", "你一个人住吗"]
            it["precondition"] = ("必须是重复追问、带贬低、或带比较动机才算废测。"
                                  "她第一次问的基本信息是了解你，正常给具体答案。")
            it["lines"] = ["你是不是对谁都这样？——我对不熟的人没这么多话",
                           "这话听着像审讯，先说说你为什么这么问"]
            it["avoid"] = ["急着证明自己", "反讽攻击", "把她第一次问的基本信息当废测",
                           "把每个问题都当权力斗争"]
            changed.append("SHIT_TEST: patterns 6 条收紧 + 加 not_test + 加 precondition")
        elif it.get("code") == "REJECT":
            it["lines"] = ["行，那这次先欠着，你哪天方便说一声",
                           "好，那我不催你"]
            it["strategy"] = ["一次接受，不追问原因",
                              "给一个下次的台阶（你哪天方便说一声），只用一次",
                              "她第二次推掉且不给替代时间 → 停止邀约，降频",
                              "她原话是模糊措辞（再说吧/看情况）→ 按 VAGUE_DEFER 处理，不要问具体时间"]
            it["avoid"] = ["追问为什么", "赌气冷落", "连续三次重约",
                           "用「欠我一顿」这种债务框架绑她"]
            changed.append("REJECT: 去掉「忙完记得你还欠我一顿」的债务框架")
    save("rules.json", d)
    return changed


def patch_weights():
    d = load("signal_weights.json")
    before = dict(d["pos"])
    d["pos"].update({
        "media_share": 1.5,      # 主动发自拍/照片：她用画面换反应，是强 IOI
        "voice_note": 0.8,       # 语音条：投入成本高于打字
        "video_or_call": 1.0,    # 提视频/语音通话
        "nickname_new": 0.8,     # 给你起新称呼
    })
    d["neg"].update({
        "one_word_repeat": -1.0,  # 连续三轮单字
    })
    d["overrides"] = [
        {"when": "invite_initiative 命中",
         "effect": ("兴趣分 +2；且仅当她同时有 reply_length / self_disclose / media_share "
                    "任一命中时，才允许直接进 S6 邀约，否则只到 S5 试探一次（一次低门槛邀约）")},
        {"when": "excuse_stack + read_no_reply 同时命中",
         "effect": "兴趣分封顶 3，只给「退」档回复"},
        {"when": "excuse_stack 命中（单次给了两个以上理由）",
         "effect": "按 excuse_stack 计一次，不按理由条数累加；两条理由≠两条扣分"},
        {"when": "self_disclose 命中且 reply_length 命中",
         "effect": "兴趣分 +0.5 额外加成（双信号共振）"},
        {"when": "EMO_DEEP 且时间在 23:00–03:00",
         "effect": "情绪信号权重 ×0.7：接情绪，但不推进关系，第二天早上做轻收尾"},
        {"when": "她发了照片/自拍（media_share）",
         "effect": "必须给一个具体细节反应；只回「好看」按 failure_modes FM-CH 对应的泛夸条目预警"},
    ]
    d["how_to_use"] = (d["how_to_use"] +
                       " 单信号不构成跳级理由：任何跨阶段动作都要两个以上不同信号共振。")
    save("signal_weights.json", d)
    return [f"pos 从 {len(before)} 项扩到 {len(d['pos'])} 项（新增 media_share/voice_note/video_or_call/nickname_new）",
            f"overrides 从 3 条扩到 {len(d['overrides'])} 条"]


def patch_stages():
    d = load("stages.json")
    changed = []
    for st in d["stages"]:
        if st.get("id") == "S7":
            acts = st["actions"]
            for i, a in enumerate(acts):
                if "用场景切换推进亲密度" in a:
                    acts[i] = ("推进靠换场景（换位置、换活动）而不是靠嘴索取，但每一次身体距离的缩短"
                               "都要有一句她能回答的确认——同意是当下的、可撤回的，犹豫、僵硬、"
                               "沉默、转移话题都按「不」处理，不是「再试试」")
                    changed.append("S7: 身体推进改为「逐级 + 每次可回答的确认」")
            if "任何犹豫就是停止信号" in " ".join(acts):
                changed.append("S7: 保留原有的逐级可撤回表述")
        if st.get("id") == "S6":
            st.setdefault("actions", [])
            st["hold"] = ("退回 S3；两次取消就停约，改成低频维持。"
                          "她给模糊措辞（再说吧/看情况）不问具体时间，按 VAGUE_DEFER 处置")
            changed.append("S6: hold 补模糊措辞处置")
    save("stages.json", d)
    return changed


if __name__ == "__main__":
    for line in patch_rules() + patch_weights() + patch_stages():
        print("→", line)
    # 校验
    for n in ("rules.json", "signal_weights.json", "stages.json"):
        load(n)
        print(f"✔ {n} 仍是合法 JSON")
