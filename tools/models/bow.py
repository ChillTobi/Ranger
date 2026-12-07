"""Build the ranger's yew longbow in Blender and export it to models/bow.glb (pip install bpy):

    python tools/models/bow.py
    python tools/models/bow.py --preview DIR

A self bow of yew, as such bows are: the pale sapwood on its back (the side away from the archer), the
dark red-brown heartwood in its belly, a D in section (a flat back, a rounded belly), tapering to tips of
horn with grooves for the string; a grip of leather, wound and stitched, with a small pad for the arrow to
rest on; a string of linen with a loop at each tip and a red serving where the arrow is nocked.

It is built on the game's bow (game/items.py: BOW_JOINTS, build_bow): the same joints (the grip, the upper
and the lower limb, the nock), the same line of the stave (_bow_limb_y) and its size, the same weights (the
limbs bend about the grip at the draw, the middle of the string goes back with the nock), so that drawing
and loosing it, and what is laid on it (the hide on its back, the stronger string: build_bow_backing,
build_bow_cord), fit as they fit the bow built in code. Z: along the bow (the upper tip up), -Y: towards
the archer (the string), X: across."""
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
from game.items import BOW_BRACE, BOW_JOINTS, BOW_NOCK_Z, BOW_TIP_Z, _bow_limb_y  # noqa: E402

OUT = os.path.join(kit.ROOT, "models", "bow.glb")
GRIP = 0.062                    # the leather grip: half its length
STAVE, HORN, LEATHER, STITCH, PAD, STRING, SERVING, HIDE, SINEW, CORD, CORD_SERVING = range(11)


def half_sizes(z):
    """Half the stave's width (x) and depth (y) at z, as the bow built in code has them."""
    t = abs(z) / BOW_TIP_Z
    return 0.0125 * (1.0 - 0.55 * t) + 0.002, 0.0155 * (1.0 - 0.6 * t) + 0.002


def tangent(z, e=0.002):
    a = Vector((0.0, _bow_limb_y(z - e), z - e))
    b = Vector((0.0, _bow_limb_y(z + e), z + e))
    return (b - a).normalized()


def d_section(z, segs=20, grow=0.0):
    """Points round the stave's section at z: a D, its flat back to +Y (away from the archer) and its
    belly rounded towards -Y; in the plane square to the stave's line."""
    hx, hy = half_sizes(z)
    hx += grow
    hy += grow
    c = Vector((0.0, _bow_limb_y(z), z))
    tng = tangent(z)
    yv = Vector((0.0, 1.0, 0.0))
    yv = (yv - tng * yv.dot(tng)).normalized()             # "back" in the section's plane
    xv = Vector((1.0, 0.0, 0.0))
    pts = []
    for k in range(segs):
        a = k / segs * math.tau
        x, y = math.cos(a), math.sin(a)
        if y > 0:                                          # the back: nearly flat, its edges rounded
            y = 0.55 + 0.45 * y ** 3
            x = math.copysign(abs(x) ** 0.55, x)
        else:                                              # the belly: a round, deep arch
            y = 0.55 + 1.45 * y
        pts.append(c + xv * (x * hx) + yv * ((y - 0.25) * hy))     # (the back at +0.75 of the depth, the belly at -1.15)
    return pts


def loft(rings, name, close=True):
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in ring] for ring in rings]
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


