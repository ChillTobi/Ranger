"""Build Rayna's sword in Blender and export it to models/sword.glb (pip install bpy):

    python tools/models/sword.py
    python tools/models/sword.py --preview DIR

An arming sword of the plain kind: a straight blade with two edges, a fuller down the first two thirds of
it, tapering to a point fit to thrust; the steel polished long ago and kept, grey with use, its edges
bright. A straight crossguard of a square bar that widens a little to its ends; a grip of wood bound in
dark leather, a twist of wire at either end; a wheel pommel with its faces bevelled and the tang peened
over its end.

In the frame of the sword the game builds from code (items.build_sword): held like the axe, the grip at the
origin, the blade along +Y; its flat faces look along X, its edges to +Z and -Z."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from spear import body, lathe_y, tagged  # noqa: E402

from game.figure import MAT  # noqa: E402

BLADE, FULLER, GUARD, GRIP, WIRE, POMMEL = range(6)
B0, B1 = 0.088, 0.85            # the blade: from the guard to the point (Y)


def half_width(t):
    """The blade's half width, t from the guard (0) to the point (1)."""
    if t >= 1.0:
        return 0.0
    w = 0.0235 - 0.0075 * t                                         # a steady taper ...
    if t > 0.80:                                                    # ... and the point
        w *= math.sqrt(max(0.0, 1.0 - ((t - 0.80) / 0.20) ** 1.6))
    return w


def blade():
    """The blade: its section a flat lens, thinner to the edges; along the fuller a shallow groove on both
    faces."""
    rows = []
    n, sides = 44, 16
    for i in range(n + 1):
        t = i / n
        y = B0 + (B1 - B0) * t
        w = max(half_width(t), 0.0004)
        th = 0.0034 * (1.0 - 0.55 * t) + 0.0004                     # half the thickness at the middle
        ring = []
        for k in range(sides):
            a = k / sides * math.tau
            ca, sa = math.cos(a), math.sin(a)
            z = w * ca
            u = abs(ca)
            x = th * (1.0 - u ** 1.8) ** 0.8 * (1.0 if sa >= 0 else -1.0)
            if t < 0.66 and u < 0.40:                               # the fuller, a groove down each face
                f = (1.0 - (u / 0.40) ** 2) * min(1.0, t / 0.04) * min(1.0, (0.66 - t) / 0.06)
                x *= 1.0 - 0.40 * f
            ring.append((x, y, z))
        rows.append(ring)
    ob = body(rows, "blade")
    reg = ob.data.attributes.new("region", "FLOAT", "POINT")
    for v in ob.data.vertices:
        t = (v.co.y - B0) / (B1 - B0)
        reg.data[v.index].value = float(FULLER if (t < 0.66 and abs(v.co.z) < 0.40 * max(half_width(t), 1e-4)) else BLADE)
    return ob


def guard():
    """The crossguard: a square bar across the edges (Z), a little wider at its ends, which are rounded off."""
    rows = []
    n = 16
    for i in range(n + 1):
        t = i / n
        z = -0.092 + 0.184 * t
        u = abs(z) / 0.092
        hx = 0.0105 + 0.0025 * u ** 3
        hy = 0.0085 + 0.0020 * u ** 3
        ring = []
        for k in range(8):
            a = (k + 0.5) / 8 * math.tau
            ring.append((hx * math.cos(a) * 1.15, 0.076 + hy * math.sin(a) * 1.15, z))
        rows.append(ring)
    ob = body(rows, "guard")
    bev = ob.modifiers.new("s", "SUBSURF")
    bev.levels = 1
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=bev.name)
    return tagged(ob, GUARD)


