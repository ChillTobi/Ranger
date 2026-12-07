"""Build the barrel and the crate in Blender and export them (pip install bpy):

    python tools/models/stores.py
    python tools/models/stores.py --preview DIR

    models/barrel.glb  an oak barrel: sixteen staves, each its own shade, bellied out in the middle with thin
                       dark joints between them; four iron hoops, rusty, nailed; the staves standing a little
                       above the head (the chime), the head of three boards with a bung in it; darker where hands
                       and rain have been, greyed where the sun has
    models/crate.glb   a crate of sawn pine planks: on each side three boards with gaps between them, held by
                       battens at the corners, a lid of boards with two battens across, nail heads, the ends of
                       the boards darker, and a rope handle on two sides

In the frames the game builds them in (tower.make_barrel, props.Camp): standing on the ground at the origin, the
barrel 0.95 high, 0.30 across at its ends (radius) and 0.385 at its belly; the crate 0.8 by 0.8 and 0.7 high."""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import Build, cord, mix, scale, wave  # noqa: E402

OAK = (0.50, 0.35, 0.21)
PINE = (0.64, 0.52, 0.35)
IRON = (0.20, 0.19, 0.18)
RUST = (0.36, 0.21, 0.11)

H = 0.95                                 # the barrel's height


def radius(z):
    return 0.30 + 0.085 * math.sin(math.pi * max(0.0, min(H, z)) / H)


def grain(base, along, across, seed, weather=0.0):
    """Wood: streaks of grain running along the board, a knot now and then, greyed by the weather."""
    g = wave(across * 60.0, along * 2.0, 1.0, seed)
    k = 0.86 + 0.22 * g + 0.06 * wave(along * 9.0, across * 9.0, 4.0, seed + 1.0)
    c = scale(base, k)
    knot = wave(along * 3.0, across * 3.0, 9.0, seed + 7.0)
    if knot > 0.80:
        c = mix(c, scale(base, 0.55), (knot - 0.80) * 4.0)
    return mix(c, (0.46, 0.44, 0.40), weather)


