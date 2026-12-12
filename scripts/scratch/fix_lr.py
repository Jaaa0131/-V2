import re
p = 'extracts/08_长期关系框架的设定mp4.md'
s = open(p, encoding='utf-8').read()
rep = [
    ('，穿插记笔记的催促、报私教的口播、以及"视频被同行举报下架"的自证。', '，中间夹杂记笔记的催促与报私教的口播。'),
    ('开场答疑：女生问"婆媳矛盾你站哪一边"，不是要答案，是她觉得你身上没有安全感——她已经在假设跟你结婚，所以在提前评估你会不会站她这边。讲师由此给出本集的总纲：女生问什么，说明她在担心什么。',
     '开场答疑：女生问"婆媳矛盾你站哪一边"，不是要答案，是她觉得你身上没有安全感——她已在假设跟你结婚，在提前评估你会不会站她这边。总纲：她问什么，就是她在担心什么。'),
    ('到中后段他推：\\"我怎么感觉我在跟一个小女生谈恋爱\\"，冷处理一整段',
     '到中后段他推「我怎么感觉我在跟一个小女生谈恋爱」，冷处理一整段'),
]
for a, b in rep:
    if a in s:
        s = s.replace(a, b)
i = s.find('**11｜不要当下水道**')
if i >= 0:
    j = s.find('**12｜', i)
    s = s[:i] + s[j:]
lines = s.splitlines()
k = 0
out = []
for l in lines:
    m = re.match(r'^\*\*(\d+)｜(.+)\*\*$', l)
    if m:
        k += 1
        out.append('**%d｜%s**' % (k, m.group(2)))
    else:
        out.append(l)
s = '\n'.join(out) + '\n'
open(p, 'w', encoding='utf-8', newline='\n').write(s)
print('renumbered', k)
