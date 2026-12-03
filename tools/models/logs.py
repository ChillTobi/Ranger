"""Build the stumps and fallen logs of the forest in Blender and export them (pip install bpy):

    python tools/models/logs.py

    models/stump_1.glb .. stump_4.glb   what is left of a felled tree: the trunk standing out of the ground on
                                        its roots, which spread and run down into the earth; the bark in long
                                        furrows; on top the cut, a little askew, the bark round its rim, the
                                        wood inside with its growth rings, the heart darker, cracks running out
                                        from it, greyed by the weather at the edge; on one side the strip of
                                        splintered wood where the tree broke as it fell
    models/log_1.glb .. log_4.glb       a fallen trunk 2.5, 3.5, 4.5 and 5.5 long: sagging a little and not
                                        quite straight, thinner toward its top end, the bark come off it in
                                        patches with the pale wood under it, the stubs of a few branches, one
                                        end sawn (its rings showing), the other broken off in splinters

Drawn with the game's bark picture (texgen.bark_atlas, its strip of weathered wood), their colours in their
vertices, multiplied in. The alpha of the colour says what is bark (up to 0.008) and what bare wood (0.02): the game
lightens the bare wood (vegetation.make_stump, make_log), and the trunk shader darkens only the bark where it
is in the ground. The stump is 1 across (radius) and 1 high, its foot in the ground at the origin; the game
scales it to the size it wants. A log lies along X round the origin, 0.28 its radius at the foot."""
import math
import os
import random
import sys

import bpy
import bmesh  # noqa: E402  (after bpy)
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import mix, scale  # noqa: E402


def bark_u(u):
    """texgen.bark_u("dead", u): the strip of weathered wood in the bark picture."""
    return (3 + 0.03 + 0.94 * u) * 0.25


BARK = (0.82, 0.78, 0.72, 0.004)
# (the trunk shader darkens bark whose alpha is 0, as where a trunk stands in the ground, and less and less
# up to 0.006: so the stump's bark goes from 0 at its foot to GROUND, and a log's is half in between)
GROUND = 0.008
WOOD = (0.86, 0.80, 0.70)           # (the game lightens it further)
HEART = (0.62, 0.48, 0.34)


class Wood:
    def __init__(self):
        self.v, self.uv, self.c, self.f = [], [], [], []

    def grid(self, rows, uvs, cols, closed=False):
        base = len(self.v)
        m = len(rows[0])
        for r, u, c in zip(rows, uvs, cols):
            self.v.extend(tuple(p) for p in r)
            self.uv.extend(u)
            self.c.extend(c)
        n = m if closed else m - 1
        for i in range(len(rows) - 1):
            for k in range(n):
                a, b = base + i * m + k, base + i * m + (k + 1) % m
                self.f.append((a, b, b + m, a + m))
        return base

    def fan(self, centre, ring, uv_c, uvs, col_c, cols):
        """A disc from a centre point to a ring (closed)."""
        base = len(self.v)
        self.v.append(tuple(centre))
        self.uv.append(uv_c)
        self.c.append(col_c)
        for p, u, c in zip(ring, uvs, cols):
            self.v.append(tuple(p))
            self.uv.append(u)
            self.c.append(c)
        m = len(ring)
        for k in range(m):
            self.f.append((base, base + 1 + k, base + 1 + (k + 1) % m))

    def obj(self, name, smooth=50.0):
        me = bpy.data.meshes.new(name)
        me.from_pydata(self.v, [], self.f)
        me.update()
        uv = me.uv_layers.new(name="UVMap")
        for poly in me.polygons:
            for li in poly.loop_indices:
                uv.data[li].uv = self.uv[me.loops[li].vertex_index]
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = col
        for i, c in enumerate(self.c):
            col.data[i].color = tuple(min(x, 1.0) for x in c[:3]) + (c[3],)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        bpy.ops.object.shade_smooth()
        bpy.ops.object.shade_auto_smooth(angle=math.radians(smooth))
        return ob


