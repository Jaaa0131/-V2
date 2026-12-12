import re,sys
sys.stdout.reconfigure(encoding='utf-8')
pairs=[("extracts/06_一次性TD下楚王.md","data/transcripts/06_一次性TD下楚王.txt"),
       ("extracts/06_11403292null01f7fa85b13b12bf.md","data/transcripts/06_11403292null01f7fa85b13b12bf.txt"),
       ("extracts/06_如何打造一秒吸引女生的展示面.md","data/transcripts/06_如何打造一秒吸引女生的展示面.txt")]
for md,src in pairs:
    t=open(md,encoding='utf-8').read(); s=open(src,encoding='utf-8').read()
    zh=len(re.findall(r'[\u4e00-\u9fff]',t))
    heads=re.findall(r'^## ([一二三四五六])、',t,re.M)
    sec4=t.split('## 四、')[1].split('## 五、')[0]
    qs=[l[2:].strip() for l in t.split('## 二、')[1].split('## 三、')[0].splitlines() if l.startswith('> ')]
    miss=[q for q in qs if q not in s]
    print("==",md.split('/')[-1],"中文字符",zh,"节",''.join(heads),"判断链",len(re.findall(r'^- ',sec4,re.M)),"引文",len(qs),"命中",len(qs)-len(miss))
    for q in miss: print("   MISS:",q[:60])
