"""Build the camp's tents, the blanket and the bedroll in Blender and export them (pip install bpy):

    python tools/models/tents.py
    python tools/models/tents.py --preview DIR

    models/tent_1.glb .. tent_4.glb  the four tents of the camp, each in its own canvas (pale linen, a greyish
                                     green, a brown, a reddish brown): an A-frame of canvas over a ridge pole on
                                     two uprights, the canvas sagging a little between ridge and pegs, sewn in
                                     panels, its hem pegged down with cord loops, mud splashed up its foot and
                                     water stains run down it; the door flaps rolled up and tied back; guy lines
                                     from the ends of the ridge to pegs
    models/blanket.glb               a woollen blanket spread out, one end folded back over itself as a pillow,
                                     two pale stripes across each end, a blanket stitch along its edges, soft
                                     folds where it lies on the ground
    models/bedroll.glb               the same blanket rolled up and tied with two leather straps, the turns of
                                     the roll showing at its ends

In the frames the game builds them in: a tent (props.Camp) on the ground at the origin, its ridge along Y at
1.6, its foot 1.2 out to each side and 1.45 to each end, the door toward +Y; the blanket (items.build_blanket_flat)
0.86 wide and 1.86 long round the origin, its length along Y, the pillow fold at +Y; the bedroll (items.build_blanket)
along X from -0.22 to 0.22, its axis 0.09 above the ground.

The wool of the blanket and the bedroll is in its colour with alpha 1; the stripes and the straps have alpha 0.8,
so the game can dye the wool of each bed its own colour and leave them be (props._tinted)."""
import math
import os
import random
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import Build, branch, cord, mix, scale, wave  # noqa: E402

HW, HL, HH = 1.2, 1.45, 1.6             # the half width and half length of the tent's foot, and its height
APEX = HH + 0.055                        # the canvas over the ridge pole
CANVAS = {1: (0.80, 0.74, 0.60), 2: (0.66, 0.70, 0.58), 3: (0.64, 0.56, 0.45), 4: (0.60, 0.48, 0.40)}
SEAMS = (-0.75, 0.0, 0.75)              # where the panels of canvas are sewn together (along Y)
PEGS = (-HL, -HL / 2, 0.0, HL / 2, HL)  # where the hem is pegged down, each side


def canvas_colour(base, x, y, z, seed, hem=0.0, seam=0.0):
    """Canvas: a little uneven, bleached toward the ridge, stained by rain in runs down it, splashed with mud
    at its foot; a darker line where it is sewn, and the doubled hem."""
    c = scale(base, 0.94 + 0.10 * wave(x * 3.0 + y, z * 3.0, 4.0, seed))
    c = mix(c, scale(base, 1.10), max(0.0, (z - 1.1) / 0.5) * 0.5)              # bleached by the sun
    run = wave(y * 7.0, z * 0.4, 3.0, seed + 3.0)
    if run > 0.66:
        c = mix(c, scale(base, 0.80), (run - 0.66) * 2.5 * (1.0 - z / HH))     # rain stains, running down
    mud = max(0.0, 1.0 - z / (0.12 + 0.14 * wave(y, x, 9.0, seed + 5.0)))
    c = mix(c, (0.30, 0.24, 0.17), mud * 0.75)                                  # mud splashed up its foot
    c = mix(c, scale(c, 0.78), max(hem, seam))
    return c


