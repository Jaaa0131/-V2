# -*- coding: utf-8 -*-
import io, re

p = 'notes/_merged/速约五术.md'
s = io.open(p, encoding='utf-8').read()
cjk = len(re.findall(r'[\u4e00-\u9fff]', s))
print('CJK:', cjk, '| in 8000-14000:', 8000 <= cjk <= 14000)
print('headings:', [i for i in range(9) if ('## \u00a7%d' % i) not in s])
print('lines:', s.count('\n') + 1)

sec6 = s.split('## \u00a76')[1].split('## \u00a77')[0]
rows = [l for l in sec6.split('\n') if l.strip().startswith('|')]
print('sec6 data rows:', len(rows) - 2)

subs = re.split(r'\n(?=### |## \u00a7)', s)
worst = []
for part in subs:
    head = part.split('\n')[0]
    if not head.startswith('### '):
        continue
    q = sum(l.count('\u300c') for l in part.split('\n') if l.startswith('**\u4f9d\u636e**'))
    chain = sum(1 for l in part.split('\n') if l.startswith('- '))
    if q > 3 or chain < 2:
        worst.append((head[:24], q, chain))
print('subsection issues (quotes>3 or chain<2):', len(worst))
for w in worst:
    print('  q=%d chain=%d %s' % (w[1], w[2], w[0]))
