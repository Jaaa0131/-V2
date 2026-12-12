# -*- coding: utf-8 -*-
"""案例检索器（BM25 + 情境特征加权），供 chat-reply-coach skill 调用。

用法：
  python retrieve.py --text "她回我的原话，可多行" [--top 3]      # 找相似案例
  python retrieve.py --case case-003 [--turns 40]               # 打印某个案例的对话
  python retrieve.py --stats                                    # 全部案例的情境统计表
"""
import argparse
import json
import math
import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
INDEX = BASE / "kb" / "case_index.json"
CASES = BASE / "kb" / "cases_clean.jsonl"

CJK = re.compile(r"[\u4e00-\u9fff]+")
WORD = re.compile(r"[a-zA-Z]{2,}")

# 情境特征词 → 命中时给该案例加的分数（体现"结构相似"而非"词面相似"）
FEATURE_HINTS = {
    "拒绝": ["不行", "不要", "不方便", "改天", "不了", "算了", "太晚"],
    "邀约": ["出来", "见个面", "吃个饭", "喝一杯", "来接你", "楼下"],
    "冷淡": ["嗯", "哦", "好", "随便", "再说吧"],
    "试探": ["你是不是", "你到底", "你多大", "你有女朋友", "你对谁都"],
    "主动": ["你在干嘛", "在吗", "睡了吗", "想你了"],
    "深夜": ["晚上", "半夜", "睡不着", "几点", "凌晨"],
    "暧昧": ["抱", "亲", "想你", "喜欢你", "想见你"],
}


def tokens(text: str):
    out = []
    for run in CJK.findall(text):
        if len(run) == 1:
            out.append(run)
        else:
            out.extend(run[i:i + 2] for i in range(len(run) - 1))
    out.extend(w.lower() for w in WORD.findall(text))
    return out


class Index:
    def __init__(self, path: Path = INDEX):
        d = json.loads(path.read_text(encoding="utf-8"))
        self.meta = d["meta"]
        self.docs = d["docs"]
        self.df = d["df"]
        self.postings = d["postings"]
        self.N = self.meta["n_docs"]
        self.avgdl = self.meta["avgdl"]
        self.k1 = self.meta["k1"]
        self.b = self.meta["b"]

    def search(self, text: str, top: int = 3, kinds=("chat",)):
        q = tokens(text)
        if not q:
            return []
        qtf = {}
        for t in q:
            qtf[t] = qtf.get(t, 0) + 1

        scores = [0.0] * self.N
        for tok, qf in qtf.items():
            plist = self.postings.get(tok)
            if not plist:
                continue
            n_t = self.df[tok]
            idf = math.log(1 + (self.N - n_t + 0.5) / (n_t + 0.5))
            for di, tf in plist:
                dl = self.docs[di]["length"]
                denom = tf + self.k1 * (1 - self.b + self.b * dl / self.avgdl)
                scores[di] += idf * (tf * (self.k1 + 1) / denom) * min(qf, 3) ** 0.5

        # 特征加权：结构相似加分
        for feat, words in FEATURE_HINTS.items():
            if any(w in text for w in words):
                for i, doc in enumerate(self.docs):
                    s = json.dumps(doc["stats"], ensure_ascii=False)
                    if feat == "拒绝" and doc["stats"]["rejects"] > 0:
                        scores[i] += 0.8
                    elif feat == "邀约" and doc["stats"]["invites"] > 0:
                        scores[i] += 0.6
                    elif feat == "冷淡" and doc["stats"]["her_avg_chars"] < 6:
                        scores[i] += 0.5
                    elif feat == "主动" and doc["stats"]["first_side"] == "her":
                        scores[i] += 0.5
                    elif feat == "暧昧" and "喜欢" in s:
                        scores[i] += 0.3

        # 只留真实聊天案例（kinds 默认 ("chat",)）。课件截图是知识点不是对话，
        # 混进来会被当成「她说过的话」。
        for i, doc in enumerate(self.docs):
            if kinds and doc.get("kind", "chat") not in kinds:
                scores[i] = 0.0

        # 对话密度折扣：课件字幕多的案例（density < 0.5）里混着台本，检索价值低，
        # 按密度打折，避免台本案例靠词面命中挤掉真实对话案例。
        for i, doc in enumerate(self.docs):
            scores[i] *= 0.7 + 0.6 * doc["stats"].get("density", 0.6)

        order = sorted(range(self.N), key=lambda i: -scores[i])[:top]
        return [(self.docs[i], round(scores[i], 2)) for i in order if scores[i] > 0]

