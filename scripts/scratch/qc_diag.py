import io, re, sys, json

name = sys.argv[1]
md = open(f"extracts/{name}.md", encoding="utf-8").read()
src = open(f"data/transcripts/{name}.txt", encoding="utf-8").read()
n = lambda s: re.sub(r"\s+", "", s)

lines = md.split("\n")
out = []
cur = None
for i, l in enumerate(lines):
    m = re.match(r"^\*\*(\d+)｜(.+)\*\*$", l)
    if m:
        cur = (m.group(1), m.group(2))
        out.append([cur, None])
    elif l.startswith("> ") and out:
        out[-1][1] = l[2:]

res = []
for (idx, title), q in out:
    ok = q is not None and n(q) in n(src)
    res.append({"idx": idx, "title": title, "ok": ok, "q": q or ""})

secs = re.split(r"^## ", md, flags=re.M)
info = []
for s in secs[1:]:
    head = s.split("\n")[0]
    cjk = len(re.findall(r"[\u4e00-\u9fff]", s))
    info.append((head, cjk))

with io.open("diag_out.txt", "w", encoding="utf-8") as f:
    f.write("TOTAL CJK=%d\n\n" % len(re.findall(r"[\u4e00-\u9fff]", md)))
    for head, cjk in info:
        f.write("SEC %s  cjk=%d\n" % (head, cjk))
    f.write("\nQUOTES:\n")
    for r in res:
        f.write("%s %s | %s | cjk=%d\n" % ("OK " if r["ok"] else "MISS", r["idx"], r["title"], len(re.findall(r"[\u4e00-\u9fff]", r["q"]))))
        if not r["ok"]:
            f.write("    Q= %s\n" % r["q"])
print("written")
