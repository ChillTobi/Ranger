"""Build the swamp's creatures and plants in Blender and export them (pip install bpy):

    python tools/models/swamp.py [--preview DIR]

    models/frog.glb          a common frog sitting, about 9 cm long: olive brown and green with dark blotches,
                             a dark patch behind the eye, a pale belly, golden eyes; its hind legs folded
                             beside it. The origin under its belly on the ground, its nose towards +Y.
    models/cattails.glb      a clump of reed mace: long arching leaves and a few stems with brown cattails.
    models/cattail_plant.glb one reed mace plant that can be pulled up: a fan of fresh leaves, two stems with
                             their brown maces; the origin at its foot.
    models/cattail_root.glb  what is pulled up: the white, starchy rootstock, 22 cm along X, with its rings, a
                             pale shoot at one end and brown rootlets.
    models/tussock.glb       a tussock of sedge on its hummock: green blades and dead straw among them.
    models/snag.glb          a dead tree, broken off at 2.7 m: silver grey, its bark fallen away in places,
                             two broken branches.
    models/swamp_log.glb     a fallen trunk, 3.2 m long along X, lying half sunk, moss on its top.

The game's axes and size: metres, Z up. The colours are in the vertices."""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from smithy import _mesh, export, finish, paint  # noqa: E402
from witch_hut import ell, leaf, mono, rod  # noqa: E402


# ====================================================================== the frog
def frog():
    obs = []
    rnd = random.Random(3)
    spots = [(rnd.uniform(-0.03, 0.03), rnd.uniform(-0.035, 0.03), rnd.uniform(0.008, 0.014)) for _ in range(9)]

    def skin(p, n):
        k = 0.85 + 0.25 * noise(p, 120.0, 2.0)
        c = [0.36 * k, 0.36 * k, 0.17 * k]                       # olive brown
        g = noise(p, 40.0, 7.0)
        c = [c[0] * (1.0 - 0.3 * g), c[1] * (1.0 + 0.25 * g), c[2]]
        if n.z < -0.3 or p.z < 0.012:                            # the pale belly
            return [0.74, 0.68, 0.50]
        for sx, sy, r in spots:
            if math.hypot(abs(p.x) - abs(sx), p.y - sy) < r:
                return [c[0] * 0.35, c[1] * 0.35, c[2] * 0.30]
        # the dark mask behind the eye
        if 0.026 < p.y < 0.045 and abs(p.x) > 0.012 and p.z > 0.022:
            return [c[0] * 0.40, c[1] * 0.38, c[2] * 0.35]
        return c
    # the body, sitting up at the front, and the head
    obs.append(ell("body", (0.0, -0.004, 0.022), (0.026, 0.042, 0.020), skin, 16, 10,
                   rot=Matrix.Rotation(math.radians(-16.0), 3, "X")))
    obs.append(ell("head", (0.0, 0.036, 0.030), (0.024, 0.024, 0.014), skin, 14, 8,
                   rot=Matrix.Rotation(math.radians(-8.0), 3, "X")))
    obs.append(ell("snout", (0.0, 0.054, 0.026), (0.015, 0.012, 0.009), skin, 12, 6))
    gold = mono((0.70, 0.54, 0.16), 0.1, 200.0)
    for s in (-1.0, 1.0):
        obs.append(ell("eye", (s * 0.014, 0.042, 0.042), (0.009, 0.009, 0.008), gold, 10, 6))
        obs.append(ell("pupil", (s * 0.0185, 0.045, 0.045), (0.004, 0.006, 0.003), mono((0.02, 0.02, 0.02), 0.0), 8, 4))
        # the hind legs folded beside the body: thigh forward, shin back, the long foot forward again
        obs.append(ell("thigh", (s * 0.026, -0.022, 0.014), (0.010, 0.024, 0.011), skin, 10, 6,
                       rot=Matrix.Rotation(math.radians(s * -25.0), 3, "Z")))
        obs.append(ell("shin", (s * 0.033, -0.020, 0.008), (0.007, 0.026, 0.007), skin, 10, 6,
                       rot=Matrix.Rotation(math.radians(s * 20.0), 3, "Z")))
        obs.append(ell("foot", (s * 0.030, 0.004, 0.003), (0.008, 0.022, 0.003), skin, 10, 4,
                       rot=Matrix.Rotation(math.radians(s * -15.0), 3, "Z")))
        # the arms, propping it up at the front
        obs.append(rod("arm", [(s * 0.016, 0.026, 0.020), (s * 0.020, 0.034, 0.002)], [0.0045, 0.0035], 6, skin))
        obs.append(ell("hand", (s * 0.021, 0.038, 0.002), (0.006, 0.007, 0.002), skin, 8, 4))
    return finish(obs, "frog")


