"""程序化音效（chiptune 风格）：不依赖任何外部音频文件。

全部用 8-bit 音色的手段合成：
  · 脉冲波（可变占空比）+ 方波 + 噪声
  · 快速琶音（NES 常见的风格）
  · 采样保持降频（bitcrush 的"颗粒感"）
  · 极短的指数衰减包络

没有 numpy 也能用 —— 直接拼 16 位立体声 PCM 交给 pygame.mixer.Sound。
所有音效在启动时一次性合成好，运行时只是 play()。
"""
import array
import io
import math
import os
import random

import pygame

SR = 44100
CRUSH = 3                    # 采样保持倍数（越大越"糙"）
ATTACK_GAIN = 0.55           # 攻击音效的整体音量（嫌吵/嫌轻都只改这一个）
_ready = False
_muted = False
_device = None
_sounds = {}
_last_play = {}
_sfx_volume = 1.0
_MIN_GAP = {                 # 同一个音效的最小触发间隔（秒），防止爆音
    "hurt": 0.12,
    "place": 0.05,
    "buy": 0.05,
    # 攻击音效：塔一多就会同时开火，间隔必须够大
    "shot_rifle": 0.10,
    "shot_sniper": 0.22,
    "shot_flamer": 0.16,
    "shot_frost": 0.18,
    "shot_tesla": 0.16,
    "shot_catapult": 0.18,
    "shot_heal": 0.55,
    "shot_catapult_hit": 0.16,
}

_rnd = random.Random(7)


# ----------------------------------------------------------------------
# 合成工具（chiptune）
# ----------------------------------------------------------------------
def _pcm(mono):
    """mono: [-1,1] 的浮点采样 → 16 位立体声字节串（带降频颗粒感）。"""
    buf = array.array("h")
    held = 0.0
    for i, s in enumerate(mono):
        if i % CRUSH == 0:                 # 采样保持：制造 8-bit 的糙感
            held = s
        v = int(max(-1.0, min(1.0, held)) * 28000)
        buf.append(v)
        buf.append(v)
    return buf.tobytes()


def _pulse(freq, dur, amp=0.5, duty=0.5, attack=0.004, release=0.35):
    """脉冲波（占空比 0.5 = 方波，0.125 = 更"薄"的 NES 音色）。"""
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        ph += freq / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        t = i / SR
        a = min(1.0, t / attack) if attack > 0 else 1.0
        r = math.exp(-t / max(0.005, release * dur))
        out.append(v * amp * a * r)
    return out


def _noise(dur, amp=0.4, release=0.12):
    n = int(SR * dur)
    out = []
    held = 0.0
    for i in range(n):
        if i % 3 == 0:
            held = _rnd.uniform(-1, 1)
        t = i / SR
        out.append(held * amp * math.exp(-t / max(0.005, release * dur)))
    return out


def _arp(freqs, step=0.045, amp=0.30, duty=0.5, release=0.4, tail=0.10):
    """快速琶音：一串短音接一个稍长的尾音。"""
    out = []
    for i, f in enumerate(freqs):
        last = i == len(freqs) - 1
        out.extend(_pulse(f, step + (tail if last else 0.0), amp, duty,
                          release=(release if last else 0.25)))
    return out


def _slide(f0, f1, dur, amp=0.4, duty=0.5, release=0.5, steps=True):
    """扫频（音高连续或阶梯下落）。"""
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        u = i / n
        f = f0 + (f1 - f0) * u
        if steps:
            f = round(f / 20.0) * 20.0      # 阶梯量化，更有芯片味
        ph += f / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        t = i / SR
        out.append(v * amp * math.exp(-t / max(0.005, release * dur)))
    return out


def _siren(f_lo, f_hi, dur, lfo_hz=1.1, amp=0.20, duty=0.5,
           attack=0.06, release=0.30):
    """警笛：三角波 LFO 让音高在两个频率之间来回摆，拉得长、有压迫感。"""
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        tri = 2.0 * abs(2.0 * ((lfo_hz * t) % 1.0) - 1.0) - 1.0   # -1..1
        u = 0.5 + 0.5 * tri
        f = f_lo + (f_hi - f_lo) * u
        ph += f / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        env = min(1.0, t / attack) * min(1.0, max(0.0, (dur - t)) / release)
        out.append(v * amp * env)
    return out


