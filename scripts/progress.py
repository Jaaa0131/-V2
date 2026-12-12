# -*- coding: utf-8 -*-
"""转写进度统计。"""
import json
from pathlib import Path

base = Path(r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study")
man = json.loads((base / "data" / "asr_manifest_full.json").read_text(encoding="utf-8"))
done = {p.stem for p in (base / "data" / "transcripts").glob("*.txt")}
d = [m for m in man if m["id"] in done]
rest = [m for m in man if m["id"] not in done]
tot = sum(m["dur_min"] for m in man) / 60
dh = sum(m["dur_min"] for m in d) / 60
rh = sum(m["dur_min"] for m in rest) / 60
print(f"清单 {len(man)} 个 / {tot:.1f}h")
print(f"已完成 {len(d)} 个 / {dh:.1f}h  ({dh/tot*100:.0f}%)")
print(f"剩余 {len(rest)} 个 / {rh:.1f}h  ≈ {rh/20:.1f}h 机器时间")
print("最近完成:", [m["id"] for m in d[-4:]])
print("下一个:", rest[0]["id"] if rest else "-")
