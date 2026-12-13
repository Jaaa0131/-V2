import io
p='index.html'; h=io.open(p,encoding='utf-8').read()
h=h.replace('<p class="tagline" style="padding:6px 16px 10px">分不清情绪的表情包不会进候选；云端档开放后，AI 会联网找表情包并直接给出建议发送。</p>',
            '<p style="padding:8px 16px 12px;color:#8a9098;font-size:12px;line-height:1.5;background:#fff">分不清情绪的表情包不会进候选；云端档开放后，AI 会联网找表情包并直接给出建议发送。</p>')
h=h.replace('<div class="li"><span>备份与导出</span><span class="v">›</span></div>','<div class="li"><span>备份与导出</span><span class="v">›</span></div>\n        <div class="li" style="height:26px"></div>')
io.open(p,'w',encoding='utf-8').write(h); print('ok')
