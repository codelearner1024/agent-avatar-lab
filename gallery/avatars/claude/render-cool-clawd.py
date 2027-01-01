#!/usr/bin/env python3
# Render "Cool Clawd": Clawd, the Claude Code pixel mascot, as a 3D designer-toy figure
# wearing pixel "Deal With It" shades, lit like a product shot. Used as the claude bot's
# Orca avatar.
#
# Usage: python3 gallery/avatars/claude/render-cool-clawd.py <out.png> [--theme sky|ice|peach|cream|dark] [--size 1024] [--ss 2]
# Defaults (sky backdrop, --dist 39) reproduce the current avatar; --theme dark --dist 48 reproduces the first, dark one.
#
# Geometry is the Claude Code welcome-banner sprite in sprite units:
# 1 unit wide per quadrant pixel and 2 units tall (terminal cells are 1:2), extruded into 3D.
# World axes: X right, Y up (ground at Y=0), Z toward the front of the figure.
# Colour: clawd_body rgb(215,119,87) from the Claude Code theme.
# Renderer: numpy sphere-tracing of signed distance fields, soft shadows, ambient occlusion,
# key/fill/rim lights, a glossy floor reflection and bloom. No external 3D tools needed.
import argparse
import math
import time

import numpy as np
from PIL import Image, ImageFilter

F = np.float32


def srgb_to_lin(c):
    c = np.asarray(c, dtype=np.float64) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).astype(F)


def lin_to_srgb(x):
    x = np.clip(x, 0.0, 1.0)
    return np.where(x <= 0.0031308, 12.92 * x, 1.055 * np.power(x, 1 / 2.4) - 0.055)


BODY = srgb_to_lin((215, 119, 87))
SHADES = srgb_to_lin((12, 12, 15))
BG_DARK = srgb_to_lin((15, 14, 14))
TEAL = np.array([0.16, 0.70, 1.0], F)
EMBER = np.array([1.0, 0.40, 0.16], F)


def light_theme(center, edge, amb, rim=0.9, back=0.6):
    return dict(light=True, bg_center=srgb_to_lin(center), bg_edge=srgb_to_lin(edge), amb=np.array(amb, F),
                rim=rim, back=back, refl=0.10, glint_xy=(-5.95, 8.30), glint_scale=0.75,
                bloom_at=1.1, vignette=0.08, shoulder=0.9, shoulder_k=0.1, shadow_min=0.32)


# Backdrop themes. 'dark' is the first look (near-black with an orange glow); the light ones
# are pastel studio sweeps that sit better in Orca's light sidebar.
THEMES = {
    'dark': dict(light=False),
    'cream': light_theme((253, 250, 244), (236, 228, 214), (0.98, 0.93, 0.86)),   # warm ivory, like Claude's UI
    'peach': light_theme((255, 244, 236), (247, 212, 194), (1.0, 0.90, 0.84)),
    'sky': light_theme((244, 249, 253), (205, 224, 241), (0.86, 0.92, 1.0), rim=1.2),
    'ice': light_theme((240, 250, 251), (196, 230, 236), (0.86, 0.95, 1.0), rim=1.2),     # icy cyan, near the GROUP teal
}
TH = THEMES['dark']

HZ = 2.75                     # half depth of the body
GROOVES = False
GZ0, GZ1 = HZ - 0.12, HZ + 0.50
GZC, GZH = (GZ0 + GZ1) / 2, (GZ1 - GZ0) / 2

# ---------------------------------------------------------------- geometry (SDF)


def rbox(px, py, pz, c, b, r):
    qx = np.abs(px - c[0]) - (b[0] - r)
    qy = np.abs(py - c[1]) - (b[1] - r)
    qz = np.abs(pz - c[2]) - (b[2] - r)
    ox, oy, oz = np.maximum(qx, 0), np.maximum(qy, 0), np.maximum(qz, 0)
    return np.sqrt(ox * ox + oy * oy + oz * oz) + np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0) - r


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


