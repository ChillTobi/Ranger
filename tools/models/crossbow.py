"""Build the crossbow and its bolt in Blender and export them to models/crossbow.glb and models/bolt.glb
(pip install bpy). The user's wish, 2026-12-06.

    python tools/models/crossbow.py
    python tools/models/crossbow.py --preview DIR

The crossbow: a heavy stirrup crossbow of the later middle ages. A stock (tiller) of walnut, slender at the
front, swelling at the back into a deep butt that goes against the cheek, its back end shod with iron; a
groove of polished horn along its top for the bolt; a nut of antler that holds the spanned string, and under
the stock a long iron trigger bar that hangs back along it; at the front a steel prod, flat and deep at the
middle and tapering to its tips, lashed into the stock with cord; an iron stirrup before it for the foot.
The string is not part of it: the game draws it, slack or spanned (see items.CrossbowModel).

Its frame: the right hand's grip on the stock at the origin (where the trigger bar ends under it), shooting
along +Y, up +Z. The bolt lies in the groove, its nock against the nut (NUT_Y), its head forward.

The bolt: in the frame of the arrows (game/items.py: build_bolt): its head at ARROW_LENGTH along +Y and its
nock BOLT_LENGTH behind it; a thick shaft of ash, two vanes of leather, a square steel head on a socket."""
import math
import os
import sys

import bpy  # noqa: F401  (bmesh comes with it)
import bmesh  # noqa: E402
from mathutils import Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from axe import noise  # noqa: E402
from powder import join, obj_from_bm, paint  # noqa: E402

TOP = 0.020                     # the top of the stock (where the bolt lies)
NUT_Y = 0.105                   # the nut: the spanned string sits in its notch
PROD_Y = 0.405                  # the middle of the prod
PROD_Z = 0.024
SPAN = 0.345                    # half the prod's width
ARROW_LENGTH, BOLT_LENGTH = 0.78, 0.36


