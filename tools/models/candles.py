"""Build candles in three sizes, each lit and unlit, in Blender and export them (pip install bpy):

    python tools/models/candles.py
    python tools/models/candles.py --preview DIR

    models/candle_small.glb       a stub of tallow, 5 cm high, burnt down in a little dish of fired clay
    models/candle_medium.glb      a candle of tallow, 12 cm high and 3 cm thick, a few old drips down its side
    models/candle_tall.glb        a slender taper of beeswax, 24 cm high, in an iron pricket stand with three feet
    models/candle_*_lit.glb       the same, burning: the top melted into a cup with a pool of clear wax, fresh
                                  drips running over the rim, the wick bent and glowing at its tip and the
                                  flame over it (white-yellow at the heart, orange at the edge, blue at the foot)

Unlit, the top is flat and a little rounded and the wick short and black. Each stands on the ground at the
origin (Z up); the tip of the wick is at WICK_TIP[name] (where the game can set a flame of its own and a
light). The colours are in the vertices (drawn with a plain white picture)."""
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
from powder import cord, join, obj_from_bm, paint, sphere, torus  # noqa: E402

TALLOW = (0.86, 0.79, 0.60)
BEESWAX = (0.82, 0.62, 0.26)
CLAY = (0.58, 0.33, 0.20)
IRON = (0.17, 0.16, 0.15)
WICK = (0.06, 0.05, 0.05)

# name: (height of the wax, radius, wax colour, what it stands in or on: base height under the wax)
SIZES = {"small": (0.045, 0.021, TALLOW, 0.012),
         "medium": (0.120, 0.015, TALLOW, 0.0),
         "tall": (0.240, 0.010, BEESWAX, 0.050)}
WICK_TIP = {}


