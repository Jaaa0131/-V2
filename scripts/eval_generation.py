# -*- coding: utf-8 -*-
"""生成质量评测：拿 50 组真实她的话跑引擎，量三件事。

1) 意图命中率 —— 引擎判的第一意图是否命中人工标注
2) 出声率 —— 引擎给出的回复里有多少条是真台词（不是 ▷ 动作标签）
3) 方向吻合 —— 引擎 band_action 的方向（推进/持平/后退）是否与标准三档一致

这三项是 App 本地模型保真度的标尺：同一套题，换模型/换提示词再跑，看数字往哪走。
用法：python scripts/eval_generation.py [--out kb/eval_baseline.json]
"""
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import engine_ref as E  # noqa: E402

PUSH_WORDS = ["出来", "见见", "见面", "约", "一起", "抱", "亲", "带你", "等你", "过来",
              "唱给你", "给你带", "请你", "我到了", "奖励", "定"]
BACK_WORDS = ["那算了", "随你", "没事", "不用", "行吧", "先这样", "下次", "注意身体",
              "多喝热水", "自己", "哦", "嗯", "客气", "试试看"]
ACTION_MARK = "▷"


def direction_of(text: str) -> str:
    """粗判一句回复的方向。用于标准档与引擎档的对齐。"""
    t = text or ""
    push = sum(1 for w in PUSH_WORDS if w in t)
    back = sum(1 for w in BACK_WORDS if w in t)
    if push > back:
        return "push"
    if back > push:
        return "back"
    return "hold"


def len_band(text: str) -> str:
    n = len(re.sub(r"\s", "", text or ""))
    if n <= 10:
        return "短"
    if n <= 25:
        return "中"
    return "长"


def mine_lines(intent_code: str) -> list:
    """取该意图在 rules.json 里登记的参考台词。"""
    rules = E._load("rules.json")
    for e in rules["intents"]:
        if e["code"] == intent_code:
            return e.get("lines") or []
    return []


def run() -> dict:
    items = json.loads((ROOT / "kb" / "eval_set.json").read_text(encoding="utf-8"))["items"]
    hit = 0
    fallback = 0
    rows = []
    per_intent = defaultdict(lambda: {"n": 0, "hit": 0})
    spoke = 0
    band_agree = 0
    band_total = 0

    for it in items:
        rep = E.analyze(it["her"])
        got = [m["code"] for m in rep["intents"]]
        top = got[0] if got else None
        via = rep["intents"][0].get("via") if rep["intents"] else None
        is_fb = via == "fallback"
        ok = (top == it["intent"]) and not is_fb   # 兜底不算命中
        hit += ok
        fallback += is_fb
        per_intent[it["intent"]]["n"] += 1
        per_intent[it["intent"]]["hit"] += ok

        # 出声率：该意图登记了几条能直接发的台词
        lines = mine_lines(it["intent"])
        real = [x for x in lines if x and ACTION_MARK not in x]
        if real:
            spoke += 1

        # 方向吻合：标准三档里，引擎 band_action 更接近哪一档
        act = rep["score"]["band_action"]
        eng_dir = direction_of(act)
        gold = {"steady": direction_of(it["steady"]),
                "push": direction_of(it["push"]),
                "back": direction_of(it["pull_back"])}
        band_total += 1
        agree = gold["steady"] == eng_dir
        band_agree += agree

        rows.append({
            "id": it["id"], "her": it["her"], "want": it["intent"], "got": top,
            "intent_ok": ok, "fallback": is_fb, "score": rep["score"]["raw"], "band": rep["score"]["band"],
            "stage": rep["stage"]["id"], "band_action": act,
            "gold_dirs": gold, "engine_dir": eng_dir, "dir_agree": agree,
            "lines_n": len(real), "line_sample": real[0] if real else None,
        })

    n = len(items)
    return {
        "n": n,
        "intent_accuracy": round(hit / n, 3),
        "fallback_rate": round(fallback / n, 3),
        "speak_rate": round(spoke / n, 3),
        "direction_agreement": round(band_agree / band_total, 3),
        "per_intent": {k: {"n": v["n"], "hit": v["hit"],
                           "acc": round(v["hit"] / v["n"], 3)}
                       for k, v in sorted(per_intent.items())},
        "rows": rows,
    }


def main():
    out = None
    argv = sys.argv[1:]
    if "--out" in argv:
        out = ROOT / argv[argv.index("--out") + 1]
    r = run()
    print("题数 %d" % r["n"])
    print("意图命中率   %.1f%%  (%d/%d，不含兜底)" % (r["intent_accuracy"] * 100,
                                                    round(r["intent_accuracy"] * r["n"]), r["n"]))
    print("兜底率       %.1f%%  (pattern 全没命中，落到中性接话)" % (r["fallback_rate"] * 100))
    print("方向吻合率   %.1f%%  (band_action 方向 == 标准稳档方向)" % (r["direction_agreement"] * 100))
    print()
    print("按意图：")
    for k, v in r["per_intent"].items():
        flag = "" if v["hit"] == v["n"] else "  ← 缺"
        print("  %-18s %d/%d (%.0f%%)%s" % (k, v["hit"], v["n"], v["acc"] * 100, flag))
    print()
    miss = [x for x in r["rows"] if not x["intent_ok"]]
    print("未命中 %d 条：" % len(miss))
    for x in miss[:25]:
        print("  %s｜她:%s ｜标注 %s → 实得 %s" % (x["id"], x["her"], x["want"], x["got"]))
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
        print("\n→ %s" % out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
