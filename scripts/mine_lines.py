#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 29 段真实对话里挖「她说了某类话 → 我实际怎么回」的配对，生成 kb/lines_pool.json。

为什么要单独一套关键词：rules.json 的 patterns 是为「判定」服务的，要求精确、宁可漏不可错；
挖掘要的是召回，宁可错不可漏 —— 漏掉就少一条候选。两套规则不混用，MINE_HINTS 只活在这个脚本里，
不进 rules.json，也不进 App 的 IntentMatcher。

配对规则：取 (turns[i-1] == her) → (turns[i] == me) 的相邻对，用 MINE_HINTS 给 her 那句打标。
过滤：CJK 6–60 字、无图片/表情占位、相似度去重（Jaccard ≥ 0.72 视为重复）。

用法：
  python scripts/mine_lines.py                # 生成 kb/lines_pool.json
  python scripts/mine_lines.py --show COLD_BRIEF --top 10
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KB = ROOT / "kb"

NOISE = re.compile(r"\[(图片|表情|语音|视频|动画表情|文件|链接)\]|<img|http")
CJK = re.compile(r"[\u4e00-\u9fff]")

# 挖掘用触发词（宽松，只求召回）。与 rules.json patterns 无关。
MINE_HINTS: dict[str, list[str]] = {
    "SHIT_TEST": ["是不是对", "对谁都", "都这样", "海王", "花心", "你这种", "几个女生", "你跟", "老实说", "说实话你"],
    "IOI": ["想你", "找你", "想见", "陪你", "喜欢你", "可爱的", "你好厉害", "好厉害"],
    "CHECK_IN": ["在干嘛", "在吗", "在不在", "忙吗", "忙什么", "干嘛呢", "睡了吗"],
    "EXPLORE": ["为什么", "怎么会", "什么样", "喜欢什么", "你是做什么", "哪里人", "多大", "做什么工作"],
    "EMOTIONAL": ["好累", "烦死", "压力", "难过", "崩溃", "委屈", "想哭", "不开心", "撑不住"],
    "EMO_DEEP": ["睡不着", "一个人", "没人懂", "空落落", "心里堵", "熬", "深夜"],
    "FLIRT": ["讨厌", "好色", "流氓", "亲", "抱", "想你了", "坏死了", "肉麻"],
    "INVITE_HINT": ["有空吗", "出来玩", "一起", "来我这", "请你吃", "见一面", "约"],
    "INVITE_DIRECT": ["今晚", "周末", "明天", "几点", "在哪见", "出来吧"],
    "REJECT": ["不行", "没空", "不去", "改天", "算了", "不方便", "不去了", "来不了", "这周不太"],
    "BOUNDARY_TEST": ["你确定", "真的假的", "别闹", "过分了", "你行不行", "你敢"],
    "JEALOUSY": ["我朋友", "前男友", "有个男生", "别的女生", "他约我", "其他男生", "同事"],
    "TOPIC_DEAD": ["好吧", "是吗", "呵呵", "这样啊", "嗯嗯"],
    "COMPLIMENT_TEST": ["你好会", "嘴甜", "会说话", "哄", "油嘴滑舌", "套路"],
    "PHOTO_SEND": ["图片", "自拍", "好看吗", "刚拍的"],
    "PLAN_CONFIRM": ["好呀", "可以啊", "定哪天", "怎么去", "到哪", "地址"],
    "MEET_AFTERMATH": ["到家", "今天谢谢", "很开心", "下次", "今天挺好", "改天再"],
    "VAGUE_DEFER": ["再说", "看情况", "过段时间", "有点忙", "到时候", "等我忙完"],
    "COLD_BRIEF": ["嗯", "哦", "啊", "哦哦", "嗯嗯", "好的", "行", "随便", "都可以", "在忙"],
}


def cjk_len(s: str) -> int:
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")


def usable(text: str) -> bool:
    if NOISE.search(text) or not CJK.search(text):
        return False
    return 6 <= cjk_len(text) <= 60


def tags_of(text: str, short: list[bool], idx: int) -> list[str]:
    """宽松打标：命中任意关键词即算该类。

    COLD_BRIEF 要的是「连续冷淡」——她这条短、上一条她的也短，才算掉进敷衍循环；
    单条「嗯」可能只是顺着话头应一声，后面他正常展开，不该算冷淡局。
    """
    hits = [code for code, words in MINE_HINTS.items() if any(w in text for w in words)]
    if "COLD_BRIEF" not in hits and cjk_len(text) <= 4:
        prev_short = idx > 0 and short[idx - 1]
        if prev_short or cjk_len(text) <= 2:
            hits.append("COLD_BRIEF")
    return hits


def similar(a: str, b: str) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--show", default="", help="打印某一类的候选")
    ap.add_argument("--top", type=int, default=10)
    args = ap.parse_args()

    cases = [
        json.loads(line)
        for line in (KB / "cases.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    pool: dict[str, list[dict]] = {}
    pairs = 0

    for case in cases:
        turns = case.get("turns", [])
        # 逐轮预计算：她的这条是不是短句（≤4 字）
        short = [
            t.get("side") == "her" and t.get("kind") == "talk" and 0 < cjk_len(t.get("text") or "") <= 4
            for t in turns
        ]
        for i in range(1, len(turns)):
            her, me = turns[i - 1], turns[i]
            if her.get("side") != "her" or me.get("side") != "me":
                continue
            if her.get("kind") != "talk" or me.get("kind") != "talk":
                continue
            reply = (me.get("text") or "").strip()
            if not usable(reply):
                continue
            pairs += 1
            codes = tags_of((her.get("text") or "").strip(), short, i - 1)
            for code in codes:
                bucket = pool.setdefault(code, [])
                if any(similar(reply, it["text"]) >= 0.72 for it in bucket):
                    continue
                bucket.append({"text": reply, "src": f"{case['id']}#{i}", "len": cjk_len(reply)})

    for code in pool:
        pool[code].sort(key=lambda x: (abs(x["len"] - 18), x["len"]))

    payload = {
        "note": "从 kb/cases.jsonl 真实对话配对挖出的候选台词池；未人工筛选，仅供补 rules.json 词条时挑用。src 格式 case-XXX#轮次。",
        "cases": len(cases),
        "pairs": pairs,
        "by_intent": pool,
    }
    (KB / "lines_pool.json").write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"cases={len(cases)}  可用配对={pairs}  覆盖意图={len(pool)}")
    for code, items in sorted(pool.items(), key=lambda kv: -len(kv[1])):
        print(f"  {code:18s} {len(items):4d} 条")

    if args.show:
        print(f"\n=== {args.show} ===")
        for it in pool.get(args.show, [])[: args.top]:
            print(f"  {it['text']}   [{it['src']}]")


if __name__ == "__main__":
    main()
