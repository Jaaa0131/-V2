# -*- coding: utf-8 -*-
"""把 extracts/*.md 第四节的判断链挖成结构化库，并建 BM25 索引。

为什么要有这一层：案例库只有 14 条真实对话，情境一换就检索不到；但每篇提取稿
的第四节都有一批「她做了 X → 他做 Y → 因为 Z」的判断链，这才是能迁移的东西。
链库按「她的行为」检索，回答的是「这种情况该怎么处理」，不是「谁遇到过类似对话」。

用法：
  python chains.py --build                 # 重建 kb/chains.jsonl + kb/chain_index.json
  python chains.py --text "她说太累了改天吧" --top 5
  python chains.py --stats
"""
import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
EXTRACTS = BASE / "extracts"
CHAINS = BASE / "kb" / "chains.jsonl"
INDEX = BASE / "kb" / "chain_index.json"

H2 = re.compile(r"^##\s*([一二三四五六])、")
BULLET = re.compile(r"^[-*]\s+(.+)$")
# 触碰同意红线的判断链：它们的历史结论可能仍然「有效」，但动作不能照用。
# 检索时标出来，让调用方只取判断层（她的状态怎么读），不取动作层。
RISK_HINTS = [
    "顶回去", "不是拒绝", "直接推", "硬推", "不反抗", "半推半就", "LMR",
    "不用问", "直接上手", "先上车", "生米煮成熟饭", "制造偶遇", "灌酒",
]


def risky(text: str) -> bool:
    return any(w in text for w in RISK_HINTS)


CJK = re.compile(r"[\u4e00-\u9fff]+")
WORD = re.compile(r"[a-zA-Z]{2,}")

# 情境特征：字面 BM25 遇到「她答应了但只回两个字」这种短句会失手，
# 先认情境再排序。命中同一情境给固定加成，权重高于普通词面重叠。
SCENE_HINTS = {
    "拒绝": ["不行", "不要", "不方便", "改天", "不了", "算了", "太晚", "不想"],
    "邀约": ["出来", "见个面", "吃个饭", "喝一杯", "来接你", "楼下", "在哪", "几点", "空"],
    "冷淡": ["嗯", "哦", "随便", "再说吧", "在忙", "没空"],
    "试探": ["你是不是", "你到底", "你多大", "你有女朋友", "你对谁都", "身边那么多"],
    "主动": ["你在干嘛", "在吗", "睡了吗", "想你了", "主动"],
    "深夜": ["晚上", "半夜", "睡不着", "凌晨", "一点", "两点"],
    "暧昧": ["抱", "亲", "想你", "喜欢你", "想见你", "叫老公"],
    "自拍": ["照片", "自拍", "发图", "好看", "拍"],
    "情绪": ["没意思", "累", "难过", "烦", "哭", "情绪", "说不上来"],
}


def features(text: str):
    return sorted({name for name, words in SCENE_HINTS.items()
                   if any(w in text for w in words)})



def tokens(text: str):
    out = []
    for run in CJK.findall(text):
        if len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i:i + 2] for i in range(len(run) - 1))
    out.extend(w.lower() for w in WORD.findall(text))
    return out


def section_four(text: str) -> str:
    """取「## 四、讲师现场判断依据」那一节，直到下一个二级标题。"""
    lines = text.splitlines()
    out, on = [], False
    for ln in lines:
        m = H2.match(ln)
        if m:
            on = m.group(1) == "四"
            continue
        if on:
            out.append(ln)
    return "\n".join(out)


def split_chain(s: str):
    """拆成 (她的行为, 他的做法, 理由)。

    第五节里的写法基本是：她/他 出现在前半句，理由跟在「因为」后面。
    拆不出来就整条塞进 scene，action/reason 留空——宁缺不错配。
    """
    s = s.strip()
    reason = ""
    i = s.find("因为")
    if i > 0:
        reason = s[i + 2:].strip(" 。，")
        s = s[:i].strip()
    scene, action = s, ""
    j = s.find("他")
    if j > 0:
        scene, action = s[:j].strip(), s[j:].strip()
    return scene, action, reason


