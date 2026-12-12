# -*- coding: utf-8 -*-
"""一次性：重建 fixture 取样清单 —— 只留「最后一轮确实是她说的、且不是课程批注」的轮次。

踩到的两个坑：
1. 清单里有 15 条最后一轮是「我」说的（抽样按 turns 索引取，没校验 side）——
   fixtures 测的是「她这句」，最后一行不是她那这条就没意义。
2. 截图 OCR 把讲师批注混进了对话流（「继续展示自己短期奖品性」「对方服从了」「进入互动」），
   这些不是她说的话，判意图当然是未分类。
"""
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
import engine_ref as E  # noqa: E402

NOTE_WORDS = ("对方", "ioi", "iod", "建立吸引", "服从", "拉升", "展示自己",
              "进入互动", "压迫", "框架", "废物测试", "奖品性", "情绪波动")


def talk_turns(d):
    return [t for t in d["turns"] if t.get("kind", "talk") == "talk"
            and t.get("side") in ("her", "me")]


def is_clean_her(t):
    if t["side"] != "her":
        return False
    s = t["text"].strip()
    if len(s) < 2:
        return False
    low = s.lower()
    return not any(w in low for w in NOTE_WORDS)


def main():
    docs = [json.loads(l) for l in (BASE / "kb" / "cases_clean.jsonl")
            .read_text(encoding="utf-8").splitlines() if l.strip()]
    index = {}
    for d in docs:
        turns = talk_turns(d)
        for i, t in enumerate(turns):
            index["real-%s-%d" % (d["id"], i)] = (d["id"], turns, i)
    turns0 = talk_turns(docs[0])
    for i, t in enumerate(turns0):
        index["pad-%d" % i] = (docs[0]["id"], turns0, i)

    old = json.loads((BASE / "kb" / "fixture_real_ids.json").read_text(encoding="utf-8"))["ids"]
    keep = [cid for cid in old
            if cid in index and is_clean_her(index[cid][1][index[cid][2]])]
    print("原清单 %d 条，合格 %d 条，剔除 %d 条" % (len(old), len(keep), len(old) - len(keep)))

    # 补足到 45：按 intent 覆盖挑「最后一行是她」的干净轮次
    want = 45
    seen_intent = set()
    for cid in keep:
        _, turns, i = index[cid]
        for x in E.match_intents(turns[i]["text"]):
            seen_intent.add(x["code"])
    ranked = []
    for cid, (cid_case, turns, i) in index.items():
        if cid in keep:
            continue
        t = turns[i]
        if not is_clean_her(t):
            continue
        codes = [x["code"] for x in E.match_intents(t["text"])]
        need = [c for c in codes if c not in seen_intent]
        ranked.append((0 if need else 1, cid))
    ranked.sort()
    for _, cid in ranked:
        if len(keep) >= want:
            break
        keep.append(cid)
        for x in E.match_intents(index[cid][1][index[cid][2]]["text"]):
            seen_intent.add(x["code"])
    print("补足后 %d 条" % len(keep))

    # 保留原顺序（先 real 后 pad），便于 diff
    keep = [c for c in old if c in keep] + [c for c in keep if c not in old]
    (BASE / "kb" / "fixture_real_ids.json").write_text(json.dumps(
        {"note": "固定真实案例取样清单。只含「最后一轮是她说的、且非课程批注」的轮次。规则改了不重抽。",
         "ids": keep}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("已写回，%d 条" % len(keep))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
