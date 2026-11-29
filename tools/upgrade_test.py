# -*- coding: utf-8 -*-
"""验证升级规则：1★+2★ = 3★ 等等。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C, pieces  # noqa: E402
from main import Game  # noqa: E402

O = ((0, 0), (1, 0), (0, 1), (1, 1))


def run_test(board_star, piece_star, expect):
    g = Game(seed=1)
    g.endless = True
    g.start_game()
    x0 = C.PLATFORM_X0
    y = C.PLATFORM_ROW - 1

    base = pieces.Piece("O", O, "rifle", star=board_star)
    g.board.place(base, x0, y)

    falling = pieces.Piece("O", O, "rifle", star=piece_star)
    falling.x, falling.y = x0, y - 2
    g.piece = falling
    g._settle()

    got = g.board.blocks[(x0, y)]["star"]
    mark = "PASS" if got == expect else "FAIL"
    print(f"  [{mark}] {board_star}★ + {piece_star}★ → {got}★ (期望 {expect}★)")
    return got == expect


print("=== 升级规则 ===")
ok = [
    run_test(1, 1, 2),
    run_test(1, 2, 3),
    run_test(2, 1, 3),
    run_test(2, 2, 3),
    run_test(5, 3, 6),
    run_test(8, 9, 9),      # 封顶 9
    run_test(9, 1, 9),      # 已满级
]
print(f"\n结果：{sum(ok)}/{len(ok)} 通过")
sys.exit(0 if all(ok) else 1)
