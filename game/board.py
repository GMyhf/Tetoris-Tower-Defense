"""棋盘 / 落位判定 / 重心稳定判定。

对应《规则说明书》第 4 章。这里没有任何物理引擎，
全部是格子级的离散判定，因此行为完全可预测、可单步调试。
"""

from . import config as C


class Board:
    """建造区、地基、核心与已放置方块的集合。"""

    def __init__(self):
        self.blocks = {}    # (x, y) -> {"kind": str, "star": int, "pid": int}
        self.next_pid = 0
        self.holes = set()  # 地基镂空的列 x（本原型默认没有）
        self.core = {
            (x, y)
            for x in range(C.CORE_X, C.CORE_X + C.CORE_W)
            for y in range(C.CORE_Y, C.CORE_Y + C.CORE_H)
        }

    # ------------------------------------------------------------------
    # 查询
    # ------------------------------------------------------------------
    def in_build(self, x):
        """x 是否在建造区横向范围内。"""
        return C.BUILD_X0 <= x <= C.BUILD_X1

    def is_platform_x(self, x):
        return C.PLATFORM_X0 <= x <= C.PLATFORM_X1

    def is_floor(self, x, y):
        """该格是否是支撑面：悬空平台（平台那一行，只有平台宽度内有支撑）。"""
        return y == C.PLATFORM_ROW and self.is_platform_x(x) and x not in self.holes

    def is_solid(self, x, y):
        """碰撞用：越界、平台、已有方块都算实体。

        核心挂在平台**下面**，不参与方块碰撞 —— 方块根本下不到那一层（掉下去就碎了）。
        """
        if x < 0 or x >= C.COLS or y >= C.ROWS:
            return True
        if self.is_floor(x, y):
            return True
        return (x, y) in self.blocks

    def is_support(self, x, y):
        """支撑判定用：只认真实存在的支撑面，越界不算支撑。"""
        if not (0 <= x < C.COLS and 0 <= y < C.ROWS):
            return False
        return self.is_floor(x, y) or (x, y) in self.blocks

    # ------------------------------------------------------------------
    # 下落与落位
    # ------------------------------------------------------------------
    def landing_y(self, cells, ax, ay):
        """从 ay 开始逐格下落，返回停止时的 y 偏移。"""
        while not any(self.is_solid(ax + dx, ay + dy + 1) for dx, dy in cells):
            ay += 1
        return ay

    def can_move_down(self, cells, ax, ay):
        return not any(self.is_solid(ax + dx, ay + dy + 1) for dx, dy in cells)

    def can_move_side(self, cells, ax, ay, step):
        return not any(self.is_solid(ax + dx + step, ay + dy) for dx, dy in cells)

    # ------------------------------------------------------------------
    # 合法性 + 重心稳定判定（规则说明书 4.4）
    # ------------------------------------------------------------------
    def supports_of(self, pts):
        return [(x, y + 1) for (x, y) in pts if self.is_support(x, y + 1)]

    def is_stable(self, pts):
        """单块稳定性：整块重心必须落在实际支撑点的水平跨度之内。

        支撑区间不要求连续 —— 允许跨过镂空架桥，这是设计上的进阶技巧。
        """
        sups = self.supports_of(pts)
        if not sups:
            return False
        center_x = sum(x + 0.5 for x, _ in pts) / len(pts)
        lo = min(x for x, _ in sups)
        hi = max(x for x, _ in sups) + 1
        return lo - 1e-9 <= center_x <= hi + 1e-9

    # ------------------------------------------------------------------
    # 整体倾覆判定
    # ------------------------------------------------------------------
    def _component(self, blocks, seed):
        """与 seed 四连通的一组方块。"""
        if seed not in blocks:
            return set()
        seen = {seed}
        stack = [seed]
        while stack:
            x, y = stack.pop()
            for nb in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nb in blocks and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        return seen

    def _contacts(self, cells):
        """该组方块与平台直接接触的格子（决定它站在多宽的底座上）。"""
        return [(x, y) for (x, y) in cells
                if self.is_floor(x, y + 1)]

    # ------------------------------------------------------------------
    # 结构受力分析：逐层判断会不会塌
    # ------------------------------------------------------------------
    def _support_with(self, x, y, blocks):
        if not (0 <= x < C.COLS and 0 <= y < C.ROWS):
            return False
        return (self.is_floor(x, y) or (x, y) in self.core or (x, y) in blocks)

    def collapse_plan(self, extra_cells=()):
        """逐层受力分析，返回"会塌下来的那部分格子"。

        做法：从最底层往上，每一层都把这层及其以上当成一个整体，
        看它的重心有没有落在这层与下一层的接触带上。
        一旦某一层托不住上方的重量，就从这一层断开 —— 上面整块塌掉。

        和"只看总重心"的区别：这是**分层**的，所以能塌一半。
        一根歪到右边的塔，可能只是上半截飞出去，底座还留着。
        """
        blocks = dict(self.blocks)
        for c in extra_cells:
            blocks[c] = {"kind": "tmp", "star": 1}
        if not blocks:
            return set()

        rows = sorted({y for _, y in blocks}, reverse=True)
        for y in rows:
            above = {c for c in blocks if c[1] <= y}
            contacts = [x for (x, yy) in above
                        if yy == y and self._support_with(x, yy + 1, blocks)]
            if not contacts:
                return above                      # 整片悬空
            lo = min(contacts) - C.COLLAPSE_MARGIN
            hi = max(contacts) + 1 + C.COLLAPSE_MARGIN
            com = sum(x + 0.5 for x, _ in above) / len(above)
            if not (lo - 1e-9 <= com <= hi + 1e-9):
                return above                      # 这一层托不住，上面塌

            # 细高比：这一层以上细得过分，也会断（按真实接触宽度算）
            if C.SLENDERNESS_LIMIT:
                h = max(yy for _, yy in above) - min(yy for _, yy in above) + 1
                width = max(contacts) - min(contacts) + 1
                if h > width * C.SLENDERNESS_LIMIT:
                    return above
        return set()

    def topple_check(self, extra_cells):
        """兼容旧调用：整片结构站不站得住。"""
        cells = self.collapse_plan(extra_cells)
        return bool(cells), {} if not cells else {"cells": cells}

    def structure_guides(self):
        """给渲染层用：当前结构的总重心与底座支撑带。"""
        if not self.blocks:
            return None
        comp = set(self.blocks)
        contacts = self._contacts(comp)
        if not contacts:
            return None
        com_x = sum(x + 0.5 for x, _ in comp) / len(comp)
        return {"com_x": com_x,
                "lo": min(x for x, _ in contacts),
                "hi": max(x for x, _ in contacts) + 1}

    def full_rows(self):
        """整行填满（平台宽度内每一列都有方块）的行号。"""
        out = []
        for y in range(C.PLATFORM_ROW):
            if all((x, y) in self.blocks
                   for x in range(C.PLATFORM_X0, C.PLATFORM_X1 + 1)):
                out.append(y)
        return out

    def clear_rows(self):
        """消行：删掉填满的整行，再把上方的方块整体下移相应的行数。

        返回 (被清掉的 [(x, y, info), ...], 行数)。
        """
        rows = self.full_rows()
        if not rows:
            return [], 0
        cleared = []
        for y in rows:
            for x in range(C.BUILD_X0, C.BUILD_X1 + 1):
                info = self.blocks.pop((x, y), None)
                if info:
                    cleared.append((x, y, info))

        # 小人本身被消掉的那几块 → 剩下的残块从此没有功能
        dead_pids = {info["pid"] for (x, y, info) in cleared
                     if info.get("unit") == (x, y)}

        shifted = {}
        for (x, y), info in self.blocks.items():
            drop = sum(1 for r in rows if r > y)   # 下方消掉几行就下移几格
            shifted[(x, y + drop)] = info
        self.blocks = shifted

        # 小人的坐标跟着一起下移
        for info in shifted.values():
            u = info.get("unit")
            if u is not None:
                info["unit"] = (u[0], u[1] + sum(1 for r in rows if r > u[1]))
            if info["pid"] in dead_pids:
                info["dead"] = True
        return cleared, len(rows)

    def base_contacts(self, extra_cells=()):
        """结构"踩"在平台上的那些格子的 x 坐标。"""
        cells = set(self.blocks) | set(extra_cells)
        return [x for (x, y) in cells if self.is_floor(x, y + 1)]

    def structure_stable(self, extra_cells=()):
        """整体重心是否落在平台接触带的跨度内（含容差）。

        只看**整座塔的总重心**，不看每一层、也不限制能往外挑多远 ——
        只要总重心还压在平台上，伸多远都算稳。
        """
        cells = set(self.blocks) | set(extra_cells)
        if not cells:
            return True
        xs = self.base_contacts(extra_cells)
        if not xs:
            return False
        cx = sum(x + 0.5 for x, _ in cells) / len(cells)
        lo = min(xs) - C.COLLAPSE_MARGIN
        hi = max(xs) + 1 + C.COLLAPSE_MARGIN
        return lo <= cx <= hi

    def grounded_cells(self):
        """从贴着平台的格子出发沿方块连通性扩散 —— 得到"还有支撑"的格子。"""
        stack = [c for c in self.blocks if self.is_floor(c[0], c[1] + 1)]
        seen = set(stack)
        while stack:
            x, y = stack.pop()
            for nb in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if nb in self.blocks and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        return seen

    def drop_unsupported(self):
        """拆掉支撑后，和平台失去连接的方块会掉下去。返回掉落的格子。"""
        grounded = self.grounded_cells()
        drop = [c for c in self.blocks if c not in grounded]
        for c in drop:
            self.blocks.pop(c, None)
        return drop

    def check_final(self, cells, ax, ay):
        """给定一个确定的落点，判断它成不成立；返回 (是否合法, 失败原因)。

        这一步不做任何"滑落"补偿，只回答"这个位置站得住吗"。
        """
        pts = [(ax + dx, ay + dy) for dx, dy in cells]

        if any(not self.in_build(x) for x, _ in pts):
            return False, "越界"          # 横向超出建造区
        if any(y >= C.PLATFORM_ROW for _, y in pts):
            return False, "跌落"          # 从平台边缘掉下去，摔到地面
        if any((x, y) in self.blocks for x, y in pts):
            return False, "重叠"          # 正常不会发生，防御性判断
        # 重力/重心约束已移除：不越界、不重叠就允许放置
        return True, ""

    def evaluate(self, cells, ax, ay):
        return self.check_final(cells, ax, ay)

    def simulate_landing(self, cells, ax, ay=0, kind=None):
        """落位：从当前位置受重力下落，落到哪儿算哪儿。

        **不做滑落补偿** —— 方块不会自己横着挪位置。
        只检查越界/跌落/重叠，不再判定重心是否站稳。
        """
        y = self.landing_y(cells, ax, ay)

        # 合体优先：方块完全叠合在同样的方块上时不占位置，改让下方升星。
        merged = self.merge_target(cells, ax, y, kind) if y <= C.GROUND_ROW else None
        if merged:
            return {"x": ax, "y": y, "ok": True, "reason": "",
                    "slid": False, "merge": merged}

        ok, reason = self.check_final(cells, ax, y)
        if not ok:
            return {"x": ax, "y": y, "ok": False, "reason": reason, "slid": False}

        # 坍塌机制已移除：落上去就永久留在那儿
        return {"x": ax, "y": y, "ok": True, "reason": "", "slid": False}

    def bad_cells(self, cells, ax, ay):
        """预览用：返回"落位后会失败"的格子列表（用于画红叉）。"""
        ok, reason = self.evaluate(cells, ax, ay)
        pts = [(ax + dx, ay + dy) for dx, dy in cells]
        if ok:
            return []

        if reason in ("跌落", "越界", "倾覆"):
            return pts
        if reason == "倾倒":
            # 只把悬挑出去、没有支撑的格子标红，画面上更精确
            out = [p for p in pts if not self.is_support(p[0], p[1] + 1)]
            return out or pts
        return pts

    # ------------------------------------------------------------------
    # 写入
    # ------------------------------------------------------------------
    def place(self, piece, ax, ay):
        """放置方块：每一格各自成为一个独立单位（塔），并记录它属于哪一块。"""
        pid = self.next_pid
        self.next_pid += 1
        pts = list(piece.pts_at(ax, ay))
        mx = min(x for x, _ in pts)
        my = min(y for _, y in pts)
        shape = tuple(sorted((x - mx, y - my) for x, y in pts))
        # 这块的"小人"站在离质心最近的那一格 —— 它决定了整块的功能
        gx = sum(x for x, _ in pts) / len(pts)
        gy = sum(y for _, y in pts) / len(pts)
        unit = min(pts, key=lambda c: (c[0] - gx) ** 2 + (c[1] - gy) ** 2)
        for (x, y) in pts:
            self.blocks[(x, y)] = {"kind": piece.kind,
                                "star": getattr(piece, "star", 1), "pid": pid,
                                   "rot": getattr(piece, "rot", 0), "shape": shape,
                                   "unit": unit}

    def merge_target(self, cells, ax, ay, kind=None):
        """合体判定：必须**同类型 + 同形状 + 同朝向 + 同一块**，且完全覆盖那一块。

        偏移量不能写死成"方块高度" —— S/Z 这种带缺口的形状落下来会咬进下方凹槽，
        实际偏移比高度小。所以这里把 1..高度 的偏移都试一遍，
        找到"整块每一格都正好盖住同一块方块的格子"的那个偏移。
        """
        if kind is None:
            return None

        h = max(dy for _, dy in cells) + 1
        for off in range(1, h + 1):
            below = []
            pids = set()
            ok = True
            for dx, dy in cells:
                t = (ax + dx, ay + dy + off)
                info = self.blocks.get(t)
                if info is None or info["kind"] != kind:
                    ok = False
                    break
                pids.add(info.get("pid"))
                below.append(t)
            if not ok or len(pids) != 1:
                continue

            pid = next(iter(pids))
            if sum(1 for v in self.blocks.values() if v.get("pid") == pid) != len(cells):
                continue                      # 只盖住那一块的一部分，不算
            if any(self.blocks[t]["star"] >= C.STAR_MAX for t in below):
                continue                      # 已经满星
            return below

        return None

    def upgrade(self, cells, piece_star=1):
        """被覆盖的格子升星。

        规则：取「场上方块星级」和「落下方块星级」中较高的 +1。
        所以 1★ + 2★ → 3★，2★ + 2★ → 3★，5★ + 3★ → 6★。
        """
        for c in cells:
            info = self.blocks.get(c)
            if info:
                best = max(info["star"], piece_star)
                info["star"] = min(C.STAR_MAX, best + 1)

    def preview_star(self, cells, piece_star=1):
        """预览这次合体后会是几星（给提示文字用）。"""
        for c in cells:
            info = self.blocks.get(c)
            if info:
                return min(C.STAR_MAX, max(info["star"], piece_star) + 1)
        return piece_star

    def remove_cell(self, x, y):
        """拆掉一格（独立塔），返回原本的信息；没东西就返回 None。"""
        return self.blocks.pop((x, y), None)

    def count(self):
        return len(self.blocks)
