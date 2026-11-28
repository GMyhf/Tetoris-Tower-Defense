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
        board.blocks[(x, y)] = {"kind": "rifle", "center": (x + 0.5, y + 0.5)}


def test_rules():
    print("\n=== 规则自检 ===")

    # 1. 竖直 I 落在平台上的单根柱子上 → 稳定
    b = Board()
    solid_column(b, 16, C.PLATFORM_ROW - 2, C.PLATFORM_ROW - 1)
    check("单柱承接竖直 I 判定为稳定",
          b.evaluate([(0, 0), (0, 1), (0, 2), (0, 3)], 16, C.PLATFORM_ROW - 6)[0])

    # 2. 横 I 只有最左一格有支撑 → 坍塌/倾覆已移除，现在允许放置
    b = Board()
    b.blocks[(16, 14)] = {"kind": "rifle", "center": (16.5, 14.5)}
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0), (3, 0)], 16, 13)
    check("悬在半空、没踩到平台的方块判定为失衡", (not ok) and reason == "失衡",
          f"reason={reason}")

    # 3. 同样的横 I 架在两端柱子上 → 跨空架桥，稳定
    b = Board()
    base_y = C.PLATFORM_ROW - 1
    b.blocks[(16, base_y)] = {"kind": "rifle", "center": (16.5, base_y)}
    b.blocks[(19, base_y)] = {"kind": "rifle", "center": (19.5, base_y)}
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0), (3, 0)], 16, base_y - 1)
    check("跨空架桥判定为稳定", ok, f"reason={reason}")

    # 4. 从平台的镂空处掉下去 → 跌落
    b = Board()
    b.holes.add(16)
    y = b.landing_y([(0, 0)], 16, 0)
    ok, reason = b.evaluate([(0, 0)], 16, y)
    check("掉进平台镂空判定为跌落", (not ok) and reason == "跌落", f"y={y} reason={reason}")

    # 5. 落到建造区外 → 越界
    b = Board()
    out_x = C.BUILD_X1 + 1
    y = b.landing_y([(0, 0), (1, 0), (2, 0), (3, 0)], out_x, 0)
    ok, reason = b.evaluate([(0, 0), (1, 0), (2, 0), (3, 0)], out_x, y)
    check("落出建造区判定为越界", (not ok) and reason == "越界", f"reason={reason}")

    # 6. 平台上平放 → 通过
    b = Board()
    y = b.landing_y([(0, 0), (1, 0), (0, 1), (1, 1)], 15, 0)
    ok, reason = b.evaluate([(0, 0), (1, 0), (0, 1), (1, 1)], 15, y)
    check("O 块落在平台上判定为稳定", ok, f"reason={reason}")

    # 7. 重心的镜像情形：只有右侧有支撑，重心偏左出界 → 倾倒
    b = Board()
    b.blocks[(18, 14)] = {"kind": "rifle", "center": (18.5, 14.5)}
    check("重心偏出支撑区间左侧判定为倾倒",
          not b.is_stable([(16, 13), (17, 13), (18, 13)]))

    # 8. 逐层受力：每一块单独看都稳，但整体歪到一边 → 托不住，塌
    b = Board()
    base = C.PLATFORM_ROW - 1
    for c in ((20, base), (20, base - 1), (21, base - 1)):
        b.blocks[c] = {"kind": "rifle", "star": 1}
    arm = [(21, base - 2), (22, base - 2), (23, base - 2), (24, base - 2)]
    plan = b.collapse_plan(arm)
    check("单块都稳但整体歪到一边 → 判定坍塌", bool(plan), f"plan={len(plan)}格")

    # 9. 同样的悬臂，下面一层也铺满 → 有支撑，不塌
    b = Board()
    for x in range(19, 25):
        b.blocks[(x, base)] = {"kind": "rifle", "star": 1}
        b.blocks[(x, base - 1)] = {"kind": "rifle", "star": 1}
    plan = b.collapse_plan(arm)
    check("下面有整层支撑时同样的悬臂不会塌", not plan, f"plan={plan}")

    # 10. 不做滑落补偿：横 I 只有一格压在柱子上 → 直接判定倾倒，不自己挪位
    b = Board()
    solid_column(b, 20, C.PLATFORM_ROW - 2, C.PLATFORM_ROW - 1)
    res = b.simulate_landing([(0, 0), (1, 0), (2, 0), (3, 0)], 17, 0)
    # 坍塌/倾覆已移除：只做重力下落，不做滑落补偿，也不会判失败
    check("站不稳也会落到有支撑的位置，不再判倾倒",
          res["x"] == 17 and res["ok"], f"res={res}")

    # 11. 横向越界仍然失败
    b = Board()
    res = b.simulate_landing([(0, 0), (1, 0), (2, 0), (3, 0)], C.BUILD_X1 + 1, 0)
    check("横向越界时判定失败", (not res["ok"]) and res["reason"] == "越界",
          f"res={res}")

    # 12. 合体：同类型 + 同形状 + 同朝向，完全叠合 → 下方整组格子升星
    b = Board()
    o = ((0, 0), (1, 0), (0, 1), (1, 1))
    r1 = b.simulate_landing(o, 22, 0, "rifle")
    check("O 块正常落地（不应误判合体）", r1["ok"] and not r1.get("merge"), f"res={r1}")
    b.place(pieces.Piece("O", o, "rifle"), r1["x"], r1["y"])
    r2 = b.simulate_landing(o, 22, 0, "rifle")
    check("同类型同形状叠在上面会触发合体", bool(r2.get("merge")), f"res={r2}")
    if r2.get("merge"):
        b.upgrade(r2["merge"])
        check("合体后被覆盖的格子全部升星",
              all(b.blocks[c]["star"] == 2 for c in r2["merge"]))

    # 13. 形状不同的方块叠上去不该合体
    b = Board()
    r1 = b.simulate_landing(o, 22, 0, "rifle")
    b.place(pieces.Piece("O", o, "rifle"), r1["x"], r1["y"])
    r3 = b.simulate_landing(((0, 0), (0, 1), (0, 2), (0, 3)), 22, 0, "rifle")
    check("形状不同的方块不会合体", not r3.get("merge"), f"res={r3}")

    # 13b. 形状相同但类型不同（治疗叠远程）也不该合体
    b = Board()
    r1 = b.simulate_landing(o, 22, 0, "rifle")
    b.place(pieces.Piece("O", o, "rifle"), r1["x"], r1["y"])
    r4 = b.simulate_landing(o, 22, 0, "heal")
    check("类型不同的方块不会合体", not r4.get("merge"), f"res={r4}")

    # 13c. 几块拼出来的"形似轮廓"不算合体（两根 I 拼出 2x2 凹口）
    b = Board()
    for x in (20, 21, 22, 23):
        b.blocks[(x, 14)] = {"kind": "rifle", "star": 1, "pid": 0}
        b.blocks[(x, 15)] = {"kind": "rifle", "star": 1, "pid": 1}
    r5 = b.simulate_landing(o, 20, 0, "rifle")
    check("几块方块拼出来的轮廓不算合体", not r5.get("merge"), f"res={r5}")

    # 13d. 全部 7 种形状 × 所有朝向，同形状叠同形状都必须能合体
    #      （S/Z 这类带缺口的形状会咬合进凹槽，偏移量不等于方块高度）
    fails = []
    for name, variants in pieces.VARIANTS.items():
        for vi, cs in enumerate(variants):
            bb = Board()
            r1 = bb.simulate_landing(cs, 19, 0, "frost")
            bb.place(pieces.Piece(name, cs, "frost"), r1["x"], r1["y"])
            r2 = bb.simulate_landing(cs, 19, 0, "frost")
            if not r2.get("merge"):
                fails.append(f"{name}{vi}")
    check("所有形状同形状叠放都能合体", not fails, f"不合体: {fails}")

    # 15. 落位不会自己横移：任何情况下 x 都必须等于玩家选的列
    b = Board()
    for x in range(C.BUILD_X0, C.BUILD_X1 + 1):
        for y in range(C.PLATFORM_ROW - 1, C.PLATFORM_ROW - 1 - ((x - C.BUILD_X0) % 3 + 1), -1):
            b.blocks[(x, y)] = {"kind": "rifle", "star": 1, "pid": x}
    moved = []
    for name, variants in pieces.VARIANTS.items():
        for cells in variants:
            for ax in range(C.BUILD_X0, C.BUILD_X1 + 1):
                r = b.simulate_landing(cells, ax, 0, "rifle")
                if r["x"] != ax:
                    moved.append((name, ax, r["x"]))
    check("落位不会自动横移", not moved, f"{len(moved)} 例")

    # 16. 旋转：四种朝向互不相同，转四次回到原形状
    cells = ((1, 0), (0, 1), (1, 1), (2, 1))
    seen = {tuple(sorted(cells))}
    cur = cells
    for _ in range(3):
        cur = pieces.rotate_cells(cur, True)
        seen.add(tuple(sorted(cur)))
    check("旋转会产生 4 种不同朝向", len(seen) == 4, f"{len(seen)} 种")
    back = pieces.rotate_cells(cur, True)   # 第 4 次
    check("转四次回到原形状",
          tuple(sorted(back)) == tuple(sorted(cells)), "不一致")

    b = Board()
    solid_column(b, 16, C.PLATFORM_ROW - 7, C.PLATFORM_ROW - 1)
    check("细高比超限时判定坍塌", bool(b.collapse_plan([(16, C.PLATFORM_ROW - 8)])),
          f"plan={b.collapse_plan([(16, C.PLATFORM_ROW - 8)])}")


