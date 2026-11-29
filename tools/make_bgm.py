# -*- coding: utf-8 -*-
"""把任意音频转成游戏用的 bgm（44.1kHz 立体声，不做任何音质降级）。"""
import os
import sys
import wave

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

SR = 44100
OUT_SR = 44100          # 与 mixer 一致，保持原始音质


def load_stereo(path):
    pygame.mixer.pre_init(SR, -16, 2, 512)
    pygame.init()
    pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
    snd = pygame.mixer.Sound(path)
    return np.frombuffer(snd.get_raw(), dtype=np.int16).reshape(-1, 2)


def resample_stereo(arr, src, dst):
    if src == dst:
        return arr
    n = int(len(arr) * dst / src)
    idx = np.linspace(0, len(arr) - 1, n)
    left = np.interp(idx, np.arange(len(arr)), arr[:, 0].astype(np.float64))
    right = np.interp(idx, np.arange(len(arr)), arr[:, 1].astype(np.float64))
    return np.stack([left, right], axis=1).astype(np.int16)


def write_wav(path, arr, rate):
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(arr.astype(np.int16).tobytes())


def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    arr = load_stereo(src)
    print(f"读入 {len(arr)/SR:.1f} 秒（立体声）")
    arr = resample_stereo(arr, SR, OUT_SR)
    write_wav(dst, arr, OUT_SR)
    size = os.path.getsize(dst) / 1024 / 1024
    print(f"写出 {dst}  {len(arr)/OUT_SR:.1f} 秒 @{OUT_SR}Hz 立体声  {size:.1f} MB")


if __name__ == "__main__":
    main()
