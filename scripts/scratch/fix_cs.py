import re
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_长沙168大长腿案例mp4.md"
md = open(p, encoding="utf-8").read()

# fix the missed quote (source has no comma after 对不对)
md = md.replace("> 对方说要睡了就睡了对不对,你最多做一个高价值立场",
                "> 就是对方说要睡了就睡了对不对你最多做一个高价值立场")

# drop three quote blocks
drop = ["敷衍＝没窗口", "她自己把框架拉低", "框架是标准"]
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
    ("案例从 6 月 21 日加上开始，一直没聊，直到他发朋友圈，她主动问\"你把牵手注销了\"。他判这是 IOI，即她有恋爱窗口；于是不升级，先做价值——\"本身很少玩，消息也懒得回，就直接注销了\"，这句是预选价值。她说\"那我是不是应该很开心，你至少回复我的\"，自己把框架拉低，他顺着维持：\"你可以开心一下。\"",
     "案例从 6 月 21 日加上开始，一直没聊，直到他发朋友圈，她主动问\"你把牵手注销了\"。他判这是 IOI，即她有恋爱窗口；于是不升级，先做价值——\"本身很少玩，消息也懒得回，就直接注销了\"，这是预选价值。她接着自己把框架放低（\"我是不是该开心，你至少回我了\"），他顺着维持。"),
    ("收尾问答讲：规则由男方定、高质量女生不会看你手机、第一次见面不花钱、框架是标准不是人设。",
     "收尾问答讲：规则由男方定、高质量女生不看你手机、第一次见面不花钱。"),
    ("14. **她提要求就不解释**：一句\"好像是这样的\"，把要求放回她那边。\n15. **她要睡就收**：说洗澡睡觉，就一句收尾，第二天再开。",
     "14. **她提要求就不解释**：一句\"好像是这样的\"，把要求放回她那边，她要睡就收。"),
    ("- **notes/11 自我建设_气场展示面话题**：补低成本展示面取材——健身房体验卡拍几十张日常照，同批图反复用；并补\"框架是标准不是人设\"的三条底线写法。",
     "- **notes/11 自我建设_气场展示面话题**：补低成本展示面取材——健身房体验卡拍几十张日常照，同批图反复用。"),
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
print("quotes now", n, "cjk", len(re.findall(r"[\u4e00-\u9fff]", md)))