def loft(rows, name):
    """A closed body through rings of points (each ring the same count)."""
    bm = bmesh.new()
    vs = [[bm.verts.new(p) for p in ring] for ring in rows]
    m = len(vs[0])
    for a, b in zip(vs[:-1], vs[1:]):
        for k in range(m):
            bm.faces.new((a[k], a[(k + 1) % m], b[(k + 1) % m], b[k]))
    bm.faces.new(list(reversed(vs[0])))
    bm.faces.new(vs[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name)


def ring_box(cx, cy, cz, hw, hz, n=16, sq=3.0, axis="y"):
    """A rounded rectangle (a superellipse) round a point, across the axis."""
    out = []
    for k in range(n):
        a = k / n * math.tau
        c, s = math.cos(a), math.sin(a)
        u = math.copysign(abs(c) ** (2.0 / sq), c) * hw
        v = math.copysign(abs(s) ** (2.0 / sq), s) * hz
        out.append((cx + u, cy, cz + v) if axis == "y" else (cx, cy + u, cz + v))
    return out


def stock():
    """The tiller: slender before the hand, the deep butt behind it; its top flat at TOP."""
    rows = []
    for i in range(41):
        y = -0.36 + 0.80 * i / 40
        if y < -0.04:                                           # the butt: deeper, a little wider
            t = min(1.0, (-0.04 - y) / 0.30)
            hz = 0.024 + 0.026 * t ** 0.8
            hw = 0.021 + 0.004 * t
        elif y < 0.10:                                          # the grip
            hz, hw = 0.024, 0.020
        else:                                                   # the fore-stock, tapering a little
            t = (y - 0.10) / 0.34
            hz, hw = 0.024 - 0.004 * t, 0.020 - 0.002 * t
        rows.append(ring_box(0.0, y, TOP - hz, hw, hz))
    ob = loft(rows, "stock")

    def wood(p, n):
        grain = 0.5 + 0.5 * math.sin(p.y * 90.0 + 8.0 * noise(p, 40.0, 2.2) + p.z * 160.0)
        k = 0.80 + 0.16 * grain + 0.08 * noise(p, 260.0, 3.1)
        c = (0.36 * k, 0.22 * k, 0.12 * k)
        if p.z > TOP - 0.002 and abs(p.x) < 0.006 and p.y > NUT_Y:      # the horn of the groove
            c = (0.70, 0.64, 0.50)
        if p.y < -0.345:                                         # the iron at the butt's end
            c = (0.22, 0.22, 0.23)
        return c
    paint(ob, wood)
    return ob


def prod():
    """The steel prod across the front: flat (thin along Y), deep at the middle, tapering to its tips, which
    sweep a little forward."""
    rows = []
    for i in range(33):
        x = -SPAN + 2.0 * SPAN * i / 32
        u = abs(x) / SPAN
        hz = 0.016 - 0.008 * u
        hy = 0.0065 - 0.002 * u
        y = PROD_Y + 0.030 * u ** 2.0
        ring = []
        for k in range(12):
            a = k / 12 * math.tau
            c, s = math.cos(a), math.sin(a)
            ring.append((x, y + math.copysign(abs(c) ** 0.6, c) * hy, PROD_Z + math.copysign(abs(s) ** 0.6, s) * hz))
        rows.append(ring)
    ob = loft(rows, "prod")
    paint(ob, lambda p, n: tuple(c * (0.88 + 0.22 * noise(p, 200.0, 4.4)) for c in (0.42, 0.43, 0.45)))
    return ob


def tube(pts, r, segs=8, name="tube"):
    """A round tube along a polyline (closed at its ends)."""
    from mathutils import Vector
    rows = []
    P = [Vector(p) for p in pts]
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        a = Vector((0.0, 0.0, 1.0)) if abs(d.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        u = d.cross(a).normalized()
        v = d.cross(u).normalized()
        rr = r[i] if isinstance(r, (list, tuple)) else r
        rows.append([tuple(p + (u * math.cos(k / segs * math.tau) + v * math.sin(k / segs * math.tau)) * rr)
                     for k in range(segs)])
    return loft(rows, name)


def fittings():
    iron = lambda p, n: tuple(c * (0.85 + 0.25 * noise(p, 300.0, 6.1)) for c in (0.20, 0.20, 0.21))   # noqa: E731
    obs = []
    # the nut of antler, across the stock, with its notch for the string
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=14, radius1=0.013, radius2=0.013, depth=0.034)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.pi / 2, 3, "Y"))
    bmesh.ops.translate(bm, verts=bm.verts, vec=(0.0, NUT_Y, TOP + 0.002))
    nut = obj_from_bm(bm, "nut")
    paint(nut, lambda p, n: (0.78, 0.74, 0.62) if p.z < TOP + 0.010 else (0.66, 0.60, 0.48))
    obs.append(nut)
    # the trigger bar: from its pivot under the nut, hanging back along the stock to behind the hand
    tr = tube([(0.0, NUT_Y - 0.005, TOP - 0.040), (0.0, 0.03, -0.042), (0.0, -0.08, -0.050), (0.0, -0.17, -0.060)],
              [0.0055, 0.0060, 0.0055, 0.0045], 8, "trigger")
    paint(tr, iron)
    obs.append(tr)
    # the cord lashing the prod into the stock
    lash = tube([(-0.028, PROD_Y, PROD_Z + 0.020), (0.028, PROD_Y, PROD_Z + 0.020)], 0.010, 10, "lash")
    for x in (-0.024, 0.024):
        lash2 = tube([(x, PROD_Y - 0.012, PROD_Z + 0.019), (x, PROD_Y - 0.012, TOP - 0.044),
                      (x, PROD_Y + 0.012, TOP - 0.044), (x, PROD_Y + 0.012, PROD_Z + 0.019)], 0.004, 6, "lash")
        paint(lash2, lambda p, n: (0.62, 0.55, 0.40))
        obs.append(lash2)
    paint(lash, lambda p, n: (0.62, 0.55, 0.40) if int((p.x + 1.0) * 400.0) % 2 else (0.52, 0.46, 0.33))
    obs.append(lash)
    # the stirrup before the prod, for the foot
    st = tube([(-0.020, 0.430, TOP - 0.010), (-0.050, 0.470, TOP - 0.020), (-0.058, 0.530, TOP - 0.034),
               (-0.030, 0.565, TOP - 0.042), (0.030, 0.565, TOP - 0.042), (0.058, 0.530, TOP - 0.034),
               (0.050, 0.470, TOP - 0.020), (0.020, 0.430, TOP - 0.010)], 0.0060, 8, "stirrup")
    paint(st, iron)
    obs.append(st)
    # iron bands round the fore-stock and before the grip
    for y in (0.22, 0.43):
        b = loft([ring_box(0.0, y - 0.006, TOP - 0.023, 0.0215, 0.0245), ring_box(0.0, y + 0.006, TOP - 0.023, 0.0215, 0.0245)], "band")
        paint(b, iron)
        obs.append(b)
    return obs


