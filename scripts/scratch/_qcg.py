import re,sys,io
sys.stdout.reconfigure(encoding="utf-8")
md,txt=sys.argv[1],sys.argv[2]
t=open(md,encoding="utf-8").read()
s=open(txt,encoding="utf-8").read()
# section 2 quotes
try:
    sec2=t.split("## 二、")[1].split("## 三、")[0]
except IndexError:
    sec2=""
quotes=[l[2:].strip() for l in sec2.splitlines() if l.startswith("> ")]
miss=[]
for q in quotes:
    core=re.sub(r"\s+","",q)
    if q not in s and core not in re.sub(r"\s+","",s):
        miss.append(q)
try:
    sec4=t.split("## 四、")[1].split("## 五、")[0]
except IndexError:
    sec4=""
bullets=len([l for l in sec4.splitlines() if l.strip().startswith("- ")])
heads=re.findall(r"^## ([一二三四五六])、",t,re.M)
print("中文字符",len(re.findall(r"[\u4e00-\u9fff]",t)))
print("节","".join(heads))
print("判断链",bullets)
print("引文",len(quotes),"命中",len(quotes)-len(miss))
for m in miss: print("  MISS:",m)
