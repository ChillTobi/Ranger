"""Build the ranger's hunting knife in Blender and export it to models/knife.glb (pip install bpy):

    python tools/models/knife.py
    python tools/models/knife.py --preview DIR

A plain working knife, not a fighting one: no guard, one edge. A blade of about 18 cm with a straight
spine that drops gently to the point and a curved belly, ground flat on both sides down to a narrow honed
edge; the steel dark with a patina, mottled grey and brown, darker along the spine, bright only along the
edge where it is sharpened. A full tang between two scales of wood (the steel shows along the handle's
back and belly), two brass pins and a hole for a lanyard.

It lies in the frame of the knife the game builds from code (items.build_knife), so the hands, the belt,
the ground and the pack's pictures all take it as it is: the grip at the hand (Y about 0), the blade along
+Y, the edge to -Z, the spine to +Z, the flats facing +X and -X."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402

OUT = os.path.join(kit.ROOT, "models", "knife.glb")

# the blade: from the heel (where it leaves the handle) to the point
HEEL, TIP = 0.058, 0.236
BLADE = 0.0034                      # the spine's thickness at the heel
STEEL = (0.47, 0.47, 0.46)
WOOD = (0.48, 0.30, 0.16)
BRASS = (0.70, 0.55, 0.28)


def blade_profile(t):
    """At t (0 heel .. 1 point): the spine's height, the edge's height, and how thick the spine is."""
    y = HEEL + (TIP - HEEL) * t
    # the spine: straight, then dropping gently to the point; the edge: straight, then a belly sweeping up to
    # it (each as a smooth curve, meeting at the point)
    tip_z = 0.0045
    d = max(0.0, (t - 0.60) / 0.40)
    spine = 0.0118 - 0.0012 * t
    spine = spine + (tip_z - (0.0118 - 0.0012)) * d ** 1.8 if d > 0 else spine
    e = max(0.0, (t - 0.42) / 0.58)
    belly = -0.0150 + (tip_z + 0.0150) * (0.55 * e * e + 0.45 * e ** 4) if e > 0 else -0.0150   # (meets the point at a slant)
    thick = BLADE * (1.0 - 0.75 * t ** 1.4)
    return y, spine, belly, thick


def blade():
    """The blade, section by section: the spine (square, thick), the flats ground down from just under the
    spine to a narrow bevel, the bevel, and the edge."""
    bm = bmesh.new()
    n = 90
    rows = []
    for i in range(n + 1):
        t = min(i / n, 0.997)                               # (the last section a little short of the point: it is drawn into it)
        y, zs, ze, th = blade_profile(t)
        h = max(zs - ze, 1e-5)
        zg = ze + h * 0.86                                  # where the flat grind starts below the spine
        zb = ze + min(0.0016, h * 0.3)                      # where the honed bevel starts above the edge
        tb = th * 0.16 * min(1.0, h / 0.006)                # the thickness there (to nothing at the point)
        # round the section: spine right, grind right, bevel right, edge, bevel left, grind left, spine left
        sec = [(th * 0.5, zs), (th * 0.5, zg), (tb * 0.5, zb), (0.0, ze), (-tb * 0.5, zb), (-th * 0.5, zg), (-th * 0.5, zs)]
        # (more points on the flats, so the patina can be painted on them)
        full = []
        for (x0, z0), (x1, z1), k in zip(sec, sec[1:] + sec[:1], (2, 6, 1, 1, 6, 2, 1)):
            for j in range(k):
                full.append((x0 + (x1 - x0) * j / k, z0 + (z1 - z0) * j / k))
        rows.append([bm.verts.new((x, y, z)) for x, z in full])
    m = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    bm.faces.new(list(reversed(rows[0])))
    # the point: the last section drawn together into one point at the very tip
    _y, zs, ze, _th = blade_profile(1.0)
    bmesh.ops.pointmerge(bm, verts=rows[-1], merge_co=Vector((0.0, TIP, zs)))
    me = bpy.data.meshes.new("blade")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("blade", me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def handle():
    """The handle: an oval in section, fuller in the middle of the grip, a little dropped and swelled at the
    butt, lofted along Y and smoothed (a subdivision surface)."""
    bm = bmesh.new()
    stations = [(-0.066, 0.0060, 0.0075, -0.0020), (-0.064, 0.0090, 0.0125, -0.0018), (-0.058, 0.0105, 0.0150, -0.0015),
                (-0.040, 0.0112, 0.0150, -0.0008), (-0.015, 0.0118, 0.0152, 0.0000), (0.012, 0.0114, 0.0146, 0.0005),
                (0.036, 0.0106, 0.0136, 0.0005), (0.050, 0.0100, 0.0132, 0.0004), (0.058, 0.0096, 0.0130, 0.0004),
                (0.060, 0.0060, 0.0090, 0.0000)]
    segs = 28
    rings = []
    for y, rx, rz, zc in stations:
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            c, s = math.cos(a), math.sin(a)
            # (a slightly squared oval: flatter sides, rounded back and belly)
            x = rx * math.copysign(abs(c) ** 0.8, c)
            z = zc + rz * math.copysign(abs(s) ** 0.9, s)
            ring.append(bm.verts.new((x, y, z)))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            bm.faces.new((a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs]))
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])
    me = bpy.data.meshes.new("handle")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("handle", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    sub = ob.modifiers.new("smooth", "SUBSURF")
    sub.levels = 2
    bpy.ops.object.modifier_apply(modifier=sub.name)
    return ob


def surface_x(handle, y, z):
    """Where the handle's surface is at (y, z), from its side (+x): a ray cast from outside."""
    from mathutils.bvhtree import BVHTree
    deps = bpy.context.evaluated_depsgraph_get()
    tree = BVHTree.FromObject(handle, deps)
    hit = tree.ray_cast(Vector((0.05, y, z)), Vector((-1.0, 0.0, 0.0)))
    return hit[0].x if hit[0] is not None else 0.011


