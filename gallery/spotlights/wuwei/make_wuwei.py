# Wuwei, the red-panda pet, as a crisp 512 px looping GIF and a cover PNG for Agent Avatar Lab.
#
# The Codex pet spritesheet only stores 192x208 frames. This script goes back to the
# full-size renders that the Codex hatch-pet run drew before shrinking them: the idle strip
# (breathing and blinking), the waving strip and the canonical base pose, each on a flat
# magenta background. It keys out the magenta, cleans the magenta spill off the fur edges,
# lines the poses up, and lays them out at 512 px: breathe, blink, then wave hello, and loop.
# The jade charm on the collar glows softly, as in the pet's description.
#
# Usage: python3 make_wuwei.py <hatch-pet work dir> [--out-dir .]
#   <hatch-pet work dir> is the run's work/wuwei-pet folder (holds decoded/ and references/).
# Writes wuwei-512.gif (transparent, loops), wuwei-512.webp (same loop, soft edges),
# wuwei-cover-512.png and wuwei-cover-1024.png (transparent stills of the base pose).
# Needs Python 3, numpy and Pillow.
import argparse
import os

import numpy as np
from PIL import Image, ImageFilter

F = np.float32
SIZE = 512


def key_magenta(img):
    """RGBA float arrays (0..1) from an RGB render on a flat magenta background."""
    a = np.asarray(img.convert('RGB'), F) / 255
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    # background colour: median of the border pixels
    border = np.concatenate([a[:8].reshape(-1, 3), a[-8:].reshape(-1, 3), a[:, :8].reshape(-1, 3), a[:, -8:].reshape(-1, 3)])
    bg = np.median(border, axis=0)
    mag = np.minimum(r, b) - g                           # ~1 on magenta, <= 0 on the pet's colours
    bg_mag = float(min(bg[0], bg[2]) - bg[1])
    alpha = 1 - np.clip((mag - 0.18) / (bg_mag * 0.75 - 0.18), 0, 1)
    alpha = np.asarray(Image.fromarray((alpha * 255).astype(np.uint8)).filter(ImageFilter.MedianFilter(3)), F) / 255
    # un-mix the background from edge pixels, then clamp any remaining magenta cast
    eps = np.maximum(alpha, 0.05)[..., None]
    fg = np.clip((a - (1 - alpha[..., None]) * bg) / eps, 0, 1)
    m = np.minimum(fg[..., 0], fg[..., 2])
    spill = np.clip(m - fg[..., 1], 0, None)
    fg[..., 0] -= spill
    fg[..., 2] -= spill
    return np.clip(fg, 0, 1), alpha


def components(mask):
    """Label 8-connected blobs of a boolean mask (no scipy here): returns labels and sizes."""
    from collections import deque
    h, w = mask.shape
    labels = np.zeros((h, w), np.int32)
    sizes = [0]
    for y0, x0 in zip(*np.nonzero(mask)):
        if labels[y0, x0]:
            continue
        n = len(sizes)
        labels[y0, x0] = n
        q, count = deque([(y0, x0)]), 0
        while q:
            y, x = q.popleft()
            count += 1
            for dy in (-1, 0, 1):
                for dx in (-1, 0, 1):
                    yy, xx = y + dy, x + dx
                    if 0 <= yy < h and 0 <= xx < w and mask[yy, xx] and not labels[yy, xx]:
                        labels[yy, xx] = n
                        q.append((yy, xx))
        sizes.append(count)
    return labels, sizes


def _filter(mask, f):
    return np.asarray(Image.fromarray(mask.astype(np.uint8) * 255).filter(f), np.uint8) > 127


def seam_split(comp):
    """Split one blob holding two touching poses along the top-to-bottom seam that crosses
    the fewest blob pixels (dynamic programming, like seam carving). Returns a mask of the
    left part."""
    h, w = comp.shape
    ys, xs = np.nonzero(comp)
    x0, x1 = xs.min(), xs.max() + 1
    lo, hi = x0 + int(0.2 * (x1 - x0)), x0 + int(0.8 * (x1 - x0))
    cost = comp[:, lo:hi].astype(F)
    acc = cost.copy()
    for y in range(1, h):
        prev = acc[y - 1]
        left = np.concatenate([[np.inf], prev[:-1]])
        right = np.concatenate([prev[1:], [np.inf]])
        acc[y] += np.minimum(prev, np.minimum(left, right))
    seam = np.zeros(h, np.int32)
    seam[-1] = int(np.argmin(acc[-1]))
    for y in range(h - 2, -1, -1):
        c = seam[y + 1]
        cands = [(acc[y, x], x) for x in (c - 1, c, c + 1) if 0 <= x < hi - lo]
        seam[y] = min(cands)[1]
    cols = np.arange(w)[None, :]
    return comp & (cols < (seam + lo)[:, None])


