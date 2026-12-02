"""Build the ranger's own arm, as he sees it in his first person view, in Blender and export it to
models/ranger_arm.glb (pip install bpy):

    python tools/models/arms.py
    python tools/models/arms.py --preview DIR

The right arm, straight along +Y from the shoulder, on the joints of game/viewmodel.py (_arm_joints): the
upper arm, the forearm, the hand, two joints of the thumb and three of each finger, at their places; the
game mirrors it for the left arm, and poses both as it always has. Hand frame: +Z the back of the hand, the
thumb on -X. A green sleeve, a leather bracer with two straps and their buckles, a band of glove leather
round the palm, and a bare hand: smooth, with knuckles, a padded thumb, tapering fingers and nails."""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from kit import blob  # noqa: E402
from people import clamp, curve, part, sstep  # noqa: E402

from game.figure import MAT  # noqa: E402
from game.viewmodel import (BRACER, FINGERS, GLOVE, SKIN, SLEEVE, STRAP, THUMB_BASE, THUMB_DIR, THUMB_LEN,  # noqa: E402
                            _arm_joints, _norm)

OUT = os.path.join(kit.ROOT, "models", "ranger_arm.glb")
SLEEVE_P, BRACER_P, STRAP_P, BUCKLE_P, HAND_P, GLOVE_P, NAIL_P = range(7)


def along(pts, radii, step=0.004):
    """Ellipsoids along points (x, y, z) with radii (rx, rz) each, lying along Y (a sleeve, a wrist, a palm)."""
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        n = max(2, int((b - a).length / step))
        for k in range(n + 1):
            t = k / n
            rx = radii[i][0] + (radii[i + 1][0] - radii[i][0]) * t
            rz = radii[i][1] + (radii[i + 1][1] - radii[i][1]) * t
            out.append(blob(a.lerp(b, t), (rx, step * 2.6, rz), segs=24, rings=10))
    return out


def thumb_line():
    td = Vector(_norm(THUMB_DIR))
    t1 = Vector(THUMB_BASE)
    t2 = t1 + td * THUMB_LEN[0]
    t3 = t2 + td * THUMB_LEN[1]
    return td, t1, t2, t3


