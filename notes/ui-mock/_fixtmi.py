import io
p='index.html'; h=io.open(p,encoding='utf-8').read()
h=h.replace('.mi svg{width:22px;height:22px;margin-bottom:5px}','.mi svg{display:block;width:22px;height:22px;margin:0 auto 5px}\n.mi{white-space:nowrap}')
io.open(p,'w',encoding='utf-8').write(h); print('ok')
