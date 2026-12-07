"""战斗系统：塔、怪物、波次。

设计要点：
  · 塔是"每格一个"，直接读 board.blocks 里的 kind / star
  · 怪物走格子坐标系（浮点），渲染时乘 CELL 换成像素
  · 全部按 tick 结算，不依赖帧率
"""

import math
import random

from . import config as C


class Monster:
    """一只怪。坐标为格子空间（浮点），y = C.MARCH_ROW 是地面之上那一行。"""

    __slots__ = ("kind", "x", "y", "hp", "max_hp", "speed", "dmg", "cd",
                 "attack_timer", "enraged", "alive", "hit_flash", "size",
                 "raged", "summon_timer", "slam_timer", "final", "boss_level",
                 "summon_cd", "slam_cd", "armor",
                 "burn_t", "burn_dps", "slow_t", "slow_f")

    def __init__(self, kind, x, y, hp_mult=1.0):
        st = C.MONSTER[kind]
        self.kind = kind
        self.x = x
        self.y = y
        self.hp = st["hp"] * hp_mult
        self.max_hp = self.hp
        self.speed = st["speed"]
        self.dmg = st["dmg"]
        self.cd = st["cd"]
        self.size = st.get("size", 1)      # 占几格宽（Boss 是 2）
        self.attack_timer = 0.0
        self.enraged = False               # 波次超时的狂怒（所有怪）
        self.raged = False                 # Boss 专属：半血狂暴
        self.summon_timer = C.BOSS_SUMMON_CD
        self.slam_timer = C.BOSS_SLAM_CD
        self.final = False                 # 是否是最终 Boss（第 20 波）
        self.boss_level = 1                # Boss 等级（1~10），越高技能越强
        self.summon_cd = C.BOSS_SUMMON_CD  # 该 Boss 的召唤间隔
        self.slam_cd = C.BOSS_SLAM_CD      # 该 Boss 的砸地冷却
        self.armor = 0.0                   # 减伤比例（5 级起）
        self.burn_t = 0.0                  # 剩余燃烧时间
        self.burn_dps = 0.0
        self.slow_t = 0.0                  # 剩余减速时间
        self.slow_f = 1.0                  # 减速后的速度倍率
        self.alive = True
        self.hit_flash = 0.0

    def draw_pos(self):
        return self.x * C.CELL + C.CELL / 2, self.y * C.CELL + C.CELL / 2


