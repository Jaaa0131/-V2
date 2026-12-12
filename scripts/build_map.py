# -*- coding: utf-8 -*-
"""根据 inventory.json 生成课程地图 Markdown（模块 → 子目录 → 文件，带时长）。"""
import json, re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
rows = json.loads((BASE / "data" / "inventory.json").read_text(encoding="utf-8"))
MEDIA = {".mp3", ".mp4", ".m4a"}


def fmt_dur(s):
    if not s:
        return "-"
    m = int(round(s / 60))
    return f"{m//60}h{m%60:02d}m" if m >= 60 else f"{m}m"


def clean(n):
    n = re.sub(r"【更多资料[^】]*】", "", n)
    n = re.sub(r"\s*【公众号[^】]*】", "", n)
    return n.strip()


tree = defaultdict(lambda: defaultdict(list))  # module -> subdir -> [files]
for r in rows:
    parts = r["path"].split("/")
    mod = parts[1] if len(parts) > 1 else "(根)"
    sub = parts[2] if len(parts) > 3 else ""
    name = parts[-1]
    tree[mod][sub].append((clean(name), r["ext"], r["duration_s"], r["size_mb"]))

lines = ["# 课程地图（自动生成）", ""]
total_dur = 0.0
for mod in sorted(tree):
    subs = tree[mod]
    m_dur = sum(d or 0 for f in subs.values() for (_, _, d, _) in f)
    total_dur += m_dur
    m_cnt = sum(len(f) for f in subs.values())
    lines.append(f"## {mod}  ·  {m_cnt} 文件 · {fmt_dur(m_dur)}")
    for sub in sorted(subs):
        files = subs[sub]
        s_dur = sum(d or 0 for (_, _, d, _) in files)
        media = [f for f in files if f[1] in MEDIA]
        others = [f for f in files if f[1] not in MEDIA]
        if sub:
            lines.append(f"### {sub} · {len(media)} 音视频 · {fmt_dur(s_dur)} · {len(others)} 附件")
        for (n, e, d, mb) in sorted(media):
            lines.append(f"- `{e}` {n} · {fmt_dur(d)}")
        if others:
            from collections import Counter
            c = Counter(e for (_, e, _, _) in others)
            lines.append("- 附件：" + "，".join(f"{k}×{v}" for k, v in c.items()))
    lines.append("")

lines.insert(3, f"总时长：{fmt_dur(total_dur)}（{total_dur/3600:.1f} 小时）\n")
out = BASE / "01_课程地图.md"
out.write_text("\n".join(lines), encoding="utf-8")
print("\n".join(lines[:40]))
print(f"\n... written to {out} ({len(lines)} lines, total {total_dur/3600:.1f}h)")
