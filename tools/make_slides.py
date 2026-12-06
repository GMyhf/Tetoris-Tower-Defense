# -*- coding: utf-8 -*-
"""生成《课堂分享.pptx》—— 16:9 深色主题，与游戏视觉一致。"""
import os

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "screenshots")

BG = RGBColor(0x12, 0x16, 0x20)
BG2 = RGBColor(0x1A, 0x1F, 0x2B)
GOLD = RGBColor(0xFF, 0xD2, 0x6E)
WHITE = RGBColor(0xF2, 0xF4, 0xF8)
DIM = RGBColor(0x9A, 0xA4, 0xB8)
ACCENT = RGBColor(0xFF, 0x8A, 0x4C)
BLUE = RGBColor(0x7A, 0xB8, 0xFF)

W, H = 13.333, 7.5
prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)


def blank():
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bg = slide.shapes.add_shape(1, 0, 0, prs.slide_width, prs.slide_height)
    bg.fill.solid()
    bg.fill.fore_color.rgb = BG
    bg.line.fill.background()
    bg.shadow.inherit = False
    return slide


def txt(slide, text, x, y, w, h, size=20, color=WHITE, bold=False,
        align=PP_ALIGN.LEFT, font="微软雅黑", spacing=1.15):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.line_spacing = spacing
        r = p.add_run()
        r.text = line
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.color.rgb = color
        r.font.name = font
    return box


def bar(slide, y=0.0, h=0.06, color=GOLD):
    s = slide.shapes.add_shape(1, 0, Inches(y), prs.slide_width, Inches(h))
    s.fill.solid()
    s.fill.fore_color.rgb = color
    s.line.fill.background()
    s.shadow.inherit = False


def pic(slide, name, x, y, w=None, h=None):
    path = os.path.join(SHOT, name)
    if not os.path.exists(path):
        return
    im = Image.open(path)
    ratio = im.width / im.height
    if w and not h:
        h = w / ratio
    elif h and not w:
        w = h * ratio
    return slide.shapes.add_picture(path, Inches(x), Inches(y),
                                    Inches(w), Inches(h))


def page_num(slide, i):
    txt(slide, f"{i:02d}", W - 0.9, H - 0.62, 0.6, 0.35, 12, DIM,
        align=PP_ALIGN.RIGHT)


# ==================== 1 封面 ====================
s = blank()
bar(s, 0, 0.10, GOLD)
txt(s, "塔防俄罗斯方块", 1.0, 2.05, 11.3, 1.2, 60, GOLD, bold=True)
txt(s, "Tetris × Tower Defense", 1.05, 3.3, 10, 0.5, 22, DIM)
txt(s, "计算概论 B · 课程大作业", 1.05, 4.5, 10, 0.5, 20, WHITE)
txt(s, "Python 3.13 + pygame 2.6　|　零外部美术与音频资源", 1.05, 5.05, 10, 0.5,
    15, DIM)
bar(s, H - 0.10, 0.10, GOLD)

# ==================== 2 出发点 ====================
s = blank()
txt(s, "01　出发点", 0.9, 0.55, 6, 0.5, 16, ACCENT, bold=True)
txt(s, "如果方块不是“要消掉的障碍”，\n而是“要规划的资产”呢？", 0.9, 1.15, 11.5, 1.8,
    40, WHITE, bold=True)
for i, (title, body) in enumerate([
        ("俄罗斯方块", "垒块、消行、下移——但消行通常意味着“失去”"),
        ("塔防", "塔的位置决定射程与覆盖，需要空间策略"),
        ("把两者接起来", "消行不摧毁塔，而是把塔搬进基地核心")]):
    y = 3.55 + i * 1.05
    txt(s, f"· {title}", 0.95, y, 2.6, 0.5, 18, GOLD, bold=True)
    txt(s, body, 3.7, y, 8.6, 0.6, 18, WHITE)
page_num(s, 2)

