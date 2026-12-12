import re
p = 'extracts/08_一天聊成女朋友的核心逻辑微信.md'
s = open(p, encoding='utf-8').read()

drop = ['冷冻的定义', '精准而非多聊', '以退为进', '三种应对']
for t in drop:
    m = re.search(r'^\*\*\d+｜' + re.escape(t) + r'\*\*$', s, re.M)
    if not m:
        print('MISS', t)
        continue
    nxt = re.search(r'^\*\*\d+｜', s[m.end():], re.M)
    end = m.end() + nxt.start() if nxt else s.find('## 三、')
    s = s[:m.start()] + s[end:]

# 压缩第一节：删掉第二段与第四段的冗余表述
cuts = [
 ('核心机制是动能的对应关系：吸引动能是 1，就只能推动 1 这一格的关系（牵手）；到 3、4 就做 3、4 的事。她说"我都能到 5 了"却没做 5 的升级，关系就卡在有兴趣区。所以高手不是话术多，是每一步对应到位。',
  '核心机制是动能对应：动能 1 只能做 1 的事（牵手），到 5 没做 5 的升级，关系就卡住。'),
 ('中间"可以暧昧暧昧"被她一个问号打回，他立刻换成"升华一下情感"，再被她质疑就反指"你印象里都是啥乱七八糟的"，接着"甜甜的恋爱是不是应该先确定关系"，把称呼定成"媳妇"。',
  '"可以暧昧暧昧"被她一个问号打回，他换成"升华一下情感"，被质疑就反指，再接"先确定关系"，称呼定成"媳妇"。'),
 ('第二个案例（AB 女）：身材照、废测"你这样应该蛮多女生喜欢的"、破废测"可是不是别人喜欢我就喜欢"、再到性张力与引导投资，全程是对方主动找他。收尾答疑讲社交软件的设计、挽回的真假性、以及"什么样的男生配什么样的女生"。',
  '第二个案例（AB 女）：身材照、互破废测、性张力、引导投资，全程她先找他。'),
]
for a, b in cuts:
    if a in s:
        s = s.replace(a, b)
    else:
        print('MISS CUT', a[:12])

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
