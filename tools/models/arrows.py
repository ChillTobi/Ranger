"""Build the ranger's arrows in Blender and export them to models/arrow.glb, models/arrow_blunt.glb,
models/arrow_bodkin.glb and models/arrow_fire.glb, and the bodkin's head alone to models/iron_tip.glb
(pip install bpy):

    python tools/models/arrows.py
    python tools/models/arrows.py --preview DIR

In the frame of the arrows built in code (game/items.py: build_arrow, build_blunt_arrow): the nock at the
origin, flying along +Y, ARROW_LENGTH long; so that the quiver, the string, the flight, the arrows that stick
in wood and flesh and the fire arrow's wrap (laid over the arrow's head) take them as they are. Kept light:
there are many of them.

  * the shaft: ash, a little thicker in its middle (barrelled), with cresting of red and black rings
    painted under the fletching;
  * the nock: a sliver of horn set into the end, with the slot for the string;
  * the fletching: three feathers, shield-cut, set a little turned along the shaft, bound at both ends with
    thread; the cock feather red, the others grey with dark bars;
  * the head: a forged broadhead of iron, leaf-shaped, on a socket, dark with a bright honed edge (narrow
    enough to lie under the fire arrow's wrap); the blunt arrow has a knob of antler instead, the bodkin a
    slender four-sided point of bright steel (and blue and white cresting, to be told apart);
  * the fire arrow: the hunting arrow with a bundle of linen soaked in pine resin wound round the shaft
    behind its head, in strips, lumpy and dark with the resin, bound with three turns of twine (its
    flame, in the game, burns round the middle of the wrap), and orange and black cresting."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

from game.items import ARROW_LENGTH  # noqa: E402

L = ARROW_LENGTH
R = 0.0042                       # the shaft's radius
SEG = 8                          # sides of the shaft
SHAFT, NOCK, VANE_RED, VANE_GREY, THREAD, IRON, ANTLER, WRAP, TWINE = range(9)


def lathe_y(profile, segs, name):
    """A body of revolution about the Y axis: profile [(y, radius)] from back to front, closed at both ends."""
    bm = bmesh.new()
    rows = []
    for y, r in profile:
        rows.append([bm.verts.new((r * math.cos(k / segs * math.tau), y, r * math.sin(k / segs * math.tau)))
                     for k in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs]))
    bm.faces.new(rows[0])
    bm.faces.new(list(reversed(rows[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def tagged(ob, rid):
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def shaft(front):
    """The shaft from the nock's end to `front` (where the head takes over), barrelled a little."""
    prof = []
    n = 14
    for i in range(n + 1):
        y = 0.016 + (front - 0.016) * i / n
        t = (y - 0.016) / (front - 0.016)
        prof.append((y, R * (0.92 + 0.12 * math.sin(t * math.pi))))
    return tagged(lathe_y(prof, SEG, "shaft"), SHAFT)


def nock():
    """The horn nock: a short swelling at the end, with two prongs either side of the slot (the slot across
    Z, so that the cock feather, at +Z, stands square to the string)."""
    parts = [lathe_y([(0.010, R * 0.95), (0.014, R * 1.15), (0.020, R * 1.05), (0.024, R * 0.92)], SEG, "nock")]
    for s in (-1.0, 1.0):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        me = bpy.data.meshes.new("prong")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("prong", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.scale = (R * 1.9, 0.011, R * 0.75)
        ob.location = (0.0, 0.0055, s * R * 0.78)
        parts.append(ob)
    nk = kit._join(parts, "nock")
    return tagged(nk, NOCK)


def vane(angle, rid):
    """One feather: a shield-cut vane along the shaft from y0 to y1, standing out from the shaft at `angle`
    (degrees about Y, 0 = +Z), a little turned along its length (the spin it gives the arrow); and the quill
    it grows from. Double-sided, thin."""
    y0, y1 = 0.030, 0.128
    bm = bmesh.new()
    n, m = 10, 3
    grid = []
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        # the shield cut: low at the back, highest two thirds along, cut down in a curve to the front
        h = 0.0035 + 0.0185 * (math.sin(min(t / 0.68, 1.0) * math.pi * 0.5) if t < 0.68 else
                                math.cos((t - 0.68) / 0.32 * math.pi * 0.5) ** 0.6)
        twist = math.radians(-4.0 + 8.0 * t)                # (turned a few degrees along its length)
        row = []
        for j in range(m + 1):
            u = j / m
            r = R * 0.95 + h * u
            a = math.radians(angle) + twist * u
            row.append(bm.verts.new((r * math.sin(a), y + 0.004 * u * u, r * math.cos(a))))
        grid.append(row)
    for a, b in zip(grid[:-1], grid[1:]):
        for j in range(m):
            bm.faces.new((a[j], b[j], b[j + 1], a[j + 1]))
    me = bpy.data.meshes.new("vane")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("vane", me)
    bpy.context.scene.collection.objects.link(ob)
    sol = ob.modifiers.new("thick", "SOLIDIFY")
    sol.thickness = 0.0005
    sol.offset = 0.0
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sol.name)
    return tagged(ob, rid)


