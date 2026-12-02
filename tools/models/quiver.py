"""Build the quiver the archers carry on their backs (the ranger, Garrick, Lilly, the bandits' and the orcs'
archers) in Blender and export it to models/quiver.glb (pip install bpy):

    python tools/models/quiver.py
    python tools/models/quiver.py --preview DIR

A tube of stiff leather, a little wider at the mouth, stitched up its back, with a rim of rawhide rolled
round the mouth, a round base sewn on, two tooled bands, and a loop where the strap is fastened; six arrows
stand in it, their fletching out of the mouth (a red cock feather on each, the others grey), some leaning
more than others.

In its own frame, as humanoid.py lays the quiver built in code: its base at the origin, standing along +Z,
0.50 high (it is turned and set on the back there, and the strap is drawn there). Kept light: it is on
every archer."""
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

from game.figure import MAT  # noqa: E402

H = 0.50
BODY, RIM, BASE, BAND, STITCH, LOOP, SHAFT, RED, GREY = range(9)


def tagged(ob, rid):
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def lathe_z(profile, segs, name, caps=(True, True), squash=1.0):
    """A body of revolution about Z: profile [(z, radius)] from the bottom up; squash: how much less deep (y)
    than wide (x) it is."""
    bm = bmesh.new()
    rows = []
    for z, r in profile:
        rows.append([bm.verts.new((r * math.cos(k / segs * math.tau), r * squash * math.sin(k / segs * math.tau), z))
                     for k in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    if caps[0]:
        bm.faces.new(list(reversed(rows[0])))
    if caps[1]:
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def radius(z):
    return 0.050 + 0.008 * (z / H)


def body():
    """The leather tube: open at the top (its inner wall dark), the base below."""
    prof = [(0.008, radius(0.008) - 0.004), (0.016, radius(0.016))] + [(z, radius(z)) for z in (0.10, 0.20, 0.30, 0.40, H - 0.012)]
    outer = lathe_z(prof, 20, "outer", caps=(True, False), squash=0.88)
    inner = lathe_z([(0.03, radius(0.03) - 0.004), (H - 0.012, radius(H) - 0.004)], 20, "inner", caps=(False, False), squash=0.88)
    for f in inner.data.polygons:
        f.flip()
    return tagged(kit._join([outer, inner], "body"), BODY)


def rim():
    """Rawhide rolled round the mouth, and the base's seam."""
    out = []
    for z, r, rr in ((H - 0.010, radius(H) + 0.0005, 0.0055), (0.012, radius(0.012) + 0.0003, 0.0040)):
        bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=rr, major_segments=24, minor_segments=6,
                                         location=(0.0, 0.0, z))
        t = bpy.context.active_object
        t.scale = (1.0, 0.88, 1.0)
        out.append(t)
    return tagged(kit._join(out, "rim"), RIM)


def bands():
    out = []
    for z in (0.12, 0.36):
        out.append(lathe_z([(z - 0.012, radius(z) + 0.0004), (z - 0.010, radius(z) + 0.0018), (z + 0.010, radius(z) + 0.0018),
                            (z + 0.012, radius(z) + 0.0004)], 20, "band", caps=(False, False), squash=0.88))
    return tagged(kit._join(out, "bands"), BAND)


def stitches():
    """The seam up the back (the side towards the archer's back is -Y here)."""
    out = []
    for k in range(22):
        z = 0.03 + (H - 0.06) * k / 21
        r = radius(z) * 0.88 + 0.0008
        bpy.ops.mesh.primitive_uv_sphere_add(segments=6, ring_count=4, radius=1.0, location=(0.0, -r, z))
        s = bpy.context.active_object
        s.scale = (0.0035, 0.0010, 0.0014)
        out.append(s)
    return tagged(kit._join(out, "stitches"), STITCH)


def loop():
    """A leather loop high on the side, where the strap is fastened."""
    bpy.ops.mesh.primitive_torus_add(major_radius=0.012, minor_radius=0.0035, major_segments=12, minor_segments=5,
                                     location=(radius(0.42) + 0.006, 0.0, 0.42), rotation=(math.radians(90.0), 0.0, 0.0))
    return tagged(kit._join([bpy.context.active_object], "loop"), LOOP)


def arrows():
    """Six arrows standing in the quiver: shafts from inside it, the fletching out of the mouth."""
    shafts, reds, greys = [], [], []
    rng = [(0.020, 0.015, 3.0, 0.0), (-0.018, 0.020, -4.0, 70.0), (0.004, -0.022, 2.0, 140.0), (0.024, -0.010, 6.0, 200.0),
           (-0.022, -0.012, -5.0, 260.0), (-0.004, 0.006, 1.0, 320.0)]
    for i, (x, y, lean, spin) in enumerate(rng):
        base = Vector((x, y, 0.06))
        d = Vector((math.sin(math.radians(lean)) * 0.6, math.sin(math.radians(lean)) * 0.4, 1.0)).normalized()
        top = base + d * (0.50 + 0.012 * (i % 3))
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0042, depth=(top - base).length, location=(base + top) * 0.5)
        sh = bpy.context.active_object
        sh.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        shafts.append(sh)
        # the fletching: three vanes along the shaft's top, the red cock feather first
        for k in range(3):
            a = math.radians(spin + 120.0 * k)
            side = Vector((math.cos(a), math.sin(a), 0.0))
            side = (side - d * side.dot(d)).normalized()
            bm = bmesh.new()
            pts = []
            for t, h in ((0.0, 0.004), (0.35, 0.016), (0.72, 0.020), (1.0, 0.006)):
                p = top - d * (0.115 - 0.095 * t)
                pts.append((p + side * 0.004, p + side * (0.004 + h)))
            vs = [(bm.verts.new(a_), bm.verts.new(b_)) for a_, b_ in pts]
            for (a0, b0), (a1, b1) in zip(vs[:-1], vs[1:]):
                bm.faces.new((a0, a1, b1, b0))
            me = bpy.data.meshes.new("vane")
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new("vane", me)
            bpy.context.scene.collection.objects.link(ob)
            sol = ob.modifiers.new("thick", "SOLIDIFY")         # (a thin sheet: seen from both sides)
            sol.thickness = 0.0006
            sol.offset = 0.0
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.modifier_apply(modifier=sol.name)
            (reds if k == 0 else greys).append(ob)
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0050, depth=0.016, location=top - d * 0.006)
        nk = bpy.context.active_object
        nk.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        shafts.append(nk)
    return [tagged(kit._join(shafts, "shafts"), SHAFT), tagged(kit._join(reds, "reds"), RED), tagged(kit._join(greys, "greys"), GREY)]


