import re, sys
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_一次聊天19岁小可爱深夜打车来我家更多资料+微信zlon.md"
md = open(p, encoding="utf-8").read()

# 1. drop blocks by header title
drop = ["好感度的读法", "反馈才是依据", "IOD 的根因"]
lines = md.split("\n")
out = []
i = 0
while i < len(lines):
    l = lines[i]
    m = re.match(r"^\*\*(\d+)｜(.+)\*\*$", l)
    if m and m.group(2) in drop:
        i += 1
        # skip until next header or '## '
        while i < len(lines) and not re.match(r"^\*\*\d+｜", lines[i]) and not lines[i].startswith("## "):
            i += 1
        continue
    out.append(l)
    i += 1
md = "\n".join(out)

# 2. shorten section one
md = md.replace(
    "相亲那段只讲一句：场合快、选择多，女生只看得到的东西，所以\"我人老实、专一\"等于没说；他自己也劝能自由恋爱就别相亲。",
    "相亲那段只讲一句：场合快、选择多，她只看得到的东西，所以\"我老实、专一\"等于没说。")
md = md.replace(
    "结尾答疑：所有女生都会主动，只是那个人不一定是你；女生是多面的；聊很久突然不理你，多半是窗口被别人接住了；以及发生关系前不花钱的防骗三段筛。",
    "结尾答疑：所有女生都会主动，只是那个人不一定是你；聊很久突然不理你，多半是窗口被别人接住了；以及发生关系前不花钱的防骗三段筛。")

# 3. renumber
n = 0
def rep(m):
    global n
    n += 1
    return "**%d｜%s**" % (n, m.group(2))
md = re.sub(r"^\*\*(\d+)｜(.+)\*\*$", rep, md, flags=re.M)

open(p, "w", encoding="utf-8").write(md)
print("renumbered", n)