def blade(bm, base, a, length, width, lean, droop, n=4):
    """A long leaf from `base`, leaning out towards the angle a and drooping at its end (n pieces)."""
    p = Vector(base)
    side = Vector((-math.sin(a), math.cos(a), 0.0))
    for i in range(n):
        t = (i + 0.5) / n
        d = Vector((math.cos(a) * (lean + droop * t * t), math.sin(a) * (lean + droop * t * t), 1.0 - droop * t * t * 1.4)).normalized()
        L = length / n
        w = width * (1.0 - 0.75 * t)
        leaf(bm, p, d, side, L * 1.25, w, 0.0025)
        p = p + d * L


def cattails():
    rnd = random.Random(5)
    bm = bmesh.new()
    for k in range(22):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(0.0, 0.18)
        blade(bm, (math.cos(a) * r, math.sin(a) * r, -0.05), a, rnd.uniform(1.0, 1.7), 0.018, rnd.uniform(0.05, 0.22),
              rnd.uniform(0.2, 0.9))
    leaves = _mesh(bm, "cattail_leaves")
    paint(leaves, lambda p, n: [c * (0.8 + 0.3 * noise(p, 6.0, 1.0)) for c in
                                ((0.30, 0.40, 0.16) if p.z < 1.2 or noise(p, 3.0, 4.0) > 0.4 else (0.55, 0.50, 0.30))])
    obs = [leaves]
    for k in range(5):
        a = rnd.uniform(0, math.tau)
        x, y = math.cos(a) * rnd.uniform(0.02, 0.12), math.sin(a) * rnd.uniform(0.02, 0.12)
        top = rnd.uniform(1.35, 1.85)
        lean = Vector((rnd.uniform(-0.06, 0.06), rnd.uniform(-0.06, 0.06), 0.0))
        obs.append(rod("stem", [(x, y, -0.05), Vector((x, y, top)) + lean], 0.005, 5, mono((0.36, 0.42, 0.20), 0.1)))
        c = Vector((x, y, top - 0.20)) + lean * 0.9
        obs.append(rod("mace", [c, c + Vector((0, 0, 0.17)) + lean * 0.1], [0.016, 0.017], 8, mono((0.36, 0.22, 0.12), 0.15, 60.0)))
        obs.append(rod("spike", [c + Vector((0, 0, 0.17)), c + Vector((0, 0, 0.28))], [0.004, 0.001], 4, mono((0.50, 0.42, 0.28), 0.1)))
    return finish(obs, "cattails")


def cattail_plant():
    """One plant that stands out from the clumps: bright yellow-green leaves, three thick dark maces, and a
    pale root crown showing at its foot."""
    rnd = random.Random(14)
    bm = bmesh.new()
    for k in range(9):
        a = k * 0.70 + rnd.uniform(-0.2, 0.2)
        blade(bm, (0.0, 0.0, -0.03), a, rnd.uniform(1.0, 1.45), 0.020, rnd.uniform(0.04, 0.12), rnd.uniform(0.15, 0.55))
    leaves = _mesh(bm, "cattail_leaves")
    paint(leaves, lambda p, n: [c * (0.85 + 0.3 * noise(p, 6.0, 2.0)) for c in (0.42, 0.62, 0.18)])
    obs = [leaves]
    for x, y, top in ((0.02, 0.01, 1.70), (-0.02, -0.015, 1.52), (0.0, 0.025, 1.38)):
        obs.append(rod("stem", [(x, y, -0.03), (x * 2.5, y * 2.5, top)], 0.0055, 5, mono((0.36, 0.46, 0.20), 0.1)))
        c = Vector((x * 2.4, y * 2.4, top - 0.22))
        obs.append(rod("mace", [c, c + Vector((0, 0, 0.21))], [0.026, 0.027], 10, mono((0.30, 0.15, 0.07), 0.15, 60.0)))
        obs.append(rod("spike", [c + Vector((0, 0, 0.19)), c + Vector((0, 0, 0.30))], [0.004, 0.001], 4,
                       mono((0.52, 0.44, 0.28), 0.1)))
    obs.append(ell("crown", (0.0, 0.0, 0.0), (0.06, 0.06, 0.05), mono((0.86, 0.80, 0.64), 0.12), 12, 6))
    for k in range(3):                                      # the white root showing above the mud
        a = k * 2.1 + 0.4
        obs.append(rod("root", [(0.0, 0.0, 0.01), (math.cos(a) * 0.14, math.sin(a) * 0.14, -0.01)], [0.016, 0.011], 8,
                       mono((0.86, 0.80, 0.64), 0.12)))
    return finish(obs, "cattail_plant")


