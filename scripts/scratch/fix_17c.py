import re
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\08_一次聊天19岁小可爱深夜打车来我家更多资料+微信zlon.md"
md = open(p, encoding="utf-8").read()

before = len(re.findall(r"[\u4e00-\u9fff]", md))
reps = [
    ("结尾答疑：所有女生都会主动，只是那个人不一定是你；聊很久突然不理你，多半是窗口被别人接住了；以及发生关系前不花钱的防骗三段筛。",
     "结尾答疑：所有女生都会主动，只是那个人不一定是你；突然不理你，多半是窗口被接了；以及发生关系前不花钱的防骗三段筛。"),
    ("之后做可得性与升级：她自述一个人习惯、洗衣做饭、出门怕迷路，他做画面感描述，再问\"多重\"确认体型，接\"你真适合做女朋友，就是不知道会不会很花心\"，再\"假如谈恋爱你过来方便吗\"，再反向测试\"那估计不能在外面过夜了\"。",
     "之后做可得性与升级：她自述一个人习惯、出门怕迷路，他做画面感描述，再问\"多重\"确认体型，接\"你真适合做女朋友，就是不知道会不会很花心\"，再反向测试\"那估计不能在外面过夜了\"。"),
    ("- 学员问\"她不理我怎么办\" → 他\"只有一个可能，被人截胡\" → 因为这句话能逼学员复自己的盘，但推理不成立。\n", ""),
]
for a, b in reps:
    if a not in md:
        print("MISS REPL:", a[:20])
    md = md.replace(a, b)
open(p, "w", encoding="utf-8").write(md)
print("before", before, "after", len(re.findall(r"[\u4e00-\u9fff]", md)))
