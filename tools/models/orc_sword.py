"""Build the orc brute's sword in Blender and export it to models/orc_sword.glb (pip install bpy). The user's
wish, 2026-12-06: "a sword with edges", read as a jagged blade.

    python tools/models/orc_sword.py
    python tools/models/orc_sword.py --preview DIR

A heavy, crude blade of the orcs: broad, widening a little towards its end like a cleaver, with a clipped
point; both edges cut into ragged hooked teeth that lean back towards the hilt, no two alike; the iron
forged dark and pitted with rust, the teeth and the edge between them ground bright. A thick iron bar for a
guard with its ends bent forward into spikes, a grip wrapped in black leather with iron bands, and a spiked
iron knob for a pommel.

In the frame of Rayna's sword (tools/models/sword.py): held like the axe, the grip at the origin, the blade
along +Y; its flat faces look along X, its edges to +Z and -Z."""
import math
import os
import sys

import bpy  # noqa: F401  (bmesh comes with it)
import bmesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from axe import noise  # noqa: E402
from powder import join, obj_from_bm, paint  # noqa: E402

B0, B1 = 0.090, 0.900           # the blade: from the guard to the point (Y)


def width(t):
    """Half the blade's width without its teeth, t from the guard (0) to the point (1)."""
    return 0.036 + 0.014 * t ** 1.6


def hash1(i, s):
    v = math.sin(i * 12.9898 + s * 78.233) * 43758.5453
    return v - math.floor(v)


def outline():
    """The blade's outline in (Y, Z): up the top edge with its teeth to the clipped point, back down the
    lower edge with its teeth. Returns the points and, for each, how far it stands out past the plain edge."""
    top, low = [], []
    for side, pts, seed in ((1.0, top, 1.0), (-1.0, low, 2.0)):
        y = B0 + 0.035
        pts.append((B0, side * width(0.0), 0.0))
        i = 0
        while y < B1 - 0.13:
            pitch = 0.040 + 0.022 * hash1(i, seed)
            depth = 0.010 + 0.012 * hash1(i, seed + 5.0) * min(1.0, (y - B0) / 0.25)
            t0 = (y - B0) / (B1 - B0)
            # the notch at the foot of a tooth, its hooked tip leaning back to the hilt, then its long back
            pts.append((y, side * (width(t0) - 0.004), 0.0))
            yt = y + pitch * 0.25
            pts.append((yt, side * (width((yt - B0) / (B1 - B0)) + depth), depth))
            yb = y + pitch * 0.55
            pts.append((yb, side * (width((yb - B0) / (B1 - B0)) + depth * 0.35), depth * 0.35))
            y += pitch
            i += 1
        t = (B1 - 0.10 - B0) / (B1 - B0)
        pts.append((B1 - 0.10, side * width(t), 0.0))
    # the clipped point: the top edge falls in a straight line to the point, the lower edge curves up to it
    tip = (B1, 0.012, 0.0)
    pts = top + [(B1 - 0.035, width(1.0) * 0.75, 0.0), tip]
    lowc = [(B1 - 0.02, -0.010, 0.0), (B1 - 0.05, -0.034, 0.0)]
    return pts + lowc + list(reversed(low))


def half(y, z):
    """Half the blade's thickness at a point: thick along its spine, thin at its edges and teeth."""
    t = min(1.0, max(0.0, (y - B0) / (B1 - B0)))
    u = min(1.0, abs(z) / width(t))
    th = 0.0060 * (1.0 - 0.3 * t)
    return max(0.0008, th * (1.0 - u ** 1.5) + 0.0008)