LEGS = 'front'   # 'front' (4 legs, like the sprite) or 'both' (front and back rows)

# Animation hooks, set per frame by animate-cool-clawd.py. The defaults leave the static
# render untouched, byte for byte.
BODY_S = None    # (sx, sy): breathing squash and stretch about the ground
SHADE_DY = 0.0   # how far the shades are pushed up, in sprite units
EYES = None      # eye openness 0..1; the sprite's eyes are painted only when this is set
SWEEP = None     # x of the highlight band sweeping across the lenses
GLINT_K = None   # glint size and strength multiplier (0 hides it)


def local_xy(px, py):
    # sprite-space x, y of surface points: undo the breathing scale
    sx, sy = BODY_S or (1.0, 1.0)
    return px / sx, py / sy


def sd_body(px, py, pz):
    if BODY_S is None:
        return _sd_body(px, py, pz)
    sx, sy = BODY_S
    return _sd_body(px / sx, py / sy, pz / sx) * min(sx, sy)


def sd_shades(px, py, pz):
    if BODY_S is None and not SHADE_DY:
        return _sd_shades(px, py, pz)
    sx, sy = BODY_S or (1.0, 1.0)
    return _sd_shades(px / sx, py / sy - SHADE_DY, pz / sx) * min(sx, sy)


def _sd_body(px, py, pz):
    ax = np.abs(px)
    d = rbox(px, py, pz, (0.0, 6.0, 0.0), (6.0, 4.0, HZ), 0.55)              # head + torso, cols 3-14, rows 0-3
    arms = rbox(ax, py, pz, (6.8, 5.0, 0.0), (1.2, 1.0, 1.2), 0.38)          # row 2 arms, cols 1-2 / 15-16
    lx = np.minimum(np.abs(ax - 2.5), np.abs(ax - 4.5))                       # legs at cols 4, 6, 11, 13
    lz = np.abs(pz) if LEGS == 'both' else pz
    legs = rbox(lx, py, lz, (0.0, 1.25, HZ - 1.05), (0.5, 1.25, 0.62), 0.24)
    return smin(smin(d, arms, 0.35), legs, 0.3)


def _sd_shades(px, py, pz):
    # Pixel "Deal With It" shades on a 0.5-unit grid, covering the eyes at X=+-3.5, Y 6..8.
    ax = np.abs(px)
    r = 0.1
    d = rbox(ax, py, pz, (3.0, 8.28, GZC), (3.55, 0.28, GZH), r)              # top bar, X -6.55..6.55
    d = np.minimum(d, rbox(ax, py, pz, (3.5, 7.55, GZC), (2.5, 0.55, GZH), r))  # lenses X' 1..6
    d = np.minimum(d, rbox(ax, py, pz, (3.5, 6.8, GZC), (2.0, 0.3, GZH), r))    # X' 1.5..5.5
    d = np.minimum(d, rbox(ax, py, pz, (3.5, 6.3, GZC), (1.5, 0.3, GZH), r))    # X' 2..5
    tz0 = 0.1
    d = np.minimum(d, rbox(ax, py, pz, (6.25, 8.27, (tz0 + GZ1) / 2), (0.2, 0.22, (GZ1 - tz0) / 2), 0.08))  # temple arms
    return d


def scene(px, py, pz):
    return np.minimum(sd_body(px, py, pz), sd_shades(px, py, pz))


AABB_MIN = np.array([-8.2, -0.05, -HZ - 0.2], F)
AABB_MAX = np.array([8.2, 10.15, GZ1 + 0.15], F)

# ---------------------------------------------------------------- tracing


