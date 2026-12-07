"""Build the ferns and bushes of the forest floor in Blender and export them (pip install bpy):

    python tools/models/undergrowth.py

    models/fern_1.glb .. fern_4.glb   a fern: fronds springing from one crown, rising steeply and arching
                                      over, their tips hanging; each frond folded a little along its midrib
                                      (a shallow V) and turned a little about itself, the old ones lower
                                      and darker, the young ones standing up; one or two fiddleheads, the
                                      tips of new fronds still rolled up
    models/bush_1.glb .. bush_3.glb   a bush: a low dome of leaf sprays, each spray a card bent along its
                                      middle, laid round the dome facing out, the inner ones darker, a few
                                      sprays sticking out past the rest so that its outline is ragged

They are drawn with the game's leaf textures (texgen.leaf_atlas): each piece carries texture coordinates
into the atlas cell of the fern or the bush, and its colour (that the texture is multiplied by) in its
vertices, the alpha of that colour how much the wind moves it. Size 1, standing on the ground at the
origin; the game scales them (vegetation.make_fern, make_bush) and gives the leaves their normals."""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402

# the cells of texgen.leaf_atlas, as texgen.atlas_rect gives them: (u0, v0, u1, v1)
FERN = (0.504, 0.004, 0.996, 0.496)        # the frond's stem along v, from its foot (v0) to its tip (v1)
BUSH = (0.004, 0.004, 0.496, 0.496)


class Leaves:
    """Pieces with texture coordinates and a colour per vertex."""

    def __init__(self):
        self.v, self.uv, self.c, self.f = [], [], [], []

    def grid(self, rows, uvs, cols):
        """A strip of quads between rows of points (each row the same length)."""
        base = len(self.v)
        m = len(rows[0])
        for r, u, c in zip(rows, uvs, cols):
            self.v.extend(tuple(p) for p in r)
            self.uv.extend(u)
            self.c.extend(c)
        for i in range(len(rows) - 1):
            for k in range(m - 1):
                a = base + i * m + k
                self.f.append((a, a + 1, a + m + 1, a + m))

    def obj(self, name):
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
            col.data[i].color = c
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob


def lerp(a, b, t):
    return a + (b - a) * t


# ====================================================================== the fern
def frond(L, rnd, a, length, rise, droop, tone, wind, young=False):
    """One frond: a ribbon along a curve that rises from the crown, arches and hangs its tip; folded along
    its midrib, a little twisted."""
    u0, v0, u1, v1 = FERN
    d = Vector((math.cos(a), math.sin(a), 0.0))
    side = Vector((-math.sin(a), math.cos(a), 0.0))
    width = length * 0.50
    fold = rnd.uniform(0.10, 0.20)
    twist = rnd.uniform(-0.35, 0.35)
    n = 5
    rows, uvs, cols = [], [], []
    for i in range(n):
        t = i / (n - 1)
        # the curve: out along d, up and over, the tip coming down again
        out = length * (0.10 + 0.90 * t)
        up = length * (rise * math.sin(math.pi * 0.5 * min(1.0, t * 1.6)) - droop * t ** 2.2)
        c = d * out * (0.25 + 0.75 * t ** 0.8) + Vector((0.0, 0.0, 0.03 + up))
        tan = d * 1.0 + Vector((0.0, 0.0, rise * (1.0 - t) * 2.0 - droop * t * 2.0))
        tan.normalize()
        sd = Matrix.Rotation(twist * t, 3, tan) @ side
        nrm = tan.cross(sd).normalized()
        if nrm.z < 0.0:
            nrm = -nrm
        w = width * (0.55 + 0.45 * math.sin(math.pi * (0.2 + 0.6 * t)))
        # three across: the left edge, the midrib a little raised, the right edge
        row = [c - sd * w * 0.5 - nrm * w * fold, c + nrm * w * fold * 0.4, c + sd * w * 0.5 - nrm * w * fold]
        v = lerp(v0, v1, t)
        rows.append(row)
        uvs.append([(u0, v), ((u0 + u1) * 0.5, v), (u1, v)])
        k = tone * (0.74 + 0.34 * t) * (1.08 if young else 1.0)
        cols.append([(k, k * 1.02, k * 0.95, wind[0] + (wind[1] - wind[0]) * t)] * 3)
    L.grid(rows, uvs, cols)


def fiddlehead(L, rnd, a, height, tone):
    """The tip of a new frond still rolled up: a short stem rising, rolled in over itself at the top,
    drawn with the small top end of the frond picture."""
    u0, v0, u1, v1 = FERN
    d = Vector((math.cos(a), math.sin(a), 0.0))
    side = Vector((-math.sin(a), math.cos(a), 0.0))
    w = height * 0.16
    n = 7
    rows, uvs, cols = [], [], []
    base = d * 0.03
    for i in range(n):
        t = i / (n - 1)
        if t < 0.45:
            s = t / 0.45
            c = base + d * height * 0.10 * s + Vector((0.0, 0.0, height * 0.80 * s))
        else:
            s = (t - 0.45) / 0.55
            ang = s * math.pi * 1.5                     # rolled in on itself
            r = height * 0.16 * (1.0 - 0.55 * s)
            c = base + d * (height * 0.10 + r * math.sin(ang)) + Vector((0.0, 0.0, height * 0.80 + r * (1.0 - math.cos(ang)) * 0.9))
        rows.append([c - side * w * 0.5, c + side * w * 0.5])
        v = lerp(v1 - (v1 - v0) * 0.22, v1, t)
        uvs.append([(lerp(u0, u1, 0.30), v), (lerp(u0, u1, 0.70), v)])
        k = tone * 1.05
        cols.append([(k * 0.95, k * 1.05, k * 0.80, 0.25 * t)] * 2)
    L.grid(rows, uvs, cols)