def cattail_root():
    """The rootstock: a thick white rope of starch, ringed every few centimetres, a shoot at its end."""
    pts, radii = [], []
    for i in range(12):
        t = i / 11.0
        pts.append((-0.11 + 0.22 * t, 0.008 * math.sin(t * 5.0), 0.016 + 0.004 * math.sin(t * 3.0)))
        radii.append(0.013 * (0.75 + 0.25 * math.sin(math.pi * min(1.0, t * 1.6))) * (0.92 if i % 3 == 0 else 1.0))

    def skin(p, n):
        k = 0.85 + 0.25 * noise(p, 90.0, 3.0)
        ring = abs(((p.x + 0.11) / 0.055) % 1.0 - 0.5) < 0.05
        c = (0.55, 0.42, 0.28) if ring else (0.86, 0.80, 0.66)
        if p.x < -0.09:
            c = (0.62, 0.50, 0.36)                          # the broken end, brown with mud
        return [c[0] * k, c[1] * k, c[2] * k]
    obs = [rod("rootstock", pts, radii, 10, skin)]
    obs.append(rod("shoot", [(0.105, 0.0, 0.020), (0.135, 0.004, 0.034), (0.155, 0.006, 0.052)], [0.008, 0.006, 0.001], 6,
                   mono((0.78, 0.82, 0.58), 0.1)))
    rnd = random.Random(3)
    for k in range(14):
        x = rnd.uniform(-0.09, 0.09)
        a = rnd.uniform(math.pi * 1.1, math.pi * 1.9)
        L = rnd.uniform(0.03, 0.06)
        base = Vector((x, 0.0, 0.010))
        obs.append(rod("rootlet", [base, base + Vector((rnd.uniform(-0.01, 0.01), math.cos(a) * L * 0.6, math.sin(a) * L * 0.25 - 0.004))],
                       [0.0015, 0.0007], 4, mono((0.40, 0.30, 0.20), 0.15)))
    return finish(obs, "cattail_root")


def tussock():
    rnd = random.Random(9)
    obs = [ell("hummock", (0.0, 0.0, -0.02), (0.30, 0.28, 0.12), mono((0.22, 0.20, 0.12), 0.2, 12.0), 12, 6)]
    bm = bmesh.new()
    for k in range(60):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(0.0, 0.22)
        blade(bm, (math.cos(a) * r, math.sin(a) * r, 0.04), a, rnd.uniform(0.35, 0.70), 0.008, rnd.uniform(0.15, 0.6),
              rnd.uniform(0.4, 1.3), 3)
    ob = _mesh(bm, "blades")

    def f(p, n):
        dead = noise(p, 14.0, 3.0) > 0.52
        k = 0.8 + 0.3 * noise(p, 40.0, 1.0)
        c = (0.62, 0.55, 0.34) if dead else (0.30, 0.42, 0.16)
        return [c[0] * k, c[1] * k, c[2] * k]
    paint(ob, f)
    obs.append(ob)
    return finish(obs, "tussock")