def test_render():
    print("\n=== 渲染自检 ===")
    from main import Game

    os.makedirs(OUT_DIR, exist_ok=True)
    game = Game(seed=20240601, headless=True)

    # 第一张：正常游玩若干块，检查平台/方块/核心/HUD 的画法
    for _ in range(9):
        game.confirm_choice()          # 三选一：直接选第一张
        if game.rng.random() < 0.5:
            game.move(game.rng.choice([-1, 1]))
        game.hard_drop()
    game.update(0.016)
    game.draw()
    p1 = os.path.join(OUT_DIR, "shot_1_play.png")
    pygame.image.save(game.screen, p1)
    print(f"  已保存 {p1}")
    print(f"  已放置 {game.placed} 块，碎裂 {game.shattered} 块，金币 {game.gold}")

    # 第二张：站不住的落位预览（红叉标出没有支撑的格子）
    game.board = Board()
    solid_column(game.board, 20, C.PLATFORM_ROW - 2, C.PLATFORM_ROW - 1)
    game.piece = pieces.Piece("I", ((0, 0), (1, 0), (2, 0), (3, 0)), "catapult", 17, 10)
    game.draw()
    p2 = os.path.join(OUT_DIR, "shot_2_preview.png")
    pygame.image.save(game.screen, p2)
    print(f"  已保存 {p2}")

    res = game.board.simulate_landing(game.piece.cells, game.piece.x, game.piece.y,
                                      game.piece.kind)
    check("落位不再因重心不稳而失败", res["ok"], f"res={res}")

    pygame.quit()


