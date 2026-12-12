# -*- coding: utf-8 -*-
import io, os
D = os.path.join(os.getcwd(), 'extracts')
tests = [
 ('UN-02a','03_理论课程所有导师都没有告诉你的恋爱学核心技巧.md','一个女生非常爱这个男生,但这个男生经常打她,然后又求她原谅,她又会回去'),
 ('UN-01a','03_理论课程所有导师都没有告诉你的恋爱学核心技巧.md','6. 瘾头：快感与痛感交织 → 反撇效应（好—坏—好—坏循环）→ 她反复自证、投资越来越大'),
 ('UN-01b','03_理论课程所有导师都没有告诉你的恋爱学核心技巧.md','瘾头：快感与痛感交织 → 反撇效应（好—坏—好—坏循环）'),
 ('UN-07a','04_心锚的系统讲解.md','他举的“最佳示范”是电影《消失的她》——男主利用女主父母车祸身亡的创伤制造依赖'),
 ('UN-07b','04_心锚的系统讲解.md','他举的"最佳示范"是电影《消失的她》——男主利用女主父母车祸身亡的创伤制造依赖'),
 ('UN-07c','04_心锚的系统讲解.md','男主利用女主父母车祸身亡的创伤制造依赖，然后说'),
 ('UN-07d','04_心锚的系统讲解.md','因为女主的父母死于车祸，那一撞正好撞在她的旧锚上'),
 ('UN-10a','02_控心禁术10第三课如何快速走进女人的内心世界.md','就算编故事你也要进入那种状态'),
 ('UN-10b','02_控心禁术10第三课如何快速走进女人的内心世界.md','这些故事你都可以编的'),
 ('UN-29a','03_4个聊天回合征服女强人实战聊天.md','你进入我的世界,你就得按照我的规矩来'),
 ('UN-29b','03_4个聊天回合征服女强人实战聊天.md','你进入我的世界,你就得按照我的规矩来。'),
]
out = []
for k, f, q in tests:
    p = os.path.join(D, f)
    t = io.open(p, encoding='utf-8').read() if os.path.exists(p) else ''
    ok = q in t
    out.append('%s %s len=%d' % (k, 'HIT' if ok else 'MISS', len(q)))
    if not ok:
        for ln in t.split('\n'):
            if q[:5] and q[:5] in ln:
                out.append('  CTX: ' + ln.strip()[:220]); break
        for ln in t.split('\n'):
            if q[-5:] and q[-5:] in ln:
                out.append('  CTX2: ' + ln.strip()[:220]); break
io.open('_u_t2.md', 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('written')
