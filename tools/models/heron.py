"""Build the grey heron of the swamp in Blender and export it in parts (pip install bpy):

    python tools/models/heron.py [--preview DIR]

    models/heron_body.glb     the heron standing, without its neck and legs: the long grey body, the wings
                              folded on its flanks (dark flight feathers below, a black patch at the bend),
                              a short grey tail, the pale plumes hanging from its breast.
    models/heron_neck.glb     its neck and head: the long white neck in a gentle S with a line of black
                              streaks down its front, a white face, a broad black stripe from above the
                              eye to the nape and the black crest plumes trailing from it, a yellow eye
                              and the long yellow dagger of a bill. The origin at the foot of the neck,
                              where it joins the body (NECK); the game bends it about there to strike.
    models/heron_leg.glb      one leg: the grey feathered thigh, the long bare yellowish shank and tarsus,
                              three long front toes and a hind one. The origin at the hip (HIP); the game
                              places it on both sides and swings it about there when the heron wades.
    models/heron_flying.glb   the heron in the air: the body, the neck drawn back into an S so that the
                              head rests on the shoulders and the bill points ahead, the legs trailing
                              straight out behind beyond the tail.
    models/heron_wing.glb     its right wing spread (the game mirrors it for the left and beats it about
                              its root, which is at the origin; the wing reaches out along +X): broad and
                              rounded, bowed downwards, grey coverts, a pale leading edge near the body,
                              slate grey secondaries and black primaries spread a little at the tip.

In the game's frame: +Y forward, Z up, the middle of the body at the origin; standing, the feet are
STAND below it. The heron stands about 0.95 m to the top of its head; its wings span some 1.75 m.
The colours are in the vertices."""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from smithy import _mesh, export, finish, paint  # noqa: E402
from witch_hut import ell, leaf, mono, rod  # noqa: E402

STAND = 0.52                    # from the feet to the middle of the body (game/swamp.py: HERON)
NECK = (0.0, 0.15, 0.07)        # the foot of the neck on the body
HIP = (0.038, -0.01, -0.06)     # the right hip (the left one mirrored)
SHOULDER = (0.06, 0.05, 0.04)   # the right wing's root when it flies

GREY = (0.27, 0.29, 0.32)
SLATE = (0.07, 0.075, 0.09)
BLACK = (0.018, 0.018, 0.02)
WHITE = (0.88, 0.88, 0.86)
BILL = (0.80, 0.56, 0.10)
LEGS = (0.46, 0.36, 0.12)


def shade(c, p, s=60.0, k=0.10, seed=1.0):
    m = 1.0 - k + 2.0 * k * noise(p, s, seed)
    return [c[0] * m, c[1] * m, c[2] * m]


def body_fn(p, n):
    """The grey back, paler below, a dark stripe along the flank."""
    if n.z < -0.35:
        return shade((0.62, 0.62, 0.61), p)
    if n.z < 0.05 and abs(n.x) > 0.6 and -0.04 < p.z < -0.015:
        return shade((0.03, 0.03, 0.035), p)
    return shade(GREY, p)


def folded_fn(p, n):
    """A folded wing: grey coverts, the dark flight feathers showing below and behind, black at the bend."""
    if p.y > 0.09 and p.z > 0.035:
        return shade(BLACK, p)
    if p.z < -0.03 or p.y < -0.13:
        return shade(SLATE, p, 90.0)
    return shade((0.24, 0.26, 0.29), p, 90.0)


def neck_fn(p, n):
    """The white neck, a little grey at the back, black streaks down its front."""
    if n.y > 0.55 and abs(p.x) < 0.010 and p.z < 0.24 and math.sin(p.z * 110.0) > 0.1:
        return shade((0.02, 0.02, 0.025), p)
    if n.y < -0.5:
        return shade((0.50, 0.52, 0.55), p)
    return shade(WHITE, p)


def head_fn(p, n):
    """The white face and the black stripe from above the eye back to the nape."""
    if p.z > 0.312 and abs(p.x) > 0.006 and 0.05 < p.y < 0.118:
        return shade(BLACK, p)
    return shade(WHITE, p)


