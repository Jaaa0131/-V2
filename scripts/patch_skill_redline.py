import io
from pathlib import Path

p = Path(r"C:\Users\CorniceCat\.dsh\skills\chat-reply-coach.md")
t = io.open(p, encoding="utf-8").read()

a = r"CHN = C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\scripts\chains.py"
assert a in t, "anchor CHN"
t = t.replace(a, a + "\nRED = C:\\Users\\CorniceCat\\Documents\\deepseek-harness\\default-workspace\\qg-study\\scripts\\lookup_redline.py", 1)

b = "检索有两条腿，两条都要跑："
assert b in t, "anchor legs"
t = t.replace(b, "检索有三条腿，三条都要跑：", 1)

c = "同一段对话已经聊了几轮、想看全局分布："
assert c in t, "anchor leg3"
leg3 = (
    "**腿三 · 红线自检（写回复之前必跑，答「我这么打算能不能做」）**\n"
    "\n"
    "```\n"
    "& $PY $RED --text \"<你打算说的动作或话>。<她的回应原话>\" --top 3\n"
    "```\n"
    "\n"
    "36 条红线（`KB\\unusable.json`）＝这套课程里**不能用的动作**：伪造创伤下锚、压迫表白、"
    "把不反抗当同意、打压、打分排序、假履历伪造轨迹等。分数 <4 视为没命中。"
    "**命中就必须换替代动作**，不能「只用一点点」——弱化版的边界和原版一样。\n"
    "\n"
    "同一段对话已经聊了几轮、想看全局分布："
)
t = t.replace(c, leg3, 1)

d = "7. **出回复**："
assert d in t, "anchor step7"
t = t.replace(d, (
    "7. **红线自检**：把准备写的三条回复逐条丢进腿三。命中红线的删掉或换成该条给的「替代」；"
    "不许保留弱化版。\n"
    "8. **出回复**："
), 1)
t = t.replace("8. **收口**：", "9. **收口**：", 1)
t = t.replace("## 1. 流程（八步，不许跳）", "## 1. 流程（九步，不许跳）", 1)

io.open(p, "w", encoding="utf-8", newline="\n").write(t)
print("skill patched", len(t))
