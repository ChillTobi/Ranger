"""Build the ranger's pipe in Blender and export it to models/pipe.glb (pip install bpy):

    python tools/models/pipe.py
    python tools/models/pipe.py --preview DIR

A pipe carved from a burl of root: a round bowl, a little wider at the top, its rim rounded and charred dark
on the inside; a short shank with a band of brass where the stem goes in; a stem of wood that bends gently
up to a flattened bit of horn with a lip. In the bowl the leaf, and grey ash on it.

In the frame of the pipe the game builds from code (items.build_pipe): held by the bowl, the bowl standing at
the origin along +Z, its rim at 0.030, the leaf at 0.021 (where the glow of a draw lies: viewmodel.py); the
stem runs back along -Y to the mouth at -0.152."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from spear import body, tagged  # noqa: E402

from game.figure import MAT  # noqa: E402

BOWL, INSIDE, LEAF, ASH, BRASS, STEM, BIT = range(7)


def lathe_z(profile, segs, name, caps=(True, True)):
    rows = []
    for z, r in profile:
        rows.append([(r * math.cos(k / segs * math.tau), r * math.sin(k / segs * math.tau), z) for k in range(segs)])
    return body(rows, name, caps)


def bowl():
    """The bowl: outside, round over the rim, and the chamber inside down to its floor."""
    segs = 22
    outside = [(-0.013, 0.0), (-0.0128, 0.0070), (-0.0105, 0.0135), (-0.006, 0.0172), (0.004, 0.0192), (0.016, 0.0198),
               (0.026, 0.0194), (0.0295, 0.0180), (0.0305, 0.0160), (0.0303, 0.0130)]
    inside = [(0.0290, 0.0118), (0.022, 0.0112), (0.012, 0.0104), (0.004, 0.0090), (0.0005, 0.0050), (0.0, 0.0001)]
    rows = []
    for z, r in outside + inside:
        rows.append([(r * math.cos(k / segs * math.tau), r * math.sin(k / segs * math.tau), z) for k in range(segs)])
    # (the bottom of the outside closes at the axis)
    rows[0] = [(0.0001 * math.cos(k / segs * math.tau), 0.0001 * math.sin(k / segs * math.tau), -0.013) for k in range(segs)]
    ob = body(rows, "bowl", caps=(False, False))
    reg = ob.data.attributes.new("region", "FLOAT", "POINT")
    for v in ob.data.vertices:
        row = v.index // segs
        reg.data[v.index].value = float(INSIDE if row >= len(outside) - 1 else BOWL)
    # the burl: a few knobs on the outside of the bowl
    return ob


def shank_and_stem():
    out = []
    # the shank out of the bowl, toward -Y, a little down, ending in the brass band
    path = [(0.0, -0.010, 0.000), (0.0, -0.022, -0.002), (0.0, -0.034, -0.002)]
    rad = [0.0090, 0.0084, 0.0080]
    out.append(tagged(tube_along(path, rad, 14, "shank"), BOWL))
    out.append(tagged(tube_along([(0.0, -0.034, -0.002), (0.0, -0.040, -0.0018)], [0.0086, 0.0086], 14, "band"), BRASS))
    # the stem: bending gently up to the bit
    path = [(0.0, -0.040, -0.0018)]
    for k in range(1, 11):
        t = k / 10
        y = -0.040 - 0.090 * t
        z = -0.0018 + 0.020 * t ** 1.6
        path.append((0.0, y, z))
    rad = [0.0058 - 0.0016 * (k / 10) for k in range(11)]
    out.append(tagged(tube_along(path, rad, 12, "stem"), STEM))
    # the bit: horn, flattened, with a lip near the end
    path = [(0.0, -0.130, 0.0182), (0.0, -0.140, 0.0198), (0.0, -0.1445, 0.0204), (0.0, -0.1465, 0.0206), (0.0, -0.152, 0.0210)]
    rad = [0.0042, 0.0040, 0.0048, 0.0046, 0.0036]
    bit = tube_along(path, rad, 12, "bit", squash=0.55)
    out.append(tagged(bit, BIT))
    return out


def tube_along(path, radii, segs, name, squash=1.0):
    """A tube along points in the YZ plane, its round squashed (z) by `squash`."""
    from mathutils import Vector
    rows = []
    for i, p in enumerate(path):
        p = Vector(p)
        a = Vector(path[max(i - 1, 0)])
        b = Vector(path[min(i + 1, len(path) - 1)])
        d = (b - a).normalized()
        side = Vector((1.0, 0.0, 0.0))
        up = d.cross(side).normalized()
        r = radii[i]
        rows.append([p + side * r * math.cos(k / segs * math.tau) + up * r * squash * math.sin(k / segs * math.tau)
                     for k in range(segs)])
    return body([[tuple(v) for v in ring] for ring in rows], name)


def leaf():
    """The leaf pressed in the bowl, rough on top, and ash on it."""
    segs = 18
    rows = []
    for i in range(5):
        t = i / 4
        r = 0.0108 * (1.0 - t * 0.999)
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            z = 0.0205 + 0.0012 * t + 0.0009 * math.sin(a * 5.0 + t * 7.0) * (1.0 - t)
            ring.append((r * math.cos(a), r * math.sin(a), z))
        rows.append(ring)
    ob = body([[(p[0], p[1], 0.016) for p in rows[0]]] + rows, "leaf", caps=(True, False))
    reg = ob.data.attributes.new("region", "FLOAT", "POINT")
    for v in ob.data.vertices:
        reg.data[v.index].value = float(ASH if noise(v.co, 900.0, 3.0) > 0.60 else LEAF)
    return ob


def paint(ob):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        rid = int(round(reg[v.index].value))
        m = "plain"
        if rid == BOWL:
            # root burl: a warm brown with darker swirls of the grain, oiled by the hand
            sw = noise(p, 260.0, 1.9)
            c = (0.42 - 0.16 * sw, 0.24 - 0.10 * sw, 0.12 - 0.05 * sw)
            if p.z > 0.0275:                                    # the rim, darkened by the fire
                k = min(1.0, (p.z - 0.0275) / 0.003)
                c = tuple(a * (1.0 - 0.6 * k) + 0.05 * k for a in c)
        elif rid == INSIDE:
            c = (0.06, 0.05, 0.045)
        elif rid == LEAF:
            k = noise(p, 1200.0, 5.5)
            c = (0.24 + 0.08 * k, 0.16 + 0.05 * k, 0.08 + 0.03 * k)
        elif rid == ASH:
            k = noise(p, 1500.0, 1.1)
            c = (0.30 + 0.10 * k, 0.29 + 0.10 * k, 0.28 + 0.09 * k)
        elif rid == BRASS:
            k = noise(p, 900.0, 2.6)
            c, m = (0.58 + 0.08 * k, 0.44 + 0.06 * k, 0.20 + 0.03 * k), "metal"
        elif rid == STEM:
            k = 0.85 + 0.15 * noise(p, 400.0, 7.0)
            c = (0.30 * k, 0.17 * k, 0.09 * k)
        else:                                                   # horn: dark, a little translucent amber
            k = noise(p, 500.0, 4.4)
            c = (0.12 + 0.10 * k, 0.09 + 0.06 * k, 0.06 + 0.03 * k)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def main():
    args = sys.argv[1:]
    kit.clear()
    b = bowl()
    ob = kit._join([b] + shank_and_stem() + [leaf()], "Pipe")
    paint(ob)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(50.0))
    if "--preview" in args:
        from previews import shoot
        shoot(args[args.index("--preview") + 1], ob, "pipe",
              (("side", (0.30, -0.07, 0.06), (0.0, -0.07, 0.008)), ("bowl", (0.05, 0.07, 0.11), (0.0, -0.01, 0.015))))
    from previews import export
    export(ob, "pipe")


if __name__ == "__main__":
    main()
