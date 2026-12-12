# -*- coding: utf-8 -*-
"""把 notes/ 里成稿的笔记拼成一本可打印的 HTML 书（自包含，无外部依赖）。

为什么要这本书：Markdown 适合改，不适合「坐下来从头读一遍」。这里做的是阅读形态——
左侧目录、可折叠模块、按 Ctrl+P 直接出 PDF。

用法：python build_book.py
输出：book.html（项目根）
"""
import html
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
NOTES = BASE / "notes"
OUT = BASE / "book.html"

# 阅读顺序：总览 → 教材/主题 → 逐集深度稿 → 案例 → 亲密 → 自测 → 反例
ORDER = [
    ("序", [
        ("00_学习总览.md", "学习总览"),
        ("01_课程地图.md", "课程地图"),
    ]),
    ("主题层 · 我理解后写成的话", [
        ("10_教材_迷男方法.md", "迷男方法"),
        ("11_自我建设_气场展示面话题.md", "自我建设：气场 / 展示面 / 话题"),
        ("12_模块_聊天技术.md", "聊天技术"),
        ("13_模块_女性分类与需求.md", "女性分类与需求"),
        ("14_模块_心法_NLP.md", "心法 · NLP"),
        ("16_模块_推进流程.md", "推进流程"),
        ("17_模块_案例复盘.md", "案例复盘"),
    ]),
    ("逐集层 · 一个模块吃到底", [
        ("_merged/撩术.md", "撩术（15 集）"),
        ("_merged/私教.md", "私教（15 集）"),
        ("_merged/一天聊成.md", "一天聊成女朋友（25 集）"),
        ("_merged/速约五术.md", "速约五术（7 集）"),
        ("_merged/速约九术新.md", "速约九术新（27 集）"),
        ("_merged/通杀绝技.md", "通杀绝技（9 集）"),
        ("_merged/NLP.md", "NLP 大脑升维（6 集）"),
        ("_merged/直播.md", "直播聊天（12 集）"),
    ]),
    ("案例与边界", [
        ("20_真实聊天案例库.md", "真实聊天案例库（29 段 / 9389 轮）"),
        ("35_高阶手法库_详解.md", "高阶手法库：36 条逐条拆解（机制·步骤·原话·改写）"),
        ("_merged/不可用部分.md", "不可用部分（36 条原文留档 · 证据附录）"),
        ("30_亲密体验_前戏中戏后戏.md", "亲密体验"),
    ]),
    ("练习", [
        ("40_自测题库.md", "自测题库（300 题 · 判断链 1663 条）"),
    ]),
]


def inline(s: str) -> str:
    """行内：先转义，再处理 code / 粗体 / 斜体 / 链接。"""
    s = html.escape(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<em>\1</em>", s)
    s = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"<a href='\2'>\1</a>", s)
    return s


