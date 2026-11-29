# -*- coding: utf-8 -*-
"""启动入口：先检查依赖，再跑游戏。

任何"还没进游戏就挂了"的情况都会写 crash.log 并弹窗，
而不是让 pythonw 静默退出（双击没反应是最糟的体验）。
"""
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.abspath(__file__))


def _report(title, text):
    try:
        with open(os.path.join(ROOT, "crash.log"), "w", encoding="utf-8") as f:
            f.write(text)
    except Exception:
        pass
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, text[-1500:], title, 0x10)
    except Exception:
        try:
            sys.stderr.write(text)
        except Exception:
            pass


def main():
    # 1) 依赖检查
    try:
        import pygame  # noqa: F401
    except Exception:
        tb = traceback.format_exc()
        hint = ("游戏需要的 pygame 没有安装成功。\n\n"
                "解决办法：\n"
                "1. 关掉这个窗口\n"
                "2. 删掉游戏目录下的 .venv 文件夹\n"
                "3. 重新双击 启动游戏.bat\n\n"
                "如果还不行，把 crash.log 发出来。\n"
                "（Python 3.14 用户：会自动改用 pygame-ce，"
                "前提是先删掉旧的 .venv）\n\n"
                "—— 详细错误 ——\n")
        _report("塔防俄罗斯方块 · 启动失败", hint + tb)
        return 1

    # 2) 跑游戏
    sys.path.insert(0, ROOT)
    try:
        import main as game_main
        game_main.main()
    except SystemExit:
        raise
    except Exception:
        tb = traceback.format_exc()
        _report("塔防俄罗斯方块 · 运行出错", "游戏运行时发生异常：\n\n" + tb)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
