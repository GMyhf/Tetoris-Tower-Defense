"""渲染层：只负责把状态画到屏幕上，不含任何游戏规则。

这样规则（board.py）和表现（view.py）完全分离，
后面接怪物、塔的攻击时不会互相污染。
"""

import math
import os

import pygame

from . import config as C

_FONT_CACHE = {}
_FONT_PATHS = [
    r"C:\Windows\Fonts\msyh.ttc",      # 微软雅黑
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]


def get_font(size, bold=False):
    """优先加载中文字体，找不到就退回 pygame 默认字体。"""
    key = (size, bold)
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]

    font = None
    for path in _FONT_PATHS:
        if os.path.exists(path):
            try:
                font = pygame.font.Font(path, size)
                break
            except Exception:
                continue
    if font is None:
        font = pygame.font.SysFont("microsoftyahei,simhei,arial", size, bold=bold)
    _FONT_CACHE[key] = font
    return font


def reset_caches():
    """pygame.quit() 之后旧的字体/贴图对象会失效，重新初始化时必须清掉。"""
    _FONT_CACHE.clear()
    _sprite_cache.clear()


def text(surf, s, pos, size=18, color=C.TEXT, bold=False, align="left"):
    img = get_font(size, bold).render(s, True, color)
    rect = img.get_rect()
    if align == "center":
        rect.midtop = pos
    elif align == "right":
        rect.topright = pos
    else:
        rect.topleft = pos
    surf.blit(img, rect)
    return rect


def cell_rect(x, y, pad=1):
    return pygame.Rect(x * C.CELL + pad, y * C.CELL + pad,
                       C.CELL - pad * 2, C.CELL - pad * 2)


def _block_face(surf, rect, color, radius=4):
    """一个方块格子的统一画法：填充 + 亮边框 + 顶部高光。"""
    pygame.draw.rect(surf, color, rect, border_radius=radius)
    light = tuple(min(255, c + 45) for c in color)
    dark = tuple(max(0, c - 60) for c in color)
    pygame.draw.rect(surf, dark, rect, width=2, border_radius=radius)
    pygame.draw.line(surf, light, (rect.x + 3, rect.y + 2),
                     (rect.right - 4, rect.y + 2), 2)


# ----------------------------------------------------------------------
# 背景 / 地基 / 已放置方块
# ----------------------------------------------------------------------
def draw_background(surf, board):
    surf.fill(C.BG)

    # 建造区底色：从屏幕顶一直到悬空平台为止
    build = pygame.Rect(C.BUILD_X0 * C.CELL, 0,
                        (C.BUILD_X1 - C.BUILD_X0 + 1) * C.CELL, C.PLATFORM_ROW * C.CELL)
    pygame.draw.rect(surf, C.BUILD_TINT, build)

    # 网格线
    for x in range(C.BUILD_X0, C.BUILD_X1 + 2):
        px = x * C.CELL
        pygame.draw.line(surf, C.GRID_LINE, (px, 0), (px, C.PLATFORM_ROW * C.CELL))
    for y in range(0, C.PLATFORM_ROW + 1):
        py = y * C.CELL
        pygame.draw.line(surf, C.GRID_LINE, (C.BUILD_X0 * C.CELL, py),
                         ((C.BUILD_X1 + 1) * C.CELL, py))

    # 建造区左右边界的强调线
    for x in (C.BUILD_X0, C.BUILD_X1 + 1):
        px = x * C.CELL
        pygame.draw.line(surf, (60, 78, 110), (px, 0), (px, C.PLATFORM_ROW * C.CELL), 2)


def draw_platform(surf, board):
    """悬空部署平台：方块垒在它上面，怪物从它下面走过去。"""
    x0 = C.PLATFORM_X0 * C.CELL
    x1 = (C.PLATFORM_X1 + 1) * C.CELL
    y = C.PLATFORM_ROW * C.CELL

    # 平台下方的投影，制造"悬空"的观感
    shadow = pygame.Surface((x1 - x0, 10), pygame.SRCALPHA)
    shadow.fill((0, 0, 0, 90))
    surf.blit(shadow, (x0, y + C.CELL))

    for x in range(C.PLATFORM_X0, C.PLATFORM_X1 + 1):
        cell = pygame.Rect(x * C.CELL, y, C.CELL, C.CELL)
        if x in board.holes:
            pygame.draw.rect(surf, C.HOLE, cell)
            continue
        pygame.draw.rect(surf, C.PLATFORM, cell)
        pygame.draw.line(surf, C.PLATFORM_TOP, (cell.left, cell.top + 2),
                         (cell.right, cell.top + 2), 3)
        pygame.draw.line(surf, C.PLATFORM_EDGE, (cell.left, cell.bottom - 3),
                         (cell.right, cell.bottom - 3), 3)

    # 两端加个金属包边
    for px in (x0, x1):
        pygame.draw.line(surf, (100, 112, 134), (px, y), (px, y + C.CELL), 3)


def draw_ground(surf, board):
    for x in range(C.COLS):
        cell = pygame.Rect(x * C.CELL, C.GROUND_ROW * C.CELL, C.CELL, C.CELL)
        if x in board.holes:
            pygame.draw.rect(surf, C.HOLE, cell)
            continue
        pygame.draw.rect(surf, C.GROUND, cell)
        pygame.draw.line(surf, C.GROUND_EDGE, (cell.left + 2, cell.top + 2),
                         (cell.right - 3, cell.top + 2), 2)

    # 地面以下的泥土
    under = pygame.Rect(0, (C.GROUND_ROW + 1) * C.CELL, C.WIDTH,
                        (C.ROWS - C.GROUND_ROW - 1) * C.CELL)
    pygame.draw.rect(surf, C.GROUND_DARK, under)


# ----------------------------------------------------------------------
# 像素小人
# ----------------------------------------------------------------------
# 每个格子里的单位用 10x10 的像素画，放大 3 倍塞进 32px 的格子里。
# 用字符画定义，方便直接改图：一个字符 = 一个像素。
_SPRITES = {
    "rifle": [
        "..####..",
        ".#hhhh#.",
        ".#sese#.",
        "..####..",
        ".#bbbb#g",
        ".#bbbb#.",
        ".#b..b#.",
        ".##..##.",
    ],
    "catapult": [
        "...rr...",
        "..r##r..",
        "...#....",
        "..####..",
        ".#hhhh#.",
        ".#sese#.",
        "..####..",
        ".##..##.",
    ],
    "frost": [
        "....#...",
        ".#..#.#.",
        "..####..",
        ".#hwwh#.",
        ".#sese#.",
        "..####..",
        ".#bbbb#.",
        ".##..##.",
    ],
    "flamer": [
        "..#.....",
        ".###....",
        "..####..",
        ".#hhhh#.",
        ".#sese#.",
        "..####..",
        ".#bbbb#g",
        ".##..##.",
    ],
    "tesla": [
        "....#...",
        "...#.#..",
        "..#.....",
        "..####..",
        ".#hhhh#.",
        ".#sese#.",
        "..####..",
        ".##..##.",
    ],
    "sniper": [
        "......#.",
        "..####..",
        ".#hhhh#.",
        ".#sese#.",
        "..####..",
        ".#bbbb#g",
        ".#bbbb#g",
        ".##..##.",
    ],
    "heal": [
        "..####..",
        ".#hhhh#.",
        ".#sese#.",
        "..####..",
        ".#bwwb#.",
        ".#wwww#.",
        ".#bwwb#.",
        ".##..##.",
    ],
}

# 固定颜色
_UNIT_PALETTE = {
    "#": (14, 16, 24),      # 描边
    "s": (244, 208, 168),   # 皮肤
    "e": (24, 26, 36),      # 眼睛
    "b": (58, 64, 86),      # 制服
    "w": (250, 252, 255),   # 白（治疗十字）
    "g": (206, 212, 224),   # 枪械
    "r": (172, 172, 186),   # 石头
}

_SPRITE_SCALE = 3          # 所有方块里的小人统一这个大小
_sprite_cache = {}


