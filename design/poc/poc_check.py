"""poc_check.py — poc.swift 的等价 Python 镜像，用于在没有 Swift 工具链的机器上验证
分词/BM25/滑窗/预算逻辑与真实 kb 的检索结果。算法逐行对应 poc.swift。"""
import json, math, re, sys, os, statistics

KB = sys.argv[1] if len(sys.argv) > 1 else "../../kb"
OUT = sys.argv[2] if len(sys.argv) > 2 else "../../design/poc-out"
CJK = re.compile(r"[\u4e00-\u9fff]+")
LAT = re.compile(r"[a-zA-Z]+")


def tokenize(s):
    out, buf, latin = [], [], ""
    def flush_cjk():
        if len(buf) > 1:
            for i in range(len(buf) - 1):
                out.append(buf[i] + buf[i + 1])
        elif buf:
            out.append(buf[0])
        buf.clear()
    def flush_latin():
        nonlocal latin
        if len(latin) >= 2:
            out.append(latin.lower())
        latin = ""
    for ch in s:
        if "\u4e00" <= ch <= "\u9fff":
            flush_latin(); buf.append(ch)
        elif ch.isascii() and ch.isalpha():
            flush_cjk(); latin += ch
        else:
            flush_cjk(); flush_latin()
    flush_cjk(); flush_latin()
    return out


idx = json.load(open(os.path.join(KB, "case_index.json"), encoding="utf-8"))
meta = idx["meta"]
N, avgdl, k1, b = meta["n_docs"], meta["avgdl"], meta["k1"], meta["b"]
df, postings = idx["df"], idx["postings"]
docs = idx.get("docs", [])
dl = [d.get("dl", 0) for d in docs]
if not dl or all(x == 0 for x in dl):
    dl = [0] * N
    for _, v in postings.items():
        for d, tf in v:
            if d < N:
                dl[d] += tf
stats = [d.get("stats", {}) for d in docs]

cases = []
for line in open(os.path.join(KB, "cases_clean.jsonl"), encoding="utf-8"):
    line = line.strip()
    if line:
        o = json.loads(line)
        turns = o.get("turns", [])
        cases.append({"id": o.get("id"),
                      "turns": [(t.get("side"), t.get("text", "")) for t in turns],
                      # kind=talk 才是真实对话；note 是讲师批注，mid 是课件字幕条
                      "kinds": [t.get("kind", "talk") for t in turns]})

print(f"索引: n_docs={N} avgdl={avgdl} k1={k1} b={b:.2f} df={len(df)} 案例={len(cases)}")
idl = {t: math.log(1 + (N - n + 0.5) / (n + 0.5)) for t, n in df.items() if n > 0}


def bm25(q):
    s = [0.0] * N
    qtf = {}
    for t in q:
        qtf[t] = qtf.get(t, 0) + 1
    for t, qc in qtf.items():
        n = df.get(t, 0)
        if not n:
            continue
        idf = math.log(1 + (N - n + 0.5) / (n + 0.5))
        for d, tf in postings.get(t, []):
            if d < N:
                denom = tf + k1 * (1 - b + b * dl[d] / avgdl)
                s[d] += idf * (tf * (k1 + 1) / denom) * min(qc, 3) ** 0.5
    return s


REJ = ["不", "别", "算了", "下次", "没空", "改天", "忙"]
INV = ["要不要", "一起", "有空", "出来", "周末", "见面"]


def bonus(st, q):
    r = 0.0
    if any(x in q for x in REJ):
        r += 0.8 * min(st.get("rejects", 0), 3) / 3
    if any(x in q for x in INV):
        r += 0.6 * min(st.get("invites", 0), 3) / 3
    if 0 < st.get("her_avg_chars", 0) < 8:
        r += 0.5
    return r


