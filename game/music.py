"""背景音乐：两首程序合成的芯片曲（战斗 / Boss）。

编曲依据是对 antiPLUR - Runengon 的扒带分析：
  · 原曲 160 BPM → 这里降到 **140 BPM**
  · 调性 **D 小调**，和弦循环 **Dm – Bb – C – F**
  · 原曲后段的加速段 → 做成 **168 BPM 的 Boss 变奏**

四轨：主旋律（25% 脉冲）/ 琶音（12.5% 脉冲）/ 贝斯（50% 方波）/ 鼓组（噪声）。
"""
import array
import math
import os
import threading

import pygame

SR = 44100
MUSIC_VOLUME = 0.42
# 如果这两个文件存在，就用它们当背景音乐（降速不变调的成品）；
# 不存在就退回程序合成的芯片曲。
# 第一遍播放的版本（带缓慢加速的前奏）
FILE_FIRST = {
    "battle": os.path.join("music_user", "bgm_battle.wav"),
    "boss": os.path.join("music_user", "bgm_boss.wav"),
}
# 之后一直循环的版本（去掉前奏，衔接更顺）
FILE_LOOP = {
    "battle": os.path.join("music_user", "bgm_battle_2.wav"),
    "boss": os.path.join("music_user", "bgm_boss.wav"),
}
TAIL = 0.30

_SEMI = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7,
         "G#": 8, "A": 9, "A#": 10, "B": 11}


def midi(name):
    """音名 → MIDI 号，例如 'A#4' → 70。"""
    return _SEMI[name[:-1]] + (int(name[-1]) + 1) * 12


