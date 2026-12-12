# -*- coding: utf-8 -*-
"""生成 Swift 侧一致性 fixtures（engine_fixtures.json）。

Swift 不能在国内 Windows 上跑，所以「Swift 引擎 == Python 引擎」这条验收只能这样钉：
Python 先把 60 条输入算成期望输出，写进 Tests/Fixtures/engine_fixtures.json；
Swift 单测 EngineParityTests 读同一份文件、本地重算、逐字段比对。
CI 的 macos runner 上跑 xcodebuild test 就是 parity 门禁。

抽样的目的不是「好看的样例」，是**覆盖 20 个 intent + 7 个边界**：
  - 每个 intent code 至少 1 条（从真实案例的 her 消息里找）
  - 单字冷淡 / 明确拒绝 / 主动邀约 / 深夜情绪 / 自拍 / 废测 / 超长真心话
  - 每条带 4–8 轮上下文，因为特征窗口 window_turns=6

用法：
    python scripts/gen_engine_fixtures.py            # 写盘
    python scripts/gen_engine_fixtures.py --check    # 只校验现有文件仍与引擎一致
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine_ref as E  # noqa: E402

BASE = Path(__file__).resolve().parent.parent
CASES = BASE / "kb" / "cases_clean.jsonl"
OUT = BASE / "app" / "QGChatCoach" / "Tests" / "Fixtures" / "engine_fixtures.json"

# 边界样例：手写，因为真实案例里未必有这些形态，但线上一定遇到
SYNTHETIC = [
    ("嗯", None, ""),
    ("哦", None, ""),
    ("随便", None, ""),
    ("今天不行，我有事", None, "周末有空出来喝一杯吗"),
    ("改天吧，最近比较忙", None, ""),
    ("我周末没事，你呢", None, ""),
    ("睡不着", 1, ""),
    ("好累啊，不想说话", 1, ""),
    ("你是不是对谁都这样", None, ""),
    ("你身边那么多女生", None, ""),
    ("[图片]", None, ""),
    ("[语音]", None, ""),
    ("早点睡，别熬夜了", None, ""),
    ("宝宝你在干嘛", None, ""),
    ("你今天怎么这么会聊", None, ""),
]


def case_line(cid, raw, hour, action):
    rep = E.analyze(raw, action, hour)
    return {
        "id": cid, "raw": raw, "hour": hour, "action": action,
        "expect": {
            "score_raw": rep["score"]["raw"],
            "band": rep["score"]["band"],
            "band_action": rep["score"]["band_action"],
            "stage": rep["stage"]["id"],
            "intents": [i["code"] for i in rep["intents"]],
            "failures": [f["id"] for f in rep["failures"]],
            "features": {k: v for k, v in rep["features"].items() if v},
            "last_her": rep["last_her"],
        },
    }


def _talk_turns(d):
    return [t for t in d["turns"] if t.get("kind", "talk") == "talk"
            and t.get("side") in ("her", "me")]


def _render(turns, i, back):
    lo = max(0, i - back)
    ctx = turns[lo:i + 1]
    return "\n".join("%s: %s" % ("我" if x["side"] == "me" else "她", x["text"]) for x in ctx)


REAL_IDS = BASE / "kb" / "fixture_real_ids.json"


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


def intent_coverage():
    """每个 intent 至少一条能触发的输入。

    直接拿 pattern 里最长的那条当话，是为了保证 fixtures 覆盖到规则表的每一类；
    真实案例抽不到 JEALOUSY / MEET_AFTERMATH 这类低频意图（SILENCE 无 pattern，跳过）。
    """
    out = []
    for it in E.RULES["intents"]:
        pats = [p for p in it.get("patterns", []) if p]
        if not pats:
            continue
        pats.sort(key=len, reverse=True)
        out.append((pats[0], None, ""))
    return out


def build():
    items = []
    for raw, hour, action in SYNTHETIC + intent_coverage():
        items.append(case_line(f"syn-{len(items):02d}", raw, hour, action))
    for r in sample_real():
        items.append(case_line(r["id"], r["raw"], None, ""))
    return {"version": "1.0", "engine": "engine_ref.py", "th": E.TH, "cases": items}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    data = build()
    print(f"生成 {len(data['cases'])} 条 fixtures")
    intents = {}
    for c in data["cases"]:
        for i in c["expect"]["intents"]:
            intents[i] = intents.get(i, 0) + 1
    print("intent 覆盖：", ", ".join(f"{k}×{v}" for k, v in sorted(intents.items())))
    print(f"未分类 {sum(1 for c in data['cases'] if not c['expect']['intents'])} 条")
    if a.check:
        if not OUT.exists():
            print("fixtures 不存在")
            return 1
        old = json.loads(OUT.read_text(encoding="utf-8"))
        # 按 id 比对，不按位置 —— 真实案例的抽样池随意图匹配结果变动，
        # 一旦某条 id 进出，位置就会整体平移，zip 比对会把后面所有条目误报成差异。
        old_map = {c.get("id"): c.get("expect") for c in old.get("cases", [])}
        new_map = {c["id"]: c["expect"] for c in data["cases"]}
        diff = [cid for cid in new_map if new_map[cid] != old_map.get(cid)]
        gone = [cid for cid in old_map if cid not in new_map]
        if diff:
            print(f"内容变化 {len(diff)} 条：{diff[:5]}")
        if gone:
            print(f"已消失 {len(gone)} 条：{gone[:5]}")
        if not diff and not gone:
            print("与现有文件一致")
        return 1 if (diff or gone) else 0
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"→ {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
