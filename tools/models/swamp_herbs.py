"""Build the swamp's herbs that Selene asks for, and what is made of them, in Blender and export them
(pip install bpy):

    python tools/models/swamp_herbs.py [--preview DIR]

    models/bog_myrtle_plant.glb  a low bush of bog myrtle on a hummock, about 45 cm high: thin red-brown
                                 twigs, small grey-green leaves, the tips of the twigs with orange-brown
                                 catkins. The origin at its foot.
    models/bog_myrtle.glb        a sprig of it cut off, 17 cm along X, lying on the ground: a twig with
                                 its leaves and two catkins.
    models/sundew_plant.glb      a cushion of bog moss (green, with a flush of red) on the wet mud, 26 cm
                                 across, with three little sundews on it: rosettes of round red leaves on
                                 long stalks, red hairs about their rims each with its drop of glistening dew,
                                 and on the biggest a thin stalk with a white flower. The origin at its foot.
    models/sundew.glb            two sundews pulled up with a pinch of moss, 6 cm across.
    models/fen_fire.glb          a green glass bottle (as tools/models/bottles.py) stopped with a cork and wax,
                                 with the fen fire caught in it: the glass lit pale blue-green from within,
                                 near white at its belly, with brighter swirls.
                                 26 cm high, standing at the origin.
    models/bog_salve.glb         a small clay pot of grey-green salve, a sprig of bog myrtle laid on it, a
                                 linen cover folded back and tied with a cord. 6 cm high.

The game's axes and size: metres, Z up. The colours are in the vertices."""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from bottles import BOTTLE  # noqa: E402
from knife import noise  # noqa: E402
from smithy import _mesh, export, finish, paint  # noqa: E402
from witch_hut import ell, lathe, leaf, mono, rod  # noqa: E402

TWIG = (0.42, 0.20, 0.13)
MYRTLE = (0.36, 0.44, 0.30)                 # grey-green leaves
CATKIN = (0.66, 0.38, 0.16)
MOSS = (0.44, 0.56, 0.20)
SUNDEW = (0.70, 0.12, 0.10)
CORK = (0.66, 0.50, 0.32)
WAX = (0.30, 0.42, 0.40)
CLAY = (0.58, 0.40, 0.27)


def _leaves(fn):
    """Leaves of the colour fn(p) gives, a little mottled."""
    def paint_leaf(p, n):
        return [c * (0.82 + 0.3 * noise(p, 60.0, 3.0)) for c in fn(p)]
    return paint_leaf


# ====================================================================== bog myrtle
def _twig(obs, bm, rnd, base, d, length, r, depth, catkins=True, leaf_size=1.0):
    """A twig from base along d, with leaves along it and side twigs; catkins at its tip."""
    d = Vector(d).normalized()
    n = 4
    pts = [Vector(base)]
    for i in range(n):
        bend = Vector((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 0.12))
        d = (d + bend).normalized()
        pts.append(pts[-1] + d * length / n)
    obs.append(rod("twig", pts, [r, r * 0.8, r * 0.6, r * 0.45, r * 0.3], 5, mono(TWIG, 0.15, 80.0)))
    for i in range(1, n + 1):
        p = pts[i]
        along = (pts[i] - pts[i - 1]).normalized()
        for k in range(4 if leaf_size > 1.0 else 3):
            a = rnd.uniform(0, math.tau)
            side = along.orthogonal().normalized()
            side = (side * math.cos(a) + along.cross(side) * math.sin(a)).normalized()
            dl = (side * 0.8 + along * 0.6 + Vector((0, 0, 0.25))).normalized()
            q = p - along * rnd.uniform(0.0, length / n * 0.8)
            leaf(bm, q, dl, dl.cross(Vector((0, 0, 1))).normalized() if abs(dl.z) < 0.95 else side,
                 rnd.uniform(0.028, 0.040) * leaf_size, rnd.uniform(0.007, 0.010) * leaf_size, 0.0015)
    if catkins:
        tip = pts[-1]
        for k in range(rnd.randint(1, 3)):
            off = Vector((rnd.uniform(-0.012, 0.012), rnd.uniform(-0.012, 0.012), 0.0))
            obs.append(rod("catkin", [tip + off, tip + off + d * 0.022 + Vector((0, 0, 0.008))], [0.0045, 0.003], 6,
                           mono(CATKIN, 0.2, 200.0)))
    if depth > 0:
        for k in range(2):
            p = pts[rnd.randint(2, n - 1)]
            a = rnd.uniform(0, math.tau)
            sd = (d + Vector((math.cos(a), math.sin(a), 0.2)) * 0.9).normalized()
            _twig(obs, bm, rnd, p, sd, length * 0.5, r * 0.5, depth - 1, catkins, leaf_size)