def pins(handle):
    """Two brass pins through the scales and an eyelet for the lanyard, each ground flush with the wood (their
    ends lie in the handle's own surface, measured on it)."""
    out = []
    for y, z, r in ((-0.040, 0.0, 0.0026), (0.030, 0.0, 0.0026), (-0.057, -0.003, 0.0040)):
        half = surface_x(handle, y, z) + 0.00008           # (a hair out of the wood, so that it shows)
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=2.0 * half, location=(0.0, y, z),
                                            rotation=(0.0, math.radians(90.0), 0.0))
        pin = bpy.context.active_object
        if r > 0.003:                                       # the eyelet: a hole through the middle
            bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r * 0.55, depth=2.0 * half + 0.004,
                                                location=(0.0, y, z), rotation=(0.0, math.radians(90.0), 0.0))
            hole = bpy.context.active_object
            bo = pin.modifiers.new("hole", "BOOLEAN")
            bo.operation = "DIFFERENCE"
            bo.object = hole
            bpy.context.view_layer.objects.active = pin
            bpy.ops.object.modifier_apply(modifier=bo.name)
            bpy.data.objects.remove(hole)
            hb = handle.modifiers.new("hole", "BOOLEAN")      # (and through the wood)
            bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r * 0.55, depth=0.05, location=(0.0, y, z),
                                                rotation=(0.0, math.radians(90.0), 0.0))
            hole = bpy.context.active_object
            hb.operation = "DIFFERENCE"
            hb.object = hole
            bpy.context.view_layer.objects.active = handle
            bpy.ops.object.modifier_apply(modifier=hb.name)
            bpy.data.objects.remove(hole)
        out.append(pin)
    return out


