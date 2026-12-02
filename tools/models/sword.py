"""Build Rayna's sword in Blender and export it to models/sword.glb (pip install bpy):

    python tools/models/sword.py
    python tools/models/sword.py --preview DIR

A Celtic sword of the La Tene kind: a long iron blade with edges running parallel nearly all its length, a
low ridge down its middle, and a short rounded point, the steel grey with use and its edges bright. A small
bell-shaped guard of bronze that hugs the shoulders of the blade; a grip of dark wood, waisted for the hand,
set between bronze rings; and a bronze pommel, a flattened disc in the plane of the blade with a triskele
(three running spirals) standing in relief on each face inside a beaded rim, rubbed bright on a ground
gone green with age; a band of S-scrolls cut along the guard.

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

BLADE, GUARD, GRIP, RING, POMMEL = range(5)
B0, B1 = 0.084, 0.85            # the blade: from the guard to the point (Y)
POMMEL_Y, POMMEL_R = -0.128, 0.024


def half_width(t):
    """The blade's half width, t from the guard (0) to the point (1): broad at the shoulders, then parallel
    edges barely narrowing, and a short rounded point."""
    if t >= 1.0:
        return 0.0
    w = 0.0230 - 0.0030 * t
    if t < 0.03:                                                    # the shoulders, under the guard
        w += 0.0030 * (1.0 - t / 0.03)
    if t > 0.90:                                                    # the point: short and round
        u = (t - 0.90) / 0.10
        w *= math.sqrt(max(0.0, 1.0 - u * u)) * 0.9 + 0.1 * (1.0 - u)
    return w


def blade():
    """The blade: its section a flat diamond, a low ridge down the middle."""
    rows = []
    n, sides = 50, 16
    for i in range(n + 1):
        t = i / n
        y = B0 + (B1 - B0) * t
        w = max(half_width(t), 0.0004)
        th = 0.0032 * (1.0 - 0.35 * t) + 0.0004                     # half the thickness at the ridge
        if t > 0.90:
            th *= max(0.2, 1.0 - (t - 0.90) / 0.10 * 0.8)
        ring = []
        for k in range(sides):
            a = k / sides * math.tau
            ca, sa = math.cos(a), math.sin(a)
            z = w * ca
            u = abs(ca)
            x = th * (1.0 - u) ** 0.9 * (1.0 if sa >= 0 else -1.0)  # (straight faces up to the ridge)
            ring.append((x, y, z))
        rows.append(ring)
    return tagged(body(rows, "blade"), BLADE)


def guard():
    """The bell-shaped guard: seen on the flat (YZ) an arch, its lower edge curved down over the shoulders of
    the blade, its top flat under the grip; thick through (X) as a lens."""
    rows = []
    n = 24
    for i in range(n + 1):
        t = i / n
        z = -0.034 + 0.068 * t
        u = abs(z) / 0.034
        top = 0.084 + 0.004 * (1.0 - u * u)                         # its foot, over the blade's shoulders
        low = 0.064 + 0.018 * u ** 2.2                              # the bell: its ends drawn down onto the blade
        hx = 0.0105 * (1.0 - 0.35 * u * u) + 0.002
        ring = []
        for k in range(10):
            a = k / 10 * math.tau
            ca, sa = math.cos(a), math.sin(a)
            yy = (top + low) * 0.5 + (top - low) * 0.5 * max(-1.0, min(1.0, sa * 1.25))
            ring.append((hx * ca, yy, z))
        rows.append(ring)
    return tagged(body(rows, "guard"), GUARD)


def grip():
    """The grip: dark wood, waisted for the hand and swelling a little to each end; bronze rings at its ends
    and one round its middle."""
    prof = []
    for k in range(21):
        t = k / 20
        y = -0.104 + 0.166 * t
        r = 0.0128 + 0.0022 * (2.0 * abs(t - 0.5)) ** 1.5
        prof.append((y, r))
    out = [tagged(lathe_y(prof, 14, "grip"), GRIP)]
    for y, r, h in ((-0.104, 0.0158, 0.006), (-0.022, 0.0140, 0.004), (0.058, 0.0160, 0.007)):
        out.append(tagged(lathe_y([(y - h, r - 0.0012), (y - h * 0.6, r), (y + h * 0.6, r), (y + h, r - 0.0012)], 16, "ring"),
                          RING))
    return out


def pommel():
    """The pommel: a disc of bronze in the plane of the blade, its faces a little domed, its rim rounded,
    with a small knob on its end; fine rings so that the spirals can be cut into its faces (in paint)."""
    rings, segs = 14, 48
    rows_front, rows_back = [], []
    for i in range(rings + 1):
        t = i / rings
        r = POMMEL_R * t
        dome = 0.0060 * (1.0 - t * t) ** 0.5 + 0.0025
        if t > 0.85:
            dome = 0.0025 + 0.0035 * math.sqrt(max(0.0, 1.0 - ((t - 0.85) / 0.15) ** 2)) * 0.6
        for side, rows in ((1.0, rows_front), (-1.0, rows_back)):
            rows.append([(side * dome, POMMEL_Y + r * math.sin(k / segs * math.tau), r * math.cos(k / segs * math.tau))
                         for k in range(segs)])
    import bmesh
    bm = bmesh.new()
    def grid(rows, flip):
        vs = [[bm.verts.new(p) for p in ring] for ring in rows]
        for a, b in zip(vs[:-1], vs[1:]):
            for k in range(segs):
                f = (a[k], b[k], b[(k + 1) % segs], a[(k + 1) % segs])
                bm.faces.new(tuple(reversed(f)) if flip else f)
        return vs
    vf = grid(rows_front, False)
    vb = grid(rows_back, True)
    for k in range(segs):                                           # the rim between the two faces
        bm.faces.new((vf[-1][k], vf[-1][(k + 1) % segs], vb[-1][(k + 1) % segs], vb[-1][k]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("pommel")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("pommel", me)
    bpy.context.scene.collection.objects.link(ob)
    out = [tagged(ob, POMMEL)]
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=1.0, location=(0.0, POMMEL_Y - POMMEL_R - 0.002, 0.0))
    s = bpy.context.active_object
    s.scale = (0.0050, 0.0040, 0.0050)
    out.append(tagged(kit._join([s], "knob"), POMMEL))
    out += triskele_relief()
    # the neck between the grip and the pommel
    out.append(tagged(lathe_y([(-0.112, 0.0070), (-0.109, 0.0100), (-0.106, 0.0100)], 12, "neck"), POMMEL))
    return out


def face_x(t):
    """How far out (X) the pommel's face lies at t = r / POMMEL_R."""
    if t > 0.85:
        return 0.0025 + 0.0035 * math.sqrt(max(0.0, 1.0 - ((t - 0.85) / 0.15) ** 2)) * 0.6
    return 0.0060 * (1.0 - t * t) ** 0.5 + 0.0025


