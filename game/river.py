"""The river. It springs high in the eastern mountains, runs down the mountainside, comes down a
cascade on to the trail to the pass and crosses it at a ford, drops over a small fall into a pond at
the foot of the cliff, and runs across the valley floor (and across the trail from the meadow) into
the lake.

`carve` cuts its bed into the height field and says how high the water stands where; `River` draws
the water. Everything is derived from a few points in config.py and from the lie of the land."""
import math

import numpy as np

from . import config as cfg
from .mathutil import np_smoothstep

# half width of the water, depth in the middle, width of the bank that leads back up to the land,
# and the least fall per metre of its course
# (bed: half the width of the bed that is cut for the upper course. It is wider than the water and
# deep, because the land is made of pieces a metre wide: in a narrower bed they showed through.)
# steepest: the most the cascade above the ford falls per metre (over the last `ease` metres of the
# upper course). Its bed is the way up from the trail to the mountainside and the spring, so it has to
# stay well below what a walker can climb (collision.MAX_SLOPE).
UPPER = dict(half=0.85, bed=1.45, depth=0.38, bank=1.6, drop=0.02, steepest=0.68, ease=30.0)
FORD = dict(half=1.3, depth=0.13, bank=0.9, flat=2.4)       # flat: the trail is level this far either side
LOWER = dict(half=1.25, depth=0.34, bank=2.2, drop=0.006)
POND = dict(radius=4.6, depth=0.95, wall=1.7)
# the great river beyond the far meadow: half its width, depth in the middle, width of its banks
GREAT = dict(half=9.0, depth=2.6, bank=6.0)
NO_WATER = -1.0e9
# The stream's ripples drift at this many metres a second along uv.y; uv.y counts, for each place, the
# time the water takes to get there times FLOW_V (see the stream shader). How fast the water runs at a
# place: 0.25 + 2.6 x its "speed" (vertex colour green).
FLOW_V = 0.8


def _flow_coord(ss, speed):
    """uv.y along a course: metres at FLOW_V for every second the water takes."""
    v = 0.25 + 2.6 * np.asarray(speed, dtype=np.float64)
    vm = (v[1:] + v[:-1]) * 0.5
    return np.concatenate([[0.0], np.cumsum(np.diff(ss) * FLOW_V / vm)]) + float(ss[0]) * FLOW_V / v[0]


def polyline(pts, step=0.5):
    """Points every `step` metres along a polyline: x, y and the distance from its start."""
    xs, ys, ss = [], [], []
    s0 = 0.0
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        ln = math.hypot(bx - ax, by - ay)
        k = max(1, int(round(ln / step)))
        for i in range(k):
            t = i / k
            xs.append(ax + (bx - ax) * t)
            ys.append(ay + (by - ay) * t)
            ss.append(s0 + ln * t)
        s0 += ln
    xs.append(pts[-1][0])
    ys.append(pts[-1][1])
    ss.append(s0)
    return np.array(xs), np.array(ys), np.array(ss)


def _smooth_line(pts, rounds=2):
    """Round the corners of a polyline (Chaikin), keeping its ends."""
    pts = [tuple(p) for p in pts]
    for _ in range(rounds):
        out = [pts[0]]
        for a, b in zip(pts[:-1], pts[1:]):
            out.append((a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25))
            out.append((a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75))
        out.append(pts[-1])
        pts = out
    return pts


def _normals(cx, cy):
    tx = np.gradient(cx)
    ty = np.gradient(cy)
    ln = np.maximum(np.hypot(tx, ty), 1e-9)
    return -ty / ln, tx / ln


def _profile(sample, h, cx, cy, ss, start, across, margin, drop):
    """How high the water stands along a course: always below the land beside it, always downhill."""
    nx, ny = _normals(cx, cy)
    lim = sample(h, cx, cy)
    for off in (-across, -across * 0.5, across * 0.5, across):
        lim = np.minimum(lim, sample(h, cx + nx * off, cy + ny * off))
    lim = lim - margin
    out = np.empty(len(cx))
    z = float(lim[0]) if start is None else min(float(start), float(lim[0]) + margin)
    for k in range(len(cx)):
        if k:
            z = min(z - drop * (ss[k] - ss[k - 1]), float(lim[k]))
        out[k] = z
    return out


