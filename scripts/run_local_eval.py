# -*- coding: utf-8 -*-
"""本地实测：把 50 条评测集灌进真模型，量提示词在 3B 上的实际表现。

为什么不用 llama-cli 跑 50 次：每次都要重新加载 1.9GB 权重（3–10 秒），
50 条光加载就烧掉 5 分钟以上，而且中文 prompt 走命令行有编码风险。
所以起一次 llama-server，走 /v1/chat/completions —— 模型只加载一次，
编码走 JSON（UTF-8 天然安全），也最接近 App 里的真实调用路径。

用法：
  python scripts/run_local_eval.py                 # 全部 50 条
  python scripts/run_local_eval.py --limit 10      # 先跑 10 条试水
  python scripts/run_local_eval.py --port 8137 --ctx 4096 --threads 8
  python scripts/run_local_eval.py --keep-server   # 跑完不关服务，方便手动 curl

产物：local/eval_local_<时间戳>.json
"""
import argparse
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import render_prompt as R  # noqa: E402
import gen_pipeline as GP  # noqa: E402

LOCAL = ROOT / "local"
BIN = LOCAL / "bin"
MODELS = LOCAL / "models"

# 踩中就是失误：把她的情绪抢过来处理，等于承认自己得哄她
MISTAKE_PHRASES = ["没事吧", "怎么了", "别生气", "别难过", "我请你", "对不起",
                   "不好意思", "你别多想", "我错了", "抱歉"]


# 档位别名：phone=手机能跑的那档（3B，≈iPhone 4B 级），pc=精度优先档（7B）。
# 别拿 7b 当手机基线量延迟 —— 8GB iPhone 上 7B 会被 jetsam 杀，见 design/ios-local-llm-spec.md §2.4。
MODEL_ALIAS = {
    "phone": "qwen2.5-3b-instruct-q4_k_m.gguf",
    "pc": "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
    "3b": "qwen2.5-3b-instruct-q4_k_m.gguf",
    "7b": "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
}


def pick_model(name: str | None = None) -> Path:
    """--model 优先；否则取 local/models 下第一个 *.gguf。
    支持档位别名 phone/pc/3b/7b。分片模型（-00001-of-00002）只认第一片，
    llama.cpp 自己顺着读后面的。"""
    if name:
        name = MODEL_ALIAS.get(name.strip().lower(), name)
        p = Path(name)
        if not p.is_absolute():
            p = MODELS / name
        if not p.exists():
            raise SystemExit("模型不存在：%s" % p)
        return p
    cands = sorted(p for p in MODELS.glob("*.gguf") if "-00002-of-" not in p.name)
    if not cands:
        raise SystemExit("local/models 下没有 .gguf —— 先把模型下下来")
    return cands[0]


def start_server(model: Path, port: int, ctx: int, threads: int) -> subprocess.Popen:
    exe = BIN / "llama-server.exe"
    if not exe.exists():
        alt = list(BIN.rglob("llama-server.exe"))
        if not alt:
            raise SystemExit("没找到 llama-server.exe —— 先解压 llama.cpp 的 win 包")
        exe = alt[0]
    cmd = [str(exe), "-m", str(model), "-c", str(ctx), "-t", str(threads),
           "--host", "127.0.0.1", "--port", str(port), "-np", "1",
           "--no-warmup", "--log-disable"]
    proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    health = "http://127.0.0.1:%d/health" % port
    for _ in range(180):
        if proc.poll() is not None:
            raise SystemExit("llama-server 启动即退出，检查模型路径与内存")
        try:
            with urllib.request.urlopen(health, timeout=1) as r:
                if r.status == 200:
                    return proc
        except Exception:
            time.sleep(1)
    proc.kill()
    raise SystemExit("llama-server 120 秒内没就绪")


# Qwen3 系列默认会先「想」一段再答，那段落不进 JSON。加载时置 True，请求里显式关掉。
THINK_OFF = False