def build():
    parts = []
    # ---- the sleeve, from the shoulder to the bracer
    parts.append(part(along([(0, -0.16, 0), (0, 0.0, 0), (0, 0.15, 0), (0, 0.26, 0), (0, 0.30, 0), (0, 0.34, 0), (0, 0.41, 0)],
                            [(0.058, 0.056), (0.060, 0.058), (0.054, 0.052), (0.049, 0.047), (0.048, 0.046), (0.049, 0.047),
                             (0.046, 0.043)], 0.006), SLEEVE_P, 0.0022, 6000, smooth=4))
    # ---- the bracer, its two straps and their buckles
    parts.append(part(along([(0, 0.395, 0), (0, 0.41, 0), (0, 0.47, 0), (0, 0.535, 0), (0, 0.548, 0)],
                            [(0.047, 0.044), (0.050, 0.047), (0.044, 0.040), (0.035, 0.029), (0.032, 0.026)], 0.004),
                      BRACER_P, 0.0016, 5000, smooth=4))
    for yy, (rx, rz) in ((0.425, (0.0510, 0.0480)), (0.505, (0.0410, 0.0360))):
        parts.append(part(along([(0, yy - 0.009, 0), (0, yy + 0.009, 0)], [(rx, rz), (rx - 0.002, rz - 0.002)], 0.003),
                          STRAP_P, 0.0012, 2000, smooth=2))
        parts.append(part([blob((0.0, yy, rz + 0.002), (0.0075, 0.0085, 0.003), segs=16, rings=8)], BUCKLE_P))
    # ---- the hand: wrist, palm, the ball of the thumb, knuckles, fingers and thumb, fused into one smooth skin
    obs = along([(0, 0.538, 0), (0, 0.560, 0), (0, 0.578, 0)], [(0.0300, 0.0230), (0.0280, 0.0205), (0.0290, 0.0190)], 0.003)
    obs += along([(0, 0.572, -0.001), (0, 0.592, -0.002), (0, 0.625, -0.002), (0.0005, 0.655, -0.001), (0.0005, 0.670, 0.0)],
                 [(0.0295, 0.0190), (0.0360, 0.0175), (0.0420, 0.0156), (0.0440, 0.0132), (0.0430, 0.0112)], 0.003)
    obs.append(blob((-0.026, 0.606, -0.0115), (0.0160, 0.0280, 0.0140), segs=16, rings=10))       # the ball of the thumb
    obs.append(blob((0.030, 0.614, -0.0095), (0.0120, 0.0300, 0.0110), segs=16, rings=10))        # the heel of the hand
    for kx, ky, kz, kr in ((-0.031, 0.667, 0.005, 0.0100), (-0.010, 0.671, 0.007, 0.0105), (0.011, 0.667, 0.005, 0.0098),
                           (0.031, 0.656, 0.002, 0.0088)):
        obs.append(blob((kx, ky, kz), (kr, kr * 1.1, kr * 0.85), segs=16, rings=10))              # knuckles
    for name, (x, yk, z), lens, r in FINGERS:
        y1, y2 = yk, yk + lens[0]
        y3, y4 = y2 + lens[1], y2 + lens[1] + lens[2]
        pts = [(x, y1 - 0.006, z), (x, (y1 + y2) * 0.5, z - 0.0005), (x, y2, z), (x, (y2 + y3) * 0.5, z - 0.0004), (x, y3, z),
               (x, (y3 + y4) * 0.5, z - 0.0003), (x, y4 - 0.004, z - 0.0004)]
        rad = [r * 1.04, r * 0.96, r * 1.00, r * 0.90, r * 0.92, r * 0.84, r * 0.70]
        obs.append(curve(pts, rad, 6))
        obs.append(blob((x, y4 - 0.0052, z - 0.0015), (r * 0.80, r * 0.85, r * 0.72), segs=14, rings=10))   # the pad of the tip
    td, t1, t2, t3 = thumb_line()
    obs.append(curve([t1 - td * 0.008, (t1 + t2) * 0.5, t2, (t2 + t3) * 0.5, t3 - td * 0.004],
                     [0.0130, 0.0120, 0.0112, 0.0102, 0.0082], 6))
    obs.append(blob(t3 - td * 0.006 + Vector((0.0, 0.0, -0.001)), (0.0085, 0.0085, 0.0072), segs=14, rings=10))
    parts.append(part(obs, HAND_P, 0.0009, 14000, smooth=5))
    # ---- the band of glove leather round the palm (the fingers stay bare)
    parts.append(part(along([(0, 0.598, -0.002), (0, 0.612, -0.002), (0, 0.634, -0.002), (0, 0.646, -0.0015)],
                            [(0.0395, 0.0200), (0.0430, 0.0196), (0.0458, 0.0182), (0.0462, 0.0168)], 0.003),
                      GLOVE_P, 0.0012, 3000, smooth=3))
    # ---- the nails, on the backs of the fingertips and the thumb
    nails = []
    for name, (x, yk, z), lens, r in FINGERS:
        y4 = yk + sum(lens)
        nails.append(blob((x, y4 - 0.0080, z + r * 0.62), (r * 0.62, r * 0.95, r * 0.22), (6.0, 0.0, 0.0), segs=14, rings=8))
    tip = t3 - td * 0.009
    nail = blob((tip.x, tip.y, tip.z + 0.0060), (0.0062, 0.0085, 0.0018), segs=14, rings=8)
    nail.rotation_euler = td.to_track_quat("Y", "Z").to_euler()
    nails.append(nail)
    parts.append(part(nails, NAIL_P))
    mesh = kit._join(parts, "RangerArm")
    bpy.ops.object.shade_smooth()
    return mesh


# ====================================================================== colours, joints, weights
def paint(mesh):
    me = mesh.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        if r == SLEEVE_P:
            c, m = SLEEVE[:3], "cloth"
        elif r == BRACER_P:
            c, m = BRACER[:3], "leather"
        elif r == STRAP_P:
            c, m = STRAP[:3], "leather"
        elif r == BUCKLE_P:
            c, m = (0.62, 0.55, 0.34), "metal"
        elif r == GLOVE_P:
            c, m = GLOVE[:3], "leather"
        elif r == NAIL_P:
            c, m = (min(1.0, SKIN[0] * 1.08), SKIN[1] * 0.98, SKIN[2] * 1.02), "skin"
        else:
            c, m = SKIN[:3], "skin"
            # a little redder over the knuckles and at the fingertips, paler in the palm
            if p.z > 0.0 and 0.655 < p.y < 0.680:
                c = (min(1.0, c[0] * 1.03), c[1] * 0.97, c[2] * 0.96)
            if p.z < -0.010 and p.y < 0.666:
                c = (min(1.0, c[0] * 1.04), min(1.0, c[1] * 1.04), min(1.0, c[2] * 1.03))
        col.data[v.index].color = (c[0], c[1], c[2], MAT[m])