def bog_myrtle_plant():
    rnd = random.Random(21)
    obs = [ell("hummock", (0.0, 0.0, -0.03), (0.24, 0.22, 0.08), mono((0.24, 0.22, 0.13), 0.2, 14.0), 12, 6)]
    bm = bmesh.new()
    for k in range(11):
        a = k * math.tau / 11 + rnd.uniform(-0.3, 0.3)
        lean = rnd.uniform(0.45, 0.9)
        base = (math.cos(a) * 0.05, math.sin(a) * 0.05, 0.0)
        _twig(obs, bm, rnd, base, (math.cos(a) * lean, math.sin(a) * lean, 1.0), rnd.uniform(0.28, 0.40), 0.006, 1,
              leaf_size=1.35)
    leaves = _mesh(bm, "myrtle_leaves")
    paint(leaves, _leaves(lambda p: MYRTLE if noise(p, 9.0, 5.0) < 0.62 else (0.46, 0.46, 0.28)))
    obs.append(leaves)
    return finish(obs, "bog_myrtle_plant")


def bog_myrtle():
    rnd = random.Random(8)
    obs = []
    bm = bmesh.new()
    _twig(obs, bm, rnd, (-0.085, 0.0, 0.006), (1.0, 0.0, 0.02), 0.17, 0.0035, 1)
    leaves = _mesh(bm, "myrtle_leaves")
    paint(leaves, _leaves(lambda p: MYRTLE))
    obs.append(leaves)
    ob = finish(obs, "bog_myrtle")
    # (lying on the ground: everything pressed down to a few centimetres)
    for v in ob.data.vertices:
        v.co.z = 0.004 + max(0.0, v.co.z) * 0.35
    return ob


# ====================================================================== the sundew
def _sundew(obs, rnd, c, size, flower):
    """One rosette at c: round red leaves on their stalks, the rim of each with red hairs and dew drops."""
    c = Vector(c)
    n = rnd.randint(7, 9)
    red = mono(SUNDEW, 0.15, 120.0)
    for k in range(n):
        a = k * math.tau / n + rnd.uniform(-0.2, 0.2)
        d = Vector((math.cos(a), math.sin(a), 0.0))
        stalk = size * rnd.uniform(0.75, 1.0)
        tip = c + d * stalk + Vector((0, 0, size * 0.25))
        obs.append(rod("stalk", [c, c + d * stalk * 0.5 + Vector((0, 0, size * 0.18)), tip], [0.0012, 0.001, 0.0009], 4,
                       mono((0.62, 0.42, 0.22), 0.1)))
        pad = size * 0.32
        mid = tip + d * pad * 0.9
        obs.append(ell("pad", mid, (pad, pad * 0.9, pad * 0.25), red, 8, 4))
        for h in range(9):                          # the hairs, and a drop of dew on each
            b = a + (h - 4) * 0.42
            e = Vector((math.cos(b), math.sin(b), 0.0))
            root = mid + e * pad * 0.8
            top = root + e * pad * 0.7 + Vector((0, 0, pad * 0.9))
            obs.append(rod("hair", [root, top], [0.0005, 0.0004], 3, mono((0.82, 0.16, 0.12), 0.1), cap=False))
            obs.append(ell("dew", top, (0.0007, 0.0007, 0.0007), mono((0.95, 0.80, 0.74), 0.04), 5, 3))
    if flower:
        top = c + Vector((0.006, 0.004, size * 3.4))
        obs.append(rod("scape", [c, c + Vector((0.004, 0.0, size * 1.8)), top], [0.0012, 0.0010, 0.0008], 4,
                       mono((0.58, 0.30, 0.20), 0.1)))
        for k in range(5):
            a = k * math.tau / 5
            p = top + Vector((math.cos(a) * 0.003, math.sin(a) * 0.003, 0.0015))
            obs.append(ell("petal", p, (0.0035, 0.0028, 0.0008), mono((0.95, 0.94, 0.90), 0.03), 6, 3))
        obs.append(ell("heart", top + Vector((0, 0, 0.002)), (0.0018, 0.0018, 0.0015), mono((0.96, 0.86, 0.40), 0.05), 6, 3))