def tagged(ob, rid):
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def build():
    parts = []
    # ---- the stave: dense sections along its line, from tip to tip (the horn tips are their own)
    n = 120
    tip = BOW_TIP_Z - 0.030
    zs = [-tip + 2.0 * tip * i / n for i in range(n + 1)]
    parts.append(tagged(loft([d_section(z) for z in zs], "stave"), STAVE))
    # ---- the horn tips: from the end of the wood, narrowing to a rounded point, with a groove for the string
    for s in (1.0, -1.0):
        zz = [s * (tip - 0.004 + 0.034 * k / 12) for k in range(13)]
        if s < 0:
            zz = zz[::-1]
        rings = []
        for z in zz:
            u = (abs(z) - (tip - 0.004)) / 0.034
            k = 1.06 * (1.0 - 0.55 * u ** 1.5)
            if 0.45 < u < 0.62:                            # the groove the string's loop sits in
                k *= 0.82
            hx, hy = half_sizes(tip)
            ring = d_section(min(abs(z), BOW_TIP_Z) * (1 if z > 0 else -1), grow=0.0)
            c = Vector((0.0, _bow_limb_y(z), z))
            rings.append([c + (p - Vector((0.0, _bow_limb_y(min(abs(z), BOW_TIP_Z) * (1 if z > 0 else -1)),
                                               min(abs(z), BOW_TIP_Z) * (1 if z > 0 else -1)))) * k for p in ring])
        parts.append(tagged(loft(rings, "horn"), HORN))
    # ---- the grip: leather over the middle, a little proud of the wood, with a seam of stitches on the belly
    zs = [-GRIP + 2.0 * GRIP * i / 30 for i in range(31)]
    parts.append(tagged(loft([d_section(z, grow=0.0022 + 0.0006 * math.cos(z / GRIP * math.pi * 0.5)) for z in zs],
                             "grip"), LEATHER))
    stitches = []
    for k in range(14):
        z = -GRIP + 0.006 + (2.0 * GRIP - 0.012) * k / 13
        hx, hy = half_sizes(z)
        c = Vector((0.0, _bow_limb_y(z) - (hy * 1.15 + 0.0030), z))
        bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=5, radius=1.0, location=c)
        st = bpy.context.active_object
        st.scale = (0.0028, 0.0008, 0.0011)
        stitches.append(st)
    parts.append(tagged(kit._join(stitches, "stitches"), STITCH))
    # ---- the pad the arrow rests on, on the left of the stave just above the grip
    hx, hy = half_sizes(GRIP)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=14, ring_count=8, radius=1.0, location=(-hx - 0.0018, _bow_limb_y(GRIP) - 0.002, GRIP + 0.010))
    pad = bpy.context.active_object
    pad.scale = (0.0045, 0.0120, 0.0090)
    parts.append(tagged(kit._join([pad], "pad"), PAD))
    # ---- the string: from the groove of one tip to the other, straight; a loop round each tip; the serving
    zt = BOW_TIP_Z - 0.012
    ys = -BOW_BRACE
    sec = 10
    rings = []
    zz = [zt - (2 * zt) * i / 80 for i in range(81)]
    for z in zz:
        r = 0.0021
        c = Vector((0.0, ys, z))
        rings.append([c + Vector((r * math.cos(k / sec * math.tau), r * math.sin(k / sec * math.tau), 0.0)) for k in range(sec)])
    parts.append(tagged(loft(rings, "string"), STRING))
    for s in (1.0, -1.0):                                  # a loop round each horn tip, in its groove
        zg = s * (tip - 0.004 + 0.034 * 0.535)
        hx, hy = half_sizes(tip)
        k = 1.06 * (1.0 - 0.55 * 0.535 ** 1.5) * 0.82
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.0017 / (hx * k), major_segments=18,
                                         minor_segments=6, location=(0.0, _bow_limb_y(zg) - 0.2 * hy * k, zg))
        lp = bpy.context.active_object
        lp.scale = (hx * k + 0.0008, hy * k * 1.0 + 0.0008, hx * k + 0.0008)
        parts.append(tagged(kit._join([lp], "loop"), STRING))
    sv = []
    for z in [BOW_NOCK_Z - 0.030 + 0.060 * i / 30 for i in range(31)]:     # (round the nocking point)
        c = Vector((0.0, ys, z))
        sv.append([c + Vector((0.0034 * math.cos(k / sec * math.tau), 0.0034 * math.sin(k / sec * math.tau), 0.0))
                   for k in range(sec)])
    parts.append(tagged(loft(sv, "serving"), SERVING))
    bow = kit._join(parts, "Bow")
    bpy.ops.object.shade_smooth()
    return bow