def weights(mesh, J):
    """At most two joints a vertex: the sleeve with the upper arm and the forearm, the bracer with the
    forearm, the wrist from the forearm into the hand, each finger from the hand through its three joints
    (by which finger is nearest), the thumb along its line."""
    me = mesh.data
    reg = me.attributes["region"].data
    td, t1, t2, t3 = thumb_line()
    out = []
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        if r == SLEEVE_P:
            w = sstep(0.25, 0.35, p.y)
            out.append((("farm", w), ("uarm", 1.0 - w)))
            continue
        if r in (BRACER_P, STRAP_P, BUCKLE_P):
            out.append((("farm", 1.0),))
            continue
        if r == GLOVE_P:
            out.append((("hand", 1.0),))
            continue
        # the thumb: near its line, on the thumb's side of the palm
        q = p - t1
        tt = q.dot(td) / (t3 - t1).length
        off = (q - td * q.dot(td)).length
        if p.x < -0.020 and tt > -0.15 and off < 0.016:
            if tt < 0.25:
                w = sstep(-0.15, 0.25, tt)
                out.append((("thumb1", w), ("hand", 1.0 - w)))
            else:
                k = THUMB_LEN[0] / (THUMB_LEN[0] + THUMB_LEN[1])
                w = sstep(k - 0.08, k + 0.08, tt)
                out.append((("thumb2", w), ("thumb1", 1.0 - w)))
            continue
        if p.y < 0.585:
            w = sstep(0.545, 0.580, p.y)
            out.append((("hand", w), ("farm", 1.0 - w)))
            continue
        # a finger, or the palm
        name, (x, yk, z), lens, rr = min(FINGERS, key=lambda f: abs(f[1][0] - p.x))
        y2 = yk + lens[0]
        y3 = y2 + lens[1]
        if p.y < yk - 0.006 or r == NAIL_P and False:
            out.append((("hand", 1.0),))
        elif p.y < yk + 0.006:
            w = sstep(yk - 0.006, yk + 0.006, p.y)
            out.append(((name + "1", w), ("hand", 1.0 - w)))
        elif p.y < y2 + 0.004:
            w = sstep(y2 - 0.004, y2 + 0.004, p.y)
            out.append(((name + "2", w), (name + "1", 1.0 - w)))
        else:
            w = sstep(y3 - 0.004, y3 + 0.004, p.y)
            out.append(((name + "3", w), (name + "2", 1.0 - w)))
    return out


def rig(mesh):
    joints = _arm_joints(1.0)
    pos = {n: Vector(p) for n, _q, p in joints}
    kids = {}
    for n, parent, _p in joints:
        if parent:
            kids.setdefault(parent, []).append(n)
    bones = []
    for n, parent, p in joints:
        if n in ("uarm", "farm"):
            t = pos["farm"] if n == "uarm" else pos["hand"]
        elif n == "hand":
            t = Vector((0.0, 0.66, 0.0))
        elif n in kids:
            t = pos[kids[n][0]]
        else:                                           # (a last joint: on along the finger, or the thumb)
            d = (Vector(p) - pos[parent]).normalized()
            t = Vector(p) + d * 0.02
        bones.append((n, p, tuple(t), parent))
    arm = bpy.data.armatures.new("RangerArmRig")
    ob = bpy.data.objects.new("RangerArmRig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for n, h, t, parent in bones:
        b = arm.edit_bones.new(n)
        b.head, b.tail = Vector(h), Vector(t)
        if parent:
            b.parent = made[parent]
        made[n] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {n: mesh.vertex_groups.new(name=n) for n, _p, _q in joints}
    for i, ws in enumerate(weights(mesh, None)):
        for j, w in ws:
            if w > 1e-4:
                groups[j].add([i], w, "REPLACE")
    mesh.parent = ob
    mod = mesh.modifiers.new("rig", "ARMATURE")
    mod.object = ob
    return ob


def main():
    args = sys.argv[1:]
    kit.clear()
    mesh = build()
    paint(mesh)
    rig_ob = rig(mesh)
    if "--preview" in args:
        from people import preview_material
        folder = args[args.index("--preview") + 1]
        preview_material(mesh)
        hand_pictures(folder, mesh)
        mesh.data.materials.clear()
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    rig_ob.select_set(True)
    bpy.context.view_layer.objects.active = rig_ob
    bpy.ops.export_scene.gltf(filepath=OUT, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_yup=True, export_def_bones=False, export_vertex_color="ACTIVE",
                              export_all_vertex_colors=False)
    print("ranger_arm.glb: %d triangles, %d joints -> %s" % (sum(len(p.vertices) - 2 for p in mesh.data.polygons),
                                                            len(rig_ob.data.bones), OUT))


def hand_pictures(folder, mesh):
    import math as m_
    from mathutils import Euler
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    sc.render.resolution_x, sc.render.resolution_y = 560, 380
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.80, 0.85, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = Euler((m_.radians(30), 0.0, m_.radians(-30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 60
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos, look in (("back", (0.10, 0.56, 0.32), (0.0, 0.64, 0.0)), ("palm", (-0.08, 0.58, -0.32), (0.0, 0.64, 0.0)),
                             ("side", (-0.36, 0.64, 0.06), (0.0, 0.64, 0.0)), ("arm", (0.55, 0.05, 0.65), (0.0, 0.40, 0.0))):
        cam.location = pos
        cam.rotation_euler = (Vector(look) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "arm_%s.png" % label)
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()
