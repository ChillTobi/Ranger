"""Build the smith's hammer and the anvil in Blender and export them to models/hammer.glb and models/anvil.glb
(pip install bpy):

    python tools/models/smithy.py [--preview DIR]

The hammer: an ash handle about 34 cm long and an iron head across its top, a flat square face on one side
and a wedge-shaped peen on the other, held by a wedge; in the frame of the woodsman's axe (the handle along
+Y, the hand at the origin, the face towards -Z).

The anvil: a London-pattern anvil of dark iron, about 50 cm long, with a bright, worn face, a rounded horn,
a square heel with its hardy hole, a narrow waist and four feet, set on a thick, round stump of oak bound
with an iron band. Its origin is on the ground under the middle of the stump; the face is 0.74 m high.

The game's axes and size: metres, Z up."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

ASH = (0.62, 0.46, 0.28)
OAK = (0.40, 0.27, 0.15)
IRON = (0.22, 0.23, 0.25)
IRON_DARK = (0.14, 0.15, 0.16)
BRIGHT = (0.62, 0.63, 0.66)
STUMP_H = 0.42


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
        c = fn(v.co, v.normal)
        col.data[v.index].color = (min(max(c[0], 0.0), 1.0), min(max(c[1], 0.0), 1.0), min(max(c[2], 0.0), 1.0), 1.0)


def iron(base, bright_up=None):
    def f(p, n):
        k = 0.80 + 0.30 * noise(p, 160.0, 2.6)
        c = [base[0] * k, base[1] * k, base[2] * k]
        if noise(p, 60.0, 8.1) > 0.70:
            c = [c[0] * 1.15 + 0.05, c[1] * 0.88, c[2] * 0.72]                # rust
        if bright_up is not None and n.z > 0.85 and p.z > bright_up:
            c = [BRIGHT[0] * k, BRIGHT[1] * k, BRIGHT[2] * k]                 # the worn face
        return c
    return f


def wood(base, along="y"):
    def f(p, n):
        if along == "y":
            grain = math.sin(math.atan2(p.z, p.x) * 9.0 + 3.0 * noise(p, 40.0, 1.3) + p.y * 4.0)
        else:                                                                    # the stump: rings on top
            r = math.hypot(p.x, p.y)
            grain = math.sin(r * 260.0 + 2.0 * noise(p, 30.0, 2.0)) if n.z > 0.8 else \
                math.sin(math.atan2(p.y, p.x) * 14.0 + 3.0 * noise(p, 20.0, 1.0))
        k = 0.84 + 0.12 * grain + 0.08 * noise(p, 300.0, 5.0)
        return [base[0] * k, base[1] * k, base[2] * k]
    return f


def tube(name, rings, segs, fn, axis="y"):
    """A round body from (t, rx, rz) rings along `axis` (y: the ring in x, z; z: the ring in x, y)."""
    bm = bmesh.new()
    rows = []
    for t, rx, rz in rings:
        row = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            if axis == "y":
                row.append(bm.verts.new((rx * math.cos(a), t, rz * math.sin(a))))
            else:
                row.append(bm.verts.new((rx * math.cos(a), rz * math.sin(a), t)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def loft(name, sections, fn, axis="z"):
    """A body through rectangular sections (t, c1, c2, h1, h2): along z the rectangles lie in (x, y) round
    (c1, c2) with half sizes (h1, h2); along x they lie in (y, z). Closed at both ends."""
    bm = bmesh.new()
    rows = []
    for t, c1, c2, h1, h2 in sections:
        row = []
        for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            a, b = c1 + s1 * h1, c2 + s2 * h2
            row.append(bm.verts.new((a, b, t) if axis == "z" else (t, a, b)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def finish(obs, name, bevel=0.0):
    ob = kit._join(obs, name)
    if bevel:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = 1
        m.limit_method = "ANGLE"
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def build_hammer():
    obs = [tube("handle", [(-0.095, 0.0135, 0.0170), (-0.080, 0.0145, 0.0180), (-0.060, 0.0122, 0.0155),
                           (0.120, 0.0110, 0.0140), (0.235, 0.0120, 0.0150)], 12, wood(ASH))]
    y0 = 0.225
    # the head across the top of the handle: the face towards -Z, the peen towards +Z (a wedge across X)
    head = [(-0.062, 0.0, y0, 0.0165, 0.0165), (-0.050, 0.0, y0, 0.0175, 0.0175), (-0.020, 0.0, y0, 0.0150, 0.0150),
            (0.020, 0.0, y0, 0.0150, 0.0150), (0.040, 0.0, y0, 0.0150, 0.0130), (0.062, 0.0, y0, 0.0160, 0.0030)]
    obs.append(loft("head", head, iron(IRON), axis="z"))
    # (the face itself, worn bright)
    obs.append(loft("face", [(-0.064, 0.0, y0, 0.0160, 0.0160), (-0.062, 0.0, y0, 0.0165, 0.0165)],
                    lambda p, n: BRIGHT, axis="z"))
    obs.append(loft("wedge", [(-0.004, 0.0, y0 + 0.018, 0.003, 0.008), (0.004, 0.0, y0 + 0.018, 0.003, 0.008)],
                    iron(IRON_DARK), axis="z"))
    ob = finish(obs, "Hammer")
    # the loft along z was built with the handle's y in its second centre: turn y0 into the right place
    return ob


def build_anvil():
    obs = []
    # the stump of oak, a little wider at the foot, bound with an iron band near the top
    obs.append(tube("stump", [(0.0, 0.215, 0.205), (0.03, 0.205, 0.195), (STUMP_H - 0.02, 0.190, 0.182),
                              (STUMP_H, 0.186, 0.178)], 20, wood(OAK, along="z"), axis="z"))
    obs.append(tube("band", [(STUMP_H - 0.075, 0.193, 0.185), (STUMP_H - 0.073, 0.197, 0.189),
                             (STUMP_H - 0.045, 0.197, 0.189), (STUMP_H - 0.043, 0.193, 0.185)], 20, iron(IRON_DARK),
                    axis="z"))
    z = STUMP_H
    # the feet and the base
    obs.append(loft("base", [(z, 0.0, 0.0, 0.135, 0.085), (z + 0.05, 0.0, 0.0, 0.115, 0.070),
                             (z + 0.09, 0.0, 0.0, 0.070, 0.050)], iron(IRON)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            obs.append(loft("foot", [(z, sx * 0.125, sy * 0.075, 0.028, 0.022), (z + 0.035, sx * 0.105, sy * 0.062, 0.022, 0.018)],
                            iron(IRON)))
    # the waist, up to the body
    obs.append(loft("waist", [(z + 0.09, 0.0, 0.0, 0.070, 0.050), (z + 0.16, 0.0, 0.0, 0.055, 0.040),
                              (z + 0.22, 0.0, 0.0, 0.095, 0.052)], iron(IRON)))
    # the body: from the heel (+X, square) to where the horn begins (-X); the face on top
    top = 0.74
    obs.append(loft("body", [(0.215, 0.0, top - 0.050, 0.045, 0.040), (0.200, 0.0, top - 0.055, 0.050, 0.045),
                             (0.0, 0.0, top - 0.060, 0.052, 0.060), (-0.120, 0.0, top - 0.055, 0.050, 0.055)],
                    iron(IRON, bright_up=top - 0.003), axis="x"))
    # the horn: round, tapering and rising a little to its point
    bm_rings = []
    n = 8
    for k in range(n + 1):
        t = k / n
        x = -0.120 - 0.17 * t
        r = 0.048 * (1.0 - t) ** 0.85 + 0.004
        zc = top - 0.050 - 0.010 * t + 0.008 * math.sin(t * math.pi)
        bm_rings.append((x, r, zc))
    bm = bmesh.new()
    rows = []
    segs = 14
    for x, r, zc in bm_rings:
        rows.append([bm.verts.new((x, r * math.cos(2 * math.pi * i / segs), zc + r * math.sin(2 * math.pi * i / segs)))
                     for i in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    horn = _mesh(bm, "horn")
    paint(horn, iron(IRON))
    obs.append(horn)
    # the hardy hole and the pritchel hole in the heel: dark squares just above the face
    obs.append(loft("hardy", [(top - 0.002, 0.160, 0.0, 0.012, 0.012), (top + 0.0005, 0.160, 0.0, 0.012, 0.012)],
                    lambda p, n: (0.03, 0.03, 0.03)))
    obs.append(loft("pritchel", [(top - 0.002, 0.120, 0.0, 0.006, 0.006), (top + 0.0005, 0.120, 0.0, 0.006, 0.006)],
                    lambda p, n: (0.03, 0.03, 0.03)))
    return finish(obs, "Anvil")


def preview(folder, obs):
    from mathutils import Euler, Vector
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 520, 420
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for ob in obs:
        preview_material(ob)
    views = {"Hammer": (Vector((0.0, 0.08, 0.0)), (0.55, -0.25, 0.30)),
             "Anvil": (Vector((0.0, 0.0, 0.45)), (1.3, -1.5, 1.2))}
    for ob in obs:
        for o in obs:
            o.hide_render = o is not ob
        aim, pos = views[ob.name]
        cam.location = pos
        cam.rotation_euler = (aim - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s.png" % ob.name.lower())
        bpy.ops.render.render(write_still=True)


def export(ob, name):
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))


def main():
    args = sys.argv[1:]
    kit.clear()
    hammer = build_hammer()
    anvil = build_anvil()
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], [hammer, anvil])
    export(hammer, "hammer")
    export(anvil, "anvil")


if __name__ == "__main__":
    main()