def roof(b, s, base, seed):
    """One side of the roof (s = -1 left, +1 right): from the ridge down to the pegged hem."""
    ys = []
    y = -HL
    while y < HL - 1e-6:
        ys.append(y)
        y += 0.09
    ys.append(HL)
    for sm in SEAMS:
        ys += [sm - 0.012, sm, sm + 0.012]
    ys = sorted(set(round(v, 4) for v in ys))
    vs = [k / 26 for k in range(27)]
    vs = sorted(set(vs + [0.93, 0.965]))
    L = math.hypot(HW, APEX)
    out = (s * APEX / L, 0.0, HW / L)                       # the roof's outward normal
    rows, cols = [], []
    for v in vs:
        ring, cring = [], []
        for y in ys:
            # between two pegs the hem is pulled up and in a little
            k = min(range(len(PEGS) - 1), key=lambda i: abs((PEGS[i] + PEGS[i + 1]) / 2 - y))
            p0, p1 = PEGS[k], PEGS[k + 1]
            f = max(0.0, min(1.0, (y - p0) / (p1 - p0)))
            scallop = math.sin(math.pi * f) * v ** 6
            sag = 0.040 * math.sin(math.pi * v) * (0.7 + 0.3 * math.cos(math.pi * y / HL)) + 0.05 * scallop
            wrinkle = 0.006 * math.sin(y * 40.0 + v * 6.0 + seed) * v ** 3
            x = s * HW * v
            z = APEX + (0.02 - APEX) * v + 0.06 * scallop
            p = (x - out[0] * (sag + wrinkle), y, z - out[2] * (sag + wrinkle))
            ring.append(p)
            seam = 1.0 if any(abs(y - sm) < 0.013 for sm in SEAMS) else 0.0
            hem = 1.0 if v > 0.92 else (0.6 if v < 0.03 else 0.0)
            cring.append(canvas_colour(base, p[0], y, p[2], seed, hem, seam))
        rows.append(ring)
        cols.append(cring)
    b.rings(rows, cols, closed=False)


def gable(b, base, seed, front):
    """The back wall (front=False), or one of the two door flaps rolled back (front=True, both sides)."""
    rows_n = 22
    if not front:
        spans = [(-1.0, 1.0, -HL, 1.0)]
    else:
        spans = [(-1.0, -0.36, HL, -1.0), (0.36, 1.0, HL, -1.0)]
    for c0, c1, y0, inward in spans:
        rows, cols = [], []
        for i in range(rows_n + 1):
            r = max(i / rows_n, 0.002)                          # 0 at the apex, 1 at the foot
            ring, cring = [], []
            for j in range(15):
                c = c0 + (c1 - c0) * j / 14
                x = c * HW * r
                z = APEX + (0.02 - APEX) * r
                bulge = 0.025 * math.sin(math.pi * r) * (1.0 - c * c)
                if front:                                       # the flap stands out a little where it is rolled
                    bulge = -0.03 * r * (1.0 - abs(abs(c) - 0.68) / 0.32)
                y = y0 + inward * bulge
                ring.append((x, y, z))
                hem = 1.0 if r > 0.94 else 0.0
                cring.append(canvas_colour(base, x, y, z, seed + 7.0, hem))
            rows.append(ring)
            cols.append(cring)
        b.rings(rows, cols, closed=False)
    if front:
        # the rolls: the flaps rolled from the door's edge out, thick at the foot, tied with a cord
        for s in (-1.0, 1.0):
            pts, rad = [], []
            for k in range(13):
                r = 0.05 + 0.95 * k / 12
                pts.append((s * 0.36 * HW * r * 1.04, HL + 0.035 + 0.02 * r, APEX + (0.02 - APEX) * r + 0.01))
                rad.append(0.018 + 0.040 * r ** 1.5)
            ring_rows, ring_cols = [], []
            from mathutils import Vector
            for i, p in enumerate(pts):
                p = Vector(p)
                d = (Vector(pts[min(i + 1, 12)]) - Vector(pts[max(i - 1, 0)])).normalized()
                side = d.cross(Vector((0.0, 1.0, 0.0))).normalized()
                up = side.cross(d).normalized()
                ring = [tuple(p + side * (math.cos(a / 10 * math.tau) * rad[i]) + up * (math.sin(a / 10 * math.tau) * rad[i]))
                        for a in range(10)]
                ring_rows.append(ring)
                ring_cols.append([canvas_colour(base, q[0], q[1], q[2], seed + 9.0, 0.3 * (a % 2)) for a, q in
                                  enumerate(ring)])
            b.rings(ring_rows, ring_cols, caps=(True, True))
            # its tie: a cord round the roll and back to the canvas beside it
            r = 0.55
            cx, cy, cz = s * 0.36 * HW * r * 1.04, HL + 0.035 + 0.02 * r, APEX + (0.02 - APEX) * r + 0.01
            rr = 0.018 + 0.040 * r ** 1.5 + 0.006
            loop = [(cx + math.cos(a / 10 * math.tau) * rr * 0.7, cy + math.sin(a / 10 * math.tau) * rr, cz
                     + math.cos(a / 10 * math.tau) * rr * 0.7) for a in range(11)]
            cord(b, loop + [(cx + s * 0.25, HL + 0.01, cz - 0.22)], r=0.005, colour=(0.62, 0.55, 0.42))


