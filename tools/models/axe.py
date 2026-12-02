"""Build the ranger's woodsman's axe in Blender and export it to models/axe_ranger.glb (pip install bpy):

    python tools/models/axe.py
    python tools/models/axe.py --preview DIR

A light axe for the woods: a slim head, not a heavy one, with thin cheeks that flare a little to a curved
bit with a modest beard, a short flat poll, and a bright honed edge; the rest of the steel forged dark with
a patina. A straight haft of ash, oval in section, swelling a little at the foot, with a wedge showing in
the top of the eye and a grip wrapped in leather.

It lies in the frame of the axe the game builds from code (items.build_axe_code): the haft along +Y from
its foot at -0.16 to the top of the head at about 0.50, the hand at Y 0, the edge to -Z; the eye where the
code's is (0.406 .. 0.47), so that the bound shaft (axe_shafting) fits it as it fits that one."""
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

OUT = os.path.join(kit.ROOT, "models", "axe_ranger.glb")
FOOT, TOP = -0.16, 0.480
EYE = (0.413, 0.473)            # the eye: from, to (Y)
EDGE_Z = -0.112                 # how far the edge reaches from the haft's axis (-Z)


def loft(sections, name, close=True):
    """A body through cross sections, each a ring of points (all rings the same number of points)."""
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in ring] for ring in sections]
    m = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    if close:
        bm.faces.new(list(reversed(rows[0])))
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def rounded_rect(cx, cy, hx, hy, r, n=4):
    """Points round a rectangle with rounded corners (in an XY plane): centre, half sizes, corner radius."""
    r = min(r, hx * 0.98, hy * 0.98)
    pts = []
    for qx, qy, a0 in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
        ccx, ccy = cx + qx * (hx - r), cy + qy * (hy - r)
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((ccx + r * math.cos(a), ccy + r * math.sin(a)))
    return pts


def head():
    """The head, in sections from the poll (+Z, behind the haft) to the edge (-Z): (z, y centre, half height,
    half thickness). Each section a rounded rectangle across X (thickness) and Y (height)."""
    ye = 0.5 * (EYE[0] + EYE[1])
    prof = [(0.030, ye, 0.022, 0.0095), (0.027, ye, 0.026, 0.0135), (0.019, ye, 0.029, 0.0160), (0.008, ye, 0.030, 0.0168),
            (-0.010, ye, 0.030, 0.0168), (-0.020, ye, 0.028, 0.0150), (-0.030, ye - 0.001, 0.022, 0.0095),
            (-0.044, ye - 0.003, 0.020, 0.0068), (-0.058, ye - 0.006, 0.024, 0.0054), (-0.072, ye - 0.010, 0.031, 0.0042),
            (-0.085, ye - 0.014, 0.038, 0.0031), (-0.096, ye - 0.017, 0.043, 0.0020), (-0.104, ye - 0.019, 0.0455, 0.0010),
            (EDGE_Z, ye - 0.020, 0.0465, 0.0003)]
    secs = []
    for z, yc, hy, hx in prof:
        # (the edge's line curves: the bit is a little convex, toes and heel drawn back)
        ring = rounded_rect(0.0, yc, hx, hy, min(hx * 0.9, 0.006))
        out = []
        for x, y in ring:
            u = (y - yc) / hy
            zz = z + (0.006 * u * u if z < -0.08 else 0.0)
            out.append((x, y, zz))
        secs.append(out)
    return loft(secs, "head")


def haft():
    """The haft: oval (thicker front to back than across), straight, swelling at the foot into a knob, and
    running up through the eye to its top."""
    secs = []
    for y, rx, rz in ((FOOT, 0.0120, 0.0160), (FOOT + 0.006, 0.0150, 0.0200), (FOOT + 0.022, 0.0152, 0.0204),
                      (FOOT + 0.045, 0.0138, 0.0182), (0.0, 0.0130, 0.0170), (0.20, 0.0124, 0.0164), (0.36, 0.0128, 0.0168),
                      (EYE[0], 0.0122, 0.0150), (TOP - 0.003, 0.0122, 0.0150), (TOP, 0.0112, 0.0140)):
        ring = []
        for k in range(24):
            a = k / 24 * math.tau
            ring.append((rx * math.cos(a), y, rz * math.sin(a)))
        secs.append(ring)
    ob = loft(secs, "haft")
    return ob


