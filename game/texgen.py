"""Procedural textures, painted with numpy at start-up.

All images are float arrays indexed [y, x] with y = 0 at the BOTTOM (v = 0), colours
in sRGB 0..1."""
import hashlib
import math
import os

import numpy as np
from panda3d.core import SamplerState, Texture

from .mathutil import np_smoothstep, spectral_noise, to01

TAU = math.tau


# ====================================================================== upload
def to_bytes(img):
    """Float image 0..1 (or an 8 bit image) -> uint8 array of shape (H, W, C)."""
    a = np.asarray(img)
    if a.dtype != np.uint8:
        a = (np.clip(a.astype(np.float32), 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    if a.ndim == 2:
        a = a[:, :, None]
    return a


def make_texture(name, img, repeat=True, mipmap=True, aniso=8, repeat_u=None, repeat_v=None):
    """Turn a float image (H, W, 1|3|4) into a Panda3D texture."""
    b = to_bytes(img)
    h, w, c = b.shape
    tex = Texture(name)
    if c == 1:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FLuminance)
        data = b
    elif c == 3:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgb8)
        data = b[:, :, ::-1]
    else:
        tex.setup2dTexture(w, h, Texture.TUnsignedByte, Texture.FRgba8)
        data = b[:, :, [2, 1, 0, 3]]
    tex.setRamImage(np.ascontiguousarray(data).tobytes())
    if mipmap:
        tex.setMinfilter(SamplerState.FTLinearMipmapLinear)
    else:
        tex.setMinfilter(SamplerState.FTLinear)
    tex.setMagfilter(SamplerState.FTLinear)
    if aniso and mipmap:
        tex.setAnisotropicDegree(aniso)
    ru = repeat if repeat_u is None else repeat_u
    rv = repeat if repeat_v is None else repeat_v
    tex.setWrapU(SamplerState.WMRepeat if ru else SamplerState.WMClamp)
    tex.setWrapV(SamplerState.WMRepeat if rv else SamplerState.WMClamp)
    return tex


# ====================================================================== painting helpers
def _window(img, cx, cy, r, wrap):
    """Pixel index arrays and coordinate grids for a square window around (cx, cy)."""
    h, w = img.shape[:2]
    x0 = int(math.floor(cx - r))
    x1 = int(math.ceil(cx + r)) + 1
    y0 = int(math.floor(cy - r))
    y1 = int(math.ceil(cy + r)) + 1
    if not wrap:
        x0 = max(x0, 0)
        y0 = max(y0, 0)
        x1 = min(x1, w)
        y1 = min(y1, h)
        if x1 <= x0 or y1 <= y0:
            return None
    xs = np.arange(x0, x1)
    ys = np.arange(y0, y1)
    X, Y = np.meshgrid(xs + 0.5, ys + 0.5)
    if wrap:
        ix = np.ix_(ys % h, xs % w)
    else:
        ix = np.ix_(ys, xs)
    return ix, X, Y


def _blend(img, ix, color, mask):
    """Alpha-blend a colour (constant or per pixel) into the window with a coverage mask."""
    region = img[ix]
    m = mask[:, :, None]
    col = np.asarray(color, dtype=np.float32)
    if region.shape[2] == 4:
        if col.ndim == 1:
            col = np.broadcast_to(col[:3], region[:, :, :3].shape)
        else:
            col = col[:, :, :3]
        region[:, :, :3] = region[:, :, :3] * (1.0 - m) + col * m
        region[:, :, 3] = region[:, :, 3] + mask * (1.0 - region[:, :, 3])
    else:
        if col.ndim == 1:
            col = np.broadcast_to(col[:3], region.shape)
        else:
            col = col[:, :, :3]
        region[:] = region * (1.0 - m) + col * m
    img[ix] = region


def stamp_leaf(img, cx, cy, length, width, angle, color, wrap=False, tip=0.25, rib=0.22, alpha=1.0):
    """A leaf: pointed ellipse with a light midrib and a little side shading."""
    win = _window(img, cx, cy, length * 0.5 + 2.0, wrap)
    if win is None:
        return
    ix, X, Y = win
    dx = X - cx
    dy = Y - cy
    ca = math.cos(angle)
    sa = math.sin(angle)
    u = (dx * ca + dy * sa) / (length * 0.5)
    v = (-dx * sa + dy * ca) / (width * 0.5)
    prof = np.clip(1.0 - u * u, 0.0, 1.0) ** 0.7 * (1.0 - tip * u)
    edge = (prof - np.abs(v)) * (width * 0.5)
    mask = np.clip(edge + 0.5, 0.0, 1.0) * alpha
    shade = 0.86 + 0.16 * np.clip(v, -1.0, 1.0) + 0.08 * u
    shade += rib * np.exp(-(v * v) / 0.012)
    col = np.asarray(color, dtype=np.float32)[:3][None, None, :] * shade[:, :, None]
    _blend(img, ix, col, mask)