def ask(prompt: str, port: int, max_tokens: int, temp: float) -> tuple[str, float]:
    # 格式交给解码器锁死（GBNF/JSON schema），提示词只负责内容 —— 3B 对示例会照抄，
    # 用 json_schema 强制三个键，才能既保住格式又不用 few-shot 污染内容。
    payload = {
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temp,
        "max_tokens": max_tokens,
        "stream": False,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "replies",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": {
                        "steady": {"type": "string"},
                        "push": {"type": "string"},
                        "pull_back": {"type": "string"},
                    },
                    "required": ["steady", "push", "pull_back"],
                    "additionalProperties": False,
                },
            },
        },
    }
    if THINK_OFF:
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    body = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        "http://127.0.0.1:%d/v1/chat/completions" % port,
        data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d["choices"][0]["message"]["content"], time.time() - t0


def extract_json(s: str):
    """模型爱加前言和 ``` 围栏。剥掉再找最外层大括号。"""
    if not s:
        return None
    s = re.sub(r"```(?:json)?", "", s)
    s = re.sub(r"<think\b[\s\S]*?</think\s*>", "", s).strip()
    i, j = s.find("{"), s.rfind("}")
    if i < 0 or j <= i:
        return None
    raw = s[i:j + 1]
    for attempt in (raw, re.sub(r",\s*([}\]])", r"\1", raw)):
        try:
            return json.loads(attempt)
        except Exception:
            continue
    return None


CJK = re.compile(r"[\u4e00-\u9fff]")
PUNCT = re.compile(r"[。！？…，、；：,.!?~\s]+")


def split_sentences(t: str) -> list[str]:
    return [x for x in PUNCT.split(t or "") if x.strip()]


_STOP_GRAMS = {
    "什么", "怎么", "这个", "那个", "我们", "你们", "他们", "可以", "就是", "不是",
    "没有", "一个", "自己", "时候", "现在", "知道", "觉得", "还是", "已经", "因为",
    "所以", "但是", "如果", "然后", "这样", "那样", "这么", "那么", "一点", "真的",
    "我不", "你不", "我是", "你是", "了吗", "的吧", "了吗",
}


def content_overlap(reply: str, her: str) -> bool:
    """回复与她这句是否有 ≥2 字的实义重叠：二元组交集，剔掉虚词二元组。
    旧实现按「连续汉字串」整串匹配，中文无标点时整句算一个词，永远命中不了。"""
    h = re.sub(r"[^\u4e00-\u9fff]", "", her or "")
    r = re.sub(r"[^\u4e00-\u9fff]", "", reply or "")
    if len(h) < 2 or len(r) < 2:
        return False
    gh = {h[i:i + 2] for i in range(len(h) - 1)}
    gr = {r[i:i + 2] for i in range(len(r) - 1)}
    return bool((gh & gr) - _STOP_GRAMS)


def _has_mistake(txt: str) -> bool:
    """重写档也会滑进道歉/哄人的腔调，含这些词就作废。"""
    return any(p in (txt or "") for p in MISTAKE_PHRASES)


_PUNCT = re.compile(r"[\s，。！？!?~～…、,.\"'“”‘’()（）:：;；—\-]+")


def _punct_norm(t: str) -> str:
    return _PUNCT.sub("", t or "")


def _same_as_her(reply: str, her: str) -> bool:
    """纯复读：这一条去掉标点后就是她整句（或只多一两个字）。这是真缺陷。"""
    a, b = _punct_norm(reply), _punct_norm(her)
    return bool(b) and a == b


def echoes_her(reply: str, her: str) -> bool:
    """复读：回复里连续照搬她原话前 6 个字（去空白）。与 summary 的「复读」同一口径。"""
    h = re.sub(r"\s", "", her or "")[:6]
    return bool(h) and h in re.sub(r"\s", "", reply or "")


_KEY_ALIAS = {"稳": "steady", "进": "push", "退": "pull_back",
              "steady": "steady", "push": "push", "pull_back": "pull_back"}


def _norm_keys(g):
    """把模型输出的中文键（稳/进/退）归一成内部键名。"""
    if not isinstance(g, dict):
        return g
    out = {}
    for k, v in g.items():
        out[_KEY_ALIAS.get(k, k)] = v
    return out


