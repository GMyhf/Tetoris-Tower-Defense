"""塔防俄罗斯方块 —— 全局配置。

所有可调数值集中在这里，方便后续打磨平衡性。
对应《规则说明书》第 2、6、7 章的硬性规定。
"""

# ---------------- 网格与画面 ----------------
COLS, ROWS = 40, 22          # 地图列数 / 行数
CELL = 32                    # 单元格像素
WIDTH, HEIGHT = COLS * CELL, ROWS * CELL

GROUND_ROW = 20                              # 地面所在行（实体，不可破坏）
BUILD_X0, BUILD_X1 = 12, 27                  # 建造区横向范围（含端点，共 16 列）
CORE_X, CORE_Y, CORE_W, CORE_H = 19, 18, 2, 2  # 基地核心 2x2

# ---------------- 规则数值 ----------------
START_GOLD = 200             # 开局启动资金
CORE_MAX_HP = 100            # 核心血量
LOGIC_TPS = 10               # 逻辑 tick 频率（与渲染帧率解耦）

COST = {"ranged": 60, "melee": 90, "heal": 50}

KIND_NAME = {"ranged": "远程", "melee": "近战", "heal": "治疗"}

# 下落速度（秒 / 格）
FALL_INTERVAL = 0.42
SOFT_DROP_INTERVAL = 0.045

# 整体倾覆判定开关：把整片结构当刚体，重心必须落在底座接触带内
TOPPLE_ENABLED = True

# 可选：细高比限制。高度 > 底座宽度 × N 时判定不稳。
# 0 表示关闭（纯刚体模型下，完全对齐的单列塔在现实中确实立得住）。
# 想要"细高必倒"的观感，把它改成 6 左右。
SLENDERNESS_LIMIT = 0

# ---------------- 配色 ----------------
BG = (16, 18, 26)
GRID_LINE = (32, 36, 48)
BUILD_TINT = (26, 31, 43)
GROUND = (78, 61, 48)
GROUND_DARK = (54, 42, 33)
GROUND_EDGE = (120, 95, 74)
FOUNDATION = (96, 84, 70)      # 建造区下方的地基，与两侧普通地面区分
FOUNDATION_EDGE = (146, 128, 106)
HOLE = (10, 11, 16)

KIND_COLOR = {
    "ranged": (72, 148, 255),
    "melee": (232, 88, 88),
    "heal": (86, 200, 128),
}

CORE_COLOR = (240, 200, 90)
CORE_DARK = (140, 108, 34)
GHOST = (250, 250, 255)
BAD = (255, 70, 70)
GOOD = (120, 230, 150)

TEXT = (228, 233, 242)
TEXT_DIM = (138, 148, 168)
PANEL = (28, 33, 45)
