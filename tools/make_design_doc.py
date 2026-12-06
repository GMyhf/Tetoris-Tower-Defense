# -*- coding: utf-8 -*-
"""生成《设计文档.docx》。"""
import os

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "screenshots")

doc = Document()

# ---------- 全局字体 ----------
style = doc.styles["Normal"]
style.font.name = "Times New Roman"
style.font.size = Pt(10.5)
style._element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
style.paragraph_format.line_spacing = 1.4
style.paragraph_format.space_after = Pt(4)


def cn(run, font="宋体"):
    run.font.name = "Times New Roman"
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)


def h(text, level=1):
    p = doc.add_heading(level=level)
    r = p.add_run(text)
    cn(r, "微软雅黑")
    r.font.color.rgb = RGBColor(0x1F, 0x33, 0x54)
    return p


def para(text, size=10.5, bold=False, color=None, space_before=0, align=None):
    """把 **xxx** 解析成加粗片段。"""
    p = doc.add_paragraph()
    for i, seg in enumerate(text.split("**")):
        if not seg:
            continue
        r = p.add_run(seg)
        r.font.size = Pt(size)
        r.bold = bold or (i % 2 == 1)
        cn(r)
        if color:
            r.font.color.rgb = color
    p.paragraph_format.space_before = Pt(space_before)
    if align is not None:
        p.alignment = align
    return p


def bullet(text):
    p = doc.add_paragraph(style="List Bullet")
    for i, seg in enumerate(text.split("**")):
        if not seg:
            continue
        r = p.add_run(seg)
        r.bold = (i % 2 == 1)
        cn(r)
    return p


def table(headers, rows, widths=None):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    for i, hd in enumerate(headers):
        cell = t.rows[0].cells[i]
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(hd))
        r.bold = True
        r.font.size = Pt(9.5)
        cn(r, "微软雅黑")
    for row in rows:
        cells = t.add_row().cells
        for i, v in enumerate(row):
            cells[i].text = ""
            r = cells[i].paragraphs[0].add_run(str(v))
            r.font.size = Pt(9.5)
            cn(r)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(name, caption, width_cm=14.5):
    path = os.path.join(SHOT, name)
    if not os.path.exists(path):
        return
    doc.add_picture(path, width=Cm(width_cm))
    doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
    p = doc.add_paragraph()
    r = p.add_run(caption)
    r.font.size = Pt(9)
    r.font.color.rgb = RGBColor(0x66, 0x66, 0x66)
    cn(r, "楷体")
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER


# ==================== 封面 ====================
for _ in range(4):
    doc.add_paragraph()
p = doc.add_paragraph()
r = p.add_run("塔防俄罗斯方块")
r.font.size = Pt(36)
r.bold = True
cn(r, "微软雅黑")
r.font.color.rgb = RGBColor(0x1F, 0x33, 0x54)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

p = doc.add_paragraph()
r = p.add_run("Tetris × Tower Defense")
r.font.size = Pt(16)
cn(r, "微软雅黑")
r.font.color.rgb = RGBColor(0x7A, 0x86, 0x9C)
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

doc.add_paragraph()
p = doc.add_paragraph()
r = p.add_run("——  设计文档  ——")
r.font.size = Pt(18)
cn(r, "微软雅黑")
p.alignment = WD_ALIGN_PARAGRAPH.CENTER

for _ in range(6):
    doc.add_paragraph()
info = [("课程名称", "计算概论 B"), ("作品形式", "课程大作业 · 独立开发"),
        ("技术栈", "Python 3.13 + pygame 2.6"), ("代码规模", "约 4500 行（含工具与测试）")]
for k, v in info:
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(f"{k}：{v}")
    r.font.size = Pt(12)
    cn(r)

doc.add_page_break()

# ==================== 目录 ====================
h("目录", 1)
toc = [
    "一、项目概述", "二、玩法设计", "三、系统架构", "四、核心算法",
    "五、数值设计", "六、性能优化", "七、音效与音乐", "八、测试与验证",
    "九、设计演进与取舍", "十、运行说明",
]
for item in toc:
    p = doc.add_paragraph()
    r = p.add_run(item)
    r.font.size = Pt(11)
    cn(r, "微软雅黑")
    p.paragraph_format.space_after = Pt(6)
doc.add_page_break()

