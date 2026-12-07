"""Build the musket and its ammunition in Blender and export them (pip install bpy):

    python tools/models/musket.py [--preview DIR]

    models/musket.glb       a flintlock musket, 1.45 m: a long iron barrel, round towards the muzzle and
                            eight-sided at the breech, held by two iron bands in a stock of walnut; the lock on
                            the right side (lock plate, the cock with its flint, the frizzen over the pan), a
                            brass trigger guard and butt plate, a wooden ramrod with an iron tip under the
                            barrel in three brass pipes; a blade sight at the muzzle.
    models/powder_horn.glb  black powder: a cow's horn, polished, stopped with a wooden plug, a brass cap on
                            the spout, a leather cord.
    models/bullets.glb      lead bullets: a little heap of round lead balls, dull grey, each with the stub of
                            the mould's sprue.

The game's axes and size: metres, Z up. The musket's barrel runs along +Y (the muzzle forward), the lock on
its right (+X); the origin is the wrist of the stock, where the right hand holds it behind the trigger.
The small things lie on the ground at the origin."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

BREECH, MUZZLE = 0.06, 1.06           # the barrel, along Y
BORE_Z = 0.036                        # the barrel's axis above the wrist
BUTT = -0.40


def obj(bm, name):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def loft(rings, name, cap=True):
    """A body through rings of points (all rings the same number of points)."""
    bm = bmesh.new()
    rows = [[bm.verts.new(p) for p in r] for r in rings]
    m = len(rows[0])
    for a, b in zip(rows[:-1], rows[1:]):
        for j in range(m):
            bm.faces.new((a[j], a[(j + 1) % m], b[(j + 1) % m], b[j]))
    if cap:
        bm.faces.new(list(reversed(rows[0])))
        bm.faces.new(rows[-1])
    return obj(bm, name)


def ring_round(y, cx, cz, rx, rz, n=16, flat=0.0):
    """A ring across Y: an ellipse, or (flat > 0) a polygon of n sides with its corners cut that much."""
    out = []
    for i in range(n):
        a = 2.0 * math.pi * (i + 0.5) / n
        out.append((cx + rx * math.cos(a), y, cz + rz * math.sin(a)))
    return out


def ring_box(y, hw, top, bot, r=0.006, n=4):
    """A ring across Y round a box with rounded corners: half width, top and bottom (Z)."""
    r = min(r, hw * 0.95, (top - bot) * 0.45)
    pts = []
    cz = 0.5 * (top + bot)
    hz = 0.5 * (top - bot)
    for qx, qz, a0 in ((1, 1, 0.0), (-1, 1, 90.0), (-1, -1, 180.0), (1, -1, 270.0)):
        ccx, ccz = qx * (hw - r), cz + qz * (hz - r)
        for k in range(n + 1):
            a = math.radians(a0 + 90.0 * k / n)
            pts.append((ccx + r * math.cos(a), y, ccz + r * math.sin(a)))
    return pts


# ====================================================================== the musket
def barrel():
    rings = []
    for k in range(29):
        t = k / 28.0
        y = BREECH + (MUZZLE - BREECH) * t
        r = 0.0150 - 0.0036 * t ** 0.7
        if t < 0.30:                                         # eight-sided at the breech
            rings.append(ring_round(y, 0.0, BORE_Z, r * 1.04, r * 1.04, 8))
            if k == 8:
                rings.append(ring_round(y + 0.002, 0.0, BORE_Z, r * 1.08, r * 1.08, 8))
        else:
            pts = ring_round(y, 0.0, BORE_Z, r, r, 8)
            # (the same eight points, but pushed out round: the round part)
            pts = [(p[0] * 1.0, p[1], p[2]) for p in pts]
            rings.append(pts)
    b = loft(rings, "barrel")
    out = [b]
    # the muzzle: a dark ring for the bore
    bm = bmesh.new()
    n = 16
    r_out, r_in = 0.0108, 0.0072
    a = [bm.verts.new((r_out * math.cos(2 * math.pi * i / n), MUZZLE + 0.0005, BORE_Z + r_out * math.sin(2 * math.pi * i / n))) for i in range(n)]
    c = [bm.verts.new((r_in * math.cos(2 * math.pi * i / n), MUZZLE + 0.0008, BORE_Z + r_in * math.sin(2 * math.pi * i / n))) for i in range(n)]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], a[j], c[j], c[i]))
    bm.faces.new(list(reversed(c)))
    out.append(obj(bm, "bore"))
    # the sights: a blade at the muzzle, a notch at the breech
    out.append(box((0.0, MUZZLE - 0.030, BORE_Z + 0.0125), (0.0012, 0.012, 0.0045), "sight"))
    for s in (-1, 1):
        out.append(box((s * 0.0030, BREECH + 0.14, BORE_Z + 0.0160), (0.0018, 0.004, 0.0035), "sight"))
    # the tang: a strap of the breech lying back along the wrist
    out.append(box((0.0, BREECH - 0.040, BORE_Z - 0.006), (0.0055, 0.036, 0.0030), "tang"))
    return out


def box(c, h, name):
    bpy.ops.mesh.primitive_cube_add(size=2.0, location=c)
    ob = bpy.context.active_object
    ob.scale = h
    ob.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return ob


def stock():
    """The walnut stock: the fore-end under the barrel, the lock's wide part, the narrow wrist and the butt
    that drops and deepens to the butt plate."""
    secs = []
    # (y, half width, top, bottom)
    keys = [(BUTT, 0.0215, -0.030, -0.162), (BUTT + 0.06, 0.0215, -0.024, -0.150), (BUTT + 0.16, 0.0195, -0.014, -0.118),
            (BUTT + 0.26, 0.0170, -0.004, -0.078), (-0.10, 0.0150, 0.006, -0.044), (-0.04, 0.0135, 0.014, -0.032),
            (0.02, 0.0150, 0.024, -0.026), (0.07, 0.0215, 0.030, -0.024), (0.17, 0.0210, 0.030, -0.018),
            (0.23, 0.0175, 0.029, 0.002), (0.40, 0.0160, 0.028, 0.006), (0.70, 0.0150, 0.027, 0.009),
            (0.94, 0.0140, 0.026, 0.011), (0.955, 0.0128, 0.025, 0.013)]

    def at(y):
        for (y0, *a), (y1, *b) in zip(keys[:-1], keys[1:]):
            if y0 <= y <= y1:
                t = (y - y0) / (y1 - y0)
                t = t * t * (3 - 2 * t)
                return [p + (q - p) * t for p, q in zip(a, b)]
        return keys[-1][1:]
    n = 70
    for k in range(n + 1):
        y = BUTT + (keys[-1][0] - BUTT) * k / n
        hw, top, bot = at(y)
        if y > 0.10:                            # the fore-end holds the barrel in a channel: lower in the middle
            top = min(top, BORE_Z - 0.006)
        secs.append(ring_box(y, hw, top, bot, 0.0075))
    st = loft(secs, "stock")
    return [st]


def lock():
    """On the right side: the lock plate, the cock with the flint in its jaws, the frizzen over the pan."""
    x = 0.0215
    out = [box((x + 0.0012, 0.105, 0.012), (0.0016, 0.052, 0.0105), "lockplate")]
    # the pan and the frizzen standing over it
    out.append(box((x + 0.006, 0.118, 0.026), (0.006, 0.010, 0.0025), "pan"))
    out.append(box((x + 0.007, 0.124, 0.038), (0.0050, 0.0020, 0.0115), "frizzen"))
    # the cock: a curved neck from its pivot, jaws, and a dark flint
    pts = [(0.072, 0.010), (0.070, 0.022), (0.074, 0.034), (0.084, 0.042), (0.094, 0.044)]
    for (y0, z0), (y1, z1) in zip(pts[:-1], pts[1:]):
        c = ((y0 + y1) * 0.5, (z0 + z1) * 0.5)
        ln = math.hypot(y1 - y0, z1 - z0)
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=(x + 0.005, c[0], c[1]))
        ob = bpy.context.active_object
        ob.scale = (0.0028, ln * 0.6, 0.0032)
        ob.rotation_euler = (math.atan2(z1 - z0, y1 - y0), 0.0, 0.0)
        ob.name = "cock"
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        out.append(ob)
    out.append(box((x + 0.005, 0.090, 0.050), (0.0032, 0.0050, 0.0030), "cock"))       # the upper jaw
    out.append(box((x + 0.005, 0.101, 0.046), (0.0026, 0.0045, 0.0030), "flint"))
    for p in ((0.072, 0.010), (0.130, 0.006)):                                     # screws
        out.append(kit.blob((x + 0.0030, p[0], p[1]), (0.0018, 0.0040, 0.0040), segs=10, rings=6))
        out[-1].name = "screw"
    # the side plate on the left, opposite the lock
    out.append(box((-x - 0.0008, 0.090, 0.008), (0.0010, 0.040, 0.0060), "sideplate"))
    return out


def furniture():
    """Brass: the trigger guard and the butt plate; the trigger; iron bands; the ramrod in its pipes."""
    out = []
    # the trigger guard: a bow of brass under the wrist
    pts = []
    for k in range(13):
        t = k / 12.0
        y = -0.045 + 0.115 * t
        z = -0.030 - 0.026 * math.sin(math.pi * min(1.0, t * 1.3)) ** 0.8 if t < 0.77 else -0.030 + 0.004 * (t - 0.77)
        pts.append((y, z))
    for (y0, z0), (y1, z1) in zip(pts[:-1], pts[1:]):
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0.0, (y0 + y1) * 0.5, (z0 + z1) * 0.5))
        ob = bpy.context.active_object
        ob.scale = (0.0042, math.hypot(y1 - y0, z1 - z0) * 0.58, 0.0016)
        ob.rotation_euler = (math.atan2(z1 - z0, y1 - y0), 0.0, 0.0)
        ob.name = "brass"
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        out.append(ob)
    out.append(box((0.0, 0.012, -0.036), (0.0016, 0.0022, 0.010), "trigger"))
    # the butt plate
    out.append(loft([ring_box(BUTT - 0.004, 0.0225, -0.028, -0.164, 0.0075), ring_box(BUTT + 0.002, 0.0225, -0.028, -0.164, 0.0075)],
                    "buttplate"))
    for y, w in ((0.47, 0.006), (0.80, 0.006)):           # the iron bands round barrel and fore-end
        rr = 0.0175
        out.append(loft([ring_round(y - w, 0.0, 0.020, rr, 0.020, 18), ring_round(y + w, 0.0, 0.020, rr, 0.020, 18)], "band"))
    # the ramrod under the barrel, in three brass pipes
    out.append(loft([ring_round(0.16, 0.0, 0.002, 0.0042, 0.0042, 10), ring_round(1.03, 0.0, 0.004, 0.0040, 0.0040, 10)], "ramrod"))
    out.append(loft([ring_round(1.03, 0.0, 0.004, 0.0048, 0.0048, 10), ring_round(1.045, 0.0, 0.004, 0.0048, 0.0048, 10)], "rodtip"))
    for y in (0.34, 0.64, 0.92):
        out.append(loft([ring_round(y - 0.012, 0.0, 0.002, 0.0062, 0.0062, 12), ring_round(y + 0.012, 0.0, 0.002, 0.0062, 0.0062, 12)], "pipe"))
    return out


def paint(ob, kind):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        p = v.co
        if kind == "walnut":
            grain = 0.5 + 0.5 * math.sin(p.y * 160.0 + 8.0 * noise(p, 30.0, 1.3) + p.z * 90.0)
            k = 0.82 + 0.16 * grain + 0.10 * noise(p, 120.0, 2.1)
            c = (0.36 * k, 0.21 * k, 0.12 * k)
            if -0.11 < p.y < 0.02 and p.z < 0.0:
                c = (c[0] * 0.86, c[1] * 0.85, c[2] * 0.84)    # the wrist, darkened by the hand
        elif kind == "iron":
            n1 = noise(p, 90.0, 3.3)
            b = 0.20 + 0.07 * n1
            c = (b * 0.96, b * 0.98, b * 1.04)
            if p.y > MUZZLE - 0.004:
                c = (c[0] * 0.8, c[1] * 0.8, c[2] * 0.8)
        elif kind == "bore":
            c = (0.03, 0.03, 0.03)
        elif kind == "brass":
            k = 0.88 + 0.16 * noise(p, 200.0, 5.1)
            c = (0.66 * k, 0.48 * k, 0.20 * k)
        elif kind == "flint":
            c = (0.22, 0.20, 0.18)
        elif kind == "ramrod":
            k = 0.9 + 0.1 * noise(p, 300.0, 7.7)
            c = (0.52 * k, 0.40 * k, 0.26 * k)
        elif kind == "horn":
            # a cow's horn: creamy at the wide end, through amber to dark at the tip; bands where it grew
            t = max(0.0, min(1.0, (p.x + 0.11) / 0.22))
            base = (0.80 - 0.50 * t, 0.70 - 0.48 * t, 0.50 - 0.38 * t)
            k = 0.92 + 0.10 * math.sin(p.x * 260.0 + 3.0 * noise(p, 40.0, 1.1))
            c = (base[0] * k, base[1] * k, base[2] * k)
        elif kind == "plug":
            c = (0.46, 0.33, 0.20)
        elif kind == "leather":
            k = 0.88 + 0.14 * noise(p, 300.0, 2.8)
            c = (0.30 * k, 0.19 * k, 0.11 * k)
        else:                                           # lead
            k = 0.90 + 0.14 * noise(p, 500.0, 4.4)
            c = (0.42 * k, 0.43 * k, 0.45 * k)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def finish(parts, name, smooth=()):
    obs = []
    for kind, lst in parts.items():
        for ob in lst:
            paint(ob, kind)
            bpy.ops.object.select_all(action="DESELECT")
            ob.select_set(True)
            bpy.context.view_layer.objects.active = ob
            if kind in smooth:
                bpy.ops.object.shade_smooth()
            else:
                bpy.ops.object.shade_flat()
            obs.append(ob)
    return kit._join(obs, name)


def build_musket():
    b = barrel()
    iron = [o for o in b if o.name.startswith(("barrel", "sight", "tang"))]
    bore = [o for o in b if o.name.startswith("bore")]
    lk = lock()
    fu = furniture()
    parts = {"walnut": stock(), "iron": iron + [o for o in lk if not o.name.startswith("flint")]
             + [o for o in fu if o.name.startswith(("band", "rodtip", "trigger"))],
             "bore": bore, "flint": [o for o in lk if o.name.startswith("flint")],
             "brass": [o for o in fu if o.name.startswith(("brass", "buttplate", "pipe"))],
             "ramrod": [o for o in fu if o.name.startswith("ramrod")]}
    return finish(parts, "Musket", smooth=("walnut", "iron", "ramrod", "brass"))


def build_horn():
    """The powder horn lying on its side: the wide end at -X, curving up a little to the spout at +X."""
    rings = []
    n = 24
    for k in range(n + 1):
        t = k / n
        x = -0.11 + 0.22 * t
        r = 0.034 * (1.0 - t) ** 0.8 + 0.006
        z = 0.034 + 0.022 * t * t
        rings.append(ring_round(x, 0.0, z, r, r, 18))
    # (the rings were made across Y: turn them to lie across X)
    rings = [[(p[1], p[0], p[2]) for p in r] for r in rings]
    horn = loft(rings, "horn")
    plug = loft([[(p[1], p[0], p[2]) for p in ring_round(-0.112, 0.0, 0.034, 0.038, 0.038, 18)],
                 [(p[1], p[0], p[2]) for p in ring_round(-0.122, 0.0, 0.034, 0.036, 0.036, 18)]], "plug")
    cap = loft([[(p[1], p[0], p[2]) for p in ring_round(0.108, 0.0, 0.056, 0.008, 0.008, 12)],
                [(p[1], p[0], p[2]) for p in ring_round(0.124, 0.0, 0.057, 0.0075, 0.0075, 12)]], "cap")
    cord = []
    for k in range(10):
        t = k / 9.0
        x = -0.09 + 0.19 * t
        u = (x + 0.11) / 0.22                           # (on the horn's back: its axis and its radius there)
        top = 0.034 + 0.022 * u * u + 0.034 * (1.0 - u) ** 0.8 + 0.006
        cord.append(kit.blob((x, 0.0, top + 0.002 + 0.010 * math.sin(math.pi * t)), (0.010, 0.0035, 0.0035), segs=8, rings=5))
    return finish({"horn": [horn], "plug": [plug], "brass": [cap], "leather": cord}, "PowderHorn", smooth=("horn",))


def build_bullets():
    balls = []
    pos = [(0.0, 0.0), (0.019, 0.004), (-0.017, 0.008), (0.006, -0.018), (-0.010, -0.013), (0.020, -0.016),
           (-0.022, -0.006), (0.012, 0.020)]
    r = 0.0085
    for i, (x, y) in enumerate(pos):
        balls.append(kit.blob((x, y, r), (r, r, r), segs=14, rings=9))
        a = i * 1.7
        balls.append(kit.blob((x + math.cos(a) * r * 0.9, y + math.sin(a) * r * 0.9, r * 1.2), (0.0022, 0.0022, 0.0022), segs=6, rings=4))
    for k in range(3):                                   # and some on top
        x, y = pos[k]
        balls.append(kit.blob((x * 0.5 + 0.004, y * 0.5, r * 2.6), (r, r, r), segs=14, rings=9))
    return finish({"lead": balls}, "Bullets", smooth=("lead",))


def preview(folder, name, ob, views):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 640, 400
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.22, 0.26, 0.22, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.5
    sun.rotation_euler = Euler((math.radians(35), math.radians(25), math.radians(30)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos, at in views:
        cam.location = pos
        cam.rotation_euler = (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)


def export(ob, name):
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles -> %s" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons), out))


def main():
    args = sys.argv[1:]
    folder = args[args.index("--preview") + 1] if "--preview" in args else None
    for name, make, views in (
            ("musket", build_musket, (("right", (1.4, 0.33, 0.25), (0.0, 0.33, 0.0)),
                                      ("lock", (0.32, 0.02, 0.12), (0.0, 0.08, 0.0)),
                                      ("left", (-1.4, 0.33, 0.3), (0.0, 0.33, 0.0)))),
            ("powder_horn", build_horn, (("side", (0.15, -0.40, 0.20), (0.0, 0.0, 0.04)),)),
            ("bullets", build_bullets, (("top", (0.08, -0.12, 0.12), (0.0, 0.0, 0.008)),))):
        kit.clear()
        ob = make()
        if folder:
            preview(folder, name, ob, views)
        export(ob, name)


if __name__ == "__main__":
    main()
