"""Build the fireworks rocket in Blender and export it (pip install bpy):

    python tools/models/rocket.py
    python tools/models/rocket.py --preview DIR

    models/rocket.glb   a fireworks rocket (the user's wish, 2026-12-06): a tube of pasted paper, red, with
                        a band of gold paper at each end and the seam of the wrapping showing, about 4 cm
                        across and 24 cm long; on top a cone of pale paper (the head, where the stars are);
                        bound with twine to a long, thin guide stick of split wood beside it, which goes into
                        the ground; out of the clay plug at its foot the fuse, a twist of black cord. It stands
                        upright, the foot of the stick at the origin; the end of the fuse at FUSE_TIP, the
                        foot of the tube (where the fire comes out) at NOZZLE.

Its colours are in the vertices (the game draws it with a plain white picture)."""
import math
import os
import sys

import bpy  # noqa: F401
import bmesh
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import scale  # noqa: E402
from powder import cord, join, obj_from_bm, paint, torus  # noqa: E402

TUBE_R = 0.020
TUBE = (0.50, 0.74)                 # from, to (height)
CAP = 0.075                         # how high the head stands on the tube
STICK = (0.0285, 0.0, 0.0, 0.66)    # x, y, from, to
FUSE_TIP = (0.006, 0.0, 0.455)
NOZZLE = (0.0, 0.0, TUBE[0])

PAPER = (0.70, 0.10, 0.08)
GOLD = (0.86, 0.66, 0.22)
HEAD = (0.88, 0.84, 0.72)
WOOD = (0.62, 0.48, 0.30)
TWINE = (0.70, 0.60, 0.42)
CLAY = (0.48, 0.40, 0.33)
FUSE = (0.10, 0.09, 0.08)


def cylinder(r, z0, z1, segs=24, at=(0.0, 0.0), rx=1.0, ry=1.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=z1 - z0)
    for v in bm.verts:
        v.co = Vector((v.co.x * rx + at[0], v.co.y * ry + at[1], v.co.z + (z0 + z1) * 0.5))
    return obj_from_bm(bm, "cyl")


def cone(r, z0, z1, segs=24):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=0.0015, depth=z1 - z0)
    for v in bm.verts:
        v.co.z += (z0 + z1) * 0.5
    return obj_from_bm(bm, "cone")


def rocket():
    obs = []
    z0, z1 = TUBE
    off = Vector((5.0, 2.0, 9.0))

    # the tube: red paper (its colours are per vertex, and a plain cylinder has vertices only at its two
    # ends: so the gold bands at the ends, and the seam of the wrapping, are pieces of their own)
    tube = cylinder(TUBE_R, z0 + 0.018, z1 - 0.018, 28)
    paint(tube, lambda p, n: scale(PAPER, 0.9 + 0.1 * noise.noise(Vector((p.x * 80.0, p.y * 80.0, p.z * 10.0)) + off)))
    obs.append(tube)
    for a, b in ((z0, z0 + 0.018), (z1 - 0.018, z1)):
        band = cylinder(TUBE_R + 0.0006, a, b, 28)
        paint(band, lambda p, n: scale(GOLD, 0.9 + 0.12 * noise.noise(p * 300.0)) if p.z > z0 + 0.002
              else scale(GOLD, 0.4))                    # sooty where the fire comes out
        obs.append(band)
    a = 2.2
    seam = cylinder(0.0012, z0 + 0.018, z1 - 0.018, 4, at=(math.cos(a) * TUBE_R, math.sin(a) * TUBE_R), rx=0.6)
    paint(seam, lambda p, n: scale(PAPER, 0.72))
    obs.append(seam)
    # the head: a cone of pale paper, pasted down over the top of the tube, a gold rim at its foot
    head = cone(TUBE_R + 0.0025, z1 - 0.004, z1 + CAP, 28)
    paint(head, lambda p, n: scale(HEAD, 0.9 + 0.1 * noise.noise(p * 160.0)))
    obs.append(head)
    rim = cylinder(TUBE_R + 0.003, z1 - 0.004, z1 + 0.004, 28)
    paint(rim, lambda p, n: scale(GOLD, 0.95))
    obs.append(rim)
    # the clay plug at its foot, and the fuse out of it: a twist of black cord, bending a little
    plug = cylinder(TUBE_R * 0.82, z0 - 0.006, z0 + 0.002, 20)
    paint(plug, lambda p, n: scale(CLAY, 0.85 + 0.15 * noise.noise(p * 200.0)))
    obs.append(plug)
    fz = z0 - 0.004
    fuse = cord([(0.0, 0.0, fz), (0.0015, 0.0, fz - 0.016), (0.004, 0.0, fz - 0.03), FUSE_TIP], 0.0018, 6)
    paint(fuse, lambda p, n: scale(FUSE, 0.8 + 0.4 * (0.5 + 0.5 * math.sin(p.z * 900.0))))
    obs.append(fuse)

    # the guide stick: split wood, a little flattened, its foot cut to a point to go into the ground
    sx, sy, s0, s1 = STICK
    shaft = cylinder(0.0055, s0 + 0.04, s1, 6, at=(sx, sy), ry=0.75)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0006, radius2=0.0055, depth=0.04)
    for v in bm.verts:
        v.co = Vector((v.co.x + sx, v.co.y * 0.75 + sy, v.co.z + s0 + 0.02))
    point = obj_from_bm(bm, "point")
    stick = join([shaft, point], "stick", smooth=False)
    def wood(p, n):
        g = noise.noise(Vector((p.x * 400.0, p.y * 400.0, p.z * 8.0)) + off)
        c = scale(WOOD, 0.86 + 0.2 * g)
        if p.z < 0.14:
            c = scale(c, 0.72)                          # earthy from the ground it was stuck in before
        return c

    paint(stick, wood)
    obs.append(stick)
    # twine: three turns round tube and stick together, at the foot and the top of the tube
    for z in (z0 + 0.03, z1 - 0.035):
        for k in range(3):
            loop = torus(1.0, 0.11, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), segs=24, ring=5)
            for v in loop.data.vertices:
                x, y, vz = v.co.x, v.co.y, v.co.z
                v.co = Vector((x * (TUBE_R + 0.009) * 1.04 + 0.0045, y * (TUBE_R + 0.0012), vz * 0.027 + z + k * 0.0034))
            paint(loop, lambda p, n: scale(TWINE, 0.85 + 0.2 * noise.noise(p * 500.0)))
            obs.append(loop)
    return join(obs, "rocket", smooth=True, angle=35.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    kit.clear()
    ob = rocket()
    if folder:
        shoot(folder, ob, "rocket", (("side", (0.55, -0.75, 0.62), (0.0, 0.0, 0.45)),
                                     ("near", (0.16, -0.22, 0.62), (0.0, 0.0, 0.58))), size=(500, 600))
    export(ob, "rocket")


if __name__ == "__main__":
    main()
