import re, glob, os
base = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts"
files = ["07_", "07_~2", "07_~3", "07_资源收集", "07_高阶理论中", "07_~4",
         "07_高阶理论上", "07_高阶理论下", "08_大战拜金女", "08_龙岗健身教练mp4",
         "08_长期关系框架的设定mp4", "08_一天聊成女朋友的核心逻辑微信",
         "06_魅惑术高阶玩法大战微商高分妹上", "06_一次TD案例上"]
out = []
for f in files:
    p = os.path.join(base, f + ".md")
    md = open(p, encoding="utf-8").read()
    sec2 = md.split("## 二、")[1].split("## 三、")[0]
    qs = [l[2:] for l in sec2.split("\n") if l.startswith("> ")]
    out.append("=== " + f + "  (" + str(len(qs)) + " quotes)")
    for q in qs[:3]:
        out.append("   " + q[:60])
    out.append("")
open(r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\rep_quotes.txt", "w", encoding="utf-8").write("\n".join(out))
print("ok")
