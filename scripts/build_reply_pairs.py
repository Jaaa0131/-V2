# -*- coding: utf-8 -*-
"""建「她一句 → 他的下一句」配对库 + BM25 索引。

为什么单独建一个库，而不是复用 case_index：
case_index 索引的是整段对话（给「找相似局面」用），粒度太粗 —— 检索回来的是
一整段 500 轮聊天，模型没法从中看出「这一句该怎么接」。这里要的是**句级示范**：
她说了什么 → 他紧接着怎么接。粒度对了，才能既当检索语料，又当抓手抽取的语料。

三条硬过滤（都来自实测踩过的坑）：
1. 只收真实聊天案例。29 段里只有 14 段 source 含「实战案例」，其余是课件幻灯片的
   OCR，行是知识点不是对话 —— 混进来模型会把讲师批注当「他说过的话」。
2. 只收相邻 her→me 且 kind=talk。OCR 长截图里 side 靠 x 坐标判，讲师批注
   （「对方进了框架」「建立自己的奖品性」）坐标落在两侧，kind=note 才排得掉。
3. bigram 支持度 ≥ 0.75。OCR 会把字认错（「这就星异性相限么」「温至前气不做作」），
   错字造出的 bigram 只在原地出现一次 —— 在 29 段语料里 df=1 的二元组就是这种噪声。

产物：
  kb/reply_pairs.jsonl   每行一对（她 / 他 / 意图 / 阶段 / 支持度）
  kb/reply_index.json    BM25 倒排（对她的那句建索引）+ 抓手抽取用的 corpus df

用法：
  python scripts/build_reply_pairs.py --stats          # 漏斗 + 抽样
  python scripts/build_reply_pairs.py --review 40      # 导人工抽检稿到 local/_pairs_review.md
  python scripts/build_reply_pairs.py --check          # 索引是否与 jsonl 同步（status.py 用）
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import build_index as BI  # noqa: E402
import engine_ref as E  # noqa: E402

KB = ROOT / "kb"
CASES = KB / "cases_clean.jsonl"
PAIRS = KB / "reply_pairs.jsonl"
INDEX = KB / "reply_index.json"

CJK_CH = re.compile(r"[\u4e00-\u9fff]")
CJK_RUN = re.compile(r"[\u4e00-\u9fff]+")

# 讲师批注 / 课件词 / 数字串 / 长英文：出现在真实对话里就是 OCR 把讲义行认成了对话
BAD = re.compile(
    r"(对方|框架|奖品|IOD|iod|DHV|dhv|属性|窗口|兴趣指标|服从|推拉|诱惑|禁术|"
    r"测试|话术|节奏|需求感|打压|废物|废物测试|案例|课时|学员|聊天记录|"
    r"微信（|\(\d+\)|\d{4,}|[A-Z]{4,})"
)

# 虚词二元组：既是检索噪声，也是抓手抽取要剔掉的那批
STOP_GRAMS = {
    "什么", "怎么", "这个", "那个", "我们", "你们", "他们", "可以", "就是", "不是",
    "没有", "一个", "自己", "时候", "现在", "知道", "觉得", "还是", "已经", "因为",
    "所以", "但是", "如果", "然后", "这样", "那样", "这么", "那么", "一点", "真的",
    "我不", "你不", "我是", "你是", "了吗", "的吧", "的话", "不是", "有点", "其实",
}

FUNC_CHARS = set("的了呢吗吧啊嗯哦哈呀嘛我你他她它是在有就都也还很太不没这那个着过把被给让对说会能要想去来上下")

LEN_HER = (2, 30)
LEN_REPLY = (4, 35)
SUPPORT_MIN = 0.75
JACCARD_DUP = 0.85


def cjk_len(s: str) -> int:
    return len(CJK_CH.findall(s or ""))


def load_cases() -> list[dict]:
    return [json.loads(line) for line in CASES.read_text(encoding="utf-8").splitlines() if line.strip()]


def support_of(text: str, df: dict, n_docs: int) -> float:
    """这段文字里「出现过不止一次」的 bigram 占比。专杀 OCR 造字。"""
    grams = [g for g in BI.tokens(text) if CJK_RUN.match(g)]
    if not grams:
        return 0.0
    hit = sum(1 for g in grams if df.get(g, 0) >= 2)
    return round(hit / len(grams), 3)


def jaccard(a: str, b: str) -> float:
    sa, sb = set(a), set(b)
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def build(cases: list[dict]) -> tuple[list[dict], dict]:
    # ── corpus df：只用 kind=talk 的对话行，避免讲义段落把虚词抬成高频词
    df: Counter = Counter()
    n_docs = 0
    for c in cases:
        for t in c.get("turns", []):
            if t.get("kind", "talk") != "talk":
                continue
            txt = t.get("text") or ""
            if not txt.strip():
                continue
            n_docs += 1
            df.update(set(BI.tokens(txt)))

    funnel = Counter()
    drops: dict[str, list] = {}

    def drop(reason: str, her: str = "", rep: str = "") -> None:
        """计数 + 留样。留样是为了调阈值时能眼睛看，而不是盯着数字猜。"""
        funnel[reason] += 1
        bucket = drops.setdefault(reason, [])
        if len(bucket) < 40:
            bucket.append([her, rep])

    pairs: list[dict] = []
    seen_pairs: set[tuple[str, str]] = set()
    replies: list[str] = []

    for c in cases:
        cid = c.get("id", "")
        density = BI.stats_of(c)["density"]
        if BI.case_kind(c.get("source", "")) != "chat":
            funnel["skip_slide_case"] += 1
            continue
        turns = c.get("turns", [])
        for i in range(1, len(turns)):
            a, b = turns[i - 1], turns[i]
            if a.get("side") != "her" or b.get("side") != "me":
                continue
            if a.get("kind", "talk") != "talk" or b.get("kind", "talk") != "talk":
                continue
            funnel["adjacent"] += 1
            her = (a.get("text") or "").strip()
            rep = (b.get("text") or "").strip()
            if not (LEN_HER[0] <= cjk_len(her) <= LEN_HER[1]):
                drop("drop_her_len", her, rep)
                continue
            if not (LEN_REPLY[0] <= cjk_len(rep) <= LEN_REPLY[1]):
                drop("drop_reply_len", her, rep)
                continue
            if BAD.search(her) or BAD.search(rep):
                drop("drop_lecture", her, rep)
                continue
            sup = support_of(her + rep, df, n_docs)
            if sup < SUPPORT_MIN:
                drop("drop_ocr", her, rep)
                continue
            if (her, rep) in seen_pairs:
                drop("drop_dup_exact", her, rep)
                continue
            if any(jaccard(rep, prev) >= JACCARD_DUP for prev in replies[-400:]):
                drop("drop_dup_near", her, rep)
                continue
            if re.search(r"[?？]", rep):
                funnel["note_question_reply"] += 1

            try:
                r = E.analyze(her)
                it = r["intents"][0] if r["intents"] else None
                intent = it["code"] if it and it.get("via") != "fallback" else "NEUTRAL_TALK"
                band = r["score"]["band"]
                stage = r["stage"]["id"]
            except Exception:
                intent, band, stage = "NEUTRAL_TALK", "中", "S3"

            seen_pairs.add((her, rep))
            replies.append(rep)
            pairs.append({
                "id": "rp-%04d" % (len(pairs) + 1),
                "her": her, "reply": rep,
                "case": cid, "turn": i,
                "intent": intent, "band": band, "stage": stage,
                "len": cjk_len(rep), "support": sup,
                "density": density,
            })
            funnel["kept"] += 1

    anchor_df = {k: v for k, v in df.items() if v >= 2 and k not in STOP_GRAMS}
    meta = {
        "n_docs": n_docs,
        "anchor_df_docs": n_docs,
        "funnel": dict(funnel),
        "filters": {
            "len_her": list(LEN_HER), "len_reply": list(LEN_REPLY),
            "support_min": SUPPORT_MIN, "jaccard_dup": JACCARD_DUP,
        },
    }
    return pairs, {"meta": meta, "anchor_df": anchor_df, "drops": drops}


def build_index(pairs: list[dict], anchor_df: dict, n_docs: int) -> dict:
    tfs = [Counter(BI.tokens(p["her"])) for p in pairs]
    postings: dict[str, list[list[int]]] = {}
    df: Counter = Counter()
    for i, tf in enumerate(tfs):
        for tok, f in tf.items():
            postings.setdefault(tok, []).append([i, f])
            df[tok] += 1
    lengths = [sum(tf.values()) for tf in tfs]
    avgdl = sum(lengths) / max(1, len(pairs))
    return {
        "meta": {
            "n_docs": len(pairs),
            "avgdl": round(avgdl, 1),
            "k1": 1.5,
            "b": 0.75,
            "ngram": "cjk-bigram",
            "built_at": datetime.now().isoformat(timespec="seconds"),
            "pairs_sha": sha_of(PAIRS),
            "anchor_corpus_docs": n_docs,
        },
        "docs": [{k: p[k] for k in ("id", "her", "reply", "intent", "band", "stage",
                                    "case", "turn", "len", "support", "density")} for p in pairs],
        "df": dict(df),
        "postings": postings,
        "anchor_df": anchor_df,
    }


def sha_of(p: Path) -> str:
    if not p.exists():
        return ""
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def write(pairs: list[dict], payload: dict, idx: dict) -> None:
    PAIRS.write_text("".join(json.dumps(p, ensure_ascii=False) + "\n" for p in pairs),
                     encoding="utf-8", newline="\n")
    INDEX.write_text(json.dumps(idx, ensure_ascii=False, separators=(",", ":")),
                     encoding="utf-8", newline="\n")


def review(pairs: list[dict], n: int) -> Path:
    """人工抽检稿：按意图分层抽样，眼睛扫一遍再决定要不要信这份语料。"""
    by: dict[str, list[dict]] = {}
    for p in pairs:
        by.setdefault(p["intent"], []).append(p)
    picked, i = [], 0
    while len(picked) < n:
        added = False
        for code in sorted(by):
            if i < len(by[code]) and len(picked) < n:
                picked.append(by[code][i])
                added = True
        if not added:
            break
        i += 1
    lines = ["# 配对库人工抽检（%d 条 / 共 %d）" % (len(picked), len(pairs)), ""]
    for p in picked:
        lines.append("- `%s` %s｜她：%s → 我：%s ｜sup %.2f" % (p["id"], p["intent"], p["her"], p["reply"], p["support"]))
    out = ROOT / "local" / "_pairs_review.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--review", type=int, default=0)
    ap.add_argument("--samples", type=int, default=0, help="每个丢弃原因打印几例")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    if a.check:
        if not INDEX.exists() or not PAIRS.exists():
            print("未建：reply_pairs.jsonl / reply_index.json 缺")
            return 2
        idx = json.loads(INDEX.read_text(encoding="utf-8"))
        fresh, cur = idx["meta"].get("pairs_sha"), sha_of(PAIRS)
        print("配对库 %d 条｜索引 %d 条｜pairs_sha %s %s"
              % (sum(1 for _ in PAIRS.open(encoding="utf-8")), idx["meta"]["n_docs"], cur,
                 "一致" if fresh == cur else "不一致（重跑 build_reply_pairs.py）"))
        return 0 if fresh == cur else 1

    cases = load_cases()
    pairs, side = build(cases)
    idx = build_index(pairs, side["anchor_df"], side["meta"]["n_docs"])
    write(pairs, side, idx)

    f = side["meta"]["funnel"]
    print("漏斗：")
    for k in ("adjacent", "drop_her_len", "drop_reply_len", "drop_lecture", "drop_ocr",
              "drop_dup_exact", "drop_dup_near", "kept"):
        print("  %-16s %5d" % (k, f.get(k, 0)))
    print("  注：skip_slide_case %d" % f.get("skip_slide_case", 0))
    print("保留 %d 对｜索引 %d 对｜token %d｜anchor_df %d"
          % (len(pairs), idx["meta"]["n_docs"], len(idx["postings"]), len(idx["anchor_df"])))
    if len(pairs) < 250:
        print("⚠ 保留数 < 250 —— 按计划只上 anchors 模式，pairs 模式作废")

    if a.stats:
        intents = Counter(p["intent"] for p in pairs)
        print("\n意图分布：", " ".join("%s:%d" % kv for kv in intents.most_common(12)))
        print("\n抽样 20 条：")
        step = max(1, len(pairs) // 20)
        for p in pairs[::step][:20]:
            print("  [%s] 她：%s → 我：%s" % (p["intent"], p["her"], p["reply"]))
    if a.samples:
        for reason in ("drop_ocr", "drop_reply_len", "drop_her_len", "drop_lecture"):
            rows = side["drops"].get(reason, [])
            if not rows:
                continue
            print("\n[%s] 共 %d 例，看 %d：" % (reason, f.get(reason, 0), min(a.samples, len(rows))))
            for her, rep in rows[:a.samples]:
                print("   她：%s → 我：%s" % (her, rep))
    if a.review:
        print("抽检稿 →", review(pairs, a.review))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
