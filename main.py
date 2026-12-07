"""塔防俄罗斯方块 —— 原型 v0.1（第一阶段）

本阶段实现《规则说明书》第 10 节实现顺序的第 1-3 步：
  1. 网格 + 地基 + 核心 + 血条
  2. 方块生成、左右移动、重力下落、落位写入
  3. 重心稳定判定 + 落点预览 + 碎裂反馈

尚未实现：怪物、塔的攻击、波次、金币收入（下一步）。

运行：
    .venv\\Scripts\\python.exe main.py
"""

import math
import random
import sys

import pygame

from game import audio, music, settings
from game import config as C
from game import pieces, view
from game.board import Board
from game.combat import Combat


class Game:
    def _params(self):
        """当前模式使用的难度参数：无尽模式固定"普通"，不受难度选择影响。"""
        key = "normal" if self.endless else self.diff_key
        return C.DIFFICULTY[key]

    def _best_key(self):
        """最高分只有无尽模式才记（关卡模式只看通没通关）。"""
        return "best_endless" if self.endless else None

    def __init__(self, seed=None, headless=False, sandbox=False, start_wave=None, prep=1.0,
                 audio_device=None, endless=False):
        pygame.mixer.pre_init(44100, -16, 2, 512)
        pygame.init()
        if audio_device is None:
            audio_device = audio.saved_device()
        _ok = audio.init(audio_device)
        try:
            import pygame as _pg
            with open("audio_status.log", "w", encoding="utf-8") as _f:
                _f.write(f"audio.init() = {_ok}\n")
                _f.write(f"mixer = {_pg.mixer.get_init()}\n")
                _f.write(f"channels = {_pg.mixer.get_num_channels()}\n")
                _f.write(f"sounds = {len(audio._sounds)}\n")
                _f.write(f"muted = {audio.is_muted()}\n")
                _f.write(f"driver = {os.environ.get('SDL_AUDIODRIVER', '(default)')}\n")
                _f.write(f"device = {audio._device}\n")
                _f.write(f"devices = {audio.list_devices()}\n")
        except Exception as _e:
            pass
        view.reset_caches()      # pygame 重开后旧的字体/贴图缓存必须清掉
        self.headless = headless
        self.sandbox = sandbox   # 仅测试脚本用：不扣金币
        self.screen = pygame.display.set_mode((C.WIDTH, C.HEIGHT))
        # 世界比窗口高：先画到这块大画布上，再按相机缩放贴到窗口
        self.world = pygame.Surface((C.WIDTH, C.WORLD_H))
        pygame.display.set_caption("塔防俄罗斯方块")
        self.clock = pygame.time.Clock()
        pygame.key.set_repeat(170, 55)
        # 关掉文本输入：否则中文输入法会抢走按键（表现为"按了没反应/之后全失灵"）
        try:
            pygame.key.stop_text_input()
        except Exception:
            pass

        self.rng = random.Random(seed)
        self.shape_bag = pieces.ShapeBag(self.rng)      # 形状 7-bag
        self.kind_picker = pieces.PityPicker(self.rng, pieces.KINDS)  # 类型饥饿加权
        self.diff_key = C.DEFAULT_DIFFICULTY
        self.endless = endless
        # 音量设置（音效 / 音乐分开）
        self.vol = settings.load()
        self.best = int(self.vol.get(self._best_key() or "-", 0))
        audio.set_volume(self.vol["sfx"])
        music.set_volume(self.vol["music"])
        self.end_handled = False
        self._audio_idx = 0
        self.board = Board()
        self.combat = Combat(self.board, self.rng,
                             self._params(), endless=endless)

        self.gold = C.START_GOLD
        self.hp = self.combat.core_max_hp
        self.wave = 0
        self.wave_total = 15

        self.particles = []
        self.floaters = []
        self.toast = None
        self.toast_timer = 0.0
        self.enrage_banner = 0.0     # "怪物暴走！"横幅剩余时间
        self.prev_enraged = False

        # 统计（原型阶段用来肉眼验证规则是否正确）
        self.placed = 0
        self.shattered = 0
        self.merged = 0
        self.lost = 0
        self.reasons = {}
        self.debris = []

        self.running = True
        self.scene = "title"         # title = 开始界面；game = 正式游玩
        self.paused = False
        self.pause_cursor = 0
        self.drag_slider = None   # 正在拖动的滑条：sfx / music / None
        self.cam_rows = float(C.VIEW_ROWS)   # 相机当前显示的行数（越塔高越小 = 越缩远）
        self.dt_last = 1 / 60
        self.title_t = 0.0
        self.rot_flash = 0.0
        self.time = 0.0
        self.phase = "pick"          # pick = 三选一；fall = 方块在下落
        self.choices = []
        self.cursor = 0
        self.piece_cost = 0
        self.piece = None
        self.fall_timer = 0.0
        self.soft_drop = False
        self.roll_choices()

        if start_wave:
            self.combat.skip_to(start_wave, prep)
            self.scene = "game"      # 调试快进时不看开始界面

    # ==================================================================
    # 三选一
    # ==================================================================
    def _shop_max_star(self):
        """当前波次商店能刷出的最高星级。"""
        if not self.endless:
            return 1
        star = 1
        for wave_gate, s in C.SHOP_STAR_TIERS:
            if self.combat.wave >= wave_gate:
                star = max(star, s)
        return star

    def _random_choice(self):
        top = self._shop_max_star()
        # 高星是"中奖"：一星仍占多数，越高越稀有
        weights = {1: 55, 2: 30, 3: 15}
        star = 1
        if top > 1:
            pool = [(s, weights.get(s, 5)) for s in range(1, top + 1)]
            total = sum(w for _, w in pool)
            roll = self.rng.uniform(0, total)
            acc = 0.0
            for s, w in pool:
                acc += w
                if roll <= acc:
                    star = s
                    break
        p = pieces.random_piece(self.rng, star=star,
                                shape_bag=self.shape_bag,
                                kind_picker=self.kind_picker)
        price = C.COST[p.kind] * C.SHOP_STAR_PRICE[min(star, len(C.SHOP_STAR_PRICE)) - 1]
        return {"piece": p, "cost": int(round(price / 5.0) * 5)}

    def roll_choices(self):
        """开局抽满三块候选。之后**只刷新被买走的那一格**，另外两格保留不动 ——
        这样玩家可以留着想要的形状，慢慢等能合体的那一块。

        场上方块多到快没地方放时，会保证刷新出来的块能和场上某块合体升级。
        """
        self.choices = [self._random_choice() for _ in range(3)]
        self.cursor = 0

    def refresh_choice(self, index):
        """只刷新第 index 格（买走的那一格），另外两格原样保留。"""
        if not (0 <= index < len(self.choices)):
            return
        self.choices[index] = self._random_choice()

        if not (self.board.blocks and self.board.count() >= C.MERGE_BIAS_CELLS):
            return
        if any(self._is_mergeable(ch["piece"]) for ch in self.choices):
            return
        targets = self._upgradeable_targets()
        if targets:
            p = self.rng.choice(targets)
            self.choices[index] = {"piece": p.copy_at(0, 0),
                                   "cost": C.COST[p.kind]}

    def _is_mergeable(self, piece):
        """这块候选能不能和场上某块合体（同类型 + 同形状）。"""
        shape = tuple(sorted(piece.cells))
        for info in self.board.blocks.values():
            if info["kind"] == piece.kind and info.get("shape") == shape:
                return True
        return False

    def _upgradeable_targets(self):
        """场上还没满星、可以继续合体升星的方块（按 类型 + 形状 + 朝向 去重）。"""
        seen = {}
        for info in self.board.blocks.values():
            if info["star"] >= C.STAR_MAX or info["kind"] == "heal":
                continue
            shape = info.get("shape")
            if not shape:
                continue
            key = (info.get("pid"), shape, info["kind"])
            if key in seen:
                continue
            seen[key] = (shape, info["kind"])
        return [pieces.Piece("?", shape, kind) for shape, kind in seen.values()]

    def _spawn_row(self):
        """新方块从"塔顶再往上几格"开始落 —— 镜头缩远时也不会从世界顶端掉十几秒。"""
        top = C.PLATFORM_ROW - 1
        for (_, y) in self.board.blocks:
            if y < top:
                top = y
        return max(0, min(top - 4, self.visible_top_row()))

    def confirm_choice(self, index=0):
        """确认选择：把选中的方块拿到手里开始下落。数字键 1/2/3 各对应一张。"""
        if self.phase != "pick" or not self.choices:
            return
        if not (0 <= index < len(self.choices)):
            return
        chosen = self.choices[index]
        if not self.sandbox and self.gold < chosen["cost"]:
            self._show_toast("金币不足")
            return
        p = chosen["piece"]
        ax = (C.BUILD_X0 + C.BUILD_X1 + 1) // 2 - p.width() // 2
        self.piece = p.copy_at(ax, self._spawn_row())
        self.piece_cost = chosen["cost"]
        self.last_bought = index          # 落位后只刷新这一格
        audio.play("buy")
        self.fall_timer = 0.0
        self.soft_drop = False
        self.phase = "fall"

    def move(self, step):
        if self.piece and self.board.can_move_side(self.piece.cells, self.piece.x,
                                                  self.piece.y, step):
            self.piece.x += step

    def rotate(self, clockwise=True):
        """旋转方块；转完撞墙/撞块就尝试左右各踢一格。返回是否转成功。"""
        if not self.piece:
            return False
        new_cells = pieces.rotate_cells(self.piece.cells, clockwise)
        for dx, dy in ((0, 0), (-1, 0), (1, 0), (0, -1), (-2, 0), (2, 0), (0, -2)):
            nx = self.piece.x + dx
            ny = self.piece.y + dy
            if not all(self.board.in_build(nx + px) for px, py in new_cells):
                continue
            if any(self.board.is_solid(nx + px, ny + py) for px, py in new_cells):
                continue
            self.piece.cells = new_cells
            self.piece.x = nx
            self.piece.y = ny
            self.piece.rot = (self.piece.rot + (1 if clockwise else -1)) % 4
            self.rot_flash = 0.18
            return True
        self.rot_flash = 0.0
        self._show_toast("这里转不动")
        return False

    def step_down(self):
        """下落一格；无法下落则落位结算。返回是否仍在空中。"""
        if self.piece is None:
            return False
        if self.board.can_move_down(self.piece.cells, self.piece.x, self.piece.y):
            self.piece.y += 1
            return True
        self._settle()
        return False

    def hard_drop(self):
        if self.piece is None:
            return
        while self.board.can_move_down(self.piece.cells, self.piece.x, self.piece.y):
            self.piece.y += 1
        self._settle()

    def _settle(self):
        p = self.piece
        # 落位：落到哪儿算哪儿（不再自动滑落）
        res = self.board.simulate_landing(p.cells, p.x, p.y, p.kind)
        ok, reason = res["ok"], res["reason"]
        merge = res.get("merge")
        p.x, p.y = res["x"], res["y"]
        cost = self.piece_cost if self.piece_cost else C.COST[p.kind]
        if not self.sandbox:
            self.gold -= cost

        if ok and merge:
            # 合体：方块本身不占位置，下方被完全覆盖的那组格子全体升星
            new_star = self.board.preview_star(merge, getattr(p, "star", 1))
            self.board.upgrade(merge, getattr(p, "star", 1))
            self.merged += 1
            self._float(f"升级 ★{new_star}", p, (255, 205, 90))
            audio.play("merge")
        elif ok:
            self.board.place(p, p.x, p.y)
            self.placed += 1
            audio.play("place")
            if not self.sandbox:
                self._float(f"-{cost}", p, (250, 210, 110))
            self._resolve_lines()
        else:
            self.shattered += 1
            self.reasons[reason] = self.reasons.get(reason, 0) + 1
            self._shatter(p)
            self._float(reason if self.sandbox else f"-{cost}  {reason}", p, (255, 110, 110))

        if not self.sandbox and self.gold < 0:
            self._show_toast("金币不足")

        self.piece = None
        self.piece_cost = 0
        self.phase = "pick"
        # 只刷新刚买走的那一格，另外两格留着 —— 方便玩家攒形状凑合体
        self.refresh_choice(getattr(self, "last_bought", 0))

    def _resolve_lines(self):
        """消行：整行填满就清空，那一行的塔全部吸进核心（不占格子、火力保留）。"""
        cleared, rows = self.board.clear_rows()
        if not rows:
            return
        for (x, y, info) in cleared:
            # 只有「小人所在格」被消掉的那块才并入核心；
            # 已失效的残块、以及小人不在这一行的块的其他格子，消掉就没了
            unit = info.get("unit")
            if info.get("dead") or (unit is not None and unit != (x, y)):
                continue
            self.combat.absorb(info)
        self.combat.register_clears(rows)   # 累计消行次数 → 全局伤害倍率
        audio.play("clear")

    # ==================================================================
    # 坍塌
    # ==================================================================
    def _start_collapse(self, cells):
        """把受力分析判定要塌的格子拆成落体，从结构里移除。"""
        cells = set(cells)
        if not cells:
            return
        self._show_toast(f"坍塌！{len(cells)} 格掉了")
        cx = sum(x + 0.5 for x, _ in cells) / len(cells)

        for (x, y) in cells:
            info = self.board.blocks.pop((x, y), None)
            kind = info["kind"] if info else "rifle"
            px = (x + 0.5) * C.CELL
            py = (y + 0.5) * C.CELL
            # 朝远离重心的方向甩出去，看起来才像塌而不是垂直掉
            push = (x + 0.5 - cx) * 55 + self.rng.uniform(-25, 25)
            self.debris.append({
                "x": px, "y": py,
                "vx": push,
                "vy": self.rng.uniform(-160, -30),
                "ang": self.rng.uniform(0, 360),
                "spin": self.rng.uniform(-360, 360),
                "color": C.KIND_COLOR[kind],
                "life": 2.4,
                "max_life": 2.4,
            })
        self.lost += len(cells)

    def _update_debris(self, dt):
        alive = []
        for d in self.debris:
            d["life"] -= dt
            d["vy"] += 1500 * dt
            d["x"] += d["vx"] * dt
            d["y"] += d["vy"] * dt
            d["ang"] += d["spin"] * dt
            if d["life"] > 0 and d["y"] < C.HEIGHT + 120:
                alive.append(d)
        self.debris = alive

    # ==================================================================
    # 特效
    # ==================================================================
    def _float(self, s, piece, color):
        # piece 可以是方块对象，也可以是 (x, y) 格坐标（飘分用）
        if hasattr(piece, "center"):
            cx, cy = piece.center()
        else:
            cx, cy = piece
        self.floaters.append({
            "text": s,
            "x": int(cx * C.CELL),
            "y": int(cy * C.CELL),
            "life": 0.85,
            "max_life": 0.85,
            "color": color,
            "size": 20,
        })

    def _shatter(self, piece):
        color = C.KIND_COLOR[piece.kind]
        for (x, y) in piece.pts():
            for _ in range(5):
                self.particles.append({
                    "x": x * C.CELL + C.CELL / 2 + self.rng.uniform(-8, 8),
                    "y": y * C.CELL + C.CELL / 2 + self.rng.uniform(-8, 8),
                    "vx": self.rng.uniform(-160, 160),
                    "vy": self.rng.uniform(-260, -40),
                    "life": 0.7,
                    "max_life": 0.7,
                    "color": color,
                    "size": self.rng.uniform(2, 5),
                })

    def _show_toast(self, msg):
        self.toast = msg
        self.toast_timer = 1.6

    # ==================================================================
    # 每帧更新
    # ==================================================================
    def update(self, dt):
        self.dt_last = dt
        if self.paused:
            return
        self.time += dt

        finished = self.combat.state in ("lost", "won")
        if finished:
            # 结算：停掉 BGM、冻结战场，不再产生任何战斗音效
            if not self.end_handled:
                self.end_handled = True
                music.stop()      # 胜负提示音由 combat 事件负责，这里只停 BGM
            for name in self.combat.take_events():
                pass                       # 丢掉残留事件，避免和结算音叠在一起
            self.hp = max(0, int(self.combat.hp))
            if self.rot_flash > 0:
                self.rot_flash = max(0.0, self.rot_flash - dt)
            for p in self.particles:
                p["life"] -= dt
            self.particles[:] = [p for p in self.particles if p["life"] > 0]
            return

        music.tick()          # 无尽模式轮播：一首放完自动切下一首
        self.combat.update(dt)
        for name in self.combat.take_events():
            audio.play(name)
        while self.combat.scored_texts:
            sx, sy, sc = self.combat.scored_texts.pop(0)
            self._float(f"+{sc}", (sx, max(1.0, sy - 1.2)), (255, 226, 140))
        self.gold += self.combat.take_gold()
        self.hp = int(self.combat.hp)

        if self.rot_flash > 0:
            self.rot_flash = max(0.0, self.rot_flash - dt)

        if self.piece is not None:
            self.fall_timer += dt
            interval = C.SOFT_DROP_INTERVAL if self.soft_drop else C.FALL_INTERVAL
            if self.fall_timer >= interval:
                self.fall_timer = 0.0
                self.step_down()

        for p in self.particles:
            p["life"] -= dt
            p["vy"] += 900 * dt
            p["x"] += p["vx"] * dt
            p["y"] += p["vy"] * dt
        self.particles = [p for p in self.particles if p["life"] > 0]

        self._update_debris(dt)

        for f in self.floaters:
            f["life"] -= dt
            f["y"] -= 34 * dt
        self.floaters = [f for f in self.floaters if f["life"] > 0]

        if self.toast_timer > 0:
            self.toast_timer -= dt
            if self.toast_timer <= 0:
                self.toast = None

        # 本波超时 → 屏幕中间飘一行"怪物暴走！"
        if self.combat.enraged and not self.prev_enraged:
            self.enrage_banner = 2.2
        self.prev_enraged = self.combat.enraged
        if self.enrage_banner > 0:
            self.enrage_banner -= dt

    # ==================================================================
    # 绘制
    # ==================================================================
    def draw(self):
        w = self.world
        view.draw_background(w, self.board)
        view.draw_ground(w, self.board)
        view.draw_platform(w, self.board)
        view.draw_base_hp(w, self.hp, self.combat.core_max_hp)
        view.draw_blocks(w, self.board)
        view.draw_core(w, self.board, self.hp / self.combat.core_max_hp,
                       self.combat.core_turrets)

        if self.piece is not None:
            view.draw_ghost(w, self.board, self.piece)
            view.draw_piece(w, self.piece, flash=self.rot_flash > 0)

        view.draw_effects(w, self.particles, self.floaters)
        view.draw_debris(w, self.debris)
        view.draw_beams(w, self.combat.beams, self.time)
        view.draw_shocks(w, self.combat.shocks)
        view.draw_shells(w, self.combat.shells, self.combat.blasts)
        view.draw_monsters(w, self.combat.monsters, self.time)

        self._update_camera()
        self._blit_world()

        if self.piece is None:
            view.draw_choices(self.screen, self.choices, self.gold, self.sandbox)

        if self.combat.boss_warning:
            c = self.combat
            wave_no = c.wave + 1 if c.state in ("cleared", "ready") else c.wave
            lvl = 0
            if self.endless:
                lvl = min(C.BOSS_LEVEL_MAX, max(1, wave_no // C.ENDLESS["boss_every"]))
            # 无尽模式没有"最终首领"，永远用普通样式
            is_final = (not self.endless) and wave_no == C.BOSS_WAVES[-1]
            view.draw_boss_warning(self.screen, self.time, wave_no, lvl,
                                   final=is_final)


        view.draw_hud(self.screen, {
            "hp": self.hp,
            "gold": self.gold,
            "wave": self.combat.wave,
            "wave_total": C.WAVE_TOTAL,
            "diff": C.DIFFICULTY[self.diff_key]["name"],
            "score": self.combat.score,
            "best": self.best,
            "endless": self.endless,
            "toast": self.toast,
            "sandbox": self.sandbox,
            "combat": self.combat,

            "hint": ("按 1 / 2 / 3 购买方块　　ESC 暂停"
                     if self.phase == "pick" else
                     "← → 移动    ↑ 旋转    ↓ 加速    空格 落底    ESC 暂停"),
        })

        if self.enrage_banner > 0:
            view.draw_enrage(self.screen, self.enrage_banner)

        if self.paused:
            view.draw_pause(self.screen, self.pause_cursor, self.vol)

    # ------------------------------------------------------------------
    # 相机：世界比窗口高，塔垒高了就缩视野，让上方始终留出部署空间
    # ------------------------------------------------------------------
    def _update_camera(self):
        """相机只有三档视野：塔顶没有逼近画面顶部就完全不缩放。

        阈值 = 当前档位下"最上面那一行"再往上留 CAMERA_HEADROOM 行；
        塔顶越过它才切到下一档，所以平时放方块画面是**不动**的。
        """
        top = C.PLATFORM_ROW - 1
        for (_, y) in self.board.blocks:
            if y < top:
                top = y
        # 注意：不算正在下落的方块，否则每放一块镜头都会抖一下
        target = C.CAMERA_STEPS[-1]
        for rows in C.CAMERA_STEPS:
            if top >= C.ROWS - rows + C.CAMERA_HEADROOM:
                target = rows
                break

        # 切档时用一小段动画过渡，别硬跳
        self.cam_rows += (target - self.cam_rows) * min(1.0, self.dt_last * 7.0)
        if abs(target - self.cam_rows) < 0.05:
            self.cam_rows = float(target)

    def _camera(self):
        """返回 (源矩形, 缩放比)。画面永远贴着世界底部，所以地面对齐窗口底边。"""
        rows = max(C.VIEW_ROWS, min(C.ROWS, int(round(self.cam_rows))))
        src = pygame.Rect(0, (C.ROWS - rows) * C.CELL, C.WIDTH, rows * C.CELL)
        scale = C.HEIGHT / src.height
        # 等比缩放：宽高用同一个系数，两边留出等宽的黑边，不把方块压扁
        cam_x = (C.WIDTH - C.WIDTH * scale) / 2.0
        return src, scale, cam_x

    def _blit_world(self):
        src, scale, cam_x = self._camera()
        if abs(scale - 1.0) < 0.001:
            self.screen.blit(self.world, (0, 0), src)
            return
        size = (int(C.WIDTH * scale), C.HEIGHT)
        # 两侧留白：上面填天空色、地面以下填土色，看起来像画面变窄而不是贴了两条黑边
        self.screen.fill(C.BG)
        gy = int((C.GROUND_ROW * C.CELL - src.top) * scale)
        if gy < C.HEIGHT:
            pygame.draw.rect(self.screen, C.GROUND_DARK,
                             (0, gy + int(C.CELL * scale), C.WIDTH,
                              C.HEIGHT - gy), 0)
            pygame.draw.rect(self.screen, C.GROUND,
                             (0, gy, C.WIDTH, int(C.CELL * scale)), 0)
        # 像素风用最近邻缩放：比 smoothscale 快 5 倍以上，而且方块边缘更锐利
        self.screen.blit(
            pygame.transform.scale(self.world.subsurface(src), size),
            (int(cam_x), 0))

    def screen_to_cell(self, pos):
        """屏幕坐标 → 格子坐标（要考虑相机裁剪、等比缩放和水平黑边）。"""
        src, scale, cam_x = self._camera()
        wx = (pos[0] - cam_x) / scale
        wy = src.top + pos[1] / scale
        return int(wx // C.CELL), int(wy // C.CELL)

    def visible_top_row(self):
        src, _, _ = self._camera()
        return int(src.top // C.CELL)

    # ==================================================================
    # 主循环
    # ==================================================================
    def _set_vol(self, kind, value, save=True):
        """设置某一路音量，立即生效并按需保存。"""
        value = round(max(0.0, min(1.0, value)), 2)
        self.vol[kind] = value
        if kind == "sfx":
            audio.set_volume(value)
        else:
            music.set_volume(value)
        if save:
            settings.save(self.vol)

    def _slider_value_at(self, rect, mouse_y):
        """把鼠标 y 换算成 0~1 的音量（和 view 里的轨道几何保持一致）。"""
        top = rect.y + 12
        bottom = top + 120
        return max(0.0, min(1.0, (bottom - mouse_y) / float(bottom - top)))

    def reset(self):
        self.end_handled = False
        self.shape_bag.reset()
        self.kind_picker.reset()
        key = self._best_key()
        if key and self.combat.score > self.best:
            self.best = self.combat.score
            self.vol[key] = self.best
            settings.save(self.vol)
        self.board = Board()
        self.combat = Combat(self.board, self.rng,
                             self._params(), endless=self.endless)
        self.gold = C.START_GOLD
        self.hp = self.combat.core_max_hp
        self.particles.clear()
        self.floaters.clear()
        self.debris.clear()
        self.placed = self.shattered = self.merged = self.lost = 0
        self.reasons.clear()
        self.toast = None
        self.piece = None
        self.piece_cost = 0
        self.phase = "pick"
        self.roll_choices()

    def cycle_difficulty(self, step):
        i = C.DIFFICULTY_ORDER.index(self.diff_key)
        self.diff_key = C.DIFFICULTY_ORDER[(i + step) % len(C.DIFFICULTY_ORDER)]

    def handle_events(self):
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
            elif event.type == pygame.KEYDOWN and self.scene == "title":
                if event.key in (pygame.K_UP, pygame.K_DOWN):
                    self.endless = not self.endless
                    music.set_shuffle(self.endless)
                    self.best = int(self.vol.get(self._best_key() or "-", 0))
                elif event.key in (pygame.K_LEFT, pygame.K_RIGHT):
                    step = -1 if event.key == pygame.K_LEFT else 1
                    i = C.DIFFICULTY_ORDER.index(self.diff_key)
                    self.diff_key = C.DIFFICULTY_ORDER[
                        (i + step) % len(C.DIFFICULTY_ORDER)]
                elif event.key in (pygame.K_SPACE, pygame.K_RETURN, pygame.K_KP_ENTER):
                    self.start_game()
                elif event.key == pygame.K_ESCAPE:
                    self.running = False
            elif event.type == pygame.MOUSEBUTTONDOWN and self.paused and event.button == 1:
                hit = False
                for kind, r in view.pause_slider_rects().items():
                    if r.collidepoint(event.pos):
                        self.drag_slider = kind
                        self._set_vol(kind, self._slider_value_at(
                            r, event.pos[1]), save=False)
                        hit = True
                        break
                if not hit:
                    for i, r in enumerate(view.pause_menu_rects()):
                        if r.collidepoint(event.pos):
                            self.pause_cursor = i
                            if i == 0:
                                self.paused = False
                                music.resume()
                            else:
                                self.running = False
                            break
            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                if self.drag_slider:
                    settings.save(self.vol)
                self.drag_slider = None
            elif event.type == pygame.MOUSEMOTION and self.paused and self.drag_slider:
                r = view.pause_slider_rects()[self.drag_slider]
                self._set_vol(self.drag_slider,
                              self._slider_value_at(r, event.pos[1]), save=False)
            elif event.type == pygame.KEYDOWN and self.paused:
                # 暂停菜单：↑↓ 选，回车确认，ESC 直接继续
                if event.key == pygame.K_ESCAPE:
                    self.paused = False
                    music.resume()
                elif event.key == pygame.K_UP:
                    self.pause_cursor = 0
                elif event.key == pygame.K_DOWN:
                    self.pause_cursor = 1
                elif event.key in (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE):
                    if self.pause_cursor == 0:
                        self.paused = False
                        music.resume()
                    else:
                        self.running = False
            elif event.type == pygame.KEYDOWN:
                # 只用方向键和空格，不绑任何字母键（避免被输入法吞掉）
                if event.key == pygame.K_ESCAPE:
                    self.paused = True
                    self.pause_cursor = 0
                    music.pause()
                elif event.key in (pygame.K_MINUS, pygame.K_EQUALS,
                                   pygame.K_LEFTBRACKET, pygame.K_RIGHTBRACKET):
                    step = -0.1 if event.key in (pygame.K_MINUS,
                                                 pygame.K_LEFTBRACKET) else 0.1
                    if event.key in (pygame.K_MINUS, pygame.K_EQUALS):
                        self.vol["sfx"] = round(
                            max(0.0, min(1.0, self.vol["sfx"] + step)), 2)
                        audio.set_volume(self.vol["sfx"])
                        audio.play("buy")
                        self._show_toast(f"音效音量 {int(self.vol['sfx'] * 100)}%")
                    else:
                        self.vol["music"] = round(
                            max(0.0, min(1.0, self.vol["music"] + step)), 2)
                        music.set_volume(self.vol["music"])
                        self._show_toast(f"音乐音量 {int(self.vol['music'] * 100)}%")
                    settings.save(self.vol)
                elif event.key == pygame.K_F1:
                    muted = audio.toggle_mute()
                    music.set_muted(muted)
                    self._show_toast("声音：关" if muted else "声音：开")
                elif event.key == pygame.K_F2:
                    names = audio.list_devices()
                    if names:
                        self._audio_idx = (self._audio_idx + 1) % len(names)
                        name = names[self._audio_idx]
                        audio.reinit(name)
                        audio.save_device(name)
                        music.restart()
                        audio.play("buy")
                        self._show_toast(f"音频设备：{name}")
                    else:
                        self._show_toast("找不到音频设备")
                elif event.key == pygame.K_F5:
                    # 调试：立刻跳到下一波
                    self.combat.skip_to(self.combat.wave + 1)
                elif event.key == pygame.K_F9:
                    # 调试：直接跳到下一个 Boss 波，给 8 秒摆塔
                    self.combat.skip_to(self.combat.next_boss_wave(), prep=8)
                elif self.combat.state in ("lost", "won"):
                    if event.key in (pygame.K_RETURN, pygame.K_SPACE, pygame.K_KP_ENTER):
                        self.reset()
                elif self.phase == "pick":
                    # 数字键 1/2/3 直接购买并开落，像商店一样
                    if event.key in (pygame.K_1, pygame.K_KP1):
                        self.confirm_choice(0)
                    elif event.key in (pygame.K_2, pygame.K_KP2):
                        self.confirm_choice(1)
                    elif event.key in (pygame.K_3, pygame.K_KP3):
                        self.confirm_choice(2)
                elif event.key == pygame.K_LEFT:
                    self.move(-1)
                elif event.key == pygame.K_RIGHT:
                    self.move(1)
                elif event.key == pygame.K_DOWN:
                    self.soft_drop = True
                elif event.key == pygame.K_UP:
                    self.rotate(True)
                elif event.key == pygame.K_SPACE:
                    self.hard_drop()
            elif event.type == pygame.KEYUP:
                if event.key == pygame.K_DOWN:
                    self.soft_drop = False

    def start_game(self):
        self.reset()
        self.scene = "game"
        # 无尽模式四首轮播，关卡模式单曲循环
        music.start(shuffle=self.endless)

    def run(self):
        try:
            while self.running:
                dt = self.clock.tick(60) / 1000.0
                self.handle_events()
                if self.scene == "title":
                    self.title_t += dt
                    view.draw_title(self.screen, self.title_t, self.diff_key, self.endless)
                else:
                    self.update(dt)
                    self.draw()
                pygame.display.flip()
        except Exception:
            # pythonw 没有控制台，异常必须落到文件里，否则就是"闪退"查不了
            import traceback
            with open("crash.log", "w", encoding="utf-8") as f:
                f.write(traceback.format_exc())
            traceback.print_exc()
            raise
        finally:
            pygame.quit()


def main():
    seed = None
    if "--seed" in sys.argv:
        seed = int(sys.argv[sys.argv.index("--seed") + 1])

    start_wave = None
    prep = 1.0
    if "--wave" in sys.argv:
        start_wave = int(sys.argv[sys.argv.index("--wave") + 1])
        prep = 3.0
    if "--boss" in sys.argv:
        start_wave = C.BOSS_WAVES[0]     # 直接进 Boss 波
        prep = 12.0                       # 但先给 12 秒摆塔

    sandbox = "--sandbox" in sys.argv      # 调试用，正常游玩一律真实扣费
    endless = "--endless" in sys.argv      # 命令行直接进无尽模式

    # 音频设备：不指定就用系统默认；--list-audio 只打印设备列表
    dev = None
    if "--audio-device" in sys.argv:
        dev = sys.argv[sys.argv.index("--audio-device") + 1]
    if "--list-audio" in sys.argv:
        pygame.init()
        for i, name in enumerate(audio.list_devices()):
            print(i, name)
        pygame.quit()
        return
    if dev:
        audio._device = dev

    Game(seed=seed, sandbox=sandbox, start_wave=start_wave, prep=prep,
         audio_device=dev, endless=endless).run()


if __name__ == "__main__":
    main()
