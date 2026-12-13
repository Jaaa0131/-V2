import io
p='index.html'; h=io.open(p,encoding='utf-8').read()

rows = [
 ("女玩家","测试者 · 否认者 · 理想主义"),
 ("交际花","测试者 · 辩解者 · 理想主义"),
 ("浪漫女","投资者 · 否认者 · 理想主义"),
 ("灰姑娘","投资者 · 辩解者 · 理想主义"),
 ("私人舞者","测试者 · 否认者 · 现实主义"),
 ("狐狸精","测试者 · 辩解者 · 现实主义"),
 ("鉴赏家","投资者 · 否认者 · 现实主义"),
 ("现代女性","投资者 · 辩解者 · 现实主义"),
]
list_html = "".join('<div class="cls-row"><div><div class="nm">%s</div><div class="ax">%s</div></div><div class="go">›</div></div>' % (n,a) for n,a in rows)

s8 = '''
  <!-- 8 分类说明（八类） -->
  <div class="col">
    <p class="cap">⑧ 分类说明 · 八类各自的含义、信号、节奏（从知识库渲染，不写死）</p>
    <div class="phone" id="s8">
      <div class="sb"><span>16:48</span><span class="r"><span class="bars"><i></i><i></i><i></i><i></i></span><span class="bat"></span></span></div>
      <div class="nav"><span class="l">‹ 返回</span><span class="t">女生分类</span><span class="r"></span></div>
      <div class="blk" style="padding:12px 14px;background:#fff;border-bottom:.5px solid var(--line)">
        <div style="font-size:13px;color:#5a5f66;line-height:1.65">
          三条轴各二选一，2³＝8 类。判断顺序是硬规矩：<b>先判性爱线定快慢 → 再判时间线定给不给确定 → 再判身份线定怎么给</b>。两周重判一次，她会换格。
        </div>
      </div>
      LIST
      <div class="home"></div>
    </div>
  </div>
'''.replace('LIST', list_html)

s9 = '''
  <!-- 9 某一类的二级页 -->
  <div class="col">
    <p class="cap">⑨ 点进某一类 → 信号 / 她要什么 / 别做 / 节奏（对应 kb_classify.json 字段）</p>
    <div class="phone" id="s9">
      <div class="sb"><span>16:48</span><span class="r"><span class="bars"><i></i><i></i><i></i><i></i></span><span class="bat"></span></span></div>
      <div class="nav"><span class="l">‹ 分类</span><span class="t">浪漫女</span><span class="r"></span></div>
      <div class="cls-detail">
        <div class="blk">
          <div class="sig"><span>投资者</span><span>否认者</span><span>理想主义</span></div>
          <p style="margin-top:10px">只深入一个人，把有潜质的人往理想男友培养；对性与相关记忆用删除策略，亲密之后投入更多。</p>
        </div>
        <div class="blk"><h4>识别信号（至少三个不同场景同时命中才判）</h4>
          <div class="sig"><span>只跟一个人深入</span><span>主动安排具体见面</span><span>抗拒聊性，需要完整流程</span><span>亲密后投入明显变多</span><span>用小秘密维持形象</span></div>
        </div>
        <div class="blk"><h4>她要什么</h4><p>被认出潜质 · 被引导 · 稳定与确定</p></div>
        <div class="blk"><h4>别做</h4><div class="sig no"><span>敷衍</span><span>多头暧昧</span><span>跳过铺垫聊性</span><span>把亲密当谈资</span></div></div>
        <div class="blk"><h4>节奏</h4><p>整体快，单点不跳：每一次升级都要有台阶，慢在叙事完整。</p></div>
        <div class="blk"><h4>常见误判</h4><p>把「她说过喜欢我」当承诺——她给的是情绪，不是契约；用长期框架去测她。</p></div>
      </div>
      <div style="padding:14px"><div style="background:#07c160;color:#fff;text-align:center;border-radius:10px;padding:12px;font-size:15px">设为该女生的分类</div></div>
      <div class="home"></div>
    </div>
  </div>
'''

h = h.replace('\n</div>\n\n<script>', '\n' + s8 + s9 + '\n</div>\n\n<script>')
io.open(p,'w',encoding='utf-8').write(h); print('ok', h.count('id="s9"'))