def dead_wood(p, n):
    k = 0.75 + 0.3 * noise(p, 9.0, 2.0) + 0.08 * math.sin((p.z + p.x) * 60.0 + 4.0 * noise(p, 3.0, 1.0))
    c = [0.52 * k, 0.50 * k, 0.46 * k]                     # silver grey wood
    if noise(p, 4.0, 6.0) > 0.55:                          # bark still on in places
        c = [0.24 * k, 0.20 * k, 0.16 * k]
    if p.z < 0.3:
        c = [x * (0.55 + 1.5 * max(p.z, 0.0)) for x in c]  # wet and dark at the foot
    return c


def snag():
    rnd = random.Random(12)
    pts, radii = [], []
    for i in range(9):
        t = i / 8
        pts.append((0.06 * math.sin(t * 3.0), 0.04 * math.sin(t * 2.0 + 1.0), -0.2 + 2.9 * t))
        radii.append(0.17 * (1.0 - 0.45 * t) * (1.25 if i == 0 else 1.0))
    obs = [rod("trunk", pts, radii, 12, dead_wood)]
    # the broken top: jagged splinters
    for k in range(5):
        a = k * math.tau / 5 + rnd.uniform(-0.3, 0.3)
        b = Vector(pts[-1]) + Vector((math.cos(a) * 0.05, math.sin(a) * 0.05, -0.05))
        obs.append(rod("splinter", [b, b + Vector((rnd.uniform(-0.03, 0.03), rnd.uniform(-0.03, 0.03), rnd.uniform(0.10, 0.28)))],
                       [0.03, 0.002], 4, dead_wood))
    for z, a, L in ((1.4, 0.6, 0.9), (2.0, 3.4, 0.6)):
        b = Vector((0.0, 0.0, z))
        d = Vector((math.cos(a), math.sin(a), 0.6)).normalized()
        obs.append(rod("branch", [b, b + d * L], [0.05, 0.015], 6, dead_wood))
    # roots spreading at its foot
    for k in range(5):
        a = k * math.tau / 5 + 0.4
        obs.append(rod("root", [(0, 0, 0.15), (math.cos(a) * 0.45, math.sin(a) * 0.45, -0.08)], [0.08, 0.02], 6, dead_wood))
    return finish(obs, "snag")


def swamp_log():
    pts = [(-1.6 + 3.2 * i / 8, 0.04 * math.sin(i * 1.3), 0.08) for i in range(9)]
    radii = [0.17 + 0.03 * math.sin(i * 0.9) for i in range(9)]

    def f(p, n):
        c = dead_wood(Vector((p.x, p.y, p.z + 0.5)), n)
        if n.z > 0.4 and noise(p, 3.0, 2.0) > 0.35:        # moss on its top
            k = 0.8 + 0.3 * noise(p, 30.0, 1.0)
            return [0.20 * k, 0.32 * k, 0.10 * k]
        return c
    obs = [rod("log", pts, radii, 12, f)]
    obs.append(rod("stub", [(0.6, 0.0, 0.2), (0.75, 0.25, 0.45)], [0.05, 0.02], 6, dead_wood))
    return finish(obs, "swamp_log")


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
    cam.data.clip_start = 0.005
    for ob in obs:
        preview_material(ob)
    views = {"frog": ((0.0, 0.03, 0.03), (0.17, 0.17, 0.12)),
             "cattail_plant": ((0, 0, 0.8), (2.0, -2.0, 1.3)), "cattail_root": ((0.01, 0, 0.015), (0.16, -0.20, 0.16)),
             "cattails": ((0, 0, 0.9), (2.4, -2.4, 1.6)), "tussock": ((0, 0, 0.25), (1.0, -1.0, 0.8)),
             "snag": ((0, 0, 1.4), (3.8, -3.8, 2.0)), "swamp_log": ((0, 0, 0.1), (2.8, -2.8, 1.6))}
    for ob in obs:
        for o in obs:
            o.hide_render = o is not ob
        aim, pos = views[ob.name]
        cam.location = pos
        cam.data.lens = 50
        cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "swamp_%s.png" % ob.name)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    obs = []
    for build in (frog, cattails, cattail_plant, cattail_root, tussock, snag, swamp_log):
        ob = build()
        export(ob, ob.name)
        obs.append(ob)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], obs)


if __name__ == "__main__":
    main()
