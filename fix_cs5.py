import re
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_长沙168大长腿案例mp4.md"
md = open(p, encoding="utf-8").read()
reps = [
    ("- 她说\"感情这种事好像努力也没用\" → 他不接、继续讲自己的 → 因为这是 IOD，接了就掉进她的评判。",
     "- 她说\"努力也没用\" → 他不接、继续讲自己 → 因为这是 IOD，接了就掉进她的评判。"),
    ("- 她挑刺\"你无法提供情绪价值\" → 他只说\"好像是这样的\" → 因为她提的攻击不需要解释，解释即认领。",
     "- 她挑刺\"你无法提供情绪价值\" → 他回\"好像是这样的\" → 因为攻击不需要解释，解释即认领。"),
]
for a, b in reps:
    if a not in md:
        print("MISS REPL:", a[:24])
    md = md.replace(a, b)
open(p, "w", encoding="utf-8").write(md)
print("cjk", len(re.findall(r"[\u4e00-\u9fff]", md)))
