# -*- coding: utf-8 -*-
"""从 inventory.json 里挑代表文件生成 ASR 清单（试水批次）。"""
import json
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = Path(r"C:\网盘下载\情感课程合集")
rows = json.loads((BASE / "data" / "inventory.json").read_text(encoding="utf-8"))

# 试水批次：覆盖 方法论总纲 / 聊天技术 / 五维话术 / 控心禁术 / 速约 / NLP / 邀约确定关系 / 直播案例 / 魅惑术
WANT = [
    ("04.30分钟提升你的聊天技巧", "撩术-聊天基座"),
    ("07.所有导师都没有告诉你的恋爱学核心技巧", "撩术-核心技巧"),
    ("五维话术", "私教-五维话术"),
    ("释放人物属性和属性颠覆", "控心禁术2.0-属性释放"),
    ("第三术，引诱术", "速约五术-引诱术"),
    ("心锚的系统讲解", "NLP-心锚"),
    ("如何用20句话跟女生确定关系", "一天聊成-20句话定关系"),
    ("12-一天聊成女朋友的核心逻辑", "直播-一天聊成的核心逻辑"),
    ("第七术——人格颠覆", "魅惑术-人格颠覆"),
    ("女性解码A", "魅惑术-女性解码"),
]

items, used = [], set()
for kw, tag in WANT:
    cands = [
        r for r in rows
        if r["ext"] in (".mp3", ".mp4")
        and kw in r["path"]
        and (r["duration_s"] or 0) >= 300
        and r["path"] not in used
    ]
    # 优先整集文件（文件名不是纯数字分片），其次取最长的一条
    cands.sort(key=lambda r: (not r["path"].split("/")[-1].split(".")[0].isdigit(),
                              -(r["duration_s"] or 0)))
    hit = cands[0] if cands else None
    if not hit:
        print("MISS:", kw)
        continue
    used.add(hit["path"])
    items.append({
        "id": tag,
        "title": hit["path"].split("/")[-1],
        "dir": "/".join(hit["path"].split("/")[:-1]),
        "abs": str(ROOT / hit["path"]),
        "dur_min": round((hit["duration_s"] or 0) / 60, 1),
    })

total = sum(i["dur_min"] for i in items)
(BASE / "data" / "asr_manifest.json").write_text(json.dumps(items, ensure_ascii=False, indent=1), encoding="utf-8")
for i in items:
    print(f"{i['dur_min']:>6.0f}min  {i['id']:<24} {i['title'][:60]}")
print(f"\nTOTAL: {len(items)} files, {total/60:.1f} hours")
