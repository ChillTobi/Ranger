"""Build the bottles, the ale mug, the oil flask and the incendiary bomb in Blender and export them
(pip install bpy). The user's wish, 2026-12-06.

    python tools/models/bottles.py
    python tools/models/bottles.py --preview DIR

    models/bottle_empty.glb  an empty bottle of green glass, thick and a little uneven, a kick in its
                             foot, a lip round its mouth; about 26 cm high
    models/wine.glb          the same bottle, near black with the red wine in it, its cork sealed with red wax,
                             a label of pale paper round its belly
    models/ale_bottle.glb    a squat stoneware bottle, brown and glazed, its shoulder paler, a stopper of
                             clay on a wire
    models/ale_mug.glb       a wooden tankard of staves, two iron hoops, a handle, foam standing over its rim
    models/oil.glb           a small clay flask with a narrow neck and a cork, dark oil run down from its mouth
    models/firebomb.glb      the incendiary bomb: the green bottle, dark with oil, a twist of linen stuffed
                             into its neck and hanging out of it, tied with a cord. Its middle at the origin
                             (the game holds and throws it there); the top of the rag at RAG_TIP

All but the bomb stand on the ground at the origin. Their colours are in the vertices (the game draws them
with a plain white picture)."""
import math
import os
import sys

import bpy  # noqa: F401  (bmesh comes with it)
import bmesh  # noqa: E402
from mathutils import Vector, noise

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from furs import mix, scale  # noqa: E402
from powder import cord, join, obj_from_bm, paint, sphere, torus  # noqa: E402

GLASS = (0.20, 0.42, 0.22)
WINE_GLASS = (0.10, 0.12, 0.08)
WAX = (0.55, 0.06, 0.05)
LABEL = (0.86, 0.80, 0.64)
STONEWARE = (0.42, 0.26, 0.13)
PALE_GLAZE = (0.78, 0.68, 0.50)
CLAY = (0.66, 0.44, 0.28)
OIL = (0.16, 0.12, 0.05)
CORK = (0.66, 0.50, 0.32)
OAK = (0.50, 0.34, 0.18)
IRON = (0.20, 0.20, 0.21)
FOAM = (0.94, 0.90, 0.80)
LINEN = (0.84, 0.80, 0.70)
TWINE = (0.66, 0.56, 0.40)

BOTTLE = [(0.0, 0.004), (0.026, 0.0), (0.036, 0.004), (0.040, 0.018), (0.041, 0.13), (0.039, 0.16),
          (0.030, 0.185), (0.016, 0.205), (0.0135, 0.225), (0.0135, 0.248), (0.0165, 0.252), (0.0165, 0.262),
          (0.011, 0.264), (0.0, 0.262)]
BOMB_MID = 0.12                         # (the bottle's middle: the bomb is moved down by this)
RAG_TIP = (0.012, 0.0, 0.262 - BOMB_MID + 0.065)


def lathe(profile, segs=24, name="lathe", wobble=0.0, seed=0):
    """A round thing turned on a lathe: profile [(radius, height)], from the foot up."""
    bm = bmesh.new()
    rings = []
    for k, (r, z) in enumerate(profile):
        ring = []
        for i in range(segs if r > 0.0 else 1):
            a = i / segs * math.tau
            rr = r * (1.0 + wobble * noise.noise(Vector((math.cos(a) * 3.0, math.sin(a) * 3.0, z * 20.0 + seed))))
            ring.append(bm.verts.new((math.cos(a) * rr, math.sin(a) * rr, z)))
        rings.append(ring)
    for a, b in zip(rings, rings[1:]):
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
                bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name)


def glass(colour):
    def f(p, n):
        c = scale(colour, 0.85 + 0.15 * noise.noise(p * 40.0))
        if n.x * 0.5 + n.y * -0.6 + n.z * 0.4 > 0.72:          # a gleam
            c = mix(c, (0.9, 0.95, 0.9), 0.35)
        return c
    return f


def bottle(colour, name):
    ob = lathe(BOTTLE, 28, name, wobble=0.015, seed=3)
    paint(ob, glass(colour))
    return ob


def bottle_empty():
    return join([bottle(GLASS, "bottle")], "bottle_empty", angle=50.0)


def wine():
    obs = [bottle(WINE_GLASS, "wine")]
    wax = lathe([(0.0, 0.236), (0.0178, 0.236), (0.0185, 0.25), (0.0178, 0.268), (0.0, 0.271)], 24, "wax")
    paint(wax, lambda p, n: scale(WAX, 0.85 + 0.2 * noise.noise(p * 120.0)))
    obs.append(wax)
    label = lathe([(0.0422, 0.06), (0.0422, 0.115)], 28, "label")
    paint(label, lambda p, n: scale(LABEL, 0.9 + 0.1 * noise.noise(p * 90.0)) if 0.07 < p.z < 0.105 or
          abs(math.atan2(p.y, p.x)) > 0.5 else scale(WAX, 0.8))
    obs.append(label)
    return join(obs, "wine", angle=50.0)


def ale_bottle():
    prof = [(0.0, 0.003), (0.040, 0.0), (0.046, 0.01), (0.048, 0.09), (0.044, 0.125), (0.030, 0.150),
            (0.017, 0.162), (0.016, 0.178), (0.019, 0.182), (0.019, 0.19), (0.0, 0.19)]
    ob = lathe(prof, 26, "ale", wobble=0.02, seed=5)
    paint(ob, lambda p, n: scale(PALE_GLAZE if p.z > 0.118 else STONEWARE, 0.86 + 0.16 * noise.noise(p * 50.0)))
    stopper = sphere(0.016, at=(0.0, 0.0, 0.198), sz=0.7, segs=14, rings=8)
    paint(stopper, lambda p, n: scale(CLAY, 0.9))
    wire = cord([(0.019, 0.0, 0.176), (0.012, 0.0, 0.205), (-0.012, 0.0, 0.205), (-0.019, 0.0, 0.176)], 0.0012, 4)
    paint(wire, lambda p, n: IRON)
    return join([ob, stopper, wire], "ale_bottle", angle=50.0)


