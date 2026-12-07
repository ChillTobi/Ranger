"""Build the rocket tube in Blender and export it to models/launcher.glb (pip install bpy):

    python tools/models/launcher.py [--preview DIR]

A plain wooden pipe about 85 cm long, a bored-out length of ash, open at both ends: a fireworks rocket is
slid in from the back, its guide stick inside, its head sticking out at the front. A leather strip is
wound round its middle where the hand holds it, and a thin lashing of rawhide round each end keeps the
wood from splitting. The mouth is blackened by the blast.

The game's axes and size: metres, Z up. The pipe looks along +Y; the origin is in the hand round the
leather; the pipe's axis runs LAUNCHER_AXIS_Z (0.042) above it."""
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
AXIS_Z = 0.042
WOOD = (0.48, 0.32, 0.17)
LEATHER = (0.30, 0.18, 0.09)
RAWHIDE = (0.62, 0.52, 0.36)
BACK, MOUTH = -0.380, 0.478


def _mesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lathe(profile, name, base, kind, closed=False):
    """A round body along Y from (y, radius) pairs; closed: the last pair joins the first (a wall)."""
    bm = bmesh.new()
    rows = []
    for y, r in profile:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / N), y, AXIS_Z + r * math.sin(2 * math.pi * i / N)))
                     for i in range(N)])
    pairs = list(zip(rows[:-1], rows[1:])) + ([(rows[-1], rows[0])] if closed else [])
    for a, b in pairs:
        for i in range(N):
            j = (i + 1) % N
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, kind, base)
    return ob


def strip(name, y0, y1, turns, width, r, base, kind):
    """A flat strip wound round the pipe in a helix from y0 to y1, a little thick."""
    bm = bmesh.new()
    steps = int(turns * 36)
    rows = []
    for k in range(steps + 1):
        t = k / steps
        a = t * turns * 2 * math.pi
        yc = y0 + (y1 - y0) * t
        row = []
        for dy, dr in ((-width / 2, 0.0), (width / 2, 0.0), (width / 2, 0.0025), (-width / 2, 0.0025)):
            rr = r + dr
            row.append(bm.verts.new((rr * math.cos(a), yc + dy, AXIS_Z + rr * math.sin(a))))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, kind, base)
    return ob


def paint(ob, kind, base):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        ang = math.atan2(p.z - AXIS_Z, p.x)
        if kind == "wood":
            # the grain runs along the pipe, with a knot or two
            grain = math.sin(ang * 13.0 + 2.5 * noise(p, 18.0, 1.1) + 0.6 * math.sin(p.y * 9.0))
            k = 0.84 + 0.11 * grain + 0.10 * noise(p, 260.0, 5.0)
            if noise(p, 30.0, 3.3) > 0.78:
                k *= 0.72
            c = [base[0] * k, base[1] * k, base[2] * k]
            soot = max(0.0, (p.y - 0.40) / 0.078) + max(0.0, (BACK + 0.05 - p.y) / 0.05)
            if math.hypot(p.x, p.z - AXIS_Z) < 0.036:
                soot += 0.8                                                # the bore, black inside
            s = 1.0 - 0.75 * min(soot, 1.0)
            c = [c[0] * s, c[1] * s, c[2] * s]
        else:
            k = 0.85 + 0.15 * noise(p, 200.0, 2.0)
            c = [base[0] * k, base[1] * k, base[2] * k]
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def build():
    obs = []
    # the pipe: a wall from the back to the mouth and back inside, its outside a touch uneven
    outer = [(BACK, 0.0405), (BACK + 0.010, 0.0430), (-0.10, 0.0440), (0.20, 0.0432), (MOUTH - 0.010, 0.0420),
             (MOUTH, 0.0395)]
    inner = [(MOUTH, 0.0345), (MOUTH - 0.020, 0.0340), (BACK + 0.020, 0.0340), (BACK, 0.0355)]
    obs.append(lathe(outer + inner, "pipe", WOOD, "wood", closed=True))
    # the leather strip round the middle, where the hand holds it
    obs.append(strip("grip", -0.095, 0.085, 5.5, 0.030, 0.0442, LEATHER, "leather"))
    # thin rawhide lashings near each end
    for y in (BACK + 0.035, MOUTH - 0.040):
        obs.append(strip("lashing", y - 0.012, y + 0.012, 3.0, 0.007, 0.0432, RAWHIDE, "leather"))
    ob = kit._join(obs, "Launcher")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    ob.location = (0.0, 0.0, 0.0)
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