# ==================== 3 核心玩法 ====================
s = blank()
txt(s, "02　核心玩法", 0.9, 0.5, 6, 0.5, 16, ACCENT, bold=True)
txt(s, "买 → 垒 → 满行 → 塔并入核心", 0.9, 1.0, 11, 0.8, 34, WHITE, bold=True)
pic(s, "shot_29_absorb.png", 0.9, 2.0, w=7.6)
for i, line in enumerate([
        "· 每块方块自带一座塔，整行 13 格填满就消行",
        "· 消掉的塔不消失：进入核心继续开火（火力 100%）",
        "· 上方的方块整体下移，空间腾出来继续垒",
        "· 小人所在格被消掉 → 残块失效（奖励“保全小人”）"]):
    txt(s, line, 9.0, 2.15 + i * 0.92, 4.0, 0.85, 15, WHITE)
page_num(s, 3)

# ==================== 4 三个关键机制 ====================
s = blank()
txt(s, "03　三个关键设计", 0.9, 0.5, 6, 0.5, 16, ACCENT, bold=True)
cards = [
    ("升级（叠同形状）", "新星级 = max(场上, 落下) + 1\n上限 9 星，每星伤害 ×1.35", GOLD),
    ("生成保底（7-bag）", "每 7 次必出每种形状\n杜绝“等长条等到憋死”", BLUE),
    ("消行奖励（e 的定义式）", "(1 + 0.3/k)^k × (1 + 0.03k)\n收敛、有上限、不会数值爆炸", ACCENT),
]
for i, (title, body, color) in enumerate(cards):
    x = 0.85 + i * 4.1
    box = s.shapes.add_shape(1, Inches(x), Inches(1.6), Inches(3.75), Inches(3.4))
    box.fill.solid()
    box.fill.fore_color.rgb = BG2
    box.line.color.rgb = color
    box.shadow.inherit = False
    txt(s, title, x + 0.25, 1.85, 3.25, 0.8, 19, color, bold=True)
    txt(s, body, x + 0.25, 2.8, 3.25, 1.8, 15, WHITE)
txt(s, "共同点：都在“降低运气成分、抬高策略成分”", 0.9, 5.5, 12, 0.6, 18, DIM,
    align=PP_ALIGN.CENTER)
page_num(s, 4)

# ==================== 5 两种模式 ====================
s = blank()
txt(s, "04　两种模式", 0.9, 0.5, 6, 0.5, 16, ACCENT, bold=True)
pic(s, "shot_43_endless_title.png", 0.75, 1.35, w=7.5)
rows = [("关卡模式", "20 波通关 · 三档难度 · 不记分"),
        ("无尽模式", "波次无限 · 每 10 波一个 Boss"),
        ("无尽的关键", "商店 10 波后卖 2 星、20 波后卖 3 星"),
        ("为什么分级", "让“后期火力”有明确的成长阶梯")]
for i, (k, v) in enumerate(rows):
    y = 1.5 + i * 1.15
    txt(s, k, 8.6, y, 4.4, 0.45, 17, GOLD, bold=True)
    txt(s, v, 8.6, y + 0.42, 4.4, 0.5, 14, WHITE)
page_num(s, 5)

# ==================== 6 Boss 等级 ====================
s = blank()
txt(s, "05　Boss：能力封顶，数值不封顶", 0.9, 0.5, 11, 0.5, 16, ACCENT, bold=True)
txt(s, "无尽第 N 个 Boss 等级 = N（Lv.10 封顶）", 0.9, 1.0, 11, 0.6, 30, WHITE,
    bold=True)
pic(s, "shot_9_boss_warning.png", 0.75, 1.95, w=7.3)
txt(s, "· 能力随等级变强\n"
       "   召唤更密、砸地更狠，5 级起有护甲\n\n"
       "· Lv.10 之后能力不再变化\n"
       "   但血量继续按波次曲线涨\n"
       "   （第 100 波 Boss 血量 59 万）\n\n"
       "· 目的：给“无尽”一个真正的终点\n"
       "   而不是让玩家永远打下去",
    8.5, 2.0, 4.3, 4.2, 15, WHITE)