def lathe(profile, segs, name, wobble=0.0, seed=0, close_bottom=True, close_top=True):
    """A body of revolution about Z from (z, r) pairs, bottom to top; `wobble` dents the surface a little."""
    off = Vector((seed * 3.7, seed * 1.3, seed * 2.9))
    bm = bmesh.new()
    rows = []
    for z, r in profile:
        row = []
        for k in range(segs):
            a = k / segs * math.tau
            p = Vector((math.cos(a), math.sin(a), z * 8.0))
            rr = r * (1.0 + wobble * noise.noise(p * 2.5 + off)) if r > 1e-5 else 0.0
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        rows.append(row)
    for a_, b_ in zip(rows[:-1], rows[1:]):
        for k in range(segs):
            k1 = (k + 1) % segs
            bm.faces.new((a_[k], a_[k1], b_[k1], b_[k]))
    if close_bottom:
        bm.faces.new(list(reversed(rows[0])))
    if close_top:
        bm.faces.new(rows[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name)


def body(h, r, z0, lit, seed):
    """The wax: a column a little thicker at the foot; lit, its top melted into a cup with a raised, ragged rim."""
    prof = [(z0, 0.0), (z0, r * 1.02)]
    n = 10
    for i in range(1, n + 1):
        t = i / n
        prof.append((z0 + h * t * (0.97 if not lit else 1.0), r * (1.02 - 0.04 * t)))
    if lit:
        top = z0 + h
        prof += [(top + 0.002, r * 0.93), (top + 0.0015, r * 0.80), (top - 0.004, r * 0.62),
                 (top - 0.006, r * 0.30), (top - 0.0065, 0.0)]
    else:
        top = z0 + h * 0.97
        prof += [(top + 0.002, r * 0.90), (top + 0.0028, r * 0.55), (top + 0.003, 0.0)]
    ob = lathe(prof, 24, "wax", wobble=0.03, seed=seed, close_bottom=False, close_top=False)
    if lit:                                         # the rim is not even: lower where the wax ran over
        rnd = random.Random(seed)
        lows = [rnd.uniform(0, math.tau) for _ in range(2)]
        for v in ob.data.vertices:
            if v.co.z > top - 0.001 and math.hypot(v.co.x, v.co.y) > r * 0.7:
                a = math.atan2(v.co.y, v.co.x)
                dip = max(max(0.0, math.cos(a - lo)) ** 6 for lo in lows)
                v.co.z -= 0.004 * dip + 0.0008 * noise.noise(v.co * 900.0)
    return ob, top


def drips(h, r, z0, top, lit, seed):
    """Runs of wax down the side, flat against it, narrowing as they go and ending in a round drop: old ones
    short and cold; on a lit candle fresh ones from the rim's low places."""
    rnd = random.Random(seed + 7)
    obs = []
    for k in range(2 if not lit else 4):
        a = rnd.uniform(0, math.tau)
        length = rnd.uniform(0.25, 0.6) * min(h, 0.08)
        start = top - rnd.uniform(0.0, 0.004 if lit else h * 0.35)
        end = max(z0 + 0.004, start - length)
        width = r * rnd.uniform(0.16, 0.24)
        bm = bmesh.new()
        rows, n, segs = [], 10, 8
        for i in range(n + 1):
            t = i / n
            z = start - (start - end) * t
            aa = a + 0.03 * math.sin(t * 5.0 + seed)
            wt = width * (1.0 - 0.45 * t) * (0.6 if i == 0 else 1.0)
            th = wt * 0.45                                    # thin out from the wall
            c, s_ = math.cos(aa), math.sin(aa)
            row = []
            for j in range(segs):
                u = j / segs * math.tau
                rad = r * 0.985 + th * max(0.0, math.cos(u)) - 0.002 * max(0.0, -math.cos(u))
                tang = wt * math.sin(u) / r                   # sideways along the wall, as an angle
                row.append(bm.verts.new((rad * math.cos(aa + tang), rad * math.sin(aa + tang), z)))
            rows.append(row)
        for a_, b_ in zip(rows[:-1], rows[1:]):
            for j in range(segs):
                bm.faces.new((a_[j], b_[j], b_[(j + 1) % segs], a_[(j + 1) % segs]))
        bm.faces.new(rows[0])
        bm.faces.new(list(reversed(rows[-1])))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        obs.append(obj_from_bm(bm, "drip"))
        dw = width * 0.75
        obs.append(sphere(dw, at=((r + dw * 0.15) * math.cos(a), (r + dw * 0.15) * math.sin(a), end + dw * 0.2),
                          sx=0.9, sy=0.9, sz=1.25, segs=10, rings=7))
    return obs


def wick(top, lit, seed):
    """The wick: a twist of cotton; burning it is longer and bends over, its tip a glowing coal."""
    rnd = random.Random(seed)
    if lit:
        base, length, lean = top - 0.006, 0.014, 0.35
    else:
        base, length, lean = top, 0.007, 0.12
    a = rnd.uniform(0, math.tau)
    pts = []
    for i in range(6):
        t = i / 5
        x = math.sin(lean * t * t * 2.0) * length * 0.5
        pts.append((x * math.cos(a), x * math.sin(a), base + length * t))
    bm = bmesh.new()
    rows = []
    for p in pts:
        row = [bm.verts.new((p[0] + 0.0009 * math.cos(k / 6 * math.tau), p[1] + 0.0009 * math.sin(k / 6 * math.tau),
                             p[2])) for k in range(6)]
        rows.append(row)
    for a_, b_ in zip(rows[:-1], rows[1:]):
        for k in range(6):
            bm.faces.new((a_[k], a_[(k + 1) % 6], b_[(k + 1) % 6], b_[k]))
    tip = bm.verts.new((pts[-1][0], pts[-1][1], pts[-1][2] + 0.0012))
    for k in range(6):
        bm.faces.new((rows[-1][k], rows[-1][(k + 1) % 6], tip))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = obj_from_bm(bm, "wick")
    tz = pts[-1][2]

    def colour(p, n):
        if lit and p.z > tz - 0.003:
            return (1.0, 0.45, 0.10)                 # the glowing tip
        return WICK
    paint(ob, colour)
    return ob, Vector((pts[-1][0], pts[-1][1], tz + 0.0012))


def flame(at, size, seed):
    """The flame: a drop, round at its foot and drawn out to a point, leaning a touch; colours by height."""
    rnd = random.Random(seed)
    hgt, w = 0.030 * size, 0.0062 * size
    z0 = at.z - 0.15 * hgt
    prof = [(z0, 0.0)]
    for i in range(1, 15):
        t = i / 14
        rr = w * (math.sin(math.pi * 0.5 * min(1.0, t / 0.28)) ** 0.7) * ((1.0 - t) / 0.72) ** 1.1 if t > 0.28 \
            else w * math.sin(math.pi * 0.5 * t / 0.28) ** 0.7
        prof.append((z0 + hgt * t, max(rr, 0.0)))
    prof[-1] = (z0 + hgt, 0.0)
    ob = lathe(prof, 14, "flame", close_bottom=False, close_top=False)
    lean = rnd.uniform(-0.08, 0.08)
    for v in ob.data.vertices:
        t = (v.co.z - z0) / hgt
        v.co.x += at.x + lean * hgt * t * t
        v.co.y += at.y

    def colour(p, n):
        t = (p.z - z0) / hgt
        if t < 0.12:
            return mix((0.20, 0.35, 1.0), (1.0, 0.80, 0.30), t / 0.12)            # blue at the foot
        if t < 0.55:
            return (1.0, 0.88, 0.42)                                                 # the bright heart
        return mix((1.0, 0.88, 0.42), (1.0, 0.42, 0.04), (t - 0.55) / 0.45)        # orange to the tip
    paint(ob, colour)
    return ob


def dish(r, seed):
    """A little dish of fired clay: a low bowl with a rolled rim and a lip to pour from."""
    R = r * 2.4
    prof = [(0.0, 0.0), (0.0, R * 0.62), (0.004, R * 0.85), (0.011, R), (0.014, R * 1.02), (0.015, R * 0.94),
            (0.009, R * 0.82), (0.0045, R * 0.6), (0.004, 0.0)]
    ob = lathe(prof, 28, "dish", wobble=0.02, seed=seed, close_bottom=False, close_top=False)
    for v in ob.data.vertices:                       # pull out a lip on one side
        a = math.atan2(v.co.y, v.co.x)
        if v.co.z > 0.008:
            k = max(0.0, math.cos(a)) ** 8
            v.co.x += 0.006 * k
            v.co.z -= 0.002 * k
    off = Vector((seed, 2.0 * seed, 0.0))
    paint(ob, lambda p, n: scale(CLAY, 0.85 + 0.25 * noise.noise(p * 140.0 + off)) if p.z > 0.0045 or n.z < 0.5
          else scale(CLAY, 0.6))                       # darker where tallow soaked in
    return ob


def pricket(r, h):
    """An iron pricket stand: a ring on three bent feet, a drip pan and a spike the candle is pressed on."""
    obs = []
    pan_z = h
    obs.append(lathe([(pan_z - 0.004, 0.0), (pan_z - 0.004, 0.030), (pan_z, 0.036), (pan_z + 0.006, 0.040),
                      (pan_z + 0.0065, 0.037), (pan_z + 0.001, 0.031), (pan_z, 0.0)], 24, "pan",
                     close_bottom=False, close_top=False))
    obs.append(lathe([(0.012, 0.004), (pan_z - 0.004, 0.0035), (pan_z - 0.002, 0.006)], 8, "stem"))
    obs.append(torus(0.010, 0.0035, (0.0, 0.0, pan_z * 0.55), (0.0, 0.0, 0.0), segs=16, ring=6))
    for k in range(3):
        a = k / 3 * math.tau + 0.3
        pts = []
        for i in range(7):
            t = i / 6
            d = 0.004 + 0.050 * t
            z = 0.014 * (1.0 - t) ** 1.5 + 0.002
            pts.append(((d * math.cos(a), d * math.sin(a), z)))
        obs.append(cord(pts, 0.0032, segs=6))
        obs.append(sphere(0.0045, at=(pts[-1][0], pts[-1][1], 0.0035), sz=0.6, segs=8, rings=5))
    obs.append(sphere(0.008, at=(0.0, 0.0, 0.012), sz=0.9, segs=12, rings=8))
    for ob in obs:
        paint(ob, lambda p, n: scale(IRON, 0.8 + 0.4 * noise.noise(p * 200.0)))
    return obs


def candle(name, lit):
    h, r, wax, base = SIZES[name]
    seed = {"small": 3, "medium": 5, "tall": 8}[name] + (11 if lit else 0)
    if lit:
        h *= 0.85                                    # it has burnt down a little
    parts = []
    if name == "small":
        parts.append(dish(r, seed))
    elif name == "tall":
        parts += pricket(r, base)
    z0 = base if name != "small" else 0.005
    w, top = body(h, r, z0, lit, seed)
    waxen = [w] + drips(h, r, z0, top, lit, seed)
    parts += waxen
    off = Vector((seed * 1.3, seed * 0.7, 0.0))
    pool = top - 0.0055
    for ob in waxen:
        def colour(p, n, r=r):
            c = scale(wax, 0.92 + 0.10 * noise.noise(p * 160.0 + off))
            if lit and p.z < top - 0.003 and math.hypot(p.x, p.y) < r * 0.75 and p.z > pool - 0.002:
                c = mix(c, (1.0, 0.90, 0.65), 0.45)           # the clear pool of molten wax
            if p.z < z0 + 0.004:
                c = scale(c, 0.85)
            return c
        paint(ob, colour)
    wk, tip = wick(top, lit, seed)
    parts.append(wk)
    if lit:
        parts.append(flame(tip, {"small": 0.85, "medium": 1.0, "tall": 1.05}[name], seed))
    WICK_TIP[name + ("_lit" if lit else "")] = tuple(round(c, 4) for c in tip)
    return join(parts, "candle_" + name + ("_lit" if lit else ""), angle=50.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name in ("small", "medium", "tall"):
        for lit in (False, True):
            kit.clear()
            ob = candle(name, lit)
            label = ob.name
            if folder:
                hh = SIZES[name][0] + SIZES[name][3]
                d = 0.10 + hh * 1.2
                shoot(folder, ob, label, (("side", (d * 0.8, -d, hh * 0.9), (0.0, 0.0, hh * 0.5)),),
                      size=(360, 420))
            export(ob, label)
    print("wick tips:", WICK_TIP)


if __name__ == "__main__":
    main()