# ==================== 一、项目概述 ====================
h("一、项目概述", 1)
h("1.1 选题背景", 2)
para("题目要求围绕“俄罗斯方块”做一个作品。单纯的方块消除已经非常成熟，于是想找一个能"
     "让方块产生“结构性意义”的方向：如果把方块当成建筑材料，垒起来的形状本身决定防御力，"
     "方块就从“待消除的障碍”变成了“要规划的资产”。")
para("于是有了这个作品：**俄罗斯方块 × 塔防**。方块在悬空平台上堆叠，每一块都自带一座塔；"
     "整行填满会消行，但消掉的塔不会消失，而是被吸进基地核心继续开火。")

h("1.2 设计目标", 2)
bullet("保留俄罗斯方块的核心：垒块、消行、下移、形状策略")
bullet("让“消行”从惩罚变成奖励：塔不消失，而是转移进核心")
bullet("塔防成立：敌人从两侧进攻，塔的射程与摆放位置有真实意义")
bullet("有明确的难度曲线与两种可玩模式（关卡 / 无尽）")
bullet("零外部美术与音频资源：所有图形与音效由代码生成")

h("1.3 最终成果", 2)
figure("shot_43_endless_title.png", "图 1  开始界面（↑↓ 切换模式，←→ 切换难度）")
para("一个可完整游玩的塔防俄罗斯方块，包含：")
table(
    ["模块", "内容"],
    [["玩法", "关卡模式 20 波 / 无尽模式；三档难度；7 种塔、4 种怪 + Boss"],
     ["系统", "三选一商店（7-bag 保底）、升级体系（9 星）、消行并入核心、Boss 等级"],
     ["表现", "像素画全部代码绘制；19 个程序合成音效；5 首背景音乐"],
     ["工程", "约 4500 行代码；6 套自动化测试（共 70+ 项断言）；性能压测工具"]],
    widths=[3.0, 12.0])

# ==================== 二、玩法设计 ====================
h("二、玩法设计", 1)
h("2.1 核心循环", 2)
para("买一块 → 旋转/移动 → 落到底 → 垒平 → 整行填满 → 消行（塔并入核心） → 继续垒")
para("玩家做的每一个决定都围绕这条循环：买什么形状、放在哪一列、要不要为了消行牺牲高度。")

h("2.2 两种模式", 2)
table(["项目", "关卡模式", "无尽模式"],
      [["波次", "20 波通关", "无限，核心归零才结束"],
       ["Boss", "第 10、20 波", "每 10 波一个，等级 1~10"],
       ["难度", "简单/普通/困难", "固定普通"],
       ["分数", "不记分", "击杀 + 守波 + 消行，记最高分"]],
      widths=[3.0, 5.5, 6.5])

h("2.3 经济设计", 2)
para("金币只来自“清空一波”，**击杀怪物不给钱**。这是后期调整的结果：")
para("早期版本击杀掉金币，无尽模式玩到 30 波之后金币溢出，玩家不需要思考，"
     "只要不停往上堆方块即可，塔防的策略意义消失。改成“过关结算”后，"
     "收入被压在每波 150~600 之间，玩家必须在“多买一块”和“升级现有塔”之间做选择。",
     space_before=2)
table(["来源", "数值"],
      [["起始资金", "200"],
       ["清空一波", "150 + 24 × 波次"],
       ["Boss 波", "上一行 × 2.5"],
       ["难度修正", "简单 ×1.25 / 普通 ×1.0 / 困难 ×0.85"]],
      widths=[4.0, 8.0])

h("2.4 升级体系", 2)
para("同类型 + 同形状 + 同朝向的方块完整覆盖场上某一块时，不会占位置，而是让它升星：")
para("新星级 = max(场上星级, 落下方块星级) + 1，上限 9 星；每星伤害 ×1.35、冷却 ×0.85。",
     bold=True)
para("采用“取较高者 +1”而不是简单的 +1，是因为无尽模式后期商店会刷出 2~3 星方块，"
     "如果高星方块和 1 星一样只加 1，高星就失去了价值。")

