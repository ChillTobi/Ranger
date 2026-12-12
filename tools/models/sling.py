"""Build the sling in Blender and export it (pip install bpy):

    python tools/models/sling.py [--preview DIR]

    models/sling.glb    a shepherd's sling as it hangs from the hand: two cords of hemp, each braided of
                        three strands, and between their lower ends a pouch of leather, cupped and a little
                        wider in the middle, the shape of an eye. The one cord ends at the top in a loop for
                        the finger, the other in a knot, held between the thumb and the finger and let go
                        to loose. The origin is the loop (where the hand holds it); the sling hangs down
                        along -Z, the pouch about half a metre below; the stone lies in it at POUCH.

The game's axes and size: metres, Z up. The colours are in the vertices."""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from smithy import _mesh, export, finish, paint  # noqa: E402
from witch_hut import ell, rod  # noqa: E402

HEMP = (0.70, 0.60, 0.40)
LEATHER = (0.40, 0.25, 0.14)
CORD = 0.50                 # how far the pouch hangs below the hand
POUCH_R = 0.032             # the bend of the pouch round the stone
POUCH_W = 0.026             # half its width at the middle
POUCH_ARC = 1.20            # half the angle it wraps the stone (radians)
POUCH = (0.0, 0.0, -CORD - 0.012)       # the middle of the stone in it (game/items.py SLING_POUCH)


def pouch_end(side):
    """Where the pouch ends and a cord takes it up (side -1: the loop's cord, +1: the knot's)."""
    return Vector((POUCH[0] + side * POUCH_R * math.sin(POUCH_ARC), 0.0, POUCH[2] - POUCH_R * math.cos(POUCH_ARC)))


def braid(name, a, b, seed):
    """A cord from a to b, braided of three strands that wind round one another."""
    a, b = Vector(a), Vector(b)
    d = b - a
    length = d.length
    d.normalize()
    u = d.orthogonal().normalized()
    v = d.cross(u)
    obs = []
    pitch = 0.018           # the length of one turn of a strand
    n = max(8, int(length / pitch * 6))
    for s in range(3):
        pts = []
        for i in range(n + 1):
            t = i / n
            a_ = math.tau * (t * length / pitch + s / 3.0)
            pts.append(a + d * (t * length) + (u * math.cos(a_) + v * math.sin(a_)) * 0.0021)
        shade = (1.0, 0.90, 0.80)[s]

        def f(p, nrm, shade=shade, s=s):
            k = shade * (0.86 + 0.28 * noise(p, 260.0, seed + s * 3.0))
            return [HEMP[0] * k, HEMP[1] * k, HEMP[2] * k]
        obs.append(rod("%s_%d" % (name, s), pts, 0.0019, 4, f))
    return obs


def pouch():
    """The leather pouch: a strip bent round the stone, the shape of an eye, its edges curled in."""
    bm = bmesh.new()
    nu, nv = 18, 8
    rows = []
    for i in range(nu + 1):
        u = -1.0 + 2.0 * i / nu
        th = u * POUCH_ARC
        w = POUCH_W * (1.0 - 0.72 * abs(u) ** 1.6)
        row = []
        for j in range(nv + 1):
            v = -1.0 + 2.0 * j / nv
            r = POUCH_R - 0.007 * v * v          # (the edges curl in round the stone)
            row.append(bm.verts.new((POUCH[0] + math.sin(th) * r, w * v, POUCH[2] - math.cos(th) * r)))
        rows.append(row)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, "pouch")
    m = ob.modifiers.new("thick", "SOLIDIFY")
    m.thickness = 0.0028
    m.offset = 0.0
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.modifier_apply(modifier=m.name)

    def f(p, n):
        k = 0.78 + 0.34 * noise(p, 150.0, 4.0)
        edge = abs(p.y) / POUCH_W
        k *= 1.0 - 0.25 * max(0.0, edge - 0.7)      # (the cut edges darker, worn)
        return [LEATHER[0] * k, LEATHER[1] * k, LEATHER[2] * k]
    paint(ob, f)
    return ob


def sling():
    obs = []
    # the finger loop at the top of the one cord, and the knot at the top of the other
    loop = [Vector((math.sin(a) * 0.011, 0.0, 0.002 + math.cos(a) * 0.011))
            for a in (math.tau * k / 16 for k in range(17))]

    def hemp(p, n):
        k = 0.86 + 0.28 * noise(p, 260.0, 9.0)
        return [HEMP[0] * k, HEMP[1] * k, HEMP[2] * k]
    obs.append(rod("loop", loop, 0.0028, 6, hemp, cap=False))
    obs.append(ell("knot", (0.012, 0.0, -0.016), (0.0055, 0.0050, 0.0065), hemp, 8, 6))
    obs.append(ell("whipping", (-0.0015, 0.0, -0.012), (0.0042, 0.0042, 0.0060), hemp, 8, 6))
    # the two cords, from the hand down to the ends of the pouch
    obs += braid("cord_a", (-0.002, 0.0, -0.010), pouch_end(-1), 1.0)
    obs += braid("cord_b", (0.011, 0.0, -0.020), pouch_end(1), 5.0)
    # where each cord is tied through the pouch's end: a small knot
    for side in (-1, 1):
        e = pouch_end(side)
        obs.append(ell("tie_%d" % side, (e.x, e.y, e.z + 0.002), (0.0040, 0.0036, 0.0050), hemp, 8, 6))
    obs.append(pouch())
    return finish(obs, "sling")


def preview(folder, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 420, 520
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
    cam.data.clip_start = 0.005
    cam.data.lens = 50
    preview_material(ob)
    for name, pos, aim in (("sling", Vector((0.35, -0.75, -0.20)), Vector((0.0, 0.0, -0.27))),
                           ("sling_pouch", Vector((0.07, -0.12, -0.46)), Vector(POUCH))):
        cam.location = pos
        cam.rotation_euler = (aim - pos).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, name + ".png")
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = sling()
    export(ob, "sling")
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)


if __name__ == "__main__":
    main()
