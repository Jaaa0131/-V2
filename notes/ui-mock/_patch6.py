import io,re
p='index.html'; h=io.open(p,encoding='utf-8').read()
h = h.replace('<div class="chips"><span>同事</span><span>浪漫女（八类）</span><span>我要的：长期</span><span>天蝎</span></div>',
              '<div class="chips"><span>同事</span><span>浪漫女</span><span>A 明骚</span><span>S3</span><span>天蝎</span></div>')
# 资料页手动填写：八类 / ABCD / 星座
h = h.replace('<div class="li"><span>我要的</span><span class="v ch">长期 ›</span></div>',
              '<div class="li"><span>ABCD 底子</span><span class="v ch">A 明骚 ›</span></div>')
# 设置页：删掉 我要的·长期
h = h.replace('      <div class="li"><span>我要的</span><span class="v">长期 ›</span></div>\n','')
h = h.replace('<div class="li"><span>我要的</span><span class="v">长期 ›</span></div>','')
# 设置页加“分类显示”
h = h.replace('<div class="li"><span>阶段口径</span>','<div class="li"><span>分类显示</span><span class="v">八类 + ABCD + 阶段 ›</span></div>\n      <div class="li"><span>阶段口径</span>',1)
io.open(p,'w',encoding='utf-8').write(h); print('长期 left:', h.count('长期'), '| 我要的 left:', h.count('我要的'))