def _bake_layers(kind, scale):
    """把字符画烘成两层：身体（永远站直）和武器（跟着方块转）。"""
    key = ("bake", kind, scale)
    if key in _sprite_cache:
        return _sprite_cache[key]

    rows = _SPRITES[kind]
    h, w = len(rows), len(rows[0])
    body = pygame.Surface((w, h), pygame.SRCALPHA)
    gun = pygame.Surface((w, h), pygame.SRCALPHA)
    helmet = C.KIND_COLOR[kind]
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            if ch == "g":
                gun.set_at((x, y), _UNIT_PALETTE["g"])
                continue
            body.set_at((x, y), helmet if ch == "h" else _UNIT_PALETTE.get(ch, helmet))

    size = (w * scale, h * scale)
    out = (pygame.transform.scale(body, size), pygame.transform.scale(gun, size))
    _sprite_cache[key] = out
    return out


def _unit_sprite(kind, flip=False, scale=3, rot=0):
    """合成小人：身体始终竖着，武器按方块旋转角度指向不同方向。"""
    key = (kind, flip, scale, rot)
    if key in _sprite_cache:
        return _sprite_cache[key]

    body, gun = _bake_layers(kind, scale)
    if flip:
        body = pygame.transform.flip(body, True, False)
        gun = pygame.transform.flip(gun, True, False)
    if rot:
        gun = pygame.transform.rotate(gun, -90 * rot)

    out = pygame.Surface(body.get_size(), pygame.SRCALPHA)
    out.blit(gun, (0, 0))
    out.blit(body, (0, 0))
    _sprite_cache[key] = out
    return out


def _mass_rect(cells):
    xs = [x for x, _ in cells]
    ys = [y for _, y in cells]
    return pygame.Rect(min(xs) * C.CELL, min(ys) * C.CELL,
                       (max(xs) - min(xs) + 1) * C.CELL,
                       (max(ys) - min(ys) + 1) * C.CELL)


def _draw_mass(surf, cells, color, alpha=None, outline=None, outline_w=2, radius=6):
    """把一组格子画成**一个整体**：内部不画格线，只勾外轮廓。"""
    cells = set(cells)
    box = _mass_rect(cells)

    if alpha is None:
        for (x, y) in cells:
            surf.fill(color, pygame.Rect(x * C.CELL, y * C.CELL, C.CELL, C.CELL))
    else:
        layer = pygame.Surface(box.size, pygame.SRCALPHA)
        for (x, y) in cells:
            layer.fill(color + (alpha,),
                       pygame.Rect(x * C.CELL - box.x, y * C.CELL - box.y, C.CELL, C.CELL))
        surf.blit(layer, box.topleft)

    if outline is None:
        return

    # 只画"外面那一圈"：某条边外面没有同块格子，就画线
    for (x, y) in cells:
        r = pygame.Rect(x * C.CELL, y * C.CELL, C.CELL, C.CELL)
        if (x, y - 1) not in cells:
            pygame.draw.line(surf, outline, (r.left, r.top), (r.right, r.top), outline_w)
        if (x, y + 1) not in cells:
            pygame.draw.line(surf, outline, (r.left, r.bottom), (r.right, r.bottom), outline_w)
        if (x - 1, y) not in cells:
            pygame.draw.line(surf, outline, (r.left, r.top), (r.left, r.bottom), outline_w)
        if (x + 1, y) not in cells:
            pygame.draw.line(surf, outline, (r.right, r.top), (r.right, r.bottom), outline_w)