# ==================== 三、系统架构 ====================
h("三、系统架构", 1)
h("3.1 模块划分", 2)
table(["模块", "职责", "规模"],
      [["main.py", "主循环、输入、相机、商店、消行结算", "约 900 行"],
       ["game/config.py", "全部数值常量（塔、怪、波次、经济、配色）", "约 240 行"],
       ["game/pieces.py", "形状定义、旋转、7-bag 保底、方块对象", "约 200 行"],
       ["game/board.py", "网格、落位判定、升级、消行", "约 420 行"],
       ["game/combat.py", "塔开火、怪物行为、波次、Boss、金币、计分", "约 750 行"],
       ["game/view.py", "全部绘制：世界、怪物、特效、HUD、商店", "约 1400 行"],
       ["game/audio.py", "19 个音效的程序合成", "约 490 行"],
       ["game/music.py", "背景音乐：曲库轮播 / 程序合成兜底", "约 500 行"]],
      widths=[3.6, 9.4, 3.0])

h("3.2 主循环与状态", 2)
para("游戏采用固定逻辑帧 + 渲染帧分离的经典结构：")
para("handle_events() → update(dt) → draw() → flip()", bold=True)
para("状态机分三层：")
bullet("场景：title（开始界面）/ game（对局）")
bullet("对局阶段：pick（选购）/ fall（下落中）")
bullet("战斗状态：ready（准备）/ wave（进行中）/ cleared（清空）/ lost（失败）/ won（通关）")
para("暂停、失败、通关都会让 update() 早退，保证“世界不再推进”，"
     "避免音效堆积和逻辑继续跑。", space_before=2)

h("3.3 数据流", 2)
para("战斗逻辑与表现层通过“事件队列”解耦：combat 只把事件名压进 self.sfx，"
     "主循环每帧取走并交给 audio 播放。好处是 combat 完全不依赖音频模块，"
     "无头测试时天然静音。", space_before=2)

# ==================== 四、核心算法 ====================
h("四、核心算法", 1)

h("4.1 落位判定", 2)
para("每一列独立下落，只检查三种失败条件：")
bullet("越界：任一格 x ∉ [14, 26]")
bullet("跌落：任一格 y ≥ 39（平台以下）")
bullet("重叠：目标格已有方块")
para("不做滑落补偿、不做重心/坍塌判定——早期实现过逐层受力分析与结构坍塌，"
     "但惩罚过重且和“消行下移”的循环冲突，最终停用（代码保留）。", space_before=2)

h("4.2 方块生成：7-bag + 饥饿加权", 2)
para("纯随机会出现“等了二十几次都没有长条，最后被高度限制憋死”的非策略性失败。"
     "因此对形状使用俄罗斯方块的标准做法 7-bag：")
para("把 7 种形状洗牌成队列依次发放，发完再洗 → 每 7 次必定把每种形状各发一遍。",
     bold=True)
para("对塔的类型则使用“饥饿加权”（越久没出越容易出），因为类型是可替代的，"
     "不需要硬保证：权重 = 1 + 0.7 × 缺席次数^1.5（封顶 30）。", space_before=2)
para("实测 210 次抽取：7 种形状各出现 29~31 次，长条最长缺席 12 次；"
     "140 次类型抽取：7 种类型最长缺席 18 次。")

h("4.3 消行与核心吸收", 2)
para("平台宽度的 13 列全部填满即消行：该行方块消失，塔被吸进核心继续开火，上方整体下移。")
para("性能上有一个关键处理：核心塔按「类型 + 星级」合并成组，用 count 记录数量，"
     "开火时伤害 × count。这样即使消了几十行、吸了三百座塔，核心也只有不到 35 组，"
     "开火次数恒定。", space_before=2)

h("4.4 消行奖励：用 e 的定义式", 2)
para("累计消行 k 次后的全局伤害倍率：")
para("base = (1 + 0.30/k)^k    ← e 的定义式形状，收敛到 e^0.30 ≈ 1.35", bold=True)
para("total = base × (1 + 0.03k)   ← 再乘线性项，让后期仍在增长", bold=True)
table(["次数", "0", "1", "3", "5", "10", "20", "30", "40+"],
      [["倍率", "1.00", "1.34", "1.45", "1.54", "1.75", "2.15", "2.56", "3.00"]],
      widths=[2.2, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.5, 1.6])
para("e 式部分保证“第一次消行最爽、之后边际递减”，线性项负责“后期还在涨”，"
     "关卡模式封顶 3.0 倍，无尽模式不封顶（否则“无尽”没有意义）。")

