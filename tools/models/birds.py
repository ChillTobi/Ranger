"""Build the big birds in Blender and export them (pip install bpy):

    python tools/models/birds.py
    python tools/models/birds.py --preview DIR

For each of the raven, the pigeon and the peregrine falcon three files:

    models/<bird>_perched.glb   the bird standing: body, head and beak, tail, its wings folded on its flanks,
                                legs and feet
    models/<bird>_flying.glb    the bird in the air: body, head and tail, the feet drawn up under the tail
    models/<bird>_wing.glb      its right wing spread (the game mirrors it for the left and beats it about
                                its root, which is at the origin; the wing reaches out along +X)

The raven: black all over with a blue gloss, a heavy black beak, a wedge-shaped tail and broad wings whose
long primaries spread apart like fingers. The pigeon: blue-grey, the neck glossed green and purple, a pinkish
breast, two black bars across each wing, a white rump and a dark band at the end of the tail, red feet. The
peregrine: slate-blue above and barred darker, a black hood with a black stripe down the cheek, a white
throat, a cream breast finely barred below, yellow feet, cere and eye-ring; long pointed wings.

In the game's frame: +Y forward, Z up, the middle of the body at the origin; standing, the feet are
STAND[bird] below it. The colours are in the vertices."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402  (after bpy)
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import mix, scale  # noqa: E402
from powder import cord, join, obj_from_bm, paint, sphere  # noqa: E402

# the measures of each bird (metres): body half width, half length, half height; head radius; beak length;
# tail length and width; wing reach from the shoulder and its chord at the root; how high it stands
SIZES = dict(
    raven=dict(w=0.062, l=0.150, h=0.066, head=0.044, beak=0.062, tail=0.200, tail_w=0.090, span=0.560,
               chord=0.230, stand=0.150, shoulder=(0.050, 0.050, 0.030)),
    pigeon=dict(w=0.046, l=0.090, h=0.048, head=0.026, beak=0.018, tail=0.115, tail_w=0.060, span=0.300,
                chord=0.125, stand=0.085, shoulder=(0.036, 0.030, 0.022)),
    falcon=dict(w=0.056, l=0.110, h=0.060, head=0.034, beak=0.020, tail=0.160, tail_w=0.062, span=0.470,
                chord=0.165, stand=0.120, shoulder=(0.046, 0.040, 0.028)),
)
STAND = {k: v["stand"] for k, v in SIZES.items()}

RAVEN = (0.040, 0.040, 0.050)
RAVEN_GLOSS = (0.060, 0.070, 0.110)
PIGEON = (0.56, 0.58, 0.64)
PIGEON_WING = (0.63, 0.65, 0.71)
SLATE = (0.31, 0.35, 0.42)
CREAM = (0.90, 0.86, 0.78)
YELLOW = (0.92, 0.74, 0.18)


def n3(p, f, off=0.0):
    return noise.noise(p * f + Vector((off, off * 0.7, off * 1.3)))


# ====================================================================== the colours
def body_colour(bird, d):
    """colour(p, n) for the body, the head and the tail of a bird."""
    L, H = d["l"], d["h"]
    hy, hz = L * 1.05, H * 0.75                 # where the head is

    def raven(p, n):
        c = scale(RAVEN, 0.9 + 0.2 * n3(p, 80.0))
        if n.z > 0.2:
            c = mix(c, RAVEN_GLOSS, 0.6 * n.z)                    # the blue gloss on the back
        return c

    def pigeon(p, n):
        c = scale(PIGEON, 0.95 + 0.08 * n3(p, 120.0))
        head = (Vector((p.x, p.y - hy, p.z - hz))).length < d["head"] * 1.15
        if head:
            c = scale(PIGEON, 0.88)
        elif p.y > L * 0.55 and p.z > -H * 0.3:                    # the neck: green and purple
            c = mix((0.30, 0.52, 0.42), (0.50, 0.32, 0.55), 0.5 + 0.5 * math.sin(p.x * 160.0 + p.z * 90.0))
        elif p.y > 0.0 and p.z < H * 0.2 and n.y > -0.2:           # the breast, pinkish
            c = mix(c, (0.66, 0.56, 0.60), 0.6)
        if -L * 1.05 < p.y < -L * 0.55 and n.z > 0.3:              # the white rump
            c = (0.86, 0.86, 0.88)
        if p.y < -L - d["tail"] * 0.72:                            # the dark band at the end of the tail
            c = (0.12, 0.12, 0.14)
        return c

    def falcon(p, n):
        c = scale(SLATE, 0.92 + 0.12 * n3(p, 90.0))
        if n.z > 0.0 and math.sin(p.y * 260.0) > 0.55:             # bars across the back
            c = scale(c, 0.78)
        under = n.z < 0.15 and p.y > -L * 1.1
        if under:                                                  # cream below, barred, the throat white
            c = scale(CREAM, 0.96 + 0.05 * n3(p, 200.0))
            if p.y < L * 0.6 and math.sin(p.z * 520.0 + p.x * 40.0) > 0.6:
                c = (0.30, 0.27, 0.24)
        q = Vector((p.x, p.y - hy, p.z - hz))
        if q.length < d["head"] * 1.15:
            c = (0.95, 0.92, 0.86) if (q.z < -0.2 * d["head"] and abs(q.x) < 0.55 * d["head"]) else (0.10, 0.10, 0.12)
            if abs(q.x) > 0.55 * d["head"] and q.z < 0.1 * d["head"] and q.y > -0.2 * d["head"]:
                c = (0.08, 0.08, 0.10)                             # the moustache down the cheek
        if p.y < -L - d["tail"] * 0.2 and n.z > -0.5 and math.sin(p.y * 180.0) > 0.4:
            c = scale(c, 0.7)                                      # bars across the tail
        return c

    return dict(raven=raven, pigeon=pigeon, falcon=falcon)[bird]


def wing_colour(bird, d, le, te):
    span = d["span"]

    def at(p):
        s = max(0.0, min(1.0, p.x / span))
        a, b = le(s), te(s)
        v = max(0.0, min(1.0, (a - p.y) / max(a - b, 1e-4)))
        return s, v

    def raven(p, n):
        s, v = at(p)
        c = scale(RAVEN, 0.9 + 0.2 * n3(p, 70.0))
        if v < 0.45 and s < 0.6:
            c = mix(c, RAVEN_GLOSS, 0.55)                          # glossy coverts
        return c

    def pigeon(p, n):
        s, v = at(p)
        c = scale(PIGEON_WING, 0.95 + 0.06 * n3(p, 90.0))
        if s < 0.45 and (0.52 < v < 0.60 or 0.74 < v < 0.82):      # the two black bars
            c = (0.10, 0.10, 0.12)
        if s > 0.62 or (s > 0.45 and v > 0.7):                     # the primaries darker
            c = mix(c, (0.30, 0.31, 0.35), min(1.0, (s - 0.45) / 0.3))
        return c

    def falcon(p, n):
        s, v = at(p)
        c = scale(SLATE, 0.92 + 0.10 * n3(p, 90.0))
        if math.sin(v * 22.0 + s * 4.0) > 0.6:
            c = scale(c, 0.80)                                     # barred
        if s > 0.6:
            c = mix(c, (0.14, 0.15, 0.18), (s - 0.6) / 0.4)        # dark wingtips
        return c

    return dict(raven=raven, pigeon=pigeon, falcon=falcon)[bird]


# ====================================================================== the parts
def cone(p0, p1, r0, r1, segs=10):
    return kit.cone(p0, p1, r0, r1, segs)


def tail(bird, d):
    """The tail: a flat fan of feathers out behind, a little drooped; wedge-shaped (raven), square (pigeon)
    or narrow (falcon)."""
    L, T, W = d["l"], d["tail"], d["tail_w"]
    bm = bmesh.new()
    rows = []
    n, m = 8, 6
    for i in range(n + 1):
        t = i / n
        y = -L * 0.75 - T * t
        half = W * 0.5 * (0.45 + 0.55 * t) if bird != "falcon" else W * 0.5 * (0.55 + 0.25 * t)
        row = []
        for j in range(m + 1):
            u = -1.0 + 2.0 * j / m
            x = half * u
            yy = y
            if bird == "raven" and i == n:
                yy -= T * 0.22 * (1.0 - abs(u))                    # the wedge
            z = d["h"] * 0.10 - 0.18 * T * t - 0.006 * (1.0 - u * u)
            row.append(bm.verts.new((x, yy, z)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(m):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    ob = obj_from_bm(bm, "tail")
    sol = ob.modifiers.new("s", "SOLIDIFY")
    sol.thickness = 0.006
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=sol.name)
    return ob


def head_parts(bird, d):
    L, H, R = d["l"], d["h"], d["head"]
    hy, hz = L * 1.05, H * 0.75
    out = [sphere(R, at=(0.0, hy, hz), sx=0.95, sy=1.05, segs=20, rings=14),
           sphere(1.0, at=(0.0, L * 0.70, H * 0.38), sx=R * 1.05, sy=R * 1.35, sz=R * 1.25, segs=16, rings=10)]  # the neck
    by, bz = hy + R * 0.85, hz - R * 0.12
    if bird == "raven":
        beak = cone((0.0, by - 0.010, bz + 0.004), (0.0, by + d["beak"], bz - 0.010), R * 0.42, 0.002, 12)
        for v in beak.data.vertices:                    # heavy, its top curved down to the tip
            t = max(0.0, (v.co.y - by) / d["beak"])
            v.co.z -= 0.010 * t * t
            v.co.z *= 1.0
    else:
        beak = cone((0.0, by - 0.004, bz), (0.0, by + d["beak"], bz - 0.004), R * 0.30, 0.0015, 10)
        if bird == "falcon":                            # hooked
            for v in beak.data.vertices:
                t = max(0.0, (v.co.y - by) / d["beak"])
                v.co.z -= 0.010 * t ** 3
    out_beak = [beak]
    if bird == "pigeon":
        out_beak.append(sphere(R * 0.22, at=(0.0, by + 0.002, bz + R * 0.18), sx=1.1, sy=0.9, sz=0.6, segs=10, rings=6))  # cere
    if bird == "falcon":
        out_beak.append(sphere(R * 0.30, at=(0.0, by, bz + R * 0.08), sx=1.0, sy=0.6, sz=0.8, segs=10, rings=6))  # cere
    eyes = []
    for s in (-1.0, 1.0):
        ex, ey, ez = s * R * 0.72, hy + R * 0.48, hz + R * 0.20
        eyes.append(sphere(R * 0.17, at=(ex, ey, ez), segs=10, rings=8))
        if bird in ("falcon", "pigeon"):
            eyes.append(sphere(R * 0.24, at=(ex - s * 0.0015, ey - 0.001, ez), sx=0.6, segs=10, rings=8))   # the ring
    return out, out_beak, eyes


def folded_wing(bird, d, s):
    """A wing folded on the flank: long, flat, the primaries crossing over the tail."""
    L, H, W = d["l"], d["h"], d["w"]
    ob = sphere(1.0, at=(0.0, 0.0, 0.0), sx=0.018 + 0.2 * W * 0.4, sy=L * 0.95 + d["tail"] * 0.30, sz=H * 0.62,
                segs=18, rings=12)
    for v in ob.data.vertices:
        y = v.co.y
        v.co.z -= 0.30 * min(0.0, y) * -1.0 * 0.6                      # the back end lies on the tail, higher
        v.co.z += 0.18 * min(0.0, y)
        v.co.x = s * (W * 0.86 + v.co.x - 0.010 * (1.0 - abs(y) / (L * 1.3)))
        v.co.y -= L * 0.28
        v.co.z += H * 0.22
    return ob


def legs(bird, d, tucked=False):
    """Legs and feet (three toes forward, one back); tucked, short under the tail."""
    S = d["stand"]
    r = {"raven": 0.0065, "pigeon": 0.0045, "falcon": 0.0070}[bird]
    toe = {"raven": 0.045, "pigeon": 0.026, "falcon": 0.036}[bird]
    out = []
    for s in (-1.0, 1.0):
        x = s * d["w"] * 0.45
        if tucked:
            out.append(cord([(x, -d["l"] * 0.30, -d["h"] * 0.6), (x * 0.8, -d["l"] * 0.85, -d["h"] * 0.55)], r, 6))
            continue
        knee = (x, -d["l"] * 0.05, -d["h"] * 0.75)
        foot = (x * 1.05, d["l"] * 0.05, -S)
        out.append(cord([(x, -d["l"] * 0.05, -d["h"] * 0.3), knee, (foot[0], foot[1], foot[2] + r)], r * 1.4, 6))
        for a in (-25.0, 0.0, 25.0):
            ar = math.radians(a)
            out.append(cord([(foot[0], foot[1], foot[2] + r), (foot[0] + math.sin(ar) * toe, foot[1] + math.cos(ar) * toe,
                                                                 foot[2] + r * 0.6)], r * 0.8, 5))
        out.append(cord([(foot[0], foot[1], foot[2] + r), (foot[0], foot[1] - toe * 0.6, foot[2] + r * 0.6)], r * 0.8, 5))
    return out


def wing(bird, d):
    """The right wing, spread: from the shoulder (the origin) out along +X; broad with fingered primaries
    (raven), pointed (pigeon) or long and pointed (falcon). Returns the object and its leading and trailing
    edges (as Y at a part s of the reach)."""
    span, c0 = d["span"], d["chord"]
    if bird == "raven":
        def le(s):
            return c0 * 0.30 + 0.020 * math.sin(s * math.pi) - 0.05 * max(0.0, s - 0.75) ** 2

        def te(s):
            ch = c0 * (1.0 - 0.15 * s) if s < 0.78 else c0 * 0.85 * math.sqrt(max(0.0, 1.0 - ((s - 0.78) / 0.22) ** 2) * 0.7 + 0.3)
            return le(s) - ch
    elif bird == "pigeon":
        def le(s):
            return c0 * 0.30 + 0.012 * math.sin(s * math.pi * 0.8) - 0.10 * c0 * s ** 3

        def te(s):
            return le(s) - c0 * (1.0 - 0.80 * s ** 1.4) - 0.004
    else:
        def le(s):
            return c0 * 0.28 + 0.020 * math.sin(s * math.pi * 0.7) - 0.25 * c0 * s ** 2.2

        def te(s):
            return le(s) - c0 * (1.0 - 0.92 * s ** 1.15) - 0.003
    n, m = 30, 6
    bm = bmesh.new()
    rows = []
    for i in range(n + 1):
        s = i / n
        a, b = le(s), te(s)
        if bird == "raven" and s > 0.70:                    # the primaries spread like fingers
            k = (s - 0.70) / 0.30
            slot = 0.5 + 0.5 * math.cos(i * math.pi)        # every other row a gap between two feathers
            b = b + (a - b) * 0.55 * slot * k
        row = []
        for j in range(m + 1):
            v = j / m
            y = a + (b - a) * v
            z = 0.014 * (1.0 - s) * math.sin(math.pi * v) + 0.010 * s * s          # arched a little, tip up
            row.append(bm.verts.new((s * span, y, z)))
        rows.append(row)
    for a_, b_ in zip(rows[:-1], rows[1:]):
        for j in range(m):
            bm.faces.new((a_[j], a_[j + 1], b_[j + 1], b_[j]))
    ob = obj_from_bm(bm, "wing")
    sol = ob.modifiers.new("s", "SOLIDIFY")
    sol.thickness = 0.004
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=sol.name)
    return ob, le, te


# ====================================================================== the birds
def build(bird, kind):
    d = SIZES[bird]
    L, H, W = d["l"], d["h"], d["w"]
    if kind == "wing":
        ob, le, te = wing(bird, d)
        paint(ob, wing_colour(bird, d, le, te))
        return join([ob], bird + "_wing", angle=60.0)
    body = sphere(1.0, sx=W, sy=L, sz=H, segs=24, rings=16)
    for v in body.data.vertices:                        # the breast fuller, the back flatter
        if v.co.y > 0.0 and v.co.z < 0.0:
            v.co.z *= 1.0 + 0.15 * v.co.y / L
    obs = [body, tail(bird, d)]
    heads, beak, eyes = head_parts(bird, d)
    obs += heads
    paint_body = body_colour(bird, d)
    if kind == "perched":
        obs += [folded_wing(bird, d, s) for s in (-1.0, 1.0)]
    for ob in obs:
        paint(ob, paint_body)
    if kind == "perched":
        wing_c = wing_colour(bird, d, lambda s: 0.0, lambda s: -1.0)
        for ob in obs[-2:]:
            fold = {"raven": lambda p, n: scale(RAVEN, 0.9 + 0.2 * n3(p, 70.0)),
                    "pigeon": lambda p, n: ((0.10, 0.10, 0.12) if (abs(p.z - H * 0.30) < H * 0.08 and -L * 0.15 < p.y < L * 0.35)
                                            or (abs(p.z - H * 0.05) < H * 0.08 and -L * 0.35 < p.y < L * 0.15)
                                            else (scale((0.30, 0.31, 0.35), 1.0) if p.y < -L * 0.55 else PIGEON_WING)),
                    "falcon": lambda p, n: (scale(SLATE, 0.8) if math.sin(p.y * 200.0) > 0.5 else SLATE)
                    if p.y > -L * 0.7 else (0.14, 0.15, 0.18)}[bird]
            paint(ob, fold)
        del wing_c
    beak_c = {"raven": (0.03, 0.03, 0.035), "pigeon": (0.20, 0.20, 0.22), "falcon": (0.30, 0.34, 0.42)}[bird]
    paint(beak[0], lambda p, n: beak_c if bird != "falcon" or p.y < L * 1.05 + d["head"] + 0.012 else (0.06, 0.06, 0.08))
    for ob in beak[1:]:
        paint(ob, lambda p, n: (0.92, 0.90, 0.86) if bird == "pigeon" else YELLOW)
    iris = {"raven": (0.06, 0.04, 0.03), "pigeon": (0.85, 0.42, 0.10), "falcon": (0.06, 0.05, 0.04)}[bird]
    for k, ob in enumerate(eyes):
        ring = bird in ("falcon", "pigeon") and k % 2 == 1
        paint(ob, lambda p, n, ring=ring: ((0.92, 0.74, 0.18) if bird == "falcon" else (0.75, 0.55, 0.50)) if ring else iris)
    obs += beak + eyes
    leg_c = {"raven": (0.04, 0.04, 0.045), "pigeon": (0.75, 0.26, 0.26), "falcon": YELLOW}[bird]
    lg = legs(bird, d, tucked=(kind == "flying"))
    for ob in lg:
        paint(ob, lambda p, n: leg_c)
    obs += lg
    return join(obs, "%s_%s" % (bird, kind), angle=50.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for bird in ("raven", "pigeon", "falcon"):
        d = SIZES[bird]
        for kind in ("perched", "flying", "wing"):
            kit.clear()
            ob = build(bird, kind)
            if folder:
                f = d["l"] * 6.0 + (d["span"] * 1.4 if kind == "wing" else 0.0)
                at = (d["span"] * 0.5, 0.0, 0.0) if kind == "wing" else (0.0, 0.0, 0.0)
                shoot(folder, ob, "%s_%s" % (bird, kind),
                      (("side", (at[0] + f * 0.85, at[1] + f * 0.45, f * 0.35), at),
                       ("top", (at[0] + 0.01, at[1] - 0.01, f * 1.2), at)), size=(420, 320))
            export(ob, "%s_%s" % (bird, kind))


if __name__ == "__main__":
    main()
