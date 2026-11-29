# -*- coding: utf-8 -*-
"""验证：无尽固定普通难度；只有无尽模式记最高分。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from game import settings  # noqa: E402
from main import Game  # noqa: E402

ok = []


def check(name, cond, extra=""):
    ok.append(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  {extra}" if extra else ""))


print("=== 难度固定 ===")
g = Game(seed=1)
g.endless = True
g.diff_key = "hard"
g.start_game()
check("无尽用普通难度参数", g.combat.params["core"] == 1000,
      f"core={g.combat.params['core']}")
g.endless = False
g.diff_key = "hard"
g.start_game()
check("关卡困难仍生效", g.combat.params["core"] == 750,
      f"core={g.combat.params['core']}")

print("=== 最高分只属于无尽 ===")
settings.save({"sfx": 1.0, "music": 0.55, "best": 0, "best_endless": 0})

g2 = Game(seed=2)
g2.start_game()
g2.combat.score = 888
g2.reset()
d = settings.load()
check("关卡模式不写任何最高分", d.get("best", 0) == 0 and d.get("best_endless", 0) == 0,
      f"best={d.get('best')} best_endless={d.get('best_endless')}")

g3 = Game(seed=3)
g3.endless = True
g3.start_game()
g3.combat.score = 54321
g3.reset()
d = settings.load()
check("无尽分数写进 best_endless", d.get("best_endless") == 54321,
      f"{d.get('best_endless')}")
check("关卡 best 仍是 0", d.get("best", 0) == 0, f"{d.get('best')}")

g4 = Game(seed=4, endless=True)
check("无尽启动时读到最高分", g4.best == 54321, f"{g4.best}")
g4.endless = False
g4.best = int(g4.vol.get(g4._best_key() or "-", 0))
check("关卡模式读到 0（不显示最高分）", g4.best == 0, f"{g4.best}")

settings.save({"sfx": 1.0, "music": 0.55, "best": 0, "best_endless": 0})
print("\n结果：%d/%d 通过" % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