def threads():
    out = []
    for ya, yb in ((0.024, 0.034), (0.124, 0.136)):
        out.append(lathe_y([(ya, R * 1.02), (ya + 0.001, R * 1.18), (yb - 0.001, R * 1.18), (yb, R * 1.02)], SEG, "thread"))
    return tagged(kit._join(out, "threads"), THREAD)


def broadhead():
    """A forged broadhead: a socket over the shaft's end, and a leaf of iron, flat (in the plane of X and Y),
    with a rib down its middle and its two edges honed."""
    sock = lathe_y([(L - 0.072, R * 1.02), (L - 0.070, R * 1.22), (L - 0.050, R * 1.16), (L - 0.044, R * 1.00)], SEG, "socket")
    bm = bmesh.new()
    n = 12
    rows = []
    for i in range(n + 1):
        t = i / n
        y = L - 0.048 + 0.048 * t
        w = 0.0115 * math.sin(min(t / 0.38, 1.0) * math.pi * 0.5) * (1.0 - max(0.0, (t - 0.38) / 0.62) ** 1.25)
        w = max(w, 0.0004)
        th = 0.0030 * (1.0 - 0.8 * t) + 0.0004
        # the section: edge, the flat sloping to the rib, the rib, and back (a lozenge, sharper at the edges)
        rows.append([bm.verts.new(p) for p in ((w, y, 0.0), (w * 0.35, y, th * 0.45), (0.0, y, th * 0.5),
                                                (-w * 0.35, y, th * 0.45), (-w, y, 0.0), (-w * 0.35, y, -th * 0.45),
                                                (0.0, y, -th * 0.5), (w * 0.35, y, -th * 0.45))])
    k = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(k):
            bm.faces.new((a[j], b[j], b[(j + 1) % k], a[(j + 1) % k]))
    bm.faces.new(list(reversed(rows[0])))
    tip = bm.verts.new((0.0, L, 0.0))
    for j in range(k):
        bm.faces.new((rows[-1][j], tip, rows[-1][(j + 1) % k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("blade")
    bm.to_mesh(me)
    bm.free()
    blade = bpy.data.objects.new("blade", me)
    bpy.context.scene.collection.objects.link(blade)
    return tagged(kit._join([sock, blade], "head"), IRON)


def bodkin():
    """A bodkin: a socket over the shaft's end, and a slender point of steel, square in section (turned so
    that its corners lie up, down and to the sides), drawn out to a needle: it parts the rings of mail and
    goes through plate where a broad blade stops."""
    sock = lathe_y([(L - 0.072, R * 1.02), (L - 0.070, R * 1.24), (L - 0.050, R * 1.18), (L - 0.046, R * 1.05)], SEG, "socket")
    bm = bmesh.new()
    n = 10
    rows = []
    for i in range(n + 1):
        t = i / n
        y = L - 0.047 + 0.046 * t
        w = 0.0046 * (1.0 - t) ** 1.15 + 0.0003
        rows.append([bm.verts.new(p) for p in ((w, y, 0.0), (0.0, y, w), (-w, y, 0.0), (0.0, y, -w))])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(4):
            bm.faces.new((a[j], b[j], b[(j + 1) % 4], a[(j + 1) % 4]))
    bm.faces.new(list(reversed(rows[0])))
    tip = bm.verts.new((0.0, L, 0.0))
    for j in range(4):
        bm.faces.new((rows[-1][j], tip, rows[-1][(j + 1) % 4]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("point")
    bm.to_mesh(me)
    bm.free()
    point = bpy.data.objects.new("point", me)
    bpy.context.scene.collection.objects.link(point)
    return tagged(kit._join([sock, point], "head"), IRON)


def antler_knob():
    """The blunt arrow's head: a knob of antler over the shaft's end, bound on with a turn of sinew."""
    knob = lathe_y([(L - 0.070, R * 1.05), (L - 0.064, R * 1.25), (L - 0.052, 0.0108), (L - 0.032, 0.0125),
                    (L - 0.014, 0.0118), (L - 0.005, 0.0085), (L - 0.0005, 0.0030)], 12, "knob")
    return tagged(knob, ANTLER)


# the cresting: (outer rings, middle ring) for each kind, so that they are told apart in the quiver
CREST = {"arrow": ((0.62, 0.12, 0.08), (0.08, 0.07, 0.06)), "blunt": ((0.62, 0.12, 0.08), (0.08, 0.07, 0.06)),
         "bodkin": ((0.12, 0.22, 0.52), (0.86, 0.84, 0.78)), "fire": ((0.80, 0.40, 0.08), (0.08, 0.07, 0.06))}


def paint(ob, kind="arrow"):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        if r == SHAFT:
            k = 0.90 + 0.10 * math.sin(p.y * 160.0 + 6.0 * noise(p, 60.0, 1.4)) + 0.04 * noise(p, 400.0, 2.1)
            c = (0.80 * k, 0.68 * k, 0.48 * k)
            if 0.138 < p.y < 0.146 or 0.156 < p.y < 0.160:      # the cresting under the fletching
                c = CREST[kind][0]
            elif 0.148 < p.y < 0.154:
                c = CREST[kind][1]
        elif r == NOCK:
            c = (0.24, 0.17, 0.11)
        elif r in (VANE_RED, VANE_GREY):
            d = math.hypot(p.x, p.z) - R                        # how far out on the vane
            k = 0.85 + 0.15 * min(1.0, d / 0.018)
            if r == VANE_RED:
                c = (0.70 * k, 0.15 * k, 0.11 * k)
            else:
                bar = 0.5 + 0.5 * math.sin(p.y * 330.0 + d * 90.0)
                g = 0.80 - 0.18 * max(0.0, (bar - 0.6) / 0.4)     # soft darker bars across a goose's grey feather
                c = (g * k, g * k * 0.98, g * k * 0.94)
            if d < 0.0012:
                c = (0.92, 0.90, 0.84)                          # the quill
        elif r == THREAD:
            c = (0.30, 0.10, 0.08)
        elif r == WRAP:                                          # linen gone dark and glossy with resin
            k = 0.80 + 0.30 * noise(p, 520.0, 4.2)
            d = math.hypot(p.x, p.z)
            c = (0.22 * k, 0.13 * k, 0.05 * k)
            if noise(p, 260.0, 9.1) > 0.70:
                c = (0.42 * k, 0.31 * k, 0.17 * k)                # where the resin did not soak through
            if d < R * 1.6:
                c = (0.22, 0.15, 0.08)
        elif r == TWINE:
            k = 0.85 + 0.2 * noise(p, 900.0, 2.2)
            c = (0.42 * k, 0.32 * k, 0.20 * k)
        elif r == IRON:
            n1 = noise(p, 900.0, 3.3)
            base = 0.26 + 0.10 * n1
            c = (base * 1.05, base, base * 0.95)
            w = abs(p.x)
            if kind == "bodkin":
                if p.y > L - 0.047:                              # bright steel, ground to a point
                    c = (0.52 + 0.08 * n1, 0.53 + 0.08 * n1, 0.55 + 0.08 * n1)
            elif p.y > L - 0.048 and w > 0.0016 and abs(p.z) < 0.0005 + 0.0002:   # the honed edges
                c = (0.66, 0.67, 0.68)
        else:
            k = 0.90 + 0.12 * noise(p, 700.0, 5.0)
            c = (0.86 * k, 0.80 * k, 0.66 * k)
            if p.y < L - 0.058:
                c = (0.32, 0.22, 0.14)                           # the sinew binding
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def wrap():
    """The fire arrow's wrap: strips of linen wound round the shaft behind the head, thickest in the middle,
    the edges of the strips standing out in a spiral, lumpy where the resin soaked in; three turns of twine
    hold it."""
    y0, y1 = L - 0.112, L - 0.040
    segs, n = 14, 40
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        base = R * 1.1 + 0.0135 * math.sin(math.pi * min(1.0, t * 1.15)) ** 0.7
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            strip = 0.0011 * max(0.0, math.cos(a - y / 0.011 * math.tau)) ** 3           # the strips' edges
            lump = 0.0016 * noise(Vector((math.cos(a), y * 40.0, math.sin(a))), 3.0, 7.7) - 0.0008
            r = base + (strip + lump) * min(1.0, t * 6.0, (1.0 - t) * 6.0)
            row.append(bm.verts.new((r * math.cos(a), y, r * math.sin(a))))
        rows.append(row)
    for a_, b_ in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            bm.faces.new((a_[k], b_[k], b_[(k + 1) % segs], a_[(k + 1) % segs]))
    bm.faces.new(rows[0])
    bm.faces.new(list(reversed(rows[-1])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("wrap")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("wrap", me)
    bpy.context.scene.collection.objects.link(ob)
    bands = []
    for y in (L - 0.096, L - 0.074, L - 0.054):
        t = (y - y0) / (y1 - y0)
        rb = R * 1.1 + 0.0135 * math.sin(math.pi * min(1.0, t * 1.15)) ** 0.7 + 0.0012
        bands.append(lathe_y([(y - 0.0022, rb - 0.0010), (y - 0.0012, rb), (y + 0.0012, rb), (y + 0.0022, rb - 0.0010)],
                             14, "twine"))
    return [tagged(ob, WRAP), tagged(kit._join(bands, "twine"), TWINE)]


def arrow(kind):
    blunt = kind == "blunt"
    front = L - 0.060 if blunt else L - 0.050
    parts = [shaft(front), nock(), threads()]
    for i, ang in enumerate((0.0, 120.0, 240.0)):
        parts.append(vane(ang, VANE_RED if i == 0 else VANE_GREY))
    parts.append({"blunt": antler_knob, "bodkin": bodkin}.get(kind, broadhead)())
    if kind == "fire":
        parts += wrap()
    ob = kit._join(parts, {"blunt": "ArrowBlunt", "bodkin": "ArrowBodkin", "fire": "ArrowFire"}.get(kind, "Arrow"))
    paint(ob, kind)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    return ob


def export(ob, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s: %d triangles -> %s" % (os.path.basename(path), sum(len(p.vertices) - 2 for p in ob.data.polygons), path))


def main():
    args = sys.argv[1:]
    for kind, name in (("arrow", "arrow"), ("blunt", "arrow_blunt"), ("bodkin", "arrow_bodkin"), ("fire", "arrow_fire")):
        kit.clear()
        ob = arrow(kind)
        if "--preview" in args:
            preview(args[args.index("--preview") + 1], ob, name)
        export(ob, os.path.join(kit.ROOT, "models", name + ".glb"))
    # the iron tip by itself (what a bodkin is made from): the head alone, its middle at the origin
    kit.clear()
    ob = bodkin()
    paint(ob, "bodkin")
    ob.data.transform(Matrix.Translation((0.0, -(L - 0.036), 0.0)))
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    export(ob, os.path.join(kit.ROOT, "models", "iron_tip.glb"))


def preview(folder, ob, name):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 800, 300
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.24, 0.20, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(20)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos, at in (("whole", (0.55, L * 0.5, 0.30), (0.0, L * 0.5, 0.0)), ("fletch", (0.14, 0.04, 0.10), (0.0, 0.08, 0.0)),
                           ("head", (0.10, L - 0.10, 0.07), (0.0, L - 0.035, 0.0))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