page_num(s, 6)

# ==================== 7 经济 ====================
s = blank()
txt(s, "06　经济：金币只来自过关", 0.9, 0.5, 11, 0.5, 16, ACCENT, bold=True)
txt(s, "击杀不给钱，是让“塔防”活下来的关键改动", 0.9, 1.0, 11.5, 0.7, 28, WHITE,
    bold=True)
for i, (k, v, color) in enumerate([
        ("改之前", "击杀掉金币 → 30 波后金币溢出 → 玩家只需堆方块", DIM),
        ("改之后", "过关结算 150+24n，Boss 波 ×2.5 → 每波只够买 2~4 块", GOLD),
        ("结果", "必须在“多买一块”和“升级现有塔”之间做选择", WHITE)]):
    y = 2.0 + i * 1.15
    txt(s, k, 0.95, y, 2.0, 0.5, 18, color, bold=True)
    txt(s, v, 3.0, y, 9.7, 0.8, 17, WHITE)
s.shapes.add_picture(os.path.join(SHOT, "shot_45_shop_star.png"),
                     Inches(8.9), Inches(4.35), Inches(3.5))
txt(s, "商店会刷出高星方块（★2 / ★3）\n价格 ×2.2 / ×4.2", 0.95, 4.9, 7.4, 1.0, 15,
    DIM)
page_num(s, 7)

# ==================== 8 性能 ====================
s = blank()
txt(s, "07　性能：同屏 120 只怪也不掉帧", 0.9, 0.5, 11, 0.5, 16, ACCENT, bold=True)
txt(s, "割草感需要“怪多”，但怪多会拖帧", 0.9, 1.0, 11, 0.6, 28, WHITE, bold=True)
pairs = [("世界缩放", "smoothscale → 最近邻 scale", "-2.5 ms"),
         ("星级牌子", "按星级缓存 Surface", "消除最贵文本渲染"),
         ("小人精灵", "按(类型,朝向,旋转)缓存", "同类共用一张图"),
         ("核心塔", "按「类型+星级」合并成组", "开火次数恒定")]
for i, (a, b, c) in enumerate(pairs):
    y = 2.15 + i * 0.95
    txt(s, a, 0.95, y, 2.0, 0.5, 17, GOLD, bold=True)
    txt(s, b, 3.0, y, 5.2, 0.5, 15, WHITE)
    txt(s, c, 8.3, y, 4.3, 0.5, 15, BLUE)
txt(s, "实测：120 怪 + 160 塔 = 7.8ms/帧　　220 怪 = 11.9ms/帧（预算 16.6ms）",
    0.95, 6.1, 11.6, 0.6, 16, WHITE)
page_num(s, 8)

# ==================== 9 音效 ====================
s = blank()
txt(s, "08　音效与音乐：没有素材文件", 0.9, 0.5, 11, 0.5, 16, ACCENT, bold=True)
txt(s, "19 个音效全部由波形合成，启动时 0.1 秒算完", 0.9, 1.0, 11.5, 0.6, 26, WHITE,
    bold=True)
for i, (k, v) in enumerate([
        ("脉冲波 + 快速琶音 + 采样保持降频", "chiptune 的三件套"),
        ("步枪 = 噪声尖头 + 1500→620Hz 下滑", "“pew”"),
        ("火焰 = 慢起慢落噪声 + 14 粒噼啪", "燃烧质感"),
        ("消行 = 下行水晶级进 + 尾部亮和弦", "和升级的上行琶音相反")]):
    y = 2.05 + i * 0.85
    txt(s, "·", 0.95, y, 0.3, 0.5, 16, GOLD)
    txt(s, k, 1.35, y, 7.2, 0.6, 16, WHITE)
    txt(s, v, 8.7, y, 3.9, 0.6, 15, DIM)