h("4.5 Boss 等级系统", 2)
para("无尽模式每 10 波一个 Boss，等级 = 波次/10，上限 Lv.10：")
table(["等级", "召唤间隔", "每批数量", "砸地倍率", "护甲", "狂暴阈值"],
      [["Lv.1", "4.5s", "3", "2.20×", "—", "50%"],
       ["Lv.5", "3.3s", "4", "2.68×", "5.8%", "64%"],
       ["Lv.10", "1.8s", "6", "3.28×", "35%", "81%"],
       ["Lv.10 之后", "不变", "不变", "不变", "不变", "不变"]],
      widths=[3.0, 2.6, 2.6, 2.6, 2.0, 2.6])
para("关键设计：**能力 10 级封顶，但血量与伤害不封顶**。"
     "否则 Lv.10 之后玩家可以永远打下去，“无尽模式”就真的没有终点了。"
     "实测第 100 波 Lv.10 Boss 血量 599,511，第 150 波 1,273,929——血量还在翻倍涨。",
     space_before=2)

h("4.6 相机", 2)
para("世界高 44 行，窗口只显示 22 行。塔越高，相机按 7 档等比缩放（1.00 → 0.50），"
     "只有塔顶越过阈值才切档，正在下落的方块不参与判定，避免放块时画面抖动。")

# ==================== 五、数值设计 ====================
h("五、数值设计", 1)
h("5.1 七种塔", 2)
table(["类型", "成本", "机制", "射程", "冷却", "伤害"],
      [["步枪", "55", "单体", "9", "0.70s", "5"],
       ["治疗", "50", "回核心 12 血", "—", "3.50s", "—"],
       ["冰冻", "65", "打 3 个，减速 45%", "8.5", "2.00s", "1"],
       ["投石", "70", "抛射，落点半径 2 格", "12", "2.20s", "20"],
       ["火焰", "75", "打 5 个并点燃", "5.5", "1.10s", "2"],
       ["电磁", "85", "链式 3 跳", "9.5", "1.60s", "10"],
       ["狙击", "90", "单体高伤", "15", "2.40s", "26"]],
      widths=[2.6, 1.8, 5.0, 1.8, 2.2, 1.6])

h("5.2 四种怪 + Boss", 2)
table(["类型", "特点", "血量", "伤害"],
      [["地面近战", "沿地面直线走，会被方块挡住", "40", "34"],
       ["飞行", "两侧半空飞入，无视方块", "28", "30"],
       ["远程", "停在 6 格外隔空射击", "34", "22"],
       ["装甲（第 9 波起）", "皮厚，对低阶塔减伤", "95", "50"],
       ["Boss", "2 格宽，召唤 / 砸地 / 狂暴", "620", "110"]],
      widths=[3.6, 8.4, 2.4, 2.4])

h("5.3 波次曲线", 2)
table(["项目", "关卡模式", "无尽模式"],
      [["每波数量", "12 + 5n", "min(12 + 5n, 120)"],
       ["血量倍率", "1 + 0.32n + 0.08n²", "1 + 0.34n + 0.016n²"],
       ["怪物伤害", "恒定", "1 + 0.045n 倍"],
       ["限时 / 间隔", "45 秒 / 8 秒", "同左"]],
      widths=[3.6, 5.6, 5.6])
para("血量实测：关卡模式第 10 波 10.4×、第 20 波 36.0×；无尽模式第 100 波 191.5×。"
     "两条曲线刻意分开——无尽模式不能照关卡模式涨，否则玩家早期就被劝退。")

# ==================== 六、性能优化 ====================
h("六、性能优化", 1)
para("加入“每波上百只怪”的割草感之后，必须先解决帧率问题。压测（假想最坏情况："
     "怪打不死全堆在场上）暴露出的瓶颈其实不在怪身上：")
table(["瓶颈", "原因", "解决", "收益"],
      [["世界缩放", "每帧对整张世界图做 smoothscale", "改用最近邻 scale", "省约 2.5ms，且像素更锐利"],
       ["方块顶部的星级牌子", "上百个方块每帧重渲染文字", "按星级缓存 Surface", "消除最贵的文本渲染"],
       ["小人精灵", "每块每帧重新合成", "按（类型,朝向,旋转）缓存", "同类共用一张图"],
       ["核心塔光效", "几百座塔同时开火", "按类型+星级合并成组", "开火次数恒定"]],
      widths=[3.4, 4.6, 4.0, 3.6])
para("优化后实测：120 只怪 + 160 座塔 = 7.8ms/帧；220 只怪 = 11.9ms/帧（60FPS 预算 16.6ms）。",
     space_before=2)