class Combat:
    def __init__(self, board, rng=None, params=None, endless=False):
        self.board = board
        self.rng = rng or random.Random()

        self.monsters = []
        self.core_turrets = []   # 消行时被吸进核心的塔（不占格子，照常开火）
        self.sfx = []            # 待播的音效事件，由 main 每帧取走
        self.clears = 0          # 累计消行次数（决定全局伤害倍率）
        self.endless = endless   # 无尽模式：没有通关条件
        self.score = 0           # 得分（击杀 / 守波 / 消行）
        self.scored_texts = []   # 飘分用（由 main 消费）
        self.beams = []          # (x1, y1, x2, y2, life, color)
        self.shocks = []         # Boss 砸地的冲击波 (x, y, life, max_life)
        self.shells = []         # 投石车的抛射物
        self.blasts = []         # 投石落地扬起的尘土 (x, y, life, max_life)

        self.wave = 0
        self.state = "ready"     # ready / wave / cleared / won / lost
        self.queue = []          # 本波还没出场的怪物类型
        self.spawn_timer = 0.0
        self.wave_timer = 0.0
        self.gap_timer = C.WAVE_FIRST_GAP
        self.enraged = False

        self.params = params or C.DIFFICULTY[C.DEFAULT_DIFFICULTY]
        self.core_max_hp = self.params["core"]
        self.hp = self.core_max_hp
        self.gold_banked = 0     # 待结算给玩家的金币
        self.kills = 0

        for info in self.board.blocks.values():
            info.setdefault("cd", 0.0)

    # ------------------------------------------------------------------
    # 塔
    # ------------------------------------------------------------------
    def _tower_stats(self, info):
        st = C.TOWER[info["kind"]]
        star = info.get("star", 1)
        cd = st["cooldown"] * (C.STAR_COOLDOWN_RATE ** (star - 1))
        dmg = st["damage"] * (C.STAR_DAMAGE_RATE ** (star - 1))
        return st["range"], cd, dmg

    def _visible(self, m):
        """只打屏幕内的怪 —— 别对着还没进场的敌人开火。"""
        return (-0.5 <= m.x <= C.COLS + 0.5) and (-1.0 <= m.y <= C.ROWS)

    def _dist(self, m, cx, cy):
        """有效距离：垂直方向按 VERTICAL_RANGE_WEIGHT 折算，塔垒高了也够得着地面。"""
        return math.hypot(m.x - cx, (m.y - cy) * C.VERTICAL_RANGE_WEIGHT)

    def _targets_in_range(self, cx, cy, reach, limit=1):
        """范围内最近的若干个怪。霰弹类一次能打好几个。"""
        cand = []
        for m in self.monsters:
            if not m.alive or not self._visible(m):
                continue
            d = self._dist(m, cx, cy)
            if d <= reach:
                cand.append((d, m))
        cand.sort(key=lambda t: t[0])
        return [m for _, m in cand[:limit]]

    def _sfx(self, name):
        # 同一帧只记一次：几十座塔同时开火时不必塞几十条相同事件
        if name in self.sfx:
            return
        self.sfx.append(name)

    def take_events(self):
        """把这一帧累积的音效事件取走（并清空）。"""
        out = self.sfx
        self.sfx = []
        return out

    def register_clears(self, rows):
        self.clears += rows
        # 消行计分：越后期越值钱，鼓励在后期继续凑整行
        self.score += C.SCORE_CLEAR_RATE * rows * max(1, self.wave)

    def damage_mult(self):
        """消行奖励：e 式收敛 × 缓慢线性增长。

        base  = (1 + A/k)^k        e 的定义式形状，递增但收敛到 e^A（约 1.35）
        total = base × (1 + B·k)   再乘一条缓慢上升的线性项，让第 5 次之后继续增长
        总倍率封顶 CLEAR_MULT_CAP（2.6 倍），避免后期数值失控。
        """
        k = self.clears
        if k <= 0:
            return 1.0
        base = (1.0 + C.CLEAR_MULT_A / k) ** k
        total = base * (1.0 + C.CLEAR_MULT_B * k)
        # 无尽模式不封顶——否则"无限"就没有意义
        if self.endless:
            return total
        return min(C.CLEAR_MULT_CAP, total)

    @staticmethod
    def unit_power(info):
        """一块方块的火力 = 它的格数（四格方块算 4 座塔），全部由小人所在格轮流打出。

        测试里手摆的单格塔没有 shape，按 1 座算。
        """
        shape = info.get("shape")
        return len(shape) if shape else 1

    def absorb(self, info):
        """消行时把那一行的塔吸进核心：不占格子，但继续输出。

        调用方只应传入「小人所在格」被消掉的那一块（见 main._resolve_lines），
        一块按 unit_power 座塔并入。
        """
        kind = info["kind"]
        star = info.get("star", 1)
        n = self.unit_power(info)
        # 同类型同星级的合并成一"组"，count 表示叠加了几座塔：
        # 无尽模式后期可能有几百座塔进核心，逐个开火会卡死也会吵死。
        for t in self.core_turrets:
            if t["kind"] == kind and t["star"] == star:
                t["count"] += n
                return
        self.core_turrets.append({"kind": kind, "star": star, "count": n,
                                  "cd": 0.0, "absorbed": True})

    def _tick_towers(self, dt):
        for (x, y), info in list(self.board.blocks.items()):
            unit = info.get("unit")
            if unit is not None and unit != (x, y):
                continue                # 规则 4.5：每块只在小人所在格开火
            self._fire(info, x + 0.5, y + 0.5, dt)

        # 核心吸收的塔：从核心中心开火
        if self.core_turrets:
            ccx = C.CORE_X + C.CORE_W / 2.0
            ccy = C.CORE_Y + C.CORE_H / 2.0
            for t in self.core_turrets:
                self._fire(t, ccx, ccy, dt)

        self._collect_dead()

    def _fire(self, info, cx, cy, dt):
        if info.get("dead"):
            return                      # 小人被消掉的残块，不再有任何功能
        info["cd"] = info.get("cd", 0.0) - dt
        if info["cd"] > 0:
            return

        st = C.TOWER[info["kind"]]
        reach, cd, dmg = self._tower_stats(info)
        if info.get("absorbed"):
            dmg *= C.CORE_ABSORB_RATE      # 吸进核心后略微打折
            dmg *= info.get("count", 1)    # 合并组：N 座塔叠在一起算
        else:
            # 场上一块 = 格数座塔，由小人轮流打出：射速 ×格数，单发伤害不变。
            # （不用「单发 ×格数」：那样狙击/电磁一发打穿一只小怪，溢出伤害全浪费）
            cd /= self.unit_power(info)
        dmg *= self.damage_mult()          # 消行带来的全局伤害加成

        if info["kind"] == "heal":
            if self.hp < self.core_max_hp:
                self.hp = min(self.core_max_hp, self.hp - dmg)
                info["cd"] = cd
                self._sfx("shot_heal")
                self.beams.append((cx, cy, cx, cy - 0.6, 0.25, 0.25, "heal",
                                   (120, 240, 160)))
            return

        if info["kind"] == "tesla":
            chain = self._tesla_chain(cx, cy, reach, st, dmg)
            if chain:
                info["cd"] = cd
            return

        if info["kind"] == "catapult":
            t = self._targets_in_range(cx, cy, reach, 1)
            if not t:
                return
            tgt = t[0]
            dist = math.hypot(tgt.x - cx, tgt.y - cy)
            self._sfx("shot_catapult")
            self.shells.append({
                "sx": cx, "sy": cy, "tx": tgt.x, "ty": tgt.y,
                "x": cx, "y": cy, "vx": 0.0, "vy": 0.0,
                "mode": "aim",
                "t": 0.0, "dur": max(0.35, dist / st["shell_speed"]),
                "dmg": dmg, "splash": st["splash"], "target": tgt,
            })
            info["cd"] = cd
            return

        targets = self._targets_in_range(cx, cy, reach, st.get("targets", 1))
        if not targets:
            return

        for t in targets:
            t.hp -= dmg * self._damage_mult(t, info["kind"])
            t.hit_flash = 0.12
            if info["kind"] == "flamer":
                t.burn_t = max(t.burn_t, st["burn_time"])
                t.burn_dps = max(t.burn_dps, st["burn_dps"])
            elif info["kind"] == "frost":
                t.slow_t = max(t.slow_t, st["slow_time"])
                t.slow_f = min(t.slow_f, st["slow"])

        if info["kind"] == "sniper":
            color, life, style = (236, 214, 255), 0.22, "beam"
        elif info["kind"] == "flamer":
            color, life, style = (255, 130, 60), 0.18, "fire"
        elif info["kind"] == "frost":
            color, life, style = (140, 230, 255), 0.18, "ice"
        elif info["kind"] == "heal":
            color, life, style = (120, 240, 160), 0.25, "heal"
        else:
            color, life, style = (150, 210, 255), 0.10, "tracer"
        self._sfx("shot_" + info["kind"])
        for t in targets:
            self.beams.append((cx, cy, t.x, t.y, life, life, style, color))
        info["cd"] = cd

    def _summon_kind(self, i):
        """Boss 召唤什么：早期只叫地面怪，后期混编装甲和飞行。"""
        if self.wave >= 16:
            return ("armor", "armor", "fly")[i % 3]
        if self.wave >= 12:
            return ("walk", "armor", "walk")[i % 3]
        return "walk"

    def _damage_mult(self, m, tower_kind):
        # 高等级 Boss 有护甲，减免所有伤害
        armor = getattr(m, "armor", 0.0)
        base_armor = 1.0 - armor
        return self._damage_mult_inner(m, tower_kind) * base_armor

    def _damage_mult_inner(self, m, tower_kind):
        """装甲怪对低阶塔有减伤；其他怪一律 1.0。"""
        if m.kind != "armor":
            return 1.0
        return C.ARMOR_RESIST.get(tower_kind, 1.0)

    def _tesla_chain(self, cx, cy, reach, st, dmg):
        """电磁塔：先打最近的，再跳到离上一个最近的，伤害每跳衰减。"""
        first = self._targets_in_range(cx, cy, reach, 1)
        if not first:
            return []

        hit = []
        cur = first[0]
        d = dmg
        while cur is not None and len(hit) < st["chain"]:
            cur.hp -= d * self._damage_mult(cur, "tesla")
            cur.hit_flash = 0.12
            hit.append(cur)
            d *= st["chain_falloff"]

            nxt, best = None, st["chain_range"]
            for m in self.monsters:
                if not m.alive or m in hit or not self._visible(m):
                    continue
                dist = math.hypot(m.x - cur.x, m.y - cur.y)
                if dist <= best:
                    best, nxt = dist, m
            cur = nxt

        self._sfx("shot_tesla")
        prev = (cx, cy)
        for m in hit:
            self.beams.append((prev[0], prev[1], m.x, m.y, 0.16, 0.16, "chain",
                               (255, 236, 130)))
            prev = (m.x, m.y)
        return hit

    # ------------------------------------------------------------------
    # 怪物
    # ------------------------------------------------------------------
    def _core_x_range(self):
        return (C.CORE_X + 0.5, C.CORE_X + C.CORE_W - 0.5)

    def _blocked(self, x):
        """地面怪前方那一格有没有方块（y = MARCH_ROW 行）。"""
        cell_x = int(math.floor(x))
        return (cell_x, C.MARCH_ROW) in self.board.blocks

    def _tick_monsters(self, dt):
        lo, hi = self._core_x_range()
        center = (lo + hi) / 2.0
        spawned = []

        for m in self.monsters:
            if not m.alive:
                continue
            if m.hit_flash > 0:
                m.hit_flash -= dt

            # 燃烧：持续掉血
            if m.burn_t > 0:
                m.burn_t -= dt
                m.hp -= m.burn_dps * dt
                if m.burn_t <= 0:
                    m.burn_dps = 0.0
            # 减速：时间到了恢复原速
            if m.slow_t > 0:
                m.slow_t -= dt
                if m.slow_t <= 0:
                    m.slow_f = 1.0

            # Boss 半血狂暴
            rage_at = min(0.85, C.BOSS_RAGE_HP
                          + C.BOSS_LEVEL_RAGE * (m.boss_level - 1))
            if m.kind == "boss" and not m.raged and m.hp <= m.max_hp * rage_at:
                m.raged = True
                m.speed *= C.BOSS_RAGE_SPEED
                m.cd *= C.BOSS_RAGE_CD
                self.shocks.append((m.x, m.y, 0.8, 0.8))

            # Boss 召唤
            if m.kind == "boss":
                m.summon_timer -= dt
                if m.summon_timer <= 0:
                    m.summon_timer = m.summon_cd
                    count = C.BOSS_SUMMON_COUNT + (m.boss_level - 1) // 3
                    for i in range(count):
                        side = -1 if m.x < center else 1
                        kind = self._summon_kind(i)
                        baby = Monster(kind,
                                       m.x + side * (0.4 + i * 0.5),
                                       float(C.MARCH_ROW), self._hp_mult(self.wave))
                        baby.enraged = self.enraged
                        spawned.append(baby)

            st = C.MONSTER[m.kind]
            speed = m.speed * (C.RAGE_SPEED_MULT if m.enraged else 1.0) * m.slow_f

            if m.kind == "fly":
                # 飞行怪从上方扑向核心顶部（y 不能写死，世界变高时要跟着核心走）
                tx, ty = center, C.CORE_Y - 0.6
                dx, dy = tx - m.x, ty - m.y
                d = math.hypot(dx, dy)
                if d > 0.4:
                    m.x += dx / d * speed * dt
                    m.y += dy / d * speed * dt
                else:
                    self._hit_core(m, dt)
                continue

            # 地面 / 远程都是沿 MARCH_ROW 走
            if m.kind == "ranged":
                standoff = st["standoff"]
                if abs(m.x - center) <= standoff:
                    self._hit_core(m, dt)
                    continue

            direction = 1.0 if m.x < center else -1.0
            half = m.size / 2.0
            stop_x = (lo - half) if direction > 0 else (hi + half)

            if not m.enraged and self._blocked(m.x + direction * 0.6):
                continue                                  # 被墙拦住，原地挨打

            m.x += direction * speed * dt
            if direction > 0 and m.x >= stop_x:
                m.x = stop_x
                self._hit_core(m, dt)
            elif direction < 0 and m.x <= stop_x:
                m.x = stop_x
                self._hit_core(m, dt)

        if spawned:
            self.monsters.extend(spawned)

    def _hit_core(self, m, dt):
        m.attack_timer -= dt
        if m.attack_timer > 0:
            return

        m.attack_timer = m.cd
        dmg = m.dmg * self.params["dmg"] * self._dmg_mult(self.wave)
        if m.kind == "boss" and self.endless:
            # 无尽模式：能力 10 级封顶，但伤害继续随波次增长
            # （关卡模式不启用，Boss 伤害保持原样）
            dmg *= 1.0 + C.BOSS_DMG_GROWTH * max(0, self.wave - 1)

        # Boss 技能：砸地 —— 贴着核心时每隔一段时间来一次重击
        if m.kind == "boss":
            m.slam_timer -= m.cd
            if m.slam_timer <= 0:
                m.slam_timer = m.slam_cd
                dmg *= (C.BOSS_SLAM_MULT
                        + C.BOSS_LEVEL_SLAM_MULT * (m.boss_level - 1))
                self.shocks.append((m.x, m.y, 0.55, 0.55))

        self.hp = max(0, self.hp - dmg)
        self._sfx("hurt")
        # 攻击核心时画一道线：远程怪是隔空射击，没有这提示看起来就像"卡住了不动"
        ccx = C.CORE_X + C.CORE_W / 2.0
        ccy = C.CORE_Y + C.CORE_H / 2.0
        self.beams.append((m.x, m.y - 0.5, ccx, ccy - 0.6, 0.18, 0.18, "spit",
                           C.MONSTER_COLOR.get(m.kind, (255, 120, 120))))
        if self.hp <= 0:
            self.state = "lost"
            self._sfx("lose")

    def _catapult_impact(self, sh):
        """投石落地：对落点周围的怪造成范围伤害。"""
        bx, by = sh["x"], sh["y"]
        for m in self.monsters:
            if not m.alive:
                continue
            if math.hypot(m.x - bx, m.y - by) <= sh["splash"]:
                m.hp -= sh["dmg"]
                m.hit_flash = 0.12
        self.blasts.append((bx, by, 0.45, 0.45))
        self._sfx("shot_catapult_hit")

    def _collect_dead(self):
        alive = []
        for m in self.monsters:
            if m.hp <= 0:
                m.alive = False
                self.kills += 1
                # 击杀不给金币：金币只来自"清空一波"，逼玩家取舍而不是无脑刷怪
                # 计分：大体型 / 高血量的怪给分更多
                gained = int(m.max_hp * C.SCORE_KILL_RATE)
                if gained > 0:
                    self.score += gained
                    self.scored_texts.append((m.x, m.y, gained))
            elif m.alive:
                alive.append(m)
        self.monsters = alive

    # ------------------------------------------------------------------
    # 波次
    # ------------------------------------------------------------------
    def _is_boss_wave(self, wave):
        if self.endless:
            return wave % C.ENDLESS["boss_every"] == 0
        return wave in C.BOSS_WAVES

    def _wave_composition(self, wave):
        if self._is_boss_wave(wave):
            escorts = ["walk"] * C.BOSS_ESCORTS
            if wave >= 7:
                escorts[-2:] = ["fly", "ranged"]
            return ["boss"] + escorts
        pool = ["walk"]
        if wave >= 4:
            pool.append("ranged")
        if wave >= 7:
            pool.append("fly")
        if wave >= 9:
            pool.append("armor")                # 装甲怪：逼玩家换高阶塔
        n = C.WAVE_BASE_COUNT + C.WAVE_COUNT_STEP * (wave - 1)
        if self.endless:
            n = min(n, C.ENDLESS["count_cap"])
        return [self.rng.choice(pool) for _ in range(n)]

    def _hp_mult(self, wave):
        """血量倍率：线性 + 二次项，越往后涨得越快。

        关卡模式第 20 波约 54 倍；
        无尽模式用更缓的曲线（场地和塔数增长有限，涨太快会直接劝退）。
        """
        n = max(0, wave - 1)
        if self.endless:
            e = C.ENDLESS
            base = 1.0 + e["hp_step"] * n + e["hp_quad"] * n * n
        else:
            base = 1.0 + C.WAVE_HP_STEP * n + C.WAVE_HP_QUAD * n * n
        return base * self.params["mhp"]

    def _dmg_mult(self, wave):
        """怪物伤害倍率：关卡模式恒为 1，无尽模式缓慢上涨。"""
        if not self.endless:
            return 1.0
        return 1.0 + C.ENDLESS["dmg_step"] * max(0, wave - 1)

    def _spawn(self, kind):
        side = self.rng.choice([-1, 1])
        if kind == "boss":
            x = -2.5 if side < 0 else C.COLS + 1.5
        else:
            x = -1.5 if side < 0 else C.COLS + 0.5

        if kind == "fly":
            # 飞行怪也从两侧来，只是飞在半空
            y = self.rng.uniform(C.MARCH_ROW - 16.0, C.MARCH_ROW - 9.0)
            m = Monster(kind, x, y, self._hp_mult(self.wave))
            m.enraged = self.enraged          # 狂怒期间出场的怪也是狂怒的
            self.monsters.append(m)
            return

        hp_mult = self._hp_mult(self.wave)
        lvl = 1
        if kind == "boss" and self.endless:
            lvl = min(C.BOSS_LEVEL_MAX,
                      max(1, self.wave // C.ENDLESS["boss_every"]))
            hp_mult *= 1.0 + C.BOSS_LEVEL_HP * (lvl - 1)
        m = Monster(kind, x, float(C.MARCH_ROW), hp_mult)
        m.enraged = self.enraged
        if kind == "boss":
            m.boss_level = lvl
            if lvl > 1:
                m.speed *= 1.0 + C.BOSS_LEVEL_SPEED * (lvl - 1)
            m.summon_cd = max(1.6, C.BOSS_SUMMON_CD
                              - C.BOSS_LEVEL_SUMMON_CD * (lvl - 1))
            m.slam_cd = max(2.2, C.BOSS_SLAM_CD
                            - C.BOSS_LEVEL_SLAM_CD * (lvl - 1))
            m.summon_timer = m.summon_cd
            m.slam_timer = m.slam_cd
            if lvl >= 5:
                # 5 级开始有护甲，10 级时达到上限
                m.armor = C.BOSS_MAX_ARMOR * (lvl - 4) / 6.0
        if kind == "boss" and not self.endless and self.wave == C.BOSS_WAVES[-1]:
            m.final = True          # 只有关卡模式才有"最终首领"
        self.monsters.append(m)

    def _tick_waves(self, dt):
        if self.state in ("lost", "won"):
            return

        if self.state in ("ready", "cleared"):
            self.gap_timer -= dt
            if self.gap_timer <= 0:
                if not self.endless and self.wave >= C.WAVE_TOTAL:
                    self.state = "won"
                    self._sfx("win")
                    return
                self.wave += 1
                self.queue = self._wave_composition(self.wave)
                self.spawn_timer = 0.0
                self.wave_timer = C.WAVE_TIME_LIMIT
                self.enraged = False
                self.state = "wave"
                self._sfx("wave")
            return

        # state == "wave"
        self.wave_timer -= dt
        if self.wave_timer <= 0 and not self.enraged:
            self.enraged = True
            self._sfx("enrage")
            for m in self.monsters:
                m.enraged = True

        if self.queue:
            self.spawn_timer -= dt
            if self.spawn_timer <= 0:
                self.spawn_timer = C.SPAWN_INTERVAL
                self._spawn(self.queue.pop())

        if not self.queue and not self.monsters:
            reward = C.WAVE_GOLD_BASE + C.WAVE_GOLD_STEP * self.wave
            if self._is_boss_wave(self.wave):
                reward = int(reward * C.BOSS_WAVE_GOLD_MULT)
            self.gold_banked += int(reward * self.params["gold"])
            self.state = "cleared"
            self.score += C.SCORE_WAVE_RATE * self.wave
            self._sfx("clearwave")
            if self._is_boss_wave(self.wave + 1):
                self._sfx("warn")
            nxt = self.wave + 1
            # Boss 波之前多给一点准备时间，配合预警横幅
            self.gap_timer = (C.BOSS_WARNING_TIME if self._is_boss_wave(nxt)
                              else C.WAVE_GAP)

    # ------------------------------------------------------------------
    # 调试：直接跳到某一波
    # ------------------------------------------------------------------
    def skip_to(self, wave, prep=1.0):
        """清场并跳到第 wave 波（1 基）。用于测试 Boss 波。

        prep 是开波前的准备时间：调试 Boss 时给长一点，方便先把塔摆好。
        """
        self.monsters.clear()
        self.queue.clear()
        self.beams.clear()
        self.shocks.clear()
        self.wave = max(0, int(wave) - 1)
        self.state = "cleared"
        self.gap_timer = max(1.0, float(prep))
        self.enraged = False

    def next_boss_wave(self):
        """下一个还没打的 Boss 波（无尽模式按每 N 波算）。"""
        for w in range(self.wave + 1, self.wave + 200):
            if self._is_boss_wave(w):
                return w
        return self.wave + C.ENDLESS["boss_every"]

    @property
    def boss_warning(self):
        """Boss 波快到了（或刚开打）才显示横幅，别整段准备时间都占着屏幕。"""
        if self.state in ("cleared", "ready"):
            if not self._is_boss_wave(self.wave + 1):
                return False
            return self.gap_timer <= C.BOSS_BANNER_TIME
        if self.state == "wave":
            return (self._is_boss_wave(self.wave)
                    and self.wave_timer > C.WAVE_TIME_LIMIT - C.BOSS_BANNER_TAIL)
        return False

    # ------------------------------------------------------------------
    def update(self, dt):
        self._tick_towers(dt)
        self._tick_monsters(dt)
        self._collect_dead()
        self._tick_waves(dt)

        alive = []
        for b in self.beams:
            nb = (b[0], b[1], b[2], b[3], b[4] - dt) + b[5:]
            if nb[4] > 0:
                alive.append(nb)
        self.beams = alive

        shocks = []
        for s in self.shocks:
            ns = (s[0], s[1], s[2] - dt, s[3])
            if ns[2] > 0:
                shocks.append(ns)
        self.shocks = shocks

        # 投石车抛射物：追踪目标位置，落地时对周围造成范围伤害
        flying = []
        for sh in self.shells:
            if sh["mode"] == "aim":
                sh["t"] += dt
                tgt = sh.get("target")
                k = min(1.0, sh["t"] / sh["dur"])

                if tgt is not None and not tgt.alive:
                    # 目标死了：不重定落点，保留**当前这一刻的速度**转成自由落体，
                    # 这样弹道是连续的，不会突然折一个弯
                    sh["x"] = sh["sx"] + (sh["tx"] - sh["sx"]) * k
                    sh["y"] = (sh["sy"] + (sh["ty"] - sh["sy"]) * k
                               - C.SHELL_ARC * k * (1 - k))
                    sh["vx"] = (sh["tx"] - sh["sx"]) / sh["dur"]
                    sh["vy"] = ((sh["ty"] - sh["sy"])
                                - C.SHELL_ARC * (1 - 2 * k)) / sh["dur"]
                    sh["mode"] = "fall"
                else:
                    if tgt is not None:
                        sh["tx"], sh["ty"] = tgt.x, tgt.y
                    sh["x"] = sh["sx"] + (sh["tx"] - sh["sx"]) * k
                    sh["y"] = (sh["sy"] + (sh["ty"] - sh["sy"]) * k
                               - C.SHELL_ARC * k * (1 - k))
                    if k >= 1.0:
                        self._catapult_impact(sh)
                        continue

            if sh["mode"] == "fall":
                sh["vy"] += C.SHELL_GRAVITY * dt
                sh["x"] += sh["vx"] * dt
                sh["y"] += sh["vy"] * dt
                if sh["y"] >= C.GROUND_LINE:
                    sh["y"] = C.GROUND_LINE
                    self._catapult_impact(sh)
                    continue

            flying.append(sh)
        self.shells = flying

        blasts = []
        for b in self.blasts:
            nb = (b[0], b[1], b[2] - dt, b[3])
            if nb[2] > 0:
                blasts.append(nb)
        self.blasts = blasts

    # 结算金币
    def take_gold(self):
        g = self.gold_banked
        self.gold_banked = 0
        return g