def load_case(cid: str) -> dict | None:
    for line in CASES.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        if c.get("id") == cid:
            return c
    return None


def fmt_case(c: dict, limit: int | None = None, with_mid: bool = False) -> str:
    turns = c.get("turns", [])
    # 默认只打真实对话两侧，且只打 kind=talk。两类非对话都会毁掉上下文：
    #   mid —— 长截图里夹的课件字幕条，打进上下文会被模型当成"她说过的话"照抄；
    #   note —— 讲师批注（「有窗口」「对方进了框架」），坐标落在 her/me 区，
    #           只按 side 过滤会漏过去（spec §10.3）。加 --with-mid 才放开。
    if not with_mid:
        turns = [t for t in turns
                 if t.get("side") in ("me", "her") and t.get("kind", "talk") == "talk"]
    if limit:
        head = turns[: limit // 2]
        tail = turns[-limit // 2:]
        body = head + [{"side": "…", "text": f"（省略 {len(turns) - limit} 轮）"}] + tail
    else:
        body = turns
    name = {"me": "我", "her": "她", "mid": "课件"}.get
    return "\n".join(f"{name(t.get('side'), t.get('side'))}: {t.get('text','')}" for t in body)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", default="")
    ap.add_argument("--case", default="")
    ap.add_argument("--stats", action="store_true")
    ap.add_argument("--top", type=int, default=3)
    ap.add_argument("--turns", type=int, default=0)
    ap.add_argument("--all", action="store_true", help="也检索课件截图（默认只检索真实聊天）")
    ap.add_argument("--with-mid", action="store_true", help="打印时带上课件字幕行")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

    if a.stats:
        idx = Index()
        print(f"{'id':10s} {'轮次':>5s} {'她/我':>8s} {'她均字':>6s} {'她问':>4s} {'拒':>2s} {'约':>2s} 模块")
        for d in idx.docs:
            s = d["stats"]
            print(f"{d['id']:10s} {s['n_turns']:>5d} {s['her_turns']:>3d}/{s['me_turns']:<3d} "
                  f"{s['her_avg_chars']:>6.1f} {s['her_questions']:>4d} {s['rejects']:>2d} {s['invites']:>2d} "
                  f"{d['module'][:24]}")
        return

    if a.case:
        c = load_case(a.case)
        if not c:
            print(f"没找到 {a.case}")
            return
        print(f"# {c['id']}  {c['source']}")
        print(f"# {c.get('n_turns')} 轮 / 我 {c.get('n_me')} / 她 {c.get('n_her')}")
        print(fmt_case(c, a.turns or None))
        return

    if not a.text:
        ap.print_help()
        return

    kinds = ("chat", "slide") if a.all else ("chat",)
    hits = Index().search(a.text, a.top, kinds)
    if not hits:
        print("无相似案例（换更具体的行为描述：她说了什么、隔多久、你有没有邀约）")
        return
    for d, score in hits:
        s = d["stats"]
        print(f"\n## {d['id']}  相似度 {score}  [{d.get('kind', 'chat')}]")
        print(f"来源: {d['source']}")
        print(f"情境: {s['n_turns']} 轮 / 她 {s['her_turns']} 条 均 {s['her_avg_chars']} 字 / "
              f"她提问 {s['her_questions']} 次 / 拒绝词 {s['rejects']} / 邀约 {s['invites']} / "
              f"首句来自{'她' if s['first_side'] == 'her' else '我'} / 对话密度 {s.get('density', '')}")
        print(f"她最后一句: {s['her_last']}")
        c = load_case(d["id"])
        if c:
            print("对话片段（前 10 轮）:")
            print(fmt_case(c, 20, a.with_mid))


if __name__ == "__main__":
    main()
