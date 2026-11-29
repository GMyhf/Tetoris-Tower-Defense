# -*- coding: utf-8 -*-
"""在真实音频设备下检查：mixer 是否真的在出声（通道是否 busy）。"""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import audio, music  # noqa: E402
from main import Game  # noqa: E402

g = Game(seed=1)
print("audio.init ->", audio._ready)
print("mixer      ->", pygame.mixer.get_init())
print("channels   ->", pygame.mixer.get_num_channels())

# 播一个短音效，立刻检查是否占用通道
audio.play("place")
pygame.time.wait(20)
print("播放 place 后 busy:", pygame.mixer.get_busy(),
      " 活跃通道数:", pygame.mixer.get_num_channels() - 0)

g.start_game()
t0 = time.time()
while not music.is_ready() and time.time() - t0 < 5:
    time.sleep(0.05)
print("music 就绪:", music.is_ready(), " 耗时 %.2f 秒" % (time.time() - t0))
if music._channel is not None:
    print("音乐通道音量:", music._channel.get_volume(),
          " 是否在播:", music._channel.get_busy())
print("busy:", pygame.mixer.get_busy())
pygame.time.wait(400)
print("0.4 秒后 busy:", pygame.mixer.get_busy())
