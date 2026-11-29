# -*- coding: utf-8 -*-
"""把 mp3 转成游戏用的 bgm（原速、不改变音高、单声道 22.05k）。"""
import os
import sys
import wave

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

SR = 44100
OUT_SR = 22050


def load_mono(path):
    pygame.mixer.pre_init(SR, -16, 2, 512)
    pygame.init()
    pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
    snd = pygame.mixer.Sound(path)
    arr = np.frombuffer(snd.get_raw(), dtype=np.int16).reshape(-1, 2)
    return arr.astype(np.float32).mean(axis=1) / 32768.0


def resample(x, src, dst):
    if src == dst:
        return x
    n = int(len(x) * dst / src)
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def write_wav(path, mono, rate):
    pcm = (np.clip(mono, -1, 1) * 30000).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm.tobytes())


def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    mono = load_mono(src)
    print(f"读入 {len(mono)/SR:.1f} 秒（原速）")
    mono = resample(mono, SR, OUT_SR)
    write_wav(dst, mono, OUT_SR)
    size = os.path.getsize(dst) / 1024 / 1024
    print(f"写出 {dst}  {len(mono)/OUT_SR:.1f} 秒 @{OUT_SR}Hz  {size:.1f} MB")


if __name__ == "__main__":
    main()
