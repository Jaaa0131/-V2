import io, re, os, glob

names = [
    "06_魅惑术高阶玩法大战微商高分妹上",
    "06_一次TD案例上",
    "06_3038403920181110203758",
    "07_",
    "07_~2",
    "07_~3",
    "07_资源收集",
    "07_高阶理论中",
    "07_~4",
    "07_~5",
    "07_高阶理论上",
    "07_高阶理论下",
    "08_大战拜金女",
    "08_龙岗健身教练mp4",
    "08_长期关系框架的设定mp4",
    "08_一天聊成女朋友的核心逻辑微信",
    "08_一次聊天19岁小可爱深夜打车来我家更多资料+微信zlon",
]
pool = "\n".join(open(f, encoding="utf-8", errors="ignore").read() for f in glob.glob("data/transcripts/07_*.txt"))
n = lambda s: re.sub(r"\s+", "", s)
rows = []
for name in names:
    md_path = f"extracts/{name}.md"
    src_path = f"data/transcripts/{name}.txt"
    if not os.path.exists(md_path):
        rows.append([name, "MISSING FILE"])
        continue
    md = open(md_path, encoding="utf-8").read()
    src = open(src_path, encoding="utf-8", errors="ignore").read() if os.path.exists(src_path) else ""
    quotes = [l[2:] for l in md.split("\n") if l.startswith("> ")]
    hit = sum(1 for q in quotes if n(q) in n(src))
    hit2 = sum(1 for q in quotes if n(q) in n(src + pool))
    secs = sum(1 for h in ["## 一、", "## 二、", "## 三、", "## 四、", "## 五、", "## 六、"] if h in md)
    s4 = md.split("## 四、")[1].split("## 五、")[0] if "## 四、" in md else ""
    s5 = md.split("## 五、")[1].split("## 六、")[0] if "## 五、" in md else ""
    rows.append([name, len(re.findall(r"[\u4e00-\u9fff]", md)), secs,
                 f"{hit}/{len(quotes)}", f"pool {hit2}/{len(quotes)}",
                 s4.count("\n- "), s5.count("\n- ")])

with io.open("final_table.txt", "w", encoding="utf-8") as f:
    for r in rows:
        f.write(" | ".join(str(x) for x in r) + "\n")
print("ok", len(rows))
