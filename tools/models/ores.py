"""Build what the pick breaks out of the rocks, besides iron ore (tools/models/pick.py), in Blender and export
it to models/*.glb (pip install bpy):

    python tools/models/ores.py [--preview DIR]

  copper_ore     a lump of brown stone with green malachite and blue azurite crusts and copper-red specks
  tin_ore        a heavy lump of black-brown tinstone with dull, greasy crystals
  rock_salt      a lump of pale pink-white salt, broken into cubes
  vein_gold      white quartz with threads and specks of gold (what a gold deposit looks like on the rock)
  vein_silver    grey quartz with dark-grey silver ore and bright flecks
  gem_<name>     a cut gem, about 2 cm: ruby (red), sapphire (blue), emerald (green), amethyst (violet),
                 topaz (yellow)
  crystals_<name>  a cluster of raw crystals of that colour on a piece of grey rock (a gem deposit)

The game's axes and size: metres, Z up; each thing lies on its flat underside at the origin."""
import math
import os
import random
import sys

import bpy
import bmesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

GEMS = dict(ruby=(0.78, 0.05, 0.10), sapphire=(0.08, 0.20, 0.80), emerald=(0.06, 0.62, 0.24),
            amethyst=(0.52, 0.18, 0.78), topaz=(0.95, 0.66, 0.10))


def _mesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(ob, fn):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        c = fn(v.co)
        col.data[v.index].color = (min(max(c[0], 0.0), 1.0), min(max(c[1], 0.0), 1.0), min(max(c[2], 0.0), 1.0), 1.0)


def flat(ob):
    for poly in ob.data.polygons:
        poly.use_smooth = False


