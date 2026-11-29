# -*- coding: utf-8 -*-
"""确认两种模式的成长曲线互不影响。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from game.board import Board  # noqa: E402
from game.combat import Combat  # noqa: E402

camp = Combat(Board(), endless=False)
endl = Combat(Board(), endless=True)

print("=== 每波血量倍率 ===")
print(f"{'波次':>4} {'关卡':>10} {'无尽':>10}")
for w in (1, 10, 20, 30, 50, 100):
    print(f"{w:4d} {camp._hp_mult(w):10.2f} {endl._hp_mult(w):10.2f}")

print("\n=== 每波伤害倍率（普通怪）===")
print(f"{'波次':>4} {'关卡':>10} {'无尽':>10}")
for w in (1, 10, 20, 50, 100):
    print(f"{w:4d} {camp._dmg_mult(w):10.2f} {endl._dmg_mult(w):10.2f}")

print("\n=== Boss 实际伤害（含技能加成）===")
for wave in (10, 20):
    for c, tag in ((camp, "关卡"), (endl, "无尽")):
        c.wave = wave
        c.monsters = []
        c._spawn("boss")
        m = c.monsters[-1]
        base = m.dmg * c.params["dmg"] * c._dmg_mult(wave)
        extra = (1.0 + C.BOSS_DMG_GROWTH * max(0, wave - 1)) if c.endless else 1.0
        print(f"  第 {wave:2d} 波 {tag}: 基础 {base:7.1f} × 额外 {extra:.2f} = {base*extra:7.1f}")

ok = []
ok.append(camp._dmg_mult(100) == 1.0)
ok.append(endl._dmg_mult(100) > 1.0)
ok.append(camp._hp_mult(20) != endl._hp_mult(20))
print(f"\n关卡伤害恒为 1: {camp._dmg_mult(100) == 1.0}")
print(f"两条血量曲线不同: {camp._hp_mult(20) != endl._hp_mult(20)}")
sys.exit(0 if all(ok) else 1)
