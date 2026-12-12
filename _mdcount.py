import io, re, os
base = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study"
p = os.path.join(base, "notes", "35_红线与黑名单_详解.md")
text = io.open(p, "r", encoding="utf-8").read()
def han(s): return len(re.findall(r"[\u4e00-\u9fff]", s))
# split by H2 and H3
lines = text.split("\n")
cur2 = "FRONT"; cur3 = None; buf2 = {}; buf3 = []
order = []
for ln in lines:
    if ln.startswith("## "):
        if cur3: buf3.append((cur3, han("\n".join(acc3))))
        acc3 = []
        cur2 = ln.strip()
        buf2[cur2] = 0
    if ln.startswith("### "):
        if cur3: buf3.append((cur3, han("\n".join(acc3))))
        cur3 = ln.strip(); acc3 = []
    acc3.append(ln) if cur3 else None
    if cur3 is None: buf2[cur2] = buf2.get(cur2, 0) + han(ln)
    else: buf2[cur2] = buf2.get(cur2, 0) + han(ln)
if cur3: buf3.append((cur3, han("\n".join(acc3))))
out = []
out.append("TOTAL %d" % han(text))
out.append("--- H2 ---")
for k, v in buf2.items(): out.append("%5d  %s" % (v, k))
out.append("--- H3 ---")
for k, v in buf3: out.append("%5d  %s" % (v, k))
io.open(os.path.join(base, "_u_mdc.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(out))
print("done")