def ring_colour(r, a, rings, seed, edge=1.0):
    """The cut wood at radius r (0 heart .. 1 rim) and angle a: growth rings, the darker heart, cracks out
    from the middle, grey toward the rim where the weather gets at it."""
    wob = 0.04 * noise.noise(Vector((math.cos(a) * 2.0, math.sin(a) * 2.0, seed)))
    t = 0.5 + 0.5 * math.sin((r + wob) * rings * math.tau)
    c = scale(WOOD, 0.86 + 0.14 * t)
    c = mix(c, HEART, max(0.0, 0.45 - r) * 1.4)
    crack = noise.noise(Vector((math.cos(a) * 3.0, math.sin(a) * 3.0, seed + 5.0)))
    if crack > 0.38 and r > 0.12:
        c = scale(c, 0.55)
    c = mix(c, (0.62, 0.60, 0.56), max(0.0, r - 0.7) * 1.6 * edge)
    return c + (0.02,)


# ====================================================================== the stump
def stump(seed):
    rnd = random.Random(seed)
    w = Wood()
    segs = 24
    roots = [(rnd.random() * math.tau, rnd.uniform(0.6, 1.0)) for _ in range(rnd.randint(4, 6))]
    off = rnd.uniform(0, 50)
    tilt = (rnd.gauss(0, 0.05), rnd.gauss(0, 0.05))

    def top_z(x, y):
        return 1.0 + tilt[0] * x + tilt[1] * y

    def radius(z, a):
        r = 1.0
        low = max(0.0, (0.35 - z) / 0.65)                               # the foot flares out
        r += 0.18 * low
        for ra, k in roots:
            d = math.atan2(math.sin(a - ra), math.cos(a - ra))
            r += k * 0.75 * low ** 1.3 * math.exp(-(d / 0.30) ** 2)
        furrow = abs(math.sin(a * 7.0 + 0.8 * noise.noise(Vector((a, z * 2.0, off)))))
        return r * (1.0 - 0.035 * furrow)

    zs = [-0.35, -0.15, 0.0, 0.1, 0.22, 0.36, 0.52, 0.68, 0.84, 1.0]
    rows, uvs, cols = [], [], []
    for z in zs:
        row, uv, col = [], [], []
        for k in range(segs + 1):
            a = k / segs * math.tau
            r = radius(z, a)
            x, y = math.cos(a) * r, math.sin(a) * r
            zz = top_z(x, y) if z >= 1.0 else z
            row.append((x, y, zz))
            u = 1.0 - abs(2.0 * k / segs - 1.0)
            uv.append((bark_u(u), zz * 0.9))
            col.append(scale(BARK[:3], 0.9 + 0.15 * noise.noise(Vector((x * 3, y * 3, zz * 3 + off))))
                       + (GROUND * min(1.0, max(0.0, zz / 0.35)),))
        rows.append(row)
        uvs.append(uv)
        cols.append(col)
    w.grid(rows, uvs, cols)
    # the bark's edge round the cut: a step in to where the wood begins
    rim = []
    for k in range(segs + 1):
        a = k / segs * math.tau
        r = radius(1.0, a) * 0.92
        x, y = math.cos(a) * r, math.sin(a) * r
        rim.append((x, y, top_z(x, y) - 0.012))
    w.grid([rows[-1], rim], [uvs[-1], [(bark_u(0.5), 0.9)] * (segs + 1)],
           [cols[-1], [scale(BARK[:3], 0.7) + (GROUND,)] * (segs + 1)])
    # the cut: rings of wood in to the heart, the splintered strip across one side of it
    hinge = rnd.random() * math.tau
    hx, hy = math.cos(hinge), math.sin(hinge)
    rings = rnd.uniform(9.0, 14.0)
    frows, fuvs, fcols = [], [], []
    for j, rr in enumerate((0.92, 0.80, 0.66, 0.52, 0.38, 0.24, 0.12)):
        row, uv, col = [], [], []
        for k in range(segs + 1):
            a = k / segs * math.tau
            r = radius(1.0, a) * rr if j == 0 else rr
            x, y = math.cos(a) * r, math.sin(a) * r
            d = x * hx + y * hy - 0.55                                   # the strip lies across, off the middle
            splinter = max(0.0, 1.0 - abs(d) / 0.16) * (0.04 + 0.05 * (0.5 + 0.5 * noise.noise(Vector((x * 9, y * 9, off)))))
            z = top_z(x, y) - (0.012 if j == 0 else 0.0) + splinter
            row.append((x, y, z))
            uv.append((bark_u(0.5 + 0.08 * x), 0.5 + 0.08 * y))
            c = ring_colour(rr / 0.92, a, rings, off)
            if splinter > 0.03:
                c = scale(c[:3], 1.08) + (0.02,)
            col.append(c)
        frows.append(row)
        fuvs.append(uv)
        fcols.append(col)
    w.grid([rim] + frows, [[(bark_u(0.5), 0.9)] * (segs + 1)] + fuvs,
           [[ring_colour(1.0, 0.0, rings, off)] * (segs + 1)] + fcols)
    c = (0.0, 0.0, top_z(0.0, 0.0) - 0.005)
    w.fan(c, frows[-1][:-1], (bark_u(0.5), 0.5), fuvs[-1][:-1], scale(HEART, 0.8) + (0.02,), fcols[-1][:-1])
    return w.obj("stump")


