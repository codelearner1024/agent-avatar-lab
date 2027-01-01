# Animate Cool Clawd as a looping GIF: a highlight sweeps across the shades, Clawd pushes
# them up to blink with its real pixel eyes, then drops them back on with a bounce, and the
# corner glint goes "ting". It breathes the whole time. Sky studio backdrop.
#
# Usage: python3 gallery/avatars/claude/animate-cool-clawd.py <out.gif> [--size 512] [--ss 2] [--jobs 6] [--frames-dir DIR]
# Renders with render-cool-clawd.py (same scene and lights, via its animation hooks).
import argparse
import contextlib
import importlib.util
import io
import math
import os
import sys
import time
from multiprocessing import Pool

import numpy as np
from PIL import Image

sys.dont_write_bytecode = True   # keep __pycache__ out of this folder (it is published)
HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location('render_cool_clawd', os.path.join(HERE, 'render-cool-clawd.py'))
ccr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ccr)

N = 48            # frames per loop
FRAME_MS = 60     # 48 x 60 ms = 2.9 s
LIFT = 2.35       # shades pushed up this far uncover the eyes (y 6..8)


def ease_out(t):
    return 1 - (1 - t) ** 3


def ease_in(t):
    return t ** 3


def pose(f):
    """Per-frame state: breathing scale, shades lift, eye openness, sweep x, glint strength."""
    breath = math.sin(2 * math.pi * 2 * f / N)                  # two breaths per loop
    thump = math.exp(-((f - 34.5) / 1.3) ** 2)                  # squash as the shades land
    body = (1 - 0.006 * breath + 0.012 * thump, 1 + 0.012 * breath - 0.03 * thump)
    if f < 10:
        dy = 0.0
    elif f < 16:
        dy = LIFT * ease_out((f - 9) / 6)                       # push the shades up
    elif f < 28:
        dy = LIFT                                              # look over them
    elif f < 34:
        dy = LIFT - (LIFT + 0.18) * ease_in((f - 27) / 6)       # drop them back on
    elif f < 38:
        dy = -0.18 * (1 - ease_out((f - 33) / 4))               # and settle
    else:
        dy = 0.0
    eyes = {21: 0.35, 22: 0.08, 23: 0.4}.get(f, 1.0)            # blink while the shades are up
    sweep = -9.0 + 18.0 * (f - 1) / 7 if 1 <= f <= 8 else None  # highlight across the lenses
    glint = {34: 0.5, 35: 1.3, 36: 1.7, 37: 1.3, 38: 0.85, 39: 0.5, 40: 0.2}.get(f, 0.0)   # ting!
    return body, dy, eyes, sweep, glint


def render_frame(job):
    f, size, ss, frames_dir = job
    body, dy, eyes, sweep, glint = pose(f)
    ccr.TH = ccr.THEMES['sky']
    # one fixed, roomier bounding box for every frame: fits the lifted shades and the breathing
    ccr.AABB_MIN = np.array([-8.6, -0.05, -ccr.HZ - 0.3], np.float32)
    ccr.AABB_MAX = np.array([8.6, 13.2, ccr.GZ1 + 0.3], np.float32)
    ccr.BODY_S, ccr.SHADE_DY, ccr.EYES, ccr.SWEEP, ccr.GLINT_K = body, dy, eyes, sweep, glint
    with contextlib.redirect_stdout(io.StringIO()):
        img, glint_at = ccr.render(size * ss, yaw=22.0, pitch=9.0, dist=39.0, fov=24.0)
        im = ccr.post(img, size, glint_at)
    path = os.path.join(frames_dir, f'frame-{f:02d}.png')
    im.save(path)
    return path


def build_gif(paths, out):
    frames = [Image.open(p).convert('RGB') for p in paths]
    w, h = frames[0].size
    # one palette for the whole loop, so the static backdrop never flickers between frames
    step = max(1, len(frames) // 12)
    sample = frames[::step]
    mosaic = Image.new('RGB', (w, h * len(sample)))
    for k, fr in enumerate(sample):
        mosaic.paste(fr, (0, k * h))
    pal = mosaic.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    # a fixed 4x4 Bayer pattern breaks up gradient banding; being fixed, it cannot flicker
    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16 - 0.47
    tile = np.tile(bayer, (h // 4 + 1, w // 4 + 1))[:h, :w, None] * 3.0
    q = [Image.fromarray(np.clip(np.asarray(fr, np.float32) + tile, 0, 255).astype(np.uint8)).quantize(palette=pal, dither=Image.Dither.NONE)
         for fr in frames]
    q[0].save(out, save_all=True, append_images=q[1:], duration=FRAME_MS, loop=0, disposal=1, optimize=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--size', type=int, default=512)
    ap.add_argument('--ss', type=int, default=2)
    ap.add_argument('--jobs', type=int, default=6)
    ap.add_argument('--frames-dir', default=None)
    a = ap.parse_args()
    frames_dir = a.frames_dir or os.path.splitext(a.out)[0] + '-frames'
    os.makedirs(frames_dir, exist_ok=True)
    t = time.time()
    with Pool(a.jobs) as pool:
        paths = pool.map(render_frame, [(f, a.size, a.ss, frames_dir) for f in range(N)])
    print(f'rendered {N} frames in {time.time() - t:.0f}s')
    build_gif(paths, a.out)
    print(f'saved {a.out} ({os.path.getsize(a.out) / 1e6:.1f} MB, {N} frames x {FRAME_MS} ms)')


if __name__ == '__main__':
    main()