def _fits(cells, cx, cy, scale):
    """小人以 (cx, cy) 为中心、按 scale 放大时，是否完全落在这块方块的格子里。

    这一条专门防遮挡：小人一旦超出方块自身的格子，就会被相邻方块盖住。
    """
    cellset = set(cells)
    size = 8 * scale
    x0 = int((cx - size / 2) // C.CELL)
    x1 = int((cx + size / 2 - 1) // C.CELL)
    y0 = int((cy - size / 2) // C.CELL)
    y1 = int((cy + size / 2 - 1) // C.CELL)
    return all((x, y) in cellset for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))


def _piece_unit(surf, cells, kind, star, mid_x, rot=0):
    """一整个方块里只放一个小人，大小统一，永远站在块的内部。"""
    scale = _SPRITE_SCALE
    center_x = (sum(x for x, _ in cells) / len(cells) + 0.5) * C.CELL
    center_y = (sum(y for _, y in cells) / len(cells) + 0.5) * C.CELL

    if not _fits(cells, center_x, center_y, scale):
        # 重心那一格塞不下，就挪到离重心最近的格子中心（那里一定塞得下）
        bx, by = min(cells, key=lambda c: (c[0] + 0.5 - center_x / C.CELL) ** 2
                                            + (c[1] + 0.5 - center_y / C.CELL) ** 2)
        center_x = (bx + 0.5) * C.CELL
        center_y = (by + 0.5) * C.CELL

    flip = (center_x / C.CELL) < mid_x
    img = _unit_sprite(kind, flip, scale, rot)
    surf.blit(img, (center_x - img.get_width() / 2, center_y - img.get_height() / 2))

    if star > 1:
        # 星级牌子挂在"最右下那一格"的角上，保证永远落在块的内部
        bx_cell, by_cell = max(cells, key=lambda c: (c[1], c[0]))
        chip_img = _star_chip(star)
        surf.blit(chip_img,
                  (bx_cell * C.CELL + C.CELL - chip_img.get_width() - 2,
                   by_cell * C.CELL + C.CELL - chip_img.get_height() + 1))


_star_cache = {}


def _star_chip(star):
    """星级小牌子：渲染一次后缓存（每帧给上百个方块重画文字太贵）。"""
    got = _star_cache.get(star)
    if got is not None:
        return got
    label = get_font(13, True).render(str(star), True, (255, 232, 120))
    img = pygame.Surface((label.get_width() + 6, label.get_height() + 2),
                         pygame.SRCALPHA)
    img.fill((20, 16, 8, 215))
    img.blit(label, (3, 0))
    _star_cache[star] = img
    return img


def _groups(board):
    """按 pid 把格子分组成"块"。"""
    groups = {}
    for (x, y), info in board.blocks.items():
        groups.setdefault(info.get("pid"), []).append((x, y, info))
    return groups


def draw_blocks(surf, board):
    mid = C.CORE_X + C.CORE_W / 2
    for pid, items in _groups(board).items():
        cells = [(x, y) for x, y, _ in items]
        info = items[0][2]
        color = C.KIND_COLOR[info["kind"]]
        dead = info.get("dead")
        _draw_mass(surf, cells, color, alpha=110 if dead else None,
                   outline=(255, 255, 255), outline_w=2)
        # 小人还在的那块才有功能、才画小人；小人被消掉了就只剩残块
        unit = info.get("unit")
        if not dead and (unit is None or unit in cells):
            _piece_unit(surf, cells, info["kind"], info.get("star", 1), mid,
                        rot=info.get("rot", 0))


def draw_debris(surf, debris):
    """坍塌下来的格子：带旋转、带重力，飞出屏幕就没了。"""
    for d in debris:
        size = C.CELL - 2
        img = pygame.Surface((size, size), pygame.SRCALPHA)
        img.fill((*d["color"], 255))
        pygame.draw.rect(img, (255, 255, 255, 120), img.get_rect(), 2)
        if d["life"] < 0.6:
            img.set_alpha(int(255 * max(0.0, d["life"]) / 0.6))
        rot = pygame.transform.rotate(img, d["ang"])
        surf.blit(rot, (d["x"] - rot.get_width() / 2, d["y"] - rot.get_height() / 2))


def _dim(color, k):
    return (int(color[0] * k), int(color[1] * k), int(color[2] * k))


def _beam_tracer(surf, p1, p2, color, k):
    """步枪：一道细曳光 + 枪口亮点。"""
    pygame.draw.line(surf, _dim(color, k), p1, p2, 3)
    pygame.draw.line(surf, (255, 255, 255), p1, p2, 1)
    pygame.draw.circle(surf, (255, 250, 220), p1, 3)


def _beam_sniper(surf, p1, p2, color, k):
    """狙击：一条又长又亮的贯穿线，边上带一层淡紫。"""
    pygame.draw.line(surf, _dim((120, 90, 170), k * 0.8), p1, p2, 5)
    pygame.draw.line(surf, _dim(color, k), p1, p2, 3)
    pygame.draw.line(surf, (255, 255, 255), p1, p2, 1)
    pygame.draw.circle(surf, _dim(color, k), p2, 5, 2)


def _beam_fire(surf, p1, p2, color, k, t):
    """火焰：沿弹道喷出一串大小不一的火团，随时间抖动。"""
    n = 7
    for i in range(n):
        u = (i + 1) / (n + 1)
        wobble = math.sin(t * 22 + i * 1.7) * 3.5
        x = p1[0] + (p2[0] - p1[0]) * u
        y = p1[1] + (p2[1] - p1[1]) * u + wobble * u
        r = int(9 * (1 - u * 0.65) * (0.85 + 0.25 * math.sin(t * 30 + i)))
        pygame.draw.circle(surf, _dim((226, 86, 30), k), (int(x), int(y)), max(2, r))
        pygame.draw.circle(surf, _dim((255, 186, 70), k), (int(x), int(y)), max(1, r // 2))


def _beam_ice(surf, p1, p2, color, k, t):
    """冰冻：一串冰锥飞向目标，末端炸开一圈碎冰。"""
    n = 5
    for i in range(n):
        u = (i + 1) / (n + 1)
        x = p1[0] + (p2[0] - p1[0]) * u
        y = p1[1] + (p2[1] - p1[1]) * u
        d = 5
        pygame.draw.polygon(surf, _dim(color, k), [
            (x, y - d), (x + d * 0.5, y), (x, y + d), (x - d * 0.5, y)])
        pygame.draw.polygon(surf, (240, 252, 255), [
            (x, y - d * 0.45), (x + d * 0.2, y), (x, y + d * 0.45), (x - d * 0.2, y)])
    pygame.draw.circle(surf, _dim(color, k), p2, 7, 2)


def _beam_chain(surf, p1, p2, color, k, t):
    """电磁：一条干脆的闪电折线（不抖动、无分叉，形状每发固定）。"""
    dx, dy = p2[0] - p1[0], p2[1] - p1[1]
    L = max(1.0, math.hypot(dx, dy))
    nx, ny = -dy / L, dx / L                    # 法线方向
    # 用两端坐标算一个固定种子：同一发闪电的锯齿形状不随帧变化
    seed = p1[0] * 0.137 + p1[1] * 0.073 + p2[0] * 0.031 + p2[1] * 0.059
    amp = min(16.0, L * 0.18)
    n = 5
    pts = [p1]
    for i in range(1, n):
        u = i / n
        side = 1 if i % 2 else -1
        jitter = 0.55 + 0.45 * abs(math.sin(seed + i * 1.7))
        off = side * amp * jitter
        pts.append((p1[0] + dx * u + nx * off, p1[1] + dy * u + ny * off))
    pts.append(p2)
    pygame.draw.lines(surf, _dim(color, k), False, pts, 2)
    pygame.draw.lines(surf, (255, 255, 236), False, pts, 1)


def _beam_heal(surf, p1, p2, color, k, t):
    """治疗：几颗淡绿十字往上飘。"""
    for i in range(4):
        u = (i + 1) / 5.0
        x = p1[0] + (p2[0] - p1[0]) * u
        y = p1[1] + (p2[1] - p1[1]) * u - 6 * math.sin(t * 6 + i)
        pygame.draw.line(surf, _dim(color, k), (x - 3, y), (x + 3, y), 2)
        pygame.draw.line(surf, _dim(color, k), (x, y - 3), (x, y + 3), 2)


def draw_beams(surf, beams, t=0.0):
    """每种塔一种攻击特效。

    注意：不要给每根光束都新建全屏 Surface —— 一帧几十根会直接拖垮帧率。
    """
    for b in beams:
        x1, y1, x2, y2, life, max_life, style, color = b
        k = max(0.12, min(1.0, life / max_life))
        p1 = (x1 * C.CELL, y1 * C.CELL)
        p2 = (x2 * C.CELL, y2 * C.CELL)

        if style == "beam":
            _beam_sniper(surf, p1, p2, color, k)
        elif style == "fire":
            _beam_fire(surf, p1, p2, color, k, t)
        elif style == "ice":
            _beam_ice(surf, p1, p2, color, k, t)
        elif style == "chain":
            _beam_chain(surf, p1, p2, color, k, t)
        elif style == "heal":
            _beam_heal(surf, p1, p2, color, k, t)
        elif style == "tracer":
            _beam_tracer(surf, p1, p2, color, k)
        else:
            # 怪物打核心：细红线（打在自己身上时画一圈）
            if abs(p1[0] - p2[0]) < 1 and abs(p1[1] - p2[1]) < 1:
                pygame.draw.circle(surf, _dim(color, k), p1, 12, 3)
            else:
                pygame.draw.line(surf, _dim(color, k), p1, p2, 2)


# 怪物像素图：'b' 身体色、'd' 暗部、'e' 眼睛、'#' 描边
_MONSTER_SPRITES = {
    "walk": [
        "..####..",
        ".#bbbb#.",
        ".#bebeb#",
        ".#bbbb#.",
        "..####..",
        ".#bbbb#.",
        ".#b..b#.",
        ".##..##.",
    ],
    "fly": [
        "#......#",
        "##....##",
        "#bb##bb#",
        ".#bbbb#.",
        "..####..",
        "..#..#..",
        "...#....",
        "........",
    ],
    "ranged": [
        "..####..",
        ".#bbbb#.",
        ".#bebeb#",
        "..####..",
        ".#bbbb#g",
        ".#bbbb#.",
        ".#b..b#.",
        ".##..##.",
    ],
    "armor": [
        "..####..",
        ".#bbbb#.",
        ".#bebe#.",
        ".#bbbb#.",
        "########",
        ".#dbbd#.",
        ".#b..b#.",
        ".##..##.",
    ],
    "boss": [
        "#..##..#",
        "##.##.##",
        "..####..",
        ".#bbbb#.",
        ".#bebeb#",
        ".#bbbb#.",
        ".#bbbb#.",
        ".##..##.",
    ],
}

_MONSTER_SCALE = {"walk": 3, "fly": 3, "ranged": 3, "armor": 3, "boss": 8}
_monster_cache = {}


def _monster_sprite(kind, flash=False, tint=None):
    key = (kind, flash, tint)
    if key in _monster_cache:
        return _monster_cache[key]

    rows = _MONSTER_SPRITES[kind]
    h, w = len(rows), len(rows[0])
    body = C.MONSTER_COLOR[kind]
    if flash:
        # 中弹时只是提亮，不能整只变白（Boss 会被打成白色剪影）
        body = tuple(min(255, int(c + 85)) for c in body)
    if tint == "burn":
        body = tuple(min(255, int(c * 0.55 + t * 0.65))
                     for c, t in zip(body, (255, 140, 40)))
    elif tint == "slow":
        body = tuple(min(255, int(c * 0.5 + t * 0.7))
                     for c, t in zip(body, (90, 205, 240)))
    palette = {
        "#": (18, 14, 18),
        "b": body,
        "d": tuple(int(c * 0.6) for c in body),
        "e": (255, 226, 120),
        "g": (210, 216, 228),
    }
    small = pygame.Surface((w, h), pygame.SRCALPHA)
    for y, row in enumerate(rows):
        for x, ch in enumerate(row):
            if ch == ".":
                continue
            col = palette.get(ch)
            if col:
                small.set_at((x, y), col)

    s = _MONSTER_SCALE[kind]
    big = pygame.transform.scale(small, (w * s, h * s))
    _monster_cache[key] = big
    return big


def draw_shells(surf, shells, blasts):
    """投石车的抛射物（抛物线）和落点扬尘。"""
    for sh in shells:
        x, y = sh["x"], sh["y"]
        px, py = x * C.CELL + C.CELL / 2, y * C.CELL + C.CELL / 2
        pygame.draw.circle(surf, (150, 146, 140), (int(px), int(py)), 5)
        pygame.draw.circle(surf, (235, 232, 226), (int(px) - 2, int(py) - 2), 2)

    for (x, y, life, max_life) in blasts:
        k = 1.0 - max(0.0, life) / max_life
        r = int(10 + 42 * k)
        a = int(200 * (1.0 - k))
        lay = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(lay, (214, 196, 160, a), (r, r), r)
        pygame.draw.circle(lay, (255, 246, 226, a), (r, r), int(r * 0.55))
        surf.blit(lay, (x * C.CELL + C.CELL / 2 - r, y * C.CELL + C.CELL / 2 - r))


def draw_shocks(surf, shocks):
    """Boss 砸地的冲击波。"""
    for (x, y, life, max_life) in shocks:
        k = 1.0 - max(0.0, life) / max_life
        r = int(24 + 96 * k)
        a = int(210 * (1.0 - k))
        lay = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
        pygame.draw.circle(lay, (255, 130, 90, a), (r, r), r, 5)
        pygame.draw.circle(lay, (255, 220, 180, a // 2), (r, r), int(r * 0.6), 3)
        surf.blit(lay, (x * C.CELL + C.CELL / 2 - r, y * C.CELL + C.CELL / 2 - r))


def _draw_burn(surf, px, py, t, scale=1.0):
    """燃烧：脚下冒三簇火舌，外焰橙、内焰黄，随时间跳动。"""
    base = py + 10 * scale
    for i in range(3):
        ph = t * 8.5 + i * 2.1
        h = (11 + 6 * math.sin(ph)) * scale
        w = 7 * scale
        x = px + (i - 1) * 6 * scale
        pygame.draw.polygon(surf, (236, 92, 34), [
            (x - w / 2, base), (x, base - h), (x + w / 2, base)])
        pygame.draw.polygon(surf, (255, 196, 84), [
            (x - w * 0.26, base - 1), (x, base - h * 0.62), (x + w * 0.26, base - 1)])
        pygame.draw.polygon(surf, (255, 246, 210), [
            (x - w * 0.12, base - 1), (x, base - h * 0.34), (x + w * 0.12, base - 1)])


def _draw_frost(surf, px, py, t, scale=1.0):
    """减速：身上结一圈冰锥 + 薄霜壳。"""
    pulse = 1.0 + 0.08 * math.sin(t * 4.0)
    r = 13 * scale * pulse
    for i in range(4):
        ang = math.pi / 4 + i * math.pi / 2
        cx = px + math.cos(ang) * r
        cy = py + math.sin(ang) * r * 0.85
        dx = math.cos(ang) * 4.5 * scale
        dy = math.sin(ang) * 4.5 * scale
        tip = (cx + dx, cy + dy)
        side = (-dy * 0.45, dx * 0.45)
        pygame.draw.polygon(surf, (150, 226, 255), [
            (cx - side[0], cy - side[1]), tip, (cx + side[0], cy + side[1])])
        pygame.draw.polygon(surf, (226, 246, 255), [
            (cx - side[0] * 0.4, cy - side[1] * 0.4), tip,
            (cx + side[0] * 0.4, cy + side[1] * 0.4)])
    # 薄霜壳
    shell = pygame.Surface((int(30 * scale), int(30 * scale)), pygame.SRCALPHA)
    pygame.draw.circle(shell, (150, 220, 255, 40),
                       (int(15 * scale), int(15 * scale)), int(13 * scale))
    surf.blit(shell, (px - 15 * scale, py - 15 * scale))


def draw_monsters(surf, monsters, t=0.0):
    for m in monsters:
        px, py = m.draw_pos()
        tint = "burn" if m.burn_t > 0 else ("slow" if m.slow_t > 0 else None)
        img = _monster_sprite(m.kind, flash=m.hit_flash > 0, tint=tint)
        sc = 1.0 if m.size == 1 else 1.6
        surf.blit(img, (px - img.get_width() / 2, py - img.get_height() / 2))
        if m.burn_t > 0:
            _draw_burn(surf, px, py, t, sc)
        if m.slow_t > 0:
            _draw_frost(surf, px, py, t, sc)

        if m.kind == "boss":
            # Boss：红色描边 + 呼吸感的警示圈；最终 Boss 换成金色
            box = pygame.Rect(px - img.get_width() / 2, py - img.get_height() / 2,
                              img.get_width(), img.get_height())
            speed = 11.0 if m.raged else 6.0
            pulse = 1.0 + 0.12 * math.sin(t * speed)
            if m.final:
                edge = (255, 206, 80)
            elif m.raged:
                edge = (255, 40, 40)
            else:
                edge = (255, 60, 60)
            pygame.draw.rect(surf, edge, box.inflate(6, 6),
                             4 if (m.raged or m.final) else 3, border_radius=8)
            glow = box.inflate(int(18 * pulse), int(18 * pulse))
            pygame.draw.rect(surf, edge, glow, 1, border_radius=12)

            chip_txt = "狂暴" if m.raged else ("最终首领" if m.final else None)
            if chip_txt:
                label = get_font(15, True).render(chip_txt, True,
                                                  (255, 240, 220) if m.final else (255, 220, 220))
                chip = pygame.Rect(0, 0, label.get_width() + 8, label.get_height() + 2)
                chip.midbottom = (int(px), box.top - 6)
                lay2 = pygame.Surface(chip.size, pygame.SRCALPHA)
                lay2.fill((96, 68, 6, 228) if m.final else (120, 10, 10, 225))
                surf.blit(lay2, chip.topleft)
                pygame.draw.rect(surf, edge, chip, 1, border_radius=4)
                surf.blit(label, (chip.x + 4, chip.y))
        elif m.enraged:
            pygame.draw.circle(surf, C.BAD, (int(px), int(py)), 16, 2)

        # 血条
        w = 64 if m.kind == "boss" else 26
        ratio = max(0.0, min(1.0, m.hp / m.max_hp))
        bar = pygame.Rect(px - w / 2, py - img.get_height() / 2 - 10, w, 5 if m.kind == "boss" else 4)
        pygame.draw.rect(surf, (50, 40, 46), bar)
        fill = bar.copy()
        fill.width = int(w * ratio)
        pygame.draw.rect(surf, (110, 220, 130) if ratio > 0.4 else (240, 120, 110), fill)


def _hazard_strip(surf, rect, phase, bg=(26, 6, 6), stripe=(255, 194, 64)):
    """警示斜纹条：黄黑相间，会横向滚动。"""
    lay = pygame.Surface(rect.size, pygame.SRCALPHA)
    lay.fill(bg + (240,))
    w, h = rect.size
    step = 26
    off = int(phase * 70) % step
    for x in range(-h - step, w + step, step):
        x0 = x + off
        pygame.draw.polygon(lay, stripe + (235,), [
            (x0, h), (x0 + step // 2, h),
            (x0 + step // 2 + h, 0), (x0 + h, 0)])
    surf.blit(lay, rect.topleft)


def _glow_text(surf, s, center, size, color, glow):
    """带辉光的文字：先叠几层模糊的暗色，再压上本体。"""
    f = get_font(size, True)
    base = f.render(s, True, glow)
    for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 4),
                   (-3, -3), (3, 3), (-3, 3), (3, -3)):
        img = base.copy()
        img.set_alpha(90)
        surf.blit(img, (center[0] - base.get_width() // 2 + dx,
                        center[1] - base.get_height() // 2 + dy))
    img = f.render(s, True, color)
    surf.blit(img, (center[0] - img.get_width() // 2,
                    center[1] - img.get_height() // 2))


def draw_boss_warning(surf, t, wave=None, level=0, final=None):
    """Boss 波之前的预警横幅。最终 Boss（关卡最后一波）用金色，普通 Boss 用红色。

    final 显式传入：无尽模式没有"最终首领"，永远走红色样式。
    """
    if final is None:
        final = bool(wave) and wave == C.BOSS_WAVES[-1]
    stripe = (255, 214, 90) if final else (255, 194, 64)
    stripe_bg = (40, 26, 4) if final else (26, 6, 6)
    band_rgb = (88, 58, 8) if final else (70, 6, 6)
    glow_rgb = (150, 96, 10) if final else (140, 10, 10)

    # 低频频闪：0 = 暗，1 = 最亮
    strobe = 0.5 + 0.5 * math.sin(t * 2.0 * math.pi * C.WARNING_STROBE_HZ)
    warn_col = (255, 226, 130) if final else (255, int(110 + 110 * strobe), 110)

    w = C.WIDTH                # 铺满整屏，文字严格居中
    top, height = 212, 152
    band = pygame.Rect(0, top, w, height)

    # 中间亮、两边淡的渐变底，亮度跟着频闪走
    lay = pygame.Surface(band.size, pygame.SRCALPHA)
    for y in range(height):
        k = 1.0 - abs(y - height / 2) / (height / 2)
        alpha = int(90 + 80 * k + 80 * strobe * k)
        pygame.draw.line(lay, band_rgb + (alpha,), (0, y), (w, y))
    surf.blit(lay, band.topleft)

    # 频闪时整个横幅再压一层亮红，明暗对比更狠
    flash = pygame.Surface(band.size, pygame.SRCALPHA)
    flash.fill((210, 30, 20, int(95 * strobe)))
    surf.blit(flash, band.topleft)

    # 上下两条滚动的警示斜纹（频闪时更亮更粗）
    _hazard_strip(surf, pygame.Rect(0, top, w, 12), t, bg=stripe_bg, stripe=stripe)
    _hazard_strip(surf, pygame.Rect(0, top + height - 12, w, 12), t,
                  bg=stripe_bg, stripe=stripe)
    edge_col = (255, int(70 + 150 * strobe), 70)
    pygame.draw.line(surf, edge_col, (0, top), (w, top), 2 + int(4 * strobe))
    pygame.draw.line(surf, edge_col, (0, band.bottom), (w, band.bottom),
                     2 + int(4 * strobe))

    cx = w // 2
    _glow_text(surf, "W A R N I N G", (cx, top + 42), 28, warn_col, glow_rgb)
    size = 52 + int(3 * strobe)
    if final:
        _glow_text(surf, "FINAL  BOSS", (cx, top + 84), size, (255, 246, 214), glow_rgb)
    else:
        _glow_text(surf, "BOSS  FIGHT", (cx, top + 84), size, (255, 250, 250), glow_rgb)
    if wave:
        if final:
            label = f"第 {wave} 波 · 最终首领"
        elif level > 1:
            label = f"第 {wave} 波 · Lv.{level} 首领来袭"
        else:
            label = f"第 {wave} 波 · 首领来袭"
        text(surf, label, (cx, top + 116), 17,
             (255, 238, 200) if final else (255, 220, 220), align="center")


def draw_choices(surf, choices, gold, sandbox):
    """右侧商店：三块候选，按 1/2/3 直接购买。"""
    card_w, card_h, gap = 212, 88, 8
    x0 = C.WIDTH - card_w - 24
    y0 = 34
    total_h = len(choices) * card_h + (len(choices) - 1) * gap

    panel = pygame.Rect(x0 - 8, y0 - 34, card_w + 16, total_h + 46)
    pygame.draw.rect(surf, C.PANEL, panel, border_radius=12)
    pygame.draw.rect(surf, (52, 60, 80), panel, width=2, border_radius=12)
    text(surf, "商店 · 选一块部署（按 1/2/3）", (x0 - 2, y0 - 28), 15, C.TEXT_DIM)

    for i, ch in enumerate(choices):
        p, cost = ch["piece"], ch["cost"]
        afford = sandbox or gold >= cost
        rect = pygame.Rect(x0, y0 + i * (card_h + gap), card_w, card_h)

        pygame.draw.rect(surf, (30, 35, 46), rect, border_radius=10)
        pygame.draw.rect(surf, (52, 60, 80), rect, width=2, border_radius=10)

        # 左上角的数字键提示
        badge = pygame.Rect(rect.x + 8, rect.y + 8, 22, 22)
        pygame.draw.rect(surf, (240, 196, 84), badge, border_radius=6)
        text(surf, str(i + 1), (badge.centerx, badge.y + 1), 15, (20, 20, 26),
             bold=True, align="center")

        # 形状预览
        s = 18
        w, h = p.width(), p.height()
        ox = rect.x + 42 + (56 - w * s) // 2
        oy = rect.y + (card_h - h * s) // 2
        for dx, dy in p.cells:
            r = pygame.Rect(ox + dx * s, oy + dy * s, s - 1, s - 1)
            col = C.KIND_COLOR[p.kind]
            if not afford:
                col = tuple(c // 3 for c in col)
            pygame.draw.rect(surf, col, r, border_radius=2)

        text(surf, C.KIND_NAME[p.kind], (rect.x + 108, rect.y + 14), 18,
             C.KIND_COLOR[p.kind] if afford else C.TEXT_DIM, bold=True)
        text(surf, f"{cost} 金", (rect.x + 108, rect.y + 42), 17,
             (250, 210, 110) if afford else (200, 90, 90))

        # 星级徽章（商店刷出高星时一眼可见）
        star = getattr(p, "star", 1)
        if star > 1:
            sb = pygame.Rect(rect.right - 54, rect.y + 8, 46, 20)
            pygame.draw.rect(surf, (86, 62, 18), sb, border_radius=6)
            pygame.draw.rect(surf, (255, 206, 90), sb, width=1, border_radius=6)
            text(surf, f"★{star}", (sb.centerx, sb.y + 2), 14, (255, 226, 140),
                 bold=True, align="center")


def draw_structure_guides(surf, board):
    """把"重心"和"底座支撑带"画出来，让整体倾覆规则可见、可学。"""
    g = board.structure_guides()
    if g is None:
        return

    x_lo = int(g["lo"] * C.CELL)
    x_hi = int(g["hi"] * C.CELL)

    # 底座接触带：地基行上的一段橙色高亮
    band = pygame.Rect(x_lo, C.GROUND_ROW * C.CELL - 1, x_hi - x_lo, 7)
    layer = pygame.Surface(band.size, pygame.SRCALPHA)
    layer.fill((240, 160, 60, 190))
    surf.blit(layer, band.topleft)

    # 总重心：一条黄色虚线（只画在结构上方，避免和格子里的单位图标打架）
    x = int(g["com_x"] * C.CELL)
    top_row = min(y for _, y in board.blocks)
    bottom = max(12, top_row * C.CELL - 6)
    y = 0
    while y < bottom:
        pygame.draw.line(surf, (255, 214, 80), (x, y), (x, min(y + 12, bottom)), 2)
        y += 20

    # 顶部的小三角，标明"这是重心线"
    pygame.draw.polygon(surf, (255, 214, 80),
                        [(x, 0), (x - 6, 10), (x + 6, 10)])

    # 重心偏出底座的警示
    if not (g["lo"] - 1e-9 <= g["com_x"] <= g["hi"] + 1e-9):
        pygame.draw.line(surf, C.BAD, (x, 0), (x, bottom), 3)


def draw_core(surf, board, hp_ratio=1.0, absorbed=None):
    """基地核心：挂在平台下方，坐在大地上。"""
    cells = sorted(board.core)
    box = _mass_rect(cells)

    # 整体底板
    pygame.draw.rect(surf, C.CORE_DARK, box, border_radius=6)
    inner = box.inflate(-10, -10)
    pygame.draw.rect(surf, C.CORE_COLOR, inner, border_radius=4)
    pygame.draw.rect(surf, (255, 246, 210), box, width=2, border_radius=6)

    # 中央的菱形核心
    cx, cy = box.center
    r = min(box.width, box.height) // 3
    points = [(cx, cy - r), (cx + r, cy), (cx, cy + r), (cx - r, cy)]
    pygame.draw.polygon(surf, (255, 252, 232), points)
    if hp_ratio < 0.35:
        pygame.draw.polygon(surf, (255, 90, 90), points, 3)

    # 核心吸收的塔：底部一排小色点，按类型上色
    if absorbed:
        n = min(len(absorbed), 14)
        dot_r = 3
        span = min(box.width - 12, n * 8)
        step = span / max(1, n) if n > 1 else 0
        start = box.centerx - span / 2 + step / 2
        for i in range(n):
            col = C.KIND_COLOR[absorbed[i]["kind"]]
            pygame.draw.circle(surf, col, (int(start + i * step), box.bottom - 5), dot_r)


# ----------------------------------------------------------------------
# 正在下落的方块 + 落点预览
# ----------------------------------------------------------------------
def draw_piece(surf, piece, flash=False):
    mid = C.CORE_X + C.CORE_W / 2
    cells = piece.pts()
    _draw_mass(surf, cells, C.KIND_COLOR[piece.kind],
               outline=(255, 255, 255), outline_w=2)
    if flash:
        # 旋转成功的提示：外轮廓闪一下
        box = _mass_rect(cells)
        pygame.draw.rect(surf, (255, 240, 150), box.inflate(6, 6), 2, border_radius=8)
    _piece_unit(surf, cells, piece.kind, 1, mid, rot=getattr(piece, "rot", 0))


def draw_ghost(surf, board, piece):
    """落点预览：半透明幽灵块 + 失败格子的红叉 + 滑落提示。

    规则说明书 4.2 明确要求这个功能是强制的 ——
    放错就永久损失金币，玩家必须能提前看见后果。
    """
    res = board.simulate_landing(piece.cells, piece.x, piece.y, piece.kind)
    ghost = piece.copy_at(res["x"], res["y"])
    if res["ok"]:
        bad = set()
    else:
        # 只标真正站不住的那几格，而不是整块都打叉
        bad = set(board.bad_cells(piece.cells, res["x"], res["y"])) or set(ghost.pts())

    color = C.KIND_COLOR[piece.kind]
    merge = res.get("merge")
    cells = ghost.pts()

    # 幽灵块也画成整块（内部不留格线）
    if merge:
        fill, alpha, edge = (255, 210, 90), 70, (255, 220, 120)
    elif bad:
        fill, alpha, edge = (110, 24, 24), 165, C.BAD
    else:
        fill, alpha, edge = color, 90, C.GHOST
    _draw_mass(surf, cells, fill, alpha=alpha, outline=edge, outline_w=2)

    for (x, y) in cells:
        if (x, y) in bad:
            rect = cell_rect(x, y, pad=4)
            pygame.draw.line(surf, C.BAD, rect.topleft, rect.bottomright, 3)
            pygame.draw.line(surf, C.BAD, rect.topright, rect.bottomleft, 3)

    # 合体预览：把将被覆盖的那组格子圈成金色
    if merge:
        for (x, y) in merge:
            pygame.draw.rect(surf, (255, 215, 100), cell_rect(x, y, pad=1),
                             width=3, border_radius=4)
        left = min(x for x, _ in merge)
        top = min(y for _, y in merge)
        img = get_font(16, True).render("升级！", True, (255, 232, 140))
        bx, by = left * C.CELL, top * C.CELL - 26
        badge = pygame.Rect(bx - 4, by - 3, img.get_width() + 8, img.get_height() + 6)
        layer = pygame.Surface(badge.size, pygame.SRCALPHA)
        layer.fill((60, 44, 10, 220))
        surf.blit(layer, badge.topleft)
        pygame.draw.rect(surf, (255, 205, 90), badge, width=1, border_radius=4)
        surf.blit(img, (bx, by))

    # 坍塌/倾覆机制已移除，这里不再画"会塌！"预警
    return res


# ----------------------------------------------------------------------
# 特效：碎裂粒子 + 飘字
# ----------------------------------------------------------------------
def draw_effects(surf, particles, floaters):
    for p in particles:
        alpha = max(0, min(255, int(255 * p["life"] / p["max_life"])))
        size = max(1, int(p["size"] * (p["life"] / p["max_life"])))
        layer = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
        pygame.draw.rect(layer, (*p["color"], alpha), (0, 0, size * 2, size * 2),
                         border_radius=2)
        surf.blit(layer, (p["x"] - size, p["y"] - size))

    for f in floaters:
        alpha = max(0, min(255, int(255 * f["life"] / f["max_life"])))
        img = get_font(f.get("size", 20), True).render(f["text"], True, f["color"])
        img.set_alpha(alpha)
        surf.blit(img, (f["x"] - img.get_width() // 2, f["y"]))


# ----------------------------------------------------------------------
# HUD
# ----------------------------------------------------------------------
def draw_base_hp(surf, hp, hp_max):
    """基地血条画在部署平台的正面 —— 血条贴在"基地"上比放在角落直观。"""
    x0 = C.PLATFORM_X0 * C.CELL + 5
    x1 = (C.PLATFORM_X1 + 1) * C.CELL - 5
    y = C.PLATFORM_ROW * C.CELL + 14
    h = 14
    w = x1 - x0
    ratio = max(0.0, min(1.0, hp / hp_max))

    pygame.draw.rect(surf, (18, 20, 26), (x0, y, w, h), border_radius=6)
    col = ((92, 222, 132) if ratio > 0.5 else
           (250, 200, 80) if ratio > 0.25 else (240, 80, 80))
    fill = pygame.Rect(x0 + 2, y + 2, int((w - 4) * ratio), h - 4)
    if fill.width > 0:
        pygame.draw.rect(surf, col, fill, border_radius=4)
    pygame.draw.rect(surf, (120, 130, 150), (x0, y, w, h), width=1, border_radius=6)
    text(surf, f"{int(hp)} / {hp_max}", (x0 + w // 2, y + 1), 12, (245, 248, 255),
         bold=True, align="center")


def _baseline_text(surf, s, x, baseline, size, color, bold=False):
    """按基线对齐地画一段文字，返回宽度。混字号排版靠它对齐。"""
    f = get_font(size, bold)
    img = f.render(s, True, color)
    surf.blit(img, (x, baseline - f.get_ascent()))
    return img.get_width()


def draw_title(surf, t, diff_key="normal", endless=False):
    """开始界面：标题 + 飘落的方块装饰 + 开始提示。"""
    surf.fill(C.BG)

    # 背景网格
    for x in range(0, C.WIDTH, C.CELL):
        pygame.draw.line(surf, (22, 26, 36), (x, 0), (x, C.HEIGHT))
    for y in range(0, C.HEIGHT, C.CELL):
        pygame.draw.line(surf, (22, 26, 36), (0, y), (C.WIDTH, y))

    # 飘落的方块（纯装饰，用时间算位置，不存状态）
    kinds = list(C.KIND_COLOR.keys())
    shapes = [
        [(0, 0), (1, 0), (0, 1), (1, 1)],
        [(0, 0), (0, 1), (0, 2), (0, 3)],
        [(1, 0), (0, 1), (1, 1), (2, 1)],
        [(0, 0), (1, 0), (1, 1), (2, 1)],
    ]
    for i in range(9):
        speed = 26 + (i % 4) * 12
        px = (60 + i * 137) % (C.WIDTH - 80) + 20
        py = (t * speed + i * 97) % (C.HEIGHT + 160) - 80
        shape = shapes[i % len(shapes)]
        col = C.KIND_COLOR[kinds[i % len(kinds)]]
        alpha = 45 + (i % 3) * 18
        lay = pygame.Surface((C.CELL * 4, C.CELL * 4), pygame.SRCALPHA)
        for dx, dy in shape:
            pygame.draw.rect(lay, col + (alpha,),
                             (dx * C.CELL, dy * C.CELL, C.CELL - 2, C.CELL - 2),
                             border_radius=4)
        surf.blit(lay, (px, py))

    # 压暗，让文字更清楚
    mask = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
    mask.fill((8, 10, 16, 150))
    surf.blit(mask, (0, 0))

    _glow_text(surf, "塔防俄罗斯方块", (C.WIDTH // 2, 232), 64,
               (255, 244, 220), (150, 90, 10))
    _glow_text(surf, "T E T R I S   ×   T O W E R   D E F E N S E",
               (C.WIDTH // 2, 296), 20, (150, 162, 188), (10, 20, 40))

    # 难度选择：三个胶囊，← → 切换
    order = C.DIFFICULTY_ORDER
    chip_w, gap = 150, 16
    total_w = chip_w * len(order) + gap * (len(order) - 1)
    x0 = C.WIDTH // 2 - total_w // 2
    for i, key in enumerate(order):
        d = C.DIFFICULTY[key]
        r = pygame.Rect(x0 + i * (chip_w + gap), 372, chip_w, 40)
        # 无尽模式没有难度选择：三个胶囊统一变灰
        active = (key == diff_key) and not endless
        if endless:
            pygame.draw.rect(surf, (20, 23, 32), r, border_radius=10)
            pygame.draw.rect(surf, (38, 43, 56), r, width=2, border_radius=10)
            text(surf, d["name"], (r.centerx, r.y + 8), 20, (74, 80, 96),
                 align="center")
        else:
            pygame.draw.rect(surf, (44, 52, 74) if active else (26, 30, 42),
                             r, border_radius=10)
            pygame.draw.rect(surf, (255, 206, 90) if active else (54, 62, 82),
                             r, width=2, border_radius=10)
            text(surf, d["name"], (r.centerx, r.y + 8), 20,
                 (255, 236, 170) if active else C.TEXT_DIM, bold=active,
                 align="center")

    if not endless:
        text(surf, C.DIFFICULTY[diff_key]["desc"], (C.WIDTH // 2, 420), 16,
             C.TEXT_DIM, align="center")

    # 模式：↑↓ 切换
    mode = "无尽模式" if endless else "关卡模式（20 波）"
    mode_col = (255, 170, 110) if endless else (150, 200, 255)
    text(surf, mode, (C.WIDTH // 2, 448), 19, mode_col, bold=True, align="center")
    hint = "无限怪潮，战至终章！" if endless else "20 波通关"
    text(surf, hint, (C.WIDTH // 2, 472), 13, C.TEXT_DIM, align="center")

    if endless:
        text(surf, "↑ ↓ 切换模式", (C.WIDTH // 2, 496), 14,
             (120, 130, 152), align="center")
    else:
        text(surf, "← → 难度　　↑ ↓ 模式", (C.WIDTH // 2, 496), 14,
             (120, 130, 152), align="center")

    if int(t * 1.8) % 2 == 0:
        text(surf, "按 空格 开始", (C.WIDTH // 2, 534), 26, (255, 236, 170),
             bold=True, align="center")

    text(surf, "1 / 2 / 3 购买　　← → 移动　　↑ 旋转　　空格 落底",
         (C.WIDTH // 2, 578), 17, C.TEXT_DIM, align="center")
    text(surf, "ESC 退出", (C.WIDTH // 2, C.HEIGHT - 48), 15, (110, 118, 136),
         align="center")
    text(surf, "计算概论B 课程大作业", (C.WIDTH - 24, C.HEIGHT - 40), 14,
         (90, 98, 116), align="right")


def draw_enrage(surf, life, total=2.2):
    """本波超时：一条小型提示条（比 Boss 预警低一档，不占满屏）。"""
    k = 1.0 - max(0.0, life) / total          # 0 -> 1
    fade = min(1.0, life / 0.45)              # 最后 0.45 秒淡出
    w, height = 360, 62
    cx = C.WIDTH // 2
    top = 150
    # 出现时往上滑入一点点
    slide = int(14 * max(0.0, 1.0 - k * 7.0))
    box = pygame.Rect(cx - w // 2, top + slide, w, height)

    lay = pygame.Surface(box.size, pygame.SRCALPHA)
    lay.fill((58, 8, 8, 205))
    pygame.draw.rect(lay, (255, 96, 78, 210), lay.get_rect(), width=2, border_radius=10)
    lay.set_alpha(int(255 * fade))
    surf.blit(lay, box.topleft)

    layer = pygame.Surface(box.size, pygame.SRCALPHA)
    text(layer, "怪物暴走", (w // 2, 8), 24, (255, 236, 236), bold=True, align="center")
    text(layer, "本波超时 · 怪物直冲核心", (w // 2, 38), 13, (255, 186, 176),
         align="center")
    layer.set_alpha(int(255 * fade))
    surf.blit(layer, box.topleft)


# ---- 暂停面板布局常量（绘制和命中判定共用）----
PAUSE_W, PAUSE_H = 440, 430
TRACK_W, TRACK_H = 16, 120
SLIDER_TOP_OFF = 96          # 滑条顶端相对面板顶部的偏移
SLIDER_LABEL_OFF = SLIDER_TOP_OFF + TRACK_H + 10
SLIDER_PCT_OFF = SLIDER_TOP_OFF + TRACK_H + 34
MENU_TOP_OFF = 296
MENU_GAP = 46


def pause_panel():
    panel = pygame.Rect(0, 0, PAUSE_W, PAUSE_H)
    panel.center = (C.WIDTH // 2, C.HEIGHT // 2)
    return panel


def pause_slider_rects():
    """两条竖滑条的可拖动区域：{"sfx": Rect, "music": Rect}。"""
    panel = pause_panel()
    top = panel.y + SLIDER_TOP_OFF
    cx1 = panel.centerx - 64
    cx2 = panel.centerx + 64
    return {
        "sfx": pygame.Rect(cx1 - 22, top - 12, TRACK_W + 44, TRACK_H + 24),
        "music": pygame.Rect(cx2 - 22, top - 12, TRACK_W + 44, TRACK_H + 24),
    }


def pause_menu_rects():
    panel = pause_panel()
    return [pygame.Rect(panel.x + 52, panel.y + MENU_TOP_OFF + i * MENU_GAP,
                        panel.width - 104, 38) for i in range(2)]


def _draw_slider(surf, box, value, label):
    """一条竖滑条：深色轨道 + 红色填充 + 白色圆钮 + 百分比。"""
    cx = box.centerx
    top = box.y + 12
    track = pygame.Rect(cx - TRACK_W // 2, top, TRACK_W, TRACK_H)

    pygame.draw.rect(surf, (46, 50, 62), track, border_radius=TRACK_W // 2)

    fill_h = int(TRACK_H * value)
    if fill_h > 2:
        fill = pygame.Rect(track.x, track.bottom - fill_h, TRACK_W, fill_h)
        pygame.draw.rect(surf, (226, 58, 72), fill, border_radius=TRACK_W // 2)

    knob_y = track.bottom - fill_h
    pygame.draw.circle(surf, (18, 20, 28), (cx, knob_y + 2), 11)
    pygame.draw.circle(surf, (250, 250, 252), (cx, knob_y), 10)
    pygame.draw.circle(surf, (198, 202, 214), (cx, knob_y), 10, 1)

    text(surf, label, (cx, box.y + TRACK_H + 20), 16, (214, 222, 236),
         bold=True, align="center")
    text(surf, f"{int(round(value * 100))}%", (cx, box.y + TRACK_H + 44), 15,
         (146, 154, 172), align="center")


def draw_pause(surf, cursor, vol=None):
    """暂停遮罩 + 音量滑条 + 菜单（滑条可鼠标拖动，也可用键盘调）。"""
    vol = vol or {"sfx": 1.0, "music": 0.55}
    mask = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
    mask.fill((6, 8, 14, 205))
    surf.blit(mask, (0, 0))

    panel = pause_panel()
    pygame.draw.rect(surf, (22, 26, 36), panel, border_radius=16)
    pygame.draw.rect(surf, (62, 74, 98), panel, width=2, border_radius=16)

    text(surf, "已暂停", (panel.centerx, panel.y + 22), 28, (255, 244, 220),
         bold=True, align="center")
    pygame.draw.line(surf, (48, 56, 74), (panel.x + 36, panel.y + 66),
                     (panel.right - 36, panel.y + 66), 1)

    rects = pause_slider_rects()
    _draw_slider(surf, rects["sfx"], vol["sfx"], "音效")
    _draw_slider(surf, rects["music"], vol["music"], "音乐")

    items = ("继续游戏", "退出游戏")
    for i, label in enumerate(items):
        r = pause_menu_rects()[i]
        if i == cursor:
            pygame.draw.rect(surf, (48, 56, 78), r, border_radius=8)
            pygame.draw.rect(surf, (255, 206, 90), r, width=2, border_radius=8)
        text(surf, label, (r.centerx, r.y + 7), 19,
             (255, 236, 170) if i == cursor else C.TEXT_DIM,
             bold=(i == cursor), align="center")

    text(surf, "拖动滑条 / [ ] - = 调音量　　回车确认　　ESC 继续",
         (panel.centerx, panel.bottom - 34), 14, C.TEXT_DIM, align="center")


def draw_hud(surf, state):
    # 金币
    text(surf, "金币", (24, 24), 15, C.TEXT_DIM)
    gold_color = (250, 210, 110) if state["gold"] >= 0 else (250, 90, 90)
    text(surf, str(state["gold"]), (66, 20), 28, gold_color, bold=True)


    # 波次面板
    combat = state.get("combat")
    box = pygame.Rect(18, 62, 250, 148)
    pygame.draw.rect(surf, (22, 26, 36), box, border_radius=10)
    pygame.draw.rect(surf, (56, 66, 88), box, width=2, border_radius=10)
    pygame.draw.rect(surf, (255, 206, 90), (box.x, box.y + 10, 4, box.height - 20),
                     border_radius=2)

    text(surf, "WAVE", (box.x + 16, box.y + 10), 13, C.TEXT_DIM, bold=True)
    if state.get("diff"):
        text(surf, state["diff"], (box.right - 16, box.y + 9), 13, (150, 160, 182),
             bold=True, align="right")

    # 大号波次数字 + 小号总数，按基线对齐
    base = box.y + 66
    w1 = _baseline_text(surf, str(state["wave"]), box.x + 16, base, 42,
                        (255, 236, 170), bold=True)
    if state.get("endless"):
        _baseline_text(surf, "∞", box.x + 16 + w1 + 8, base, 24,
                       (255, 170, 110), bold=True)
    else:
        _baseline_text(surf, f"/{state['wave_total']}", box.x + 16 + w1 + 8, base,
                       18, C.TEXT_DIM, bold=True)

    # 分数只在无尽模式显示（关卡模式没有最高分，分数也不展示）
    if state.get("endless"):
        score = state.get("score", 0)
        text(surf, "分数", (box.x + 16, box.bottom + 14), 13, C.TEXT_DIM)
        text(surf, f"{score:,}", (box.right - 16, box.bottom + 6), 24,
             (255, 226, 140), bold=True, align="right")
        clears_y = box.bottom + 52
    else:
        clears_y = box.bottom + 14

    # 分隔线
    pygame.draw.line(surf, (48, 56, 74), (box.x + 16, box.y + 74),
                     (box.right - 16, box.y + 74), 1)

    if combat is not None:
        n = len(combat.monsters) + len(combat.queue)
        label_x = box.x + 16
        value_x = box.x + 108

        _baseline_text(surf, "剩余怪物", label_x, box.y + 100, 14, C.TEXT_DIM)
        _baseline_text(surf, str(n), value_x, box.y + 100, 22,
                       (255, 120, 120) if n > 0 else (140, 220, 160), bold=True)

        if combat.state == "wave":
            t = max(0.0, combat.wave_timer)
            col = C.BAD if combat.enraged else ((250, 210, 110) if t < 10 else C.TEXT)
            val = f"{int(t)}s"      # 超时后就是 0s，不用特意写"暴走"
            _baseline_text(surf, "本波剩余", label_x, box.y + 130, 14, C.TEXT_DIM)
            _baseline_text(surf, val, value_x, box.y + 130, 18, col, bold=True)
        elif combat.state == "cleared":
            _baseline_text(surf, "本波状态", label_x, box.y + 130, 14, C.TEXT_DIM)
            _baseline_text(surf, "已清空", value_x, box.y + 130, 18, (120, 220, 150),
                           bold=True)
        if getattr(combat, "clears", 0) > 0:
            mult = combat.damage_mult()
            _baseline_text(surf, f"消行 {combat.clears} · 伤害 ×{mult:.2f}",
                           box.x + 16, clears_y, 14, (255, 210, 130))

        if combat.state == "ready" and combat.wave == 0:
            _baseline_text(surf, "准备时间", label_x, box.y + 130, 14, C.TEXT_DIM)
            _baseline_text(surf, f"{max(0.0, combat.gap_timer):.0f}s", value_x,
                           box.y + 130, 18, (255, 210, 120), bold=True)
        elif combat.state == "ready":
            _baseline_text(surf, "下波倒计时", label_x, box.y + 130, 14, C.TEXT_DIM)
            _baseline_text(surf, f"{max(0.0, combat.gap_timer):.0f}s", value_x,
                           box.y + 130, 18, C.TEXT, bold=True)

    # 底部操作提示（随阶段变化）
    hint = state.get("hint") or "← → 移动    ↑ 旋转    ↓ 加速    空格 落底    ESC 退出"
    rect = text(surf, hint, (C.WIDTH // 2, C.HEIGHT - 30), 18, C.TEXT_DIM, align="center")
    # 提示条背景压在画面最下方，不遮建造区
    panel = rect.inflate(28, 12)
    layer = pygame.Surface(panel.size, pygame.SRCALPHA)
    layer.fill((10, 12, 18, 190))
    surf.blit(layer, panel.topleft)
    text(surf, hint, (C.WIDTH // 2, C.HEIGHT - 30), 18, C.TEXT_DIM, align="center")

    # 临时提示（例如"金币不足"）
    if state.get("toast"):
        toast = state["toast"]
        img_rect = text(surf, toast, (C.WIDTH // 2, 150), 22, (255, 120, 120), bold=True,
                        align="center")
        ring = img_rect.inflate(24, 12)
        pygame.draw.rect(surf, (60, 24, 24), ring, border_radius=8)
        pygame.draw.rect(surf, (200, 70, 70), ring, width=2, border_radius=8)
        text(surf, toast, (C.WIDTH // 2, 150), 22, (255, 140, 140), bold=True, align="center")

    # 胜负
    combat = state.get("combat")
    if combat is not None and combat.state in ("lost", "won"):
        mask = pygame.Surface((C.WIDTH, C.HEIGHT), pygame.SRCALPHA)
        mask.fill((0, 0, 0, 150))
        surf.blit(mask, (0, 0))
        if combat.state == "lost":
            big, sub, col = "基地陷落", "核心血量归零", C.BAD
        else:
            big, sub, col = "守住全部波次", f"共 {combat.wave} 波", (120, 230, 150)
        text(surf, big, (C.WIDTH // 2, C.HEIGHT // 2 - 60), 44, col, bold=True, align="center")
        text(surf, sub, (C.WIDTH // 2, C.HEIGHT // 2), 20, C.TEXT, align="center")
        if state.get("endless"):
            sc = state.get("score", 0)
            best = state.get("best", 0)
            text(surf, f"分数 {sc:,}", (C.WIDTH // 2, C.HEIGHT // 2 + 34), 24,
                 (255, 226, 140), bold=True, align="center")
            if best:
                text(surf, f"最高 {best:,}", (C.WIDTH // 2, C.HEIGHT // 2 + 64),
                     16, C.TEXT_DIM, align="center")
            text(surf, "按回车重新开始", (C.WIDTH // 2, C.HEIGHT // 2 + 96), 18,
                 C.TEXT_DIM, align="center")
        else:
            text(surf, "按回车重新开始", (C.WIDTH // 2, C.HEIGHT // 2 + 44), 18,
                 C.TEXT_DIM, align="center")
