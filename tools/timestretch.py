# -*- coding: utf-8 -*-
"""变速不变调（phase vocoder）。

用法：
    python tools/timestretch.py 输入.mp3 输出.wav 0.75
    # 0.75 = 速度降到 75%（时长 ×1.333），音高不变

原理：短时傅里叶变换后，按帧间相位差推算每个频点的真实频率，
再按目标跳跃长度重新累积相位重建 —— 这样时长变了、频率没变。
"""
import os
import sys
import wave

import numpy as np

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

N = 2048          # 帧长
HS = 512          # 合成跳跃
SR = 44100


def load_mono(path):
    import pygame
    pygame.mixer.pre_init(SR, -16, 2, 512)
    pygame.init()
    pygame.mixer.init(frequency=SR, size=-16, channels=2, buffer=512)
    snd = pygame.mixer.Sound(path)
    raw = snd.get_raw()
    st = np.frombuffer(raw, dtype=np.int16).reshape(-1, 2).astype(np.float32) / 32768.0
    return st.mean(axis=1)


def stretch(x, speed):
    """speed < 1 → 更慢更长；音高不变。"""
    ha = max(64, int(round(HS * speed)))
    win = np.hanning(N).astype(np.float32)
    xp = np.pad(x, (0, N * 2))
    n_frames = 1 + (len(x) - N) // ha
    out_len = int(n_frames * HS) + N * 2
    out = np.zeros(out_len, dtype=np.float32)
    wsum = np.zeros(out_len, dtype=np.float32)

    bins = N // 2 + 1
    omega = 2 * np.pi * np.arange(bins) / N
    prev_phase = np.zeros(bins, dtype=np.float64)
    acc = np.zeros(bins, dtype=np.float64)

    for i in range(n_frames):
        s = i * ha
        spec = np.fft.rfft(xp[s:s + N] * win)
        mag = np.abs(spec)
        phase = np.angle(spec)

        if i == 0:
            acc = phase.astype(np.float64)
        else:
            dphi = phase - prev_phase
            expected = omega * ha
            wrapped = (dphi - expected + np.pi) % (2 * np.pi) - np.pi
            true_adv = expected + wrapped
            acc += true_adv * (HS / ha)
        prev_phase = phase

        frame = np.fft.irfft(mag * np.exp(1j * acc), n=N).astype(np.float32)
        o = i * HS
        out[o:o + N] += frame * win
        wsum[o:o + N] += win * win

    out /= np.maximum(wsum, 1e-6)
    # 去掉开头的补零
    out = out[:int(len(x) / speed) + N]
    return out


def write_wav(path, mono, rate=SR, channels=1):
    pcm = (np.clip(mono, -1, 1) * 30000).astype(np.int16)
    data = np.repeat(pcm, 2) if channels == 2 else pcm
    with wave.open(path, "wb") as w:
        w.setnchannels(channels)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(data.tobytes())


def resample(x, src_sr, dst_sr):
    if src_sr == dst_sr:
        return x
    n = int(len(x) * dst_sr / src_sr)
    return np.interp(np.linspace(0, len(x) - 1, n),
                     np.arange(len(x)), x).astype(np.float32)


def process(src, dst, speed, rate=22050):
    mono = load_mono(src)
    print(f"读入 {len(mono)/SR:.1f} 秒，目标速度 {speed}")
    out = stretch(mono, speed)
    out = resample(out, SR, rate)
    write_wav(dst, out, rate=rate, channels=1)
    print(f"写出 {dst}  {len(out)/rate:.1f} 秒 @{rate}Hz")


if __name__ == "__main__":
    src, dst, sp = sys.argv[1], sys.argv[2], float(sys.argv[3])
    rate = int(sys.argv[4]) if len(sys.argv) > 4 else 22050
    process(src, dst, sp, rate)