def march(o, dx, dy, dz, t, tmax, eps_k, ox=None, oy=None, oz=None):
    """Sphere-trace rays; o is a shared origin unless per-ray origins ox/oy/oz are given."""
    n = t.size
    hit = np.zeros(n, bool)
    idx = np.nonzero(t < tmax)[0]
    for _ in range(220):
        if idx.size == 0:
            break
        tt = t[idx]
        if ox is None:
            qx, qy, qz = o[0] + dx[idx] * tt, o[1] + dy[idx] * tt, o[2] + dz[idx] * tt
        else:
            qx, qy, qz = ox[idx] + dx[idx] * tt, oy[idx] + dy[idx] * tt, oz[idx] + dz[idx] * tt
        d = scene(qx, qy, qz)
        h = d < eps_k * tt
        hit[idx[h]] = True
        tt = tt + d * 0.95
        t[idx] = tt
        keep = ~(h | (tt > tmax[idx]))
        idx = idx[keep]
    return hit


def normals(px, py, pz, e=0.004):
    nx = np.zeros_like(px)
    ny = np.zeros_like(px)
    nz = np.zeros_like(px)
    for kx, ky, kz in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)):
        d = scene(px + kx * e, py + ky * e, pz + kz * e)
        nx += kx * d
        ny += ky * d
        nz += kz * d
    l = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-12
    return nx / l, ny / l, nz / l


def soft_shadow(px, py, pz, l, k=9.0, tmin=0.06, tmax=30.0):
    n = px.size
    res = np.ones(n, F)
    t = np.full(n, tmin, F)
    idx = np.arange(n)
    for _ in range(80):
        if idx.size == 0:
            break
        tt = t[idx]
        h = scene(px[idx] + l[0] * tt, py[idx] + l[1] * tt, pz[idx] + l[2] * tt)
        res[idx] = np.minimum(res[idx], k * h / tt)
        tt = tt + np.clip(h, 0.03, 0.6)
        t[idx] = tt
        keep = (res[idx] > 0.002) & (tt < tmax)
        idx = idx[keep]
    res = np.clip(res, 0, 1)
    return res * res * (3 - 2 * res)


def ambient_occlusion(px, py, pz, nx, ny, nz, step=0.32, count=5, falloff=0.72, strength=1.1, fn=scene):
    occ = np.zeros_like(px)
    sca = 1.0
    for i in range(count):
        h = 0.06 + step * i
        d = fn(px + nx * h, py + ny * h, pz + nz * h)
        occ += (h - d) * sca
        sca *= falloff
    return np.clip(1 - strength * occ, 0, 1)


def ray_aabb(o, dx, dy, dz, ox=None, oy=None, oz=None):
    org = (o[0], o[1], o[2]) if ox is None else (ox, oy, oz)
    t0 = np.full(dx.shape, -np.inf, F)
    t1 = np.full(dx.shape, np.inf, F)
    for a, v in enumerate((dx, dy, dz)):
        iv = 1.0 / np.where(np.abs(v) < 1e-9, 1e-9, v)
        ta = (AABB_MIN[a] - org[a]) * iv
        tb = (AABB_MAX[a] - org[a]) * iv
        t0 = np.maximum(t0, np.minimum(ta, tb))
        t1 = np.minimum(t1, np.maximum(ta, tb))
    return np.maximum(t0, 0).astype(F), t1.astype(F)


def normalize(v):
    v = np.asarray(v, F)
    return v / np.linalg.norm(v)

# ---------------------------------------------------------------- shading

KEY = normalize([-0.42, 0.80, 0.62])
RIM = normalize([0.90, 0.25, -0.45])
BACK = normalize([-0.85, 0.30, -0.45])
KEY_COL = np.array([1.0, 0.95, 0.88], F)
WARM_AMB = np.array([0.95, 0.66, 0.55], F)