def ale_mug():
    obs = []
    prof = [(0.0, 0.0), (0.046, 0.0), (0.048, 0.006), (0.052, 0.13), (0.049, 0.133), (0.045, 0.128), (0.0, 0.125)]
    body = lathe(prof, 16, "mug")                   # sixteen staves: flat sides

    def staves(p, n):
        a = math.atan2(p.y, p.x) / math.tau * 16.0
        c = scale(OAK, 0.82 + 0.25 * noise.noise(Vector((a * 3.0, 0.0, p.z * 6.0))))
        if p.z > 0.12:
            c = scale(c, 0.9)
        return c

    paint(body, staves)
    obs.append(body)
    for z in (0.025, 0.105):
        hoop = torus(0.0505 + z * 0.03, 0.0028, (0.0, 0.0, z), (0.0, 0.0, 0.0), segs=24, ring=5)
        paint(hoop, lambda p, n: scale(IRON, 0.9 + 0.2 * noise.noise(p * 200.0)))
        obs.append(hoop)
    foam = sphere(0.047, at=(0.0, 0.0, 0.128), sz=0.26, segs=20, rings=8, rough=0.18, seed=2, freq=60.0)
    paint(foam, lambda p, n: scale(FOAM, 0.92 + 0.08 * noise.noise(p * 150.0)))
    obs.append(foam)
    handle = cord([(0.050, 0.0, 0.105), (0.078, 0.0, 0.098), (0.083, 0.0, 0.065), (0.076, 0.0, 0.035),
                   (0.050, 0.0, 0.030)], 0.0075, 8)
    paint(handle, lambda p, n: scale(OAK, 0.85))
    obs.append(handle)
    return join(obs, "ale_mug", angle=40.0)


def oil():
    prof = [(0.0, 0.002), (0.030, 0.0), (0.040, 0.02), (0.042, 0.06), (0.034, 0.09), (0.016, 0.108),
            (0.011, 0.125), (0.014, 0.13), (0.013, 0.136), (0.0, 0.136)]
    flask = lathe(prof, 24, "oil", wobble=0.03, seed=8)
    run = Vector((1.0, 0.3, 0.0)).normalized()

    def clay(p, n):
        c = scale(CLAY, 0.84 + 0.18 * noise.noise(p * 45.0))
        rr = math.hypot(p.x, p.y) or 1.0
        side = (p.x * run.x + p.y * run.y) / rr
        if p.z > 0.1 or (side > 0.75 and p.z > 0.03 + 0.04 * noise.noise(p * 30.0)):
            c = mix(c, OIL, 0.75)                   # oil run down from its mouth
        return c

    paint(flask, clay)
    stop = lathe([(0.0, 0.13), (0.0105, 0.13), (0.0115, 0.152), (0.0, 0.154)], 14, "cork")
    paint(stop, lambda p, n: scale(CORK, 0.85 + 0.2 * noise.noise(p * 300.0)))
    return join([flask, stop], "oil", angle=50.0)


def firebomb():
    obs = []
    b = lathe(BOTTLE, 28, "firebomb", wobble=0.015, seed=3)
    paint(b, lambda p, n: mix(glass(GLASS)(p, n), OIL, 0.55 if p.z < 0.17 else 0.15))   # oil inside it
    obs.append(b)
    # the rag: stuffed into the neck, a twisted end hanging over, a cord round the neck
    rag = cord([(0.0, 0.0, 0.24), (0.0, 0.0, 0.268), (0.006, 0.0, 0.284), (0.014, 0.003, 0.292),
                (0.024, 0.004, 0.288), (0.034, 0.002, 0.268), (0.04, 0.0, 0.245)], 0.0085, 8)
    paint(rag, lambda p, n: scale(LINEN, 0.75 + 0.25 * noise.noise(p * 260.0)) if p.z > 0.27 or p.x > 0.02
          else scale(mix(LINEN, OIL, 0.5), 0.9))
    obs.append(rag)
    tie = torus(0.0152, 0.0016, (0.0, 0.0, 0.232), (0.0, 0.0, 0.0), segs=20, ring=4)
    paint(tie, lambda p, n: TWINE)
    obs.append(tie)
    ob = join(obs, "firebomb", angle=50.0)
    for v in ob.data.vertices:
        v.co.z -= BOMB_MID
    return ob


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for name, make, view in (("bottle_empty", bottle_empty, ((0.42, -0.55, 0.30), (0.0, 0.0, 0.13))),
                             ("wine", wine, ((0.42, -0.55, 0.30), (0.0, 0.0, 0.13))),
                             ("ale_bottle", ale_bottle, ((0.34, -0.44, 0.26), (0.0, 0.0, 0.10))),
                             ("ale_mug", ale_mug, ((0.28, -0.34, 0.24), (0.01, 0.0, 0.07))),
                             ("oil", oil, ((0.26, -0.32, 0.20), (0.0, 0.0, 0.07))),
                             ("firebomb", firebomb, ((0.44, -0.55, 0.20), (0.0, 0.0, 0.03)))):
        kit.clear()
        ob = make()
        if folder:
            shoot(folder, ob, name, (("side",) + view,), size=(400, 400))
        export(ob, name)


if __name__ == "__main__":
    main()
