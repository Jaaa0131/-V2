# -*- coding: utf-8 -*-
"""扫描课程目录，产出结构化清单（含音视频时长）+ 目录树 Markdown。"""
import json, os, sys, re
from pathlib import Path

ROOT = Path(r"C:\网盘下载\情感课程合集")
OUT = Path(__file__).resolve().parent.parent / "data"
OUT.mkdir(parents=True, exist_ok=True)

MEDIA = {".mp3", ".mp4", ".m4a", ".wav", ".flac", ".avi", ".mkv"}
IMG = {".jpg", ".jpeg", ".png", ".webp"}
DOC = {".pdf", ".txt", ".doc", ".docx"}


def media_duration(p: Path):
    try:
        import mutagen
        m = mutagen.File(str(p))
        if m is not None and getattr(m, "info", None) is not None:
            return float(m.info.length)
    except Exception:
        pass
    return None


def clean(name: str) -> str:
    # 去掉盗版商广告尾巴
    name = re.sub(r"【更多资料.*?】", "", name)
    name = re.sub(r"\s*【公众号.*?】", "", name)
    return name.strip()


def main():
    rows = []
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames.sort()
        for fn in sorted(filenames):
            fp = Path(dirpath) / fn
            rel = fp.relative_to(ROOT).as_posix()
            ext = fp.suffix.lower()
            row = {
                "path": rel,
                "ext": ext,
                "size_mb": round(fp.stat().st_size / 1048576, 2),
                "duration_s": None,
            }
            if ext in MEDIA:
                d = media_duration(fp)
                row["duration_s"] = round(d, 1) if d else None
            rows.append(row)

    (OUT / "inventory.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    # 统计
    total_dur = sum(r["duration_s"] or 0 for r in rows)
    by_ext = {}
    for r in rows:
        e = by_ext.setdefault(r["ext"], {"n": 0, "mb": 0.0, "dur": 0.0, "unknown_dur": 0})
        e["n"] += 1
        e["mb"] += r["size_mb"]
        if r["ext"] in MEDIA:
            if r["duration_s"]:
                e["dur"] += r["duration_s"]
            else:
                e["unknown_dur"] += 1

    summary = {
        "files": len(rows),
        "total_gb": round(sum(r["size_mb"] for r in rows) / 1024, 2),
        "media_hours": round(total_dur / 3600, 1),
        "by_ext": by_ext,
    }
    (OUT / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=1))

    # 时长缺失的文件
    missing = [r["path"] for r in rows if r["ext"] in MEDIA and not r["duration_s"]]
    print(f"\n[时长读取失败 {len(missing)} 个]")
    for m in missing[:20]:
        print("  ", m)


if __name__ == "__main__":
    main()
