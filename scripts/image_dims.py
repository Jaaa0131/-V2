# -*- coding: utf-8 -*-
"""列出所有图片的尺寸分布，判断哪些是可用聊天截图。"""
import json
from pathlib import Path
from PIL import Image, ImageOps

BASE = Path(__file__).resolve().parent.parent
ROOT = Path(r"C:\网盘下载\情感课程合集")
inv = json.loads((BASE / "data" / "inventory.json").read_text(encoding="utf-8"))
IMG = {".jpg", ".jpeg", ".png", ".webp"}

rows = []
for r in inv:
    if r["ext"] not in IMG:
        continue
    fp = ROOT / r["path"]
    try:
        with Image.open(fp) as im:
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            rot = "rot" if (im.getexif().get(274) or 1) in (6, 8) else ""
    except Exception as e:
        w = h = 0
        rot = f"ERR {e}"
    rows.append({"path": r["path"], "w": w, "h": h, "rot": rot, "mb": r["size_mb"]})

rows.sort(key=lambda d: -(d["w"] * d["h"]))
(BASE / "data" / "image_dims.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
for d in rows:
    if d["w"] * d["h"] < 40000 and d["w"] and d["h"]:  # 只看过小的
        print(f"SMALL {d['w']}x{d['h']} {d['mb']}MB {d['path']}")
print("----")
big = [d for d in rows if d["w"] * d["h"] >= 40000]
print(f"可用尺寸图片 {len(big)} / {len(rows)}")
for d in big[:15]:
    print(f"{d['w']}x{d['h']} {d['mb']}MB {d['path']}")
