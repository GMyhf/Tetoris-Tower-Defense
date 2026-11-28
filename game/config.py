"""塔防俄罗斯方块 —— 全局配置。

所有可调数值集中在这里，方便后续打磨平衡性。
对应《规则说明书》第 2、6、7 章的硬性规定。
"""

# ---------------- 网格与画面 ----------------
COLS, ROWS = 40, 22          # 地图列数 / 行数
CELL = 32                    # 单元格像素
WIDTH, HEIGHT = COLS * CELL, ROWS * CELL

GROUND_ROW = 20                              # 地面所在行（实体，不可破坏）
PLATFORM_ROW = 17                            # 悬空部署平台所在行（方块垒在它上面）
BUILD_X0, BUILD_X1 = 15, 24                  # 建造区横向范围（含端点，共 10 列）
CORE_X, CORE_Y, CORE_W, CORE_H = 19, 18, 2, 2  # 基地核心：贴着平台下沿，坐在地面上

# ---------------- 塔（每格一个） ----------------
# 参考《物理方块塔防》：每一格都是一个独立单位，方块形状 = 火力布局
# 四种塔，全部是"远程类"（近战范围塔太鸡肋，已移除）
TOWER = {
    "rifle":   {"range": 8.0,  "cooldown": 0.70, "damage": 5},            # 步枪：稳定单体
    "sniper":  {"range": 13.0, "cooldown": 2.40, "damage": 26},           # 狙击：超远、高伤、慢
    "shotgun": {"range": 6.0,  "cooldown": 1.30, "damage": 5, "targets": 3},  # 霰弹：近距多目标
    "heal":    {"range": 0.0,  "cooldown": 3.00, "damage": -4},           # 治疗：回核心血
}

STAR_MAX = 5                 # 星级上限
STAR_COOLDOWN_RATE = 0.85    # 每升一星，冷却 ×0.85（射速提升）
STAR_DAMAGE_RATE = 1.35      # 每升一星，伤害 ×1.35

# ---------------- 怪物 ----------------
# 速度单位：格 / 秒
MONSTER = {
    "walk":   {"hp": 40, "speed": 2.4, "dmg": 6, "cd": 1.0, "gold": 12},
    "fly":    {"hp": 28, "speed": 3.0, "dmg": 6, "cd": 1.0, "gold": 15},
    "ranged": {"hp": 34, "speed": 2.0, "dmg": 5, "cd": 1.6, "gold": 15, "standoff": 8},
    # Boss：又大又慢又肉，一格挡住它根本不够看
    "boss":   {"hp": 620, "speed": 0.85, "dmg": 22, "cd": 1.1, "gold": 260, "size": 2},
}

MONSTER_COLOR = {
    "walk": (196, 92, 92),
    "fly": (168, 110, 220),
    "ranged": (232, 150, 70),
    "boss": (226, 66, 66),
}

# ---------------- 波次 ----------------
WAVE_TOTAL = 20
BOSS_WAVES = (10, 20)        # 第几波是 Boss 波
BOSS_ESCORTS = 5             # Boss 波附带的小怪数量
WAVE_BASE_COUNT = 6
WAVE_COUNT_STEP = 3
WAVE_HP_STEP = 0.18
WAVE_TIME_LIMIT = 45.0
WAVE_GAP = 4.0               # 波次间隔秒数
BOSS_WARNING_TIME = 6.0      # Boss 波之前多给的准备时间
BOSS_BANNER_TIME = 3.0       # WARNING 横幅只显示这么久（比准备时间短）
BOSS_BANNER_TAIL = 1.2       # 开打后横幅再停留多久

# ---------------- Boss 技能 ----------------
BOSS_RAGE_HP = 0.5           # 血量低于这个比例进入狂暴
BOSS_RAGE_SPEED = 1.7        # 狂暴后移速倍率
BOSS_RAGE_CD = 0.6           # 狂暴后攻击间隔倍率
BOSS_SUMMON_CD = 9.0         # 每隔多久召唤小怪
BOSS_SUMMON_COUNT = 2
BOSS_SLAM_CD = 6.0           # 每隔多久砸地（接触核心时）
BOSS_SLAM_MULT = 2.2         # 砸地那一下的伤害倍率
SPAWN_INTERVAL = 0.9         # 同波内出怪间隔
WAVE_GOLD_BASE = 40
WAVE_GOLD_STEP = 10

# 狂怒：超时后怪物无视地形、速度翻倍
RAGE_SPEED_MULT = 2.0

# ---------------- 规则数值 ----------------
START_GOLD = 200             # 开局启动资金
CORE_MAX_HP = 100            # 核心血量
LOGIC_TPS = 10               # 逻辑 tick 频率（与渲染帧率解耦）

COST = {"rifle": 55, "sniper": 90, "shotgun": 70, "heal": 50}

KIND_NAME = {"rifle": "步枪", "sniper": "狙击", "shotgun": "霰弹", "heal": "治疗"}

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
    "sniper": (158, 120, 255),    # 紫
    "shotgun": (248, 168, 68),    # 琥珀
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
