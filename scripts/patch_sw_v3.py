# -*- coding: utf-8 -*-
"""signal_weights v3：补「她主动联系 / 已有亲密」两个正信号，并加两条 override
（拒绝史门控、已有亲密不判降温）。幂等。"""
import io
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
P = BASE / "kb" / "signal_weights.json"

POS_ADD = {
    "initiates_contact": 1.2,   # 她主动开启话题/发第一条
    "established_intimacy": 1.0,  # 已有亲密关系（此前的确认阶梯走到 L4 以上）
}
OVR_ADD = [
    {"when": "最近 7 天内她明确拒绝过一次（拒绝史）",
     "effect": "兴趣分封顶 5；这一轮只给「稳」或「退」；不做邀约、不做身体推进、不上任何升级型手法；"
               "她之后主动联系不等于窗口重开——先按「她在恢复」处理，连续两次主动且给出替代时间才解除门控"},
    {"when": "established_intimacy 命中（已有亲密关系）",
     "effect": "不因回复变短而判降温：按「她在忙/在收」处理，不加「追问、补话题、催约」；"
               "短回复只降低投入，不降阶段"},
]


def main():
    d = json.loads(P.read_text(encoding="utf-8"))
    added = 0
    for k, v in POS_ADD.items():
        if k not in d["pos"]:
            d["pos"][k] = v
            added += 1
    have = {tuple(sorted(o.items())) for o in d["overrides"]}
    for o in OVR_ADD:
        if tuple(sorted(o.items())) not in have:
            d["overrides"].append(o)
            added += 1
    d["version"] = "1.3"
    P.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    print("pos=%d neg=%d overrides=%d added=%d size=%d"
          % (len(d["pos"]), len(d["neg"]), len(d["overrides"]), added, P.stat().st_size))


if __name__ == "__main__":
    sys.exit(main())