def peg(b, x, y, lean, seed):
    """A peg cut from a branch, driven in slanting away from the tent, its head notched for the cord."""
    rnd = random.Random(seed)
    top = (x + lean * 0.06, y, 0.17 + rnd.uniform(-0.02, 0.02))
    branch(b, (x - lean * 0.03, y, -0.06), top, 0.022, 0.018, seed, segs=7, n=4, bend=0.03)
    return top


def tent(n):
    base = CANVAS[n]
    seed = n * 3.7
    b = Build()
    roof(b, -1.0, base, seed)
    roof(b, 1.0, scale(base, 0.98), seed + 1.0)
    gable(b, base, seed, front=False)
    gable(b, base, seed, front=True)
    # the poles: two uprights and the ridge laid on them
    branch(b, (0.0, -HL, -0.05), (0.0, -HL, HH + 0.10), 0.040, 0.033, seed + 0.3, n=12, bend=0.01)
    branch(b, (0.0, HL, -0.05), (0.0, HL, HH + 0.10), 0.040, 0.033, seed + 0.9, n=12, bend=0.01)
    branch(b, (0.0, -HL - 0.17, HH + 0.02), (0.0, HL + 0.17, HH + 0.02), 0.032, 0.028, seed + 2.1, n=14, bend=0.008)
    # the pegs along the sides, each with a loop of cord from the hem
    for s in (-1.0, 1.0):
        for k, y in enumerate(PEGS):
            px = s * (HW + 0.20)
            top = peg(b, px, y * 0.98, s, seed + k * 1.3 + (s > 0) * 5.0)
            hem = (s * (HW - 0.01), y * 0.97, 0.03)
            cord(b, [hem, (s * (HW + 0.08), y * 0.98, 0.07), (top[0] - s * 0.012, top[1], top[2] - 0.03),
                     (top[0] + s * 0.012, top[1] + 0.012, top[2] - 0.03), (top[0] - s * 0.01, top[1] - 0.012, top[2] - 0.028)],
                 r=0.0045, colour=(0.62, 0.55, 0.42))
    # the guy lines: from each end of the ridge, two in front (to keep the door free), one behind
    for gx, gy, sy in ((-0.95, HL + 0.85, 1.0), (0.95, HL + 0.85, 1.0), (0.0, -HL - 1.0, -1.0)):
        top = peg(b, gx, gy, 0.0, seed + gx * 3.0 + gy)
        cord(b, [(0.0, sy * (HL + 0.12), HH + 0.035), (gx * 0.5, (sy * (HL + 0.12) + gy) / 2, (HH + top[2]) / 2 - 0.03),
                 (top[0], top[1], top[2] - 0.03)], r=0.005, colour=(0.62, 0.55, 0.42))
    return b.obj("tent_%d" % n, smooth=35.0)


# ====================================================================== the blanket and the bedroll
WOOL = (0.55, 0.30, 0.22)
CREAM = (0.78, 0.68, 0.52)


def wool(x, y, seed=1.0):
    k = 0.90 + 0.12 * wave(x * 9.0, y * 9.0, 14.0, seed) + 0.05 * wave(x, y * 3.0, 40.0, seed + 2.0)
    return scale(WOOL, k)


def stripe(v):
    """Is this along-the-blanket position (0..1) in one of the stripes near its ends?"""
    for c in (0.07, 0.135, 0.865, 0.93):
        if abs(v - c) < 0.022:
            return True
    return False


