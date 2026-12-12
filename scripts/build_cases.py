# -*- coding: utf-8 -*-
"""把 OCR 结果整理成「真实聊天案例库」：
- 合并同一案例目录下的多张长截图（按 y 顺序拼接）
- 清洗：去掉水印/广告/系统行、合并断行
- 输出 cases.jsonl（每个案例一条）+ 每案例的纯文本对话（我/她交替）
"""
import json, re
from collections import defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
OCR = BASE / "data" / "ocr"
OUT = BASE / "kb"
OUT.mkdir(parents=True, exist_ok=True)

AD = re.compile(r"(更多资料|公众号|微信\s*[:：]?\s*[a-zA-Z0-9_\-]+|加微信|扫码|客服|"
                r"VX[:：]|vx[:：]|QQ[:：]|\d{4,}年.*?关注|关注.*?公众号)")
SYS = re.compile(r"^(已添加|以上是打招呼的内容|你已添加|对方正在输入|消息已发出|"
                 r"[（(]?[^）)]{0,6}(秒|分钟)?[）)]?语音|图片|视频|表情|位置|文件|"
                 r"撤回了一条消息|拍了拍.*|转账|红包.*)")

MIN_MSGS = 6          # 少于 6 句的图不当案例
MAX_LEN = 200         # 单条消息最长保留

# 讲师在截图上打的批注词表：命中即视为批注而非聊天内容
ANNOT_TERMS = (
    "属性", "框架", "窗口", "兴趣度", "兴趣指标", "IOI", "IOD", "废测", "一致性测试",
    "释放", "进挪", "升级", "推进", "引导", "价值", "需求", "测试", "主动权", "止损",
    "收网", "留白", "节奏", "心理", "考点", "原理", "技巧", "话术", "训练", "目标",
    "操作", "步骤", "示范", "注意", "说明", "标记", "这里", "这时候", "此时", "女生开始",
    "她想要", "给她就", "建立", "放大", "收回", "给压力", "框架内", "开窗", "破冰",
    "情绪", "场景", "预期", "节奏感", "复盘", "关键", "重点", "记住", "判断",
)
ANNOT_START = ("这时候", "这里", "注意", "记住", "重点", "关键", "说明", "示范", "考点",
               "以上", "下面", "接下来", "第一步", "第二步", "第三步")
JUNK = re.compile(r"^[\d\-\s:：._/\\|\[\]()（）]+$")
# 只保留真实聊天截图所在目录（排除课件/展示面/照片）
CASE_DIR_HINT = ("案例", "聊天", "实战", "对话", "私教必学", "控心禁术", "分类系统",
                 "聊天技巧", "魅惑术", "TD", "废测", "邀约", "女全", "女神", "金融女",
                 "拜金女", "长腿", "小白领", "健身教练", "白云", "高价值女")


def clean_text(t: str) -> str:
    t = re.sub(r"\s+", " ", t).strip()
    t = AD.sub("", t).strip()
    return t[:MAX_LEN]


def is_annotation(t: str) -> bool:
    """判断是否为讲师在截图上的批注（而非真实聊天内容）。"""
    if t.startswith(ANNOT_START):
        return True
    hits = sum(1 for k in ANNOT_TERMS if k in t)
    if hits >= 2:
        return True
    # 单命中且很短、无标点 → 大概率是批注
    if hits == 1 and len(t) <= 14 and not re.search(r"[？?！!。…~]", t):
        return True
    return False


def main():
    recs = []
    for p in sorted(OCR.glob("*.json")):
        try:
            recs.append(json.loads(p.read_text(encoding="utf-8")))
        except Exception:
            pass

    # 按案例目录聚合
    by_case = defaultdict(list)
    for r in recs:
        if len(r.get("msgs") or []) < MIN_MSGS:
            continue
        dirs = r["path"].split("/")
        case = "/".join(dirs[:-1])
        by_case[case].append(r)

    cases = []
    skipped = 0
    for case, shots in sorted(by_case.items()):
        hinted = any(h in case for h in CASE_DIR_HINT)
        shots.sort(key=lambda r: r["path"])      # 文件名一般就是截图顺序
        turns = []
        seen = set()
        for r in shots:
            for m in r["msgs"]:
                t = clean_text(m["text"])
                if not t or len(t) < 2 or SYS.match(t) or JUNK.match(t):
                    continue
                if sum(ch.isdigit() for ch in t) > len(t) * 0.6:
                    continue
                if t in seen:
                    continue
                seen.add(t)
                side = m["side"] if m["side"] in ("me", "her") else "mid"
                kind = "note" if is_annotation(t) else "talk"
                turns.append({"side": side, "text": t, "kind": kind})
        me = sum(1 for t in turns if t["side"] == "me" and t["kind"] == "talk")
        her = sum(1 for t in turns if t["side"] == "her" and t["kind"] == "talk")
        need = 8 if hinted else 18
        if len(turns) < 20 or her < need or me < need:
            skipped += 1
            continue
        cases.append({
            "id": f"case-{len(cases)+1:03d}",
            "source": case,
            "shots": [r["path"] for r in shots],
            "n_turns": len(turns),
            "n_me": me, "n_her": her,
            "turns": turns,
        })

    with (OUT / "cases.jsonl").open("w", encoding="utf-8") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")

    # 人读版：对话与讲师批注分两栏
    md = ["# 真实聊天案例库（OCR 自动整理）", "",
          f"共 {len(cases)} 个案例，来自 {sum(len(c['shots']) for c in cases)} 张长截图。"
          "「我 / 她」是真实对话；「批注」是导师打在截图上的讲解文字（自动识别的，可能混入少量对话）。", ""]
    for c in cases:
        talks = [t for t in c["turns"] if t["kind"] == "talk"]
        notes = [t for t in c["turns"] if t["kind"] == "note"]
        md.append(f"## {c['id']} · {c['source'].split('/')[-1]} · 对话 {len(talks)} 句 / 批注 {len(notes)} 条")
        md.append(f"<sub>来源目录：{c['source']}（{len(c['shots'])} 张截图）</sub>")
        md.append("")
        for t in talks:
            tag = "**我**" if t["side"] == "me" else ("**她**" if t["side"] == "her" else "·")
            md.append(f"- {tag}：{t['text']}")
        if notes:
            md.append("")
            md.append("> 讲师批注：" + "；".join(n["text"] for n in notes[:40]))
        md.append("")
    (BASE / "notes" / "20_真实聊天案例库.md").write_text("\n".join(md), encoding="utf-8")

    print(f"[cases] {len(cases)} cases, {sum(c['n_turns'] for c in cases)} turns")
    for c in cases[:12]:
        print(f"  {c['id']} {c['n_turns']:>4}句 me={c['n_me']} her={c['n_her']} {c['source'][-40:]}")


if __name__ == "__main__":
    main()