def paint(ob):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        m = "plain"
        if r in (STAVE, HORN):
            if r == HORN:
                k = 0.92 + 0.10 * noise(p, 700.0, 3.0)
                c = (0.80 * k, 0.72 * k, 0.56 * k)
                t = (abs(p.z) - (BOW_TIP_Z - 0.034)) / 0.034
                if t > 0.7:                                # the very tips, darker
                    c = (c[0] * 0.75, c[1] * 0.72, c[2] * 0.70)
            else:
                # sapwood on the back, heartwood in the belly, with the line between them wavering; the grain
                # runs along the stave, with a few pins (knots) and darker streaks
                yc = _bow_limb_y(p.z)
                hx, hy = half_sizes(p.z)
                back = (p.y - yc) / hy                     # about +0.75 on the back .. -1.15 deep in the belly
                line = 0.38 + 0.10 * math.sin(p.z * 37.0) + 0.06 * (noise(p, 90.0, 4.4) - 0.5)
                g = 0.5 + 0.5 * math.sin(p.z * 260.0 + 9.0 * noise(p, 40.0, 1.7) + p.x * 400.0)
                k = 0.86 + 0.14 * g + 0.06 * noise(p, 600.0, 2.2)
                if back > line:
                    c = (0.88 * k, 0.74 * k, 0.52 * k)     # the pale sapwood
                else:
                    c = (0.58 * k, 0.30 * k, 0.16 * k)     # the red-brown heartwood
                knot = noise(p, 140.0, 9.1)
                if knot > 0.80:
                    c = (c[0] * 0.70, c[1] * 0.62, c[2] * 0.58)
            m = "plain"
        elif r == LEATHER:
            k = 0.86 + 0.18 * noise(p, 500.0, 5.5)
            c, m = (0.30 * k, 0.19 * k, 0.11 * k), "leather"
            # (the edges of the windings, a little darker, at a slant)
            if math.sin((p.z * 1.0 + p.x * 0.6) * 520.0) > 0.85:
                c = (c[0] * 0.75, c[1] * 0.75, c[2] * 0.75)
        elif r == STITCH:
            c = (0.78, 0.72, 0.58)
        elif r == PAD:
            c, m = (0.40, 0.29, 0.18), "leather"
        elif r == SERVING:
            c = (0.50, 0.14, 0.10)
        else:
            c = (0.86, 0.82, 0.70)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def rig(ob):
    """The bow's joints, and its weights as build_bow gives them: the stave from the grip into the upper or
    the lower limb (fully the limb beyond 0.16 from the middle), the string with the nock, less and less
    towards its ends, which go with the limbs."""
    arm = bpy.data.armatures.new("BowRig")
    rg = bpy.data.objects.new("BowRig", arm)
    bpy.context.scene.collection.objects.link(rg)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rg
    bpy.ops.object.mode_set(mode="EDIT")
    tails = dict(grip=(0.0, 0.0, 0.05), upper=(0.0, 0.0, 0.30), lower=(0.0, 0.0, -0.30), nock=(0.0, -0.20, 0.0))
    made = {}
    for name, parent, p in BOW_JOINTS:
        b = arm.edit_bones.new(name)
        b.head, b.tail = Vector(p), Vector(tails[name])
        if parent:
            b.parent = made[parent]
        made[name] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    g = {name: ob.vertex_groups.new(name=name) for name, _q, _p in BOW_JOINTS}
    reg = ob.data.attributes["region"].data
    for v in ob.data.vertices:
        z = v.co.z
        r = int(round(reg[v.index].value))
        limb = "upper" if z >= 0.0 else "lower"
        if r in (STRING, SERVING, CORD, CORD_SERVING):
            # (drawn, the string runs straight from each tip to the nock, a V: so the nock's share falls off
            # evenly from the middle to the tips; the loops round the tips go with the limbs)
            on_string = v.co.y < -BOW_BRACE + 0.01 and abs(z) < BOW_TIP_Z - 0.02
            # (the V's point is where the arrow is nocked, at the height of the rest above the grip)
            reach = (BOW_TIP_Z - 0.012) - BOW_NOCK_Z if z >= BOW_NOCK_Z else (BOW_TIP_Z - 0.012) + BOW_NOCK_Z
            w = max(0.0, 1.0 - abs(z - BOW_NOCK_Z) / reach) if on_string else 0.0
            if w > 0.0:
                g["nock"].add([v.index], w, "REPLACE")
            if w < 1.0:
                g[limb].add([v.index], 1.0 - w, "REPLACE")
        else:
            w = min(1.0, max(0.0, (abs(z) - 0.06) / 0.10))
            if w > 0.0:
                g[limb].add([v.index], w, "REPLACE")
            if w < 1.0:
                g["grip"].add([v.index], 1.0 - w, "REPLACE")
    ob.parent = rg
    mod = ob.modifiers.new("rig", "ARMATURE")
    mod.object = rg
    return rg


