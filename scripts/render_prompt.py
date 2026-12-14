# -*- coding: utf-8 -*-
"""把这一局渲染成给本地模型吃的完整 prompt（Python 参考实现，与 Swift PromptAssembler 对齐）。

设计原则（大王 2026-12-10 定的方向）：
- 不喂台词，喂方法。模型拿六问自己推，不是从库里挑句子。
- 引擎只给客观信号（分数 / 阶段 / 信号明细 / 失误），意图只作参考 ——
  实测 86% 的真实句子命中不了 21 类意图，硬报意图会误导模型。
- 语气参考只留一条，且明说「别照抄」。
- record 只喂到她这一句为止：她这句之后的内容是「未来」，喂进去模型会照着演。

用法：
  python scripts/render_prompt.py --text "她说的那句"
  python scripts/render_prompt.py --eval 5          # 渲染 eval_set 前 5 条
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import engine_ref as E  # noqa: E402

# 与 PromptAssembler.swift 的 sys 逐字对齐（check_swift_constants.py 会比对）
SYSTEM = """你是中文情感聊天教练。看 <record> 里她最后说的那一句，写三条能直接发出去的回复。
<her> 标签里就是你要回的那一句，只回这一句。
落笔前在心里过这六问（别写进输出）：
1 她这句在做什么（问/答/推/拒/试探/分享/只是接话）
2 她实际要什么（不是字面意思：被懂/被带/被顶回来/被放过）
3 这阶段允许到哪（看 <method> 里的推进条件，不满足就不许提下一档）
4 谁在解释（想证明自己就输了，她质疑时不自证）
5 她给了多少（看她这句的形态，给得少就少还，别用热情补她的冷淡）
6 这句往哪推（稳 / 进 / 退 各一个方向）

只输出一个 JSON 对象，三个键 steady（=稳）/ push（=进）/ pull_back（=退），值是三条回复，前后不加任何字。

