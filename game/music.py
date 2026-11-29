"""背景音乐：一个迷你 8-bit 音序器，全部实时合成，没有音频文件。

四轨：
  · 主旋律 25% 脉冲波（亮）
  · 伴奏   12.5% 极细脉冲（琶音，很轻）
  · 贝斯   50% 方波（低音）
  · 鼓组   噪声（底鼓/军鼓/踩镲）

A 小调，120 BPM，8 小节循环（16 秒）。为免卡住启动，渲染放在后台线程。
"""
import array
import glob
import math
import os
import random
import threading

import pygame

SR = 44100
BPM = 120
STEP = 60.0 / BPM / 4.0          # 一个十六分音符的时长
BARS = 8
TOTAL_STEPS = BARS * 16
TAIL = 0.35                      # 尾部留一点，循环衔接不突兀
MUSIC_VOLUME = 0.42
USER_VOLUME = 0.50           # 用户曲库的音量
USER_DIR = "music_user"      # 转换好的 8-bit 曲子放这里

_rnd = None
_sound = None
_channel = None
_started = False
_thread = None
_muted = False
_ready_flag = False
_current_user = None



# ----------------------------------------------------------------------
# 音高
# ----------------------------------------------------------------------
def midi_f(n):
    return 440.0 * 2.0 ** ((n - 69) / 12.0)


# 音符名 → MIDI 号（只列用得到的）
NAME_TO_MIDI = {
    "F2": 41, "G2": 43, "A2": 45, "B2": 47, "C3": 48, "D3": 50, "E3": 52, "F3": 53, "G3": 55,
    "A3": 57, "B3": 59, "C4": 60, "D4": 62, "E4": 64, "F4": 65, "G4": 67,
    "A4": 69, "B4": 71, "C5": 72, "D5": 74, "E5": 76, "F5": 77, "G5": 79,
    "A5": 81, "B5": 83, "C6": 84,
}


# ----------------------------------------------------------------------
# 声部合成
# ----------------------------------------------------------------------
_cache = {}


def _voice(freq, dur, amp, duty, attack=0.006, release=0.06, vib=0.0):
    """一个音符（脉冲波 + 线性包络）。"""
    key = (round(freq, 2), round(dur, 4), amp, duty, attack, release, vib)
    got = _cache.get(key)
    if got is not None:
        return got
    n = int(SR * dur)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = freq * (1.0 + vib * math.sin(2 * math.pi * 5.5 * t))
        ph += f / SR
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        a = min(1.0, t / attack) if attack > 0 else 1.0
        r = min(1.0, (dur - t) / release) if release > 0 else 1.0
        out[i] = v * amp * a * max(0.0, r)
    _cache[key] = out
    return out


def _kick(amp=0.30):
    n = int(SR * 0.11)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        f = 150.0 * math.exp(-t * 22.0) + 48.0
        ph += f / SR
        out[i] = math.sin(2 * math.pi * ph) * amp * math.exp(-t * 26.0)
    return out


def _snare(amp=0.16):
    rnd = _rnd
    n = int(SR * 0.13)
    out = [0.0] * n
    ph = 0.0
    for i in range(n):
        t = i / SR
        ph += 190.0 / SR
        body = math.sin(2 * math.pi * ph) * 0.35
        nz = rnd.uniform(-1, 1)
        out[i] = (nz + body) * amp * math.exp(-t * 34.0)
    return out


def _hat(amp=0.06):
    rnd = _rnd
    n = int(SR * 0.035)
    out = [0.0] * n
    for i in range(n):
        t = i / SR
        out[i] = rnd.uniform(-1, 1) * amp * math.exp(-t * 130.0)
    return out


# ----------------------------------------------------------------------
# 乐谱
# ----------------------------------------------------------------------
# 每小节 8 个八分音符（整首 8 小节）
LEAD = [
    ["A4", "C5", "E5", "A5", "G5", "E5", "C5", "B4"],
    ["A4", "C5", "F5", "E5", "C5", "A4", "F4", "A4"],
    ["G4", "C5", "E5", "G5", "F5", "E5", "C5", "D5"],
    ["B4", "D5", "G5", "F5", "D5", "B4", "G4", "B4"],
    ["A4", "C5", "E5", "A5", "C6", "B5", "A5", "G5"],
    ["F5", "E5", "C5", "A4", "C5", "F5", "E5", "D5"],
    ["D5", "B4", "G4", "B4", "D5", "G5", "F5", "D5"],
    ["B4", "D5", "F5", "E5", "D5", "B4", "A4", "B4"],
]

# 每小节 4 个四分音符
BASS = [
    ["A2", "A2", "E3", "A2"],
    ["F2", "F2", "C3", "F2"],
    ["C3", "C3", "G3", "C3"],
    ["G2", "G2", "D3", "G2"],
    ["A2", "A2", "E3", "A2"],
    ["F2", "F2", "C3", "F2"],
    ["G2", "G2", "D3", "G2"],
    ["G2", "G2", "D3", "D3"],
]

