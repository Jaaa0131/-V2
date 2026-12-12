import re,sys
sys.stdout.reconfigure(encoding="utf-8")
p="extracts/06_魅惑术高阶玩法大战微商高分妹下输出StereoOut.md"
t=open(p,encoding="utf-8").read()
t=t.replace("- **课程推销**：599 会员、2998→1998 私教、\"直接补差价\"、中间插微信号 18956535917。与关系技术无关。",
            "- **课程推销**：599 会员、2998→1998 私教。与关系技术无关。")
t=t.replace("- `notes/11_自我建设_气场展示面话题.md` → 「四、话题库」补真实素材类型：语言/专业、旅行计划、会画画、大学城市；标注\"必须是真事，编的见面就塌\"。",
            "- `notes/11_自我建设_气场展示面话题.md` → 「四、话题库」补素材类型：语言/专业、旅行计划、会画画；标注\"必须是真事\"。")
open(p,"w",encoding="utf-8").write(t)
print(len(re.findall(r"[\u4e00-\u9fff]",t)))
