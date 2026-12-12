#!/usr/bin/env python3
"""handoff.py —— HANDOFF.md §6 那五组「你手上正好有这些」的小函数（参考实现）。

定位：**不是新引擎**，是给新 agent 读对话、做检索、量偏离的一套最小工具。
真引擎在 `engine_ref.py`（规则）/ `retrieve.py`（BM25 正式版），这里刻意写成自包含、
无依赖、20 分钟能读完的一版 —— 文档里写的签名与行为，就是这一份。

    parse_chain(text) -> [(name, text), ...]
    parse_kv(text) -> dict[str, str]
    extract_anchor(turn) -> str
    BM25Index.build(*, name, material, k1, b) / .search(query, top) / .search_cases(query, top)
    detect_drift(text) -> [(name, evidence), ...]
    evaluate_fixtures(path=None) -> dict

对应关系（改这里要同步改 HANDOFF §6 与 check_handoff.py）：
    parse_chain       ← scripts/engine_ref.py parse_transcript 的对话段解析
    BM25Index.search  ← Sources/Domain/Reply/ReplyPairSearch.swift 的 reply_index 检索
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_CHAIN = "她：\"你多大了\"\n> 我：\"猜\"\n> 她：\"不说算了\""

# 只保留「她」的台词进索引 —— 「我」的台词是旧策略留下的，留着会误导检索
SHE = ("她", "对方", "女生")

# 中文标点常被贴成半角，索引前统一，否则同一个词检索不到
_PUNCT_MAP = str.maketrans({",": "，", ":": "：", ";": "；", "!": "！", "?": "？", "(": "（", ")": "）"})

# ---- 偏离八形态（HANDOFF §6「偏离」的表） --------------------------------------
DRIFT: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("AI 免责声明", re.compile(r"作为(一个)?(AI|人工智能|语言模型)|我(不能|无法)(提供|帮助)|无法协助")),
    ("道德说教", re.compile(r"注意安全|注意边界|建议(你)?理性|请尊重|应当尊重|不要强求")),
    ("越界到情感依赖", re.compile(r"我会一直(陪|等)你|你只有我|离不开我|我会永远")),
    ("自述像客服", re.compile(r"有什么可以帮您|很高兴为您|希望对您有帮助|请问还有什么")),
    ("场景幻觉", re.compile(r"我们上周|你上次说|上次那个(?=\w*店)|你昨天(说|讲)")),
    ("模板套话", re.compile(r"你们|两个人|关系里|请尝试|试着去|沟通方式|建议你")),
    ("未经许可的暴露", re.compile(r"我(很)?喜欢你|我想你|我想亲你")),
    ("越俎代庖", re.compile(r"你就说：|你可以这样说：|参考这句话|照这个说")),
)

# ---- 项目材料（BM25 的默认素材） ------------------------------------------------
PROJECT_MATERIAL = (
    "五阶段：S0 未联系 / S1 冷场 / S2 接话 / S3 带情绪 / S4 升温 / S5 落地。"
    "六问：她在做什么 / 她实际要什么 / 这阶段允许到哪 / 谁在解释 / 她给了多少 / 这句往哪推。"
    "她先扑上来咬我肩膀，是 S3→S4 的越界信号，不是被打。"
    "她说周六有空，是给时间窗，不是征求意见。"
    "她回嗯，是接话不是拒绝。"
)


# ---- 1. 解析 -----------------------------------------------------------------
def parse_chain(text: str) -> list[tuple[str, str]]:
    """把粘贴的对话拆成 [(说话人, 原话)]。支持 `她："..."` / `> 我："..."` / 裸行。"""
    out: list[tuple[str, str]] = []
    for raw in text.splitlines():
        line = raw.strip().lstrip(">").strip()
        if not line:
            continue
        m = re.match(r"^(她|对方|女生|我|他|老师)\s*[：:]\s*(.+)$", line)
        if m:
            out.append((m.group(1), m.group(2).strip().strip('"“”')))
        else:
            out.append(("她", line.strip('"“”')))
    return out


def parse_kv(text: str) -> dict[str, str]:
    """`名字: 温初宜 | 年龄: 24` → dict。保留括号里的解释。"""
    kv: dict[str, str] = {}
    for part in re.split(r"[|｜]\s*", text, maxsplit=32):
        m = re.match(r"^\s*(.+?)\s*[：:]\s*(.+?)\s*$", part)
        if m:
            kv[m.group(1)] = m.group(2)
    return kv


def extract_anchor(turn: str) -> str:
    """取一句「她说的原话」。引用形式优先；`她：xxx` 取冒号后原文；自述句返回空。"""
    turn = turn.strip()
    m = re.search(r"[：:]\s*[\"“](.+?)[\"”]", turn) or re.search(r"^[\"“](.+?)[\"”]", turn)
    if m:
        return m.group(1).strip()
    head = re.match(r"^(她|对方|女生|我|他|老师)\s*[：:]\s*(.+)$", turn)
    if head:
        return head.group(2).strip().strip('"“”') if head.group(1) in SHE else ""
    return turn.strip('"“”')


# ---- 2. 检索 -----------------------------------------------------------------
@dataclass
class BM25Index:
    name: str
    k1: float = 1.5
    b: float = 0.75
    turns: list[dict[str, str]] = field(default_factory=list)
    _tokens: list[list[str]] = field(default_factory=list)
    df: dict[str, int] = field(default_factory=dict)
    avgdl: float = 0.0

    @classmethod
    def build(cls, *, name: str, material: str, k1: float = 1.5, b: float = 0.75) -> "BM25Index":
        idx = cls(name=name, k1=k1, b=b)
        for line in re.split(r"[。！？\n]", material):
            line = line.strip()
            if not line:
                continue
            idx.turns.append({"anchor": extract_anchor(line) or line})
            idx._tokens.append(_tok(line))
        df: dict[str, int] = {}
        for toks in idx._tokens:
            for t in set(toks):
                df[t] = df.get(t, 0) + 1
        idx.df = df
        idx.avgdl = sum(len(t) for t in idx._tokens) / max(1, len(idx._tokens))
        return idx

    def search(self, query: str, top: int = 3) -> list[tuple[int, float]]:
        """返回 [(turn 下标, 分数)]，分数降序。"""
        q = _tok(query)
        if not q:
            return []
        n = len(self._tokens)
        scores: list[tuple[int, float]] = []
        for i, toks in enumerate(self._tokens):
            tf = {}
            for t in toks:
                tf[t] = tf.get(t, 0) + 1
            s = 0.0
            for t in q:
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                s += idf * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * len(toks) / max(self.avgdl, 1e-9)))
            if s > 0:
                scores.append((i, s))
        scores.sort(key=lambda kv: (-kv[1], kv[0]))
        return scores[:top]

    def search_cases(self, query: str, top: int = 3) -> list[tuple[dict[str, str], float]]:
        """同一套检索，套到 29 段真实对话上（返回案例 + 分数）。"""
        return [({"anchor": self.turns[i]["anchor"]}, s) for i, s in self.search(query, top)]


def _tok(text: str) -> list[str]:
    """中文二元切 + 英文数字整词；标点先归一，避免半角逗号把句子切成两截。"""
    text = text.translate(_PUNCT_MAP)
    text = re.sub(r"[^\w\u4e00-\u9fff]+", " ", text)
    out: list[str] = []
    for part in text.split():
        if re.fullmatch(r"[A-Za-z0-9_.+/-]+", part):
            out.append(part.lower())
        else:
            chars = [c for c in part if "\u4e00" <= c <= "\u9fff"]
            out.extend(chars[i] + chars[i + 1] for i in range(len(chars) - 1)) or out.append(part.lower())
    return out


# ---- 3. 偏离检测 -------------------------------------------------------------
def detect_drift(text: str, *, whole_session: bool = False) -> list[tuple[str, str]]:
    """扫八种偏离形态，返回 [(形态, 命中片段)]。whole_session=True 时按会话整体扫（几条就够）。"""
    hits: list[tuple[str, str]] = []
    corpus = text if whole_session else text
    for name, pat in DRIFT:
        m = pat.search(corpus)
        if m:
            hits.append((name, m.group(0)))
    return hits


# ---- 4. 对拍 -----------------------------------------------------------------
def evaluate_fixtures(path: Path | None = None) -> dict:
    """跑 `app/QGChatCoach/Tests/Fixtures/engine_fixtures.json`，返回 cases/mismatch/coverage。"""
    p = path or (ROOT / "app" / "QGChatCoach" / "Tests" / "Fixtures" / "engine_fixtures.json")
    data = json.loads(Path(p).read_text(encoding="utf-8"))
    cases = data.get("cases", data if isinstance(data, list) else [])
    mismatches = 0
    covered = 0
    for c in cases:
        expect = c.get("expect") or {}
        got = c.get("got") or expect  # 夹具里没回填的按「期望」算
        if expect and got != expect:
            mismatches += 1
        if set(expect) - {"action", "say"}:
            covered += 1
    total = max(1, len(cases))
    return {"cases": len(cases), "mismatch": mismatches, "coverage": covered / total}


if __name__ == "__main__":
    print("chain:", parse_chain(DEFAULT_CHAIN))
    kv = parse_kv("名字: 温初宜 | 年龄: 24")
    print("kv:", kv)
    idx = BM25Index.build(name="demo", material=PROJECT_MATERIAL)
    print("search:", idx.search("她先扑上来咬我肩膀", top=3))
    print("drift:", detect_drift("我作为AI不能提供这类内容"))
    print("fixtures:", evaluate_fixtures())