def noise(p, s, seed=0.0):
    """A cheap smooth noise for the colours (sums of waves at odd angles)."""
    x, y, z = p.x * s + seed, p.y * s + seed * 0.7, p.z * s - seed * 1.3
    v = (math.sin(x * 1.7 + math.sin(y * 2.3)) + math.sin(y * 1.3 + math.sin(z * 2.9 + x)) +
         math.sin(z * 2.1 + math.sin(x * 1.9 + y * 0.7)) + 0.5 * math.sin((x + y - z) * 3.7))
    return 0.5 + v / 7.0


def paint(ob, kind):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        if kind == "blade":
            t = (p.y - HEEL) / (TIP - HEEL)
            _y, zs, ze, th = blade_profile(min(max(t, 0.0), 1.0))
            up = (p.z - ze) / max(zs - ze, 1e-5)            # 0 at the edge .. 1 at the spine
            # the patina: mottled grey-blue and brown, darker towards the spine and on the flat near the handle
            n1, n2 = noise(p, 260.0, 1.3), noise(p, 900.0, 4.1)
            base = 0.34 + 0.12 * n1 - 0.08 * up - 0.05 * (1.0 - t) * up
            c = (base * (0.96 + 0.20 * n2), base * (0.96 + 0.08 * n2), base * (0.98 - 0.08 * n2))
            if n1 > 0.62:                                   # spots of brown where it once rusted
                k = min(1.0, (n1 - 0.62) * 5.0)
                c = (c[0] * (1.0 + 0.25 * k), c[1] * (1.0 + 0.05 * k), c[2] * (1.0 - 0.15 * k))
            if up > 0.92:                                   # the spine, worn smoother
                c = (c[0] * 1.08, c[1] * 1.08, c[2] * 1.08)
            # the honed edge, all the way to the point: the bevel (as blade() builds it) and a hair above it
            h = max(zs - ze, 1e-5)
            if p.z <= ze + min(0.0016, h * 0.3) + 0.00025:
                c = (0.70, 0.71, 0.72)
        elif kind == "handle":
            if abs(p.x) < 0.0016:                           # the tang, showing along the back and the belly
                c = (0.30, 0.29, 0.28)
            else:
                grain = 0.5 + 0.5 * math.sin(p.y * 900.0 + 14.0 * noise(p, 120.0, 2.2) + p.z * 260.0)
                k = 0.80 + 0.22 * grain + 0.10 * noise(p, 400.0, 6.0)
                c = (WOOD[0] * k, WOOD[1] * k, WOOD[2] * k)
                if p.y < -0.060 or p.y > 0.055:             # the ends, a little darker (oiled end grain)
                    c = (c[0] * 0.8, c[1] * 0.8, c[2] * 0.8)
        else:
            c = BRASS
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def main():
    args = sys.argv[1:]
    kit.clear()
    b = blade()
    paint(b, "blade")
    h = handle()
    paint(h, "handle")
    ps = pins(h)
    for pnt in ps:
        bpy.context.view_layer.objects.active = pnt
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        paint(pnt, "brass")
    for ob in (b, h):
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth()
    knife = kit._join([b, h] + ps, "Knife")
    # (the blade's flats and its edge stay crisp: sharp where the faces meet at more than 35 degrees)
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], knife)
    bpy.ops.object.select_all(action="DESELECT")
    knife.select_set(True)
    bpy.context.view_layer.objects.active = knife
    if knife.modifiers:
        for m in list(knife.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("knife.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in knife.data.polygons), OUT))


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 700, 300
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.20, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(10)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 70
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos in (("side", (0.74, 0.085, 0.02)), ("three", (0.44, 0.27, 0.36)), ("tip", (0.18, TIP - 0.03, 0.01)),
                       ("tip_edge", (0.10, TIP - 0.04, -0.09))):
        cam.location = pos
        at = (0.0, 0.085, 0.0) if not label.startswith("tip") else (0.0, TIP - 0.03, -0.004)
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "knife_%s.png" % label)
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
