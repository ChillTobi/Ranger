"""Build the game's animals in Blender and export them to models/ (pip install bpy):

    python tools/models/animals.py                        # all of them (and the farm's horses)
    python tools/models/animals.py wolf bear              # some of them
    python tools/models/animals.py --preview DIR wolf     # ... and pictures of each into DIR

wolf, fox, bear, warg, lion and Sammy the dog: built on the joints of their bodies in game/beasts.py; doe, stag, goat and the wild pigs
(boar, sow) on the deer's joints (game/animals.py: DEER_JOINTS, PIG_JOINTS); the squirrel on its own. Each
model's joints carry the game's joint names and lie where the game's joints lie, so the game moves the
model as it moved the body it used to build from code (filebody.py, mode "mapped"). The rabbit has a script
of its own (rabbit.py): it brings its own hop.
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from kit import blob, cone, curve_horn, tube  # noqa: E402
import bpy  # noqa: E402

from game.animals import DEER_JOINTS, PIG_JOINTS, SQUIRREL_JOINTS  # noqa: E402
from game.beasts import jaw_hinge  # noqa: E402
from game.beasts import BEAR_BODY, DOG_BODY, FOX_BODY, LION_BODY, WARG_BODY, WOLF_BODY, beast_joints  # noqa: E402

OUT = os.path.join(kit.ROOT, "models")


def mirror(f):
    """Parts made for one side (x > 0), and for the other."""
    return f(1.0) + f(-1.0)


def rings(seq, step=0.012, squash=1.0):
    """Ellipsoids along a list of rings (y, z, rx, rz): the body, neck, head and tail of a beast."""
    out = []
    for (y0, z0, rx0, rz0), (y1, z1, rx1, rz1) in zip(seq[:-1], seq[1:]):
        n = max(2, int(math.hypot(y1 - y0, z1 - z0) / step))
        for k in range(n + 1):
            t = k / n
            rx, rz = rx0 + (rx1 - rx0) * t, rz0 + (rz1 - rz0) * t
            ry = max(min(rx, rz) * 0.8, step * 1.2)
            out.append(blob((0.0, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t), (rx * squash, ry, rz), segs=16, rings=10))
    return out


def head_box(joints, b=None):
    """A test: is a point of the skin in the head (for the eyes, the nose: wholly with the head)?"""
    hy = dict((n, p) for n, _q, p in joints)["head"][1]
    return lambda co: co.y > hy + 0.01


def eye_frame_at(centre, look, r, s, tilt=12.0):
    """Where an eyeball of radius r at centre, looking along `look`, shows on the skin, and its almond: the long
    way (its outer corner back and `tilt` degrees up), the short way, and out."""
    n = math.sqrt(sum(v * v for v in look))
    w = tuple(v / n for v in look)
    front = tuple(centre[k] + w[k] * r for k in range(3))
    up = (-w[2] * w[0], -w[2] * w[1], 1.0 - w[2] * w[2])
    n = math.sqrt(sum(v * v for v in up))
    up = tuple(v / n for v in up)
    out = (s * w[1], -s * w[0], 0.0)                    # (towards the back of the head, on this side)
    n = math.sqrt(sum(v * v for v in out))
    out = tuple(v / n for v in out)
    t = math.radians(tilt)
    long = tuple(out[k] * math.cos(t) + up[k] * math.sin(t) for k in range(3))
    short = tuple(up[k] * math.cos(t) - out[k] * math.sin(t) for k in range(3))
    return dict(at=front, axes=(long, short, w), size=r, side=s)


def paint_eyes(c, at, iris, pupil=(0.42, 0.42), width=1.0, ahead=0.0):
    """Eyes that look alive: an almond-shaped opening with a dark rim (the lids), the iris filling it, darker
    under the upper lid, a pupil in the middle (round, or a slit: pupil = its half width and half height as
    parts of the almond's height), and a small bright catchlight. width: the almond longer (> 1) or rounder; ahead:
    the iris and the pupil a little towards the front corner and down (the eyes of a hunter look ahead)."""
    rim = (0.035, 0.028, 0.024)
    for f in at["eye_frames"]:
        e, (lo, sh, w), r = f["at"], f["axes"], f["size"]
        a, b = r * 1.05 * width, r * 0.66
        deep = r * 3.0                                  # (the curve of the eye does not matter)
        c.layer(rim, c.ellipse(e, (lo, sh, w), (a * 1.22, b * 1.38, deep), 0.82, 1.0))
        c.layer(iris, c.ellipse(e, (lo, sh, w), (a, b, deep), 0.86, 1.0))
        e = tuple(e[k] - lo[k] * a * ahead - sh[k] * b * ahead * 0.5 for k in range(3))     # (where it looks)
        dark = tuple(v * 0.55 for v in iris)
        top = tuple(e[k] + sh[k] * b * 0.85 for k in range(3))
        c.layer(dark, c.both(c.ellipse(top, (lo, sh, w), (a * 0.9, b * 0.55, deep), 0.5, 1.0),
                             c.ellipse(e, (lo, sh, w), (a, b, deep), 0.86, 1.0)), 0.8)
        c.layer((0.02, 0.015, 0.015), c.ellipse(e, (lo, sh, w), (b * pupil[0], b * pupil[1], deep), 0.75, 1.0))
        hi = tuple(e[k] + sh[k] * b * 0.30 - lo[k] * a * 0.22 for k in range(3))
        c.layer((0.92, 0.92, 0.90), c.ellipse(hi, (lo, sh, w), (b * 0.16, b * 0.16, deep), 0.5, 1.0), 0.9)


# ====================================================================== the mouth
# what the parts of the mouth are (the colour attribute "part": R the kind, G 1 if it goes with the lower jaw)
FUR, LINING, TONGUE, TOOTH = 0.2, 0.4, 0.6, 0.8


def _mark(ob, kind, jaw):
    a = ob.data.color_attributes.new("part", "FLOAT_COLOR", "POINT")
    for d in a.data:
        d.color = (kind, 1.0 if jaw else 0.0, 0.0, 1.0)
    return ob


def _mouth_line(head, hinge, hrx, hrz):
    """The line where the jaws meet: [(y, z of the line, half width of the jaw, depth of the lower jaw)], from
    the hinge to the chin."""
    pts = [(hinge[1], hinge[2], hrx * 0.55, hrz * 0.42)]
    for y, z, rx, rz in head[2:]:
        pts.append((y, z - rz * 0.70, rx * 0.64, rz * 1.05))
    y, z, w, d = pts[-1]
    pts[-1] = (y - w * 0.25, z, w * 0.75, d * 0.8)
    return pts


def _at(line, t):
    """The line at t (0 the hinge .. 1 the chin)."""
    n = len(line) - 1
    k = min(int(t * n), n - 1)
    u = t * n - k
    return tuple(a + (b - a) * u for a, b in zip(line[k], line[k + 1]))


def mouth_lips(head, hinge, hrx, hrz):
    """Points along the lips on each side (for the dark lips of the coat)."""
    line = _mouth_line(head, hinge, hrx, hrz)
    out = []
    for s in (1.0, -1.0):
        out.append([(s * _at(line, t)[2] * 0.98, _at(line, t)[0], _at(line, t)[1]) for t in (0.15, 0.4, 0.65, 0.85, 1.0)])
    return out


def mouth_parts(head, hinge, hrx, hrz, teeth=1.0):
    """The lower jaw (a rounded trough of fur, the tongue in it, its teeth), the lining of the upper jaw with its
    teeth, and the corners of the mouth (they stretch when it opens). Returns the parts and the chin."""
    import bmesh
    line = _mouth_line(head, hinge, hrx, hrz)
    parts = []
    # the lower jaw: rings along the line, each a U below it (the top is the floor of the mouth)
    bm = bmesh.new()
    rings_ = []
    n, seg = 14, 10
    for i in range(n + 1):
        t = i / n
        y, z, w, d = _at(line, t)
        k = 1.0 if t < 0.9 else 1.0 - (t - 0.9) / 0.1 * 0.55       # (rounded at the chin)
        rings_.append([bm.verts.new((w * k * math.cos(math.pi * j / seg), y + (0.0 if t < 1.0 else w * 0.15),
                                     z - 0.002 - d * k * math.sin(math.pi * j / seg))) for j in range(seg + 1)])
    for a, b_ in zip(rings_[:-1], rings_[1:]):
        for j in range(seg):
            bm.faces.new((a[j], a[j + 1], b_[j + 1], b_[j]))
        bm.faces.new((a[seg], a[0], b_[0], b_[seg]))                # the floor
    bm.faces.new(rings_[0][::-1])
    bm.faces.new(rings_[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("jaw")
    bm.to_mesh(me)
    bm.free()
    jaw = bpy.data.objects.new("jaw", me)
    bpy.context.scene.collection.objects.link(jaw)
    parts.append(_mark(jaw, FUR, True))
    y0, z0, w0, d0 = _at(line, 0.25)
    y1, z1, w1, d1 = _at(line, 0.95)
    # the tongue on the floor of the lower jaw; the lining under the upper jaw
    parts.append(_mark(blob((0.0, (y0 + y1) * 0.5, (z0 + z1) * 0.5 - d1 * 0.12), (w1 * 0.95, (y1 - y0) * 0.5, d1 * 0.22)), TONGUE, True))
    parts.append(_mark(blob((0.0, (y0 + y1) * 0.5, (z0 + z1) * 0.5 + d1 * 0.22), (w1 * 0.95, (y1 - y0) * 0.55, d1 * 0.18)), LINING, False))
    # the teeth: incisors in front, a long canine behind them, small cheek teeth; above and below
    for upper in (False, True):
        for s in (1.0, -1.0):
            for t, xk, length, r in ((0.99, 0.25, 0.12, 0.10), (0.985, 0.55, 0.14, 0.11), (0.92, 0.80, 0.55, 0.16),
                                     (0.72, 0.84, 0.13, 0.14), (0.55, 0.86, 0.15, 0.16), (0.38, 0.88, 0.17, 0.18)):
                y, z, w, d = _at(line, t)
                x = s * w * xk * (1.0 if upper else 0.94)
                dd = _at(line, 0.9)[3]
                L = dd * length * (0.8 if upper else 0.55) * teeth
                base = (x, y, z + (0.003 if upper else -0.003))
                tip = (x * (0.97 if upper else 1.0), y, z - L if upper else z + L)
                parts.append(_mark(cone(base, tip, dd * r, dd * r * 0.12, 6), TOOTH, not upper))
    # the corners of the mouth: a strip on each side, its upper edge with the head, its lower with the jaw
    for s in (1.0, -1.0):
        bm = bmesh.new()
        top, bot = [], []
        for i in range(6):
            y, z, w, d = _at(line, i / 5 * 0.55)
            top.append(bm.verts.new((s * w * 0.97, y, z + d * 0.12)))     # (closed, both edges lie hidden: in
            bot.append(bm.verts.new((s * w * 0.97, y, z - d * 0.12)))     # the head above, in the jaw below)
        for i in range(5):
            bm.faces.new((top[i], top[i + 1], bot[i + 1], bot[i]))
        me = bpy.data.meshes.new("cheek")
        bm.to_mesh(me)
        bm.free()
        ob = bpy.data.objects.new("cheek", me)
        bpy.context.scene.collection.objects.link(ob)
        a = ob.data.color_attributes.new("part", "FLOAT_COLOR", "POINT")
        for v, d in zip(ob.data.vertices, a.data):
            d.color = (LINING, 1.0 if v.index % 2 == 1 else 0.0, 0.0, 1.0)      # (top, bottom, top, bottom ...)
        parts.append(ob)
    y, z, w, d = _at(line, 1.0)
    return parts, (0.0, y, z - d * 0.5)


def jaw_to_bones(mesh):
    """The parts of the mouth wholly with the head or the jaw, as marked."""
    a = mesh.data.color_attributes.get("part")
    if a is None:
        return
    lo, hi = mesh.get("rigid", (0, 0))
    groups = {g.name: g for g in mesh.vertex_groups}
    for i in range(lo, hi):
        c = a.data[i].color
        bone = "jaw" if c[1] > 0.5 else "head"
        for g in groups.values():
            if g.name != bone:
                g.remove([i])
        groups[bone].add([i], 1.0, "REPLACE")


def paint_mouth(c, at, lips=(0.06, 0.05, 0.05), tongue=(0.78, 0.40, 0.42)):
    """The inside of the mouth dark, the tongue pink, the teeth ivory, the lips dark."""
    for side in at["lips"]:
        c.layer(lips, c.along(side, 0.0015, 0.0045), 0.9)
    kind = c.part()
    c.layer((0.20, 0.07, 0.08), c.both(c.ramp(kind, 0.33, 0.38), c.ramp(kind, 0.47, 0.42)))
    c.layer(tongue, c.both(c.ramp(kind, 0.53, 0.58), c.ramp(kind, 0.67, 0.62)))
    c.layer((0.92, 0.89, 0.80), c.ramp(kind, 0.72, 0.77))


# ====================================================================== wolf, fox, bear: the beasts
def beast(name, b, voxel, tris, ruff=0.0, ear_shape="wolf", brush=1.0, ear_k=1.0, eye_turn=38.0, eye_up=6.0, eye_r=0.2, eye_tilt=10.0, snout=0.72,
          brow=1.0, muzzle=1.0, teeth=1.0):
    """A beast on the body of game/beasts.py: trunk, neck, head, ears, tail and legs as the game has them,
    fused into one skin, with eyes, a nose and (ruff) a thicker coat about the neck and shoulders. The eyes sit on
    the skull eye_turn degrees to the side of straight ahead and eye_up degrees above the middle of the head.
    brow: how heavy the brow over each eye (less: a softer, friendlier face); muzzle: the muzzle so much broader;
    teeth: the teeth so much longer."""
    f, h, e = b["front"], b["hind"], b["ear"]
    e = dict(e, rx=e["rx"] * ear_k, ry=e["ry"] * ear_k, rz=e["rz"] * ear_k)
    # (the code's head is a slim wedge: the skull a little broader, the muzzle fuller)
    head = [(y, z, rx * (1.15 if i < 2 else 1.35), rz * (1.1 if i < 2 else 1.3)) for i, (y, z, rx, rz) in enumerate(b["head"])]
    # a shorter muzzle than the measures (snout: so much of its length), and the skin's muzzle only the upper
    # jaw: the lower jaw is a part of its own that opens (mouth_parts)
    y1 = head[1][0]
    head = head[:2] + [(y1 + (y - y1) * snout, z + rz * 0.24, rx * muzzle, rz * 0.70) for y, z, rx, rz in head[2:]]
    skull = rings(head, voxel * 1.5)
    parts = rings(b["trunk"], voxel * 2.0) + rings(b["neck"], voxel * 2.0) + skull
    parts += rings([(y, z, rx * brush, rz * brush) for y, z, rx, rz in b["tail"]], voxel * 2.0)
    if ruff:
        y0, z0, rx0, rz0 = b["neck"][0]
        parts.append(blob((0.0, y0 + 0.02, z0 + 0.01), (rx0 * (1.0 + ruff), rx0 * (0.9 + ruff), rz0 * (1.0 + ruff))))
        y1, z1, rx1, rz1 = b["neck"][1]
        parts.append(blob((0.0, y1, z1 - rz1 * 0.25), (rx1 * (1.0 + ruff * 0.8), rx1 * 0.9, rz1 * (1.0 + ruff * 0.6))))
    hy, hz, hrx, hrz = head[1]
    cheek = lambda s: ((s * hrx * 0.45, hy + hrx * 0.5, hz - hrz * 0.25), (hrx * 0.55, hrx * 0.6, hrz * 0.5))
    # the skull, not a tube: a domed cranium behind the eyes that stands up over the muzzle (the stop), and
    # cheekbones that make the head broad below and behind the eyes
    cranium = ((0.0, hy - hrx * 0.40, hz + hrz * 0.30), (hrx * 1.12, hrx * 1.0, hrz * 0.92))
    bone = lambda s: ((s * hrx * 0.82, hy - hrx * 0.05, hz - hrz * 0.12), (hrx * 0.48, hrx * 0.62, hrz * 0.46))
    parts += [blob(*cranium), blob(*bone(1.0)), blob(*bone(-1.0))]
    shapes = [(tuple(o.location), tuple(o.scale)) for o in skull] + [cheek(1.0), cheek(-1.0), cranium, bone(1.0), bone(-1.0)]

    def eye(s):
        """Out from the middle of the skull, forward and a little to the side, to the skin; the eyeball sunk
        half into it."""
        o = (0.0, hy, hz + hrz * 0.25)
        a, u = math.radians(eye_turn), math.radians(eye_up)
        d = (s * math.sin(a) * math.cos(u), math.cos(a) * math.cos(u), math.sin(u))
        t = 0.0
        step = hrx * 0.01
        while t < hrx * 4.0:
            p = [o[k] + d[k] * (t + step) for k in range(3)]
            if not any(sum(((p[k] - c[k]) / r[k]) ** 2 for k in range(3)) <= 1.0 for c, r in shapes):
                break
            t += step
        t -= hrx * eye_r * 0.70                         # (set deep: a little of it shows, not a button)
        return tuple(o[k] + d[k] * t for k in range(3))

    def eye_frame(s):
        a, u = math.radians(eye_turn), math.radians(eye_up)
        return eye_frame_at(eye(s), (s * math.sin(a) * math.cos(u), math.cos(a) * math.cos(u), math.sin(u)),
                            hrx * eye_r, s, eye_tilt)
    fl = dict(f, r_top=f["r_top"] * 1.25, r_knee=f["r_knee"] * 1.45, r_foot=f["r_foot"] * 1.4, paw=f["paw"] * 1.15)
    hl = dict(h, r_top=h["r_top"] * 1.2, r_knee=h["r_knee"] * 1.45, r_foot=h["r_foot"] * 1.4, paw=h["paw"] * 1.15)

    def side(s):
        f, h = fl, hl
        p = []
        # ears: pointed (wolf, fox) or round (bear), leaning back
        if ear_shape == "round":
            p.append(blob((s * e["x"], e["y"], e["z"]), (e["rx"], e["ry"] * 1.4, e["rz"]), (-e["lean"], 0.0, 0.0)))
        else:                                   # a tall triangle of an ear: wide at the base, a narrow tip
            for k in range(6):
                t = k / 5.0
                r = e["rx"] * (1.25 - 1.05 * t)
                p.append(blob((s * (e["x"] + e["rx"] * 0.3 * t), e["y"] - e["rz"] * 0.35 * t, e["z"] - e["rz"] * 0.5 + e["rz"] * 1.6 * t),
                              (r, max(e["ry"] * 1.5 * (1.0 - 0.5 * t), voxel * 1.2), r * 0.9), (-e["lean"], 0.0, s * -8.0)))
        # eyes in their sockets, cheeks
        p.append(blob(eye(s), (hrx * eye_r,) * 3))
        ex, ey, ez = eye(s)                     # the brow over it
        r = hrx * eye_r
        p.append(blob((ex - s * r * 0.15, ey - r * 0.45 * brow, ez + r * (0.55 + 0.45 * brow)), (r * 1.3, r * (0.5 + 0.5 * brow), r * 0.55 * brow)))
        p.append(blob(*cheek(s)))
        # the legs: shoulder to elbow-knee to the foot, and the paw
        x = s * f["x"]
        p += tube([(x, f["y"] - 0.01, f["top"] + f["r_top"] * 0.6), (x, f["y"], f["knee"]),
                   (x, f["y"] + 0.01, f["r_foot"] * 1.4)], [f["r_top"], f["r_knee"], f["r_foot"]])
        p.append(blob((x, f["y"] + f["paw"] * 0.45, f["paw"] * 0.5), (f["paw"] * 0.9, f["paw"] * 1.3, f["paw"] * 0.55)))
        x = s * h["x"]
        p += tube([(x, h["y"] + 0.02, h["top"] + h["r_top"] * 0.5), (x, h["y_knee"], h["knee"]),
                   (x, h["y_knee"] + 0.02, h["r_foot"] * 1.4)], [h["r_top"], h["r_knee"], h["r_foot"]])
        p.append(blob((x, h["y"] - 0.02, h["top"] - h["r_top"] * 0.4), (h["r_top"] * 1.05, h["r_top"] * 1.5, h["r_top"] * 1.4)))
        p.append(blob((x, h["y_knee"] + 0.02 + h["paw"] * 0.45, h["paw"] * 0.5), (h["paw"] * 0.9, h["paw"] * 1.3, h["paw"] * 0.55)))
        return p
    parts += mirror(side)
    ny, nz, nrx, nrz = head[-1]
    parts.append(blob((0.0, ny + nrx * 0.4, nz + nrz * 0.2), (nrx * 0.9, nrx * 0.8, nrz * 0.8)))   # the nose
    joints = beast_joints(b)
    hinge = dict((n, p) for n, _q, p in joints)["jaw"]
    mouth, chin = mouth_parts(head, hinge, hrx, hrz, teeth)
    mesh = kit.skin(parts, name, voxel, tris, extra=mouth)
    tails = dict(body="neck", neck="head", head=(0.0, ny + nrx, nz), ear_l=(-e["x"], e["y"], e["z"] + e["rz"]),
                 ear_r=(e["x"], e["y"], e["z"] + e["rz"]), tail=(0.0, b["tail"][-1][0], b["tail"][-1][1]),
                 fl_u="fl_l", fr_u="fr_l", hl_u="hl_l", hr_u="hr_l",
                 fl_l=(-f["x"], f["y"] + 0.01, 0.0), fr_l=(f["x"], f["y"] + 0.01, 0.0),
                 hl_l=(-h["x"], h["y_knee"] + 0.02, 0.0), hr_l=(h["x"], h["y_knee"] + 0.02, 0.0), jaw=chin)
    eyes = [eye(s) for s in (1.0, -1.0)]
    frames = [eye_frame(s) for s in (1.0, -1.0)]
    rig = kit.rig(mesh, kit.bones_from_joints(joints, tails),
                  force=[("head", lambda co: co.y > hy - hrx * 0.3 and co.z > hz - hrz * 1.2)])
    jaw_to_bones(mesh)
    return mesh, rig, dict(lips=mouth_lips(head, hinge, hrx, hrz), eyes=eyes, eye_frames=frames, nose=(0.0, ny + nrx * 1.1, nz + nrz * 0.3), head=(hy, hz, hrx, hrz))


def wolf():
    b = WOLF_BODY
    mesh, rig, at = beast("Wolf", b, 0.0065, 9000, ruff=0.55, ear_k=1.35)
    c = kit.Coat(mesh, 1024)
    c.base((0.36, 0.35, 0.34), (0.60, 0.58, 0.55), 260.0, ((0.50, 0.46, 0.40), 14.0, 0.5))
    c.layer((0.20, 0.19, 0.19), c.both(c.nz(0.45, 0.9), c.y(0.42, 0.30), c.y(-0.60, -0.45)), 0.75)      # the saddle
    c.layer((0.80, 0.77, 0.71), c.nz(-0.1, -0.6))                                   # pale underneath
    c.layer((0.78, 0.75, 0.70), c.both(c.z(0.32, 0.16), c.nx_abs(0.3, 0.8)), 0.5)   # pale inside the legs
    hy, hz, hrx, hrz = at["head"]
    c.layer((0.82, 0.79, 0.73), c.both(c.y(hy + 0.06, hy + 0.12), c.nz(0.2, -0.4)), 0.9)   # the muzzle's underside
    c.layer((0.82, 0.79, 0.74), c.near((0.0, 0.44, 0.66), 0.05, 0.12), 0.7)         # the throat
    c.layer((0.20, 0.19, 0.18), c.both(c.near((0.0, -0.67, 0.22), 0.06, 0.14)), 0.9)    # the tail's tip
    c.layer((0.25, 0.24, 0.23), c.both(c.z(0.85, 0.89)), 0.8)                        # the ears' tips
    paint_eyes(c, at, (0.66, 0.50, 0.20), width=1.1, ahead=0.16)                               # amber
    paint_mouth(c, at)
    c.layer((0.05, 0.05, 0.05), c.near(at["nose"], 0.018, 0.026))
    c.bake()
    return mesh, rig


def warg():
    """A wolf half as big again, near black, with a heavy ruff and yellow eyes (the user's wish)."""
    b = WARG_BODY
    mesh, rig, at = beast("Warg", b, 0.0095, 10000, ruff=0.75, ear_k=1.25)
    c = kit.Coat(mesh, 1024)
    c.base((0.13, 0.12, 0.12), (0.28, 0.26, 0.24), 220.0, ((0.22, 0.20, 0.18), 12.0, 0.5))
    c.layer((0.07, 0.07, 0.07), c.nz(0.45, 0.9), 0.8)                               # black along the back
    c.layer((0.33, 0.30, 0.27), c.nz(-0.1, -0.6), 0.8)                              # dun grey underneath
    hy, hz, hrx, hrz = at["head"]
    c.layer((0.36, 0.33, 0.30), c.both(c.y(hy + 0.09, hy + 0.17), c.nz(0.2, -0.4)), 0.7)   # the muzzle's underside
    c.layer((0.05, 0.05, 0.05), c.both(c.near((0.0, b["tail"][-1][0], b["tail"][-1][1]), 0.08, 0.2)), 0.9)
    paint_eyes(c, at, (0.88, 0.64, 0.10), width=1.1, ahead=0.16)                               # yellow
    paint_mouth(c, at)
    c.layer((0.03, 0.03, 0.03), c.near(at["nose"], 0.026, 0.038))
    c.bake()
    return mesh, rig


def lion():
    """A mountain lion: tawny, pale underneath and at the muzzle, black at the sides of the muzzle, at the
    backs of the round ears and at the tip of the long tail (the user's wish)."""
    b = LION_BODY
    mesh, rig, at = beast("Lion", b, 0.0060, 9000, ruff=0.05, ear_shape="round", ear_k=1.1, eye_turn=28.0)
    c = kit.Coat(mesh, 1024)
    c.base((0.56, 0.41, 0.25), (0.74, 0.58, 0.38), 320.0, ((0.66, 0.50, 0.31), 12.0, 0.35))
    c.layer((0.48, 0.34, 0.20), c.nz(0.55, 0.95), 0.55)                             # darker along the back
    c.layer((0.88, 0.83, 0.74), c.nz(-0.05, -0.55))                                 # pale underneath
    hy, hz, hrx, hrz = at["head"]
    c.layer((0.92, 0.89, 0.82), c.both(c.y(hy + 0.05, hy + 0.10), c.nz(0.35, -0.3)), 0.9)   # the white muzzle and chin
    c.layer((0.10, 0.08, 0.06), c.near((hrx * 0.62, hy + 0.105, hz - 0.012), 0.010, 0.022, mirror=True), 0.85)
    c.layer((0.12, 0.09, 0.07), c.both(c.z(0.83, 0.855), c.ny(-0.2, -0.7)), 0.85)                              # the backs of the ears
    c.layer((0.10, 0.08, 0.06), c.near((0.0, -0.885, 0.10), 0.05, 0.11), 0.95)      # the tail's black tip
    paint_eyes(c, at, (0.70, 0.60, 0.26), pupil=(0.40, 0.55), width=0.95, ahead=0.16)          # golden, a round cat's eye
    paint_mouth(c, at, lips=(0.10, 0.07, 0.06))
    c.layer((0.62, 0.42, 0.38), c.near(at["nose"], 0.014, 0.022))                   # a pink-brown nose
    c.bake()
    return mesh, rig


def fox():
    b = FOX_BODY
    mesh, rig, at = beast("Fox", b, 0.0038, 7000, ruff=0.35, brush=1.25)
    c = kit.Coat(mesh, 1024)
    c.base((0.66, 0.30, 0.10), (0.86, 0.45, 0.16), 300.0, ((0.74, 0.40, 0.16), 16.0, 0.4))
    c.layer((0.56, 0.24, 0.08), c.nz(0.55, 0.95), 0.5)                              # darker along the back
    c.layer((0.95, 0.92, 0.86), c.nz(-0.05, -0.55))                                 # white underneath
    hy, hz, hrx, hrz = at["head"]
    c.layer((0.95, 0.92, 0.86), c.both(c.y(hy - 0.02, hy + 0.04), c.nz(0.25, -0.15)))   # the white chin and cheeks
    c.layer((0.95, 0.92, 0.86), c.near((0.0, 0.17, 0.30), 0.03, 0.06), 0.9)         # the bib
    c.layer((0.10, 0.07, 0.06), c.z(0.17, 0.12))                                    # black stockings
    c.layer((0.96, 0.95, 0.92), c.near((0.0, -0.66, 0.205), 0.04, 0.07))            # the white tip of the brush
    c.layer((0.10, 0.07, 0.06), c.z(0.505, 0.52), 0.9)                              # the backs of the ears
    paint_eyes(c, at, (0.76, 0.54, 0.16), pupil=(0.16, 0.80), width=1.15, ahead=0.16)          # amber, the fox's slit pupil
    paint_mouth(c, at)
    c.layer((0.05, 0.04, 0.04), c.near(at["nose"], 0.010, 0.015))
    c.bake()
    return mesh, rig


def sammy():
    """Sammy, the camp's dog (the user's wish): black, beige from the belly up over the chest and throat to
    the mouth, his ears standing up, brown eyes. A friendly face, not a wolf's (the user's wish): round, dark eyes
    set level and more to the front, with big pupils, a soft brow with tan spots over it, a shorter and broader
    muzzle, small teeth."""
    b = DOG_BODY
    mesh, rig, at = beast("Sammy", b, 0.0045, 9000, ruff=0.15, snout=0.76, eye_turn=30.0, eye_r=0.24, eye_tilt=0.0,
                          brow=0.35, muzzle=1.18, teeth=0.45)
    c = kit.Coat(mesh, 1024)
    c.base((0.055, 0.050, 0.048), (0.12, 0.11, 0.10), 280.0, ((0.09, 0.08, 0.07), 14.0, 0.4))
    c.layer((0.030, 0.028, 0.027), c.nz(0.5, 0.9), 0.6)                             # darkest along the back
    tan = (0.78, 0.63, 0.43)
    c.layer(tan, c.nz(-0.15, -0.6))                                                 # the belly
    hy, hz, hrx, hrz = at["head"]
    neck = b["neck"]
    for (y, z, rx, rz) in neck:                                                     # the chest and throat ...
        c.layer(tan, c.near((0.0, y + rx * 0.5, z - rz * 0.85), rz * 0.55, rz * 1.05), 0.95)
    c.layer(tan, c.near((0.0, b["trunk"][-1][0], b["trunk"][-1][1] - 0.06), 0.06, 0.11), 0.95)   # ... the breast
    c.layer(tan, c.both(c.y(hy - 0.01, hy + 0.03), c.nz(0.05, -0.35)), 0.95)       # ... up under the jaw to the mouth
    c.layer((0.72, 0.58, 0.40), c.both(c.y(hy + 0.05, hy + 0.09), c.nz(0.0, -0.3)), 0.8)   # the lips
    for f in at["eye_frames"]:                                                      # tan spots over the eyes
        (ex, ey, ez), r = f["at"], f["size"]
        c.layer(tan, c.near((ex - f["side"] * r * 0.2, ey - r * 0.9, ez + r * 1.9), r * 0.55, r * 0.95), 0.9)
    paint_eyes(c, at, (0.30, 0.16, 0.06), pupil=(0.62, 0.62), width=0.86, ahead=0.04)        # warm brown, soft
    paint_mouth(c, at)
    c.layer((0.02, 0.02, 0.02), c.near(at["nose"], 0.015, 0.022))
    c.bake()
    return mesh, rig


def bear():
    b = BEAR_BODY
    mesh, rig, at = beast("Bear", b, 0.011, 10000, ruff=0.25, ear_shape="round", eye_turn=30.0, eye_r=0.115, snout=0.85)
    c = kit.Coat(mesh, 1024)
    c.base((0.20, 0.13, 0.08), (0.34, 0.23, 0.14), 160.0, ((0.30, 0.20, 0.12), 8.0, 0.5))
    c.layer((0.42, 0.30, 0.18), c.nz(0.6, 0.98), 0.45)                              # sun-faded on the back
    c.layer((0.15, 0.10, 0.06), c.z(0.45, 0.20), 0.8)                               # darker legs
    hy, hz, hrx, hrz = at["head"]
    c.layer((0.52, 0.40, 0.27), c.y(hy + 0.12, hy + 0.22), 0.9)                     # the pale muzzle
    paint_eyes(c, at, (0.22, 0.12, 0.06), pupil=(0.50, 0.50), width=0.9, ahead=0.16)          # small and dark brown
    paint_mouth(c, at, lips=(0.10, 0.07, 0.05))
    c.layer((0.05, 0.04, 0.03), c.near(at["nose"], 0.04, 0.06))
    c.bake()
    return mesh, rig


# ====================================================================== the deer and the goat
DEER_TAILS = dict(body="neck", neck="head", head=(0.0, 0.88, 1.42), ear_l=(-0.25, 0.53, 1.67), ear_r=(0.25, 0.53, 1.67),
                  tail=(0.0, -0.76, 0.96), fl_u="fl_l", fr_u="fr_l", hl_u="hl_l", hr_u="hr_l",
                  fl_l=(-0.105, 0.37, 0.0), fr_l=(0.105, 0.37, 0.0), hl_l=(-0.115, -0.52, 0.0), hr_l=(0.115, -0.52, 0.0))


def deer_parts(k=1.0, legs=1.0):
    """A deer's body on DEER_JOINTS (k: how thick; legs: how thick the legs)."""
    body = [(-0.66, 1.02, 0.11, 0.12), (-0.60, 1.01, 0.165, 0.185), (-0.40, 0.99, 0.195, 0.215),
            (-0.10, 0.96, 0.205, 0.225), (0.20, 0.96, 0.205, 0.235), (0.42, 0.99, 0.17, 0.225), (0.54, 1.03, 0.10, 0.15)]
    parts = rings([(y, z, rx * k, rz * k) for y, z, rx, rz in body], 0.014)
    parts += rings([(0.40, 1.04, 0.115 * k, 0.15 * k), (0.50, 1.20, 0.092 * k, 0.11 * k), (0.58, 1.36, 0.076, 0.09),
                    (0.615, 1.47, 0.070, 0.082)], 0.012)
    parts += rings([(0.56, 1.50, 0.064, 0.074), (0.63, 1.51, 0.077, 0.086), (0.73, 1.475, 0.060, 0.066),
                    (0.83, 1.435, 0.043, 0.047), (0.875, 1.42, 0.032, 0.035)], 0.010)
    parts += rings([(-0.70, 1.10, 0.035, 0.03), (-0.745, 1.05, 0.042, 0.03), (-0.755, 0.97, 0.016, 0.014)], 0.008)

    def side(s):
        # the ears: on the sides of the head, a little behind the antlers' roots on its top, pointing out and
        # up to the side (turned about Y by +s: the tip goes outward), tipped back a little
        p = [blob((s * 0.150, 0.548, 1.608), (0.050, 0.020, 0.115), (12.0, s * 62.0, 0.0)),
             blob((s * 0.068, 0.675, 1.515), (0.018, 0.020, 0.018))]                                     # eyes
        for prefix, x, yu, yl, zu, zl, th in (("f", 0.105, 0.36, 0.37, 0.88, 0.46, 0.066), ("h", 0.115, -0.47, -0.57, 0.92, 0.47, 0.092)):
            foot = yl + (0.05 if prefix == "h" else 0.0)
            th *= legs
            p += tube([(s * x * 0.85, yu, zu + 0.08), (s * x, yu, zu - 0.04), (s * x, (yu + yl) * 0.5, (zu + zl) * 0.5),
                       (s * x, yl, zl + 0.03)], [th * 1.15, th * 1.1, th * 0.72, 0.040 * legs])
            p += tube([(s * x, yl, zl + 0.03), (s * x, (yl + foot) * 0.5, zl * 0.55), (s * x, foot, 0.07)],
                      [0.036 * legs, 0.026 * legs, 0.027 * legs])
            p.append(blob((s * x, foot + 0.012, 0.035), (0.029 * legs, 0.036 * legs, 0.036)))           # the hoof
        return p
    return parts + mirror(side)


# the eyes of the deer and the goat: on the sides of the head, looking out and a little forward
DEER_EYES = [eye_frame_at((s * 0.068, 0.675, 1.515), (s * 0.85, 0.45, 0.12), 0.018, s, 6.0) for s in (1.0, -1.0)]


def deer_coat(mesh, stag):
    c = kit.Coat(mesh, 1024)
    c.base((0.44, 0.29, 0.17), (0.60, 0.42, 0.26), 280.0, ((0.52, 0.36, 0.22), 10.0, 0.35))
    c.layer((0.36, 0.24, 0.14), c.nz(0.6, 0.97), 0.5)                               # darker along the back
    c.layer((0.88, 0.82, 0.70), c.nz(-0.15, -0.65))                                 # pale belly
    c.layer((0.95, 0.93, 0.88), c.both(c.y(-0.56, -0.68), c.ny(-0.3, -0.8)))        # the white rump
    c.layer((0.95, 0.93, 0.88), c.near((0.0, -0.74, 1.02), 0.03, 0.05))             # ... and under the tail
    c.layer((0.92, 0.89, 0.82), c.near((0.0, 0.66, 1.33), 0.04, 0.07))              # the throat patch
    c.layer((0.82, 0.70, 0.56), c.both(c.z(1.56, 1.62), c.ny(0.2, 0.7)), 0.8)       # pale inside the ears
    c.layer((0.30, 0.20, 0.12), c.both(c.z(0.30, 0.10)), 0.6)                       # darker lower legs
    c.layer((0.10, 0.08, 0.07), c.z(0.07, 0.05))                                    # the hooves
    c.layer((0.88, 0.84, 0.76), c.both(c.y(0.80, 0.86), c.nz(0.0, -0.5)), 0.9)      # pale chin
    for s in (1.0, -1.0):
        c.layer((0.82, 0.76, 0.66), c.near((s * 0.068, 0.675, 1.515), 0.020, 0.030))     # the pale ring about the eye
    paint_eyes(c, dict(eye_frames=DEER_EYES), (0.28, 0.16, 0.08), pupil=(0.80, 0.34), width=1.15)   # dark, a wide pupil
    c.layer((0.06, 0.05, 0.05), c.near((0.0, 0.89, 1.425), 0.022, 0.032))
    if stag:                                        # the antlers: bone, darker and rougher at the base
        c.layer((0.80, 0.74, 0.62), c.rigid())
        c.layer((0.46, 0.36, 0.26), c.both(c.rigid(), c.z(1.72, 1.60)), 0.8)
    c.bake()


def deer_rig(mesh):
    return kit.rig(mesh, kit.bones_from_joints(DEER_JOINTS, DEER_TAILS), rigid_to="head",
                   force=[("head", lambda co: co.y > 0.60 and co.z > 1.42)])


def doe():
    mesh = kit.skin(deer_parts(), "Doe", 0.0065, 9000)
    rig = deer_rig(mesh)
    deer_coat(mesh, False)
    return mesh, rig


def stag():
    """A stag: thicker in the neck, with a crown of antlers (a beam on either side with tines)."""
    antlers = []
    for s in (-1.0, 1.0):
        beam = [(s * 0.036, 0.605, 1.565), (s * 0.090, 0.575, 1.700), (s * 0.165, 0.565, 1.830), (s * 0.200, 0.610, 1.960),
                (s * 0.190, 0.690, 2.060)]
        antlers += curve_horn(beam, [0.024, 0.020, 0.017, 0.013, 0.004])
        for (bx, by, bz), d in (((s * 0.080, 0.580, 1.670), (s * 0.010, 0.140, 0.050)),
                                ((s * 0.150, 0.567, 1.800), (s * 0.030, 0.120, 0.090)),
                                ((s * 0.195, 0.600, 1.940), (s * 0.070, -0.040, 0.100)),
                                ((s * 0.190, 0.640, 2.000), (s * -0.050, 0.060, 0.080))):
            antlers.append(cone((bx, by, bz), (bx + d[0], by + d[1], bz + d[2]), 0.013, 0.003))
        antlers.append(blob((s * 0.038, 0.605, 1.560), (0.026, 0.026, 0.018)))      # the burr
    mesh = kit.skin(deer_parts(1.06, 1.05), "Stag", 0.0065, 9000, extra=antlers)
    rig = deer_rig(mesh)
    deer_coat(mesh, True)
    return mesh, rig


def goat():
    """A wild goat on the deer's joints (the game draws it at 0.8 of a deer's size): stocky, a shaggy white
    coat with a beard and long hair under the belly, horns swept back."""
    parts = deer_parts(1.12, 1.15)
    parts += [blob((0.0, 0.20, 0.82), (0.17, 0.42, 0.10))]                          # long hair under the belly
    parts += tube([(0.0, 0.83, 1.41), (0.0, 0.815, 1.33), (0.0, 0.80, 1.26)], [0.030, 0.026, 0.010], step=0.006)   # the beard
    horns = []
    for s in (-1.0, 1.0):
        horns += curve_horn([(s * 0.034, 0.600, 1.565), (s * 0.048, 0.560, 1.700), (s * 0.066, 0.470, 1.800),
                             (s * 0.082, 0.360, 1.810), (s * 0.090, 0.290, 1.760)], [0.030, 0.026, 0.020, 0.012, 0.003])
    mesh = kit.skin(parts, "Goat", 0.0065, 9000, extra=horns)
    rig = deer_rig(mesh)
    c = kit.Coat(mesh, 1024)
    c.base((0.78, 0.76, 0.71), (0.93, 0.92, 0.88), 200.0, ((0.84, 0.82, 0.76), 9.0, 0.5))
    c.layer((0.70, 0.67, 0.60), c.nz(-0.2, -0.7), 0.6)                              # greyer underneath
    c.layer((0.10, 0.09, 0.08), c.z(0.07, 0.05))                                    # the hooves
    c.layer((0.34, 0.30, 0.24), c.both(c.rigid(), c.z(1.50, 1.56)))                # the horns
    c.layer((0.72, 0.70, 0.64), c.near((0.0, 0.815, 1.32), 0.05, 0.08), 0.8)       # the beard, a little grey
    paint_eyes(c, dict(eye_frames=DEER_EYES), (0.62, 0.48, 0.18), pupil=(0.95, 0.24), width=1.1)   # amber, the bar
    c.layer((0.18, 0.16, 0.15), c.near((0.0, 0.89, 1.425), 0.022, 0.032))
    c.bake()
    return mesh, rig


# ====================================================================== the squirrel
SQ_TAILS = dict(body="head", head=(0.0, 0.145, 0.112), front=(0.0, 0.07, 0.0), hind=(0.0, -0.03, 0.0),
                tail0="tail1", tail1="tail2", tail2=(0.0, -0.05, 0.30))


def squirrel():
    parts = rings([(-0.105, 0.075, 0.022, 0.024), (-0.07, 0.083, 0.040, 0.044), (-0.01, 0.086, 0.042, 0.046),
                   (0.045, 0.084, 0.034, 0.038), (0.075, 0.090, 0.022, 0.026)], 0.004)
    parts.append(blob((0.0, 0.098, 0.118), (0.028, 0.036, 0.029)))
    parts.append(blob((0.0, 0.128, 0.110), (0.014, 0.016, 0.013)))
    tail = [(0.0, -0.096, 0.080), (0.0, -0.124, 0.108), (0.0, -0.140, 0.150), (0.0, -0.140, 0.192),
            (0.0, -0.128, 0.234), (0.0, -0.106, 0.268), (0.0, -0.078, 0.290), (0.0, -0.052, 0.296)]
    parts += tube(tail, [0.012, 0.028, 0.040, 0.046, 0.048, 0.044, 0.032, 0.012], step=0.004, squash=1.15)

    def side(s):
        p = [blob((s * 0.020, 0.114, 0.128), (0.0075, 0.0075, 0.0075)),
             blob((s * 0.017, 0.090, 0.152), (0.009, 0.004, 0.016), (-8.0, 0.0, 0.0))]
        p += tube([(s * 0.020, 0.058, 0.070), (s * 0.022, 0.066, 0.035), (s * 0.022, 0.076, 0.006)], [0.009, 0.0065, 0.006], step=0.003)
        p.append(blob((s * 0.030, -0.052, 0.058), (0.020, 0.036, 0.032)))
        p.append(blob((s * 0.032, -0.028, 0.007), (0.010, 0.030, 0.007)))
        return p
    tufts = [cone((s * 0.017, 0.090, 0.164), (s * 0.019, 0.088, 0.184), 0.004, 0.0006) for s in (-1.0, 1.0)]
    mesh = kit.skin(parts + mirror(side), "Squirrel", 0.0018, 4500, extra=tufts)
    rig = kit.rig(mesh, kit.bones_from_joints(SQUIRREL_JOINTS, SQ_TAILS), rigid_to="head",
                  force=[("head", lambda co: co.y > 0.082 and co.z > 0.09)])
    c = kit.Coat(mesh, 512)
    c.base((0.52, 0.22, 0.08), (0.74, 0.38, 0.16), 900.0, ((0.60, 0.30, 0.12), 40.0, 0.4))
    c.layer((0.95, 0.92, 0.86), c.both(c.nz(-0.05, -0.6), c.y(-0.09, -0.06)))       # the white belly
    c.layer((0.95, 0.92, 0.86), c.both(c.y(0.10, 0.12), c.nz(0.2, -0.3)))           # and chin
    c.layer((0.30, 0.14, 0.06), c.rigid())                                          # the tufts
    for s in (1.0, -1.0):
        c.layer((0.92, 0.88, 0.82), c.near((s * 0.021, 0.115, 0.129), 0.009, 0.011))
        c.layer((0.03, 0.03, 0.03), c.near((s * 0.023, 0.116, 0.129), 0.0065, 0.008))
    c.layer((0.15, 0.09, 0.08), c.near((0.0, 0.143, 0.112), 0.004, 0.006))
    c.bake()
    return mesh, rig


# ====================================================================== wild pigs
PIG_TAILS = dict(body="neck", neck="head", head=(0.0, 0.73, 0.49), ear_l=(-0.10, 0.46, 0.80), ear_r=(0.10, 0.46, 0.80),
                 tail=(0.0, -0.58, 0.45), fl_u="fl_l", fr_u="fr_l", hl_u="hl_l", hr_u="hr_l",
                 fl_l=(-0.105, 0.32, 0.0), fr_l=(0.105, 0.32, 0.0), hl_l=(-0.115, -0.38, 0.0), hr_l=(0.115, -0.38, 0.0))


def pig(name, boar):
    """A wild pig on PIG_JOINTS: a deep, narrow body high at the shoulders, a long wedge of a head with a disc
    of a snout, small upright ears, thin legs and a tufted tail; a boar is heavier in front, with a bristly
    mane along the spine and tusks."""
    k = 1.08 if boar else 1.0
    parts = rings([(-0.52, 0.60, 0.07, 0.08), (-0.46, 0.59, 0.15, 0.19), (-0.30, 0.58, 0.18, 0.23), (-0.05, 0.58, 0.19 * k, 0.25 * k),
                   (0.18, 0.60, 0.19 * k, 0.27 * k), (0.32, 0.62, 0.16 * k, 0.24 * k)], 0.014)
    parts += rings([(0.30, 0.64, 0.15 * k, 0.20 * k), (0.42, 0.63, 0.135, 0.17), (0.53, 0.59, 0.105, 0.135),
                    (0.63, 0.53, 0.072, 0.088), (0.69, 0.50, 0.058, 0.062), (0.715, 0.49, 0.056, 0.058)], 0.010)
    parts.append(blob((0.0, 0.725, 0.49), (0.054, 0.014, 0.050)))                   # the snout's disc
    if boar:
        parts += rings([(-0.25, 0.82, 0.03, 0.04), (0.05, 0.86, 0.04, 0.06), (0.30, 0.83, 0.04, 0.06), (0.42, 0.76, 0.03, 0.04)], 0.012)

    def side(s):
        p = [blob((s * 0.085, 0.47, 0.76), (0.045, 0.016, 0.068), (-18.0, s * -30.0, 0.0)),                     # ears
             blob((s * 0.080, 0.525, 0.665), (0.014, 0.014, 0.014))]                                           # eyes
        for prefix, x, y, top, knee, th in (("f", 0.105, 0.30, 0.46, 0.24, 0.075), ("h", 0.115, -0.34, 0.50, 0.25, 0.10)):
            yk = y + (0.01 if prefix == "f" else -0.06)
            p += tube([(s * x, y, top + 0.08), (s * x, (y + yk) * 0.5, (top + knee) * 0.5), (s * x, yk, knee)],
                      [th * k, th * 0.7, 0.042])
            p += tube([(s * x, yk, knee), (s * x, yk + 0.02, 0.06)], [0.036, 0.028])
            p.append(blob((s * x, yk + 0.03, 0.03), (0.030, 0.040, 0.032)))                                    # trotters
        return p
    parts += mirror(side)
    tusks = []
    if boar:
        for s in (-1.0, 1.0):
            tusks += curve_horn([(s * 0.045, 0.64, 0.47), (s * 0.066, 0.67, 0.50), (s * 0.070, 0.645, 0.55)], [0.012, 0.009, 0.002])
    tusks.append(cone((0.0, -0.55, 0.57), (0.0, -0.59, 0.42), 0.012, 0.004))         # the tail
    mesh = kit.skin(parts, name, 0.0065, 8000, extra=tusks)
    rig = kit.rig(mesh, kit.bones_from_joints(PIG_JOINTS, PIG_TAILS), rigid_to=None,
                  force=[("head", lambda co: co.y > 0.52 and co.z > 0.36)])
    # (the tail cone goes with the tail; the tusks with the head)
    tail_g, head_g = mesh.vertex_groups["tail"], mesh.vertex_groups["head"]
    lo, hi = mesh["rigid"]
    for v in mesh.data.vertices[lo:hi]:
        g = tail_g if v.co.y < 0.0 else head_g
        for other in mesh.vertex_groups:
            other.remove([v.index])
        g.add([v.index], 1.0, "REPLACE")
    c = kit.Coat(mesh, 1024)
    if boar:
        c.base((0.18, 0.15, 0.13), (0.34, 0.29, 0.24), 320.0, ((0.26, 0.22, 0.19), 12.0, 0.5))
    else:
        c.base((0.24, 0.19, 0.15), (0.42, 0.35, 0.28), 320.0, ((0.33, 0.27, 0.21), 12.0, 0.5))
    c.layer((0.14, 0.12, 0.10), c.nz(0.7, 0.98), 0.6)                               # dark along the spine
    c.layer((0.12, 0.10, 0.09), c.z(0.20, 0.08), 0.8)                               # dark legs
    c.layer((0.06, 0.05, 0.05), c.z(0.07, 0.05))                                    # the trotters
    c.layer((0.46, 0.38, 0.32), c.both(c.y(0.56, 0.62), c.nz(0.3, -0.2)), 0.5)      # paler about the jaw
    c.layer((0.34, 0.25, 0.24), c.y(0.712, 0.728))                                  # the snout's disc
    c.layer((0.50, 0.44, 0.38), c.skin_only(c.noise(900.0, 0.62, 0.75, 2.0, 7.7)), 0.5)   # grizzled bristle tips
    c.layer((0.88, 0.85, 0.76), c.both(c.rigid(), c.y(0.0, 0.1)))                  # the tusks
    paint_eyes(c, dict(eye_frames=[eye_frame_at((s * 0.080, 0.525, 0.665), (s * 0.80, 0.55, 0.22), 0.014, s, 8.0)
                                   for s in (1.0, -1.0)]), (0.30, 0.18, 0.08), pupil=(0.50, 0.50), width=0.95)   # small, brown
    c.bake()
    return mesh, rig


def boar():
    return pig("Boar", True)


def sow():
    return pig("Sow", False)


# ====================================================================== the farm's horses
HORSE_TAILS = dict(DEER_TAILS, head=(0.0, 0.935, 1.30), ear_l=(-0.05, 0.58, 1.72), ear_r=(0.05, 0.58, 1.72),
                   tail=(0.0, -0.79, 0.44))


MANE = [(0.0, 0.27, 1.22), (0.0, 0.35, 1.34), (0.0, 0.43, 1.47), (0.0, 0.50, 1.58), (0.0, 0.555, 1.645)]
TAIL = [(0.0, -0.67, 1.06), (0.0, -0.75, 1.02), (0.0, -0.80, 0.86), (0.0, -0.81, 0.62), (0.0, -0.79, 0.44)]


def horse(name, coat):
    """A horse on the deer's joints (the game draws it half as large again): a deep, heavy body with a round
    rump, a thick arched neck with a mane along its crest, a long head, small ears, a forelock, sturdy legs
    with feathered fetlocks and broad hooves, and a long tail."""
    parts = rings([(-0.68, 1.01, 0.10, 0.10), (-0.62, 1.02, 0.20, 0.21), (-0.44, 1.00, 0.24, 0.25), (-0.12, 0.96, 0.25, 0.26),
                   (0.18, 0.97, 0.25, 0.27), (0.38, 1.00, 0.22, 0.26), (0.50, 1.05, 0.14, 0.18)], 0.014)
    parts += mirror(lambda s: [blob((s * 0.10, -0.50, 1.04), (0.15, 0.20, 0.20))])     # the round quarters
    parts += rings([(0.30, 1.06, 0.14, 0.22), (0.42, 1.22, 0.12, 0.19), (0.51, 1.38, 0.10, 0.15), (0.58, 1.50, 0.085, 0.115)], 0.012)
    parts += tube(MANE, [0.040, 0.044, 0.042, 0.036, 0.026], step=0.008, squash=0.6)       # the mane along the crest
    parts += rings([(0.55, 1.57, 0.072, 0.092), (0.62, 1.56, 0.078, 0.100), (0.72, 1.49, 0.066, 0.086),
                    (0.84, 1.39, 0.056, 0.070), (0.90, 1.335, 0.056, 0.062), (0.93, 1.31, 0.046, 0.050)], 0.010)
    parts += tube([(0.0, 0.58, 1.64), (0.0, 0.64, 1.60), (0.0, 0.67, 1.55)], [0.025, 0.02, 0.01], step=0.006, squash=1.4)   # forelock
    parts += tube(TAIL, [0.045, 0.06, 0.07, 0.066, 0.03], step=0.012, squash=0.8)         # the tail

    def side(s):
        p = [blob((s * 0.045, 0.585, 1.665), (0.024, 0.014, 0.06), (-6.0, s * -14.0, 0.0)),     # ears
             blob((s * 0.064, 0.66, 1.545), (0.016, 0.016, 0.016)),                            # eyes
             blob((s * 0.048, 0.66, 1.47), (0.05, 0.08, 0.065))]                               # cheeks
        for prefix, x, yu, yl, zu, zl, th in (("f", 0.12, 0.36, 0.37, 0.88, 0.46, 0.085), ("h", 0.13, -0.47, -0.57, 0.92, 0.47, 0.11)):
            foot = yl + (0.05 if prefix == "h" else 0.0)
            p += tube([(s * x * 0.85, yu, zu + 0.10), (s * x, yu, zu - 0.04), (s * x, (yu + yl) * 0.5, (zu + zl) * 0.5),
                       (s * x, yl, zl + 0.03)], [th * 1.2, th * 1.15, th * 0.72, 0.050])
            p += tube([(s * x, yl, zl + 0.03), (s * x, (yl + foot) * 0.5, zl * 0.55), (s * x, foot, 0.10)], [0.046, 0.036, 0.040])
            p.append(blob((s * x, foot, 0.10), (0.050, 0.055, 0.04)))                           # the fetlock's feather
            p.append(blob((s * x, foot + 0.012, 0.045), (0.048, 0.054, 0.046)))                 # the hoof
        return p
    parts += mirror(side)
    mesh = kit.skin(parts, name, 0.0065, 10000)
    rig = kit.rig(mesh, kit.bones_from_joints(DEER_JOINTS, HORSE_TAILS),
                  force=[("head", lambda co: co.y > 0.58 and co.z > 1.40)])
    c = kit.Coat(mesh, 1024)
    hair = c.either(c.along(MANE, 0.052, 0.064), c.along(TAIL[1:], 0.078, 0.09),                   # mane and tail
                    c.near((0.0, 0.62, 1.62), 0.035, 0.05))                                       # the forelock
    legs = c.z(0.46, 0.38)
    eyes = [(s * 0.064, 0.66, 1.545) for s in (1.0, -1.0)]
    if coat == "bay":
        c.base((0.36, 0.19, 0.10), (0.48, 0.28, 0.15), 260.0, ((0.44, 0.25, 0.13), 10.0, 0.35))
        c.layer((0.30, 0.16, 0.08), c.nz(0.6, 0.97), 0.4)
        c.layer((0.08, 0.06, 0.05), legs)                                               # black points: legs ...
        c.layer((0.07, 0.06, 0.05), hair)                                               # ... mane and tail
        c.layer((0.93, 0.91, 0.86), c.both(c.absx(0.026, 0.012), c.y(0.64, 0.68), c.nz(0.1, 0.5)))   # the blaze
    else:
        c.base((0.62, 0.61, 0.59), (0.80, 0.79, 0.77), 260.0, ((0.88, 0.87, 0.85), 7.0, 0.55))       # dapples
        c.layer((0.50, 0.49, 0.48), legs, 0.8)
        c.layer((0.88, 0.87, 0.84), hair)
        socks = c.both(c.z(0.32, 0.26), c.either(c.both(c.x(0.0, -0.05), c.y(0.0, 0.2)), c.both(c.x(0.0, 0.05), c.y(0.0, -0.2))))
        c.layer((0.95, 0.94, 0.91), socks)                                              # white socks, near fore and off hind
    c.layer((0.06, 0.05, 0.05), c.z(0.05, 0.03))                                        # the hooves' rims
    c.layer((0.20, 0.17, 0.15), c.both(c.z(0.10, 0.07), c.z(0.0, 0.02)), 0.8)            # the hooves
    c.layer((0.16, 0.13, 0.12), c.y(0.885, 0.915), 0.8)                                 # the dark muzzle
    paint_eyes(c, dict(eye_frames=[eye_frame_at(e, (math.copysign(0.85, e[0]), 0.45, 0.18), 0.016, math.copysign(1.0, e[0]), 6.0)
                                   for e in eyes]), (0.26, 0.15, 0.08), pupil=(0.80, 0.34), width=1.2)   # dark, a wide pupil
    c.bake()
    return mesh, rig


def horse_bay():
    return horse("HorseBay", "bay")


def horse_grey():
    return horse("HorseGrey", "grey")


BUILD = dict(wolf=wolf, fox=fox, bear=bear, warg=warg, lion=lion, doe=doe, stag=stag, goat=goat, squirrel=squirrel, boar=boar, sow=sow,
             horse_bay=horse_bay, horse_grey=horse_grey, sammy=sammy)


def main():
    args = sys.argv[1:]
    folder = None
    if "--preview" in args:
        i = args.index("--preview")
        folder = args[i + 1]
        del args[i:i + 2]
    names = args or list(BUILD)
    for name in names:
        kit.clear()
        mesh, rig = BUILD[name]()
        if folder:
            kit.previews(folder, name, mesh)
        kit.export(os.path.join(OUT, name + ".glb"), mesh, rig)


if __name__ == "__main__":
    main()
