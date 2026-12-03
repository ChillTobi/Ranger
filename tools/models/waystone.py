"""Build the waystone in Blender and export it (pip install bpy):

    python tools/models/waystone.py
    python tools/models/waystone.py --preview DIR

    models/waystone.glb   a slender standing stone, a little over a metre high, leaning a touch: grey with
                          lichen on its weather side, a band of red paint round it, and a few small stones
                          piled at its foot

In the game's frame (waypoints.py): standing on Z, its foot at the origin (sunk a little below it)."""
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
from powder import join, lump, obj_from_bm, paint  # noqa: E402

STONE = (0.50, 0.49, 0.46)
LICHEN = (0.55, 0.58, 0.40)
RED = (0.62, 0.09, 0.06)
H = 1.05


def pillar(seed=3):
    """The stone: a rounded slab that narrows towards a blunt, slanting top, its faces knocked about."""
    rnd = random.Random(seed)
    off = Vector((rnd.uniform(-40, 40), rnd.uniform(-40, 40), 0.0))
    bm = bmesh.new()
    rows, segs = 22, 20
    grid = []
    for i in range(rows + 1):
        t = i / rows
        z = -0.15 + (H + 0.15) * t
        w = 0.15 * (1.0 - 0.30 * t)                  # half width
        d = 0.10 * (1.0 - 0.25 * t)                  # half depth
        lean = 0.05 * t * t
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            # a squared-off ellipse: a dressed stone, worn round at the edges
            c, s = math.cos(a), math.sin(a)
            x = w * math.copysign(abs(c) ** 0.6, c)
            y = d * math.copysign(abs(s) ** 0.6, s)
            p = Vector((x, y, z))
            bump = 1.0 + 0.10 * noise.fractal(p * 6.0 + off, 0.7, 2.0, 3)
            row.append(bm.verts.new((x * bump + lean, y * bump, z)))
        grid.append(row)
    for a, b in zip(grid[:-1], grid[1:]):
        for k in range(segs):
            k1 = (k + 1) % segs
            bm.faces.new((a[k], a[k1], b[k1], b[k]))
    # the top: rounded, slanting down to one side
    top = grid[-1]
    cx = sum(v.co.x for v in top) / segs
    for v in top:
        v.co.z -= 0.07 * (v.co.x - cx) / 0.10
    tip = bm.verts.new((cx, 0.0, H + 0.025))
    for k in range(segs):
        bm.faces.new((top[k], top[(k + 1) % segs], tip))
    foot = bm.verts.new((0.0, 0.0, -0.15))
    for k in range(segs):
        bm.faces.new((grid[0][(k + 1) % segs], grid[0][k], foot))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(bm, "stone")

    def colour(p, n):
        c = scale(STONE, 0.84 + 0.22 * noise.noise(p * 9.0 + off))
        if noise.noise(p * 14.0 - off) > 0.25 and n.y > -0.2:         # lichen on the weather side
            c = mix(c, LICHEN, 0.55)
        if 0.66 < p.z - 0.02 * noise.noise(p * 20.0) < 0.76:          # the red band, painted by hand
            c = scale(RED, 0.9 + 0.15 * noise.noise(p * 30.0 + off))
        if p.z < 0.05:
            c = scale(c, 0.75)                                        # earth-stained foot
        return c

    paint(ob, colour)
    return ob


def waystone(seed=3):
    rnd = random.Random(seed)
    obs = [pillar(seed)]
    # a few small stones piled at the foot
    for k in range(6):
        a = k / 6 * math.tau + rnd.uniform(-0.3, 0.3)
        r = rnd.uniform(0.17, 0.24)
        s = rnd.uniform(0.045, 0.075)
        st = lump(seed * 10 + k, (s * 1.2, s, s * 0.7), (math.cos(a) * r, math.sin(a) * r, -0.03), 0.25)
        tone = rnd.uniform(0.75, 1.0)
        paint(st, lambda p, n, tone=tone: scale(STONE, tone * (0.85 + 0.15 * noise.noise(p * 25.0))))
        obs.append(st)
    return join(obs, "waystone", angle=35.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    kit.clear()
    ob = waystone()
    if folder:
        shoot(folder, ob, "waystone", (("side", (1.4, -1.9, 1.0), (0.0, 0.0, 0.5)),
                                       ("back", (-1.6, 1.6, 0.9), (0.0, 0.0, 0.5))), size=(400, 400))
    export(ob, "waystone")


if __name__ == "__main__":
    main()