def _ease(surf, ss, steepest, reach):
    """Lower the water above the end of a course until it falls no more than `steepest` per metre
    over its last `reach` metres (and as far beyond as that takes to meet the old water again)."""
    out = np.array(surf, dtype=np.float64)
    for k in range(len(out) - 2, -1, -1):
        most = out[k + 1] + steepest * (ss[k + 1] - ss[k])
        if out[k] > most:
            out[k] = most
        elif ss[-1] - ss[k] > reach:
            break
    return out


def _cut(X, Y, h, cx, cy, surf, half, depth, bank):
    """Cut a channel along the samples into h (in place). Returns the cells it looked at, their
    distance from the middle of the stream and how high the water stands abeam of each."""
    pad = half + bank + 1.5
    box = (X > cx.min() - pad) & (X < cx.max() + pad) & (Y > cy.min() - pad) & (Y < cy.max() + pad)
    gx = X[box]
    gy = Y[box]
    d2 = (gx[:, None] - cx[None, :]) ** 2 + (gy[:, None] - cy[None, :]) ** 2
    near = np.argmin(d2, axis=1)
    d = np.sqrt(d2[np.arange(len(near)), near])
    # the water's level abeam of a cell lies between the levels at two samples of the course (the
    # nearest one alone would cut a steep bed in steps)
    if len(cx) >= 3:
        k = np.clip(near, 1, len(cx) - 2)
        tx, ty = cx[k + 1] - cx[k - 1], cy[k + 1] - cy[k - 1]
        ln = np.maximum(np.hypot(tx, ty), 1e-6)
        along = np.clip(((gx - cx[k]) * tx + (gy - cy[k]) * ty) / ln, -ln * 0.5, ln * 0.5)
        s = surf[k] + along * (surf[k + 1] - surf[k - 1]) / ln
        s = np.clip(s, np.minimum(surf[k - 1], surf[k + 1]), np.maximum(surf[k - 1], surf[k + 1]))
    else:
        s = surf[near]
    hb = h[box]
    bed = s - depth * (1.0 - np.clip(d / half, 0.0, 1.0) ** 2)
    edge = s + 0.05
    t = np.clip((d - half) / bank, 0.0, 1.0)
    banked = edge + (hb - edge) * (t * t * (3.0 - 2.0 * t))
    new = np.where(d < half, np.minimum(hb, bed), np.where((d < half + bank) & (hb > edge), banked, hb))
    h[box] = new
    return box, d, s