def _moss(p, n):
    k = 0.8 + 0.35 * noise(p, 70.0, 2.0)
    r = noise(p, 14.0, 6.0)
    c = MOSS if r < 0.55 else (0.62, 0.30, 0.18)            # bog moss, flushed red in places
    return [c[0] * k, c[1] * k, c[2] * k]


def sundew_plant():
    rnd = random.Random(33)
    obs = [ell("moss", (0.0, 0.0, -0.012), (0.13, 0.12, 0.035), _moss, 16, 6)]
    bm = bmesh.new()
    for k in range(160):                                    # the moss's little heads
        a, r = rnd.uniform(0, math.tau), rnd.uniform(0.0, 0.105)
        x, y = math.cos(a) * r, math.sin(a) * r
        z = 0.035 * math.sqrt(max(0.0, 1.0 - (x / 0.13) ** 2 - (y / 0.12) ** 2)) - 0.012
        leaf(bm, (x, y, z - 0.003), (math.cos(a) * 0.3, math.sin(a) * 0.3, 1.0), (-math.sin(a), math.cos(a), 0.0), 0.005,
             0.003, 0.0015)
    heads = _mesh(bm, "moss_heads")
    paint(heads, _moss)
    obs.append(heads)
    for (x, y), s, fl in (((0.02, 0.01), 0.022, True), ((-0.06, -0.03), 0.017, False), ((0.05, -0.06), 0.015, False)):
        z = 0.035 * math.sqrt(max(0.0, 1.0 - (x / 0.13) ** 2 - (y / 0.12) ** 2)) - 0.010
        _sundew(obs, rnd, (x, y, z), s, fl)
    return finish(obs, "sundew_plant")


def sundew():
    rnd = random.Random(4)
    obs = [ell("moss", (0.0, 0.0, 0.005), (0.022, 0.018, 0.008), _moss, 10, 5)]
    for (x, y), s in (((0.008, 0.004), 0.017), ((-0.012, -0.006), 0.014)):
        _sundew(obs, rnd, (x, y, 0.010), s, False)
    for k in range(5):                                      # the fine dark roots
        a = k * 1.3
        obs.append(rod("root", [(0.0, 0.0, 0.004), (math.cos(a) * 0.03, math.sin(a) * 0.03, 0.002)], [0.0008, 0.0005], 3,
                       mono((0.28, 0.20, 0.14), 0.1)))
    return finish(obs, "sundew")


# ====================================================================== the fen fire in a bottle
def fen_fire():
    def glass(p, n):
        # pale glass lit from within: near white at the belly where the light sits, blue-green towards the
        # foot and the shoulder, and swirls of brighter light in it
        k = 0.94 + 0.08 * noise(p, 40.0, 3.0)
        h = 1.0 - min(1.0, abs(p.z - 0.085) / 0.11)
        s = noise(Vector((p.x * 2.0, p.y * 2.0, p.z * 0.6)), 30.0, 7.0)
        h = min(1.0, h + (0.35 if s > 0.62 else 0.0))
        c = (0.18 + 0.66 * h, 0.46 + 0.54 * h, 0.40 + 0.56 * h)
        if p.z > 0.19:
            c = (0.20, 0.40, 0.30)                          # the neck, where the light does not reach
        return [c[0] * k, c[1] * k, c[2] * k]
    prof = []                                       # (the bottle's profile with more rings, for the light)
    for (r0, z0), (r1, z1) in zip(BOTTLE[:-1], BOTTLE[1:]):
        n = max(1, int(abs(z1 - z0) / 0.012))
        prof += [(r0 + (r1 - r0) * i / n, z0 + (z1 - z0) * i / n) for i in range(n)]
    prof.append(BOTTLE[-1])
    obs = [lathe("glass", prof, (0.0, 0.0, 0.0), glass, 24)]
    obs.append(lathe("cork", [(0.0, 0.236), (0.0130, 0.236), (0.0136, 0.262), (0.0124, 0.268), (0.0, 0.269)],
                     (0.0, 0.0, 0.0), mono(CORK, 0.12, 120.0), 14))
    obs.append(lathe("wax", [(0.0, 0.258), (0.0172, 0.258), (0.0180, 0.266), (0.0150, 0.274), (0.0, 0.276)],
                     (0.0, 0.0, 0.0), mono(WAX, 0.15, 90.0), 14))
    # a cord tied round the neck
    obs.append(rod("cord", [(math.cos(a) * 0.0145, math.sin(a) * 0.0145, 0.228) for a in
                            (math.tau * k / 12 for k in range(13))], 0.0018, 5, mono((0.62, 0.52, 0.36), 0.1), cap=False))
    return finish(obs, "fen_fire")


