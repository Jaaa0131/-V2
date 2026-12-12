# -*- coding: utf-8 -*-
"""转写稿内容去重 → data/transcript_dupes.json

为什么单独做一遍：pick_full.py 只按标题归一化去重，但同一份录音
在不同模块里被改名重打包（案例：`私教-五维话术.txt` 与
`02_聊天技巧篇聊到女神对你投怀送抱的五维话术.txt` 逐字相同）。
去重后能省下整篇提取的工作量，也让 100.7h 的有效时长更准。
"""
import hashlib
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
TR = BASE / "data" / "transcripts"
OUT = BASE / "data" / "transcript_dupes.json"


def norm(text: str) -> str:
    """去掉所有空白和标点，只留字，避免 ASR 分句差异影响判重。"""
    return re.sub(r"[\s\W_]+", "", text)


def main():
    sigs = {}
    for p in sorted(TR.glob("*.txt")):
        text = p.read_text(encoding="utf-8", errors="ignore")
        n = norm(text)
        if len(n) < 50:
            continue
        sigs.setdefault(hashlib.md5(n.encode()).hexdigest(), []).append({
            "id": p.stem, "chars": len(n),
        })

    groups = [v for v in sigs.values() if len(v) > 1]
    keep, drop = [], []
    for g in groups:
        g.sort(key=lambda x: -x["chars"])
        keep.append(g[0]["id"])
        drop.extend(x["id"] for x in g[1:])

    # 近似重复：前 300 字相同但整体不同（同一录音的不同裁剪）
    near = []
    heads = {}
    for p in sorted(TR.glob("*.txt")):
        n = norm(p.read_text(encoding="utf-8", errors="ignore"))
        if len(n) < 300:
            continue
        heads.setdefault(n[:300], []).append(p.stem)
    for h, ids in heads.items():
        if len(ids) > 1 and not any(set(ids) <= set((x["id"] for x in g)) for g in groups):
            near.append(ids)

    OUT.write_text(json.dumps({
        "exact_groups": [{"keep": g[0]["id"], "dupes": [x["id"] for x in g[1:]]} for g in groups],
        "near_groups": near,
        "drop": drop,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    print(f"完全重复：{len(groups)} 组，可跳过 {len(drop)} 份")
    for g in groups:
        print(f"  保留 {g[0]['id']}")
        for x in g[1:]:
            print(f"    跳过 {x['id']}")
    if near:
        print(f"近似重复（同开头，需人工看）：{len(near)} 组")
        for ids in near:
            print("    " + " | ".join(ids))


if __name__ == "__main__":
    main()
