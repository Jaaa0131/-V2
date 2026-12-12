import re
p = 'extracts/08_一天聊成女朋友的核心逻辑微信.md'
s = open(p, encoding='utf-8').read()

drop = ['不敢升级', '冷读例句', '情感是流动的', '开场要留白', '不纵容',
        '称呼不能随便认', '后撤的说法', '焦点别放她身上', '谁主动', '奖赏心态',
        '社交直觉', '配型']

for t in drop:
    m = re.search(r'^\*\*\d+｜' + re.escape(t) + r'\*\*$', s, re.M)
    if not m:
        print('MISS', t)
        continue
    nxt = re.search(r'^\*\*\d+｜', s[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else s.find('## 三、')
    s = s[:m.start()] + s[end:]

k = 0
out = []
for l in s.splitlines():
    mm = re.match(r'^\*\*(\d+)｜(.+)\*\*$', l)
    if mm:
        k += 1
        out.append('**%d｜%s**' % (k, mm.group(2)))
    else:
        out.append(l)
s = '\n'.join(out) + '\n'
open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('quotes', k, 'cjk', len(re.findall(r'[\u4e00-\u9fff]', s)))
