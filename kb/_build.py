# -*- coding: utf-8 -*-
"""合并 unusable.json 基字段 + 手写补充字段，产出 playbook_part1.json，并自检。"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from _part_a import A
from _part_b import B
from _part_c import C

NEW = {e["id"]: e for e in (A + B + C)}

with open(os.path.join(HERE, "unusable.json"), encoding="utf-8") as f:
    src = json.load(f)

WANT = ["UN-%02d" % n for n in range(1, 20)]
base = {i["id"]: i for i in src["items"] if i["id"] in WANT}

FIELDS = ["match_hints", "why_it_works", "steps", "her_likely_reaction",
          "if_seen_through", "modern_rewrite", "operational_risk", "combo_with"]

entries = []
for eid in WANT:
    b = base[eid]
    n = NEW[eid]
    e = {
        "id": eid,
        "cat": b["cat"],
        "title": b["title"],
        "practice": b["practice"],
        "quote": b["quote"],
        "source_file": b["source_file"],
        "severity": b["severity"],
    }
    for k in FIELDS:
        e[k] = n[k]
    entries.append(e)

doc = {
    "meta": {
        "scope": "类别1-3",
        "count": len(entries),
        "note": "技术知识库：保留完整执行细节与话术",
    },
    "entries": entries,
}

out = os.path.join(HERE, "playbook_part1.json")
with open(out, "w", encoding="utf-8", newline="\n") as f:
    json.dump(doc, f, ensure_ascii=False, indent=2)

# ---------- 自检 ----------
with open(out, "rb") as f:
    raw = f.read()
assert not raw.startswith(b"\xef\xbb\xbf"), "BOM 存在"
chk = json.loads(raw.decode("utf-8"))

hits, step_range, errs, rlen = 0, [], [], []
for e in chk["entries"]:
    ep = os.path.join(ROOT, "extracts", e["source_file"])
    txt = open(ep, encoding="utf-8").read()
    if e["quote"] in txt:
        hits += 1
    else:
        errs.append("quote miss: " + e["id"])

    st = e["steps"]
    step_range.append(len(st))
    if not (3 <= len(st) <= 8):
        errs.append("steps count %s: %d" % (e["id"], len(st)))
    sc = sum(1 for s in st if s.get("script"))
    if sc < 2:
        errs.append("scripts %s: %d" % (e["id"], sc))
    if len(e["match_hints"]) != 15:
        errs.append("hints %s: %d" % (e["id"], len(e["match_hints"])))
    if len(e["combo_with"]) > 3:
        errs.append("combo %s: %d" % (e["id"], len(e["combo_with"])))
    for k in ("high", "mid", "low"):
        ln = len(e["her_likely_reaction"][k])
        rlen.append(ln)
        if not (55 <= ln <= 135):
            errs.append("reaction %s.%s len %d" % (e["id"], k, ln))
    w = len(e["why_it_works"])
    if not (180 <= w <= 520):
        errs.append("why len %s: %d" % (e["id"], w))
    m = len(e["modern_rewrite"])
    if not (140 <= m <= 420):
        errs.append("modern len %s: %d" % (e["id"], m))
    if e["if_seen_through"].count("\n") != 2:
        errs.append("seen_through lines %s" % e["id"])
    for bad in ("谨慎", "免责", "请勿", "建议合法", "道德", "不合适使用"):
        if bad in json.dumps(e, ensure_ascii=False):
            errs.append("banned word %s in %s" % (bad, e["id"]))

print("entries:", len(chk["entries"]))
print("bytes:", len(raw))
print("quote hits: %d/%d" % (hits, len(chk["entries"])))
print("steps range:", min(step_range), "-", max(step_range))
print("errors:", errs if errs else "none")
print("why len:", min(len(e["why_it_works"]) for e in chk["entries"]),
      "-", max(len(e["why_it_works"]) for e in chk["entries"]))
print("modern len:", min(len(e["modern_rewrite"]) for e in chk["entries"]),
      "-", max(len(e["modern_rewrite"]) for e in chk["entries"]))
