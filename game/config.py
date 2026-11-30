"""塔防俄罗斯方块 —— 全局配置。

所有可调数值集中在这里，方便后续打磨平衡性。
对应《规则说明书》第 2、6、7 章的硬性规定。
"""

# ---------------- 网格与画面 ----------------
COLS, ROWS = 40, 44          # 世界列数 / 总行数（比窗口高，留给塔往上长）
VIEW_ROWS = 22               # 相机默认显示多少行（1.0 倍视野）
CAMERA_HEADROOM = 9          # 塔顶离画面顶部还剩几行就切下一档（越小=越晚缩放）
CAMERA_STEPS = tuple(list(range(22, ROWS, 4)) + [ROWS])   # 相机档位，每 4 行一档
CELL = 32                    # 单元格像素
WIDTH = COLS * CELL
WORLD_H = ROWS * CELL        # 世界总像素高
HEIGHT = VIEW_ROWS * CELL    # 窗口高（= 1.0 倍时可见的部分）

GROUND_ROW = 42                              # 地面所在行（实体，不可破坏）
PLATFORM_ROW = 39                            # 悬空部署平台所在行（方块垒在它上面）
MARCH_ROW = GROUND_ROW - 1                   # 地面怪行走的那一行（y = 41）
PLATFORM_X0, PLATFORM_X1 = 14, 26            # 平台横向范围（13 列）
BUILD_X0, BUILD_X1 = 14, 26                  # 建造区 = 平台宽度（13 列）
CORE_X, CORE_Y, CORE_W, CORE_H = 19, 40, 3, 2  # 基地核心：3×2，居中挂在平台下方

# ---------------- 塔（每格一个） ----------------
# 参考《物理方块塔防》：每一格都是一个独立单位，方块形状 = 火力布局
# 四种塔，全部是"远程类"（近战范围塔太鸡肋，已移除）
# 射程按"水平距离 + 垂直距离 × 0.5"算：塔垒高了也不至于完全够不着地面
VERTICAL_RANGE_WEIGHT = 0.5

# 投石车弹道：弧高系数与自由落体加速度（格子/秒²）
SHELL_ARC = 7.2
SHELL_GRAVITY = 34.0
GROUND_LINE = 41.0          # 石头落地判定的那一行（怪物站的高度）

# 七种塔，机制各不相同：单体 / 多目标 / 持续伤害 / 减速 / 链式 / 超远 / 治疗
TOWER = {
    # 基础单体，稳、便宜
    "rifle":   {"range": 9.0,  "cooldown": 0.70, "damage": 5},
    # 超远、高单发、极慢——专治 Boss
    "sniper":  {"range": 15.0, "cooldown": 2.40, "damage": 26},
    # 投石车：抛射延迟命中，落点范围伤害
    "catapult": {"range": 12.0, "cooldown": 2.20, "damage": 20,
                 "splash": 2.0, "shell_speed": 12.0},
    # 火焰：范围内全部点燃，持续掉血
    "flamer":  {"range": 5.5,  "cooldown": 1.10, "damage": 2,  "targets": 5,
                "burn_dps": 7.0, "burn_time": 4.0},
    # 冰冻：伤害极低，但把怪冻慢
    "frost":   {"range": 8.5,  "cooldown": 2.00, "damage": 1,  "targets": 3,
                "slow": 0.45, "slow_time": 3.0},
    # 电磁：闪电在怪之间跳，每跳伤害衰减
    "tesla":   {"range": 9.5,  "cooldown": 1.60, "damage": 10, "chain": 3,
                "chain_range": 3.5, "chain_falloff": 0.7},
    # 治疗：回核心血
    "heal":    {"range": 0.0,  "cooldown": 3.50, "damage": -12},
}

STAR_MAX = 9                 # 星级上限（无尽模式靠合体往上涨）
# 商店可刷出的最高星级：波次达到阈值后解锁
SHOP_STAR_TIERS = ((10, 2), (20, 3))   # (波次, 可刷出的最高星级)
# 商店高星方的价格倍率（下标 0 = 1 星）
SHOP_STAR_PRICE = (1.0, 2.2, 4.2)
STAR_COOLDOWN_RATE = 0.85    # 每升一星，冷却 ×0.85（射速提升）
STAR_DAMAGE_RATE = 1.35      # 每升一星，伤害 ×1.35

# ---------------- 怪物 ----------------
# 速度单位：格 / 秒
MONSTER = {
    "walk":   {"hp": 40, "speed": 2.4, "dmg": 34, "cd": 1.0, "gold": 12},
    "fly":    {"hp": 28, "speed": 4.6, "dmg": 30, "cd": 1.0, "gold": 15},
    "ranged": {"hp": 34, "speed": 2.0, "dmg": 22, "cd": 1.6, "gold": 15, "standoff": 6},
    # Boss：又大又慢又肉，一格挡住它根本不够看
    # 装甲怪：皮厚、慢，对低阶塔有减伤——逼玩家后期换高级塔
    "armor":  {"hp": 95, "speed": 1.7, "dmg": 50, "cd": 1.2, "gold": 26},
    "boss":   {"hp": 620, "speed": 0.85, "dmg": 110, "cd": 1.1, "gold": 260, "size": 2},
}

