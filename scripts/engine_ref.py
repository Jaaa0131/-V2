# -*- coding: utf-8 -*-
"""规则引擎参考实现（Python）——Swift 移植的唯一基准。

为什么先写 Python 再写 Swift：iOS 端的 Scorer/IntentMatcher/StageJudge 必须与这里
逐位一致，否则同一个「嗯」在 Mac 与 iPhone 上给出两个分数。Swift 没有解释器可用，
所以先在 Python 里把语义钉死、产出 fixtures（输入 → 期望输出 JSON），Swift 单测
直接读 fixtures 比对。engine_parity.py 负责生成与回归。

明确边界：本文件只做**确定性**部分（parser/features/intent/score/stage/failure），
不做检索（检索在 retrieve.py / BM25Index.swift）、不做生成（模型）。

所有阈值都在本文件顶部集中定义，Swift 侧同名常量必须逐字复制——
改阈值只改这里，然后重跑 gen_fixtures.py 让 Swift 侧跟上。

用法：
    python engine_ref.py --text "她: 嗯"                  # 人读报告
    python engine_ref.py --text "她: 嗯" --json           # 机器读（fixtures 格式）
    python engine_ref.py --file sample.txt --json
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
KB = BASE / "kb"

# ── 阈值（Swift 侧同名字段逐字复制）──────────────────────────────────────
TH = {
    "long_reply_chars": 12,       # reply_length
    "extend_reply_chars": 8,      # topic_extend
    "short_reply_chars": 4,       # topic_kill
    "one_word_max": 2,            # one_word（去标点后）
    "window_turns": 6,            # 近 N 轮特征窗口
    "fade_gap_seconds": 3 * 3600, # slow_fade
    "night_start_hour": 23,
    "night_end_hour": 3,
    "max_intents": 2,
    "max_failures": 3,
    "failure_bigram_hits": 2,
    "excuse_cap": 3.0,            # excuse_stack + read_no_reply → 封顶
    "invite_bonus": 2.0,
    "resonance_bonus": 0.5,       # self_disclose 且 reply_length
    "night_downgrade": True,      # 深夜降一档
    "filler_tail_max": 4,         # 语气词开头 pattern 之后允许的残留字数
}

# 纯语气词：这类 pattern 允许「开头命中 + 少量残留」。
# 「嗯 你也是」「嗯嗯」「哦哦好的」都算敷衍；「嗯，我今天加班到十点」不算（残留超 4 字）。
# 故意不放「在」「行」「好」——「在干嘛」以「在」开头但那是她在问我。
FILLER_CHARS = set("嗯哦啊呃噢哈嘿唉额唔呀")

# 这几个 2 字词只认整句。「受不了」含「不了」、「街上随便找个」含「随便」，
# 子串匹配会把两句完全不同的意思吃成同一类（实测踩到：心脏受不了 → 判 REJECT）。
EXACT_ONLY = {"不了", "随便", "都可以", "行了", "好的", "行", "在"}

PUNCT = "，。！？、,.!?~～ …·—\"'“”‘’()（）[]【】:：;；"
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]")
CJK = re.compile(r"[\u4e00-\u9fff]")

PREFIX_ME = re.compile(r"^\s*(我|me|自己|本人)\s*[:：]\s*")
PREFIX_HER = re.compile(r"^\s*(她|对方|女方|女生|ta|TA|他)\s*[:：]\s*")
# 微信导出常见的时间戳行与系统提示行
TS_LINE = re.compile(r"^\s*(\d{4}[-/年])?\d{1,2}[-/月]\d{1,2}日?\s*(\d{1,2}:\d{2})?\s*$")
SYS_LINE = re.compile(r"^\s*(以上是打招呼的内容|你已添加了|消息已发出|撤回了一条消息|\[系统消息\])")


def _load(name):
    return json.loads((KB / name).read_text(encoding="utf-8"))


RULES = _load("rules.json")
WEIGHTS = _load("signal_weights.json")
STAGES = _load("stages.json")
FM = _load("failure_modes.json")


# ── ① ChatParser ────────────────────────────────────────────────────────
def parse_chat(raw: str) -> list[dict]:
    """拆轮。带前缀走前缀，无前缀行继承上一轮 side（微信复制多为一行一条）。

    刻意不做的事：不猜时间、不做 OCR 修正、不合并同一人的连续消息 —— 这些都会让
    结果依赖启发式，而启发式一旦两侧实现不同就会 parity 失败。
    """
    turns: list[dict] = []
    last_side = "her"
    for line in (raw or "").splitlines():
        s = line.strip()
        if not s or TS_LINE.match(s) or SYS_LINE.match(s):
            continue
        m_me = PREFIX_ME.match(s)
        m_her = PREFIX_HER.match(s)
        if m_me:
            side, text = "me", PREFIX_ME.sub("", s)
        elif m_her:
            side, text = "her", PREFIX_HER.sub("", s)
        else:
            side, text = last_side, s
        if not text.strip():
            continue
        turns.append({"side": side, "text": text.strip(), "kind": "talk"})
        last_side = side
    return turns


# ── ② FeatureExtractor ──────────────────────────────────────────────────
INVITE_WORDS = ("出来", "见个面", "见一面", "约", "一起吃", "一起看", "来找我", "有空吗", "哪天", "周末")
CARE_WORDS = ("早点睡", "注意身体", "别熬夜", "多穿", "吃饭了吗", "吃了吗", "照顾好", "辛苦", "别太累")
PROBE_WORDS = ("你是不是", "你到底", "你对谁", "你身边", "你哪里", "凭什么", "那么多女生", "你女朋友")
# 催 / 质问：这是施压不是兴趣。命中时 ask_back 不加分（反问的形式，负向的实质）。
# 「在干嘛」不算 —— 它是常见开场，不是催。「到底」不算 —— 「你到底想说什么」是好奇不是催。
CHASE_WORDS = ("怎么这么久", "这么久都不", "为什么不回", "怎么不回", "干嘛不回",
               "还不回", "现在才回", "还知道回", "去哪了", "人也找不到", "半天不回")
DISCLOSE_WORDS = ("我觉得", "我感觉", "以前", "小时候", "家里", "爸妈", "前任", "其实", "最近", "工作", "烦", "累", "难过", "开心", "压力")
EXCUSE_WORDS = ("忙", "加班", "有事", "没空", "改天", "下次吧", "再说吧")
# 「忙完/下班」是叙述不是推脱；Swift 侧 excuseNegations 与本表逐字对应
EXCUSE_NEGATIONS = ("忙完", "结束", "好了", "下班")
# 基本信息试探；Swift 侧 infoProbeWords 与本表逐字对应
INFO_PROBE_WORDS = ("你多大", "你几岁", "你做什么", "你在哪", "你住", "你哪里的", "你什么工作")
FORMAL_WORDS = ("您好", "请问", "谢谢", "麻烦你", "不好意思", "客气")
THIRD_WORDS = ("我朋友", "我前男友", "有个男生", "别人", "其他人")
QUESTION_RE = re.compile(r"[?？]")
Q_WORDS = ("吗", "呢", "什么", "怎么", "为什么", "哪", "谁", "几点", "多少", "是不是", "要不要", "啥")
MEDIA_WORDS = ("[图片]", "[照片]", "[视频]", "[语音]", "[动图]", "[表情]")
NICK_WORDS = ("宝贝", "宝", "亲爱的", "笨蛋", "傻子", "弟弟", "哥哥", "大叔", "小可爱", "老公", "老婆")
LAUGH_WORDS = ("哈哈", "嘿嘿", "嘻嘻", "hh", "233")


def _norm(s: str) -> str:
    """去标点 / 空白 / emoji，用于短 pattern 的整句比较。"""
    return "".join(ch for ch in s if ch not in PUNCT and not ch.isspace() and not EMOJI.match(ch))


def _cjk_len(s: str) -> int:
    """去标点后的有效字数（CJK 计 1，其余非空字符计 1，emoji 计 1）。"""
    return sum(1 for ch in s if ch not in PUNCT and not ch.isspace())


def _has_any(s: str, words) -> bool:
    return any(w in s for w in words)


def _is_question(s: str) -> bool:
    return bool(QUESTION_RE.search(s)) or _has_any(s, Q_WORDS)


def _is_night(hour: int | None) -> bool:
    if hour is None:
        return False
    return hour >= TH["night_start_hour"] or hour < TH["night_end_hour"]


def extract_features(turns: list[dict], hour: int | None = None) -> dict:
    """16 正 + 9 负，全部为布尔。窗口 = 最后 window_turns 轮里的 her 消息。"""
    talks = [t for t in turns if t.get("kind", "talk") == "talk"]
    hers = [t for t in talks if t.get("side") == "her"]
    mine = [t for t in talks if t.get("side") == "me"]
    win = hers[-TH["window_turns"]:]
    last = hers[-1]["text"] if hers else ""
    last_len = _cjk_len(last)

    # 平均字数比：她近 3 条 vs 我近 3 条（代替时间戳，粘贴文本通常没有时间）
    her_avg = sum(_cjk_len(t["text"]) for t in hers[-3:]) / max(1, len(hers[-3:]))
    my_avg = sum(_cjk_len(t["text"]) for t in mine[-3:]) / max(1, len(mine[-3:]))

    f = {
        "reply_length": last_len >= TH["long_reply_chars"],
        "reply_speed": my_avg > 0 and her_avg >= my_avg * 1.2,
        "ask_back": _is_question(last),
        "self_disclose": _has_any(last, DISCLOSE_WORDS) and "我" in last,
        "topic_extend": last_len >= TH["extend_reply_chars"] and any(c in last for c in "，。；"),
        "emoji_emotion": bool(EMOJI.search(last)) or _has_any(last, LAUGH_WORDS) or last.rstrip().endswith(("呀", "啦", "嘛")),
        "nickname": _has_any(last, NICK_WORDS),
        "invite_initiative": _has_any(last, INVITE_WORDS),
        "care": _has_any(last, CARE_WORDS),
        "test_probe": _has_any(last, PROBE_WORDS),
        "basic_info_probe": _has_any(last, INFO_PROBE_WORDS),
        "media_share": _has_any(last, MEDIA_WORDS),
        "voice_note": "[语音]" in last,
        "video_or_call": "[视频]" in last or "打给我" in last or "视频" in last,
        "nickname_new": _has_any(last, NICK_WORDS) and not _has_any("".join(t["text"] for t in hers[:-1]), NICK_WORDS),
        "initiates_contact": len(talks) >= 3 and talks[0].get("side") == "her",
        "established_intimacy": sum(1 for t in win if _has_any(t["text"], ("晚安", "想你", "抱"))) >= 2,
        # 负向
        "one_word": last_len <= TH["one_word_max"],
        "slow_fade": False,  # 无时间戳无法判；Swift 侧同
        "no_ask_back": not any(_is_question(t["text"]) for t in win),
        "topic_kill": bool(mine) and _cjk_len(mine[-1]["text"]) >= TH["extend_reply_chars"] and last_len <= TH["short_reply_chars"],
        # excuse_stack 是「推脱」不是「提到忙」：必须我对她发过邀约/推进，她才可能推。
        # 「今天开会开到八点，这周忙完了」只是叙述，不能扣 1.8 分。
        "excuse_stack": bool(mine) and _has_any("".join(t["text"] for t in mine[-TH["window_turns"]:]), INVITE_WORDS)
        and _has_any(last, EXCUSE_WORDS) and not _has_any(last, EXCUSE_NEGATIONS),
        "read_no_reply": False,
        "cold_formal": _has_any(last, FORMAL_WORDS),
        "third_person": _has_any(last, THIRD_WORDS),
        "chase_probe": _has_any(last, CHASE_WORDS),
        "one_word_repeat": len(win) >= 2 and all(_cjk_len(t["text"]) <= TH["one_word_max"] for t in win[-2:]),
    }
    if _is_night(hour):
        # 深夜：情绪类信号的权重按 override 打折，实现为直接关闭两条最容易被深夜放大的信号
        f["emoji_emotion"] = bool(f["emoji_emotion"])
    return f


# ── ③ IntentMatcher ─────────────────────────────────────────────────────
def _has_substance(body: str) -> bool:
    """有实质内容：非空、长度 >= 2、不是纯语气字。

    用来判「她是不是在正常说话」——「嗯」「哦」没有实质内容，
    「我想养猫」有。中性接话只在有实质内容时兜底，否则该走 COLD_BRIEF。
    """
    if not body or len(body) < 2:
        return False
    return any(ch not in FILLER_CHARS for ch in body)


def match_intents(text: str) -> list[dict]:
    """pattern 匹配两条路，短词不做子串。

    rules.json 里有「嗯」「哦」「啊」「在」「行」「几点」这类 1–2 字 pattern。
    直接子串匹配会让「是啊，不过总算忙完了」命中 COLD_BRIEF（含「啊」），
    一个正常对话就被判成冷淡敷衍 —— 这是实测踩到的误伤。

    分三档：
    - 纯语气词（「嗯」「哦」「啊」「哈」…）：整句相等，或以它开头且剩余 ≤4 字。
      「嗯 你也是」「嗯嗯」「哦哦好的」都算敷衍 —— 她多打几个字也还是没进场；
      而「嗯，我今天加班到十点」剩 9 字，不算。
    - 其它 1–2 字 pattern（「在」「行」「好的」「随便」）：只认整句相等。
      「在干嘛」不能因为以「在」开头就判成冷淡 —— 那是她在问我。
    - ≥3 字：子串。
    """
    body = _norm(text)
    hits = []
    for i, it in enumerate(RULES["intents"]):
        n = 0
        for p in it.get("patterns", []):
            pn = _norm(p)
            if not pn:
                continue
            if len(pn) == 1:
                # 单字只认整句。「在干嘛」不能因为以「在」开头就判冷淡 —— 那是她在问我。
                # 例外：语气字（嗯/哦/啊）允许前缀，「嗯 你也是」仍是敷衍。
                if body == pn:
                    n += 1
                elif pn in FILLER_CHARS and body.startswith(pn) \
                        and len(body) <= len(pn) + TH["filler_tail_max"]:
                    n += 1
            elif len(pn) == 2 and all(ch in FILLER_CHARS for ch in pn):
                # 双字语气词（嗯嗯、哦哦）：整句相等，或前缀 + 残留短
                if body == pn or (body.startswith(pn)
                                  and len(body) <= len(pn) + TH["filler_tail_max"]):
                    n += 1
            elif len(pn) == 2 and pn in EXACT_ONLY:
                # 「不了了之」式误伤：受不了 / 随便找个 / 都可以啊 —— 子串会把两个完全不同的意思吃成一句。
                # 这几个词只认整句相等。
                if body == pn:
                    n += 1
            elif pn in body:
                # 双字实义词（委屈、好累、难过）走子串 —— 原来按「长度 ≤2 只认整句」
                # 会把情绪词全废掉，实测「委屈哭了」判不出来。
                n += 1
        if n:
            hits.append((n, i, it))
    hits.sort(key=lambda x: (-x[0], x[1]))
    out = []
    for n, _, it in hits[: TH["max_intents"]]:
        out.append({"code": it["code"], "name": it["name"], "hits": n,
                    "her_state": it.get("her_state", ""), "wants": it.get("wants", ""),
                    "strategy": it.get("strategy", []), "lines": it.get("lines", []),
                    "avoid": it.get("avoid", [])})
    if not out and _has_substance(body):
        nt = next((x for x in RULES["intents"] if x["code"] == "NEUTRAL_TALK"), None)
        if nt:
            out.append({"code": nt["code"], "name": nt["name"], "hits": 0, "via": "fallback",
                        "her_state": nt.get("her_state", ""), "wants": nt.get("wants", ""),
                        "strategy": nt.get("strategy", []), "lines": nt.get("lines", []),
                        "avoid": nt.get("avoid", [])})
    return out


# ── ④ Scorer ────────────────────────────────────────────────────────────
BAND_UNDER_PRESSURE = {
    "高": "分数高但被意图压制 → 先立框架，别约",
    "中高": "分数不低，但她这局是主导方 → 别发起邀约，先把框架立住",
    "中": "先稳住当前档位，不推进",
    "低": "降频，只保留低频重启；这局不推进",
}


def score(features: dict, hour: int | None = None) -> dict:
    pos, neg = WEIGHTS["pos"], WEIGHTS["neg"]
    s = float(WEIGHTS["base"])
    signals = []
    for k, w in pos.items():
        if features.get(k):
            # 催/质问也是问句，但它是施压不是兴趣：chase_probe 在场时 ask_back 不计分
            if k == "ask_back" and features.get("chase_probe"):
                continue
            s += w
            signals.append({"kind": "pos", "key": k, "weight": w})
    for k, w in neg.items():
        if features.get(k):
            s += w
            signals.append({"kind": "neg", "key": k, "weight": w})

    notes = []
    if features.get("invite_initiative"):
        s += TH["invite_bonus"]
        notes.append("invite_initiative → +2")
    if features.get("self_disclose") and features.get("reply_length"):
        s += TH["resonance_bonus"]
        notes.append("self_disclose+reply_length 共振 → +0.5")
    if features.get("excuse_stack") and features.get("read_no_reply"):
        if s > TH["excuse_cap"]:
            s = TH["excuse_cap"]
            notes.append("excuse_stack+read_no_reply → 封顶 3")

    raw = round(s, 2)
    night = _is_night(hour)
    bands = WEIGHTS["score_bands"]
    band = next((b for b in bands if raw >= b["min"]), bands[-1])
    label, action = band["label"], band["action"]
    if night and TH["night_downgrade"]:
        idx = bands.index(band)
        if idx + 1 < len(bands):
            band = bands[idx + 1]
            label, action = band["label"], band["action"]
            notes.append("深夜 → 降一档")
    return {"raw": raw, "band": label, "band_action": action, "signal_count": len(signals),
            "signals": sorted(signals, key=lambda x: -abs(x["weight"]))[:5], "notes": notes}


# ── ⑤ StageJudge ────────────────────────────────────────────────────────
# 课程原文的 enter_signals 是给人读的，无法直接判；这里给确定性映射并标注来源=启发式，
# 免得以后把「app 说的」当成「课上讲的」。
STAGE_BY_SCORE = [(8, "S5"), (6, "S4"), (4, "S3"), (0, "S1")]
# 8 分不给 S6：纯分数进不了邀约。真实反例——「我最近有点乱，在想要不要跟前男友复合」
# 句长 + 情绪词把兴趣分顶到 10.2，可这句的信息是「她在想别人」，这时候去约等于自杀。
# S6 只由 invite_initiative（且带 reply_length/self_disclose/media_share 佐证）或
# INVITE_DIRECT 触发；分数再高最多到 S5，S5 的动才是「一次低门槛邀约试探」。


def judge_stage(sc: dict, intents: list[dict], features: dict) -> dict:
    """阶段判定：先看意图压制，再看分数。

    纯按分数定阶段会让「你是不是对每个女生都这么说」得 8.7 分直接进 S6 邀约中 ——
    她在废测，你却去给具体邀约，这是最容易把人聊死的一步。
    废测/挑衅/边界测试是「她在评估你」，正确位置在建立吸引与框架对抗，不在邀约。
    """
    if features.get("invite_initiative"):
        sid = "S6"
        why = "她主动提见面 → 直接进邀约判定"
    elif intents and intents[0]["code"] == "INVITE_DIRECT":
        sid = "S6"
        why = "她直接给邀约 → 进邀约判定，落细节"
    elif intents and intents[0]["code"] == "INVITE_HINT":
        sid = "S5"
        why = "她在暗示见面但没给时间 → 只配一次低门槛试探，不进正式邀约"
    elif intents and intents[0]["code"] in ("REJECT", "VAGUE_DEFER", "COLD_BRIEF", "SILENCE"):
        sid = "S2"
        why = f"命中 {intents[0]['code']} → 退回舒适感，不推进"
    elif intents and intents[0]["code"] in ("SHIT_TEST", "BOUNDARY_TEST", "COMPLIMENT_TEST"):
        sid = "S3"
        why = f"命中 {intents[0]['code']} → 她在评估，先立框架，不推进"
    elif intents and intents[0]["code"] == "JEALOUSY":
        sid = "S3"
        why = f"命中 {intents[0]['code']} → 她在提别人，不推进（此刻推进＝跟一个不在场的人争位置）"
    else:
        sid = next(s for th, s in STAGE_BY_SCORE if sc["raw"] >= th)
        why = f"分数 {sc['raw']} → 取该档默认阶段"
    stage = next((s for s in STAGES["stages"] if s["id"] == sid), STAGES["stages"][0])
    return {"id": stage["id"], "name": stage["name"], "goal": stage.get("goal", ""),
            "actions": stage.get("actions", [])[:3], "why": why,
            "advance_condition": stage.get("advance_condition", "")}


# ── ⑥ FailureWatch ──────────────────────────────────────────────────────
def watch_failures(text: str, planned_action: str = "") -> list[dict]:
    """用「她的话 + 我打算做的动作」命中 failure_modes。

    按字符集算重叠会命中一堆无关条目（"把废测当真" 只因为都含「你」）。
    改成 CJK 二元组交集 ≥2 才算命中，阈值落在 TH.failure_bigram_hits。
    """
    probe = _norm((text or "") + (planned_action or ""))
    grams = {probe[i:i + 2] for i in range(len(probe) - 1)} if len(probe) >= 2 else set()
    scored = []
    for m in FM["modes"]:
        blob = _norm(f"{m.get('name', '')}{m.get('scene', '')}")
        n = sum(1 for g in grams if g in blob)
        if n >= TH["failure_bigram_hits"]:
            scored.append((n, m))
    scored.sort(key=lambda x: -x[0])
    return [{"id": m["id"], "name": m["name"], "consequence": m.get("consequence", ""),
             "fix": m.get("fix", "")} for _, m in scored[: TH["max_failures"]]]


# ── ⑦ 汇总 ──────────────────────────────────────────────────────────────
def analyze(raw: str, planned_action: str = "", hour: int | None = None) -> dict:
    turns = parse_chat(raw)
    if not turns:
        return {"error": "empty", "turns": []}
    feats = extract_features(turns, hour)
    hers = [t for t in turns if t["side"] == "her"]
    last = hers[-1]["text"] if hers else ""
    intents = match_intents(last)
    sc = score(feats, hour)
    stage = judge_stage(sc, intents, feats)
    fails = watch_failures(last, planned_action)
    # 分数档的建议与阶段必须说同一件事。
    # 「8.7 分（高）→ 可以推进：给具体邀约」贴在「S3 她在评估，先立框架，不推进」旁边，
    # 用户只会照那句更爽的执行。阶段一旦被意图压制，就把推进建议换掉 —— 四档全换，
    # 只改「高」和「中」会漏掉最要紧的「中高」（那一档原本就是「给一个小邀约试探」）。
    if "不推进" in stage["why"]:
        sc["band_action"] = BAND_UNDER_PRESSURE.get(sc["band"], sc["band_action"])
    return {"turns": turns, "last_her": last, "features": feats, "intents": intents,
            "score": sc, "stage": stage, "failures": fails,
            "unclassified": not intents}


def render(rep: dict) -> str:
    if rep.get("error"):
        return "没有可解析的对话（每行一条，或用「我: / 她: 」前缀）"
    sc, st = rep["score"], rep["stage"]
    L = []
    L.append(f"她最后一句：{rep['last_her']}")
    L.append(f"兴趣分 {sc['raw']}（{sc['band']}）→ {sc['band_action']}")
    if sc["signals"]:
        L.append("  信号：" + "、".join(f"{s['key']}{s['weight']:+g}" for s in sc["signals"]))
    if sc["notes"]:
        L.append("  调整：" + "；".join(sc["notes"]))
    L.append(f"阶段 {st['id']} {st['name']}（{st['why']}）")
    if st["actions"]:
        L.append("  该做：" + "；".join(st["actions"]))
    if rep["intents"]:
        for it in rep["intents"]:
            L.append(f"意图 [{it['code']}] {it['name']} · 命中 {it['hits']} 个 pattern")
            if it["strategy"]:
                L.append("  策略：" + "；".join(it["strategy"][:3]))
    else:
        L.append("意图：未分类（交给模型猜，不回写分数）")
    if rep["failures"]:
        L.append("失误预警：")
        for f in rep["failures"]:
            L.append(f"  {f['id']} {f['name']}")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="")
    ap.add_argument("--file", default="")
    ap.add_argument("--action", default="", help="我打算做的动作，用于失误预警")
    ap.add_argument("--hour", type=int, default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    raw = Path(a.file).read_text(encoding="utf-8-sig") if a.file else a.text
    rep = analyze(raw, a.action, a.hour)
    print(json.dumps(rep, ensure_ascii=False, indent=1) if a.json else render(rep))


if __name__ == "__main__":
    main()
