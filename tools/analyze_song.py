# -*- coding: utf-8 -*-
"""扒带分析：速度曲线、段落、调性、和弦、旋律。

输出一份可读报告，供后续用它重新编曲。
"""
import os
import sys

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "music_user", "_runengon_raw.npy")
SR = 44100
HOP = 256

mono = np.load(RAW)
x = mono[::4].astype(np.float32)     # 11025 Hz
sr = SR // 4

# ---------- 1) 谱通量 onset 包络 ----------
win = 1024
n_frames = (len(x) - win) // HOP
window = np.hanning(win).astype(np.float32)
prev = None
flux = np.zeros(n_frames, dtype=np.float32)
for i in range(n_frames):
    seg = x[i * HOP:i * HOP + win] * window
    mag = np.abs(np.fft.rfft(seg))
    if prev is not None:
        flux[i] = np.maximum(0.0, mag - prev).sum()
    prev = mag
flux /= flux.max() + 1e-9
fps = sr / HOP
print(f"帧率 {fps:.1f} fps，时长 {len(x)/sr:.1f}s")

# ---------- 2) 速度：梳状评分（解决倍频歧义） ----------
def tempo_score(env, bpm):
    lag = 60.0 * fps / bpm
    if lag < 2:
        return 0.0
    ac = np.correlate(env, env, mode="full")[len(env) - 1:]
    ac = ac / (ac[0] + 1e-9)
    s = 0.0
    w = (1.0, 0.6, 0.4, 0.3)
    for k, wk in enumerate(w, start=1):
        p = int(round(lag * k))
        if 0 <= p < len(ac):
            s += wk * ac[p]
    return s


def best_tempo(env):
    cands = np.arange(60, 221, 0.5)
    scores = [(tempo_score(env, b), b) for b in cands]
    scores.sort(reverse=True)
    return scores[:3]


print("\n=== 全曲速度候选 ===")
for s, b in best_tempo(flux):
    print(f"  {b:6.1f} BPM  得分 {s:.3f}")

print("\n=== 分段速度（每 10 秒） ===")
seg_frames = int(fps * 10)
for t in range(0, n_frames - seg_frames, seg_frames):
    env = flux[t:t + seg_frames]
    top = best_tempo(env)[:2]
    bpm, score = top[0][1], top[0][0]
    print(f"  {t/fps:5.0f}s  BPM≈{bpm:6.1f}  (次选 {top[1][1]:.1f})  得分 {score:.2f}")

# ---------- 3) 能量段落 ----------
print("\n=== 能量（每 5 秒，看结构） ===")
rms_frames = int(fps * 5)
bars = []
for t in range(0, n_frames - rms_frames, rms_frames):
    seg = x[int(t * HOP):int((t + rms_frames) * HOP)]
    bars.append((t / fps, float(np.sqrt(np.mean(seg ** 2)))))
mx = max(b for _, b in bars) or 1.0
for t, r in bars:
    bar = "#" * int(40 * r / mx)
    print(f"  {t:5.0f}s {r:.3f} {bar}")

# ---------- 4) 调性 ----------
NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
chroma = np.zeros(12)
n = 1 << 14
for i in range(0, len(x) - n, n):
    seg = x[i:i + n] * np.hanning(n)
    mag = np.abs(np.fft.rfft(seg))
    freqs = np.fft.rfftfreq(n, 1 / sr)
    for k, f in enumerate(freqs):
        if 65 <= f <= 2000:
            midi = int(round(69 + 12 * np.log2(f / 440.0)))
            chroma[midi % 12] += mag[k] ** 2
chroma /= chroma.sum() + 1e-9
order = np.argsort(chroma)[::-1]
print("\n=== 调性（整曲色度） ===")
print("  " + "  ".join(f"{NAMES[i]}:{chroma[i]:.2f}" for i in order[:7]))

# 大调/小调模板匹配
maj = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
mi = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])
best = None
for root in range(12):
    for name, tpl in (("大调", maj), ("小调", mi)):
        t = np.roll(tpl, root)
        score = float(np.corrcoef(chroma, t)[0, 1])
        if best is None or score > best[0]:
            best = (score, NAMES[root], name)
print(f"  最可能：{best[1]} {best[2]}（相关 {best[0]:.3f}）")