# ====================================================================== the upgrades
def back_section(z, under=0.0002, over=0.0013, wrap=0.35, n=10):
    """A thin shell lying on the stave's flat back at z, wrapping a little round its edges: points round it
    (its outer face left to right, its inner face back)."""
    hx, hy = half_sizes(z)
    c = Vector((0.0, _bow_limb_y(z), z))
    tng = tangent(z)
    yv = Vector((0.0, 1.0, 0.0))
    yv = (yv - tng * yv.dot(tng)).normalized()
    xv = Vector((1.0, 0.0, 0.0))
    top, bottom = [], []
    for k in range(n + 1):
        u = -1.0 + 2.0 * k / n
        x = u * (hx * 1.02 + over)
        # (towards the edges the shell bends down round them)
        drop = wrap * hy * max(0.0, abs(u) - 0.75) / 0.25
        yb = 0.75 * hy - drop
        top.append(c + xv * x + yv * (yb + over))
        bottom.append(c + xv * (u * hx * 0.98) + yv * (yb - under))
    return top + bottom[::-1]


def build_backing():
    """Rawhide laid on the back of each limb, from the grip out to near the tip, bound on with sinew at both
    ends and once between: as build_bow_backing in the game lays it (from 0.075 to the tips)."""
    parts = []
    for s in (1.0, -1.0):
        z0, z1 = 0.075, BOW_TIP_Z - 0.040
        zs = [z0 + (z1 - z0) * i / 50 for i in range(51)]
        rings = [back_section(s * z) for z in (zs if s > 0 else zs[::-1])]
        parts.append(tagged(loft(rings, "hide"), HIDE))
        for zb in (0.100, 0.40, BOW_TIP_Z - 0.070):
            zz = [s * (zb - 0.012 + 0.024 * i / 6) for i in range(7)]
            if s < 0:
                zz = zz[::-1]
            parts.append(tagged(loft([d_section(z, grow=0.0026 + 0.0004 * math.sin(i / 6 * math.pi)) for i, z in enumerate(zz)],
                                     "binding"), SINEW))
    ob = kit._join(parts, "BowBacking")
    bpy.ops.object.shade_smooth()
    return ob


