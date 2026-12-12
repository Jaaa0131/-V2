# -*- coding: utf-8 -*-
"""生成自包含的交互式思维导图 HTML（无外部依赖，离线可用，手机可缩放）。

读 data/mindmap_data.json -> 输出 mindmap.html
节点 JSON: {id,label,note,cat,children:[...]}
"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
data = json.loads((BASE / "data" / "mindmap_data.json").read_text(encoding="utf-8"))
# 根节点规范化：必须有 id / label
data.setdefault("id", "root")
data.setdefault("label", data.get("title", "知识图谱"))
for i, ch in enumerate(data.get("children") or []):
    ch.setdefault("id", f"n{i}")
    ch.setdefault("label", ch.get("title", f"分支{i+1}"))

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=5,user-scalable=yes">
<title>__TITLE__</title>
<style>
:root{
  --bg:#0b1015; --bg2:#0f1620; --line:#2a3a4a; --fg:#dfe9f3; --muted:#7d8fa3;
  --c1:#4ea1ff; --c2:#42d392; --c3:#ffb454; --c4:#ff6b8b; --c5:#b78cff; --c6:#41d3d3;
  --card:#131c26; --sel:#1e2c3b;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);
  font:14px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;overflow:hidden}
#hud{position:fixed;z-index:20;top:0;left:0;right:0;display:flex;gap:8px;align-items:center;
  padding:10px 12px;background:linear-gradient(180deg,#0b1015f2,#0b1015aa 70%,#0b101500)}
#hud .t{font-weight:600;font-size:15px;flex:0 0 auto}
#search{flex:1 1 auto;min-width:0;height:34px;border-radius:17px;border:1px solid var(--line);
  background:#0d141c;color:var(--fg);padding:0 14px;font-size:14px;outline:none}
#search:focus{border-color:var(--c1)}
.btn{height:34px;padding:0 12px;border-radius:17px;border:1px solid var(--line);background:#0d141c;
  color:var(--fg);font-size:13px;cursor:pointer;white-space:nowrap}
.btn:active{background:var(--sel)}
#stage{position:fixed;inset:0;touch-action:none;cursor:grab}
#stage.drag{cursor:grabbing}
svg{width:100%;height:100%;display:block}
.node rect{fill:var(--card);stroke:#31465c;stroke-width:1.2;rx:10}
.node text{fill:var(--fg);font-size:13px;dominant-baseline:middle;pointer-events:none;user-select:none}
.node{cursor:pointer}
.node.collapsed rect{stroke-dasharray:4 3}
.node.hit rect{stroke:var(--c3);stroke-width:2.5}
.node.sel rect{fill:var(--sel);stroke:var(--c1);stroke-width:2.5}
.node .cnt{fill:var(--muted);font-size:11px}
.link{fill:none;stroke:var(--line);stroke-width:1.4}
.link.sel{stroke:var(--c1);stroke-width:2}
#panel{position:fixed;z-index:15;right:12px;bottom:12px;width:min(420px,calc(100% - 24px));
  max-height:46vh;overflow:auto;background:#101a24ee;border:1px solid var(--line);border-radius:14px;
  padding:14px 16px;backdrop-filter:blur(8px);display:none}
#panel h3{margin:0 0 6px;font-size:15px;color:var(--c1)}
#panel .note{white-space:pre-wrap;color:#c6d5e4;font-size:13px}
#panel .cat{display:inline-block;font-size:11px;color:#0b1015;background:var(--c2);
  border-radius:8px;padding:1px 7px;margin-bottom:8px}
#panel .close{position:absolute;top:10px;right:12px;color:var(--muted);cursor:pointer;font-size:18px}
#legend{position:fixed;left:12px;bottom:12px;z-index:14;font-size:11px;color:var(--muted);
  background:#0b1015cc;border:1px solid var(--line);border-radius:10px;padding:6px 10px;display:flex;gap:10px;flex-wrap:wrap}
#legend i{display:inline-block;width:8px;height:8px;border-radius:2px;margin-right:4px}
@media (max-width:600px){#hud .t{display:none}}
</style>
</head>
<body>
<div id="hud">
  <div class="t">__TITLE__</div>
  <input id="search" placeholder="搜索节点 / 术语（例：IOI、废测、展示面）">
  <button class="btn" id="btnFit">居中</button>
  <button class="btn" id="btnExpand">全展开</button>
  <button class="btn" id="btnCollapse">折叠</button>
</div>
<div id="stage"><svg id="svg"><g id="viewport"><g id="links"></g><g id="nodes"></g></g></svg></div>
<div id="panel"><span class="close" id="pclose">×</span><div id="pbody"></div></div>
<div id="legend"></div>

<script>
const DATA = __DATA__;
const COLORS = ["--c1","--c2","--c3","--c4","--c5","--c6"];
const svg = document.getElementById('svg');
const viewport = document.getElementById('viewport');
const gLinks = document.getElementById('links');
const gNodes = document.getElementById('nodes');
const stage = document.getElementById('stage');
const panel = document.getElementById('panel');
const pbody = document.getElementById('pbody');

let state = {x:0,y:0,k:1};
let selectedId = null;
let collapsed = new Set();
const index = new Map();
const parentOf = new Map();

(function build(node, parent, depth){
  node._d = depth; node._kids = node.children||[];
  index.set(node.id, node);
  if(parent) parentOf.set(node.id, parent);
  (node.children||[]).forEach(c=>build(c, node, depth+1));
})(DATA,null,0);

function visibleKids(n){ return collapsed.has(n.id) ? [] : (n._kids||[]); }

// --- 布局：横向树 ---
const NODE_H = 32, V_GAP = 8, H_GAP = 56, PAD = 16, CHAR_W = 13.2;
function textW(s){
  let w = 0;
  for(const ch of String(s == null ? '' : s)){ w += /[\u4e00-\u9fa5\uff00-\uffef]/.test(ch) ? CHAR_W : 7.2; }
  return w;
}
function layout(){
  const pos = new Map();
  let cursorY = 0;
  const maxDepthX = [];
  function walk(n){
    const kids = visibleKids(n);
    let y;
    if(!kids.length){
      y = cursorY;
      cursorY += NODE_H + V_GAP;
    } else {
      const ys = kids.map(walk);
      y = (ys[0] + ys[ys.length-1]) / 2;
    }
    pos.set(n.id, {x:0, y});
    return y;
  }
  walk(DATA);
  // x 按层，宽度取该层最大
  const depthW = [];
  index.forEach(n=>{
    if(!isVisible(n)) return;
    const w = textW(n.label) + (n._kids&&n._kids.length ? 46 : 30);
    depthW[n._d] = Math.max(depthW[n._d]||0, w);
  });
  const xOf = [];
  let acc = 0;
  for(let d=0; d<depthW.length; d++){ xOf[d] = acc; acc += (depthW[d]||80) + H_GAP; }
  return {pos, xOf, width: acc, height: cursorY};
}
function isVisible(n){
  let cur = n;
  while(parentOf.has(cur.id)){
    const p = parentOf.get(cur.id);
    if(collapsed.has(p.id)) return false;
    cur = p;
  }
  return true;
}
const BRANCH_ORDER = new Map();
(DATA.children||[]).forEach((c,i)=>BRANCH_ORDER.set(c.id, i));
function colorOf(n){
  let c = n;
  while(parentOf.has(c.id) && c._d > 1) c = parentOf.get(c.id);
  const idx = BRANCH_ORDER.has(c.id) ? BRANCH_ORDER.get(c.id) : 0;
  return getComputedStyle(document.documentElement).getPropertyValue(COLORS[idx % COLORS.length]).trim() || '#4ea1ff';
}

function render(){
  const {pos, xOf, width, height} = layout();
  gLinks.innerHTML = ''; gNodes.innerHTML = '';
  const NS = 'http://www.w3.org/2000/svg';

  index.forEach(n=>{
    if(!isVisible(n)) return;
    const p = parentOf.get(n.id);
    if(!p) return;
    const a = pos.get(p.id), b = pos.get(n.id);
    const w = textW(p.label) + ((p._kids||[]).length ? 46 : 30);
    const x1 = xOf[p._d] + w, y1 = a.y + NODE_H/2;
    const x2 = xOf[n._d], y2 = b.y + NODE_H/2;
    const mx = (x1 + x2) / 2;
    const path = document.createElementNS(NS,'path');
    path.setAttribute('d', `M${x1},${y1} C${mx},${y1} ${mx},${y2} ${x2},${y2}`);
    path.setAttribute('class','link' + (selectedId===n.id?' sel':''));
    gLinks.appendChild(path);
  });

  index.forEach(n=>{
    if(!isVisible(n)) return;
    const p = pos.get(n.id);
    const kids = n._kids||[];
    const w = textW(n.label) + (kids.length ? 46 : 30);
    const g = document.createElementNS(NS,'g');
    g.setAttribute('class','node' + (collapsed.has(n.id)?' collapsed':'') + (selectedId===n.id?' sel':''));
    g.setAttribute('transform', `translate(${xOf[n._d]},${p.y})`);
    g.dataset.id = n.id;
    const rect = document.createElementNS(NS,'rect');
    rect.setAttribute('width', w); rect.setAttribute('height', NODE_H);
    rect.setAttribute('rx', 10);
    rect.style.stroke = colorOf(n);
    rect.style.strokeOpacity = '0.55';
    g.appendChild(rect);
    const t = document.createElementNS(NS,'text');
    t.setAttribute('x', 12); t.setAttribute('y', NODE_H/2 + 1);
    t.textContent = n.label;
    g.appendChild(t);
    if(kids.length){
      const c = document.createElementNS(NS,'text');
      c.setAttribute('x', w - 26); c.setAttribute('y', NODE_H/2+1);
      c.setAttribute('class','cnt');
      c.textContent = collapsed.has(n.id) ? '+' + countAll(n) : kids.length;
      g.appendChild(c);
    }
    const dot = document.createElementNS(NS,'rect');
    dot.setAttribute('x', -3); dot.setAttribute('y', NODE_H/2-3);
    dot.setAttribute('width', 5); dot.setAttribute('height', 6);
    dot.setAttribute('fill', colorOf(n)); dot.setAttribute('rx', 2);
    g.appendChild(dot);
    g.addEventListener('click', ev=>{
      ev.stopPropagation();
      selectedId = n.id;
      showPanel(n);
      if(kids.length){ if(collapsed.has(n.id)) collapsed.delete(n.id); else collapsed.add(n.id); }
      render();
      if(!collapsed.has(n.id)) centerOn(n.id);
    });
    gNodes.appendChild(g);
  });
  applyTransform();
  return {width, height};
}
function countAll(n){ let c=0; (n._kids||[]).forEach(k=>{c += 1 + countAll(k);}); return c; }

function applyTransform(){
  viewport.setAttribute('transform', `translate(${state.x},${state.y}) scale(${state.k})`);
}

function showPanel(n){
  const p = parentOf.get(n.id);
  pbody.innerHTML =
    (n.cat? `<div class="cat">${esc(n.cat)}</div>`:'') +
    `<h3>${esc(n.label)}</h3>` +
    (p? `<div style="color:#7d8fa3;font-size:12px;margin-bottom:6px">上级：${esc(p.label)}</div>`:'') +
    `<div class="note">${esc(n.note||'（暂无补充说明）')}</div>`;
  panel.style.display = 'block';
}
function esc(s){ return String(s).replace(/[&<>]/g, c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c])); }

function fit(){
  const b = render();
  const W = stage.clientWidth, H = stage.clientHeight;
  const k = Math.min(1.15, Math.min((W - 60)/Math.max(b.width,1), (H - 140)/Math.max(b.height,1)));
  state.k = k;
  state.x = Math.max(30, (W - b.width*k)/2 * 0.55);
  state.y = (H - b.height*k)/2 + 10;
  applyTransform();
}
function centerOn(id){
  const n = index.get(id);
  if(!n) return;
  const {pos, xOf} = layout();
  const p = pos.get(id);
  if(!p) return;
  const w = textW(n.label) + ((n._kids||[]).length ? 46 : 30);
  state.x = 60 - xOf[n._d] * state.k;
  state.y = stage.clientHeight/2 - (p.y + NODE_H/2) * state.k;
  applyTransform();
}

// 拖拽 / 缩放
let drag = null;
stage.addEventListener('pointerdown', e=>{
  if(e.target.closest('#hud')||e.target.closest('#panel')) return;
  drag = {x:e.clientX, y:e.clientY, ox:state.x, oy:state.y, moved:false};
  stage.classList.add('drag');
});
stage.addEventListener('pointermove', e=>{
  if(!drag) return;
  const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
  if(Math.abs(dx)+Math.abs(dy) > 3) drag.moved = true;
  state.x = drag.ox + dx; state.y = drag.oy + dy;
  applyTransform();
});
stage.addEventListener('pointerup', ()=>{ drag=null; stage.classList.remove('drag'); });
stage.addEventListener('pointercancel', ()=>{ drag=null; stage.classList.remove('drag'); });
stage.addEventListener('wheel', e=>{
  e.preventDefault();
  zoomAt(e.clientX, e.clientY, e.deltaY < 0 ? 1.12 : 1/1.12);
}, {passive:false});
function zoomAt(cx, cy, f){
  const k2 = Math.min(3.2, Math.max(0.12, state.k * f));
  const r = k2 / state.k;
  state.x = cx - (cx - state.x) * r;
  state.y = cy - (cy - state.y) * r;
  state.k = k2;
  applyTransform();
}
// 双指缩放
let pinch = null;
stage.addEventListener('touchstart', e=>{
  if(e.touches.length===2){
    const [a,b] = e.touches;
    pinch = {d: Math.hypot(a.clientX-b.clientX, a.clientY-b.clientY), k: state.k,
             cx:(a.clientX+b.clientX)/2, cy:(a.clientY+b.clientY)/2};
  }
}, {passive:true});
stage.addEventListener('touchmove', e=>{
  if(e.touches.length===2 && pinch){
    const [a,b] = e.touches;
    const d = Math.hypot(a.clientX-b.clientX, a.clientY-b.clientY);
    const f = d / pinch.d;
    const k2 = Math.min(3.2, Math.max(0.12, pinch.k * f));
    const r = k2 / state.k;
    state.x = pinch.cx - (pinch.cx - state.x) * r;
    state.y = pinch.cy - (pinch.cy - state.y) * r;
    state.k = k2;
    applyTransform();
  }
}, {passive:true});
stage.addEventListener('touchend', ()=>{ pinch=null; }, {passive:true});

// 搜索
const search = document.getElementById('search');
search.addEventListener('input', ()=>{
  const q = search.value.trim().toLowerCase();
  document.querySelectorAll('.node').forEach(g=>g.classList.remove('hit'));
  if(!q) return;
  let first = null;
  index.forEach(n=>{
    if(String(n.label).toLowerCase().includes(q) || String(n.note||'').toLowerCase().includes(q)){
      // 展开祖先
      let cur = n;
      while(parentOf.has(cur.id)){ cur = parentOf.get(cur.id); collapsed.delete(cur.id); }
      if(!first) first = n;
    }
  });
  render();
  document.querySelectorAll('.node').forEach(g=>{
    const n = index.get(g.dataset.id);
    if(String(n.label).toLowerCase().includes(q) || String(n.note||'').toLowerCase().includes(q))
      g.classList.add('hit');
  });
  if(first){
    const el = [...document.querySelectorAll('.node')].find(g=>g.dataset.id===first.id);
    if(el){
      const tr = /translate\(([-\d.]+),([-\d.]+)\)/.exec(el.getAttribute('transform'));
      if(tr){
        const x = parseFloat(tr[1]) * state.k, y = parseFloat(tr[2]) * state.k;
        state.x = stage.clientWidth/2 - x - 80;
        state.y = stage.clientHeight/2 - y;
        applyTransform();
      }
    }
    showPanel(first);
  }
});

document.getElementById('btnFit').onclick = fit;
document.getElementById('btnExpand').onclick = ()=>{ collapsed.clear(); render(); fit(); };
document.getElementById('btnCollapse').onclick = ()=>{
  collapsed.clear();
  index.forEach(n=>{ if(n._d >= 2) collapsed.add(n.id); });
  render(); fit();
};
document.getElementById('pclose').onclick = ()=>{ panel.style.display='none'; };
stage.addEventListener('click', e=>{ if(!drag && !e.target.closest('.node')) panel.style.display='none'; });

// legend
(function(){
  const lg = document.getElementById('legend');
  const roots = DATA.children||[];
  roots.slice(0,8).forEach((r,i)=>{
    const s = document.createElement('span');
    s.innerHTML = `<i style="background:${getComputedStyle(document.documentElement).getPropertyValue(COLORS[i%COLORS.length])}"></i>${esc(r.label)}`;
    lg.appendChild(s);
  });
})();

// 初始：只展开根节点，其余折叠（点一下展开一支，视角自动跟随）
index.forEach(n=>{ if((n._kids||[]).length) collapsed.add(n.id); });
collapsed.delete(DATA.id);
fit();
window.addEventListener('resize', ()=>{ fit(); });
</script>
</body>
</html>
"""

html = TEMPLATE.replace("__TITLE__", data.get("title", "思维导图"))
html = html.replace("__DATA__", json.dumps(data, ensure_ascii=False))
out = BASE / "mindmap.html"
out.write_text(html, encoding="utf-8")
print(f"[mindmap] written {out} ({len(html)/1024:.0f} KB), root='{data.get('title')}', "
      f"children={len(data.get('children') or [])}")
