"""Build the black powder things in Blender and export them (pip install bpy):

    python tools/models/powder.py
    python tools/models/powder.py --preview DIR

    models/bomb.glb       a powder bomb: a round clay pot, thumbed and a little lopsided, sooty in patches,
                          held in a net of twine (a belt round its middle, two loops over its top); its neck
                          stopped with resin, and out of the resin the fuse, a waxed cord bending over, its
                          tip blackened. About 12 cm across, its middle at the origin (the game holds it
                          there); the tip of the fuse at FUSE_TIP
    models/charcoal.glb   three lumps of charcoal: black, cracked across the grain, the grain still showing
    models/sulfur.glb     a few crusts of sulfur: yellow, paler where they grew last, brownish in the hollows
    models/potassium.glb  a little heap of saltpetre: white, six-sided needles, greyish with dirt beneath
    models/dung_heap.glb  the farm's dung heap: dung and old straw in a frame of planks, open on one side,
                          white crusts of saltpetre along the foot of the boards; about 2.6 by 2.4
    models/vent.glb       a vent in hot rock: a low mound of dark, cracked stone with a hole in its middle,
                          its rim crusted with sulfur, pale streaks of salt running down; about 2.4 across,
                          standing on the ground at the origin

The small ones stand on the ground at the origin. Their colours are in the vertices (the game draws them
with a plain white picture)."""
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

FUSE_TIP = (0.030, 0.0, 0.118)


# ====================================================================== tools
def obj_from_bm(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(ob, colour):
    """Colours per vertex: colour(p, n) -> (r, g, b)."""
    me = ob.data
    me.calc_loop_triangles()
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        c = colour(v.co, v.normal)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def join(obs, name, smooth=True, angle=40.0):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    if smooth:
        bpy.ops.object.shade_smooth()
        bpy.ops.object.shade_auto_smooth(angle=math.radians(angle))
    else:
        bpy.ops.object.shade_flat()
    return ob


def sphere(r, at=(0.0, 0.0, 0.0), sx=1.0, sy=1.0, sz=1.0, segs=20, rings=12, rough=0.0, seed=0, freq=30.0):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r)
    off = Vector((seed * 3.1, seed * 1.7, seed * 2.3))
    for v in bm.verts:
        p = v.co
        if rough:
            p = p * (1.0 + rough * noise.noise(p * freq + off))
        v.co = Vector((p.x * sx + at[0], p.y * sy + at[1], p.z * sz + at[2]))
    return obj_from_bm(bm, "sphere")


def torus(major, minor, at, rot, segs=28, ring=6):
    bpy.ops.mesh.primitive_torus_add(major_radius=major, minor_radius=minor, major_segments=segs, minor_segments=ring,
                                     location=at, rotation=rot)
    return bpy.context.active_object


