# -*- coding: utf-8 -*-
import io, json, os, re, collections

ROOT = os.path.dirname(os.path.abspath(__file__))
p1 = json.load(io.open(os.path.join(ROOT, "_u_part1.json"), encoding="utf-8"))
p2 = json.load(io.open(os.path.join(ROOT, "_u_part2.json"), encoding="utf-8"))
items = p1 + p2

env = {
    "version": 1,
    "source": "notes/_merged/不可用部分.md",
    "note": "体系内不可用部分的结构化索引，供 skill 与 App 做红线自检",
    "items": items,
}
out = io.open(os.path.join(ROOT, "kb", "unusable.json"), "w", encoding="utf-8", newline="\n")
out.write(json.dumps(env, ensure_ascii=False, indent=1))
out.write("\n")
out.close()

L = []
def log(s):
    L.append(s)

# 1. reload check
raw = io.open(os.path.join(ROOT, "kb", "unusable.json"), encoding="utf-8").read()
data = json.loads(raw)
log("json.loads OK, items=%d, bytes=%d" % (len(data["items"]), len(raw.encode("utf-8"))))

# 2. id / cat checks
ids = [it["id"] for it in data["items"]]
expected = ["UN-%02d" % i for i in range(1, 37)]
log("ids continuous: %s" % (ids == expected))
cnt = collections.Counter(it["cat"] for it in data["items"])
log("cat counts: " + ", ".join("%s=%d" % (k, cnt[k]) for k in
    ["成瘾链条", "创伤锚定", "边界瓦解", "成本转移", "人格贬损", "信息控制"]))

# 3. required fields
need = ["id", "cat", "title", "practice", "quote", "source_file", "mechanism",
        "why_wrong", "keep_judgment", "today", "severity", "match_hints"]
bad = []
for it in data["items"]:
    for k in need:
        if k not in it or it[k] in ("", None):
            if k == "why_wrong":
                bad.append((it["id"], k))
            else:
                bad.append((it["id"], k))
    for k in ("fact", "boundary", "cost"):
        if k not in it.get("why_wrong", {}):
            bad.append((it["id"], "why_wrong." + k))
    if not (1 <= it["severity"] <= 5):
        bad.append((it["id"], "severity"))
    if not (8 <= len(it["match_hints"]) <= 15):
        bad.append((it["id"], "hints=%d" % len(it["match_hints"])))
    if len(it["quote"]) < 14:
        bad.append((it["id"], "quote_short=%d" % len(it["quote"])))
log("field issues: %s" % (bad if bad else "none"))

# 4. quote substring check against extracts
hit = 0
miss = []
for it in data["items"]:
    p = os.path.join(ROOT, "extracts", it["source_file"])
    if not os.path.exists(p):
        miss.append((it["id"], "FILE_MISSING", it["source_file"]))
        continue
    txt = io.open(p, encoding="utf-8").read()
    if it["quote"] in txt:
        hit += 1
    else:
        miss.append((it["id"], "QUOTE_MISS", it["quote"]))
log("quote hit: %d/%d" % (hit, len(data["items"])))
for m in miss:
    log("  MISS %s :: %s :: %s" % m)

# 5. quote appears in the notes md (consistency between json and chapter)
md = io.open(os.path.join(ROOT, "notes", "35_红线与黑名单_详解.md"), encoding="utf-8").read()
mdmiss = [it["id"] for it in data["items"] if it["quote"].replace('"', '"') not in md and it["quote"].replace('"', '"') not in md.replace('"', '"')]
log("quote present in chapter md: %d/%d" % (len(data["items"]) - len(mdmiss), len(data["items"])))
if mdmiss:
    log("  MD_MISS: " + ", ".join(mdmiss))

io.open(os.path.join(ROOT, "_u_check.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(L))
print("done")
