# -*- coding: utf-8 -*-
import re, os, sys, glob

BASE = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study"
EX = os.path.join(BASE, "extracts")
TX = os.path.join(BASE, "data", "transcripts")

def norm(s):
    return re.sub(r"\s+", "", s)

def cjk(s):
    return len(re.findall(r"[\u4e00-\u9fff]", s))

targets = ["07_~4", "07_~5", "07_高阶理论上", "07_高阶理论下"]

# pool of same-course sources for recycled quotes (07_~5)
pool = ""
for p in glob.glob(os.path.join(TX, "07_*.txt")):
    if os.path.basename(p).replace(".txt", "") != "07_~5":
        pool += norm(open(p, encoding="utf-8", errors="replace").read())

for t in targets:
    mp = os.path.join(EX, t + ".md")
    md = open(mp, encoding="utf-8").read()
    src_p = os.path.join(TX, t + ".txt")
    src = norm(open(src_p, encoding="utf-8", errors="replace").read()) if os.path.exists(src_p) else ""
    secs = [s for s in ["一、", "二、", "三、", "四、", "五、", "六、"] if "## " + s in md]
    quotes = [l[2:].strip() for l in md.split("\n") if l.startswith("> ")]
    miss = [q for q in quotes if norm(q) not in src]
    if t == "07_~5":
        miss_pool = [q for q in quotes if norm(q) not in pool]
    else:
        miss_pool = []
    try:
        s4 = md.split("## 四、")[1].split("## 五、")[0]
        chains = s4.count("\n- ")
    except IndexError:
        chains = -1
    print(f"== {t}")
    print(f"   cjk={cjk(md)}  sections={len(secs)}/6 {''.join(secs)}")
    print(f"   quotes={len(quotes)}  miss_src={len(miss)}  miss_same_course={len(miss_pool)}")
    for q in miss[:6]:
        print("   MISS_SRC:", q)
    for q in miss_pool[:6]:
        print("   MISS_POOL:", q)
    print(f"   chains_sec4={chains}")
