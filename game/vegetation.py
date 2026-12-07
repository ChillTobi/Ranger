"""Trees, bushes, ferns, grass, rocks and logs: prototype meshes, placement and chunking."""
import math

import numpy as np
from panda3d.core import BitMask32, LODNode

from . import config as cfg
from .mathutil import (mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_scale, mat_translate,
                       normalize, normalize_rows, np_smoothstep)
from .meshgen import Mesh, blob, cylinder, disc, ellipsoid, tube
from .texgen import GRASS_CELLS, LEAF_CELLS, atlas_rect, bark_u

TAU = math.tau
GRASS_ALPHA_HEIGHT = 2.0      # vertex alpha 1.0 stands for this height above the tuft base


# ====================================================================== helpers
def _bark(mesh, kind):
    mesh.uv[:, 0] = bark_u(kind, mesh.uv[:, 0])
    return mesh


def _wind_by_height(mesh, height, power=2.0, amount=0.35):
    z = np.clip(mesh.pos[:, 2] / max(height, 0.1), 0.0, 1.0)
    mesh.col[:, 3] = z ** power * amount
    return mesh


def _random_basis(rng):
    a = normalize(rng.normal(size=3))
    b = rng.normal(size=3)
    b = normalize(b - a * np.dot(a, b))
    return a, b


def _leaf_cards(rng, center, radius, count, rect, size_range, canopy_center, canopy_radius,
                tone=1.0, wind=(0.25, 0.6), flat_bias=0.0):
    """Randomly oriented textured quads filling a ball: one clump of leaves.
    Normals point away from the canopy centre so the crown shades like a volume."""
    u0, v0, u1, v1 = rect
    pos = np.zeros((count, 4, 3))
    for i in range(count):
        a, b = _random_basis(rng)
        if flat_bias > 0.0:
            # lean towards horizontal cards (seen from below they hide the sky)
            up = np.array([0.0, 0.0, 1.0])
            n = normalize(np.cross(a, b) * (1.0 - flat_bias) + up * flat_bias * rng.choice([-1.0, 1.0]))
            a = normalize(a - n * np.dot(a, n))
            b = np.cross(n, a)
        off = normalize(rng.normal(size=3)) * radius * 0.62 * rng.random() ** 0.5
        off[2] *= 0.8
        c = np.asarray(center) + off
        s = radius * rng.uniform(*size_range) * 0.5
        pos[i, 0] = c - a * s - b * s
        pos[i, 1] = c + a * s - b * s
        pos[i, 2] = c + a * s + b * s
        pos[i, 3] = c - a * s + b * s
    p = pos.reshape(-1, 3)
    cc = np.asarray(canopy_center, dtype=np.float64)
    rel = p - cc
    dist = np.linalg.norm(rel, axis=1)
    nrm = normalize_rows(normalize_rows(rel) * 0.8 + np.array([0.0, 0.0, 0.42]))
    shade = 0.50 + 0.58 * np.clip(dist / max(canopy_radius, 0.1), 0.0, 1.0)
    shade *= 0.86 + 0.16 * np.clip(rel[:, 2] / max(canopy_radius, 0.1), -1.0, 1.0)
    card_tone = np.repeat(rng.uniform(0.86, 1.12, count), 4)
    col = np.ones((len(p), 4))
    col[:, :3] = (shade * card_tone * tone)[:, None]
    col[:, 3] = np.repeat(rng.uniform(wind[0], wind[1], count), 4)
    uv = np.tile(np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]), (count, 1))
    base = np.arange(count) * 4
    tri = np.concatenate([np.stack([base, base + 1, base + 2], axis=1),
                          np.stack([base, base + 2, base + 3], axis=1)])
    m = Mesh()
    m.add(p, nrm, uv, tri, col)
    return m


def _crown_fill(seed, canopy_c, canopy_r, rb, ends, rect, tone, wind, droop=0.0):
    """Small clumps of leaves on the crown's outer shell, where the clumps at the branch ends leave
    gaps: the crown reads as one rounded mass instead of a few balls stuck together.
    (With a generator of their own, so that the forest stands where it stood before them.)"""
    rng = np.random.default_rng(seed)
    cc = np.asarray(canopy_c, dtype=np.float64)
    ends = np.asarray(ends, dtype=np.float64)
    parts = []
    tries = 0
    while len(parts) < 7 and tries < 40:
        tries += 1
        d = normalize(rng.normal(size=3) * np.array([1.0, 1.0, 0.7]) + np.array([0.0, 0.0, 0.25]))
        c = cc + d * (canopy_r - rb) * np.array([1.0, 1.0, 0.8])
        c[2] -= rb * droop
        if np.min(np.linalg.norm(ends - c, axis=1)) < rb * 1.1:
            continue                    # (a clump is there already)
        parts.append(_leaf_cards(rng, c, rb * 0.8, 3, rect, (1.3, 1.8), canopy_c, canopy_r, tone, wind, 0.25))
    return parts


def _branch(rng, start, direction, length, r0, r1, kind, bend=0.25, segs=5, steps=4):
    """A tapering, slightly bent branch; returns (mesh, end point, end direction)."""
    d = normalize(direction)
    pts = [np.asarray(start, dtype=np.float64)]
    side = normalize(np.cross(d, rng.normal(size=3)))
    for i in range(1, steps + 1):
        t = i / steps
        dd = normalize(d + side * bend * math.sin(t * math.pi) * 0.6 + np.array([0, 0, bend * 0.5 * t]))
        pts.append(pts[-1] + dd * (length / steps))
    radii = [r0 + (r1 - r0) * (i / steps) ** 0.8 for i in range(steps + 1)]
    m = tube(pts, radii, segs=segs, mirror_u=True, v_scale=1.0 / 2.5)
    _bark(m, kind)
    end_dir = normalize(pts[-1] - pts[-2])
    return m, pts[-1], end_dir


def _roots(seed, trunk, r0, kind, count, reach=3.2, segs=5):
    """Roots spreading from the foot of a trunk into the ground: the flare a big tree stands on.
    (With a generator of their own, so that the forest stands where it stood before them.)"""
    rng = np.random.default_rng(seed)
    phase = rng.random() * TAU
    for i in range(count):
        a = phase + i / count * TAU + rng.normal(0.0, 0.22)
        ca, sa = math.cos(a), math.sin(a)
        k = rng.uniform(0.75, 1.15) * reach
        top = rng.uniform(0.55, 0.85)
        pts = [(ca * r0 * 0.35, sa * r0 * 0.35, top + r0 * 0.6),
               (ca * r0 * 0.85, sa * r0 * 0.85, top * 0.45),
               (ca * r0 * 1.6 * k / 3.2, sa * r0 * 1.6 * k / 3.2, 0.06),
               (ca * r0 * k, sa * r0 * k, -0.22)]
        radii = [r0 * 0.50, r0 * 0.42, r0 * 0.26, r0 * 0.07]
        m = tube(pts, radii, segs=segs, mirror_u=True, v_scale=1.0 / 3.0)
        _bark(m, kind)
        trunk.add_mesh(m)


_ROCKS = []


def _rock_models():
    """The boulders made in Blender (tools/models/rocks.py): about 2 across and 1.44 high, as blob(1, 1, 0.72)."""
    if not _ROCKS:
        from .personfile import read_static
        for i in range(8):
            m = read_static("models/rock_%d.glb" % (i + 1))
            if m is None:
                break
            _ROCKS.append(m)
        if not _ROCKS:
            _ROCKS.append(None)
    return [m for m in _ROCKS if m is not None]


def boulder(rx, ry, rz, seed=0, uv_scale=0.45, **blob_args):
    """A rock of half-sizes rx, ry, rz: one of the boulders made in Blender (which one by `seed`), stretched
    to that size, the rock picture laid over it; the noisy blob of before if their files are missing."""
    models = _rock_models()
    if not models:
        return blob(rx, ry, rz, seed=seed, uv_scale=uv_scale, **blob_args)
    m = models[seed % len(models)].copy().transform(mat_scale(rx, ry, rz / 0.72))
    m.box_uv(uv_scale)
    return m


# ====================================================================== tree prototypes
class TreeProto:
    __slots__ = ("trunk", "leaves", "pine", "radius", "height", "kind", "fruit", "limbs")

    def __init__(self, kind, trunk, leaves, pine, radius, height):
        self.kind = kind
        self.trunk = trunk
        self.leaves = leaves
        self.pine = pine
        self.radius = radius
        self.height = height
        self.fruit = ()
        self.limbs = ()