def lump(name, size, seed, fn, rough=0.30, cubes=False):
    """A broken lump of stone, flat below: size = (x, y, z) half sizes."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        p = v.co.copy()
        r = 1.0 + rough * (noise(p * 1.0, 1.7, seed) - 0.5) + rough * 0.6 * (noise(p, 4.0, seed + 3.3) - 0.5)
        q = p * r
        if cubes:                                       # salt breaks along its cubes: square the lump
            q = q.__class__([math.copysign(min(abs(c) * 1.25, 1.0), c) for c in q])
        v.co = (q.x * sx, q.y * sy, max(q.z, -0.5) * sz + 0.5 * sz)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    flat(ob)
    return ob


def copper(p):
    k = 0.8 + 0.3 * noise(p, 90.0, 2.0)
    c = [0.36 * k, 0.24 * k, 0.16 * k]
    if noise(p, 45.0, 5.5) > 0.56:
        c = [0.12, 0.55, 0.34]                          # malachite
    elif noise(p, 60.0, 8.8) > 0.70:
        c = [0.14, 0.30, 0.66]                          # azurite
    elif noise(p, 200.0, 1.4) > 0.74:
        c = [0.78, 0.38, 0.20]                          # native copper
    return c


def tin(p):
    k = 0.75 + 0.35 * noise(p, 120.0, 3.1)
    c = [0.17 * k, 0.13 * k, 0.10 * k]
    if noise(p, 220.0, 6.6) > 0.70:
        c = [0.42, 0.38, 0.33]                          # greasy shine of the crystals
    return c


def salt(p):
    k = 0.86 + 0.16 * noise(p, 150.0, 4.4)
    c = [0.93 * k, 0.82 * k, 0.80 * k]
    if noise(p, 40.0, 2.2) > 0.66:
        c = [c[0] * 0.97, c[1] * 0.70, c[2] * 0.70]      # pink
    return c


def quartz_with(metal):
    def f(p):
        k = 0.85 + 0.15 * noise(p, 120.0, 7.0)
        c = [0.86 * k, 0.85 * k, 0.82 * k]
        vein = abs(math.sin(p.x * 70.0 + 6.0 * noise(p, 30.0, 1.0) + p.y * 30.0))
        if vein < 0.22 or noise(p, 260.0, 9.0) > 0.76:
            c = list(metal)
        elif metal[0] < 0.6 and noise(p, 80.0, 3.0) > 0.62:
            c = [0.80, 0.82, 0.88] if noise(p, 300.0, 2.0) > 0.5 else [0.20, 0.20, 0.23]   # silver ore, bright and dark
        return c
    return f


def gem(name, rgb):
    """A round brilliant: a flat table, the crown, the girdle and the pointed pavilion, on its side so it
    lies flat (its table up)."""
    bm = bmesh.new()
    n = 8
    r, table, crown, girdle, pav = 0.011, 0.0062, 0.0040, 0.0008, 0.0095
    z0 = pav
    tip = bm.verts.new((0.0, 0.0, 0.0))
    g0 = [bm.verts.new((r * math.cos(2 * math.pi * (i + 0.5) / n), r * math.sin(2 * math.pi * (i + 0.5) / n), z0))
          for i in range(n)]
    g1 = [bm.verts.new((v.co.x, v.co.y, z0 + girdle)) for v in g0]
    tb = [bm.verts.new((table * math.cos(2 * math.pi * i / n), table * math.sin(2 * math.pi * i / n), z0 + girdle + crown))
          for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((tip, g0[j], g0[i]))
        bm.faces.new((g0[i], g0[j], g1[j], g1[i]))
        bm.faces.new((g1[i], g1[j], tb[j]))
        bm.faces.new((g1[i], tb[j], tb[i]))
    bm.faces.new(tb)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, "gem_" + name)

    def f(p):
        k = 0.75 + 0.5 * ((p.z / (z0 + girdle + crown)) ** 1.5)          # deep below, bright on the table
        return [rgb[0] * k + 0.05, rgb[1] * k + 0.05, rgb[2] * k + 0.05]
    paint(ob, f)
    flat(ob)
    return ob


def crystals(name, rgb, seed):
    """Six to eight six-sided crystals pointing out of a flat piece of grey rock."""
    rnd = random.Random(seed)
    obs = [lump("matrix", (0.060, 0.050, 0.022), seed * 0.37,
                lambda p: [0.40 * (0.8 + 0.3 * noise(p, 90.0, 1.0))] * 3, rough=0.25)]
    for k in range(rnd.randint(6, 8)):
        bm = bmesh.new()
        L = rnd.uniform(0.030, 0.062)
        w = rnd.uniform(0.006, 0.010)
        ring0 = [bm.verts.new((w * math.cos(math.pi * i / 3), w * math.sin(math.pi * i / 3), 0.0)) for i in range(6)]
        ring1 = [bm.verts.new((v.co.x, v.co.y, L * 0.78)) for v in ring0]
        top = bm.verts.new((0.0, 0.0, L))
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
            bm.faces.new((ring1[i], ring1[j], top))
        bm.faces.new(ring0[::-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = _mesh(bm, "crystal")

        def f(p, L=L):
            k = 0.55 + 0.7 * (p.z / L)
            return [rgb[0] * k + 0.04, rgb[1] * k + 0.04, rgb[2] * k + 0.04]
        paint(ob, f)
        flat(ob)
        a = rnd.uniform(0.0, math.tau)
        d = rnd.uniform(0.0, 0.032)
        ob.location = (math.cos(a) * d, math.sin(a) * d * 0.8, 0.014)
        ob.rotation_euler = (math.radians(rnd.uniform(-35, 35)), math.radians(rnd.uniform(-35, 35)), rnd.uniform(0, 6.3))
        obs.append(ob)
    bpy.context.view_layer.update()
    for ob in obs[1:]:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    out = kit._join(obs, "crystals_" + name)
    flat(out)
    return out


def build():
    things = [
        lump("copper_ore", (0.062, 0.052, 0.040), 2.0, copper),
        lump("tin_ore", (0.055, 0.048, 0.038), 4.0, tin, rough=0.22),
        lump("rock_salt", (0.060, 0.050, 0.042), 6.0, salt, rough=0.18, cubes=True),
        lump("vein_gold", (0.070, 0.058, 0.040), 8.0, quartz_with((1.0, 0.76, 0.18))),
        lump("vein_silver", (0.066, 0.056, 0.040), 10.0, quartz_with((0.26, 0.27, 0.31))),
    ]
    for k, (name, rgb) in enumerate(GEMS.items()):
        things.append(gem(name, rgb))
        things.append(crystals(name, rgb, 31 + k))
    return things


def preview(folder, obs):
    from mathutils import Euler, Vector
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 1400, 420
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.20, 0.22, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.0
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    # all of them in two rows
    for i, ob in enumerate(obs):
        preview_material(ob)
        ob.location = ((i % 8) * 0.15 - 0.525, (i // 8) * -0.17, 0.0)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    aim = Vector((0.0, -0.09, 0.02))
    pos = Vector((0.0, -1.45, 0.70))
    cam.location = pos
    cam.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(folder, "ores.png")
    bpy.ops.render.render(write_still=True)
    for ob in obs:
        ob.location = (0.0, 0.0, 0.0)


def main():
    args = sys.argv[1:]
    kit.clear()
    obs = build()
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], obs)
    for ob in obs:
        out = os.path.join(kit.ROOT, "models", ob.name + ".glb")
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                                  export_vertex_color="ACTIVE", export_all_vertex_colors=False)
        print("%s.glb: %d triangles" % (ob.name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))


if __name__ == "__main__":
    main()
