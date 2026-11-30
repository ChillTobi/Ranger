"""Small math helpers: scalar utilities, numpy noise and 4x4 transforms."""
import math

import numpy as np

TAU = math.tau


# ------------------------------------------------------------------ scalars
def clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def lerp(a, b, t):
    return a + (b - a) * t


def stride(phase, duty=0.5):
    """Where a leg is in its stride: (on the ground?, how far through that part, 0 .. 1). `duty` is
    the part of a stride the foot spends on the ground; it is set down at phase = pi - pi * duty
    and leaves the ground at pi + pi * duty (so the legs of a pair, half a turn apart, take turns)."""
    w = math.tau * duty
    a = (phase - (math.pi - w * 0.5)) % math.tau
    if a <= w:
        return True, a / w
    return False, (a - w) / (math.tau - w)


def four_legs(v, leg, swing_max, v_full):
    """The walk of a four-legged animal at a speed: (length of a stride, how far the legs swing in
    degrees, the part of a stride a foot is on the ground). `leg`: the length of a leg, `swing_max`:
    how far it swings at most, `v_full`: the speed at which the walk is in full swing. Faster than
    that the stride goes on growing: a trot, with a moment in the air."""
    top = math.sin(math.radians(swing_max))
    long = 4.0 * leg * top * (0.4 + 0.6 * v / v_full)
    s = min(long / (4.0 * leg), top)
    return long, math.degrees(math.asin(s)), min(0.5, 2.0 * leg * s / long)


def smoothstep(e0, e1, x):
    if e0 == e1:
        return 0.0 if x < e0 else 1.0
    t = (x - e0) / (e1 - e0)
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    return t * t * (3.0 - 2.0 * t)


def approach(cur, target, delta):
    """Move cur towards target by at most delta."""
    if cur < target:
        return min(cur + delta, target)
    return max(cur - delta, target)


def damp(cur, target, rate, dt):
    """Frame rate independent exponential smoothing."""
    return target + (cur - target) * math.exp(-rate * dt)


def wrap_angle(a):
    """Wrap degrees to (-180, 180]."""
    a = (a + 180.0) % 360.0 - 180.0
    return a


def angle_diff(a, b):
    """Shortest signed difference a - b in degrees."""
    return wrap_angle(a - b)


def turn_towards(cur, target, max_delta):
    d = angle_diff(target, cur)
    if d > max_delta:
        d = max_delta
    elif d < -max_delta:
        d = -max_delta
    return wrap_angle(cur + d)


def heading_to(dx, dy):
    """Panda heading (degrees) that makes +Y point along (dx, dy)."""
    return math.degrees(math.atan2(-dx, dy))


def heading_vec(h):
    """Unit forward vector (x, y) of a Panda heading in degrees."""
    r = math.radians(h)
    return -math.sin(r), math.cos(r)


def ease_out(t):
    t = clamp(t, 0.0, 1.0)
    return 1.0 - (1.0 - t) * (1.0 - t)


def ease_in(t):
    t = clamp(t, 0.0, 1.0)
    return t * t