def cord(pts, r, segs=6):
    """A round cord through points (a curve with a bevel, made a mesh)."""
    cu = bpy.data.curves.new("cord", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = r
    cu.bevel_resolution = 1
    cu.use_fill_caps = True
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for i, p in enumerate(pts):
        sp.points[i].co = (p[0], p[1], p[2], 1.0)
    ob = bpy.data.objects.new("cord", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    return bpy.context.active_object


# ====================================================================== the bomb
CLAY = (0.62, 0.36, 0.22)
SOOT = (0.16, 0.13, 0.11)
TWINE = (0.70, 0.60, 0.42)
RESIN = (0.50, 0.28, 0.08)
WAX = (0.30, 0.24, 0.16)


def bomb():
    obs = []
    pot = sphere(0.058, sz=0.92, segs=28, rings=16, rough=0.04, seed=3, freq=24.0)
    off = Vector((11.0, 4.0, 7.0))

    def clay(p, n):
        c = scale(CLAY, 0.90 + 0.14 * noise.noise(p * 60.0 + off))
        s = noise.noise(p * 22.0 - off)
        if s > 0.2:                                     # sooty from the fire it was burnt in
            c = mix(c, SOOT, min(1.0, (s - 0.2) * 2.5) * 0.7)
        if p.z < -0.045:
            c = scale(c, 0.85)
        return c

    paint(pot, clay)
    obs.append(pot)
    neck = sphere(0.022, at=(0.0, 0.0, 0.054), sz=0.55, segs=16, rings=8)
    paint(neck, lambda p, n: scale(CLAY, 0.82))
    obs.append(neck)
    plug = sphere(0.019, at=(0.0, 0.0, 0.064), sz=0.55, segs=14, rings=8, rough=0.12, seed=5, freq=90.0)
    paint(plug, lambda p, n: scale(RESIN, 0.9 + 0.25 * noise.noise(p * 120.0)))
    obs.append(plug)
    # the net of twine: a belt round the middle and two loops over the top
    twine = lambda p, n: scale(TWINE, 0.85 + 0.2 * noise.noise(p * 200.0))  # noqa: E731
    belt = torus(0.0585, 0.0032, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))
    paint(belt, twine)
    obs.append(belt)
    for rz in (0.35, 0.35 + math.pi * 0.5):
        loop = torus(0.0555, 0.0028, (0.0, 0.0, 0.0), (math.pi * 0.5, 0.0, rz), segs=32)
        loop.scale = (1.0, 0.92, 1.0)
        bpy.context.view_layer.objects.active = loop
        loop.select_set(True)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        paint(loop, twine)
        obs.append(loop)
    # the fuse: out of the resin, bending over
    pts = [(0.0, 0.0, 0.060), (0.002, 0.0, 0.080), (0.008, 0.001, 0.098), (0.018, 0.0, 0.111), FUSE_TIP]
    fuse = cord(pts, 0.0028)
    paint(fuse, lambda p, n: SOOT if p.x > 0.024 else scale(WAX, 0.9 + 0.2 * noise.noise(p * 300.0)))
    obs.append(fuse)
    return join(obs, "bomb", angle=50.0)


# ====================================================================== charcoal, sulfur, saltpetre
def lump(seed, size, at, rough, subdiv=2, squash=0.7, freq=1.6):
    rnd = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=subdiv, radius=1.0)
    off = Vector((rnd.uniform(-40, 40), rnd.uniform(-40, 40), rnd.uniform(-40, 40)))
    sx, sy, sz = size
    turn = rnd.uniform(0.0, math.tau)
    ca, sa = math.cos(turn), math.sin(turn)
    for v in bm.verts:
        p = v.co * (1.0 + rough * noise.fractal(v.co * freq + off, 0.8, 2.0, 3))
        x, y, z = p.x * sx, p.y * sy, p.z * sz
        if z < -sz * squash:
            z = -sz * squash
        v.co = Vector((x * ca - y * sa + at[0], x * sa + y * ca + at[1], z + sz * squash + at[2]))
    return obj_from_bm(bm, "lump")


def charcoal():
    obs = []
    for i, (size, at) in enumerate((((0.032, 0.018, 0.016), (0.0, 0.0, 0.0)),
                                    ((0.022, 0.016, 0.013), (0.030, 0.020, 0.0)),
                                    ((0.018, 0.012, 0.011), (-0.026, 0.024, 0.0)))):
        ob = lump(31 + i, size, at, 0.22, subdiv=2, freq=2.2)
        grain = Vector((1.0, 0.3, 0.0)).normalized()

        def black(p, n, i=i):
            g = math.sin(p.dot(grain) * 900.0 + noise.noise(p * 200.0) * 3.0)
            k = 0.085 + 0.035 * max(g, 0.0) + 0.04 * max(n.z, 0.0)
            crack = noise.noise(p * 160.0 + Vector((i, i, i)))
            if crack > 0.45:
                k *= 0.5
            return (k, k * 0.96, k * 0.92)

        paint(ob, black)
        obs.append(ob)
    return join(obs, "charcoal", smooth=False)


