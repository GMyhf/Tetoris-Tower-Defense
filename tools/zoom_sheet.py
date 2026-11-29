# -*- coding: utf-8 -*-
"""把谱子截图放大、切片，方便逐小节读谱。

用法：python tools/zoom_sheet.py <图片路径> <输出名前缀> [行号]
"""
import sys

from PIL import Image

path = sys.argv[1]
tag = sys.argv[2] if len(sys.argv) > 2 else "sheet"

img = Image.open(path).convert("RGB")
w, h = img.size
print(f"原图 {w}x{h}")

# 切成左右两半、上下两半，各放大 3 倍
for i in range(2):
    for j in range(2):
        box = (i * w // 2, j * h // 2, (i + 1) * w // 2, (j + 1) * h // 2)
        crop = img.crop(box)
        crop = crop.resize((crop.width * 3, crop.height * 3), Image.LANCZOS)
        out = f"{tag}_{i}{j}.png"
        crop.save(out)
        print("写出", out, crop.size)
