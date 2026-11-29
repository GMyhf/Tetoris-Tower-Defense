# -*- coding: utf-8 -*-
"""用机器人跑无尽模式，看看曲线是否合理（能撑到第几波）。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from main import Game  # noqa: E402


def play(seed, max_wave=60):
    g = Game(seed=seed)
    g.endless = True
    g.start_game()
    for _ in range(60 * 3600):          # 最多 1 小时游戏时间
        if g.phase == "pick" and g.piece is None:
            afford = [j for j, ch in enumerate(g.choices) if g.gold >= ch["cost"]]
            if afford:
                dmg = [k for k in afford if g.choices[k]["piece"].kind != "heal"]
                j = min(dmg or afford, key=lambda k: g.choices[k]["cost"])
                g.confirm_choice(j)
                if g.piece is not None:
                    p = g.piece
                    best = None
                    for x in range(C.BUILD_X0, C.BUILD_X1 + 1):
                        r = g.board.simulate_landing(p.cells, x, 0, p.kind)
                        if not r["ok"]:
                            continue
                        tops = [y for (cx, y) in g.board.blocks if cx == x]
                        sc = (min(tops) if tops else C.PLATFORM_ROW) + (
                            10 if r.get("merge") else 0)
                        if best is None or sc > best[0]:
                            best = (sc, r)
                    if best:
                        p.x, p.y = best[1]["x"], best[1]["y"]
                        g._settle()
                    else:
                        g.piece = None
                        g.phase = "pick"
                        g.piece_cost = 0
        g.update(1 / 60)
        if g.combat.state == "lost":
            break
        if g.combat.wave >= max_wave:
            break
    return g.combat.wave, g.combat.score, g.combat.state


if __name__ == "__main__":
    for seed in (301, 302):
        wave, score, st = play(seed)
        print(f"种子 {seed}: 撑到第 {wave} 波，分数 {score:,}，状态 {st}")
    pygame.quit()