def stamp_ellipse(img, cx, cy, rx, ry, angle, color, wrap=False, soft=1.0, alpha=1.0, shade=0.0):
    """A filled ellipse; soft = edge softness in pixels; shade adds a top-left highlight."""
    r = max(rx, ry) + soft + 1.0
    win = _window(img, cx, cy, r, wrap)
    if win is None:
        return
    ix, X, Y = win
    dx = X - cx
    dy = Y - cy
    ca = math.cos(angle)
    sa = math.sin(angle)
    u = (dx * ca + dy * sa) / max(rx, 1e-3)
    v = (-dx * sa + dy * ca) / max(ry, 1e-3)
    d = np.sqrt(u * u + v * v)
    edge = (1.0 - d) * min(rx, ry)
    mask = np.clip(edge / max(soft, 1e-3) + 0.5, 0.0, 1.0) * alpha
    col = np.asarray(color, dtype=np.float32)[:3]
    if shade:
        s = 1.0 + shade * (-(dx / r) * 0.5 + (dy / r) * 0.8)
        col = col[None, None, :] * s[:, :, None]
    _blend(img, ix, col, mask)


def stamp_stroke(img, x0, y0, x1, y1, w0, w1, color0, color1=None, wrap=False, alpha=1.0):
    """A straight tapered stroke from (x0, y0) (width w0) to (x1, y1) (width w1)."""
    cx = (x0 + x1) * 0.5
    cy = (y0 + y1) * 0.5
    r = math.hypot(x1 - x0, y1 - y0) * 0.5 + max(w0, w1) * 0.5 + 1.5
    win = _window(img, cx, cy, r, wrap)
    if win is None:
        return
    ix, X, Y = win
    ax = x1 - x0
    ay = y1 - y0
    ll = ax * ax + ay * ay
    if ll < 1e-9:
        t = np.zeros_like(X)
    else:
        t = np.clip(((X - x0) * ax + (Y - y0) * ay) / ll, 0.0, 1.0)
    px = x0 + ax * t
    py = y0 + ay * t
    d = np.sqrt((X - px) ** 2 + (Y - py) ** 2)
    wdt = (w0 + (w1 - w0) * t) * 0.5
    mask = np.clip(wdt - d + 0.5, 0.0, 1.0) * alpha
    c0 = np.asarray(color0, dtype=np.float32)[:3]
    if color1 is None:
        col = c0
    else:
        c1 = np.asarray(color1, dtype=np.float32)[:3]
        col = c0[None, None, :] + (c1 - c0)[None, None, :] * t[:, :, None]
    _blend(img, ix, col, mask)


def stamp_curve(img, pts, w0, w1, color0, color1=None, wrap=False):
    """A polyline of tapered strokes."""
    n = len(pts) - 1
    c0 = np.asarray(color0, dtype=np.float32)[:3]
    c1 = c0 if color1 is None else np.asarray(color1, dtype=np.float32)[:3]
    for i in range(n):
        ta = i / n
        tb = (i + 1) / n
        stamp_stroke(img, pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1],
                     w0 + (w1 - w0) * ta, w0 + (w1 - w0) * tb,
                     c0 + (c1 - c0) * ta, c0 + (c1 - c0) * tb, wrap)


def fill_transparent(img):
    """Give fully transparent pixels the mean colour of the opaque ones, so texture
    filtering does not pull dark fringes into the edges."""
    a = img[:, :, 3]
    solid = a > 0.5
    if solid.any():
        mean = img[:, :, :3][solid].mean(axis=0)
    else:
        mean = np.array([0.3, 0.4, 0.2], dtype=np.float32)
    clear = a < 0.02
    img[:, :, :3][clear] = mean
    # soft edge pixels: un-premultiply towards the mean
    edge = (~solid) & (~clear)
    if edge.any():
        w = a[edge][:, None]
        img[:, :, :3][edge] = img[:, :, :3][edge] * w + mean * (1.0 - w)
    return img


def _rgb(r, g, b):
    return np.array([r, g, b], dtype=np.float32) / 255.0


def _mix(a, b, t):
    return a[None, None, :] * (1.0 - t[:, :, None]) + b[None, None, :] * t[:, :, None]


# ====================================================================== terrain
def grass_ground(size=512, seed=11):
    n1 = to01(spectral_noise(size, 2.3, seed, 3))
    n2 = to01(spectral_noise(size, 1.0, seed + 1, 24))
    n3 = to01(spectral_noise(size, 2.6, seed + 2, 2))
    n4 = to01(spectral_noise(size, 0.6, seed + 3, 60))
    t = np.clip(n1 * 0.55 + n2 * 0.35 + n4 * 0.25 - 0.08, 0.0, 1.0)
    dark = _rgb(48, 74, 28)
    light = _rgb(98, 126, 50)
    img = _mix(dark, light, t)
    dry = _rgb(126, 126, 60)
    img = img * (1.0 - 0.28 * n3[:, :, None] * n2[:, :, None]) + dry * (0.28 * n3 * n2)[:, :, None]
    # small blades for close range detail
    rng = np.random.default_rng(seed)
    for _ in range(1500):
        x = rng.random() * size
        y = rng.random() * size
        a = rng.normal(math.pi / 2, 0.5)
        ln = rng.uniform(5, 13)
        c = _mix(dark, light, np.array([[rng.uniform(0.2, 1.1)]]))[0, 0] * rng.uniform(0.8, 1.15)
        stamp_stroke(img, x, y, x + math.cos(a) * ln, y + math.sin(a) * ln, 1.8, 0.6, c * 0.8, c, True, 0.8)
    return img