def grip():
    """A strip of leather wound round the grip, its turns overlapping a little."""
    out = []
    y0, y1, turns = -0.125, -0.025, 9
    pts = []
    for k in range(turns * 24 + 1):
        t = k / (turns * 24)
        a = t * turns * math.tau
        y = y0 + (y1 - y0) * t
        pts.append((0.0143 * math.cos(a), y, 0.0186 * math.sin(a)))
    cu = bpy.data.curves.new("wrap", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.0024
    cu.bevel_resolution = 2
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for q, p in zip(sp.points, pts):
        q.co = (p[0], p[1], p[2], 1.0)
    ob = bpy.data.objects.new("wrap", cu)
    ob.scale = (1.0, 1.0, 1.0)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    w = bpy.context.active_object
    # (flattened against the haft, as a strip and not a cord)
    for v in w.data.vertices:
        r = math.hypot(v.co.x / 0.0143, v.co.z / 0.0186)
        k = (1.0 + (r - 1.0) * 0.45) / max(r, 1e-6)
        v.co.x *= k
        v.co.z *= k
    out.append(w)
    return out


def paint(ob, kind):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        if kind == "head":
            n1, n2 = noise(p, 240.0, 2.7), noise(p, 800.0, 5.3)
            base = 0.27 + 0.10 * n1
            c = (base * (0.97 + 0.18 * n2), base * (0.97 + 0.08 * n2), base * (1.0 - 0.06 * n2))
            if n1 > 0.64:                                       # spots of old rust
                k = min(1.0, (n1 - 0.64) * 5.0)
                c = (c[0] * (1.0 + 0.30 * k), c[1] * (1.0 + 0.06 * k), c[2] * (1.0 - 0.15 * k))
            if p.z < -0.098:                                    # the honed bevel: bright steel
                c = (0.68, 0.69, 0.70)
            elif p.z < -0.090:                                  # where the bevel fades into the forged cheek
                k = (-0.090 - p.z) / 0.008
                c = tuple(a + (b - a) * k for a, b in zip(c, (0.56, 0.57, 0.58)))
            if p.z > 0.027:                                     # the poll, worn smooth
                c = (c[0] * 1.15, c[1] * 1.15, c[2] * 1.15)
        elif kind == "haft":
            grain = 0.5 + 0.5 * math.sin(p.y * 520.0 + 10.0 * noise(p, 90.0, 1.1) + p.x * 300.0)
            k = 0.86 + 0.16 * grain + 0.08 * noise(p, 300.0, 3.3)
            c = (0.66 * k, 0.50 * k, 0.33 * k)                  # ash, oiled and handled
            if p.y > TOP - 0.006 and abs(p.x) < 0.0022:         # the wedge in the top of the eye
                c = (0.36, 0.24, 0.14)
            if p.y < FOOT + 0.003:
                c = (c[0] * 0.75, c[1] * 0.75, c[2] * 0.75)     # the end grain at the foot
        else:
            k = 0.85 + 0.2 * noise(p, 500.0, 8.8)
            c = (0.30 * k, 0.19 * k, 0.11 * k)                  # the leather wrap
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def main():
    args = sys.argv[1:]
    kit.clear()
    h = head()
    sub = h.modifiers.new("s", "SUBSURF")
    sub.levels = 1
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.modifier_apply(modifier=sub.name)
    paint(h, "head")
    hf = haft()
    paint(hf, "haft")
    ws = grip()
    for w in ws:
        paint(w, "wrap")
    for ob in [h, hf] + ws:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth()
    axe = kit._join([h, hf] + ws, "Axe")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], axe)
    bpy.ops.object.select_all(action="DESELECT")
    axe.select_set(True)
    bpy.context.view_layer.objects.active = axe
    for m in list(axe.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("axe_ranger.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in axe.data.polygons), OUT))


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 600, 500
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.20, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(10)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 60
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos, at in (("side", (1.10, 0.17, -0.02), (0.0, 0.17, -0.02)), ("head", (0.32, 0.47, -0.05), (0.0, 0.44, -0.04)),
                           ("three", (0.30, 0.62, 0.20), (0.0, 0.42, -0.03)), ("edge", (0.0, 0.47, -0.36), (0.0, 0.44, -0.06))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "axe_%s.png" % label)
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