def paint(ob):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        m = "plain"
        if r == BODY:
            inside = math.hypot(p.x, p.y / 0.88) < radius(p.z) - 0.002
            k = 0.86 + 0.18 * noise(p, 300.0, 2.6)
            k *= 0.94 + 0.10 * min(1.0, p.z / H)                    # (darker low down, rubbed paler near the mouth)
            c, m = ((0.12, 0.08, 0.05) if inside else (0.34 * k, 0.22 * k, 0.12 * k)), "leather"
        elif r == RIM:
            c, m = (0.74, 0.64, 0.46), "leather"
        elif r == BAND:
            c, m = (0.22, 0.14, 0.08), "leather"
        elif r == STITCH:
            c = (0.80, 0.74, 0.60)
        elif r == LOOP:
            c, m = (0.24, 0.16, 0.10), "leather"
        elif r == SHAFT:
            c = (0.80, 0.68, 0.48) if p.z < 0.53 else (0.24, 0.17, 0.11)
        elif r == RED:
            c = (0.70, 0.15, 0.11)
        else:
            c = (0.78, 0.77, 0.74)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def main():
    args = sys.argv[1:]
    kit.clear()
    parts = [body(), rim(), bands(), stitches(), loop()] + arrows()
    q = kit._join(parts, "Quiver")
    paint(q)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(50.0))
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], q)
    bpy.ops.object.select_all(action="DESELECT")
    q.select_set(True)
    bpy.context.view_layer.objects.active = q
    for m in list(q.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    out = os.path.join(kit.ROOT, "models", "quiver.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("quiver.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in q.data.polygons), out))


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 500, 700
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.20, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos, at in (("front", (0.55, 0.80, 0.55), (0.0, 0.0, 0.33)), ("back", (-0.40, -0.85, 0.50), (0.0, 0.0, 0.33)),
                           ("top", (0.20, 0.25, 0.95), (0.0, 0.0, 0.52))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "quiver_%s.png" % label)
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
