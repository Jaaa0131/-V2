# -*- coding: utf-8 -*-
"""一条生成链路，评测和命令行共用。

为什么单拎出来：`run_local_eval.py` 和 `local_chat.py` 原来各写一份「请求 → 判定 → 重写 →
规则兜底」，两份已经跑偏（命令行没传检索、没兜底、没复读拦截），于是命令行试出来的手感
低于评测数字。这里只留一份，谁要生成谁调它。

调用约定：
    send(prompt: str, max_tokens: int, temp: float) -> (text: str, seconds: float)

对外只有 generate() 一个入口，返回真正该拿去评分/发出去的那份 JSON 文本。
"""
from __future__ import annotations

import json
import re
from typing import Callable

import render_prompt as R
import run_local_eval as EL

BANDS = ("steady", "push", "pull_back")
MAX_REPAIR_GENS = 4     # 每条最多重写 4 次；没贴住的剩下的就留着，让指标如实记
REPAIR_TOKENS = 120     # 重写只要一句 ≤40 字的话，400 token 是浪费 —— 模型跑飞时一条能拖 40 秒

# 模型救不回来时的兜底句。宁可平一点，也不发一句复读或一句空话。
RULE_FALLBACK = {
    "steady": ["行，那就这么定。",
               "我知道了，这事记着。",
               "听起来还行。",
               "那就按这个来。",
               "好，我心里有数。"],
    "push": ["周末我想出去转转，你要不要一起。",
             "等我这阵忙完，找个地方吃顿好的。",
             "下次见面我带你去看个东西，挺有意思的。",
             "我这周空一天出来，留给你。",
             "有件小事想当面跟你说，见面聊。"],
    "pull_back": ["先不聊这个，我这边还有点事。",
                  "让我想想，晚点再说。",
                  "今天状态不太好，改天细说。",
                  "这事儿先放一放。",
                  "我先把手上的事弄完。"],
}


def rule_fallback(band: str, her: str, words: list[str]) -> str:
    """挑一句不含她原句词、也不含问号的，按她那句的哈希固定选，别随机。"""
    pool = [x for x in RULE_FALLBACK.get(band, []) if not any(w in x for w in words)]
    pool = pool or RULE_FALLBACK.get(band, ["嗯。"])
    return pool[sum(map(ord, her)) % len(pool)]


def repair_prompt(her: str, band: str, words: list[str], record: list[str],
                  softq: bool = False) -> str:
    """带抓手重写一档：不是「再写一次」，是把必须落到的东西钉死。"""
    must = ("必须出现「%s」里的至少一个词（用它的本来意思）" % "」或「".join(words)) if words else no_word_must(band)
    return "\n\n".join([
        EL.REPAIR_SYSTEM,
        "<her>" + her + "</her>",
        "<record>" + "\n".join(record[-6:]) + "</record>",
        "<task>写 %s 这一档：%s。%s。≤40 字，一句完整的话，不许提问。"
        "不许照搬她那句里连续 5 个字，也不许把她的整句加个标点还回来。%s</task>"
        % (band, EL.BAND_BRIEF[band], must,
           "刚才写成问句了：这一句必须是陈述句，句尾不许出现「吗」「呢」「吧」。" if softq else ""),
    ])


def repair_prompt_echo(her: str, band: str, words: list[str], record: list[str]) -> str:
    """复读专用重写：不把她那句原文塞回去 —— 模型看到原文就会再抄一遍。"""
    must = ("必须落到「%s」里的至少一个词上（用它的本来意思）" % "」或「".join(words)) if words else no_word_must(band)
    keep = [x for x in record if x.strip().lstrip("- ").strip() != "她：" + her.strip()]
    return "\n\n".join([
        EL.REPAIR_SYSTEM,
        "<record>" + "\n".join(keep[-6:]) + "</record>",
        "<task>她刚刚说的那句用到的词是：%s。写 %s 这一档：%s。%s。"
        "≤40 字，一句完整的话，不许提问。不要重复她那个词本身，用同一件事的另一面接住。</task>"
        % (" / ".join(words) if words else "（无明显实词）", band, EL.BAND_BRIEF[band], must),
    ])


SOFTQ = re.compile(r"(吗|呢|吧|么)[。！!…]*$")


def is_soft_question(txt: str) -> bool:
    """没问号但本质是把选择权推回去：「可以吗」「行不行」「一起吧」。真机上比带「？」的还多。"""
    t = (txt or "").strip()
    if not t:
        return False
    return bool(SOFTQ.search(t)) or bool(re.search(r"可以吗|行不行|好不好|要不要|一起吧", t))


# 她这句没有实词（在吗 / 人呢 / 嗯）时，三档各自该做什么 —— 没有「那件事」可接，
# 再写「必须落到她说的那件事上」只会得到一句反问。
NO_WORD_MUST = {
    "steady": "她这句只是叫你 / 应声，没有实事：应声并交代你此刻在做什么",
    "push": "她这句只是叫你 / 应声，没有实事：说一个具体、现在就能做的下一步动作",
    "pull_back": "她这句只是叫你 / 应声，没有实事：说你此刻抽不开身、什么时候再找她",
}


