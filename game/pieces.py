"""俄罗斯方块形状定义。

规则：玩家不能旋转方块，生成时随机取一个朝向（含镜像）。
所以这里预先算出每种形状的全部去重朝向，生成时随机挑一个。
"""

import random

# 基础形状（相对于左上角的格偏移），坐标 y 向下为正
BASE = {
    "I": [(0, 0), (1, 0), (2, 0), (3, 0)],
    "O": [(0, 0), (1, 0), (0, 1), (1, 1)],
    "T": [(1, 0), (0, 1), (1, 1), (2, 1)],
    "S": [(1, 0), (2, 0), (0, 1), (1, 1)],
    "Z": [(0, 0), (1, 0), (1, 1), (2, 1)],
    "J": [(0, 0), (0, 1), (1, 1), (2, 1)],
    "L": [(2, 0), (0, 1), (1, 1), (2, 1)],
}

KINDS = ("rifle", "catapult", "frost", "flamer", "tesla", "sniper", "heal")


def _rot90(cells):
    """顺时针旋转 90 度：(x, y) -> (maxY - y, x)。"""
    max_y = max(y for _, y in cells)
    return [(max_y - y, x) for x, y in cells]


def _normalize(cells):
    """平移到左上角并排序，便于去重比较。"""
    min_x = min(x for x, _ in cells)
    min_y = min(y for _, y in cells)
    return tuple(sorted((x - min_x, y - min_y) for x, y in cells))


def _build_variants(name):
    seen, out = [], []
    cur = _normalize(BASE[name])
    for _ in range(4):
        if cur not in seen:
            seen.append(cur)
            out.append(cur)
        cur = _normalize(_rot90(cur))
    return out


VARIANTS = {name: _build_variants(name) for name in BASE}


class Piece:
    """一个正在下落 / 已落位的方块。"""

    __slots__ = ("name", "cells", "kind", "x", "y", "rot", "star")

    def __init__(self, name, cells, kind, x=0, y=0, rot=0, star=1):
        self.name = name
        self.cells = cells      # tuple[(dx, dy), ...]
        self.kind = kind        # rifle / sniper / shotgun / heal
        self.x = x              # 方块左上角锚点
        self.y = y
        self.rot = rot          # 旋转了几次（0-3），决定方块内小人的朝向
        self.star = star        # 星级（商店可以刷出高星）

    # --- 几何 ---
    def pts(self):
        """当前占用的格子坐标列表。"""
        return self.pts_at(self.x, self.y)

    def pts_at(self, x, y):
        """锚点设在 (x, y) 时占用的格子坐标列表。"""
        return [(x + dx, y + dy) for dx, dy in self.cells]

    def width(self):
        return max(dx for dx, _ in self.cells) + 1

    def height(self):
        return max(dy for _, dy in self.cells) + 1

    def center(self):
        """几何中心（用于塔的安装位置、射程原点）。"""
        return self.center_at(self.x, self.y)

    def center_at(self, x, y):
        pts = self.pts_at(x, y)
        return (sum(px for px, _ in pts) / len(pts) + 0.5,
                sum(py for _, py in pts) / len(pts) + 0.5)

    def copy_at(self, x, y):
        return Piece(self.name, self.cells, self.kind, x, y, self.rot,
                     self.star)


def rotate_cells(cells, clockwise=True):
    """旋转 90 度并归一化回左上角。"""
    rot = _rot90(cells) if clockwise else _rot90(_rot90(_rot90(cells)))
    return _normalize(rot)


def random_piece(rng: random.Random, star: int = 1) -> Piece:
    """随机形状 + 随机朝向 + 随机类型（可指定初始星级）。"""
    name = rng.choice(list(BASE.keys()))
    cells = rng.choice(VARIANTS[name])
    kind = rng.choice(KINDS)
    return Piece(name, cells, kind, star=star)