MONSTER_COLOR = {
    "walk": (196, 92, 92),
    "fly": (168, 110, 220),
    "ranged": (232, 150, 70),
    "armor": (150, 158, 170),
    "boss": (226, 66, 66),
}

# 装甲怪对各塔的受伤倍率：低阶塔效果差，高阶塔不受影响
ARMOR_RESIST = {
    "rifle": 0.6,
    "flamer": 0.65,
    "catapult": 1.0,
    "frost": 1.0,
    "tesla": 1.0,
    "sniper": 1.0,
}

# ---------------- 波次 ----------------
WAVE_TOTAL = 20
BOSS_WAVES = (10, 20)        # 第几波是 Boss 波
BOSS_ESCORTS = 5             # Boss 波附带的小怪数量
WAVE_BASE_COUNT = 12
WAVE_COUNT_STEP = 5
WAVE_HP_STEP = 0.32        # 每波线性加成
WAVE_HP_QUAD = 0.080       # 二次项：后期涨得更快（场地变高、塔更多，曲线要更陡）
WAVE_TIME_LIMIT = 45.0
WAVE_GAP = 8.0               # 波次间隔秒数（每两波之间的准备时间）
WAVE_FIRST_GAP = 12.0       # 开局准备时间（第一波之前的空档）
BOSS_WARNING_TIME = 10.0     # Boss 波之前多给的准备时间（比普通波更长）
BOSS_BANNER_TIME = 3.0       # WARNING 横幅只显示这么久（比准备时间短）
BOSS_BANNER_TAIL = 1.2       # 开打后横幅再停留多久
WARNING_STROBE_HZ = 1.4      # 预警横幅的频闪频率（越低越闷，越高越急）

# ---------------- Boss 技能 ----------------
BOSS_RAGE_HP = 0.5           # 血量低于这个比例进入狂暴
BOSS_RAGE_SPEED = 1.7        # 狂暴后移速倍率
BOSS_RAGE_CD = 0.6           # 狂暴后攻击间隔倍率
BOSS_SUMMON_CD = 4.5         # Boss 活着时每隔多久召一批小怪
BOSS_SUMMON_COUNT = 3         # 每批几只
BOSS_SLAM_CD = 6.0           # 每隔多久砸地（接触核心时）
BOSS_SLAM_MULT = 2.2         # 砸地那一下的伤害倍率
SPAWN_INTERVAL = 0.32        # 同波内出怪间隔（越小怪越密，成批涌入）
# 金币只来自「清空一波」（击杀不给钱），Boss 波额外加成
WAVE_GOLD_BASE = 150
WAVE_GOLD_STEP = 24
BOSS_WAVE_GOLD_MULT = 2.5

# ---------------- 无尽模式 ----------------
# 设计思路：
#   · 怪物血量随波次线性上涨 + 很轻的二次项（场地和塔数增长有限，血量不能涨太快）
#   · 数量有上限（避免同屏几百只把帧率打死），难度主要靠血量与伤害
#   · 伤害缓慢上涨，防止治疗塔无敌
#   · 消行伤害倍率不设上限（否则"无尽"就失去意义），靠怪物血量增长来平衡
ENDLESS = {
    "hp_step": 0.34,         # 每波血量线性加成（商店能刷高星后火力涨得快）
    "hp_quad": 0.016,        # 二次项
    "dmg_step": 0.045,       # 每波怪物伤害加成
    "count_cap": 120,        # 同波怪物数量上限
    "boss_every": 10,        # 每 10 波一个 Boss
    "no_hp_cap": True,       # 消行倍率不封顶
}

# Boss 等级（无尽模式：第 10 波 Lv1，第 20 波 Lv2 …… 10 级封顶）
BOSS_LEVEL_MAX = 10
BOSS_LEVEL_HP = 0.45         # 每级额外 +45% 血量
BOSS_LEVEL_SPEED = 0.04      # 每级 +4% 移速
BOSS_LEVEL_SUMMON_CD = 0.30  # 每级缩短 0.3 秒召唤间隔
BOSS_LEVEL_SUMMON_COUNT = 1  # 每 3 级多召 1 只
BOSS_LEVEL_SLAM_MULT = 0.12  # 每级砸地伤害 +0.12 倍
BOSS_LEVEL_SLAM_CD = 0.30    # 每级缩短 0.3 秒砸地冷却
BOSS_LEVEL_RAGE = 0.035      # 每级狂暴阈值上移 3.5%
BOSS_LEVEL_ARMOR = 0.035     # 5 级起每级减免 3.5% 伤害
BOSS_MAX_ARMOR = 0.35        # 护甲上限（10 级时正好达到）
BOSS_DMG_GROWTH = 0.045      # Boss 伤害每个波次额外 +4.5%（不封顶）