# 每小节 8 个十六分音符的琶音（和弦分解）
ARP = [
    ["A3", "C4", "E4", "C4", "A3", "C4", "E4", "A4"],
    ["F3", "A3", "C4", "A3", "F3", "A3", "C4", "F4"],
    ["C4", "E4", "G4", "E4", "C4", "E4", "G4", "C5"],
    ["G3", "B3", "D4", "B3", "G3", "B3", "D4", "G4"],
    ["A3", "C4", "E4", "C4", "A3", "C4", "E4", "A4"],
    ["F3", "A3", "C4", "A3", "F3", "A3", "C4", "F4"],
    ["G3", "B3", "D4", "B3", "G3", "B3", "D4", "G4"],
    ["G3", "B3", "D4", "B3", "G3", "B3", "D4", "G4"],
]


def _add(buf, start, wave):
    """把一段波形叠加到总线上（越界部分裁掉）。"""
    end = min(len(buf), start + len(wave))
    for i in range(start, end):
        buf[i] += wave[i - start]


def _render():
    total = int((TOTAL_STEPS * STEP + TAIL) * SR)
    buf = [0.0] * total

    lead = _voice
    for bar in range(BARS):
        base = bar * 16

        # 主旋律：八分音符，减 5% 时长避免粘连
        for i, name in enumerate(LEAD[bar]):
            step = base + i * 2
            dur = STEP * 2 * 0.88
            _add(buf, int(step * STEP * SR),
                 lead(midi_f(NAME_TO_MIDI[name]), dur, 0.085, 0.25,
                      attack=0.004, release=0.05, vib=0.004))

        # 贝斯：四分音符
        for i, name in enumerate(BASS[bar]):
            step = base + i * 4
            dur = STEP * 4 * 0.90
            _add(buf, int(step * STEP * SR),
                 lead(midi_f(NAME_TO_MIDI[name]), dur, 0.13, 0.5,
                      attack=0.004, release=0.06))

        # 琶音：十六分音符，很轻
        for i, name in enumerate(ARP[bar]):
            step = base + i * 2
            dur = STEP * 2 * 0.55
            _add(buf, int(step * STEP * SR),
                 lead(midi_f(NAME_TO_MIDI[name]), dur, 0.028, 0.125,
                      attack=0.002, release=0.03))

        # 鼓组
        for step, kind in ((0, "k"), (4, "s"), (8, "k"), (9, "k"),
                           (12, "s")):
            pos = int((base + step) * STEP * SR)
            if kind == "k":
                _add(buf, pos, _kick())
            else:
                _add(buf, pos, _snare())
        for step in range(0, 16, 2):
            _add(buf, int((base + step) * STEP * SR), _hat())

    # 软限幅，避免叠加后爆掉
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
# 对外接口
# ----------------------------------------------------------------------
def _worker():
    global _sound, _channel, _ready_flag
    global _rnd
    import random
    _rnd = random.Random(3)
    try:
        buf = _render()
        _sound = pygame.mixer.Sound(buffer=_pcm(buf))
        _channel = _sound.play(loops=-1)
        if _channel is not None:
            _channel.set_volume(0.0 if _muted else MUSIC_VOLUME)
        _ready_flag = True
    except Exception:
        _ready_flag = False
_current_user = None



def user_tracks():
    """music_user/ 下所有 wav。"""
    try:
        return sorted(glob.glob(os.path.join(USER_DIR, "*.wav")))
    except Exception:
        return []


def _play_user(path):
    """用 mixer.music 流式播放（不占内存），随机选中的那首循环。"""
    global _ready_flag, _current_user
    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(0.0 if _muted else USER_VOLUME)
        pygame.mixer.music.play(-1)
        _current_user = path
        _ready_flag = True
    except Exception:
        _ready_flag = False
_current_user = None



def start():
    """开始播放背景音乐：有用户曲库就随机选一首，否则用内置的芯片曲。"""
    global _started, _thread
    if _started:
        return
    _started = True
    tracks = user_tracks()
    if tracks:
        _play_user(random.choice(tracks))
        return
    _thread = threading.Thread(target=_worker, daemon=True)
    _thread.start()


def restart():
    """混音器重建后重新挂上音乐通道。"""
    global _channel
    if _sound is None:
        return
    try:
        _channel = _sound.play(loops=-1)
        if _channel is not None:
            _channel.set_volume(0.0 if _muted else MUSIC_VOLUME)
    except Exception:
        _channel = None


def set_muted(flag):
    global _muted
    _muted = flag
    try:
        pygame.mixer.music.set_volume(0.0 if flag else USER_VOLUME)
    except Exception:
        pass
    if _channel is not None:
        try:
            _channel.set_volume(0.0 if flag else MUSIC_VOLUME)
        except Exception:
            pass


def is_ready():
    return _ready_flag


def stop():
    global _started
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    if _channel is not None:
        try:
            _channel.stop()
        except Exception:
            pass
    _started = False
