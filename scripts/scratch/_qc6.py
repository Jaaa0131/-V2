import re,sys
sys.stdout.reconfigure(encoding="utf-8")
pairs=[("extracts/06_2409349920181028203557.md","data/transcripts/06_2409349920181028203557.txt")]
for md,txt in pairs:
    t=open(md,encoding="utf-8").read(); s=open(txt,encoding="utf-8-sig").read()
    print("==",md)
    print("中文字符",len(re.findall(r"[\u4e00-\u9fff]",t)))
    print("节","".join(h for h in "一二三四五六" if re.search(r"^## "+h+"、",t,re.M)))
    for sec in re.split(r"^## ",t,flags=re.M):
        if sec.startswith("四、"): print("判断链",len([l for l in sec.splitlines() if l.startswith("- ")]))
    qs=[l[2:].strip() for l in t.splitlines() if l.startswith("> ")]
    miss=[q for q in qs if q not in s]
    print("引文",len(qs),"命中",len(qs)-len(miss))
    for q in miss: print("  MISS:",q)
