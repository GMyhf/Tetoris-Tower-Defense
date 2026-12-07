# -*- coding: utf-8 -*-
"""验证规则 4.5「小人决定功能」：每块只在小人所在格开火，残块失效后不会被核心「复活」。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C, pieces  # noqa: E402
from game.board import Board  # noqa: E402
from game.combat import Combat, Monster  # noqa: E402
from main import Game  # noqa: E402

O = ((0, 0), (1, 0), (0, 1), (1, 1))
I_V = ((0, 0), (0, 1), (0, 2), (0, 3))     # 竖 I：小人在 (x, y + 1)

passed = failed = 0


def check(name, ok, detail=""):
    global passed, failed
    if ok:
        passed += 1
    else:
        failed += 1
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}  {detail}")


def fill_row(board, y, skip=()):
    """用单格冰冻塔把第 y 行补满（每格自成一块，小人就在本格）。"""
    for x in range(C.PLATFORM_X0, C.PLATFORM_X1 + 1):
        if x in skip or (x, y) in board.blocks:
            continue
        pid = board.next_pid
        board.next_pid += 1
        board.blocks[(x, y)] = {"kind": "frost", "star": 1, "pid": pid,
                                "unit": (x, y), "shape": ((0, 0),)}


def resolve(board):
    """走 main.Game._resolve_lines 的真实逻辑。"""
    g = Game(seed=1)
    g.board = board
    g.combat = Combat(board)
    g._resolve_lines()
    return {t["kind"]: t["count"] for t in g.combat.core_turrets}


print("=== 开火 ===")
b = Board()
b.place(pieces.Piece("O", O, "rifle"), 20, C.PLATFORM_ROW - 2)
c = Combat(b)
m = Monster("walk", 20.5, float(C.MARCH_ROW), hp_mult=100)
c.monsters = [m]
hp0 = m.hp
c._tick_towers(0.01)
dmg = C.TOWER["rifle"]["damage"]
check("一块方块一次只出一道光束", len(c.beams) == 1, f"实际 {len(c.beams)} 道")
check("单发伤害仍是一座步枪", abs((hp0 - m.hp) - dmg) < 1e-9, f"伤害 {hp0 - m.hp:.1f}")
x0, y0 = c.beams[0][0], c.beams[0][1]
unit = b.blocks[(20, C.PLATFORM_ROW - 2)]["unit"]
check("光束从小人所在格发出", (x0, y0) == (unit[0] + 0.5, unit[1] + 0.5), f"{(x0, y0)} vs {unit}")
for _ in range(68):                      # 再走 0.68 秒，凑满一个步枪冷却（0.70 秒）
    c._tick_towers(0.01)
check("一个冷却内总输出 = 4 座步枪", abs((hp0 - m.hp) - 4 * dmg) < 1e-9,
      f"伤害 {hp0 - m.hp:.1f}")

print("=== 消行吸收 ===")
b = Board()
top = C.PLATFORM_ROW - 4
b.place(pieces.Piece("I", I_V, "sniper"), C.PLATFORM_X0, top)     # 小人在 top+1
fill_row(b, top + 3, skip={C.PLATFORM_X0})
got = resolve(b)
check("消掉的是非小人格：块不进核心", "sniper" not in got, f"{got}")
check("消掉非小人格后块仍然有效",
      not any(i.get("dead") for i in b.blocks.values() if i["kind"] == "sniper"))

b = Board()
b.place(pieces.Piece("I", I_V, "sniper"), C.PLATFORM_X0, top)
fill_row(b, top + 1, skip={C.PLATFORM_X0})
got = resolve(b)
check("消掉小人格：整块按 4 座塔并入核心", got.get("sniper") == 4, f"{got}")
check("小人被消后残块失效",
      all(i.get("dead") for i in b.blocks.values() if i["kind"] == "sniper"))

fill_row(b, C.PLATFORM_ROW - 1, skip={C.PLATFORM_X0})
got = resolve(b)
check("已失效的残块再被消行，不会进核心复活", "sniper" not in got, f"{got}")

pygame.quit()
print(f"\n结果：{passed}/{passed + failed} 通过")
sys.exit(1 if failed else 0)
