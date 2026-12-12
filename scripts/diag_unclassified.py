# -*- coding: utf-8 -*-
"""未分类归因：把评测集 50 条按「引擎判的 vs 标注的」摊开，看 6% 命中率卡在哪。

输出三类：
  HIT    判对了
  WRONG  判了但判错（规则写歪了，改 pattern）
  MISS   判未分类（本该命中，缺模式 or 不该当意图）

用法：python scripts/diag_unclassified.py [--all]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import engine_ref as E  # noqa: E402


def main():
    show_all = "--all" in sys.argv
    d = json.loads((ROOT / "kb" / "eval_set.json").read_text(encoding="utf-8"))
    hit, wrong, miss = [], [], []
    for it in d["items"]:
        rep = E.analyze(it["her"])
        got = [x["code"] for x in (rep.get("intents") or [])]
        want = it.get("intent")
        if not got:
            miss.append((it, want))
        elif want and got[0] == want:
            hit.append((it, want))
        else:
            wrong.append((it, want, got))

    print("HIT %d / WRONG %d / MISS %d（共 %d）"
          % (len(hit), len(wrong), len(miss), len(d["items"])))
    print()

    if wrong:
        print("== 判错（规则写歪 / 优先级被抢）==")
        for it, want, got in wrong:
            print("%-5s 标=%-14s 判=%s" % (it["id"], want, got))
            print("      她：%s" % it["her"])
        print()

    print("== 未分类（缺模式 or 不该当意图）==")
    for it, want in miss:
        print("%-5s 标=%-14s 她：%s" % (it["id"], want, it["her"]))
        if show_all:
            print("      ctx尾：%s" % " | ".join(t["text"][:18] for t in it.get("ctx", [])[-3:]))
            print("      标注：%s" % (it.get("label_note") or it.get("note") or "")[:90])
    print()

    from collections import Counter
    print("未分类按标注意图分组：%s"
          % dict(Counter(w for _, w in miss).most_common()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
