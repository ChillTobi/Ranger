"""Build the flare holder (a post with an iron ring a torch is set in) in Blender and export it to
models/flare_holder.glb (pip install bpy):

    python tools/models/holder.py
    python tools/models/holder.py --preview DIR

A post of split oak, grey with weather, adzed into rough flats, its top cut to a slant and its foot dark
with the damp of the ground; near the top an iron band nailed round it, and from the band a forged arm,
square in section, that curls up under a ring of round iron, the ring set at the slant the torch stands in.
A drip of black soot down the post below the ring, where the torches burnt.

In the frame holders.FlareHolder builds: the foot on the ground at the origin (the post goes 0.25 into the
ground), Z up; the ring's middle at (0, 0.065, RING_Z), its axis the torch's: LEAN degrees above the level,
towards +Y."""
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
from game.holders import LEAN, RING_Z  # noqa: E402

POST, IRON, NAIL = range(3)
TOP = RING_Z - 0.09                     # (below the foot of a torch in the ring)
RING_C = Vector((0.0, 0.065, RING_Z))
AXIS = Vector((0.0, math.cos(math.radians(LEAN)), math.sin(math.radians(LEAN))))


def tagged(ob, rid):
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def post():
    """The post: eight rough flats (adzed), a little uneven along its length, the top cut at a slant."""
    segs, n = 8, 16
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        t = i / n
        z = -0.25 + (TOP + 0.02 + 0.25) * t
        r = 0.046 - 0.008 * t
        row = []
        for k in range(segs):
            a = (k + 0.5) / segs * math.tau
            rr = r * (1.0 + 0.06 * math.sin(k * 2.7 + z * 9.0) + 0.04 * math.sin(k * 5.3 - z * 23.0))
            x, y = rr * math.cos(a), rr * math.sin(a)
            zz = z
            if i == n:
                zz = TOP + 0.02 - 0.03 * (y / r + 1.0) * 0.5 - 0.004 * (x / r)       # the slanting cut, falling to -Y
            row.append(bm.verts.new((x, y, zz)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("post")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("post", me)
    bpy.context.scene.collection.objects.link(ob)
    return tagged(ob, POST)


def band_and_nails():
    """An iron band round the post where the arm is fastened, and the heads of the nails in it."""
    out = []
    z0, z1 = RING_Z - 0.19, RING_Z - 0.12
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.0425, depth=z1 - z0, location=(0.0, 0.0, (z0 + z1) * 0.5))
    out.append(bpy.context.active_object)
    iron = tagged(kit._join(out, "band"), IRON)
    nails = []
    for a in (30.0, 150.0, 270.0):
        r = math.radians(a)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=4, radius=1.0,
                                             location=(math.cos(r) * 0.0435, math.sin(r) * 0.0435, (z0 + z1) * 0.5))
        s = bpy.context.active_object
        s.scale = (0.006, 0.006, 0.006)
        nails.append(s)
    return [iron, tagged(kit._join(nails, "nails"), NAIL)]


def square_bar(pts, w, name):
    """A forged bar, square in section, along points (with a twist of its own along the way)."""
    bm = bmesh.new()
    rows = []
    for i, p in enumerate(pts):
        p = Vector(p)
        d = (Vector(pts[min(i + 1, len(pts) - 1)]) - Vector(pts[max(i - 1, 0)])).normalized()
        side = d.cross(Vector((1.0, 0.0, 0.0)))
        if side.length < 1e-3:
            side = d.cross(Vector((0.0, 0.0, 1.0)))
        side.normalize()
        up = d.cross(side).normalized()
        row = []
        for k in range(4):
            a = k / 4 * math.tau + math.pi / 4
            row.append(bm.verts.new(p + (side * math.cos(a) + up * math.sin(a)) * w * 0.7071 * 1.414 * 0.5 * 1.414))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bev = ob.modifiers.new("b", "BEVEL")
    bev.width = w * 0.18
    bev.segments = 1
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bev.name)
    return ob


