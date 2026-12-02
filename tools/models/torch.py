"""Build the torch (the game's "flare": the stick the ranger carries, lights and sets in the holders) in
Blender and export it to models/torch.glb, and what is left of it when it has burnt down to
models/torch_burnt.glb (pip install bpy):

    python tools/models/torch.py
    python tools/models/torch.py --preview DIR

A length of hazel, not quite straight, its bark left on and the stubs of two twigs cut off, the foot cut at
a slant; on its head strips of linen wound thick and soaked in resin, bound at the foot and the middle with
twine, the end of the last strip tucked under. Burnt, the head is a black, cracked stump of charred rag and
the wood below it scorched.

In the frame of the stick the game builds from code (items._build_stick): along +Y, held at the origin, from
-0.10 to the head round 0.385 (where the flame is set: viewmodel.py, holders.py)."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

from game.figure import MAT  # noqa: E402

FOOT, TOP = -0.10, 0.425
HEAD = (0.325, 0.445)                   # the wound head: from, to (Y)
STICK, RAG, TWINE, CHAR = range(4)


def bend(y):
    """The stick is not quite straight: its axis wanders a little (x, z) along Y."""
    return 0.004 * math.sin(y * 7.0 + 0.6), 0.003 * math.sin(y * 9.5 - 0.4)


def tagged(ob, rid):
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def grid_body(rows, segs, name, caps=True):
    """A closed body through rings of points (rows: [[(x, y, z)] * segs])."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rows]
    for a, b in zip(vs[:-1], vs[1:]):
        for k in range(segs):
            bm.faces.new((a[k], a[(k + 1) % segs], b[(k + 1) % segs], b[k]))
    if caps:
        bm.faces.new(list(reversed(vs[0])))
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def stick(top):
    """The hazel stick, bark on, a little uneven, the foot cut at a slant."""
    segs = 12
    rows = []
    n = 26
    for i in range(n + 1):
        y = FOOT + (top - FOOT) * i / n
        r = 0.0135 - 0.0025 * (y - FOOT) / (TOP - FOOT)
        cx, cz = bend(y)
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            rr = r * (1.0 + 0.04 * math.sin(a * 3.0 + y * 40.0))
            yy = y
            if i == 0:                                  # the slanting cut at the foot
                yy = y + 0.012 * math.cos(a)
            ring.append((cx + rr * math.cos(a), yy, cz + rr * math.sin(a)))
        rows.append(ring)
    return tagged(grid_body(rows, segs, "stick"), STICK)


def twig_stubs():
    """Two twigs cut off close to the stick."""
    out = []
    for y, a in ((0.06, 40.0), (0.20, 220.0)):
        cx, cz = bend(y)
        d = (math.cos(math.radians(a)), 0.55, math.sin(math.radians(a)))
        base = (cx, y, cz)
        tip = (cx + d[0] * 0.020, y + d[1] * 0.020, cz + d[2] * 0.020)
        out.append(kit.cone(base, tip, 0.0055, 0.0042, segs=8))
    return [tagged(kit._join(out, "stubs"), STICK)]


def head():
    """Linen strips wound thick round the head: a swelling body with the turns of the strips standing out
    on it, soaked in resin (painted in paint())."""
    segs, n = 20, 30
    rows = []
    y0, y1 = HEAD
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        cx, cz = bend(y)
        # the swelling: thick in the middle, drawn in at both ends; the top rounded over
        r = head_r(t)
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            # the turns: a spiral ridge, each strip's edge a little proud of the one beneath
            turn = (a / math.tau + t * 6.5) % 1.0
            ridge = 0.0030 * (turn ** 2.5)
            lump = 0.0016 * (noise_xyz(math.cos(a), y, math.sin(a)) - 0.5)
            rr = r + ridge + lump
            ring.append((cx + rr * math.cos(a), y, cz + rr * math.sin(a)))
        rows.append(ring)
    return tagged(grid_body(rows, segs, "head"), RAG)


def head_r(t):
    """The radius of the wound head at t (0 at its foot, 1 at its top)."""
    r = 0.0125 + 0.0150 * math.sin(math.pi * min(1.0, t * 1.15)) ** 0.55
    if t > 0.86:
        r *= math.sqrt(max(0.0, 1.0 - ((t - 0.86) / 0.14) ** 2)) * 0.9 + 0.1
    return r


def noise_xyz(x, y, z):
    class P:
        pass
    p = P()
    p.x, p.y, p.z = x * 0.03, y, z * 0.03
    return noise(p, 90.0, 4.1)


def bindings():
    """Twine bound round the foot and the middle of the head."""
    out = []
    for t in (0.07, 0.48):
        y = HEAD[0] + (HEAD[1] - HEAD[0]) * t
        r = head_r(t) + 0.0028
        cx, cz = bend(y)
        for k in range(3):
            bpy.ops.mesh.primitive_torus_add(major_radius=r, minor_radius=0.0016, major_segments=20, minor_segments=5,
                                             location=(cx, y + (k - 1) * 0.0034, cz),
                                             rotation=(math.radians(90.0), 0.0, 0.0))
            out.append(bpy.context.active_object)
    return [tagged(kit._join(out, "twine"), TWINE)]


