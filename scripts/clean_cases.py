# -*- coding: utf-8 -*-
"""清洗 cases.jsonl → cases_clean.jsonl

截图 OCR 把状态栏、微信 UI 文字一起 OCR 进来了（"G 34% 中国电信 4G 17:16"、"微信"、"按住 说话"）。
这些进检索索引会污染词面匹配，进阅读会打断对话。这一步只删 UI 噪声，不改任何一句真实对话。
"""
import json
import re
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
SRC = BASE / "kb" / "cases.jsonl"
DST = BASE / "kb" / "cases_clean.jsonl"

NOISE_PATTERNS = [
    re.compile(r"^\s*\d{1,2}[:：]\d{2}\s*$"),
    re.compile(r"\d{1,3}\s*%"),
    re.compile(r"中国(电信|移动|联通)"),
    re.compile(r"^\s*(4G|5G|WiFi|WLAN|LTE)\s*$", re.I),
    re.compile(r"^\s*[GHE]\s*\d{1,2}%\s*$", re.I),
    re.compile(r"^[\s\d%:：A-Za-z]{0,6}(中国)?(电信|移动|联通)?[\s\d%:：A-Za-z]{0,8}$"),
]
UI_TOKENS = {
    "微信", "探探", "发送", "返回", "按住 说话", "按住说话", "语音输入", "表情",
    "+", "…", "...", "取消", "确定", "已读", "对方正在输入", "查看更多消息",
    "以上是打招呼的内容", "你已添加了", "现在可以开始聊天了", "我通过了你的朋友验证请求",
}


# 课程台本混进对话的证据：长截图里带着课件字幕条和片尾卡
# （「速约五术【撒网术】」「陌陌攻略《魅男原」「各集标题《…案例》」）。
# 这些行被按 x 坐标归到了 me/her 一侧，会被模型当成"她说过的话"，必须删。
COURSE_MARKERS = [
    re.compile(r"[《》【】]"),
    re.compile(r"魅男"),
    re.compile(r"原创"),
    re.compile(r"控心禁术|网聊大师|最懂女人心|女性解码|帝王属性|浪子思维"),
    re.compile(r"速约[五九]?术|陌陌攻略|私教必看|课程|案例】|关注我"),
    # 招生广告牌：长截图顶部的导师介绍与二维码引导，OCR 后整块混进对话
    re.compile(r"男魅情感教育|导师介绍|联合创始人|首席聊天导师|ACI ?国际|心理咨询师"),
    re.compile(r"长按|立即脱单|扫码|扫码咨询|报名|学员|免费领取|限量"),
    # 微信/探探 UI 与验证文案
    re.compile(r"发送朋友验证|WeChat|微信\(\d+\)|contact\. Start chatting|Start chatting"),
    re.compile(r"^\s*(得|们)\s*$"),
]


def is_course_script(t: dict) -> bool:
    text = (t.get("text") or "").strip()
    return any(p.search(text) for p in COURSE_MARKERS)


def is_noise(t: dict) -> bool:
    text = (t.get("text") or "").strip()
    if not text:
        return True
    if text in UI_TOKENS:
        return True
    if any(p.search(text) for p in NOISE_PATTERNS):
        return True
    if is_course_script(t):
        return True
    # 纯符号/纯数字
    if re.fullmatch(r"[\s\W_]{1,6}", text) and len(text) <= 4:
        return True
    return False


def main():
    out = []
    dropped = kept = scripted = 0
    for line in SRC.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        c = json.loads(line)
        turns = c.get("turns", [])
        clean = []
        for t in turns:
            if is_noise(t):
                dropped += 1
                if is_course_script(t):
                    scripted += 1
            else:
                kept += 1
                clean.append(t)
        c2 = {**c, "turns": clean, "n_turns": len(clean),
              "n_me": sum(1 for t in clean if t.get("side") == "me"),
              "n_her": sum(1 for t in clean if t.get("side") == "her")}
        out.append(c2)

    DST.write_text("\n".join(json.dumps(c, ensure_ascii=False) for c in out), encoding="utf-8")
    print(f"案例 {len(out)} 个 / 保留 {kept} 轮 / 删噪声 {dropped} 轮 "
          f"（其中课程台本 {scripted} 轮）")
    print(f"→ {DST}")
    for c in out[:3]:
        print(f"  {c['id']}  {c['n_turns']} 轮  首句: {c['turns'][0]['text'][:30] if c['turns'] else '-'}")


if __name__ == "__main__":
    main()