# ====================================================================== the barrel
def barrel():
    b = Build()
    rnd = random.Random(4)
    n = 16
    gap = 0.0008                    # (tight joints: the user saw through them, 2026-12-06)
    zs = [H * k / 24 for k in range(25)]
    for i in range(n):
        a0, a1 = i / n * math.tau, (i + 1) / n * math.tau
        tint = rnd.uniform(0.86, 1.10)
        base = scale(OAK, tint)
        seed = i * 1.7
        rows, cols = [], []
        for z in zs:
            r = radius(z)
            ga = gap / r
            angs = [a0 + ga, (a0 + a1) / 2, a1 - ga]
            ring = [(r * math.cos(a), r * math.sin(a), z) for a in angs]
            ri = r - 0.022
            ring += [(ri * math.cos(a1 - ga), ri * math.sin(a1 - ga), z), (ri * math.cos(a0 + ga), ri * math.sin(a0 + ga), z)]
            rows.append(ring)
            weather = 0.35 * max(0.0, (z - 0.6) / 0.35) * wave(i, z, 3.0, 2.0)
            wet = max(0.0, 1.0 - z / 0.18) * 0.35                        # darker at its foot, where it stood wet
            cring = []
            for k, (x, y, _z) in enumerate(ring):
                c = grain(base, z, math.atan2(y, x) * r, seed, weather)
                cring.append(scale(c, 1.0 - wet))
            cols.append(cring)
        b.rings(rows, cols, caps=(True, True))
    # the heads (the lids), set in a little from each end: three solid boards, 2.5 cm thick, reaching into the
    # staves all round (the user saw into the barrel: they were thin strips seen from one side only)
    for zh, top in ((0.05, False), (H - 0.05, True)):
        r = radius(zh) - 0.020
        for j, (y0, y1) in enumerate(((-r, -0.34 * r), (-0.34 * r + 0.0015, 0.34 * r - 0.0015), (0.34 * r, r))):
            base = scale(OAK, (0.92, 1.02, 0.96)[j])
            outline = []
            for k in range(9):                  # along the circle on one side, back along the other
                y = y0 + (y1 - y0) * k / 8
                outline.append((math.sqrt(max(r * r - y * y, 0.0)), y))
            for k in range(9):
                y = y1 - (y1 - y0) * k / 8
                outline.append((-math.sqrt(max(r * r - y * y, 0.0)), y))
            rows = [[(x, y, zh + dz) for x, y in outline] for dz in (-0.025, 0.0)]
            cols = [[scale(grain(base, x, y * 3.0, 11.0 + j), 0.8 if dz < 0 else 1.0) for x, y in outline]
                    for dz in (-0.025, 0.0)]
            if not top:
                rows = [[(x, y, z + 0.025) for x, y, z in ring] for ring in rows]
            b.rings(rows, cols, caps=(True, True))
        if top:
            # the bung: a round wooden plug, a little proud of the head
            rows = []
            for zz, rr in ((zh - 0.002, 0.030), (zh + 0.010, 0.030), (zh + 0.012, 0.026)):
                rows.append([(0.12 + rr * math.cos(k / 12 * math.tau), 0.0 + rr * math.sin(k / 12 * math.tau), zz)
                             for k in range(12)])
            b.rings(rows, [[scale(OAK, 0.70)] * 12] * 3, caps=(False, True))
    # the hoops: iron bands round it, with a rivet or two
    for zc in (0.09, 0.25, 0.70, 0.86):
        hh = 0.022
        segs = 48
        prof = [(-0.004, -hh), (0.006, -hh), (0.007, hh), (-0.004, hh)]
        rows, cols = [], []
        for dr, dz in prof + [prof[0]]:
            ring = []
            for k in range(segs):
                a = k / segs * math.tau
                r = radius(zc + dz) + dr
                ring.append((r * math.cos(a), r * math.sin(a), zc + dz))
            rows.append(ring)
            cols.append([mix(IRON, RUST, max(0.0, wave(k * 0.4, zc * 9.0, 1.0, 3.0) - 0.45) * 2.0) for k in range(segs)])
        b.rings(rows, cols)
        for a in (0.4, 0.4 + math.pi):
            r = radius(zc) + 0.008
            cx, cy = r * math.cos(a), r * math.sin(a)
            rows = [[(cx + math.cos(a) * dd + rr * math.cos(k / 8 * math.tau) * -math.sin(a),
                      cy + math.sin(a) * dd + rr * math.cos(k / 8 * math.tau) * math.cos(a), zc + rr * math.sin(k / 8 * math.tau))
                     for k in range(8)] for dd, rr in ((-0.002, 0.006), (0.002, 0.005), (0.004, 0.002))]
            b.rings(rows, [[(0.14, 0.13, 0.12)] * 8] * 3, caps=(False, True))
    return b.obj("barrel", smooth=35.0)


# ====================================================================== the crate
def board(b, origin, L, W, T, length, width, thick, base, seed, nails=()):
    """A sawn board: from `origin` along L for `length`, across W for `width`, T its thickness (outward)."""
    origin, L, W, T = Vector(origin), Vector(L), Vector(W), Vector(T)
    bev = 0.003
    sect = [(bev, 0.0), (width - bev, 0.0), (width, bev), (width, thick - bev), (width - bev, thick), (bev, thick),
            (0.0, thick - bev), (0.0, bev)]
    n = 10
    rows, cols = [], []
    for i in range(n + 1):
        t = i / n * length
        ring = [tuple(origin + L * t + W * w + T * h) for w, h in sect]
        rows.append(ring)
        endc = max(0.0, 1.0 - min(t, length - t) / 0.03) * 0.35           # the sawn ends: darker
        cols.append([scale(grain(base, t, w, seed), 1.0 - endc) for w, h in sect])
    b.rings(rows, cols, caps=(True, True))
    for t, w in nails:
        c = origin + L * t + W * w + T * (thick + 0.0005)
        rows = [[tuple(c + (L * math.cos(k / 6 * math.tau) + W * math.sin(k / 6 * math.tau)) * rr + T * dz)
                 for k in range(6)] for rr, dz in ((0.006, -0.001), (0.006, 0.0015), (0.002, 0.0025))]
        b.rings(rows, [[(0.17, 0.16, 0.15)] * 6] * 3, caps=(False, True))


