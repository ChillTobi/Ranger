"""Build Selene's hut in Blender and export it to models/witch_hut.glb (pip install bpy):

    python tools/models/witch_hut.py [--preview DIR]

A small house of logs, 5.6 m by 4 m, under a steep roof of reed; the door in the middle of its long south
side, a window beside it and one at the back. On its west gable stands a chimney of fieldstones; inside,
the fireplace: a raised hearth of stones with a stone back and a clay hood over it, and two forked posts
on the hearth with a pole across them, parallel to the wall, from which a chain hangs down for the pot (the
game hangs the pot and lights the fire, at FIRE). Inside, too:

  a bed of wood along the back wall, a mattress of striped ticking on it with a pillow and a grey wolf fur
  a table under the front window, a stool; on the table a wooden bowl with herbs in it, a stone mortar and
  pestle, sprigs of herbs and four small bottles of coloured glass
  a bookshelf by the hearth, its shelves full of old books (and a jar or two)
  on the east wall two shelves: a skull, a cluster of violet crystals, jars, a black book, feathers
  bundles of herbs drying, hung on strings from the tie beams and from poles under the roof

In front of the door a small herb garden: two raised beds edged with planks either side of a path of
stepping stones, a low wattle fence round it; lavender, sage, chamomile, mint, marigold, rosemary and,
at the back, foxgloves.

Its origin is the middle of the hut on the level ground; the door faces -Y. The game's axes and size:
metres, Z up."""
import math
import os
import random
import sys

import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
import smithy  # noqa: E402
from knife import noise  # noqa: E402
from smithy import _mesh, export, finish, loft, paint  # noqa: E402

HX, HY = 2.8, 2.0           # half the hut's outer size (the walls' outer faces)
R = 0.11                    # the logs of the walls
E = 2.0                     # the top of the walls (the eaves)
RIDGE = 3.75
FLOOR = 0.12                # the top of the floor boards
OVER = 0.5                  # the roof over the long walls
OVER_G = 0.30               # and over the gables (the west: only so far as the chimney lets it)
THICK = 0.32                # the reed
IN_X, IN_Y = HX - 2 * R, HY - 2 * R        # the walls' inner faces
DOOR = (-0.75, 0.15, 1.85)                 # x from, x to, height
WINDOWS = (("S", 1.30, 1.90, 1.00, 1.50), ("N", 1.30, 1.85, 1.05, 1.50))
HEARTH = (-IN_X, -IN_X + 1.10, -0.95, 0.95, 0.32)      # x0, x1, y0, y1, its top
FIRE = (-IN_X + 0.58, 0.0, HEARTH[4])                  # where the game lights the fire (the pot below the chain)
BED = (0.50, 2.52, IN_Y - 0.96, IN_Y - 0.02)
TABLE = (1.00, 2.25, -IN_Y + 0.08, -IN_Y + 0.78, 0.79)
SHELF = (-1.32, -0.12, IN_Y - 0.34, IN_Y)               # the bookshelf
GARDEN = (-2.75, 2.75, -4.85, -2.25)                   # inside the wattle fence
PATH_X = (DOOR[0] + DOOR[1]) * 0.5


# ====================================================================== shapes
def box(name, x0, x1, y0, y1, z0, z1, fn):
    return loft(name, [(z0, (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0) / 2, abs(y1 - y0) / 2),
                       (z1, (x0 + x1) / 2, (y0 + y1) / 2, abs(x1 - x0) / 2, abs(y1 - y0) / 2)], fn)


