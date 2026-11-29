# -*- coding: utf-8 -*-
"""无尽模式自检：血量曲线、无通关、计分、核心塔合并。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from game.board import Board  # noqa: E402
from game.combat import Combat, Monster  # noqa: E402
from main import Game  # noqa: E402

ok = []


def check(name, cond, extra=""):
    ok.append(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  {extra}" if extra else ""))


print("=== 血量曲线对比 ===")
camp = Combat(Board())
endl = Combat(Board(), endless=True)
for w in (1, 10, 20, 50, 100):
    print(f"  第 {w:3d} 波：关卡 {camp._hp_mult(w):8.1f}×   无尽 {endl._hp_mult(w):8.1f}×")

print("=== 伤害曲线 ===")
for w in (1, 20, 50, 100):
    print(f"  第 {w:3d} 波：关卡 {camp._dmg_mult(w):.2f}×   无尽 {endl._dmg_mult(w):.2f}×")
check("无尽怪物伤害随波次上涨", endl._dmg_mult(50) > endl._dmg_mult(1) * 2)
check("关卡伤害恒定", camp._dmg_mult(100) == 1.0)

print("=== 消行倍率不封顶 ===")
endl.clears = 100
print(f"  无尽 100 次消行倍率 {endl.damage_mult():.2f}×（关卡封顶 {C.CLEAR_MULT_CAP}）")
check("无尽消行倍率超过封顶值", endl.damage_mult() > C.CLEAR_MULT_CAP)
camp.clears = 100
check("关卡仍然封顶", camp.damage_mult() <= C.CLEAR_MULT_CAP + 1e-6)

print("=== 核心塔合并 ===")
b = Board()
c = Combat(b, endless=True)
for _ in range(300):
    c.absorb({"kind": "rifle", "star": 1})
check("300 座同型塔合并成 1 组", len(c.core_turrets) == 1,
      f"实际 {len(c.core_turrets)} 组")
check("合并组记录了数量", c.core_turrets[0]["count"] == 300)

print("=== 无尽模式不会通关 ===")
g = Game(seed=1)
g.endless = True
g.start_game()
g.combat.endless = True
g.combat.wave = 20
g.combat.state = "cleared"
g.combat.gap_timer = 0.01
g.combat.queue = []
g.combat.monsters = []
for _ in range(5):
    g.combat.update(1 / 60)
check("第 20 波之后不会进入 won", g.combat.state != "won",
      f"状态 {g.combat.state}")

print("=== 计分 ===")
c2 = Combat(Board(), endless=True)
c2.wave = 5
c2.clears = 0
c2.register_clears(1)
expect_clear = C.SCORE_CLEAR_RATE * 1 * 5
check("消行加分", c2.score == expect_clear, f"{c2.score} vs {expect_clear}")

m = Monster("walk", 10, float(C.MARCH_ROW), 3.0)
m.hp = 0
c2.monsters = [m]
c2._collect_dead()
check("击杀加分", c2.score > expect_clear, f"总分 {c2.score}")

print(f"\n结果：{sum(ok)}/{len(ok)} 通过")
sys.exit(0 if all(ok) else 1)
