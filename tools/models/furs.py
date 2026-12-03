"""Build the furs in the camp's tents and the hide frame beside the first tent in Blender, and export them
(pip install bpy):

    python tools/models/furs.py
    python tools/models/furs.py --preview DIR

    models/fur_hide.glb    a deer's hide with its hair on: the back dark brown with a darker line down the
                           spine, the flanks lighter, the belly edge and the inside of the legs pale; four leg
                           flaps, the neck cut straight, a short tail
    models/fur_wolf.glb    a wolf's fur: grizzled grey, dark along the back, buff on the legs, pale at the
                           belly edge; the head skin with its ears and the long brush of the tail
    models/fur_fox.glb     a fox's fur: red, white at the chin and the belly edge, black stockings, the brush
                           of the tail tipped white
    models/hide_frame.glb  the frame Lilly scrapes hides on: two crooked poles in their bark, two bars lashed
                           across them, and a deer's hide laced in between with thongs, its flesh side (to the
                           fire, where she stands) scraped pale and its hair still on behind

The furs lie in their own frame (props._fur puts them in a tent): flat on the ground at the origin, the head
toward +Y, the hair up. The frame in the frame props.Camp._frame_and_pit builds it in: the poles at x = +-0.95,
the bars at z 0.32 and 1.88, the hide in the plane y = 0 round (0, 0, 1.10), its flesh side toward +Y."""
import math
import os
import random
import sys

import bpy
import bmesh

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402


# ====================================================================== a mesh built by hand, coloured as it goes
class Build:
    def __init__(self):
        self.v, self.f, self.c = [], [], []

    def rings(self, rows, cols, caps=(False, False), closed=True):
        """Quads between rings of points (closed round, or open strips), with a colour per point."""
        base = len(self.v)
        m = len(rows[0])
        for ring, cring in zip(rows, cols):
            self.v.extend(ring)
            self.c.extend(cring)
        n = m if closed else m - 1
        for i in range(len(rows) - 1):
            for k in range(n):
                a, b = base + i * m + k, base + i * m + (k + 1) % m
                self.f.append((a, b, b + m, a + m))
        if caps[0]:
            self.f.append(tuple(base + k for k in reversed(range(m))))
        if caps[1]:
            last = base + (len(rows) - 1) * m
            self.f.append(tuple(last + k for k in range(m)))
        return base

    def obj(self, name, smooth=40.0):
        bm = bmesh.new()
        vs = [bm.verts.new(p) for p in self.v]
        for f in self.f:
            try:
                bm.faces.new([vs[i] for i in f])
            except ValueError:
                pass
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = col
        for i, c in enumerate(self.c):
            col.data[i].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.shade_smooth()
        bpy.ops.object.shade_auto_smooth(angle=math.radians(smooth))
        return ob


def wave(x, y, s, seed=0.0):
    """A cheap smooth noise in the plane, 0..1."""
    x, y = x * s + seed, y * s - seed * 0.7
    v = (math.sin(x * 1.7 + math.sin(y * 2.3)) + math.sin(y * 1.3 + math.sin(x * 2.9)) +
         math.sin((x - y) * 2.1 + math.sin(x * 1.1)) + 0.5 * math.sin((x + y) * 3.7))
    return 0.5 + v / 7.0


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(p + (q - p) * t for p, q in zip(a, b))


def scale(c, k):
    return tuple(v * k for v in c)


def bump(a, at, width):
    d = (a - at + math.pi) % math.tau - math.pi
    return math.exp(-(d / width) ** 2)


