"""Build the mushroom that comes up only in the flushes after rain, and export it (pip install bpy):

    python tools/models/mushroom_flush.py [--preview DIR]

    models/panther_cap.glb   two panther caps (Amanita pantherina): an open one, 12 cm high, its flat
                             brown cap 8.5 cm across, darker in the middle and finely lined at the rim,
                             strewn with small white warts in rings; white gills beneath, a white stem
                             with a thin hanging ring, and at its foot a round bulb with a rolled rim (the
                             "gutter" by which it is told from the forest mushroom it is taken for); beside
                             it a younger one, its cap still a warty dome, leaning a little. The origin at
                             their foot.

The game's axes and size: metres, Z up. The colours are in the vertices."""
import math
import os
import random
import sys

import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from smithy import export, finish  # noqa: E402
from witch_hut import ell, lathe, mono  # noqa: E402

WHITE = (0.93, 0.92, 0.88)
GILLS = (0.94, 0.92, 0.86)
BROWN = (0.40, 0.28, 0.16)              # the cap towards its rim ...
DARK = (0.17, 0.11, 0.06)               # ... and in its middle


def _cap_fn(h, r_cap):
    """The cap's colours: brown above (darker to the middle, lined at the rim), white gills beneath."""
    def f(p, n):
        r = math.hypot(p.x, p.y)
        if n.z < -0.15 or p.z < h - 0.0015:
            a = math.atan2(p.y, p.x)
            k = 0.88 + 0.12 * abs(math.cos(a * 36.0))          # (the gills, close together)
            return [GILLS[0] * k, GILLS[1] * k, GILLS[2] * k]
        t = min(1.0, r / r_cap) ** 1.4
        c = [DARK[i] + (BROWN[i] - DARK[i]) * t for i in range(3)]
        k = 0.88 + 0.24 * noise(p, 160.0, 4.0)
        if r > r_cap * 0.78:                                   # the fine lines along the rim
            k *= 0.86 + 0.14 * abs(math.cos(math.atan2(p.y, p.x) * 44.0))
        return [c[0] * k, c[1] * k, c[2] * k]
    return f


def _surface(profile, r):
    """How high the cap's top stands at a distance r from its middle (profile: (r, z) from the rim inwards)."""
    for (r0, z0), (r1, z1) in zip(profile[:-1], profile[1:]):
        if r1 <= r <= r0:
            t = (r - r0) / (r1 - r0) if r1 != r0 else 0.0
            return z0 + (z1 - z0) * t
    return profile[-1][1]


def _warts(obs, rnd, top, r_cap, rings, size):
    """The white warts, the remnant of the veil, set on the cap in rough rings."""
    for ring, (rr, n) in enumerate(rings):
        for k in range(n):
            a = k * math.tau / n + ring * 0.7 + rnd.uniform(-0.15, 0.15)
            r = rr * r_cap * rnd.uniform(0.94, 1.06)
            z = _surface(top, r)
            s = size * rnd.uniform(0.75, 1.15) * (1.0 - 0.35 * rr)
            # (lying on the slope of the cap)
            slope = 0.0
            if r > 1e-4:
                slope = math.atan2(_surface(top, max(0.0, r - 0.002)) - _surface(top, r + 0.002), 0.004)
            rot = Matrix.Rotation(a, 3, "Z") @ Matrix.Rotation(slope, 3, "Y")
            obs.append(ell("wart", (math.cos(a) * r, math.sin(a) * r, z + s * 0.25), (s, s * 0.9, s * 0.55),
                           mono(WHITE, 0.05, 300.0), 6, 3, rot=rot))


def _panther(rnd, h, r_cap, young=False):
    """One panther cap standing at the origin: stem h high (to the gills), cap r_cap across the half."""
    obs = []
    # the stem, from the bulb with its rolled rim up to the gills
    b = r_cap * (0.40 if young else 0.38)
    obs.append(lathe("stem", [(0.0, 0.0), (b * 0.70, 0.0), (b * 0.96, b * 0.35), (b, b * 0.70), (b * 0.98, b * 0.95),
                              (b * 0.70, b * 1.02), (b * 0.58, b * 1.25), (b * 0.46, h * 0.45), (b * 0.40, h),
                              (0.0, h)], (0.0, 0.0, 0.0), mono(WHITE, 0.05, 200.0), 12))
    # the thin ring that hangs from the stem, two thirds up
    if not young:
        z = h * 0.64
        obs.append(lathe("ring", [(b * 0.44, z + 0.001), (b * 0.74, z - 0.005), (b * 0.76, z - 0.007),
                                  (b * 0.70, z - 0.007), (b * 0.44, z - 0.002)], (0.0, 0.0, 0.0),
                         mono(WHITE, 0.04, 200.0), 12))
    # the cap: flat and open, or a dome still
    if young:
        top = [(r_cap, h + 0.002), (r_cap * 0.85, h + r_cap * 0.55), (r_cap * 0.55, h + r_cap * 0.85),
               (0.0, h + r_cap * 0.95)]
        under = [(b * 0.40, h - 0.001), (r_cap * 0.80, h - 0.001), (r_cap * 0.98, h)]
    else:
        top = [(r_cap, h + 0.002), (r_cap * 0.86, h + 0.009), (r_cap * 0.62, h + 0.016), (r_cap * 0.33, h + 0.020),
               (0.0, h + 0.022)]
        under = [(b * 0.40, h - 0.002), (r_cap * 0.45, h - 0.004), (r_cap * 0.85, h - 0.005), (r_cap * 0.98, h - 0.003)]
    obs.append(lathe("cap", under + top, (0.0, 0.0, 0.0), _cap_fn(h, r_cap), 22))
    if young:
        _warts(obs, rnd, top, r_cap, ((0.0, 1), (0.30, 6), (0.58, 9), (0.82, 11)), 0.0019)
    else:
        _warts(obs, rnd, top, r_cap, ((0.0, 1), (0.18, 5), (0.36, 9), (0.54, 12), (0.72, 15), (0.86, 17)), 0.0021)
    return obs


def panther_cap():
    rnd = random.Random(14)
    obs = _panther(rnd, 0.088, 0.043)
    young = _panther(rnd, 0.042, 0.022, young=True)
    place = Matrix.Translation((0.052, 0.030, 0.0)) @ Matrix.Rotation(math.radians(-11.0), 4, "X") @ \
        Matrix.Rotation(math.radians(40.0), 4, "Z")
    for ob in young:
        ob.data.transform(place)
    return finish(obs + young, "panther_cap")


# ====================================================================== all of them
def preview(folder, obs):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 420, 320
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
    cam.data.clip_start = 0.002
    for ob in obs:
        preview_material(ob)
    views = {"panther_cap": [((0.015, 0.01, 0.06), (0.20, -0.24, 0.16)), ((0.015, 0.01, 0.07), (0.05, -0.10, 0.30))]}
    for ob in obs:
        for o in obs:
            o.hide_render = o is not ob
        for i, (aim, pos) in enumerate(views[ob.name]):
            cam.location = pos
            cam.data.lens = 50
            cam.rotation_euler = (Vector(aim) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
            sc.render.filepath = os.path.join(folder, "flush_%s_%d.png" % (ob.name, i))
            bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    obs = []
    for build in (panther_cap,):
        ob = build()
        export(ob, ob.name)
        obs.append(ob)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], obs)


if __name__ == "__main__":
    main()
