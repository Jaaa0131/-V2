import re,sys
sys.stdout.reconfigure(encoding="utf-8")
p="extracts/06_魅惑术高阶玩法大战微商高分妹下输出StereoOut.md"
t=open(p,encoding="utf-8").read()
t=t.replace("- 她\"男朋友，我困了\" → 他判\"这种叫没有用\" → 因为玩笑式称呼没有成本，不算投入。\n","")
t=t.replace("- 她\"叫我大宝贝\" → 他\"我们是在一起了吗\" → 因为她已在用情侣称呼，他要她亲口承认。",
            "- 她\"叫我大宝贝\" → 他\"我们是在一起了吗\" → 因为她已在用情侣称呼，他要她承认。")
t=t.replace("- **\"难道你只想我是玩玩吗\"**：把她不叫老公解释成她不负责任，情绪勒索。替代：\"我很在意这件事，你在犹豫什么？\"",
            "- **\"难道你只想我是玩玩吗\"**：把不叫老公解释成她不负责任，情绪勒索。替代：\"你在犹豫什么？\"")
open(p,"w",encoding="utf-8").write(t)
print(len(re.findall(r"[\u4e00-\u9fff]",t)))