def md_to_html(md: str) -> str:
    md = md.lstrip("\ufeff")
    lines = md.splitlines()
    # 文档一级标题由章节标题承担，正文里去掉首个 "# " 行，避免出现字面量 "# xxx"
    for k, ln in enumerate(lines):
        if not ln.strip():
            continue
        if ln.startswith("# "):
            lines = lines[:k] + lines[k + 1:]
        break
    out, i, n = [], 0, len(lines)
    in_code = False
    while i < n:
        ln = lines[i]
        # 代码块
        if ln.startswith("```"):
            if in_code:
                out.append("</pre>")
                in_code = False
            else:
                out.append("<pre>")
                in_code = True
            i += 1
            continue
        if in_code:
            out.append(html.escape(ln))
            i += 1
            continue

        s = ln.rstrip()
        if not s.strip():
            i += 1
            continue

        # 表格
        if s.lstrip().startswith("|") and i + 1 < n and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            head = [c.strip() for c in s.strip().strip("|").split("|")]
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>")
            i += 2
            while i < n and lines[i].lstrip().startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                out.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>")
                i += 1
            out.append("</tbody></table>")
            continue

        m = re.match(r"^(#{1,6})\s+(.*)$", s)
        if m:
            lvl = len(m.group(1))
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
            i += 1
            continue

        if re.match(r"^\s*[-*+]\s+", s):
            out.append("<ul>")
            while i < n and re.match(r"^\s*[-*+]\s+", lines[i]):
                item = re.sub(r"^\s*[-*+]\s+", "", lines[i])
                out.append(f"<li>{inline(item)}</li>")
                i += 1
            out.append("</ul>")
            continue

        if re.match(r"^\s*\d+[.、]\s+", s):
            out.append("<ol>")
            while i < n and re.match(r"^\s*\d+[.、]\s+", lines[i]):
                item = re.sub(r"^\s*\d+[.、]\s+", "", lines[i])
                out.append(f"<li>{inline(item)}</li>")
                i += 1
            out.append("</ol>")
            continue

        if s.startswith(">"):
            buf = []
            while i < n and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").rstrip())
                i += 1
            out.append("<blockquote>" + "<br>".join(inline(x) for x in buf) + "</blockquote>")
            continue

        if re.match(r"^\s*(---|\*\*\*|___)\s*$", s):
            out.append("<hr>")
            i += 1
            continue

        buf = []
        while i < n and lines[i].strip() and not re.match(r"^(#{1,6}\s|\s*[-*+]\s|\s*\d+[.、]\s|>|\||```)", lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append("<p>" + inline(" ".join(buf)) + "</p>")

    if in_code:
        out.append("</pre>")
    return "\n".join(out)


def build():
    parts, toc = [], []
    total = 0
    for section, files in ORDER:
        parts.append(f'<section class="sec"><h2 class="sec-h">{html.escape(section)}</h2>')
        for fname, title in files:
            p = NOTES / fname
            if not p.exists():
                p = BASE / fname
            if not p.exists():
                print(f"跳过（不存在）: {fname}")
                continue
            md = p.read_text(encoding="utf-8")
            if md.lstrip().startswith("# "):
                md = md.lstrip().split("\n", 1)[-1]
            total += 1
            anchor = "doc-" + re.sub(r"[^0-9a-zA-Z]+", "-", fname).strip("-")
            toc.append(f'<li><a href="#{anchor}">{html.escape(title)}</a></li>')
            parts.append(f'<article id="{anchor}"><h1>{html.escape(title)}</h1>')
            parts.append(md_to_html(md))
            parts.append("</article>")
        parts.append("</section>")

    doc = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>魅男课程精读 · 学习手册</title>
<style>
:root{{--ink:#1a1a1a;--dim:#6b6b6b;--line:#e3e3e3;--bg:#fbfaf7;--accent:#8a5a2b;}}
*{{box-sizing:border-box}}
body{{margin:0;background:var(--bg);color:var(--ink);
 font:16px/1.85 "Songti SC","Source Han Serif SC",Georgia,"Microsoft YaHei",serif}}
#toc{{position:fixed;top:0;left:0;bottom:0;width:290px;overflow:auto;padding:28px 22px;
 background:#fff;border-right:1px solid var(--line);font-size:14px}}
#toc h3{{margin:0 0 14px;font-size:13px;letter-spacing:.14em;color:var(--dim);font-weight:600}}
#toc ol{{list-style:none;padding:0;margin:0}}
#toc li{{margin:0 0 9px}}
#toc a{{color:var(--ink);text-decoration:none;border-bottom:1px solid transparent}}
#toc a:hover{{border-color:var(--accent);color:var(--accent)}}
main{{margin-left:290px;padding:56px 60px 120px;max-width:900px}}
h1{{font-size:27px;margin:58px 0 18px;padding-bottom:10px;border-bottom:2px solid var(--ink)}}
article:first-of-type h1{{margin-top:0}}
h2{{font-size:21px;margin:38px 0 14px}}
h3{{font-size:17.5px;margin:30px 0 10px}}
h4{{font-size:16px;margin:24px 0 8px;color:#333}}
p{{margin:0 0 14px}}
ul,ol{{margin:0 0 16px;padding-left:26px}}
li{{margin:0 0 6px}}
table{{border-collapse:collapse;width:100%;margin:0 0 20px;font-size:14.5px;
 font-family:"Microsoft YaHei",system-ui,sans-serif}}
th,td{{border:1px solid var(--line);padding:8px 10px;text-align:left;vertical-align:top}}
th{{background:#f1ece2;font-weight:600}}
blockquote{{margin:0 0 18px;padding:12px 16px;background:#fff;border-left:3px solid var(--accent);color:#333}}
code{{font-family:Consolas,monospace;font-size:13.5px;background:#f0ece3;padding:1px 5px;border-radius:3px}}
pre{{background:#fff;border:1px solid var(--line);padding:14px;overflow:auto;font-size:13px;line-height:1.6}}
hr{{border:0;border-top:1px solid var(--line);margin:36px 0}}
.sec-h{{font-size:12px;letter-spacing:.22em;color:var(--accent);text-transform:uppercase;
 margin:70px 0 0;padding:0;border:0}}
.sec:first-child .sec-h{{margin-top:0}}
@media (max-width:900px){{
  #toc{{position:static;width:auto;border-right:0;border-bottom:1px solid var(--line)}}
  main{{margin-left:0;padding:28px 20px 80px}}
}}
@media print{{
  #toc{{display:none}} main{{margin:0;max-width:none;padding:0}}
  article{{page-break-before:always}} article:first-of-type{{page-break-before:avoid}}
  h1{{page-break-after:avoid}} table,pre{{page-break-inside:avoid}}
  a{{color:var(--ink);text-decoration:none}}
}}
</style></head><body>
<nav id="toc"><h3>目录</h3><ol>{''.join(toc)}</ol></nav>
<main>{''.join(parts)}</main></body></html>"""

    OUT.write_text(doc, encoding="utf-8")
    print(f"已生成 {OUT}（{total} 篇 / {len(doc)/1024:.0f} KB）")
    for sec, files in ORDER:
        ok = sum(1 for f, _ in files if (NOTES / f).exists() or (BASE / f).exists())
        print(f"  {sec}: {ok}/{len(files)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    build()