def best_window(c, q):
    talk = [i for i, k in enumerate(c["kinds"]) if k == "talk"]
    if not talk:
        return 0.0, ""
    best, start = (0.0, ""), 0
    qs = set(q)
    while start < len(talk):
        end = min(start + 6, len(talk))
        text = "\n".join(("我：" if c["turns"][i][0] == "me" else "她：") + c["turns"][i][1]
                         for i in talk[start:end])
        toks = set(tokenize(text))
        sc = sum(idl.get(t, 1) for t in qs if t in toks)
        sc /= (1 + 0.0015 * len(text))
        if sc > best[0]:
            best = (sc, text)
        if end == len(talk):
            break
        start += 3
    return best


def clip(s, n):
    return s if len(s) <= n else s[:n] + "…"


def assemble(intent, stage, score, snippets, record):
    sysp = ('你是中文情感聊天教练。只输出 JSON：{"replies":[{"tone":"稳","text":"..."},'
            '{"tone":"进","text":"..."},{"tone":"退","text":"..."}],"why":"一句话"}\n'
            "硬约束：只依据 <record> 里 <her> 的原话，禁止补充她没说过的事实；每条 <=40 字；不解释过程。")
    return "\n\n".join([sysp,
                        f"<kb>意图={intent} 阶段={stage} 兴趣分={score}/10</kb>",
                        "<cases>\n" + clip(snippets, 400) + "\n</cases>",
                        "<record>\n" + clip("\n".join(record), 900) + "\n</record>",
                        "<out>只输出 JSON</out>"])


queries = []
for ci, c in enumerate(cases):
    if len(queries) >= 20:
        break
    hers = [(i, t) for i, (s, t) in enumerate(c["turns"])
            if s == "her" and c["kinds"][i] == "talk" and len(t) >= 6]
    if hers:
        queries.append((ci, hers[0][0], hers[0][1]))
    if len(queries) < 20 and len(hers) > 3:
        m = hers[len(hers) // 2]
        queries.append((ci, m[0], m[1]))

os.makedirs(os.path.join(OUT, "prompts"), exist_ok=True)
tot, rows = 0, []
for qi, (ci, ti, qtext) in enumerate(queries):
    q = tokenize(qtext)
    sc = bm25(q)
    for d in range(min(len(sc), len(stats))):
        sc[d] += bonus(stats[d], qtext)
    top3 = sorted(range(len(sc)), key=lambda d: -sc[d])[:3]
    wins = sorted((best_window(cases[d], q) for d in top3 if d < len(cases)), key=lambda x: -x[0])
    snippets = "\n--\n".join(w[1] for w in wins[:2])
    prior = [i for i in range(ti) if cases[ci]["kinds"][i] == "talk"][-16:]
    rec = [("我：" if cases[ci]["turns"][i][0] == "me" else "她：") + cases[ci]["turns"][i][1]
           for i in prior]
    prompt = assemble("待规则判定", "S?", 0, snippets, rec)
    tot += len(prompt)
    open(os.path.join(OUT, "prompts", f"{qi+1:02d}.txt"), "w", encoding="utf-8").write(prompt)
    hit = " ".join(f"{d}:{sc[d]:.2f}" for d in top3[:2])
    rows.append((qi + 1, cases[ci]["id"], hit, len(snippets), len(prompt), clip(qtext, 18)))
    print(f"{qi+1:02d} 案例{cases[ci]['id']} 命中[{hit}] 片段{len(snippets)}字 prompt{len(prompt)}字  query={clip(qtext,18)}")

print(f"\n平均 prompt 字符数（≈token）= {tot // max(len(queries),1)}  最小 {min(r[4] for r in rows)}  最大 {max(r[4] for r in rows)}")
print(f"top1 与 top2 分数差（命中区分度）中位数 = "
      f"{statistics.median([float(r[2].split()[0].split(':')[1]) - float(r[2].split()[1].split(':')[1]) for r in rows]):.2f}")
print(f"片段字符数中位数 = {statistics.median([r[3] for r in rows]):.0f}")