# 无尽模式计分
SCORE_KILL_RATE = 1.0        # 击杀：按怪物最大血量 × 这个系数
SCORE_WAVE_RATE = 400        # 每守住一波：wave × 这个系数
SCORE_CLEAR_RATE = 150       # 每消一行：wave × 这个系数

# 狂怒：超时后怪物无视地形、速度翻倍
RAGE_SPEED_MULT = 2.0

# ---------------- 规则数值 ----------------
START_GOLD = 200             # 开局启动资金
DEMOLISH_REFUND = 0.6        # 拆除方块返还的金币比例
CORE_ABSORB_RATE = 1.0       # 消行时被核心吸收的塔，输出按原倍率算（不打折）
# 消行奖励：伤害倍率 = (1 + A/k)^k，k = 累计消行次数。
# 这正是 e 的定义式，随 k 递减收敛到 e^A —— 天然有上限，不会无限膨胀。
CLEAR_MULT_A = 0.30         # e 式部分 (1 + A/k)^k
CLEAR_MULT_B = 0.03         # 线性增长部分 (1 + B*k)，避免第 5 次以后停滞
CLEAR_MULT_CAP = 3.0        # 总倍率上限
MERGE_BIAS_CELLS = 120       # 场上方块超过这个数，商店保底给一个能合体的
CORE_MAX_HP = 1000           # 核心血量（普通难度）

# ---------------- 难度 ----------------
# core: 核心血量；dmg: 怪物伤害倍率；gold: 金币收入倍率；mhp: 怪物血量倍率
DIFFICULTY = {
    "easy":   {"name": "简单", "desc": "核心 1400 血 · 怪伤害 85% · 金币 125% · 怪血 85%",
               "core": 1400, "dmg": 0.85, "gold": 1.25, "mhp": 0.85},
    "normal": {"name": "普通", "desc": "标准规则",
               "core": 1000, "dmg": 1.00, "gold": 1.00, "mhp": 1.00},
    "hard":   {"name": "困难", "desc": "核心 750 血 · 怪伤害 120% · 金币 85% · 怪血 115%",
               "core": 750,  "dmg": 1.20, "gold": 0.85, "mhp": 1.15},
}
DIFFICULTY_ORDER = ("easy", "normal", "hard")
DEFAULT_DIFFICULTY = "normal"
LOGIC_TPS = 10               # 逻辑 tick 频率（与渲染帧率解耦）

COST = {"rifle": 55, "catapult": 70, "frost": 65, "flamer": 75, "tesla": 85, "sniper": 90, "heal": 50}

KIND_NAME = {"rifle": "步枪", "catapult": "投石", "frost": "冰冻", "flamer": "火焰", "tesla": "电磁", "sniper": "狙击", "heal": "治疗"}

# 下落速度（秒 / 格）—— 放慢，给玩家时间思考和瞄准
FALL_INTERVAL = 0.80
SOFT_DROP_INTERVAL = 0.06

# 整体倾覆判定开关：把整片结构当刚体，重心必须落在底座接触带内
TOPPLE_ENABLED = True

# 细高比限制：高度 > 底座宽度 × N 时判定不稳。
# 0 表示关闭。场地收窄后开启，让"垒得太细太高就会塌"真正成立。
SLENDERNESS_LIMIT = 6

# 结构受力容差：重心允许偏出支撑带多少格。
# 真实结构有摩擦和咬合，不可能一点偏心就倒；0 会让游戏完全没法玩。
COLLAPSE_MARGIN = 1.1

# ---------------- 配色 ----------------
BG = (16, 18, 26)
GRID_LINE = (32, 36, 48)
BUILD_TINT = (26, 31, 43)
GROUND = (78, 61, 48)
GROUND_DARK = (54, 42, 33)
GROUND_EDGE = (120, 95, 74)
PLATFORM = (78, 88, 108)        # 悬空平台主体
PLATFORM_TOP = (138, 152, 176)  # 平台上表面
PLATFORM_EDGE = (52, 60, 76)    # 平台下沿阴影
HOLE = (10, 11, 16)

KIND_COLOR = {
    "rifle": (72, 148, 255),      # 蓝
    "catapult": (206, 166, 104),  # 土黄
    "frost": (92, 206, 232),      # 冰蓝
    "flamer": (255, 112, 62),     # 橙红
    "tesla": (250, 224, 92),      # 电黄
    "sniper": (158, 120, 255),    # 紫
    "heal": (86, 200, 128),       # 绿
}

CORE_COLOR = (240, 200, 90)
CORE_DARK = (140, 108, 34)
GHOST = (250, 250, 255)
BAD = (255, 70, 70)
GOOD = (120, 230, 150)

TEXT = (228, 233, 242)
TEXT_DIM = (138, 148, 168)
PANEL = (28, 33, 45)
