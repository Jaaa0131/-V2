import io,re
p='index.html'; h=io.open(p,encoding='utf-8').read()

def cut_div(s, start):
    """return (block, end_index) for div starting at start"""
    depth=0; i=start
    while i < len(s):
        m = re.compile(r'<div\b|</div>').search(s, i)
        if not m: break
        if m.group(0)=='<div':
            depth+=1
        else:
            depth-=1
            if depth==0:
                return s[start:m.end()], m.end()
        i = m.end()
    raise ValueError('unbalanced')

# --- 1) s2: move panel below inputbar ---
a = h.index('id="s2"'); b = h.index('id="s3"')
seg = h[a:b]
pi = seg.index('<div class="panel">')
panel, pend = cut_div(seg, pi)
seg = seg[:pi] + seg[pend:]
ii = seg.index('<div class="inputbar">')
ib, iend = cut_div(seg, ii)
seg = seg[:iend] + '\n      ' + panel + seg[iend:]
h = h[:a] + seg + h[b:]

# --- 2) CSS override: panel static, under inputbar ---
h = h.replace('.panel{position:absolute;', '.panel{position:static;flex:0 0 auto;border-top:.5px solid #dcdcdc;box-shadow:0 -1px 0 #e6e6e6 inset;')
# --- 3) drop dots row in panel ---
h = re.sub(r'<div class="dots">.*?</div></div>', '</div>', h, count=1)

# --- 4) profile chips: 3 fields, no 长期 ---
h = h.replace('<span class="tag">浪漫女（八类）</span><span class="tag">我要的：长期</span>',
              '<span class="tag">浪漫女</span><span class="tag">A 明骚</span><span class="tag">S3</span>')
h = h.replace('<span class="tag">浪漫女（八类）</span>', '<span class="tag">浪漫女</span><span class="tag">A 明骚</span><span class="tag">S3</span>')

# --- 5) settings: remove 我要的/长期, add 分类显示 ---
h = re.sub(r'\s*<div class="row"><span>我要的</span><span class="v">长期<svg.*?</svg></span></div>', '', h, count=1)
h = h.replace('<div class="row"><span>阶段口径</span>',
  '<div class="row"><span>分类显示</span><span class="v">八类 · ABCD · 阶段<svg class="ar" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M9 5l7 7-7 7"/></svg></span></div>\n      <div class="row"><span>阶段口径</span>',1)

io.open(p,'w',encoding='utf-8').write(h)
print('panel-static', 'position:static' in h, '| dots-left', h.count('class="dots"'), '| 长期', h.count('长期'))
