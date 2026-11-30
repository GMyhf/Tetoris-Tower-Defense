# -*- coding: utf-8 -*-
"""压力测试：怪多的时候 update / draw 各花多久。"""
import os
import sys
import time

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C, pieces  # noqa: E402
from game.combat import Monster  # noqa: E402
from main import Game  # noqa: E402

O = ((0, 0), (1, 0), (0, 1), (1, 1))


def build(n_monsters, n_towers, wave=15):
    g = Game(seed=1)
    g.endless = True
    g.start_game()
    c = g.combat
    c.wave = wave
    c.state = "wave"
    c.wave_timer = 40
    c.core_max_hp = 10**9
    c.hp = 10**9
    # 铺一排塔
    kinds = ["rifle", "flamer", "frost", "tesla", "sniper", "catapult", "rifle"]
    for i in range(n_towers):
        x = C.PLATFORM_X0 + (i % 12)
        y = C.PLATFORM_ROW - 1 - (i // 12)
        g.board.place(pieces.Piece("O", O, kinds[i % len(kinds)], star=3), x, y)
    # 撒怪
    c.monsters = [Monster("walk", 4.0 + (i % 30) * 1.0,
                          float(C.MARCH_ROW)) for i in range(n_monsters)]
    for m in c.monsters:
        m.hp = m.max_hp = 10**9   # 打不死，测同屏最多的最坏情况
    return g, c


def bench(n_monsters, n_towers, frames=120):
    g, c = build(n_monsters, n_towers)
    # 预热
    for _ in range(10):
        g.update(1 / 60)
        g.draw()
    t0 = time.perf_counter()
    for _ in range(frames):
        g.update(1 / 60)
    upd = (time.perf_counter() - t0) / frames * 1000
    t0 = time.perf_counter()
    for _ in range(frames):
        g.draw()
    drw = (time.perf_counter() - t0) / frames * 1000
    return upd, drw, len(c.monsters), len(c.beams)


if __name__ == "__main__":
    print(f"{'怪':>4} {'塔':>4} {'update':>8} {'draw':>8} {'总':>8}  场上")
    for n, t in ((40, 80), (80, 120), (120, 160), (160, 200), (220, 240)):
        u, d, left, beams = bench(n, t, frames=60)
        print(f"{n:4d} {t:4d} {u:7.2f}ms {d:7.2f}ms {u+d:7.2f}ms  怪{left} 光束{beams}")
