# -*- coding: utf-8 -*-
import io, re, sys

p = 'notes/_merged/速约五术.md'
s = io.open(p, encoding='utf-8').read()
cjk = lambda t: len(re.findall(r'[\u4e00-\u9fff]', t))
print('start:', cjk(s))

REP = [
    ('写法说明：「为什么不成立」只说今天这么做会出什么事，不说道德。带「见 §7」的条目在 §7 有裁决。',
     '写法说明：只说今天这么做会出什么事，不说道德；带「见 §7」的在 §7 有裁决。'),
    ('，就停，不追问第二遍。', '，就停，不追问。'),
]
for a, b in REP:
    if s.count(a) != 1:
        print('MISS:', a[:30]); sys.exit(1)
    s = s.replace(a, b)

print('after:', cjk(s))
io.open(p, 'w', encoding='utf-8', newline='\n').write(s)