def freq(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


# ----------------------------------------------------------------------
# 乐谱（每小节 8 个八分音符；None 表示延音/休止）
# ----------------------------------------------------------------------
# 和弦循环：Dm | Bb | C | F
BATTLE = {
    "bpm": 140,
    "balance": [
        # 前 4 小节：主题陈述
        ["D5", "F5", "A5", "D6", "C6", "A5", "F5", "E5"],
        ["D5", "F5", "A5", "F5", "D5", "C5", "A4", "D5"],
        ["C5", "E5", "G5", "C6", "A#5", "G5", "E5", "C5"],
        ["A4", "C5", "F5", "A5", "G5", "F5", "C5", "A4"],
        # 5-8：发展
        ["D5", "F5", "A5", "D6", "F6", "D6", "A5", "F5"],
        ["D5", "F5", "A5", "F5", "D5", "A4", "F4", "D4"],
        ["C5", "E5", "G5", "C6", "E6", "C6", "G5", "E5"],
        ["A4", "C5", "F5", "A5", "C6", "A5", "F5", "C5"],
        # 9-12：变奏（八度上翻）
        ["D6", "F6", "A6", "D6", "C6", "A5", "F5", "D5"],
        ["A#4", "D5", "F5", "A#5", "A5", "F5", "D5", "A#4"],
        ["C6", "G5", "E5", "G5", "C6", "E6", "G6", "E6"],
        ["F6", "A5", "C6", "F6", "E6", "C6", "A5", "F5"],
        # 13-16：收束回到主和弦
        ["D5", "F5", "A5", "D6", "A5", "F5", "D5", "A4"],
        ["D5", "A4", "F4", "A4", "D5", "F5", "A5", "D5"],
        ["C5", "E5", "G5", "C6", "G5", "E5", "C5", "E5"],
        ["D5", "F5", "A5", "F5", "D5", "F5", "A5", "D6"],
    ],
    "bass": [
        ["D2", "D3", "D2", "D3"], ["A#1", "A#2", "A#1", "A#2"],
        ["C2", "C3", "C2", "C3"], ["F2", "F2", "C2", "F2"],
        ["D2", "D3", "D2", "D3"], ["A#1", "A#2", "A#1", "A#2"],
        ["C2", "C3", "C2", "C3"], ["F2", "F2", "C2", "F2"],
        ["D2", "D3", "D2", "D3"], ["A#1", "A#2", "A#1", "A#2"],
        ["C2", "C3", "C2", "C3"], ["F2", "F2", "C2", "F2"],
        ["D2", "D3", "D2", "D3"], ["A#1", "A#2", "A#1", "A#2"],
        ["C2", "C3", "C2", "C3"], ["F2", "C2", "F2", "A#1"],
    ],
    "arp": [
        ["D4", "F4", "A4", "F4"], ["A#3", "D4", "F4", "D4"],
        ["C4", "E4", "G4", "E4"], ["F3", "A3", "C4", "A3"],
    ],
}

# Boss：同样的和弦循环，提速到 168，旋律更高更密
BOSS = {
    "bpm": 168,
    "balance": [
        ["D6", "D6", "A5", "D6", "F6", "E6", "D6", "A5"],
        ["A#5", "A#5", "F5", "A#5", "D6", "C6", "A#5", "F5"],
        ["C6", "C6", "G5", "C6", "E6", "D6", "C6", "G5"],
        ["F5", "A5", "C6", "F6", "E6", "C6", "A5", "F5"],
        ["D6", "F6", "A6", "D6", "C6", "A5", "F5", "D5"],
        ["A#5", "D6", "F6", "D6", "A#5", "F5", "D5", "A#4"],
        ["C6", "E6", "G6", "E6", "C6", "G5", "E5", "C5"],
        ["F5", "C6", "A5", "F5", "A5", "C6", "F6", "A6"],
        # 后 8 小节：下行变奏，撑满一整个 Boss 战
        ["D6", "A5", "F5", "A5", "D6", "F6", "A6", "F6"],
        ["A#5", "F5", "D5", "F5", "A#5", "D6", "F6", "D6"],
        ["C6", "G5", "E5", "G5", "C6", "E6", "G6", "E6"],
        ["F5", "A5", "C6", "F6", "E6", "D6", "C6", "A5"],
        ["D6", "D6", "A5", "D6", "F6", "A6", "F6", "D6"],
        ["A#5", "A#5", "F5", "A#5", "D6", "F6", "D6", "A#5"],
        ["C6", "C6", "G5", "C6", "E6", "G6", "E6", "C6"],
        ["F6", "E6", "D6", "C6", "A5", "C6", "F6", "D6"],
    ],
    "bass": [
        ["D2"] * 4, ["A#1"] * 4, ["C2"] * 4, ["F2"] * 4,
        ["D2"] * 4, ["A#1"] * 4, ["C2"] * 4, ["F2"] * 4,
        ["D2"] * 4, ["A#1"] * 4, ["C2"] * 4, ["F2"] * 4,
        ["D2"] * 4, ["A#1"] * 4, ["C2"] * 4, ["F2"] * 4,
    ],
    "arp": [
        ["D4", "A4", "D5", "A4"], ["A#3", "F4", "A#4", "F4"],
        ["C4", "G4", "C5", "G4"], ["F3", "C4", "F4", "C4"],
    ],
}
BATTLE["bars"] = len(BATTLE["balance"])
BOSS["bars"] = len(BOSS["balance"])

_cache = {}


# ----------------------------------------------------------------------
# 合成
# ----------------------------------------------------------------------
def _voice(f, dur, amp, duty, attack=0.005, release=0.05, vib=0.0):
    key = (round(f, 2), round(dur, 4), amp, duty, attack, release, vib)
    got = _cache.get(key)
    if got is not None:
        return got
    n = int(SR * dur)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        ff = f * (1.0 + vib * math.sin(2 * math.pi * 5.5 * t))
        ph += ff / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        a = min(1.0, t / attack) if attack > 0 else 1.0
        r = min(1.0, (dur - t) / release) if release > 0 else 1.0
        out[i] = v * amp * a * max(0.0, r)
    _cache[key] = out
    return out


def _kick(amp=0.30):
    n = int(SR * 0.10)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 150.0 * math.exp(-t * 24.0) + 46.0
        ph += f / SR
        out[i] = math.sin(2 * math.pi * ph) * amp * math.exp(-t * 28.0)
    return out


def _snare(amp=0.15):
    n = int(SR * 0.12)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        ph += 195.0 / SR
        nz = ((i * 1103515245 + 12345) >> 16 & 0x7fff) / 16384.0 - 1.0
        out[i] = (nz + 0.35 * math.sin(2 * math.pi * ph)) * amp * math.exp(-t * 32.0)
    return out


def _hat(amp=0.05):
    n = int(SR * 0.03)
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        nz = ((i * 1103515245 + 12345) >> 16 & 0x7fff) / 16384.0 - 1.0
        out[i] = nz * amp * math.exp(-t * 140.0)
    return out


def _add(buf, start, wave):
    end = min(len(buf), start + len(wave))
    for i in range(start, end):
        buf[i] += wave[i - start]


def _render_track(spec):
    bpm = spec["bpm"]
    step = 60.0 / bpm / 4.0                       # 十六分音符
    bars = spec["bars"]
    total = int((bars * 16 * step + TAIL) * SR)
    buf = [0.0] * total

    for bar in range(bars):
        base = bar * 16

        # 主旋律：八分音符
        for i, name in enumerate(spec["balance"][bar]):
            if name is None:
                continue
            dur = step * 2 * 0.86
            _add(buf, int((base + i * 2) * step * SR),
                 _voice(freq(midi(name)), dur, 0.085, 0.25,
                        attack=0.004, release=0.05, vib=0.004))

        # 贝斯：四分音符（boss 版是 16 分）
        bl = spec["bass"][bar]
        per = 16 // len(bl)
        for i, name in enumerate(bl):
            if name is None:
                continue
            dur = step * per * 0.9
            _add(buf, int((base + i * per) * step * SR),
                 _voice(freq(midi(name)), dur, 0.135, 0.5,
                        attack=0.004, release=0.06))

        # 琶音：16 分
        arp = spec["arp"][bar % len(spec["arp"])]
        for i, name in enumerate(arp):
            for half in range(2):                 # 每小节 8 个十六分
                dur = step * 0.55
                _add(buf, int((base + i * 4 + half) * step * SR),
                     _voice(freq(midi(name)), dur, 0.026, 0.125,
                            attack=0.002, release=0.03))

        # 鼓
        hard = spec["bpm"] > 160
        for s in (0, 8) + ((11,) if hard else ()):
            _add(buf, int((base + s) * step * SR), _kick())
        for s in (4, 12):
            _add(buf, int((base + s) * step * SR), _snare())
        for s in range(0, 16, 2 if not hard else 1):
            _add(buf, int((base + s) * step * SR), _hat(0.05 if not hard else 0.04))

    peak = max(1e-6, max(abs(v) for v in buf))
    if peak > 0.85:
        k = 0.85 / peak
        buf = [v * k for v in buf]
    return buf


def _pcm(mono):
    out = array.array("h")
    for s in mono:
        v = int(max(-1.0, min(1.0, s)) * 29000)
        out.append(v)
        out.append(v)
    return out.tobytes()


# ----------------------------------------------------------------------
# 播放
# ----------------------------------------------------------------------
_sounds = {}
_channels = {}
_current = None
_loading = set()
_lock = threading.Lock()
_muted = False
_vol = MUSIC_VOLUME
_file_volume = 0.55
_phase = None


def _load(name):
    spec = BATTLE if name == "battle" else BOSS
    with _lock:
        if name in _sounds or name in _loading:
            return
        _loading.add(name)
    try:
        buf = _render_track(spec)
        snd = pygame.mixer.Sound(buffer=_pcm(buf))
        with _lock:
            _sounds[name] = snd
            _loading.discard(name)
    except Exception:
        with _lock:
            _loading.discard(name)
        return
    if _current == name:
        _play_now(name)


def _play_now(name):
    global _current
    snd = _sounds.get(name)
    if snd is None:
        return
    old = _channels.pop(name, None)
    try:
        ch = snd.play(loops=-1)
        if ch is not None:
            ch.set_volume(0.0 if _muted else _vol)
        _channels[name] = ch
    except Exception:
        pass
    for k, c in list(_channels.items()):
        if k != name and c is not None:
            try:
                c.fadeout(400)
            except Exception:
                pass
            _channels.pop(k, None)


def _play_file(path, loops=-1):
    """流式播放音频文件（不占内存）。loops=-1 无限循环，0 只放一遍。"""
    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(0.0 if _muted else _file_volume)
        pygame.mixer.music.play(loops)
        return True
    except Exception:
        return False


def tick():
    """每帧调用：第一遍放完后，切到循环版。"""
    global _phase
    if _phase != "first":
        return
    try:
        if not pygame.mixer.music.get_busy():
            loop = FILE_LOOP.get(_current)
            if loop and os.path.exists(loop) and _play_file(loop, -1):
                _phase = "loop"
            else:
                _phase = None
    except Exception:
        _phase = None


def set_track(name):
    """切换曲目（battle / boss）。有成品文件就播文件，否则渲染芯片曲。"""
    global _current, _phase
    if _current == name:
        return
    _current = name

    first = FILE_FIRST.get(name)
    loop = FILE_LOOP.get(name)
    if first and os.path.exists(first):
        for c in _channels.values():
            if c is not None:
                try:
                    c.fadeout(300)
                except Exception:
                    pass
        _channels.clear()
        if loop and loop != first and _play_file(first, 0):
            _phase = "first"          # 第一遍：带前奏，只放一次
            return
        if _play_file(first, -1):
            _phase = "loop"
            return

    if name in _sounds:
        _play_now(name)
    else:
        threading.Thread(target=_load, args=(name,), daemon=True).start()


def start():
    set_track("battle")


def pause():
    """暂停背景音乐（暂停菜单打开时）。"""
    try:
        pygame.mixer.music.pause()
    except Exception:
        pass
    for c in _channels.values():
        if c is not None:
            try:
                c.pause()
            except Exception:
                pass


def resume():
    """恢复背景音乐。"""
    try:
        pygame.mixer.music.unpause()
    except Exception:
        pass
    for c in _channels.values():
        if c is not None:
            try:
                c.unpause()
            except Exception:
                pass


def set_muted(flag):
    global _muted
    _muted = flag
    try:
        pygame.mixer.music.set_volume(0.0 if flag else _file_volume)
    except Exception:
        pass
    for c in _channels.values():
        if c is not None:
            try:
                c.set_volume(0.0 if flag else _vol)
            except Exception:
                pass


def set_volume(v):
    global _vol, _file_volume
    _vol = v
    _file_volume = v
    try:
        pygame.mixer.music.set_volume(0.0 if _muted else v)
    except Exception:
        pass
    for c in _channels.values():
        if c is not None:
            try:
                c.set_volume(0.0 if _muted else v)
            except Exception:
                pass


def stop():
    global _current
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    _current = None          # 允许下次 set_track 重新开始
    global _phase
    _phase = None
    for k, c in list(_channels.items()):
        if c is not None:
            try:
                c.stop()
            except Exception:
                pass
    _channels.clear()


def is_ready():
    try:
        if pygame.mixer.music.get_busy():
            return True
    except Exception:
        pass
    return bool(_sounds)