def fern(seed):
    rnd = random.Random(seed)
    L = Leaves()
    n = rnd.randint(7, 9)
    phase = rnd.random() * math.tau
    for i in range(n):
        a = phase + i / n * math.tau + rnd.gauss(0.0, 0.18)
        old = rnd.random() < 0.35                       # the old fronds lie lower and are darker
        length = rnd.uniform(0.60, 0.95) * (1.05 if old else 1.0)
        rise = rnd.uniform(0.40, 0.55) if old else rnd.uniform(0.58, 0.80)
        droop = rnd.uniform(0.40, 0.60) if old else rnd.uniform(0.22, 0.40)
        tone = rnd.uniform(0.74, 0.86) if old else rnd.uniform(0.88, 1.05)
        frond(L, rnd, a, length, rise, droop, tone, (0.08, 0.55))
    for k in range(rnd.randint(1, 2)):
        fiddlehead(L, rnd, phase + rnd.random() * math.tau, rnd.uniform(0.22, 0.32), rnd.uniform(0.9, 1.0))
    return L.obj("fern")


# ====================================================================== the bush
def spray(L, rnd, centre, normal, size, tone, wind):
    """A spray of leaves: a card bent along its middle, turned any way about its facing."""
    u0, v0, u1, v1 = BUSH
    nrm = normal.normalized()
    a = nrm.orthogonal().normalized()
    a = Matrix.Rotation(rnd.random() * math.tau, 3, nrm) @ a
    b = nrm.cross(a).normalized()
    s = size * 0.5
    bend = rnd.uniform(0.15, 0.32) * s
    rows, uvs, cols = [], [], []
    for j, y in enumerate((-1.0, 0.0, 1.0)):
        lift = bend if j == 1 else 0.0
        rows.append([centre + a * (x * s) + b * (y * s) + nrm * lift for x in (-1.0, 1.0)])
        v = lerp(v0, v1, (y + 1.0) * 0.5)
        uvs.append([(u0, v), (u1, v)])
        cols.append([tone + (wind,)] * 2)
    L.grid(rows, uvs, cols)


def bush(seed, spread=0.78, height=0.95):
    rnd = random.Random(seed)
    L = Leaves()
    # the dome is a little lopsided: two or three humps side by side
    humps = [Vector((rnd.gauss(0.0, 0.22), rnd.gauss(0.0, 0.22), 0.0)) for _ in range(rnd.randint(2, 3))]
    count = 34
    for i in range(count):
        # a point on (or a little inside) the dome, fewer low down
        z = rnd.random() ** 0.8
        ang = rnd.random() * math.tau
        r = math.sqrt(max(0.0, 1.0 - z * z)) * (0.55 + 0.45 * rnd.random() ** 0.5)
        h = humps[i % len(humps)]
        p = Vector((math.cos(ang) * r * spread, math.sin(ang) * r * spread, 0.12 + z * height * 0.85)) + h * 0.6
        out = Vector((p.x - h.x * 0.6, p.y - h.y * 0.6, (p.z - 0.25) * 1.3))
        if out.length < 1e-3:
            out = Vector((0.0, 0.0, 1.0))
        out.normalize()
        normal = (out + Vector((rnd.gauss(0.0, 0.45), rnd.gauss(0.0, 0.45), rnd.gauss(0.0, 0.45)))).normalized()
        depth = min(1.0, Vector((p.x / spread, p.y / spread, (p.z - 0.2) / height)).length)
        k = (0.55 + 0.52 * depth) * rnd.uniform(0.88, 1.10)
        size = rnd.uniform(0.50, 0.72)
        if rnd.random() < 0.12:                         # a spray sticking out past the rest
            p += out * rnd.uniform(0.12, 0.22)
            size *= 0.8
        spray(L, rnd, p, normal, size, (k, k * 1.02, k * 0.96), 0.12 + 0.30 * z)
    return L.obj("bush")


def main():
    from previews import export
    for i, seed in enumerate((11, 23, 37, 41)):
        kit.clear()
        export(fern(seed), "fern_%d" % (i + 1))
    for i, (seed, spread, height) in enumerate(((5, 0.78, 0.95), (17, 0.85, 1.05), (29, 0.72, 0.90))):
        kit.clear()
        export(bush(seed, spread, height), "bush_%d" % (i + 1))


if __name__ == "__main__":
    main()
