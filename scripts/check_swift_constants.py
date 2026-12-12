"""check_swift_constants.py — 无需 Swift 工具链的「手抄一致性」校验。

Swift 侧的词表、阈值、featureHints 都是从 Python 手抄过去的。抄错一个词、少一个元素、
数字差一位，行为就与课程结论脱钩，而 CI 上的对拍测试只有 79 条样本，未必覆盖到那一处。
这个脚本直接把两边源码里的常量抽出来逐项比对 —— 纯文本解析，Windows 上就能跑。

覆盖：
  1. FeatureExtractor.swift 的 13 组词表 vs engine_ref.py 的 *_WORDS
  2. EngineConfig.swift 的阈值 vs engine_ref.py 的 TH
  3. CaseRetriever.swift 的 featureHints vs retrieve.py 的 FEATURE_HINTS
  4. TextNorm.swift 的标点集 vs engine_ref.py 的 PUNCT

用法：python3.12 check_swift_constants.py
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
APP = BASE / "app" / "QGChatCoach" / "Sources"
sys.path.insert(0, str(BASE / "scripts"))

import engine_ref as E  # noqa: E402
import retrieve  # noqa: E402

errors: list[str] = []
checks = 0


def read(path: Path) -> str:
    if not path.exists():
        errors.append(f"缺少文件 {path.relative_to(BASE)}")
        return ""
    return path.read_text(encoding="utf-8")


def unescape_swift(s: str) -> str:
    return (s.replace('\\\\', '\x00')
             .replace('\\"', '"')
             .replace("\\'", "'")
             .replace('\\n', '\n')
             .replace('\x00', '\\'))


def swift_array(src: str, name: str) -> list[str] | None:
    """抽 `static let <name> = [...]`（可能跨行），按括号平衡 + 跳过字符串字面量。

    不能用非贪婪正则：`["[图片]", ...]` 里的方括号会让它在第一个 `]` 处截断。
    """
    m = re.search(rf"static let {name}\s*(?::\s*\[[^\]]*\])?\s*=\s*\[", src)
    if not m:
        return None
    i, depth, buf, in_str = m.end(), 1, [], False
    while i < len(src) and depth:
        ch = src[i]
        if in_str:
            buf.append(ch)
            if ch == "\\" and i + 1 < len(src):
                buf.append(src[i + 1])
                i += 1
            elif ch == '"':
                in_str = False
        elif ch == '"':
            in_str = True
            buf.append(ch)
        elif ch == "[":
            depth += 1
            buf.append(ch)
        elif ch == "]":
            depth -= 1
            if depth:
                buf.append(ch)
        else:
            buf.append(ch)
        i += 1
    return [unescape_swift(x) for x in re.findall(r'"((?:[^"\\]|\\.)*)"', "".join(buf))]


def cmp_list(label: str, got: list[str] | None, want) -> None:
    global checks
    checks += 1
    if got is None:
        errors.append(f"{label}: Swift 侧没找到该词表")
        return
    want_list = list(want)
    if got != want_list:
        missing = [w for w in want_list if w not in got]
        extra = [w for w in got if w not in want_list]
        detail = []
        if missing:
            detail.append(f"缺 {missing}")
        if extra:
            detail.append(f"多 {extra}")
        if not detail:
            detail.append(f"顺序不同 {got} vs {want_list}")
        errors.append(f"{label}: " + "；".join(detail))


def cmp_int(label: str, got: int | None, want: int) -> None:
    global checks
    checks += 1
    if got is None:
        errors.append(f"{label}: Swift 侧没找到")
        return
    if got != want:
        errors.append(f"{label}: {got} ≠ {want}")


# ── 1. 词表 ─────────────────────────────────────────────────────────────
fe = read(APP / "Domain" / "Rules" / "FeatureExtractor.swift")
VOCAB = [
    ("inviteWords", E.INVITE_WORDS),
    ("careWords", E.CARE_WORDS),
    ("probeWords", E.PROBE_WORDS),
    ("discloseWords", E.DISCLOSE_WORDS),
    ("excuseWords", E.EXCUSE_WORDS),
    ("excuseNegations", E.EXCUSE_NEGATIONS),
    ("formalWords", E.FORMAL_WORDS),
    ("thirdWords", E.THIRD_WORDS),
    ("mediaWords", E.MEDIA_WORDS),
    ("nickWords", E.NICK_WORDS),
    ("laughWords", E.LAUGH_WORDS),
    ("infoProbeWords", E.INFO_PROBE_WORDS),
]
for name, want in VOCAB:
    cmp_list(f"FeatureExtractor.{name}", swift_array(fe, name), want)

# ── 2. 阈值 ─────────────────────────────────────────────────────────────
cfg = read(APP / "Domain" / "Rules" / "EngineConfig.swift")


def swift_int(src: str, name: str) -> int | None:
    m = re.search(rf"static let {name}\s*=\s*([0-9]+)\s*(?:\*|\n|$)", src)
    if m:
        return int(m.group(1))
    m = re.search(rf"static let {name}\s*=\s*([0-9]+)\s*\*\s*([0-9]+)", src)
    if m:
        return int(m.group(1)) * int(m.group(2))
    return None


TH_MAP = [
    ("longReplyChars", "long_reply_chars"),
    ("extendReplyChars", "extend_reply_chars"),
    ("shortReplyChars", "short_reply_chars"),
    ("oneWordMax", "one_word_max"),
    ("windowTurns", "window_turns"),
    ("nightStartHour", "night_start_hour"),
    ("nightEndHour", "night_end_hour"),
    ("maxIntents", "max_intents"),
    ("maxFailures", "max_failures"),
    ("failureBigramHits", "failure_bigram_hits"),
    ("fillerTailMax", "filler_tail_max"),
]
for swift_name, py_key in TH_MAP:
    cmp_int(f"EngineConfig.{swift_name}", swift_int(cfg, swift_name), int(E.TH[py_key]))

# fixtures 的 th 表一共 15 个键，上面 10 个是 int；下面 4 个是 float / bool，
# 漏了它们「常量全一致」就是假绿 —— Swift 侧 TH 全表校验会红。
TH_FLOAT_MAP = [
    ("excuseCap", "excuse_cap"),
    ("inviteBonus", "invite_bonus"),
    ("resonanceBonus", "resonance_bonus"),
]
for swift_name, py_key in TH_FLOAT_MAP:
    m = re.search(rf"static let {swift_name}\s*=\s*([0-9.]+)", cfg)
    checks += 1
    if not m:
        errors.append(f"EngineConfig.{swift_name} 未找到")
    else:
        got = float(m.group(1))
        want = float(E.TH[py_key])
        if abs(got - want) > 1e-9:
            errors.append(f"EngineConfig.{swift_name}: {got} ≠ TH.{py_key}={want}")

m = re.search(r"static let nightDowngrade\s*=\s*(true|false)", cfg)
checks += 1
if not m:
    errors.append("EngineConfig.nightDowngrade 未找到")
else:
    got = m.group(1) == "true"
    want = bool(E.TH["night_downgrade"])
    if got != want:
        errors.append(f"EngineConfig.nightDowngrade: {got} ≠ TH.night_downgrade={want}")

# fillerChars 是 Set<Character>，用 Set("…") 构造。少了某个语气字，
# 「嗯呢」「哦哦」这类就不再判为敷衍 —— Swift 与 Python 行为分叉且没有编译报错。
m = re.search(r"fillerChars[^=]*=\s*Set\(\"([^\"]*)\"\)", cfg)
checks += 1
if not m:
    errors.append("EngineConfig.fillerChars 未找到")
else:
    got = sorted(set(m.group(1)))
    want = sorted(E.FILLER_CHARS)
    if got != want:
        missing = [c for c in want if c not in got]
        extra = [c for c in got if c not in want]
        errors.append(f"EngineConfig.fillerChars: 缺 {missing} 多 {extra}")

# exactOnly2 是 Set<String>。这几个词决定了「受不了」「随便找个」会不会被误判 ——
# 少一个就会出现「心脏受不了 → REJECT」这种静默错误。
m = re.search(r"exactOnly2[^=]*=\s*\[([^\]]*)\]", cfg)
checks += 1
if not m:
    errors.append("EngineConfig.exactOnly2 未找到")
else:
    got = sorted(re.findall(r'"([^"]+)"', m.group(1)))
    want = sorted(E.EXACT_ONLY)
    if got != want:
        missing = [c for c in want if c not in got]
        extra = [c for c in got if c not in want]
        errors.append(f"EngineConfig.exactOnly2: 缺 {missing} 多 {extra}")

# fade_gap_seconds 写成了 3 * 3600
m = re.search(r"static let fadeGapSeconds\s*=\s*([0-9]+)\s*\*\s*([0-9]+)", cfg)
checks += 1
if not m:
    errors.append("EngineConfig.fadeGapSeconds: 没找到 `a * b` 形式")
elif int(m.group(1)) * int(m.group(2)) != int(E.TH["fade_gap_seconds"]):
    errors.append(f"EngineConfig.fadeGapSeconds: {int(m.group(1)) * int(m.group(2))} ≠ {E.TH['fade_gap_seconds']}")

import json

meta = json.loads((BASE / "app" / "QGChatCoach" / "Resources" / "kb" / "case_index.json")
                  .read_text(encoding="utf-8"))["meta"]
for swift_name, py_key in [("k1", "k1"), ("b", "b")]:
    m = re.search(rf"static let {swift_name}\s*=\s*([0-9.]+)", cfg)
    checks += 1
    if not m:
        errors.append(f"EngineConfig.{swift_name}: 没找到")
    elif abs(float(m.group(1)) - float(meta[py_key])) > 1e-9:
        errors.append(f"EngineConfig.{swift_name}: {m.group(1)} ≠ 索引 meta {meta[py_key]}")

# bandUnderPressure：四档替换文案必须与 engine_ref.BAND_UNDER_PRESSURE 逐字一致。
# 它决定「她在测你」时分数档旁边那句话 —— 差一个字不会报错，但会说出与阶段相反的结论。
m = re.search(r"static let bandUnderPressure\s*:\s*\[String:\s*String\]\s*=\s*\[(.*?)\n    \]", cfg, re.S)
checks += 1
if not m:
    errors.append("EngineConfig.bandUnderPressure: 解析失败")
else:
    got = dict(re.findall(r'"([^"]+)"\s*:\s*"([^"]*)"', m.group(1)))
    want = dict(E.BAND_UNDER_PRESSURE)
    if got != want:
        for k in dict.fromkeys(list(want) + list(got)):
            if got.get(k) != want.get(k):
                errors.append(f"bandUnderPressure[{k}]: {got.get(k)!r} ≠ {want.get(k)!r}")

# ── 3. featureHints ────────────────────────────────────────────────────
cr = read(APP / "Domain" / "Retrieval" / "CaseRetriever.swift")
m = re.search(r"static let featureHints\s*:\s*\[\(String, \[String\]\)\]\s*=\s*\[(.*?)\n    \]", cr, re.S)
checks += 1
if not m:
    errors.append("CaseRetriever.featureHints: 解析失败")
else:
    pairs = re.findall(r'\("([^"]+)",\s*\[([^\]]*)\]\)', m.group(1))
    got = [(k, re.findall(r'"([^"]*)"', v)) for k, v in pairs]
    want = [(k, list(v)) for k, v in retrieve.FEATURE_HINTS.items()]
    if got != want:
        gd, wd = dict(got), dict(want)
        for k in dict.fromkeys([x[0] for x in want] + [x[0] for x in got]):
            if gd.get(k) != wd.get(k):
                errors.append(f"featureHints[{k}]: {gd.get(k)} ≠ {wd.get(k)}")

# ── 4. 标点集 ──────────────────────────────────────────────────────────
tn = read(APP / "Domain" / "Rules" / "TextNorm.swift")
m = re.search(r'punctuation\s*:\s*Set<Character>\s*=\s*Set\("((?:[^"\\]|\\.)*)"\)', tn)
checks += 1
if not m:
    errors.append("TextNorm.punctuation: 解析失败")
else:
    got = set(unescape_swift(m.group(1)))
    want = set(E.PUNCT)
    if got != want:
        errors.append(f"TextNorm.punctuation: 缺 {''.join(sorted(want - got))!r} 多 {''.join(sorted(got - want))!r}")

# ── 5. 提示词固定文本（生成路径的主约束，两套实现必须逐字一致）────────────
# v10 起 SYSTEM / RULES 搬到了 PromptText.swift：PromptAssembler 只负责拼装，
# 文本单拎出来才比得动（埋在函数里没法逐行抽）。
pt = read(APP / "Domain" / "Prompting" / "PromptText.swift")


def swift_big_string(src: str, name: str) -> str | None:
    m = re.search(rf'static let {name} = """\n(.*?)\n"""', src, re.S)
    return m.group(1) if m else None


def norm_text(s: str) -> str:
    return "\n".join(line.strip() for line in s.splitlines() if line.strip())


checks += 1
got_sys = swift_big_string(pt, "system")
if got_sys is None:
    errors.append("PromptText.system: 解析失败")
else:
    try:
        import preview_prompt as P
        if norm_text(got_sys) != norm_text(P.SYSTEM):
            errors.append("PromptText.system ≠ preview_prompt.SYSTEM（改一处必须同步另一处）")
    except ImportError as exc:
        errors.append(f"preview_prompt 导入失败：{exc}")

checks += 1
got_rules = swift_big_string(pt, "rules")
if got_rules is None:
    errors.append("PromptText.rules: 解析失败")
else:
    try:
        import render_prompt as R
        if norm_text(got_rules) != norm_text(R.RULES):
            errors.append("PromptText.rules ≠ render_prompt.RULES（改一处必须同步另一处）")
    except ImportError as exc:
        errors.append(f"render_prompt 导入失败：{exc}")

# ── 6. 方法层标签（六问在提示词里必须齐全，缺一条模型就只能编）──────────
pa = read(APP / "Domain" / "Prompting" / "PromptAssembler.swift")
LABELS = ["局面：", "她这句在做什么：", "她想要：", "怎么接：",
          "这一阶段的目标：", "该做的动作：", "推进条件（不满足就别提下一档的事）：", "别做："]
checks += 1
missing = [x for x in LABELS if x not in pa]
if missing:
    errors.append(f"PromptAssembler.methodBlock 缺标签：{missing}")

# ── 报告 ───────────────────────────────────────────────────────────────
print(f"检查 {checks} 项")
if errors:
    print(f"不一致 {len(errors)} 处：")
    for e in errors:
        print("  -", e)
    sys.exit(1)
print("全部一致")