三条分工（句式也必须分开，三条说三件不同的事，不是同一句换三种语气）：
- steady：用她原话里的一个具体东西回应，陈述句，不带问号，不推进关系
- push：一个具体的动作或邀约，往前半步，陈述句，不带问号
- pull_back：说一件跟你自己有关的、和她这句沾边的事，把球轻轻放下，陈述句，不带问号
硬约束：只回她最后那一句。<record> 里更早的话只是背景，不要复述，不要拿她的话开头，不要接着上一轮往下说；每条 <=40 字；不解释自己；不连发追问；不复述课程原句。"""

RULES = """- 只依据她说过的原话，禁止替她补没说过的事、没表达过的情绪
- 每条 ≤ 40 字，是一句完整、能直接发出去的话；不许半句，不许拿她的话开头复述
- <method> 里引号内的话是课程讲解用的例句，只用来理解方向，一个字都不许抄进回复
- 不解释自己，不连发追问，不复述课程原句
- 禁止万能句：换个对象也成立的一律不写 ——「我理解」「我们聊点别的吧」「你今天过得怎么样」「最近有什么开心的事」「喝杯茶休息一下」「我们下次再聊」「你先休息一下」「我就不打扰你了」
- 禁止咨询腔追问：「你先说说你的感受」「你现在感觉怎么样」「你怎么想」「为什么」这类一律不写
- 三条方向必须真的不同：稳不是进的弱化版，退不是稳的冷淡版
- 退不是离场：不许写告别，不许写「不打扰」「先这样」「下次再说」；退是热度降一档，她这句还被接着，下一条她还能顺嘴回
- 她提了什么人、什么事、什么情绪，就接那个具体的，别绕开去讲道理
- 她说的时间、地点、数字、人名一个字都不许改：她说「明天周日」就是明天，不许换成「后天」「周末」
- 三条说三件不同的事：稳接她这句里的事，进给一个具体的新动作，退说自己的一件事"""

SIG_NAMES = {
    "reply_length": "回复变长", "reply_speed": "回得快", "ask_back": "她反问了",
    "self_disclose": "她说了自己的事", "topic_extend": "她主动延伸话题",
    "emoji_emotion": "她带情绪符号", "nickname": "她用称呼", "invite_initiative": "她主动提见面",
    "care": "她关心你", "test_probe": "她在试探你", "basic_info_probe": "她打听你的情况",
    "media_share": "她发图/视频", "voice_note": "她发语音", "video_or_call": "她打视频/电话",
    "nickname_new": "她换了新称呼", "initiates_contact": "她主动找你",
    "established_intimacy": "有既成亲密",
    "one_word": "她只回一个字", "slow_fade": "她越回越慢", "no_ask_back": "她没问回你",
    "topic_kill": "她把话题聊死了", "excuse_stack": "她连着给理由",
    "read_no_reply": "她已读不回", "cold_formal": "她用客气话",
    "third_person": "她提第三方", "one_word_repeat": "她连续只回一个字",
    "chase_probe": "她在催你 / 质问你",
}

QUESTION_TAIL = ("吗", "呢", "吧", "？", "?", "么", "嘛")


def anchor_block(her_text: str, k: int = 3, hits: list | None = None) -> str:
    """她这句里的实词清单 —— 抓手。只给词不给句子：能抄的越少，模型越得自己写。"""
    import retrieve_pairs as R
    res = R.anchors(her_text, k=k, hits=hits)
    words = res["words"]
    if not words:
        # 短句（在吗 / 人呢 / 嗯）：没有实词可接，别再叫模型「落到她这句的事上」——
        # 它只会反问（「在干嘛呢？」）或套话。这里直接给三档各自该做的事。
        return ("<anchor>\n她这句里没有能接住的实词（是叫人 / 应声 / 催一下）。"
                "三档都不许提问（不许带问号，也不许用「吗」「呢」「吧」收尾）："
                "steady 应声并交代你此刻在做什么；push 说一个具体的下一步动作；"
                "pull_back 说你此刻抽不开身、什么时候再找她。\n</anchor>")
    return ("<anchor>\n她这句里能直接接住的实词：" + " / ".join(words) +
            "\nsteady 必须至少用到其中一个，用她原本的意思（原词，或直接指着同一件事），"
            "不许换个说法绕开；push / pull_back 也各要有一个词落在这些词上。\n</anchor>")


def cases_block(hits: list, mode: str = "anchors") -> str:
    """历史示范。anchors 模式只留「接住了哪些词」，pairs 模式才给整句（实验用）。"""
    if not hits or mode != "pairs":
        # anchors 模式下不给整句；实测 pickup 多为空（好的回复常常另起一件事），
        # 硬塞「他接住的：无」只是噪声，所以这条路只留 pairs 实验用。
        return ""
    import retrieve_pairs as R
    if mode == "pairs":
        body = "\n\n".join("她：%s\n他：%s" % (h["her"], h["reply"]) for h in hits[:3])
        head = "（三对真实记录。只看他接住了她哪个东西、用什么打法；整句一个字都不许抄，句式也不许搬。）"
    else:
        rows = []
        for h in hits[:3]:
            p = R.pickup_of(h["her"], h["reply"])
            rows.append("她：%s → 他接住的：" % h["her"] + (" / ".join(p) if p else "无（他另起了一个东西）"))
        body = "\n".join(rows)
        head = "（三对真实记录，只留「他接住了哪些词」——句子全去掉了，照着词自己写。）"
    return "<cases>\n" + head + "\n" + body + "\n</cases>"


def _hits(her_text: str, rep: dict, k: int) -> list:
    import retrieve_pairs as R
    its = rep["intents"]
    intent = its[0]["code"] if its and its[0].get("via") != "fallback" else None
    return R.search(her_text, k=k, intent=intent, band=rep["score"]["band"])


def _her_form(her_text: str, rep: dict) -> str:
    """她这句的形态 —— 模型判「她给了多少」的唯一依据。"""
    n = len(re.sub(r"\s", "", her_text))
    size = "很短（%d 字）" % n if n <= 5 else ("中等（%d 字）" % n if n <= 20 else "偏长（%d 字）" % n)
    gave = []
    if rep["features"].get("self_disclose"):
        gave.append("她说了自己的事")
    if rep["features"].get("topic_extend"):
        gave.append("她主动延伸了话题")
    if rep["features"].get("chase_probe"):
        gave.append("她在催或质问——这是施压，不是关心，别按升温接")
    return "%s，%s" % (size, "、".join(gave) if gave else "只有这句话本身，没多给")


def method_block(rep: dict) -> str:
    """与 PromptAssembler.methodBlock 同构：这一局的判断依据。"""
    sc, st = rep["score"], rep["stage"]
    its = rep["intents"]
    out = []

    head = "意图=%s %s" % (its[0]["code"], its[0]["name"]) if its and its[0].get("via") != "fallback" else "意图=未分类"
    out.append("局面：%s / 阶段=%s %s / 兴趣分 %s（%s）"
               % (head, st["id"], st["name"], sc["raw"], sc["band"]))

    # 她给了多少：放在最前 —— clip 从尾部截，放末尾会被砍掉，而这正是模型判投入度的唯一依据
    out.append("她给了多少：%s" % _her_form(rep["last_her"], rep))

    if its and its[0].get("via") != "fallback":
        it = its[0]
        out.append("她这句在做什么：%s" % it["her_state"])
        out.append("她想要：%s" % it["wants"])
        if it["strategy"]:
            out.append("怎么接：%s" % " → ".join(it["strategy"][:3]))
        if it["avoid"]:
            out.append("别做：%s" % " / ".join(it["avoid"][:4]))
    else:
        out.append("未分类是常态——21 类意图只覆盖强信号，日常句子大多在这里。别硬套模板，按下面四分自己判：")
        out.append("· 说事（有具体的人 / 事 / 时间）→ 接住这件事，补一个具体细节或画面，不提问")
        out.append("· 说感受（烦、累、委屈、开心、乱）→ 先站她这边一句，再给一个轻的出口，不追问原因")
        out.append("· 只是接话（嗯、哈哈、表情、几个字）→ 给一个画面或换话题，不提问，不硬找话")
        out.append("· 在顶你 / 设规矩（命令、挑刺、玩笑式贬你、抢你的话）→ 顶回去或顺着演，一句就够，不解释不道歉")
        out.append("别做：连环问 / 追问原因 / 把闲话当信号 / 用换个人也成立的通用话术")

    if st.get("goal"):
        out.append("这一阶段的目标：%s" % st["goal"])
    if st.get("actions"):
        out.append("该做的动作：%s" % " / ".join(st["actions"][:3]))
    if st.get("advance_condition"):
        out.append("推进条件（不满足就别提下一档的事）：%s" % st["advance_condition"])

    out.append("回复要贴着她这一句的具体内容——她提了什么人、什么事、什么情绪，就接那个，别给通用好听话。")
    return "\n".join(out)


def render(her_text: str, record: list | None = None, hour: int | None = None,
           tone_ref: str | None = None,
           anchor_k: int = 0, rag: int = 0, rag_mode: str = "anchors") -> str:
    """不传 anchor_k / rag 时，输出必须与改动前逐字节相同（基线快照在 local/_prompt_baseline.txt）。"""
    rep = E.analyze(her_text, hour=hour)
    ablock, cblock = "", ""
    if anchor_k or rag:
        hits = _hits(her_text, rep, max(anchor_k, rag, 3))
        if anchor_k:
            ablock = anchor_block(her_text, anchor_k, hits)
        if rag:
            cblock = cases_block(hits[:rag], rag_mode)

    parts = [
        SYSTEM,
        "<her>" + her_text + "</her>",
        *([ablock] if ablock else []),
        *([cblock] if cblock else []),
        "<method>\n" + method_block(rep) + "\n</method>",
    ]
    if tone_ref:
        parts.append("<tone_ref>\n（只校准语气和长度，句子自己写，别照抄）\n" + tone_ref + "\n</tone_ref>")
    if rep["failures"]:
        parts.append("<watch>\n" + "；".join("%s %s" % (f["id"], f["name"])
                                             for f in rep["failures"]) + "\n</watch>")
    parts.append("<rules>\n" + RULES + "\n</rules>")
    parts.append("<record>\n" + ("\n".join((record or [])[-8:]) or "她：" + her_text) + "\n</record>")
    parts.append("<out>只输出那一个 JSON 对象（稳 / 进 / 退 三个键），不要别的字，不要代码围栏。</out>")
    return "\n\n".join(parts)


def _opt(argv: list, name: str, cast=int, default=None):
    if "--" + name in argv:
        return cast(argv[argv.index("--" + name) + 1])
    return default


def main():
    argv = sys.argv[1:]
    anchor_k = _opt(argv, "anchor", int, 0)
    rag = _opt(argv, "rag", int, 0)
    rag_mode = _opt(argv, "rag-mode", str, "anchors")
    if "--eval" in argv:
        n = int(argv[argv.index("--eval") + 1])
        d = json.loads((ROOT / "kb" / "eval_set.json").read_text(encoding="utf-8"))
        for it in d["items"][:n]:
            # 只喂到当前句为止 —— ctx 里她这句之后的内容是「未来」，喂进去模型会照着演
            cut = it.get("ctx_index", len(it.get("ctx", [])) - 1) + 1
            rec = ["%s：%s" % ("她" if t["side"] == "her" else "我", t["text"])
                   for t in it.get("ctx", [])[:cut]]
            print("=" * 70)
            print("【%s】标注 %s｜她：%s" % (it["id"], it["intent"], it["her"]))
            print("=" * 70)
            print(render(it["her"], rec, anchor_k=anchor_k, rag=rag, rag_mode=rag_mode))
            print()
        return 0
    if "--text" in argv:
        t = argv[argv.index("--text") + 1]
        print(render(t, anchor_k=anchor_k, rag=rag, rag_mode=rag_mode))
        return 0
    print(__doc__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
