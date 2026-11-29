# -*- coding: utf-8 -*-
"""把合成好的音效导出成 wav，方便用播放器一次性试听。

产物写在 sounds_preview/（已在 .gitignore 里，不会进仓库）。
游戏本身不读取这些文件——它们纯粹是用来"听一下、决定要不要调"的。
"""
import array
import os
import sys
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

pygame.mixer.pre_init(44100, -16, 2, 512)
pygame.init()

from game import audio  # noqa: E402

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "sounds_preview")


def main():
    audio.init()
    os.makedirs(OUT, exist_ok=True)
    for name, snd in sorted(audio._sounds.items()):
        buf = array.array("h")
        buf.frombytes(snd.get_raw())
        with wave.open(os.path.join(OUT, name + ".wav"), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(audio.SR)
            w.writeframes(buf.tobytes())
        print(f"  {name}.wav")
    print(f"共 {len(audio._sounds)} 个，已写到 {OUT}")


if __name__ == "__main__":
    main()