def shade_surface(px, py, pz, nx, ny, nz, vx, vy, vz, cheap=False, glare=True):
    n = px.size
    if cheap:
        sh = np.ones(n, F)
        ao = ambient_occlusion(px, py, pz, nx, ny, nz, count=3)
    else:
        off = 0.02
        sh = soft_shadow(px + nx * off, py + ny * off, pz + nz * off, KEY)
        ao = ambient_occlusion(px, py, pz, nx, ny, nz)
    is_shades = sd_shades(px, py, pz) < sd_body(px, py, pz)
    ndl_raw = nx * KEY[0] + ny * KEY[1] + nz * KEY[2]
    ndl = np.clip(ndl_raw, 0, 1)
    ndv = np.clip(nx * vx + ny * vy + nz * vz, 0, 1)
    edge = (1 - ndv) ** 4
    n_rim = np.clip(nx * RIM[0] + ny * RIM[1] + nz * RIM[2], 0, 1)
    n_back = np.clip(nx * BACK[0] + ny * BACK[1] + nz * BACK[2], 0, 1)
    sky = 0.5 + 0.5 * ny
    hx, hy, hz = KEY[0] + vx, KEY[1] + vy, KEY[2] + vz
    hl = np.sqrt(hx * hx + hy * hy + hz * hz) + 1e-9
    ndh = np.clip((nx * hx + ny * hy + nz * hz) / hl, 0, 1)
    c = np.zeros((n, 3), F)

    b = ~is_shades
    if b.any():
        wrap = np.clip((ndl_raw[b] + 0.2) / 1.2, 0, 1)
        diff = (wrap * 1.10 * sh[b])[:, None] * KEY_COL
        if TH['light']:
            amb = ((0.26 + 0.22 * sky[b]) * (0.35 + 0.65 * ao[b]))[:, None] * TH['amb']   # bright studio: crevices stay lit
            bounce = (0.22 * np.clip(-ny[b], 0, 1) * ao[b])[:, None] * TH['bg_center']
        else:
            amb = ((0.17 + 0.13 * sky[b]) * ao[b])[:, None] * WARM_AMB
            bounce = (0.12 * np.clip(-ny[b], 0, 1) * ao[b])[:, None] * BODY
        lit = BODY[None, :] * (diff + amb + bounce)
        if GROOVES:
            bx_, by_, bz_ = px[b], py[b], pz[b]
            w = 0.045
            def line(q, period):
                f = q / period
                return np.exp(-((f - np.round(f)) * period / w) ** 2)
            gxl = line(bx_, 1.0) * (1 - np.abs(nx[b]))
            gyl = line(by_, 2.0) * (1 - np.abs(ny[b]))
            gzl = line(bz_ - HZ, 1.0) * (1 - np.abs(nz[b]))
            groove = np.maximum(gxl, np.maximum(gyl, gzl))
            lit = lit * (1 - 0.42 * groove)[:, None]
        spec = (0.16 * ndh[b] ** 40 * sh[b])[:, None] * KEY_COL
        rim_l = (2.6 * np.clip((0.32 - ndv[b]) / 0.32, 0, 1) ** 2 * n_rim[b] * ao[b])[:, None] * TEAL   # silhouette edges only
        back_l = (2.0 * edge[b] * n_back[b] * ao[b])[:, None] * EMBER
        if TH['light']:
            rim_l = rim_l * TH['rim']
            back_l = back_l * TH['back']
        c[b] = lit + spec + rim_l + back_l
        if EYES is not None:
            # the sprite's eyes: 1x2 black pixels at x=+-3.5, y 6..8 on the front face
            ex, ey = local_xy(px[b], py[b])
            eye = (np.abs(np.abs(ex) - 3.5) < 0.5) & (np.abs(ey - 7.0) < max(0.08, EYES)) & (nz[b] > 0.7)
            if eye.any():
                cb = c[b]
                cb[eye] = SHADES[None, :] * (0.5 + 0.5 * sh[b][eye])[:, None] + (0.5 * ndh[b][eye] ** 60 * sh[b][eye])[:, None] * KEY_COL
                c[b] = cb

    s = is_shades
    if s.any():
        diff = (ndl[s] * 0.55 * sh[s])[:, None] * KEY_COL
        amb = ((0.14 + 0.1 * sky[s]) * ao[s])[:, None]
        base = SHADES[None, :] * (diff + amb)
        spec = (2.4 * ndh[s] ** 420 * sh[s] + 0.22 * ndh[s] ** 28 * sh[s])[:, None] * KEY_COL
        dn = vx * nx + vy * ny + vz * nz
        ry, rz = 2 * dn * ny - vy, 2 * dn * nz - vz
        fres = 0.06 + 0.94 * (1 - ndv) ** 5
        env = (fres * np.clip(ry, 0, 1) ** 2 * 0.6)[s][:, None] * KEY_COL \
            + (fres * np.clip(-rz, 0, 1) ** 2 * 0.3)[s][:, None] * BODY
        rim_l = (1.6 * edge[s] * n_rim[s])[:, None] * TEAL
        if TH['light']:
            # a bright studio all around: the glossy black picks it up at grazing angles
            env = (fres * np.clip(ry, 0, 1) ** 2 * 0.6)[s][:, None] * KEY_COL + (fres * 0.22)[s][:, None] * TH['bg_center']
            rim_l = rim_l * TH['rim']
        cs = base + spec + env + rim_l
        if SWEEP is not None:
            lx, ly = local_xy(px[s], py[s])
            band = np.exp(-((lx + 0.6 * (ly - SHADE_DY - 7.4) - SWEEP) / 0.42) ** 2) * np.clip(nz[s], 0, 1)
            cs = cs + (1.5 * band)[:, None] * KEY_COL
        if glare:
            gx, gy = px[s], py[s]
            if BODY_S is not None or SHADE_DY:
                gx, gy = local_xy(gx, gy)
                gy = gy - SHADE_DY
            g = np.zeros(gx.shape, bool)
            for cx0, cy0 in ((-5.5, 7.5), (-5.0, 7.0), (1.5, 7.5), (2.0, 7.0)):
                g |= (gx >= cx0) & (gx < cx0 + 0.5) & (gy >= cy0) & (gy < cy0 + 0.5)
            g &= nz[s] > 0.8
            cs[g] = np.array([2.3, 2.3, 2.35], F)
        c[s] = cs
    return c


