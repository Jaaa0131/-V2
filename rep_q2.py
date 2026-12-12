import os
base = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts"
files = ["08_一次聊天19岁小可爱深夜打车来我家更多资料+微信zlon", "08_长沙168大长腿案例mp4"]
out = []
for f in files:
    md = open(os.path.join(base, f + ".md"), encoding="utf-8").read()
    sec2 = md.split("## 二、")[1].split("## 三、")[0]
    qs = [l[2:] for l in sec2.split("\n") if l.startswith("> ")]
    out.append("=== " + f + "  (" + str(len(qs)) + ")")
    for q in qs:
        out.append("   " + q[:56])
open(r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\rep_q2.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
