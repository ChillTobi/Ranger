"""Build the cooking pot and the tripod it hangs from in Blender, and export them (pip install bpy):

    python tools/models/pot.py
    python tools/models/pot.py --preview DIR

    models/pot.glb         the ranger's pot: a cast iron pot, round bellied, with the line of its mould round
                           its belly, a rolled lip, two lugs cast on under the rim and an iron bail hooked
                           through them; black with soot from the fire up its belly, rust in spots, the rim worn
                           bright; inside dark, a brown line where the stew stood; a carved wooden spoon in it
    models/pot_plain.glb   the same pot without the spoon
    models/pot_tripod.glb  three poles in their bark leant together over a fire and lashed where they cross,
                           a chain hanging from the lashing with an S-hook at its end, for the bail of the pot

In the frames the game builds them in: the pot (items.build_pot) standing on the ground at the origin, its rim
at 0.156, its bail standing up over it to 0.247; the tripod (props.Fire.show_pot) round the middle of the fire
on the ground at the origin, the feet of its poles 0.80 out, the hook at 0.97 (where the bail of the pot, hung
at 0.60 and scaled 1.5, comes to)."""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import Build, branch, cord, mix, scale, wave  # noqa: E402

IRON = (0.17, 0.17, 0.18)
SOOT = (0.06, 0.06, 0.06)
RUST = (0.32, 0.19, 0.10)
SPOON = (0.55, 0.40, 0.25)

# the pot's round: (z, radius) outside from the bottom up over the lip, then inside back down
OUTSIDE = [(0.018, 0.0005), (0.019, 0.030), (0.023, 0.058), (0.034, 0.084), (0.052, 0.103), (0.075, 0.115),
           (0.093, 0.1190), (0.0955, 0.1205), (0.098, 0.1190), (0.115, 0.1155), (0.132, 0.1070), (0.142, 0.1030),
           (0.148, 0.1055), (0.1535, 0.1095), (0.1565, 0.1080)]
INSIDE = [(0.1570, 0.1030), (0.1535, 0.0990), (0.146, 0.0965), (0.132, 0.1000), (0.112, 0.1080), (0.090, 0.1110),
          (0.068, 0.1050), (0.048, 0.0900), (0.034, 0.0660), (0.028, 0.0350), (0.027, 0.0005)]


def iron_colour(p, inside=False):
    x, y, z = p
    a = math.atan2(y, x)
    k = 0.90 + 0.18 * wave(a * 2.0, z * 30.0, 3.0, 2.0)
    if inside:
        c = scale((0.11, 0.105, 0.10), k)
        if 0.100 < z < 0.108:
            c = mix(c, (0.26, 0.16, 0.08), 0.6)                    # where the stew stood
        if z > 0.150:
            c = (0.30, 0.30, 0.30)                                  # the rim, worn bright
        return c
    c = scale(IRON, k)
    soot = max(0.0, min(1.0, (0.105 - z) / 0.05 + 0.4 * (wave(a * 3.0, z * 20.0, 4.0, 5.0) - 0.5)))
    c = mix(c, SOOT, soot)                                          # black from the fire, up its belly
    if wave(a * 9.0, z * 90.0, 9.0, 9.0) > 0.78 and z > 0.07:
        c = mix(c, RUST, 0.55)                                       # rust in spots
    if z > 0.150:
        c = (0.30, 0.30, 0.30)
    return c