def _crackle(dur, count=12, amp=0.10):
    """随机散布的极短噪声颗粒——火焰的"噼啪"就是靠这个。"""
    n = int(SR * dur)
    out = [0.0] * n
    for _ in range(count):
        pos = _rnd.randrange(0, max(1, n - 160))
        ln = _rnd.randint(50, 150)              # 1~3.4ms
        a = amp * _rnd.uniform(0.35, 1.0)
        for k in range(ln):
            if pos + k < n:
                out[pos + k] += _rnd.uniform(-1, 1) * a * (1.0 - k / ln)
    return out


def _swell(freq, dur, amp=0.10, duty=0.5):
    """低频"渐强再渐弱"的垫底音，用来给警报加重量。"""
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        t = i / SR
        u = t / dur
        env = math.sin(math.pi * u) ** 1.5
        ph += freq / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        out.append(v * amp * env)
    return out


def _boing(f0, f1, dur, amp=0.30, duty=0.5, vib_hz=26.0, vib_depth=0.18,
           release=0.45):
    """弹射音：指数上升的滑音 + 颤音，听起来像弹簧/弩臂弹开。"""
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        u = i / n
        f = f0 * (f1 / f0) ** u
        f *= 1.0 + vib_depth * math.sin(2 * math.pi * vib_hz * (i / SR))
        ph += f / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        t = i / SR
        out.append(v * amp * math.exp(-t / max(0.005, release * dur)))
    return out


def _glass(freqs, step=0.035, amp=0.12, duty=0.125, tail=0.16, vib=0.02):
    """玻璃/冰晶音：高频细占空比脉冲串，带轻微颤音，尾音长。"""
    out = []
    for i, f in enumerate(freqs):
        last = i == len(freqs) - 1
        dur = step + (tail if last else 0.0)
        n = int(SR * dur)
        ph = 0.0
        for k in range(n):
            t = k / SR
            ff = f * (1.0 + vib * math.sin(2 * math.pi * 7.0 * t))
            ph += ff / SR
            if ph >= 1.0:
                ph -= 1.0
            v = 1.0 if ph < duty else -1.0
            env = math.exp(-t / max(0.004, (0.35 * dur) if last else 0.30 * dur))
            out.append(v * amp * env)
    return out


def _whoosh(dur=0.22, amp=0.16, am_hz=28.0, bright=0.5):
    """风声/火舌：慢起慢落的噪声 + 幅度调制。"""
    n = int(SR * dur)
    out = []
    held = 0.0
    for i in range(n):
        if i % max(1, int(3 - bright * 2)) == 0:
            held = _rnd.uniform(-1, 1)
        t = i / SR
        am = 0.62 + 0.38 * math.sin(2 * math.pi * am_hz * t)
        env = math.sin(math.pi * min(1.0, t / dur)) ** 0.7
        out.append(held * amp * am * env)
    return out


def _gain(track, g):
    """整体缩放音量（用来把太轻的音效拉到能听清）。"""
    return [v * g for v in track]


def _mix(*tracks):
    n = max(len(t) for t in tracks)
    out = [0.0] * n
    for t in tracks:
        for i, v in enumerate(t):
            out[i] += v
    return out


def _seq(*tracks):
    out = []
    for t in tracks:
        out.extend(t)
    return out