def blade():
    pts = outline()
    bm = bmesh.new()
    rows = []
    for side in (-1.0, 1.0):
        rows.append([bm.verts.new((side * half(y, z), y, z)) for y, z, _d in pts])
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
    # the flats: the outline cut into triangles in its own plane (Blender's own cut of the toothed n-gon
    # overlaps itself and fills the notches)
    from mathutils.geometry import tessellate_polygon
    for tri in tessellate_polygon([[(y, z, 0.0) for y, z, _d in pts]]):
        for side, row in ((-1.0, rows[0]), (1.0, rows[1])):
            vs = [row[k] for k in tri]
            ny = (vs[1].co.y - vs[0].co.y) * (vs[2].co.z - vs[0].co.z) - (vs[1].co.z - vs[0].co.z) * (vs[2].co.y - vs[0].co.y)
            if ny * side < 0.0:                         # (its face outward: +X on the +X side)
                vs.reverse()
            bm.faces.new(vs)
    for _ in range(3):                  # (vertices inside the faces: for the thickness and for the colours)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.018], cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    for v in bm.verts:                  # (the faces swell to the spine)
        if abs(v.co.x) > 1e-6:
            v.co.x = math.copysign(half(v.co.y, v.co.z), v.co.x)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    for f in bm.faces:                  # (the faces of the flats outward: recalc_face_normals misses some)
        c = f.calc_center_median()
        if abs(f.normal.x) > 0.3 and abs(c.x) > 1e-5 and f.normal.x * c.x < 0.0:
            f.normal_flip()
    ob = obj_from_bm(bm, "blade")

    def col(p, nrm):
        n1, n2 = noise(p, 140.0, 2.1), noise(p, 520.0, 4.7)
        t = min(1.0, max(0.0, (p.y - B0) / (B1 - B0)))
        base = 0.17 + 0.06 * n1
        c = (base, base * 0.98, base * 1.02)
        rust = noise(p, 60.0, 9.3)
        if rust > 0.62:                                     # (pitted with rust in patches)
            k = min(1.0, (rust - 0.62) / 0.2)
            c = tuple(x * (1.0 - k) + y * k for x, y in zip(c, (0.30, 0.17, 0.09)))
        edge = abs(p.z) - (width(t) - 0.0045)
        if edge > 0.0:                                      # the edges and teeth ground bright
            k = min(1.0, edge / 0.003)
            bright = 0.50 + 0.08 * n2
            c = tuple(x * (1.0 - k) + bright * k for x in c)
        return c
    paint(ob, col)
    return ob


def box(size, at, name):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, verts=bm.verts, vec=size)
    bmesh.ops.translate(bm, verts=bm.verts, vec=at)
    return obj_from_bm(bm, name)


def cylinder(y0, y1, r0, r1, segs=14, name="cyl"):
    import mathutils
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=y1 - y0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0.0, 0.0, 0.0), matrix=mathutils.Matrix.Rotation(-math.pi / 2, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, (y0 + y1) * 0.5, 0.0))
    return obj_from_bm(bm, name)


def cone_z(z0, z1, r, y, name):
    """A spike along Z (out of a guard's end), from z0 (its root, radius r) to z1 (its point), bent to +Y."""
    import mathutils
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=8, radius1=r, radius2=0.0015, depth=abs(z1 - z0))
    if z1 < z0:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0.0, 0.0, 0.0), matrix=mathutils.Matrix.Rotation(math.pi, 3, "X"))
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0.0, 0.0, 0.0),
                     matrix=mathutils.Matrix.Rotation(-0.55 * math.copysign(1.0, z1 - z0), 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, y, (z0 + z1) * 0.5))
    return obj_from_bm(bm, name)


def hilt():
    iron = lambda p, n: tuple(c * (0.85 + 0.25 * noise(p, 300.0, 6.1)) for c in (0.24, 0.24, 0.25))   # noqa: E731
    obs = []
    g = box((0.034, 0.030, 0.150), (0.0, 0.074, 0.0), "guard")
    paint(g, iron)
    obs.append(g)
    for s in (-1.0, 1.0):                                   # its ends bent forward into spikes
        sp = cone_z(s * 0.070, s * 0.125, 0.016, 0.092, "spike")
        paint(sp, iron)
        obs.append(sp)
    gr = cylinder(-0.125, 0.060, 0.0175, 0.0165, 14, "grip")
    paint(gr, lambda p, n: tuple(c * (0.85 + 0.2 * noise(p, 500.0, 8.8)) * (0.7 if int((p.y + 1.0) * 70.0) % 3 == 0 else 1.0)
                                 for c in (0.10, 0.08, 0.07)))
    obs.append(gr)
    for y in (-0.120, -0.030, 0.052):
        band = cylinder(y - 0.006, y + 0.006, 0.0200, 0.0200, 14, "band")
        paint(band, iron)
        obs.append(band)
    pm = cylinder(-0.160, -0.122, 0.010, 0.028, 8, "pommel")
    paint(pm, iron)
    obs.append(pm)
    knob = cylinder(-0.195, -0.160, 0.0015, 0.010, 8, "knob")
    paint(knob, iron)
    obs.append(knob)
    return obs


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = join([blade()] + hilt(), "orc_sword", angle=40.0)
    from previews import export, shoot
    if "--preview" in args:
        shoot(args[args.index("--preview") + 1], ob, "orc_sword", (("side", (1.6, 0.36, 0.0), (0.0, 0.36, 0.0)),),
              size=(600, 400))
    export(ob, "orc_sword")


if __name__ == "__main__":
    main()
