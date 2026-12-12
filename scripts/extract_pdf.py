# -*- coding: utf-8 -*-
"""抽取全部 PDF 文本，产出 txt + 每页字符数统计。"""
import json
from pathlib import Path
from pypdf import PdfReader

ROOT = Path(r"C:\网盘下载\情感课程合集")
OUT = Path(__file__).resolve().parent.parent / "data" / "pdf_text"
OUT.mkdir(parents=True, exist_ok=True)

rows = []
for fp in sorted(ROOT.rglob("*.pdf")):
    rel = fp.relative_to(ROOT).as_posix()
    try:
        reader = PdfReader(str(fp))
        pages = []
        for i, pg in enumerate(reader.pages):
            try:
                pages.append(pg.extract_text() or "")
            except Exception as e:
                pages.append(f"[PAGE {i+1} EXTRACT ERROR: {e}]")
        text = "\n\n".join(pages)
    except Exception as e:
        text = f"[PDF ERROR: {e}]"
    chars = len(text.strip())
    rows.append({"path": rel, "pages": len(pages) if 'pages' in dir() else None,
                 "chars": chars, "text_preview": text.strip()[:120]})
    safe = rel.replace("/", "__").replace("\\", "__")
    (OUT / (safe + ".txt")).write_text(text, encoding="utf-8")
    print(f"{chars:>8} chars | {rel}")

(Path(__file__).resolve().parent.parent / "data" / "pdf_index.json").write_text(
    json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
print("\nDONE", len(rows))
