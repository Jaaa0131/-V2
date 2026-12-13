import io,re
p='index.html'; h=io.open(p,encoding='utf-8').read()

# ---------- CSS ----------
css_add = """
/* 微信式输入栏：语音 / 输入框(内麦克风) / 笑脸 / ＋ */
.inputbar{gap:10px}
.voice,.face{flex:0 0 auto;width:30px;height:30px;border-radius:50%;border:1.6px solid #2b2b2b;display:flex;align-items:center;justify-content:center;color:#2b2b2b}
.voice svg,.face svg{width:16px;height:16px}
.inputbar .field{flex:1;display:flex;align-items:center;justify-content:space-between;background:#fff;border-radius:8px;padding:9px 10px;color:#b9bdc4;font-size:14px;border:none}
.inputbar .field .mic{width:15px;height:15px;color:#9aa0a8;flex:0 0 auto}
.inputbar .plus{flex:0 0 auto;width:30px;height:30px;border-radius:50%;border:1.6px solid #2b2b2b;color:#2b2b2b;display:flex;align-items:center;justify-content:center;font-size:20px;line-height:1;background:none}
/* ＋ 面板：4 列两行 + 分页点 */
.panel{position:absolute;left:0;right:0;bottom:60px;background:#f2f2f2;padding:14px 10px 6px;display:grid;grid-template-columns:repeat(4,1fr);gap:14px 6px;z-index:4}
.panel .pi{display:flex;flex-direction:column;align-items:center;gap:7px;font-size:11.5px;color:#5a5f66}
.panel .pi .tile{width:56px;height:56px;border-radius:12px;background:#fff;display:flex;align-items:center;justify-content:center}
.panel .pi .tile svg{width:26px;height:26px;color:#4a4f56}
.panel .pi.off .tile{opacity:.38}
.panel .pi.off{color:#b0b4ba}
.panel .dots{grid-column:1/-1;display:flex;justify-content:center;gap:7px;padding:7px 0 4px}
.panel .dots i{width:6px;height:6px;border-radius:50%;background:#c9ccd1}
.panel .dots i.on{background:#7d838b}
/* 分类说明 */
.cls-row{display:flex;align-items:center;gap:10px;padding:13px 14px;background:#fff;border-bottom:.5px solid var(--line)}
.cls-row .nm{font-size:15.5px;color:#1b1e22}
.cls-row .ax{font-size:11px;color:#8a9098;margin-top:3px}
.cls-row .go{margin-left:auto;color:#c6cace;font-size:16px}
.cls-detail h4{margin:0 0 6px;font-size:13px;color:#8a9098;font-weight:400}
.cls-detail .blk{padding:12px 14px;background:#fff;border-bottom:.5px solid var(--line)}
.cls-detail .blk p{margin:0;font-size:14px;line-height:1.6;color:#2b2f36}
.cls-detail .sig{display:flex;flex-wrap:wrap;gap:6px}
.cls-detail .sig span{font-size:12px;color:#4a6b57;background:#eef6f1;border-radius:6px;padding:3px 8px}
.cls-detail .no span{color:#8c5250;background:#fbeeee}
"""

h = h.replace('</style>', css_add + '</style>')

# ---------- 输入栏 ----------
old_bar = '<div class="inputbar"><div class="field">粘贴她刚发的消息…</div><div class="plus">＋</div></div>'
new_bar = ('<div class="inputbar">'
 '<div class="voice"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M12 4v9" stroke-linecap="round"/><path d="M8.5 6.5v3M15.5 6.5v3" stroke-linecap="round"/><path d="M6.5 12a5.5 5.5 0 0011 0" stroke-linecap="round"/><path d="M12 17.5V20" stroke-linecap="round"/></svg></div>'
 '<div class="field"><span>粘贴她刚发的消息…</span><svg class="mic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9"><rect x="9" y="3.5" width="5.5" height="9.5" rx="2.75"/><path d="M6.5 11.5a5 5 0 0010 0" stroke-linecap="round"/><path d="M11.75 16.5V20" stroke-linecap="round"/></svg></div>'
 '<div class="face"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="8.6"/><circle cx="9" cy="10" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="10" r="1" fill="currentColor" stroke="none"/><path d="M8.4 14.4c.9 1.2 2.1 1.8 3.6 1.8s2.7-.6 3.6-1.8" stroke-linecap="round"/></svg></div>'
 '<div class="plus">＋</div>'
 '</div>')
h = h.replace(old_bar, new_bar)

# ---------- ＋ 面板 ----------
I = {
 'photo':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 15l4.6-4.6 3.2 3.2L14 10.6 21 17"/></svg>',
 'cam':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 8h3l1.6-2.4h6.8L17 8h3v11H4z" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.2"/></svg>',
 'shot':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="12" cy="12" r="3"/><path d="M8 5l1.2-1.6h5.6L16 5"/></svg>',
 'import':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M6 3h9l4 4v14H6z"/><path d="M9 12h7M9 16h5"/></svg>',
 'sticker':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="12" r="9"/><path d="M8.5 14.5c1 1.2 2.2 1.8 3.5 1.8s2.5-.6 3.5-1.8"/><circle cx="9" cy="10" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="10" r="1" fill="currentColor" stroke="none"/></svg>',
 'file':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M3 7h7l2 2.5h9V19H3z" stroke-linejoin="round"/></svg>',
 'loc':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 21s6.5-6.1 6.5-10.5A6.5 6.5 0 005.5 10.5C5.5 14.9 12 21 12 21z"/><circle cx="12" cy="10.3" r="2.2"/></svg>',
 'call':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="2.5" y="7" width="13" height="10" rx="2.4"/><path d="M16 12l5-3v9l-5-3" stroke-linejoin="round"/></svg>',
 'red':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><rect x="3" y="6" width="18" height="12" rx="2"/><path d="M12 6v12"/><circle cx="12" cy="10" r="1.6"/></svg>',
 'pay':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M4 9h13l-3-3M20 15H7l3 3" stroke-linecap="round" stroke-linejoin="round"/></svg>',
 'fav':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><path d="M12 3l7 4v10l-7 4-7-4V7z" stroke-linejoin="round"/><path d="M12 3v18M5 7l14 10M19 7L5 17"/></svg>',
 'card':'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7"><circle cx="12" cy="9" r="3.2"/><path d="M5.5 20c.7-3.6 3.2-5.6 6.5-5.6s5.8 2 6.5 5.6" stroke-linecap="round"/></svg>',
}
def pi(name,label,off=False):
    cls='pi off' if off else 'pi'
    return '<div class="%s"><div class="tile">%s</div>%s</div>' % (cls, I[name], label)

panel = ('<div class="panel">'
  + pi('photo','照片') + pi('cam','拍摄') + pi('shot','截图识图') + pi('import','导入聊天')
  + pi('sticker','表情包') + pi('file','文件 ZIP') + pi('loc','位置',True) + pi('call','视频通话',True)
  + pi('red','红包',True) + pi('pay','转账',True) + pi('fav','收藏',True) + pi('card','个人名片',True)
  + '<div class="dots"><i class="on"></i><i></i></div>'
  + '</div>')

m = re.search(r'(?s)<div class="menu">.*?</div>\s*</div>', h)
if m:
    h = h[:m.start()] + panel + h[m.end():]
else:
    h = h.replace('</div>\n      <div class="inputbar">', panel + '</div>\n      <div class="inputbar">', 1)

io.open(p,'w',encoding='utf-8').write(h)
print('ok', 'panel' in h, h.count('inputbar'))