def sulfur():
    obs = []
    YEL = (0.94, 0.82, 0.16)
    PALE = (0.99, 0.95, 0.56)
    BROWN = (0.66, 0.50, 0.16)
    for i, (size, at) in enumerate((((0.030, 0.024, 0.018), (0.0, 0.0, 0.0)),
                                    ((0.020, 0.018, 0.014), (0.032, -0.012, 0.0)),
                                    ((0.016, 0.014, 0.012), (-0.022, 0.026, 0.0)),
                                    ((0.012, 0.012, 0.010), (0.012, 0.030, 0.0)))):
        ob = lump(57 + i, size, at, 0.45, subdiv=2, freq=2.6)

        def yellow(p, n, i=i):
            c = scale(YEL, 0.92 + 0.12 * noise.noise(p * 150.0 + Vector((i, 0, 0))))
            if n.z > 0.5:
                c = mix(c, PALE, (n.z - 0.5) * 1.2)
            if n.z < -0.2 or noise.noise(p * 90.0) > 0.5:
                c = mix(c, BROWN, 0.55)
            return c

        paint(ob, yellow)
        obs.append(ob)
    return join(obs, "sulfur", smooth=False)


def potassium():
    rnd = random.Random(77)
    obs = []
    base = lump(78, (0.040, 0.034, 0.008), (0.0, 0.0, 0.0), 0.25, subdiv=2, squash=0.4)
    paint(base, lambda p, n: scale((0.80, 0.78, 0.72), 0.88 + 0.12 * noise.noise(p * 120.0)))
    obs.append(base)
    for k in range(16):
        a = rnd.uniform(0.0, math.tau)
        r = rnd.uniform(0.0, 0.030) ** 0.9
        x, y = math.cos(a) * r, math.sin(a) * r
        length = rnd.uniform(0.014, 0.034) * (1.0 - r * 12.0 + 0.4)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=rnd.uniform(0.0035, 0.006), depth=length,
                                            location=(0.0, 0.0, 0.0))
        ob = bpy.context.active_object
        tilt = Vector((x * 18.0 + rnd.gauss(0, 0.35), y * 18.0 + rnd.gauss(0, 0.35), 1.0)).normalized()
        ob.rotation_euler = tilt.to_track_quat("Z", "Y").to_euler()
        ob.location = Vector((x, y, 0.008)) + tilt * length * 0.45
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        w = rnd.uniform(0.88, 1.0)
        paint(ob, lambda p, n, w=w: (w * (0.84 + 0.4 * p.z / 0.04), w * (0.84 + 0.4 * p.z / 0.04), w * (0.80 + 0.4 * p.z / 0.04)))
        obs.append(ob)
    return join(obs, "potassium", smooth=False)


# ====================================================================== the vent
ROCK = (0.30, 0.27, 0.25)
CRUST = (0.92, 0.80, 0.22)
SALT = (0.86, 0.84, 0.78)
RUSTY = (0.56, 0.36, 0.20)