# ====================================================================== the furs
# the outline of each skin, its right half from the top of the head (or the cut neck) round to the tail, in
# metres; mirrored for the left. body: its half width along the flank; head, tail: where they begin (y)
KINDS = dict(
    hide=dict(seed=3.0, pile=0.020, body=0.46, head=0.86, tail=-0.92, ears=False, half=[
        (0.00, 1.02), (0.13, 1.03), (0.24, 0.98), (0.32, 0.84), (0.42, 0.74),            # the cut neck
        (0.60, 0.80), (0.78, 0.90), (0.90, 0.92), (0.93, 0.85), (0.84, 0.76),            # the foreleg
        (0.66, 0.62), (0.52, 0.48), (0.48, 0.20), (0.47, -0.12), (0.50, -0.38),          # the flank
        (0.66, -0.58), (0.84, -0.80), (0.92, -0.95), (0.86, -1.00), (0.72, -0.90),       # the hind leg
        (0.52, -0.82), (0.32, -0.88), (0.15, -0.94), (0.09, -1.06), (0.00, -1.10)]),     # the rump, the tail
    wolf=dict(seed=7.0, pile=0.032, body=0.33, head=0.62, tail=-0.62, ears=True, half=[
        (0.00, 1.02), (0.04, 1.00), (0.07, 0.92), (0.10, 0.84), (0.15, 0.82),             # the muzzle
        (0.19, 0.88), (0.22, 0.95), (0.25, 0.86), (0.23, 0.74),                           # the ear
        (0.26, 0.64), (0.34, 0.56), (0.52, 0.62), (0.68, 0.70), (0.74, 0.66),             # the foreleg
        (0.70, 0.58), (0.48, 0.44), (0.36, 0.32), (0.34, 0.05), (0.35, -0.22),
        (0.48, -0.36), (0.66, -0.52), (0.74, -0.62), (0.69, -0.67), (0.54, -0.60),        # the hind leg
        (0.34, -0.56), (0.18, -0.62), (0.13, -0.78), (0.14, -0.98), (0.10, -1.18),        # the brush
        (0.04, -1.28), (0.00, -1.30)]),
    fox=dict(seed=11.0, pile=0.028, body=0.20, head=0.42, tail=-0.42, ears=True, half=[
        (0.00, 0.74), (0.03, 0.72), (0.05, 0.64), (0.07, 0.58), (0.11, 0.57),
        (0.14, 0.64), (0.17, 0.71), (0.18, 0.62), (0.16, 0.52),
        (0.18, 0.44), (0.23, 0.38), (0.34, 0.44), (0.44, 0.50), (0.48, 0.46),
        (0.44, 0.40), (0.31, 0.30), (0.22, 0.22), (0.21, 0.02), (0.22, -0.16),
        (0.31, -0.26), (0.43, -0.38), (0.48, -0.46), (0.44, -0.50), (0.33, -0.43),
        (0.21, -0.40), (0.12, -0.44), (0.12, -0.60), (0.14, -0.80), (0.11, -0.98),
        (0.05, -1.07), (0.00, -1.09)]),
)


def smooth_loop(pts, n=4):
    """Catmull-Rom through a closed loop of points, n points between each two."""
    out = []
    m = len(pts)
    for i in range(m):
        p0, p1, p2, p3 = pts[i - 1], pts[i], pts[(i + 1) % m], pts[(i + 2) % m]
        for k in range(n):
            t = k / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2
                                    + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in range(2)))
    return out


def silhouette(kind):
    """The whole outline, counter-clockwise, smoothed."""
    half = KINDS[kind]["half"]
    right = half                                    # head (top) round the right side down to the tail
    left = [(-x, y) for x, y in reversed(half[1:-1])]
    loop = list(reversed(right)) + list(reversed(left))   # tail -> right side -> head -> left side
    return smooth_loop(loop, 4)


def inside(poly, x, y):
    c = False
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            c = not c
    return c


def edge_dist(poly, x, y):
    best = 1e9
    n = len(poly)
    for i in range(n):
        x0, y0 = poly[i]
        x1, y1 = poly[(i + 1) % n]
        dx, dy = x1 - x0, y1 - y0
        t = max(0.0, min(1.0, ((x - x0) * dx + (y - y0) * dy) / max(dx * dx + dy * dy, 1e-12)))
        best = min(best, math.hypot(x - x0 - dx * t, y - y0 - dy * t))
    return best


