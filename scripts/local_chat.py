# -*- coding: utf-8 -*-
"""贴一整段真实聊天，出三条能直接发出去的回复。这是 App 没做出来之前的代餐。

一条命令走完：引擎判断（状态/兴趣分/阶段/信号）→ 抓手抽取 → 渲染 prompt →
本地模型（7B/3B）→ 贴不住的档带抓手重写一次 → 落一份 markdown 到 local/chats/。

用法：
  python scripts/local_chat.py -i                        # 交互：一行一句，空行退出
  python scripts/local_chat.py --text "她：今天加班到十点" "我：这么晚"
  python scripts/local_chat.py --file chat.txt           # 每行「她：…」或「我：…」
  最后一条「她：」就是你要回的那句。

选项：--model phone(3b)|pc(7b)|文件名  --anchor N（默认 3，0=关）  --no-repair  --port 8137
"""
from __future__ import annotations

import argparse
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import engine_ref as E          # noqa: E402
import gen_pipeline as GP       # noqa: E402
import render_prompt as R       # noqa: E402
import retrieve_pairs as RP     # noqa: E402
import run_local_eval as EL     # noqa: E402

CHATS = ROOT / "local" / "chats"
BANDS = (("steady", "稳"), ("push", "进"), ("pull_back", "退"))


def parse_line(line: str) -> tuple[str, str] | None:
    s = line.strip()
    if not s:
        return None
    m = re.match(r"^(她|我)\s*[:：]\s*(.+)$", s)
    if m:
        return ("her" if m.group(1) == "她" else "me"), m.group(2).strip()
    return None


def load_turns(args) -> list[tuple[str, str]]:
    turns: list[tuple[str, str]] = []
    if args.file:
        raw = Path(args.file).read_text(encoding="utf-8-sig")
        for ln in raw.splitlines():
            t = parse_line(ln)
            if t:
                turns.append(t)
    for s in args.text or []:
        t = parse_line(s)
        if t:
            turns.append(t)
    return turns


def record_of(turns: list[tuple[str, str]]) -> list[str]:
    return ["%s：%s" % ("她" if side == "her" else "我", txt) for side, txt in turns]


def header(rep: dict, her: str) -> list[str]:
    st, sc = rep["stage"], rep["score"]
    its = rep["intents"]
    it = its[0]["name"] if its and its[0].get("via") != "fallback" else "未分类（常态）"
    lines = ["兴趣分 %s（%s）｜阶段 %s %s｜意图 %s" % (sc["raw"], sc["band"], st["id"], st["name"], it)]
    if st.get("goal"):
        lines.append("这阶段：" + st["goal"])
    if rep["failures"]:
        lines.append("注意：" + "；".join("%s" % f["name"] for f in rep["failures"]))
    return lines


def explain(rep: dict) -> list[str]:
    """模型不给理由，理由来自引擎 —— 她想要什么、别做什么，这两行比模型自述可信。"""
    its = rep["intents"]
    out = []
    if its and its[0].get("via") != "fallback":
        out.append("她想要：" + its[0]["wants"])
        if its[0]["avoid"]:
            out.append("别做：" + " / ".join(its[0]["avoid"][:3]))
        if its[0]["strategy"]:
            out.append("怎么接：" + " → ".join(its[0]["strategy"][:2]))
    return out


def one_round(turns: list[tuple[str, str]], args, model: Path) -> str:
    """一轮 = 引擎判断 + 生成链路。生成必须走 gen_pipeline —— 和评测同一份，
    否则命令行试出来的手感会低于评测数字（各写一份就是之前跑偏的原因）。"""
    her = turns[-1][1]
    rep = E.analyze(her)
    rec = record_of(turns[:-1])

    cfg = argparse.Namespace(anchor_k=args.anchor, rag=args.rag, rag_mode="anchors",
                             repair=args.repair, max_tokens=400, temp=0.5)
    res = GP.generate(her, rec, cfg,
                      send=lambda p, mt, tp: EL.ask(p, args.port, mt, tp),
                      send_one=lambda p, mt, tp: EL.ask_reply(p, args.port, mt, tp))
    final = GP.final_of(res["text"])
    words = res["words"]

    lines = ["## " + datetime.now().strftime("%Y-%m-%d %H:%M"), "",
             "**她：%s**" % her, ""] if her else []
    lines += header(rep, her)
    if words:
        lines.append("抓手：" + " / ".join(words))
    lines.append("")

    for key, label in BANDS:
        txt = " ".join(EL._vals(final.get(key))).strip()
        if not txt:
            txt = "（模型这一档没给出东西）"
        note = ""
        if txt and not any(w in txt for w in words):
            note = "  ← 没落到抓手"
        lines.append("%s  %s%s" % (label, txt, note))
    lines.append("")
    lines += explain(rep)
    lines.append("")
    lines.append("_%.0f 秒｜%s｜抓手 %d｜重写 %d 档_" % (res["cost"], model.stem[:18], args.anchor, res["fixed"]))

    text = "\n".join(lines)
    print("\n" + text + "\n")
    return text


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--text", nargs="*", help='「她：…」「我：…」，可多条')
    ap.add_argument("--file", default=None)
    ap.add_argument("-i", "--interactive", action="store_true")
    ap.add_argument("--model", default="7b", help="phone(3b) / pc(7b) / 具体文件名")
    ap.add_argument("--anchor", type=int, default=3)
    ap.add_argument("--rag", type=int, default=3, help="注入几条历史示范（默认 3，与评测同口径）")
    ap.add_argument("--no-repair", dest="repair", action="store_false")
    ap.add_argument("--port", type=int, default=8137)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=8)
    a = ap.parse_args()

    turns = load_turns(a)
    if not turns and not a.interactive:
        print(__doc__)
        return 2
    if turns and turns[-1][0] != "her":
        print("最后一条要是「她：」—— 你要回的是她那句")
        return 2

    model = EL.pick_model(a.model)
    print("起 %s（%.1f GB）…" % (model.name, model.stat().st_size / 1024 ** 3))
    proc = EL.start_server(model, a.port, a.ctx, a.threads)
    CHATS.mkdir(parents=True, exist_ok=True)
    log = []
    try:
        if a.interactive:
            print("一行一句（她：… / 我：…），空行退出。\n")
            session: list[tuple[str, str]] = []
            while True:
                try:
                    ln = input("> ").strip()
                except (EOFError, KeyboardInterrupt):
                    break
                if not ln:
                    break
                t = parse_line(ln)
                if not t:
                    print("  格式：她：… 或 我：…")
                    continue
                session.append(t)
                if t[0] != "her":
                    continue
                log.append(one_round(session, a, model))
        else:
            log.append(one_round(turns, a, model))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except Exception:
            proc.kill()
    if log:
        p = CHATS / ("%s.md" % datetime.now().strftime("%m%d_%H%M%S"))
        p.write_text("\n\n---\n\n".join(log) + "\n", encoding="utf-8", newline="\n")
        print("→ %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
