import io, re, os
base = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study"
parts = ["_md1.md", "_md2.md", "_md3.md", "_md4.md", "_md5.md"]
buf = []
for p in parts:
    with io.open(os.path.join(base, p), "r", encoding="utf-8") as f:
        buf.append(f.read().rstrip("\n"))
text = "\n\n".join(buf) + "\n"
out = os.path.join(base, "notes", "35_红线与黑名单_详解.md")
with io.open(out, "w", encoding="utf-8", newline="\n") as f:
    f.write(text)
han = len(re.findall(r"[\u4e00-\u9fff]", text))
with io.open(os.path.join(base, "_u_mdcount.txt"), "w", encoding="utf-8", newline="\n") as f:
    f.write("bytes=%d han=%d\n" % (len(text.encode("utf-8")), han))
print("ok", len(text.encode("utf-8")), han)
