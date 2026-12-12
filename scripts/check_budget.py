# -*- coding: utf-8 -*-
"""提示词预算体检：把 50 条评测集各渲染一遍，量各块实际字数，判断能不能塞进小模型上下文。

口径：中文 1 字 ≈ 1 token（Qwen / Gemma 中文分词大致 0.6–1.2，按 1 是保守上限）。
真按 BPE 数要引第三方依赖，收益不值得；这里要的是「够不够」的判断，不是精确账。

用法：python scripts/check_budget.py [--profile A|B]
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render_prompt as R  # noqa: E402

# 与 PromptAssembler.Budget 同构
BUDGETS = {
    "A": dict(system=400, method=620, cases=200, anchor=120, failures=140, record=900,
              fewShot=0, output=700, overhead=90),
    "B": dict(system=400, method=620, cases=200, anchor=120, failures=140, record=2600,
              fewShot=0, output=900, overhead=90),
}

# 候选模型的上下文上限（token，含 prompt + 生成）
CTX = {"4K": 4096, "8K": 8192, "32K": 32768}


def trim_record(lines: list[str], budget: int) -> str:
    """与 PromptAssembler.trimRecord 同构：取最近 20 轮，单轮截断，超限每次丢最早 4 轮。"""
    out = []
    for line in lines[-20:]:
        limit = 60 if line.startswith("她：") else 80
        out.append(line if len(line) <= limit else line[:limit] + "…")
    text = "\n".join(out)
    while len(text) > budget and len(out) > 4:
        out = out[4:]
        text = "…省略…\n" + "\n".join(out)
    return text


def measure(budget: dict, anchor_k: int = 0) -> dict:
    d = json.loads((ROOT / "kb" / "eval_set.json").read_text(encoding="utf-8"))
    rows = []
    for it in d["items"]:
        cut = it.get("ctx_index", len(it.get("ctx", [])) - 1) + 1
        rec = ["%s：%s" % ("她" if t["side"] == "her" else "我", t["text"])
               for t in it.get("ctx", [])[:cut]]
        rep = R.E.analyze(it["her"])
        block_method = R.method_block(rep)
        rec_t = trim_record(rec, budget["record"])
        # 段间空行按 2 字算
        parts = {
            "system": R.SYSTEM,
            "method": "<method>\n" + block_method + "\n</method>",
            "rules": "<rules>\n" + R.RULES + "\n</rules>",
            "record": "<record>\n" + rec_t + "\n</record>",
            "out": "<out>只输出 JSON</out>",
        }
        if anchor_k:
            ab = R.anchor_block(it["her"], anchor_k, R._hits(it["her"], rep, 3))
            if ab:
                parts["anchor"] = ab
        if rep["failures"]:
            parts["watch"] = "<watch>\n" + "；".join("%s %s" % (f["id"], f["name"])
                                                     for f in rep["failures"]) + "\n</watch>"
        total = sum(len(v) for v in parts.values()) + 2 * len(parts)
        rows.append({"id": it["id"], "total": total,
                     "method_raw": len(block_method),
                     **{k: len(v) for k, v in parts.items()}})
    rows.sort(key=lambda r: -r["total"])
    return {"rows": rows, "budget": budget}


def main():
    prof = "A"
    if "--profile" in sys.argv:
        prof = sys.argv[sys.argv.index("--profile") + 1]
    anchor_k = int(sys.argv[sys.argv.index("--anchor") + 1]) if "--anchor" in sys.argv else 3
    b = BUDGETS[prof]
    cap = b["system"] + b["method"] + b["cases"] + b["anchor"] + b["failures"] + b["record"] \
        + b["fewShot"] + b["output"] + b["overhead"]
    res = measure(b, anchor_k)
    rows = res["rows"]
    n = len(rows)
    avg = sum(r["total"] for r in rows) / n
    p95 = rows[max(0, int(n * 0.05))]["total"]
    mx = rows[0]

    print("profile %s｜budget cap %d 字（含输出预留 %d，anchor %d 词=%s）"
          % (prof, cap, b["output"], anchor_k, "开" if anchor_k else "关"))
    print("50 条实测：max %d / p95 %d / avg %d" % (mx["total"], p95, avg))
    print("最大那条 %s，各块：%s" % (
        mx["id"], " ".join("%s=%s" % (k, mx.get(k, 0))
                          for k in ("system", "method", "rules", "record", "watch", "out"))))
    print()
    print("方法层原始长度：max %d / avg %d（budget.method=%d，超了会被 clip 掉尾部）"
          % (max(r["method_raw"] for r in rows),
             sum(r["method_raw"] for r in rows) // n, b["method"]))
    over = [r for r in rows if r["method_raw"] > b["method"]]
    if over:
        print("  ⚠ %d/%d 条方法层超预算：%s" % (
            len(over), n, " ".join("%s(%d)" % (r["id"], r["method_raw"]) for r in over[:8])))
    print()
    print("%-6s %-8s %-9s %-9s %s" % ("档位", "prompt", "+输出", "合计", "占用"))
    for name, ctx in CTX.items():
        need = mx["total"] + b["output"]
        print("%-6s %-8d %-9d %-9d %.0f%%%s" % (
            name, mx["total"], b["output"], need, need / ctx * 100,
            "  ← 装不下" if need > ctx else ""))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