def separate_touching(mask, count):
    """Poses whose tail and ear touch form one blob: split the widest blob along its cheapest
    seam until there are `count` poses."""
    labels, sizes = components(mask)
    keep = [i for i in range(1, len(sizes)) if sizes[i] >= 0.25 * max(sizes[1:])]
    parts = [labels == i for i in keep]
    while len(parts) < count:
        widths = [np.ptp(np.nonzero(p)[1]) for p in parts]
        k = int(np.argmax(widths))
        left = seam_split(parts[k])
        parts[k:k + 1] = [left, parts[k] & ~left]
    labels = np.zeros(mask.shape, np.int32)
    for n, p in enumerate(parts, start=1):
        labels[p] = n
    return labels, [0] + [int(p.sum()) for p in parts]


def split_strip(fg, alpha, count, step=3):
    """The `count` poses of a horizontal strip, left to right, each cropped to its own blob.

    Blobs are found on a 1/step-scale mask; stray bits of neighbouring poses are dropped."""
    small = alpha[::step, ::step] > 0.5
    labels, sizes = components(small)
    big = lambda sz: [i for i in range(1, len(sz)) if sz[i] >= 0.25 * max(sz[1:])]
    if len(big(sizes)) < count:
        labels, sizes = separate_touching(small, count)
    order = sorted(big(sizes), key=lambda i: -sizes[i])[:count]
    if len(order) < count:
        raise SystemExit(f'expected {count} separate poses, found {len(order)}')
    order.sort(key=lambda i: np.nonzero(labels == i)[1].mean())
    out = []
    for i in order:
        keep = np.kron(labels == i, np.ones((step, step), bool))[: alpha.shape[0], : alpha.shape[1]]
        keep = np.asarray(Image.fromarray(keep.astype(np.uint8) * 255).filter(ImageFilter.MaxFilter(2 * step + 1)), bool)
        al = np.where(keep, alpha, 0)
        ys, xs = np.nonzero(al > 0.02)
        y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
        out.append((fg[y0:y1, x0:x1], al[y0:y1, x0:x1]))
    return out


def head_centre_x(alpha):
    # horizontal centre of the top 35% of the silhouette (ears and head), which does not
    # wander when the tail or a waving paw moves
    h = alpha.shape[0]
    top = alpha[: int(h * 0.35)]
    xs = np.nonzero(top.sum(axis=0) > 0.5)[0]
    weights = top.sum(axis=0)[xs]
    return float((xs * weights).sum() / weights.sum())


