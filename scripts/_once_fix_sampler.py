# -*- coding: utf-8 -*-
"""一次性：把 gen_engine_fixtures.py 的 sample_real 换成「固定 id 清单」版。"""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "scripts" / "gen_engine_fixtures.py"
src = P.read_text(encoding="utf-8")
start = src.index("def sample_real(")
end = src.index("def intent_coverage(")
new = '''def _talk_turns(d):
    return [t for t in d["turns"] if t.get("kind", "talk") == "talk"
            and t.get("side") in ("her", "me")]


def _render(turns, i, back):
    lo = max(0, i - back)
    ctx = turns[lo:i + 1]
    return "\\\\n".join("%s: %s" % ("我" if x["side"] == "me" else "她", x["text"]) for x in ctx)


REAL_IDS = ROOT / "kb" / "fixture_real_ids.json"


def sample_real(limit=45):
    """真实 her 消息 + 前 4-8 轮上下文。

    首次运行按 intent 覆盖抽一批，把 id 清单落到 kb/fixture_real_ids.json，
    之后永远按清单取 —— 否则一改 patterns 命中结果就变，抽样池跟着变，
    fixtures 每次换一批 id，回归没法做（踩过：v1.5 模式补全后 10 条凭空消失）。
    """
    docs = [json.loads(l) for l in CASES.read_text(encoding="utf-8").splitlines() if l.strip()]
    index = {}
    for d in docs:
        turns = _talk_turns(d)
        for i in range(len(turns)):
            index["real-%s-%d" % (d["id"], i)] = (turns, i)
    turns0 = _talk_turns(docs[0])
    for i in range(len(turns0)):
        index["pad-%d" % i] = (turns0, i)

    if REAL_IDS.exists():
        want = json.loads(REAL_IDS.read_text(encoding="utf-8"))["ids"]
        out = []
        for cid in want:
            hit = index.get(cid)
            if not hit:
                print("  ! 取样清单里的 %s 在案例库找不到，跳过" % cid)
                continue
            turns, i = hit
            out.append({"id": cid, "raw": _render(turns, i, 6 if cid.startswith("real-") else 5)})
        return out

    by_intent = {}
    for d in docs:
        turns = _talk_turns(d)
        for i, t in enumerate(turns):
            if t["side"] != "her":
                continue
            for c in [x["code"] for x in E.match_intents(t["text"])]:
                if c not in by_intent:
                    by_intent[c] = {"id": "real-%s-%d" % (d["id"], i),
                                    "raw": _render(turns, i, 6)}
    picked = list(by_intent.values())[:limit]
    if len(picked) < limit:
        for i in range(len(turns0)):
            if len(picked) >= limit:
                break
            if turns0[i]["side"] != "her":
                continue
            picked.append({"id": "pad-%d" % i, "raw": _render(turns0, i, 5)})
    REAL_IDS.write_text(json.dumps(
        {"note": "固定真实案例取样清单。规则改了不重抽。",
         "ids": [p["id"] for p in picked]}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("  首次抽样，清单写入 %s（%d 条）" % (REAL_IDS.name, len(picked)))
    return picked


'''
P.write_text(src[:start] + new + src[end:], encoding="utf-8")
print("已替换 sample_real，%d → %d 字节" % (len(src), len(src[:start] + new + src[end:])))
