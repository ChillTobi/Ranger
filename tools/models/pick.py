"""Build the pick, a lump of iron ore and a cast iron bar in Blender and export them to models/pick.glb,
models/iron_ore.glb, models/iron_bar.glb and models/bronze_bar.glb (pip install bpy):

    python tools/models/pick.py [--preview DIR]

The pick: an ash haft about 70 cm long with a leather grip, and an iron head through its top, drawn out
into a long point in front and a short chisel edge behind, held to the haft by an iron collar and a
wedge. It is made in the frame of the woodsman's axe (the haft along +Y, the hand at the origin, the
point that strikes towards -Z), so it is held and swung like the axe.

The ore: a rough lump of red-brown iron stone, rusty and dull, with dark, shining flecks. The bar: an
ingot of grey cast iron, wider below than on top, its top rough and sunken from the mould.

The game's axes and size: metres, Z up."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

ASH = (0.62, 0.46, 0.28)
LEATHER = (0.30, 0.18, 0.09)
IRON = (0.30, 0.31, 0.33)
IRON_DARK = (0.19, 0.20, 0.22)
CAST = (0.36, 0.36, 0.37)
BRONZE = (0.70, 0.45, 0.22)
ORE = (0.44, 0.22, 0.13)


def _mesh(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def paint(ob, fn):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        c = fn(v.co, v.normal)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def wood(base):
    def f(p, n):
        grain = math.sin(math.atan2(p.z, p.x) * 9.0 + 3.0 * noise(p, 40.0, 1.3) + p.y * 4.0)
        k = 0.86 + 0.10 * grain + 0.08 * noise(p, 300.0, 5.0)
        return (base[0] * k, base[1] * k, base[2] * k)
    return f


def iron(base, wear_y=None):
    def f(p, n):
        k = 0.82 + 0.25 * noise(p, 180.0, 2.6)
        c = [base[0] * k, base[1] * k, base[2] * k]
        if noise(p, 70.0, 8.1) > 0.66:
            c = [c[0] * 1.10 + 0.05, c[1] * 0.85, c[2] * 0.70]               # rust
        if wear_y is not None and abs(p.z) > 0.10:
            c = [x * 1.45 + 0.06 for x in c]                                    # the points worn bright
        return c
    return f


def plain(base, amount=0.15, scale=200.0):
    def f(p, n):
        k = 1.0 - amount + amount * 2.0 * noise(p, scale, 2.0)
        return (base[0] * k, base[1] * k, base[2] * k)
    return f


def tube(name, rings, segs, fn):
    """A round body along Y from (y, rx, rz) rings, closed at both ends."""
    bm = bmesh.new()
    rows = []
    for y, rx, rz in rings:
        rows.append([bm.verts.new((rx * math.cos(2 * math.pi * i / segs), y, rz * math.sin(2 * math.pi * i / segs)))
                     for i in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def loft_z(name, sections, fn):
    """A body along Z from sections (z, cx, cy, hx, hy): rectangles of half sizes hx (across), hy (along the
    haft) round (cx, cy); a section with hx = hy = 0 is a point. Closed at both ends."""
    bm = bmesh.new()
    rows = []
    for z, cx, cy, hx, hy in sections:
        rows.append([bm.verts.new((cx + sx * hx, cy + sy * hy, z))
                     for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(rows[0][::-1])
    bm.faces.new(rows[-1])
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)
    paint(ob, fn)
    return ob


def build_pick():
    obs = []
    top = 0.555
    # the haft: thicker towards the head, a swell at the butt, oval across the swing
    obs.append(tube("haft", [(-0.165, 0.0150, 0.0195), (-0.150, 0.0160, 0.0205), (-0.120, 0.0138, 0.0180),
                             (0.20, 0.0130, 0.0168), (0.45, 0.0145, 0.0185), (top, 0.0150, 0.0190)], 12, wood(ASH)))
    # the leather grip round the hand
    obs.append(tube("grip", [(-0.120, 0.0152, 0.0192), (-0.115, 0.0160, 0.0200), (0.075, 0.0152, 0.0190),
                             (0.080, 0.0145, 0.0182)], 12, plain(LEATHER, 0.12)))
    # the iron collar under the head, and the wedge in the top of the haft
    y0 = 0.505
    obs.append(tube("collar", [(y0 - 0.032, 0.0160, 0.0205), (y0 - 0.030, 0.0185, 0.0228), (y0 - 0.012, 0.0185, 0.0228),
                               (y0 - 0.010, 0.0160, 0.0205)], 12, iron(IRON_DARK)))
    # the head: an eye round the haft, a long point forward (-Z, slightly curved back towards the hand)
    # and a short flat chisel behind (+Z)
    eye_hy = 0.026
    obs.append(loft_z("eye", [(-0.028, 0.0, y0 + 0.018, 0.020, eye_hy), (0.028, 0.0, y0 + 0.018, 0.020, eye_hy)],
                      iron(IRON)))
    point = [(-0.026, 0.0, y0 + 0.018, 0.017, 0.022), (-0.070, 0.0, y0 + 0.014, 0.014, 0.017),
             (-0.120, 0.0, y0 + 0.004, 0.011, 0.012), (-0.170, 0.0, y0 - 0.012, 0.007, 0.007),
             (-0.215, 0.0, y0 - 0.034, 0.0025, 0.0025), (-0.232, 0.0, y0 - 0.044, 0.0, 0.0)]
    obs.append(loft_z("point", point, iron(IRON, wear_y=True)))
    chisel = [(0.026, 0.0, y0 + 0.018, 0.017, 0.022), (0.060, 0.0, y0 + 0.014, 0.016, 0.016),
              (0.100, 0.0, y0 + 0.004, 0.020, 0.008), (0.122, 0.0, y0 - 0.004, 0.023, 0.0015)]
    obs.append(loft_z("chisel", chisel, iron(IRON, wear_y=True)))
    obs.append(loft_z("wedge", [(-0.004, 0.0, y0 + 0.044, 0.0035, 0.010), (0.004, 0.0, y0 + 0.044, 0.0035, 0.010)],
                      iron(IRON_DARK)))
    ob = kit._join(obs, "Pick")
    bpy.ops.object.shade_auto_smooth(angle=math.radians(35.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def build_ore():
    """A lump about 13 cm across, flatter than high, its bottom flat to lie on."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        p = v.co.copy()
        r = 1.0 + 0.30 * (noise(p, 1.6, 4.4) - 0.5) + 0.14 * (noise(p, 4.5, 9.1) - 0.5)
        # flat facets, like broken stone
        q = p * r
        v.co = (q.x * 0.068, q.y * 0.058, max(q.z, -0.55) * 0.044 + 0.024)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, "Ore")

    def f(p, n):
        k = 0.78 + 0.35 * noise(p, 90.0, 3.0)
        c = [ORE[0] * k, ORE[1] * k, ORE[2] * k]
        if noise(p, 160.0, 7.7) > 0.68:
            c = [0.16, 0.15, 0.16]                                    # dark, shining specks of the iron
        elif noise(p, 50.0, 1.9) > 0.62:
            c = [c[0] * 1.25 + 0.08, c[1] * 1.05 + 0.03, c[2] * 0.7]    # orange rust
        return c
    paint(ob, f)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    for poly in ob.data.polygons:
        poly.use_smooth = False
    return ob


