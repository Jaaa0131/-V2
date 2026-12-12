# -*- coding: utf-8 -*-
"""案例库纯净度回归：拦住「讲师旁注被当成她说过的话」。

背景（WORKLOG §10.3 / spec §10.3 记过但没真修的 bug）：
长截图 OCR 里，讲师批注（kind=note，如「有窗口」「建立奖品性」「对方进了框架」）
被按 x 中心归到了 her/me 一侧。build_index 的 case_text() 与 retrieve 的 fmt_case()
过去只按 side 白名单过滤，于是这些批注进了倒排索引、进了检索片段、最终进了模型
prompt —— 模型据此可以「引用一句她从未说过的话」。

本脚本做四项断言：
  A 索引词面：case_text(case) 不含任何 note 轮文本
  B 统计口径：docs[].stats.her_turns 等于 talk-only 的 her 轮数
  C 渲染片段：20 条基线查询的 top3 片段里，0 行来自 note 轮
  D 课件行：片段里不出现 【】《》 与教材特征词

退出码：0 全绿 / 1 有污染（可直接挂 CI）。
用法：
    python scripts/qa_case_purity.py            # 全跑
    python scripts/qa_case_purity.py --verbose  # 打印每条查询的分数与命中
    python scripts/qa_case_purity.py --fix-hint # 污染时打印该改哪个文件
"""
import argparse
import json
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CASES = BASE / "kb" / "cases_clean.jsonl"
INDEX = BASE / "kb" / "case_index.json"

sys.path.insert(0, str(Path(__file__).resolve().parent))

# 20 条基线：覆盖 冷淡 / 邀约 / 拒绝 / 试探 / 深夜 / 暧昧 六类
BASELINE = [
    "她说今天太累了改天吧",
    "她回了个哦",
    "她问我周末有什么安排",
    "她说有空一起吃饭",
    "她说才认识两天太快了吧",
    "她说我们不太合适",
    "她问你多大了",
    "她问我是不是对谁都这样",
    "凌晨两点她突然发消息说睡不着",
    "她发了张自拍问好看吗",
    "她说你嘴好甜",
    "她好久没回我了",
    "她说在加班晚点聊",
    "她说要睡了晚安",
    "她让我猜她在干嘛",
    "她说你别撩我",
    "她问我在干嘛",
    "她说想去海边",
    "她闺蜜也加了我",
    "她说感觉你不认真",
]

COURSE_RE = re.compile(r"[《》【】]|魅男|速约[五九]?术|陌陌攻略|控心禁术|私域|招生|扫码")


def load_cases():
    out = []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        if line.strip():
            out.append(json.loads(line))
    return out


def note_texts(c):
    return [(i, (t.get("text") or "").strip()) for i, t in enumerate(c.get("turns", []))
            if t.get("kind") == "note" and (t.get("text") or "").strip()]


def case_text_talk_only(c):
    """与 build_index.case_text 同构，但只看 kind=talk —— 这是修复后的口径。"""
    return "".join(t.get("text", "") for t in c.get("turns", [])
                   if t.get("side") in ("her", "me") and t.get("kind", "talk") == "talk")


def check_index(cases, idx_docs):
    """A + B：拿 build_index 的**真实实现**去算，再看它有没有把 note 轮吃进去。

    不能在这里自己写一份 talk-only 版本去比——那样永远通过，测不出 bug。
    """
    from build_index import case_text, stats_of

    bad = []
    by_id = {c["id"]: c for c in cases}
    for d in idx_docs:
        c = by_id.get(d["id"])
        if not c:
            continue
        # A：真实 case_text 的输出里是否含 note 轮文本
        text = case_text(c)
        for i, nt in note_texts(c):
            if nt in text:
                bad.append(("A", d["id"], i, nt))
        # B：真实 stats_of 的 her_turns 是否把 note 轮算进「她」
        real_her = sum(1 for t in c.get("turns", [])
                       if t.get("side") == "her" and t.get("kind", "talk") == "talk")
        got = stats_of(c)["her_turns"]
        if got != real_her:
            bad.append(("B", d["id"], -1, f"stats.her_turns={got} 实际 talk-only={real_her}"))
    return bad


def check_fragments(verbose=False):
    """C + D：检索片段里有没有 note 行 / 课件行"""
    from retrieve import Index, load_case, fmt_case

    idx = Index()
    cases = {c["id"]: c for c in load_cases()}
    bad, rows = [], []
    for q in BASELINE:
        hits = idx.search(q, 3, ("chat",))
        top = hits[0] if hits else (None, 0.0)
        rows.append((q, top[0]["id"] if top[0] else "-", top[1]))
        for d, _score in hits:
            c = cases.get(d["id"])
            if not c:
                continue
            notes = {nt for _, nt in note_texts(c)}
            frag = fmt_case(c, 20, False)
            for ln in frag.splitlines():
                body = ln.split(": ", 1)[-1].strip()
                if body in notes:
                    bad.append(("C", d["id"], -1, body))
                if COURSE_RE.search(body):
                    bad.append(("D", d["id"], -1, body))
    if verbose:
        print("基线查询 top1：")
        for q, cid, s in rows:
            print(f"  {s:6.2f}  {cid:10s} {q}")
        print(f"分数中位 {sorted(r[2] for r in rows)[len(rows) // 2]:.2f}")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument("--fix-hint", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    cases = load_cases()
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    bad = check_index(cases, idx["docs"]) + check_fragments(a.verbose)

    n_note = sum(len(note_texts(c)) for c in cases)
    print(f"案例 {len(cases)} 个 / note 轮 {n_note} / 断言失败 {len(bad)}")
    if bad:
        agg = {}
        for kind, cid, i, txt in bad:
            agg.setdefault(kind, []).append((cid, i, txt))
        for kind in sorted(agg):
            print(f"\n[{kind}] {len(agg[kind])} 处")
            for cid, i, txt in agg[kind][:8]:
                print(f"  {cid} #{i}  {txt[:50]}")
        if a.fix_hint:
            print("\n修法：")
            print("  A/B → scripts/build_index.py 的 case_text() / stats_of() 加 kind == 'talk'")
            print("  C   → scripts/retrieve.py 的 fmt_case() 加 kind == 'talk'")
            print("  D   → 行进入 cases_clean 前就该被 clean_cases.py 的 COURSE_MARKERS 拦掉")
        return 1
    print("OK 索引与片段均无讲师旁注 / 课件行")
    return 0


if __name__ == "__main__":
    sys.exit(main())
