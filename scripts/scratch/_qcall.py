import os, re, sys

root = os.path.dirname(os.path.abspath(__file__))
ex = os.path.join(root, "extracts")
tx = os.path.join(root, "data", "transcripts")

mine = [
    "06_聊天实战案例讲解楚王",
    "06_女性解码A",
    "06_一次性TD下楚王",
    "06_11403292null01f7fa85b13b12bf",
    "06_11817560null8791912ad505da11",
    "06_魅惑术高阶玩法大战微商高分妹下输出StereoOut",
    "06_1",
    "06_魅惑术大战D罩杯让你做真正的男人",
    "06_2409349920181028203557",
    "06_魅惑术第三术之诱饵呈现",
    "06_第六术极限引诱精剪版",
    "06_从菜鸟不断进阶的提升过程陈墨",
    "06_魅惑术5小时压迫性表白案例A",
    "06_20181210203852098",
    "06_魅惑术5小时压迫性表白案例B",
    "06_魅惑术第四术初始驯服",
    "06_魅惑术第五术门槛设定",
    "06_3038403920181027204012",
    "06_速推背后的真正原理和奥秘案例下",
    "06_魅惑术高阶玩法大战微商女",
]

print("file\tchars\tsections\tquotes\tbullets")
tot_ok = True
for name in mine:
    mp = os.path.join(ex, name + ".md")
    tp = os.path.join(tx, name + ".txt")
    if not os.path.exists(mp):
        print(f"{name}\tMISSING_MD")
        tot_ok = False
        continue
    md = open(mp, encoding="utf-8").read()
    src = open(tp, "rb").read().decode("utf-8-sig")
    flat = re.sub(r"\s+", "", src)
    chars = len(re.findall(r"[\u4e00-\u9fff]", md))
    secs = re.findall(r"^## ([一二三四五六])、", md, re.M)
    secs = "".join(secs)
    # section 2 quotes
    qs = [l[2:].strip() for l in md.splitlines() if l.startswith("> ")]
    hit = 0
    miss = []
    for q in qs:
        qq = re.sub(r"\s+", "", q)
        if qq and qq in flat:
            hit += 1
        else:
            miss.append(q[:24])
    # section 4 bullets: between 四、 and 五、
    m4 = re.search(r"^## 四、.*?$(.*?)^## 五、", md, re.M | re.S)
    bullets = len(re.findall(r"^- ", m4.group(1), re.M)) if m4 else 0
    flag = "" if (secs == "一二三四五六" and hit == len(qs) and bullets >= 8 and 1500 <= chars <= 3500) else "  <-- CHECK"
    if flag:
        tot_ok = False
    print(f"{name}\t{chars}\t{secs}\t{hit}/{len(qs)}\t{bullets}{flag}")
    if miss:
        print("   MISS:", " | ".join(miss))
print("ALL_PASS" if tot_ok else "HAS_ISSUES")