# ====================================================================== the bog myrtle salve
def bog_salve():
    obs = [lathe("pot", [(0.0, 0.0), (0.026, 0.0), (0.032, 0.010), (0.034, 0.034), (0.030, 0.048), (0.031, 0.052),
                         (0.027, 0.054), (0.025, 0.046), (0.0, 0.046)], (0.0, 0.0, 0.0), mono(CLAY, 0.12, 50.0), 18)]

    def salve(p, n):
        k = 0.85 + 0.25 * noise(p, 200.0, 4.0)
        return [0.50 * k, 0.56 * k, 0.40 * k]
    obs.append(ell("salve", (0.0, 0.0, 0.047), (0.025, 0.025, 0.004), salve, 16, 5))
    # the linen cover folded back over one side, and the cord
    obs.append(ell("linen", (-0.030, 0.0, 0.040), (0.014, 0.032, 0.014), mono((0.78, 0.72, 0.58), 0.08, 60.0), 10, 6))
    obs.append(rod("cord", [(math.cos(a) * 0.0315, math.sin(a) * 0.0315, 0.040) for a in
                            (math.tau * k / 16 for k in range(17))], 0.0016, 5, mono((0.62, 0.52, 0.36), 0.1), cap=False))
    # a sprig of bog myrtle laid on top
    rnd = random.Random(6)
    bm = bmesh.new()
    _twig(obs, bm, rnd, (-0.010, -0.016, 0.051), (0.5, 1.0, 0.0), 0.034, 0.0013, 0, catkins=False, leaf_size=0.55)
    leaves = _mesh(bm, "myrtle_leaves")
    paint(leaves, _leaves(lambda p: MYRTLE))
    obs.append(leaves)
    ob = finish(obs, "bog_salve")
    for v in ob.data.vertices:              # (the sprig lies flat on the salve)
        if v.co.z > 0.051 and math.hypot(v.co.x, v.co.y) < 0.05 and v.co.x > -0.02:
            v.co.z = 0.051 + (v.co.z - 0.051) * 0.15
    return ob


# ====================================================================== all of them
def preview(folder, obs):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 420, 320
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.5, 0.55, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(-30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.002
    for ob in obs:
        preview_material(ob)
    views = {"bog_myrtle_plant": ((0, 0, 0.18), (0.75, -0.75, 0.55)), "bog_myrtle": ((0, 0, 0.01), (0.14, -0.16, 0.14)),
             "sundew_plant": ((0, 0, 0.03), (0.22, -0.22, 0.18)), "sundew": ((0, 0, 0.01), (0.06, -0.07, 0.06)),
             "fen_fire": ((0, 0, 0.13), (0.42, -0.55, 0.30)), "bog_salve": ((0, 0, 0.03), (0.11, -0.13, 0.11))}
    for ob in obs:
        for o in obs:
            o.hide_render = o is not ob
        aim, pos = views[ob.name]
        cam.location = pos
        cam.data.lens = 50
        cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "herbs_%s.png" % ob.name)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    obs = []
    for build in (bog_myrtle_plant, bog_myrtle, sundew_plant, sundew, fen_fire, bog_salve):
        ob = build()
        export(ob, ob.name)
        obs.append(ob)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], obs)


if __name__ == "__main__":
    main()
