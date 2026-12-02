"""Build the spears in Blender (pip install bpy):

    python tools/models/spear.py
    python tools/models/spear.py --preview DIR

    models/javelin.glb     the ranger's throwing spear: a shaft of ash, thickest just behind the middle and
                           tapering to the butt, a grip of leather wound on at the balance, a slim forged head
                           (a narrow leaf with a ridge down its middle, its edges honed bright) on a socket
                           riveted to the shaft and lashed behind with sinew. (Worn or blunt, the game greys
                           its steel: items.build_javelin.)
    models/orc_spear.glb   the orcs' spear: a long dark shaft, crooked and knotty, a broad crude leaf of iron
                           hammered out thick, black with rust and pitted, on a long socket; behind it a binding
                           of red cloth with two loose tails, and the butt shod with iron.

In the frames the game builds them in (items.build_javelin, items.build_spear): along +Y; the javelin's point
at ARROW_LENGTH (it flies and sticks like an arrow), its shaft back to -0.48; the orc's spear from -0.72 to
its point at 1.70, held at the origin."""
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
from game.items import ARROW_LENGTH  # noqa: E402

HEAD = 0.092                    # the javelin's head: its length to the point


def head_w(t):
    """The half width of the javelin's head, t from its foot (0) to its point (1): from the socket's round,
    swelling to a narrow leaf a third of the way, then fining to the point."""
    if t >= 1.0:
        return 0.0
    grow = math.sin(math.pi * min(1.0, t / 0.34) * 0.5)
    return 0.0074 + 0.0080 * grow * (1.0 - max(0.0, t - 0.34) / 0.66) ** 0.85 - 0.0074 * max(0.0, t - 0.34) / 0.66


SHAFT, GRIP, IRON, EDGE, SINEW, CLOTH, RIVET = range(7)