def build_bar(name="Bar", base=CAST, bronze=False):
    """An ingot about 16 cm long: wider below, its top sunken and rough. Of iron, rust in places; of bronze,
    warm and golden-brown with spots of green patina."""
    hx0, hy0, hx1, hy1, h = 0.024, 0.082, 0.018, 0.074, 0.030
    bm = bmesh.new()
    n = 10
    grid = []
    for iy in range(n + 1):
        row = []
        for ix in range(5):
            u, v = ix / 4.0, iy / n
            x, y = -hx1 + 2 * hx1 * u, -hy1 + 2 * hy1 * v
            edge = min(u, 1 - u, v * n / 4.0, (1 - v) * n / 4.0)
            z = h - 0.004 * min(edge * 4.0, 1.0) + 0.0015 * (noise(Vector((x, y, 0.0)), 300.0, 2.0) - 0.5)
            row.append(bm.verts.new((x, y, z)))
        grid.append(row)
    for a, b in zip(grid[:-1], grid[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    ring_top = grid[0] + [r[4] for r in grid[1:]] + grid[n][::-1][1:] + [r[0] for r in grid[::-1][1:-1]]
    ring_bot = []
    for v in ring_top:
        x, y = v.co.x, v.co.y
        ring_bot.append(bm.verts.new((x * hx0 / hx1, y * hy0 / hy1, 0.0)))
    m = len(ring_top)
    for i in range(m):
        j = (i + 1) % m
        bm.faces.new((ring_top[i], ring_bot[i], ring_bot[j], ring_top[j]))
    bm.faces.new(ring_bot[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = _mesh(bm, name)

    def f(p, n_):
        k = 0.80 + 0.30 * noise(p, 250.0, 6.0)
        c = [base[0] * k, base[1] * k, base[2] * k]
        if p.z < 0.004:
            c = [x * 0.75 for x in c]
        if noise(p, 80.0, 3.3) > (0.80 if bronze else 0.72):
            c = [0.30, 0.50, 0.38] if bronze else [c[0] * 1.1 + 0.04, c[1] * 0.88, c[2] * 0.75]
        elif bronze and p.z > 0.024 and noise(p, 300.0, 9.0) > 0.6:
            c = [min(x * 1.35, 1.0) for x in c]                 # bright where it was rubbed
        return c
    paint(ob, f)
    for poly in ob.data.polygons:
        poly.use_smooth = False
    return ob


def preview(folder, obs):
    from mathutils import Euler, Vector
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 480, 360
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for ob in obs:
        preview_material(ob)
    views = {"Pick": (Vector((0.0, 0.2, 0.0)), (1.4, 0.3, 0.35)), "Ore": (Vector((0, 0, 0.02)), (0.25, -0.25, 0.2)),
             "Bar": (Vector((0, 0, 0.015)), (0.25, -0.25, 0.2)), "Bronze": (Vector((0, 0, 0.015)), (0.25, -0.25, 0.2))}
    for ob in obs:
        for o in obs:
            o.hide_render = o is not ob
        aim, pos = views[ob.name]
        cam.location = pos
        cam.rotation_euler = (aim - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s.png" % ob.name.lower())
        bpy.ops.render.render(write_still=True)


def export(ob, name):
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))


def main():
    args = sys.argv[1:]
    kit.clear()
    pick = build_pick()
    ore = build_ore()
    bar = build_bar()
    bronze = build_bar("Bronze", BRONZE, bronze=True)
    if "--preview" in args:
        preview(args[args.index("--preview") + 1], [pick, ore, bar, bronze])
    export(pick, "pick")
    export(ore, "iron_ore")
    export(bar, "iron_bar")
    export(bronze, "bronze_bar")


if __name__ == "__main__":
    main()
