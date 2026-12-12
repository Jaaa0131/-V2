# -*- coding: utf-8 -*-
import io, os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
EX = os.path.join(ROOT, 'extracts')

JOBS = [
("01_所有导师都没有告诉你的恋爱学核心技巧必学.md", ["沉没", "赌", "投资", "内疚", "痛感", "操控"]),
("04_心锚的系统讲解.md", ["车祸", "消失的她", "技巧都是可以", "安全感", "恐惧"]),
("03_实战案例一小时速聊小浪女.md", ["接住", "底线", "升级", "退一步", "许可", "试探"]),
("01_如何给她一次满分的体验.md", ["牵手", "反抗", "阶梯", "舌吻", "进挪", "近罗"]),
("01_约会全套攻略.md", ["目的", "隐瞒", "私密", "做饭", "ASD", "开房"]),
("03_如何用一次聊天让高价值女主动开好套房等我完整聊天案例解析.md", ["房她", "内衣", "饮料", "零成本", "21:30", "套房", "成本"]),
("03_实战案例第一次见面直接约小白领住民宿建议全屏观看.md", ["内衣", "性预期", "素材", "隐私", "直播", "案例"]),
("02_陌陌全套攻略私教必看.md", ["心理咨询", "资质", "定位", "改定位", "朋友圈", "证书"]),
("02_详解浪子属性自我建设篇.md", ["后宫", "多线", "备胎", "不负责", "信息差", "同时"]),
("02_控心禁术20第二课如何正确的释放人物属性和属性颠覆.md", ["模板", "复用", "两个故事", "三亚", "打火机", "信用卡", "背"]),
("03_实战案例从开场到女生主动叫老公只聊了一个小时.md", ["核实", "身份", "老公", "速度", "一小时", "称呼"]),
]

out = []
for fn, kws in JOBS:
    p = os.path.join(EX, fn)
    if not os.path.exists(p):
        out.append("### MISSING " + fn); continue
    lines = io.open(p, encoding='utf-8').read().split("\n")
    out.append("\n\n########## " + fn)
    hit = set()
    for i, ln in enumerate(lines):
        if any(k in ln for k in kws):
            for j in range(max(0, i-1), min(len(lines), i+2)):
                if j not in hit:
                    hit.add(j)
                    out.append("%4d| %s" % (j+1, lines[j]))
io.open(os.path.join(ROOT, "_u_ctx.txt"), 'w', encoding='utf-8', newline='\n').write("\n".join(out))
print("ok")
