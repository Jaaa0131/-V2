# -*- coding: utf-8 -*-
"""一键体检：打印所有产物的真实数字（用于写工作日志、交付前核对）。"""
import json
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent


def jload(p):
    f = BASE / p
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def main():
    tr = len(list((BASE / "data" / "transcripts").glob("*.txt")))
    ex = len([f for f in (BASE / "extracts").glob("*.md") if not f.name.startswith("_")])
    merged = sorted((BASE / "notes" / "_merged").glob("*.md"))
    notes = sorted((BASE / "notes").glob("*.md"))
    pb = jload("kb/playbook.json")
    ch = BASE / "kb" / "chains.jsonl"
    chains = sum(1 for _ in ch.open(encoding="utf-8")) if ch.exists() else 0
    mm = jload("data/mindmap_data.json")
    idx = jload("kb/case_index.json") or {}
    cases = idx.get("cases") or idx.get("docs") or []
    turns = sum(c.get("n_turns", c.get("turns", 0)) for c in cases)
    print("transcripts      %d" % tr)
    print("extracts         %d" % ex)
    print("notes/*.md       %d" % len(notes))
    print("merged           %d  (%s)" % (len(merged), ", ".join(f.name for f in merged)))
    print("chains           %d" % chains)
    print("playbook         %d 条, triggers %d, bytes %d" % (
        len(pb["entries"]) if pb else 0,
        sum(len(e.get("triggers") or []) for e in pb["entries"]) if pb else 0,
        (BASE / "kb" / "playbook.json").stat().st_size if pb else 0))
    print("case_index       %d 段 / %d 轮" % (len(cases), turns))
    rp = BASE / "kb" / "reply_pairs.jsonl"
    n_pairs = sum(1 for _ in rp.open(encoding="utf-8")) if rp.exists() else 0
    ridx = jload("kb/reply_index.json") or {}
    print("reply_pairs      %d 对 / 索引 %d / token %d" % (
        n_pairs, (ridx.get("meta") or {}).get("n_docs", 0), len(ridx.get("postings") or {})))
    print("mindmap 顶层     %d" % len(mm.get("children") or []))
    for f in ("book.html", "mindmap.html"):
        p = BASE / f
        print("%-16s %s bytes" % (f, p.stat().st_size if p.exists() else 0))
    app_status()


def app_status():
    """App 侧：代码规模 + 内置 KB + 五道闸是否全绿。"""
    app = BASE / "app" / "QGChatCoach"
    if not app.exists():
        print("app              缺失")
        return
    swift = list(app.glob("Sources/**/*.swift")) + list(app.glob("Tests/**/*.swift"))
    lines = sum(len(f.read_text(encoding="utf-8").splitlines()) for f in swift)
    kb_bytes = sum(f.stat().st_size for f in (app / "Resources" / "kb").glob("*.json")) \
        if (app / "Resources" / "kb").exists() else 0
    fx = app / "Tests" / "Fixtures"
    n_fix = n_gold = 0
    try:
        n_fix = len(json.loads((fx / "engine_fixtures.json").read_text(encoding="utf-8"))["cases"])
    except Exception:
        pass
    try:
        n_gold = len(json.loads((fx / "retrieval_golden.json").read_text(encoding="utf-8"))["cases"])
    except Exception:
        pass
    print("app swift        %d 文件 / %d 行" % (len(swift), lines))
    print("app kb bundle    %d bytes" % kb_bytes)
    print("app fixtures     %d 条规则对拍 / %d 条检索金标准" % (n_fix, n_gold))

    import subprocess
    gates = [
        ("fixtures", ["scripts/gen_engine_fixtures.py", "--check"]),
        ("golden", ["scripts/gen_retrieval_golden.py", "--check"]),
        ("constants", ["scripts/check_swift_constants.py"]),
        ("app_kb", ["scripts/build_app_kb.py", "--check"]),
        ("lint", ["scripts/lint_swift_symbols.py", "--strict"]),
        ("parity", ["scripts/check_pipeline_parity.py"]),
    ]
    verdict = []
    for name, args in gates:
        cmd = [sys.executable, str(BASE / args[0]), *args[1:]]
        r = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace", cwd=str(BASE))
        verdict.append("%s:%s" % (name, "OK" if r.returncode == 0 else "FAIL"))
    print("app gates        " + "  ".join(verdict))
    ios_contract(app)


