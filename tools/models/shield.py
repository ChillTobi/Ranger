"""Build the three shields in Blender and export them to models/shield_<kind>.glb (pip install bpy):

    python tools/models/shield.py [buckler round kite] [--preview DIR]

All three are boards of planks with iron on them:
  * buckler  a small round fist shield (0.42 m): a deep iron boss, an iron rim, and four iron plates from
             the boss to the rim like a cross, riveted; a wooden grip behind the boss.
  * round    the round shield (0.74 m) of planks, a little domed: an iron rim, an iron boss, two iron bands
             across the planks with rows of rivets; a grip behind the boss.
  * kite     a tall kite shield (0.62 m wide, 0.98 m long, rounded at the top, pointed below): an iron rim,
             an iron cross over its face, iron plates on its upper corners, rivets; two leather straps and a
             grip behind it for the forearm.

The game's axes and size: metres, Z up. The face of the shield looks to +Y (away from the one who holds it),
its back with the grip to -Y; the middle of the grip is at the origin's height, the board's centre at X 0."""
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

SPECS = {
    "buckler": dict(shape="round", r=0.21, thick=0.012, dome=0.020, planks=4, boss=0.070, boss_h=0.050,
                    rim=0.0070, plates="cross"),
    "round": dict(shape="round", r=0.37, thick=0.015, dome=0.030, planks=6, boss=0.085, boss_h=0.055,
                  rim=0.0085, plates="bands"),
    "kite": dict(shape="kite", w=0.62, top=0.40, bottom=-0.58, thick=0.016, dome=0.035, planks=5, boss=0.0,
                 rim=0.0090, plates="kite"),
}


