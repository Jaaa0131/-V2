import re,glob,os
def cjk(s): return len(re.findall(r'[\u4e00-\u9fff]',s))
names=["07_资源收集","07_高阶理论中","07_~3"]
for name in names:
    md=open(f"extracts/{name}.md",encoding="utf-8").read()
    src=open(f"data/transcripts/{name}.txt",encoding="utf-8").read()
    ns=re.sub(r"\s+","",src)
    secs=["## 一、","## 二、","## 三、","## 四、","## 五、","## 六、"]
    q=[l[2:].strip() for l in md.splitlines() if l.startswith("> ")]
    miss=[x for x in q if re.sub(r"\s+","",x) not in ns]
    four=md.split("## 四、")[1].split("## 五、")[0]
    print(name,"CJK",cjk(md),"secs",all(s in md for s in secs),"quotes",len(q),"miss",len(miss),"four",four.count("\n- "))
    for m in miss: print("   MISS:",m)