def grip():
    """The grip: wood swelling a little in the middle, bound in leather (cords under it show as ridges)."""
    prof = [(-0.098, 0.0135)]
    for k in range(1, 20):
        y = -0.098 + 0.162 * k / 20
        t = k / 20
        r = 0.0140 + 0.0018 * math.sin(math.pi * t)
        if k in (6, 13):
            r += 0.0010
        prof.append((y, r))
    prof.append((0.064, 0.0138))
    out = [tagged(lathe_y(prof, 14, "grip"), GRIP)]
    # the wire at either end: a few turns
    for y0 in (-0.097, 0.054):
        for k in range(3):
            bpy.ops.mesh.primitive_torus_add(major_radius=0.0142, minor_radius=0.0013, major_segments=16, minor_segments=5,
                                             location=(0.0, y0 + k * 0.0029, 0.0), rotation=(math.radians(90.0), 0.0, 0.0))
            out.append(tagged(kit._join([bpy.context.active_object], "wire"), WIRE))
    return out


def pommel():
    """A wheel pommel: a disc with bevelled faces, in the plane of the blade, and the peened end of the tang."""
    prof = [(-0.0145, 0.0), (-0.0145, 0.016), (-0.0090, 0.0245), (0.0090, 0.0245), (0.0145, 0.016), (0.0145, 0.0)]
    rows = []
    for k in range(24):
        a = k / 24 * math.tau
        ring = []
        for x, r in prof:
            ring.append((x, -0.124 + r * math.sin(a), r * math.cos(a)))
        rows.append(ring)
    rows.append(rows[0])
    ob = body(rows[:-1], "pommel", caps=(False, False))
    # close it round: bridge the last row to the first
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bm.verts.ensure_lookup_table()
    m = len(prof)
    last, first = [bm.verts[23 * m + j] for j in range(m)], [bm.verts[j] for j in range(m)]
    for j in range(m - 1):
        bm.faces.new((last[j], first[j], first[j + 1], last[j + 1]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    out = [tagged(ob, POMMEL)]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=5, radius=1.0, location=(0.0, -0.1488, 0.0))
    s = bpy.context.active_object
    s.scale = (0.0050, 0.0022, 0.0050)
    out.append(tagged(kit._join([s], "peen"), POMMEL))
    # the collar between the grip and the pommel
    out.append(tagged(lathe_y([(-0.104, 0.0090), (-0.101, 0.0105), (-0.099, 0.0105)], 12, "collar"), POMMEL))
    return out


def paint(ob):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        rid = int(round(reg[v.index].value))
        m = "metal"
        if rid in (BLADE, FULLER):
            k = noise(p, 300.0, 1.4)
            g = 0.52 + 0.07 * k
            c = (g, g * 1.01, g * 1.03)
            if rid == FULLER:
                c = (c[0] * 0.80, c[1] * 0.80, c[2] * 0.82)
            t = (p.y - B0) / (B1 - B0)
            if abs(p.z) > max(half_width(t), 1e-4) * 0.78:              # the honed edges
                c = (0.78, 0.79, 0.80)
            if noise(p, 700.0, 6.6) > 0.74:                             # faint stains of use
                c = (c[0] * 0.88, c[1] * 0.86, c[2] * 0.84)
        elif rid in (GUARD, POMMEL):
            k = noise(p, 500.0, 3.3)
            g = 0.36 + 0.08 * k
            c = (g, g, g * 1.02)
        elif rid == WIRE:
            c = (0.50, 0.48, 0.44)
        else:
            k = 0.85 + 0.25 * noise(p, 600.0, 9.1)
            c, m = (0.20 * k, 0.12 * k, 0.07 * k), "leather"
            if abs(p.y + 0.017) < 0.045 and noise(p, 200.0, 2.0) > 0.55:     # worn paler where the hand grips
                c = (c[0] * 1.35, c[1] * 1.30, c[2] * 1.25)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = kit._join([blade(), guard()] + grip() + pommel(), "Sword")
    paint(ob)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))
    if "--preview" in args:
        from previews import shoot
        shoot(args[args.index("--preview") + 1], ob, "sword",
              (("whole", (1.45, 0.36, 0.25), (0.0, 0.36, 0.0)), ("hilt", (0.32, 0.0, 0.18), (0.0, -0.02, 0.0))))
    from previews import export
    export(ob, "sword")


if __name__ == "__main__":
    main()