# ====================================================================== the outline and the board
def outline(spec, n=160):
    """The edge of the board as points (x, z) going round, evenly spaced along it."""
    if spec["shape"] == "round":
        r = spec["r"]
        return [(r * math.cos(2 * math.pi * i / n), r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    w, top, bot = spec["w"] * 0.5, spec["top"], spec["bottom"]
    side = top - 0.18                       # where the straight sides begin to draw in to the point
    pts = []
    for k in range(41):                     # the top: a low arch from the right corner to the left
        t = k / 40.0
        x = w * (1.0 - 2.0 * t)
        pts.append((x * (1.0 - 0.06 * (abs(x) / w) ** 8), top + 0.035 * (1.0 - (x / w) ** 2) - 0.02 * (abs(x) / w) ** 6))
    for k in range(1, 61):                  # down the left side to the point
        t = k / 60.0
        z = side - (side - bot) * t
        u = (side - z) / (side - bot)
        pts.append((-w * (1.0 - u ** 1.9) ** 0.62, z))
    for k in range(59, 0, -1):              # and up the right side
        t = k / 60.0
        z = side - (side - bot) * t
        u = (side - z) / (side - bot)
        pts.append((w * (1.0 - u ** 1.9) ** 0.62, z))
    pts.append((w, side + 0.09))
    # evenly along the edge
    L = [0.0]
    for a, b in zip(pts, pts[1:] + pts[:1]):
        L.append(L[-1] + math.dist(a, b))
    out, j = [], 0
    for i in range(n):
        s = L[-1] * i / n
        while L[j + 1] < s:
            j += 1
        a, b = pts[j], pts[(j + 1) % len(pts)]
        t = (s - L[j]) / max(1e-9, L[j + 1] - L[j])
        out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def centre_of(spec):
    return (0.0, 0.0) if spec["shape"] == "round" else (0.0, 0.02)


def surface_y(spec, x, z):
    """The front of the board at (x, z): domed towards +Y."""
    if spec["shape"] == "round":
        s2 = (x * x + z * z) / (spec["r"] ** 2)
    else:
        s2 = (x / (spec["w"] * 0.5)) ** 2                  # (a kite shield is bent round the arm, not domed)
    return spec["dome"] * (1.0 - min(1.0, s2))


def new_object(bm, name):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def board(spec):
    """The planks: a front and a back from rings drawn in from the edge, and the edge between them."""
    edge = outline(spec, 128)
    n = len(edge)
    cx, cz = centre_of(spec)
    K = 22
    th = spec["thick"]
    bm = bmesh.new()
    rows_f, rows_b = [], []
    for k in range(K + 1):
        s = (k / K) ** 0.8
        ring_f, ring_b = [], []
        for x, z in edge:
            px, pz = cx + (x - cx) * s, cz + (z - cz) * s
            y = surface_y(spec, px, pz)
            ring_f.append(bm.verts.new((px, y, pz)))
            ring_b.append(bm.verts.new((px, y - th, pz)))
        rows_f.append(ring_f)
        rows_b.append(ring_b)
    for rows, flip in ((rows_f, False), (rows_b, True)):
        for k in range(1, K + 1):
            a, b = rows[k - 1], rows[k]
            for i in range(n):
                j = (i + 1) % n
                if k == 1:
                    f = (a[i], b[i], b[j])
                else:
                    f = (a[i], b[i], b[j], a[j])
                bm.faces.new(f[::-1] if flip else f)
    a, b = rows_f[K], rows_b[K]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_object(bm, "board")


# ====================================================================== the iron
def strip(path, width, thick, name, wrap=False):
    """A flat band along a path of (point, outward normal) pairs: `width` across, `thick` off the surface.
    wrap: the band is closed into a ring."""
    bm = bmesh.new()
    rows = []
    for i, (p, nrm, side) in enumerate(path):
        p, nrm, side = Vector(p), Vector(nrm).normalized(), Vector(side).normalized()
        h = side * (width * 0.5)
        q = [p - h, p + h, p + h + nrm * thick, p - h + nrm * thick]
        # the edges of the band rounded a little: its top a touch narrower
        q[2] = q[2] - side * thick * 0.4
        q[3] = q[3] + side * thick * 0.4
        rows.append([bm.verts.new(v) for v in q])
    m = len(rows)
    for i in range(m if wrap else m - 1):
        a, b = rows[i], rows[(i + 1) % m]
        for j in range(4):
            bm.faces.new((a[j], a[(j + 1) % 4], b[(j + 1) % 4], b[j]))
    if not wrap:
        bm.faces.new(list(reversed(rows[0])))
        bm.faces.new(rows[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_object(bm, name)


def normal_at(spec, x, z):
    e = 0.002
    dx = (surface_y(spec, x + e, z) - surface_y(spec, x - e, z)) / (2 * e)
    dz = (surface_y(spec, x, z + e) - surface_y(spec, x, z - e)) / (2 * e)
    return Vector((-dx, 1.0, -dz)).normalized()


def on_face(spec, x, z, lift=0.0):
    return Vector((x, surface_y(spec, x, z) + lift, z))


def rim(spec):
    """The iron round the edge: a band over the edge, lapping onto the face and the back."""
    edge = outline(spec, 200)
    n = len(edge)
    th, r = spec["thick"], spec["rim"]
    bm = bmesh.new()
    rings = []
    cx, cz = centre_of(spec)
    for i in range(n):
        x, z = edge[i]
        x0, z0 = edge[i - 1]
        x1, z1 = edge[(i + 1) % n]
        tx, tz = x1 - x0, z1 - z0
        ox, oz = tz, -tx                                    # (outwards: the outline goes round anticlockwise)
        if (x - cx) * ox + (z - cz) * oz < 0:
            ox, oz = -ox, -oz
        L = math.hypot(ox, oz)
        ox, oz = ox / L, oz / L
        y = surface_y(spec, x, z)
        lap = r * 1.4                                        # how far it reaches in over the face and the back
        ring = []
        # front lap, round the edge, back lap: (inward distance, offset from the surface)
        for d, o in [(lap, 0.0006), (lap * 0.6, 0.0026), (0.0, 0.0032)]:
            ring.append((x - ox * d, y + o, z - oz * d))
        for a in (0.35, 0.5, 0.65):
            ring.append((x + ox * 0.0034 * math.sin(math.pi * a), y - th * a, z + oz * 0.0034 * math.sin(math.pi * a)))
        for d, o in [(0.0, -0.0032), (lap * 0.6, -0.0026), (lap, -0.0006)]:
            ring.append((x - ox * d, y - th + o, z - oz * d))
        rings.append([bm.verts.new(v) for v in ring])
    m = len(rings[0])
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(m - 1):
            bm.faces.new((a[j], a[j + 1], b[j + 1], b[j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_object(bm, "rim")


def boss(spec):
    """The iron boss over the hand: a dome on a flat round flange."""
    R, H = spec["boss"], spec["boss_h"]
    y0 = surface_y(spec, 0.0, 0.0)
    bm = bmesh.new()
    segs, rings_ = 40, 14
    rows = []
    prof = [(R, 0.0), (R, 0.0035)]                           # the flange: flat, then the dome rises from it
    rd = R * 0.70
    for k in range(rings_ + 1):
        a = (math.pi * 0.5) * k / rings_
        prof.append((rd * math.cos(a) * (1.0 + 0.06 * math.sin(2 * a)), 0.0035 + (H - 0.0035) * math.sin(a) ** 0.85))
    for r, h in prof:
        rows.append([bm.verts.new((r * math.cos(2 * math.pi * i / segs), y0 + h, r * math.sin(2 * math.pi * i / segs)))
                     for i in range(segs)])
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = new_object(bm, "boss")
    out = [ob]
    for i in range(10):                                      # rivets round the flange
        a = 2 * math.pi * (i + 0.5) / 10
        out.append(rivet(spec, R * 0.86 * math.cos(a), R * 0.86 * math.sin(a), 0.0035))
    return out


def rivet(spec, x, z, lift=0.0, r=0.0055):
    p = on_face(spec, x, z, lift)
    ob = kit.blob(tuple(p), (r, r * 0.55, r), segs=10, rings=6)
    return ob


def band(spec, a, b, width, n=40, rivets=0, skip=None):
    """An iron band over the face from a=(x, z) to b, following the dome; rivets along it."""
    path = []
    d = Vector((b[0] - a[0], 0.0, b[1] - a[1])).normalized()
    for i in range(n + 1):
        t = i / n
        x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        nrm = normal_at(spec, x, z)
        side = nrm.cross(d)
        path.append((on_face(spec, x, z, 0.0004), nrm, side))
    out = [strip(path, width, 0.0030, "band")]
    for i in range(rivets):
        t = (i + 0.5) / rivets
        x, z = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
        if skip and skip(x, z):
            continue
        out.append(rivet(spec, x, z, 0.0030))
    return out


def plate(spec, pts, name="plate"):
    """A flat iron plate laid on the face: an outline of (x, z) points, filled, 2.5 mm thick."""
    bm = bmesh.new()
    cx = sum(p[0] for p in pts) / len(pts)
    cz = sum(p[1] for p in pts) / len(pts)
    K = 6
    rows_f, rows_b = [], []
    for k in range(K + 1):
        s = k / K
        rf, rb = [], []
        for x, z in pts:
            px, pz = cx + (x - cx) * s, cz + (z - cz) * s
            y = surface_y(spec, px, pz)
            rf.append(bm.verts.new((px, y + 0.0028 - 0.0008 * s ** 4, pz)))
            rb.append(bm.verts.new((px, y - 0.0004, pz)))
        rows_f.append(rf)
        rows_b.append(rb)
    n = len(pts)
    for rows, flip in ((rows_f, False), (rows_b, True)):
        for k in range(1, K + 1):
            a, b = rows[k - 1], rows[k]
            for i in range(n):
                j = (i + 1) % n
                f = (a[i], b[i], b[j]) if k == 1 else (a[i], b[i], b[j], a[j])
                bm.faces.new(f[::-1] if flip else f)
    a, b = rows_f[K], rows_b[K]
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((a[i], b[i], b[j], a[j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return new_object(bm, name)


# ====================================================================== the back
def grip(spec, length, z=0.0):
    """A wooden handle across the back (horizontal, along X), on two blocks."""
    th = spec["thick"]
    y = surface_y(spec, 0.0, z) - th
    out = []
    pts = []
    n = 16
    for i in range(n + 1):
        t = i / n
        x = -length * 0.5 + length * t
        bow = 0.030 * math.sin(math.pi * t) ** 0.5
        pts.append(((x, y - 0.010 - bow, z), Vector((0, -1, 0)), Vector((0, 0, 1))))
    g = strip(pts, 0.030, 0.020, "grip")
    out.append(g)
    return out


def strap(spec, x0, x1, z, name="strap"):
    """A leather strap across the back for the forearm, standing off it in a loop."""
    th = spec["thick"]
    pts = []
    n = 14
    for i in range(n + 1):
        t = i / n
        x = x0 + (x1 - x0) * t
        y = surface_y(spec, x, z) - th - 0.004 - 0.045 * math.sin(math.pi * t) ** 0.7
        pts.append(((x, y, z), Vector((0, -1, 0)), Vector((0, 0, 1))))
    return [strip(pts, 0.034, 0.004, name)]


# ====================================================================== the three shields
def build(kind):
    spec = SPECS[kind]
    parts = {"wood": [], "iron": [], "leather": [], "handle": []}
    parts["wood"].append(board(spec))
    parts["iron"].append(rim(spec))
    if spec["plates"] == "cross":                           # the buckler: four plates from the boss to the rim
        r = spec["r"]
        for k in range(4):
            a = math.pi * 0.25 + k * math.pi * 0.5
            ca, sa = math.cos(a), math.sin(a)
            ax, az = -sa, ca
            pts = []
            for t, hw in ((0.25, 0.020), (0.55, 0.026), (0.93, 0.034)):
                pts.append((ca * r * t + ax * hw, sa * r * t + az * hw))
            for t, hw in ((0.93, 0.034), (0.55, 0.026), (0.25, 0.020)):
                pts.append((ca * r * t - ax * hw, sa * r * t - az * hw))
            pts = [pts[0], pts[1], pts[2], pts[3], pts[4], pts[5]]
            parts["iron"].append(plate(spec, pts))
            for t in (0.48, 0.80):
                parts["iron"].append(rivet(spec, ca * r * t, sa * r * t, 0.0028, 0.0045))
        parts["iron"] += boss(spec)
        parts["handle"] += grip(spec, 0.13)
    elif spec["plates"] == "bands":                         # the round shield: two bands across its planks
        r = spec["r"]
        for z in (-0.17, 0.17):
            half = math.sqrt(r * r - z * z) - 0.004
            parts["iron"] += band(spec, (-half, z), (half, z), 0.040, n=48, rivets=9,
                                  skip=lambda x, z_: abs(x) < spec["boss"] * 1.05)
        parts["iron"] += boss(spec)
        parts["handle"] += grip(spec, 0.16)
        for k in range(16):                                 # rivets through the rim
            a = 2 * math.pi * (k + 0.25) / 16
            parts["iron"].append(rivet(spec, (r - 0.007) * math.cos(a), (r - 0.007) * math.sin(a), 0.0030, 0.0042))
    else:                                                   # the kite: an iron cross and plates in its corners
        w, top, bot = spec["w"] * 0.5, spec["top"], spec["bottom"]
        parts["iron"] += band(spec, (0.0, top + 0.02), (0.0, bot + 0.04), 0.050, n=60, rivets=11,
                              skip=lambda x, z: abs(z - 0.10) < 0.03)
        zc = 0.10
        parts["iron"] += band(spec, (-w + 0.008, zc), (w - 0.008, zc), 0.050, n=48, rivets=8,
                              skip=lambda x, z: abs(x) < 0.03)
        # a square iron plate over the crossing, with a rivet in each corner and one in the middle
        q = 0.045
        parts["iron"].append(plate(spec, [(-q, zc - q), (q, zc - q), (q, zc + q), (-q, zc + q)], "crossing"))
        for sx in (-1, 1):
            for sz in (-1, 1):
                parts["iron"].append(rivet(spec, sx * q * 0.68, zc + sz * q * 0.68, 0.0055, 0.0050))
        parts["iron"].append(rivet(spec, 0.0, zc, 0.0055, 0.0075))
        for sx in (-1.0, 1.0):                              # the upper corners
            pts = [(sx * (w - 0.002), top - 0.135), (sx * (w - 0.002), top - 0.005),
                   (sx * (w - 0.135), top + 0.020), (sx * (w - 0.16), top - 0.02), (sx * (w - 0.04), top - 0.10)]
            if sx < 0:
                pts = pts[::-1]
            parts["iron"].append(plate(spec, pts, "corner"))
            for x, z in ((sx * (w - 0.040), top - 0.035), (sx * (w - 0.095), top - 0.010), (sx * (w - 0.035), top - 0.090)):
                parts["iron"].append(rivet(spec, x, z, 0.0028, 0.0045))
        parts["leather"] += strap(spec, -0.14, 0.14, 0.17)
        parts["leather"] += strap(spec, -0.10, 0.10, -0.10)
        parts["handle"] += grip(spec, 0.12, 0.0)
    for k, obs in parts.items():
        for ob in obs:
            paint(ob, k, spec)
    obs = [ob for obs in parts.values() for ob in obs]
    for ob in obs:
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        if ob.name.startswith(("board", "Sphere", "boss")):
            bpy.ops.object.shade_smooth()
        else:
            bpy.ops.object.shade_flat()
    return kit._join(obs, "Shield_" + kind)


def paint(ob, kind, spec):
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    mw = ob.matrix_world
    if spec["shape"] == "round":
        half = spec["r"]
    else:
        half = spec["w"] * 0.5
    pw = 2.0 * half / spec["planks"]
    for v in me.vertices:
        p = mw @ v.co
        if kind == "wood":
            i = int((p.x + half) // pw)
            f = ((p.x + half) / pw) - i                     # where across its plank
            tone = (0.92, 1.06, 0.98, 1.10, 0.95, 1.03, 0.90)[i % 7]
            grain = 0.5 + 0.5 * math.sin(p.z * 120.0 + 7.0 * noise(p, 18.0, i * 3.1) + p.x * 40.0)
            k = tone * (0.86 + 0.14 * grain + 0.08 * noise(p, 60.0, 2.2 + i))
            c = (0.50 * k, 0.35 * k, 0.21 * k)              # oak, oiled and darkened with age
            seam = min(f, 1.0 - f) * pw
            if seam < 0.003:                                # the seams between the planks
                c = (c[0] * 0.45, c[1] * 0.42, c[2] * 0.40)
            elif seam < 0.006:
                c = (c[0] * 0.78, c[1] * 0.76, c[2] * 0.75)
            if p.y < surface_y(spec, p.x, p.z) - spec["thick"] * 0.5:
                c = (c[0] * 0.86, c[1] * 0.84, c[2] * 0.82)  # the back, rougher and not oiled
            dent = noise(p, 140.0, 5.5)
            if dent > 0.70:                                  # knocks and scars from blows
                c = (c[0] * 0.80, c[1] * 0.78, c[2] * 0.76)
        elif kind == "iron":
            n1, n2 = noise(p, 70.0, 1.7), noise(p, 400.0, 4.3)
            b = 0.25 + 0.09 * n1
            c = (b * (0.98 + 0.12 * n2), b * (0.98 + 0.05 * n2), b * (1.02 - 0.05 * n2))
            if n1 > 0.62:                                    # rust in the hollows
                k = min(1.0, (n1 - 0.62) * 4.0)
                c = (c[0] * (1.0 + 0.45 * k), c[1] * (1.0 + 0.10 * k), c[2] * (1.0 - 0.25 * k))
        elif kind == "leather":
            k = 0.85 + 0.2 * noise(p, 300.0, 8.8)
            c = (0.34 * k, 0.21 * k, 0.12 * k)
        else:
            k = 0.85 + 0.2 * noise(p, 200.0, 6.1)
            c = (0.42 * k, 0.29 * k, 0.17 * k)              # the grip: ash, wrapped and dark from the hand
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)


def preview(folder, kind, ob):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 500, 500
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.22, 0.26, 0.22, 1.0)
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(-60), math.radians(20), math.radians(-20)), "XYZ")
    sc.collection.objects.link(sun)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    for label, pos in (("front", (0.55, 2.0, 0.35)), ("back", (-0.6, -2.0, 0.3))):
        cam.location = pos
        cam.rotation_euler = (Vector((0.0, 0.0, -0.03)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "shield_%s_%s.png" % (kind, label))
        bpy.ops.render.render(write_still=True)


def main():
    args = sys.argv[1:]
    folder = None
    if "--preview" in args:
        i = args.index("--preview")
        folder = args[i + 1]
        del args[i:i + 2]
    for kind in args or list(SPECS):
        kit.clear()
        ob = build(kind)
        out = os.path.join(kit.ROOT, "models", "shield_%s.glb" % kind)
        if folder:
            preview(folder, kind, ob)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                                  export_vertex_color="ACTIVE", export_all_vertex_colors=False)
        lo, hi = Vector(ob.bound_box[0]), Vector(ob.bound_box[6])
        print("shield_%s.glb: %d triangles, %.2f x %.2f m -> %s" % (
            kind, sum(len(p.vertices) - 2 for p in ob.data.polygons), hi.x - lo.x, hi.z - lo.z, out))


if __name__ == "__main__":
    main()
