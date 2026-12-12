# -*- coding: utf-8 -*-
import io, os, re, json

ROOT = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(ROOT, 'extracts')

FILES = [
"03_理论课程所有导师都没有告诉你的恋爱学核心技巧.md",
"01_所有导师都没有告诉你的恋爱学核心技巧必学.md",
"03_如何用一次聊天让高价值女主动开好套房等我完整聊天案例解析.md",
"04_心锚的系统讲解.md",
"02_控心禁术10第三课如何快速走进女人的内心世界.md",
"02_控心禁术20第二课如何正确的释放人物属性和属性颠覆.md",
"03_实战案例从开场到女生主动叫老公只聊了一个小时.md",
"03_理论课程30分钟提升你的聊天技巧必学课.md",
"03_实战案例一小时速聊小浪女.md",
"01_如何给她一次满分的体验.md",
"01_约会全套攻略.md",
"03_实战案例第一次见面直接约小白领住民宿建议全屏观看.md",
"02_控心禁术20第一课如何正确的碾压对方的价值观.md",
"03_如何引导话题聊天课程.md",
"02_陌陌全套攻略私教必看.md",
"01_自我提升篇如何拍出轻松收集2万女性资源的展示面.md",
"02_详解浪子属性自我建设篇.md",
"03_4个聊天回合征服女强人实战聊天.md",
"魅惑术-人格颠覆.md",
]

out = []
for fn in FILES:
    p = os.path.join(EX, fn)
    if not os.path.exists(p):
        out.append("### MISSING FILE: " + fn); continue
    t = io.open(p, encoding='utf-8').read()
    out.append("\n\n############ " + fn + "  (%d chars)" % len(t))
    # 抓取引用块：以 > 开头的行，后面跟 场景
    lines = t.split("\n")
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith(">"):
            blk = [ln[1:].strip()]
            j = i+1
            scene = ""
            while j < len(lines) and not lines[j].startswith("```") and not lines[j].startswith("#"):
                if lines[j].startswith("场景"):
                    scene = lines[j].strip()
                if lines[j].strip() == "" and scene:
                    break
                j += 1
            out.append("Q| " + blk[0] + "   ||" + scene)
            i = j
        else:
            i += 1

io.open(os.path.join(ROOT, "_u_quotes.txt"), 'w', encoding='utf-8', newline='\n').write("\n".join(out))
print("files:", len(FILES))