def carve(X, Y, h, sample, bench, ford_i):
    """Cut the river into the land `h` (changed in place). `sample(h, xs, ys)` reads heights,
    `bench` are the samples of the trail to the pass (x, y, z) and `ford_i` the one where the river
    crosses it. Returns what is known about the river (see the keys at the end)."""
    px, py, pz = bench
    water = np.full(h.shape, NO_WATER, dtype=np.float32)
    bed_w = np.zeros(h.shape, dtype=np.float32)
    bank_w = np.zeros(h.shape, dtype=np.float32)
    sections = []

    def note(box, d, level, surf, half, bank, kind, cx, cy, ss):
        w = water[box]
        water[box] = np.where(d < half + 0.35, np.maximum(w, level), w)
        bed_w[box] = np.maximum(bed_w[box], 1.0 - np_smoothstep(half - 0.2, half + 0.7, d))
        bank_w[box] = np.maximum(bank_w[box], 1.0 - np_smoothstep(half, half + bank, d))
        sections.append(dict(kind=kind, x=cx, y=cy, z=surf, s=ss, half=half))

    # ---- the ford: where the trail lies level, and which way the land falls away from it
    fx, fy, zb = float(px[ford_i]), float(py[ford_i]), float(pz[ford_i])
    j0, j1 = max(ford_i - 3, 0), min(ford_i + 3, len(px) - 1)
    tx, ty = px[j1] - px[j0], py[j1] - py[j0]
    ln = math.hypot(tx, ty)
    tx, ty = tx / ln, ty / ln
    nx, ny = -ty, tx
    if math.hypot(fx + nx, fy + ny) > math.hypot(fx - nx, fy - ny):
        nx, ny = -nx, -ny                                   # towards the middle of the valley
    edge = cfg.PASS_HALF_WIDTH + 0.25
    lip = (fx + nx * edge, fy + ny * edge)
    top = (fx - nx * edge, fy - ny * edge)
    zf = zb - 0.02                                          # the water at the ford

    # ---- the upper course: from the spring down the mountainside and down the cascade to the trail
    pts = _smooth_line(list(cfg.RIVER_UPPER) + [(top[0] - nx * 2.4, top[1] - ny * 2.4)]) + [top]
    cx, cy, ss = polyline(pts)
    surf = _profile(sample, h, cx, cy, ss, None, UPPER["bed"] + 0.3, 0.24, UPPER["drop"])
    surf = _ease(np.maximum(surf, zf), ss, UPPER["steepest"], UPPER["ease"])
    box, d, level = _cut(X, Y, h, cx, cy, surf, UPPER["bed"], UPPER["depth"], UPPER["bank"])
    note(box, d, level, surf, UPPER["half"], UPPER["bank"], "upper", cx, cy, ss)
    source = (float(cx[0]), float(cy[0]), float(surf[0]))

    # ---- across the trail
    cx, cy, ss = polyline([top, lip], 0.4)
    surf = np.full(len(cx), zf)
    box, d, level = _cut(X, Y, h, cx, cy, surf, FORD["half"], FORD["depth"], FORD["bank"])
    note(box, d, level, surf, FORD["half"], FORD["bank"], "ford", cx, cy, ss)

    # ---- the pond under the fall
    R, wall = POND["radius"], POND["wall"]
    pcx, pcy = lip[0] + nx * (wall + R), lip[1] + ny * (wall + R)
    rim = []
    for k in range(-9, 10):
        a = math.atan2(ny, nx) + k * math.radians(10.0)
        rim.append(float(sample(h, pcx + math.cos(a) * (R + 1.0), pcy + math.sin(a) * (R + 1.0))))
    zp = min(rim) - 0.28
    h_before = h.copy()
    dd = np.hypot(X - pcx, Y - pcy)
    inside = dd < R
    bed = zp - POND["depth"] * (1.0 - (dd / R) ** 2)
    h[inside] = np.minimum(h[inside], bed[inside])
    ring = (dd >= R) & (dd < R + wall) & (h > zp + 0.05)
    t = np.clip((dd - R) / wall, 0.0, 1.0)
    h[ring] = (zp + 0.05) + (h[ring] - (zp + 0.05)) * (t[ring] ** 1.6)
    water[dd < R + 0.3] = zp
    bed_w[:] = np.maximum(bed_w, 1.0 - np_smoothstep(R - 0.3, R + 0.8, dd))
    bank_w[:] = np.maximum(bank_w, 1.0 - np_smoothstep(R, R + wall + 1.0, dd))
    plunge = (lip[0] + nx * (wall + 0.15), lip[1] + ny * (wall + 0.15), zp)

    # ---- the lower course: out of the pond, across the valley floor and into the lake
    pts = [(pcx, pcy)] + _smooth_line([(pcx, pcy)] + list(cfg.RIVER_LOWER))[1:]
    cx, cy, ss = polyline(pts)
    surf = _profile(sample, h_before, cx, cy, ss, zp, LOWER["half"] + 1.0, 0.16, LOWER["drop"])
    in_pond = np.hypot(cx - pcx, cy - pcy) < R + 0.5
    surf[in_pond] = zp
    for k in range(1, len(surf)):
        surf[k] = min(surf[k], surf[k - 1])
    surf = np.maximum(surf, cfg.WATER_LEVEL)
    bed_c = sample(h_before, cx, cy)
    end = len(cx)
    for k in range(len(cx)):
        if bed_c[k] < cfg.WATER_LEVEL - 0.35:               # it has reached the lake
            end = min(len(cx), k + 4)
            break
    cx, cy, ss, surf = cx[:end], cy[:end], ss[:end], surf[:end]
    box, d, level = _cut(X, Y, h, cx, cy, surf, LOWER["half"], LOWER["depth"], LOWER["bank"])
    note(box, d, level, surf, LOWER["half"], LOWER["bank"], "lower", cx, cy, ss)
    # where it crosses the trail from the meadow
    best = None
    trail = cfg.PASS_TRAIL
    for k in range(len(cx)):
        for (ax, ay), (bx, by) in zip(trail[:-1], trail[1:]):
            vx, vy = bx - ax, by - ay
            u = min(1.0, max(0.0, ((cx[k] - ax) * vx + (cy[k] - ay) * vy) / (vx * vx + vy * vy)))
            dist = math.hypot(cx[k] - ax - vx * u, cy[k] - ay - vy * u)
            if best is None or dist < best[0]:
                vn = math.hypot(vx, vy)
                best = (dist, k, vx / vn, vy / vn)
    k = best[1]
    crossing = (float(cx[k]), float(cy[k]), float(surf[k]), best[2], best[3])
    mouth = (float(cx[-1]), float(cy[-1]))

    return dict(sections=sections, water=water, bed=bed_w, bank=bank_w,
                ford=(fx, fy, zb), lip=(lip[0], lip[1], zf), top=(top[0], top[1], zf), normal=(nx, ny),
                trail_dir=(tx, ty), pond=(pcx, pcy, R, zp), plunge=plunge, source=source, mouth=mouth,
                crossing=crossing)


