"""Build the fishing rod and its float in Blender and export them (pip install bpy):

    python tools/models/rod.py
    python tools/models/rod.py --preview DIR

    models/rod.glb     a rod cut from a hazel shoot: tapering from the butt to a thin, springy tip, a little
                       crooked, its grey-brown bark spotted with pale lenticels and thickened at the nodes;
                       a grip of leather thong wound round the butt, a rounded end; three rings of bent wire
                       bound on with thread to carry the line, and a fourth at the tip; under the grip a
                       winder of two wooden pegs with the spare line wound on them
    models/float.glb   the float: a cork body, red above the water and pale below, a quill through it

In the frames the game builds them in (items.build_rod, build_float): the rod along +Y, held at the origin,
its tip at (0, ROD_LENGTH, 0) where the line leaves it; the float standing on Z, its waterline at 0."""
import math
import os
import random
import sys

import bpy
import bmesh  # noqa: E402  (after bpy)
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import mix, scale  # noqa: E402
from powder import cord, join, obj_from_bm, paint, torus  # noqa: E402

from game.items import ROD_LENGTH  # noqa: E402

L = ROD_LENGTH
BARK = (0.46, 0.35, 0.24)
LENTICEL = (0.70, 0.64, 0.52)
LEATHER = (0.38, 0.24, 0.14)
THREAD = (0.72, 0.66, 0.54)
WIRE = (0.34, 0.34, 0.36)
LINE = (0.86, 0.85, 0.78)
PEG = (0.60, 0.46, 0.30)


def lathe_y(path, radius, segs, name, ridge=None):
    """A round body along a path of points (mostly along +Y): radius(t) at each, ridge(t, angle) added to it."""
    bm = bmesh.new()
    rows = []
    n = len(path)
    for i, p in enumerate(path):
        t = i / (n - 1)
        r0 = radius(t)
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            r = r0 + (ridge(t, a) if ridge else 0.0)
            row.append(bm.verts.new((p[0] + r * math.cos(a), p[1], p[2] + r * math.sin(a))))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    for row, end in ((rows[0], path[0]), (rows[-1], path[-1])):
        c = bm.verts.new(end)
        for k in range(segs):
            bm.faces.new((row[k], row[(k + 1) % segs], c) if row is rows[-1] else (row[(k + 1) % segs], row[k], c))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name)


