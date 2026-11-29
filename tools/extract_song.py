# -*- coding: utf-8 -*-
"""扒带第二步：按拍网格提取音高（旋律 / 贝斯 / 和弦）。

输出可直接抄进 music.py 的音符表。
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "music_user", "_runengon_raw.npy")
SR = 44100
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

mono = np.load(RAW)
x = mono[::4].astype(np.float32)
sr = SR // 4

BPM = 160.0
BEAT = 60.0 / BPM                 # 0.375 秒
BAR = BEAT * 4                    # 1.5 秒
EIGHTH = BEAT / 2


def midi_name(m):
    return f"{NAMES[int(m) % 12]}{int(m) // 12 - 1}"


def spectrum(seg):
    n = 1 << 13
    if len(seg) < n:
        seg = np.pad(seg, (0, n - len(seg)))
    return np.abs(np.fft.rfft(seg[:n] * np.hanning(n))), np.fft.rfftfreq(n, 1 / sr)


def peak_midi(seg, lo, hi, top=1):
    mag, freqs = spectrum(seg)
    band = (freqs >= lo) & (freqs <= hi)
    if not band.any():
        return []
    idx = np.argsort(mag[band])[::-1][:top]
    out = []
    for i in idx:
        f = freqs[band][i]
        if f <= 0:
            continue
        out.append(69 + 12 * np.log2(f / 440.0))
    return out


def chord_of(seg):
    mag, freqs = spectrum(seg)
    chroma = np.zeros(12)
    for k, f in enumerate(freqs):
        if 90 <= f <= 2000:
            chroma[int(round(69 + 12 * np.log2(f / 440.0))) % 12] += mag[k] ** 2
    if chroma.sum() <= 0:
        return "?"
    chroma /= chroma.sum()
    # 大三/小三和弦模板
    out = []
    for root in range(12):
        for third, name in ((4, ""), (3, "m")):
            tones = [root, (root + third) % 12, (root + 7) % 12]
            score = sum(chroma[t] for t in tones) - 0.35 * sum(
                chroma[t] for t in range(12) if t not in tones)
            out.append((score, f"{NAMES[root]}{name}"))
    out.sort(reverse=True)
    return out[0][1]


def analyze(t0, t1, label=""):
    print(f"\n===== {label}  {t0:.1f}s ~ {t1:.1f}s =====")
    b0 = int(t0 / BAR)
    b1 = int(t1 / BAR)
    for bar in range(b0, b1):
        s = int(bar * BAR * sr)
        e = int((bar + 1) * BAR * sr)
        seg = x[s:e]
        if len(seg) < 2048:
            break
        ch = chord_of(seg)
        mel = []
        for k in range(8):
            ss = s + int(k * EIGHTH * sr)
            se = ss + int(EIGHTH * sr)
            sub = x[ss:se]
            if len(sub) < 1024:
                mel.append("--")
                continue
            p = peak_midi(sub, 220, 2200)
            mel.append(midi_name(round(p[0])) if p else "--")
        bass = []
        for k in range(4):
            ss = s + int(k * BEAT * sr)
            se = ss + int(BEAT * sr)
            sub = x[ss:se]
            p = peak_midi(sub, 45, 200)
            bass.append(midi_name(round(p[0])) if p else "--")
        print(f"  小节{bar:3d} 和弦 {ch:4s} | 旋律 {' '.join(f'{m:4s}' for m in mel)}"
              f" | 贝斯 {' '.join(f'{b:4s}' for b in bass)}")


if __name__ == "__main__":
    t0 = float(sys.argv[1]) if len(sys.argv) > 1 else 0.0
    t1 = float(sys.argv[2]) if len(sys.argv) > 2 else 18.0
    analyze(t0, t1, "Runengon")