# ====================================================================== the great river
def great_line():
    """The course of the great river (from the north down to the south), its corners rounded."""
    return _smooth_line(cfg.GREAT_RIVER, 3)


def great_level(ys):
    """How high its water stands abeam of a place (it runs from north to south: the level goes by y)."""
    north, south = cfg.GREAT_RIVER_LEVEL
    return np.interp(np.asarray(ys, dtype=np.float64), [-212.0, 212.0], [south, north])


def _segments_nearest(X, Y, pts):
    """Distance from each place to a polyline."""
    d = np.full(X.shape, 1e9)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx, vy = bx - ax, by - ay
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy), 0.0, 1.0)
        d = np.minimum(d, np.hypot(X - ax - vx * t, Y - ay - vy * t))
    return d


def carve_great(X, Y, h, sample, trail):
    """Cut the great river into the land `h` (in place); `trail` are the samples (x, y, z) of the trail
    beyond the far meadow, which it crosses on a bridge. Returns its water, bed and bank (as carve does),
    the section to draw and where the bridge stands."""
    g = GREAT
    water = np.full(h.shape, NO_WATER, dtype=np.float32)
    bed_w = np.zeros(h.shape, dtype=np.float32)
    bank_w = np.zeros(h.shape, dtype=np.float32)
    pts = great_line()
    pad = g["half"] + g["bank"] + 2.0
    box = (X > min(p[0] for p in pts) - pad) & (X < max(p[0] for p in pts) + pad)
    gx, gy = X[box], Y[box]
    d = _segments_nearest(gx, gy, pts)
    near = d < pad
    gx, gy, d = gx[near], gy[near], d[near]
    idx = np.nonzero(box)
    ii, jj = idx[0][near], idx[1][near]
    lvl = great_level(gy)
    hb = h[ii, jj]
    bed = lvl - g["depth"] * (1.0 - np.clip(d / g["half"], 0.0, 1.0) ** 2)
    edge = lvl + 0.05
    t = np.clip((d - g["half"]) / g["bank"], 0.0, 1.0)
    banked = edge + (hb - edge) * (t * t * (3.0 - 2.0 * t))
    h[ii, jj] = np.where(d < g["half"], np.minimum(hb, bed), np.where((d < g["half"] + g["bank"]) & (hb > edge), banked, hb))
    water[ii, jj] = np.where(d < g["half"] + 0.35, lvl, NO_WATER)
    bed_w[ii, jj] = 1.0 - np_smoothstep(g["half"] - 0.2, g["half"] + 0.7, d)
    bank_w[ii, jj] = 1.0 - np_smoothstep(g["half"], g["half"] + g["bank"], d)
    cx, cy, ss = polyline(pts, 1.0)
    section = dict(kind="great", x=cx, y=cy, z=great_level(cy), s=ss, half=g["half"])

    # ---- the bridge: where the trail crosses the river, from where the land comes up to the trail
    # on one side to where it does on the other
    px, py, pz = trail
    dd = _segments_nearest(px, py, pts)
    k = int(np.argmin(dd))
    k0, k1 = max(k - 4, 0), min(k + 4, len(px) - 1)
    tx, ty = px[k1] - px[k0], py[k1] - py[k0]
    ln = math.hypot(tx, ty)
    tx, ty = tx / ln, ty / ln
    bx, by = float(px[k]), float(py[k])
    ends = []
    for side in (-1.0, 1.0):
        s = 0.0
        while s < 40.0:
            s += 0.25
            x, y = bx + tx * s * side, by + ty * s * side
            j = int(np.argmin((px - x) ** 2 + (py - y) ** 2))
            if float(sample(h, x, y)) >= float(pz[j]) - 0.05:
                break
        ends.append((s * side, float(pz[j])))
    (s0, z0), (s1, z1) = ends
    bridge = dict(x=bx, y=by, dir=(tx, ty), s0=s0 - 0.6, s1=s1 + 0.6, z0=z0, z1=z1,
                  water=float(great_level(by)), bed=float(great_level(by)) - g["depth"])
    return dict(water=water, bed=bed_w, bank=bank_w, section=section, bridge=bridge, line=pts)