def ios_contract(app):
    """iOS 交付契约：本机没有 Xcode，所以「工程能不能编」全靠这几条静态事实 + CI。

    这里只核对「接得上」：工程声明了 llama 框架、CI 会先把它建出来、引擎真的被
    ModelManager 用上、生成链真的走 pipeline、模型目录不会被误提交。
    """
    checks = []

    proj = (app / "project.yml").read_text(encoding="utf-8") if (app / "project.yml").exists() else ""
    checks.append(("工程引用 llama 框架", "Frameworks/llama.xcframework" in proj))
    checks.append(("框架随包嵌入", "embed: true" in proj))

    wf = BASE / ".github" / "workflows" / "ios.yml"
    jobs = []
    try:
        import yaml
        d = yaml.safe_load(wf.read_text(encoding="utf-8")) or {}
        jobs = list((d.get("jobs") or {}).keys())
        needs = (d.get("jobs") or {}).get("swift-tests", {}).get("needs") or []
        checks.append(("CI 建 llama 框架", "llama-xcframework" in jobs))
        checks.append(("单测等框架产物", "llama-xcframework" in needs))
    except Exception as e:
        checks.append(("workflow 可解析", False))
        print("  ! ios.yml 解析失败: %s" % e)

    eng = app / "Sources" / "Inference" / "LlamaCppEngine.swift"
    src = eng.read_text(encoding="utf-8") if eng.exists() else ""
    checks.append(("引擎有真实分支", "#if canImport(llama)" in src and "llama_decode" in src))
    checks.append(("未链接时降级", "#else" in src and "unavailable" in src))
    checks.append(("json 语法锁格式", "llama_sampler_init_grammar" in src))
    # 重写要单键 {"reply"}：语法锁错（三键）会让重写全部解析失败，2026-12-12 已踩过。
    gp = BASE / "scripts" / "gen_pipeline.py"
    gp_src = gp.read_text(encoding="utf-8") if gp.exists() else ""
    checks.append(("重写走单键语法", "replyGrammar" in src and "send_one" in gp_src))

    mm = (app / "Sources" / "Inference" / "ModelManager.swift").read_text(encoding="utf-8")
    checks.append(("ModelManager 接上引擎", "LlamaCppEngine(" in mm))

    pipe = app / "Sources" / "Domain" / "Prompting" / "GenerationPipeline.swift"
    st = (app / "Sources" / "App" / "AppState.swift").read_text(encoding="utf-8") \
        if (app / "Sources" / "App" / "AppState.swift").exists() else ""
    checks.append(("生成链落盘", pipe.exists()))
    checks.append(("AppState 走 pipeline", "GenerationPipeline.generate(" in st))
    checks.append(("检索索引随包", "ReplyPairSearch.loadBundled()" in st))

    # 本机没有 Swift 编译器，静态体检就是第一道编译闸：结构配平、符号解析、llama.h 契约。
    audit = BASE / "scripts" / "audit_swift.py"
    ok_audit = False
    if audit.exists():
        try:
            ok_audit = subprocess.run([sys.executable, str(audit)], cwd=str(BASE),
                                      capture_output=True, timeout=120).returncode == 0
        except Exception:
            ok_audit = False
    checks.append(("Swift 静态体检通过", ok_audit))
    # llama.cpp 新版删了 use_mmap/use_mlock，写回去就是首编硬错（注释里提到不算）
    code_only = "\n".join(l for l in src.splitlines() if not l.strip().startswith("//"))
    checks.append(("llama 结构体字段匹配新头",
                   "use_mmap" not in code_only and "use_mlock" not in code_only))

    gi = BASE / ".gitignore"
    gis = gi.read_text(encoding="utf-8") if gi.exists() else ""
    checks.append(("模型目录不入库", "local/" in gis))
    checks.append(("框架产物不入库", "Frameworks/" in gis))

    bad = [n for n, ok in checks if not ok]
    print("ios contract     %d/%d  " % (len(checks) - len(bad), len(checks))
          + ("OK" if not bad else "缺: " + "、".join(bad)))
    return not bad



if __name__ == "__main__":
    sys.exit(main())
