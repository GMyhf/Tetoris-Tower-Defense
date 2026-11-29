"""程序化音效：不依赖任何外部音频文件，全部用波形合成。

没有 numpy 也能用 —— 直接拼 16 位立体声 PCM 交给 pygame.mixer.Sound。
所有音效在启动时一次性合成好，运行时只是 play()。
"""
import array
import math

import pygame

SR = 44100
_ready = False
_muted = False
_sounds = {}
_last_play = {}
_MIN_GAP = {          # 同一个音效的最小触发间隔（秒），防止爆音
    "hurt": 0.12,
    "place": 0.05,
    "buy": 0.05,
}


# ----------------------------------------------------------------------
# 合成工具
# ----------------------------------------------------------------------
def _pcm(mono):
    """mono: [-1,1] 的浮点采样 → 16 位立体声字节串。"""
    buf = array.array("h")
    for s in mono:
        v = int(max(-1.0, min(1.0, s)) * 30000)
        buf.append(v)
        buf.append(v)
    return buf.tobytes()


def _env(i, n, attack=0.02, release=0.6):
    """简单的包络：快速起音 + 指数衰减。"""
    t = i / SR
    dur = n / SR
    a = min(1.0, t / attack) if attack > 0 else 1.0
    r = math.exp(-t / max(0.01, release * dur))
    return a * r


def _tone(freq, dur, amp=0.5, kind="sine", attack=0.01, release=0.5):
    n = int(SR * dur)
    out = []
    for i in range(n):
        t = i / SR
        ph = 2 * math.pi * freq * t
        if kind == "square":
            v = 1.0 if math.sin(ph) >= 0 else -1.0
        elif kind == "saw":
            v = 2.0 * ((freq * t) % 1.0) - 1.0
        elif kind == "triangle":
            v = 2.0 * abs(2.0 * ((freq * t) % 1.0) - 1.0) - 1.0
        else:
            v = math.sin(ph)
        out.append(v * amp * _env(i, n, attack, release))
    return out


def _noise(dur, amp=0.4, release=0.15):
    import random
    rnd = random.Random(7)
    n = int(SR * dur)
    return [(rnd.uniform(-1, 1)) * amp * _env(i, n, 0.002, release) for i in range(n)]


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


def _sweep(f0, f1, dur, amp=0.4, kind="sine", release=0.5):
    n = int(SR * dur)
    out = []
    ph = 0.0
    for i in range(n):
        u = i / n
        f = f0 + (f1 - f0) * u
        ph += 2 * math.pi * f / SR
        v = math.sin(ph) if kind == "sine" else (1.0 if math.sin(ph) >= 0 else -1.0)
        out.append(v * amp * _env(i, n, 0.01, release))
    return out


# ----------------------------------------------------------------------
# 音色表
# ----------------------------------------------------------------------
def _build():
    s = {}
    # 购买：短促的点击
    s["buy"] = _mix(_tone(1250, 0.06, 0.28, "square", release=0.25))
    # 落位：低频闷响 + 一点噪声
    s["place"] = _mix(_tone(120, 0.14, 0.5, "sine", release=0.35),
                      _noise(0.06, 0.10))
    # 合体：上行三音
    s["merge"] = _seq(_tone(660, 0.07, 0.32), _tone(880, 0.07, 0.32),
                      _tone(1174, 0.16, 0.34, release=0.8))
    # 消行：明亮上扫
    s["clear"] = _mix(_sweep(420, 1500, 0.34, 0.34, release=0.7),
                      _seq(_tone(1046, 0.05, 0.2), _tone(1568, 0.3, 0.22, release=0.9)))
    # 核心被咬：闷一声
    s["hurt"] = _mix(_tone(150, 0.12, 0.42, "saw", release=0.3),
                     _noise(0.08, 0.12))
    # 开波：两声提示
    s["wave"] = _seq(_tone(523, 0.09, 0.26, "triangle"),
                     _tone(784, 0.14, 0.26, "triangle", release=0.6))
    # 本波清空
    s["clearwave"] = _seq(_tone(784, 0.07, 0.24), _tone(1046, 0.16, 0.24, release=0.7))
    # Boss 预警：两声警笛
    s["warn"] = _seq(_tone(440, 0.22, 0.34, "square", release=0.2),
                     _tone(660, 0.22, 0.34, "square", release=0.2),
                     _tone(440, 0.30, 0.34, "square", release=0.5))
    # 暴走：下沉的怒吼
    s["enrage"] = _mix(_sweep(330, 110, 0.7, 0.4, "saw", release=0.8),
                       _noise(0.5, 0.12))
    # 胜利 / 失败
    s["win"] = _seq(_tone(523, 0.10, 0.3), _tone(659, 0.10, 0.3),
                    _tone(784, 0.10, 0.3), _tone(1046, 0.42, 0.34, release=1.0))
    s["lose"] = _seq(_tone(392, 0.16, 0.32, "saw"), _tone(294, 0.16, 0.32, "saw"),
                     _tone(196, 0.6, 0.34, "saw", release=1.0))
    return {k: pygame.mixer.Sound(buffer=_pcm(v)) for k, v in s.items()}


# ----------------------------------------------------------------------
# 对外接口
# ----------------------------------------------------------------------
def init():
    """初始化混音器并合成音效。失败（无音频设备）时静默降级。"""
    global _ready, _sounds
    if _ready:
        return True
    try:
        pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
        pygame.mixer.set_num_channels(16)
        _sounds = _build()
        _ready = True
    except Exception:
        _ready = False
    return _ready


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
