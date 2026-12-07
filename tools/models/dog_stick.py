"""Build Sammy's stick in Blender and export it to models/dog_stick.glb (pip install bpy):

    python tools/models/dog_stick.py [--preview DIR]

A dry branch about 46 cm long and 2.5 cm thick, a little bent, with the stub of a side twig; grey-brown bark,
rubbed off and chewed pale at both ends. It lies along X with its middle at the origin, its underside on
Z = 0 (the dog carries it across his mouth; it lies on the ground as it is).

The game's axes and size: metres, Z up."""
import math
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402
from smithy import export, finish, tube  # noqa: E402

LENGTH = 0.46
R = 0.0125


def bark(p, n=None):
    k = 0.75 + 0.35 * noise(p, 160.0, 2.2)
    c = [0.36 * k, 0.29 * k, 0.21 * k]
    worn = max(0.0, (abs(p.y) - LENGTH * 0.36) / (LENGTH * 0.14))         # chewed bare at the ends
    if noise(p, 70.0, 5.1) > 0.68:
        worn = max(worn, 0.6)
    worn = min(worn, 1.0)
    return [c[0] + (0.70 - c[0]) * worn, c[1] + (0.58 - c[1]) * worn, c[2] + (0.42 - c[2]) * worn]


def build():
    rings = []
    n = 14
    for i in range(n + 1):
        t = i / n
        y = (t - 0.5) * LENGTH
        r = R * (1.06 - 0.18 * t) * (0.9 if i in (0, n) else 1.0)
        rings.append((y, r, r * 0.92))
    stick = tube("stick", rings, 9, bark, axis="y")
    for v in stick.data.vertices:                      # a little bent, and knobbly
        t = v.co.y / LENGTH
        v.co.z += 0.018 * (1.0 - (2.0 * t) ** 2)
        v.co.x += 0.006 * math.sin(t * 7.0)
        v.co.x += (noise(v.co, 90.0, 1.3) - 0.5) * 0.003
    twig = tube("twig", [(0.0, R * 0.55, R * 0.5), (0.055, R * 0.35, R * 0.32), (0.06, R * 0.05, R * 0.05)], 6, bark, axis="y")
    twig.rotation_euler = (0.0, 0.0, math.radians(-48.0))
    twig.location = (0.004, 0.06, 0.017)
    bpy.context.view_layer.update()
    bpy.ops.object.select_all(action="DESELECT")
    twig.select_set(True)
    bpy.context.view_layer.objects.active = twig
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob = finish([stick, twig], "dog_stick")
    # along X, lying on the ground
    for v in ob.data.vertices:
        v.co.x, v.co.y = v.co.y, -v.co.x
    zmin = min(v.co.z for v in ob.data.vertices)
    for v in ob.data.vertices:
        v.co.z -= zmin
    return ob


def main():
    args = sys.argv[1:]
    kit.clear()
    ob = build()
    if "--preview" in args:
        from ores import preview
        preview(args[args.index("--preview") + 1], [ob])
    export(ob, "dog_stick")


if __name__ == "__main__":
    main()
