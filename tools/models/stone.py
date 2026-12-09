"""Build the throwing stone in Blender and export it (pip install bpy):

    python tools/models/stone.py [--preview DIR]

    models/stone.glb    a stone that fits the hand, about 8 cm long: a water-worn cobble, a little flat,
                        grey with darker and paler speckles and a pale band of quartz across it. The
                        origin at its middle; its long side along Y.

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
from smithy import _mesh, export, paint  # noqa: E402


def stone():
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        # a cobble: longer than wide, flatter than wide, a little lopsided, with low dents and bumps
        k = 1.0 + 0.10 * (noise(p, 1.6, 3.0) - 0.5) + 0.04 * (noise(p, 4.0, 7.0) - 0.5)
        v.co = Vector((p.x * 0.031 * k, p.y * 0.040 * k * (1.0 + 0.08 * p.x), p.z * 0.024 * k))
    ob = _mesh(bm, "stone")
    for poly in ob.data.polygons:
        poly.use_smooth = True

    def f(p, n):
        k = 0.82 + 0.3 * noise(p, 120.0, 2.0)
        c = (0.38, 0.37, 0.34)
        if noise(p, 300.0, 5.0) > 0.66:
            c = (0.28, 0.27, 0.25)                       # dark speckles
        elif noise(p, 260.0, 9.0) > 0.70:
            c = (0.50, 0.49, 0.46)                       # pale speckles
        if abs(p.y * 0.8 + p.x * 0.5 - 0.004) < 0.0035 + 0.0015 * noise(p, 200.0, 4.0):
            c = (0.82, 0.80, 0.76)                       # a band of quartz
        return [c[0] * k, c[1] * k, c[2] * k]
    paint(ob, f)
    return ob


def preview(folder, ob):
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
    cam.data.clip_start = 0.005
    cam.data.lens = 50
    preview_material(ob)
    pos = Vector((0.11, -0.13, 0.10))
    cam.location = pos
    cam.rotation_euler = (Vector((0, 0, 0)) - pos).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = os.path.join(folder, "stone.png")
    bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = stone()
    export(ob, "stone")
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], ob)


if __name__ == "__main__":
    main()