def bill_fn(p, n):
    c = BILL if n.z < 0.7 else (0.55, 0.38, 0.08)          # the ridge a little darker
    return shade(c, p, 120.0, 0.06)


def head(obs, at, look):
    """The head at `at`, the bill along the direction `look` (in the Y-Z plane), with eyes and crest."""
    at, look = Vector(at), Vector(look).normalized()
    up = Vector((0.0, -look.z, look.y))
    pitch = math.atan2(look.z, look.y)
    rot = Matrix.Rotation(pitch, 3, "X")

    def hf(p, n):
        q = rot.inverted() @ (Vector(p) - at)               # (the stripe in the head's own frame)
        return head_fn(Vector((q.x, q.y + 0.095, q.z + 0.31)), n)
    obs.append(ell("head", at, (0.022, 0.042, 0.026), hf, 20, 12, rot=rot))
    base = at + look * 0.030 - up * 0.004
    obs.append(rod("bill", [base, base + look * 0.07 + up * 0.002, base + look * 0.135 - up * 0.008],
                   [0.0115, 0.008, 0.0006], 8, bill_fn))
    for s in (-1.0, 1.0):
        e = at + look * 0.016 + up * 0.008 + Vector((s * 0.0185, 0.0, 0.0))
        obs.append(ell("eye", e, (0.0045, 0.0055, 0.0055), mono((0.92, 0.80, 0.18), 0.05), 8, 5))
        obs.append(ell("pupil", e + Vector((s * 0.0025, 0.0, 0.0)), (0.002, 0.0025, 0.0025), mono(BLACK, 0.0), 6, 4))
        # the crest: two thin black plumes from the nape, trailing back and down
        root = at - look * 0.025 + up * 0.016 + Vector((s * 0.004, 0.0, 0.0))
        obs.append(rod("crest", [root, root - look * 0.07 + up * 0.004, root - look * 0.13 - up * 0.022],
                       [0.0035, 0.0025, 0.0006], 5, mono(BLACK, 0.05)))


# ====================================================================== the parts
def heron_body():
    obs = [ell("body", (0.0, -0.01, 0.0), (0.088, 0.21, 0.098), body_fn, 18, 10,
               rot=Matrix.Rotation(math.radians(25.0), 3, "X"))]
    obs.append(ell("shoulders", (0.0, 0.13, 0.065), (0.048, 0.055, 0.048), mono((0.42, 0.43, 0.45), 0.08), 12, 8))
    for s in (-1.0, 1.0):
        obs.append(ell("wing", (s * 0.052, -0.04, 0.016), (0.034, 0.215, 0.070), folded_fn, 14, 8,
                       rot=Matrix.Rotation(math.radians(18.0), 3, "X")))
    obs.append(ell("tail", (0.0, -0.22, -0.085), (0.050, 0.075, 0.018), mono(SLATE, 0.1), 10, 6,
                   rot=Matrix.Rotation(math.radians(32.0), 3, "X")))

    def plume(p, n):                                        # the pale breast plumes, streaked grey
        if math.sin(p.x * 300.0) > 0.75:
            return shade((0.36, 0.36, 0.38), p)
        return shade((0.74, 0.74, 0.73), p)
    obs.append(ell("plumes", (0.0, 0.15, -0.025), (0.040, 0.050, 0.080), plume, 12, 8,
                   rot=Matrix.Rotation(math.radians(-12.0), 3, "X")))
    return finish(obs, "heron_body")


def heron_neck():
    obs = [rod("neck", [(0.0, -0.01, -0.02), (0.0, 0.0, 0.0), (0.0, 0.035, 0.09), (0.0, 0.025, 0.18),
                        (0.0, 0.040, 0.255), (0.0, 0.070, 0.298)],
               [0.036, 0.034, 0.024, 0.020, 0.018, 0.019], 12, neck_fn)]
    head(obs, (0.0, 0.095, 0.31), (0.0, 1.0, -0.10))
    return finish(obs, "heron_neck")


