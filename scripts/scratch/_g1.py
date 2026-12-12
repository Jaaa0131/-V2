import sys,re
sys.stdout.reconfigure(encoding="utf-8")
s=open("data/transcripts/06_第六术极限引诱精剪版.txt",encoding="utf-8-sig").read()
for m in re.finditer("占你便宜|占我便宜|一起睡",s):
    print(repr(s[max(0,m.start()-40):m.start()+30]))
