"""Build the rocket tube in Blender and export it to models/launcher.glb (pip install bpy):

    python tools/models/launcher.py [--preview DIR]

An iron tube about 90 cm long, open at both ends: a fireworks rocket is slid in from the back, its guide
stick inside, its head sticking out of the flared muzzle. Three iron bands round it, a small sight on
top near the muzzle, a wooden grip under it for the right hand, and a wooden butt with a leather pad at
the back, to rest on the shoulder.

The game's axes and size: metres, Z up. The tube looks along +Y; the origin is where the hand holds the
grip; the tube's axis runs LAUNCHER_AXIS_Z (0.075) above it."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

N = 28
AXIS_Z = 0.075
IRON = (0.36, 0.37, 0.40)
IRON_DARK = (0.22, 0.23, 0.25)
WOOD = (0.42, 0.26, 0.13)
LEATHER = (0.28, 0.17, 0.09)


def lathe(profile, name, base, kind="iron", closed=False, zc=AXIS_Z, yc=0.0):
    """A round body along Y from (y, radius) pairs; closed: the last pair joins the first (a wall)."""
    bm = bmesh.new()
    rows = []
    for y, r in profile:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / N), yc + y, zc + r * math.sin(2 * math.pi * i / N)))
                     for i in range(N)])
    pairs = list(zip(rows[:-1], rows[1:])) + ([(rows[-1], rows[0])] if closed else [])
    for a, b in pairs:
        for i in range(N):
            j = (i + 1) % N
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    paint(ob, kind, base)
    return ob


def block(name, centre, size, base, kind="wood", bevel=0.004):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=centre)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = 2
        bpy.ops.object.modifier_apply(modifier=m.name)
    paint(ob, kind, base)
    return ob


def paint(ob, kind, base):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        if kind == "iron":
            k = 0.84 + 0.22 * noise(p, 220.0, 2.6)
            c = (base[0] * k, base[1] * k, base[2] * k)
            if noise(p, 60.0, 8.1) > 0.70:
                c = (c[0] * 1.08 + 0.05, c[1] * 0.86, c[2] * 0.70)        # rust
            if p.y > 0.40 and abs(p.z - AXIS_Z) < 0.05:
                c = (c[0] * 0.55, c[1] * 0.52, c[2] * 0.50)               # soot round the muzzle and the back
            if p.y < -0.38:
                c = (c[0] * 0.5, c[1] * 0.48, c[2] * 0.46)
        else:
            grain = math.sin(p.y * 260.0 + 3.0 * noise(p, 40.0, 1.1))
            k = 0.85 + 0.12 * grain + 0.10 * noise(p, 300.0, 5.0)
            c = (base[0] * k, base[1] * k, base[2] * k)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def build():
    obs = []
    # the tube: a wall from the back to the flared muzzle and back inside
    outer = [(-0.430, 0.040), (0.400, 0.040), (0.440, 0.046), (0.470, 0.054), (0.478, 0.054)]
    inner = [(0.478, 0.047), (0.450, 0.036), (0.400, 0.034), (-0.430, 0.034)]
    obs.append(lathe(outer + inner, "tube", IRON, closed=True))
    for y in (-0.300, 0.000, 0.300):                         # the bands
        obs.append(lathe([(y - 0.016, 0.040), (y - 0.014, 0.0445), (y + 0.014, 0.0445), (y + 0.016, 0.040)],
                         "band", IRON_DARK))
    # the sight: a little blade on top near the muzzle, and a notch over the grip
    obs.append(block("sight", (0.0, 0.380, AXIS_Z + 0.048), (0.004, 0.022, 0.014), IRON_DARK, "iron", 0.001))
    for x in (-0.007, 0.007):
        obs.append(block("notch", (x, -0.060, AXIS_Z + 0.046), (0.005, 0.010, 0.012), IRON_DARK, "iron", 0.001))
    # the grip under the tube (the hand at the origin), and its saddle round the tube
    obs.append(block("grip", (0.0, 0.0, -0.010), (0.030, 0.042, 0.120), WOOD))
    obs.append(block("saddle", (0.0, 0.0, AXIS_Z - 0.044), (0.050, 0.110, 0.022), WOOD))
    # the butt at the back, with a leather pad to rest on the shoulder
    obs.append(lathe([(-0.430, 0.041), (-0.400, 0.050), (-0.300, 0.052), (-0.260, 0.041)], "butt", WOOD, kind="wood"))
    obs.append(lathe([(-0.290, 0.0525), (-0.285, 0.056), (-0.170, 0.056), (-0.165, 0.0525)], "pad", LEATHER,
                     kind="wood"))
    ob = kit._join(obs, "Launcher")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def preview(folder, ob):
    from mathutils import Euler, Vector
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 640, 360
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.5
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    aim = Vector((0.0, 0.03, 0.05))
    for label, pos in (("side", (1.6, 0.5, 0.45)), ("back", (-0.6, -1.2, 0.5))):
        cam.location = pos
        cam.rotation_euler = (aim - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "launcher_%s.png" % label)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = build()
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)
    out = os.path.join(kit.ROOT, "models", "launcher.glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("launcher.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


if __name__ == "__main__":
    main()