def make_pine(rng, height, simple=False):
    r0 = 0.10 + height * 0.017
    lean = rng.normal(0.0, 0.010, 2)
    n = 6
    pts = []
    radii = []
    for i in range(n):
        t = i / (n - 1)
        z = -0.5 + t * (height + 0.5)
        pts.append((lean[0] * z * z * 0.08, lean[1] * z * z * 0.08, z))
        radii.append(r0 * (1.0 - t) ** 0.9 + 0.012)
    radii[0] *= 1.45
    trunk = tube(pts, radii, segs=5 if simple else 7, mirror_u=True, v_scale=1.0 / 3.0)
    _bark(trunk, "pine")
    if not simple:
        _roots(int(height * 97) + 5, trunk, r0, "pine", 3 + int(height * 7) % 2, 2.6)

    def axis(z):
        return np.array([lean[0] * z * z * 0.08, lean[1] * z * z * 0.08, z])

    rmax = height * rng.uniform(0.17, 0.215)
    h0 = max(height * rng.uniform(0.20, 0.32), 2.5 + rmax * 0.62)
    if not simple:
        # dead stubs below the crown
        for _ in range(rng.integers(2, 5)):
            z = rng.uniform(1.6, h0)
            a = rng.random() * TAU
            d = (math.cos(a), math.sin(a), rng.uniform(-0.15, 0.25))
            m, _, _ = _branch(rng, axis(z), d, rng.uniform(0.4, 1.1), 0.035, 0.012, "pine", 0.1, 4, 2)
            trunk.add_mesh(m)
    _wind_by_height(trunk, height, 2.0, 0.30)

    layers = max(5, int(height * (0.55 if simple else 0.95)))
    parts = []
    tone = rng.uniform(0.9, 1.08)
    for li in range(layers):
        t = li / (layers - 1)
        z = h0 + (height * 0.97 - h0) * t ** 0.92
        R = (rmax * (1.0 - t) ** 0.85 + 0.22) * rng.uniform(0.88, 1.12)
        droop = R * rng.uniform(0.36, 0.52)
        S = int(np.clip(round(R * 4.2), 5, 11))
        if simple:
            S = max(5, S - 3)
        ang = np.arange(S + 1) / S * TAU + rng.random() * TAU
        jr = rng.uniform(0.82, 1.16, S + 1)
        jz = rng.uniform(0.75, 1.2, S + 1)
        jr[-1] = jr[0]
        jz[-1] = jz[0]
        c = axis(z)
        rin = max(r0 * (1.0 - z / height), 0.02)
        ca = np.cos(ang)
        sa = np.sin(ang)
        inner = np.stack([c[0] + ca * rin, c[1] + sa * rin, np.full(S + 1, z + R * 0.26)], axis=1)
        mid = np.stack([c[0] + ca * R * 0.55 * jr, c[1] + sa * R * 0.55 * jr,
                        z + R * 0.10 - droop * 0.28 * jz], axis=1)
        outer = np.stack([c[0] + ca * R * jr, c[1] + sa * R * jr, z - droop * jz], axis=1)
        pos = np.concatenate([inner, mid, outer])
        radial = np.stack([ca, sa, np.zeros(S + 1)], axis=1)
        n_in = normalize_rows(radial * 0.35 + np.array([0, 0, 0.94]))
        n_mid = normalize_rows(radial * 0.62 + np.array([0, 0, 0.78]))
        n_out = normalize_rows(radial * 0.86 + np.array([0, 0, 0.50]))
        nrm = np.concatenate([n_in, n_mid, n_out])
        reps = max(2, int(round(TAU * R / 1.15)))
        u = np.arange(S + 1) / S * reps
        uv = np.concatenate([np.stack([u, np.full(S + 1, 0.985)], axis=1),
                             np.stack([u, np.full(S + 1, 0.52)], axis=1),
                             np.stack([u, np.full(S + 1, 0.015)], axis=1)])
        lt = tone * rng.uniform(0.9, 1.1) * (0.9 + 0.16 * t)
        sway = (z / height) ** 2 * 0.30
        col = np.ones((3 * (S + 1), 4))
        col[:S + 1, :3] = 0.42 * lt
        col[S + 1:2 * (S + 1), :3] = 0.78 * lt
        col[2 * (S + 1):, :3] = 1.0 * lt
        col[:S + 1, 3] = sway
        col[S + 1:2 * (S + 1), 3] = sway + 0.10
        col[2 * (S + 1):, 3] = sway + 0.26
        idx = np.arange(S)
        tri = []
        for ring in (0, 1):
            a = ring * (S + 1) + idx
            b = a + 1
            d = a + (S + 1)
            e = d + 1
            tri.append(np.stack([a, d, e], axis=1))
            tri.append(np.stack([a, e, b], axis=1))
        m = Mesh()
        m.add(pos, nrm, uv, np.concatenate(tri), col)
        parts.append(m)
    pine = Mesh.merged(parts)
    return TreeProto("pine", trunk, None, pine, r0 * 1.15, height)


