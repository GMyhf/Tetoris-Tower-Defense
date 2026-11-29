# -*- coding: utf-8 -*-
"""自测：造一个正确的 MIDI，再用 midi_to_chip 渲染，验证管线可用。"""
import os
import subprocess
import sys

import mido
from mido import Message, MetaMessage, MidiFile, MidiTrack

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
TPB = 480

mid = MidiFile(ticks_per_beat=TPB)
meta = MidiTrack()
mid.tracks.append(meta)
meta.append(MetaMessage("set_tempo", tempo=mido.bpm2tempo(160), time=0))

events = []      # (abs_tick, order, msg)


def add(ch, note, at_beat, dur_beat, vel=100):
    a = int(at_beat * TPB)
    d = int(dur_beat * TPB)
    events.append((a, 1, Message("note_on", note=note, velocity=vel, channel=ch)))
    events.append((a + d, 0, Message("note_off", note=note, velocity=0, channel=ch)))


# 旋律（D 小调 i-VI-VII-III）
mel = [74, 77, 81, 86, 70, 74, 77, 82, 72, 76, 79, 84, 77, 81, 84, 89]
for i, n in enumerate(mel):
    add(0, n, i * 0.5, 0.42)
# 贝斯
for bar, root in enumerate([38, 34, 36, 41] * 4):
    add(1, root, bar, 0.9, 110)
# 鼓
for bar in range(16):
    add(9, 36, bar, 0.2, 120)
    add(9, 38, bar + 2, 0.2, 100)

events.sort(key=lambda e: (e[0], e[1]))
track = MidiTrack()
mid.tracks.append(track)
last = 0
for t, _, msg in events:
    m = msg.copy(time=t - last)
    track.append(m)
    last = t

path = os.path.join(ROOT, "music_user", "_selfcheck.mid")
mid.save(path)
print("MIDI 已生成:", path, " 长度 %.1f 秒" % mid.length)

out = os.path.join(ROOT, "music_user", "_selfcheck.wav")
r = subprocess.run([PY, os.path.join(ROOT, "tools", "midi_to_chip.py"), path,
                    "--bpm", "140", "--out", out],
                   capture_output=True, text=True, encoding="utf-8")
print(r.stdout.strip()[-300:])
if r.returncode != 0:
    print(r.stderr[-800:])
    sys.exit(1)

import numpy as np  # noqa: E402
import wave  # noqa: E402

with wave.open(out) as w:
    data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
    print("输出 %.1f 秒  峰值 %.2f" % (w.getnframes() / w.getframerate(),
                                      np.abs(data).max() / 32768))
os.remove(path)
os.remove(out)
print("管线自测通过")
