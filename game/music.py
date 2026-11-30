"""背景音乐：两首程序合成的芯片曲（战斗 / Boss）。

编曲依据是对 antiPLUR - Runengon 的扒带分析：
  · 原曲 160 BPM → 这里降到 **140 BPM**
  · 调性 **D 小调**，和弦循环 **Dm – Bb – C – F**
  · 原曲后段的加速段 → 做成 **168 BPM 的 Boss 变奏**

四轨：主旋律（25% 脉冲）/ 琶音（12.5% 脉冲）/ 贝斯（50% 方波）/ 鼓组（噪声）。
"""
import array
import glob
import math
import os
import random
import threading

import pygame

SR = 44100
MUSIC_VOLUME = 0.42
# 如果这两个文件存在，就用它们当背景音乐（降速不变调的成品）；
# 不存在就退回程序合成的芯片曲。
# 背景音乐：一首原速曲子无限循环（文件不存在时退回程序合成的芯片曲）
# 曲库：music_user/ 下所有 bgm*.mp3 / .ogg / .wav
BGM_DIR = "music_user"


def bgm_files():
    """返回曲库文件列表（mp3 优先，其次 ogg / wav）。"""
    out = []
    for ext in ("mp3", "ogg", "wav"):
        out.extend(sorted(glob.glob(os.path.join(BGM_DIR, "bgm*." + ext))))
    seen, uniq = set(), []
    for f in out:
        if f not in seen:
            seen.add(f)
            uniq.append(f)
    return uniq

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
# 显示给玩家的音量（55%）→ 实际通道音量 的换算系数。
# 0.545 让"55%"听起来约等于旧版 30% 的响度（曲源本身做了母带，偏响）。
MUSIC_GAIN = 0.545


def _effective(v):
    """把界面上的音量换算成实际通道音量。"""
    return max(0.0, min(1.0, v * MUSIC_GAIN))


_phase = None
_started = False
_shuffle = False         # True = 轮播（无尽模式）
_paused = False
_queue = []              # 本轮还没播的曲目
_last_played = None      # 上一首，用于避免跨轮重复
_current_file = None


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
            ch.set_volume(0.0 if _muted else _effective(_vol))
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
    """流式播放音频文件。loops=-1 无限循环，0 只放一遍。"""
    global _current_file
    try:
        pygame.mixer.music.load(path)
        pygame.mixer.music.set_volume(0.0 if _muted else _effective(_file_volume))
        pygame.mixer.music.play(loops)
        _current_file = path
        return True
    except Exception:
        return False


def _campaign_track(files):
    """关卡模式用的主曲：优先 1 号（bgm_1_*），其次旧的 bgm_main，最后第一首。"""
    for key in ("bgm_1_", "bgm_main"):
        for f in files:
            if key in f:
                return f
    return files[0]


def _refill():
    """重新洗牌一轮：保证这一轮里每首只放一次。"""
    global _queue
    files = bgm_files()
    random.shuffle(files)
    # 避免新一轮的第一首和上一轮最后一首相同
    if len(files) > 1 and _last_played and files[0] == _last_played:
        files.append(files.pop(0))
    _queue = files


def _play_next():
    """播下一首（一轮放完就重新洗牌）。"""
    global _queue, _last_played
    if not _queue:
        _refill()
    if not _queue:
        return False
    path = _queue.pop(0)
    if _play_file(path, 0):
        _last_played = path
        return True
    return False


def tick():
    """每帧调用：无尽模式的轮播在这里推进。"""
    if not _started or not _shuffle or _paused:
        return
    try:
        if not pygame.mixer.music.get_busy():
            _play_next()
    except Exception:
        pass


def set_shuffle(flag):
    """切换"轮播/单曲循环"。flag=True 时进入轮播模式。"""
    global _shuffle, _queue
    if flag == _shuffle:
        return
    _shuffle = flag
    _queue = []
    if not _started:
        return
    if flag:
        _play_next()
    else:
        files = bgm_files()
        if files:
            main_track = _campaign_track(files)
            _play_file(main_track, -1)


def set_track(name):
    """兼容旧调用：现在只有一首曲子，切换无效果。"""
    start()


def restart():
    """切换音频设备后重新开始播放。"""
    global _started, _current
    _started = False
    _current = None
    start()


def start(shuffle=False):
    """开始播放背景音乐。shuffle=True 时四首轮播（无尽模式）。"""
    global _started, _shuffle
    # 没有初始化 mixer（无头/测试环境）就不播，避免测试时满屏音效
    try:
        if pygame.mixer.get_init() is None:
            return
    except Exception:
        return
    if _started:
        set_shuffle(shuffle)
        return
    _started = True
    _shuffle = shuffle
    files = bgm_files()
    if not files:
        # 没有音频文件 → 用程序合成的芯片曲兜底
        threading.Thread(target=_load, args=("battle",), daemon=True).start()
        return
    if shuffle and len(files) > 1:
        _refill()
        _play_next()
    else:
        # 关卡模式：优先播 1 号曲（bgm_1_*），没有就用第一首，循环播放
        main_track = _campaign_track(files)
        _play_file(main_track, -1)


def pause():
    """暂停背景音乐（暂停菜单打开时）。"""
    global _paused
    _paused = True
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
    global _paused
    _paused = False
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
        pygame.mixer.music.set_volume(0.0 if flag else _effective(_file_volume))
    except Exception:
        pass
    for c in _channels.values():
        if c is not None:
            try:
                c.set_volume(0.0 if flag else _effective(_vol))
            except Exception:
                pass


def set_volume(v):
    global _vol, _file_volume
    _vol = v
    _file_volume = v
    try:
        pygame.mixer.music.set_volume(0.0 if _muted else _effective(v))
    except Exception:
        pass
    for c in _channels.values():
        if c is not None:
            try:
                c.set_volume(0.0 if _muted else _effective(v))
            except Exception:
                pass


def volume():
    return _file_volume


def stop():
    global _current
    try:
        pygame.mixer.music.stop()
    except Exception:
        pass
    _current = None          # 允许下次 set_track 重新开始
    global _queue, _paused
    _queue = []
    _paused = False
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