def render(S, yaw=22.0, pitch=9.0, dist=48.0, fov=24.0, target=(0.0, 5.0, 0.0), glare=True, glint=True):
    t_start = time.time()
    yw, pt = math.radians(yaw), math.radians(pitch)
    tgt = np.array(target, F)
    cam = tgt + dist * np.array([math.sin(yw) * math.cos(pt), math.sin(pt), math.cos(yw) * math.cos(pt)], F)
    fwd = normalize(tgt - cam)
    right = normalize(np.cross(fwd, [0, 1, 0]))
    up = np.cross(right, fwd)
    tf = math.tan(math.radians(fov) / 2)
    j, i = np.mgrid[0:S, 0:S].astype(F)
    u = ((i + 0.5) / S * 2 - 1)
    v = (1 - (j + 0.5) / S * 2)
    dx = fwd[0] + (u * right[0] + v * up[0]) * tf
    dy = fwd[1] + (u * right[1] + v * up[1]) * tf
    dz = fwd[2] + (u * right[2] + v * up[2]) * tf
    ln = np.sqrt(dx * dx + dy * dy + dz * dz)
    dx, dy, dz = (dx / ln).ravel(), (dy / ln).ravel(), (dz / ln).ravel()
    u, v = u.ravel(), v.ravel()

    def project(p):
        q = np.asarray(p, F) - cam
        z = q @ fwd
        return (0.5 + 0.5 * (q @ right) / (z * tf)) * S, (0.5 - 0.5 * (q @ up) / (z * tf)) * S

    if TH['light']:
        # backdrop: pastel studio sweep, lightest behind the figure
        w = np.exp(-(u * u + (v - 0.12) ** 2) / 0.6)[:, None]
        col = (TH['bg_edge'][None, :] * (1 - w) + TH['bg_center'][None, :] * w).astype(F)
    else:
        # backdrop: warm near-black, orange glow behind the figure, a hint of teal on the right
        r2 = u * u + (v - 0.10) ** 2
        glow = np.exp(-r2 / 0.22)[:, None]
        teal_glow = np.exp(-((u - 1.0) ** 2 + (v - 0.3) ** 2) / 0.3)[:, None]
        vgrad = (1 - 0.3 * np.clip(-v, 0, 1))[:, None]
        col = (BG_DARK[None, :] * vgrad + BODY[None, :] * 0.40 * glow + TEAL[None, :] * 0.03 * teal_glow).astype(F)

    # figure
    t0, t1 = ray_aabb(cam, dx, dy, dz)
    t = t0.copy()
    tmax = np.where(t1 > t0, t1, -1).astype(F)
    eps_k = 0.35 * (2 * tf / S)
    hit = march(cam, dx, dy, dz, t, tmax, eps_k)
    hi = np.nonzero(hit)[0]
    th = t[hi]
    px, py, pz = cam[0] + dx[hi] * th, cam[1] + dy[hi] * th, cam[2] + dz[hi] * th
    nx, ny, nz = normals(px, py, pz)
    col[hi] = shade_surface(px, py, pz, nx, ny, nz, -dx[hi], -dy[hi], -dz[hi], glare=glare)
    print(f'  figure: {hi.size} hits, {time.time() - t_start:.1f}s')

    # floor: seamless shadow catcher, contact shadow, faint glossy reflection
    fi = np.nonzero((~hit) & (dy < 0))[0]
    tg = -cam[1] / dy[fi]
    gx, gz = cam[0] + dx[fi] * tg, cam[2] + dz[fi] * tg
    near = (np.abs(gx) < 30) & (np.abs(gz) < 30)
    fi, gx, gz = fi[near], gx[near], gz[near]
    gy = np.zeros_like(gx)
    one, zero = np.ones_like(gx), np.zeros_like(gx)
    g_ao = ambient_occlusion(gx, gy + 0.01, gz, zero, one, zero, step=0.9, count=6, falloff=0.8, strength=0.42, fn=sd_body)
    g_sh = soft_shadow(gx, gy + 0.02, gz, KEY, k=3.5)
    reach = np.exp(-(gx * gx + (gz - 0.5) ** 2) / 120)       # floor effects fade out with distance
    occl = g_ao * (0.6 + 0.4 * g_sh)
    if TH['light']:
        occl = TH['shadow_min'] + (1 - TH['shadow_min']) * occl   # bright studio: bounce light lifts the shadow
    darken = 1 - (1 - occl) * reach
    floor_col = col[fi] * darken[:, None]
    # reflection: trace the mirrored view ray from the floor point
    rdx, rdy, rdz = dx[fi], -dy[fi], dz[fi]
    r0, r1 = ray_aabb(None, rdx, rdy, rdz, gx, gy, gz)
    rt = r0.copy()
    rmax = np.where(r1 > r0, r1, -1).astype(F)
    rhit = march(None, rdx, rdy, rdz, rt, rmax, eps_k * 2, gx, gy, gz)
    ri = np.nonzero(rhit)[0]
    if ri.size:
        qx, qy, qz = gx[ri] + rdx[ri] * rt[ri], gy[ri] + rdy[ri] * rt[ri], gz[ri] + rdz[ri] * rt[ri]
        qnx, qny, qnz = normals(qx, qy, qz)
        rc = shade_surface(qx, qy, qz, qnx, qny, qnz, -rdx[ri], -rdy[ri], -rdz[ri], cheap=True, glare=glare)
        fade = np.exp(-qy / 1.8)[:, None] * TH.get('refl', 0.16)                  # stronger near the contact
        floor_col[ri] = floor_col[ri] * (1 - fade) + rc * fade
    col[fi] = floor_col
    print(f'  floor done, {time.time() - t_start:.1f}s')

    img = col.reshape(S, S, 3)
    gx0, gy0 = TH.get('glint_xy', (-6.55, 8.56))
    gz0 = GZ1
    if BODY_S is not None or SHADE_DY:
        sx, sy = BODY_S or (1.0, 1.0)
        gx0, gy0, gz0 = gx0 * sx, (gy0 + SHADE_DY) * sy, GZ1 * sx
    glint_at = project((gx0, gy0, gz0)) if glint and GLINT_K != 0 else None
    return img, glint_at


