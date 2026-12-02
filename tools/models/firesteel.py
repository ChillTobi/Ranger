"""Build the flint and steel in Blender and export them (pip install bpy):

    python tools/models/firesteel.py
    python tools/models/firesteel.py --preview DIR

    models/steel.glb   the fire steel: a C of flat forged bar, its striking face along the back of the C worn
                       bright, its ends curled round into little scrolls, the rest dark with a patina
    models/flint.glb   a flint: a knapped lump, its broken faces glassy grey to black with shell-like ripples,
                       one side still in its chalky white rind, the edges a little chipped from striking

In the frames the game builds them in (items.build_steel, build_flint): the steel a C of radius 0.032 in the
XZ plane, open toward -X, around the origin; the flint about 0.048 x 0.024 x 0.034 around the origin."""
import math
import os
import random
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from spear import body, tagged  # noqa: E402

from game.figure import MAT  # noqa: E402

BAR, FACE, RIND, BREAK = range(4)


def steel():
    """The C: a flat bar (wide along Y, thin across the curve), from one scroll round to the other."""
    pts = []
    # the scrolls: each end curls inward, round a smaller circle
    def scroll(a_end, sgn):
        out = []
        cx, cz = 0.032 * math.cos(a_end) * 0.62, 0.032 * math.sin(a_end) * 0.62
        r0 = 0.032 - math.hypot(cx, cz)
        for k in range(1, 12):
            t = k / 11
            a = a_end + sgn * t * math.pi * 1.5
            r = r0 * (1.0 - 0.55 * t)
            out.append((cx + r * math.cos(a), cz + r * math.sin(a)))
        return out
    a0, a1 = -2.3, 2.3
    main = [(0.032 * math.cos(a), 0.032 * math.sin(a)) for a in [a0 + (a1 - a0) * k / 30 for k in range(31)]]
    pts = list(reversed(scroll(a0, -1.0))) + main + scroll(a1, 1.0)
    rows = []
    for i, (x, z) in enumerate(pts):
        a = Vector(pts[max(i - 1, 0)] + (0.0,))
        b = Vector(pts[min(i + 1, len(pts) - 1)] + (0.0,))
        d = (b - a).normalized()
        nx, nz = -d.y, d.x                              # the normal in the XZ plane (d is (dx, dz, 0))
        t = 0.0028 if i < 11 or i > len(pts) - 12 else 0.0034
        w = 0.0075 if i < 11 or i > len(pts) - 12 else 0.0095
        if 11 <= i <= len(pts) - 12:
            u = (i - 11) / 30
            w = 0.0095 + 0.0020 * math.sin(math.pi * u)     # broadest at the back, where it is struck
        ring = []
        for k in range(8):
            ang = (k + 0.5) / 8 * math.tau
            ca, sa = math.cos(ang), math.sin(ang)
            sx = max(-1.0, min(1.0, ca * 1.4))
            sy = max(-1.0, min(1.0, sa * 1.4))
            ring.append((x + nx * t * sx, w * sy, z + nz * t * sx))
        rows.append(ring)
    ob = body(rows, "steel")
    return tagged(ob, BAR)


def flint():
    """The flint: a ball cut by a few flat planes (the knapped faces), rippled a little, one side left round
    and in its rind."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=4, radius=1.0)
    ob = bpy.context.active_object
    r = random.Random(11)
    planes = []
    for k in range(7):
        n = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-1, 1)))
        if n.x < -0.4:                                  # (the -X side keeps its rind)
            n.x = -n.x
        planes.append((n.normalized(), r.uniform(0.42, 0.66), r.uniform(0.0, 10.0)))
    reg = ob.data.attributes.new("region", "FLOAT", "POINT")
    for v in ob.data.vertices:
        p = v.co.copy()
        d = 1.0 + 0.06 * math.sin(p.x * 4.0 + 1.0) * math.sin(p.y * 3.0) + 0.04 * math.sin(p.z * 5.0)
        q = p * d
        cut = None
        for n, off, ph in planes:
            s = q.dot(n)
            if s > off:
                # onto the plane, with conchoidal ripples round where the blow struck
                q = q - n * (s - off)
                rip = 0.018 * math.sin((q - n * off).length * 26.0 + ph)
                q = q + n * rip
                cut = n
        v.co = q
        reg.data[v.index].value = float(RIND if (cut is None and p.x < -0.2) else BREAK)
    ob.scale = (0.024, 0.012, 0.017)
    return kit._join([ob], "flint")


def paint(ob, kind):
    me = ob.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        rid = int(round(reg[v.index].value))
        m = "plain"
        if kind == "steel":
            m = "metal"
            k = noise(p, 500.0, 2.7)
            c = (0.20 + 0.06 * k, 0.19 + 0.05 * k, 0.19 + 0.05 * k)
            if noise(p, 220.0, 5.0) > 0.64:
                c = (0.30, 0.19, 0.11)                          # rust
            # the striking face: the outside of the back of the C, worn bright
            a = math.atan2(p.z, p.x)
            if math.hypot(p.x, p.z) > 0.0335 and abs(a) < 1.2:
                c = (0.58, 0.58, 0.58)
        else:
            if rid == RIND:
                k = noise(p, 1200.0, 3.3)
                c = (0.78 + 0.08 * k, 0.75 + 0.08 * k, 0.66 + 0.07 * k)
            else:
                k = noise(p, 1500.0, 7.1)
                g = 0.12 + 0.07 * k
                c = (g, g * 0.98, g * 1.04)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), MAT[m])


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name, make, view in (("steel", steel, (("face", (0.02, -0.16, 0.05), (0.0, 0.0, 0.0)),)),
                             ("flint", flint, (("face", (0.07, -0.08, 0.06), (0.0, 0.0, 0.0)),))):
        kit.clear()
        ob = make()
        paint(ob, name)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth()
        bpy.ops.object.shade_auto_smooth(angle=math.radians(30.0 if name == "flint" else 45.0))
        if folder:
            shoot(folder, ob, name, view, size=(500, 400))
        export(ob, name)


if __name__ == "__main__":
    main()
