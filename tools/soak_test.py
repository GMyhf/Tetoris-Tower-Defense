"""长时间自动试玩，用来复现闪退（任何异常都会打印完整 traceback）。"""
import os
import sys
import traceback

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from main import Game  # noqa: E402


def bot_step(g):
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
                    score = (min(tops) if tops else C.PLATFORM_ROW) + (10 if r.get("merge") else 0)
                    if best is None or score > best[0]:
                        best = (score, r)
                if best is not None:
                    p.x, p.y = best[1]["x"], best[1]["y"]
                    g._settle()
                else:
                    g.piece = None
                    g.phase = "pick"
                    g.piece_cost = 0


def main():
    rounds = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    for seed in range(rounds):
        g = Game(seed=200 + seed)
        g.start_game()
        try:
            for i in range(60 * 2400):          # 最多 40 分钟游戏时间
                bot_step(g)
                g.update(1 / 60)
                g.draw()
                if g.combat.state in ("lost", "won"):
                    break
            print(f"种子 {200 + seed}: {g.combat.state} 第 {g.combat.wave} 波，"
                  f"{i / 60:.0f} 秒，无异常")
        except Exception:
            print(f"!!! 种子 {200 + seed} 在第 {i / 60:.1f} 秒崩溃：")
            traceback.print_exc()
            return 1
    pygame.quit()
    return 0


if __name__ == "__main__":
    sys.exit(main())