# ----------------------------------------------------------------------
# 音色表（全部 chiptune 风格，短促）
# ----------------------------------------------------------------------
def _build():
    s = {}
    # 购买：两声上行 blip
    # 购买：高位单点"叮" + 金属噪声尖头（收银机感），不写成琶音
    s["buy"] = _mix(
        _noise(0.02, 0.10, release=0.04),
        _pulse(1790, 0.09, 0.22, 0.125, attack=0.003, release=0.45))
    # 落位：低频方波砸地 + 短噪声
    s["place"] = _mix(_slide(240, 96, 0.10, 0.42, 0.5, release=0.30),
                      _noise(0.045, 0.10))
    # 合体：经典上行琶音
    # 合体：明亮的上行琶音（四个音，最快的那种"叮叮叮叮"）
    s["merge"] = _arp([1046, 1318, 1568, 2093], step=0.030, amp=0.26,
                      duty=0.25, tail=0.16)
    # 消行：水晶坠落——下行级进 + 尾部一个亮和弦（和合体的"上行"正好相反）
    _cascade = []
    for _f in (2093, 1760, 1568, 1318):
        _cascade.extend(_pulse(_f, 0.030, 0.16, 0.125, release=0.30))
    _cascade.extend(_mix(_pulse(1046, 0.22, 0.16, 0.25, release=0.60),
                         _pulse(1568, 0.22, 0.11, 0.125, release=0.60)))
    s["clear"] = _mix(_cascade, _noise(0.09, 0.09, release=0.10))

    # 核心被咬：闷响
    s["hurt"] = _mix(_slide(180, 90, 0.09, 0.40, 0.5, release=0.25),
                     _noise(0.05, 0.10))
    # 开波：两声短提示
    # 开波：低音区两声"咚咚"（全组最低的音区，一听就知道是开波）
    s["wave"] = _seq(_pulse(165, 0.13, 0.26, 0.5, attack=0.006, release=0.5),
                     _pulse(220, 0.20, 0.26, 0.5, attack=0.006, release=0.5))
    # 本波清空：上行小琶音
    # 本波清空：先"唰"一下噪声，再落一记高音铃（不是琶音）
    s["clearwave"] = _mix(
        _noise(0.09, 0.10, release=0.08),
        _pulse(2093, 0.26, 0.16, 0.125, attack=0.004, release=0.7))
    # Boss 预警：急促双音警报（嘀嘟嘀嘟…）+ 低频渐强垫底，参考雷霆战机的压迫感
    _alarm = []
    for i in range(18):                    # 18 声，每声 85ms，共约 1.5 秒
        f = 880 if i % 2 == 0 else 660
        _alarm.extend(_pulse(f, 0.085, 0.13, 0.25, attack=0.004, release=0.30))
    s["warn"] = _mix(_alarm, _swell(92, 1.53, 0.09))

    # 暴走：三音下行的"警示动机"（原来是下沉怒吼，猛地一听太吓人，改成温和版）
    s["enrage"] = _arp([659, 554, 440], step=0.085, amp=0.20, duty=0.5, tail=0.28)

    # 胜利：低音号角（三短一长 + 结尾和弦），节奏和音区都和治疗/合体拉开
    s["win"] = _seq(
        _pulse(262, 0.09, 0.28, 0.5, release=0.3),
        _pulse(330, 0.09, 0.28, 0.5, release=0.3),
        _pulse(392, 0.09, 0.28, 0.5, release=0.3),
        _mix(_pulse(523, 0.55, 0.24, 0.5, attack=0.01, release=0.6),
             _pulse(659, 0.55, 0.18, 0.5, attack=0.01, release=0.6),
             _pulse(784, 0.55, 0.12, 0.25, attack=0.01, release=0.6)))

    # ---- 七种塔的攻击音（借鉴"一个音 = 一个明确的拟声形象"） ----
    # 步枪：短促的 "pyew" —— 噪声尖头 + 2000→520Hz 极快下滑
    s["shot_rifle"] = _mix(
        _noise(0.025, 0.15, release=0.05),
        _boing(2000, 520, 0.07, 0.16, 0.25, vib_hz=40, vib_depth=0.06, release=0.3))
    # 狙击：金属撞针 + 沉长的 "k-chow"
    s["shot_sniper"] = _mix(
        _noise(0.04, 0.18, release=0.07),
        _boing(760, 90, 0.20, 0.19, 0.5, vib_hz=14, vib_depth=0.05, release=0.55),
        _glass([1760, 1318], step=0.02, amp=0.06, tail=0.03))
    # 火焰：喷火的"轰"+ 湍流起伏 + 噼啪颗粒
    s["shot_flamer"] = _gain(_mix(
        _whoosh(0.30, 0.135, am_hz=14, bright=0.45),   # 主噪声（中频、带起伏）
        _swell(85, 0.30, 0.065),                        # 低频轰鸣（重量感）
        _crackle(0.30, 14, 0.11)),                      # 噼啪
        2.2)

    # 冰冻：冰面崩裂（"咔嚓"）+ 两下极短的冰碴 + 寒气扩散
    _bits = []
    _bits.extend(_pulse(2637, 0.022, 0.10, 0.125, attack=0.001, release=0.15))
    _bits.extend([0.0] * int(SR * 0.025))
    _bits.extend(_pulse(2217, 0.018, 0.08, 0.125, attack=0.001, release=0.15))
    s["shot_frost"] = _gain(_mix(
        _noise(0.040, 0.16, release=0.05),          # 冰裂的"咔"
        _bits,                                       # 两粒冰碴
        _whoosh(0.16, 0.055, am_hz=36, bright=0.85)),  # 寒气扩散
        3.8)

    # 电磁：交替高频脉冲（电流嗡鸣）+ 噼啪噪声
    _tesla = []
    for i in range(9):
        f = 1400 + ((i * 5) % 7) * 210 - (120 if i % 2 else 0)
        _tesla.extend(_pulse(f, 0.012, 0.12, 0.125, release=0.2))
    s["shot_tesla"] = _gain(_mix(_tesla, _noise(0.11, 0.09, release=0.10)), 3.2)
    # 投石：弩臂弹开的 "boing"（明显和"放置"的闷响区分）
    s["shot_catapult"] = _mix(
        _boing(240, 1100, 0.16, 0.18, 0.5, vib_hz=34, vib_depth=0.22, release=0.55),
        _noise(0.03, 0.08, release=0.05))
    # 投石落地：撞击爆裂 + 碎石滚落（噪声为主，和"落位"的干净闷响完全不同）
    s["shot_catapult_hit"] = _gain(_mix(
        _noise(0.045, 0.20, release=0.05),                       # 爆裂
        _pulse(155, 0.09, 0.110, 0.5, attack=0.002, release=0.22),  # 低频冲击
        _whoosh(0.26, 0.085, am_hz=62, bright=0.95)), 3.0)       # 碎石哗啦

    # 治疗：柔和的高音小铃铛（很轻）
    s["shot_heal"] = _gain(_glass([1568, 2093, 2637], step=0.04, amp=0.075, tail=0.14), 2.4)

    # 失败：下行三音
    s["lose"] = _arp([440, 349, 262, 196], step=0.10, amp=0.30, duty=0.5, tail=0.40)
    # 攻击音效统一压低：塔一多会同时开火，整体音量必须比 UI 音效低
    for _k in list(s):
        if _k.startswith("shot_"):
            s[_k] = [v * ATTACK_GAIN for v in s[_k]]
    return {k: pygame.mixer.Sound(buffer=_pcm(v)) for k, v in s.items()}