def dirt_ground(size=512, seed=21):
    n1 = to01(spectral_noise(size, 2.2, seed, 3))
    n2 = to01(spectral_noise(size, 1.0, seed + 1, 30))
    n3 = to01(spectral_noise(size, 0.4, seed + 2, 80))
    t = np.clip(n1 * 0.6 + n2 * 0.3 + n3 * 0.25 - 0.05, 0.0, 1.0)
    dark = _rgb(62, 46, 30)
    light = _rgb(120, 96, 66)
    img = _mix(dark, light, t)
    rng = np.random.default_rng(seed)
    # fallen needles, small twigs and old leaves
    for _ in range(900):
        x = rng.random() * size
        y = rng.random() * size
        a = rng.random() * TAU
        ln = rng.uniform(4, 12)
        c = _rgb(150, 118, 70) * rng.uniform(0.6, 1.1)
        stamp_stroke(img, x, y, x + math.cos(a) * ln, y + math.sin(a) * ln, 1.3, 0.8, c, None, True, 0.75)
    for _ in range(120):
        x = rng.random() * size
        y = rng.random() * size
        c = (_rgb(128, 84, 40) if rng.random() < 0.6 else _rgb(98, 92, 44)) * rng.uniform(0.7, 1.1)
        stamp_leaf(img, x, y, rng.uniform(9, 17), rng.uniform(5, 9), rng.random() * TAU, c, True, alpha=0.85)
    for _ in range(90):
        x = rng.random() * size
        y = rng.random() * size
        g = rng.uniform(0.35, 0.6)
        stamp_ellipse(img, x, y, rng.uniform(1.5, 4), rng.uniform(1.5, 3), rng.random() * TAU,
                      (g, g * 0.95, g * 0.88), True, 1.0, 0.9, 0.5)
    return img


def rock_ground(size=512, seed=31):
    n1 = to01(spectral_noise(size, 2.0, seed, 3))
    n2 = to01(spectral_noise(size, 1.2, seed + 1, 12))
    n3 = to01(spectral_noise(size, 0.5, seed + 2, 70))
    ridg = 1.0 - np.abs(spectral_noise(size, 2.1, seed + 3, 4))
    ridg2 = 1.0 - np.abs(spectral_noise(size, 1.8, seed + 4, 9))
    t = np.clip(n1 * 0.5 + n2 * 0.35 + n3 * 0.3 - 0.05, 0.0, 1.0)
    dark = _rgb(82, 80, 76)
    light = _rgb(158, 152, 140)
    img = _mix(dark, light, t)
    crack = np_smoothstep(0.90, 0.985, ridg) * 0.55 + np_smoothstep(0.93, 0.99, ridg2) * 0.3
    img *= (1.0 - np.clip(crack, 0.0, 0.75))[:, :, None]
    lichen = np_smoothstep(0.62, 0.8, to01(spectral_noise(size, 2.4, seed + 5, 5))) * 0.35
    img = img * (1.0 - lichen[:, :, None]) + _rgb(120, 128, 78) * lichen[:, :, None]
    return img


def sand_ground(size=512, seed=41):
    n1 = to01(spectral_noise(size, 2.2, seed, 3))
    n2 = to01(spectral_noise(size, 0.6, seed + 1, 50))
    t = np.clip(n1 * 0.6 + n2 * 0.5 - 0.05, 0.0, 1.0)
    img = _mix(_rgb(128, 112, 82), _rgb(186, 168, 126), t)
    rng = np.random.default_rng(seed)
    for _ in range(420):
        x = rng.random() * size
        y = rng.random() * size
        g = rng.uniform(0.3, 0.68)
        r = rng.uniform(1.5, 6.0)
        tint = np.array([g, g * rng.uniform(0.9, 1.0), g * rng.uniform(0.78, 0.95)], dtype=np.float32)
        stamp_ellipse(img, x, y, r, r * rng.uniform(0.6, 1.0), rng.random() * TAU, tint, True, 1.0, 0.95, 0.6)
    return img


