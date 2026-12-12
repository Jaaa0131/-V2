import re
p = 'extracts/08_一天聊成女朋友的核心逻辑微信.md'
s = open(p, encoding='utf-8').read()
lines = s.splitlines()
kills = ['不会，都在练手', '她答"来" → 他立刻切', '她"你叫一个" → 他直接叫',
         '她"我也不知道（称呼）"', '她给"银子"']
out = []
for l in lines:
    if l.startswith('- ') and any(k in l for k in kills):
        print('DEL', l[:30])
        continue
    out.append(l)
s = '\n'.join(out) + '\n'
open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('cjk', len(re.findall(r'[\u4e00-\u9fff]', s)))
