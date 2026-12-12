# -*- coding: utf-8 -*-
"""给 eval_set.json 每条补上下文：该句前后各 2 轮。

单句判不了意图 —— 「那我叫你啥」「是大一点点」离开上下文就是噪声。
补上 ctx 后，模型/人工判意图才有依据。

用法：python scripts/fill_eval_ctx.py
"""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "kb" / "eval_set.json"
CASES = ROOT / "kb" / "cases_clean.jsonl"


def norm(s: str) -> str:
    return re.sub(r"[\s，。！？、,.!?~～…\"'“”‘’()（）]", "", s or "")


def main():
    cases = {}
    for line in CASES.read_text(encoding="utf-8").splitlines():
        if line.strip():
            c = json.loads(line)
            cases[c["id"]] = c

    data = json.loads(EVAL.read_text(encoding="utf-8"))
    hit = 0
    for it in data["items"]:
        c = cases.get(it["case"])
        if not c:
            it["ctx"] = []
            it["ctx_status"] = "case_missing"
            continue
        turns = c["turns"]
        target = norm(it["her"])
        idx = None
        for i, t in enumerate(turns):
            if t["side"] == "her" and norm(t["text"]) == target:
                idx = i
                break
        if idx is None:
            # 退一步：包含关系
            for i, t in enumerate(turns):
                if t["side"] == "her" and target and target in norm(t["text"]):
                    idx = i
                    break
        if idx is None:
            it["ctx"] = []
            it["ctx_status"] = "turn_missing"
            continue
        lo = max(0, idx - 4)
        hi = min(len(turns), idx + 3)
        it["ctx"] = [{"side": t["side"], "text": t["text"]} for t in turns[lo:hi]]
        it["ctx_index"] = idx - lo
        it["ctx_status"] = "ok"
        hit += 1

    EVAL.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("补上下文 %d/%d" % (hit, len(data["items"])))
    for it in data["items"]:
        if it["ctx_status"] != "ok":
            print("  缺：%s %s %s" % (it["id"], it["ctx_status"], it["her"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
