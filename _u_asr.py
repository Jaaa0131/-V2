# -*- coding: utf-8 -*-
import io, os, re
D = os.path.join(os.getcwd(), 'extracts')
files = [
 '04_心锚的系统讲解.md',
 '03_实战案例一小时速聊小浪女.md',
 '01_如何给她一次满分的体验.md',
 '01_约会全套攻略.md',
 '03_实战案例第一次见面直接约小白领住民宿建议全屏观看.md',
 '03_如何引导话题聊天课程.md',
 '02_陌陌全套攻略私教必看.md',
 '02_详解浪子属性自我建设篇.md',
 '02_控心禁术20第二课如何正确的释放人物属性和属性颠覆.md',
 '03_实战案例从开场到女生主动叫老公只聊了一个小时.md',
 '03_如何用一次聊天让高价值女主动开好套房等我完整聊天案例解析.md',
]
out = []
for f in files:
    p = os.path.join(D, f)
    if not os.path.exists(p):
        out.append('MISSING FILE: ' + f); continue
    t = io.open(p, encoding='utf-8').read()
    out.append('===== ' + f + ' =====')
    inq = False
    for ln in t.split('\n'):
        s = ln.strip()
        if s.startswith('> '):
            out.append('Q ' + s[2:][:90])
        elif '「' in s or '〔' in s:
            out.append('B ' + s[:150])
        elif s.startswith('## '):
            out.append('-- ' + s)
io.open('_u_asr.txt', 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('lines', len(out), 'chars', len('\n'.join(out)))
