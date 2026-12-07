# -*- coding: utf-8 -*-
"""录制详细功能演示视频（第二版：修正镜头时机与怪物站位）。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import imageio  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

import game.view as V  # noqa: E402
from game import config as C, pieces  # noqa: E402
from game.combat import Monster  # noqa: E402
from main import Game  # noqa: E402

FPS = 30
O_CELLS = ((0, 0), (1, 0), (0, 1), (1, 1))
I_CELLS = ((0, 0), (1, 0), (2, 0), (3, 0))
T_CELLS = ((1, 0), (0, 1), (1, 1), (2, 1))

_writer = None
_frame_no = 0


def frame(surface):
    global _frame_no
    buf = pygame.image.tostring(surface, "RGB")
    _writer.append_data(np.frombuffer(buf, dtype=np.uint8).reshape(
        C.HEIGHT, C.WIDTH, 3))
    _frame_no += 1


def caption(surface, title, sub=""):
    """字幕放在顶部：地面那一带要留给怪物，底部不能挡。"""
    if not title:
        return
    font_t = V.get_font(25, True)
    font_s = V.get_font(16)
    tl = font_t.render(title, True, (255, 226, 140))
    sl = font_s.render(sub, True, (196, 206, 226)) if sub else None
    h = 44 + (23 if sub else 0)
    bw = 1000               # 右侧 280px 留给商店
    bar = pygame.Surface((bw, h), pygame.SRCALPHA)
    bar.fill((8, 10, 16, 218))
    surface.blit(bar, (0, 0))
    pygame.draw.line(surface, (255, 210, 110), (0, h), (bw, h), 2)
    surface.blit(tl, (bw // 2 - tl.get_width() // 2, 7))
    if sl:
        surface.blit(sl, (bw // 2 - sl.get_width() // 2, 37))


def new_game(endless=False, seed=3):
    g = Game(seed=seed)
    g.endless = endless
    g.start_game()
    g.gold = 9999
    g.piece = None
    g.phase = "pick"
    return g


def place(g, name, cells, kind, star, x, y):
    g.board.place(pieces.Piece(name, cells, kind, star=star), x, y)


def spawn_at(g, kind, x, hp=4000):
    m = Monster(kind, float(x), float(C.MARCH_ROW))
    m.hp = m.max_hp = hp
    g.combat.monsters.append(m)
    return m


def keep_population(g, plan, hp=4000):
    """按 plan 补齐怪物，保证镜头里一直有目标。"""
    for kind, xs in plan:
        alive = sum(1 for m in g.combat.monsters if m.kind == kind)
        if alive < len(xs):
            x = xs[alive % len(xs)]
            spawn_at(g, kind, x, hp)


def run(g, seconds, title, sub="", step=None, plan=None, hp=4000):
    total = int(seconds * FPS)
    dt = 1.0 / FPS
    for i in range(total):
        if step is not None:
            step(g, i)
        if plan is not None:
            keep_population(g, plan, hp)
        g.update(dt)
        g.draw()
        caption(g.screen, title, sub)
        frame(g.screen)


# ------------------------------------------------------------------ 镜头
def scene_intro():
    surf = pygame.Surface((C.WIDTH, C.HEIGHT))
    f_big = V.get_font(64, True)
    f_mid = V.get_font(24, True)
    f_sm = V.get_font(18)
    t1 = f_big.render("塔防俄罗斯方块", True, (255, 210, 110))
    t2 = f_mid.render("功能演示", True, (230, 236, 246))
    t3 = f_sm.render("计算概论 B · 课程大作业", True, (150, 160, 180))
    for _ in range(int(3.0 * FPS)):
        surf.fill((10, 12, 18))
        surf.blit(t1, (C.WIDTH // 2 - t1.get_width() // 2, 240))
        surf.blit(t2, (C.WIDTH // 2 - t2.get_width() // 2, 350))
        surf.blit(t3, (C.WIDTH // 2 - t3.get_width() // 2, 400))
        frame(surf)


def scene_title():
    g = Game(seed=1)
    surf = g.screen
    for i in range(int(8 * FPS)):
        t = i / FPS
        d = "normal" if t < 3 else ("hard" if t < 4.6 else "normal")
        V.draw_title(surf, t, d, t > 5.2)
        caption(surf, "标题页：← → 切换难度，↑ ↓ 切换模式",
                "无尽模式下难度固定为普通（胶囊变灰）")
        frame(surf)


def scene_build():
    """买块 → 设列 → 空格落底（调用游戏自己的 hard_drop）。"""
    g = new_game(seed=5)
    g.combat.skip_to(1, prep=10.0)
    st = {"n": 0, "age": 0}

    def step(gg, i):
        if gg.piece is None:
            if gg.phase == "pick" and gg.choices and st["age"] <= 0:
                gg.confirm_choice(st["n"] % 3)
                st["n"] += 1
        else:
            st["age"] += 1
            target = C.PLATFORM_X0 + ((st["n"] - 1) * 3) % 9
            gg.piece.x = max(C.BUILD_X0,
                             min(C.BUILD_X1 - gg.piece.width() + 1, target))
            if st["age"] >= 10:
                gg.hard_drop()
                st["age"] = -6

    run(g, 9, "买一块方块 → ↑ 旋转 → ← → 移动 → 空格落底",
        "每块方块自带一座塔：形状决定它占多大、放哪", step)


def scene_clear():
    g = new_game(seed=6)
    g.combat.skip_to(2, prep=10.0)
    # O 是 2 格宽：从 14 开始每隔一格放，正好铺满 14~24，留出 25/26
    for k in range(6):
        place(g, "O", O_CELLS, "rifle", 4, C.PLATFORM_X0 + k * 2,
              C.PLATFORM_ROW - 1)
    for k in range(5):
        place(g, "O", O_CELLS, "frost", 3, C.PLATFORM_X0 + k * 2,
              C.PLATFORM_ROW - 3)
    g.combat.state = "wave"
    g.combat.wave = 2
    dropped = {"done": False, "age": 0}

    def step(gg, i):
        # 第 2 秒放一个 O 方块，落到底完成整行
        if not dropped["done"] and i == int(2.0 * FPS) and gg.piece is None:
            # 只剩最右一列（x=26）的空缺，用一根竖着的 I 补上
            p = pieces.Piece("I", pieces.rotate_cells(I_CELLS, True),
                             "rifle", star=3)
            p.x, p.y = C.BUILD_X1, C.PLATFORM_ROW - 9
            gg.piece = p
            gg.phase = "fall"
            gg.piece_cost = 0
            dropped["done"] = True
        elif gg.piece is not None:
            dropped["age"] += 1
            if dropped["age"] >= 12:
                gg.hard_drop()

    run(g, 8, "整行 13 格填满 → 消行 → 塔并入核心",
        "消掉的塔不会消失，而是搬进基地继续开火", step)


def scene_upgrade():
    g = new_game(seed=7)
    g.combat.skip_to(3, prep=10.0)
    place(g, "I", I_CELLS, "tesla", 2, C.PLATFORM_X0, C.PLATFORM_ROW - 1)
    dropped = {"done": False, "age": 0}

    def step(gg, i):
        if not dropped["done"] and i == int(1.5 * FPS) and gg.piece is None:
            p = pieces.Piece("I", I_CELLS, "tesla", star=1)
            p.x, p.y = C.PLATFORM_X0, C.PLATFORM_ROW - 6
            gg.piece = p
            gg.phase = "fall"
            gg.piece_cost = 0
            dropped["done"] = True
        elif gg.piece is not None:
            dropped["age"] += 1
            if dropped["age"] >= 10:
                gg.hard_drop()

    run(g, 8, "同形状叠同形状 = 升级：max(2★, 1★) + 1 = 3★",
        "每升一星：伤害 ×1.35、冷却 ×0.85，上限 9 星", step)


def scene_towers():
    g = new_game(seed=8)
    g.combat.skip_to(4, prep=6.0)
    kinds = ["rifle", "flamer", "frost", "tesla", "sniper", "catapult", "heal"]
    for i, kind in enumerate(kinds):
        place(g, "O", O_CELLS, kind, 6, C.PLATFORM_X0 + i * 2,
              C.PLATFORM_ROW - 1)
    g.combat.state = "wave"
    g.combat.wave = 4
    g.combat.wave_timer = 40.0
    g.combat.queue = []
    plan = [("walk", [6, 8, 10]), ("fly", [30, 33, 35]),
            ("ranged", [22]), ("armor", [26, 28])]
    # 先把怪物放远一点，让塔有射程内的目标
    for kind, xs in plan:
        for x in xs:
            spawn_at(g, kind, x, 2500)
    run(g, 10, "七种塔：步枪 · 投石 · 冰冻 · 火焰 · 电磁 · 狙击 · 治疗",
        "每座塔有自己的射程、冷却与攻击特效", plan=plan, hp=2500)


def scene_status():
    g = new_game(seed=9)
    g.combat.skip_to(5, prep=6.0)
    place(g, "O", O_CELLS, "flamer", 6, C.PLATFORM_X0 + 1, C.PLATFORM_ROW - 1)
    place(g, "O", O_CELLS, "frost", 6, C.PLATFORM_X0 + 4, C.PLATFORM_ROW - 1)
    g.combat.state = "wave"
    g.combat.wave = 5
    g.combat.wave_timer = 40.0
    g.combat.queue = []
    plan = [("walk", [8, 9, 10, 11])]
    for x in plan[0][1]:
        spawn_at(g, "walk", x, 9999)
    run(g, 7, "状态特效：燃烧（每秒 7 伤害）· 减速（移速 45%）",
        "火焰会点火，冰冻会裹霜壳——状态都有可见特效", plan=plan, hp=9999)


def scene_enrage():
    g = new_game(seed=10)
    g.combat.skip_to(6, prep=6.0)
    for i in range(5):
        place(g, "O", O_CELLS, "rifle", 4, C.PLATFORM_X0 + i * 2,
              C.PLATFORM_ROW - 1)
    g.combat.state = "wave"
    g.combat.wave = 6
    g.combat.queue = []
    for i in range(5):
        spawn_at(g, "walk", 8 + i, 9999)
    g.combat.wave_timer = 2.5
    run(g, 6, "波次超时 → 怪物暴走：速度 ×2、无视地形直冲核心",
        "每波限时 45 秒，拖太久会付出代价")


def scene_boss():
    g = new_game(endless=True, seed=12)
    for i in range(6):
        place(g, "O", O_CELLS,
              ["rifle", "sniper", "tesla", "flamer", "frost", "catapult"][i],
              6, C.PLATFORM_X0 + i * 2, C.PLATFORM_ROW - 1)
    g.combat.monsters = []
    g.combat.queue = []
    g.combat.skip_to(10, prep=1.0)     # 直接进 Boss 波
    g.gold = 9999

    def step(gg, i):
        for m in gg.combat.monsters:
            if m.kind == "boss" and m.x > 27:
                m.x = 27.0          # 别让 Boss 从屏幕外慢慢走进来
        if i == int(10 * FPS):
            for m in gg.combat.monsters:
                if m.kind == "boss" and not m.raged:
                    m.raged = True
                    m.speed *= C.BOSS_RAGE_SPEED
                    m.cd *= C.BOSS_RAGE_CD

    run(g, 16, "Boss 战：召唤小怪 · 砸地重击 · 半血狂暴",
        "无尽模式每 10 波一个 Boss，等级越高技能越强", step)


def scene_pause():
    g = new_game(seed=13)
    g.combat.skip_to(3, prep=30.0)
    for i in range(4):
        place(g, "O", O_CELLS, "rifle", 4, C.PLATFORM_X0 + i * 3,
              C.PLATFORM_ROW - 1)

    def step(gg, i):
        gg.paused = True
        t = min(1.0, i / (FPS * 3.5))
        gg.vol["sfx"] = 1.0 - 0.45 * t
        gg.vol["music"] = 0.55 + 0.30 * t

    run(g, 5, "ESC 暂停：菜单 + 两条音量滑条（可鼠标拖动）",
        "- / = 调音效　[ / ] 调音乐　F1 静音　F2 换设备", step)
    g.paused = False


def scene_camera():
    g = new_game(seed=14)
    g.combat.skip_to(8, prep=40.0)
    for k in range(16):
        place(g, "O", O_CELLS, ["rifle", "frost", "sniper", "tesla"][k % 4],
              2, C.PLATFORM_X0 + 2, C.PLATFORM_ROW - 1 - k)
    run(g, 7, "塔越高，相机自动缩放（7 档等比，方块始终是正方形）",
        "世界 44 行，窗口只显示 22 行")


def scene_endless():
    g = new_game(endless=True, seed=15)
    g.combat.skip_to(21, prep=10.0)
    for i in range(6):
        place(g, "O", O_CELLS,
              ["rifle", "sniper", "tesla", "flamer", "frost", "catapult"][i],
              6, C.PLATFORM_X0 + i * 2, C.PLATFORM_ROW - 1)
    g.combat.state = "wave"
    g.combat.wave = 21
    g.combat.wave_timer = 40.0
    g.combat.clears = 18
    g.combat.score = 24680
    g.combat.queue = []
    plan = [("walk", [8, 10, 12]), ("armor", [28, 30])]
    for kind, xs in plan:
        for x in xs:
            spawn_at(g, kind, x, 3000)

    st = {"t": 0, "age": 0}

    def step(gg, i):
        if gg.piece is None:
            if gg.phase == "pick" and gg.choices and i >= st["t"]:
                gg.confirm_choice(0)
                st["t"] = i + 25
                st["age"] = 0
        else:
            st["age"] += 1
            col = C.PLATFORM_X0 + 4 + (st["age"] // 8) % 8
            gg.piece.x = max(C.BUILD_X0,
                             min(C.BUILD_X1 - gg.piece.width() + 1, col))
            if st["age"] >= 10:
                gg.hard_drop()

    run(g, 9, "无尽模式：波次无限、每 10 波一个 Boss、比最高分",
        "商店 10 波后卖 2★、20 波后卖 3★", step, plan=plan, hp=3000)


def scene_outro():
    surf = pygame.Surface((C.WIDTH, C.HEIGHT))
    f_big = V.get_font(56, True)
    f_sm = V.get_font(18)
    t1 = f_big.render("感谢观看", True, (255, 210, 110))
    t2 = f_sm.render("github.com/zoisi7e/jisuangailun-B-dazuoye", True,
                     (160, 170, 190))
    for _ in range(int(3.0 * FPS)):
        surf.fill((10, 12, 18))
        surf.blit(t1, (C.WIDTH // 2 - t1.get_width() // 2, 280))
        surf.blit(t2, (C.WIDTH // 2 - t2.get_width() // 2, 370))
        frame(surf)


def main():
    global _writer
    out = sys.argv[1] if len(sys.argv) > 1 else "运行视频_详细版.mp4"
    pygame.init()
    pygame.display.set_mode((C.WIDTH, C.HEIGHT))
    _writer = imageio.get_writer(out, fps=FPS, codec="libx264", quality=8,
                                 pixelformat="yuv420p", ffmpeg_log_level="error")
    scenes = [("片头", scene_intro), ("标题页", scene_title),
              ("垒塔", scene_build), ("消行", scene_clear),
              ("升级", scene_upgrade), ("七种塔", scene_towers),
              ("状态特效", scene_status), ("暴走", scene_enrage),
              ("Boss 战", scene_boss), ("暂停菜单", scene_pause),
              ("相机缩放", scene_camera), ("无尽模式", scene_endless),
              ("片尾", scene_outro)]
    try:
        for name, fn in scenes:
            print(f"  {name} ... (第 {_frame_no / FPS:.0f} 秒)", flush=True)
            fn()
    finally:
        _writer.close()
        pygame.quit()
    print(f"写出 {out}  {_frame_no / FPS:.0f} 秒  "
          f"{os.path.getsize(out)/1024/1024:.1f} MB")


if __name__ == "__main__":
    main()
