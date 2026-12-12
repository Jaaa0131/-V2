import sys
sys.stdout.reconfigure(encoding="utf-8")
raw=open("data/transcripts/06_1.txt","rb").read()
for enc in ("utf-8-sig","gbk"):
    try:
        s=raw.decode(enc)
        print("== decoded as",enc,"chars",len(s))
        print(s[:200].replace("\n"," | "))
    except Exception as e:
        print(enc,"fail",e)
s=raw.decode("utf-8",errors="replace")
try:
    fixed=s.encode("gbk",errors="replace").decode("utf-8",errors="replace")
    print("== mojibake-fix:")
    print(fixed[:300].replace("\n"," | "))
except Exception as e:
    print("fix fail",e)
