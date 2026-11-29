# -*- coding: utf-8 -*-
"""把 mp3 转成 8-bit 风格：降速 + 降采样 + 位深压缩 + 方波化。

这是**离线预处理工具**（需要 numpy），游戏运行时只读转换好的 wav。
产物写在 music_user/（已在 .gitignore 里，不会进仓库）。

用法：
    python tools/make_chiptune.py                      # 处理内置默认列表
    python tools/make_chiptune.py "a.mp3" "b.mp3"      # 处理指定文件
    python tools/make_chiptune.py --speed 0.85         # 更慢（默认 0.90）
"""
import os
import sys
import wave

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import numpy as np  # noqa: E402
import pygame  # noqa: E402

OUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       "music_user")

DEFAULT = [
    r"D:\osu!\Songs\1701684 Various Artists - Malody 4K Extra Dan v3-Stream\antiPLUR - Runengon.mp3",
    r"D:\osu!\Songs\2316976 Various Artists - Dan ~ REFORM ~ JackMap Pack\Ja.mp3",
    r"D:\osu!\Songs\2316976 Various Artists - Dan ~ REFORM ~ JackMap Pack\J10.mp3",
    r"D:\osu!\Songs\2316976 Various Artists - Dan ~ REFORM ~ JackMap Pack\Jd.mp3",
    r"D:\osu!\Songs\2316993 Various Artists - Dan ~ REFORM ~ TechMap Pack (1)\Td.mp3",
]

SR_OUT = 16000          # 输出采样率（越低越"糙"）


def load_mono(path):
    """用 pygame 解码成单声道 float32（-1..1）。"""
    snd = pygame.mixer.Sound(path)
    raw = snd.get_raw()
    arr = np.frombuffer(raw, dtype=np.int16)
    if arr.size % 2 == 0 and snd.get_length() > 0:
        stereo = arr.reshape(-1, 2).astype(np.float32) / 32768.0
        mono = stereo.mean(axis=1)
    else:
        mono = arr.astype(np.float32) / 32768.0
    return mono, 44100


def speed_change(mono, src_sr, speed):
    """变速（同时变调）：0.9 = 慢 10%，音高降约 2 个半音。"""
    n_out = int(len(mono) / speed)
    idx = np.linspace(0, len(mono) - 1, n_out)
    return np.interp(idx, np.arange(len(mono)), mono)


def resample_to(mono, src_sr, dst_sr):
    if src_sr == dst_sr:
        return mono
    n_out = int(len(mono) * dst_sr / src_sr)
    idx = np.linspace(0, len(mono) - 1, n_out)
    return np.interp(idx, np.arange(len(mono)), mono)


def chiptune(mono, levels=8, drive=2.6, hold=1):
    """
    8-bit 化的三步：
      1. 软饱和（tanh）——增加谐波，更像方波
      2. 量化到 levels 级——制造位深压缩的颗粒
      3. 采样保持 hold 倍——降采样的"糙"
    """
    x = np.tanh(mono * drive) / np.tanh(drive)

    # 量化
    q = np.round(x * (levels / 2)) / (levels / 2)
    q = np.clip(q, -1.0, 1.0)

    # 采样保持
    if hold > 1:
        n = (len(q) // hold) * hold
        held = q[:n].reshape(-1, hold)[:, 0]
        q = np.repeat(held, hold)

    # 轻微低通，削掉刺耳的高频毛刺
    kernel = np.array([0.25, 0.5, 0.25], dtype=np.float32)
    q = np.convolve(q, kernel, mode="same")
    return q


def write_wav(path, mono, sr):
    data = np.clip(mono, -1.0, 1.0)
    pcm = (data * 30000).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def convert(src, speed=0.90, levels=8, drive=2.6, hold=2):
    mono, src_sr = load_mono(src)
    mono = speed_change(mono, src_sr, speed)
    mono = resample_to(mono, src_sr, SR_OUT)
    mono = chiptune(mono, levels=levels, drive=drive, hold=hold)

    base = os.path.splitext(os.path.basename(src))[0]
    base = "".join(c for c in base if c.isalnum() or c in " -_")[:40].strip()
    out = os.path.join(OUT_DIR, base + "_8bit.wav")
    write_wav(out, mono, SR_OUT)
    return out, len(mono) / SR_OUT


def main():
    argv = sys.argv[1:]
    speed = 0.90
    if "--speed" in argv:
        i = argv.index("--speed")
        speed = float(argv[i + 1])
        del argv[i:i + 2]
    levels = 8
    if "--levels" in argv:
        i = argv.index("--levels")
        levels = int(argv[i + 1])
        del argv[i:i + 2]
    files = [a for a in argv if not a.startswith("--")] or DEFAULT

    os.makedirs(OUT_DIR, exist_ok=True)
    pygame.mixer.pre_init(44100, -16, 2, 512)
    pygame.init()
    pygame.mixer.init(frequency=44100, size=-16, channels=2, buffer=512)

    ok = 0
    for src in files:
        if not os.path.exists(src):
            print(f"[跳过] 不存在: {src}")
            continue
        print(f"[转换] {os.path.basename(src)} ...", flush=True)
        try:
            out, dur = convert(src, speed=speed, levels=levels)
            print(f"        -> {os.path.basename(out)}  {dur:.1f} 秒")
            ok += 1
        except Exception as e:
            print(f"        !! 失败: {e}")
    print(f"\n完成 {ok}/{len(files)} 首，输出目录：{OUT_DIR}")


if __name__ == "__main__":
    main()
