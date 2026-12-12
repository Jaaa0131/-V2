# -*- coding: utf-8 -*-
"""对拍：命令行那条路（local_chat）与评测那条路（run_local_eval）是不是同一条生成链路。

为什么要有这个 gate：两份逻辑各写一遍就会跑偏 —— 之前命令行没传检索、没兜底、没复读拦截，
于是命令行试出来的手感低于评测数字。现在两条路都调 gen_pipeline.generate()，
这个脚本用桩模型把两条路各跑一次，比较：
  1) 渲染出来的 prompt 逐字相同
  2) 最终三档文本逐字相同
  3) 重写/兜底的触发次数相同

不加载真模型，秒级跑完；桩模型只认 prompt 里的 <her> 块，返回固定文本。
用法：python scripts/check_pipeline_parity.py   （退出码 0 = 一致）
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import gen_pipeline as GP        # noqa: E402
import run_local_eval as EL      # noqa: E402

SEEN: list[str] = []             # 当前这一路收到的 prompt


def _stub_ask(prompt: str, max_tokens: int = 400, temp: float = 0.5, port: int = 0):
    """桩：记下 prompt，返回一份贴住她那句话的三档 JSON（确定性，不带随机）。"""
    SEEN.append(prompt)
    if "<task>" in prompt:                                  # 重写请求
        m = re.search(r"她刚刚说的那句用到的词是：([^\n。]*)", prompt)
        head = (m.group(1).split(" / ")[0] if m else "") or "这事"
        return json.dumps({"reply": "%s我记着了" % head}, ensure_ascii=False), 0.0
    m = re.search(r"<her>(.*?)</her>", prompt, re.S)
    h = (m.group(1).strip() if m else "")[:1] or "嗯"
    return json.dumps({"steady": "%s行，我知道了" % h,
                       "push": "周末我出去转转，你要不要一起。",
                       "pull_back": "先不聊这个，我这边还有点事。"},
                      ensure_ascii=False), 0.0


class _Proc:
    def terminate(self): pass
    def kill(self): pass
    def wait(self, timeout=None): return 0


def _rec_of(it) -> list[str]:
    cut = it.get("ctx_index", len(it.get("ctx", [])) - 1) + 1
    return ["%s：%s" % ("她" if t["side"] == "her" else "我", t["text"])
            for t in it.get("ctx", [])[:cut]]


def path_cli(items):
    """命令行那条路：local_chat.one_round 里就是这么调的。"""
    outs = []
    for it in items:
        cfg = argparse.Namespace(anchor_k=3, rag=3, rag_mode="anchors",
                                 repair=True, max_tokens=400, temp=0.5)
        res = GP.generate(it["her"], _rec_of(it), cfg, _stub_ask, _stub_ask)
        outs.append((res["text"], res["fixed"], res["attempts"]))
    return outs


def main() -> int:
    d = json.loads((ROOT / "kb" / "eval_set.json").read_text(encoding="utf-8"))
    items = d["items"][:3]

    EL.ask = _stub_ask
    EL.ask_reply = _stub_ask        # 重写走单键通道，桩要同时挂两边
    EL.start_server = lambda *a, **k: _Proc()
    EL.pick_model = lambda name=None: ROOT / "local" / "models" / "qwen2.5-3b-instruct-q4_k_m.gguf"

    SEEN.clear()
    cli = path_cli(items)
    prompts_cli = list(SEEN)

    SEEN.clear()
    argv, sys.argv = sys.argv, ["run_local_eval.py", "--limit", str(len(items)), "--anchor", "3",
                                "--rag", "3", "--repair", "--label", "parity"]
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            EL.main()
    finally:
        sys.argv = argv
    prompts_eval = list(SEEN)

    ev = [p for p in sorted((ROOT / "local").glob("eval_local_*_parity.json"))]
    if not ev:
        print("FAIL 评测路没落盘 → 不是同一条链路")
        return 1
    rows = json.loads(ev[-1].read_text(encoding="utf-8"))["rows"]

    bad = 0
    for i, (c, r) in enumerate(zip(cli, rows), 1):
        e = (r.get("raw", ""), r.get("修复档数", 0), r.get("修复尝试", 0))
        if c[0] != e[0]:
            bad += 1
            print("  #%d 文本不一致\n    CLI : %s\n    EVAL: %s" % (i, c[0][:120], e[0][:120]))
        if (c[1], c[2]) != (e[1], e[2]):
            bad += 1
            print("  #%d 修复计数 CLI%s / EVAL%s" % (i, c[1:], e[1:]))

    if prompts_cli != prompts_eval:
        bad += 1
        for i, (a, b) in enumerate(zip(prompts_cli, prompts_eval), 1):
            if a != b:
                print("  prompt #%d 不一致（%d / %d 字）" % (i, len(a), len(b)))
                break

    ok = bad == 0
    print("对拍 %s｜%d 条｜prompt CLI %d / EVAL %d｜不一致 %d 处"
          % ("一致" if ok else "不一致", len(items), len(prompts_cli), len(prompts_eval), bad))
    ev[-1].unlink(missing_ok=True)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
