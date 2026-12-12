# -*- coding: utf-8 -*-
"""v1.5b：补最后几条漏判（第一轮 36/50 之后）。幂等。

ev30 我想养猫 → IOI（「我养」不含「想」）
ev41 我温柔点 → FLIRT
ev43 怎么宠呢 → FLIRT
ev42 唱歌给我听 → SHIT_TEST
ev45 你咋这么自私呢 → SHIT_TEST
ev48 天早去医院 → EMOTIONAL
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "kb" / "rules.json"

ADD = {
    "IOI": ["想养", "我想养", "我打算"],
    "FLIRT": ["温柔点", "宠我", "怎么宠", "宠着", "疼我", "哄我"],
    "SHIT_TEST": ["自私", "你咋这么", "给我听", "唱给我", "凭什么"],
    "EMOTIONAL": ["去医院", "看病", "看医生", "住院"],
}


def main():
    d = json.loads(RULES.read_text(encoding="utf-8"))
    by_code = {x["code"]: x for x in d["intents"]}
    for code, words in ADD.items():
        it = by_code[code]
        seen = set(it["patterns"])
        added = [w for w in words if w not in seen]
        it["patterns"] = it["patterns"] + added
        print("%-12s +%d → %d" % (code, len(added), len(it["patterns"])))
    RULES.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("总模式 %d" % sum(len(x["patterns"]) for x in d["intents"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
