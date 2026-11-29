# -*- coding: utf-8 -*-
"""对合成好的音效做一次数值体检：包络形状 + 过零率走向。

用来在没有耳朵的情况下确认：
  · 弹射音是不是"上滑"（过零率随时间上升）
  · 闷响是不是"下滑"
  · 火焰是不是"噪声为主、慢起慢落"
"""
import array
import math
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()

from game import audio  # noqa: E402

audio.init()


def analyse(name):
    snd = audio._sounds[name]
    raw = snd.get_raw()
    arr = array.array("h")
    arr.frombytes(raw)
    mono = arr[0::2]                      # 只取左声道
    n = len(mono)
    seg = max(1, n // 4)
    zcr = []
    rms = []
    for i in range(4):
        part = mono[i * seg:(i + 1) * seg]
        if not part:
            break
        crossings = sum(1 for a, b in zip(part, part[1:]) if (a >= 0) != (b >= 0))
        zcr.append(crossings / max(1, len(part)))
        rms.append(math.sqrt(sum(v * v for v in part) / max(1, len(part))) / 32768)
    trend = "上升(滑音↑)" if zcr[-1] > zcr[0] * 1.3 else (
        "下降(滑音↓)" if zcr[0] > zcr[-1] * 1.3 else "基本平稳")
    return n / SR, rms, zcr, trend


SR = 44100
print(f"{'音效':<18}{'时长':>6}  {'峰值音量':>8}  {'过零率 首→尾':>18}  走向")
for name in sorted(audio._sounds):
    dur, rms, zcr, trend = analyse(name)
    print(f"{name:<18}{dur:>5.2f}s  {max(rms):>8.3f}  "
          f"{zcr[0]:.3f} → {zcr[-1]:.3f}   {trend}")
