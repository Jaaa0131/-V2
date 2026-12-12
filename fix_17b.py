import re
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_一次聊天19岁小可爱深夜打车来我家更多资料+微信zlon.md"
md = open(p, encoding="utf-8").read()
drop = ["关键词绕回自己", "不给拒绝的机会"]
lines = md.split("\n")
out = []
i = 0
while i < len(lines):
    l = lines[i]
    m = re.match(r"^\*\*(\d+)｜(.+)\*\*$", l)
    if m and m.group(2) in drop:
        i += 1
        while i < len(lines) and not re.match(r"^\*\*\d+｜", lines[i]) and not lines[i].startswith("## "):
            i += 1
        continue
    out.append(l)
    i += 1
md = "\n".join(out)
n = 0
def rep(m):
    global n
    n += 1
    return "**%d｜%s**" % (n, m.group(2))
md = re.sub(r"^\*\*(\d+)｜(.+)\*\*$", rep, md, flags=re.M)
# tighten step 4 in section three so the dropped quote's method survives
md = md.replace("4. **价值对刷**：她说有伞，你说暴雨里还去健身；她给一条，你回一条，不空接。",
                "4. **价值对刷**：她说有伞，你说暴雨里还去健身；她提羽毛球，你答网球——她给一条，你回一条自己的。")
open(p, "w", encoding="utf-8").write(md)
print("renumbered", n)