def build_cord():
    """The stronger string: a cord of twisted gut, thicker and darker than the linen one it covers, with a
    loop round each horn tip and a serving where the arrow is nocked."""
    zt = BOW_TIP_Z - 0.012
    ys = -BOW_BRACE
    sec = 10
    parts = []
    rings = []
    for i in range(121):
        z = zt - 2.0 * zt * i / 120
        c = Vector((0.0, ys, z))
        rings.append([c + Vector((0.0034 * math.cos(k / sec * math.tau), 0.0034 * math.sin(k / sec * math.tau), 0.0))
                      for k in range(sec)])
    parts.append(tagged(loft(rings, "cord"), CORD))
    tip = BOW_TIP_Z - 0.030
    for s in (1.0, -1.0):
        zg = s * (tip - 0.004 + 0.034 * 0.535)
        hx, hy = half_sizes(tip)
        k = 1.06 * (1.0 - 0.55 * 0.535 ** 1.5) * 0.82
        bpy.ops.mesh.primitive_torus_add(major_radius=1.0, minor_radius=0.0026 / (hx * k), major_segments=18,
                                         minor_segments=6, location=(0.0, _bow_limb_y(zg) - 0.2 * hy * k, zg))
        lp = bpy.context.active_object
        lp.scale = (hx * k + 0.0016, hy * k + 0.0016, hx * k + 0.0016)
        parts.append(tagged(kit._join([lp], "loop"), CORD))
    sv = []
    for i in range(31):
        z = BOW_NOCK_Z - 0.034 + 0.068 * i / 30
        c = Vector((0.0, ys, z))
        sv.append([c + Vector((0.0046 * math.cos(k / sec * math.tau), 0.0046 * math.sin(k / sec * math.tau), 0.0))
                   for k in range(sec)])
    parts.append(tagged(loft(sv, "serving"), CORD_SERVING))
    ob = kit._join(parts, "BowCord")
    bpy.ops.object.shade_smooth()
    return ob


def paint_upgrade(ob):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        m = "plain"
        if r == HIDE:
            k = 0.88 + 0.14 * noise(p, 220.0, 7.7) + 0.05 * noise(p, 900.0, 1.9)
            c, m = (0.82 * k, 0.72 * k, 0.54 * k), "leather"          # pale, mottled rawhide
        elif r == SINEW:
            wind = 0.5 + 0.5 * math.sin((p.z + math.atan2(p.x, p.y + 0.15) * 0.0016) * 1900.0)
            c = (0.58 - 0.10 * wind, 0.46 - 0.08 * wind, 0.30 - 0.05 * wind)
        elif r == CORD:
            twist = 0.5 + 0.5 * math.sin(p.z * 900.0 + math.atan2(p.x, p.y - (-BOW_BRACE)) * 3.0)
            c = (0.52 - 0.10 * twist, 0.40 - 0.08 * twist, 0.25 - 0.05 * twist)
        else:
            c = (0.20, 0.13, 0.09)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def export(ob, rg, path):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    rg.select_set(True)
    bpy.context.view_layer.objects.active = rg
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_yup=True, export_def_bones=False, export_vertex_color="ACTIVE",
                              export_all_vertex_colors=False)
    print("%s: %d triangles -> %s" % (os.path.basename(path), sum(len(p.vertices) - 2 for p in ob.data.polygons), path))


def main():
    """The bow, and what may be done to it: the hide on its back (bow_backing.glb) and the stronger string
    (bow_cord.glb), each on the bow's joints and weights (the game lays them over the bow: BowModel)."""
    args = sys.argv[1:]
    kit.clear()
    bow = build()
    paint(bow)
    rg = rig(bow)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], bow)
    export(bow, rg, OUT)
    for name, make in (("bow_backing", build_backing), ("bow_cord", build_cord)):
        kit.clear()
        ob = make()
        paint_upgrade(ob)
        rg = rig(ob)
        if "--preview" in args:
            preview(args[args.index("--preview") + 1], ob, name)
        export(ob, rg, os.path.join(kit.ROOT, "models", name + ".glb"))


def preview(folder, ob, name="bow"):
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
    sun.rotation_euler = Euler((math.radians(50), math.radians(10), math.radians(60)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos, at in (("side", (2.3, -0.10, 0.0), (0.0, -0.08, 0.0)), ("grip", (0.22, -0.30, 0.05), (0.0, -0.02, 0.0)),
                           ("tip", (0.16, -0.20, 0.78), (0.0, -0.13, 0.70)), ("back", (0.25, 0.32, 0.12), (0.0, 0.0, 0.05))):
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)
    ob.data.materials.clear()


if __name__ == "__main__":
    main()
