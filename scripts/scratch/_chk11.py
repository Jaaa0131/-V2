# -*- coding: utf-8 -*-
import re, sys
p = 'notes/11_自我建设_气场展示面话题.md'
s = open(p, encoding='utf-8').read()
han = len(re.findall(r'[\u4e00-\u9fff]', s))
print('汉字数:', han)
print('总字符:', len(s))

# 分节
idx = {}
for m in re.finditer(r'^## (§\d)', s, re.M):
    idx[m.group(1)] = m.start()
print('章节:', sorted(idx.keys()))
missing = [f'§{i}' for i in range(1,10) if f'§{i}' not in idx]

# 每节范围
order = sorted(idx.items(), key=lambda kv: kv[1])
sections = {}
for i,(k,st) in enumerate(order):
    en = order[i+1][1] if i+1 < len(order) else len(s)
    sections[k] = s[st:en]

# 引文计数
for k in sorted(sections):
    body = sections[k]
    q = len(re.findall(r'「[^」]*」', body))
    src = '出处' in body
    print(f'{k} 引文={q} 出处={src} 汉字={len(re.findall(r"[\u4e00-\u9fff]", body))}')

# §8 表格行
s8 = sections.get('§8','')
rows = [l for l in s8.splitlines() if l.strip().startswith('|') and l.count('|')>=4 and '---' not in l]
rows = [l for l in rows if not re.search(r'\|\s*原做法\s*\|', l)]
print('§8 数据行:', len(rows))
for i,l in enumerate(rows,1):
    cells=[c.strip() for c in l.strip().strip('|').split('|')]
    if len(cells)!=3: print('  列数异常',i,len(cells))

# §9 条目
s9 = sections.get('§9','')
items = re.findall(r'^### 9\.(\d+)', s9, re.M)
print('§9 条数:', len(items), items)

# §6 故事
s6 = sections.get('§6','')
tpl = re.findall(r'\*\*(\d+)\.\s', s6)
print('§6 故事编号:', tpl, 'count=', len(tpl))

# 分节字数
print('分节汉字:', {k: len(re.findall(r'[\u4e00-\u9fff]', v)) for k,v in sections.items()})
print('缺节:', missing)
