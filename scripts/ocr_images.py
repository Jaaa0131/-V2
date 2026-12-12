# -*- coding: utf-8 -*-
"""批量 OCR 超长聊天截图（切片 + 位置判左右说话人），输出结构化 JSON。

微信/陌陌/探探界面：右侧气泡=我方（导师/学员），左侧气泡=对方（女生）。
长截图按 1400px 高度切片、100px 重叠，y 坐标回填后全局去重。
"""
import argparse, json, re, time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
ROOT = Path(r"C:\网盘下载\情感课程合集")
OUT = BASE / "data" / "ocr"
OUT.mkdir(parents=True, exist_ok=True)

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
TILE_H = 1400
OVERLAP = 120

NOISE = re.compile(
    r"^(返回|发送|按住说话|按住 说话|表情|相册|拍摄|位置|红包|转账|语音通话|视频通话|聊天信息|"
    r"取消|确定|完成|编辑|\d{1,2}:\d{2}(:\d{2})?|昨天|前天|星期[一二三四五六日]|"
    r"上午|下午|凌晨|晚上|\d+月\d+日.*|\d+年\d+月\d+日.*|微信|QQ|陌陌|探探)$"
)


def ocr_tiles(engine, im, np, ImageOps):
    w, h = im.size
    tiles = []
    if h <= TILE_H + OVERLAP:
        tiles.append((0, im))
    else:
        y = 0
        while y < h:
            box = (0, y, w, min(y + TILE_H, h))
            tiles.append((y, im.crop(box)))
            if y + TILE_H >= h:
                break
            y += TILE_H - OVERLAP
    out = []
    for y_off, tile in tiles:
        arr = np.array(tile.convert("RGB"))
        res, _ = engine(arr)
        for box, text, score in (res or []):
            xs = [p[0] for p in box]
            ys = [p[1] + y_off for p in box]
            out.append({
                "text": text.strip(),
                "x0": min(xs), "x1": max(xs),
                "y0": min(ys), "y1": max(ys),
                "cx": sum(xs) / 4, "cy": sum(ys) / 4,
                "score": round(float(score), 3),
            })
    return out, len(tiles)


def group_lines(items, img_w):
    items = [d for d in items if d["text"] and d["score"] >= 0.35]
    items.sort(key=lambda d: (d["cy"], d["cx"]))
    if not items:
        return []
    # 去重（重叠切片造成的重复行）
    dedup = []
    for d in items:
        dup = False
        for k in dedup[-60:]:
            if abs(k["cy"] - d["cy"]) < 6 and abs(k["cx"] - d["cx"]) < 12 and k["text"] == d["text"]:
                dup = True
                break
        if not dup:
            dedup.append(d)
    items = dedup

    heights = [d["y1"] - d["y0"] for d in items]
    med_h = sorted(heights)[len(heights) // 2]
    gap = max(10, med_h * 0.75)

    blocks, cur = [], [items[0]]
    for prev, cur_item in zip(items, items[1:]):
        if cur_item["cy"] - prev["cy"] > gap:
            blocks.append(cur)
            cur = [cur_item]
        else:
            cur.append(cur_item)
    blocks.append(cur)

    msgs = []
    for blk in blocks:
        blk.sort(key=lambda d: (d["cy"], d["cx"]))
        text = " ".join(d["text"] for d in blk if d["text"]).strip()
        if not text or NOISE.match(text) or len(text) < 2:
            continue
        cx = sum(d["cx"] for d in blk) / len(blk)
        rel = cx / img_w if img_w else 0.5
        side = "me" if rel >= 0.60 else ("her" if rel <= 0.40 else "mid")
        msgs.append({"side": side, "text": text,
                     "y": round(blk[0]["y0"], 1), "x_rel": round(rel, 2)})
    return msgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--min-px", type=int, default=40000, help="小于该像素数的图视为图标跳过")
    args = ap.parse_args()

    from rapidocr_onnxruntime import RapidOCR
    import numpy as np
    from PIL import Image, ImageOps

    engine = RapidOCR()
    inv = json.loads((BASE / "data" / "inventory.json").read_text(encoding="utf-8"))
    imgs = [r for r in inv if r["ext"] in IMG_EXT]
    if args.limit:
        imgs = imgs[: args.limit]
    print(f"[ocr] {len(imgs)} images", flush=True)

    t_all = time.time()
    n_ok = 0
    for i, r in enumerate(imgs, 1):
        fp = ROOT / r["path"]
        safe = r["path"].replace("/", "__")
        json_out = OUT / (safe + ".json")
        if json_out.exists() and json_out.stat().st_size > 60:
            n_ok += 1
            continue
        try:
            im = Image.open(fp)
            im = ImageOps.exif_transpose(im)
            w, h = im.size
            if w * h < args.min_px:
                continue
            t0 = time.time()
            items, ntiles = ocr_tiles(engine, im, np, ImageOps)
            msgs = group_lines(items, w)
            rec = {"path": r["path"], "w": w, "h": h, "tiles": ntiles,
                   "n_lines": len(items), "msgs": msgs,
                   "elapsed": round(time.time() - t0, 1)}
            json_out.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
            n_ok += 1
            print(f"[{i}/{len(imgs)}] {len(msgs):>4} msgs {rec['elapsed']:>6}s "
                  f"{w}x{h} tiles={ntiles} {r['path'][-50:]}", flush=True)
        except Exception as e:
            print(f"[ERR] {r['path']}: {e}", flush=True)

    reclist = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(OUT.glob("*.json"))]
    (BASE / "data" / "ocr_index.json").write_text(
        json.dumps(reclist, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n[done] {n_ok} images, {(time.time()-t_all)/60:.1f} min", flush=True)


if __name__ == "__main__":
    main()