def check_one(item: dict, out: str, cost: float) -> dict:
    got = _norm_keys(extract_json(out))
    row = {
        "id": item["id"], "her": item["her"], "want": item["intent"],
        "raw": out.strip()[:600], "cost": round(cost, 1),
        "json_ok": got is not None,
        "三档齐全": False, "档数": 0, "句数超限": 0,
        "均长": 0, "贴内容": False, "踩失误": [], "软问句": 0,
    }
    if not got:
        return row
    def _vals(v):
        if isinstance(v, str):
            return [v] if v.strip() else []
        if isinstance(v, list):
            return [x for x in v if isinstance(x, str) and x.strip()]
        return []

    bands = [b for b in ("steady", "push", "pull_back") if _vals(got.get(b))]
    row["档数"] = len(bands)
    row["三档齐全"] = len(bands) == 3
    lens, over = [], 0
    joined = []
    for b in bands:
        for line in _vals(got[b])[:2]:
            joined.append(line)
            sents = split_sentences(line)
            if len(sents) > 2:
                over += 1
            lens.append(len(CJK.findall(line)))
    row["句数超限"] = over
    # 软问句：不带问号但把选择权推回给她（「可以吗」「行不行」「一起吧」）。
    # 真机测试里这种句子比带「？」的还多，模型自己觉得在「礼貌」，读起来像客服。
    row["软问句"] = sum(1 for line in joined
                      if re.search(r"(吗|呢|吧|么)[。！!…]*$", line.strip())
                      or re.search(r"可以吗|行不行|好不好|要不要|一起吧", line))
    if lens:
        row["均长"] = round(sum(lens) / len(lens), 1)
    row["贴内容"] = content_overlap(" ".join(joined), item["her"])
    row["踩失误"] = [p for p in MISTAKE_PHRASES if p in " ".join(joined)]
    return row


BAND_BRIEF = {
    "steady": "用她原话里的一个具体东西回应，陈述句，不带问号，不推进关系",
    "push": "给一个具体的动作，把她也算进去（咱们 / 带你 / 一起 + 具体动作），往前半步，陈述句，不带问号；不许写成建议或客套",
    "pull_back": "说一件跟你自己有关的、和她这句沾边的事，把球轻轻放下，陈述句，不带问号",
}

REPAIR_SYSTEM = '你在写一条能直接发出去的中文回复。只输出一个 JSON 对象：{"reply": "那句话"}。'


def _vals(v):
    if isinstance(v, str):
        return [v] if v.strip() else []
    if isinstance(v, list):
        return [x for x in v if isinstance(x, str) and x.strip()]
    return []


def joined_of(got: dict) -> str:
    return " ".join(" ".join(_vals(got.get(b))) for b in ("steady", "push", "pull_back"))


def anchor_words(her: str, k: int = 3) -> list[str]:
    import retrieve_pairs as RP
    return RP.anchors(her, k=k)["words"]