def ease_in_out(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ------------------------------------------------------------------ numpy helpers
def np_smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def np_lerp(a, b, t):
    return a + (b - a) * t


class Noise2D:
    """Vectorised gradient noise. With period=N the lattice wraps every N cells,
    so a texture that covers a whole number of periods tiles seamlessly."""

    def __init__(self, seed=0):
        rng = np.random.default_rng(seed)
        perm = rng.permutation(256).astype(np.int64)
        self.perm = np.concatenate([perm, perm])
        ang = rng.random(256) * TAU
        self.gx = np.cos(ang)
        self.gy = np.sin(ang)

    def __call__(self, x, y, period=None, offset=0):
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        x0 = np.floor(x)
        y0 = np.floor(y)
        fx = x - x0
        fy = y - y0
        ix0 = x0.astype(np.int64)
        iy0 = y0.astype(np.int64)
        ix1 = ix0 + 1
        iy1 = iy0 + 1
        if period:
            ix0 %= period
            ix1 %= period
            iy0 %= period
            iy1 %= period
        ox = offset * 71
        oy = offset * 113
        ix0 = (ix0 + ox) & 255
        ix1 = (ix1 + ox) & 255
        iy0 = (iy0 + oy) & 255
        iy1 = (iy1 + oy) & 255
        perm = self.perm
        gx = self.gx
        gy = self.gy
        h00 = perm[perm[ix0] + iy0]
        h10 = perm[perm[ix1] + iy0]
        h01 = perm[perm[ix0] + iy1]
        h11 = perm[perm[ix1] + iy1]
        n00 = gx[h00] * fx + gy[h00] * fy
        n10 = gx[h10] * (fx - 1.0) + gy[h10] * fy
        n01 = gx[h01] * fx + gy[h01] * (fy - 1.0)
        n11 = gx[h11] * (fx - 1.0) + gy[h11] * (fy - 1.0)
        u = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
        v = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
        nx0 = n00 + (n10 - n00) * u
        nx1 = n01 + (n11 - n01) * u
        return (nx0 + (nx1 - nx0) * v) * 1.41421356

    def fbm(self, x, y, octaves=4, lacunarity=2.0, gain=0.5, period=None, ridged=False):
        """Fractal noise, roughly in -1 .. 1 (0 .. 1 when ridged).
        With a period, lacunarity must be an integer so every octave still tiles."""
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        total = np.zeros(np.broadcast(x, y).shape, dtype=np.float64)
        amp = 1.0
        norm = 0.0
        freq = 1.0
        for i in range(octaves):
            p = int(round(period * freq)) if period else None
            if p is not None and p > 256:
                break
            n = self(x * freq, y * freq, p, offset=i)
            if ridged:
                n = 1.0 - np.abs(n)
                n = n * n
            total += n * amp
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm


def tile_grid(size):
    """Pixel centre coordinates in 0..1 for a square tileable texture."""
    c = (np.arange(size, dtype=np.float64) + 0.5) / size
    return np.meshgrid(c, c)


def tile_fbm(noise, size, cells, octaves=4, gain=0.5, ridged=False):
    """Seamlessly tiling fbm image of size x size with `cells` lattice cells across."""
    u, v = tile_grid(size)
    return noise.fbm(u * cells, v * cells, octaves=octaves, gain=gain, period=cells, ridged=ridged)


def spectral_noise(size, beta=2.0, seed=0, low=1.0, high=None):
    """Fast seamlessly tiling noise image (size x size) in about -1 .. 1.

    White noise is filtered in the frequency domain so its amplitude falls off as
    1 / f^(beta / 2). `low` is the lowest frequency kept (features per texture width),
    `high` the highest. beta around 2 looks like fbm, larger is smoother."""
    rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(size) * size
    fx = np.fft.rfftfreq(size) * size
    r = np.sqrt(fx[None, :] ** 2 + fy[:, None] ** 2).astype(np.float32)
    mask = r >= low
    if high is not None:
        mask &= r <= high
    amp = np.zeros_like(r)
    amp[mask] = r[mask] ** np.float32(-beta * 0.5)
    phase = rng.random(r.shape, dtype=np.float32) * np.float32(TAU)
    spec = amp * (np.cos(phase) + 1j * np.sin(phase))
    img = np.fft.irfft2(spec, s=(size, size))
    img /= max(float(img.std()) * 2.6, 1e-12)
    return np.clip(img, -1.0, 1.0)


def to01(a):
    """Map -1 .. 1 noise to 0 .. 1."""
    return a * 0.5 + 0.5


# ------------------------------------------------------------------ 4x4 transforms (column vectors)
def mat_identity():
    return np.identity(4, dtype=np.float64)


def mat_translate(x, y, z):
    m = np.identity(4, dtype=np.float64)
    m[0, 3] = x
    m[1, 3] = y
    m[2, 3] = z
    return m


def mat_scale(x, y=None, z=None):
    if y is None:
        y = x
    if z is None:
        z = x
    m = np.identity(4, dtype=np.float64)
    m[0, 0] = x
    m[1, 1] = y
    m[2, 2] = z
    return m


def mat_rot_x(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4, dtype=np.float64)
    m[1, 1] = c
    m[1, 2] = -s
    m[2, 1] = s
    m[2, 2] = c
    return m


def mat_rot_y(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4, dtype=np.float64)
    m[0, 0] = c
    m[0, 2] = s
    m[2, 0] = -s
    m[2, 2] = c
    return m


def mat_rot_z(deg):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    m = np.identity(4, dtype=np.float64)
    m[0, 0] = c
    m[0, 1] = -s
    m[1, 0] = s
    m[1, 1] = c
    return m


def mat_from_axes(x_axis, y_axis, z_axis, origin=(0.0, 0.0, 0.0)):
    m = np.identity(4, dtype=np.float64)
    m[:3, 0] = x_axis
    m[:3, 1] = y_axis
    m[:3, 2] = z_axis
    m[:3, 3] = origin
    return m


def mat_chain(*mats):
    """mat_chain(A, B, C) applies C first, then B, then A."""
    out = np.identity(4, dtype=np.float64)
    for m in mats:
        out = out @ m
    return out


def normalize(v):
    v = np.asarray(v, dtype=np.float64)
    n = np.linalg.norm(v)
    return v / n if n > 1e-12 else v


def normalize_rows(a):
    a = np.asarray(a, dtype=np.float64)
    n = np.linalg.norm(a, axis=-1, keepdims=True)
    n[n < 1e-12] = 1.0
    return a / n


def mat_align_y(direction, up_hint=(0.0, 0.0, 1.0)):
    """Rotation that maps +Y onto `direction`."""
    y = normalize(direction)
    up = np.asarray(up_hint, dtype=np.float64)
    if abs(float(np.dot(y, up))) > 0.98:
        up = np.array([1.0, 0.0, 0.0])
    x = normalize(np.cross(y, up))
    z = np.cross(x, y)
    return mat_from_axes(x, y, z)


def mat_align_z(direction, x_hint=(1.0, 0.0, 0.0)):
    """Rotation that maps +Z onto `direction`."""
    z = normalize(direction)
    xh = np.asarray(x_hint, dtype=np.float64)
    if abs(float(np.dot(z, xh))) > 0.98:
        xh = np.array([0.0, 1.0, 0.0])
    y = normalize(np.cross(z, xh))
    x = np.cross(y, z)
    return mat_from_axes(x, y, z)
