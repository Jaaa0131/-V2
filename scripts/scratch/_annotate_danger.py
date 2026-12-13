# -*- coding: utf-8 -*-
"""在截图底部标注「往下滚到 Danger Zone」——一次性辅助图，可删。"""
from PIL import Image, ImageDraw, ImageFont

SRC = r"C:\Users\CorniceCat\.dsh\attachments\v1\objects\3d\3d50e2f8d088dcb73b5afbacef677debd760e982e93c9dde0999d80ef0e50a28"
OUT = r"C:\Users\CorniceCat\Documents\deepseek-harness\default-workspace\qg-study\notes\helper-danger-zone.png"

im = Image.open(SRC).convert("RGB")
W, H = im.size
d = ImageDraw.Draw(im)
f_big = ImageFont.truetype(r"C:\Windows\Fonts\msyhbd.ttc", 54)
f_sm = ImageFont.truetype(r"C:\Windows\Fonts\msyh.ttc", 34)
red = (220, 30, 30)
dark = (30, 30, 30)

# 左上角提示条
d.rectangle((40, 40, W - 460, 220), fill=(255, 255, 255), outline=red, width=6)
d.text((70, 66), "① 滚到本页最底部 → 找 Danger Zone", font=f_big, fill=red)
d.text((70, 148), "② 点 Change visibility → Change to public", font=f_sm, fill=dark)

# 右侧向下箭头，指向滚动方向
x = W - 150
d.line([(x, H - 260), (x, H - 90)], fill=red, width=12)
d.polygon([(x - 36, H - 110), (x + 36, H - 110), (x, H - 40)], fill=red)

im.save(OUT)
print(OUT, im.size)
