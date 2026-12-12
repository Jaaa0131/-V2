import sys;sys.stdout.reconfigure(encoding="utf-8")
s=open("data/transcripts/06_11817560null8791912ad505da11.txt",encoding="utf-8").read()
c="这个时候你就不要去强行让他叫老公了"
print(c in s)
t=open("extracts/06_11817560null8791912ad505da11.md",encoding="utf-8").read()
t=t.replace("> 那你就不要去强行让他叫老公了","> "+c)
open("extracts/06_11817560null8791912ad505da11.md","w",encoding="utf-8").write(t)
