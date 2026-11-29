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
import math
import random

import pygame

SR = 44100
CRUSH = 3                    # 采样保持倍数（越大越"糙"）
_ready = False
_muted = False
_sounds = {}
_last_play = {}
_MIN_GAP = {                 # 同一个音效的最小触发间隔（秒），防止爆音
    "hurt": 0.12,
    "place": 0.05,
    "buy": 0.05,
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
    s["buy"] = _arp([1175, 1568], step=0.035, amp=0.26, duty=0.25, tail=0.03)
    # 落位：低频方波砸地 + 短噪声
    s["place"] = _mix(_slide(240, 96, 0.10, 0.42, 0.5, release=0.30),
                      _noise(0.045, 0.10))
    # 合体：经典上行琶音
    s["merge"] = _arp([784, 988, 1175, 1568], step=0.038, amp=0.30, duty=0.5, tail=0.12)
    # 消行：快速上行琶音 + 噪声"闪"一下
    s["clear"] = _mix(_arp([523, 659, 784, 1046, 1318, 1568], step=0.032,
                           amp=0.26, duty=0.25, tail=0.14),
                      _noise(0.10, 0.10))
    # 核心被咬：闷响
    s["hurt"] = _mix(_slide(180, 90, 0.09, 0.40, 0.5, release=0.25),
                     _noise(0.05, 0.10))
    # 开波：两声短提示
    s["wave"] = _arp([659, 880], step=0.05, amp=0.26, duty=0.5, tail=0.08)
    # 本波清空：上行小琶音
    s["clearwave"] = _arp([880, 1175, 1568], step=0.04, amp=0.26, duty=0.25, tail=0.12)
    # Boss 预警：方波警笛（低-高-低）
    s["warn"] = _seq(_pulse(494, 0.16, 0.30, 0.5, release=0.15),
                     _pulse(740, 0.16, 0.30, 0.5, release=0.15),
                     _pulse(494, 0.26, 0.30, 0.5, release=0.5))
    # 暴走：阶梯下沉 + 噪声（比 Boss 预警更急促）
    s["enrage"] = _mix(_slide(880, 165, 0.42, 0.34, 0.25, release=0.6),
                       _noise(0.30, 0.10))
    # 胜利：四音号角
    s["win"] = _arp([523, 659, 784, 1046, 1318], step=0.075, amp=0.30,
                    duty=0.5, tail=0.34)
    # 失败：下行三音
    s["lose"] = _arp([440, 349, 262, 196], step=0.10, amp=0.30, duty=0.5, tail=0.40)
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
