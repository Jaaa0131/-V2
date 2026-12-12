# -*- coding: utf-8 -*-
"""往思维导图数据里补/刷新三类分支（幂等：按 id 覆盖，不重复追加）：
1. 判断链库，按情境分组，条数现场统计
2. 每份模块合并稿，给字数与表格行数
3. 四层资料 + 练习层入口
数据来源：kb/chains.jsonl、notes/_merged/*.md、notes/40_自测题库.md
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
DATA = BASE / "data" / "mindmap_data.json"
CHAINS = BASE / "kb" / "chains.jsonl"
MERGED = BASE / "notes" / "_merged"
DRILLS = BASE / "notes" / "40_自测题库.md"

sys.stdout.reconfigure(encoding="utf-8")


def han(s: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fff]", s))


def chain_groups():
    rows = [json.loads(l) for l in CHAINS.read_text(encoding="utf-8").splitlines() if l.strip()]
    c = Counter()
    for r in rows:
        feats = r.get("feat") or []
        c[feats[0] if feats else "其它"] += 1
    return len(rows), c


def merged_stats():
    out = []
    for p in sorted(MERGED.glob("*.md")):
        t = p.read_text(encoding="utf-8")
        fm = len(re.findall(r"^\|\s*[^|]+\|[^|]+\|[^|]+\|\s*$", t, re.M))
        out.append((p.stem, han(t), fm))
    return out


def drill_count() -> int:
    if not DRILLS.exists():
        return 0
    t = DRILLS.read_text(encoding="utf-8")
    return len(set(re.findall(r"^\*\*(\d+)[.．、]", t, re.M)))


def upsert(kids, node):
    for i, c in enumerate(kids):
        if c.get("id") == node["id"]:
            kids[i] = node
            return
    kids.append(node)


def main():
    d = json.loads(DATA.read_text(encoding="utf-8"))
    kids = d.setdefault("children", [])

    n_chain, groups = chain_groups()
    gkids = [{"id": f"p-chain-{i}", "label": f"{name}（{cnt} 条）",
              "note": f"检索：python scripts/chains.py --text \"<她的行为>\"。"}
             for i, (name, cnt) in enumerate(groups.most_common(), 1)]
    upsert(kids, {
        "id": "p-chain",
        "label": f"判断链库（{n_chain} 条）",
        "cat": "机器",
        "note": "全库真正可迁移的东西：128 份逐集提取稿第四节的「她 X → 他 Y → 因为 Z」。"
                "按她的行为检索，答的是「这种情况怎么处理」，不是「谁遇到过」。",
        "children": gkids,
    })

    stats = merged_stats()
    mkids = [{"id": f"p-merged-{i}", "label": f"{name}（{h} 字）",
              "note": f"该模块表格行（含失效点）约 {fm} 条。逐集覆盖，每条结论可回源到某一集。"}
             for i, (name, h, fm) in enumerate(stats, 1)]
    upsert(kids, {
        "id": "p-merged",
        "label": f"模块合并稿（{len(stats)} 份）",
        "cat": "教材",
        "note": "逐集层：一个模块 6–27 集全部吃透。与主题层冲突时以它为准，因为它能回源到具体某一集。",
        "children": mkids,
    })

    dn = drill_count()
    upsert(kids, {
        "id": "p-layers",
        "label": "怎么用这套资料（四层 + 练习）",
        "cat": "入口",
        "note": "别拿错层：想快速定位看总览，想解决具体问题看主题层，想学到底看逐集层，"
                "想检验会不会做自测题，写代码读 kb/。",
        "children": [
            {"id": "p-layers-1", "label": "总览层", "note": "notes/00_学习总览.md、mindmap.html、book.html（可打印手册）。第一次读从这里进。"},
            {"id": "p-layers-2", "label": "主题层", "note": "notes/10–30：迷男方法、自我建设、聊天、分类、NLP、推进、案例、亲密体验。解决具体问题。"},
            {"id": "p-layers-3", "label": "逐集层", "note": "notes/_merged/*.md：模块深度稿；冲突以它为准。"},
            {"id": "p-layers-4", "label": "练习层", "note": f"notes/40_自测题库.md：{dn} 题，遮住答案先自己判，答不出「因为」就回去补那一节。"},
            {"id": "p-layers-5", "label": "机器层", "note": "kb/*.json、kb/chains.jsonl、kb/case_index.json：给 skill 与 App 读，不用人读。"},
        ],
    })

    DATA.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")

    def count(node):
        return 1 + sum(count(c) for c in node.get("children", []) or [])

    print(f"链 {n_chain} 条 / 合并稿 {len(stats)} 份 / 题库 {dn} 题 / 节点 {count(d)} / 顶层 {len(kids)}")


if __name__ == "__main__":
    main()
