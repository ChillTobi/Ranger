"""Build the smith's hammer, the anvil and the forge in Blender and export them to models/hammer.glb,
models/anvil.glb, models/forge.glb and models/forge_coals.glb (pip install bpy):

    python tools/models/smithy.py [--preview DIR]

The hammer: an ash handle about 34 cm long and an iron head across its top, a flat square face on one side
and a wedge-shaped peen on the other, held by a wedge; in the frame of the woodsman's axe (the handle along
+Y, the hand at the origin, the face towards -Z).

The anvil: a London-pattern anvil of dark iron, about 50 cm long, with a bright, worn face, a rounded horn,
a square heel with its hardy hole, a narrow waist and four feet, set on a thick, round stump of oak bound
with an iron band. Its origin is on the ground under the middle of the stump; the face is 0.74 m high.

The forge: a waist-high hearth of rough fieldstones laid in clay, 1.2 m wide and 0.9 m deep, with a hollow
on top for the coals; behind it a narrow chimney of stones rising to 2.1 m with a hood over the hearth; on
its right side a pair of leather bellows in a wooden frame, its iron nozzle into the hearth. The coal bed
is a model of its own (forge_coals) so that the game can make it glow. Its origin is on the ground under
the middle of the hearth; the front (where the smith stands) looks towards -Y.

The game's axes and size: metres, Z up."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

ASH = (0.62, 0.46, 0.28)
OAK = (0.40, 0.27, 0.15)
IRON = (0.22, 0.23, 0.25)
IRON_DARK = (0.14, 0.15, 0.16)
BRIGHT = (0.62, 0.63, 0.66)
STUMP_H = 0.42


def _mesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(ob, fn):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        c = fn(v.co, v.normal)
        col.data[v.index].color = (min(max(c[0], 0.0), 1.0), min(max(c[1], 0.0), 1.0), min(max(c[2], 0.0), 1.0), 1.0)


def iron(base, bright_up=None):
    def f(p, n):
        k = 0.80 + 0.30 * noise(p, 160.0, 2.6)
        c = [base[0] * k, base[1] * k, base[2] * k]
        if noise(p, 60.0, 8.1) > 0.70:
            c = [c[0] * 1.15 + 0.05, c[1] * 0.88, c[2] * 0.72]                # rust
        if bright_up is not None and n.z > 0.85 and p.z > bright_up:
            c = [BRIGHT[0] * k, BRIGHT[1] * k, BRIGHT[2] * k]                 # the worn face
        return c
    return f


def wood(base, along="y"):
    def f(p, n):
        if along == "y":
            grain = math.sin(math.atan2(p.z, p.x) * 9.0 + 3.0 * noise(p, 40.0, 1.3) + p.y * 4.0)
        else:                                                                    # the stump: rings on top
            r = math.hypot(p.x, p.y)
            grain = math.sin(r * 260.0 + 2.0 * noise(p, 30.0, 2.0)) if n.z > 0.8 else \
                math.sin(math.atan2(p.y, p.x) * 14.0 + 3.0 * noise(p, 20.0, 1.0))
        k = 0.84 + 0.12 * grain + 0.08 * noise(p, 300.0, 5.0)
        return [base[0] * k, base[1] * k, base[2] * k]
    return f


def tube(name, rings, segs, fn, axis="y"):
    """A round body from (t, rx, rz) rings along `axis` (y: the ring in x, z; z: the ring in x, y)."""
    bm = bmesh.new()
    rows = []
    for t, rx, rz in rings:
        row = []
        for i in range(segs):
            a = 2 * math.pi * i / segs
            if axis == "y":
                row.append(bm.verts.new((rx * math.cos(a), t, rz * math.sin(a))))
            else:
                row.append(bm.verts.new((rx * math.cos(a), rz * math.sin(a), t)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def loft(name, sections, fn, axis="z"):
    """A body through rectangular sections (t, c1, c2, h1, h2): along z the rectangles lie in (x, y) round
    (c1, c2) with half sizes (h1, h2); along x they lie in (y, z). Closed at both ends."""
    bm = bmesh.new()
    rows = []
    for t, c1, c2, h1, h2 in sections:
        row = []
        for s1, s2 in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
            a, b = c1 + s1 * h1, c2 + s2 * h2
            row.append(bm.verts.new((a, b, t) if axis == "z" else (t, a, b)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def finish(obs, name, bevel=0.0):
    ob = kit._join(obs, name)
    if bevel:
        m = ob.modifiers.new("bevel", "BEVEL")
        m.width = bevel
        m.segments = 1
        m.limit_method = "ANGLE"
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def build_hammer():
    obs = [tube("handle", [(-0.095, 0.0135, 0.0170), (-0.080, 0.0145, 0.0180), (-0.060, 0.0122, 0.0155),
                           (0.120, 0.0110, 0.0140), (0.235, 0.0120, 0.0150)], 12, wood(ASH))]
    y0 = 0.225
    # the head across the top of the handle: the face towards -Z, the peen towards +Z (a wedge across X)
    head = [(-0.062, 0.0, y0, 0.0165, 0.0165), (-0.050, 0.0, y0, 0.0175, 0.0175), (-0.020, 0.0, y0, 0.0150, 0.0150),
            (0.020, 0.0, y0, 0.0150, 0.0150), (0.040, 0.0, y0, 0.0150, 0.0130), (0.062, 0.0, y0, 0.0160, 0.0030)]
    obs.append(loft("head", head, iron(IRON), axis="z"))
    # (the face itself, worn bright)
    obs.append(loft("face", [(-0.064, 0.0, y0, 0.0160, 0.0160), (-0.062, 0.0, y0, 0.0165, 0.0165)],
                    lambda p, n: BRIGHT, axis="z"))
    obs.append(loft("wedge", [(-0.004, 0.0, y0 + 0.018, 0.003, 0.008), (0.004, 0.0, y0 + 0.018, 0.003, 0.008)],
                    iron(IRON_DARK), axis="z"))
    ob = finish(obs, "Hammer")
    # the loft along z was built with the handle's y in its second centre: turn y0 into the right place
    return ob


def build_anvil():
    obs = []
    # the stump of oak, a little wider at the foot, bound with an iron band near the top
    obs.append(tube("stump", [(0.0, 0.215, 0.205), (0.03, 0.205, 0.195), (STUMP_H - 0.02, 0.190, 0.182),
                              (STUMP_H, 0.186, 0.178)], 20, wood(OAK, along="z"), axis="z"))
    obs.append(tube("band", [(STUMP_H - 0.075, 0.193, 0.185), (STUMP_H - 0.073, 0.197, 0.189),
                             (STUMP_H - 0.045, 0.197, 0.189), (STUMP_H - 0.043, 0.193, 0.185)], 20, iron(IRON_DARK),
                    axis="z"))
    z = STUMP_H
    # the feet and the base
    obs.append(loft("base", [(z, 0.0, 0.0, 0.135, 0.085), (z + 0.05, 0.0, 0.0, 0.115, 0.070),
                             (z + 0.09, 0.0, 0.0, 0.070, 0.050)], iron(IRON)))
    for sx in (-1, 1):
        for sy in (-1, 1):
            obs.append(loft("foot", [(z, sx * 0.125, sy * 0.075, 0.028, 0.022), (z + 0.035, sx * 0.105, sy * 0.062, 0.022, 0.018)],
                            iron(IRON)))
    # the waist, up to the body
    obs.append(loft("waist", [(z + 0.09, 0.0, 0.0, 0.070, 0.050), (z + 0.16, 0.0, 0.0, 0.055, 0.040),
                              (z + 0.22, 0.0, 0.0, 0.095, 0.052)], iron(IRON)))
    # the body: from the heel (+X, square) to where the horn begins (-X); the face on top
    top = 0.74
    obs.append(loft("body", [(0.215, 0.0, top - 0.050, 0.045, 0.040), (0.200, 0.0, top - 0.055, 0.050, 0.045),
                             (0.0, 0.0, top - 0.060, 0.052, 0.060), (-0.120, 0.0, top - 0.055, 0.050, 0.055)],
                    iron(IRON, bright_up=top - 0.003), axis="x"))
    # the horn: round, tapering and rising a little to its point
    bm_rings = []
    n = 8
    for k in range(n + 1):
        t = k / n
        x = -0.120 - 0.17 * t
        r = 0.048 * (1.0 - t) ** 0.85 + 0.004
        zc = top - 0.050 - 0.010 * t + 0.008 * math.sin(t * math.pi)
        bm_rings.append((x, r, zc))
    bm = bmesh.new()
    rows = []
    segs = 14
    for x, r, zc in bm_rings:
        rows.append([bm.verts.new((x, r * math.cos(2 * math.pi * i / segs), zc + r * math.sin(2 * math.pi * i / segs)))
                     for i in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    horn = _mesh(bm, "horn")
    paint(horn, iron(IRON))
    obs.append(horn)
    # the hardy hole and the pritchel hole in the heel: dark squares just above the face
    obs.append(loft("hardy", [(top - 0.002, 0.160, 0.0, 0.012, 0.012), (top + 0.0005, 0.160, 0.0, 0.012, 0.012)],
                    lambda p, n: (0.03, 0.03, 0.03)))
    obs.append(loft("pritchel", [(top - 0.002, 0.120, 0.0, 0.006, 0.006), (top + 0.0005, 0.120, 0.0, 0.006, 0.006)],
                    lambda p, n: (0.03, 0.03, 0.03)))
    return finish(obs, "Anvil")


FORGE_TOP = 0.78                 # the height of the hearth's rim


def stones(name, x0, x1, y0, y1, z0, z1, seed, size=0.11):
    """A wall of rough fieldstones filling a box: rows of lumpy stones, each a little different, grey to
    brown, with dark clay between them (a dark box just inside)."""
    import random
    rnd = random.Random(seed)
    obs = []
    core = loft(name + "_clay", [(z0, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - 0.02, (y1 - y0) / 2 - 0.02),
                                 (z1 - 0.01, (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 - 0.02, (y1 - y0) / 2 - 0.02)],
                lambda p, n: (0.30, 0.25, 0.20))
    obs.append(core)
    bm = bmesh.new()
    tl = bm.verts.layers.float.new("tone")
    bl = bm.verts.layers.float.new("brown")
    z = z0
    row = 0
    while z < z1 - 0.02:
        h = min(size * rnd.uniform(0.75, 1.0), z1 - z)
        for face in range(4):
            if face < 2:
                a0, a1, fixed = x0, x1, (y0 if face == 0 else y1)
            else:
                a0, a1, fixed = y0, y1, (x0 if face == 2 else x1)
            t = a0 + (size * 0.5 if row % 2 else 0.0) - size * 0.5
            while t < a1:
                w = size * rnd.uniform(0.9, 1.5)
                c0, c1 = max(t, a0), min(t + w, a1)
                if c1 - c0 > 0.02:
                    cx, cz = (c0 + c1) / 2, z + h / 2
                    hw, hh, hd = (c1 - c0) / 2 - 0.004, h / 2 - 0.004, 0.035
                    out = -1 if face in (0, 2) else 1
                    geo = bmesh.ops.create_cube(bm, size=1.0)
                    tone = rnd.uniform(0.85, 1.12)
                    brown = rnd.uniform(0.0, 0.06)
                    for v in geo["verts"]:
                        jit = [rnd.uniform(-0.12, 0.12) for _ in range(3)]
                        lx, lz, ld = v.co.x * (1 + jit[0]), v.co.z * (1 + jit[1]), v.co.y * (1 + jit[2])
                        bulge = 1.0 if ld * out > 0 else 0.0
                        u, d = cx + lx * 2 * hw, fixed + out * (ld * 2 * hd + bulge * 0.008)
                        v.co = (u, d, cz + lz * 2 * hh) if face < 2 else (d, u, cz + lz * 2 * hh)
                        v[tl] = tone
                        v[bl] = brown
                t += w
        z += h
        row += 1
    bm.verts.index_update()
    tones = {v.index: (v[tl], v[bl]) for v in bm.verts}
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        tone, brown = tones.get(v.index, (1.0, 0.0))
        k = tone * (0.85 + 0.2 * noise(v.co, 50.0, 3.0))
        soot = 0.55 if v.co.z > FORGE_TOP + 0.3 else 1.0
        col.data[v.index].color = ((0.50 + brown) * k * soot, (0.48 + brown * 0.5) * k * soot, 0.45 * k * soot, 1.0)
    for poly in me.polygons:
        poly.use_smooth = False
    obs.append(ob)
    return obs


def build_forge():
    obs = []
    # the hearth
    obs += stones("hearth", -0.60, 0.60, -0.42, 0.45, 0.0, FORGE_TOP, 11)
    # its top: a slab of clay round the hollow for the coals
    obs.append(loft("rim", [(FORGE_TOP - 0.02, 0.0, 0.0, 0.62, 0.45), (FORGE_TOP + 0.03, 0.0, 0.0, 0.60, 0.43)],
                    lambda p, n: [0.36 * (0.8 + 0.3 * noise(p, 40.0, 1.0)), 0.30 * (0.8 + 0.3 * noise(p, 40.0, 1.0)),
                                  0.25 * (0.8 + 0.3 * noise(p, 40.0, 1.0))]))
    # the chimney at the back, and the hood of stones over the back of the hearth
    obs += stones("chimney", -0.30, 0.30, 0.18, 0.48, FORGE_TOP + 0.03, 2.10, 13, size=0.10)
    obs.append(loft("hood", [(FORGE_TOP + 0.55, 0.0, 0.26, 0.42, 0.22), (FORGE_TOP + 0.75, 0.0, 0.30, 0.34, 0.18),
                             (FORGE_TOP + 0.95, 0.0, 0.33, 0.30, 0.15)],
                    lambda p, n: [0.20 * (0.8 + 0.3 * noise(p, 50.0, 2.0))] * 3))
    # the bellows on the right: a wooden frame, two boards and the leather between them, the nozzle in the side
    bx = 0.95
    for sx in (-0.18, 0.18):
        for sy in (-0.22, 0.22):
            obs.append(loft("leg", [(0.0, bx + sx, sy, 0.025, 0.025), (0.62, bx + sx, sy, 0.022, 0.022)], wood(OAK, "z")))
    obs.append(loft("rail", [(0.60, bx, 0.0, 0.22, 0.26), (0.63, bx, 0.0, 0.22, 0.26)], wood(OAK, "z")))
    obs.append(loft("board_lo", [(0.64, bx, -0.02, 0.17, 0.30), (0.665, bx, -0.02, 0.17, 0.30)], wood(OAK, "z")))
    obs.append(loft("leather", [(0.665, bx, -0.02, 0.17, 0.30), (0.74, bx, -0.03, 0.19, 0.31),
                                (0.80, bx, -0.03, 0.16, 0.28)], lambda p, n: [0.30 * (0.8 + 0.3 * noise(p, 80.0, 2.0)),
                                                                              0.18, 0.09]))
    obs.append(loft("board_hi", [(0.80, bx, -0.03, 0.16, 0.28), (0.825, bx, -0.03, 0.16, 0.28)], wood(OAK, "z")))
    obs.append(loft("handle", [(0.825, bx, -0.30, 0.012, 0.012), (0.83, bx, -0.42, 0.012, 0.012)], wood(OAK, "z")))
    obs.append(tube("nozzle", [(0.0, 0.022, 0.022), (0.36, 0.014, 0.014)], 10, iron(IRON_DARK), axis="y"))
    nz = obs[-1]
    nz.rotation_euler = (0.0, 0.0, math.radians(90.0))
    nz.location = (bx - 0.05, 0.0, 0.70)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    nz.select_set(True)
    bpy.context.view_layer.objects.active = nz
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return finish(obs, "Forge")


def build_coals(hot=False):
    """The bed of charcoal in the hollow of the hearth: lumps, grey and cold, or (hot) glowing, white-yellow
    in the middle and red at the edge. (The game shows the one or the other.)"""
    import random
    rnd = random.Random(5)
    bm = bmesh.new()
    for k in range(60):
        a = rnd.uniform(0.0, math.tau)
        r = math.sqrt(rnd.random())
        x, y = math.cos(a) * r * 0.30, math.sin(a) * r * 0.22 - 0.06
        s = rnd.uniform(0.025, 0.045)
        geo = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)
        for v in geo["verts"]:
            v.co.x += x + rnd.uniform(-0.004, 0.004)
            v.co.y += y
            v.co.z = v.co.z * 0.6 + FORGE_TOP + 0.03 + 0.03 * (1 - r)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, "CoalsHot" if hot else "Coals")

    def f(p, n):
        r = math.hypot(p.x / 0.30, (p.y + 0.06) / 0.22)
        k = 0.6 + 0.6 * noise(p, 120.0, 4.0)
        heat = max(0.0, 1.0 - r) * k
        if hot:
            return [0.45 + 0.55 * heat, 0.10 + 0.70 * heat * heat, 0.03 + 0.25 * heat ** 3]
        g = 0.16 + 0.16 * heat                          # charcoal grey; lighter in the middle
        return [g, g * 0.95, g * 0.92]
    paint(ob, f)
    for poly in ob.data.polygons:
        poly.use_smooth = False
    return ob


WHEEL_Z = 0.86                   # the grindstone's axle above the ground
WHEEL_R = 0.32


def build_grindstone():
    """The frame of the grindstone: two A-shaped trestles of oak joined by rails, bearings for the axle on
    top, the crank on the right, and a trough of water under the wheel. (The wheel is its own model, so that
    the game can turn it.) The axle runs along X."""
    obs = []
    for sx in (-0.17, 0.17):
        for sy in (-1, 1):
            obs.append(loft("leg", [(0.0, sx, sy * 0.30, 0.03, 0.03), (WHEEL_Z, sx, sy * 0.03, 0.03, 0.03)],
                            wood(OAK, "z")))
        obs.append(loft("bearing", [(WHEEL_Z - 0.04, sx, 0.0, 0.035, 0.06), (WHEEL_Z + 0.04, sx, 0.0, 0.035, 0.06)],
                        wood(OAK, "z")))
        obs.append(loft("brace", [(0.25, sx, 0.0, 0.025, 0.22), (0.29, sx, 0.0, 0.025, 0.20)], wood(OAK, "z")))
    for sy in (-0.22, 0.22):
        obs.append(loft("rail", [(-0.20, 0.0, sy, 0.02, 0.025), (0.20, 0.0, sy, 0.02, 0.025)], wood(OAK, "z"), axis="x")
                   if False else loft("rail", [(-0.20, sy, 0.27, 0.02, 0.025), (0.20, sy, 0.27, 0.02, 0.025)],
                                      wood(OAK, "z"), axis="x"))
    # the trough: a box of boards with dark water in it, under the wheel
    obs.append(loft("trough", [(0.30, 0.0, 0.0, 0.10, 0.30), (0.52, 0.0, 0.0, 0.11, 0.32)], wood(OAK, "z")))
    obs.append(loft("water", [(0.505, 0.0, 0.0, 0.095, 0.29), (0.51, 0.0, 0.0, 0.095, 0.29)],
                    lambda p, n: (0.10, 0.14, 0.16)))
    # the crank: an iron arm off the axle's right end and a wooden handle
    obs.append(loft("crank", [(0.20, 0.0, WHEEL_Z, 0.008, 0.012), (0.215, 0.0, WHEEL_Z, 0.008, 0.012)],
                    iron(IRON_DARK), axis="x"))
    obs.append(loft("arm", [(WHEEL_Z - 0.01, 0.215, -0.01, 0.006, 0.012), (WHEEL_Z - 0.20, 0.215, -0.01, 0.006, 0.012)],
                    iron(IRON_DARK)))
    obs.append(tube("handle", [(0.215, 0.014, 0.014), (0.33, 0.014, 0.014)], 8, wood(ASH), axis="y"))
    hd = obs[-1]
    hd.rotation_euler = (0.0, 0.0, math.radians(-90.0))
    hd.location = (0.0, -0.01, WHEEL_Z - 0.20)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    hd.select_set(True)
    bpy.context.view_layer.objects.active = hd
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return finish(obs, "Grindstone")


def build_wheel():
    """The wheel: a disc of grey-yellow sandstone round an iron axle, worn smooth on its rim; its middle at
    the origin, the axle along X."""
    bm = bmesh.new()
    segs = 36
    half = 0.045
    rings = []
    for x, r in ((-half, WHEEL_R - 0.01), (-half + 0.008, WHEEL_R), (half - 0.008, WHEEL_R), (half, WHEEL_R - 0.01)):
        rings.append([bm.verts.new((x, r * math.cos(2 * math.pi * i / segs), r * math.sin(2 * math.pi * i / segs)))
                      for i in range(segs)])
    for a, b in zip(rings[:-1], rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rings[0][::-1])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, "wheel")

    def f(p, n):
        k = 0.82 + 0.25 * noise(p, 90.0, 2.0)
        c = [0.66 * k, 0.60 * k, 0.48 * k]
        r = math.hypot(p.y, p.z)
        if abs(n.x) > 0.7 and int(r * 40.0) % 3 == 0:
            c = [x * 0.9 for x in c]                                    # the rings of the bedding
        if abs(n.x) < 0.5:
            c = [x * 0.8 for x in c]                                    # the rim, wet and dark
        return c
    paint(ob, f)
    for poly in ob.data.polygons:
        poly.use_smooth = False
    axle = tube("axle", [(-0.21, 0.012, 0.012), (0.21, 0.012, 0.012)], 8, iron(IRON_DARK), axis="y")
    axle.rotation_euler = (0.0, 0.0, math.radians(90.0))
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    axle.select_set(True)
    bpy.context.view_layer.objects.active = axle
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    hub = tube("hub", [(-0.06, 0.035, 0.035), (0.06, 0.035, 0.035)], 10, iron(IRON), axis="y")
    hub.rotation_euler = (0.0, 0.0, math.radians(90.0))
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    hub.select_set(True)
    bpy.context.view_layer.objects.active = hub
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return finish([ob, axle, hub], "Wheel")


def preview(folder, obs):
    from mathutils import Euler, Vector
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 520, 420
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for ob in obs:
        preview_material(ob)
    views = {"Hammer": (Vector((0.0, 0.08, 0.0)), (0.55, -0.25, 0.30)),
             "Anvil": (Vector((0.0, 0.0, 0.45)), (1.3, -1.5, 1.2)),
             "Forge": (Vector((0.2, 0.0, 0.9)), (2.4, -3.0, 2.0)),
             "Grindstone": (Vector((0.0, 0.0, 0.6)), (1.6, -1.6, 1.3)), "Wheel": (Vector((0, 0, 0)), (0.9, -0.6, 0.4)), "Coals": (Vector((0, 0, 0.8)), (0.6, -0.8, 1.4))}
    for ob in obs:
        for o in obs:
            o.hide_render = o is not ob
        aim, pos = views[ob.name]
        cam.location = pos
        cam.rotation_euler = (aim - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s.png" % ob.name.lower())
        bpy.ops.render.render(write_still=True)


def export(ob, name):
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))


def main():
    args = sys.argv[1:]
    kit.clear()
    hammer = build_hammer()
    anvil = build_anvil()
    forge = build_forge()
    coals = build_coals()
    hot = build_coals(hot=True)
    grind = build_grindstone()
    wheel = build_wheel()
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], [hammer, anvil, forge, coals, grind, wheel])
    export(hammer, "hammer")
    export(anvil, "anvil")
    export(forge, "forge")
    export(coals, "forge_coals")
    export(hot, "forge_coals_hot")
    export(grind, "grindstone")
    export(wheel, "grindstone_wheel")


if __name__ == "__main__":
    main()
