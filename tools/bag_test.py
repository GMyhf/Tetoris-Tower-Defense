# -*- coding: utf-8 -*-
"""验证保底：长条最大间隔、类型饥饿加权。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pygame  # noqa: E402

from main import Game  # noqa: E402

ok = []


def check(name, cond, extra=""):
    ok.append(cond)
    print(f"  [{'PASS' if cond else 'FAIL'}] {name}" + (f"  {extra}" if extra else ""))


def gaps(names):
    """每种形状两次出现之间的最大间隔。"""
    last = {}
    worst = {}
    for i, n in enumerate(names):
        prev = last.get(n)
        if prev is not None:
            worst[n] = max(worst.get(n, 0), i - prev - 1)
        last[n] = i
    return worst


print("=== 形状 7-bag ===")
g = Game(seed=7)
g.start_game()
names = []
for _ in range(210):
    ch = g._random_choice()
    names.append(ch["piece"].name)

from collections import Counter  # noqa: E402
cnt = Counter(names)
print("  210 次抽取分布:", dict(sorted(cnt.items())))
worst = gaps(names)
print("  每种形状最长缺席次数:", dict(sorted(worst.items())))

check("每种形状都出现过", len(cnt) == 7, f"{len(cnt)} 种")
check("分布均匀（每种 20~40 次）",
      all(20 <= c <= 40 for c in cnt.values()))
check("长条最长缺席 <= 13 次（7-bag 保证）",
      worst.get("I", 0) <= 13, f"I 最长缺席 {worst.get('I')} 次")

print("=== 类型饥饿加权 ===")
g2 = Game(seed=8)
g2.start_game()
kinds = []
for _ in range(140):
    kinds.append(g2._random_choice()["piece"].kind)
kc = Counter(kinds)
print("  140 次类型分布:", dict(sorted(kc.items())))
worst_k = {}
lastk = {}
for i, k in enumerate(kinds):
    prev = lastk.get(k)
    if prev is not None:
        worst_k[k] = max(worst_k.get(k, 0), i - prev - 1)
    lastk[k] = i
print("  每种类型最长缺席:", dict(sorted(worst_k.items())))
check("每种类型都出现过", len(kc) == 7, f"{len(kc)} 种")
check("没有类型缺席超过 25 次", all(v <= 25 for v in worst_k.values()),
      f"最大 {max(worst_k.values())}")

print("\n结果：%d/%d 通过" % (sum(ok), len(ok)))
sys.exit(0 if all(ok) else 1)