def add_glint(img, at, S):
    # the classic "cool" glint: a 4-point star at the corner of the shades
    x0, y0 = at
    j, i = np.mgrid[0:S, 0:S].astype(F)
    ddx, ddy = (i - x0) / S, (j - y0) / S
    k = TH.get('glint_scale', 1.0)
    amp = 1.0
    if GLINT_K is not None:
        k, amp = k * math.sqrt(GLINT_K), GLINT_K
    L, w = 0.062 * k, 0.0032 * k
    star = np.exp(-(ddx / L) ** 2) * np.exp(-(ddy / w) ** 2) + np.exp(-(ddy / L) ** 2) * np.exp(-(ddx / w) ** 2)
    core = np.exp(-(ddx * ddx + ddy * ddy) / ((0.012 * k) ** 2))
    if amp != 1.0:
        return img + ((amp * (1.8 * star + 1.6 * core))[..., None] * np.array([1.0, 0.98, 0.95], F))
    return img + ((1.8 * star + 1.6 * core)[..., None] * np.array([1.0, 0.98, 0.95], F))


def post(img, out_size, glint_at=None):
    S = img.shape[0]
    if glint_at is not None:
        img = add_glint(img, glint_at, S)
    bright = np.clip(img - TH.get('bloom_at', 0.85), 0, None)
    bl = Image.fromarray(np.clip(bright / 2 * 255, 0, 255).astype(np.uint8))
    bl = np.asarray(bl.filter(ImageFilter.GaussianBlur(S / 70)), F) / 255 * 2
    img = img + bl * 0.55
    j, i = np.mgrid[0:S, 0:S].astype(F)
    r = np.sqrt(((i + 0.5) / S - 0.5) ** 2 + ((j + 0.5) / S - 0.5) ** 2) / 0.5
    img = img * (1 - TH.get('vignette', 0.32) * np.clip(r - 0.55, 0, 1) ** 1.5)[..., None]
    x = img
    s0, k0 = TH.get('shoulder', 0.8), TH.get('shoulder_k', 0.2)
    img = np.where(x < s0, x, s0 + k0 * (1 - np.exp(-(x - s0) / k0)))
    srgb = (lin_to_srgb(img) * 255 + 0.5).astype(np.uint8)
    im = Image.fromarray(srgb, 'RGB')
    if im.size[0] != out_size:
        im = im.resize((out_size, out_size), Image.LANCZOS)
    return im


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out')
    ap.add_argument('--size', type=int, default=1024)
    ap.add_argument('--ss', type=int, default=2)
    ap.add_argument('--yaw', type=float, default=22.0)
    ap.add_argument('--pitch', type=float, default=9.0)
    ap.add_argument('--dist', type=float, default=39.0)
    ap.add_argument('--fov', type=float, default=24.0)
    ap.add_argument('--no-glare', action='store_true')
    ap.add_argument('--no-glint', action='store_true')
    ap.add_argument('--legs', choices=['front', 'both'], default='front')
    ap.add_argument('--grooves', action='store_true')
    ap.add_argument('--theme', choices=sorted(THEMES), default='sky')
    a = ap.parse_args()
    global LEGS, GROOVES, TH
    LEGS, GROOVES, TH = a.legs, a.grooves, THEMES[a.theme]
    t = time.time()
    img, glint_at = render(a.size * a.ss, yaw=a.yaw, pitch=a.pitch, dist=a.dist, fov=a.fov,
                           glare=not a.no_glare, glint=not a.no_glint)
    post(img, a.size, glint_at).save(a.out, optimize=True)
    print(f'saved {a.out} ({a.size}px) in {time.time() - t:.1f}s')


if __name__ == '__main__':
    main()
