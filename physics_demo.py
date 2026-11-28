"""物理沙盒：用真正的刚体模拟复刻《物理方块塔防》的堆叠手感。

和 main.py 的区别：
  main.py  —— 格子离散判定（重心/倾覆/滑落），行为可预测但"假"
  本文件   —— pymunk 刚体物理：方块会真的倾斜、打滑、翻倒、滚下底座

规则对应用：
  · 底座只有 10 格宽，方块滚出底座就掉下去消失
  · 每一格都是独立单位（本文件先把刚性做对，塔的攻击后面接）
  · 方块落到哪儿就是哪儿，不再"滑一格"这种补偿

运行：
    .venv\\Scripts\\python.exe physics_demo.py
自检（无窗口跑 1200 步）：
    .venv\\Scripts\\python.exe physics_demo.py --test
"""

import os
import random
import sys

import pygame
import pymunk

from game import config as C
from game import pieces, view

CELL = C.CELL
PLAT_X0 = C.BUILD_X0 * CELL
PLAT_X1 = (C.BUILD_X1 + 1) * CELL
PLAT_Y = C.GROUND_ROW * CELL          # 底座上表面
FLOOR_FRICTION = 0.98
BLOCK_FRICTION = 0.92
BLOCK_ELASTICITY = 0.0
GRAVITY = 1000.0

KILL_Y = PLAT_Y + 170                 # 掉到这条线以下就消失


class PhysPiece:
    """一块方块的物理表示：一个刚体 + 若干个格子形状。"""

    def __init__(self, kind, cells, cx, cy, star=1):
        self.kind = kind
        self.cells = cells
        self.star = star

        w = max(dx for dx, _ in cells) + 1
        h = max(dy for _, dy in cells) + 1
        n = len(cells)
        cell_mass = 1.0 * (1.0 + 0.35 * (star - 1))
        mass = cell_mass * n

        verts_all, moment = [], 0.0
        self.local_verts = []
        for dx, dy in cells:
            ox = (dx + 0.5 - w / 2.0) * CELL
            oy = (dy + 0.5 - h / 2.0) * CELL
            half = (CELL - 2) / 2.0
            vs = [(ox - half, oy - half), (ox + half, oy - half),
                  (ox + half, oy + half), (ox - half, oy + half)]
            self.local_verts.append(vs)
            moment += pymunk.moment_for_poly(cell_mass, vs, (0, 0), 0)
            verts_all.extend(vs)

        self.body = pymunk.Body(mass, max(moment, 1.0))
        self.body.position = (cx, cy)
        self.shapes = []
        for vs in self.local_verts:
            poly = pymunk.Poly(self.body, vs)
            poly.friction = BLOCK_FRICTION
            poly.elasticity = BLOCK_ELASTICITY
            self.shapes.append(poly)

    def draw(self, surf):
        color = C.KIND_COLOR[self.kind]
        for poly in self.shapes:
            pts = [self.body.local_to_world(v) for v in poly.get_vertices()]
            pts = [(p.x, p.y) for p in pts]
            pygame.draw.polygon(surf, color, pts)
            pygame.draw.polygon(surf, (255, 255, 255), pts, 1)


class World:
    def __init__(self):
        self.space = pymunk.Space()
        self.space.gravity = (0.0, GRAVITY)
        self.space.damping = 0.996
        self.space.iterations = 25
        self.space.sleep_time_threshold = 0.35

        static = self.space.static_body
        ground = pymunk.Segment(static, (PLAT_X0, PLAT_Y), (PLAT_X1, PLAT_Y), 3)
        ground.friction = FLOOR_FRICTION
        ground.elasticity = 0.0
        self.space.add(ground)

        self.pieces = []
        self.lost = 0

    def add_piece(self, piece, cx, cy):
        p = PhysPiece(piece.kind, piece.cells, cx, cy)
        self.space.add(p.body, *p.shapes)
        self.pieces.append(p)
        return p

    def step(self, dt, sub_steps=2):
        self.space.step(dt / sub_steps)
        self.space.step(dt / sub_steps)
        self.cull()

    def cull(self):
        alive = []
        for p in self.pieces:
            x, y = p.body.position
            if y > KILL_Y or x < PLAT_X0 - 220 or x > PLAT_X1 + 220:
                self.space.remove(p.body, *p.shapes)
                self.lost += 1
            else:
                alive.append(p)
        self.pieces = alive

    def is_settled(self, p):
        return p.body.is_sleeping or p.body.velocity.length < 12.0


