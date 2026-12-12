# -*- coding: utf-8 -*-
"""把混进 talk 的教材行 / 平台水印降级为 slide（幂等）。

为什么需要这一步：clean_cases.py 的 COURSE_MARKERS 只拦「带书名号、带招生词」的行，
但长截图里还有三类会漏网，且 side 落在 her/me、kind 标成 talk：

  1. 教材目录与手法术语：`禁术三` `心疼指数（对方的反馈` `女性双向分类系统` `魅惑术第六术极限引诱案`
  2. 视频播放器/OCR 水印：`(5) (5 7311:57 HD` `千里共婵娟 2610月`
  3. 平台广告词：`别右滑危险 真人实名`

它们进了倒排就成了「她说过的话」，检索片段里会原样喂给模型 —— 复现 spec §10.3 的幻觉源。

处理方式：不删行、不改文本、不动 side，只把 kind 从 talk 降级成 slide。
索引层（build_index.case_text / retrieve.fmt_case）已只认 kind=talk，所以降级即生效，
需要时可整表回滚。审计落 data/course_rows_demoted.json。

用法：
    python scripts/patch_course_rows.py            # 应用（幂等）
    python scripts/patch_course_rows.py --dry-run  # 只看会动哪些
"""
import argparse
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
CASES = BASE / "kb" / "cases_clean.jsonl"
AUDIT = BASE / "data" / "course_rows_demoted.json"

# 每条规则都要能说出「为什么这行不是对话」。宁可漏，不可误杀真实对话：
# 单独的「心疼」「老师」「艺术」都在真实聊天里出现过（「心疼没用啊，我手疼」），
# 所以只按组合形态命中，不做单词黑名单。
RULES = [
    (re.compile(r"[《》【】]"), "书名号/【】=教材标题"),
    (re.compile(r"魅惑|禁术|撒网术|通杀|第[一二三四五六七八九十\d]+术|术）|术补|回前两术"), "课程手法术语"),
    (re.compile(r"导师|学员|课程|讲义|系统学过|话术|分类系统|心疼指数|双向分类|刷心疼"), "教材目录/术语"),
    (re.compile(r"HD\s*$|\d{1,2}:\d{2}|\d{3,}月"), "视频播放器/OCR 水印"),
    (re.compile(r"别右滑|真人实名|右滑"), "探探广告词"),
    (re.compile(r"技术提升|拍摄技术|收号话术"), "教材目录"),
]
# 长行阈值：真实微信消息极少超过 100 字，超长基本是课件段落被 OCR 成一行
LONG = 100


def hit(text: str):
    t = (text or "").strip()
    if not t:
        return None
    for pat, why in RULES:
        if pat.search(t):
            return why
    if len(t) > LONG:
        return f"超长行({len(t)}字)"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    docs, demoted = [], []
    for line in CASES.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        d = json.loads(line)
        for i, t in enumerate(d.get("turns", [])):
            if t.get("kind", "talk") != "talk" or t.get("side") not in ("her", "me"):
                continue
            why = hit(t.get("text", ""))
            if why:
                demoted.append({"id": d.get("id"), "index": i, "side": t.get("side"),
                                "text": t.get("text", ""), "why": why})
                if not a.dry_run:
                    t["kind"] = "slide"
        if not a.dry_run:
            # 计数只统计真实对话，与索引口径一致
            talk = [t for t in d.get("turns", []) if t.get("kind", "talk") == "talk"]
            d["n_turns"] = len(d.get("turns", []))
            d["n_me"] = sum(1 for t in talk if t.get("side") == "me")
            d["n_her"] = sum(1 for t in talk if t.get("side") == "her")
        docs.append(d)

    print(f"命中 {len(demoted)} 行")
    by_why = {}
    for x in demoted:
        by_why.setdefault(x["why"], []).append(x)
    for why, xs in by_why.items():
        print(f"  [{why}] {len(xs)}")
        for x in xs[:3]:
            print(f"     {x['id']} #{x['index']} {x['side']}: {x['text'][:50]}")

    if a.dry_run:
        print("\n--dry-run，未写盘")
        return

    CASES.write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in docs), encoding="utf-8")
    AUDIT.parent.mkdir(parents=True, exist_ok=True)
    AUDIT.write_text(json.dumps(demoted, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\n已降级 talk → slide，审计 {AUDIT}")


if __name__ == "__main__":
    main()
