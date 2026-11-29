# -*- coding: utf-8 -*-
"""一键装环境：挑一个合适的 Python、建 venv、装依赖、验证。

被 启动游戏.bat 调用，也可以手动跑：
    python setup_env.py
    python setup_env.py --force     # 删掉旧 venv 重建

为什么要挑解释器：
    pygame 官方版只提供到 Python 3.13 的预编译包（cp313）。
    在 3.14 上安装会退化成源码编译（需要 SDL2 开发库），基本必失败。
    所以这里优先找 3.12 / 3.13；实在只有 3.14+ 就改装 pygame-ce（API 兼容）。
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
    env["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"   # 别让 pygame 的欢迎语混进输出
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env=env, **kw)


def find_python():
    """返回 (命令列表, 版本元组, 版本字符串)。"""
    best = None
    for cand in CANDIDATES:
        try:
            r = run(cand + ["-c", "import sys;print('%d.%d.%d' % sys.version_info[:3])"])
        except FileNotFoundError:
            continue
        if r.returncode != 0 or not r.stdout.strip():
            continue
        ver = r.stdout.strip()
        parts = tuple(int(x) for x in ver.split("."))
        # 优先 3.12 / 3.13（wheel 最全），其次其它 3.x
        score = 0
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


def main():
    force = "--force" in sys.argv

    print("=" * 56)
    print(" 塔防俄罗斯方块 · 环境安装")
    print("=" * 56)

    if force and os.path.isdir(VENV):
        import shutil
        print("[0/3] 删除旧的 .venv ...")
        shutil.rmtree(VENV, ignore_errors=True)

    if os.path.exists(VENV_PY):
        print("[1/3] 已有 .venv，跳过创建")
    else:
        got = find_python()
        if got is None:
            print("[错误] 找不到 Python 3.10 以上版本。")
            print("       请先安装 Python 3.12 或 3.13：https://www.python.org/downloads/")
            print("       安装时务必勾选 “Add Python to PATH”。")
            return 1
        cmd, parts, ver = got
        print(f"[1/3] 找到 Python {ver}（{' '.join(cmd)}）")
        if parts >= (3, 14):
            print("      注意：Python 3.14 没有 pygame 官方预编译包，")
            print("            将自动改用 pygame-ce（API 相同，import pygame 不变）。")
        print("[2/3] 创建虚拟环境 .venv ...")
        r = run(cmd + ["-m", "venv", VENV], cwd=ROOT)
        if r.returncode != 0:
            print("[错误] 创建虚拟环境失败：")
            print(r.stdout + r.stderr)
            return 1

    print("[3/3] 安装依赖 ...")
    r = run([VENV_PY, "-m", "pip", "install", "--upgrade", "pip", "-q"], cwd=ROOT)
    # 先只允许预编译包：需要编译说明环境不匹配，早些失败比编一半崩更好
    r = run([VENV_PY, "-m", "pip", "install", "--only-binary=:all:",
             "-r", "requirements.txt"], cwd=ROOT)
    if r.returncode != 0:
        print("      预编译包安装失败，重试（允许源码编译）...")
        r = run([VENV_PY, "-m", "pip", "install", "-r", "requirements.txt"], cwd=ROOT)
    if r.returncode != 0:
        print("[错误] 依赖安装失败：")
        tail = (r.stdout + r.stderr).strip().splitlines()
        print("\n".join(tail[-15:]))
        print()
        print("常见原因：")
        print("  · Python 版本太新（3.14+）：官方 pygame 没有预编译包")
        print("  · 网络问题：可加国内镜像")
        print("    .venv\\Scripts\\python.exe -m pip install -r requirements.txt "
              "-i https://pypi.tuna.tsinghua.edu.cn/simple")
        return 1

    r = run([VENV_PY, "-c", "import pygame, sys; print(sys.version.split()[0], "
                            "pygame.version.ver)"], cwd=ROOT)
    if r.returncode != 0:
        print("[错误] pygame 安装后无法导入：")
        print(r.stdout + r.stderr)
        return 1

    print()
    print("完成！Python", r.stdout.strip())
    print("以后双击 启动游戏.bat 即可开玩。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
