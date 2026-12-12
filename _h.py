import sys;sys.stdout.reconfigure(encoding="utf-8")
p="data/transcripts/06_11817560null8791912ad505da11.txt"
s=open(p,encoding="utf-8").read()
print("chars",len(s),"lines",s.count(chr(10))+1)
print(s[:600])
