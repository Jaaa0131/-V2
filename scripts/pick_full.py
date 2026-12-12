# -*- coding: utf-8 -*-
"""生成「全量转写」清单：整模块去重 + 标题去重 + 跳过已转写 + 按价值排序。"""
import json, re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = Path(r"C:\网盘下载\情感课程合集")
inv = json.loads((BASE / "data" / "inventory.json").read_text(encoding="utf-8"))

MEDIA = {".mp3", ".mp4"}
# 整模块跳过：与保留模块内容重复（去重分析见 notes/00）
SKIP_MODULES = {
    "6、魅男《直播聊天》",              # = 10、直播聊天
    "9、魅男私教体系【NLP大脑操作手册】",  # = 2 的两集录屏
    "11、私教必学【魅男方法】",           # = 5、魅男私教（按分钟切片）
    "8、魅男私教之xa大师vip",            # NLP/通杀绝技/直播/旧版速约五术 的重复打包
}

# 模块优先级（数字越小越先转）
MOD_PRIORITY = {
    "3、魅男《撩术》": 1,
    "5、魅男私教【魅男方法】": 2,
    "7、魅男一天聊成女朋友": 3,
    "2、NLP大脑升维": 4,
    "4、速约五术": 5,
    "速约九术新": 6,
    "1魅男通杀绝技": 7,
    "10、魅男《直播聊天》": 8,
}

DONE = {p.stem for p in (BASE / "data" / "transcripts").glob("*.txt")}


def norm(name: str) -> str:
    n = re.sub(r"【更多资料[^】]*】", "", name)
    n = re.sub(r"【公众号[^】]*】", "", n)
    n = re.sub(r"\.(mp4|mp3)$", "", n, flags=re.I)
    n = re.sub(r"^(0?\d{1,3})[\.\-、课]\s*", "", n)
    n = re.sub(r"^(第[一二三四五六七八九十]+[课讲])", "", n)
    n = re.sub(r"[《》【】（）()\s\-—_、，,\.。:：!！?？]+", "", n)
    return n.strip()


def slug(s: str, maxlen: int = 28) -> str:
    s = re.sub(r"[\\/:*?\"<>|\s]+", "_", s)
    return s[:maxlen]


rows = []
for r in inv:
    if r["ext"] not in MEDIA or not r["duration_s"]:
        continue
    parts = r["path"].split("/")
    mod = parts[1] if len(parts) > 1 else "(root)"
    if mod in SKIP_MODULES:
        continue
    rows.append({**r, "mod": mod, "title": parts[-1]})

# 标题去重：同名保留最长的那一份
best = {}
for r in rows:
    k = norm(r["title"])
    if not k:
        k = r["path"]
    prev = best.get(k)
    if prev is None or (r["duration_s"] or 0) > (prev["duration_s"] or 0):
        if prev is not None:
            prev["_dropped"] = True
        best[k] = r
    else:
        r["_dropped"] = True

keep = [r for r in best.values() if not r.get("_dropped")]

# 生成 id 与清单
items = []
for i, r in enumerate(sorted(keep, key=lambda x: (MOD_PRIORITY.get(x["mod"], 99), x["duration_s"]))):
    base_id = f"{MOD_PRIORITY.get(r['mod'], 99):02d}_{slug(norm(r['title']))}"
    if base_id in DONE:
        continue
    items.append({
        "id": base_id,
        "title": r["title"],
        "dir": "/".join(r["path"].split("/")[:-1]),
        "abs": str(ROOT / r["path"]),
        "dur_min": round(r["duration_s"] / 60, 1),
        "mod": r["mod"],
    })

# id 去重
seen = set()
final = []
for it in items:
    k = it["id"]
    n = 1
    while k in seen:
        n += 1
        k = f"{it['id']}~{n}"
    seen.add(k)
    it["id"] = k
    final.append(it)

total_h = sum(i["dur_min"] for i in final) / 60
(BASE / "data" / "asr_manifest_full.json").write_text(
    json.dumps(final, ensure_ascii=False, indent=1), encoding="utf-8")

print(f"待转写 {len(final)} 个文件 / {total_h:.1f} 小时")
print(f"预计耗时 {total_h/20:.1f} 小时（按 20× 实时）")
by_mod = defaultdict(lambda: [0, 0.0])
for i in final:
    by_mod[i["mod"]][0] += 1
    by_mod[i["mod"]][1] += i["dur_min"]
print("\n按模块：")
for m, (c, d) in sorted(by_mod.items(), key=lambda kv: -kv[1][1]):
    print(f"  {m[:34]:36s} {c:>4} 个  {d/60:>6.1f} 小时")
print("\n前 12 条：")
for i in final[:12]:
    print(f"  {i['dur_min']:>6.1f}min  {i['id'][:46]}")