def triskele_relief():
    """On each face of the pommel a triskele standing in relief: three spirals that start together in the
    middle and each wind in round its own centre; and a beaded rim."""
    out = []
    for side in (1.0, -1.0):
        strands = []
        for k in range(3):
            c = 2.0 * math.pi * k / 3.0
            cx, cy = 0.42 * math.cos(c), 0.42 * math.sin(c)
            pts = []
            n = 60
            for i in range(n + 1):
                t = i / n
                th = c + math.pi + t * math.tau * 1.6          # from the middle of the disc, winding in
                r = 0.42 * (1.0 - t) ** 1.1
                u, v = cx + r * math.cos(th), cy + r * math.sin(th)
                rr = math.hypot(u, v)
                x = side * (face_x(min(rr, 1.0)) + 0.0004)
                pts.append((x, POMMEL_Y + v * POMMEL_R * side, u * POMMEL_R))
            strands.append(pts)
        # the rim: a ring of beads
        for i in range(22):
            a = i / 22 * math.tau
            u, v = 0.88 * math.cos(a), 0.88 * math.sin(a)
            bpy.ops.mesh.primitive_uv_sphere_add(segments=6, ring_count=4, radius=0.0011,
                                                 location=(side * (face_x(0.88) + 0.0002), POMMEL_Y + v * POMMEL_R, u * POMMEL_R))
            out.append(tagged(kit._join([bpy.context.active_object], "bead"), RING))
        for pts in strands:
            cu = bpy.data.curves.new("spiral", "CURVE")
            cu.dimensions = "3D"
            cu.bevel_depth = 0.00085
            cu.bevel_resolution = 1
            sp = cu.splines.new("POLY")
            sp.points.add(len(pts) - 1)
            for q, p in zip(sp.points, pts):
                q.co = (p[0], p[1], p[2], 1.0)
            ob = bpy.data.objects.new("spiral", cu)
            bpy.context.scene.collection.objects.link(ob)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.object.convert(target="MESH")
            out.append(tagged(bpy.context.active_object, RING))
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
        if rid == BLADE:
            # iron of good quality, grey with use, darker where it was forged in layers; the edges bright
            k = noise(p, 300.0, 1.4)
            band = 0.5 + 0.5 * math.sin(p.y * 260.0 + 6.0 * noise(p, 60.0, 2.2) + abs(p.z) * 400.0)
            g = 0.44 + 0.06 * k + 0.05 * band
            c = (g, g * 1.0, g * 1.03)
            t = (p.y - B0) / (B1 - B0)
            if abs(p.z) > max(half_width(t), 1e-4) * 0.80:          # the honed edges
                c = (0.74, 0.75, 0.76)
            if abs(p.z) < 0.0015 and t < 0.95:                      # the ridge, catching the light
                c = (c[0] * 1.12, c[1] * 1.12, c[2] * 1.12)
        elif rid in (GUARD, RING, POMMEL):
            # bronze: warm, a little dull, green in the hollows
            k = noise(p, 400.0, 3.3)
            c = (0.62 + 0.08 * k, 0.44 + 0.06 * k, 0.20 + 0.04 * k)
            if noise(p, 160.0, 8.1) > 0.70:
                c = (c[0] * 0.75, c[1] * 0.85, c[2] * 0.85)
            line = 0.0
            if rid == POMMEL and abs(p.x) > 0.0024:                 # the faces round the relief: darker, green
                c = tuple(a * 0.62 + b * 0.38 for a, b in zip(c, (0.18, 0.26, 0.19)))
            elif rid == RING:                                       # the relief and the rings: rubbed bright
                c = (min(1.0, c[0] * 1.15), min(1.0, c[1] * 1.12), c[2] * 1.05)
            elif rid == GUARD and abs(p.x) > 0.004:
                # a running band of S-scrolls along the guard's faces
                s = math.sin(p.z * 330.0 + 2.0 * math.sin(p.z * 165.0))
                line = max(0.0, 1.0 - abs(s) / 0.35) * (1.0 if 0.068 < p.y < 0.082 else 0.0)
            if line > 0.0:                                          # the cut lines: dark, with verdigris
                c = tuple(a * (1.0 - 0.75 * line) + b * 0.75 * line for a, b in zip(c, (0.16, 0.24, 0.18)))
        else:
            k = 0.85 + 0.2 * noise(p, 500.0, 9.1)
            grain = 0.5 + 0.5 * math.sin(p.y * 900.0 + 5.0 * noise(p, 80.0, 2.0))
            c, m = (0.22 * k * (0.9 + 0.2 * grain), 0.14 * k * (0.9 + 0.2 * grain), 0.08 * k), "plain"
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
              (("whole", (1.45, 0.36, 0.25), (0.0, 0.36, 0.0)), ("hilt", (0.40, -0.03, 0.04), (0.0, -0.035, 0.0)), ("pommel", (0.14, -0.13, 0.02), (0.0, -0.128, 0.0))))
    from previews import export
    export(ob, "sword")


if __name__ == "__main__":
    main()
