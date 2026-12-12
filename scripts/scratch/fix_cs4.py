import re
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_长沙168大长腿案例mp4.md"
md = open(p, encoding="utf-8").read()

drop = ["翻朋友圈＝IOI"]
lines = md.split("\n")
out, i = [], 0
while i < len(lines):
    m = re.match(r"^\*\*(\d+)｜(.+)\*\*$", lines[i])
    if m and m.group(2) in drop:
        i += 1
        while i < len(lines) and not re.match(r"^\*\*\d+｜", lines[i]) and not lines[i].startswith("## "):
            i += 1
        continue
    out.append(lines[i])
    i += 1
md = "\n".join(out)

reps = [
    ("；§4 补\"闲聊只作铺垫\"——每个浅层话题必须能引出自己的价值，否则不说；§5 补\"有力描述＋推拉\"与\"预选价值\"（不解释动机，只给事实：消息懒得回）；§6 补\"她提要求就不解释\"，一句\"好像是这样的\"带过。",
     "；§4 补\"闲聊只作铺垫\"——每个浅层话题都要能引出自己的价值；§5 补\"预选价值\"（不解释动机，只给事实）；§6 补\"她提要求就不解释\"。"),
    ("- **\"第一次见面一定不花钱\"**：方向对，但绝对化会变算计 → 替代：不为交换付费，正常场合该付的付。",
     "- **\"第一次见面一定不花钱\"**：绝对化会变算计 → 替代：不为交换付费，该付的付。"),
]
for a, b in reps:
    if a not in md:
        print("MISS REPL:", a[:24])
    md = md.replace(a, b)

n = 0
def rep(m):
    global n
    n += 1
    return "**%d｜%s**" % (n, m.group(2))
md = re.sub(r"^\*\*(\d+)｜(.+)\*\*$", rep, md, flags=re.M)
open(p, "w", encoding="utf-8").write(md)
print("quotes", n, "cjk", len(re.findall(r"[\u4e00-\u9fff]", md)))