def build():
    rows = []
    for p in sorted(EXTRACTS.glob("*.md")):
        if p.name.startswith("_"):
            continue
        body = section_four(p.read_text(encoding="utf-8"))
        for ln in body.splitlines():
            m = BULLET.match(ln.strip())
            if not m:
                continue
            raw = m.group(1).strip()
            if len(raw) < 12 or "他" not in raw:
                continue
            scene, action, reason = split_chain(raw)
            rows.append({
                "id": f"ch-{len(rows) + 1:04d}",
                "src": p.stem,
                "scene": scene,
                "action": action,
                "reason": reason,
                "feat": features(scene + action + reason),
                "risk": risky(raw),
                "raw": raw,
            })
    CHAINS.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows),
                      encoding="utf-8")

    tf_list = [Counter(tokens(r["scene"] + r["action"] + r["reason"])) for r in rows]
    df = Counter()
    for tf in tf_list:
        df.update(tf.keys())
    postings = {}
    for i, tf in enumerate(tf_list):
        for tok, f in tf.items():
            postings.setdefault(tok, []).append([i, f])
    lens = [sum(tf.values()) for tf in tf_list]
    idx = {
        "meta": {"n_docs": len(rows), "avgdl": sum(lens) / max(1, len(rows)),
                 "k1": 1.5, "b": 0.75},
        "lengths": lens,
        "df": dict(df),
        "postings": postings,
    }
    INDEX.write_text(json.dumps(idx, ensure_ascii=False), encoding="utf-8")
    print(f"链库 {len(rows)} 条 / 平均 {idx['meta']['avgdl']:.0f} token / "
          f"{INDEX.stat().st_size / 1e6:.2f} MB")
    srcs = Counter(r["src"] for r in rows)
    print(f"来源 {len(srcs)} 份提取，最多 {srcs.most_common(3)}")
    return rows


def load_rows():
    return [json.loads(l) for l in CHAINS.read_text(encoding="utf-8").splitlines() if l.strip()]


def search(text: str, top: int = 5):
    rows = load_rows()
    idx = json.loads(INDEX.read_text(encoding="utf-8"))
    k1, b, avgdl = idx["meta"]["k1"], idx["meta"]["b"], idx["meta"]["avgdl"]
    N = idx["meta"]["n_docs"]
    lens = idx["lengths"]
    df = idx["df"]
    qtf = Counter(tokens(text))
    scores = [0.0] * N
    for tok, qf in qtf.items():
        plist = idx["postings"].get(tok)
        if not plist:
            continue
        idf = math.log(1 + (N - df[tok] + 0.5) / (df[tok] + 0.5))
        for di, tf in plist:
            denom = tf + k1 * (1 - b + b * lens[di] / avgdl)
            scores[di] += idf * (tf * (k1 + 1) / denom) * min(qf, 3) ** 0.5
    qfeat = set(features(text))
    if qfeat:
        for i, r in enumerate(rows):
            shared = qfeat & set(r.get("feat") or ())
            if shared:
                scores[i] += 4.0 * len(shared)
    order = sorted(range(N), key=lambda i: -scores[i])[:top]
    return [(rows[i], round(scores[i], 2)) for i in order if scores[i] > 0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--text", default="")
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--stats", action="store_true")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if a.build:
        build()
        return
    if a.stats:
        rows = load_rows()
        c = Counter(r["src"] for r in rows)
        print(f"共 {len(rows)} 条判断链，来自 {len(c)} 份提取")
        for src, n in c.most_common():
            print(f"  {n:2d}  {src}")
        return
    if not a.text:
        ap.print_help()
        return

    hits = search(a.text, a.top)
    if not hits:
        print("没有匹配的判断链（换她的具体行为描述）")
        return
    for r, score in hits:
        flag = "  ⚠ 与同意红线冲突：只取判断层，动作层不可照用" if r.get("risk") else ""
        print(f"\n## {r['id']}  {score}  源: {r['src']}{flag}")
        print(f"她：{r['scene']}")
        if r["action"]:
            print(f"他：{r['action']}")
        if r["reason"]:
            print(f"因为：{r['reason']}")


if __name__ == "__main__":
    main()