def leg_parts(obs, hip, knee, ankle, foot, toes_dir):
    """A leg from the hip down: the feathered thigh, the bare shank, the tarsus and the toes."""
    hip, knee, ankle, foot = Vector(hip), Vector(knee), Vector(ankle), Vector(foot)
    obs.append(rod("thigh", [hip, hip + (knee - hip) * 0.30], [0.022, 0.014], 8, mono((0.40, 0.41, 0.43), 0.1)))
    skin = mono(LEGS, 0.12, 90.0)
    obs.append(rod("shank", [hip + (knee - hip) * 0.25, knee], [0.0085, 0.0075], 7, skin))
    obs.append(ell("joint", knee, (0.0095, 0.0095, 0.011), skin, 8, 5))
    obs.append(rod("tarsus", [knee, ankle], [0.0075, 0.0068], 7, skin))
    fwd = Vector(toes_dir).normalized()
    side = Vector((fwd.y, -fwd.x, 0.0)) if abs(fwd.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    down = fwd.cross(side).normalized()
    for a, L in ((-0.42, 0.085), (0.0, 0.095), (0.42, 0.080), (math.pi, 0.045)):
        d = fwd * math.cos(a) + side * math.sin(a)
        obs.append(rod("toe", [ankle, ankle + d * L * 0.5 + down * 0.002, foot + d * L], [0.0045, 0.0035, 0.0012], 5, skin))


def heron_leg():
    obs = []
    # (in the leg's own frame: the hip at the origin, the foot STAND + HIP[2] below it)
    drop = STAND + HIP[2]
    leg_parts(obs, (0.0, 0.0, 0.0), (0.004, -0.012, -0.22), (0.0, 0.0, -drop + 0.006), (0.0, 0.0, -drop + 0.002),
              (0.0, 1.0, 0.0))
    return finish(obs, "heron_leg")


def heron_flying():
    obs = [ell("body", (0.0, 0.0, 0.0), (0.085, 0.20, 0.088), body_fn, 18, 10,
               rot=Matrix.Rotation(math.radians(4.0), 3, "X"))]
    obs.append(ell("tail", (0.0, -0.215, -0.005), (0.060, 0.075, 0.014), mono(SLATE, 0.1), 10, 6))
    # the neck drawn back: down from the shoulders in a bulge, up again, the head on the shoulders
    obs.append(rod("neck", [(0.0, 0.10, 0.02), (0.0, 0.17, 0.0), (0.0, 0.215, -0.045), (0.0, 0.245, -0.02),
                            (0.0, 0.235, 0.025)], [0.046, 0.044, 0.038, 0.028, 0.021], 12, neck_fn))
    head(obs, (0.0, 0.255, 0.045), (0.0, 1.0, -0.06))
    for s in (-1.0, 1.0):
        x = s * 0.026
        leg_parts(obs, (x, -0.08, -0.05), (x, -0.30, -0.075), (x * 0.9, -0.57, -0.065), (x * 0.9, -0.575, -0.066),
                  (0.0, -1.0, -0.05))
    return finish(obs, "heron_flying")


def wing_outline(t):
    """The wing at the part t (0 at its root, 1 at the end of the inner wing): the leading and trailing
    edges (y) and how far it is bowed down (z)."""
    le = 0.10 - 0.035 * t * t
    te = -0.28 + 0.07 * t * t
    return le, te


def heron_wing():
    reach = 0.62                                    # the inner wing; the primaries reach on beyond it
    rows = []
    bm = bmesh.new()
    span, chord = 12, 9
    for i in range(span + 1):
        t = i / span
        x = reach * t
        le, te = wing_outline(t)
        bow = -0.07 * (x / 0.85) ** 2
        th = 0.016 * (1.0 - t) + 0.004
        ring = []
        for j in range(chord + 1):                  # over the top from front to back...
            c = j / chord
            y = le + (te - le) * c
            ring.append(bm.verts.new((x, y, bow + th * math.sin(math.pi * min(1.0, c * 1.4 + 0.02)) ** 0.7)))
        for j in range(chord - 1, 0, -1):           # ...and under it back to the front
            c = j / chord
            y = le + (te - le) * c
            ring.append(bm.verts.new((x, y, bow - th * 0.4 * math.sin(math.pi * c))))
        rows.append(ring)
    m = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(m):
            k = (j + 1) % m
            bm.faces.new((a[j], b[j], b[k], a[k]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, "wing")

    def f(p, n):
        t = min(max(p.x / reach, 0.0), 1.0)
        le, te = wing_outline(t)
        c = (le - p.y) / max(le - te, 1e-4)
        below = n.z < -0.3
        if c > 0.56 or p.x > 0.50:                  # the flight feathers
            k = 0.025 if p.x > 0.50 else 0.06
            if below:
                k += 0.04
            return shade((k, k * 1.04, k * 1.15), p, 140.0, 0.08)
        if c < 0.10 and p.x < 0.30:
            return shade((0.74, 0.74, 0.73), p)    # the pale leading edge near the body
        if below:
            return shade((0.20, 0.21, 0.24), p)
        return shade((0.26, 0.28, 0.32), p, 90.0)
    paint(ob, f)
    obs = [ob]
    # the primaries: long dark feathers spread a little at the tip
    fb = bmesh.new()
    for k in range(6):
        u = k / 5.0
        y = 0.055 - 0.235 * u
        base = Vector((reach - 0.10 + 0.02 * u, y, -0.07 * (0.55 / 0.85) ** 2))
        a = math.radians(6.0 - 26.0 * u)
        d = Vector((math.cos(a), math.sin(a), -0.10)).normalized()
        L = 0.30 - 0.06 * abs(u - 0.25)
        leaf(fb, base, d, Vector((-math.sin(a), math.cos(a), 0.0)), L, 0.062 - 0.008 * u, 0.004)
    feathers = _mesh(fb, "primaries")
    paint(feathers, lambda p, n: shade((0.022, 0.022, 0.026), p, 140.0, 0.08))
    obs.append(feathers)
    return finish(obs, "heron_wing")


# ====================================================================== all of them
def preview(folder, parts):
    """Two pictures: the heron standing (its parts put together as the game does) and flying."""
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 420, 420
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.45, 0.5, 0.55, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = Euler((math.radians(40), math.radians(15), math.radians(-30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    cam.data.clip_start = 0.01
    cam.data.lens = 50
    for ob in parts.values():
        preview_material(ob)
        ob.hide_render = True

    def put(name, at, sx=1.0):
        ob = parts[name].copy()
        sc.collection.objects.link(ob)
        ob.location = at
        ob.scale = (sx, 1.0, 1.0)
        ob.hide_render = False
        return ob
    stand = [put("heron_body", (0.0, 0.0, STAND)), put("heron_neck", Vector(NECK) + Vector((0.0, 0.0, STAND)))]
    for s in (-1.0, 1.0):
        stand.append(put("heron_leg", (s * HIP[0], HIP[1], STAND + HIP[2])))
    fly = [put("heron_flying", (0.0, 0.0, 0.0))]
    for s in (-1.0, 1.0):
        fly.append(put("heron_wing", (s * SHOULDER[0], SHOULDER[1], SHOULDER[2]), s))
    for group, other, aim, pos, name in ((stand, fly, (0.0, 0.05, 0.48), (1.8, -1.1, 0.8), "standing"),
                                         (stand, fly, (0.0, 0.2, 0.88), (0.45, 0.55, 0.95), "head"),
                                         (fly, stand, (0.0, -0.05, 0.0), (1.6, -2.0, 1.4), "flying"),
                                         (fly, stand, (0.0, -0.05, 0.0), (0.0, -0.3, 3.0), "above")):
        for ob in group:
            ob.hide_render = False
        for ob in other:
            ob.hide_render = True
        cam.location = pos
        cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "heron_%s.png" % name)
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    parts = {}
    for build in (heron_body, heron_neck, heron_leg, heron_flying, heron_wing):
        ob = build()
        export(ob, ob.name)
        parts[ob.name] = ob
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], parts)


if __name__ == "__main__":
    main()
