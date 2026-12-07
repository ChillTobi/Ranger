"""Build the ranger's bycocket in Blender and export it to models/bycocket.glb (pip install bpy):

    python tools/models/bycocket.py [--preview DIR]

A hat of green felted wool: a high crown with a ridge running front to back; the brim drawn out to a
point in front like a beak, turned up along the sides and stood up against the crown at the back, where
it is split. A cord of brown wool round the crown, and tucked in it at the right side a long pheasant
tail feather, buff with dark bars, sweeping up and back.

The game's axes and size: metres, Z up, the face to +Y, the wearer's left to -X. The origin is the middle
of the crown's opening (where the head goes in)."""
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

N = 72                       # round the hat
RX, RY = 0.114, 0.128        # the crown's opening (half widths)
WOOL = (0.17, 0.27, 0.115)
CORD = (0.30, 0.19, 0.10)


def smooth(e0, e1, x):
    t = min(1.0, max(0.0, (x - e0) / (e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def mesh_object(name, verts, faces, colors):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for i, c in enumerate(colors):
        col.data[i].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    return ob


def wool(p, k=1.0):
    n = 0.86 + 0.22 * noise(p, 300.0, 1.7) + 0.06 * noise(p, 1400.0, 4.2)
    return (WOOL[0] * n * k, WOOL[1] * n * k, WOOL[2] * n * k)


def crown():
    """Rings from the opening up; near the top they narrow more across than along: the ridge."""
    rings = [(0.000, 1.000, 1.000, 0.000), (0.035, 1.020, 1.018, 0.002), (0.075, 1.000, 1.008, 0.006),
             (0.112, 0.920, 0.960, 0.011), (0.142, 0.740, 0.870, 0.017), (0.165, 0.480, 0.745, 0.023),
             (0.180, 0.220, 0.590, 0.028), (0.186, 0.050, 0.420, 0.031)]
    verts, faces, cols = [], [], []
    for z, sx, sy, yo in rings:
        for i in range(N):
            a = 2.0 * math.pi * i / N
            v = Vector((RX * sx * math.sin(a), RY * sy * math.cos(a) + yo, z))
            verts.append(v)
            cols.append(wool(v))
    for r in range(len(rings) - 1):
        for i in range(N):
            j = (i + 1) % N
            faces.append((r * N + i, r * N + j, (r + 1) * N + j, (r + 1) * N + i))
    top = len(verts)
    verts.append(Vector((0.0, 0.031, 0.188)))
    cols.append(wool(verts[-1]))
    last = (len(rings) - 1) * N
    for i in range(N):
        faces.append((last + i, last + (i + 1) % N, top))
    return mesh_object("crown", verts, faces, cols)


def brim():
    """From the crown's foot outwards: a point in front, upturned at the sides, stood up and split at the back."""
    U = 7
    verts, faces, cols = [], [], []
    for i in range(N + 1):                              # (the seam at the back stays open: the split)
        th = -math.pi + 2.0 * math.pi * i / N           # from the back round by the right, front at 0
        c = max(0.0, math.cos(th))
        # the width: drawn out to a narrow beak in front, broad where it stands up at the back
        w = 0.050 + 0.050 * smooth(0.35 * math.pi, math.pi, abs(th)) + 0.125 * c ** 14
        w *= 0.35 + 0.65 * smooth(0.0, 0.16, math.pi - abs(th))     # the split at the back, a V
        e = math.radians(-20.0 + 102.0 * smooth(0.05 * math.pi, 0.33 * math.pi, abs(th)))
        base = Vector((RX * math.sin(th), RY * math.cos(th), 0.006))
        out = Vector((math.sin(th) * RY, math.cos(th) * RX, 0.0)).normalized()     # (the ellipse's normal)
        p = base.copy()
        for u in range(U + 1):
            if u:
                a = e * (0.70 + 0.30 * u / U) if e > 0 else e * (1.0 - 1.6 * u / U)  # up; the beak's tip lifts
                p = p + (out * math.cos(a) + Vector((0, 0, 1)) * math.sin(a)) * (w / U)
            verts.append(p.copy())
            cols.append(wool(p, 0.92 + 0.10 * u / U))
    for i in range(N):
        for u in range(U):
            a0, a1 = i * (U + 1) + u, (i + 1) * (U + 1) + u
            faces.append((a0, a1, a1 + 1, a0 + 1))
    return mesh_object("brim", verts, faces, cols)


def cord():
    """A round cord of brown wool about the crown's foot, its ends knotted at the right."""
    S, M = 72, 6
    verts, faces, cols = [], [], []
    r0 = 0.0042
    for i in range(S):
        a = 2.0 * math.pi * i / S
        c = Vector((RX * 1.028 * math.sin(a), RY * 1.025 * math.cos(a) + 0.002, 0.026))
        out = Vector((math.sin(a), math.cos(a), 0.0))
        for k in range(M):
            b = 2.0 * math.pi * k / M
            v = c + out * (r0 * math.cos(b)) + Vector((0, 0, r0 * math.sin(b)))
            verts.append(v)
            tw = 0.85 + 0.15 * math.sin(a * 60.0 + b * 2.0)          # the twist of the cord
            cols.append((CORD[0] * tw, CORD[1] * tw, CORD[2] * tw))
    for i in range(S):
        for k in range(M):
            j, l_ = (i + 1) % S, (k + 1) % M
            faces.append((i * M + k, j * M + k, j * M + l_, i * M + l_))
    return mesh_object("cord", verts, faces, cols)


def feather():
    """A pheasant's tail feather: a long, narrow vane on its shaft, buff with dark chevron bars, a rusty
    edge; the bare quill tucked in under the cord at the right side, inside the upturned
    brim."""
    th = math.radians(86.0)                                 # (the right side, square to the face)
    root = Vector((RX * 1.03 * math.sin(th), RY * 1.03 * math.cos(th), 0.012))
    out = Vector((math.sin(th) * RY, math.cos(th) * RX, 0.0)).normalized()
    along = Vector((math.cos(th), -math.sin(th), 0.0))     # round the crown, towards the back
    # inside the upturned brim: up along the crown and towards the back, leaning out no more than the
    # brim does, so that it shows only above the brim's edge
    d0 = (Vector((0.0, 0.0, 0.85)) + along * 0.42 + out * 0.20).normalized()
    face = out.copy()                                       # the flat of it lies against the crown
    face = (face - d0 * face.dot(d0)).normalized()
    L = 0.30
    K, A = 64, 7
    pts, sides = [], []
    p = root.copy()
    d = d0.copy()
    for k in range(K + 1):
        if k:
            bend = math.radians(-14.0) / K               # it bows backward and down towards its tip
            d = (d * math.cos(bend) + face.cross(d).normalized() * -math.sin(bend)).normalized()
            p = p + d * (L / K)
        pts.append(p.copy())
        sides.append(face.cross(d).normalized())
    verts, faces, cols = [], [], []
    for k in range(K + 1):
        s = k / K
        if s < 0.10:
            hw = 0.0008                                  # the bare quill
        else:
            t = (s - 0.10) / 0.90
            hw = 0.0115 * smooth(0.0, 0.12, t) * (1.0 - smooth(0.70, 1.0, t) ** 1.6)
            hw = max(hw, 0.0006)
        for m in range(A):
            x = -1.0 + 2.0 * m / (A - 1)                 # across the vane, -1 .. 1
            v = pts[k] + sides[k] * (x * hw) - face * (0.0018 * x * x)     # (the vanes droop a little: a V)
            verts.append(v)
            if s < 0.10 or abs(x) < 0.18:
                c = (0.78, 0.70, 0.52)                   # the pale shaft
            else:
                bar = math.sin((s * L + abs(x) * 0.006) / 0.021 * 2.0 * math.pi)
                c = (0.66, 0.48, 0.24) if bar < 0.35 else (0.09, 0.065, 0.04)
                if abs(x) > 0.75 and bar < 0.35:
                    c = (0.56, 0.30, 0.13)               # the rusty edge
                if s > 0.92:
                    c = (0.30, 0.22, 0.12)
            cols.append(c)
    for k in range(K):
        for m in range(A - 1):
            a0 = k * A + m
            faces.append((a0, a0 + 1, a0 + A + 1, a0 + A))
    return mesh_object("feather", verts, faces, cols)


def thicken(ob, t):
    m = ob.modifiers.new("solid", "SOLIDIFY")
    m.thickness = t
    m.offset = 0.0
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)


def build():
    obs = []
    for ob, t, soft in ((crown(), 0.004, True), (brim(), 0.005, True), (cord(), 0.0, True), (feather(), 0.0010, False)):
        if t:
            thicken(ob, t)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth() if soft else bpy.ops.object.shade_flat()
        obs.append(ob)
    ob = kit._join(obs, "Bycocket")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(50.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 560, 420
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
    aim = Vector((0.0, 0.0, 0.09))
    for label, pos in (("side", (0.95, 0.15, 0.30)), ("front", (0.45, 0.75, 0.35)), ("back", (0.55, -0.65, 0.30))):
        cam.location = pos
        cam.rotation_euler = (aim - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "bycocket_%s.png" % label)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = build()
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)
    out = os.path.join(kit.ROOT, "models", "bycocket.glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("bycocket.glb: %d triangles -> %s" % (sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


if __name__ == "__main__":
    main()
