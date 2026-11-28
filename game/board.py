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

    def is_floor(self, x, y):
        """该格是否是地面（含建造区外的普通地面，不含镂空）。"""
        return y == C.GROUND_ROW and x not in self.holes

    def is_solid(self, x, y):
        """碰撞用：越界、地面、核心、已有方块都算实体。"""
        if x < 0 or x >= C.COLS or y >= C.ROWS:
            return True
        if self.is_floor(x, y):
            return True
        if (x, y) in self.core:
            return True
        return (x, y) in self.blocks

    def is_support(self, x, y):
        """支撑判定用：只认真实存在的实体，越界不算支撑。"""
        if not (0 <= x < C.COLS and 0 <= y < C.ROWS):
            return False
        return self.is_floor(x, y) or (x, y) in self.core or (x, y) in self.blocks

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
        """该组方块与地基/核心直接接触的格子（决定它站在多宽的底座上）。"""
        return [(x, y) for (x, y) in cells
                if self.is_floor(x, y + 1) or (x, y + 1) in self.core]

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

    def check_final(self, cells, ax, ay):
        """给定一个确定的落点，判断它成不成立；返回 (是否合法, 失败原因)。

        这一步不做任何"滑落"补偿，只回答"这个位置站得住吗"。
        """
        pts = [(ax + dx, ay + dy) for dx, dy in cells]

        if any(y > C.GROUND_ROW for _, y in pts):
            return False, "跌落"          # 穿过镂空掉到地面以下
        if any(not self.in_build(x) for x, _ in pts):
            return False, "越界"          # 落出建造区横向范围
        if any((x, y) in self.blocks or (x, y) in self.core for x, y in pts):
            return False, "重叠"          # 正常不会发生，防御性判断
        if not self.is_stable(pts):
            return False, "倾倒"          # 单块重心落在支撑区间之外
        return True, ""

    def evaluate(self, cells, ax, ay):
        return self.check_final(cells, ax, ay)

    def simulate_landing(self, cells, ax, ay=0, kind=None):
        """真·落位：下落 → 站不稳就往倾倒方向滑一格 → 再下落，直到站稳。

        这一条是必须的。否则会出现"方块右臂正好架在核心/柱子的一角上，
        于是卡在半空被判定倾倒"这种反物理的情况 —— 现实中它会翻倒落地。
        """
        x = ax
        x = ax
        y = ay
        visited = {ax}          # 记录滑过的列，防止来回横跳把循环跑满
        for _ in range(48):
            y = self.landing_y(cells, x, ay)

            # 合体优先：方块正好完全覆盖在已有方块上时，它不会占位置，
            # 而是让下方那组格子升星。所以不需要做稳定性判定。
            merged = self.merge_target(cells, x, y, kind) if y <= C.GROUND_ROW else None
            if merged:
                return {"x": x, "y": y, "ok": True, "reason": "",
                        "slid": x != ax, "merge": merged}

            ok, reason = self.check_final(cells, x, y)
            if ok:
                pts = [(x + dx, y + dy) for dx, dy in cells]
                plan = self.collapse_plan(pts)
                return {"x": x, "y": y, "ok": True, "reason": "", "slid": x != ax,
                        "collapse": plan}
            if reason != "倾倒":
                return {"x": x, "y": y, "ok": False, "reason": reason, "slid": x != ax}

            # 倾倒：先看它往哪边翻，然后滑一格
            pts = [(x + dx, y + dy) for dx, dy in cells]
            sups = self.supports_of(pts)
            if not sups:
                return {"x": x, "y": y, "ok": False, "reason": "越界", "slid": x != ax}
            com = sum(px + 0.5 for px, _ in pts) / len(pts)
            lo = min(px for px, _ in sups)
            hi = max(px for px, _ in sups) + 1
            step = -1 if com < lo else 1
            nx = x + step
            if any(not self.in_build(nx + dx) for dx, _ in cells):
                return {"x": x, "y": y, "ok": False, "reason": "越界", "slid": True}
            if nx in visited:
                # 左右横跳：两边都站不住，判定倾倒（别再用假坐标兜底）
                return {"x": x, "y": y, "ok": False, "reason": "倾倒",
                        "slid": x != ax, "unstable": True}
            visited.add(nx)
            x = nx
            ay = 0

        return {"x": x, "y": y, "ok": False, "reason": "倾倒",
                "slid": x != ax, "unstable": True}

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
        for (x, y) in piece.pts_at(ax, ay):
            self.blocks[(x, y)] = {"kind": piece.kind, "star": 1, "pid": pid}

    def merge_target(self, cells, ax, ay, kind=None):
        """合体判定：必须**同类型 + 同形状 + 同朝向 + 同一块**才能合体。

        判据：设方块高度为 h，整块每一格在它正下方 h 格处都有**同类型**的已有方块，
        并且这些格子：
          · 全部属于**同一块**已放置的方块（不能是几块拼出来的形似轮廓）
          · 正好覆盖那一块的全部格子（不能只盖住它的一半）
        合体时方块消失，被覆盖的每一格全部升星。
        """
        h = max(dy for _, dy in cells) + 1
        if kind is None:
            return None

        below = []
        pids = set()
        for dx, dy in cells:
            t = (ax + dx, ay + dy + h)
            info = self.blocks.get(t)
            if info is None:
                return None
            if info["kind"] != kind:
                return None
            if info["star"] >= C.STAR_MAX:
                return None
            pids.add(info.get("pid"))
            below.append(t)

        if len(pids) != 1:
            return None                      # 几块拼出来的轮廓，不算合体
        pid = next(iter(pids))
        if sum(1 for v in self.blocks.values() if v.get("pid") == pid) != len(cells):
            return None                      # 只盖住那一块的一部分，也不算

        return below

    def upgrade(self, cells):
        """被合体覆盖的格子全部升星。"""
        for c in cells:
            info = self.blocks.get(c)
            if info:
                info["star"] = min(C.STAR_MAX, info["star"] + 1)

    def count(self):
        return len(self.blocks)