# ----------------------------------------------------------------------
# 对外接口
# ----------------------------------------------------------------------
CONFIG_FILE = "audio_device.cfg"


def saved_device():
    """读取上次选中的设备名（没有就返回 None）。"""
    try:
        with io.open(CONFIG_FILE, encoding="utf-8") as f:
            name = f.read().strip()
        return name or None
    except Exception:
        return None


def save_device(name):
    """记住设备名；空字符串表示"系统默认"。"""
    try:
        with io.open(CONFIG_FILE, "w", encoding="utf-8") as f:
            f.write(name or "")
    except Exception:
        pass


def _silenced():
    """无头/测试环境：驱动是 dummy，或者显式设置了 TOWER_MUTE，就别出声。"""
    if os.environ.get("TOWER_MUTE") == "1":
        return True
    return os.environ.get("SDL_AUDIODRIVER", "").lower() == "dummy"


def list_devices():
    """列出可用的播放设备名。"""
    try:
        from pygame._sdl2 import audio as _a
        return list(_a.get_audio_device_names(False))
    except Exception:
        return []


def init(devicename=None):
    """初始化混音器并合成音效。失败（无音频设备）时静默降级。

    devicename 为空则用系统默认输出设备；也可以指定具体设备名。
    """
    global _ready, _sounds, _device
    if _ready:
        return True
    if _silenced():
        # 测试环境：完全不碰 mixer，保证不会在别人的耳机里突然响起来
        _ready = False
        return False
    try:
        if devicename:
            pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512,
                              devicename=devicename)
            _device = devicename
        else:
            pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
            _device = "(default)"
        pygame.mixer.set_num_channels(16)
        _sounds = _build()
        for _snd in _sounds.values():
            try:
                _snd.set_volume(_sfx_volume)
            except Exception:
                pass
        _ready = True
    except Exception:
        _ready = False
    return _ready


def reinit(devicename=None):
    """换一个输出设备重新初始化混音器（运行时切换用）。"""
    global _ready, _sounds
    try:
        pygame.mixer.quit()
    except Exception:
        pass
    _ready = False
    _sounds = {}
    _last_play.clear()
    return init(devicename)


def set_volume(v):
    """设置音效整体音量（0~1）。"""
    global _sfx_volume
    _sfx_volume = max(0.0, min(1.0, float(v)))
    for snd in _sounds.values():
        try:
            snd.set_volume(_sfx_volume)
        except Exception:
            pass


def volume():
    return _sfx_volume


def toggle_mute():
    global _muted
    _muted = not _muted
    return _muted


def is_muted():
    return _muted


def play(name):
    if not _ready or _muted:
        return
    snd = _sounds.get(name)
    if snd is None:
        return
    now = pygame.time.get_ticks() / 1000.0
    gap = _MIN_GAP.get(name, 0.03)
    if now - _last_play.get(name, -999) < gap:
        return
    _last_play[name] = now
    try:
        snd.play()
    except Exception:
        pass
