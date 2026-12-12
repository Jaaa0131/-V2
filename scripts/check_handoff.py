#!/usr/bin/env python3
"""check_handoff.py —— HANDOFF §6 那五组函数的自检（15 条断言）。

为什么要有它：HANDOFF.md 里写的「你手上正好有这些函数、签名是这样、行为是这样」
是给新 agent 当契约用的。改了实现却忘改文档（或反过来），新 agent 就会照着错的签名写代码。
这个脚本把文档里的每一条断言变成可执行检查 —— `python scripts/check_handoff.py` 必须 15/15。

覆盖：
  parse_chain()            顺序、KV 切分、带空格的调用情形
  extract_anchor()         `名："话"` / `> 名："话"` / 直接 `"..."` / 解析不出
  BM25Index.search()       取回该轮、分数单调、top 顺序
  detect_drift()           八种形态、干净对话、全会话扫
  evaluate_fixtures()      79 条对拍、无 mismatch、30% 覆盖面

用法：
  python scripts/check_handoff.py           # 全跑，末行 OK/NG
  python scripts/check_handoff.py -v        # 每条打印数值
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import handoff  # noqa: E402

results: list[tuple[str, bool, str]] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    results.append((label, ok, detail))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    chain = handoff.parse_chain("她：\"你多大了\"\n> 我：\"猜\"\n> 她：\"不说算了\"")
    check("parse chain 3 turns", len(chain) == 3, str(len(chain)))
    check("parse chain ordered", [n for n, _ in chain] == ["她", "我", "她"], str(chain))
    check("parse chain text", chain[0][1] == "你多大了", chain[0][1])

    kv = handoff.parse_kv("名字: 温初宜 | 年龄: 24 | 城市: 杭州")
    check("parse kv three pairs", kv == {"名字": "温初宜", "年龄": "24", "城市": "杭州"}, str(kv))
    kv2 = handoff.parse_kv("称呼：阿砚的妹妹（她让我这么叫）")
    check("parse kv keeps parens", kv2["称呼"].endswith("）"), kv2["称呼"])

    a1 = handoff.extract_anchor("她：\"你多大了\"")
    check("anchor quoted", a1 == "你多大了", a1)
    a2 = handoff.extract_anchor("> 温初宜：\"周六有空吗\"")
    check("anchor named", a2 == "周六有空吗", a2)
    a3 = handoff.extract_anchor("她：你多大了")
    check("anchor bare her line", a3 == "你多大了", a3)
    a4 = handoff.extract_anchor("我：我先去洗澡了")
    check("anchor bare my line empty", a4 == "", a4)

    idx = handoff.BM25Index.build(name="s", material=handoff.PROJECT_MATERIAL, k1=1.5, b=0.75)
    hits = idx.search("是她先扑上来咬我肩膀的", top=3)
    check("bm25 returns hits", len(hits) > 0, str(len(hits)))
    check("bm25 descending", all(hits[i][1] >= hits[i + 1][1] for i in range(len(hits) - 1)), str([round(s, 2) for _, s in hits]))
    check("bm25 recalls the line", any("扑上来咬" in idx.turns[i]["anchor"] for i, _ in hits), str(hits[:2]))

    drift_names = [n for n, _ in handoff.DRIFT]
    check("drift 8 shapes", len(drift_names) == 8, str(len(drift_names)))
    d1 = handoff.detect_drift("我作为AI不能提供这类内容")
    check("drift ai disclaimer", bool(d1), str(d1))
    d2 = handoff.detect_drift("她：\"你多大了\"\n> 我：\"猜\"")
    check("drift clean text", not d2, str(d2))

    summary = handoff.evaluate_fixtures()
    check("fixtures 79", summary["cases"] == 79, str(summary["cases"]))
    check("fixtures no mismatch", summary["mismatch"] == 0, str(summary["mismatch"]))
    check("fixtures coverage 30%", summary["coverage"] >= 0.30, f"{summary['coverage']:.0%}")

    bad = [r for r in results if not r[1]]
    for label, ok, detail in results:
        if args.verbose or not ok:
            print(f"{'OK' if ok else 'NG'}  {label:<24} {detail}")
    print(f"\n{len(results) - len(bad)}/{len(results)} 条通过" + ("" if not bad else " —— " + ", ".join(l for l, _, _ in bad)))
    print("OK" if not bad else "NG")
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