def blanket():
    """Spread out: 0.86 by 1.86, its edges come down onto the ground, a few soft folds across it; the end at +Y
    folded back over itself (0.26 of it) for a pillow."""
    b = Build()
    W, L = 0.43, 0.93
    nx, ny = 22, 70
    fold_at = L - 0.26
    rows, cols, alph = [], [], []

    def lay(u, v):
        x, y = (u * 2.0 - 1.0) * W, (v * 2.0 - 1.0) * L
        edge = min(1.0, (W - abs(x)) / 0.05, (L - abs(y)) / 0.05)
        z = 0.004 + 0.022 * max(0.0, edge) ** 0.7
        z += 0.008 * math.sin(y * 7.0 + 0.6) * math.sin(x * 4.0 + 1.1) * edge        # soft folds
        z += 0.010 * math.exp(-((y + 0.15) / 0.06) ** 2) * (0.6 + 0.4 * math.sin(x * 9.0)) * edge
        return x, y, z

    for j in range(ny + 1):
        v = j / ny
        ring, cring = [], []
        for i in range(nx + 1):
            u = i / nx
            x, y, z = lay(u, v)
            ring.append((x, y, z))
            st = stripe(v)
            stitch = abs(x) > W - 0.012 or abs(y) > L - 0.012
            c = CREAM if st else (scale(wool(x, y), 0.82) if stitch else wool(x, y))
            cring.append(c + ((0.8,) if st else (1.0,)))
        rows.append(ring)
        cols.append(cring)
    b.rings(rows, cols, closed=False)
    # the fold: the last 0.26 of it turned back over itself, its underside up, lying on top a little thicker
    rows, cols = [], []
    for j in range(15):
        t = j / 14
        y = fold_at + (L - fold_at) * t
        ring, cring = [], []
        for i in range(nx + 1):
            u = i / nx
            x = (u * 2.0 - 1.0) * (W - 0.008)
            edge = min(1.0, (W - abs(x)) / 0.05)
            z = 0.040 + 0.014 * math.sin(math.pi * t) * edge + 0.006 * math.sin(x * 11.0 + t * 3.0)
            ring.append((x, y, z))
            vv = 1.0 - t * (L - fold_at) / (2 * L)                       # (the end turned back: its stripes)
            st = stripe(vv)
            c = CREAM if st else scale(wool(x, -y, 4.0), 0.93)
            cring.append(c + ((0.8,) if st else (1.0,)))
        rows.append(ring)
        cols.append(cring)
    # the round of the fold where it turns back, at +Y
    turn = []
    tcol = []
    for k in range(7):
        a = k / 6 * math.pi
        ring = []
        cring = []
        for i in range(nx + 1):
            u = i / nx
            x = (u * 2.0 - 1.0) * (W - 0.004)
            ring.append((x, L + 0.018 * math.sin(a), 0.022 + 0.018 * (1.0 - math.cos(a))))
            cring.append(scale(wool(x, L), 0.85) + (1.0,))
        turn.append(ring)
        tcol.append(cring)
    b.rings(turn + list(reversed(rows)), tcol + list(reversed(cols)), closed=False)
    return obj_alpha(b, "blanket")