class Demo:
    def __init__(self, seed=None, headless=False):
        pygame.init()
        self.headless = headless
        self.screen = pygame.display.set_mode((C.WIDTH, C.HEIGHT))
        pygame.display.set_caption("物理沙盒 · 刚体堆叠")
        self.clock = pygame.time.Clock()
        pygame.key.set_repeat(150, 45)

        self.rng = random.Random(seed)
        self.world = World()
        self.dropped = 0
        self.toast = ""
        self.toast_t = 0.0

        self.held = pieces.random_piece(self.rng)   # 手里的方块（纯 UI，未进入物理世界）
        self.held_x = (C.BUILD_X0 + C.BUILD_X1) // 2 * CELL
        self.held_y = 60.0
        self.reset_held()

    # ---------------- 操作 ----------------
    def stack_top(self):
        top = float(PLAT_Y)
        for p in self.world.pieces:
            for poly in p.shapes:
                for v in poly.get_vertices():
                    w = p.body.local_to_world(v)
                    if w.y < top:
                        top = w.y
        return top

    def support_top(self, x0, x1):
        """方块下方最高的实体表面 y（含底座）。"""
        top = float(PLAT_Y)
        for p in self.world.pieces:
            for poly in p.shapes:
                vv = [p.body.local_to_world(v) for v in poly.get_vertices()]
                xs = [v.x for v in vv]
                if max(xs) < x0 or min(xs) > x1:
                    continue
                top = min(top, min(v.y for v in vv))
        return top

    def reset_held(self):
        self.held = pieces.random_piece(self.rng)
        self.held_x = (C.BUILD_X0 + C.BUILD_X1) // 2 * CELL
        # 在方块下方的实体表面上方一点点出现：落差小，落得平，不会乱翻
        h = self.held.height() * CELL
        w = self.held.width() * CELL
        surf_y = self.support_top(self.held_x, self.held_x + w)
        self.held_y = max(40.0, surf_y - 1.6 * CELL - h)

    def move_held(self, step_cells):
        self.held_x += step_cells * CELL
        w = self.held.width() * CELL
        self.held_x = max(PLAT_X0 - 60, min(PLAT_X1 + 60 - w, self.held_x))

    def drop(self):
        w = self.held.width() * CELL
        h = self.held.height() * CELL
        self.world.add_piece(self.held, self.held_x + w / 2, self.held_y + h / 2)
        self.dropped += 1
        self.reset_held()

    # ---------------- 循环 ----------------
    def update(self, dt):
        self.world.step(min(dt, 1 / 30))
        if self.toast_t > 0:
            self.toast_t -= dt

    def draw(self):
        self.draw_scene(self.screen)

    def draw_scene(self, surf):
        surf.fill(C.BG)

        # 建造区底色 + 网格
        build = pygame.Rect(PLAT_X0, 0, PLAT_X1 - PLAT_X0, PLAT_Y)
        pygame.draw.rect(surf, C.BUILD_TINT, build)
        for x in range(C.BUILD_X0, C.BUILD_X1 + 2):
            px = x * CELL
            pygame.draw.line(surf, C.GRID_LINE, (px, 0), (px, PLAT_Y))
        for y in range(0, C.GROUND_ROW + 1):
            py = y * CELL
            pygame.draw.line(surf, C.GRID_LINE, (PLAT_X0, py), (PLAT_X1, py))

        # 底座（小车）
        pygame.draw.rect(surf, C.FOUNDATION, (PLAT_X0, PLAT_Y, PLAT_X1 - PLAT_X0, CELL))
        pygame.draw.line(surf, C.FOUNDATION_EDGE, (PLAT_X0, PLAT_Y),
                         (PLAT_X1, PLAT_Y), 3)
        pygame.draw.rect(surf, C.GROUND_DARK, (0, PLAT_Y + CELL, C.WIDTH,
                                               C.HEIGHT - PLAT_Y - CELL))

        # 已落下的方块
        for p in self.world.pieces:
            p.draw(surf)

        # 手里的方块 + 落点指示线
        x = int(self.held_x)
        pygame.draw.line(surf, (90, 110, 150), (x, 0), (x, PLAT_Y), 1)
        for dx, dy in self.held.cells:
            r = pygame.Rect(x + dx * CELL + 1, self.held_y + dy * CELL + 1,
                            CELL - 2, CELL - 2)
            pygame.draw.rect(surf, C.KIND_COLOR[self.held.kind], r, border_radius=4)
            pygame.draw.rect(surf, (255, 255, 255), r, 1, border_radius=4)

        # HUD
        view.text(surf, f"投放 {self.dropped}    掉落消失 {self.world.lost}",
                  (24, 24), 20, C.TEXT)
        view.text(surf, "← → 移动　　空格 放下　　R 重开　　ESC 退出",
                  (C.WIDTH // 2, C.HEIGHT - 30), 18, C.TEXT_DIM, align="center")

    def run(self):
        running = True
        while running:
            dt = self.clock.tick(60) / 1000.0
            for e in pygame.event.get():
                if e.type == pygame.QUIT:
                    running = False
                elif e.type == pygame.KEYDOWN:
                    if e.key in (pygame.K_ESCAPE, pygame.K_q):
                        running = False
                    elif e.key == pygame.K_LEFT:
                        self.move_held(-1)
                    elif e.key == pygame.K_RIGHT:
                        self.move_held(1)
                    elif e.key == pygame.K_SPACE:
                        self.drop()
                    elif e.key == pygame.K_r:
                        self.__init__(headless=False)
                        return self.run()
            self.update(dt)
            self.draw()
            pygame.display.flip()
        pygame.quit()


def headless_test():
    """无窗口跑一段，确认物理世界稳定、能堆起来、也会有东西掉下去。"""
    os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
    os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
    pygame.init()
    pygame.display.set_mode((C.WIDTH, C.HEIGHT))

    d = Demo(seed=7, headless=True)
    for i in range(40):
        d.move_held(d.rng.choice([-2, -1, 0, 1, 2]))
        d.drop()
        for _ in range(30):
            d.world.step(1 / 60)
    for _ in range(120):
        d.world.step(1 / 60)

    tops = [p.body.position.y for p in d.world.pieces]
    print(f"投放 {d.dropped} 块，场上剩 {len(d.world.pieces)} 块，"
          f"掉落消失 {d.world.lost} 块")
    if tops:
        print(f"方块最高点 y={min(tops):.1f}（底座在 y={PLAT_Y}）")
    # 稳定性：所有方块速度应该接近 0
    vmax = max((p.body.velocity.length for p in d.world.pieces), default=0.0)
    print(f"最大残余速度 {vmax:.2f} px/s")
    ok = len(d.world.pieces) > 0 and vmax < 200
    print("结果：", "稳定" if ok else "不稳定")
    return 0 if ok else 1


if __name__ == "__main__":
    if "--test" in sys.argv:
        sys.exit(headless_test())
    seed = None
    if "--seed" in sys.argv:
        seed = int(sys.argv[sys.argv.index("--seed") + 1])
    Demo(seed=seed).run()
