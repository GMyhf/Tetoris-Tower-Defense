# -*- coding: utf-8 -*-
"""按指定像素框裁剪并放大谱子，用于精读某几小节。"""
import sys

from PIL import Image

path, out = sys.argv[1], sys.argv[2]
x0, y0, x1, y1 = (int(v) for v in sys.argv[3:7])
zoom = int(sys.argv[7]) if len(sys.argv) > 7 else 6

img = Image.open(path).convert("RGB")
crop = img.crop((x0, y0, x1, y1))
crop = crop.resize((crop.width * zoom, crop.height * zoom), Image.LANCZOS)
crop.save(out)
print(f"写出 {out}  {crop.size}")
