import io,re
p='index.html'
h=io.open(p,encoding='utf-8').read()

# ① 资料页 chips：八类主分类 + 我要的（短期/长期）
h=h.replace('<div class="chips"><span>同事</span><span>A · 主攻（可得性高）</span><span>天蝎</span></div>',
            '<div class="chips"><span>同事</span><span>浪漫女（八类）</span><span>我要的：长期</span><span>天蝎</span></div>')

# ② 手动填写：分类两行
h=h.replace('<div class="li"><span>分类</span><span class="v ch">A · 主攻</span></div>',
            '<div class="li"><span>八类（主分类）</span><span class="v ch">浪漫女 ›</span></div>\n        <div class="li"><span>我要的</span><span class="v ch">长期 ›</span></div>')

# ③ 通讯录 meta：八类名
h=h.replace('<div class="meta">S3 · A主攻</div>','<div class="meta">S3 · 浪漫女</div>')
h=h.replace('<div class="meta">S4 · B慢养</div>','<div class="meta">S4 · 交际花</div>')
h=h.replace('<div class="meta">S2 · C练手</div>','<div class="meta">S2 · 灰姑娘</div>')
h=h.replace('<div class="meta">S1 · D放着</div>','<div class="meta">S1 · 女玩家</div>')

# ④ 发现页：三条开场 -> 候选行（可改字/可复制/展开分析）
old_start=h.index('<div class="m"><div class="av s c2">AI</div><div class="bub">\n          朋友圈读到')
old_end=h.index('</div></div>\n      </div>\n      <div class="inputbar"><div class="field">粘贴她刚发的消息…</div><div class="plus">＋</div></div>\n      <div class="home"></div>\n    </div>\n  </div>\n\n  <!-- 6 通讯录 -->')
new_block='''<div class="m"><div class="av s c2">AI</div><div class="bub">
          朋友圈读到 3 个可聊点（健身 / 猫 / 露营），她昨天发「今晚又一个人吃饭」。
        </div></div>

        <div class="cands">
          <h4>三条开场 · 点铅笔改字 · 点⧉复制发出 · 右下角看分析</h4>
          <div class="cand"><span class="tag">1</span><span class="ctxt">一个人吃饭最难的是点菜</span>
            <span class="ic pen"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20h4l10-10-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg></span>
            <span class="ic cp"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 5.5A1.5 1.5 0 0013.5 4H6a2 2 0 00-2 2v7.5A1.5 1.5 0 005.5 15"/></svg></span></div>
          <div class="cand"><span class="tag g">2</span><span class="ctxt">你露营自己搭帐篷还是有人搭</span>
            <span class="ic pen"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20h4l10-10-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg></span>
            <span class="ic cp"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 5.5A1.5 1.5 0 0013.5 4H6a2 2 0 00-2 2v7.5A1.5 1.5 0 005.5 15"/></svg></span></div>
          <div class="cand"><span class="tag b">3</span><span class="ctxt">猫是不是也在等你回家</span>
            <span class="ic pen"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M4 20h4l10-10-4-4L4 16z"/><path d="M13.5 6.5l4 4"/></svg></span>
            <span class="ic cp"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="9" y="9" width="11" height="11" rx="2"/><path d="M15 5.5A1.5 1.5 0 0013.5 4H6a2 2 0 00-2 2v7.5A1.5 1.5 0 005.5 15"/></svg></span></div>
          <div class="expand">展开分析<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M6 15l6-6 6 6"/></svg></div>
        </div>
      '''
h=h[:old_start]+new_block+h[old_end:]

# ⑤ 新增第 7 屏：设置（含表情包导入）
s7='''
  <!-- 7 设置 -->
  <div class="col">
    <p class="cap">⑦ 设置 · 表情包开放导入（你自己的图也能进库）</p>
    <div class="phone" id="s7">
      <div class="sb"><span>16:48</span><span class="r"><span class="bars"><i></i><i></i><i></i><i></i></span><span class="bat"></span></span></div>
      <div class="nav"><span class="t">设置</span><span class="r"></span></div>
      <div class="sec">女生与关系</div>
      <div class="card" style="margin:0;border-radius:0">
        <div class="li"><span>默认分类</span><span class="v">八类 · 浪漫女 ›</span></div>
        <div class="li"><span>我要的</span><span class="v">长期 ›</span></div>
        <div class="li"><span>阶段口径</span><span class="v">S1–S5 ›</span></div>
      </div>
      <div class="sec">表情包</div>
      <div class="card" style="margin:0;border-radius:0">
        <div class="li"><span>已导入</span><span class="v">42 张</span></div>
        <div class="li"><span>导入表情包</span><span class="v">相册 / 文件 ›</span></div>
        <div class="li"><span>允许 AI 从库里挑</span><span class="v ch">开</span></div>
      </div>
      <p class="tagline" style="padding:6px 16px 10px">分不清情绪的表情包不会进候选；云端档开放后，AI 会联网找表情包并直接给出建议发送。</p>
      <div class="sec">本地模型</div>
      <div class="card" style="margin:0;border-radius:0">
        <div class="li"><span>qwen2.5-3b-instruct-q4_k_m</span><span class="v ch">已加载</span></div>
        <div class="li"><span>上下文</span><span class="v">4k / 长上下文模式 · 关</span></div>
        <div class="li"><span>候选条数</span><span class="v">3 条（稳 / 进 / 退）</span></div>
      </div>
      <div class="sec">数据</div>
      <div class="card" style="margin:0;border-radius:0">
        <div class="li"><span>导入聊天记录</span><span class="v">ZIP / 多张截图 ›</span></div>
        <div class="li"><span>备份与导出</span><span class="v">›</span></div>
      </div>
      <div class="home"></div>
    </div>
  </div>
'''
h=h.replace('\n</div>\n\n<script>', '\n'+s7+'\n</div>\n\n<script>')
io.open(p,'w',encoding='utf-8').write(h)
print('ok')
