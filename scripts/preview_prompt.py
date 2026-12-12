# -*- coding: utf-8 -*-
"""提示词预览（薄壳）。

实现已统一到 render_prompt.py —— 这里只保留旧入口名，避免两个文件各写一份
SYSTEM 与 method_block 走形（check_swift_constants.py 会比对 SYSTEM 一致性）。

用法：python scripts/preview_prompt.py --text "她说的那句"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_prompt import SYSTEM, method_block, render, main  # noqa: E402,F401

if __name__ == "__main__":
    raise SystemExit(main())