def rod(name, pts, radii, segs, fn, cap=True):
    """A round body along the points (its radius at each)."""
    bm = bmesh.new()
    pts = [Vector(p) for p in pts]
    if not isinstance(radii, (list, tuple)):
        radii = [radii] * len(pts)
    rows = []
    u = None
    for i, (p, r) in enumerate(zip(pts, radii)):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        u = d.orthogonal().normalized() if u is None else (u - d * u.dot(d)).normalized()
        v = d.cross(u)
        rows.append([bm.verts.new(p + (u * math.cos(a) + v * math.sin(a)) * r)
                     for a in (math.tau * k / segs for k in range(segs))])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap:
        bm.faces.new(rows[0][::-1])
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def ell(name, c, half, fn, segs=10, rings=6, rot=None, e=1.0):
    """An ellipsoid (e < 1: squarer, a cushion) of half sizes `half` at c, turned by `rot` (a Matrix)."""
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        if e != 1.0:
            p = Vector([math.copysign(abs(a) ** e, a) for a in p])
        p = Vector((p.x * half[0], p.y * half[1], p.z * half[2]))
        if rot is not None:
            p = rot @ p
        v.co = p + Vector(c)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def lathe(name, profile, c, fn, segs=14):
    """A turned body: (r, z) from the foot's middle up the outside (and down the inside), closed."""
    bm = bmesh.new()
    rows = []
    for r, z in profile:
        if r < 1e-4:
            rows.append([bm.verts.new((c[0], c[1], c[2] + z))])
        else:
            rows.append([bm.verts.new((c[0] + r * math.cos(a), c[1] + r * math.sin(a), c[2] + z))
                         for a in (math.tau * k / segs for k in range(segs))])
    for a, b in zip(rows[:-1], rows[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for i in range(segs):
                bm.faces.new((a[0], b[i], b[(i + 1) % segs]))
        elif len(b) == 1:
            for i in range(segs):
                bm.faces.new((a[i], b[0], a[(i + 1) % segs]))
        else:
            for i in range(segs):
                j = (i + 1) % segs
                bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def leaf(bm, p, d, side, length, width, thick=0.004):
    """A small closed leaf from p along d (its flat side across `side`)."""
    p, d, side = Vector(p), Vector(d).normalized(), Vector(side).normalized()
    up = d.cross(side).normalized()
    tip = p + d * length
    mid = p + d * length * 0.45
    vs = [bm.verts.new(p), bm.verts.new(mid + side * width), bm.verts.new(tip), bm.verts.new(mid - side * width),
          bm.verts.new(mid + up * thick), bm.verts.new(mid - up * thick)]
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):
        bm.faces.new((vs[a], vs[b], vs[4]))
        bm.faces.new((vs[b], vs[a], vs[5]))


def mono(c, k=0.12, s=40.0, seed=1.0):
    def f(p, n):
        m = 1.0 - k + 2.0 * k * noise(p, s, seed)
        return [c[0] * m, c[1] * m, c[2] * m]
    return f


def wood_fn(base, s=30.0, seed=2.0, along="x", grey=0.0):
    def f(p, n):
        a = {"x": p.y + p.z, "y": p.x + p.z, "z": p.x + p.y}[along]
        g = math.sin(a * 90.0 + 4.0 * noise(p, s * 0.3, seed))
        k = 0.86 + 0.08 * g + 0.12 * noise(p, s, seed + 3.0)
        c = [base[0] * k, base[1] * k, base[2] * k]
        return [c[i] + (0.48 - c[i]) * grey for i in range(3)]
    return f


LOG = (0.44, 0.34, 0.24)
PLANK = (0.50, 0.38, 0.26)
DARK = (0.30, 0.21, 0.14)
STONE = (0.50, 0.48, 0.45)
CLAY = (0.56, 0.46, 0.36)
LINEN = (0.74, 0.68, 0.54)
BONE = (0.82, 0.77, 0.62)


def log_fn(p, n):
    """Peeled logs, weathered grey outside, the cut ends pale with rings."""
    k = 0.82 + 0.18 * noise(p, 18.0, 4.0) + 0.06 * math.sin((p.x + p.y) * 70.0 + 3.0 * noise(p, 9.0, 1.0))
    c = [LOG[0] * k, LOG[1] * k, LOG[2] * k]
    out = max(abs(p.x) - IN_X - R, abs(p.y) - IN_Y - R, 0.0)
    if out > 0.0 or abs(p.x) > HX - 0.02 or abs(p.y) > HY - 0.02:       # weathered on the outside
        c = [c[i] + (0.46 - c[i]) * 0.35 for i in range(3)]
    if p.z < 0.6:                                                      # splashed up from the ground
        c = [x * (0.75 + 0.25 * p.z / 0.6) for x in c]
    return c


# ====================================================================== the walls
def openings(wall):
    out = []
    if wall == "S":
        out.append((DOOR[0], DOOR[1], 0.0, DOOR[2]))
    for w, a0, a1, z0, z1 in WINDOWS:
        if w == wall:
            out.append((a0, a1, z0, z1))
    return out


def walls():
    obs = []
    # the sill under the walls: rough stones set in the ground
    for x0, x1, y0, y1 in ((-HX - 0.05, HX + 0.05, -HY - 0.05, -HY + 2 * R + 0.05), (-HX - 0.05, HX + 0.05, HY - 2 * R - 0.05, HY + 0.05),
                           (-HX - 0.05, -HX + 2 * R + 0.05, -HY, HY), (HX - 2 * R - 0.05, HX + 0.05, -HY, HY)):
        obs.append(box("sill", x0, x1, y0, y1, -0.15, 0.20, mono(STONE, 0.2, 9.0, 3.0)))
    z = 0.20 + R
    k = 0
    while z - R < E - 0.04:
        for along_x in (True, False):
            zc = z if along_x else z + R * 0.9
            if zc - R > E - 0.02:
                continue
            for s in (-1.0, 1.0):
                wall = ("N" if s > 0 else "S") if along_x else ("E" if s > 0 else "W")
                fixed = s * ((HY if along_x else HX) - R)
                lo, hi = -((HX if along_x else HY) + 0.24), (HX if along_x else HY) + 0.24
                cuts = sorted((a0, a1) for a0, a1, z0, z1 in openings(wall) if zc + R > z0 + 0.03 and zc - R < z1 - 0.03)
                pieces, a = [], lo
                for a0, a1 in cuts:
                    pieces.append((a, a0))
                    a = a1
                pieces.append((a, hi))
                for a0, a1 in pieces:
                    if a1 - a0 < 0.05:
                        continue
                    wob = 0.01 * math.sin(k * 2.3 + s)
                    if along_x:
                        pts = [(a0, fixed + wob, zc), (a1, fixed - wob, zc)]
                    else:
                        pts = [(fixed + wob, a0, zc), (fixed - wob, a1, zc)]
                    obs.append(rod("log", pts, R * (1.0 + 0.06 * math.sin(k * 1.7 + s * 2.0)), 9, log_fn))
        z += R * 1.8
        k += 1
    # the frames round the door and the windows: posts and a lintel
    for wall, (a0, a1, z0, z1) in [("S", (DOOR[0], DOOR[1], 0.20, DOOR[2]))] + [(w, (a, b, c, d)) for w, a, b, c, d in WINDOWS]:
        s = 1.0 if wall == "N" else -1.0
        fy = s * (HY - R)
        for x in (a0 - 0.04, a1 + 0.04):
            obs.append(box("jamb", x - 0.045, x + 0.045, fy - R - 0.01, fy + R + 0.01, z0, z1 + 0.04, wood_fn(DARK, along="z")))
        obs.append(box("lintel", a0 - 0.12, a1 + 0.12, fy - R - 0.02, fy + R + 0.02, z1, z1 + 0.10, wood_fn(DARK)))
        if z0 > 0.5:
            obs.append(box("sill_w", a0 - 0.08, a1 + 0.08, fy - R - 0.05, fy + R + 0.03, z0 - 0.06, z0, wood_fn(DARK)))
            # the shutters, open against the wall outside
            w = (a1 - a0) * 0.5
            for x0, x1 in ((a0 - 0.06 - w, a0 - 0.06), (a1 + 0.06, a1 + 0.06 + w)):
                obs.append(box("shutter", x0, x1, fy + s * (R + 0.01), fy + s * (R + 0.04), z0 + 0.02, z1 - 0.02,
                               wood_fn((0.36, 0.30, 0.24), along="z", grey=0.25)))
    # the door: planks and two battens, standing open against the wall inside
    dw = DOOR[1] - DOOR[0] - 0.04
    yd = -IN_Y + 0.03
    for i in range(4):
        x0 = DOOR[0] - dw + i * dw / 4
        obs.append(box("door", x0 + 0.004, x0 + dw / 4 - 0.004, yd, yd + 0.035, 0.16, DOOR[2] - 0.04,
                       wood_fn((0.40, 0.30, 0.20), along="z", seed=i)))
    for zb in (0.45, 1.50):
        obs.append(box("batten", DOOR[0] - dw + 0.05, DOOR[0] - 0.05, yd + 0.035, yd + 0.06, zb, zb + 0.11, wood_fn(DARK)))
    obs.append(ell("ring", (DOOR[0] - dw + 0.10, yd + 0.07, 1.0), (0.035, 0.008, 0.035), mono((0.16, 0.16, 0.17), 0.1), 8, 4))
    # the threshold: a flat stone outside
    obs.append(ell("threshold", (PATH_X, -HY - 0.22, 0.02), (0.55, 0.26, 0.07), mono(STONE, 0.15, 8.0, 7.0), 10, 5))
    # the gables: upright boards from the top log up under the roof
    k = (RIDGE - E) / HY
    for s in (-1.0, 1.0):
        x = s * (HX - R)
        y = -HY + 0.02
        i = 0
        while y < HY - 0.02:
            w = 0.17 + 0.03 * math.sin(i * 1.9)
            yc = y + w / 2
            top = RIDGE - max(abs(y), abs(y + w)) * k + 0.05
            if top > E:
                obs.append(box("gable", x - 0.03, x + 0.03, y + 0.004, y + w - 0.004, E - 0.08, top,
                               wood_fn((0.42, 0.34, 0.26), along="z", seed=i, grey=0.3)))
            y += w
            i += 1
    # the wall plates on the long walls, the tie beams across, the ridge pole
    for s in (-1.0, 1.0):
        obs.append(rod("plate", [(-HX - 0.3, s * (HY - R), E + 0.02), (HX + 0.3, s * (HY - R), E + 0.02)], 0.09, 8, log_fn))
    for x in (-0.55, 1.05):
        obs.append(rod("tie", [(x, -HY + 0.05, E - 0.06), (x, HY - 0.05, E - 0.06)], 0.075, 8, log_fn))
    obs.append(rod("ridgepole", [(-HX + 0.05, 0.0, RIDGE - 0.10), (HX + OVER_G, 0.0, RIDGE - 0.10)], 0.08, 8, log_fn))
    return obs


# ====================================================================== the roof
def reed_fn(p, n):
    """Reed thatch: golden grey, in courses down the slope; greyer to the ridge, mossy at the eaves."""
    if n.z < -0.2:                                      # the underside: dark old reed in the shadow
        k = 0.7 + 0.3 * noise(p, 25.0, 2.0)
        return [0.30 * k, 0.24 * k, 0.15 * k]
    d = abs(p.y)
    course = 0.5 + 0.5 * math.sin(d * 2.0 * math.pi / 0.36)
    streak = noise(Vector((p.x * 6.0, d * 0.5, 0.0)), 9.0, 5.0)
    k = 0.70 + 0.18 * course + 0.22 * streak
    c = [0.60 * k, 0.50 * k, 0.32 * k]
    grey = max(0.0, 1.0 - d / 1.4) * 0.35
    c = [c[i] + (0.42 - c[i]) * grey for i in range(3)]
    moss = max(0.0, (d - HY + 0.1) / 0.6) * (0.6 if p.y > 0 else 0.3) * (noise(p, 4.0, 8.0) > 0.45)
    c = [c[0] * (1 - moss) + 0.26 * moss, c[1] * (1 - moss) + 0.32 * moss, c[2] * (1 - moss) + 0.14 * moss]
    return c


def roof():
    obs = []
    k = (RIDGE - E) / HY
    xw, xe = -HX - 0.10, HX + OVER_G
    rnd = random.Random(5)
    for s in (-1.0, 1.0):
        bm = bmesh.new()
        nu, nv = 26, 10
        ye = HY + OVER
        top, bot = [], []
        for i in range(nu + 1):
            x = xw + (xe - xw) * i / nu
            rt, rb = [], []
            for j in range(nv + 1):
                y = ye * j / nv
                zb = RIDGE - y * k
                # the reed stands thick: up along the slope's normal, lumpy, ragged at the eaves
                nrm = Vector((0.0, s * k, 1.0)).normalized()
                lump = 0.03 * (noise(Vector((x, y, 0.0)), 3.0, 1.0) - 0.5) + (0.02 * rnd.uniform(-1, 1) if j == nv else 0.0)
                yy = s * (y + (0.05 * rnd.uniform(-1, 1) if j == nv else 0.0))
                b = Vector((x, yy, zb))
                t = b + nrm * (THICK + lump)
                if j == nv:                                            # the eave cut: slanting under
                    t = t + Vector((0.0, s * 0.05, -0.04))
                rt.append(bm.verts.new(t))
                rb.append(bm.verts.new(b))
            top.append(rt)
            bot.append(rb)
        for i in range(nu):
            for j in range(nv):
                bm.faces.new((top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]))
                bm.faces.new((bot[i][j], bot[i][j + 1], bot[i + 1][j + 1], bot[i + 1][j]))
        for i in range(nu):                                            # the eave and the ridge edges
            bm.faces.new((top[i][nv], top[i + 1][nv], bot[i + 1][nv], bot[i][nv]))
            bm.faces.new((top[i][0], bot[i][0], bot[i + 1][0], top[i + 1][0]))
        for i, row_t, row_b in ((0, top[0], bot[0]), (nu, top[nu], bot[nu])):
            for j in range(nv):
                bm.faces.new((row_t[j], row_t[j + 1], row_b[j + 1], row_b[j]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        ob = _mesh(bm, "roof")
        paint(ob, reed_fn)
        for poly in ob.data.polygons:
            poly.use_smooth = True
        obs.append(ob)
        # the rafters under it, their ends showing at the eaves
        for x in (-2.45, -1.25, 0.0, 1.25, 2.45):
            obs.append(rod("rafter", [(x, 0.0, RIDGE - 0.06), (x, s * (HY + OVER - 0.08), RIDGE - (HY + OVER - 0.08) * k - 0.06)], 0.05, 6,
                           log_fn))
    # the ridge: a thick roll of reed, bound with withies
    obs.append(rod("ridge", [(xw - 0.05, 0.0, RIDGE + THICK * 0.95), (xe + 0.05, 0.0, RIDGE + THICK * 0.95)], 0.17, 10,
                   mono((0.34, 0.29, 0.20), 0.15, 12.0, 3.0)))
    x = xw + 0.2
    while x < xe - 0.1:
        obs.append(rod("binding", [(x, -0.20, RIDGE + THICK * 0.9), (x + 0.06, 0.0, RIDGE + THICK * 0.95 + 0.175),
                                   (x + 0.12, 0.20, RIDGE + THICK * 0.9)], 0.014, 5, mono((0.36, 0.28, 0.18), 0.1)))
        x += 0.42
    return obs


# ====================================================================== the fireplace and chimney
def fireplace():
    obs = []
    smithy.FORGE_TOP = RIDGE + 0.1            # (the stones blacken with soot above it)
    obs += smithy.stones("chimney", -HX - 0.72, -HX + 0.02, -0.55, 0.55, 0.0, RIDGE + 0.8, 31, size=0.17)
    obs.append(box("cap", -HX - 0.78, -HX + 0.08, -0.61, 0.61, RIDGE + 0.8, RIDGE + 0.88, mono((0.32, 0.31, 0.30), 0.2)))
    x0, x1, y0, y1, top = HEARTH
    smithy.FORGE_TOP = 10.0
    obs += smithy.stones("hearth", x0, x1, y0, y1, 0.0, top - 0.04, 32, size=0.12)

    def slab_fn(p, n):
        d = math.hypot(p.x - FIRE[0], p.y - FIRE[1])
        soot = max(0.0, 1.0 - d / 0.65) * 0.7
        k = 0.85 + 0.25 * noise(p, 12.0, 6.0)
        return [STONE[0] * k * (1 - soot), STONE[1] * k * (1 - soot), STONE[2] * k * (1 - soot)]
    obs.append(box("hearthstone", x0, x1 + 0.03, y0 - 0.03, y1 + 0.03, top - 0.05, top, slab_fn))
    smithy.FORGE_TOP = 0.9
    obs += smithy.stones("fireback", x0, x0 + 0.26, -0.80, 0.80, top, 1.80, 33, size=0.12)
    # the hood of clay over the fire, and the flue up to the chimney

    def hood_fn(p, n):
        k = 0.85 + 0.2 * noise(p, 10.0, 9.0)
        soot = min(1.0, max(0.0, (2.3 - p.z) / 0.6)) * 0.55 + 0.25
        return [CLAY[0] * k * (1 - soot), CLAY[1] * k * (1 - soot), CLAY[2] * k * (1 - soot)]
    obs.append(loft("hood", [(1.78, x0 + 0.50, 0.0, 0.52, 0.92), (1.88, x0 + 0.50, 0.0, 0.52, 0.92),
                             (2.35, x0 + 0.24, 0.0, 0.26, 0.52), (3.30, x0 + 0.20, 0.0, 0.22, 0.42)], hood_fn))
    obs.append(box("mantel", x0, x1 - 0.02, -0.96, 0.96, 1.74, 1.82, wood_fn(DARK)))
    # two forked posts and the pole across them, parallel to the wall; the chain for the pot
    fx, fy, fz = FIRE
    soot = wood_fn((0.24, 0.18, 0.12), along="z")
    for s in (-1.0, 1.0):
        yp = s * 0.80
        obs.append(rod("post", [(fx, yp, fz - 0.02), (fx + 0.01, yp, 1.60)], [0.028, 0.024], 6, soot))
        for a in (-1.0, 1.0):
            obs.append(rod("fork", [(fx + 0.01, yp, 1.58), (fx + a * 0.06, yp, 1.76)], [0.02, 0.015], 5, soot))
    obs.append(rod("pole", [(fx, -0.92, 1.68), (fx, 0.92, 1.68)], 0.024, 7, soot))
    iron = mono((0.16, 0.16, 0.17), 0.15, 80.0)
    z = 1.655
    i = 0
    while z > fz + 1.02:                             # the chain: links, each across the last
        h = 0.045
        rot = (0.012, 0.0, 0.0) if i % 2 else (0.0, 0.012, 0.0)
        obs.append(ell("link", (fx, 0.0, z - h / 2), (0.006 + rot[0], 0.006 + rot[1], h * 0.6), iron, 6, 4))
        z -= h * 0.9
        i += 1
    obs.append(rod("hook", [(fx, 0.0, z + 0.01), (fx, 0.0, fz + 0.99), (fx + 0.02, 0.0, fz + 0.97), (fx + 0.03, 0.0, fz + 1.0)],
                   0.006, 5, iron))
    # ash and a few sticks of firewood beside the hearth
    for i, (dx, dy) in enumerate(((0.25, 1.15), (0.32, 1.25), (0.20, 1.32))):
        obs.append(rod("firewood", [(x0 + dx, dy, FLOOR + 0.05 + i * 0.07), (x0 + dx + 0.62, dy + 0.04, FLOOR + 0.05 + i * 0.07)],
                       0.05, 7, mono((0.36, 0.28, 0.20), 0.18, 20.0, i)))
    return obs


# ====================================================================== inside
def floor():
    obs = []
    y = -IN_Y
    i = 0
    while y < IN_Y - 0.01:
        w = min(0.21 + 0.03 * math.sin(i * 2.1), IN_Y - y)
        obs.append(box("board", -IN_X, IN_X, y + 0.005, y + w - 0.005, FLOOR - 0.06, FLOOR,
                       wood_fn((0.42 + 0.03 * math.sin(i * 1.3), 0.32, 0.22), seed=i)))
        y += w
        i += 1
    obs.append(box("under", -IN_X, IN_X, -IN_Y, IN_Y, FLOOR - 0.2, FLOOR - 0.05, mono((0.12, 0.09, 0.07), 0.05)))
    return obs


def bed():
    obs = []
    x0, x1, y0, y1 = BED
    w = wood_fn((0.46, 0.33, 0.21), along="z")
    for x, h in ((x0 + 0.04, 0.55), (x1 - 0.04, 0.90)):
        for y in (y0 + 0.04, y1 - 0.04):
            obs.append(box("bedpost", x - 0.04, x + 0.04, y - 0.04, y + 0.04, FLOOR, FLOOR + h, w))
            obs.append(ell("knob", (x, y, FLOOR + h + 0.02), (0.045, 0.045, 0.035), w, 8, 4))
    for y in (y0 + 0.04, y1 - 0.04):
        obs.append(box("rail", x0 + 0.08, x1 - 0.08, y - 0.03, y + 0.03, FLOOR + 0.26, FLOOR + 0.40, wood_fn((0.46, 0.33, 0.21))))
    obs.append(box("headboard", x1 - 0.07, x1 - 0.01, y0 + 0.08, y1 - 0.08, FLOOR + 0.45, FLOOR + 0.82, w))
    obs.append(box("footboard", x0 + 0.01, x0 + 0.07, y0 + 0.08, y1 - 0.08, FLOOR + 0.30, FLOOR + 0.50, w))
    for i in range(7):                                     # slats
        x = x0 + 0.2 + i * (x1 - x0 - 0.4) / 6
        obs.append(box("slat", x - 0.04, x + 0.04, y0 + 0.08, y1 - 0.08, FLOOR + 0.36, FLOOR + 0.40, wood_fn((0.50, 0.38, 0.25))))
    mz = FLOOR + 0.40

    def ticking(p, n):                                     # striped ticking, a little stained
        st = 0.5 + 0.5 * math.sin(p.y * 2 * math.pi / 0.07)
        k = 0.9 + 0.12 * noise(p, 20.0, 3.0)
        c = [LINEN[0] * k, LINEN[1] * k, LINEN[2] * k]
        if st > 0.85:
            c = [c[0] * 0.55, c[1] * 0.58, c[2] * 0.70]
        return c
    obs.append(ell("mattress", ((x0 + x1) / 2, (y0 + y1) / 2, mz + 0.09), ((x1 - x0) / 2 - 0.08, (y1 - y0) / 2 - 0.08, 0.10),
                   ticking, 24, 12, e=0.3))
    obs.append(ell("pillow", (x1 - 0.30, (y0 + y1) / 2, mz + 0.22), (0.17, 0.30, 0.07), mono(LINEN, 0.08, 15.0), 16, 8, e=0.45))
    # the fur: a wolf's pelt thrown over the mattress, hanging down over its front edge
    bm = bmesh.new()
    nu, nv = 22, 14
    fx0, fx1 = x0 + 0.20, x1 - 0.48
    top = mz + 0.19
    rows = []
    rnd = random.Random(3)
    for i in range(nu + 1):
        u = i / nu
        x = fx0 + (fx1 - fx0) * u
        edge = 0.06 * math.sin(u * 9.0) + 0.04 * rnd.uniform(-1, 1)
        row = []
        for j in range(nv + 1):
            v = j / nv
            y = (y0 - 0.12 - edge) + (y1 - y0 + 0.05 + edge) * v
            if y < y0 + 0.10:                               # over the front edge and down
                over = y0 + 0.10 - y
                z = top - over * 1.6
                y = y0 + 0.10 - over * 0.35 - 0.04
            else:
                z = top + 0.01 * math.sin(u * 11.0 + v * 7.0)
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    ob = _mesh(bm, "fur")
    sol = ob.modifiers.new("solid", "SOLIDIFY")
    sol.thickness = 0.035
    sol.offset = 1.0
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier="solid")
    cy = (y0 + y1) / 2 + 0.05

    def fur_fn(p, n):
        back = max(0.0, 1.0 - abs(p.y - cy) / 0.22)            # the dark saddle down its middle
        k = 0.85 + 0.3 * noise(Vector((p.x * 0.3, p.y * 3.0, p.z)), 30.0, 2.0)
        c = [0.48 * k, 0.44 * k, 0.38 * k]
        return [c[0] * (1 - back * 0.55), c[1] * (1 - back * 0.58), c[2] * (1 - back * 0.6)]
    paint(ob, fur_fn)
    obs.append(ob)
    return obs


def table():
    obs = []
    x0, x1, y0, y1, top = TABLE
    w = wood_fn((0.48, 0.36, 0.24))
    obs.append(box("tabletop", x0, x1, y0, y1, top - 0.05, top, w))
    for x in (x0 + 0.07, x1 - 0.07):
        for y in (y0 + 0.07, y1 - 0.07):
            obs.append(box("leg", x - 0.035, x + 0.035, y - 0.035, y + 0.035, FLOOR, top - 0.05, wood_fn((0.42, 0.31, 0.20), along="z")))
    obs.append(box("stretch", x0 + 0.07, x1 - 0.07, (y0 + y1) / 2 - 0.02, (y0 + y1) / 2 + 0.02, FLOOR + 0.15, FLOOR + 0.20, w))
    # the stool
    sx, sy = (x0 + x1) / 2 - 0.1, y1 + 0.40
    obs.append(lathe("stool", [(0.0, 0.0), (0.17, 0.0), (0.17, 0.045), (0.0, 0.045)], (sx, sy, FLOOR + 0.42), w, 14))
    for k in range(3):
        a = k * math.tau / 3 + 0.3
        obs.append(rod("stoolleg", [(sx + math.cos(a) * 0.10, sy + math.sin(a) * 0.10, FLOOR + 0.43),
                                    (sx + math.cos(a) * 0.17, sy + math.sin(a) * 0.17, FLOOR)], 0.022, 6, w))
    # the bowl, with herbs in it
    bx, by = x0 + 0.28, y1 - 0.26
    bowl = wood_fn((0.56, 0.42, 0.27), along="z")
    obs.append(lathe("bowl", [(0.0, 0.0), (0.06, 0.0), (0.10, 0.03), (0.12, 0.07), (0.11, 0.07), (0.09, 0.035), (0.0, 0.02)],
                     (bx, by, top), bowl, 16))
    bm = bmesh.new()
    rnd = random.Random(11)
    for i in range(16):
        a = rnd.uniform(0, math.tau)
        r = rnd.uniform(0.0, 0.07)
        p = (bx + math.cos(a) * r, by + math.sin(a) * r, top + 0.035 + rnd.uniform(0, 0.02))
        leaf(bm, p, (math.cos(a + 1.0), math.sin(a + 1.0), rnd.uniform(-0.1, 0.3)), (-math.sin(a), math.cos(a), 0.0),
             0.05, 0.016)
    ob = _mesh(bm, "bowlherbs")
    paint(ob, mono((0.30, 0.40, 0.18), 0.2, 60.0))
    obs.append(ob)
    # the mortar and its pestle
    mx, my = x0 + 0.68, y0 + 0.20
    obs.append(lathe("mortar", [(0.0, 0.0), (0.075, 0.0), (0.085, 0.03), (0.08, 0.10), (0.065, 0.10), (0.05, 0.04), (0.0, 0.035)],
                     (mx, my, top), mono((0.55, 0.53, 0.50), 0.12, 30.0), 16))
    obs.append(rod("pestle", [(mx - 0.01, my + 0.01, top + 0.045), (mx - 0.08, my + 0.07, top + 0.20)], [0.022, 0.016], 8,
                   mono((0.60, 0.58, 0.55), 0.1)))
    # sprigs of herbs on the table
    bm = bmesh.new()
    for s, (hx, hy, ang) in enumerate(((x0 + 0.55, y1 - 0.20, 0.3), (x0 + 0.78, y1 - 0.14, -0.5), (x0 + 0.95, y0 + 0.30, 1.2))):
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        side = Vector((-d.y, d.x, 0.0))
        for k in range(9):
            p = Vector((hx, hy, top + 0.012)) + d * (k * 0.022)
            for sd in (-1.0, 1.0):
                leaf(bm, p, d * 0.5 + side * sd, Vector((0, 0, 1)).cross(d * 0.5 + side * sd), 0.04 - k * 0.002, 0.012)
    ob = _mesh(bm, "sprigs")
    paint(ob, mono((0.34, 0.44, 0.22), 0.25, 50.0))
    obs.append(ob)
    # small bottles of coloured glass, corked
    for i, ((dx, dy), col, h) in enumerate((((x1 - 0.22, y0 + 0.16), (0.20, 0.48, 0.28), 1.0), ((x1 - 0.12, y0 + 0.28), (0.44, 0.24, 0.62), 0.85),
                                            ((x1 - 0.30, y0 + 0.30), (0.62, 0.36, 0.12), 1.15), ((x1 - 0.10, y0 + 0.12), (0.22, 0.30, 0.62), 0.75))):
        obs.append(lathe("vial", [(0.0, 0.0), (0.03, 0.0), (0.032, 0.05 * h), (0.025, 0.07 * h), (0.011, 0.08 * h), (0.011, 0.11 * h),
                                  (0.0, 0.11 * h)], (dx, dy, top), mono(col, 0.15, 90.0, i), 12))
        obs.append(lathe("cork", [(0.0, 0.0), (0.012, 0.0), (0.013, 0.025), (0.0, 0.025)], (dx, dy, top + 0.105 * h),
                         mono((0.60, 0.46, 0.30), 0.1), 8))
    return obs


BOOKS = ((0.42, 0.14, 0.10), (0.30, 0.20, 0.12), (0.16, 0.26, 0.16), (0.12, 0.11, 0.10), (0.50, 0.36, 0.16), (0.24, 0.16, 0.26),
         (0.36, 0.26, 0.18))


def shelves():
    obs = []
    x0, x1, y0, y1 = SHELF
    w = wood_fn((0.40, 0.29, 0.19), along="z")
    obs.append(box("side", x0, x0 + 0.04, y0, y1, FLOOR, 1.95, w))
    obs.append(box("side", x1 - 0.04, x1, y0, y1, FLOOR, 1.95, w))
    obs.append(box("back", x0, x1, y1 - 0.02, y1, FLOOR, 1.95, wood_fn((0.32, 0.23, 0.15), along="z")))
    levels = (FLOOR + 0.10, 0.55, 0.95, 1.35, 1.93)
    for z in levels:
        obs.append(box("board", x0 + 0.04, x1 - 0.04, y0, y1 - 0.02, z - 0.03, z, w))
    rnd = random.Random(21)
    for n, z in enumerate(levels[:4]):
        x = x0 + 0.06
        room = levels[n + 1] - z - 0.04
        while x < x1 - 0.10:
            if rnd.random() < 0.10 and n:                       # a jar between the books
                c = rnd.choice(((0.55, 0.42, 0.30), (0.30, 0.34, 0.30), (0.60, 0.56, 0.48)))
                obs.append(lathe("jar", [(0.0, 0.0), (0.05, 0.0), (0.055, 0.10), (0.035, 0.13), (0.04, 0.15), (0.0, 0.15)],
                                 (x + 0.06, y0 + 0.16, z), mono(c, 0.12, 30.0, x), 12))
                x += 0.13
                continue
            if rnd.random() < 0.08:                             # a stack lying flat
                for k in range(rnd.randint(2, 4)):
                    c = rnd.choice(BOOKS)
                    obs.append(box("book", x, x + 0.22, y0 + 0.05, y0 + 0.28, z + k * 0.045, z + k * 0.045 + 0.04, mono(c, 0.15, 40.0, k)))
                x += 0.24
                continue
            th = rnd.uniform(0.03, 0.07)
            h = min(room, rnd.uniform(0.18, 0.30))
            dp = rnd.uniform(0.15, 0.24)
            c = rnd.choice(BOOKS)

            def bookfn(p, nrm, c=c):
                k = 0.85 + 0.25 * noise(p, 60.0, 4.0)
                band = 0.6 if nrm.y < -0.7 and (abs((p.z % 0.07) - 0.035) < 0.006) else 1.0      # bands on the spine
                return [min(1.0, c[0] * k / band * (0.9 if band == 1.0 else 1.6)), c[1] * k, c[2] * k]
            ob = box("book", x, x + th, y0 + 0.02, y0 + 0.02 + dp, z, z + h, bookfn)
            obs.append(ob)
            x += th + 0.003
    return obs


def wall_shelf():
    """On the east wall: two shelves with the skull, crystals, jars, a black book, feathers."""
    obs = []
    xs = IN_X
    w = wood_fn((0.38, 0.28, 0.18))
    for z in (1.25, 1.65):
        obs.append(box("shelf", xs - 0.28, xs, -0.65, 0.65, z - 0.035, z, w))
        for y in (-0.55, 0.55):
            obs.append(box("bracket", xs - 0.04, xs, y - 0.02, y + 0.02, z - 0.22, z - 0.035, w))
            obs.append(rod("brace", [(xs - 0.02, y, z - 0.20), (xs - 0.22, y, z - 0.04)], 0.014, 5, w))
    # the skull, looking into the room
    sx, sy, sz = xs - 0.14, 0.0, 1.25
    bone = mono(BONE, 0.10, 40.0, 2.0)
    dark = mono((0.08, 0.06, 0.05), 0.05)
    obs.append(ell("cranium", (sx + 0.01, sy, sz + 0.085), (0.095, 0.072, 0.080), bone, 14, 10))
    obs.append(ell("face", (sx - 0.055, sy, sz + 0.050), (0.050, 0.058, 0.048), bone, 12, 8))
    obs.append(ell("jaw", (sx - 0.045, sy, sz + 0.018), (0.050, 0.050, 0.018), bone, 12, 6))
    for s in (-1.0, 1.0):
        obs.append(ell("socket", (sx - 0.092, sy + s * 0.030, sz + 0.075), (0.016, 0.022, 0.020), dark, 10, 6))
        obs.append(ell("cheek", (sx - 0.050, sy + s * 0.060, sz + 0.052), (0.035, 0.012, 0.014), bone, 8, 4))
    obs.append(ell("nose", (sx - 0.103, sy, sz + 0.045), (0.006, 0.010, 0.014), dark, 6, 4))
    for i in range(6):
        y = -0.025 + i * 0.01
        obs.append(box("tooth", sx - 0.100 + abs(y) * 0.25, sx - 0.090 + abs(y) * 0.25, y - 0.004, y + 0.004, sz + 0.022, sz + 0.036,
                       mono((0.88, 0.84, 0.72), 0.05)))
    # the violet crystals on a lump of grey rock
    cx, cy, cz = xs - 0.14, 0.42, 1.25
    obs.append(ell("geode", (cx, cy, cz + 0.02), (0.08, 0.07, 0.04), mono((0.36, 0.35, 0.36), 0.2, 30.0), 10, 6))
    rnd = random.Random(8)
    crystal = mono((0.58, 0.32, 0.86), 0.18, 60.0, 5.0)
    for k in range(7):
        a = rnd.uniform(0, math.tau)
        tilt = rnd.uniform(0.1, 0.6)
        d = Vector((math.cos(a) * tilt, math.sin(a) * tilt, 1.0)).normalized()
        L = rnd.uniform(0.07, 0.15)
        base = Vector((cx + math.cos(a) * 0.03, cy + math.sin(a) * 0.03, cz + 0.03))
        r = rnd.uniform(0.012, 0.02)
        obs.append(rod("crystal", [base, base + d * L * 0.8, base + d * L], [r, r, 0.001], 6, crystal))
    # jars and bottles, a black book, a candle stub, feathers
    obs.append(lathe("jar", [(0.0, 0.0), (0.055, 0.0), (0.06, 0.12), (0.04, 0.15), (0.045, 0.17), (0.0, 0.17)], (xs - 0.13, -0.42, 1.25),
                     mono((0.24, 0.30, 0.22), 0.15, 40.0), 12))
    obs.append(lathe("lid", [(0.0, 0.0), (0.05, 0.0), (0.05, 0.02), (0.0, 0.03)], (xs - 0.13, -0.42, 1.42), mono((0.40, 0.30, 0.20), 0.1), 12))
    for i, (y, c, h) in enumerate(((-0.56, (0.36, 0.18, 0.20), 0.16), (-0.44, (0.62, 0.52, 0.36), 0.12), (0.56, (0.20, 0.22, 0.40), 0.10))):
        obs.append(lathe("pot", [(0.0, 0.0), (0.045, 0.0), (0.05, h * 0.7), (0.025, h * 0.85), (0.02, h), (0.0, h)], (xs - 0.13, y, 1.65),
                         mono(c, 0.15, 40.0, i), 12))
    # a row of old books on the upper shelf, the last leaning on the others; a black one lying on the lower
    rnd = random.Random(41)
    y = -0.36
    while y < 0.22:
        th = rnd.uniform(0.03, 0.06)
        h = rnd.uniform(0.17, 0.26)
        dp = rnd.uniform(0.15, 0.21)
        c = rnd.choice(BOOKS)
        obs.append(box("book", xs - 0.02 - dp, xs - 0.02, y, y + th, 1.65, 1.65 + h, mono(c, 0.15, 50.0, y)))
        y += th + 0.003
    lb = box("leaning", xs - 0.20, xs - 0.02, y + 0.004, y + 0.044, 1.65, 1.87, mono((0.30, 0.10, 0.10), 0.12))
    a = math.radians(22.0)                                  # turned about its foot's outer edge, against the row
    for v in lb.data.vertices:
        dy, dz = v.co.y - (y + 0.044), v.co.z - 1.65
        v.co.y, v.co.z = y + 0.044 + dy * math.cos(a) - dz * math.sin(a) * -1.0, 1.65 + dy * math.sin(a) * -1.0 + dz * math.cos(a)
    obs.append(lb)
    for k, (c, w) in enumerate((((0.08, 0.07, 0.08), 0.20), ((0.42, 0.14, 0.10), 0.17), ((0.24, 0.16, 0.26), 0.15))):
        obs.append(box("stack", xs - 0.05 - w, xs - 0.05, 0.13, 0.28 - k * 0.01, 1.25 + k * 0.04, 1.25 + k * 0.04 + 0.038,
                       mono(c, 0.12, 40.0, k)))
    obs.append(lathe("stub", [(0.0, 0.0), (0.025, 0.0), (0.025, 0.06), (0.0, 0.065)], (xs - 0.13, 0.20, 1.37), mono((0.86, 0.80, 0.62), 0.05), 10))
    bm = bmesh.new()
    for k in range(3):
        a = 0.4 + k * 0.25
        leaf(bm, (xs - 0.10, 0.45 + k * 0.02, 1.66), (-math.cos(a) * 0.4, math.sin(a) * 0.3, 1.0), (0, 1, 0), 0.22, 0.02, 0.003)
    ob = _mesh(bm, "feathers")
    paint(ob, mono((0.08, 0.08, 0.10), 0.1))
    obs.append(ob)
    return obs


HERBS = ((0.34, 0.40, 0.20), (0.42, 0.42, 0.24), (0.30, 0.34, 0.20), (0.46, 0.40, 0.26), (0.38, 0.44, 0.30))


def bundle(bm_list, top, rnd, kind):
    """A bundle of herbs hanging head down from a string at `top`."""
    x, y, z = top
    obs = []
    L = rnd.uniform(0.10, 0.16)
    obs.append(rod("string", [(x, y, z), (x, y, z - L)], 0.004, 4, mono((0.55, 0.48, 0.36), 0.05)))
    zt = z - L
    obs.append(rod("tie", [(x, y, zt + 0.01), (x, y, zt - 0.03)], 0.016, 6, mono((0.50, 0.42, 0.30), 0.05)))
    bm = bmesh.new()
    n = rnd.randint(9, 14)
    length = rnd.uniform(0.22, 0.34)
    for k in range(n):
        a = rnd.uniform(0, math.tau)
        sp = rnd.uniform(0.15, 0.45)
        d = Vector((math.cos(a) * sp, math.sin(a) * sp, -1.0)).normalized()
        base = Vector((x, y, zt - 0.02))
        for j in range(4):
            p = base + d * (length * (0.35 + 0.18 * j))
            leaf(bm, p, d * 0.6 + Vector((math.cos(a + j), math.sin(a + j), 0.0)) * 0.6, Vector((-math.sin(a), math.cos(a), 0.0)),
                 0.05, 0.016)
        if kind == "lavender":
            p = base + d * length
            leaf(bm, p, d, Vector((-math.sin(a), math.cos(a), 0.0)), 0.07, 0.010, 0.008)
    ob = _mesh(bm, "bundle")
    base_c = rnd.choice(HERBS)
    tip = (0.48, 0.34, 0.62) if kind == "lavender" else ((0.58, 0.20, 0.14) if kind == "hips" else base_c)

    def f(p, nrm):
        k = 0.8 + 0.3 * noise(p, 60.0, 3.0)
        t = min(1.0, max(0.0, (zt - p.z) / length))
        c = [base_c[i] + (tip[i] - base_c[i]) * (t ** 3) for i in range(3)]
        return [c[0] * k, c[1] * k, c[2] * k]
    paint(ob, f)
    obs.append(ob)
    return obs


def herbs_hanging():
    obs = []
    rnd = random.Random(14)
    kinds = ("herb", "lavender", "herb", "hips", "herb", "lavender")
    i = 0
    for x in (-0.55, 1.05):                                 # from the tie beams
        for y in (-1.45, -1.05, 1.05, 1.45):
            obs += bundle(None, (x + rnd.uniform(-0.03, 0.03), y, E - 0.13), rnd, kinds[i % len(kinds)])
            i += 1
    # and from two poles along the hut under the roof
    k = (RIDGE - E) / HY
    for s in (-1.0, 1.0):
        y = s * 0.95
        zp = RIDGE - abs(y) * k - 0.12
        obs.append(rod("herbpole", [(-0.9, y, zp), (2.3, y, zp)], 0.022, 6, wood_fn(DARK)))
        x = -0.75
        while x < 2.2:
            obs += bundle(None, (x, y, zp - 0.02), rnd, kinds[i % len(kinds)])
            x += rnd.uniform(0.30, 0.42)
            i += 1
    return obs


# ====================================================================== the garden
def soil_fn(p, n):
    k = 0.75 + 0.35 * noise(p, 25.0, 6.0)
    return [0.22 * k, 0.16 * k, 0.11 * k]


def plant(bm_by, kind, x, y, z, rnd):
    """One herb in a bed: its leaves into bm_by['green'], its flowers into bm_by[colour]."""
    g = bm_by["green"]
    if kind in ("lavender", "rosemary"):
        n = 26 if kind == "lavender" else 22
        for k in range(n):
            a = rnd.uniform(0, math.tau)
            sp = rnd.uniform(0.1, 0.6)
            d = Vector((math.cos(a) * sp, math.sin(a) * sp, 1.0)).normalized()
            L = rnd.uniform(0.18, 0.30) * (1.3 if kind == "rosemary" else 1.0)
            leaf(g if kind == "rosemary" else bm_by["grey"], (x, y, z), d, (-math.sin(a), math.cos(a), 0.0), L, 0.012)
            if kind == "lavender" and k % 2 == 0:
                tip = Vector((x, y, z)) + d * (L * 1.25)
                leaf(bm_by["purple"], tip, d, (-math.sin(a), math.cos(a), 0.0), 0.08, 0.012, 0.010)
    elif kind in ("sage", "mint", "marigold"):
        n = {"sage": 26, "mint": 34, "marigold": 24}[kind]
        tgt = bm_by["grey"] if kind == "sage" else g
        for k in range(n):
            a = rnd.uniform(0, math.tau)
            r = rnd.uniform(0.02, 0.10)
            h = rnd.uniform(0.03, 0.16 if kind != "mint" else 0.12)
            d = Vector((math.cos(a), math.sin(a), rnd.uniform(0.2, 0.9))).normalized()
            leaf(tgt, (x + math.cos(a) * r, y + math.sin(a) * r, z + h), d, (-math.sin(a), math.cos(a), 0.0),
                 0.07 if kind == "sage" else 0.05, 0.025 if kind == "sage" else 0.022)
        if kind == "marigold":
            for k in range(5):
                a = rnd.uniform(0, math.tau)
                c = Vector((x + math.cos(a) * 0.06, y + math.sin(a) * 0.06, z + rnd.uniform(0.18, 0.24)))
                for j in range(8):
                    b = j * math.tau / 8
                    leaf(bm_by["orange"], c, (math.cos(b), math.sin(b), 0.15), (-math.sin(b), math.cos(b), 0.0), 0.030, 0.010)
    elif kind == "chamomile":
        for k in range(10):
            a = rnd.uniform(0, math.tau)
            r = rnd.uniform(0.0, 0.08)
            top = Vector((x + math.cos(a) * r, y + math.sin(a) * r, z + rnd.uniform(0.20, 0.30)))
            leaf(g, (top.x, top.y, z), (0, 0, 1), (1, 0, 0), top.z - z, 0.004, 0.004)
            for j in range(7):
                b = j * math.tau / 7
                leaf(bm_by["white"], top, (math.cos(b), math.sin(b), 0.1), (-math.sin(b), math.cos(b), 0.0), 0.020, 0.006)
            leaf(bm_by["yellow"], top - Vector((0, 0, 0.006)), (0, 0, 1), (1, 0, 0), 0.014, 0.008, 0.008)
        for k in range(10):
            a = rnd.uniform(0, math.tau)
            leaf(g, (x, y, z + 0.02), (math.cos(a), math.sin(a), 0.6), (-math.sin(a), math.cos(a), 0.0), 0.08, 0.008)
    elif kind == "foxglove":
        for k in range(12):                                 # the rosette
            a = k * math.tau / 12 + rnd.uniform(-0.2, 0.2)
            leaf(g, (x, y, z + 0.01), (math.cos(a), math.sin(a), 0.4), (-math.sin(a), math.cos(a), 0.0), 0.16, 0.04)
        for s in range(rnd.randint(1, 2)):
            ox = rnd.uniform(-0.04, 0.04)
            h = rnd.uniform(0.70, 0.95)
            leaf(g, (x + ox, y, z), (0, 0, 1), (1, 0, 0), h, 0.008, 0.008)
            for j in range(14):
                t = 0.35 + 0.6 * j / 14
                a = j * 2.4
                c = Vector((x + ox, y, z + h * t))
                d = Vector((math.cos(a) * 0.9, math.sin(a) * 0.9, -0.5)).normalized()
                leaf(bm_by["pink"], c, d, (-math.sin(a), math.cos(a), 0.0), 0.045 * (1.1 - t * 0.5), 0.016, 0.014)


def garden():
    obs = []
    gx0, gx1, gy0, gy1 = GARDEN
    # the path: stepping stones from the threshold out through the gate
    rnd = random.Random(31)
    y = -HY - 0.62
    while y > gy0 - 0.45:
        obs.append(ell("step", (PATH_X + rnd.uniform(-0.06, 0.06), y, 0.0), (rnd.uniform(0.24, 0.30), rnd.uniform(0.17, 0.22), 0.06),
                       mono(STONE, 0.18, 8.0, y), 9, 4))
        y -= rnd.uniform(0.46, 0.54)
    # the two raised beds, edged with planks
    beds = ((gx0 + 0.20, PATH_X - 0.45), (PATH_X + 0.45, gx1 - 0.20))
    plants = {}
    for name in ("green", "grey", "purple", "white", "yellow", "orange", "pink"):
        plants[name] = bmesh.new()
    rows = (("foxglove", "rosemary", "foxglove", "lavender"), ("sage", "lavender", "marigold", "sage"),
            ("chamomile", "mint", "chamomile", "marigold"))
    for b, (bx0, bx1) in enumerate(beds):
        by0, by1 = gy0 + 0.30, gy1 - 0.15
        ed = wood_fn((0.40, 0.31, 0.22), grey=0.25)
        for x0, x1, y0, y1 in ((bx0, bx1, by0, by0 + 0.05), (bx0, bx1, by1 - 0.05, by1), (bx0, bx0 + 0.05, by0, by1), (bx1 - 0.05, bx1, by0, by1)):
            obs.append(box("edge", x0, x1, y0, y1, -0.05, 0.22, ed))
        obs.append(box("soil", bx0 + 0.05, bx1 - 0.05, by0 + 0.05, by1 - 0.05, -0.05, 0.17, soil_fn))
        # rows of herbs, the tall ones at the back (by the hut)
        for r, row in enumerate(rows):
            yy = by1 - 0.30 - r * (by1 - by0 - 0.45) / 2
            n = 4
            for i in range(n):
                xx = bx0 + 0.25 + i * (bx1 - bx0 - 0.50) / (n - 1)
                kind = row[(i + b * 2) % len(row)]
                px, py = xx + rnd.uniform(-0.05, 0.05), yy + rnd.uniform(-0.05, 0.05)
                start = {k: len(v.verts) for k, v in plants.items()}
                plant(plants, kind, px, py, 0.17, rnd)
                sc = 1.0 if kind == "foxglove" else 1.6               # (grown full)
                for k, v in plants.items():
                    v.verts.ensure_lookup_table()
                    for vert in v.verts[start[k]:]:
                        vert.co = Vector((px + (vert.co.x - px) * sc, py + (vert.co.y - py) * sc, 0.17 + (vert.co.z - 0.17) * sc))
    cols = {"green": (0.24, 0.40, 0.16), "grey": (0.42, 0.48, 0.38), "purple": (0.46, 0.30, 0.66), "white": (0.92, 0.92, 0.86),
            "yellow": (0.90, 0.74, 0.20), "orange": (0.92, 0.48, 0.10), "pink": (0.78, 0.36, 0.58)}
    for name, bm in plants.items():
        if not bm.verts:
            bm.free()
            continue
        ob = _mesh(bm, "plants_" + name)
        paint(ob, mono(cols[name], 0.18, 70.0, len(name)))
        obs.append(ob)
    # the wattle fence: stakes, withies woven between them; the gate's gap on the path
    stake = mono((0.38, 0.30, 0.22), 0.15, 30.0)
    withy = mono((0.46, 0.36, 0.24), 0.18, 40.0, 2.0)
    sides = [((gx0, gy0), (PATH_X - 0.48, gy0)), ((PATH_X + 0.48, gy0), (gx1, gy0)), ((gx0, gy0), (gx0, gy1)), ((gx1, gy0), (gx1, gy1))]
    for (ax, ay), (bx, by) in sides:
        L = math.hypot(bx - ax, by - ay)
        n = max(2, int(L / 0.45) + 1)
        d = Vector(((bx - ax) / L, (by - ay) / L, 0.0))
        side = Vector((-d.y, d.x, 0.0))
        for i in range(n):
            t = i / (n - 1)
            p = Vector((ax, ay, 0.0)) + d * (L * t)
            obs.append(rod("stake", [p - Vector((0, 0, 0.2)), p + Vector((0, 0, 0.62))], 0.025, 6, stake))
        for h in range(4):
            zz = 0.18 + h * 0.11
            pts = []
            m = (n - 1) * 4
            for i in range(m + 1):
                t = i / m
                wav = math.sin(t * (n - 1) * math.pi + h * math.pi) * 0.03
                pts.append(Vector((ax, ay, zz)) + d * (L * t) + side * wav)
            obs.append(rod("withy", pts, 0.014, 5, withy, cap=True))
    return obs


# ====================================================================== all of it
def build():
    obs = walls() + roof() + fireplace() + floor() + bed() + table() + shelves() + wall_shelf() + herbs_hanging() + garden()
    return finish(obs, "witch_hut")


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 640, 440
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.50, 0.55, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(-30)), "XYZ")
    sc.collection.objects.link(sun)
    lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "POINT"))
    lamp.data.energy = 120.0
    lamp.location = (0.6, 0.0, 1.7)
    sc.collection.objects.link(lamp)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    preview_material(ob)
    views = (("front", (2.8, -10.5, 3.2), (0.0, -1.5, 1.6), 35, False),
             ("back", (-6.5, 7.5, 4.0), (0.0, 0.0, 1.6), 35, False),
             ("hearth", (1.6, -0.6, 1.55), (-2.2, 0.1, 0.9), 18, True),
             ("bed", (-1.0, -1.2, 1.6), (1.8, 1.2, 0.6), 20, True),
             ("table", (0.2, 0.3, 1.6), (1.7, -1.4, 0.8), 22, True),
             ("shelf", (0.2, -0.5, 1.5), (2.5, 0.0, 1.4), 22, True),
             ("books", (-0.6, -0.8, 1.3), (-0.7, 1.7, 1.0), 22, True),
             ("garden", (3.4, -6.4, 1.8), (0.0, -3.5, 0.2), 30, False))
    for name, pos, aim, lens, inside in views:
        cam.location = pos
        cam.data.lens = lens
        cam.data.clip_start = 0.05
        cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        lamp.hide_render = not inside
        sc.render.filepath = os.path.join(folder, "hut_%s.png" % name)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = build()
    export(ob, "witch_hut")
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)


if __name__ == "__main__":
    main()