# ====================================================================== the water to look at
class River:
    """The flowing water: ribbons along the courses, the sheet of the fall and the pond."""

    def __init__(self, gfx, terrain, parent):
        from panda3d.core import BitMask32, TransparencyAttrib
        from .meshgen import Mesh
        self.info = info = terrain.river
        self.terrain = terrain
        self.rng = np.random.default_rng(cfg.WORLD_SEED + 77)
        mesh = Mesh()
        for sec in info["sections"]:
            self._ribbon(mesh, sec)
        self._pond(mesh)
        self._fall(mesh)
        node = parent.attachNewNode(mesh.to_node("river"))
        node.setShader(gfx.shaders.get("stream"))
        node.setShaderInput("u_water_normal", gfx.tex.water_normal)
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setDepthWrite(False)
        node.setTwoSided(True)
        node.setBin("transparent", 12)
        node.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.node = node
        self.mist_t = 0.0
        # where it is heard: the fall, and the stream along its lower course
        low = [s for s in info["sections"] if s["kind"] == "lower"][0]
        heard = [np.stack([low["x"], low["y"], low["z"]], axis=1)]
        for s in info["sections"]:
            if s["kind"] == "great":                        # (and the great river, along all its course)
                heard.append(np.stack([s["x"][::2], s["y"][::2], s["z"][::2]], axis=1))
        self.brook = np.concatenate(heard)
        self.fall_pos = (info["plunge"][0], info["plunge"][1], info["plunge"][2] + 1.2)

    # ------------------------------------------------------------------ meshes
    def _ribbon(self, mesh, sec):
        cx, cy, cz, ss, half = sec["x"], sec["y"], sec["z"], sec["s"], sec["half"]
        nx, ny = _normals(cx, cy)
        grad = np.abs(np.gradient(cz, ss))
        for _ in range(2):
            grad = np.convolve(np.concatenate([[grad[0]], grad, [grad[-1]]]), np.ones(3) / 3.0, mode="valid")
        foam = np.clip((grad - 0.10) / 0.55, 0.0, 1.0)
        speed = np.clip(0.22 + grad * 1.6, 0.0, 1.0)
        if sec["kind"] == "ford":
            foam = np.maximum(foam, 0.22)
        offs = (-(half + 0.32), -half * 0.45, half * 0.45, half + 0.32)
        us = (0.0, 0.3, 0.7, 1.0)
        alphas = (0.0, 1.0, 1.0, 0.0)
        n = len(cx)
        pos = np.zeros((n, 4, 3), dtype=np.float32)
        uv = np.zeros((n, 4, 2), dtype=np.float32)
        col = np.zeros((n, 4, 4), dtype=np.float32)
        flow = _flow_coord(ss, speed)
        for j in range(4):
            pos[:, j, 0] = cx + nx * offs[j]
            pos[:, j, 1] = cy + ny * offs[j]
            pos[:, j, 2] = cz + 0.03
            uv[:, j, 0] = us[j]
            uv[:, j, 1] = flow
            col[:, j, 0] = foam
            col[:, j, 1] = speed
            col[:, j, 3] = alphas[j]
        # the ends fade out (into the pond, the lake, the rock of the spring)
        col[0, :, 3] = 0.0
        col[-1, :, 3] = 0.0
        tri = []
        for i in range(n - 1):
            for j in range(3):
                a = i * 4 + j
                b = a + 1
                c = a + 4
                d = c + 1
                tri.append((a, b, d))
                tri.append((a, d, c))
        nrm = np.zeros((n * 4, 3), dtype=np.float32)
        nrm[:, 2] = 1.0
        mesh.add(pos.reshape(-1, 3), nrm, uv.reshape(-1, 2), np.array(tri, dtype=np.uint32), col.reshape(-1, 4))

    def _pond(self, mesh):
        pcx, pcy, R, zp = self.info["pond"]
        qx, qy, _qz = self.info["plunge"]
        rings = (0.0, 0.18, 0.36, 0.54, 0.72, 0.88, 1.0, 1.0 + 0.4 / R)
        segs = 28
        pos, uv, col = [], [], []
        for ri, rr in enumerate(rings):
            for k in range(segs):
                a = k * math.tau / segs
                x = pcx + math.cos(a) * R * rr
                y = pcy + math.sin(a) * R * rr
                pos.append((x, y, zp + 0.012))
                k = 0.28 * FLOW_V / (0.25 + 2.6 * 0.06)          # (it drifts as it did before FLOW_V)
                uv.append((x * k, y * k))
                dq = math.hypot(x - qx, y - qy)
                col.append((float(np.clip(1.15 * math.exp(-(dq / 1.7) ** 2), 0.0, 1.0)), 0.06, 0.0,
                            0.0 if ri == len(rings) - 1 else 1.0))
        tri = []
        for ri in range(len(rings) - 1):
            for k in range(segs):
                a = ri * segs + k
                b = ri * segs + (k + 1) % segs
                c = a + segs
                d = b + segs
                tri.append((a, b, d))
                tri.append((a, d, c))
        nrm = np.zeros((len(pos), 3), dtype=np.float32)
        nrm[:, 2] = 1.0
        mesh.add(np.array(pos, dtype=np.float32), nrm, np.array(uv, dtype=np.float32),
                 np.array(tri, dtype=np.uint32), np.array(col, dtype=np.float32))

    def _fall(self, mesh):
        lx, ly, lz = self.info["lip"]
        qx, qy, qz = self.info["plunge"]
        nx, ny = self.info["normal"]
        tx, ty = self.info["trail_dir"]
        reach = math.hypot(qx - lx, qy - ly)
        rows = 12
        pos, uv, col = [], [], []
        run = 0.0
        prev = None
        for i in range(rows + 1):
            t = i / rows
            # over the edge and down: first it still runs forward, then it falls
            fwd = -0.35 + (reach + 0.35) * t
            z = lz - (lz - qz) * (t * t)
            width = 1.05 + 0.35 * t
            cxp, cyp = lx + nx * fwd, ly + ny * fwd
            if prev is not None:
                run += math.dist(prev, (cxp, cyp, z))
            prev = (cxp, cyp, z)
            for j, (o, u, al) in enumerate(((-1.0, 0.0, 0.0), (-0.6, 0.3, 1.0), (0.6, 0.7, 1.0), (1.0, 1.0, 0.0))):
                pos.append((cxp + tx * o * width, cyp + ty * o * width, z + 0.02))
                uv.append((u, (40.0 + run) * FLOW_V / 2.85))     # (it falls at the fastest speed, 2.85 m/s)
                col.append((1.0, 1.0, 1.0, al if 0 < i else 0.0))
        tri = []
        for i in range(rows):
            for j in range(3):
                a = i * 4 + j
                b = a + 1
                c = a + 4
                d = c + 1
                tri.append((a, b, d))
                tri.append((a, d, c))
        nrm = np.zeros((len(pos), 3), dtype=np.float32)
        nrm[:, 0] = nx * 0.7
        nrm[:, 1] = ny * 0.7
        nrm[:, 2] = 0.7
        mesh.add(np.array(pos, dtype=np.float32), nrm, np.array(uv, dtype=np.float32),
                 np.array(tri, dtype=np.uint32), np.array(col, dtype=np.float32))

    # ------------------------------------------------------------------ life
    def update(self, dt, effects, eye):
        """Spray where the fall strikes the pond (only while somebody is near enough to see it)."""
        qx, qy, qz = self.info["plunge"]
        if (eye[0] - qx) ** 2 + (eye[1] - qy) ** 2 > 75.0 * 75.0:
            return
        self.mist_t -= dt
        if self.mist_t <= 0.0:
            self.mist_t = 0.11
            rng = self.rng
            tx, ty = self.info["trail_dir"]
            o = rng.uniform(-0.6, 0.6)
            effects.burst("spray", (qx + tx * o + rng.normal(0, 0.12), qy + ty * o + rng.normal(0, 0.12), qz + 0.1))

    def nearest_brook(self, x, y):
        """The place on the lower course nearest to (x, y): where the stream is heard from."""
        b = self.brook
        i = int(((b[:, 0] - x) ** 2 + (b[:, 1] - y) ** 2).argmin())
        return float(b[i, 0]), float(b[i, 1]), float(b[i, 2])
