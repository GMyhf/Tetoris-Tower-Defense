# -*- coding: utf-8 -*-
"""录制运行视频（第二版）：更强的演示阵容，能撑住 Boss 战。"""
import os
import sys

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import imageio  # noqa: E402
import numpy as np  # noqa: E402
import pygame  # noqa: E402

import game.view as V  # noqa: E402
from game import config as C, pieces  # noqa: E402
from main import Game  # noqa: E402

FPS = 30
O = ((0, 0), (1, 0), (0, 1), (1, 1))


def bot_step(g):
    if g.phase == "pick" and g.piece is None:
        afford = [j for j, ch in enumerate(g.choices) if g.gold >= ch["cost"]]
        if not afford:
            return
        dmg = [k for k in afford if g.choices[k]["piece"].kind != "heal"]
        j = min(dmg or afford, key=lambda k: g.choices[k]["cost"])
        g.confirm_choice(j)
        if g.piece is not None:
            p = g.piece
            best = None
            for x in range(C.BUILD_X0, C.BUILD_X1 + 1):
                r = g.board.simulate_landing(p.cells, x, 0, p.kind)
                if not r["ok"]:
                    continue
                tops = [y for (cx, y) in g.board.blocks if cx == x]
                sc = (min(tops) if tops else C.PLATFORM_ROW) + (
                    10 if r.get("merge") else 0)
                if best is None or sc > best[0]:
                    best = (sc, r)
            if best:
                p.x, p.y = best[1]["x"], best[1]["y"]
                g._settle()
            else:
                g.piece = None
                g.phase = "pick"
                g.piece_cost = 0


def build_board(g):
    """铺两排高级塔，视觉上饱满，也扛得住第 10 波 Boss。"""
    kinds = ["rifle", "flamer", "frost", "tesla", "sniper", "catapult"]
    row = C.PLATFORM_ROW - 1
    n = 0
    for y in (row, row - 2):
        for i, kind in enumerate(kinds):
            x = C.PLATFORM_X0 + i * 2
            if x + 1 > C.BUILD_X1:
                break
            g.board.place(pieces.Piece("O", O, kind, star=5 if y == row else 4),
                          x, y)
            n += 1
    g.combat.clears = 12          # 让消行倍率和 HUD 都有内容


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "运行视频.mp4"
    seconds = float(sys.argv[2]) if len(sys.argv) > 2 else 60.0
    fps = FPS
    total = int(seconds * fps)
    title_frames = int(2.0 * fps)

    g = Game(seed=11)
    g.endless = True

    writer = imageio.get_writer(out, fps=fps, codec="libx264", quality=8,
                                pixelformat="yuv420p", ffmpeg_log_level="error")
    step = 1.0 / fps
    try:
        for i in range(title_frames):
            V.draw_title(g.screen, i * step, g.diff_key, True)
            buf = pygame.image.tostring(g.screen, "RGB")
            writer.append_data(np.frombuffer(buf, dtype=np.uint8).reshape(
                C.HEIGHT, C.WIDTH, 3))

        g.start_game()
        build_board(g)
        g.gold = 3000                 # 让机器人能持续买块，画面一直在动
        g.combat.skip_to(9, prep=3.0)

        for i in range(total - title_frames):
            if i % 2 == 0:
                bot_step(g)
            g.update(step)
            g.draw()
            buf = pygame.image.tostring(g.screen, "RGB")
            writer.append_data(np.frombuffer(buf, dtype=np.uint8).reshape(
                C.HEIGHT, C.WIDTH, 3))
            if i % (fps * 5) == 0:
                print(f"  {2 + i / fps:5.1f}s  第 {g.combat.wave} 波  "
                      f"血量 {g.combat.hp:.0f}  怪 {len(g.combat.monsters)}",
                      flush=True)
    finally:
        writer.close()
        pygame.quit()
    print(f"写出 {out}  {seconds:.0f} 秒  {os.path.getsize(out)/1024/1024:.1f} MB")


if __name__ == "__main__":
    main()
