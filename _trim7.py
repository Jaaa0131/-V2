import re,sys
sys.stdout.reconfigure(encoding="utf-8")
p="extracts/06_魅惑术高阶玩法大战微商高分妹下输出StereoOut.md"
t=open(p,encoding="utf-8").read()
t=t.replace("- **未经同意展示/传播她的自拍与视频**：他这次自己刹住了（\"我怕把这个东西传出去，破坏这个妹子的隐私\"），说明以前有过。外流即违法，没有技术理由能合理化。",
            "- **未经同意展示/传播她的自拍与视频**：他这次自己刹住了（\"我怕破坏这个妹子的隐私\"），说明以前有过。外流即违法。")
open(p,"w",encoding="utf-8").write(t)
print(len(re.findall(r"[\u4e00-\u9fff]",t)))