def no_word_must(band: str) -> str:
    return NO_WORD_MUST.get(band, "她这句只是叫你 / 应声，没有实事：把这一档该有的意思说成一句陈述句")


def _ok_reply(txt: str, her: str, need_overlap: bool = True) -> bool:
    """重写产物的四条底线：非空、≤40 字、不带问号、贴住她且没复读、不踩失误。
    need_overlap=False：她这句没有实词（在吗 / 人呢），没有可贴的内容，跳过这条判定。"""
    if not txt or len(EL.CJK.findall(txt)) > 40 or re.search(r"[?？]", txt):
        return False
    if need_overlap and not EL.content_overlap(txt, her):
        return False
    if EL.echoes_her(txt, her) or EL._has_mistake(txt):
        return False
    if is_soft_question(txt):
        return False
    return True


def _band_text(got: dict, band: str) -> str:
    return " ".join(EL._vals(got.get(band))).strip()


def generate(her: str, record: list[str], cfg, send: Callable,
             send_one: Callable = None) -> dict:
    """跑一整轮：渲染 → 请求 → 逐档判定 → 重写 → 兜底。

    cfg 需要的字段：anchor_k, rag, rag_mode, repair, max_tokens, temp。
    send 要三键 JSON 的解码器，send_one 要单键 {"reply"} 的解码器；
    返回 {text, cost, fixed, attempts, first_raw, got}，其中 text 是要落盘/评分的那份 JSON。
    """
    prompt = R.render(her, record=record, anchor_k=cfg.anchor_k,
                      rag=cfg.rag, rag_mode=cfg.rag_mode)
    out, cost = send(prompt, cfg.max_tokens, cfg.temp)
    got = EL._norm_keys(EL.extract_json(out)) or {}
    words = EL.anchor_words(her, max(cfg.anchor_k, 1)) if cfg.anchor_k else []

    res = {"text": out, "cost": cost, "fixed": 0, "attempts": 0,
           "first_raw": out, "got": got, "words": words}
    if not cfg.repair:
        return res

    need_overlap = bool(words)          # 她这句没有实词 -> 没有可贴的东西，别用 overlap 卡死
    sender = send_one or send          # 重写只写一句话，必须走单键 schema
    fixed, extra = {}, 0.0
    budget = {"left": MAX_REPAIR_GENS}   # 重写总量上限：一条最坏 3 档 × 2 次 = 6 次生成，
    for band in BANDS:                   # 实测会拖成 165 秒/条，卡死长跑。
        if budget["left"] <= 0:
            break
        band_txt = _band_text(got, band)
        if not band_txt:
            continue
        echo = EL._same_as_her(band_txt, her)
        softq = is_soft_question(band_txt)
        has_q = bool(re.search(r"[?？]", band_txt))     # 带问号的句子不算能发出去的回复
        if (EL.content_overlap(band_txt, her) or not need_overlap) and not echo and not softq and not has_q:
            continue
        if echo:
            # 复读档：升温再写一次（低温柔性下 3B 只会再抄一遍）
            p = repair_prompt_echo(her, band, words, record)
            txt = ""
            for i in range(2):
                if budget["left"] <= 0:
                    break
                budget["left"] -= 1
                raw, c = sender(p, min(cfg.max_tokens, REPAIR_TOKENS), 0.4 if i == 0 else 0.85)
                extra += c
                cand = (EL.extract_json(raw) or {}).get("reply", "") if isinstance(EL.extract_json(raw), dict) else ""
                cand = (cand or "").strip()
                if _ok_reply(cand, her, need_overlap):
                    txt = cand
                    break
        else:
            budget["left"] -= 1
            raw, c = sender(repair_prompt(her, band, words, record, softq),
                          min(cfg.max_tokens, REPAIR_TOKENS), cfg.temp)
            extra += c
            cand = (EL.extract_json(raw) or {}).get("reply", "") if isinstance(EL.extract_json(raw), dict) else ""
            cand = (cand or "").strip()
            txt = cand if _ok_reply(cand, her, need_overlap) else ""
        if txt:
            fixed[band] = txt

    res["fixed"] = len(fixed)
    res["attempts"] = sum(1 for b in BANDS
                          if not (EL.content_overlap(_band_text(got, b), her) or not need_overlap)
                          or EL.echoes_her(_band_text(got, b), her)
                          or is_soft_question(_band_text(got, b)))

    # 重写两轮还是整句照搬的，换成规则句
    for band in BANDS:
        cur = _band_text(got, band)
        if cur and EL._same_as_her(cur, her):
            fixed[band] = rule_fallback(band, her, words)

    if fixed:
        for band, txt in fixed.items():
            got[band] = txt
        res["got"] = got
        res["text"] = json.dumps(got, ensure_ascii=False)
        res["cost"] = cost + extra
    return res


def final_of(text: str) -> dict:
    """从最终 JSON 文本取出统一后的三键（评测和命令行都用它算指标）。"""
    return EL._norm_keys(EL.extract_json(text)) or {}