def test_combat():
    print("\n=== 战斗自检 ===")
    from main import Game

    g = Game(seed=5, sandbox=True)
    for kind, x in (("rifle", 15), ("catapult", 17), ("heal", 21), ("sniper", 23)):
        p = pieces.Piece("O", ((0, 0), (1, 0), (0, 1), (1, 1)), kind)
        r = g.board.simulate_landing(p.cells, x, 0, kind)
        if r["ok"] and not r.get("merge"):
            g.board.place(p, r["x"], r["y"])
    g.piece = None
    g._spawn = lambda: None

    for _ in range(60 * 40):
        g.update(1 / 60)

    c = g.combat
    print(f"  40 秒后：波次 {c.wave}，状态 {c.state}，击杀 {c.kills}，金币 {g.gold}")
    check("波次会自动开始", c.wave >= 1, f"wave={c.wave}")
    check("塔能击杀怪物", c.kills > 0, f"kills={c.kills}")
    check("击杀会产出金币", g.gold > C.START_GOLD, f"gold={g.gold}")

    pygame.quit()


def test_input():
    """把每个键都按一遍，确认不会抛异常（曾经 R 会让 draw 里引用未定义的 dt）。"""
    print("\n=== 输入自检 ===")
    from main import Game

    g = Game(seed=3, sandbox=True)
    g.start_game()          # 跳过开始界面
    keys = [pygame.K_LEFT, pygame.K_RIGHT, pygame.K_UP, pygame.K_DOWN,
            pygame.K_SPACE, pygame.K_RETURN]
    err = None
    try:
        for i in range(700):
            pygame.event.post(pygame.event.Event(
                pygame.KEYDOWN, {"key": keys[i % len(keys)], "mod": 0, "unicode": ""}))
            g.handle_events()
            g.update(1 / 60)
            g.draw()
    except Exception as exc:          # noqa: BLE001
        import traceback
        traceback.print_exc()
        err = exc
    check("按遍所有键（全方向键操作）不崩溃", err is None, str(err))

    # 单独验证一次旋转
    game = Game(seed=5, sandbox=True)
    game.confirm_choice()
    before = game.piece.cells
    ok = game.rotate(True)
    check("↑ 键调用的 rotate() 能改变形状",
          ok and game.piece.cells != before, f"rot={game.piece.rot}")

    # 数字键 1/2/3 直接购买
    game = Game(seed=11, sandbox=True)
    game.start_game()
    want = game.choices[1]["piece"].kind
    pygame.event.post(pygame.event.Event(
        pygame.KEYDOWN, {"key": pygame.K_2, "mod": 0, "unicode": "2"}))
    game.handle_events()
    check("按数字键 2 直接进入下落阶段",
          game.phase == "fall" and game.piece is not None, f"phase={game.phase}")
    check("按数字键买到的就是第 2 张卡",
          game.piece is not None and game.piece.kind == want,
          f"{game.piece.kind if game.piece else None} != {want}")

    pygame.quit()