txt(s, "状态特效：燃烧 = 脚下三簇跳动的火舌，减速 = 环形冰锥 + 霜壳",
    0.95, 5.05, 11.6, 0.6, 16, WHITE)
txt(s, "多塔齐射时攻击音效自动压到 55%，不会盖住 UI 反馈", 0.95, 5.6, 11.6, 0.6,
    15, DIM)
page_num(s, 9)

# ==================== 10 工程与测试 ====================
s = blank()
txt(s, "09　工程与测试", 0.9, 0.5, 11, 0.5, 16, ACCENT, bold=True)
txt(s, "4500 行代码 + 70 多项自动断言", 0.9, 1.0, 11, 0.6, 28, WHITE, bold=True)
tests = [("smoke_test", "39 项", "规则/渲染/输入/战斗"),
         ("endless_test", "9 项", "无尽曲线/合并/计分"),
         ("boss_level_test", "6 项", "等级封顶、血量不封顶"),
         ("bag_test", "5 项", "7-bag 分布与缺席"),
         ("upgrade_test", "7 项", "升级公式组合"),
         ("mode_score_test", "7 项", "模式隔离与最高分")]
for i, (name, cnt, what) in enumerate(tests):
    x = 0.9 + (i % 2) * 6.2
    y = 2.0 + (i // 2) * 1.0
    txt(s, name, x, y, 2.9, 0.5, 16, GOLD, bold=True)
    txt(s, cnt, x + 3.0, y, 1.0, 0.5, 16, BLUE)
    txt(s, what, x + 4.1, y, 1.9, 0.5, 13, DIM)
txt(s, "还有：机器人平衡测试、性能压测、长时间泡机（抓到过只在“波次超时”触发的闪退）",
    0.9, 5.3, 11.6, 0.8, 15, WHITE)
page_num(s, 10)

# ==================== 11 取舍 ====================
s = blank()
txt(s, "10　被否掉的设计", 0.9, 0.5, 11, 0.5, 16, ACCENT, bold=True)
txt(s, "这个作品是“删”出来的", 0.9, 1.0, 11, 0.6, 30, WHITE, bold=True)
kills = [("逐层受力 / 坍塌", "惩罚太重，和消行下移冲突"),
         ("整体重心判定", "每次落子都在改变结构，太累"),
         ("右键拆除方块", "消行已经承担了腾地方的职责"),
         ("击杀掉金币", "金币溢出，退化成只堆方块"),
         ("真刚体物理（pymunk）", "稳定性是概率性的，学不会规则")]
for i, (a, b) in enumerate(kills):
    y = 2.0 + i * 0.85
    txt(s, f"✕  {a}", 0.95, y, 4.6, 0.5, 17, RGBColor(0xE0, 0x6A, 0x6A), bold=True)
    txt(s, b, 5.8, y, 6.8, 0.5, 15, WHITE)
txt(s, "每一项都是先实现、再实测、再判断要不要留", 0.95, 6.35, 11, 0.5, 15, DIM)
page_num(s, 11)

# ==================== 12 结尾 ====================
s = blank()
bar(s, 0, 0.10, GOLD)
txt(s, "谢谢", 1.0, 2.3, 8, 1.2, 66, GOLD, bold=True)
txt(s, "代码 · 设计文档 · 运行视频 都在仓库里", 1.05, 3.7, 11, 0.6, 22, WHITE)
txt(s, "github.com/zoisi7e/jisuangailun-B-dazuoye", 1.05, 4.4, 11, 0.5, 16, DIM)
pic(s, "shot_44_endless_hud.png", 6.6, 4.55, h=2.4)
bar(s, H - 0.10, 0.10, GOLD)

out = os.path.join(ROOT, "课堂分享.pptx")
prs.save(out)
print("写出", out, os.path.getsize(out) // 1024, "KB", f"{len(prs.slides.__iter__.__self__._sldIdLst)} 页")