def _broadleaf(rng, height, kind, simple=False):
    oak = kind == "oak"
    r0 = (0.17 + height * 0.021) if oak else (0.075 + height * 0.007)
    trunk_h = height * (rng.uniform(0.30, 0.40) if oak else rng.uniform(0.50, 0.62))
    bark = "oak" if oak else "birch"
    wob = 0.10 if oak else 0.05
    pts = [np.array([0.0, 0.0, -0.5])]
    n = 5
    for i in range(1, n + 1):
        t = i / n
        pts.append(np.array([rng.normal(0, wob) * t * height * 0.1, rng.normal(0, wob) * t * height * 0.1,
                             -0.5 + (trunk_h + 0.5) * t]))
    radii = [r0 * (1.0 - 0.42 * (i / n)) for i in range(n + 1)]
    radii[0] *= 1.5
    trunk = tube(pts, radii, segs=6 if simple else 10, mirror_u=True, v_scale=1.0 / 3.0)
    _bark(trunk, bark)
    if oak and not simple:
        _roots(int(height * 89) + 3, trunk, r0, "oak", 4 + int(height * 5) % 2, 3.4)
    fork = pts[-1]
    rf = radii[-1]
    rect = atlas_rect(LEAF_CELLS, "oak" if oak else "birch")

    ends = []
    n_br = rng.integers(4, 6) if oak else rng.integers(4, 7)
    phase = rng.random() * TAU
    for i in range(n_br):
        a = phase + i / n_br * TAU + rng.normal(0, 0.25)
        if oak:
            el = rng.uniform(0.45, 1.0)
            ln = height * rng.uniform(0.30, 0.44)
            start = fork - np.array([0, 0, rng.uniform(0.0, trunk_h * 0.18)])
        else:
            el = rng.uniform(0.75, 1.2)
            ln = height * rng.uniform(0.20, 0.34)
            start = fork - np.array([0, 0, rng.uniform(0.0, trunk_h * 0.35)])
        d = (math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        m, end, ed = _branch(rng, start, d, ln, rf * (0.62 if oak else 0.5), 0.03, bark,
                             0.3, 4 if simple else 6, 3 if simple else 6)
        trunk.add_mesh(m)
        ends.append(end)
        if oak and not simple:
            # one side branch
            sd = normalize(ed + normalize(rng.normal(size=3)) * 0.8 + np.array([0, 0, 0.3]))
            mid = start + (end - start) * 0.55
            m2, end2, _ = _branch(rng, mid, sd, ln * 0.55, rf * 0.3, 0.025, bark, 0.2, 4, 5)
            trunk.add_mesh(m2)
            ends.append(end2)
    # the leader
    ld = (rng.normal(0, 0.12), rng.normal(0, 0.12), 1.0)
    lead_len = height - trunk_h - height * 0.12
    m, end, _ = _branch(rng, fork, ld, lead_len, rf * 0.8, 0.035, bark, 0.15, 4 if simple else 6, 3 if simple else 6)
    trunk.add_mesh(m)
    ends.append(end)
    if oak:
        ends.append(fork + (end - fork) * 0.5 + np.array([rng.normal(0, 0.5), rng.normal(0, 0.5), 0.0]))
    _wind_by_height(trunk, height, 2.0, 0.28 if oak else 0.40)

    ends = np.array(ends)
    canopy_c = ends.mean(axis=0)
    rb = height * (rng.uniform(0.19, 0.24) if oak else rng.uniform(0.13, 0.165))
    canopy_r = float(np.linalg.norm(ends - canopy_c, axis=1).max()) + rb
    tone = rng.uniform(0.9, 1.08)
    parts = []
    per = (5 if simple else 8) if oak else (4 if simple else 6)
    for e in ends:
        c = e.copy()
        if not oak:
            c[2] -= rb * 0.35           # birch foliage hangs
        parts.append(_leaf_cards(rng, c, rb, per, rect, (1.5, 2.1) if oak else (1.5, 2.2),
                                 canopy_c, canopy_r, tone, (0.22, 0.5) if oak else (0.35, 0.7), 0.25))
    if oak and not simple:
        parts.append(_leaf_cards(rng, canopy_c, canopy_r * 0.55, 8, rect, (1.0, 1.5), canopy_c, canopy_r,
                                 tone * 0.9, (0.2, 0.4), 0.5))
    if not simple:
        parts.extend(_crown_fill(int(height * 113) + (1 if oak else 2), canopy_c, canopy_r, rb, ends, rect,
                                 tone, (0.22, 0.5) if oak else (0.35, 0.7), 0.0 if oak else 0.35))
    leaves = Mesh.merged(parts)
    return TreeProto(kind, trunk, leaves, None, r0 * 1.2, height)


def make_oak(rng, height, simple=False):
    return _broadleaf(rng, height, "oak", simple)


def make_birch(rng, height, simple=False):
    return _broadleaf(rng, height, "birch", simple)


def make_apple_tree(rng, height):
    """An old apple tree: a short, crooked trunk, a few strong limbs spreading low and wide, and a
    round crown whose lowest leaves hang within reach. TreeProto.fruit holds where its apples hang
    out of reach, as (x, y, z) about its foot; the ones within reach are pickups (see Pickups)."""
    r0 = 0.11 + height * 0.012
    trunk_h = rng.uniform(1.35, 1.6)
    pts = [np.array([0.0, 0.0, -0.4])]
    for i in range(1, 5):
        t = i / 4
        pts.append(np.array([rng.normal(0, 0.06) * t, rng.normal(0, 0.06) * t, -0.4 + (trunk_h + 0.4) * t]))
    radii = [r0 * (1.0 - 0.3 * (i / 4)) for i in range(5)]
    radii[0] *= 1.4
    trunk = tube(pts, radii, segs=7, mirror_u=True, v_scale=1.0 / 3.0)
    _bark(trunk, "oak")
    fork = pts[-1]
    rf = radii[-1]
    rect = atlas_rect(LEAF_CELLS, "oak")
    ends = []
    n_br = 5
    phase = rng.random() * TAU
    for i in range(n_br):
        a = phase + i / n_br * TAU + rng.normal(0, 0.2)
        el = rng.uniform(0.30, 0.65)                    # the limbs spread wide, not up
        ln = height * rng.uniform(0.36, 0.46)
        d = (math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        m, end, ed = _branch(rng, fork, d, ln, rf * 0.62, 0.03, "oak", 0.35, 5, 4)
        trunk.add_mesh(m)
        ends.append(end)
        sd = normalize(ed + normalize(rng.normal(size=3)) * 0.7 + np.array([0, 0, 0.5]))
        m2, end2, _ = _branch(rng, fork + (end - fork) * 0.5, sd, ln * 0.5, rf * 0.28, 0.02, "oak", 0.2, 4, 3)
        trunk.add_mesh(m2)
        ends.append(end2)
    m, end, _ = _branch(rng, fork, (rng.normal(0, 0.15), rng.normal(0, 0.15), 1.0), height - trunk_h - 1.0,
                        rf * 0.6, 0.03, "oak", 0.2, 5, 4)
    trunk.add_mesh(m)
    ends.append(end)
    _wind_by_height(trunk, height, 2.0, 0.30)
    ends = np.array(ends)
    canopy_c = ends.mean(axis=0)
    rb = height * 0.24
    canopy_r = float(np.linalg.norm(ends - canopy_c, axis=1).max()) + rb
    parts = [_leaf_cards(rng, e, rb, 7, rect, (1.1, 1.6), canopy_c, canopy_r, 1.08, (0.25, 0.55), 0.35) for e in ends]
    parts.append(_leaf_cards(rng, canopy_c, canopy_r * 0.6, 10, rect, (1.0, 1.4), canopy_c, canopy_r, 1.0,
                             (0.2, 0.4), 0.5))
    proto = TreeProto("apple", trunk, Mesh.merged(parts), None, r0 * 1.2, height)
    # apples in the crown, out of reach (above 2.6 m)
    fruit = []
    for e in ends:
        for _ in range(7):
            q = e + normalize(rng.normal(size=3)) * rb * rng.uniform(0.75, 1.0)
            if q[2] > 2.6:
                fruit.append((float(q[0]), float(q[1]), float(q[2])))
    proto.fruit = fruit
    proto.limbs = [(float(e[0]), float(e[1]), float(e[2])) for e in ends]
    return proto


def apple_mesh(x, y, z, k=1.0, color=(0.80, 0.14, 0.10, 1.0)):
    """One apple hanging from the tree (world space): a little flattened ball and its stalk."""
    m = ellipsoid(0.040 * k, 0.040 * k, 0.036 * k, 8, 5, color, (x, y, z))
    up = np.clip(m.nrm[:, 2], 0.0, 1.0)
    m.col[:, 1] += 0.30 * up                            # yellow-green where the sun does not reach
    m.add_mesh(tube([(x, y, z + 0.03 * k), (x + 0.004, y, z + 0.06 * k)], [0.003, 0.002], segs=3,
                    color=(0.30, 0.22, 0.12, 1.0)))
    return m


def make_walnut_tree(rng, height):
    """An old walnut tree: a tall, straight grey trunk, a few heavy limbs rising out wide from it, and
    a broad, high crown of light green. Its green nuts hang high in the crown (TreeProto.fruit); the
    ripe ones lie in the grass beneath (see Pickups)."""
    r0 = 0.20 + height * 0.016
    trunk_h = rng.uniform(2.8, 3.4)
    pts = [np.array([0.0, 0.0, -0.5])]
    for i in range(1, 6):
        t = i / 5
        pts.append(np.array([rng.normal(0, 0.04) * t, rng.normal(0, 0.04) * t, -0.5 + (trunk_h + 0.5) * t]))
    radii = [r0 * (1.0 - 0.32 * (i / 5)) for i in range(6)]
    radii[0] *= 1.45
    trunk = tube(pts, radii, segs=9, mirror_u=True, v_scale=1.0 / 3.0)
    _bark(trunk, "oak")
    fork = pts[-1]
    rf = radii[-1]
    rect = atlas_rect(LEAF_CELLS, "oak")
    ends = []
    phase = rng.random() * TAU
    for i in range(6):
        a = phase + i / 6 * TAU + rng.normal(0, 0.2)
        el = rng.uniform(0.55, 0.85)
        ln = height * rng.uniform(0.34, 0.42)
        d = (math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        m, end, ed = _branch(rng, fork - np.array([0, 0, rng.uniform(0.0, 0.5)]), d, ln, rf * 0.55, 0.03, "oak",
                             0.28, 5, 4)
        trunk.add_mesh(m)
        ends.append(end)
        sd = normalize(ed + normalize(rng.normal(size=3)) * 0.8 + np.array([0, 0, 0.2]))
        m2, end2, _ = _branch(rng, fork + (end - fork) * 0.6, sd, ln * 0.5, rf * 0.25, 0.02, "oak", 0.2, 4, 3)
        trunk.add_mesh(m2)
        ends.append(end2)
    m, end, _ = _branch(rng, fork, (rng.normal(0, 0.1), rng.normal(0, 0.1), 1.0), height - trunk_h - 1.4,
                        rf * 0.6, 0.035, "oak", 0.15, 5, 4)
    trunk.add_mesh(m)
    ends.append(end)
    _wind_by_height(trunk, height, 2.0, 0.26)
    ends = np.array(ends)
    canopy_c = ends.mean(axis=0)
    rb = height * 0.20
    canopy_r = float(np.linalg.norm(ends - canopy_c, axis=1).max()) + rb
    parts = [_leaf_cards(rng, e, rb, 7, rect, (1.3, 1.8), canopy_c, canopy_r, 1.16, (0.25, 0.55), 0.3) for e in ends]
    parts.append(_leaf_cards(rng, canopy_c, canopy_r * 0.55, 10, rect, (1.0, 1.5), canopy_c, canopy_r, 1.05,
                             (0.2, 0.4), 0.5))
    proto = TreeProto("walnut", trunk, Mesh.merged(parts), None, r0 * 1.2, height)
    fruit = []
    for e in ends:
        for _ in range(5):
            q = e + normalize(rng.normal(size=3)) * rb * rng.uniform(0.75, 1.0)
            if q[2] > 3.5:
                fruit.append((float(q[0]), float(q[1]), float(q[2])))
    proto.fruit = fruit
    proto.limbs = [(float(e[0]), float(e[1]), float(e[2])) for e in ends]
    return proto


def walnut_mesh(x, y, z):
    """A green walnut in its husk, hanging in the crown (world space)."""
    m = ellipsoid(0.034, 0.032, 0.038, 7, 5, (0.40, 0.54, 0.20, 1.0), (x, y, z))
    up = np.clip(m.nrm[:, 2], 0.0, 1.0)
    m.col[:, 1] += 0.10 * up
    return m


def make_dead_tree(rng, height):
    r0 = 0.16 + height * 0.02
    pts = [np.array([0.0, 0.0, -0.4])]
    n = 5
    for i in range(1, n + 1):
        t = i / n
        pts.append(np.array([rng.normal(0, 0.12) * t, rng.normal(0, 0.12) * t, -0.4 + (height * 0.7 + 0.4) * t]))
    radii = [r0 * (1.0 - 0.6 * (i / n)) for i in range(n + 1)]
    radii[0] *= 1.4
    trunk = tube(pts, radii, segs=7, mirror_u=True, v_scale=1.0 / 3.0, cap_end=True)
    _bark(trunk, "dead")
    for i in range(rng.integers(4, 7)):
        z = rng.uniform(height * 0.25, height * 0.68)
        a = rng.random() * TAU
        el = rng.uniform(0.1, 0.8)
        d = (math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el))
        k = min(int(z / (height * 0.7) * n), n - 1)
        start = pts[k] + (pts[k + 1] - pts[k]) * 0.5
        m, end, ed = _branch(rng, start, d, rng.uniform(1.0, 2.6), r0 * 0.3, 0.02, "dead", 0.35, 5, 4)
        trunk.add_mesh(m)
        if rng.random() < 0.6:
            sd = normalize(ed + normalize(rng.normal(size=3)) * 0.9)
            m2, _, _ = _branch(rng, end - ed * 0.5, sd, rng.uniform(0.5, 1.2), 0.03, 0.012, "dead", 0.3, 4, 3)
            trunk.add_mesh(m2)
    trunk.set_alpha(0.0)
    return TreeProto("dead", trunk, None, None, r0 * 1.2, height * 0.7)


_UNDERGROWTH = {}
_UNDERGROWTH_TURN = {"fern": 0, "bush": 0}


def _undergrowth_model(kind, count, size):
    """One of the ferns or bushes made in Blender (tools/models/undergrowth.py), in turn, at this size;
    None if the files are not there. The leaves get normals that point out from the middle of the plant
    and up, so that it shades as one round thing, as the leaf cards of the trees do."""
    from .personfile import read_static
    if kind not in _UNDERGROWTH:
        models = []
        for i in range(count):
            m = read_static("models/%s_%d.glb" % (kind, i + 1))
            if m is None:
                models = []
                break
            p = m.pos
            if kind == "bush":
                rel = p - np.array([0.0, 0.0, 0.25])
                m.nrm[:] = normalize_rows(normalize_rows(rel * np.array([1.0, 1.0, 1.3])) * 0.8 + np.array([0.0, 0.0, 0.42]))
            else:
                rel = np.concatenate([p[:, :2], np.zeros((len(p), 1))], axis=1)
                m.nrm[:] = normalize_rows(rel * 0.9 + np.array([0.0, 0.0, 1.0]))
            models.append(m)
        _UNDERGROWTH[kind] = models
    models = _UNDERGROWTH[kind]
    if not models:
        return None
    i = _UNDERGROWTH_TURN[kind]
    _UNDERGROWTH_TURN[kind] = i + 1
    return models[i % len(models)].copy().transform(mat_scale(size))


def make_bush(rng, size=1.0):
    m = _make_bush_cards(rng, size)          # (drawn all the same: the dice of what follows stay as they were)
    return _undergrowth_model("bush", 3, size) or m


def make_fern(rng, size=1.0):
    m = _make_fern_cards(rng, size)
    return _undergrowth_model("fern", 4, size) or m


def _make_bush_cards(rng, size=1.0):
    rect = atlas_rect(LEAF_CELLS, "bush")
    parts = []
    centers = [np.array([rng.normal(0, 0.3), rng.normal(0, 0.3), rng.uniform(0.45, 0.75)]) * size
               for _ in range(rng.integers(2, 4))]
    cc = np.mean(centers, axis=0)
    cc[2] = 0.2 * size
    for c in centers:
        parts.append(_leaf_cards(rng, c, 0.62 * size, 5, rect, (1.5, 2.0), cc, 1.2 * size,
                                 rng.uniform(0.85, 1.05), (0.15, 0.4), 0.15))
    return Mesh.merged(parts)


def _make_fern_cards(rng, size=1.0):
    """Arching fronds around a centre (the plain fern, when the model made in Blender is missing)."""
    u0, v0, u1, v1 = atlas_rect(LEAF_CELLS, "fern")
    m = Mesh()
    n = rng.integers(5, 8)
    phase = rng.random() * TAU
    for i in range(n):
        a = phase + i / n * TAU + rng.normal(0, 0.2)
        ln = size * rng.uniform(0.55, 0.95)
        w = ln * 0.42
        d = np.array([math.cos(a), math.sin(a), 0.0])
        side = np.array([-math.sin(a), math.cos(a), 0.0])
        rise = rng.uniform(0.45, 0.8)
        pts = [np.array([0, 0, 0.02]) + d * 0.04,
               d * ln * 0.5 + np.array([0, 0, ln * rise * 0.62]),
               d * ln + np.array([0, 0, ln * rise * 0.42])]
        tone = rng.uniform(0.8, 1.05)
        pos = []
        uv = []
        col = []
        for k, p in enumerate(pts):
            t = k / 2.0
            ww = w * (0.55 + 0.45 * math.sin(math.pi * (0.2 + 0.6 * t)))
            pos += [p - side * ww * 0.5, p + side * ww * 0.5]
            uv += [(u0, v0 + (v1 - v0) * t), (u1, v0 + (v1 - v0) * t)]
            col += [(tone * (0.7 + 0.3 * t),) * 3 + (0.1 + 0.5 * t,)] * 2
        m.add(pos, (0, 0, 1), uv, [(0, 1, 3), (0, 3, 2), (2, 3, 5), (2, 5, 4)], col)
    return m


_WOOD = {}
_WOOD_TURN = {"stump": 0, "log": 0}
LOG_LENGTHS = (2.5, 3.5, 4.5, 5.5)          # the logs made in Blender, 0.28 their radius at the foot


def _wood_models(kind, count):
    """The stumps and logs made in Blender (tools/models/logs.py); [] if the files are missing. Their bare
    wood (alpha 0.02, the cut faces and where the bark came off) is lightened as the old stump's top was."""
    if kind not in _WOOD:
        from .personfile import read_static
        models = []
        for i in range(count):
            m = read_static("models/%s_%d.glb" % (kind, i + 1))
            if m is None:
                models = []
                break
            wood = m.col[:, 3] > 0.014
            m.col[wood, :3] *= np.array([1.25, 1.1, 0.85], dtype=np.float32)
            models.append(m)
        _WOOD[kind] = models
    return _WOOD[kind]


def make_stump(rng, radius=0.35, height=0.5):
    m = _make_stump_plain(rng, radius, height)      # (drawn all the same: the dice of what follows stay as they were)
    models = _wood_models("stump", 4)
    if not models:
        return m
    i = _WOOD_TURN["stump"]
    _WOOD_TURN["stump"] = i + 1
    return models[i % len(models)].copy().transform(mat_scale(radius, radius, height))


def make_log(rng, length=4.0, radius=0.28):
    m = _make_log_plain(rng, length, radius)
    models = _wood_models("log", len(LOG_LENGTHS))
    if not models:
        return m
    k = int(np.argmin([abs(length - L) for L in LOG_LENGTHS]))
    return models[k].copy().transform(mat_scale(length / LOG_LENGTHS[k], radius / 0.28, radius / 0.28))


def _make_stump_plain(rng, radius=0.35, height=0.5):
    side = cylinder(radius * 1.25, radius, height + 0.3, segs=9, cap_top=False, z0=-0.3, mirror_u=True, v_scale=0.4)
    _bark(side, "dead")
    top = disc(radius, 9, height, uv_scale=0.2)
    top.uv[:, 0] = bark_u("dead", np.clip(top.uv[:, 0] * 0.5 + 0.5, 0, 1))
    top.set_color((1.25, 1.1, 0.85, 1.0))
    side.add_mesh(top)
    side.set_alpha(0.0)
    return side


def _make_log_plain(rng, length=4.0, radius=0.28):
    pts = [(-length * 0.5, 0, 0), (-length * 0.17, 0, rng.normal(0, 0.03)), (length * 0.17, 0, rng.normal(0, 0.03)),
           (length * 0.5, 0, 0)]
    m = tube(pts, [radius, radius * 0.96, radius * 0.9, radius * 0.84], segs=9, cap_start=True, cap_end=True,
             mirror_u=True, v_scale=0.4)
    _bark(m, "dead")
    m.set_alpha(0.0)
    return m


# ====================================================================== placement
# No tree grows above the tree line: the wood thins out between these two heights (metres), and the
# top of the pass, the glacier and the peaks stand bare. Nor does one grow this near the glacier's ice.
TREE_LINE = (52.0, 60.0)
GLACIER_BARE = 32.0

class Collider:
    """A vertical cylinder obstacle; `top` lets creatures stand on low ones."""
    __slots__ = ("x", "y", "r", "bottom", "top", "kind")

    def __init__(self, x, y, r, bottom, top, kind="tree"):
        self.x = x
        self.y = y
        self.r = r
        self.bottom = bottom
        self.top = top
        self.kind = kind


class Vegetation:
    CHUNKS = 10

    def __init__(self, gfx, terrain, parent):
        self.gfx = gfx
        self.terrain = terrain
        self.root = parent.attachNewNode("vegetation")
        self.colliders = []
        self.tree_positions = []          # (x, y, kind) of every tree in the play area
        self.rng = np.random.default_rng(cfg.WORLD_SEED + 7)
        self.grass_nodes = []
        self._keepout = []                # (x, y, r): places that must stay free
        self.grass_gaps = []              # (x, y, r): no grass here (plants to gather, the cave's floor)
        self.fruit = []                   # world space meshes of the apples that hang out of reach
        self.apple_trees = []             # where the apple trees stand, and the ends of their limbs
        self.walnut_trees = []            # and the walnut trees

    def keep_clear(self, x, y, r):
        self._keepout.append((x, y, r))

    # ------------------------------------------------------------------ trees
    def build_trees(self):
        rng = self.rng
        ter = self.terrain
        protos = {
            "pine": [make_pine(rng, h) for h in (10.5, 12.5, 14.5, 16.5, 13.5, 11.5)],
            "oak": [make_oak(rng, h) for h in (8.5, 10.0, 11.5, 9.5, 12.5)],
            "birch": [make_birch(rng, h) for h in (9.0, 10.5, 12.0, 11.0)],
            "pine_far": [make_pine(rng, h, True) for h in (11.0, 14.0, 17.0)],
            "dead": [make_dead_tree(rng, h) for h in (7.0, 9.0)],
            # (made with a generator of their own, so that the forest above is the same as it was before them)
            "apple": [make_apple_tree(np.random.default_rng(cfg.WORLD_SEED + 211 + i), h)
                      for i, h in enumerate((5.6, 6.2, 5.2))],
            "walnut": [make_walnut_tree(np.random.default_rng(cfg.WORLD_SEED + 231 + i), h)
                       for i, h in enumerate((12.0, 13.5, 11.0))],
        }
        self.protos = protos
        half = ter.half
        cell = 4.3
        n = int(ter.size / cell)
        gx, gy = np.meshgrid(np.arange(n), np.arange(n))
        x = (gx + rng.random((n, n))) * cell - half
        y = (gy + rng.random((n, n))) * cell - half
        x = x.reshape(-1)
        y = y.reshape(-1)
        keep = (np.abs(x) < half - 2.0) & (np.abs(y) < half - 2.0)
        x = x[keep]
        y = y[keep]
        # (everything is decided on the land as it was before the cave and the pass, see Terrain.altered)
        h = ter.heights0(x, y)
        slope = ter.slopes0(x, y)
        dens = ter.forest_density(x, y)
        pdist = ter.mask(ter.path_dist0, x, y)
        r0 = np.hypot(x, y)
        prob = 0.10 + 0.86 * dens ** 1.25
        # the mountain sides are wooded up to the rock
        mountain = r0 > 134.0
        prob = np.where(mountain, 0.62 * np_smoothstep(50.0, 22.0, h), prob)
        ok = (h > 0.75) & (slope < 0.95) & (pdist > 2.6) & (rng.random(len(x)) < prob)
        sx, sy = cfg.START_POS
        ok &= np.hypot(x - sx, y - sy) > 5.0
        for kx, ky, kr in self._keepout:
            ok &= np.hypot(x - kx, y - ky) > kr
        x = x[ok]
        y = y[ok]
        h = h[ok]
        r0 = r0[ok]
        # species: pines to the north and on high ground, birches near the water
        tn = ter.noise.fbm(x / 64.0 + 31.0, y / 64.0 - 17.0, 3)
        lx, ly = cfg.LAKE_CENTER
        dl = np.hypot((x - lx) / 1.25, y - ly)
        p_pine = np_smoothstep(-0.22, 0.20, tn + y / 420.0 + (h - 5.0) * 0.03)
        p_pine = np.where(r0 > 134.0, 0.92, p_pine)
        p_birch = 0.16 + 0.42 * np_smoothstep(58.0, 38.0, dl)
        u = rng.random(len(x))
        u2 = rng.random(len(x))
        kind = np.where(u < p_pine, 0, np.where(u2 < p_birch, 2, 1))      # 0 pine, 1 oak, 2 birch
        names = ("pine", "oak", "birch")

        inst = {}                     # chunk -> {"trunk": [], "leaves": [], "pine": []}
        csize = ter.size / self.CHUNKS
        scale = rng.uniform(0.82, 1.22, len(x))
        yaw = rng.random(len(x)) * 360.0
        gone = ter.altered(x, y, 0.6)
        h = ter.heights(x, y)
        gone = gone | self.above_tree_line(x, y, h)
        for i in range(len(x)):
            far = r0[i] > 136.0
            name = names[kind[i]]
            if far:
                name = "pine_far" if name == "pine" or rng.random() < 0.7 else name
            plist = protos[name]
            proto = plist[rng.integers(len(plist))]
            if gone[i]:
                continue                # the land changed here: this tree does not stand any more
            s = float(scale[i])
            z = float(h[i]) - 0.05
            mat = mat_chain(mat_translate(float(x[i]), float(y[i]), z), mat_rot_z(float(yaw[i])), mat_scale(s))
            key = (min(int((x[i] + half) / csize), self.CHUNKS - 1), min(int((y[i] + half) / csize), self.CHUNKS - 1))
            bucket = inst.setdefault(key, {"trunk": [], "leaves": [], "pine": []})
            bucket["trunk"].append(proto.trunk.transformed(mat))
            if proto.leaves is not None:
                bucket["leaves"].append(proto.leaves.transformed(mat))
            if proto.pine is not None:
                bucket["pine"].append(proto.pine.transformed(mat))
            if not far:
                self.colliders.append(Collider(float(x[i]), float(y[i]), proto.radius * s, z, z + proto.height * s))
                self.tree_positions.append((float(x[i]), float(y[i]), name))
            elif r0[i] < cfg.ROAM_RADIUS + 3.0:
                # the mountainside can be walked: its trees are as solid as the valley's
                self.colliders.append(Collider(float(x[i]), float(y[i]), proto.radius * s, z, z + proto.height * s))
        self._tree_inst = inst
        self._tree_count = int(len(x) - gone.sum())

    def add_tree(self, kind, x, y, scale=1.0, yaw=0.0, variant=0):
        """Place one hand-picked tree (call between build_trees and finish_trees)."""
        ter = self.terrain
        proto = self.protos[kind][variant % len(self.protos[kind])]
        z = ter.height(x, y) - 0.05
        mat = mat_chain(mat_translate(x, y, z), mat_rot_z(yaw), mat_scale(scale))
        csize = ter.size / self.CHUNKS
        # (a tree east of the core gets a piece of its own there: the forest is drawn in pieces)
        key = (int((x + ter.half) / csize) if x > ter.half else min(int((x + ter.half) / csize), self.CHUNKS - 1),
               min(int((y + ter.half) / csize), self.CHUNKS - 1))
        bucket = self._tree_inst.setdefault(key, {"trunk": [], "leaves": [], "pine": []})
        bucket["trunk"].append(proto.trunk.transformed(mat))
        if proto.leaves is not None:
            bucket["leaves"].append(proto.leaves.transformed(mat))
        if proto.pine is not None:
            bucket["pine"].append(proto.pine.transformed(mat))
        self.colliders.append(Collider(x, y, proto.radius * scale, z, z + proto.height * scale))
        self.tree_positions.append((x, y, kind))
        if proto.fruit:
            for q in proto.fruit:
                w = (mat @ np.array([*q, 1.0]))[:3]
                self.fruit.append(walnut_mesh(*w) if kind == "walnut" else apple_mesh(*w, k=1.2))
        return proto, mat

    def add_mesh(self, part, mesh, x, y):
        """Add a ready-made world space mesh to a chunk bucket ('trunk', 'leaves' or 'pine')."""
        ter = self.terrain
        csize = ter.size / self.CHUNKS
        key = (int((x + ter.half) / csize) if x > ter.half else min(max(int((x + ter.half) / csize), 0), self.CHUNKS - 1),
               min(max(int((y + ter.half) / csize), 0), self.CHUNKS - 1))
        bucket = self._tree_inst.setdefault(key, {"trunk": [], "leaves": [], "pine": []})
        bucket[part].append(mesh)

    # ------------------------------------------------------------------ the high country
    def above_tree_line(self, x, y, h):
        """Where no tree stands: above the tree line (every tree has a line of its own between the
        two heights, so that the wood thins out upwards), and round the glacier. (The ice sheet over the
        mountains north of the valley lies thin on them: trees stand up to 8 m from it.)"""
        ter = self.terrain
        k = np.arange(len(x))
        own = TREE_LINE[0] + (TREE_LINE[1] - TREE_LINE[0]) * (((k * 2654435761) % 1000) / 1000.0)
        bare = np.asarray(h) > own
        for r in (8.0, 16.0, 24.0, GLACIER_BARE):
            for a in range(8):
                ix, iy = ter._cells(x + math.cos(a * math.tau / 8.0) * r, y + math.sin(a * math.tau / 8.0) * r)
                ice = ter.ice_map[iy, ix] > 0.05
                if r > 8.0:
                    ice &= ter.cap_mask[iy, ix] < 0.01
                bare |= ice
        return bare

    def build_highland(self):
        """Pines on the high country east of the core, as far up as trees grow, and round the far
        meadow. (Call between build_trees and finish_trees. It has dice of its own: the forest of the
        valley does not change by it.)"""
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 113)
        cell = 5.2
        x0, x1 = ter.half, ter.half + cfg.OLD_EAST - 2.0      # (as far as the land went then: the same dice)
        nxc = int((x1 - x0) / cell)
        nyc = int(ter.size / cell)
        gx, gy = np.meshgrid(np.arange(nxc), np.arange(nyc))
        x = (x0 + (gx + rng.random((nyc, nxc))) * cell).reshape(-1)
        y = (-ter.half + 2.0 + (gy + rng.random((nyc, nxc))) * cell).reshape(-1)
        h = ter.heights(x, y)
        slope = ter.slopes(x, y)
        ix, iy = ter._cells(x, y)
        ice = ter.ice_map[iy, ix]
        snow = ter.snow_map[iy, ix]
        meadow = ter.far_meadow_mask[iy, ix]
        pdist = ter.mask(ter.path_dist, x, y)
        mx, my, _mz = ter.far_meadow
        open_ground = np.hypot(x - mx, y - my) < 21.0
        # fewer and fewer towards the snow; a wood on the slopes round the far meadow
        prob = 0.34 * np_smoothstep(TREE_LINE[1], TREE_LINE[0] - 4.0, h) * (1.0 - snow) + 0.42 * meadow
        ok = (slope < 0.9) & (ice < 0.05) & (pdist > 3.4) & ~open_ground & (rng.random(len(x)) < prob)
        ok &= ~self.above_tree_line(x, y, h)
        ok &= ter.beyond_open(x, y) < 0.25          # (the far meadow is wider since the land beyond it came)
        for px_, py_, rad in ((ter.high_top[0], ter.high_top[1], cfg.HIGH_TOP_RADIUS + 3.0),
                              (ter.orc_post[0], ter.orc_post[1], cfg.ORC_POST_RADIUS + 3.0)):
            ok &= np.hypot(x - px_, y - py_) > rad
        scale = rng.uniform(0.70, 1.10, len(x))
        yaw = rng.random(len(x)) * 360.0
        var = rng.integers(0, 6, len(x))
        n = 0
        for i in np.nonzero(ok)[0]:
            self.add_tree("pine", float(x[i]), float(y[i]), float(scale[i]), float(yaw[i]), int(var[i]))
            n += 1
        self.highland_trees = n

    def build_beyond(self):
        """The forest beyond the far meadow: oaks, birches and pines in the valley, pines on the hills;
        none on the open meadow, the fields, the trail, the river and its banks. (Call between
        build_trees and finish_trees; it has dice of its own.) Also bushes and ferns under the trees."""
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 151)
        cell = 4.6
        x0, x1 = ter.half + cfg.OLD_EAST - 2.0, ter.x1 - 2.0
        nxc = int((x1 - x0) / cell)
        nyc = int(ter.size / cell)
        gx, gy = np.meshgrid(np.arange(nxc), np.arange(nyc))
        x = (x0 + (gx + rng.random((nyc, nxc))) * cell).reshape(-1)
        y = (-ter.half + 2.0 + (gy + rng.random((nyc, nxc))) * cell).reshape(-1)
        h = ter.heights(x, y)
        slope = ter.slopes(x, y)
        ix, iy = ter._cells(x, y)
        wet = ter.river["bank"][iy, ix]
        pdist = ter.mask(ter.path_dist, x, y)
        dens = ter.forest_density(x, y)
        floor = np_smoothstep(58.0, 46.0, h)                # the valley's floor and the foot of the hills
        prob = (0.16 + 0.70 * dens) * floor + 0.40 * (1.0 - floor) * np_smoothstep(TREE_LINE[1] + 6.0, TREE_LINE[0], h)
        ok = (slope < 0.9) & (wet < 0.02) & (pdist > 3.2) & (rng.random(len(x)) < prob)
        ok &= ter.beyond_open(x, y) < 0.2
        ok &= ter.waters(x, y) < h - 0.3
        ok &= ~self.above_tree_line(x, y, h)
        b = ter.bridge
        ok &= np.hypot(x - b["x"], y - b["y"]) > 20.0
        # (east of the river only a few trees stand along its bank: the land there is open grassland)
        sparse = np.random.default_rng(cfg.WORLD_SEED + 271).random(len(x))
        ok &= (ter.east_of_river(x, y) < 6.0) | (sparse < 0.28)
        u = rng.random(len(x))
        tn = ter.noise.fbm(x / 52.0 + 77.0, y / 52.0 - 41.0, 3)
        p_pine = np.clip(0.30 + 0.9 * tn + (1.0 - floor) * 0.8, 0.0, 0.95)
        kind = np.where(u < p_pine, "pine", np.where(rng.random(len(x)) < 0.35, "birch", "oak"))
        scale = rng.uniform(0.75, 1.15, len(x))
        yaw = rng.random(len(x)) * 360.0
        var = rng.integers(0, 6, len(x))
        n = 0
        for i in np.nonzero(ok)[0]:
            self.add_tree(str(kind[i]), float(x[i]), float(y[i]), float(scale[i]), float(yaw[i]), int(var[i]))
            n += 1
        self.beyond_trees = n
        # bushes and ferns under them, in the valley only (where the ranger walks)
        ferns = [make_fern(rng, s) for s in (0.8, 1.0, 1.2, 0.9)]
        bushes = [make_bush(rng, s) for s in (0.9, 1.15, 1.4)]
        bx0, bx1, by0, by1 = cfg.BEYOND_EAST
        ex0, ex1, ey0, ey1 = cfg.EAST_ROAM
        m = 4200
        x = rng.uniform(x0, ex1, m)
        y = rng.uniform(ey0, ey1, m)
        roam = ((x < bx1) & (y > by0) & (y < by1)) | ((x > ex0) & (y > ey0) & (y < ey1))
        # (on the open land east of the river, bushes grow only along the bank)
        bank = ter.east_of_river(x, y)
        h = ter.heights(x, y)
        ix, iy = ter._cells(x, y)
        ok = (ter.slopes(x, y) < 0.7) & (ter.mask(ter.path_dist, x, y) > 1.8) & (ter.river["bank"][iy, ix] < 0.05)
        bush_bank = (bank > 14.5) & (bank < 28.0) & (rng.random(m) < 0.22) & (ter.grain_at(x, y) < 0.05)
        ok &= ((rng.random(m) < 0.1 + 0.75 * ter.forest_density(x, y)) & (ter.beyond_open(x, y) < 0.3)) | bush_bank
        ok &= roam & (np.hypot(x - b["x"], y - b["y"]) > 18.0)
        ok &= ter.waters(x, y) < h - 0.2
        for i in np.nonzero(ok)[0]:
            if rng.random() < 0.68:
                proto, s = ferns[rng.integers(len(ferns))], rng.uniform(0.8, 1.35)
            else:
                proto, s = bushes[rng.integers(len(bushes))], rng.uniform(0.8, 1.3)
            mat = mat_chain(mat_translate(float(x[i]), float(y[i]), float(h[i]) - 0.03), mat_rot_z(rng.random() * 360.0),
                            mat_scale(s))
            self.add_mesh("leaves", proto.transformed(mat), float(x[i]), float(y[i]))

    # ------------------------------------------------------------------ undergrowth
    def build_undergrowth(self):
        """Bushes, ferns, stumps and fallen logs."""
        rng = self.rng
        ter = self.terrain
        ferns = [make_fern(rng, s) for s in (0.8, 1.0, 1.2, 0.9)]
        bushes = [make_bush(rng, s) for s in (0.9, 1.15, 1.4)]
        n = 5200
        x = rng.uniform(-135.0, 135.0, n)
        y = rng.uniform(-135.0, 135.0, n)
        h = ter.heights0(x, y)
        dens = ter.forest_density(x, y)
        pdist = ter.mask(ter.path_dist0, x, y)
        ok = (h > 0.6) & (ter.slopes0(x, y) < 0.7) & (pdist > 1.6) & (np.hypot(x, y) < 133.0)
        ok &= rng.random(n) < (0.12 + 0.7 * dens)
        for kx, ky, kr in self._keepout:
            ok &= np.hypot(x - kx, y - ky) > kr * 0.75
        x = x[ok]
        y = y[ok]
        gone = ter.altered(x, y)
        h = ter.heights(x, y)
        for i in range(len(x)):
            if rng.random() < 0.72:
                proto = ferns[rng.integers(len(ferns))]
                s = rng.uniform(0.8, 1.35)
            else:
                proto = bushes[rng.integers(len(bushes))]
                s = rng.uniform(0.8, 1.3)
            turn = rng.random() * 360.0
            if gone[i]:
                continue
            mat = mat_chain(mat_translate(float(x[i]), float(y[i]), float(h[i]) - 0.03),
                            mat_rot_z(turn), mat_scale(s))
            self.add_mesh("leaves", proto.transformed(mat), float(x[i]), float(y[i]))

        # stumps and logs
        n = 150
        x = rng.uniform(-125.0, 125.0, n)
        y = rng.uniform(-125.0, 125.0, n)
        h = ter.heights0(x, y)
        ok = (h > 0.9) & (ter.slopes0(x, y) < 0.45) & (ter.mask(ter.path_dist0, x, y) > 3.0)
        ok &= (ter.forest_density(x, y) > 0.3) & (np.hypot(x, y) < 124.0)
        for kx, ky, kr in self._keepout:
            ok &= np.hypot(x - kx, y - ky) > kr
        gone = ter.altered(x, y, 1.5)
        h = ter.heights(x, y)
        for i in np.nonzero(ok)[0]:
            px, py, pz = float(x[i]), float(y[i]), float(h[i])
            if rng.random() < 0.5:
                r = rng.uniform(0.25, 0.45)
                hh = rng.uniform(0.3, 0.7)
                m = make_stump(rng, r, hh)
                m.transform(mat_chain(mat_translate(px, py, pz), mat_rot_z(rng.random() * 360.0)))
                if gone[i]:
                    continue
                self.add_mesh("trunk", m, px, py)
                self.colliders.append(Collider(px, py, r * 1.05, pz - 0.3, pz + hh, "stump"))
            else:
                ln = rng.uniform(3.0, 6.0)
                r = rng.uniform(0.2, 0.34)
                yaw = rng.random() * 360.0
                gx, gy = ter.gradient(px, py)
                ca = math.cos(math.radians(yaw))
                sa = math.sin(math.radians(yaw))
                tilt = math.degrees(math.atan(gx * ca + gy * sa))
                m = make_log(rng, ln, r)
                if gone[i]:
                    continue
                m.transform(mat_chain(mat_translate(px, py, pz + r * 0.72), mat_rot_z(yaw), mat_rot_y(-tilt)))
                self.add_mesh("trunk", m, px, py)
                k = max(2, int(ln / (r * 1.6)))
                for j in range(k):
                    t = (j + 0.5) / k - 0.5
                    cx = px + ca * ln * t
                    cy = py + sa * ln * t
                    cz = ter.height(cx, cy)
                    self.colliders.append(Collider(cx, cy, r * 1.05, cz - 0.3, cz + r * 1.7, "log"))

    # ------------------------------------------------------------------ rocks
    def build_rocks(self, parent, tex):
        rng = self.rng
        ter = self.terrain
        protos = [boulder(1.0, 1.0, 0.72, seed=200 + i, subdiv=2, rough=0.30, uv_scale=0.45) for i in range(6)]
        if _rock_models():
            protos = [boulder(1.0, 1.0, 0.72, seed=i, uv_scale=0.45) for i in range(len(_rock_models()))]
        n = 900
        x = rng.uniform(-150.0, 150.0, n)
        y = rng.uniform(-150.0, 150.0, n)
        h = ter.heights0(x, y)
        rockiness = ter.mask(ter.mask_rock0, x, y)
        lx, ly = cfg.LAKE_CENTER
        shore = np_smoothstep(1.6, 0.2, np.abs(h - 0.5))
        prob = 0.045 + 0.5 * rockiness + 0.10 * shore
        ok = (h > -0.6) & (rng.random(n) < prob) & (ter.mask(ter.path_dist0, x, y) > 2.2)
        for kx, ky, kr in self._keepout:
            ok &= np.hypot(x - kx, y - ky) > kr * 0.6
        buckets = {}
        csize = ter.size / self.CHUNKS
        gone = ter.altered(x, y, 1.0)
        h = ter.heights(x, y)
        for i in np.nonzero(ok)[0]:
            px, py, pz = float(x[i]), float(y[i]), float(h[i])
            big = rng.random() < 0.18
            s = rng.uniform(1.0, 2.3) if big else rng.uniform(0.3, 0.95)
            sq = rng.uniform(0.6, 1.0)
            proto = protos[(int(rng.integers(6)) + i) % len(protos)]     # (the dice as they were)
            tone = rng.uniform(0.78, 1.08)
            mat = mat_chain(mat_translate(px, py, pz + s * 0.18 * sq), mat_rot_z(rng.random() * 360.0),
                            mat_rot_x(rng.normal(0, 8)), mat_scale(s * rng.uniform(0.8, 1.25), s, s * sq))
            if gone[i]:
                continue
            m = proto.transformed(mat)
            # moss on top, darker at the base
            up = np.clip(m.nrm[:, 2], 0.0, 1.0)
            m.col[:, 0] *= tone * (0.92 - 0.10 * up)          # (less than on the round rocks of before: the
            m.col[:, 1] *= tone * (0.92 + 0.03 * up)          # broken tops are flat, and all of them faced up)
            m.col[:, 2] *= tone * (0.90 - 0.18 * up)
            key = (min(max(int((px + ter.half) / csize), 0), self.CHUNKS - 1),
                   min(max(int((py + ter.half) / csize), 0), self.CHUNKS - 1))
            buckets.setdefault(key, []).append(m)
            if s > 0.5 and math.hypot(px, py) < cfg.ROAM_RADIUS + 3.0:
                self.colliders.append(Collider(px, py, s * 0.86, pz - 0.5, pz + s * 0.80 * sq, "rock"))
        root = parent.attachNewNode("rocks")
        for key, meshes in buckets.items():
            root.attachNewNode(Mesh.merged(meshes).to_node("rocks_%d_%d" % key))
        root.setShader(self.gfx.shaders.get("object"))
        root.setTexture(tex.rock)
        self.rocks = root

    # ------------------------------------------------------------------ assemble
    def finish_trees(self, tex):
        sh = self.gfx.shaders
        trunks = self.root.attachNewNode("trunks")
        trunks.setShader(sh.get("trunk"))
        trunks.setTexture(tex.bark)
        trunks.setTag("shadow", "trunk")
        leaves = self.root.attachNewNode("leaves")
        leaves.setShader(sh.get("foliage"))
        leaves.setTexture(tex.leaves)
        leaves.setTwoSided(True)
        leaves.setTag("shadow", "foliage")
        pines = self.root.attachNewNode("pines")
        pines.setShader(sh.get("foliage"))
        pines.setTexture(tex.pine)
        pines.setTwoSided(True)
        pines.setTag("shadow", "foliage")
        from panda3d.core import TransparencyAttrib
        for node in (leaves, pines):
            node.setTransparency(TransparencyAttrib.MMultisample)
        tris = 0
        # what grows beyond the far meadow hangs under nodes of its own: they are hidden while the eye
        # is far away in the west (see World.update)
        far = {parent: parent.attachNewNode("beyond") for parent in (trunks, leaves, pines)}
        self.beyond_nodes = list(far.values())
        ter = self.terrain
        first = int(round((cfg.OLD_EAST + 2.0 * ter.half) / (ter.size / self.CHUNKS)))   # (the chunks east of x = 416)
        for key, bucket in self._tree_inst.items():
            for part, parent in (("trunk", trunks), ("leaves", leaves), ("pine", pines)):
                if bucket[part]:
                    mesh = Mesh.merged(bucket[part])
                    tris += mesh.tri_count
                    (far[parent] if key[0] >= first else parent).attachNewNode(mesh.to_node("%s_%d_%d" % (part, key[0], key[1])))
        self._tree_inst = None
        self.tree_tris = tris
        if self.fruit:                  # the apples in the crowns of the apple trees
            fruit = self.root.attachNewNode(Mesh.merged(self.fruit).to_node("apples"))
            fruit.setShader(self.gfx.shaders.get("object"))
            fruit.setTexture(self.gfx.tex.white)
            fruit.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
            self.fruit = []

    # ------------------------------------------------------------------ grass
    def build_grass(self, tex):
        rng = np.random.default_rng(cfg.WORLD_SEED + 21)
        ter = self.terrain
        root = self.root.attachNewNode("grass")
        root.setShader(self.gfx.shaders.get("grass"))
        root.setTexture(tex.grass_atlas)
        root.setTwoSided(True)
        from panda3d.core import TransparencyAttrib
        root.setTransparency(TransparencyAttrib.MMultisample)
        root.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.grass_root = root
        cell = 13.0
        n = int(ter.size / cell)
        spacing = 0.50
        per = int(cell / spacing)
        rects = {k: atlas_rect(GRASS_CELLS, k, 0.006) for k in GRASS_CELLS}
        mx, my = cfg.MEADOW_POS
        total = 0
        pieces = [(cx, cy, False) for cy in range(n) for cx in range(n)]
        fmx, fmy, _fmz = ter.far_meadow
        old_end = int((ter.half + cfg.OLD_EAST + ter.half) / cell)     # (as far as the land went then: the same dice)
        for cy in range(n):
            for cx in range(n, old_end):
                if math.hypot(cx * cell - ter.half + cell * 0.5 - fmx, cy * cell - ter.half + cell * 0.5 - fmy) < 50.0:
                    pieces.append((cx, cy, True))
        # beyond the far meadow: wherever the ranger can walk there (dealt after all the others)
        bx0, bx1, by0, by1 = cfg.BEYOND_EAST
        for cy in range(n):
            for cx in range(old_end, int((ter.x1 + ter.half) / cell)):
                ccx, ccy = cx * cell - ter.half + cell * 0.5, cy * cell - ter.half + cell * 0.5
                ex0, ex1, ey0, ey1 = cfg.EAST_ROAM
                if (bx0 - 8.0 < ccx < bx1 + 8.0 and by0 - 8.0 < ccy < by1 + 8.0) or (
                        ex0 - 8.0 < ccx < ex1 + 8.0 and ey0 - 8.0 < ccy < ey1 + 8.0):
                    pieces.append((cx, cy, "beyond"))
        for cx, cy, far in pieces:
            x0 = cx * cell - ter.half
            y0 = cy * cell - ter.half
            ccx = x0 + cell * 0.5
            ccy = y0 + cell * 0.5
            if not far and math.hypot(ccx, ccy) > 140.0:
                continue
            gx, gy = np.meshgrid(np.arange(per), np.arange(per))
            x = (x0 + (gx + rng.random((per, per))) * spacing).reshape(-1)
            y = (y0 + (gy + rng.random((per, per))) * spacing).reshape(-1)
            h = ter.heights(x, y)
            grass = ter.mask(ter.mask_grass, x, y)
            sand = ter.mask(ter.mask_sand, x, y)
            dirt = ter.mask(ter.mask_dirt, x, y)
            path = ter.mask(ter.mask_path, x, y)
            u = rng.random(len(x))
            meadow = np_smoothstep(40.0, 20.0, np.hypot(x - mx, y - my))
            if far == "beyond":
                meadow = ter.beyond_open(x, y)
            elif far:
                meadow = np_smoothstep(46.0, 24.0, np.hypot(x - fmx, y - fmy))
            is_reed = (h > -0.45) & (h < 0.42) & (u < 0.34) & (path < 0.2)
            is_grass = (h > 0.30) & (path < 0.35) & (u < grass * (0.60 + 0.4 * meadow) + dirt * 0.10 + sand * 0.05)
            keep = (is_reed | is_grass) & (ter.waters(x, y) < h + 0.03)         # none in the river
            if far == "beyond":
                keep &= ter.grain_at(x, y) < 0.3                                # (the grain stands there)
            for kx, ky, kr in self._keepout:
                keep &= np.hypot(x - kx, y - ky) > kr * 0.45
            for kx, ky, kr in self.grass_gaps:
                if abs(kx - ccx) < cell * 0.5 + kr and abs(ky - ccy) < cell * 0.5 + kr:
                    keep &= np.hypot(x - kx, y - ky) > kr
            if not keep.any():
                continue
            x = x[keep]
            y = y[keep]
            h = h[keep]
            reed = is_reed[keep]
            meadow = meadow[keep]
            m = len(x)
            v = rng.random(m)
            kind = np.where(reed, 3, np.where(v < 0.035 + 0.07 * meadow, 2, np.where(v < 0.30, 1, 0)))
            height = np.where(reed, rng.uniform(1.0, 1.9, m),
                              rng.uniform(0.34, 0.62, m) * (1.0 + 0.55 * meadow))
            height = np.where(kind == 2, rng.uniform(0.45, 0.7, m), height)
            width = np.where(reed, rng.uniform(0.6, 1.0, m), rng.uniform(0.60, 1.05, m))
            yaw = rng.random(m) * math.pi
            tone = rng.uniform(0.82, 1.12, m)
            tint = np.ones((m, 3))
            tint[:, 0] = tone * rng.uniform(0.92, 1.12, m)
            tint[:, 1] = tone
            tint[:, 2] = tone * rng.uniform(0.85, 1.05, m)
            # flowers come in a few colours
            fl = kind == 2
            if fl.any():
                pal = np.array([(1.0, 1.0, 1.0), (1.0, 0.92, 0.45), (0.82, 0.70, 1.0), (1.0, 0.72, 0.72)])
                tint[fl] = pal[rng.integers(0, len(pal), int(fl.sum()))]
            names = ("grass", "grass2", "flower", "reed")
            rect = np.array([rects[k] for k in names])[kind]              # (m, 4)
            nrm = ter.normals(x, y)
            nrm = normalize_rows(nrm * 0.6 + np.array([0.0, 0.0, 0.4]))
            # two crossed quads per tuft
            pos = np.zeros((m, 2, 4, 3))
            for q in range(2):
                a = yaw + q * (math.pi * 0.5 + 0.3)
                dx = np.cos(a) * width * 0.5
                dy = np.sin(a) * width * 0.5
                lean_x = rng.normal(0, 0.07, m) * height
                lean_y = rng.normal(0, 0.07, m) * height
                pos[:, q, 0] = np.stack([x - dx, y - dy, h - 0.10], axis=1)
                pos[:, q, 1] = np.stack([x + dx, y + dy, h - 0.10], axis=1)
                pos[:, q, 2] = np.stack([x + dx + lean_x, y + dy + lean_y, h + height], axis=1)
                pos[:, q, 3] = np.stack([x - dx + lean_x, y - dy + lean_y, h + height], axis=1)
            uv = np.zeros((m, 2, 4, 2))
            uv[:, :, 0, 0] = rect[:, None, 0]
            uv[:, :, 0, 1] = rect[:, None, 1]
            uv[:, :, 1, 0] = rect[:, None, 2]
            uv[:, :, 1, 1] = rect[:, None, 1]
            uv[:, :, 2, 0] = rect[:, None, 2]
            uv[:, :, 2, 1] = rect[:, None, 3]
            uv[:, :, 3, 0] = rect[:, None, 0]
            uv[:, :, 3, 1] = rect[:, None, 3]
            col = np.ones((m, 2, 4, 4))
            col[:, :, :, :3] = tint[:, None, None, :]
            col[:, :, 0:2, :3] *= 0.84                      # a little darker at the base
            col[:, :, 0:2, 3] = 0.0
            col[:, :, 2:4, 3] = (height / GRASS_ALPHA_HEIGHT)[:, None, None]
            nr = np.broadcast_to(nrm[:, None, None, :], (m, 2, 4, 3))
            base = np.arange(m * 2) * 4
            tri = np.concatenate([np.stack([base, base + 1, base + 2], axis=1),
                                  np.stack([base, base + 2, base + 3], axis=1)])
            mesh = Mesh()
            mesh.add(pos.reshape(-1, 3), nr.reshape(-1, 3), uv.reshape(-1, 2), tri, col.reshape(-1, 4))
            lod = LODNode("grass_%d_%d" % (cx, cy))
            lod_np = root.attachNewNode(lod)
            lod_np.setPos(ccx, ccy, float(h.mean()))
            geom_np = lod_np.attachNewNode(mesh.to_node("g"))
            geom_np.setPos(-ccx, -ccy, -float(h.mean()))
            lod.addSwitch(80.0, 0.0)
            self.grass_nodes.append(lod)
            total += m
        self.grass_count = total
        self.apply_grass_setting()

    def build_grain(self, tex):
        """The field of grain where the trail beyond the far meadow ends: ripe stalks in crossed cards
        that sway in the wind (the foliage shader: unlike grass it does not sink away in the distance)."""
        from panda3d.core import TransparencyAttrib
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 167)
        root = self.root.attachNewNode("grain")
        root.setShader(self.gfx.shaders.get("foliage"))
        root.setTexture(tex.grain)
        root.setTwoSided(True)
        root.setTransparency(TransparencyAttrib.MMultisample)
        root.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.grain_root = root
        spacing = 0.34
        piece = 12.0
        total = 0
        for g in cfg.GRAIN_FIELDS:
            x = g["x"][0] - 1.0
            while x < g["x"][1] + 1.0:
                y = g["y"][0] - 1.0
                while y < g["y"][1] + 1.0:
                    k = int(piece / spacing)
                    gx, gy = np.meshgrid(np.arange(k), np.arange(k))
                    px = (x + (gx + rng.random((k, k))) * spacing).reshape(-1)
                    py = (y + (gy + rng.random((k, k))) * spacing).reshape(-1)
                    keep = (ter.grain_at(px, py) > 0.5) & (ter.mask(ter.mask_path, px, py) < 0.3)
                    # (each stalk is counted once, by the field it lies in first)
                    for g0 in cfg.GRAIN_FIELDS[:cfg.GRAIN_FIELDS.index(g)]:
                        keep &= ~((px > g0["x"][0] - 1.5) & (px < g0["x"][1] + 1.5) & (py > g0["y"][0] - 1.5)
                                  & (py < g0["y"][1] + 1.5))
                    if keep.any():
                        px, py = px[keep], py[keep]
                        total += self._grain_piece(root, rng, px, py, x + piece * 0.5, y + piece * 0.5)
                    y += piece
                x += piece
        self.grain_count = total

    def _grain_piece(self, root, rng, x, y, ccx, ccy):
        ter = self.terrain
        m = len(x)
        h = ter.heights(x, y)
        height = rng.uniform(0.85, 1.12, m)
        width = rng.uniform(0.42, 0.58, m)
        yaw = rng.random(m) * math.pi
        tone = rng.uniform(0.84, 1.08, m)
        pos = np.zeros((m, 2, 4, 3))
        for q in range(2):
            a = yaw + q * (math.pi * 0.5 + 0.2)
            dx, dy = np.cos(a) * width * 0.5, np.sin(a) * width * 0.5
            lean_x, lean_y = rng.normal(0, 0.05, m) * height, rng.normal(0, 0.05, m) * height
            pos[:, q, 0] = np.stack([x - dx, y - dy, h - 0.04], axis=1)
            pos[:, q, 1] = np.stack([x + dx, y + dy, h - 0.04], axis=1)
            pos[:, q, 2] = np.stack([x + dx + lean_x, y + dy + lean_y, h + height], axis=1)
            pos[:, q, 3] = np.stack([x - dx + lean_x, y - dy + lean_y, h + height], axis=1)
        uv = np.zeros((m, 2, 4, 2))
        uv[:, :, 1, 0] = uv[:, :, 2, 0] = 1.0
        uv[:, :, 2, 1] = uv[:, :, 3, 1] = 1.0
        col = np.ones((m, 2, 4, 4))
        col[:, :, :, 0] = tone[:, None, None] * 1.02
        col[:, :, :, 1] = tone[:, None, None]
        col[:, :, :, 2] = tone[:, None, None] * 0.92
        col[:, :, 0:2, :3] *= 0.78                      # darker at the foot
        col[:, :, 0:2, 3] = 0.0                         # (alpha: how far it sways in the wind)
        col[:, :, 2:4, 3] = 0.2
        nrm = np.broadcast_to(np.array([0.0, 0.0, 1.0]), (m * 8, 3))
        base = np.arange(m * 2) * 4
        tri = np.concatenate([np.stack([base, base + 1, base + 2], axis=1), np.stack([base, base + 2, base + 3], axis=1)])
        mesh = Mesh()
        mesh.add(pos.reshape(-1, 3), nrm, uv.reshape(-1, 2), tri, col.reshape(-1, 4))
        lod = LODNode("grain_%d_%d" % (int(ccx), int(ccy)))
        lod_np = root.attachNewNode(lod)
        z = float(h.mean())
        lod_np.setPos(ccx, ccy, z)
        lod_np.attachNewNode(mesh.to_node("g")).setPos(-ccx, -ccy, -z)
        lod.addSwitch(260.0, 0.0)
        return m

    def apply_grass_setting(self):
        from panda3d.core import LVecBase4f
        level = self.gfx.settings["grass"]
        if not hasattr(self, "grass_root"):
            return
        if level == 0:
            self.grass_root.hide()
            return
        self.grass_root.show()
        self.grass_root.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        far = 34.0 if level == 1 else 62.0
        self.gfx.set_input("u_grass", LVecBase4f(far * 0.62, far, GRASS_ALPHA_HEIGHT, 0.0))
        for lod in self.grass_nodes:
            lod.setSwitch(0, far + 10.0, 0.0)
