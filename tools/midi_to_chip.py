# -*- coding: utf-8 -*-
"""MIDI → 芯片音乐渲染器。

有了原曲的 .mid（不管是从钢琴扒谱、还是网上下的），用它一键生成
和游戏内音效同源的 8-bit 版本，按音区自动分配声部：

    ≥ 72 (C5 以上)   → 主旋律   25% 脉冲
    52 ~ 71          → 和声/琶音 12.5% 脉冲（轻）
    < 52             → 贝斯     50% 方波
    MIDI 第 10 通道   → 鼓组（噪声模拟）

用法：
    python tools/midi_to_chip.py song.mid                  # 原速
    python tools/midi_to_chip.py song.mid --bpm 140        # 改到 140 BPM
    python tools/midi_to_chip.py song.mid --bpm 140 --out music_user/xxx.wav
"""
import os
import sys
import wave

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import mido  # noqa: E402

SR = 44100


def midi_to_freq(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def load_notes(path):
    """读 MIDI，返回 [(time_sec, dur_sec, midi_note, channel, velocity)]。"""
    mid = mido.MidiFile(path)
    notes = []
    # 每个 (channel, note) 记录开始时间
    open_notes = {}
    t = 0.0
    tempo = 500000          # 默认 120 BPM
    for msg in mid:
        t += mido.tick2second(msg.time, mid.ticks_per_beat, tempo)
        if msg.type == "set_tempo":
            tempo = msg.tempo
        elif msg.type == "note_on" and msg.velocity > 0:
            open_notes[(msg.channel, msg.note)] = (t, msg.velocity)
        elif msg.type == "note_off" or (msg.type == "note_on" and msg.velocity == 0):
            key = (msg.channel, msg.note)
            if key in open_notes:
                st, vel = open_notes.pop(key)
                notes.append((st, max(0.02, t - st), msg.note, msg.channel, vel))
    # 没关掉的音符按 0.3 秒收尾
    for (ch, note), (st, vel) in open_notes.items():
        notes.append((st, 0.3, note, ch, vel))
    notes.sort()
    return notes, mid.length


def voice(freq, dur, amp, duty, attack=0.004, release=0.06):
    n = max(1, int(SR * dur))
    out = np.zeros(n, dtype=np.float32)
    ph = 0.0
    inc = freq / SR
    for i in range(n):
        ph += inc
        if ph >= 1.0:
            ph -= 1.0
        v = 1.0 if ph < duty else -1.0
        t = i / SR
        a = min(1.0, t / attack) if attack > 0 else 1.0
        r = min(1.0, (dur - t) / release) if release > 0 else 1.0
        out[i] = v * amp * a * max(0.0, r)
    return out


def drum(kind):
    if kind == "kick":
        n = int(SR * 0.10)
        t = np.arange(n) / SR
        f = 150 * np.exp(-t * 24) + 46
        ph = np.cumsum(f) / SR
        return (np.sin(2 * np.pi * ph) * 0.30 * np.exp(-t * 28)).astype(np.float32)
    if kind == "snare":
        n = int(SR * 0.12)
        t = np.arange(n) / SR
        nz = np.random.RandomState(7).uniform(-1, 1, n)
        return ((nz + 0.35 * np.sin(2 * np.pi * 195 * t)) * 0.15 *
                np.exp(-t * 32)).astype(np.float32)
    n = int(SR * 0.03)
    t = np.arange(n) / SR
    nz = np.random.RandomState(9).uniform(-1, 1, n)
    return (nz * 0.05 * np.exp(-t * 140)).astype(np.float32)


def render(notes, length, speed=1.0):
    """speed：整体时长缩放（1.0 = 原速；0.875 ≈ 160→140 BPM）。"""
    total = int(length / speed * SR) + SR // 2
    buf = np.zeros(total, dtype=np.float32)

    def add(start, wave_data):
        s = int(start)
        e = min(total, s + len(wave_data))
        if e > s:
            buf[s:e] += wave_data[:e - s]

    for (st, dur, note, ch, vel) in notes:
        st *= (1.0 / speed)
        dur = max(0.03, dur / speed)
        velk = min(1.0, vel / 127.0) ** 0.6

        if ch == 9:                       # MIDI 打击通道
            # 按音高约定：35/36 底鼓，38/40 军鼓，42/44 踩镲
            kind = "kick" if note in (35, 36) else ("snare" if note in (38, 40) else "hat")
            add(st * SR, drum(kind))
            continue

        f = midi_to_freq(note)
        if note >= 72:
            add(st * SR, voice(f, dur * 0.9, 0.075 * velk, 0.25))
        elif note >= 52:
            add(st * SR, voice(f, dur * 0.55, 0.030 * velk, 0.125))
        else:
            add(st * SR, voice(f, dur * 0.92, 0.12 * velk, 0.5))

    peak = float(np.abs(buf).max())
    if peak > 0.85:
        buf *= 0.85 / peak
    return buf


def write_wav(path, mono):
    pcm = (np.clip(mono, -1, 1) * 30000).astype(np.int16)
    stereo = np.repeat(pcm, 2)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(stereo.tobytes())


def midi_bpm(path):
    """粗略估计原曲 BPM（用第一个 tempo 事件）。"""
    mid = mido.MidiFile(path)
    for track in mid.tracks:
        for msg in track:
            if msg.type == "set_tempo":
                return round(60_000_000 / msg.tempo, 1)
    return 120.0


def main():
    argv = sys.argv[1:]
    if not argv:
        print(__doc__)
        return
    src = argv[0]
    speed = 1.0
    out = None
    if "--bpm" in argv:
        target = float(argv[argv.index("--bpm") + 1])
        orig = midi_bpm(src)
        speed = target / orig
        print(f"原曲 {orig} BPM → 目标 {target} BPM（时长 ×{1/speed:.3f}）")
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]

    notes, length = load_notes(src)
    print(f"读到 {len(notes)} 个音符，原长 {length:.1f} 秒")
    buf = render(notes, length, speed=speed)
    out = out or os.path.splitext(os.path.basename(src))[0] + "_8bit.wav"
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    write_wav(out, buf)
    print(f"已写出 {out}（{len(buf)/SR:.1f} 秒）")


if __name__ == "__main__":
    main()