def pot(spoon):
    b = Build()
    segs = 36
    rows, cols = [], []
    for i, (z, r) in enumerate(OUTSIDE + INSIDE):
        inside = i >= len(OUTSIDE)
        ring = [(r * math.cos(k / segs * math.tau), r * math.sin(k / segs * math.tau), z) for k in range(segs)]
        rows.append(ring)
        cols.append([iron_colour(p, inside) for p in ring])
    b.rings(rows, cols)
    # three stubby feet under it, so that it stands
    for k in range(3):
        a = k / 3 * math.tau + 0.3
        cx, cy = math.cos(a) * 0.052, math.sin(a) * 0.052
        rr = []
        cc = []
        for z, r in ((0.0, 0.011), (0.002, 0.013), (0.012, 0.012), (0.026, 0.010)):
            ring = [(cx + r * math.cos(j / 8 * math.tau), cy + r * math.sin(j / 8 * math.tau), z) for j in range(8)]
            rr.append(ring)
            cc.append([SOOT] * 8)
        b.rings(rr, cc, caps=(True, True))
    # the lugs: little loops cast on under the rim, at each side (X)
    for s in (-1.0, 1.0):
        lug = [(s * (0.110 + 0.011 + 0.010 * math.cos(j / 12 * math.tau)), 0.0, 0.141 + 0.011 * math.sin(j / 12 * math.tau))
               for j in range(13)]
        cord(b, lug, r=0.0042, segs=6, colour=(0.15, 0.15, 0.16))
    # the bail: an iron rod hooked through the lugs and bent up over the pot, a little dip at the top for the hook
    pts = [(-0.121, -0.010, 0.128), (-0.128, 0.0, 0.141)]
    n = 16
    for j in range(n + 1):
        t = j / n
        a = math.pi * (1.0 - t)
        x = 0.128 * math.cos(a)
        z = 0.141 + 0.103 * math.sin(a) - 0.010 * math.exp(-((t - 0.5) / 0.05) ** 2)
        pts.append((x, 0.0, z))
    pts.append((0.121, -0.010, 0.128))
    cord(b, pts, r=0.0042, segs=7, colour=(0.22, 0.22, 0.23))
    if spoon:
        # a carved spoon: a long handle, its bowl down in the pot, leaning on the rim
        base = Vector((0.035, 0.03, 0.050))
        d = Vector((math.sin(math.radians(24.0)), -math.sin(math.radians(14.0)), 1.0)).normalized()
        side = d.cross(Vector((0.0, 0.0, 1.0))).normalized()
        up = side.cross(d).normalized()
        hrows, hcols = [], []
        for j in range(12):
            t = j / 11
            c = base + d * (0.03 + 0.20 * t)
            w = 0.0075 - 0.0015 * t + 0.002 * (t > 0.92)
            th = 0.0055 - 0.001 * t
            ring = [tuple(c + side * (math.cos(k / 8 * math.tau) * w) + up * (math.sin(k / 8 * math.tau) * th))
                    for k in range(8)]
            hrows.append(ring)
            hcols.append([scale(SPOON, 0.9 + 0.15 * wave(t * 4.0, k, 3.0, 1.0)) for k in range(8)])
        b.rings(hrows, hcols, caps=(True, True))
        # the bowl of the spoon: an oval, flattened, at the foot of the handle
        brows, bcols = [], []
        for j in range(9):
            lat = -math.pi / 2 + math.pi * j / 8
            ring = []
            for k in range(12):
                a = k / 12 * math.tau
                q = side * (math.cos(a) * math.cos(lat) * 0.021) + d * (0.012 + math.sin(a) * math.cos(lat) * 0.030) \
                    + up * (math.sin(lat) * 0.008)
                ring.append(tuple(base + q))
            brows.append(ring)
            bcols.append([scale(SPOON, 0.85 + 0.1 * (j / 8))] * 12)
        b.rings(brows, bcols)
    return b.obj("pot", smooth=40.0)


def tripod():
    b = Build()
    top = Vector((0.0, 0.0, 1.42))
    for k in range(3):
        a = k * math.tau / 3.0 + 0.5
        foot = Vector((math.cos(a) * 0.80, math.sin(a) * 0.80, -0.12))
        d = (top - foot).normalized()
        branch(b, tuple(foot), tuple(top + d * 0.16), 0.026, 0.020, 1.7 + k * 2.3, n=14,
               bend=0.015)
    # the lashing round the crossing: turns of cord about the three poles
    for j in range(6):
        z = 1.40 + j * 0.012
        ring = []
        for i in range(19):
            a = i / 18 * math.tau
            r = 0.050 + 0.004 * math.sin(a * 3.0 + 0.5)
            ring.append((math.cos(a) * r, math.sin(a) * r, z + 0.004 * math.sin(a)))
        cord(b, ring, r=0.0045, colour=(0.58, 0.50, 0.36))
    # the chain: links of iron, each turned a quarter to the last
    z = 1.395
    k = 0
    iron = (0.20, 0.20, 0.21)
    while z > 1.02:
        loop = []
        for i in range(13):
            a = i / 12 * math.tau
            u, w = 0.009 * math.cos(a), z - 0.0175 + 0.0175 * math.sin(a)
            loop.append((u, 0.0, w) if k % 2 == 0 else (0.0, u, w))
        cord(b, loop, r=0.0025, segs=5, colour=iron)
        z -= 0.028
        k += 1
    # the S-hook at its end, down to where the bail of the pot sits
    zt = z + 0.012
    pts = []
    for i in range(9):
        a = math.pi * 0.5 + i / 8 * math.pi
        pts.append((0.012 * math.cos(a), 0.0, zt - 0.012 + 0.012 * math.sin(a)))
    zb = 0.982
    for i in range(1, 10):
        a = math.pi * 0.5 - i / 9 * math.pi * 1.2
        pts.append((0.012 * math.cos(a), 0.0, zb + 0.012 + 0.012 * math.sin(a)))
    cord(b, pts, r=0.003, segs=6, colour=iron)
    return b.obj("pot_tripod", smooth=40.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name, make, views in (
            ("pot", lambda: pot(True), (("side", (0.42, -0.50, 0.34), (0.0, 0.0, 0.11)),
                                        ("in", (0.15, -0.20, 0.45), (0.0, 0.0, 0.08)))),
            ("pot_plain", lambda: pot(False), ()),
            ("pot_tripod", tripod, (("all", (2.4, -2.6, 1.5), (0.0, 0.0, 0.8)),
                                    ("top", (0.25, -0.35, 1.30), (0.0, 0.0, 1.2))))):
        kit.clear()
        ob = make()
        if folder and views:
            shoot(folder, ob, name, views, size=(600, 450))
        export(ob, name)


if __name__ == "__main__":
    main()
