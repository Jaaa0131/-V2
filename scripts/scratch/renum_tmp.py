# -*- coding: utf-8 -*-
import re, sys
p = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\extracts\07_高阶理论下.md"
s = open(p, encoding="utf-8").read()
head, sep, tail = s.partition("## 二、")
body, sep2, rest = tail.partition("## 三、")
n = [0]
def rep(m):
    n[0] += 1
    return "**%d｜%s**" % (n[0], m.group(2))
body2 = re.sub(r"\*\*(\d+)｜([^*]+)\*\*", rep, body)
open(p, "w", encoding="utf-8").write(head + sep + body2 + sep2 + rest)
print("renumbered", n[0])