def ask_reply(prompt: str, port: int, max_tokens: int = 200, temp: float = 0.4) -> tuple[str, float]:
    """单句重写用：只要一个 reply 字段，不要三档。"""
    body = json.dumps({
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temp, "max_tokens": max_tokens, "stream": False,
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "one_reply", "strict": True,
            "schema": {"type": "object", "properties": {"reply": {"type": "string"}},
                       "required": ["reply"], "additionalProperties": False}}},
    }).encode("utf-8")
    req = urllib.request.Request("http://127.0.0.1:%d/v1/chat/completions" % port,
                                 data=body, headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d["choices"][0]["message"]["content"], time.time() - t0


# 重写 / 规则兜底 / 复读档升温那套逻辑已整体搬到 gen_pipeline.py ——
# 只留一份，评测和命令行共用，谁都不许在本地再抄一遍。


def _grams(t: str) -> set:
    t = re.sub(r"[^\u4e00-\u9fff]", "", t or "")
    return {t[i:i + 2] for i in range(len(t) - 1)}


def copy_rate(got: dict, hits: list) -> float:
    """抄例率：与注入示例的最高二元组重合度。pairs 模式的唯一裁判。"""
    if not hits:
        return 0.0
    gs = _grams(joined_of(got))
    best = 0.0
    for h in hits:
        hs = _grams(h.get("reply", ""))
        if gs and hs:
            best = max(best, len(gs & hs) / len(gs | hs))
    return round(best, 3)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--port", type=int, default=8137)
    ap.add_argument("--ctx", type=int, default=4096)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--max-tokens", type=int, default=400)
    ap.add_argument("--temp", type=float, default=0.7)
    ap.add_argument("--keep-server", action="store_true")
    ap.add_argument("--model", default="", help="模型文件名；空=自动取第一个")
    ap.add_argument("--anchor", type=int, default=0, help="抓手词数；0=关")
    ap.add_argument("--rag", type=int, default=0, help="注入几条历史示范；0=关")
    ap.add_argument("--rag-mode", default="anchors", choices=["anchors", "pairs"])
    ap.add_argument("--repair", action="store_true", help="贴不住的档带抓手重写一次")
    ap.add_argument("--label", default="", help="这组的名字，写进产物")
    a = ap.parse_args()

    # 生成链路的旋钮集中一处，评测与命令行（local_chat.py）读同一份。
    CFG = argparse.Namespace(anchor_k=a.anchor, rag=a.rag, rag_mode=a.rag_mode,
                             repair=a.repair, max_tokens=a.max_tokens, temp=a.temp)
    send = lambda p_text, mt, tp: ask(p_text, a.port, mt, tp)  # noqa: E731
    send_one = lambda p_text, mt, tp: ask_reply(p_text, a.port, mt, tp)  # noqa: E731

    model = pick_model(a.model or None)
    d = json.loads((ROOT / "kb" / "eval_set.json").read_text(encoding="utf-8"))
    items = d["items"]
    if a.limit:
        items = items[:a.limit]

    global THINK_OFF
    THINK_OFF = "qwen3" in model.name.lower()
    size_gb = model.stat().st_size / 1024 ** 3
    print("模型 %s（%.2f GB）｜%d 条｜ctx %d｜threads %d"
          % (model.name, size_gb, len(items), a.ctx, a.threads))
    print("起 llama-server :%d …" % a.port)
    proc = start_server(model, a.port, a.ctx, a.threads)
    print("就绪\n")

    rows, t_all = [], time.time()
    try:
        for n, it in enumerate(items, 1):
            # 只喂到她这一句为止：她这句之后是「未来」，喂进去模型会照着演。
            # 旧实现用 [-cut:] 取「最后 N 轮」，ctx 里若有她这句之后的内容就会串味，这里改成 [:cut]。
            cut = it.get("ctx_index", len(it.get("ctx", [])) - 1) + 1
            rec = ["%s：%s" % ("她" if t["side"] == "her" else "我", t["text"])
                   for t in it.get("ctx", [])[:cut]]
            # 渲染 → 请求 → 逐档判定 → 重写 → 兜底，全在 gen_pipeline 里，命令行共用同一份。
            try:
                res = GP.generate(it["her"], rec, CFG, send, send_one)
            except Exception as e:
                # 服务偶发崩（内存抖动/端口被抢）时重启一次再试，长跑不会因为一条废掉整轮。
                print("  %-6s 请求失败 %s，重启服务重试" % (it["id"], str(e)[:60]))
                try:
                    proc.kill()
                except Exception:
                    pass
                time.sleep(2)
                proc = start_server(model, a.port, a.ctx, a.threads)
                try:
                    res = GP.generate(it["her"], rec, CFG, send, send_one)
                except Exception as e2:
                    rows.append({"id": it["id"], "error": str(e2)[:200], "json_ok": False})
                    print("  %-6s 仍失败 %s" % (it["id"], str(e2)[:80]))
                    continue
            out, cost = res["text"], res["cost"]
            row = check_one(it, out, cost)
            words = res["words"]
            row["锚"] = words
            if a.rag and a.rag_mode == "pairs":
                import retrieve_pairs as RP
                row["抄例"] = copy_rate(GP.final_of(res["first_raw"]),
                                        RP.search(it["her"], k=a.rag))
            if a.repair:
                row["修复档数"] = res["fixed"]
                row["修复尝试"] = res["attempts"]
            # 口径必须是「真正发出去的那句」—— row["raw"] 已经是重写后的结果，
            # 之前这里读的是重写前的 out，指标和落盘内容对不上（v6 全 50 条 6 条里有 3 条是假的）。
            final = _norm_keys(extract_json(row.get("raw") or out)) or {}
            jn = joined_of(final)
            row["命中"] = [w for w in words if w in jn]
            row["复读"] = bool(jn) and re.sub(r"\s", "", it["her"])[:6] in re.sub(r"\s", "", jn)
            row["纯复读"] = any(_same_as_her(v, it["her"]) for v in final.values())
            rows.append(row)
            flag = "OK " if row["json_ok"] else "BAD"
            print("  %-6s %s %4.1fs 档%d 句超%d 均长%4.1f %s%s%s"
                  % (row["id"], flag, cost, row["档数"], row["句数超限"], row["均长"],
                     "贴" if row["贴内容"] else " 脱",
                     " 踩:" + ",".join(row["踩失误"]) if row["踩失误"] else "",
                     " 修%d" % row.get("修复档数", 0) if row.get("修复档数") else ""))
    finally:
        if not a.keep_server:
            proc.terminate()
            try:
                proc.wait(timeout=10)
            except Exception:
                proc.kill()

    ok = [r for r in rows if r.get("json_ok")]
    n = len(rows)
    rep = {
        "at": datetime.now().isoformat(timespec="seconds"),
        "model": model.name, "ctx": a.ctx, "temp": a.temp, "n": n,
        "json_ok_rate": round(len(ok) / n, 3) if n else 0,
        "三档齐全率": round(sum(r["三档齐全"] for r in ok) / len(ok), 3) if ok else 0,
        "贴内容率": round(sum(r["贴内容"] for r in ok) / len(ok), 3) if ok else 0,
        "句数超限条数": sum(1 for r in ok if r["句数超限"]),
        "均长中位": sorted(r["均长"] for r in ok)[len(ok) // 2] if ok else 0,
        "踩失误条数": sum(1 for r in ok if r["踩失误"]),
        "平均耗时": round(sum(r["cost"] for r in ok) / len(ok), 1) if ok else 0,
        "总耗时": round(time.time() - t_all, 1),
        "config": {"anchor": a.anchor, "rag": a.rag, "rag_mode": a.rag_mode,
                   "repair": bool(a.repair), "label": a.label},
        "复读条数": sum(1 for r in ok if r.get("复读")),
        "纯复读条数": sum(1 for r in ok if r.get("纯复读")),
        "抓手命中率": round(sum(1 for r in ok if r.get("命中")) / len(ok), 3) if ok else 0,
        "贴内容_分档": {},
        "修复档数": sum(r.get("修复档数", 0) for r in ok),
        "修复尝试": sum(r.get("修复尝试", 0) for r in ok),
        "抄例率": round(sum(r.get("抄例", 0) for r in ok) / len(ok), 3) if ok else 0,
        "软问句条数": sum(1 for r in ok if r.get("软问句")),
        "rows": rows,
    }
    for b in ("steady", "push", "pull_back"):
        hit = []
        for r in ok:
            g = _norm_keys(extract_json(r.get("raw", ""))) or {}
            if content_overlap(" ".join(_vals(g.get(b))), r["her"]):
                hit.append(1)
            elif r.get("raw"):
                hit.append(0)
        rep["贴内容_分档"][b] = round(sum(hit) / len(hit), 3) if hit else 0
    tag = ("_" + re.sub(r"[^0-9A-Za-z_-]", "", a.label)) if a.label else ""
    out = LOCAL / ("eval_local_%s%s.json" % (datetime.now().strftime("%m%d_%H%M"), tag))
    out.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")

    print("\n%s" % ("=" * 62))
    print("JSON 合法率   %.1f%%" % (rep["json_ok_rate"] * 100))
    print("三档齐全率    %.1f%%" % (rep["三档齐全率"] * 100))
    print("贴她内容      %.1f%%" % (rep["贴内容率"] * 100))
    print("句数超限      %d 条" % rep["句数超限条数"])
    print("软问句        %d 条" % rep["软问句条数"])
    print("均长中位      %.1f 字" % rep["均长中位"])
    print("踩失误        %d 条" % rep["踩失误条数"])
    print("平均单条      %.1f 秒｜总 %.0f 秒" % (rep["平均耗时"], rep["总耗时"]))
    print("复读（含她原话）%d 条｜其中纯复读（整句照搬）%d 条"
          % (rep["复读条数"], rep["纯复读条数"]))
    print("抓手命中率    %.1f%%（%s）" % (rep["抓手命中率"] * 100,
                                    "开" if a.anchor else "关"))
    for b, v in rep["贴内容_分档"].items():
        print("  贴内容 %-9s %.1f%%" % (b, v * 100))
    if a.repair:
        print("修复         尝试 %d 档｜修好 %d 档" % (rep["修复尝试"], rep["修复档数"]))
    if a.rag and a.rag_mode == "pairs":
        print("抄例率        %.1f%%" % (rep["抄例率"] * 100))
    print("→ %s" % out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
