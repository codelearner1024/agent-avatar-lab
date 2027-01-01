# Preview avatar candidates in context: paste them into a real screenshot of Orca's Bots
# sidebar, in place of this bot's current avatar, and lay the results out side by side.
#
# Usage: python3 gallery/avatars/claude/sidebar-composite.py <screenshot.png> <out.png> <label=image.png | label=current>...
#        [--avatar avatar.png] [--x 65] [--size 38]
#
# Take the screenshot in the background (never --restore-window):
#   orca computer list-windows --app com.stablyai.orca --json
#   orca computer get-app-state --app com.stablyai.orca --window-id <id> --query claude --max-elements 3 --json
# and copy result.screenshot.path. At scale 1 the sidebar avatars are 38 px tiles at x=65.
# The tile is found by matching the current avatar.png down that column. No scipy (it is broken
# against numpy 2 in this Python).
import argparse

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument('shot')
ap.add_argument('out')
ap.add_argument('pairs', nargs='+')
ap.add_argument('--avatar', default='avatar.png')
ap.add_argument('--x', type=int, default=65)
ap.add_argument('--size', type=int, default=38)
a_ = ap.parse_args()

shot = Image.open(a_.shot).convert('RGB')
a = np.asarray(shot).astype(np.float32)
H, W = a.shape[:2]
S, X = a_.size, a_.x

# find the row: best match of the current avatar (inner 70% to ignore the rounded corners)
tpl = np.asarray(Image.open(a_.avatar).convert('RGB').resize((S, S), Image.LANCZOS), np.float32)
k0, k1 = int(S * 0.15), int(S * 0.85)
inner = tpl[k0:k1, k0:k1]
best = None
for y in range(0, H - S):
    patch = a[y + k0:y + k1, X + k0:X + k1]
    err = float(np.mean((patch - inner) ** 2))
    if best is None or err < best[0]:
        best = (err, y)
err, y0 = best
print(f'avatar tile at x={X} y={y0} (rms {err ** 0.5:.1f})')
x0, x1, y1 = X, X + S, y0 + S

# tile shape: differs from the row background; fill each row between its outermost pixels
pad = 4
Y0, Y1, X0, X1 = y0 - pad, y1 + pad, x0 - pad, x1 + pad
bg = a[(y0 + y1) // 2 - 2:(y0 + y1) // 2 + 3, x1 + 8:x1 + 13].reshape(-1, 3).mean(axis=0)
diff = np.abs(a[Y0:Y1, X0:X1] - bg).max(axis=2) > 14
solid = np.zeros_like(diff)
for r in range(diff.shape[0]):
    xs = np.nonzero(diff[r])[0]
    if xs.size:
        solid[r, xs.min():xs.max() + 1] = True
ys, xs = np.nonzero(solid)
ty0, ty1, tx0, tx1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
m = Image.fromarray((solid * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.55))
alpha = (np.asarray(m, np.float32) / 255)[..., None]

row_h = 58
cy0, cy1 = max(0, y0 - int(2.2 * row_h)), min(H, y1 + int(3.2 * row_h))
try:
    font = ImageFont.load_default(size=26)
except TypeError:
    font = ImageFont.load_default()
tiles = []
for pair in a_.pairs:
    label, path = pair.split('=', 1)
    img = a.copy()
    if path != 'current':
        cand = Image.open(path).convert('RGB').resize((tx1 - tx0, ty1 - ty0), Image.LANCZOS)
        layer = img[Y0:Y1, X0:X1].copy()
        layer[ty0:ty1, tx0:tx1] = np.asarray(cand, np.float32)
        img[Y0:Y1, X0:X1] = img[Y0:Y1, X0:X1] * (1 - alpha) + layer * alpha
    crop = Image.fromarray(np.clip(img[cy0:cy1, 48:350], 0, 255).astype(np.uint8))
    crop = crop.resize((crop.width * 2, crop.height * 2), Image.LANCZOS)
    t = Image.new('RGB', (crop.width, crop.height + 44), (255, 255, 255))
    ImageDraw.Draw(t).text((12, 8), label, fill=(24, 24, 27), font=font)
    t.paste(crop, (0, 44))
    tiles.append(t)

cw, ch = tiles[0].size
ncol = min(2, len(tiles))
nrow = (len(tiles) + ncol - 1) // ncol
sheet = Image.new('RGB', (ncol * cw + (ncol - 1) * 12, nrow * ch + (nrow - 1) * 12), (255, 255, 255))
for k, t in enumerate(tiles):
    sheet.paste(t, ((k % ncol) * (cw + 12), (k // ncol) * (ch + 12)))
sheet.save(a_.out)
print('saved', a_.out, sheet.size)
