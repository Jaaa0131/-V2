import sys, re, os
base = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study"
name = sys.argv[1]
md_path = os.path.join(base, "extracts", name + ".md")
txt_path = os.path.join(base, "data", "transcripts", name + ".txt")
md = open(md_path, encoding="utf-8").read()
src = re.sub(r"\s+", "", open(txt_path, encoding="utf-8").read())
head = sys.argv[2] if len(sys.argv) > 2 else None
if head:  # same-course pool for recycled quotes
    import glob
    pool = ""
    for p in glob.glob(os.path.join(base, "data", "transcripts", head + "*.txt")):
        pool += re.sub(r"\s+", "", open(p, encoding="utf-8").read())
else:
    pool = ""

secs = ["一、", "二、", "三、", "四、", "五、", "六、"]
found = [s for s in secs if ("## " + s) in md]
cjk = len(re.findall(r"[\u4e00-\u9fff]", md))

quotes = [l[2:].strip() for l in md.splitlines() if l.startswith("> ")]
miss = [q for q in quotes if re.sub(r"\s+", "", q) not in src]
miss_pool = [q for q in miss if re.sub(r"\s+", "", q.replace("【", "").replace("】","")) not in pool] if pool else []

try:
    sec4 = md.split("## 四、")[1].split("## 五、")[0]
    chains = sec4.count("\n- ")
except IndexError:
    chains = 0
try:
    sec5 = md.split("## 五、")[1].split("## 六、")[0]
    fails = sec5.count("\n- ")
except IndexError:
    fails = 0

print("file:", name)
print("cjk=%d sections=%d/6 %s" % (cjk, len(found), "".join(found)))
print("quotes=%d miss_src=%d miss_pool=%d" % (len(quotes), len(miss), len(miss_pool)))
print("chains_sec4=%d fails_sec5=%d" % (chains, fails))
for q in miss:
    print("MISS_SRC:", q[:50])