def rod(seed=5):
    rnd = random.Random(seed)
    obs = []
    # the hazel shoot: from the butt (-0.14) to the tip, a little crooked, thickened at the nodes
    nodes = [rnd.uniform(0.15, L - 0.1) for _ in range(9)]
    pts = []
    n = 90
    for i in range(n + 1):
        t = i / n
        y = -0.140 + (L + 0.140) * t
        bend = 0.006 * math.sin(t * 7.0 + 1.0) * t + 0.004 * t * t
        pts.append((bend * 0.5, y, 0.004 * math.sin(t * math.pi) + bend))

    def radius(t):
        y = -0.140 + (L + 0.140) * t
        r = 0.0118 - 0.0090 * t ** 0.85
        for ny in nodes:
            r += 0.0012 * (1.0 - t) * math.exp(-((y - ny) / 0.010) ** 2)
        return max(r, 0.0022)

    shaft = lathe_y(pts, radius, 8, "shaft")
    off = Vector((seed * 3.0, 1.0, 2.0))

    def bark(p, nrm):
        c = scale(BARK, 0.88 + 0.16 * noise.noise(Vector((p.x * 400, p.y * 30, p.z * 400)) + off))
        if noise.noise(Vector((p.x * 900, p.y * 140, p.z * 900)) + off) > 0.55:      # lenticels
            c = mix(c, LENTICEL, 0.7)
        if p.y > L - 0.25:                                    # the tip: green-brown young wood
            c = mix(c, (0.48, 0.44, 0.26), min(1.0, (p.y - (L - 0.25)) / 0.25) * 0.6)
        return c

    paint(shaft, bark)
    obs.append(shaft)
    # the grip: a leather thong wound round the butt (a helical ridge), and a rounded end
    gp = [(0.0, -0.132 + 0.194 * k / 60, 0.0) for k in range(61)]
    grip = lathe_y(gp, lambda t: 0.0150 - 0.0010 * t, 14, "grip",
                   ridge=lambda t, a: 0.0012 * max(0.0, math.cos(a - t * 0.194 / 0.0075 * math.tau)) ** 2)
    paint(grip, lambda p, nrm: scale(LEATHER, 0.85 + 0.25 * max(0.0, nrm.z) + 0.08 * noise.noise(p * 600.0)))
    obs.append(grip)
    knob = lathe_y([(0.0, -0.150, 0.0), (0.0, -0.140, 0.0), (0.0, -0.128, 0.0)],
                   lambda t: 0.0145 * math.sin(math.pi * 0.5 * (0.35 + 0.65 * t)), 14, "knob")
    paint(knob, lambda p, nrm: scale(LEATHER, 0.7))
    obs.append(knob)

    def at(y):
        """(centre, radius) of the shaft at y."""
        t = (y + 0.140) / (L + 0.140)
        i = min(int(t * n), n - 1)
        return Vector(pts[i]), radius(t)

    # the rings for the line: a loop of wire standing on the top of the shaft, its feet bound with thread
    for y in (0.50, 0.95, 1.35, L - 0.015):
        c, r = at(y)
        big = 0.0055 * (1.0 - 0.45 * y / L) + 0.0018
        loop = torus(big, 0.0006, (c.x, c.y, c.z + r + big * 0.9), (0.0, math.pi * 0.5, math.pi * 0.5), segs=14, ring=4)
        paint(loop, lambda p, nrm: WIRE)
        obs.append(loop)
        wrap = lathe_y([(c.x, y - 0.007, c.z), (c.x, y + 0.007, c.z)], lambda t, r=r: r + 0.0008, 8, "wrap",
                       ridge=lambda t, a: 0.0003 * math.cos(t * 40.0))
        paint(wrap, lambda p, nrm: scale(THREAD, 0.9 + 0.1 * nrm.z))
        obs.append(wrap)
    # the winder under the grip: two pegs through a little board, the spare line wound between them
    for y in (0.085, 0.205):
        c, r = at(y)
        peg = cord([(c.x, y, c.z - r + 0.001), (c.x, y, c.z - r - 0.026)], 0.0032)
        paint(peg, lambda p, nrm: scale(PEG, 0.9 + 0.1 * nrm.z))
        obs.append(peg)
        bind = lathe_y([(c.x, y - 0.006, c.z), (c.x, y + 0.006, c.z)], lambda t, r=r: r + 0.0007, 8, "bind")
        paint(bind, lambda p, nrm: THREAD)
        obs.append(bind)
    c0, r0 = at(0.085)
    for k in range(7):
        z = c0.z - r0 - 0.006 - k * 0.0028
        dx = 0.0034 * (1 if k % 2 else -1)
        line = cord([(c0.x + dx, 0.081, z), (c0.x + dx * 0.6, 0.145, z - 0.0006), (c0.x + dx, 0.209, z)], 0.0009)
        paint(line, lambda p, nrm: LINE)
        obs.append(line)
    return join(obs, "rod", angle=50.0)


def float_():
    """The float: a cork body (red above the waterline, pale below) with a quill through it."""
    obs = []
    prof = [(-0.040, 0.0), (-0.034, 0.0045), (-0.024, 0.0105), (-0.010, 0.0150), (0.0, 0.0160), (0.010, 0.0148),
            (0.020, 0.0118), (0.028, 0.0070), (0.033, 0.0030)]
    bm = bmesh.new()
    segs = 14
    rows = []
    for z, r in prof:
        rows.append([bm.verts.new((r * math.cos(k / segs * math.tau), r * math.sin(k / segs * math.tau), z))
                     for k in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    body = obj_from_bm(bm, "cork")

    def colour(p, nrm):
        if p.z > 0.0015:
            c = (0.84, 0.14, 0.10)
            if 0.017 < p.z < 0.021:
                c = (0.90, 0.88, 0.82)                      # a white ring
            return c
        return scale((0.88, 0.84, 0.72), 0.9 + 0.1 * noise.noise(p * 500.0))

    paint(body, colour)
    obs.append(body)
    quill = cord([(0.0, 0.0, -0.046), (0.0, 0.0, 0.076)], 0.0022)
    paint(quill, lambda p, nrm: (0.86, 0.14, 0.10) if p.z > 0.060 else (0.90, 0.86, 0.74))
    obs.append(quill)
    return join(obs, "float", angle=50.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    kit.clear()
    ob = rod()
    if folder:
        shoot(folder, ob, "rod", (("grip", (0.22, 0.05, 0.10), (0.0, 0.06, 0.0)),
                                  ("tip", (0.16, L - 0.30, 0.08), (0.0, L - 0.25, 0.0)),
                                  ("whole", (0.9, L * 0.5, 0.45), (0.0, L * 0.5, 0.0))), size=(600, 300))
    export(ob, "rod")
    kit.clear()
    ob = float_()
    if folder:
        shoot(folder, ob, "float", (("side", (0.16, -0.20, 0.06), (0.0, 0.0, 0.01)),), size=(300, 300))
    export(ob, "float")


if __name__ == "__main__":
    main()
