# -*- coding: utf-8 -*-
import io, os
D = os.path.join(os.getcwd(), 'extracts')
out = []
for f, key in [('02_控心禁术10第三课如何快速走进女人的内心世界.md', '就算编故事'),
               ('03_4个聊天回合征服女强人实战聊天.md', '按照我的规矩来')]:
    t = io.open(os.path.join(D, f), encoding='utf-8').read()
    out.append('=== ' + f)
    for ln in t.split('\n'):
        if key in ln:
            out.append(ln.strip())
io.open('_u_t3.md', 'w', encoding='utf-8', newline='\n').write('\n'.join(out))
print('ok')
