"""Build the rocks and boulders of the land in Blender and export them (pip install bpy):

    python tools/models/rocks.py
    python tools/models/rocks.py --preview DIR

    models/rock_1.glb .. rock_8.glb   a boulder: a lump of stone broken off along a few flat faces (the
                                      fractures, their edges a little chipped), lumpy elsewhere, the faint
                                      layers of the stone running across it at a slant, flattened beneath
                                      where it sits in the ground; in its colours the crevices darker, rain
                                      streaks running down its sides, pale crusts of lichen in patches, a
                                      rusty stain here and there

Each is about 2 across and 1.44 high, round the origin, as the game's own rock (meshgen.blob(1, 1, 0.72))
was: the game scales and turns it (vegetation.build_rocks, landmarks), lays the rock picture over it
(Mesh.box_uv) and tints it; its colours are multiplied in."""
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

STONE = (0.92, 0.90, 0.86)
LICHEN = (1.12, 1.10, 0.92)
RUST = (0.86, 0.66, 0.48)

# (seed, how many fractures, how lumpy, how much the layers show)
KINDS = [(3, 4, 0.16, 0.5), (8, 3, 0.20, 0.2), (14, 5, 0.12, 0.8), (21, 2, 0.22, 0.3),
         (27, 4, 0.14, 0.6), (33, 6, 0.10, 0.4), (40, 3, 0.18, 1.0), (52, 5, 0.15, 0.2)]


def rock(seed, cuts, lumpy, layers):
    rnd = random.Random(seed)
    off = Vector((rnd.uniform(-50, 50), rnd.uniform(-50, 50), rnd.uniform(-50, 50)))
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=5, radius=1.0)
    # the fractures: flat faces where it broke off, each at its own depth
    planes = []
    for _ in range(cuts + 2):
        n = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 0.7) + 0.2)).normalized()
        planes.append((n, rnd.uniform(0.42, 0.70)))
    tilt = Vector((rnd.gauss(0, 0.35), rnd.gauss(0, 0.35), 1.0)).normalized()
    stretch = Vector((rnd.uniform(0.9, 1.15), rnd.uniform(0.85, 1.05), 1.0))
    for v in bm.verts:
        p = v.co.copy()
        # lumps, large and small
        d = 1.0 + lumpy * noise.fractal(p * 0.9 + off, 0.8, 2.1, 4) * 1.1
        p *= d
        # the layers: shallow steps across it at a slant
        h = p.dot(tilt)
        step = (h * 6.0) % 1.0
        p += p.normalized() * layers * 0.018 * (step - 0.5)
        # the fractures (a little chipped: the plane wanders a bit)
        for n, o in planes:
            k = p.dot(n)
            lim = o + 0.02 * noise.noise(p * 6.0 + off)
            if k > lim:
                p -= n * (k - lim) * 0.985
        # flattened beneath
        if p.z < -0.78:
            p.z = -0.78 + (p.z + 0.78) * 0.25
        v.co = Vector((p.x * stretch.x, p.y * stretch.y, p.z * 0.72 * stretch.z))
    me = bpy.data.meshes.new("rock")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("rock", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    # down to a few hundred triangles; the flat faces come through it whole
    dec = ob.modifiers.new("dec", "DECIMATE")
    dec.ratio = 0.07
    bpy.ops.object.modifier_apply(modifier="dec")
    paint(ob, rnd, off)
    bpy.ops.object.shade_smooth()
    bpy.ops.object.shade_auto_smooth(angle=math.radians(38.0))
    return ob


def paint(ob, rnd, off):
    """Colours: darker in the crevices, rain streaks down the sides, lichen, a rust stain."""
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    cols = []
    for v in bm.verts:
        p = v.co
        n = v.normal
        nb = [e.other_vert(v).co for e in v.link_edges]
        avg = sum(nb, Vector()) / max(len(nb), 1)
        cav = max(-1.0, min(1.0, (avg - p).dot(n) * 9.0))         # >0 in a hollow, <0 on a ridge
        c = scale(STONE, 0.93 + 0.12 * noise.noise(p * 3.0 + off))
        c = scale(c, 1.0 - 0.30 * max(cav, 0.0) + 0.08 * max(-cav, 0.0))
        streak = noise.noise(Vector((p.x * 9.0, p.y * 9.0, p.z * 0.8)) + off)
        side = 1.0 - abs(n.z)
        if streak > 0.25:
            c = scale(c, 1.0 - 0.22 * side * min(1.0, (streak - 0.25) * 3.0))
        lich = noise.noise(p * 4.5 + off * 1.3)
        if lich > 0.30 and n.z > -0.2:
            c = mix(c, LICHEN, min(1.0, (lich - 0.30) * 3.5) * 0.7)
        rust = noise.noise(p * 2.2 - off)
        if rust > 0.45:
            c = mix(c, RUST, min(1.0, (rust - 0.45) * 3.0) * 0.5)
        cols.append(c)
    bm.free()
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for i, c in enumerate(cols):
        col.data[i].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    from previews import export, shoot
    for i, kind in enumerate(KINDS):
        kit.clear()
        ob = rock(*kind)
        if folder:
            shoot(folder, ob, "rock_%d" % (i + 1), (("side", (3.2, -3.6, 1.6), (0.0, 0.0, 0.0)),), size=(400, 300))
        export(ob, "rock_%d" % (i + 1))


if __name__ == "__main__":
    main()