def arm_and_ring():
    """The forged arm: out of the band, up under the ring, and a curl at its end; and the ring itself."""
    out = []
    # the arm: from the band, out along +Y and up to the ring's lower rim
    lo = RING_C - AXIS * 0.006 + Vector((0.0, -0.022, -0.012))
    pts = [Vector((0.0, 0.040, RING_Z - 0.165)), Vector((0.0, 0.060, RING_Z - 0.150)), Vector((0.0, 0.070, RING_Z - 0.095)),
           Vector((0.0, 0.066, RING_Z - 0.060)), lo + Vector((0.0, 0.010, -0.012)), lo]
    out.append(square_bar(pts, 0.009, "arm"))
    # a brace from higher on the band to the ring's back
    out.append(square_bar([Vector((0.0, 0.038, RING_Z - 0.128)), Vector((0.0, 0.040, RING_Z - 0.06)),
                           RING_C + Vector((0.0, -0.024, 0.006))], 0.007, "brace"))
    # the curl at the foot of the arm, under the band
    curl = []
    for k in range(10):
        a = k / 9 * math.pi * 1.3
        r = 0.016 * (1.0 - k / 14)
        curl.append(Vector((0.0, 0.058 + math.sin(a) * r, RING_Z - 0.170 - (1.0 - math.cos(a)) * r)))
    out.append(square_bar([Vector((0.0, 0.040, RING_Z - 0.165))] + curl, 0.0075, "curl"))
    # the ring: round iron, its axis the torch's
    bpy.ops.mesh.primitive_torus_add(major_radius=0.027, minor_radius=0.0055, major_segments=20, minor_segments=7,
                                     location=RING_C)
    ring = bpy.context.active_object
    ring.rotation_euler = AXIS.to_track_quat("Z", "Y").to_euler()
    out.append(ring)
    return tagged(kit._join(out, "iron"), IRON)


def paint(ob):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        rid = int(round(reg[v.index].value))
        m = "plain"
        if rid == POST:
            # oak gone silver grey with the weather, grain along it, darker cracks
            grain = 0.5 + 0.5 * math.sin(p.z * 60.0 + 8.0 * noise(p, 20.0, 1.1) + math.atan2(p.y, p.x) * 3.0)
            k = 0.82 + 0.14 * grain + 0.10 * noise(p, 70.0, 3.3)
            c = (0.46 * k, 0.43 * k, 0.38 * k)
            if noise(p, 140.0, 5.0) > 0.70:
                c = (c[0] * 0.6, c[1] * 0.6, c[2] * 0.6)
            if p.z < 0.10:                                      # the damp foot, and the earth on it
                s = min(1.0, (0.10 - p.z) / 0.25)
                c = tuple(a * (1.0 - 0.55 * s) + b * 0.55 * s for a, b in zip(c, (0.20, 0.15, 0.10)))
            if p.z > TOP - 0.03:                                # the cut top: paler end grain
                c = (c[0] * 1.12, c[1] * 1.10, c[2] * 1.05)
            # soot run down the post below the ring, on its +Y face
            if p.y > 0.0 and RING_Z - 0.45 < p.z < TOP:
                s = max(0.0, p.y / 0.045) * max(0.0, 1.0 - (RING_Z - 0.10 - p.z) / 0.30) * (0.6 + 0.4 * noise(p, 90.0, 6.6))
                s = min(1.0, max(0.0, s))
                c = tuple(a * (1.0 - 0.75 * s) + 0.04 * s for a in c)
        elif rid == IRON:
            k = noise(p, 400.0, 2.2)
            c = (0.15 + 0.05 * k, 0.14 + 0.04 * k, 0.14 + 0.03 * k)
            if noise(p, 150.0, 4.8) > 0.66:                     # rust
                c = (0.30, 0.17, 0.09)
            if (p - RING_C).length < 0.04:                      # the ring black with soot
                c = (c[0] * 0.55, c[1] * 0.55, c[2] * 0.55)
            m = "metal"
        else:
            c = (0.20, 0.19, 0.18)
            m = "metal"
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def main():
    args = sys.argv[1:]
    kit.clear()
    parts = [post()] + band_and_nails() + [arm_and_ring()]
    ob = kit._join(parts, "FlareHolder")
    paint(ob)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    out = os.path.join(kit.ROOT, "models", "flare_holder.glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("flare_holder.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 500, 600
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.20, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.0
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for view, pos, at in (("whole", (2.6, 1.4, 1.2), (0.0, 0.0, 0.65)), ("top", (0.45, 0.40, 1.50), (0.0, 0.03, 1.25))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "holder_%s.png" % view)
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
