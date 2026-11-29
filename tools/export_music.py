# -*- coding: utf-8 -*-
"""导出背景音乐为 wav，方便试听。"""
import os
import random
import sys
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()
pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

from game import music  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "sounds_preview")


def main():
    music._rnd = random.Random(3)
    buf = music._render()
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "music_battle.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(music.SR)
        w.writeframes(music._pcm(buf))
    print(f"已写出 {path}  （{len(buf) / music.SR:.1f} 秒，"
          f"{music.BARS} 小节循环）")


if __name__ == "__main__":
    main()