def tagged(ob, rid):
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def body(rows, name, caps=(True, True)):
    """A closed body through rings of points."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rows]
    m = len(vs[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for k in range(m):
            bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]))
    if caps[0]:
        bm.faces.new(list(reversed(vs[0])))
    if caps[1]:
        bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def lathe_y(profile, segs, name, axis=lambda y: (0.0, 0.0), wobble=0.0, seed=0.0, caps=(True, True)):
    """A body round the Y axis: profile [(y, radius)]; axis(y): how the middle wanders off (x, z);
    wobble: how uneven its round is (a crooked, knotty shaft)."""
    rows = []
    for y, r in profile:
        cx, cz = axis(y)
        ring = []
        for k in range(segs):
            a = k / segs * math.tau
            rr = r * (1.0 + wobble * (math.sin(a * 3.0 + y * 13.0 + seed) * 0.6 + math.sin(a * 2.0 - y * 29.0 + seed) * 0.4))
            ring.append((cx + rr * math.cos(a), y, cz + rr * math.sin(a)))
        rows.append(ring)
    return body(rows, name, caps)


def leaf(y0, y1, width, thick, name, crude=0.0, sides=12):
    """A blade from y0 to its point at y1, its section a flattened diamond with a ridge down the middle:
    width(t), thick(t) for t from 0 at the socket to 1 at the point. crude: how unevenly it is hammered."""
    rows = []
    n = 18
    for i in range(n + 1):
        t = i / n
        y = y0 + (y1 - y0) * t
        w, th = max(width(t), 0.0006), max(thick(t), 0.0004)
        ring = []
        for k in range(sides):
            a = k / sides * math.tau
            ca, sa = math.cos(a), math.sin(a)
            x = w * ca * (1.0 + crude * 0.08 * math.sin(t * 17.0 + k))
            # the diamond: thickest along the ridge (x = 0), thin at the edges
            z = th * (1.0 - abs(ca)) ** 1.2 * (1.0 if sa >= 0 else -1.0) * (1.0 + crude * 0.2 * math.sin(t * 23.0 + k * 1.3))
            ring.append((x, y, z))
        rows.append(ring)
    return body(rows, name)


# ====================================================================== the ranger's throwing spear
def javelin():
    L = ARROW_LENGTH
    out = []
    # the shaft: ash, thickest a little behind the grip, tapering a little to the head and more to the butt
    prof = [(-0.48, 0.0085), (-0.475, 0.0098), (-0.30, 0.0108), (-0.05, 0.0118), (0.20, 0.0116), (0.45, 0.0110),
            (L - 0.10, 0.0104)]
    out.append(tagged(lathe_y(prof, 12, "shaft"), SHAFT))
    # the grip: a strip of leather wound on, its turns standing a little proud
    turns, y0, y1 = 9, -0.025, 0.105
    rows = []
    for i in range(48 + 1):
        t = i / 48
        y = y0 + (y1 - y0) * t
        ring = []
        for k in range(14):
            a = k / 14 * math.tau
            turn = (a / math.tau + t * turns) % 1.0
            r = 0.0128 + 0.0010 * turn ** 2
            if t < 0.03 or t > 0.97:
                r = 0.0121
            ring.append((r * math.cos(a), y, r * math.sin(a)))
        rows.append(ring)
    out.append(tagged(body(rows, "grip"), GRIP))
    # the sinew lashing behind the socket
    out.append(tagged(lathe_y([(L - 0.150, 0.0106), (L - 0.148, 0.0118), (L - 0.126, 0.0122), (L - 0.124, 0.0108)],
                              12, "sinew", caps=(False, False)), SINEW))
    # the socket: a cone of iron over the end of the shaft, with a rivet through it
    out.append(tagged(lathe_y([(L - 0.125, 0.0118), (L - 0.122, 0.0127), (L - 0.102, 0.0108), (L - 0.090, 0.0084),
                               (L - 0.086, 0.0076)], 12, "socket"), IRON))
    bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.0022, depth=0.029, location=(0.0, L - 0.110, 0.0),
                                        rotation=(0.0, math.radians(90.0), 0.0))
    out.append(tagged(kit._join([bpy.context.active_object], "rivet"), RIVET))
    # the head: a narrow leaf with a ridge, widest a third of the way, to a fine point
    def w(t):
        return head_w(t)
    def th(t):
        return 0.0068 * (1.0 - t) ** 0.7 + 0.0006
    out.append(tagged(leaf(L - HEAD, L, w, th, "head"), IRON))
    return out


# ====================================================================== the orcs' spear
def orc_spear():
    out = []
    crook = lambda y: (0.010 * math.sin(y * 2.1 + 0.4) + 0.003 * math.sin(y * 7.0), 0.008 * math.sin(y * 1.6 - 0.8))
    prof = [(-0.72, 0.0150), (-0.70, 0.0170)] + [(-0.70 + 2.0 * k / 20, 0.0175 - 0.0025 * k / 20) for k in range(1, 21)] + [(1.33, 0.0148)]
    out.append(tagged(lathe_y(prof, 10, "shaft", axis=crook, wobble=0.07, seed=1.3), SHAFT))
    # knots: bumps on the shaft
    for y, a in ((-0.30, 30.0), (0.25, 200.0), (0.71, 110.0), (1.05, 300.0)):
        cx, cz = crook(y)
        r = math.radians(a)
        out.append(tagged(kit._join([kit.blob((cx + math.cos(r) * 0.015, y, cz + math.sin(r) * 0.015), (0.008, 0.012, 0.008),
                                              segs=8, rings=5)], "knot"), SHAFT))
    # the butt, shod with iron
    out.append(tagged(lathe_y([(-0.735, 0.006), (-0.73, 0.0150), (-0.66, 0.0185), (-0.655, 0.0172)], 10, "shoe",
                              axis=crook), IRON))
    # the socket, long and roughly forged, and the leaf: broad, thick, uneven
    cx, cz = crook(1.33)
    out.append(tagged(lathe_y([(1.29, 0.0172), (1.295, 0.0200), (1.35, 0.0185), (1.385, 0.0140), (1.40, 0.0120)], 10, "socket",
                              axis=lambda y: crook(1.33)), IRON))
    def w(t):
        return (0.010 + 0.030 * math.sin(math.pi * min(1.0, t / 0.30) * 0.5) * (1.0 - max(0.0, t - 0.30) / 0.70) ** 1.1) if t < 1.0 else 0.0
    def th(t):
        return 0.0085 * (1.0 - t) ** 0.6 + 0.0010
    hd = leaf(1.385, 1.70, w, th, "leaf", crude=1.0)
    for v in hd.data.vertices:
        v.co.x += cx
        v.co.z += cz
    out.append(tagged(hd, IRON))
    # the binding of red cloth behind the socket, and its two tails hanging loose
    cl = lathe_y([(1.205, 0.0150), (1.21, 0.0205), (1.245, 0.0215), (1.29, 0.0205), (1.295, 0.0160)], 10, "binding",
                 axis=crook, wobble=0.05, seed=4.0)
    out.append(tagged(cl, CLOTH))
    for k, (side, ln) in enumerate(((1.0, 0.16), (-1.0, 0.12))):
        bm = bmesh.new()
        rows = []
        for i in range(8):
            t = i / 7
            y = 1.235 - ln * t
            x = cx + side * (0.021 + 0.010 * t)
            z = cz + 0.012 * math.sin(t * 3.0 + k) + 0.006 * t * side
            hw = 0.008 * (1.0 - 0.5 * t)
            rows.append((bm.verts.new((x, y, z - hw)), bm.verts.new((x, y, z + hw))))
        for (a0, b0), (a1, b1) in zip(rows[:-1], rows[1:]):
            bm.faces.new((a0, a1, b1, b0))
        me = bpy.data.meshes.new("tail")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("tail", me)
        bpy.context.scene.collection.objects.link(ob)
        sol = ob.modifiers.new("thick", "SOLIDIFY")
        sol.thickness = 0.0015
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.modifier_apply(modifier=sol.name)
        out.append(tagged(ob, CLOTH))
    return out


def paint(ob, kind):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        rid = int(round(reg[v.index].value))
        m = "plain"
        if rid == SHAFT:
            grain = 0.5 + 0.5 * math.sin(p.y * 140.0 + 9.0 * noise(p, 40.0, 1.7) + math.atan2(p.z, p.x) * 2.0)
            if kind == "javelin":                       # ash, pale, oiled
                k = 0.88 + 0.12 * grain + 0.06 * noise(p, 200.0, 3.1)
                c = (0.64 * k, 0.51 * k, 0.34 * k)
                if p.y < -0.47:
                    c = (0.52, 0.40, 0.26)              # the end grain of the butt
            else:                                       # dark wood, bark stripped roughly, grimy where held
                k = 0.80 + 0.20 * grain + 0.12 * noise(p, 60.0, 5.5)
                c = (0.28 * k, 0.20 * k, 0.13 * k)
                if -0.2 < p.y < 0.35:
                    c = (c[0] * 0.75, c[1] * 0.72, c[2] * 0.70)
                if noise(p, 25.0, 2.2) > 0.70:
                    c = (c[0] * 1.3, c[1] * 1.25, c[2] * 1.2)       # patches where the bark was left
        elif rid == GRIP:
            k = 0.85 + 0.25 * noise(p, 500.0, 8.8)
            c, m = (0.28 * k, 0.18 * k, 0.11 * k), "leather"
        elif rid == SINEW:
            k = 0.9 + 0.15 * noise(p, 900.0, 2.4)
            c = (0.58 * k, 0.50 * k, 0.36 * k)
        elif rid == CLOTH:
            k = 0.80 + 0.25 * noise(p, 300.0, 6.0)
            c, m = (0.46 * k, 0.10 * k, 0.07 * k), "cloth"
        elif rid == RIVET:
            c, m = (0.30, 0.29, 0.28), "metal"
        else:                                           # iron
            m = "metal"
            if kind == "javelin":
                # forged dark, a patina; the edges and the point honed bright
                k = noise(p, 600.0, 4.2)
                c = (0.30 + 0.08 * k, 0.30 + 0.07 * k, 0.31 + 0.06 * k)
                L = ARROW_LENGTH
                if p.y > L - HEAD:
                    t = (p.y - (L - HEAD)) / HEAD
                    if abs(p.x) > head_w(t) * 0.62 or t > 0.88:
                        c = (0.70, 0.71, 0.72)
            else:
                # black iron, rust in the pits, a little bright where it was last ground
                k = noise(p, 300.0, 7.7)
                c = (0.15 + 0.05 * k, 0.13 + 0.04 * k, 0.12 + 0.03 * k)
                if noise(p, 120.0, 3.9) > 0.58:
                    c = (0.32, 0.17, 0.08)
                if p.y > 1.40 and abs(p.z) < 0.0018:
                    c = (0.50, 0.50, 0.50)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles -> %s" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    for name, make in (("javelin", javelin), ("orc_spear", orc_spear)):
        kit.clear()
        ob = kit._join(make(), name)
        paint(ob, name)
        bpy.ops.object.shade_smooth()
        bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
        if folder:
            preview(folder, ob, name)
        export(ob, name)


def preview(folder, ob, label):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 700, 400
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
    tip = ARROW_LENGTH if label == "javelin" else 1.62
    mid = 0.15 if label == "javelin" else 0.5
    far = 1.6 if label == "javelin" else 2.6
    for view, pos, at in (("whole", (far, mid, 0.35), (0.0, mid, 0.0)), ("head", (0.20, tip - 0.06, 0.12), (0.0, tip - 0.06, 0.0))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (label, view))
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