def vent(seed=4):
    rnd = random.Random(seed)
    off = Vector((rnd.uniform(-50, 50), rnd.uniform(-50, 50), 0.0))
    R, H, HOLE = 1.2, 0.42, 0.20
    bm = bmesh.new()
    rings, segs = 14, 40
    grid = []
    for i in range(rings + 1):
        t = i / rings
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            r = HOLE + (R - HOLE) * t
            wob = 1.0 + 0.12 * noise.noise(Vector((math.cos(a) * 1.5, math.sin(a) * 1.5, 0.0)) + off)
            r *= wob
            # the mound: up to a lip near the hole, a little dip into the hole
            lip = math.exp(-((t - 0.10) / 0.18) ** 2)
            z = H * (0.55 * (1.0 - t) ** 1.6 + 0.45 * lip) - (0.18 if i == 0 else 0.0)
            p = Vector((math.cos(a) * r, math.sin(a) * r, 0.0))
            z += 0.05 * noise.fractal(p * 2.5 + off, 0.8, 2.0, 3) * (1.0 - t * 0.7)
            if i == rings:
                z = -0.05
            row.append(bm.verts.new((p.x, p.y, z)))
        grid.append(row)
    # the throat of the hole, going down into the dark
    throat = [bm.verts.new((math.cos(k / segs * math.tau) * HOLE * 0.6, math.sin(k / segs * math.tau) * HOLE * 0.6,
                            -0.35)) for k in range(segs)]
    for i in range(rings):
        for k in range(segs):
            k1 = (k + 1) % segs
            bm.faces.new((grid[i][k], grid[i][k1], grid[i + 1][k1], grid[i + 1][k]))
    for k in range(segs):
        k1 = (k + 1) % segs
        bm.faces.new((throat[k], throat[k1], grid[0][k1], grid[0][k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(bm, "vent")
    ob.data.update()

    def colour(p, n):
        r = math.hypot(p.x, p.y)
        c = scale(ROCK, 0.85 + 0.25 * noise.noise(p * 3.0 + off))
        if noise.noise(p * 7.0 - off) > 0.3:
            c = mix(c, RUSTY, 0.45)
        crack = abs(noise.noise(p * 5.0 + off * 0.5))
        if crack < 0.05:
            c = scale(c, 0.55)
        # the crust round the hole, thinning out with patches further down
        crust = 1.0 - min(1.0, max(0.0, (r - HOLE * 1.1) / 0.45))
        crust *= 0.75 + 0.5 * noise.noise(p * 9.0 + off)
        crust += max(0.0, noise.noise(p * 4.0 + off * 2.0) - 0.45) * 1.5 * (1.0 - r / R)
        if crust > 0.25:
            c = mix(c, scale(CRUST, 0.9 + 0.15 * noise.noise(p * 30.0)), min(1.0, (crust - 0.25) * 2.0))
        # pale streaks of salt running down the sides
        streak = noise.noise(Vector((math.atan2(p.y, p.x) * 4.0, 0.0, 0.0)) + off)
        if streak > 0.35 and r > HOLE * 1.6:
            c = mix(c, SALT, min(1.0, (streak - 0.35) * 2.5) * 0.45)
        if p.z < -0.05:                                    # down the throat it is dark
            c = scale(c, max(0.15, 1.0 + p.z * 2.4))
        return c

    paint(ob, colour)
    return join([ob], "vent", angle=50.0)


# ====================================================================== the dung heap
DUNG = (0.30, 0.22, 0.14)
STRAW = (0.66, 0.55, 0.32)
PLANKS = (0.56, 0.44, 0.31)
NITRE = (0.90, 0.89, 0.84)


def dung_heap(seed=9):
    """The farm's dung heap: a mound of dung and old straw in a frame of planks on three sides (open to
    +X, where the barrow comes in), white crusts of saltpetre along the foot of the boards. About 2.6
    by 2.4, standing on the ground at the origin."""
    rnd = random.Random(seed)
    off = Vector((rnd.uniform(-50, 50), rnd.uniform(-50, 50), 0.0))
    obs = []
    # the mound: a squashed, lumpy dome
    mound = lump(seed, (1.08, 0.98, 0.75), (0.05, 0.0, -0.05), 0.30, subdiv=4, squash=0.35, freq=1.4)

    def muck(p, n):
        c = scale(DUNG, 0.80 + 0.30 * noise.noise(p * 4.0 + off))
        st = noise.noise(p * 7.0 - off)
        if st > 0.25 and n.z > 0.2:                     # old straw trodden in
            c = mix(c, STRAW, min(1.0, (st - 0.25) * 2.5) * 0.75)
        if noise.noise(p * 3.0 + off * 2.0) > 0.35:     # wet and dark
            c = scale(c, 0.7)
        return c

    paint(mound, muck)
    obs.append(mound)
    # wisps of straw on top
    for k in range(22):
        a = rnd.uniform(0.0, math.tau)
        r = rnd.uniform(0.0, 0.8)
        x, y = math.cos(a) * r, math.sin(a) * r
        z = 0.62 * max(0.0, 1.0 - (r / 1.0) ** 2) + 0.02
        b = rnd.uniform(0.0, math.tau)
        L = rnd.uniform(0.12, 0.25)
        st = cord([(x, y, z), (x + math.cos(b) * L, y + math.sin(b) * L, z + rnd.uniform(-0.02, 0.05))], 0.006, 4)
        paint(st, lambda p, n: scale(STRAW, rnd.uniform(0.85, 1.15)))
        obs.append(st)
    # the frame: planks on edge, two high, with posts at the corners
    def plank(x0, x1, y0, y1, z0, z1, warp):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            v.co = Vector(((x0 + x1) * 0.5 + v.co.x * (x1 - x0), (y0 + y1) * 0.5 + v.co.y * (y1 - y0),
                           (z0 + z1) * 0.5 + v.co.z * (z1 - z0)))
        ob = obj_from_bm(bm, "plank")
        paint(ob, lambda p, n: scale(PLANKS, warp * (0.85 + 0.15 * noise.noise(Vector((p.x * 3, p.y * 3, p.z * 40)))) *
                                     (0.75 if p.z < 0.12 else 1.0)))
        return ob
    for z0 in (-0.08, 0.30):
        obs.append(plank(-1.30, -1.24, -1.20, 1.20, z0, z0 + 0.36, rnd.uniform(0.9, 1.05)))
        obs.append(plank(-1.30, 1.30, 1.14, 1.20, z0, z0 + 0.36, rnd.uniform(0.9, 1.05)))
        obs.append(plank(-1.30, 1.30, -1.20, -1.14, z0, z0 + 0.36, rnd.uniform(0.9, 1.05)))
    for x, y in ((-1.30, -1.20), (-1.30, 1.20), (1.30, -1.20), (1.30, 1.20)):
        obs.append(plank(x - 0.05, x + 0.05, y - 0.05, y + 0.05, -0.1, 0.78, 0.8))
    # the saltpetre: white crusts at the foot of the boards, inside and out
    for k in range(18):
        side = k % 3
        t = rnd.uniform(-1.0, 1.0)
        inner = rnd.random() < 0.5
        d = 0.06 if inner else -0.06
        x, y = ((-1.27 + d, t * 1.05), (t * 1.15, 1.17 - d), (t * 1.15, -1.17 + d))[side]
        c = lump(100 + k, (rnd.uniform(0.07, 0.15), rnd.uniform(0.05, 0.10), rnd.uniform(0.02, 0.04)), (x, y, -0.01),
                 0.45, subdiv=1, squash=0.3, freq=3.0)
        paint(c, lambda p, n: scale(NITRE, 0.85 + 0.15 * max(n.z, 0.0)))
        obs.append(c)
    return join(obs, "dung_heap", smooth=False)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name, make, view in (("bomb", bomb, ((0.28, -0.30, 0.18), (0.0, 0.0, 0.02))),
                             ("charcoal", charcoal, ((0.14, -0.16, 0.12), (0.0, 0.01, 0.01))),
                             ("sulfur", sulfur, ((0.14, -0.16, 0.12), (0.0, 0.01, 0.01))),
                             ("potassium", potassium, ((0.14, -0.16, 0.12), (0.0, 0.0, 0.015))),
                             ("vent", vent, ((2.6, -3.0, 2.0), (0.0, 0.0, 0.0))),
                             ("dung_heap", dung_heap, ((3.4, -3.8, 2.4), (0.0, 0.0, 0.2)))):
        kit.clear()
        ob = make()
        if folder:
            shoot(folder, ob, name, (("side",) + view,), size=(400, 300))
        export(ob, name)


if __name__ == "__main__":
    main()
