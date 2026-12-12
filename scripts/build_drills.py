# -*- coding: utf-8 -*-
"""从判断链库生成自测题库：给出「她的行为」，让你先自己写出该怎么处理、为什么。

学习的瓶颈不是读不到，是读完记不住判断。把 795 条链按情境分组、遮住答案，
自己想一遍再对，比再读一遍笔记有效得多。

用法：python build_drills.py [--per 30]
输出：notes/40_自测题库.md（题目 + 答案分会对照）
"""
import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CHAINS = BASE / "kb" / "chains.jsonl"
PLAYBOOK = BASE / "kb" / "playbook.json"
OUT = BASE / "notes" / "40_自测题库.md"

GROUP_OF = {
    "拒绝": "一、她说不、她说改天、她推掉",
    "冷淡": "二、她冷了、她一个字、她已读不回",
    "试探": "三、她在试你、她问奇怪的问题",
    "邀约": "四、约她、定时间、定地点",
    "主动": "五、她主动了、她给信号了",
    "深夜": "六、深夜与情绪",
    "暧昧": "七、暧昧升温与确认",
    "自拍": "八、她发照片/发朋友圈",
    "情绪": "九、她不舒服、她生气、她低落",
}
ORDER = list(GROUP_OF.values())


def pick_group(feats):
    for f in feats:
        if f in GROUP_OF:
            return GROUP_OF[f]
    return "十、其它判断链"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--per", type=int, default=30, help="每组最多取多少题")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    rows = [json.loads(l) for l in CHAINS.read_text(encoding="utf-8").splitlines() if l.strip()]
    def is_her(r):
        # 只要「她做了什么」这类链：讲师讲学员/自述的那种没有提问价值
        s = r.get("scene", "").strip(" \t\u3000")
        head = s[:8]
        return ("她" in head) or head.startswith(("对方", "女生")) or "她说" in s[:12]

    usable = [r for r in rows
              if r.get("action") and r.get("reason") and len(r["raw"]) >= 30
              and not r.get("risk") and is_her(r)]
    rnd = random.Random(20261209)
    rnd.shuffle(usable)

    groups = defaultdict(list)
    for r in usable:
        g = pick_group(r.get("feat") or [])
        if len(groups[g]) < a.per:
            groups[g].append(r)

    out = ["# 自测题库：她这么做，你怎么处理 · 为什么",
           "",
           "用法：先盖住答案，只看「她的行为」，自己在心里（或纸上）写出两件事——",
           "**你会怎么做**，以及**为什么**。写完再翻下面「答案」。",
           "答不出「为什么」就等于没学会：能背话术但说不出理由的人，换一个情境就会用反。",
           "",
           f"共 {sum(len(v) for v in groups.values())} 题，来自 {len(set(r['src'] for r in usable))} 集提取稿。"
           "答案里的「源」是原始出处，想知道上下文就去 `extracts/` 看同名文件。",
           ""]

    n = 0
    for g in [x for x in ORDER if x in groups] + [k for k in groups if k not in ORDER]:
        items = groups[g]
        if not items:
            continue
        out.append(f"## {g}")
        out.append("")
        for r in items:
            n += 1
            r["_n"] = n
            out.append(f"**{n}.** {r['scene'].rstrip('，, →')}")
            out.append("")
        out.append("")

    # 第十组：手法运用 —— 从 kb/playbook.json 生成，考「这一局用哪条、第几步、她这么回怎么接」
    pb = []
    if PLAYBOOK.exists():
        pb = json.loads(PLAYBOOK.read_text(encoding="utf-8-sig"))["entries"][:36]
        if pb:
            out.append("## 十、手法运用（这一局用哪条、第几步、她这么回你怎么接）")
            out.append("")
            out.append("这一组不问你「该不该」，问的是**你会不会用**：给定局面，说出用哪条手法、"
                       "从第几步落地、她按低投入反应时你换什么。")
            out.append("")
            for it in pb:
                n += 1
                it["_n"] = n
                out.append(f"**{n}.** 局面：{it.get('practice', '').rstrip('。')}。")
                out.append("")

    out.append("---")
    out.append("")
    out.append("# 答案")
    out.append("")
    for g in [x for x in ORDER if x in groups] + [k for k in groups if k not in ORDER]:
        for r in groups[g]:
            if "_n" not in r:
                continue
            act = r["action"].lstrip("他").strip("：: ").rstrip("，, →")
            out.append(f"**{r['_n']}.** 他{act}")
            out.append(f"　因为：{r['reason']}")
            out.append(f"　源：{r['src']}")
            out.append("")

    for it in pb:
        r = it.get("her_likely_reaction") or {}
        out.append(f"**{it['_n']}.** {it['cat']} · {it['title']}")
        out.append(f"　机制：{it.get('why_it_works', '')}")
        for s in it.get("steps") or []:
            sc = f"　原话「{s['script']}」" if s.get("script") else ""
            out.append(f"　第{s.get('n')}步：{s.get('do', '')}{sc}")
        out.append(f"　她低投入时：{r.get('low', '')}")
        out.append(f"　被识破：{it.get('if_seen_through', '')}")
        out.append(f"　今天版：{it.get('modern_rewrite', '')}")
        out.append(f"　操作风险：{it.get('operational_risk', '')}")
        out.append(f"　源：{it.get('source_file', '')}")
        out.append("")

    total = sum(len(v) for v in groups.values()) + len(pb)
    for i, ln in enumerate(out):
        if ln.startswith("共 ") and "题，来自" in ln:
            out[i] = (f"共 {total} 题，来自 {len(set(r['src'] for r in usable))} 集提取稿 + "
                      f"{len(pb)} 条高阶手法（`kb/playbook.json`）。"
                      "答案里的「源」是原始出处，想知道上下文就去 `extracts/` 看同名文件。")
            break

    OUT.write_text("\n".join(out), encoding="utf-8")
    print(f"题库 {n} 题 → {OUT}")
    for g in [x for x in ORDER if x in groups]:
        print(f"  {len(groups[g]):3d}  {g}")


if __name__ == "__main__":
    main()
