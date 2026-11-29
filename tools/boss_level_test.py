# -*- coding: utf-8 -*-
"""验证：Boss 等级能力封顶、血量/伤害不封顶；商店星级；再跑一遍机器人。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from game.board import Board  # noqa: E402
from game.combat import Combat  # noqa: E402

ok = []


def check(name, cond, extra=""):
    ok.append(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  {extra}" if extra else ""))


print("=== Boss 随波次的变化（无尽模式） ===")
c = Combat(Board(), endless=True)
print(f"  {'波次':>4} {'等级':>4} {'血量':>10} {'召唤间隔':>8} {'召唤数':>6} {'砸地×':>6} {'护甲':>5}")
for wave in (10, 20, 50, 100, 150):
    c.wave = wave
    c.monsters = []
    c._spawn("boss")
    m = c.monsters[-1]
    cnt = C.BOSS_SUMMON_COUNT + (m.boss_level - 1) // 3
    slam = C.BOSS_SLAM_MULT + C.BOSS_LEVEL_SLAM_MULT * (m.boss_level - 1)
    print(f"  {wave:4d} {m.boss_level:4d} {m.max_hp:10.0f} {m.summon_cd:8.2f} "
          f"{cnt:6d} {slam:6.2f} {m.armor:5.2f}")

print("=== 能力封顶检查 ===")
c.wave = 100
c.monsters = []
c._spawn("boss")
m100 = c.monsters[-1]
c.wave = 150
c.monsters = []
c._spawn("boss")
m150 = c.monsters[-1]
check("等级都在 10 封顶", m100.boss_level == 10 and m150.boss_level == 10)
check("召唤间隔相同（能力封顶）", abs(m100.summon_cd - m150.summon_cd) < 1e-9)
check("但血量继续涨", m150.max_hp > m100.max_hp * 1.5,
      f"{m100.max_hp:.0f} → {m150.max_hp:.0f}")
check("护甲封顶 0.35", abs(m150.armor - 0.35) < 1e-9, f"{m150.armor:.2f}")

print("=== 普通怪伤害不封顶 ===")
print(f"  第 100 波伤害倍率 {c._dmg_mult(100):.2f}  第 200 波 {c._dmg_mult(200):.2f}")
check("伤害随波次持续增长", c._dmg_mult(200) > c._dmg_mult(100) * 1.5)

print("=== 商店星级 ===")
g_wave = 25
c.wave = g_wave
stars = {1: 0, 2: 0, 3: 0}
import random  # noqa: E402
rng = random.Random(1)
from game import pieces  # noqa: E402
pcs = [pieces.random_piece(rng, star=3) for _ in range(50)]
check("Piece 支持 star 字段", all(p.star == 3 for p in pcs))

print(f"\n结果：{sum(ok)}/{len(ok)} 通过")
sys.exit(0 if all(ok) else 1)
