"""demo_report.py — 在终端里跑出一份「App 结果页」，不用 iPhone、不用模型。

存在的理由：本机没有 Xcode，Swift 那侧编不起来；但大王要能看见产品长什么样。
这个脚本走的是和 App 完全同一套规则 —— engine_ref 的六段管线 + App 那份 talk-only
检索索引 + rules.json 的标准台词（也就是 MockEngine 的行为）。把它打印出来，
就是 App 在「没装模型」时的真实输出。

    python scripts/demo_report.py --text "她：最近好累" --text "我对：那周末出来走走？"
    python scripts/demo_report.py --file tmp_chat.txt --hour 23
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))

import engine_ref as E          # noqa: E402
import retrieve as R            # noqa: E402

APP_KB = BASE / "app" / "QGChatCoach" / "Resources" / "kb"
RULES = APP_KB / "rules.json"


def load_rules() -> dict:
    return json.loads(RULES.read_text(encoding="utf-8"))


def app_index() -> R.Index:
    """用 App 内置的那份索引，不是 kb/case_index.json —— 后者含课件文档，
    混进片段会让报告里冒出「她」没说过的话。"""
    return R.Index(APP_KB / "case_index.json")


TONES = ["稳", "进", "退"]
# 策略里这几类词是「动作」不是「台词」：它的正确执行方式是不发或降频，
# 硬凑成一句可发的话就变成编台词 —— 而台词必须能溯源到课程原句。
HOLD_KEYS = ("降频", "不再输出", "退一级", "停止提问", "不追加", "等她", "收着", "少发")

# 未分类时的三条：给方向，不给台词。
# 判定不明还硬套某类台词，是最典型的「用户照抄发出去结果很怪」的来源。
UNCLASSIFIED = [
    ("hold", "判定不明：这句没有可识别信号，先别套模板"),
    ("hold", "接一句中性陈述（说事实，不提问），看她往哪走"),
    ("hold", "不回，等她说下一句再判"),
]


def pick_replies(intent: dict | None, rules: dict, n: int = 3) -> list[tuple[str, str]]:
    """返回 [(kind, text)]，kind ∈ {"quote", "hold"}。

    台词只从 intent.lines 取 —— 那是可溯源到课程原句的。
    strategy 里的条目是打法指令（「用一句有信息量+有画面的陈述句接过去」），
    抄进可发文本里就成了让她直接发一句给人看的怪异话，所以一律归 hold。
    优先挑含 HOLD_KEYS 的那条，因为「降频/不再输出」本身就是正确的退法。
    永远返回 n 条 —— 没模型也要有可用输出。
    """
    out: list[tuple[str, str]] = []
    if intent:
        for s in (intent.get("lines") or []):
            out.append(("quote", s))
            if len(out) >= n:
                return out[:n]
    if intent and len(out) < n:
        acts = list(intent.get("strategy") or [])
        acts.sort(key=lambda s: 0 if any(k in s for k in HOLD_KEYS) else 1)
        for s in acts:
            out.append(("hold", s))
            if len(out) >= n:
                return out[:n]
    if len(out) < n:
        # 意图为空时**绝不能**借 COLD_BRIEF 的台词兜底。
        # 「你是不是对每个女生都这么说」被判未分类，再回一句
        # 「你这三个字把我一晚上的话都吞了」—— 文不对题，比不给更糟。
        out.extend(UNCLASSIFIED)
    return out[:n]


def render_like_app(rep: dict, hits: list, rules: dict) -> str:
    sc, st = rep["score"], rep["stage"]
    it = rep["intents"][0] if rep["intents"] else None
    w = 62
    line = "─" * w

    L = [line, "  聊天教练 · 规则引擎 + 案例检索（MockEngine 模式）", line, ""]

    # ① 她这句在说什么
    L.append("【她这句在说什么】")
    L.append(f"  「{rep['last_her']}」")
    if rep["unclassified"]:
        L.append("  没落在 20 类里 —— 交给模型兜底，分数不动")
    else:
        L.append(f"  {it['code']} · {it['name']}    （命中 {it['hits']} 个 pattern）")
        if it.get("her_state"):
            L.append(f"  她的状态：{it['her_state']}")
        if it.get("wants"):
            L.append(f"  她要的是：{it['wants']}")
    L.append("")

    # ② 现在的位置
    L.append("【现在的位置】")
    L.append(f"  兴趣分 {sc['raw']}/10（{sc['band']}）→ {sc['band_action']}")
    if sc["signals"]:
        L.append("  信号：" + "、".join(f"{s['key']}{s['weight']:+g}" for s in sc["signals"]))
    if sc["notes"]:
        L.append("  调整：" + "；".join(sc["notes"]))
    L.append(f"  阶段 {st['id']} {st['name']} —— {st['why']}")
    L.append(f"  目标：{st['goal']}")
    if st.get("actions"):
        L.append("  该做：" + "；".join(st["actions"][:3]))
    if st.get("advance_condition"):
        L.append(f"  推进条件：{st['advance_condition']}")
    L.append("")

    # ③ 三条回复
    L.append("【三条回复】")
    for t, (kind, s) in zip(TONES, pick_replies(it, rules)):
        L.append(f"  [{t}] {s}" if kind == "quote" else f"  [{t}] ▷ {s}（动作，不是台词）")
    L.append("")

    # ④ 别做
    L.append("【别做】")
    avoid = list(it.get("avoid") or []) if it else []
    for a in avoid[:3]:
        L.append(f"  × {a}")
    for f in rep["failures"]:
        L.append(f"  × {f['id']} {f['name']}：{f.get('consequence', '')}")
    if not avoid and not rep["failures"]:
        L.append("  × 没有触发失误模式（也没踩到已知的坑）")
    L.append("")

    # ⑤ 参考案例
    if hits:
        L.append("【检索到的真实案例（片段，供对照）】")
        for doc, score in hits:
            src = str(doc.get("source", "")).split("/")[-1][:30]
            L.append(f"  · {doc['id']}  相关度 {score}  {src}（{doc.get('n_turns', 0)} 轮）")
        L.append("")

    if st.get("risk_signals"):
        L.append("【危险信号】")
        for r in st["risk_signals"][:3]:
            L.append(f"  ! {r}")
        L.append("")
    L.append(line)
    return "\n".join(L)


def main() -> int:
    ap = argparse.ArgumentParser(description="在终端跑出一份 App 报告")
    ap.add_argument("--text", action="append", default=[], help="聊天内容，可多次给")
    ap.add_argument("--file", default="", help="从文件读聊天")
    ap.add_argument("--hour", type=int, default=None, help="当前小时（0-23），影响深夜降档")
    ap.add_argument("--action", default="", help="我打算做的动作，用于失误预警")
    ap.add_argument("--top", type=int, default=3, help="检索案例数")
    args = ap.parse_args()

    raw = "\n".join(args.text)
    if args.file:
        raw = Path(args.file).read_text(encoding="utf-8")
    if not raw.strip():
        print("没给聊天内容。用 --text '我：...' '她：...' 或 --file 路径")
        return 2

    rep = E.analyze(raw, planned_action=args.action, hour=args.hour)
    if rep.get("error"):
        print("没有可解析的对话（每行一条，或用「我：/ 她：」前缀）")
        return 1

    hits = app_index().search(rep["last_her"], top=args.top)
    print(render_like_app(rep, hits, load_rules()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
