# -*- coding: utf-8 -*-
"""验证：无尽模式固定普通难度、两套最高分互不干扰。"""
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
g.diff_key = "hard"          # 故意选困难
g.start_game()
check("无尽模式用普通难度参数", g.combat.params["core"] == 1000,
      f"core={g.combat.params['core']}")
g.endless = False
g.diff_key = "hard"
g.start_game()
check("关卡模式困难仍生效", g.combat.params["core"] == 750,
      f"core={g.combat.params['core']}")

print("=== 最高分分离 ===")
settings.save({"sfx": 1.0, "music": 0.55, "best": 0, "best_endless": 0})

# 无尽模式打一局，分数写成 best_endless
g2 = Game(seed=2)
g2.endless = True
g2.start_game()
g2.combat.score = 12345
g2.reset()
d = settings.load()
check("无尽分数存进 best_endless", d.get("best_endless") == 12345,
      f"{d.get('best_endless')}")
check("关卡最高分没被污染", d.get("best") == 0, f"{d.get('best')}")

# 关卡模式打一局
g3 = Game(seed=3)
g3.start_game()
g3.combat.score = 777
g3.reset()
d = settings.load()
check("关卡分数存进 best", d.get("best") == 777, f"{d.get('best')}")
check("无尽记录保持不变", d.get("best_endless") == 12345)

# 切模式时读取对应最高分
g4 = Game(seed=4)
check("默认(关卡)读到 best", g4.best == 777, f"{g4.best}")
g4.endless = True
g4.best = int(g4.vol.get(g4._best_key(), 0))
check("切到无尽读到 best_endless", g4.best == 12345, f"{g4.best}")

settings.save({"sfx": 1.0, "music": 0.55, "best": 0, "best_endless": 0})
print("\n结果：%d/%d 通过" % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