# ====================================================================== bark / wood / stone
def _bark_column(w, h, seed, kind):
    """One bark strip of w x h pixels; tiles vertically."""
    size = max(w, h)
    n = spectral_noise(size, 2.0, seed, 4)[:h, ::max(size // w, 1)][:, :w]
    fine = spectral_noise(size, 0.9, seed + 1, 30)[:h, ::max(size // w, 1)][:, :w]
    warp = spectral_noise(size, 2.6, seed + 2, 2)[:h, :w]
    x = (np.arange(w) + 0.5) / w
    X = np.broadcast_to(x[None, :], (h, w))
    if kind == "pine":
        fur = np.abs(np.sin((X * 5.0 + warp * 0.9 + n * 0.35) * math.pi))
        plates = np_smoothstep(0.0, 0.35, fur)
        t = np.clip(plates * 0.75 + to01(fine) * 0.3 + to01(n) * 0.15 - 0.1, 0.0, 1.0)
        img = _mix(_rgb(44, 30, 24), _rgb(150, 104, 74), t)
        scale = np_smoothstep(0.55, 0.9, to01(spectral_noise(size, 1.6, seed + 5, 10)[:h, :w]))
        img = img * (1.0 - 0.18 * scale[:, :, None])
    elif kind == "oak":
        fur = np.abs(np.sin((X * 7.0 + warp * 1.2 + n * 0.5) * math.pi))
        t = np.clip(np_smoothstep(0.0, 0.5, fur) * 0.7 + to01(fine) * 0.35 - 0.05, 0.0, 1.0)
        img = _mix(_rgb(42, 35, 28), _rgb(150, 134, 112), t)
        moss = np_smoothstep(0.62, 0.85, to01(spectral_noise(size, 2.4, seed + 6, 3)[:h, :w])) * 0.4
        img = img * (1.0 - moss[:, :, None]) + _rgb(74, 96, 44) * moss[:, :, None]
    elif kind == "birch":
        t = np.clip(to01(n) * 0.5 + to01(fine) * 0.4 + 0.1, 0.0, 1.0)
        img = _mix(_rgb(158, 156, 146), _rgb(206, 204, 194), t)
        rng = np.random.default_rng(seed)
        for _ in range(int(h * w / 600)):
            px = rng.random() * w
            py = rng.random() * h
            ln = rng.uniform(4, 16)
            c = _rgb(60, 56, 52) * rng.uniform(0.7, 1.3)
            stamp_stroke(img, px - ln * 0.5, py, px + ln * 0.5, py + rng.uniform(-1, 1), 1.6, 1.0, c, None, True, 0.8)
        for _ in range(max(3, int(h * w / 22000))):
            px = rng.random() * w
            py = rng.random() * h
            stamp_ellipse(img, px, py, rng.uniform(7, 16), rng.uniform(4, 9), rng.uniform(-0.3, 0.3),
                          _rgb(34, 30, 28), True, 2.5, 0.92)
    else:   # weathered dead wood
        streak = np.abs(np.sin((X * 11.0 + warp * 0.6) * math.pi))
        t = np.clip(streak * 0.45 + to01(fine) * 0.4 + to01(n) * 0.25, 0.0, 1.0)
        img = _mix(_rgb(78, 66, 52), _rgb(150, 136, 114), t)
    return img.astype(np.float32)


BARK_COLUMNS = {"pine": 0, "oak": 1, "birch": 2, "dead": 3}


def bark_atlas(col_w=256, h=512, seed=51):
    """Four bark strips side by side: pine, oak, birch, dead wood. V tiles."""
    cols = [_bark_column(col_w, h, seed + i * 10, k) for i, k in enumerate(("pine", "oak", "birch", "dead"))]
    return np.concatenate(cols, axis=1)


def bark_u(kind, u):
    """Map a 0..1 u coordinate into the atlas strip of one bark kind."""
    c = BARK_COLUMNS[kind]
    return (c + 0.03 + 0.94 * u) * 0.25


def wood_planks(size=256, seed=61, planks=4):
    n = spectral_noise(size, 2.0, seed, 3)
    fine = spectral_noise(size, 0.8, seed + 1, 40)
    x = (np.arange(size) + 0.5) / size
    X, Y = np.meshgrid(x, x)
    grain = np.sin((X * planks * 9.0 + n * 1.4 + np.floor(X * planks) * 2.3) * math.pi)
    t = np.clip(0.5 + grain * 0.22 + fine * 0.2, 0.0, 1.0)
    img = _mix(_rgb(74, 52, 32), _rgb(142, 106, 68), t)
    rng = np.random.default_rng(seed)
    tone = rng.uniform(0.82, 1.1, planks)
    idx = np.minimum((X * planks).astype(int), planks - 1)
    img *= tone[idx][:, :, None]
    fx = (X * planks) % 1.0
    gap = np_smoothstep(0.05, 0.0, np.minimum(fx, 1.0 - fx))
    img *= (1.0 - 0.75 * gap)[:, :, None]
    for _ in range(planks):
        stamp_ellipse(img, rng.random() * size, rng.random() * size, rng.uniform(3, 6), rng.uniform(5, 10),
                      0.0, _rgb(50, 34, 22), True, 3.0, 0.8)
    return img.astype(np.float32)


def stone_wall(size=512, seed=71, rows=5):
    """Rough coursed masonry; tiles in both directions."""
    rng = np.random.default_rng(seed)
    grain = to01(spectral_noise(size, 1.4, seed, 8))
    fine = to01(spectral_noise(size, 0.5, seed + 1, 70))
    big = to01(spectral_noise(size, 2.4, seed + 2, 2))
    mortar = _rgb(58, 54, 48)
    img = np.broadcast_to(mortar, (size, size, 3)).astype(np.float32).copy()
    img *= (0.8 + 0.4 * fine)[:, :, None]
    row_h = size / rows
    for r in range(rows):
        n_blocks = rng.integers(3, 5)
        widths = rng.uniform(0.7, 1.4, n_blocks)
        widths = widths / widths.sum() * size
        x = rng.random() * size
        for bw in widths:
            gap = 3.0
            x0 = x + gap * 0.5
            x1 = x + bw - gap * 0.5
            y0 = r * row_h + gap * 0.5 + rng.uniform(0, 1.5)
            y1 = (r + 1) * row_h - gap * 0.5 - rng.uniform(0, 1.5)
            xs = np.arange(int(math.floor(x0)), int(math.ceil(x1)) + 1)
            ys = np.arange(int(math.floor(y0)), int(math.ceil(y1)) + 1)
            X, Y = np.meshgrid(xs + 0.5, ys + 0.5)
            dx = np.minimum(X - x0, x1 - X)
            dy = np.minimum(Y - y0, y1 - Y)
            # rounded, slightly ragged outline
            rad = 5.0
            cx = np.clip(rad - dx, 0.0, None)
            cy = np.clip(rad - dy, 0.0, None)
            inside = rad - np.sqrt(cx * cx + cy * cy)
            inside = np.where((dx > rad) | (dy > rad), np.minimum(dx, dy), inside)
            ix = np.ix_(ys % size, xs % size)
            rag = (grain[ix] - 0.5) * 3.0
            mask = np.clip(inside + rag + 0.5, 0.0, 1.0)
            tone = rng.uniform(0.78, 1.12)
            hue = rng.uniform(-0.03, 0.03)
            base = np.array([0.54 + hue, 0.52, 0.47 - hue], dtype=np.float32) * tone
            # fake relief: light from the upper left
            bevel = np.clip(1.0 - np.minimum(dx, dy) / 7.0, 0.0, 1.0)
            lit = np.where((Y - y0) > (y1 - Y), 0.16, -0.2) * (dy < dx) + np.where((X - x0) < (x1 - X), 0.1, -0.12) * (dx <= dy)
            shade = 1.0 + bevel * lit
            tex = 0.72 + 0.38 * grain[ix] + 0.22 * (fine[ix] - 0.5)
            col = base[None, None, :] * (shade * tex)[:, :, None]
            _blend(img, ix, col, mask)
            x += bw
    stain = np_smoothstep(0.5, 0.85, big) * 0.3
    img = img * (1.0 - stain[:, :, None]) + _rgb(70, 82, 46) * stain[:, :, None]
    return img


def detail_grain(size=256, seed=81):
    """Near-white fibrous grain that keeps cloth, leather and fur from looking flat."""
    a = to01(spectral_noise(size, 0.7, seed, 40))
    b = to01(spectral_noise(size, 1.8, seed + 1, 6))
    x = np.arange(size)
    weave = (np.sin(x[None, :] * 0.9) * np.sin(x[:, None] * 0.9)) * 0.5 + 0.5
    g = 0.78 + 0.16 * a + 0.08 * b + 0.04 * weave
    g = np.clip(g, 0.0, 1.0).astype(np.float32)
    return np.stack([g, g, g], axis=2)


# ====================================================================== noise / water
def noise_rgba(size=512, seed=91):
    """R: big soft cloud shapes, G: medium detail, B: very low frequency, A: fine grain."""
    r = to01(spectral_noise(size, 3.0, seed, 2))
    g = to01(spectral_noise(size, 2.3, seed + 1, 6))
    b = to01(spectral_noise(size, 2.8, seed + 2, 1.5))
    a = to01(spectral_noise(size, 1.0, seed + 3, 24))
    return np.stack([r, g, b, a], axis=2).astype(np.float32)


def water_normal(size=512, seed=101):
    hgt = spectral_noise(size, 2.4, seed, 5) + 0.45 * spectral_noise(size, 1.7, seed + 1, 14)
    dx = (np.roll(hgt, -1, axis=1) - np.roll(hgt, 1, axis=1)) * size / 32.0
    dy = (np.roll(hgt, -1, axis=0) - np.roll(hgt, 1, axis=0)) * size / 32.0
    nz = np.ones_like(hgt)
    ln = np.sqrt(dx * dx + dy * dy + 1.0)
    return np.stack([(-dx / ln) * 0.5 + 0.5, (-dy / ln) * 0.5 + 0.5, (nz / ln) * 0.5 + 0.5], axis=2).astype(np.float32)


def soft_dot(size=64):
    c = (np.arange(size) + 0.5) / size * 2.0 - 1.0
    X, Y = np.meshgrid(c, c)
    d = np.sqrt(X * X + Y * Y)
    a = np.clip(1.0 - d, 0.0, 1.0) ** 1.6
    img = np.ones((size, size, 4), dtype=np.float32)
    img[:, :, 3] = a
    return img


def vignette(size=256):
    c = (np.arange(size) + 0.5) / size * 2.0 - 1.0
    X, Y = np.meshgrid(c, c)
    d = np.sqrt(X * X + Y * Y) / 1.41421
    a = np_smoothstep(0.45, 1.0, d)
    img = np.ones((size, size, 4), dtype=np.float32)
    img[:, :, 3] = a
    return img


# ====================================================================== foliage sprites
def _leaf_cluster(size, seed, n_leaves, leaf_len, palette, spread=0.40, twig=True, ratio=0.5):
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    c = size * 0.5
    if twig:
        for _ in range(7):
            a = rng.random() * TAU
            r = rng.uniform(0.2, spread) * size
            mid = (c + math.cos(a) * r * 0.5 + rng.normal(0, 8), c + math.sin(a) * r * 0.5 + rng.normal(0, 8))
            stamp_curve(img, [(c, c), mid, (c + math.cos(a) * r, c + math.sin(a) * r)], 5.0, 1.5, _rgb(58, 44, 30))
    # back to front: dark leaves first, lighter ones on top
    order = np.sort(rng.random(n_leaves))
    for i in range(n_leaves):
        t = order[i]
        a = rng.random() * TAU
        # thinner towards the rim, and the leaves there smaller: the cluster feathers out instead of
        # ending in a hard round outline
        r = rng.random() ** 0.62 * spread * size * rng.uniform(0.75, 1.0)
        rim = r / (spread * size)
        x = c + math.cos(a) * r
        y = c + math.sin(a) * r
        ang = a + rng.normal(0.0, 0.9)
        col = palette[0] + (palette[1] - palette[0]) * (t * 0.8 + rng.random() * 0.2)
        if rng.random() < 0.08:
            col = palette[2]
        col = col * rng.uniform(0.85, 1.12)
        ln = leaf_len * rng.uniform(0.75, 1.25) * (1.0 - 0.38 * rim * rim)
        stamp_leaf(img, x, y, ln, ln * ratio * rng.uniform(0.85, 1.15), ang, col)
    return fill_transparent(img)


def _pine_skirt(size, seed):
    """Conifer branch layer: solid needles at the top (the trunk side) breaking up into
    pointed, serrated boughs towards the bottom edge. Tiles horizontally."""
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    dark = _rgb(20, 44, 26)
    light = _rgb(78, 112, 52)
    grain = to01(spectral_noise(size, 1.0, seed + 3, 22))
    n = 7
    ys = np.arange(size)
    for layer in (0, 1):                # 0 = back (darker, longer), 1 = front
        for i in rng.permutation(n):
            cx = (i + 0.5 + rng.uniform(-0.28, 0.28) + 0.5 * layer) / n * size
            length = size * (rng.uniform(0.70, 1.0) if layer == 0 else rng.uniform(0.50, 0.90))
            w0 = size / n * rng.uniform(0.62, 0.86)
            bend = rng.uniform(-0.06, 0.06) * size
            x_lo = int(math.floor(cx - w0 - abs(bend) - 3))
            x_hi = int(math.ceil(cx + w0 + abs(bend) + 3))
            xs = np.arange(x_lo, x_hi)
            X, Y = np.meshgrid(xs + 0.5, ys + 0.5)
            t = (size - Y) / length                     # 0 at the top, 1 at the tip
            tc = np.clip(t, 0.0, 1.0)
            dx = X - (cx + bend * tc * tc)
            adx = np.abs(dx)
            # needle tufts: a sawtooth along the bough, pointing down and outwards
            saw = ((Y * 0.026 + adx * 0.030 + i * 0.37) % 1.0)
            fine = ((Y * 0.11 + adx * 0.06) % 1.0)
            serr = 0.30 + 0.56 * saw ** 0.8 + 0.14 * fine
            half = w0 * (1.0 - tc) ** 0.6 * serr + 1.2
            mask = np.clip(half - adx + 0.5, 0.0, 1.0) * (t <= 1.0)
            ix = np.ix_(ys, xs % size)
            rel = np.clip(adx / np.maximum(half, 1.0), 0.0, 1.0)
            tone = (0.25 + 0.55 * rel + 0.35 * tc) * (0.55 + 0.45 * layer) * (0.7 + 0.6 * grain[ix])
            tone *= 0.8 + 0.2 * saw
            col = _mix(dark, light, np.clip(tone, 0.0, 1.0))
            # the bough's own twig
            stem = np.clip(1.6 - adx, 0.0, 1.0)[:, :, None] * 0.6
            col = col * (1.0 - stem) + _rgb(50, 38, 26)[None, None, :] * stem
            _blend(img, ix, col, mask)
    # solid band near the trunk
    band = np_smoothstep(0.70, 0.86, (ys[:, None] + 0.5) / size)
    fill = dark[None, None, :] * (0.55 + 0.7 * grain[:, :, None])
    m = np.broadcast_to(band, (size, size)) * (1.0 - img[:, :, 3])
    img[:, :, :3] = img[:, :, :3] * (1.0 - m[:, :, None]) + fill * m[:, :, None]
    img[:, :, 3] = img[:, :, 3] + m
    return fill_transparent(img)


def _grass_tuft(size, seed, seeds=False):
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    dark = _rgb(48, 80, 26)
    light = _rgb(132, 164, 64)
    n = 48
    # the short ones at the back, the tall ones in front
    order = np.argsort(rng.random(n))
    for k in order:
        # the blades spring from a narrow foot and fan out, so a tuft is not a block of green
        x0 = size * (0.5 + rng.normal(0, 0.06))
        lean = rng.normal(0, 0.13) * size + (x0 - size * 0.5) * 2.6
        h = size * rng.uniform(0.40, 0.97)
        tint = rng.uniform(0.0, 1.0)
        c0 = dark * rng.uniform(0.75, 1.0)
        c1 = (dark + (light - dark) * (0.40 + 0.60 * tint)) * rng.uniform(0.9, 1.1)
        u = rng.random()
        if u < 0.10:
            c1 = _rgb(156, 148, 76)                 # a blade gone to straw at its tip
        elif u < 0.22:
            c1 = _rgb(84, 128, 74)                  # a bluer kind of grass
        elif u < 0.30:
            c1 = _rgb(150, 176, 70)                 # fresh and yellow-green
        pts = []
        for s in range(7):
            t = s / 6.0
            pts.append((x0 + lean * t ** 1.7, -2 + h * t))
        stamp_curve(img, pts, size * rng.uniform(0.018, 0.032), 1.0, c0, c1)
        if seeds and rng.random() < 0.25:
            tx, ty = pts[-1]
            for j in range(5):
                stamp_ellipse(img, tx + rng.normal(0, 3), ty - j * 6, 3.0, 5.0, 0.3, _rgb(168, 150, 84), False, 1.0)
    return fill_transparent(img)


def _fern(size, seed):
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    dark = _rgb(34, 70, 26)
    light = _rgb(84, 128, 46)
    x0 = size * 0.5
    stem = []
    n = 30
    for i in range(n + 1):
        t = i / n
        stem.append((x0 + math.sin(t * 1.3) * size * 0.05, size * 0.02 + t * size * 0.95))
    for i in range(3, n):
        t = i / n
        ln = size * 0.30 * math.sin(math.pi * (0.12 + 0.88 * t) ** 0.8) * (1.0 - 0.25 * t) + 3
        px, py = stem[i]
        col = (dark + (light - dark) * (0.3 + 0.7 * t)) * rng.uniform(0.88, 1.1)
        for side in (-1.0, 1.0):
            ang = math.pi / 2 - side * (1.12 - 0.3 * t)
            ex = px + math.cos(ang) * ln
            ey = py + math.sin(ang) * ln
            stamp_leaf(img, (px + ex) * 0.5, (py + ey) * 0.5, ln, size * 0.045 * (1.0 - 0.4 * t) + 2, ang, col, tip=0.5, rib=0.1)
    stamp_curve(img, stem, 4.0, 1.2, _rgb(70, 86, 36), _rgb(96, 128, 50))
    return fill_transparent(img)


def _flowers(size, seed):
    """White star flowers on thin stems with a few leaves (tinted by vertex colour)."""
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    stem_c = _rgb(74, 110, 46)
    for k in range(7):
        x0 = size * (0.5 + rng.normal(0, 0.07))
        h = size * rng.uniform(0.5, 0.9)
        lean = rng.normal(0, 0.14) * size
        pts = [(x0 + lean * (s / 5) ** 2, h * s / 5) for s in range(6)]
        stamp_curve(img, pts, 3.4, 1.6, stem_c * 0.8, stem_c)
        for j in range(2):
            t = rng.uniform(0.15, 0.6)
            lx = x0 + lean * t * t
            ly = h * t
            side = -1 if rng.random() < 0.5 else 1
            ang = math.pi / 2 - side * rng.uniform(0.6, 1.1)
            ln = size * rng.uniform(0.09, 0.16)
            stamp_leaf(img, lx + math.cos(ang) * ln * 0.5, ly + math.sin(ang) * ln * 0.5, ln, ln * 0.36, ang,
                       _rgb(64, 112, 44) * rng.uniform(0.85, 1.15))
        fx, fy = pts[-1]
        rad = size * rng.uniform(0.045, 0.065)
        for p in range(5):
            a = p / 5 * TAU + rng.random() * 0.4
            stamp_ellipse(img, fx + math.cos(a) * rad * 0.62, fy + math.sin(a) * rad * 0.62, rad * 0.62, rad * 0.36, a,
                          (1.0, 1.0, 0.97), False, 1.2)
        stamp_ellipse(img, fx, fy, rad * 0.3, rad * 0.3, 0.0, _rgb(236, 190, 50), False, 1.0)
    return fill_transparent(img)


def _reeds(size, seed):
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    dark = _rgb(58, 84, 36)
    light = _rgb(138, 150, 76)
    for k in range(20):
        x0 = size * (0.5 + rng.normal(0, 0.13))
        h = size * rng.uniform(0.55, 0.98)
        lean = rng.normal(0, 0.07) * size
        pts = [(x0 + lean * (s / 6) ** 2, -2 + h * s / 6) for s in range(7)]
        c1 = (dark + (light - dark) * rng.random()) * rng.uniform(0.9, 1.1)
        stamp_curve(img, pts, size * rng.uniform(0.016, 0.028), 1.2, dark * 0.9, c1)
        if k % 5 == 0:
            tx, ty = pts[-2]
            stamp_ellipse(img, tx, ty, size * 0.021, size * 0.075, 0.0, _rgb(84, 54, 32), False, 1.2, 1.0, 0.5)
    return fill_transparent(img)


def grain_texture(size=256, seed=151):
    """Ripe grain: thin straw-coloured stalks, each with an ear of corn and its whiskers."""
    img = np.zeros((size, size, 4), dtype=np.float32)
    rng = np.random.default_rng(seed)
    straw = _rgb(200, 172, 96)
    dark = _rgb(128, 108, 52)
    ear = _rgb(218, 184, 104)
    for k in range(14):
        x0 = size * (0.5 + rng.normal(0, 0.15))
        h = size * rng.uniform(0.70, 0.84)
        lean = rng.normal(0, 0.05) * size
        pts = [(x0 + lean * (s / 6) ** 2, -2 + h * s / 6) for s in range(7)]
        tone = rng.uniform(0.86, 1.08)
        stamp_curve(img, pts, size * 0.011, size * 0.008, dark * tone, straw * tone)
        if rng.random() < 0.6:                              # a leaf hanging from the stalk
            t = rng.uniform(0.25, 0.5)
            lx, ly = x0 + lean * t * t, h * t
            side = 1.0 if rng.random() < 0.5 else -1.0
            stamp_stroke(img, lx, ly, lx + side * size * 0.09, ly - size * 0.05, size * 0.012, 1.0, dark * tone, straw * 0.9)
        # the ear: grains in two rows along the top of the stalk, whiskers up from it
        (px, py), (tx, ty) = pts[-2], pts[-1]
        ang = math.atan2(ty - py, tx - px)
        ux, uy = math.cos(ang), math.sin(ang)
        ln = size * rng.uniform(0.13, 0.17)
        for j in range(8):
            t = j / 7.0
            for side in (-1.0, 1.0):
                gx = tx + ux * ln * t - uy * side * size * 0.010
                gy = ty + uy * ln * t + ux * side * size * 0.010
                stamp_ellipse(img, gx, gy, size * 0.012, size * 0.024 * (1.0 - 0.35 * t), ang - math.pi / 2 - side * 0.45,
                              ear * tone * rng.uniform(0.9, 1.08), False, 1.0, 1.0, 0.3)
            if j % 2 == 0:
                bx, by = tx + ux * ln * t, ty + uy * ln * t
                for side in (-1.0, 1.0):
                    a = ang + side * 0.35
                    stamp_stroke(img, bx, by, bx + math.cos(a) * size * 0.11, by + math.sin(a) * size * 0.11, 1.4, 0.5,
                                 ear * tone, straw * 1.08, False, 0.8)
    return fill_transparent(img)


# atlas cells: name -> (column, row); rows count from the bottom
LEAF_CELLS = {"oak": (0, 1), "birch": (1, 1), "bush": (0, 0), "fern": (1, 0)}
GRASS_CELLS = {"grass": (0, 0), "grass2": (1, 0), "flower": (0, 1), "reed": (1, 1)}


def _atlas(cells, layout, cell):
    img = np.zeros((cell * 2, cell * 2, 4), dtype=np.float32)
    for name, (cx, cy) in layout.items():
        img[cy * cell:(cy + 1) * cell, cx * cell:(cx + 1) * cell] = cells[name]
    # transparent areas of the whole atlas get one common colour
    return img


def atlas_rect(layout, name, pad=0.004):
    """(u0, v0, u1, v1) of a sprite in a 2 x 2 atlas."""
    cx, cy = layout[name]
    return (cx * 0.5 + pad, cy * 0.5 + pad, cx * 0.5 + 0.5 - pad, cy * 0.5 + 0.5 - pad)


def leaf_atlas(cell=512, seed=111):
    oak_pal = (_rgb(34, 66, 22), _rgb(92, 132, 44), _rgb(132, 140, 52))
    birch_pal = (_rgb(70, 104, 30), _rgb(150, 172, 62), _rgb(196, 186, 70))
    bush_pal = (_rgb(26, 58, 24), _rgb(70, 112, 44), _rgb(60, 96, 36))
    cells = {
        "oak": _leaf_cluster(cell, seed, 950, cell * 0.060, oak_pal, 0.41, ratio=0.58),
        "birch": _leaf_cluster(cell, seed + 1, 900, cell * 0.042, birch_pal, 0.42, ratio=0.74),
        "bush": _leaf_cluster(cell, seed + 2, 420, cell * 0.095, bush_pal, 0.40, ratio=0.55),
        "fern": _fern(cell, seed + 3),
    }
    return _atlas(cells, LEAF_CELLS, cell)


def pine_texture(size=512, seed=121):
    return _pine_skirt(size, seed)


def grass_atlas(cell=256, seed=131):
    cells = {
        "grass": _grass_tuft(cell, seed),
        "grass2": _grass_tuft(cell, seed + 1, seeds=True),
        "flower": _flowers(cell, seed + 2),
        "reed": _reeds(cell, seed + 3),
    }
    return _atlas(cells, GRASS_CELLS, cell)


# ====================================================================== collection
# name -> (generator, texture options)
SPECS = [
    ("noise", noise_rgba, dict(aniso=0)),
    ("grass", grass_ground, {}),
    ("dirt", dirt_ground, {}),
    ("rock", rock_ground, {}),
    ("sand", sand_ground, {}),
    ("bark", bark_atlas, dict(repeat_u=False, repeat_v=True)),
    ("wood", wood_planks, {}),
    ("stone", stone_wall, {}),
    ("detail", detail_grain, {}),
    ("water_normal", water_normal, {}),
    ("leaves", leaf_atlas, dict(repeat=False, aniso=4)),
    ("pine", pine_texture, dict(repeat_u=True, repeat_v=False, aniso=4)),
    ("grass_atlas", grass_atlas, dict(repeat=False, aniso=4)),
    ("grain", grain_texture, dict(repeat=False, aniso=4)),
    ("dot", soft_dot, dict(repeat=False, aniso=0)),
    ("vignette", vignette, dict(repeat=False, mipmap=False)),
]


def _cache_path():
    """The cache file name carries a hash of the painting code, so it rebuilds itself
    whenever a texture recipe changes."""
    here = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.md5()
    for name in ("texgen.py", "mathutil.py"):
        with open(os.path.join(here, name), "rb") as f:
            h.update(f.read())
    folder = os.path.join(os.path.dirname(here), "cache")
    return folder, os.path.join(folder, "textures_%s.npz" % h.hexdigest()[:12])


def cache_exists():
    return os.path.isfile(_cache_path()[1])


class Textures:
    """All shared textures of the game. Painting them takes a few seconds, so the
    finished images are kept in Ranger/cache and loaded from there the next time."""

    def __init__(self, progress=None, use_cache=True):
        folder, path = _cache_path()
        images = None
        if use_cache and os.path.isfile(path):
            try:
                with np.load(path) as data:
                    images = {name: data[name] for name, _, _ in SPECS}
            except Exception as exc:          # a damaged cache is simply rebuilt
                print("[textures] cache unreadable (%s), painting again" % exc)
                images = None
        if images is None:
            images = {}
            for i, (name, fn, _) in enumerate(SPECS):
                images[name] = to_bytes(fn())
                if progress:
                    progress((i + 1) / len(SPECS))
            if use_cache:
                try:
                    os.makedirs(folder, exist_ok=True)
                    for old in os.listdir(folder):
                        if old.startswith("textures_") and old.endswith(".npz"):
                            os.remove(os.path.join(folder, old))
                    np.savez_compressed(path, **images)
                except OSError as exc:
                    print("[textures] could not write the cache:", exc)
        self.white = make_texture("white", np.full((4, 4, 3), 255, dtype=np.uint8), mipmap=False)
        for name, _, opts in SPECS:
            setattr(self, name, make_texture(name, images[name], **opts))
        if progress:
            progress(1.0)
