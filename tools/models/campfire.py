"""Build the camp fire in Blender and export its three parts (pip install bpy):

    python tools/models/campfire.py
    python tools/models/campfire.py --preview DIR

    models/campfire_stones.glb  the ring of field stones, blackened by soot on the inside, round a bed of
                                grey ash with the odd black crumb of charcoal in it
    models/campfire_wood.glb    the wood laid on: split logs and round billets leant together, their bark on,
                                their cut ends pale, the lower ends charred; a few thin sticks of kindling
    models/campfire_coal.glb    what is left when it has burnt down: lumps of charcoal and the black ends
                                of two branches

In the frame of the fire props.Fire builds: its middle on the ground at the origin, Z up, the stones on a
ring of 0.58, the wood leaning in to 0.42 above the middle (props.Fire turns each fire by its own seed)."""
import math
import os
import random
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

STONE, ASH, BARK, CUT, CHAR, KINDLING, COAL = range(7)


def tagged(ob, rid, tone=1.0):
    """Mark an object's vertices with its region (and a tone, so that each stone has its own colour)."""
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    attr = ob.data.attributes.new("tone", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(tone)
    return ob


def rock(co, size, seed):
    """A field stone: a squashed ball, lumpy, its underside flat where it sits in the ground."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1.0, location=(0.0, 0.0, 0.0))
    ob = bpy.context.active_object
    r = random.Random(seed)
    ph = [r.uniform(0.0, 10.0) for _ in range(6)]
    for v in ob.data.vertices:
        p = v.co
        d = 1.0 + 0.16 * math.sin(p.x * 2.3 + ph[0]) * math.sin(p.y * 1.9 + ph[1]) + 0.10 * math.sin(p.z * 3.1 + ph[2]) \
            + 0.05 * math.sin((p.x + p.y) * 5.0 + ph[3])
        # a few flat facets, as a broken stone has
        for k in range(3):
            n = Vector((math.cos(ph[k] * 2.0), math.sin(ph[k] * 2.0), math.sin(ph[k + 3]) * 0.6)).normalized()
            if p.dot(n) > 0.78:
                d = min(d, 0.78 / max(p.dot(n), 1e-3) * 1.02)
        v.co = p * d
        if v.co.z < -0.35:
            v.co.z = -0.35 - (v.co.z + 0.35) * 0.15
    ob.scale = size
    ob.location = co
    return ob


def stones():
    """The ring: eleven field stones of different sizes and shapes, set unevenly, some sunk deeper than others,
    each of its own grey (one browner, one bluer)."""
    r = random.Random(7)
    out = []
    n = 11
    for i in range(n):
        a = i / n * math.tau + r.gauss(0.0, 0.09)
        s = r.uniform(0.10, 0.18)
        rad = 0.58 + r.uniform(-0.05, 0.04)
        flat = r.uniform(0.55, 0.85)
        sink = r.uniform(0.10, 0.32)
        ob = rock((math.cos(a) * rad, math.sin(a) * rad, s * sink),
                  (s * r.uniform(1.0, 1.4), s * r.uniform(0.75, 1.0), s * flat), 100 + i)
        bpy.context.view_layer.update()
        ob.rotation_euler = (r.uniform(-0.15, 0.15), r.uniform(-0.15, 0.15), a + r.uniform(-0.4, 0.4))
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        ob.select_set(False)
        out.append(tagged(ob, STONE, tone=1.0 + i))
    return kit._join(out, "stones")


def ash():
    """The ash bed: a low mound, highest in the middle, ragged at its rim."""
    bm = bmesh.new()
    rings, segs = 8, 28
    centre = bm.verts.new((0.0, 0.0, 0.055))
    prev = None
    rows = []
    for i in range(1, rings + 1):
        t = i / rings
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            rr = 0.52 * t * (1.0 + (0.08 * math.sin(a * 5.0 + 1.0) + 0.05 * math.sin(a * 11.0)) * t)
            z = 0.055 * (1.0 - t ** 1.6) + 0.006 * math.sin(a * 7.0 + t * 9.0) * (1.0 - t) + 0.004
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rows.append(row)
    for k in range(segs):
        bm.faces.new((centre, rows[0][k], rows[0][(k + 1) % segs]))
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("ash")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("ash", me)
    bpy.context.scene.collection.objects.link(ob)
    for f in ob.data.polygons:                      # (it faces up)
        if f.normal.z < 0.0:
            f.flip()
    return tagged(ob, ASH)


def crumbs(n, seed, rmax, size, zbase):
    """Lumps of charcoal: broken, angular bits of burnt wood, longer along the grain."""
    r = random.Random(seed)
    out = []
    for i in range(n):
        a = r.uniform(0.0, math.tau)
        d = math.sqrt(r.uniform(0.0, 1.0)) * rmax
        s = r.uniform(*size)
        z = zbase + 0.055 * (1.0 - (d / 0.52) ** 1.6) if d < 0.52 else zbase
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1.0, location=(0.0, 0.0, 0.0))
        ob = bpy.context.active_object
        ph = [r.uniform(0.0, 10.0) for _ in range(4)]
        for v in ob.data.vertices:
            p = v.co
            k = 1.0 + 0.22 * math.sin(p.x * 3.1 + ph[0]) * math.sin(p.y * 2.7 + ph[1]) + 0.12 * math.sin(p.z * 4.0 + ph[2])
            # a cut face or two, as where a stick broke across the grain
            if p.x > 0.7:
                k = min(k, 0.7 / max(p.x, 1e-3))
            v.co = p * k
        ob.scale = (s * r.uniform(1.2, 2.0), s * r.uniform(0.6, 0.9), s * r.uniform(0.45, 0.65))
        ob.location = (math.cos(a) * d, math.sin(a) * d, z + s * 0.22)
        ob.rotation_euler = (r.uniform(-0.3, 0.3), r.uniform(-0.3, 0.3), r.uniform(0.0, math.tau))
        bpy.context.view_layer.objects.active = ob
        ob.select_set(True)
        bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
        ob.select_set(False)
        out.append(ob)
    return out


def log(p0, p1, radius, split, seed, sides=10):
    """A billet of firewood from p0 to p1: round with its bark, or split (a wedge, two faces of bare wood).
    Regions: the bark, the bare wood (cut ends, split faces). Returns (bark, bare) objects."""
    r = random.Random(seed)
    a, b = Vector(p0), Vector(p1)
    d = (b - a)
    ln = d.length
    d.normalize()
    side = d.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 1e-3:
        side = Vector((1.0, 0.0, 0.0))
    side.normalize()
    up = side.cross(d).normalized()
    twist = r.uniform(0.0, math.tau)
    bm = bmesh.new()
    n = 6
    rows = []
    # the ring: round, or a wedge (a sector of a round: two straight split faces)
    if split:
        arc = math.radians(r.uniform(110.0, 160.0))
        ring2d = [(0.0, 0.0)]
        for k in range(sides + 1):
            t = -arc / 2 + arc * k / sides
            ring2d.append((math.cos(t) * radius * 1.6, math.sin(t) * radius * 1.6))
        cx = sum(p[0] for p in ring2d) / len(ring2d)
        ring2d = [(x - cx, y) for x, y in ring2d]
        bark_idx = set(range(1, sides + 2))
    else:
        ring2d = [(math.cos(k / sides * math.tau) * radius, math.sin(k / sides * math.tau) * radius) for k in range(sides)]
        bark_idx = set(range(sides))
    m = len(ring2d)
    for i in range(n + 1):
        t = i / n
        c = a + (b - a) * t
        wob = 1.0 + 0.05 * math.sin(t * 7.0 + seed)
        row = []
        for k, (x, y) in enumerate(ring2d):
            ca, sa = math.cos(twist), math.sin(twist)
            xx, yy = (x * ca - y * sa) * wob, (x * sa + y * ca) * wob
            bumpy = 1.0 + (0.06 * math.sin(k * 2.1 + i * 1.7 + seed) if k in bark_idx else 0.0)
            row.append(bm.verts.new(c + side * xx * bumpy + up * yy * bumpy))
        rows.append(row)
    for r0, r1 in zip(rows[:-1], rows[1:]):
        for k in range(m):
            bm.faces.new((r0[k], r0[(k + 1) % m], r1[(k + 1) % m], r1[k]))
    bm.faces.new(list(reversed(rows[0])))
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    # which vertices are bark: those of the bark points (the split faces and the ends are bare wood: the
    # ends are told apart in paint by how near the vertex lies to the log's axis, see below)
    me = bpy.data.meshes.new("log")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("log", me)
    bpy.context.scene.collection.objects.link(ob)
    # duplicate the end rings' vertices are shared; split faces read pale if their vertex is not bark
    reg = ob.data.attributes.new("region", "FLOAT", "POINT")
    for v in ob.data.vertices:
        k = v.index % m
        reg.data[v.index].value = float(BARK if k in bark_idx else CUT)
    # the ends: a separate cap of bare wood, a little proud, so that the end grain reads pale
    caps = []
    for c, sgn in ((a, -1.0), (b, 1.0)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=sides, radius=radius * (0.92 if not split else 0.5), depth=0.004,
                                            location=c + d * sgn * 0.001)
        cap = bpy.context.active_object
        cap.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
        if split:
            cap.location = c + d * sgn * 0.001 + (side * math.cos(twist) + up * math.sin(twist)) * radius * 0.5
        caps.append(tagged(kit._join([cap], "cap"), CUT))
    return [ob] + caps


def wood():
    r = random.Random(3)
    out = []
    n = 6
    for i in range(n):
        a = i / n * math.tau + 0.3 + r.gauss(0.0, 0.08)
        rad = r.uniform(0.38, 0.46)
        p0 = (math.cos(a) * rad, math.sin(a) * rad, 0.05)
        p1 = (-math.cos(a) * 0.07, -math.sin(a) * 0.07, r.uniform(0.40, 0.48))
        out += log(p0, p1, r.uniform(0.045, 0.060), split=(i % 2 == 0), seed=i * 13 + 1)
    for i in range(7):                                  # kindling in the middle
        a = r.uniform(0.0, math.tau)
        rad = r.uniform(0.16, 0.26)
        p0 = (math.cos(a) * rad, math.sin(a) * rad, 0.06)
        p1 = (-math.cos(a) * 0.02, -math.sin(a) * 0.02, r.uniform(0.22, 0.30))
        bpy.ops.mesh.primitive_cylinder_add(vertices=5, radius=r.uniform(0.008, 0.013), depth=(Vector(p1) - Vector(p0)).length,
                                            location=(Vector(p0) + Vector(p1)) * 0.5)
        k = bpy.context.active_object
        k.rotation_euler = (Vector(p1) - Vector(p0)).to_track_quat("Z", "Y").to_euler()
        out.append(tagged(kit._join([k], "kindling"), KINDLING))
    for c in crumbs(12, 41, 0.24, (0.022, 0.040), 0.0):    # embers in the bed (gone with the wood when it is out)
        out.append(tagged(c, COAL))
    return kit._join(out, "wood")


def coal():
    out = crumbs(14, 21, 0.38, (0.03, 0.07), 0.0)
    for a in (0.9, 3.6):                                # the black ends of two branches
        p0 = Vector((math.cos(a) * 0.42, math.sin(a) * 0.42, 0.05))
        p1 = Vector((math.cos(a) * 0.08, math.sin(a) * 0.08, 0.09))
        out += log(p0, p1, 0.034, split=False, seed=int(a * 10))
    return kit._join(out, "coal")


def paint(ob, part):
    me = ob.data
    reg = me.attributes["region"].data if "region" in me.attributes else None
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        rid = int(round(reg[v.index].value)) if reg is not None else COAL
        tone = me.attributes["tone"].data[v.index].value if "tone" in me.attributes else 0.0
        rr = math.hypot(p.x, p.y)
        if part == "stones":
            if rid == STONE:
                tr = random.Random(int(tone) * 31 + 5)
                base = (0.36 * tr.uniform(0.85, 1.15),) * 3
                hue = tr.choice(((1.06, 1.0, 0.90), (0.95, 0.98, 1.06), (1.0, 1.0, 1.0), (1.0, 0.99, 0.95)))
                k = 0.78 + 0.34 * noise(p, 18.0, 1.3 + tone)
                speck = noise(p, 120.0, 4.4 + tone)
                c = tuple(base[j] * hue[j] * k * (0.94 + 0.12 * speck) for j in range(3))
                if noise(p, 9.0, 8.8 + tone) > 0.64 and p.z > 0.06:          # lichen on the upper outer sides
                    c = (c[0] * 0.96, c[1] * 1.10, c[2] * 0.78)
                # soot: on the inside of the ring and low down, where the flames lick
                soot = max(0.0, min(1.0, (0.60 - rr) / 0.10)) * (0.7 + 0.3 * noise(p, 40.0, 2.0))
                c = tuple(x * (1.0 - 0.80 * soot) + 0.03 * soot for x in c)
                if p.z < 0.025:                                               # earth on the foot
                    c = (c[0] * 0.75, c[1] * 0.68, c[2] * 0.58)
            elif rid == ASH:
                k = noise(p, 30.0, 5.5)
                g = 0.22 + 0.12 * k
                c = (g, g * 0.97, g * 0.94)
                if rr < 0.28:                                   # burnt darker in the middle
                    c = tuple(x * (0.55 + 0.45 * rr / 0.28) for x in c)
            else:
                c = (0.06, 0.06, 0.065)
        else:
            if rid == BARK:
                k = 0.80 + 0.30 * noise(p, 60.0, 3.1)
                c = (0.30 * k, 0.24 * k, 0.18 * k)
                if noise(p, 300.0, 1.0) > 0.70:
                    c = (c[0] * 0.65, c[1] * 0.65, c[2] * 0.65)    # cracks in the bark
            elif rid in (CUT, KINDLING):
                k = 0.85 + 0.2 * noise(p, 200.0, 6.2)
                c = (0.62 * k, 0.50 * k, 0.34 * k) if rid == CUT else (0.48 * k, 0.40 * k, 0.30 * k)
            else:                                               # embers: glowing, black at their edges
                k = noise(p, 70.0, 7.3)
                c = (0.30 + 0.55 * k, 0.07 + 0.16 * k * k, 0.02) if part == "wood" else \
                    (0.05 + 0.06 * k, 0.05 + 0.055 * k, 0.05 + 0.05 * k)
            if part == "coal":
                # all charred: black, the odd grey of ash on top
                k = noise(p, 160.0, 7.3)
                c = (0.05 + 0.08 * k * k, 0.05 + 0.075 * k * k, 0.05 + 0.07 * k * k)
            else:
                # the lower ends, in the fire, are charred; higher up only scorched
                char = max(0.0, min(1.0, (0.30 - rr) / 0.22))
                char = max(char, max(0.0, min(1.0, (0.20 - p.z) / 0.14)) * max(0.0, min(1.0, (0.34 - rr) / 0.1)))
                if rid != COAL:
                    c = tuple(x * (1.0 - 0.88 * char) + 0.035 * char for x in c)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def finish(ob, name, folder):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles -> %s" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    kit.clear()
    s = kit._join([stones(), ash()] + [tagged(c, COAL) for c in crumbs(9, 5, 0.40, (0.015, 0.03), 0.0)], "campfire_stones")
    paint(s, "stones")
    w = wood()
    paint(w, "wood")
    if folder:
        preview(folder, [s, w], "campfire")
    finish(s, "campfire_stones", folder)
    finish(w, "campfire_wood", folder)
    kit.clear()
    s = kit._join([stones(), ash()], "campfire_stones")
    paint(s, "stones")
    c = coal()
    paint(c, "coal")
    if folder:
        preview(folder, [s, c], "campfire_cold")
    finish(c, "campfire_coal", folder)


def preview(folder, obs, label):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    for ob in obs:
        preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 700, 500
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.20, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 40
    sc.collection.objects.link(cam)
    sc.camera = cam
    for view, pos, at in (("side", (1.6, -1.4, 0.9), (0.0, 0.0, 0.15)), ("top", (0.4, -0.5, 1.9), (0.0, 0.0, 0.0))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (label, view))
        bpy.ops.render.render(write_still=True)
    for ob in obs:
        ob.data.materials.clear()


if __name__ == "__main__":
    main()