# ====================================================================== the log
def log(seed, length):
    rnd = random.Random(seed)
    w = Wood()
    R = 0.28
    segs = 16
    off = rnd.uniform(0, 50)
    n = max(8, int(length / 0.16))
    sag = rnd.uniform(0.03, 0.07)
    bend = rnd.gauss(0.0, 0.10)
    xs = [-length * 0.5 + length * i / n for i in range(n + 1)]

    def axis(x):
        t = x / length
        return Vector((x, bend * (1.0 - 4.0 * t * t) * length * 0.15, -sag * (1.0 - 4.0 * t * t)))

    def rad(x):
        return R * (1.0 - 0.16 * (x / length + 0.5))

    rows, uvs, cols = [], [], []
    for i, x in enumerate(xs):
        row, uv, col = [], [], []
        c0 = axis(x)
        r0 = rad(x)
        for k in range(segs + 1):
            a = k / segs * math.tau
            p = Vector((x, math.cos(a), math.sin(a)))
            bare = noise.noise(Vector((x * 0.9, math.cos(a) * 1.4, math.sin(a) * 1.4 + off)))
            peeled = bare > 0.22 and not (0 < i < 2 or i > n - 2)
            furrow = abs(math.sin(a * 6.0 + 0.6 * noise.noise(Vector((x * 2.0, a, off)))))
            r = r0 * (1.0 - 0.03 * furrow) * (0.965 if peeled else 1.0)
            row.append(tuple(c0 + Vector((0.0, math.cos(a) * r, math.sin(a) * r))))
            u = 1.0 - abs(2.0 * k / segs - 1.0)
            uv.append((bark_u(u), (x + length * 0.5) / 2.5))
            if peeled:
                col.append(scale(WOOD, 0.92 + 0.1 * noise.noise(p * 4.0)) + (0.02,))
            else:
                col.append(scale(BARK[:3], 0.88 + 0.16 * noise.noise(p * 3.0 + Vector((off, 0, 0)))) + (GROUND * 0.5,))
        rows.append(row)
        uvs.append(uv)
        cols.append(col)
    w.grid(rows, uvs, cols)
    # the foot (-X): sawn, its rings showing
    rings = rnd.uniform(9.0, 13.0)
    end = rows[0][:-1]
    c = axis(xs[0])
    frows = []
    for j, rr in enumerate((0.93, 0.6, 0.3)):
        frows.append([tuple(c + Vector((0.004, math.cos(k / segs * math.tau) * rad(xs[0]) * rr,
                                        math.sin(k / segs * math.tau) * rad(xs[0]) * rr))) for k in range(segs)])
    ring_cols = [[ring_colour(rr, k / segs * math.tau, rings, off) for k in range(segs)] for rr in (1.0, 0.93, 0.6, 0.3)]
    fuv = [[(bark_u(0.5 + 0.15 * p[1]), 0.5 + 0.15 * p[2]) for p in r] for r in [end] + frows]
    w.grid([end] + frows, fuv, ring_cols, closed=True)
    w.fan(c + Vector((0.006, 0.0, 0.0)), frows[-1][::-1], (bark_u(0.5), 0.5), fuv[-1][::-1],
          scale(HEART, 0.8) + (0.02,), ring_cols[-1][::-1])
    # the top (+X): broken off, in splinters of differing length
    end = rows[-1][:-1]
    c = axis(xs[-1])
    tips = []
    for k, p in enumerate(end):
        q = Vector(p)
        out = rnd.uniform(0.02, 0.22) * (1.0 if k % 2 else 0.5)
        tips.append(tuple(q + Vector((out, 0.0, 0.0)) - (q - c) * 0.25))
    tcol = [scale(WOOD, rnd.uniform(0.85, 1.05)) + (0.02,) for _ in end]
    w.grid([end, tips], [uvs[-1][:-1], [(bark_u(0.5), 0.6)] * segs], [cols[-1][:-1], tcol], closed=True)
    w.fan(c + Vector((0.03, 0.0, 0.0)), tips, (bark_u(0.5), 0.5), [(bark_u(0.5), 0.55)] * segs,
          scale(WOOD, 0.7) + (0.02,), tcol)
    # stubs of branches
    for _ in range(rnd.randint(1, 3)):
        x = rnd.uniform(-0.2, 0.4) * length
        a = rnd.uniform(0.2, math.pi - 0.2)
        d = Vector((rnd.uniform(0.2, 0.6), math.cos(a), math.sin(a))).normalized()
        base = axis(x) + Vector((0.0, math.cos(a), math.sin(a))) * rad(x) * 0.8
        rr = rad(x) * rnd.uniform(0.25, 0.38)
        ln = rnd.uniform(0.12, 0.35)
        side = d.orthogonal().normalized()
        up = d.cross(side).normalized()
        brows, buvs, bcols = [], [], []
        for j, t in enumerate((0.0, 0.6, 1.0)):
            cc = base + d * ln * t
            r = rr * (1.0 - 0.3 * t)
            ring = [tuple(cc + (side * math.cos(k / 8 * math.tau) + up * math.sin(k / 8 * math.tau)) * r
                          + d * (0.03 * rnd.random() if j == 2 else 0.0)) for k in range(9)]
            brows.append(ring)
            buvs.append([(bark_u(1.0 - abs(2.0 * k / 8 - 1.0)), t * ln / 2.5) for k in range(9)])
            bcols.append([BARK] * 9 if j < 2 else [scale(WOOD, 0.8) + (0.02,)] * 9)
        w.grid(brows, buvs, bcols)
        w.fan(base + d * (ln + 0.01), brows[-1][:-1], (bark_u(0.5), 0.5), buvs[-1][:-1],
              scale(WOOD, 0.75) + (0.02,), bcols[-1][:-1])
    return w.obj("log", smooth=55.0)


def main():
    for i, seed in enumerate((3, 9, 17, 26)):
        kit.clear()
        ob = stump(seed)
        _export(ob, "stump_%d" % (i + 1))
    for i, (seed, length) in enumerate(((5, 2.5), (12, 3.5), (21, 4.5), (30, 5.5))):
        kit.clear()
        ob = log(seed, length)
        _export(ob, "log_%d" % (i + 1))


def _export(ob, name):
    # (the seam vertices of each tube welded: the texture coordinates stay with the corners of the faces)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bm.to_mesh(ob.data)
    bm.free()
    from previews import export
    export(ob, name)


if __name__ == "__main__":
    main()
