import re,sys
sys.stdout.reconfigure(encoding='utf-8')
pairs=[("extracts/06_11817560null8791912ad505da11.md","data/transcripts/06_11817560null8791912ad505da11.txt")]
for md,src in pairs:
    t=open(md,encoding='utf-8').read(); s=open(src,encoding='utf-8').read()
    print("中文字符",len(re.findall(r'[\u4e00-\u9fff]',t)))
    print("节",''.join(re.findall(r'^## ([一二三四五六])、',t,re.M)))
    sec4=t.split('## 四、')[1].split('## 五、')[0]
    print("判断链",len(re.findall(r'^- ',sec4,re.M)))
    qs=[l[2:].strip() for l in t.split('## 二、')[1].split('## 三、')[0].splitlines() if l.startswith('> ')]
    miss=[q for q in qs if q not in s]
    print("引文",len(qs),"命中",len(qs)-len(miss))
    for q in miss: print("  MISS:",q)
