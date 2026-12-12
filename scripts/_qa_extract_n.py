import re, pathlib

BASE = pathlib.Path(r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study")
TR = BASE / "data" / "transcripts"

CASES = [
    ("04_解析大脑运作方式破解大脑BUG.md", "04_解析大脑运作方式破解大脑BUG.txt"),
    ("06_NLP之话题技巧上1堆下切平行.md", "06_NLP之话题技巧上1堆下切平行.txt"),
    ("06_速推背后的的真正奥秘案例上被封那部分.md", "06_速推背后的的真正奥秘案例上被封那部分.txt"),
]


def cjk(s):
    return sum(1 for ch in s if "\u4e00" <= ch <= "\u9fff")


def norm(s):
    s = re.sub(r"（ASR[:：][^）]*）", "", s)
    s = re.sub(r"\(ASR[:：][^)]*\)", "", s)
    return s.strip()


def find_line(path, q):
    if not path.exists():
        return None
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        if q in line:
            return i
    return None


def check(md_name, tr_name):
    md_path = BASE / "extracts" / md_name
    default_tr = TR / tr_name
    text = md_path.read_text(encoding="utf-8")
    total = cjk(re.sub(r"`[^`]*`", "", text))

    secs = re.findall(r"^## ([一二三四五六])、(.+)$", text, flags=re.M)
    names = [s[0] for s in secs]
    ok_six = names == ["一", "二", "三", "四", "五", "六"]

    m = re.search(r"^## 二、.*?$(.*?)^## 三、", text, flags=re.M | re.S)
    blocks, cur = [], []
    for line in (m.group(1).splitlines() if m else []):
        s = line.strip()
        if s.startswith(">"):
            if cur and any(x.startswith(">") for x in cur):
                blocks.append(cur)
                cur = []
            cur.append(s)
        elif s and cur:
            cur.append(s)
    if cur:
        blocks.append(cur)

    hit, misses, notes = 0, [], []
    for b in blocks:
        quote = norm(b[0][1:].strip())
        src = default_tr
        claimed = None
        for line in b[1:]:
            mm = re.search(r"来源[:：]\s*`?([\w\u4e00-\u9fff\.]+\.txt)`?", line)
            if mm:
                src = TR / mm.group(1)
            nn = re.search(r"第\s*(\d+)\s*行", line)
            if nn:
                claimed = int(nn.group(1))
        ln = find_line(src, quote) if quote else None
        if ln:
            hit += 1
            if claimed and claimed != ln:
                notes.append(f"行号应改为 {ln}（原写 {claimed}）: {quote[:28]}")
        else:
            misses.append(f"{src.name}: {quote[:60]}")

    m4 = re.search(r"^## 四、.*?$(.*?)^## 五、", text, flags=re.M | re.S)
    bullets = [l for l in (m4.group(1).splitlines() if m4 else []) if l.strip().startswith("- ")]
    arrows = [b for b in bullets if "→" in b and "因为" in b]

    print(md_name)
    print(f"  CJK字数: {total}")
    print(f"  六节齐全: {ok_six} {names}")
    print(f"  二节引文: {len(blocks)} 条, 命中 {hit}, 命中率 {hit / max(len(blocks), 1):.0%}")
    for x in misses:
        print("    MISS:", x)
    for x in notes:
        print("    行号:", x)
    print(f"  四节 bullet: {len(bullets)}, 含→+因为: {len(arrows)}")
    return dict(file=md_name, cjk=total, six=ok_six, n=len(blocks), hit=hit, bullets=len(bullets), arrows=len(arrows))


if __name__ == "__main__":
    rows = []
    for md, tr in CASES:
        if (BASE / "extracts" / md).exists():
            rows.append(check(md, tr))
            print()
        else:
            print(f"{md}  -- 文件不存在，跳过\n")
    print("汇总:")
    for r in rows:
        print(f"  {r['file']}: {r['cjk']}字 六节{r['six']} 引文{r['hit']}/{r['n']} bullet{r['bullets']}/箭头{r['arrows']}")
