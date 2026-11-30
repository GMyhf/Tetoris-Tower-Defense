"""自动试玩机器人：用一个"普通玩家"水平的策略跑到死，用来快速检查数值平衡。

策略：
  · 永远买得起的最便宜方块（省钱、多铺）
  · 放到"这一列当前最高点最低"的位置，让塔尽量宽而平
用法： python tools/balance_bot.py [局数]
"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from main import Game  # noqa: E402


def column_top(board, x):
    tops = [y for (cx, y) in board.blocks if cx == x]
    return min(tops) if tops else C.PLATFORM_ROW


def play_one(seed):
    g = Game(seed=seed)
    g.start_game()
    placements = 0

    for _ in range(60 * 2400):
        if g.phase == "pick" and g.piece is None:
            afford = [j for j, ch in enumerate(g.choices) if g.gold >= ch["cost"]]
            if afford:
                # 真人不会只买最便宜的（那会是治疗塔），优先买能打的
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
                        # 优先放在"当前最高点最低"的列（y 大 = 矮），让塔宽而平；
                        # 能合体再加分
                        score = column_top(g.board, x) + (10 if r.get("merge") else 0)
                        if best is None or score > best[0]:
                            best = (score, r)
                    if best is not None:
                        p.x, p.y = best[1]["x"], best[1]["y"]
                        g._settle()
                        placements += 1
                    else:
                        g.confirm_choice  # 没地方放，等下一轮
                        g.piece = None
                        g.phase = "pick"
                        g.piece_cost = 0
        g.update(1 / 60)
        if g.combat.state in ("lost", "won"):
            break

    return g, placements


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    results = []
    for i in range(rounds):
        g, n = play_one(100 + i)
        results.append((g.combat.state, g.combat.wave, n, g.hp))
        print(f"第 {i + 1} 局: {g.combat.state}  波次 {g.combat.wave}  "
              f"放置 {n} 块  核心血量 {g.hp}  场上 {g.board.count()} 格")
    pygame.quit()
    avg = sum(r[1] for r in results) / len(results)
    print(f"平均撑到第 {avg:.1f} 波（共 {C.WAVE_TOTAL} 波）")


if __name__ == "__main__":
    main()