def strip_end():
    """The end of the last strip, tucked under the twine and hanging a little loose."""
    y, r = HEAD[0] + 0.060, 0.0292
    bm = bmesh.new()
    pts = []
    for k in range(6):
        t = k / 5
        a = math.radians(-20.0 + 30.0 * t)
        yy = y - 0.030 * t
        rr = r + 0.0015 + 0.004 * t * t
        pts.append(((rr * math.cos(a - 0.12), yy, rr * math.sin(a - 0.12)), (rr * math.cos(a + 0.12), yy - 0.002, rr * math.sin(a + 0.12))))
    vs = [(bm.verts.new(a), bm.verts.new(b)) for a, b in pts]
    for (a0, b0), (a1, b1) in zip(vs[:-1], vs[1:]):
        bm.faces.new((a0, a1, b1, b0))
    me = bpy.data.meshes.new("end")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("end", me)
    bpy.context.scene.collection.objects.link(ob)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.0012
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=sol.name)
    return [tagged(ob, RAG)]


def stump():
    """Burnt down: a black stump of charred rag, cracked and shrunk, on the end of the stick."""
    segs, n = 16, 14
    rows = []
    y0, y1 = HEAD[0] - 0.004, HEAD[0] + 0.058
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        cx, cz = bend(y)
        r = 0.0120 + 0.0060 * math.sin(math.pi * min(1.0, t * 1.3)) ** 0.6
        if t > 0.7:
            r *= max(0.15, 1.0 - ((t - 0.7) / 0.3) ** 1.5)
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            crack = 0.0012 * (1.0 if (k * 7 + i * 3) % 11 < 2 else 0.0)
            rr = r * (1.0 + 0.10 * (noise_xyz(math.cos(a) * 3.0, y * 2.0, math.sin(a) * 3.0) - 0.5)) - crack
            ring.append((cx + rr * math.cos(a), y, cz + rr * math.sin(a)))
        rows.append(ring)
    return tagged(grid_body(rows, segs, "stump"), CHAR)


def paint(ob, burnt):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        m = "plain"
        if r == STICK:
            # hazel bark: a grey brown with paler flecks (lenticels), the slanting cut at the foot pale wood
            k = 0.85 + 0.2 * noise(p, 260.0, 1.7)
            fleck = noise(p, 1400.0, 6.1) > 0.80
            c = (0.42 * k, 0.33 * k, 0.24 * k)
            if fleck:
                c = (0.58, 0.52, 0.42)
            if p.y < FOOT + 0.013:
                c = (0.70, 0.60, 0.44)
            heat0 = HEAD[0] - (0.045 if burnt else 0.012)
            if p.y > heat0:                                     # scorched below the head
                s = min(1.0, (p.y - heat0) / (0.045 if burnt else 0.012))
                c = tuple(a * (1.0 - 0.85 * s) + 0.04 * s for a in c)
        elif r == RAG:
            # linen soaked in pine resin: amber brown, darker and glossy where it ran thick, paler at the edges
            k = noise(p, 500.0, 2.2)
            c = (0.30 + 0.14 * k, 0.19 + 0.09 * k, 0.08 + 0.04 * k)
            if noise(p, 160.0, 7.7) > 0.62:
                c = (c[0] * 0.62, c[1] * 0.55, c[2] * 0.5)
            m = "cloth"
        elif r == TWINE:
            k = 0.85 + 0.25 * noise(p, 900.0, 3.3)
            c = (0.46 * k, 0.37 * k, 0.24 * k)
            m = "cloth"
        else:
            # the charred stump: black, a little grey ash on the ridges
            k = noise(p, 700.0, 9.1)
            c = (0.05 + 0.10 * k * k, 0.05 + 0.095 * k * k, 0.05 + 0.09 * k * k)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def build(burnt):
    kit.clear()
    parts = [stick(TOP - 0.03 if not burnt else HEAD[0] + 0.03)] + twig_stubs()
    if burnt:
        parts += [stump()]
    else:
        parts += [head()] + bindings() + strip_end()
    ob = kit._join(parts, "TorchBurnt" if burnt else "Torch")
    paint(ob, burnt)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(50.0))
    return ob


def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    out = os.path.join(kit.ROOT, "models", name)
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s: %d triangles -> %s" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


def main():
    args = sys.argv[1:]
    for burnt, name in ((False, "torch.glb"), (True, "torch_burnt.glb")):
        ob = build(burnt)
        if "--preview" in args:
            preview(args[args.index("--preview") + 1], ob, name[:-4])
        export(ob, name)


def preview(folder, ob, label):
    from mathutils import Euler, Vector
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
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for view, pos, at in (("whole", (0.75, 0.16, 0.30), (0.0, 0.16, 0.0)), ("head", (0.16, 0.46, 0.10), (0.0, 0.38, 0.0))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (label, view))
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