def test_catapult():
    """投石车：抛射 → 落地 → 范围伤害。"""
    print("\n=== 投石车自检 ===")
    from game.combat import Combat, Monster

    b = Board()
    b.blocks[(19, 16)] = {"kind": "catapult", "star": 1, "pid": 0}
    c = Combat(b)
    a = Monster("walk", 22.0, 19.0)     # 落点目标
    near = Monster("walk", 22.6, 19.0)  # 溅射范围内
    far = Monster("walk", 32.0, 19.0)   # 射程外，且不准它走过来
    far.speed = 0.0
    c.monsters = [a, near, far]
    hp0 = (a.hp, near.hp, far.hp)
    for _ in range(180):
        c.update(1 / 60)

    check("投石能命中目标", a.hp < hp0[0], f"{hp0[0]} -> {a.hp:.0f}")
    check("投石有范围溅射", near.hp < hp0[1], f"{hp0[1]} -> {near.hp:.0f}")
    check("范围外不会被溅射", far.hp == hp0[2], f"{far.hp:.0f}")
    check("落点会生成扬尘特效", len(c.blasts) >= 1, f"{len(c.blasts)}")

    # 打飞行怪：怪在半空被打死后，石头要落到地面才爆，不能飘在空中炸
    b2 = Board()
    b2.blocks[(19, 16)] = {"kind": "catapult", "star": 1, "pid": 0}
    c2 = Combat(b2)
    fly = Monster("fly", 24.0, 8.0)
    c2.monsters = [fly]
    for _ in range(30):
        c2.update(1 / 60)
    check("投石会朝飞行怪开火", len(c2.shells) == 1, f"{len(c2.shells)}")

    fly.hp = 0
    fly.alive = False
    blast_y = None
    for _ in range(200):
        c2.update(1 / 60)
        if c2.blasts:
            blast_y = c2.blasts[-1][1]
            break
    check("飞行目标死后石头落到地面才爆",
          blast_y is not None and abs(blast_y - C.MARCH_ROW) < 0.01, f"blast_y={blast_y}")

    # 目标死亡后弹道必须连续：不能"瞬移"到新落点（曾经会猛折一下）
    b3 = Board()
    b3.blocks[(19, 16)] = {"kind": "catapult", "star": 1, "pid": 0}
    c3 = Combat(b3)
    fly3 = Monster("fly", 26.0, 7.0)
    c3.monsters = [fly3]
    for _ in range(24):
        c3.update(1 / 60)
    sh3 = c3.shells[0]
    fly3.hp = 0
    fly3.alive = False
    prev = (sh3["x"], sh3["y"])
    jump = 0.0
    for _ in range(200):
        c3.update(1 / 60)
        jump = max(jump, ((sh3["x"] - prev[0]) ** 2
                          + (sh3["y"] - prev[1]) ** 2) ** 0.5)
        prev = (sh3["x"], sh3["y"])
        if c3.blasts:
            break
    check("目标死后弹道连续（无瞬移）", jump < 1.0, f"单帧最大位移={jump:.2f} 格")


