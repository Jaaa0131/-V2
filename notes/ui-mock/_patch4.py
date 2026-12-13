import io,re
p='index.html'; h=io.open(p,encoding='utf-8').read()
# keep 8 tiles on page 1: drop 视频通话/红包/转账/个人名片
for label in ['视频通话','红包','转账','个人名片']:
    h = re.sub(r'<div class="pi off"><div class="tile">.*?</div>'+label+r'</div>', '', h, count=1)
h = h.replace('<div class="dots"><i class="on"></i><i></i></div>','<div class="dots"><i class="on"></i></div>')
io.open(p,'w',encoding='utf-8').write(h); print(h.count('class="pi'))
