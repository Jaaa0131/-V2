import re
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_长沙168大长腿案例mp4.md"
md = open(p, encoding="utf-8").read()

drop = ["先正向后负向", "互动＝讲自己", "没接就算了"]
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
    ("中段她发自己的照片，他夸腰又提胸小做平衡（见失效点）；她发健身照，他拿健身价值往回切。热度上来后她想约称呼，他说\"你该称呼我什么，我让你想一个\"，她\"节奏太快了，冷静一下吧\"，他立刻退\"那退几步\"——她反而不高兴（IOI），他接\"咋了宝贝\"，她\"叫了我宝贝就不准叫别人宝贝\"，但拒绝叫老公：\"至少要等到双方父母同意了才能叫\"，于是他判断她是 CD 型，收住不聊骚。",
     "中段她发照片，他夸腰又提胸小（见失效点）；她发健身照，他拿健身价值往回切。热度上来后她想约称呼，他说\"你该称呼我什么，我让你想一个\"，她\"节奏太快了，冷静一下吧\"，他立刻退\"那退几步\"——她反而不高兴（IOI），他接\"咋了宝贝\"，她\"叫了宝贝就不准叫别人\"，但拒绝叫老公：\"至少要等到双方父母同意了才能叫\"，他据此判断她是 CD 型，收住不聊骚。"),
    ("- 她开始讲星座、独处空间 → 他一路小退\"差不多\"\"是的，我们很像\" → 因为她投资在变多，他退她才进。",
     "- 她讲星座、独处空间 → 他只回\"差不多\"\"我们很像\" → 因为她投资变多，他退她才进。"),
    ("5. **着重自我表达**：讲你的情感标准（磁场、不将就），不追问她的择偶条件。\n6. **收集 IOI**：她认可你（\"我们是同类\"\"相逢何必曾相识\"）、提你动态、发照片，各记一次。",
     "5. **着重自我表达＋收集 IOI**：讲你的情感标准（磁场、不将就），不追问她的择偶条件；她认可你、提你动态、发照片，各记一次。"),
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