def test_controls():
    """狂怒继承 + 整块拆除。"""
    print("\n=== 控制自检 ===")
    from game.combat import Combat, Monster
    from game import config as C
    from game import pieces
    from main import Game

    # 狂怒之后才出场的怪也必须是狂怒的
    c = Combat(Board())
    c.state, c.wave, c.wave_timer = "wave", 5, 0.001
    c.queue = ["walk"]
    c.update(1 / 60)
    c.queue = ["walk", "fly"]
    c.spawn_timer = 0.0
    for _ in range(30):
        c.update(1 / 60)
    late = [m for m in c.monsters]
    check("狂怒后出场的怪也是狂怒的",
          bool(late) and all(m.enraged for m in late),
          f"{[(m.kind, m.enraged) for m in late]}")

    # 飞行怪必须能真的打到核心（曾经飞到位就悬停不动）
    c2 = Combat(Board())
    c2.state, c2.wave, c2.wave_timer = "wave", 3, 30.0
    c2.monsters = [Monster("fly", 10.0, C.MARCH_ROW - 12.0)]
    hp0 = c2.hp
    for _ in range(int(60 * 12)):
        c2.update(1 / 60)
    check("飞行怪能打到核心", c2.hp < hp0, f"{hp0:.0f} -> {c2.hp:.0f}")

    # 右键拆除：一次拆掉整块（4 格），不是一格
    g = Game(seed=5, sandbox=True)
    g.start_game()
    o = ((0, 0), (1, 0), (0, 1), (1, 1))
    r = g.board.simulate_landing(o, 19, 0, "rifle")
    g.board.place(pieces.Piece("O", o, "rifle"), r["x"], r["y"])
    cell = next(iter(g.board.blocks))
    src, sc, cam_x = g._camera()
    sp = (cam_x + (cell[0] * C.CELL + 16) * sc,
          (cell[1] * C.CELL + 16 - src.top) * sc)
    g.demolish_at(sp)
    check("右键一次拆掉整块", g.board.count() == 0, f"剩余 {g.board.count()} 格")
    check("拆除会返还金币", g.gold > C.START_GOLD, f"金币 {g.gold}")

    pygame.quit()


if __name__ == "__main__":
    test_rules()
    test_render()
    test_input()
    test_combat()
    test_catapult()
    test_controls()
    print("\n=== 结论 ===")
    if FAILS:
        print("失败项：" + "、".join(FAILS))
        sys.exit(1)
    print("全部通过")