def bedroll():
    """Rolled up along X: the outer turn of wool, the turns showing at the ends as a spiral, two straps."""
    b = Build()
    R, X = 0.09, 0.22
    segs = 28
    rows, cols = [], []
    for i in range(17):
        x = -X + 2 * X * i / 16
        ring, cring = [], []
        for k in range(segs):
            a = k / segs * math.tau
            bulge = 1.0 + 0.04 * math.sin(math.pi * i / 16)
            r = R * bulge * (1.0 + 0.015 * math.sin(a * 3.0 + x * 20.0))
            ring.append((x, math.cos(a) * r, R + math.sin(a) * r))
            st = abs(abs(x) - 0.15) < 0.018
            c = CREAM if st else wool(x * 3.0, a * 0.2)
            cring.append(c + ((0.8,) if st else (1.0,)))
        rows.append(ring)
        cols.append(cring)
    b.rings(rows, cols)
    # the ends: a spiral of the turns, dark in the gaps between them
    for sx in (-1.0, 1.0):
        ring_pts, ring_cols = [], []
        n = 10
        for j in range(n + 1):
            rr = R * (1.0 - j / n) * 1.0
            ring, cring = [], []
            for k in range(segs):
                a = k / segs * math.tau
                ring.append((sx * (X - 0.004 * j / n - 0.0), math.cos(a) * rr, R + math.sin(a) * rr))
                ph = (rr / R * 4.0 + a / math.tau) % 1.0                   # the spiral of the turns
                c = scale(wool(a, rr * 9.0, 7.0), 0.55 if ph < 0.18 else 0.95)
                cring.append(c + (1.0,))
            ring_pts.append(ring)
            ring_cols.append(cring)
        if sx < 0:
            ring_pts, ring_cols = list(reversed(ring_pts)), list(reversed(ring_cols))
        b.rings(ring_pts, ring_cols)
    # the straps: leather bands round it, each with a little iron buckle on top
    leather = (0.30, 0.19, 0.11, 0.8)
    for xs in (-0.12, 0.12):
        rows, cols = [], []
        for dx in (-0.013, 0.013):
            ring, cring = [], []
            for k in range(segs):
                a = k / segs * math.tau
                r = R * 1.045
                ring.append((xs + dx, math.cos(a) * r, R + math.sin(a) * r))
                cring.append(leather)
            rows.append(ring)
            cols.append(cring)
        b.rings(rows, cols)
        b.rings([[(xs + dx, math.cos(k / segs * math.tau) * R * 1.0, R + math.sin(k / segs * math.tau) * R * 1.0)
                  for k in range(segs)] for dx in (-0.013, 0.013)], [[leather] * segs] * 2)
        # the buckle
        bx = []
        for k in range(9):
            a = k / 8 * math.tau
            bx.append((xs + 0.016 * math.cos(a), 0.012 * math.sin(a), 2 * R + 0.006))
        cord(b, bx, r=0.003, colour=(0.30, 0.29, 0.28))
        # (the strap's tail, tucked under)
        cord(b, [(xs, -0.02, 2 * R + 0.005), (xs, -0.045, 2 * R - 0.004), (xs, -0.06, 2 * R - 0.018)], r=0.005,
             colour=(0.30, 0.19, 0.11))
    for i in range(len(b.c)):
        if len(b.c[i]) == 3:
            b.c[i] = tuple(b.c[i]) + (0.8,)                 # (the buckles and tails: not dyed with the wool)
    return obj_alpha(b, "bedroll")


def obj_alpha(b, name):
    """Like Build.obj, but keeping the alpha of each colour (1: wool to be dyed, 0.8: leave as it is)."""
    alphas = [c[3] if len(c) > 3 else 1.0 for c in b.c]
    b.c = [tuple(c[:3]) for c in b.c]
    ob = b.obj(name, smooth=50.0)
    col = ob.data.color_attributes["Col"]
    for i, a in enumerate(alphas):
        r, g, bb, _ = col.data[i].color
        col.data[i].color = (r, g, bb, a)
    return ob


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    jobs = [("tent_%d" % n, (lambda n=n: tent(n)),
             (("front", (2.6, 5.2, 2.0), (0.0, 0.0, 0.7)), ("back", (-3.2, -4.4, 2.2), (0.0, 0.0, 0.7))))
            for n in (1, 2, 3, 4)]
    jobs += [("blanket", blanket, (("top", (0.9, -1.4, 1.3), (0.0, 0.1, 0.0)),)),
             ("bedroll", bedroll, (("side", (0.45, -0.55, 0.35), (0.0, 0.0, 0.09)),))]
    for name, make, views in jobs:
        kit.clear()
        ob = make()
        if folder and (name in ("tent_1", "tent_4", "blanket", "bedroll")):
            shoot(folder, ob, name, views, size=(600, 450))
        export(ob, name)


if __name__ == "__main__":
    main()
