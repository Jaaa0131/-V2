# -*- coding: utf-8 -*-
"""提取队列：告诉派活的人和工人，下一批该提取哪些集。

只读，不写任何文件。Python 读 JSON，避免 PowerShell ConvertFrom-Json 把
transcript_dupes.json 读成乱码（历史上踩过两次）。

用法：
  python queue.py                 # 概览：各模块 已转写/已提取/待提取
  python queue.py --next 15       # 列出接下来 15 个待提取的转写 id
  python queue.py --module 4      # 只看某个模块（序号见 --list-modules）
  python queue.py --list-modules
"""
import argparse
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MANIFEST = BASE / "data" / "asr_manifest_full.json"
TRANSCRIPTS = BASE / "data" / "transcripts"
EXTRACTS = BASE / "extracts"
DUPES = BASE / "data" / "transcript_dupes.json"


def load_json(p: Path, default):
    if not p.exists():
        return default
    raw = p.read_bytes()
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return json.loads(raw.decode(enc))
        except Exception:
            continue
    return default


def read_manifest():
    d = load_json(MANIFEST, {})
    items = d if isinstance(d, list) else d.get("items") or d.get("files") or []
    out = []
    for it in items:
        if isinstance(it, str):
            out.append({"id": it, "module": "", "minutes": 0})
        else:
            out.append({
                "id": it.get("id") or it.get("name") or it.get("stem"),
                "module": it.get("module") or it.get("mod") or "",
                "minutes": it.get("minutes") or round((it.get("seconds") or 0) / 60),
            })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--next", type=int, default=0)
    ap.add_argument("--module", default="")
    ap.add_argument("--list-modules", action="store_true")
    a = ap.parse_args()

    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    items = read_manifest()
    drop = set(load_json(DUPES, {}).get("drop", []))
    have_extract = {p.stem for p in EXTRACTS.glob("*.md") if not p.name.startswith("_")}
    have_asr = {p.stem for p in TRANSCRIPTS.glob("*.txt")}

    mods = {}
    for it in items:
        if it["id"] in drop:
            continue
        m = it["module"] or "(未标模块)"
        s = mods.setdefault(m, {"n": 0, "asr": 0, "ext": 0, "todo": [], "min": 0})
        s["n"] += 1
        s["min"] += it["minutes"]
        if it["id"] in have_asr:
            s["asr"] += 1
        if it["id"] in have_extract:
            s["ext"] += 1
        elif it["id"] in have_asr:
            s["todo"].append(it)

    if a.list_modules:
        for i, m in enumerate(sorted(mods), 1):
            print(f"{i:2d}. {m}")
        return

    sel = sorted(mods) if not a.module else [m for m in sorted(mods) if a.module in m]

    for m in sel:
        s = mods[m]
        flag = "✔" if s["ext"] >= s["n"] else ("…" if s["todo"] else "·")
        print(f"{flag} {m[:40]:42s} 转写 {s['asr']:2d}/{s['n']:2d}  提取 {s['ext']:2d}/{s['n']:2d}  "
              f"待提取 {len(s['todo']):2d}  {s['min']/60:.1f}h")

    if a.next:
        pool = [it for m in sel for it in mods[m]["todo"]]
        if not pool:
            print("\n没有待提取的集了。")
            return
        print(f"\n接下来 {min(a.next, len(pool))} 个（模块优先，同模块短集优先）：")
        for it in pool[: a.next]:
            print(f"  {it['id']}  [{it['module'][:16]}]  {it['minutes']}min")


if __name__ == "__main__":
    main()
