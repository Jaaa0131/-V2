"""gen_retrieval_golden.py — 生成 App 检索层的金标准。

Swift 的 BM25Index.search 与 scripts/retrieve.py 的 Index.search 是同一套公式
（idf / tf 饱和 / qtf^0.5 / 情境加权 / 密度折扣 / kind 过滤）。这个脚本直接调用
retrieve.py 的 Index，加载 **App 内置的** kb/case_index.json，对一组固定 query
输出 top-N 案例 id 与分数，作为 Swift 单测 BM25GoldenTests 的比对基准。

用法：
    python3.12 gen_retrieval_golden.py                # 生成
    python3.12 gen_retrieval_golden.py --check        # 只比对，不一致时退出码 1
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
APP_KB = BASE / "app" / "QGChatCoach" / "Resources" / "kb"
OUT = BASE / "app" / "QGChatCoach" / "Tests" / "Fixtures" / "retrieval_golden.json"

sys.path.insert(0, str(BASE / "scripts"))
import retrieve  # noqa: E402

# 每个 query 对应一类必须命中的情境特征词，方便失败时定位是哪条加权坏了
QUERIES = [
    ("算了，改天吧，最近太忙", "拒绝"),
    ("嗯", "冷淡"),
    ("哦", "冷淡"),
    ("这周末有空吗，请你吃个饭", "邀约"),
    ("你多大了，做什么工作的", "试探"),
    ("睡不着，几点了", "深夜"),
    ("突然有点想你了", "暧昧"),
    ("今天加班到十点，累死了，你呢", "自述"),
    ("刚下班，路上堵了四十分钟", "自述"),
    ("哈哈哈你怎么这么可爱", "闲聊"),
    ("在吗", "主动"),
    ("我妈又催我相亲了", "自述"),
]

TOP = 3


def build() -> dict:
    idx = retrieve.Index(APP_KB / "case_index.json")
    rows = []
    for q, tag in QUERIES:
        hits = idx.search(q, top=TOP)
        rows.append({
            "query": q,
            "tag": tag,
            "hits": [{"id": d["id"], "score": s, "kind": d.get("kind", "chat")} for d, s in hits],
        })
    return {
        "version": 1,
        "source": "scripts/retrieve.py Index.search on app kb",
        "meta": {
            "n_docs": idx.N,
            "avgdl": round(idx.avgdl, 4),
            "k1": idx.k1,
            "b": idx.b,
            "top": TOP,
        },
        "cases": rows,
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    fresh = build()
    text = json.dumps(fresh, ensure_ascii=False, indent=1)

    if args.check:
        if not OUT.exists():
            print(f"缺少金标准文件：{OUT}")
            return 1
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old == fresh:
            print(f"一致：{len(fresh['cases'])} 条 query")
            return 0
        print("不一致，差异如下：")
        for a, b in zip(old["cases"], fresh["cases"]):
            if a != b:
                print(f"  {a['query'][:20]}: {[h['id'] for h in a['hits']]} -> {[h['id'] for h in b['hits']]}")
        return 1

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text, encoding="utf-8")
    empty = [r["query"] for r in fresh["cases"] if not r["hits"]]
    print(f"写入 {OUT.relative_to(BASE)}：{len(fresh['cases'])} 条 query，"
          f"n_docs={fresh['meta']['n_docs']} avgdl={fresh['meta']['avgdl']}")
    if empty:
        print(f"警告：{len(empty)} 条 query 无命中 {empty}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