# ------------------------------------------------------------------ the bolt
def lathe_y(profile, segs, name):
    rows = [[(r * math.cos(k / segs * math.tau), y, r * math.sin(k / segs * math.tau)) for k in range(segs)]
            for y, r in profile]
    return loft(rows, name)


def bolt():
    L = ARROW_LENGTH
    y0 = L - BOLT_LENGTH
    sh = lathe_y([(y0, 0.0050), (y0 + 0.004, 0.0056), (L - 0.12, 0.0062), (L - 0.050, 0.0058)], 10, "shaft")
    paint(sh, lambda p, n: tuple(c * (0.88 + 0.15 * noise(p, 300.0, 1.7)) for c in (0.66, 0.52, 0.34)))
    head = lathe_y([(L - 0.052, 0.0064), (L - 0.050, 0.0072), (L - 0.034, 0.0070), (L - 0.030, 0.0078),
                    (L - 0.012, 0.0045), (L, 0.0004)], 4, "head")
    paint(head, lambda p, n: (0.55, 0.56, 0.58) if p.y > L - 0.030 else (0.28, 0.28, 0.30))
    obs = [sh, head]
    for ang in (0.0, math.pi):                                  # two vanes of leather, up and down
        bm = bmesh.new()
        pts = [(0.0, y0 + 0.010, 0.005), (0.0, y0 + 0.012, 0.017), (0.0, y0 + 0.060, 0.012), (0.0, y0 + 0.080, 0.005)]
        vs = [bm.verts.new(p) for p in pts]
        bm.faces.new(vs)
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(ang, 3, "Y"))
        v = obj_from_bm(bm, "vane")
        sol = v.modifiers.new("thick", "SOLIDIFY")
        sol.thickness = 0.0015
        bpy.context.view_layer.objects.active = v
        bpy.ops.object.modifier_apply(modifier=sol.name)
        paint(v, lambda p, n: (0.34, 0.20, 0.10))
        obs.append(v)
    return obs


def main():
    args = sys.argv[1:]
    from previews import export, shoot
    kit.clear()
    ob = join([stock(), prod()] + fittings(), "crossbow", angle=40.0)
    if "--preview" in args:
        shoot(args[args.index("--preview") + 1], ob, "crossbow",
              (("side", (1.4, 0.05, 0.25), (0.0, 0.08, 0.0)), ("top", (0.6, -0.5, 0.9), (0.0, 0.15, 0.0))), size=(600, 450))
    export(ob, "crossbow")
    kit.clear()
    b = join(bolt(), "bolt", angle=40.0)
    if "--preview" in args:
        shoot(args[args.index("--preview") + 1], b, "bolt", (("side", (0.5, 0.60, 0.08), (0.0, 0.60, 0.0)),), size=(500, 300))
    export(b, "bolt")


if __name__ == "__main__":
    main()