def crate():
    b = Build()
    rnd = random.Random(9)
    X = Y = 0.40
    Z = 0.70
    th = 0.018
    gaps = 0.002                                # three boards a side, butted tight (the user saw through them)
    bw = (0.70 - 2 * gaps) / 3
    sides = [((0.0, -1.0, 0.0), (1.0, 0.0, 0.0)), ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0)),
             ((0.0, 1.0, 0.0), (-1.0, 0.0, 0.0)), ((-1.0, 0.0, 0.0), (0.0, -1.0, 0.0))]
    for si, (out, along) in enumerate(sides):
        out, along = Vector(out), Vector(along)
        up = Vector((0.0, 0.0, 1.0))
        face = out * (X - th)                   # the boards' inner face
        for j in range(3):
            z0 = 0.01 + j * (bw + gaps)
            base = scale(PINE, rnd.uniform(0.88, 1.08))
            o = face - along * (X - th) + up * z0
            board(b, tuple(o), tuple(along), tuple(up), tuple(out), 2 * (X - th), bw, th, base, si * 3.0 + j,
                  nails=((0.03, bw * 0.3), (0.03, bw * 0.7), (2 * (X - th) - 0.03, bw * 0.3), (2 * (X - th) - 0.03, bw * 0.7)))
        # the corner battens, upright, outside the boards at each end of the side
        for e in (-1.0, 1.0):
            o = face + out * th + along * (e * (X - th) - (0.06 if e > 0 else 0.0)) + up * 0.0
            board(b, tuple(o), tuple(up), tuple(along), tuple(out), Z, 0.06, 0.02, scale(PINE, 0.85), si * 5.0 + e,
                  nails=((0.1, 0.03), (0.35, 0.03), (0.6, 0.03)))
        # a rope handle on two sides
        if si in (1, 3):
            c = out * (X + 0.03) + up * 0.50
            pts = [tuple(c - along * 0.11 - out * 0.02), tuple(c - along * 0.10 + up * 0.012),
                   tuple(c - along * 0.05 - up * 0.04 + out * 0.01), tuple(c + up * -0.05 + out * 0.012),
                   tuple(c + along * 0.05 - up * 0.04 + out * 0.01), tuple(c + along * 0.10 + up * 0.012),
                   tuple(c + along * 0.11 - out * 0.02)]
            cord(b, pts, r=0.009, segs=6, colour=(0.62, 0.53, 0.38))
    # the lid: four boards across, two battens over them
    lw = (2 * X - 0.01 - 3 * 0.0017) / 4
    for j in range(4):
        y0 = -X + 0.005 + j * (lw + 0.0017)
        board(b, (-X + 0.003, y0, Z - 0.02), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 2 * X - 0.006, lw, 0.02,
              scale(PINE, rnd.uniform(0.9, 1.06)), 20.0 + j, nails=((0.05, lw / 2), (2 * X - 0.05, lw / 2)))
    for xb in (-0.26, 0.20):
        board(b, (xb, -X + 0.01, Z), (0.0, 1.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 2 * X - 0.02, 0.07, 0.02,
              scale(PINE, 0.82), 30.0 + xb, nails=tuple((0.09 + k * 0.2, 0.035) for k in range(4)))
    # a board under the lid, so that nothing shows through its joints
    board(b, (-X + th, -X + th, Z - 0.035), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 2 * (X - th), 2 * (X - th),
          0.015, scale(PINE, 0.6), 45.0)
    # the bottom
    board(b, (-X + th, -X + th, 0.0), (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0), 2 * (X - th), 2 * (X - th), 0.02,
          scale(PINE, 0.7), 40.0)
    return b.obj("crate", smooth=30.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name, make, views in (("barrel", barrel, (("side", (1.5, -1.8, 1.4), (0.0, 0.0, 0.45)),)),
                              ("crate", crate, (("side", (1.5, -1.8, 1.5), (0.0, 0.0, 0.35)),))):
        kit.clear()
        ob = make()
        if folder:
            shoot(folder, ob, name, views, size=(600, 450))
        export(ob, name)


if __name__ == "__main__":
    main()
