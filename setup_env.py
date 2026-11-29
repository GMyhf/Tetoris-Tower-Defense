# -*- coding: utf-8 -*-
"""一键装环境：挑解释器、建 venv、装依赖、验证。

用法：
    python setup_env.py            装/修环境
    python setup_env.py --verify   只检查（快，给启动脚本用）
    python setup_env.py --force    删掉旧 venv 重建

为什么挑解释器：
    pygame 官方版只提供到 Python 3.13 的预编译包。
    3.14 上安装会退化成源码编译（需要 SDL2 开发库），基本必失败。
    所以优先 3.12 / 3.13；只有更高版本时就改装 pygame-ce（API 兼容）。
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
VENV = os.path.join(ROOT, ".venv")
VENV_PY = os.path.join(VENV, "Scripts", "python.exe")

CANDIDATES = [
    ["py", "-3.13"],
    ["py", "-3.12"],
    ["py", "-3.11"],
    ["py", "-3.10"],
    ["py", "-3"],
    ["python"],
    ["python3"],
]


def run(cmd, **kw):
    env = dict(os.environ)
    env["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, **kw)


def venv_ok():
    """venv 存在且能 import pygame。"""
    if not os.path.exists(VENV_PY):
        return False
    r = run([VENV_PY, "-c", "import pygame"])
    return r.returncode == 0


def find_python():
    best = None
    for cand in CANDIDATES:
        try:
            r = run(cand + ["-c", "import sys;print('%d.%d.%d' % sys.version_info[:3])"])
        except FileNotFoundError:
            continue
        if r.returncode != 0 or not r.stdout.strip():
            continue
        ver = r.stdout.strip()
        try:
            parts = tuple(int(x) for x in ver.split("."))
        except ValueError:
            continue
        if parts >= (3, 14):
            score = 1
        elif parts >= (3, 12):
            score = 3
        elif parts >= (3, 10):
            score = 2
        else:
            continue
        if best is None or score > best[0]:
            best = (score, cand, parts, ver)
    if best is None:
        return None
    return best[1], best[2], best[3]


def verify():
    if venv_ok():
        r = run([VENV_PY, "-c", "import pygame;print(pygame.version.ver)"])
        print(f"环境正常（pygame {r.stdout.strip()}）")
        return 0
    print("环境不完整：pygame 无法导入")
    return 1


def main():
    if "--verify" in sys.argv:
        return verify()

    force = "--force" in sys.argv

    print("=" * 56)
    print(" 塔防俄罗斯方块 · 环境安装")
    print("=" * 56)

    if force and os.path.isdir(VENV):
        import shutil
        print("[0/3] 删除旧的 .venv ...")
        shutil.rmtree(VENV, ignore_errors=True)

    # venv 存在但依赖坏了 → 保留 venv，只重装依赖（第 2 步会跳过）
    if venv_ok():
        print("[1/3] 环境已就绪")
        print("[2/3] 跳过")
        print("[3/3] 跳过")
        r = run([VENV_PY, "-c", "import pygame;print(pygame.version.ver)"])
        print()
        print(f"Python {sys.version.split()[0]} / pygame {r.stdout.strip()}")
        return 0

    if os.path.exists(VENV_PY):
        print("[1/3] 发现不完整的 .venv，保留它、重新安装依赖")
    else:
        got = find_python()
        if got is None:
            print("[错误] 找不到 Python 3.10 以上版本。")
            print("       请安装 Python 3.12 或 3.13：https://www.python.org/downloads/")
            print("       安装时务必勾选 “Add Python to PATH”。")
            return 1
        cmd, parts, ver = got
        print(f"[1/3] 找到 Python {ver}（{' '.join(cmd)}）")
        if parts >= (3, 14):
            print("      注意：3.14 没有 pygame 官方预编译包，将使用 pygame-ce")
        if os.path.isdir(VENV):
            import shutil
            shutil.rmtree(VENV, ignore_errors=True)
        print("[2/3] 创建虚拟环境 .venv ...")
        r = run(cmd + ["-m", "venv", VENV], cwd=ROOT)
        if r.returncode != 0:
            print("[错误] 创建虚拟环境失败：")
            print((r.stdout + r.stderr)[-1500:])
            return 1

    print("[3/3] 安装依赖 ...")
    run([VENV_PY, "-m", "pip", "install", "--upgrade", "pip", "-q"], cwd=ROOT)
    # 先只允许预编译包：需要编译说明环境不匹配，早点失败比编一半崩好
    r = run([VENV_PY, "-m", "pip", "install", "--only-binary=:all:",
             "-r", "requirements.txt"], cwd=ROOT)
    if r.returncode != 0:
        print("      预编译包安装失败，重试（允许源码编译）...")
        r = run([VENV_PY, "-m", "pip", "install", "-r", "requirements.txt"], cwd=ROOT)
    if r.returncode != 0:
        print("[错误] 依赖安装失败，最后几行：")
        lines = (r.stdout + r.stderr).strip().splitlines()
        print("\n".join(lines[-15:]))
        print()
        print("常见原因：")
        print("  · Python 版本太新（3.14+）：官方 pygame 没有预编译包")
        print("  · 网络问题，可换镜像：")
        print("    .venv\\Scripts\\python.exe -m pip install -r requirements.txt "
              "-i https://pypi.tuna.tsinghua.edu.cn/simple")
        return 1

    if not venv_ok():
        r = run([VENV_PY, "-c", "import pygame"])
        print("[错误] 依赖装完了但 pygame 仍然导入失败：")
        print((r.stdout + r.stderr)[-1500:])
        return 1

    r = run([VENV_PY, "-c", "import pygame;print(pygame.version.ver)"])
    print()
    print(f"完成！pygame {r.stdout.strip()}")
    print("以后双击 启动游戏.bat 即可开玩。")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    sys.exit(main())
