# -*- coding: utf-8 -*-
"""A/B 驱动：一组一组跑，中途挂了只影响那一组。

单独写驱动而不是 bash 循环的原因：flash-sh 里函数 + 数组切片（"${@:2}"）+ 管道 tee
组合起来静默失败过一次（0 字节日志、无进程），不值得再赌一次 shell 的边角语法。
"""
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
LOG = ROOT / "local" / "eval_ab.log"

# A0-A2 已跑完（基线 20% / anchor2 55% / anchor3 65%），这里只补两组。
CONFIGS = [
    ("A3_anchor3_repair", ["--anchor", "3", "--repair"]),
    ("A4_anchor2_repair", ["--anchor", "2", "--repair"]),
]

COMMON = ["--model", "qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf",
          "--limit", "20", "--temp", "0.5", "--threads", "8"]


def main() -> int:
    argv = sys.argv[1:]
    only = argv[0] if argv else None
    with LOG.open("a", encoding="utf-8") as log:
        for label, extra in CONFIGS:
            if only and only != label:
                continue
            log.write("\n===== %s %s %s\n" % (label, time.strftime("%H:%M:%S"), " ".join(extra)))
            log.flush()
            cmd = [PY, "-X", "utf8", str(ROOT / "scripts" / "run_local_eval.py"),
                   *COMMON, "--label", label, *extra]
            t0 = time.time()
            r = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                               encoding="utf-8", errors="replace")
            log.write(r.stdout[-4000:] + "\n")
            if r.returncode != 0:
                log.write("!! exit %d\n%s\n" % (r.returncode, (r.stderr or "")[-2000:]))
            log.write("===== %s done %.0fs\n" % (label, time.time() - t0))
            log.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