def sheet(poly, h, seed):
    """Fill the outline with even triangles: the outline itself, and points on a jittered grid inside it.
    Returns the points (2d), the triangles, and for each point its distance in from the edge."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    rnd = random.Random(seed)
    pts = [Vector(p) for p in poly]
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    y = min(ys) + h * 0.5
    row = 0
    while y < max(ys):
        x = min(xs) + h * (0.5 + 0.5 * (row % 2))
        while x < max(xs):
            px, py = x + rnd.uniform(-0.2, 0.2) * h, y + rnd.uniform(-0.2, 0.2) * h
            if inside(poly, px, py) and edge_dist(poly, px, py) > h * 0.45:
                pts.append(Vector((px, py)))
            x += h
        y += h * 0.87
        row += 1
    n = len(poly)
    out = delaunay_2d_cdt(pts, [], [list(range(n))], 1, 1e-6)
    verts, faces = out[0], out[2]
    dist = [0.0 if any(o < n for o in orig) else edge_dist(poly, v.x, v.y) for v, orig in zip(verts, out[3])]
    return [(v.x, v.y) for v in verts], [tuple(f) for f in faces], dist


def hair(kind, x, y, d):
    """The colour of the hair at (x, y), d metres in from the edge of the skin."""
    k = KINDS[kind]
    sd = k["seed"]
    streak = wave(x * 6.0, y * 0.8, 10.0, sd)                     # streaks running with the hair
    fleck = wave(x, y, 75.0, sd + 2.0)
    bw = k["body"]
    leg = max(0.0, min(1.0, (abs(x) - bw) / 0.10)) * (1.0 if k["tail"] < y < k["head"] else 0.0)
    head = max(0.0, min(1.0, (y - k["head"]) / 0.08))
    tail = max(0.0, min(1.0, (k["tail"] - y) / 0.06))
    spine = math.exp(-(x / (0.07 * bw / 0.46)) ** 2) * (1.0 - head) * (1.0 - tail)
    edge = max(0.0, min(1.0, 1.0 - d / (0.13 * bw / 0.46)))      # the belly comes round to the edge
    flank = min(1.0, abs(x) / bw)
    if kind == "hide":
        c = mix((0.25, 0.16, 0.09), (0.44, 0.30, 0.17), flank * 1.1)
        c = mix(c, (0.36, 0.25, 0.15), leg)
        c = mix(c, (0.70, 0.60, 0.46), edge * (0.6 + 0.4 * (1.0 - leg)))
        c = mix(c, (0.14, 0.09, 0.05), spine * 0.8)
        c = mix(c, (0.80, 0.76, 0.68), tail * min(1.0, (k["tail"] - y) / 0.1))   # the white under the tail
    elif kind == "wolf":
        c = mix((0.17, 0.16, 0.15), (0.42, 0.40, 0.37), flank * 1.2)
        c = mix(c, (0.56, 0.48, 0.38), max(leg, max(0.0, flank - 0.7) * 2.0))    # buff on the sides and legs
        c = mix(c, (0.74, 0.72, 0.67), edge * 0.9)
        c = mix(c, mix((0.42, 0.40, 0.37), (0.78, 0.76, 0.72), abs(x) / 0.2), head)
        if head > 0.0:
            c = mix(c, (0.15, 0.14, 0.13), head * math.exp(-(x / 0.04) ** 2) * 0.7)
            if abs(x) > 0.17 and y > 0.80:
                c = mix(c, (0.22, 0.19, 0.16), 0.8)                                 # the ears
        c = mix(c, mix((0.38, 0.36, 0.33), (0.08, 0.08, 0.08), (k["tail"] - 0.45 - y) / 0.2), tail)
        c = mix(c, (0.11, 0.10, 0.10), spine * 0.7)
        c = scale(c, 0.80 + 0.40 * fleck)                            # grizzled: dark and pale tips mixed
    else:  # fox
        c = mix((0.50, 0.21, 0.07), (0.72, 0.34, 0.12), flank * 1.2)
        c = mix(c, (0.90, 0.87, 0.82), edge * 0.85 * (1.0 - leg))
        c = mix(c, mix((0.62, 0.28, 0.10), (0.07, 0.05, 0.04), (abs(x) - bw - 0.08) / 0.10), leg)  # black stockings
        if head > 0.0:
            c = mix(c, mix((0.70, 0.33, 0.12), (0.90, 0.87, 0.82), (abs(x) - 0.06) / 0.05), head)
            if abs(x) > 0.11 and y > 0.56:
                c = mix(c, (0.09, 0.06, 0.04), 0.85)                                # the ears
        brush = mix((0.62, 0.29, 0.10), (0.24, 0.14, 0.09), edge)
        brush = mix(brush, (0.92, 0.90, 0.86), (k["tail"] - 0.55 - y) / 0.05)       # the white tip
        c = mix(c, brush, tail)
        c = mix(c, (0.38, 0.15, 0.05), spine * 0.5)
    return scale(c, 0.84 + 0.30 * streak)


def pelt(kind):
    """A skin with its hair on, lying flat. The hair stands in clumps and lies down toward the edge, the tail
    stands thicker, and at the very edge the tips of the hair come down over the cut skin."""
    k = KINDS[kind]
    poly = silhouette(kind)
    pts, tris, dist = sheet(poly, 0.035, int(k["seed"] * 10))
    b = Build()
    for (x, y), d in zip(pts, dist):
        tail = max(0.0, min(1.0, (k["tail"] - y) / 0.08))
        pile = k["pile"] * (1.0 + 0.8 * tail)
        clump = wave(x * 1.4, y, 30.0, k["seed"] + 5.0)
        lie = min(1.0, d / 0.07) ** 0.6
        z = 0.003 + pile * (0.55 + 0.6 * clump) * lie
        b.v.append((x, y, z))
        b.c.append(hair(kind, x, y, d))
    b.f.extend(tris)
    return b.obj("fur_" + kind, smooth=70.0)


# ====================================================================== the frame
def branch(b, p0, p1, r0, r1, seed, segs=9, n=14, end_cut=(True, True), bend=0.02):
    """A pole in its bark from p0 to p1, a little crooked and knobbly, its cut ends pale."""
    from mathutils import Vector
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0)
    ln = d.length
    d.normalize()
    side = d.cross(Vector((0.0, 0.0, 1.0)))
    if side.length < 0.1:
        side = d.cross(Vector((1.0, 0.0, 0.0)))
    side.normalize()
    up = side.cross(d).normalized()
    rows, cols = [], []
    for i in range(n + 1):
        t = i / n
        c = p0 + d * (ln * t) + side * (bend * math.sin(t * math.pi + seed) * ln * 0.5) \
            + up * (bend * 0.6 * math.sin(t * 2.3 * math.pi + seed * 1.7) * ln * 0.5)
        r = r0 + (r1 - r0) * t
        knot = math.exp(-((t - (0.35 + 0.3 * math.sin(seed))) / 0.04) ** 2) * 0.25
        ring, cring = [], []
        for k in range(segs):
            a = k / segs * math.tau
            rr = r * (1.0 + 0.06 * math.sin(a * 3.0 + t * 9.0 + seed) + knot * max(0.0, math.cos(a - seed)))
            p = c + side * (math.cos(a) * rr) + up * (math.sin(a) * rr)
            ring.append(tuple(p))
            g = wave(a * 0.6, t * ln * 6.0, 3.0, seed)               # the bark: dark in its furrows
            bark = mix((0.22, 0.16, 0.11), (0.44, 0.34, 0.24), g)
            if wave(a, t * ln, 4.0, seed + 3.0) > 0.70:              # where the bark has come away
                bark = (0.62, 0.50, 0.34)
            if (i == 0 and end_cut[0]) or (i == n and end_cut[1]):
                bark = scale(bark, 0.85)
            cring.append(bark)
        rows.append(ring)
        cols.append(cring)
    # the cut ends: a pale disc of wood
    pale = (0.74, 0.62, 0.44)
    first = rows[0]
    last = rows[-1]
    cen0 = tuple(sum(q[j] for q in first) / segs for j in range(3))
    cen1 = tuple(sum(q[j] for q in last) / segs for j in range(3))
    b.rings([[cen0] * segs, first, *rows[1:-1], last, [cen1] * segs],
            [[pale] * segs, [pale] * segs, *cols[1:-1], [pale] * segs, [pale] * segs])


def cord(b, pts, r=0.006, segs=5, colour=(0.66, 0.56, 0.40)):
    """A thong of rawhide through the points."""
    from mathutils import Vector
    rows, cols = [], []
    pts = [Vector(p) for p in pts]
    for i, p in enumerate(pts):
        d = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
        side = d.cross(Vector((0.0, 0.0, 1.0)))
        if side.length < 0.1:
            side = d.cross(Vector((1.0, 0.0, 0.0)))
        side.normalize()
        up = side.cross(d).normalized()
        rows.append([tuple(p + side * (math.cos(k / segs * math.tau) * r) + up * (math.sin(k / segs * math.tau) * r))
                     for k in range(segs)])
        cols.append([scale(colour, 0.9 + 0.1 * (i % 2))] * segs)
    b.rings(rows, cols, caps=(True, True))


def lashing(b, at, axis_a, axis_b, rad, turns=5):
    """Thongs wound round where two poles cross: a few turns one way, a few the other."""
    from mathutils import Vector
    at = Vector(at)
    for ax, other in ((Vector(axis_a), Vector(axis_b)), (Vector(axis_b), Vector(axis_a))):
        ax.normalize()
        other.normalize()
        for k in range(turns):
            off = (k - (turns - 1) / 2) * 0.016
            c = at + other * off * 0.0 + ax * off
            n = ax.cross(Vector((0.0, 1.0, 0.0)))
            if n.length < 0.1:
                n = ax.cross(Vector((0.0, 0.0, 1.0)))
            n.normalize()
            m = ax.cross(n).normalized()
            ring = [c + n * (math.cos(j / 12 * math.tau) * rad) + m * (math.sin(j / 12 * math.tau) * rad) for j in range(13)]
            cord(b, [tuple(p) for p in ring], r=0.0055)


def hide_on_frame(b):
    """The deer's hide laced in the frame: the outline of the fur, stood up in the plane y = 0 (its neck up)
    and stretched out to the frame, its edge pulled into points where the thongs hold it. Front (+Y) the flesh
    side, scraped; behind, the hair."""
    sx, sz, cz = 0.90, 0.62, 1.13
    poly = silhouette("hide")
    n = len(poly)
    holds = list(range(0, n, 9))
    # the edge pulled out a little toward each hold
    pulled = []
    for i, (x, y) in enumerate(poly):
        pull = max(math.exp(-(min(abs(i - h), n - abs(i - h)) / 2.2) ** 2) for h in holds)
        ln = math.hypot(x, y) or 1.0
        pulled.append((x + x / ln * 0.035 * pull, y + y / ln * 0.035 * pull))
    pts, tris, dist = sheet(pulled, 0.04, 51)

    def place(x, y, side, d):
        belly = 0.022 * min(1.0, d / 0.25)                       # it bellies back a little, away from the bars
        if side > 0:
            return (x * sx, 0.005 - belly, cz + y * sz)
        hz = 0.004 + 0.012 * wave(x * 1.3, y, 26.0, 1.0) * min(1.0, d / 0.06)
        return (x * sx, -0.005 - belly - hz, cz + y * sz)

    def flesh(x, y, d):
        strokes = wave(x * 0.3 + y, y * 4.0, 20.0, 2.0)             # the scraper's strokes, across
        blot = wave(x, y, 5.0, 9.0)
        c = mix((0.64, 0.54, 0.40), (0.54, 0.42, 0.28), blot * 0.7 + 0.25 * strokes)
        if x < -0.10 and d > 0.06:                                   # the part not scraped yet: pinker, with
            c = mix(c, (0.66, 0.44, 0.36), 0.5 * wave(x, y, 9.0, 4.0))  # bits of membrane on it
        return mix(c, (0.52, 0.38, 0.24), 1.0 - d / 0.05)          # the edge, dried hard and dark

    for side in (1, -1):
        base = len(b.v)
        for (x, y), d in zip(pts, dist):
            b.v.append(place(x, y, side, d))
            b.c.append(flesh(x, y, d) if side > 0 else scale(hair("hide", x, y, d), 1.15))
        b.f.extend(tuple(base + i for i in (f if side > 0 else f[::-1])) for f in tris)
    # the cut edge, between the two sides
    front = [place(x, y, 1, 0.0) for x, y in pulled]
    back = [place(x, y, -1, 0.0) for x, y in pulled]
    b.rings([front, back], [[(0.48, 0.35, 0.22)] * n, [(0.40, 0.29, 0.18)] * n])
    # the thongs: from a slit by the edge to the nearer pole or bar, a turn round it
    for h in holds:
        x, y = pulled[h]
        ln = math.hypot(x, y)
        x, z = x * sx * (1.0 - 0.03 / ln), cz + y * sz * (1.0 - 0.03 / ln)
        to_pole = 0.95 - abs(x)
        to_bar = min(abs(1.88 - z), abs(z - 0.32))
        if to_pole < to_bar:
            s = math.copysign(1.0, x)
            tx, tz = 0.95 * s, z + (z - cz) * 0.15
            tgt = [(tx - s * 0.06, 0.02, tz), (tx - s * 0.02, 0.058, tz), (tx + s * 0.05, 0.03, tz),
                   (tx + s * 0.05, -0.03, tz), (tx - s * 0.02, -0.058, tz), (tx - s * 0.06, -0.01, tz)]
        else:
            bz = 1.88 if z > cz else 0.32
            u = 1.0 if bz > cz else -1.0
            tx = x * 1.04
            tgt = [(tx, 0.09, bz - u * 0.035), (tx, 0.113, bz + u * 0.005), (tx, 0.08, bz + u * 0.04),
                   (tx, 0.04, bz + u * 0.01), (tx, 0.05, bz - u * 0.03)]
        cord(b, [(x, 0.0, z)] + tgt, r=0.0055)


def frame():
    b = Build()
    branch(b, (-0.95, 0.0, -0.10), (-0.93, 0.0, 2.06), 0.058, 0.046, 1.3, n=20)
    branch(b, (0.95, 0.0, -0.10), (0.96, 0.0, 2.04), 0.056, 0.045, 4.1, n=20)
    # the bars: lashed on the front of the poles (toward the fire)
    branch(b, (-1.08, 0.072, 1.88), (1.07, 0.072, 1.885), 0.038, 0.034, 2.2, n=16, bend=0.012)
    branch(b, (-1.06, 0.072, 0.32), (1.09, 0.072, 0.325), 0.040, 0.036, 5.6, n=16, bend=0.012)
    for x in (-0.94, 0.955):
        for z in (0.32, 1.88):
            lashing(b, (x, 0.036, z), (1.0, 0.0, 0.0), (0.0, 0.0, 1.0), 0.072)
    hide_on_frame(b)
    return b.obj("hide_frame", smooth=50.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name, make, views in (
            ("fur_hide", lambda: pelt("hide"), (("top", (0.0, -1.2, 3.4), (0.0, -0.05, 0.0)),
                                                 ("near", (0.9, -1.6, 0.7), (0.3, -0.4, 0.0)))),
            ("fur_wolf", lambda: pelt("wolf"), (("top", (0.0, -1.1, 3.2), (0.0, -0.1, 0.0)),
                                                 ("near", (0.7, 1.6, 0.6), (0.1, 0.5, 0.0)))),
            ("fur_fox", lambda: pelt("fox"), (("top", (0.0, -0.8, 2.3), (0.0, -0.1, 0.0)),)),
            ("hide_frame", frame, (("front", (0.6, 3.2, 1.4), (0.0, 0.0, 1.05)),
                                   ("back", (-0.8, -3.0, 1.3), (0.0, 0.0, 1.05))))):
        kit.clear()
        ob = make()
        if folder:
            shoot(folder, ob, name, views, size=(600, 450))
        export(ob, name)


if __name__ == "__main__":
    main()
