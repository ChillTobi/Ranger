"""Build the ranger's monocular in Blender and export it to models/monocular.glb (pip install bpy):

    python tools/models/monocular.py [--preview DIR]

A brass spyglass of one draw, 17 cm long: the wide barrel with the objective lens in front, a narrower draw
tube behind it, and the eyepiece with its own small lens and a rounded eye cup; raised rings of brass where
the parts meet; round the middle of the barrel a wrap of dark leather, stitched along one side. The glass is
dark and bluish, with a pale glint.

The game's axes and size: metres, Z up. It looks along +Y (the objective forward), the eyepiece to -Y; the
origin is the middle of the leather wrap, where the hand holds it."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

N = 32


def lathe(profile, name, cap_front=False, cap_back=False):
    """A round body along Y from (y, radius) pairs."""
    bm = bmesh.new()
    rows = []
    for y, r in profile:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / N), y, r * math.sin(2 * math.pi * i / N)))
                     for i in range(N)])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(N):
            j = (i + 1) % N
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_back:
        bm.faces.new(list(reversed(rows[0])))
    if cap_front:
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def build():
    parts = {}
    # the brass: from the eye cup at the back to the objective's rim in front
    body = [(-0.088, 0.0105), (-0.090, 0.0125), (-0.088, 0.0140), (-0.080, 0.0142),       # the eye cup
            (-0.074, 0.0128), (-0.070, 0.0128), (-0.068, 0.0140), (-0.064, 0.0140),     # a ring
            (-0.062, 0.0132), (-0.030, 0.0132),                                         # the draw tube
            (-0.028, 0.0150), (-0.022, 0.0172), (-0.018, 0.0176),                       # its collar
            (-0.016, 0.0168), (0.046, 0.0168),                                          # the barrel (under the wrap)
            (0.048, 0.0178), (0.054, 0.0178), (0.056, 0.0170),                          # a ring
            (0.070, 0.0176), (0.074, 0.0196), (0.080, 0.0200), (0.082, 0.0190),         # the dew shade, flaring
            (0.0815, 0.0170)]                                                           # its lip turned in
    parts["brass"] = [lathe(body, "brass")]
    # the lenses: set a little in from each end
    parts["glass"] = [lathe([(0.0790, 0.0001), (0.0780, 0.0170)], "objective", cap_back=True),
                      lathe([(-0.0860, 0.0001), (-0.0855, 0.0104)], "eyepiece", cap_back=True)]
    # the leather wrap round the middle of the barrel, and its seam
    wrap = [(-0.012, 0.0168), (-0.011, 0.0186), (0.040, 0.0186), (0.041, 0.0168)]
    parts["leather"] = [lathe(wrap, "wrap")]
    seam = []
    for k in range(13):
        y = -0.008 + 0.045 * k / 12
        seam.append(kit.blob((0.0, y, 0.0188), (0.0012, 0.0018, 0.0006), segs=6, rings=4))
    parts["stitch"] = seam
    obs = []
    for kind, lst in parts.items():
        for ob in lst:
            paint(ob, kind)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.shade_smooth() if kind in ("brass", "leather") else bpy.ops.object.shade_flat()
            obs.append(ob)
    ob = kit._join(obs, "Monocular")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))      # (sharp where the brass steps)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def paint(ob, kind):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    mw = ob.matrix_world
    for v in me.vertices:
        p = mw @ v.co
        if kind == "brass":
            k = 0.86 + 0.18 * noise(p, 260.0, 3.1)
            c = (0.78 * k, 0.58 * k, 0.26 * k)
            if noise(p, 90.0, 6.6) > 0.66:              # tarnish where the hand does not reach
                c = (c[0] * 0.78, c[1] * 0.74, c[2] * 0.62)
        elif kind == "glass":
            r = math.hypot(p.x, p.z)
            c = (0.10, 0.14, 0.20)
            if 0.004 < r < 0.009 and p.x > 0.0 and p.z > 0.0:
                c = (0.55, 0.62, 0.70)                  # the glint
        elif kind == "leather":
            k = 0.85 + 0.2 * noise(p, 400.0, 2.4)
            c = (0.27 * k, 0.16 * k, 0.09 * k)
        else:
            c = (0.62, 0.55, 0.42)                      # the thread
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 560, 400
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.22, 0.26, 0.22, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.5
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos in (("side", (0.30, 0.02, 0.10)), ("front", (0.12, 0.30, 0.08))):
        cam.location = pos
        cam.rotation_euler = (Vector((0.0, 0.0, 0.0)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "monocular_%s.png" % label)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = build()
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)
    out = os.path.join(kit.ROOT, "models", "monocular.glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("monocular.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


if __name__ == "__main__":
    main()
