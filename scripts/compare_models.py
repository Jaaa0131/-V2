#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""对照两份 run_local_eval 产物：同一条用例、两个模型，逐条并排 + 汇总差异。
用法：
  python scripts/compare_models.py local/eval_local_3b.json local/eval_local_7b.json
  python scripts/compare_models.py a.json b.json --out local/_cmp.md
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

BANDS = (("steady", "稳"), ("push", "进"), ("pull_back", "退"))


def load(p: Path) -> dict:
    return json.loads(p.read_text(encoding="utf-8"))


def vals(g: dict, key: str) -> list[str]:
    v = g.get(key)
    if isinstance(v, str):
        return [v] if v.strip() else []
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str) and x.strip()]
    return []


def grade(raw: str) -> dict:
    g = None
    try:
        g = json.loads(raw)
    except Exception:
        pass
    out = {"ok": isinstance(g, dict), "三档": 0, "问号": 0, "长": 0.0, "句": []}
    if not isinstance(g, dict):
        return out
    total_chars, n_sent, q = 0, 0, 0
    for key, _ in BANDS:
        for s in vals(g, key):
            n_sent += 1
            total_chars += len(s)
            if "？" in s or "?" in s:
                q += 1
            out["句"].append(s)
    out["三档"] = sum(1 for key, _ in BANDS if vals(g, key))
    out["问号"] = q
    out["长"] = round(total_chars / n_sent, 1) if n_sent else 0.0
    return out


def summary(d: dict) -> dict:
    rows = [r for r in d.get("rows", []) if r.get("json_ok")]
    if not rows:
        return {"n": 0}
    gs = [grade(r.get("raw", "")) for r in rows]
    return {
        "n": len(rows),
        "模型": d.get("model", "?"),
        "三档齐全率": round(sum(1 for g in gs if g["三档"] == 3) / len(gs), 3),
        "问号句占比": round(
            (sum(g["问号"] for g in gs) / max(1, sum(len(g["句"]) for g in gs))), 3),
        "平均字数": round(sum(g["长"] for g in gs) / len(gs), 1),
        "秒每条": round(d.get("平均耗时", d.get("均耗时", 0)), 1),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    da, db = load(Path(args.a)), load(Path(args.b))
    ra = {r["id"]: r for r in da.get("rows", [])}
    rb = {r["id"]: r for r in db.get("rows", [])}

    lines = ["# 模型对照", ""]
    for tag, d in (("A", da), ("B", db)):
        s = summary(d)
        lines.append("**%s** `%s` · %d 条 · 三档 %.0f%% · 问号 %.0f%% · 均长 %.1f · %.1f 秒/条"
                     % (tag, s.get("模型", "?"), s.get("n", 0),
                        s.get("三档齐全率", 0) * 100, s.get("问号句占比", 0) * 100,
                        s.get("平均字数", 0), s.get("秒每条", 0)))
    lines += ["", "| 用例 | 她 | A 稳 / 进 / 退 | B 稳 / 进 / 退 |", "|---|---|---|---|"]

    for i in sorted(set(ra) | set(rb)):
        her = (ra.get(i) or rb.get(i) or {}).get("her", "")
        def cell(r):
            if not r:
                return "—"
            g = None
            try:
                g = json.loads(r.get("raw", ""))
            except Exception:
                return "解析失败"
            if not isinstance(g, dict):
                return "解析失败"
            parts = []
            for key, _ in BANDS:
                v = vals(g, key)
                parts.append(v[0] if v else "✗")
            return " / ".join(parts)
        lines.append("| %s | %s | %s | %s |" % (i, her, cell(ra.get(i)), cell(rb.get(i))))

    text = "\n".join(lines)
    if args.out:
        (ROOT / args.out).write_text(text, encoding="utf-8")
        print("已写入 %s" % args.out)
    else:
        print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
