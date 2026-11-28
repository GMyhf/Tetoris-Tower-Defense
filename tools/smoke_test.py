"""无窗口自检：验证规则逻辑 + 生成截图。

用法：
    .venv\\Scripts\\python.exe tools\\smoke_test.py

它会做两件事：
  1. 用构造出来的棋盘逐条断言《规则说明书》第 4 章的重心判定规则；
  2. 在 dummy 视频驱动下跑一段真实游戏，把画面存成 PNG 供人工检查。
"""

import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import pygame  # noqa: E402

from game import config as C  # noqa: E402
from game import pieces  # noqa: E402
from game.board import Board  # noqa: E402

OUT_DIR = os.path.join(ROOT, "screenshots")
FAILS = []


def check(name, cond, detail=""):
    if cond:
        print(f"  [PASS] {name}")
    else:
        print(f"  [FAIL] {name}  {detail}")
        FAILS.append(name)


def solid_column(board, x, top_y, bottom_y):
    for y in range(top_y, bottom_y + 1):
        board.blocks[(x, y)] = {"kind": "ranged", "center": (x + 0.5, y + 0.5)}


def test_rules():
    print("\n=== 规则自检 ===")

    # 1. 竖直 I 落在单根柱子上 → 稳定
    b = Board()
    solid_column(b, 16, 17, 19)
    check("单柱承接竖直 I 判定为稳定", b.evaluate([(0, 0), (0, 1), (0, 2), (0, 3)], 16, 13)[0])

    # 2. 横 I 只有最左一格有支撑 → 重心偏出，判定倾倒
    b = Board()
    b.blocks[(16, 14)] = {"kind": "ranged", "center": (16.5, 14.5)}
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0), (3, 0)], 16, 13)
    check("单点支撑的横 I 判定为倾倒", (not ok) and reason == "倾倒", f"reason={reason}")

    # 3. 同样的横 I 架在两端柱子上 → 跨洞架桥，稳定
    b = Board()
    b.blocks[(16, 14)] = {"kind": "ranged", "center": (16.5, 14.5)}
    b.blocks[(19, 14)] = {"kind": "ranged", "center": (19.5, 14.5)}
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0), (3, 0)], 16, 13)
    check("跨空架桥判定为稳定", ok, f"reason={reason}")

    # 4. 落进镂空 → 跌落
    b = Board()
    b.holes.add(16)
    y = b.landing_y([(0, 0)], 16, 0)
    ok, reason = b.evaluate([(0, 0)], 16, y)
    check("掉进镂空判定为跌落", (not ok) and reason == "跌落", f"y={y} reason={reason}")

    # 5. 落出建造区 → 越界
    b = Board()
    y = b.landing_y([(0, 0), (1, 0), (2, 0), (3, 0)], 27, 0)
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0), (3, 0)], 27, y)
    check("落出建造区判定为越界", (not ok) and reason == "越界", f"reason={reason}")

    # 6. 平地放置 → 通过
    b = Board()
    y = b.landing_y([(0, 0), (1, 0), (0, 1), (1, 1)], 15, 0)
    ok, reason = b.evaluate([(0, 0), (1, 0), (0, 1), (1, 1)], 15, y)
    check("O 块落在平地判定为稳定", ok, f"reason={reason}")

    # 7. 重心的镜像情形：只有右侧有支撑，重心偏左出界 → 倾倒
    b = Board()
    b.blocks[(18, 14)] = {"kind": "ranged", "center": (18.5, 14.5)}
    check("重心偏出支撑区间左侧判定为倾倒",
          not b.is_stable([(16, 13), (17, 13), (18, 13)]))

    # 8. 整体倾覆：每一块单独看都稳，但层层往外叠，整片重心偏出底座
    b = Board()
    for c in ((21, 19), (21, 18), (22, 18)):
        b.blocks[c] = {"kind": "ranged", "center": (0, 0)}
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0)], 21, 17)
    check("单块都稳但整体重心偏出底座 → 倾覆", (not ok) and reason == "倾覆", f"reason={reason}")

    # 9. 同样的结构，底座够宽 → 不倾覆
    b = Board()
    for c in ((21, 19), (22, 19), (23, 19), (21, 18), (22, 18)):
        b.blocks[c] = {"kind": "ranged", "center": (0, 0)}
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0)], 21, 17)
    check("底座足够宽时同样的结构不倾覆", ok, f"reason={reason}")


def test_render():
    print("\n=== 渲染自检 ===")
    from main import Game

    os.makedirs(OUT_DIR, exist_ok=True)
    game = Game(seed=20240601, headless=True)

    # 第一张：正常游玩若干块，检查地基/方块/核心/HUD 的画法
    for _ in range(9):
        if game.rng.random() < 0.5:
            game.move(game.rng.choice([-1, 1]))
        game.hard_drop()
    game.update(0.016)
    game.draw()
    p1 = os.path.join(OUT_DIR, "shot_1_play.png")
    pygame.image.save(game.screen, p1)
    print(f"  已保存 {p1}")
    print(f"  已放置 {game.placed} 块，碎裂 {game.shattered} 块，金币 {game.gold}")

    # 第二张：悬挑预览（红叉），验证 4.2 的落点预览
    game.board = Board()
    solid_column(game.board, 14, 17, 19)
    game.piece = pieces.Piece("I", ((0, 0), (1, 0), (2, 0), (3, 0)), "ranged", 14, 10)
    game.draw()
    p2 = os.path.join(OUT_DIR, "shot_2_preview.png")
    pygame.image.save(game.screen, p2)
    print(f"  已保存 {p2}")

    ok, reason = game.board.evaluate(game.piece.cells, game.piece.x,
                                     game.board.landing_y(game.piece.cells,
                                                          game.piece.x, game.piece.y))
    check("悬挑预览场景确实会判定失败", not ok, f"reason={reason}")

    pygame.quit()


if __name__ == "__main__":
    test_rules()
    test_render()
    print("\n=== 结论 ===")
    if FAILS:
        print("失败项：" + "、".join(FAILS))
        sys.exit(1)
    print("全部通过")