def charm_glow(fg, alpha, strength):
    """Brighten the jade charm: saturated green pixels, softened into a small glow."""
    r, g, b = fg[..., 0], fg[..., 1], fg[..., 2]
    green = np.clip((g - np.maximum(r, b) - 0.12) * 4, 0, 1) * (alpha > 0.9)
    h = alpha.shape[0]
    green[: int(h * 0.3)] = 0                          # ignore the eyes, which are green too
    if green.max() <= 0 or strength <= 0:
        return fg
    halo = np.asarray(Image.fromarray((green * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(max(2, h / 90))), F) / 255
    glow = np.clip(green * 0.9 + halo * 1.6, 0, 1)[..., None] * strength
    tint = np.array([0.55, 1.0, 0.75], F)
    out = fg + glow * tint * (1 - fg) * 0.9
    return np.clip(out, 0, 1)


def place(fg, alpha, scale, anchor_x, size=SIZE, feet_y=0.93):
    """Resize a pose (premultiplied) and put its head centre at anchor_x and feet at feet_y."""
    h, w = alpha.shape
    nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
    pm = np.dstack([fg * alpha[..., None], alpha])
    im = Image.fromarray((pm * 255 + 0.5).astype(np.uint8), 'RGBA').resize((nw, nh), Image.LANCZOS)
    canvas = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    x = round(size / 2 - anchor_x * scale)
    y = round(size * feet_y - nh)
    canvas.paste(im, (x, y))
    arr = np.asarray(canvas, F) / 255
    a = arr[..., 3]
    rgb = np.where(a[..., None] > 0, arr[..., :3] / np.maximum(a, 1e-6)[..., None], 0)
    return np.clip(rgb, 0, 1), a


def to_rgba_image(rgb, a):
    return Image.fromarray((np.dstack([rgb, a]) * 255 + 0.5).astype(np.uint8), 'RGBA')


def save_gif(frames, durations, path):
    """Transparent GIF: one shared palette, a fixed Bayer pattern (no flicker), 1-bit alpha."""
    size = frames[0][0].shape[0]
    bayer = (np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], F) / 16 - 0.47) * (3.0 / 255)
    tile = np.tile(bayer, (size // 4 + 1, size // 4 + 1))[:size, :size, None]
    opaque = []
    for rgb, a in frames:
        opaque.append(np.clip(rgb + tile, 0, 1))
    # palette from the opaque pixels of every third frame
    sample = np.concatenate([o[a > 0.5] for (o, (_, a)) in list(zip(opaque, frames))[::3]])
    side = int(np.ceil(np.sqrt(len(sample))))
    pad = np.zeros((side * side, 3), F)
    pad[: len(sample)] = sample
    pal_src = Image.fromarray((pad.reshape(side, side, 3) * 255).astype(np.uint8), 'RGB')
    pal = pal_src.quantize(colors=255, method=Image.Quantize.MEDIANCUT)
    out = []
    for o, (_, a) in zip(opaque, frames):
        q = Image.fromarray((o * 255 + 0.5).astype(np.uint8), 'RGB').quantize(palette=pal, dither=Image.Dither.NONE)
        idx = np.asarray(q).copy()
        idx[a < 0.5] = 255                              # index 255 is the transparent colour
        p = Image.fromarray(idx.astype(np.uint8), 'P')
        p.putpalette(pal.getpalette()[:255 * 3] + [0, 0, 0])
        out.append(p)
    out[0].save(path, save_all=True, append_images=out[1:], duration=durations, loop=0, disposal=2,
                transparency=255, optimize=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('work_dir')
    ap.add_argument('--out-dir', default='.')
    a_ = ap.parse_args()
    D, O = a_.work_dir, a_.out_dir
    os.makedirs(O, exist_ok=True)

    poses = {}
    for name, count in (('idle', 6), ('waving', 4)):
        fg, al = key_magenta(Image.open(os.path.join(D, 'decoded', f'{name}.png')))
        poses[name] = split_strip(fg, al, count)
    base_fg, base_al = key_magenta(Image.open(os.path.join(D, 'references', 'canonical-base.png')))
    base = split_strip(base_fg, base_al, 1)[0]

    # one scale per strip, so the standing poses come out the same height (460 px)
    target_h = SIZE * 0.86
    s_idle = target_h / np.median([p[1].shape[0] for p in poses['idle']])
    s_wave = target_h / np.mean([poses['waving'][0][1].shape[0], poses['waving'][3][1].shape[0]])

    def frame(p, s, glow):
        fg, al = p
        fg = charm_glow(fg, al, glow)
        return place(fg, al, s, head_centre_x(al))

    # Idle poses 4 and 5 overlap each other in the source strip (a tail is drawn over the
    # next pose's cheek), so the loop uses idle poses 0-3: breathe, blink, breathe, then wave
    # hello and settle. 12 frames, about 2 s.
    seq, durs = [], []
    for k, dur, glow in ((0, 180, 0.15), (1, 160, 0.3), (2, 130, 0.45), (3, 160, 0.55), (1, 160, 0.4), (0, 180, 0.25)):
        seq.append(frame(poses['idle'][k], s_idle, glow))
        durs.append(dur)
    for k, dur in ((0, 130, ), (1, 110), (2, 170), (1, 110), (2, 170), (3, 170)):
        seq.append(frame(poses['waving'][k], s_wave, 0.2))
        durs.append(dur)

    save_gif(seq, durs, os.path.join(O, 'wuwei-512.gif'))
    imgs = [to_rgba_image(rgb, al) for rgb, al in seq]
    try:
        imgs[0].save(os.path.join(O, 'wuwei-512.webp'), save_all=True, append_images=imgs[1:], duration=durs,
                     loop=0, lossless=False, quality=90, method=6)
    except Exception as e:                              # Pillow built without animated WebP
        print('skipped webp:', e)

    for size in (512, 1024):
        rgb, al = place(charm_glow(*base, 0.35), base[1], size * 0.88 / base[1].shape[0], head_centre_x(base[1]), size, 0.94)
        to_rgba_image(rgb, al).save(os.path.join(O, f'wuwei-cover-{size}.png'), optimize=True)
    print('frames', len(seq), 'loop ms', sum(durs))


if __name__ == '__main__':
    main()
