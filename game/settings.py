# -*- coding: utf-8 -*-
"""把音量之类的设置存到 settings.cfg。"""
import io

CONFIG = "settings.cfg"
DEFAULTS = {"sfx": 1.0, "music": 0.55, "best": 0, "best_endless": 0}


def load():
    data = dict(DEFAULTS)
    try:
        with io.open(CONFIG, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                if k in data:
                    try:
                        data[k] = float(v)
                    except ValueError:
                        pass
    except Exception:
        pass
    return data


def save(d):
    try:
        with io.open(CONFIG, "w", encoding="utf-8") as f:
            for k, v in d.items():
                f.write(f"{k}={v:.2f}\n")
    except Exception:
        pass
