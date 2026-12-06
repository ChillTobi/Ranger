"""Build Bjorn's battle axe in Blender and export it to models/battleaxe.glb (pip install bpy). The user's
wish, 2026-12-06.

    python tools/models/battleaxe.py
    python tools/models/battleaxe.py --preview DIR

A big axe of the north for both hands: a long haft of ash, a metre long, wrapped in leather where the hands
go and shod with iron at its foot; a broad bearded head, forged dark, its long curved edge honed bright, its
beard reaching far down the haft, a short square poll behind, and two iron langets riveted down the haft
under it.

In the frame of the game's other axes (tools/models/axe.py): the haft along +Y, the hand at Y 0 (the grip
near its foot), the edge to -Z."""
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

FOOT, TOP = -0.22, 0.725
R = 0.0175                      # the haft's radius
# the head's outline in (Y, Z): from the beard's root under the eye, down and round the edge, up to the toe,
# back to the eye, over the poll
HEAD = ([(0.585, -0.020), (0.555, -0.050), (0.515, -0.095), (0.470, -0.150), (0.440, -0.195)] +
        [(0.440 + 0.380 * t, -0.215 - 0.035 * math.sin(math.pi * t) - 0.005 * t) for t in [i / 12 for i in range(13)]] +
        [(0.805, -0.170), (0.775, -0.110), (0.735, -0.060), (0.705, -0.025), (0.705, 0.028), (0.690, 0.042),
         (0.690, 0.070), (0.600, 0.070), (0.600, 0.042), (0.585, 0.028)])
EDGE = -0.200                   # below this (Z) the edge's bright bevel


def half(z):
    """Half the head's thickness at a height z (thick at the eye, thin at the edge)."""
    if z > -0.03:
        return 0.021
    t = min(1.0, max(0.0, (-0.03 - z) / 0.21))
    return 0.021 * (1.0 - t) + 0.0012 * t - 0.004 * math.sin(math.pi * t) * (1.0 - t)


def head():
    bm = bmesh.new()
    rows = []
    for side in (-1.0, 1.0):
        rows.append([bm.verts.new((side * half(z), y, z)) for y, z in HEAD])
    n = len(HEAD)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((rows[0][i], rows[0][j], rows[1][j], rows[1][i]))
    a = bm.faces.new(list(reversed(rows[0])))
    b = bm.faces.new(rows[1])
    bmesh.ops.triangulate(bm, faces=[a, b], quad_method="BEAUTY", ngon_method="EAR_CLIP")
    for _ in range(3):                  # (vertices enough inside its faces to carry the colours: the bright edge)
        bmesh.ops.subdivide_edges(bm, edges=[e for e in bm.edges if e.calc_length() > 0.02], cuts=1, use_grid_fill=True)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(bm, "head")

    def col(p, nrm):
        n1, n2 = noise(p, 160.0, 2.7), noise(p, 600.0, 5.3)
        base = 0.24 + 0.10 * n1
        c = (base * (0.97 + 0.18 * n2), base * (0.97 + 0.08 * n2), base * (1.0 - 0.05 * n2))
        if p.z < EDGE:
            c = (0.70, 0.71, 0.72)
        elif p.z < EDGE + 0.012:
            k = (EDGE + 0.012 - p.z) / 0.012
            c = tuple(x + (y - x) * k for x, y in zip(c, (0.56, 0.57, 0.58)))
        return c
    paint(ob, col)
    return ob


def cylinder(y0, y1, r0, r1, segs=16, name="cyl"):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r0, radius2=r1, depth=y1 - y0)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0.0, 0.0, 0.0), matrix=__import__("mathutils").Matrix.Rotation(-math.pi / 2, 3, "X"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, (y0 + y1) * 0.5, 0.0))
    return obj_from_bm(bm, name)


def haft():
    obs = []
    h = cylinder(FOOT, TOP, R * 1.05, R * 0.92, 16, "haft")

    def ash(p, n):
        grain = 0.5 + 0.5 * math.sin(p.y * 420.0 + 10.0 * noise(p, 90.0, 1.1) + p.x * 300.0)
        k = 0.84 + 0.16 * grain + 0.08 * noise(p, 300.0, 3.3)
        return (0.60 * k, 0.45 * k, 0.29 * k)
    paint(h, ash)
    obs.append(h)
    # the leather wraps where the two hands hold it, with a ridge at each end
    for y0, y1 in ((-0.10, 0.12), (0.26, 0.40)):
        w = cylinder(y0, y1, R + 0.003, R + 0.003, 16, "wrap")
        paint(w, lambda p, n: tuple(c * (0.85 + 0.2 * noise(p, 500.0, 8.8)) * (0.8 if int((p.y + 1.0) * 90.0) % 3 == 0 else 1.0)
                                    for c in (0.30, 0.19, 0.11)))
        obs.append(w)
    # the iron shoe at the foot, and the langets down from the head
    shoe = cylinder(FOOT - 0.012, FOOT + 0.05, R + 0.0035, R + 0.0025, 16, "shoe")
    paint(shoe, lambda p, n: (0.26, 0.26, 0.27))
    obs.append(shoe)
    for s in (-1.0, 1.0):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, verts=bm.verts, vec=(0.004, 0.16, 0.012))
        bmesh.ops.translate(bm, verts=bm.verts, vec=(s * (R + 0.001), 0.52, 0.0))
        lg = obj_from_bm(bm, "langet")
        paint(lg, lambda p, n: (0.25, 0.25, 0.26) if abs(p.y - 0.47) > 0.006 and abs(p.y - 0.56) > 0.006 else (0.40, 0.40, 0.41))
        obs.append(lg)
    return obs


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = join([head()] + haft(), "battleaxe", angle=40.0)
    from previews import export, shoot
    if "--preview" in args:
        shoot(args[args.index("--preview") + 1], ob, "battleaxe", (("side", (1.6, 0.30, 0.10), (0.0, 0.30, -0.05)),),
              size=(500, 500))
    export(ob, "battleaxe")


if __name__ == "__main__":
    main()
