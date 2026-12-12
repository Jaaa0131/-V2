# -*- coding: utf-8 -*-
"""句级检索：她这一句 → 历史上最像的三次，以及「当时他接住了她的哪些词」。

索引在 kb/reply_index.json（build_reply_pairs.py 产出，244 对）。索引很小 —— 244 对、
701 个 token —— 所以每次启动整份读进内存，不做缓存文件，也不做增量。

打分是 BM25 + 四个经验项，每个都有原因：
- 同 intent ×1.5 / 同 band ×1.2：intent 决定「接什么」，band 决定「接多重」，
  这两项错了，检索回来的句子句式像但打法不对。
- density 折扣 (0.7+0.6*density)：一段聊天里她说话占比越低，检索到的「她那一句」
  越可能是拼图错位（OCR 两侧都判成 her），可信度打折。
- 长回复 ×0.8、带问号 ×0.85：长回复当示范会把模型带成话痨；带问号的示范会把
  三条回复全变成提问 —— 这两个是 eval 里踩过的具体病，不是审美。
- 与她高度重合的回复 ×0.5：那是复读，当示范等于教复读。

CLI:
  python scripts/retrieve_pairs.py --text "她：今天加班到十点"        # 看检索
  python scripts/retrieve_pairs.py --text "..." --anchors            # 看抓手
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_index as BI  # noqa: E402
from build_reply_pairs import STOP_GRAMS, FUNC_CHARS, CJK_RUN  # noqa: E402

INDEX = ROOT / "kb" / "reply_index.json"
VOID = set("的了呢吗吧啊嗯哦哈呀嘛")

# 合并成词后贴在词头/词尾的虚字：『我到家了』→『到家』，『在干嘛』→『干嘛』
LEAD_VOID = set("我你他她它是在就都也还很太不没这那有要把被给对说起来去个着过")
TRAIL_VOID = set("的了呢吗吧啊嗯哦哈呀嘛着我你在")
# 时间/程度泛词：出现在她的话里，但落到回复里等于没说
GENERIC = {"今天", "明天", "昨天", "现在", "晚上", "早上", "刚刚", "刚才", "一下", "有点",
           "真的", "还是", "就是", "所以", "因为", "可以", "然后", "自己", "时候", "东西",
           "事情", "感觉", "觉得", "知道", "可能", "应该", "需要", "比较", "特别", "其实"}
MAX_WORD = 6
_CACHE: dict = {}


def load(path: Path = INDEX) -> dict:
    key = str(path)
    if key not in _CACHE:
        if not path.exists():
            raise SystemExit("缺 %s —— 先跑 scripts/build_reply_pairs.py" % path)
        idx = json.loads(path.read_text(encoding="utf-8"))
        idx["_dl"] = [sum(1 for _ in BI.tokens(d["her"])) for d in idx["docs"]]
        _CACHE[key] = idx
    return _CACHE[key]


def _jaccard(a: str, b: str) -> float:
    sa, sb = set(BI.tokens(a)), set(BI.tokens(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def search(text: str, k: int = 3, intent: str | None = None,
           band: str | None = None, idx: dict | None = None) -> list[dict]:
    idx = idx or load()
    docs, postings = idx["docs"], idx["postings"]
    df, meta, dls = idx["df"], idx["meta"], idx["_dl"]
    n, avgdl, k1, b = meta["n_docs"], meta["avgdl"], meta["k1"], meta["b"]
    q = [t for t in BI.tokens(text) if t in postings]
    if not q:
        return []

    scores: dict[int, float] = {}
    for tok in set(q):
        dfi = df.get(tok, 0)
        idf = math.log(1 + (n - dfi + 0.5) / (dfi + 0.5))
        for i, tf in postings[tok]:
            norm = 1 - b + b * dls[i] / max(1.0, avgdl)
            scores[i] = scores.get(i, 0.0) + idf * tf * (k1 + 1) / (tf + k1 * norm)

    out = []
    for i, s in scores.items():
        d = docs[i]
        if intent and d["intent"] == intent:
            s *= 1.5
        if band and d["band"] == band:
            s *= 1.2
        s *= 0.7 + 0.6 * float(d.get("density") or 0.5)
        if d["len"] > 25:
            s *= 0.8
        if "？" in d["reply"] or "?" in d["reply"]:
            s *= 0.85
        if _jaccard(text, d["reply"]) >= 0.6:
            s *= 0.5
        out.append({"her": d["her"], "reply": d["reply"], "score": round(s, 3),
                    "intent": d["intent"], "band": d["band"],
                    "case": d["case"], "turn": d["turn"]})
    out.sort(key=lambda x: -x["score"])
    return out[:k]


# 纯虚字：只用来判「合并残渣」。上/下/想/要/会/能/说/对/给 不算 —— 它们是正经词的一部分（上班、不想）
PURE_VOID = set("的了呢吗吧啊嗯哦哈呀嘛么是在有就都也还很太没这那个着过把被你和我他她它咱谁您")


def _content_ratio(w: str) -> float:
    """实字占比。『得像个』『在干』这种合并残渣实字不到一半，直接判废。"""
    return sum(1 for ch in w if ch not in PURE_VOID) / max(1, len(w))


def _clean(w: str) -> str:
    while len(w) > 2 and w[0] in LEAD_VOID:
        w = w[1:]
    while len(w) > 2 and w[-1] in TRAIL_VOID:
        w = w[:-1]
    return w


def _merge(run: str, keep_at: set[int]) -> list[str]:
    """相邻保留的 bigram 合并成词：『加班』+『班到』→『加班到』。"""
    words, i = [], 0
    while i < len(run) - 1:
        if i in keep_at:
            j = i
            while j + 1 < len(run) - 1 and (j + 1) in keep_at:
                j += 1
            w = _clean(run[i:j + 2])
            if len(w) >= 2 and not set(w) <= FUNC_CHARS:
                words.append(w)
            i = j + 1
        else:
            i += 1
    return words


def anchors(text: str, k: int = 3, hits: list[dict] | None = None,
            idx: dict | None = None) -> dict:
    """抽出「她这句里的实词」，按两种证据排序。

    证据一：检索回来的相似局面里，他的回复真的接住了这个词（pickup）——
             这是「历史上管用」的实证。
    证据二：这个词在本语料里有多罕见（idf）—— 越罕见越具体。
    两个都强 → 排前面。措辞只用她的原词，模型照搬也不算抄。
    """
    idx = idx or load()
    adf = idx.get("anchor_df", {})
    known = adf.keys() | idx.get("df", {}).keys()
    n = idx["meta"].get("anchor_corpus_docs") or 1

    words: list[str] = []
    for run in CJK_RUN.findall(text or ""):
        keep_local = {i for i in range(len(run) - 1)
                      if run[i:i + 2] in known
                      and run[i:i + 2] not in STOP_GRAMS
                      and not (set(run[i:i + 2]) & VOID)}
        words.extend(_merge(run, keep_local))

    pickup: dict[str, int] = {}
    for h in (hits or [])[:3]:
        for w in words:
            if w in h["reply"]:
                pickup[w] = pickup.get(w, 0) + 1

    def idf_of(w: str) -> float:
        d = adf.get(w)
        if d is None:
            d = sum(adf.get(w[i:i + 2], 0) for i in range(len(w) - 1)) or 1
        return math.log(1 + n / (d + 1))

    min_idf = math.log(1 + n / 60)   # 出现超过语料 1/60 的词不算「具体细节」
    words = [w for w in words
             if 2 <= len(w) <= MAX_WORD and w not in GENERIC
             and w[0] not in LEAD_VOID and _content_ratio(w) >= 0.8
             and idf_of(w) >= min_idf]
    scored = sorted(words, key=lambda w: (-pickup.get(w, 0), -idf_of(w)))
    kept: list[str] = []
    for w in scored:
        if len(w) < 2 or any(w in x or x in w for x in kept):
            continue
        kept.append(w)
        if len(kept) >= k:
            break
    return {"words": kept,
            "pickup": {w: pickup[w] for w in kept if w in pickup},
            "n_candidates": len(words)}


def pickup_of(her: str, reply: str, k: int = 2) -> list[str]:
    """他这句从她原话里接住了哪些词。只取她说过、他又用到的 —— 这是「接得住」的实证。"""
    grams = [g for g in BI.tokens(her)
             if CJK_RUN.match(g) and g in reply and g not in STOP_GRAMS and not (set(g) & VOID)]
    out: list[str] = []
    for g in sorted(set(grams), key=lambda x: -len(x)):
        if not any(g in o for o in out):
            out.append(g)
    return out[:k]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", required=True)
    ap.add_argument("-k", type=int, default=3)
    ap.add_argument("--intent", default=None)
    ap.add_argument("--band", default=None)
    ap.add_argument("--anchors", action="store_true")
    a = ap.parse_args()
    t = a.text.replace("她：", "").replace("我：", "").strip()
    hits = search(t, a.k, a.intent, a.band)
    for i, h in enumerate(hits, 1):
        print("%d. %.2f [%s/%s] 她：%s → 我：%s  (%s#t%d)"
              % (i, h["score"], h["intent"], h["band"], h["her"], h["reply"], h["case"], h["turn"]))
    if a.anchors:
        print("锚：", anchors(t, a.k, hits))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