# ==================== 七、音效与音乐 ====================
h("七、音效与音乐", 1)
h("7.1 程序合成音效", 2)
para("项目没有任何音频文件。19 个音效全部在启动时用波形合成（约 0.1 秒）：")
para("脉冲波（可变占空比）+ 快速琶音 + 采样保持降频（bitcrush）+ 指数包络", bold=True)
para("典型例子：")
bullet("步枪：噪声尖头 + 1500→620Hz 极快下滑（“pew”）")
bullet("火焰：慢起慢落的噪声 + 14 粒随机噼啪（真正的燃烧质感）")
bullet("消行：下行水晶级进 + 尾部亮和弦（和升级的上行琶音形成方向对比）")
para("攻击音效单独压到 55% 音量，避免多塔齐射时盖住 UI 反馈。", space_before=2)

h("7.2 背景音乐", 2)
para("曲库放在 music_user/，共 5 首；关卡模式循环主曲，无尽模式五首随机轮播，"
     "每轮各放一遍不重复（洗牌算法保证，且新一轮首曲不与上一轮末曲相同）。")

# ==================== 八、测试与验证 ====================
h("八、测试与验证", 1)
para("项目从一开始就配了自动化测试，每次改动先跑自检。")
table(["测试", "内容", "规模"],
      [["smoke_test.py", "规则 / 渲染 / 输入 / 战斗 / 投石 / 控制", "39 项"],
       ["endless_test.py", "无尽曲线、核心塔合并、无通关、计分", "9 项"],
       ["boss_level_test.py", "Boss 等级能力封顶、血量不封顶", "6 项"],
       ["bag_test.py", "7-bag 分布与最大缺席", "5 项"],
       ["upgrade_test.py", "升级公式各种组合", "7 项"],
       ["mode_score_test.py", "模式难度隔离、最高分分离", "7 项"],
       ["stress_test.py", "同屏怪物数量 vs 帧时间", "压测"],
       ["balance_bot.py", "机器人试玩，看数值难度", "回归"]],
      widths=[4.2, 9.0, 2.6])
para("其中 soak_test.py（长时间模拟）曾帮我抓到一个只在“波次超时”时触发的闪退，"
     "说明自动化测试对这类概率性 bug 很有效。", space_before=2)

# ==================== 九、设计演进 ====================
h("九、设计演进与取舍", 1)
para("这个作品的很多设计是被否掉之后才成型的。")
table(["机制", "现状", "原因"],
      [["逐层受力分析 / 结构坍塌", "停用（代码保留）", "惩罚太重，和“消行+下移”的循环冲突"],
       ["整体重心判定", "停用（代码保留）", "每次落子都在改变结构，玩起来太累"],
       ["右键拆除方块", "移除", "消行已经承担了“腾地方”的职责"],
       ["击杀掉金币", "移除", "金币溢出，游戏退化成“只堆方块不思考”"],
       ["关卡模式计分", "移除", "关卡只看通没通关，分数留给无尽模式"],
       ["真刚体物理（pymunk）", "放弃", "稳定性是概率性的，玩家学不会规则"]],
      widths=[4.6, 4.0, 7.0])
para("最后一个值得单独说：早期用 pymunk 做过真刚体版本，方块能滚动、堆叠、连锁倒塌。"
     "但物理世界里“稳定”是概率性的——同样的操作有时站住有时塌，玩家学不会规则；"
     "塔的形状由物理决定，塔防需要的“位置策略”也就消失了。"
     "最终改成格子化的离散模拟：规则确定、可预测、可复盘。", space_before=2)

# ==================== 十、运行说明 ====================
h("十、运行说明", 1)
para("双击 启动游戏.bat：首次会自动建虚拟环境并安装依赖，之后直接启动。")
para("操作：1/2/3 购买；←→ 移动；↑ 旋转；↓ 加速；空格落底；ESC 暂停。"
     "标题页 ←→ 选难度、↑↓ 选模式。F1 静音、F2 切换音频设备，- / = 与 [ / ] 调音量。")
figure("shot_44_endless_hud.png", "图 2  无尽模式界面（左：金币/波次/分数/消行倍率）")

doc.add_paragraph()
para("附：完整规则见《规则说明书.md》，操作与排错见《使用说明.md》，"
     "演示视频见《运行视频.mp4》。", size=9.5)

out_path = os.path.join(ROOT, "设计文档.docx")
doc.save(out_path)
print("写出", out_path, os.path.getsize(out_path) // 1024, "KB")
