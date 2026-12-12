# -*- coding: utf-8 -*-
"""转写质检 → data/asr_qa.json

whisper 长音频有三类典型故障，这里各给一个可算的判据：
  1. 空转/纯音乐：字数与音频时长严重不成比例（< 150 字/小时即判疑似）
  2. 复读循环：同一句连续重复 ≥6 次（whisper 在静音段会卡死复读）
  3. 截断：最后一句没有标点且字数异常短（可选提示，不判失败）
"""
import json
import re
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TR = BASE / "data" / "transcripts"
MAN = BASE / "data" / "asr_manifest_full.json"
OUT = BASE / "data" / "asr_qa.json"

CHARS_PER_HOUR_MIN = 150      # 低于此判疑似空转
REPEAT_RUN = 6                # 连续重复阈值
REPEAT_LINE_MIN = 4           # 参与重复判定的最短行长


def longest_repeat(lines):
    """最长连续重复次数（同一行连续出现）。"""
    best = 1
    cur = 1
    for i in range(1, len(lines)):
        if lines[i] == lines[i - 1] and len(lines[i]) >= REPEAT_LINE_MIN:
            cur += 1
            best = max(best, cur)
        else:
            cur = 1
    return best


def main():
    man = {}
    if MAN.exists():
        for m in json.loads(MAN.read_text(encoding="utf-8")):
            man[m["id"]] = m

    rows = []
    for p in sorted(TR.glob("*.txt")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        chars = len(re.sub(r"\s", "", text))
        lines = [l.strip() for l in text.splitlines() if l.strip()]
        m = man.get(p.stem, {})
        dur_min = m.get("dur_min") or 0
        cph = chars / (dur_min / 60) if dur_min else None
        rep = longest_repeat(lines)
        issues = []
        if dur_min and cph is not None and cph < CHARS_PER_HOUR_MIN:
            issues.append("疑似空转/纯音乐")
        if rep >= REPEAT_RUN:
            issues.append(f"复读循环×{rep}")
        if lines and len(lines[-1]) < 6 and not re.search(r"[。！？.!?]$", lines[-1]):
            issues.append("疑似截断（末行过短无标点）")
        rows.append({
            "id": p.stem,
            "chars": chars,
            "dur_min": dur_min,
            "chars_per_min": round(chars / dur_min, 1) if dur_min else None,
            "lines": len(lines),
            "max_repeat": rep,
            "issues": issues,
        })

    todo = [m for m in man.values() if not (TR / f"{m['id']}.txt").exists()]
    OUT.write_text(json.dumps({
        "checked": len(rows),
        "pending": len(todo),
        "total_hours_transcribed": round(sum(r["dur_min"] for r in rows) / 60, 1),
        "flags": [r for r in rows if r["issues"]],
        "rows": rows,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    flagged = [r for r in rows if r["issues"]]
    print(f"检查 {len(rows)} 份 / 待转写 {len(todo)} 份 / 已转 {sum(r['dur_min'] for r in rows)/60:.1f}h")
    if flagged:
        print(f"\n有问题的 {len(flagged)} 份：")
        for r in flagged:
            print(f"  {r['id'][:44]:46s} {r['chars']:>6}字 "
                  f"{r['chars_per_min'] or 0:>6.1f}字/分  {'、'.join(r['issues'])}")
    else:
        print("\n全部通过：无空转、无复读、无截断。")
    cpm = [r["chars_per_min"] for r in rows if r["chars_per_min"]]
    if cpm:
        print(f"\n字数速率：中位 {sorted(cpm)[len(cpm)//2]:.1f} 字/分钟 "
              f"（区间 {min(cpm):.1f}–{max(cpm):.1f}）")


if __name__ == "__main__":
    main()
