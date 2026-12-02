"""Build Rayna and Nareen, the two scouts, in Blender and export them to models/rayna.glb and nareen.glb
(pip install bpy):

    python tools/models/people.py                     # both
    python tools/models/people.py --preview DIR rayna

Each is built on the joints of the game's people (game/humanoid.py: JOINTS, with the face's jaw, eyelids and
brows), standing as the game's people stand at rest, arms down. The skin of every part goes with the joints
the game's own bodies give it (the hips and chest, the legs, the arms, the head); the lower face goes with the
jaw, the upper lids and lashes with the lids, the brows with the brow joints, so that the game can move the
face (facefile.py). Colours, and what each part is made of (the alpha: see MAT in game/figure.py), are
written into the vertices' colours, as the game's people have them.

What they wear follows their looks in game/humanoid.py (LOOKS["scout"], LOOKS["scout2"]): black boots,
brown trousers, a dark blue tunic under a cuirass of dark brown leather with guards on the shoulders, brown
gloves and bracers, a blue scarf, a bedroll slung across the back, a belt with a pouch, a knife and the
scabbard of a sword; fair hair (Rayna) or black (Nareen) falling below the shoulders, blue eyes and an old
scar on the left cheek (Rayna) or dark brown eyes (Nareen)."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402  (importable once bpy is)
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from kit import blob, cone  # noqa: E402

from game.figure import MAT, skull_y  # noqa: E402
from game.humanoid import JOINTS, LOOKS  # noqa: E402

OUT = os.path.join(kit.ROOT, "models")
CZ = 1.668                  # the middle of the head (humanoid.py)
WHO = dict(rayna="scout", nareen="scout2")

# the parts, each with its own number (a vertex attribute, so the colours and weights know what a vertex is)
TORSO, HEAD, LEG_L, LEG_R, ARM_L, ARM_R, HAIR, CUIRASS, SKIRT, EYE_L, EYE_R, LID_L, LID_R, BROW_L, BROW_R, \
    BELT, BEDROLL, STRAP, SCARF, LACES, GUARD_L, GUARD_R, LASH_L, LASH_R, SCAR, LIP_UP, LIP_LOW = range(27)


def clamp(v, a, b):
    return a if v < a else b if v > b else v


def sstep(a, b, v):
    t = clamp((v - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


# ====================================================================== making the parts
def part(objs, rid, voxel=None, tris=None, smooth=4, relax=0):
    """Join objects into one part; with `voxel`, fuse them into one skin (and thin it to `tris`)."""
    ob = kit._join(objs, "part%d" % rid)
    if voxel:
        rm = ob.modifiers.new("remesh", "REMESH")
        rm.mode = "VOXEL"
        rm.voxel_size = voxel
        if smooth:                      # (a voxel remesh leaves fine terraces along the axes: smooth them away)
            sm = ob.modifiers.new("smooth", "LAPLACIANSMOOTH")
            sm.iterations = smooth * 2
            sm.lambda_factor = 0.9
            sm.use_volume_preserve = True
        for m in list(ob.modifiers):
            bpy.ops.object.modifier_apply(modifier=m.name)
        now = len(ob.data.polygons) * 2
        if tris and now > tris:
            dc = ob.modifiers.new("decimate", "DECIMATE")
            dc.ratio = tris / now
            bpy.ops.object.modifier_apply(modifier=dc.name)
        if relax:                       # (thinned, a skin has flat facets: relax them, keeping its shape)
            lp = ob.modifiers.new("relax", "LAPLACIANSMOOTH")
            lp.iterations = relax
            lp.lambda_factor = 0.35
            lp.use_volume_preserve = True
            bpy.ops.object.modifier_apply(modifier=lp.name)
    attr = ob.data.attributes.new("region", "FLOAT", "POINT")
    for d in attr.data:
        d.value = float(rid)
    return ob


def cut(ob, test):
    """Delete the vertices of an object for which test(co) is true."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if test(v.co)], context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def displace(ob, bumps):
    """Push the skin out (or in) along its normals by gaussian bumps [(centre, sigma, amount)]."""
    me = ob.data
    for v in me.vertices:
        d = 0.0
        for c, sg, a in bumps:
            r2 = (v.co - Vector(c)).length_squared
            d += a * math.exp(-r2 / (2.0 * sg * sg))
        if d:
            v.co += v.normal * d


def rings(seq, xc=0.0, step=0.006):
    """Ellipsoids along rings (z, rx, ry[, dy]), stacked up a vertical axis at x = xc (or xc(z))."""
    out = []
    for a, b in zip(seq[:-1], seq[1:]):
        za, zb = a[0], b[0]
        n = max(2, int(abs(zb - za) / step))
        for k in range(n + 1):
            t = k / n
            z = za + (zb - za) * t
            rx = a[1] + (b[1] - a[1]) * t
            ry = a[2] + (b[2] - a[2]) * t
            dy = (a[3] if len(a) > 3 else 0.0) * (1 - t) + (b[3] if len(b) > 3 else 0.0) * t
            x = xc(z) if callable(xc) else xc
            out.append(blob((x, dy, z), (rx, ry, max(step * 1.4, 0.006)), segs=24, rings=6))
    return out


def chain(pts, radii, step=0.006, squash=(1.0, 1.0)):
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        n = max(2, int((b - a).length / step))
        for k in range(n + 1):
            t = k / n
            r = radii[i] + (radii[i + 1] - radii[i]) * t
            out.append(blob(a.lerp(b, t), (r * squash[0], r * squash[1], r), segs=14, rings=8))
    return out


def curve(pts, radii, res=4):
    """A smooth tube through points, its thickness given at each (a curve with a round bevel, made a mesh):
    brows, lashes, lids, locks of hair, straps."""
    cu = bpy.data.curves.new("c", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 1.0
    cu.bevel_resolution = res
    cu.use_fill_caps = True
    cu.resolution_u = 4
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for q, p, r in zip(sp.points, pts, radii):
        q.co = (p[0], p[1], p[2], 1.0)
        q.radius = r
    sp.order_u = min(3, len(pts))
    sp.use_endpoint_u = True
    ob = bpy.data.objects.new("c", cu)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.convert(target="MESH")
    return bpy.context.active_object


def sculpted_head(e):
    """The skull and the face, sculpted from one dense sphere by moving its points: the jaw narrowed and
    brought forward, cheekbones, brows and chin pushed out, the sockets of the eyes, the hollows under the
    cheekbones and under the lower lip pressed in, a groove along the line between the lips."""
    import numpy as np
    bpy.ops.mesh.primitive_uv_sphere_add(segments=72, ring_count=54, radius=1.0)
    ob = bpy.context.active_object
    me = ob.data
    n = len(me.vertices)
    u = np.empty(n * 3)
    me.vertices.foreach_get("co", u)
    u = u.reshape(n, 3)                                     # (on the unit sphere)
    rx, ry, rz = 0.092, 0.107, 0.122
    c = np.array([0.0, 0.012, CZ])
    p = c + u * np.array([rx, ry, rz])
    nrm = u / np.array([rx, ry, rz])
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    below = np.clip(-u[:, 2], 0.0, 1.0)
    p[:, 0] = c[0] + (p[:, 0] - c[0]) * (1.0 - 0.30 * below ** 1.5)          # the jaw narrows
    p[:, 1] += 0.012 * below                                                   # ... and comes a little forward

    def bump(centre, sigma, amount):
        d2 = ((p - np.array(centre)) ** 2).sum(axis=1)
        return amount * np.exp(-d2 / (2.0 * sigma * sigma))
    out = np.zeros(n)
    for s in (-1.0, 1.0):
        out += bump((s * 0.056, 0.080, CZ - 0.004), 0.020, 0.0075)             # cheekbones
        out += bump((s * 0.036, 0.098, CZ + 0.020), 0.014 * e, -0.0068)        # the sockets of the eyes
        out += bump((s * 0.036, 0.102, CZ + 0.046), 0.016, 0.0035)             # the brow
        out += bump((s * 0.075, 0.060, CZ - 0.040), 0.020, -0.0040)            # under the cheekbones
    out += bump((0.0, 0.098, CZ - 0.104), 0.020, 0.0080)                       # the chin
    out += bump((0.0, 0.106, CZ + 0.004), 0.012, 0.0050)                       # the root of the nose
    out += bump((0.0, 0.108, CZ - 0.078), 0.012, -0.0030)                      # under the lower lip
    out += bump((0.0, 0.112, CZ - 0.012), 0.011, 0.0060)                       # where the nose grows out
    out += bump((0.0, 0.104, CZ - 0.054), 0.012, 0.0018)                       # the muzzle under the lips
    out += bump((0.0, 0.108, CZ - 0.0545), 0.0055, -0.0060)                    # the mouth, pressed in behind the lips
    p += nrm * out[:, None]
    me.vertices.foreach_set("co", p.reshape(-1))
    me.update()
    return ob


def face_shapes():
    """The nose (bridge, tip, wings), the lips (the upper with its bow) and the ears: smooth shapes laid on the
    sculpted face, as the game's detailed heads have them (figure.py)."""
    out = [curve([(0.0, 0.102, CZ + 0.032), (0.0, 0.118, CZ + 0.006), (0.0, 0.129, CZ - 0.013)], [0.0072, 0.0080, 0.0098], 4),
           blob((0.0, 0.1320, CZ - 0.019), (0.0102, 0.0092, 0.0090), segs=20, rings=14)]
    for s in (-1.0, 1.0):
        out.append(blob((s * 0.0098, 0.1225, CZ - 0.024), (0.0062, 0.0066, 0.0055), segs=16, rings=10))
        ear = blob((s * 0.0905, 0.004, CZ - 0.002), (0.0095, 0.0195, 0.0290), (0.0, 0.0, s * -12.0), segs=18, rings=12)
        out.append(ear)
    up = blob((0.0, 0.1102, CZ - 0.0500), (0.0180, 0.0058, 0.0040), segs=28, rings=12)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for v in up.data.vertices:                              # (the bow of the upper lip)
        v.co.z += 0.0014 * math.exp(-(v.co.x / 0.006) ** 2) * (1.0 if v.co.z > CZ - 0.0500 else 0.3)
    lips = [part([up], LIP_UP), part([blob((0.0, 0.1082, CZ - 0.0590), (0.0160, 0.0064, 0.0046), segs=28, rings=12)], LIP_LOW)]
    return out, lips


def dome(co, r, h, rot):
    """The upper half of an ellipsoid (a plate over a shoulder), turned by rot (degrees, XYZ)."""
    ob = blob((0.0, 0.0, 0.0), (r, r, h), segs=20, rings=10)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    cut(ob, lambda c: c.z < -0.002)
    ob.location = co
    ob.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")
    return ob


# ====================================================================== the body
def build(name):
    look = LOOKS[WHO[name]]
    k = look.get("build", 1.0)
    e = look.get("eye_size", 1.0)
    parts = []

    # ---- the torso, with the neck (the tunic, the skin of the neck)
    torso = [(0.90, 0.150, 0.105), (0.96, 0.168, 0.118), (1.04, 0.160, 0.112), (1.12, 0.150, 0.106), (1.24, 0.170, 0.118),
             (1.36, 0.186, 0.124), (1.44, 0.188, 0.114), (1.495, 0.120, 0.090), (1.53, 0.064, 0.062), (1.60, 0.050, 0.050)]
    obs = rings([(z, rx * k, ry * k, 0.004 if z > 1.2 else 0.0) for z, rx, ry in torso])
    parts.append(part(obs, TORSO, 0.004, 3000))

    # ---- the head: one dense sphere sculpted into a skull and a face (no remesh: clean, even skin), with the
    # nose, the lips and the ears as smooth shapes of their own on it
    shapes, lips = face_shapes()
    parts.append(part([sculpted_head(e)] + shapes, HEAD))
    parts += lips

    # ---- the eyes, the upper lids (which close), the lashes, the brows
    for s, eid, lid, lash, brow in ((-1.0, EYE_L, LID_L, LASH_L, BROW_L), (1.0, EYE_R, LID_R, LASH_R, BROW_R)):
        ex, ey, ez = s * 0.036, 0.0975, CZ + 0.021
        # (its pole looks forward: the rings of the mesh round the pupil make the iris round)
        eye = blob((ex, ey, ez), (0.0128 * e, 0.0098 * e, 0.0090 * e), (-90.0, 0.0, 0.0), segs=20, rings=16)
        parts.append(part([eye], eid))
        lidob = blob((0.0, 0.0, 0.0), (0.0142 * e, 0.0106 * e, 0.0114 * e), segs=20, rings=14)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        cut(lidob, lambda c, e=e: c.z < 0.0034 * e or c.y < -0.004 * e)
        lidob.location = (ex, ey + 0.0004 * e, ez + 0.0004 * e)
        parts.append(part([lidob], lid))
        arc = [(ex + s * 0.0125 * e * math.cos(a), ey + (0.0074 + 0.0028 * math.sin(a)) * e,
                ez + (0.0040 + 0.0042 * math.sin(a)) * e) for a in [0.15 + i * (math.pi - 0.3) / 8 for i in range(9)]]
        parts.append(part([curve(arc, [0.0009] * 9, 2)], lash))
        low = [(ex + s * 0.0118 * e * math.cos(a), ey + (0.0068 + 0.0020 * math.sin(a)) * e,
                ez - (0.0060 + 0.0016 * math.sin(a)) * e) for a in [0.3 + i * (math.pi - 0.6) / 6 for i in range(7)]]
        parts.append(part([curve(low, [0.0014] * 7, 2)], HEAD))
        bpts = [(s * (0.016 + 0.034 * t), 0.108 - 0.012 * t * t, CZ + 0.040 + 0.010 * (e - 1.0) + 0.010 * math.sin(t * math.pi * 0.85))
                for t in [i / 5.0 for i in range(6)]]
        parts.append(part([curve(bpts, [0.0034, 0.0036, 0.0032, 0.0028, 0.0022, 0.0010], 3)], brow))
    if look.get("scar"):
        pts = []
        for t in [i / 7.0 for i in range(8)]:
            x, z = -0.043 - 0.019 * t, CZ + 0.004 - 0.050 * t
            pts.append((x, skull_y(x * 0.98, z, CZ) + 0.0030 - 0.004 * t, z))
        parts.append(part([curve(pts, [0.0006, 0.0011, 0.0013, 0.0013, 0.0012, 0.0011, 0.0008, 0.0004], 2)], SCAR))

    # ---- the hair: a cap over the crown, the back and the temples, and long hair falling behind the shoulders
    # (the cap lies behind the face: where its front sinks under the skin of the brow and the temples, the
    # face's own skin makes the hairline)
    obs = [blob((0.0, -0.008, CZ + 0.024), (0.100, 0.110, 0.118))]
    obs += chain([(0.0, -0.070, CZ + 0.020), (0.0, -0.108, CZ - 0.090), (0.0, -0.126, 1.44), (0.0, -0.138, 1.34)],
                 [0.062, 0.064, 0.058, 0.040], step=0.008, squash=(1.55, 0.7))
    for s in (-1.0, 1.0):
        obs += chain([(s * 0.078, -0.010, CZ - 0.010), (s * 0.088, -0.060, CZ - 0.110), (s * 0.098, -0.095, 1.45)],
                     [0.026, 0.024, 0.014], step=0.006)
    hair = part(obs, HAIR, 0.0032, 4500)
    parts.append(hair)
    locks = [curve([(0.045, 0.070, CZ + 0.095), (0.000, 0.100, CZ + 0.078), (-0.050, 0.097, CZ + 0.058), (-0.084, 0.060, CZ + 0.030)],
                   [0.012, 0.013, 0.010, 0.004], 3)]                                            # the fringe swept to the left
    for i in range(9):                                                                          # locks down the back
        a = -0.8 + i * 0.2
        x0 = math.sin(a) * 0.09
        locks.append(curve([(x0, -0.05 - 0.04 * math.cos(a), CZ + 0.05), (x0 * 1.1, -0.11 - 0.02 * math.cos(a), CZ - 0.07),
                            (x0 * 1.15, -0.13, 1.45), (x0 * 1.1 + 0.01 * (i % 3 - 1), -0.142, 1.33 - 0.01 * (i % 2))],
                           [0.012, 0.013, 0.011, 0.003], 2))
    parts.append(part(locks, HAIR))

    # ---- the legs: trousers, and boots with a folded cuff; the foot forward
    for s, rid in ((-1.0, LEG_L), (1.0, LEG_R)):
        def xf(z, s=s):
            return s * (0.105 - 0.005 * clamp((z - 0.51) / 0.43, 0.0, 1.0))
        lr = [(0.99, 0.086, 0.094), (0.87, 0.087, 0.093), (0.70, 0.074, 0.080), (0.56, 0.060, 0.064, 0.005),
              (0.51, 0.058, 0.062, 0.008), (0.44, 0.058, 0.065), (0.375, 0.068, 0.076, -0.010), (0.33, 0.066, 0.074, -0.010),
              (0.20, 0.054, 0.059, -0.004), (0.11, 0.048, 0.052), (0.05, 0.048, 0.053)]
        obs = rings(lr, xf, step=0.008)
        x = s * 0.105
        obs += chain([(x, -0.060, 0.050), (x, 0.000, 0.052), (x, 0.085, 0.046), (x + s * 0.004, 0.165, 0.036),
                      (x + s * 0.006, 0.212, 0.030)], [0.042, 0.050, 0.048, 0.040, 0.026], step=0.008, squash=(1.0, 0.95))
        for (sx, sy), r in zip(((x, -0.066), (x, -0.030), (x, 0.010), (x, 0.050), (x, 0.090), (x + s * 0.003, 0.130),
                                (x + s * 0.005, 0.170), (x + s * 0.006, 0.205)),
                               (0.042, 0.048, 0.050, 0.051, 0.051, 0.048, 0.042, 0.030)):
            obs.append(blob((sx, sy, 0.016), (r, r * 0.9, 0.016)))                               # the sole
        parts.append(part(obs, rid, 0.004, 2200))

    # ---- the tunic's skirt, to above the knee
    sr = [(1.05, 0.166, 0.118), (0.92, 0.198, 0.144), (0.76, 0.222, 0.166), (0.62, 0.234, 0.178)]
    parts.append(part(rings([(z, rx * k, ry * k) for z, rx, ry in sr], step=0.010), SKIRT, 0.005, 1600))

    # ---- the arms: sleeves, bracers, gloved hands with a thumb
    for s, rid in ((-1.0, ARM_L), (1.0, ARM_R)):
        def xf(z, s=s):
            return s * (0.205 + 0.030 * clamp((1.46 - z) / 0.56, 0.0, 1.0)) * k
        ar = [(1.50, 0.050, 0.054), (1.455, 0.066, 0.068), (1.33, 0.057, 0.060), (1.21, 0.049, 0.052), (1.17, 0.047, 0.050),
              (1.10, 0.052, 0.055), (1.02, 0.049, 0.052), (0.94, 0.041, 0.044), (0.90, 0.032, 0.035)]
        obs = rings(ar, xf, step=0.007)
        hx = s * 0.236 * k
        obs.append(blob((hx, 0.006, 0.842), (0.028, 0.045, 0.060)))
        obs.append(blob((hx - s * 0.006, 0.048, 0.866), (0.014, 0.022, 0.032)))                # the thumb
        parts.append(part(obs, rid, 0.0032, 2200))

    # ---- the cuirass, laced at the front; guards over the shoulders
    ar = [(1.02, 0.176, 0.128), (1.12, 0.162, 0.118), (1.24, 0.182, 0.130), (1.36, 0.202, 0.140), (1.44, 0.200, 0.128),
          (1.475, 0.150, 0.104)]
    parts.append(part(rings([(z, rx * k, ry * k, 0.004 if z > 1.2 else 0.0) for z, rx, ry in ar], step=0.008), CUIRASS, 0.004, 2600))
    parts.append(part([blob((0.0, 0.142 * k, 1.16 + i * 0.08), (0.025, 0.005, 0.005)) for i in range(3)], LACES))
    for s, rid in ((-1.0, GUARD_L), (1.0, GUARD_R)):
        obs = [dome((s * (0.212 + 0.016 * i) * k, 0.0, z), r, r * 0.6, (0.0, s * 28.0, 0.0))
               for i, (z, r) in enumerate(((1.462, 0.094), (1.395, 0.084)))]
        parts.append(part(obs, rid, 0.003, 700, smooth=0))

    # ---- the scarf: a roll round the neck, a knot at the left of the throat, two ends hanging
    obs = [blob((math.cos(a) * 0.072, math.sin(a) * 0.070 + 0.004, 1.52 + 0.012 * math.sin(a)), (0.028, 0.028, 0.026))
           for a in [i * math.tau / 24 for i in range(24)]]
    obs.append(blob((-0.040, 0.085, 1.50), (0.028, 0.024, 0.026)))
    obs += chain([(-0.040, 0.095, 1.49), (-0.050, 0.140, 1.40), (-0.055, 0.150, 1.33)], [0.020, 0.018, 0.014], step=0.006,
                 squash=(1.3, 0.5))
    obs += chain([(-0.030, 0.095, 1.49), (-0.010, 0.140, 1.42), (0.000, 0.150, 1.36)], [0.018, 0.016, 0.012], step=0.006,
                 squash=(1.3, 0.5))
    parts.append(part(obs, SCARF, 0.003, 1400))

    # ---- the bedroll across the back, from the right shoulder to the left hip; its ties and its strap
    parts.append(part(chain([(0.17, -0.15, 1.44), (0.0, -0.18, 1.25), (-0.17, -0.165, 1.06)], [0.064, 0.068, 0.064],
                            step=0.010), BEDROLL, 0.005, 1400))
    obs = []
    for t in (0.18, 0.82):
        x, y, z = 0.17 - 0.34 * t, -0.15 - 0.03 * math.sin(t * math.pi) - 0.015 * t, 1.44 - 0.38 * t
        obs += chain([(x + 0.02, y, z + 0.02), (x - 0.02, y, z - 0.02)], [0.071, 0.071], step=0.008)
    parts.append(part(obs, STRAP, 0.004, 700))
    parts.append(part(chain([(0.17, -0.12, 1.47), (0.12, 0.10, 1.40), (0.0, 0.152, 1.25), (-0.12, 0.13, 1.10),
                             (-0.17, -0.10, 1.04)], [0.012] * 5, step=0.006, squash=(1.0, 0.6)), STRAP, 0.003, 700))

    # ---- the belt with its buckle, the pouch, the knife on the right hip, the scabbard on the left
    obs = [blob((math.cos(a) * 0.172 * k, math.sin(a) * 0.128 * k, 1.00), (0.014, 0.014, 0.022))
           for a in [i * math.tau / 36 for i in range(36)]]
    obs.append(blob((0.0, 0.130 * k, 1.00), (0.026, 0.008, 0.026)))
    obs.append(blob((0.135, 0.085, 0.975), (0.044, 0.026, 0.052)))
    obs += chain([(0.150, -0.075, 1.03), (0.150, -0.075, 0.88)], [0.016, 0.012], step=0.006, squash=(0.7, 1.4))
    obs += chain([(0.150, -0.075, 1.03), (0.150, -0.075, 1.12)], [0.012, 0.011], step=0.006)
    obs += chain([(-0.215, 0.008, 0.995), (-0.215, -0.083, 0.19)], [0.014, 0.010], step=0.008, squash=(0.6, 2.0))
    parts.append(part(obs, BELT, 0.003, 2200))

    mesh = kit._join(parts, name.capitalize())
    bpy.ops.object.shade_smooth()
    return mesh, look


# ====================================================================== colours and what things are made of
def paint(mesh, look, name):
    me = mesh.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    skin, hair, eyes = look["skin"], look["hair"], look.get("eyes", (0.3, 0.2, 0.1))
    tunic, armor, belt = look["tunic"], look["armor"], look["belt"]
    lip = (skin[0] * 0.92, skin[1] * 0.76, skin[2] * 0.76)

    def shade(c, f):
        return (min(1.0, c[0] * f), min(1.0, c[1] * f), min(1.0, c[2] * f))

    def noise(p, s):
        return 0.5 + 0.5 * math.sin(p.x * s * 1.7 + math.sin(p.z * s * 0.9) * 2.0 + p.y * s * 1.3)

    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        m = "plain"
        if r == TORSO:
            c, m = (skin, "skin") if p.z > 1.47 else (tunic, "cloth")
        elif r == HEAD:
            c, m = skin, "skin"
            cheek = sum(math.exp(-((p - Vector((s * 0.058, 0.085, CZ - 0.020))).length_squared) / (2 * 0.018 ** 2)) for s in (-1, 1))
            c = (min(1.0, c[0] * (1.0 + 0.03 * cheek)), c[1] * (1.0 - 0.02 * cheek), c[2] * (1.0 - 0.02 * cheek))
            # the lips, the dark line between them (it opens with the jaw), the nostrils
            # (the face's own skin behind the lips is the inside of the mouth: it shows when the jaw opens)
            dz = p.z - (CZ - 0.0545)
            if p.y > 0.085 and (p.x / 0.0150) ** 2 + (dz / (0.0060 if dz > 0 else 0.0068)) ** 2 < 1.0:
                c = (0.22, 0.07, 0.07)
            for s in (-1.0, 1.0):
                if (p - Vector((s * 0.0056, 0.1290, CZ - 0.0285))).length < 0.0032:
                    c = (0.22, 0.13, 0.11)
            if p.y < 0.07:
                c = shade(c, 0.96)
        elif r in (LIP_UP, LIP_LOW):
            c, m = lip, "skin"
        elif r in (EYE_L, EYE_R):
            s = -1.0 if r == EYE_L else 1.0
            e_ = look.get("eye_size", 1.0)
            q = p - Vector((s * 0.036, 0.0975, CZ + 0.021))
            fwd = Vector((q.x / 0.0128, q.y / 0.0090, q.z / 0.0098)).normalized().y if q.length > 0 else 0.0
            c = (0.93, 0.91, 0.88)
            if fwd > 0.80:
                c = shade(eyes, 0.55)
            if fwd > 0.83:
                c = eyes
            if fwd > 0.955:
                c = (0.03, 0.03, 0.04)
        elif r in (LID_L, LID_R):
            c, m = shade(skin, 0.95), "skin"
        elif r in (LASH_L, LASH_R):
            c = (0.10, 0.08, 0.06)
        elif r in (BROW_L, BROW_R):
            c, m = shade(hair, 0.62), "hair"
        elif r == SCAR:
            c, m = (min(1.0, skin[0] * 1.03), min(1.0, skin[1] * 1.00), min(1.0, skin[2] * 1.04)), "skin"
        elif r == HAIR:
            c, m = shade(hair, 0.82 + 0.30 * noise(p, 180.0)), "hair"
        elif r in (LEG_L, LEG_R):
            if p.z > 0.375:
                c, m = look["trousers"], "cloth"
            elif p.z > 0.33:
                c, m = shade(look["boots"], 1.6), "leather"
            elif p.z < 0.026:
                c, m = (0.05, 0.05, 0.05), "leather"
            else:
                c, m = look["boots"], "leather"
        elif r == SKIRT:
            c, m = shade(look.get("skirt", tunic), 0.95 - 0.08 * clamp((1.05 - p.z) / 0.43, 0.0, 1.0)), "cloth"
        elif r in (ARM_L, ARM_R):
            if p.z > 1.10:
                c, m = look["sleeves"], "cloth"
            elif p.z > 0.93:
                c, m = look["bracers"], "leather"
            else:
                c, m = look["gloves"], "leather"
        elif r == CUIRASS:
            edge = p.z < 1.035 or p.z > 1.46
            c, m = shade(armor, 0.75 if edge else 1.0), "leather"
        elif r == LACES:
            c = (0.12, 0.08, 0.05)
        elif r in (GUARD_L, GUARD_R):
            c, m = shade(armor, 0.92), "leather"
        elif r == SCARF:
            c, m = look["scarf"], "wool"
        elif r == BEDROLL:
            stripe = 0.5 + 0.5 * math.sin((p.x * 0.9 - p.z) * 140.0)
            c, m = shade(look["bedroll"], 0.85 + 0.2 * (stripe > 0.85)), "wool"
        elif r == STRAP:
            c, m = shade(belt, 0.9), "leather"
        elif r == BELT:
            c, m = belt, "leather"
            if p.z < 0.99 and p.x > 0.09 and p.y > 0.05:
                c = shade(belt, 1.25)                                   # the pouch
            if p.x < -0.19 and p.z < 0.99:
                c = shade(belt, 0.85)                                   # the scabbard
                if p.z > 0.92:
                    c, m = (0.40, 0.36, 0.30), "metal"                  # its iron throat
            if p.x > 0.13 and p.y < -0.05 and p.z > 1.03:
                c = (0.32, 0.22, 0.14)                                  # the knife's grip
            if abs(p.x) < 0.03 and p.y > 0.12:
                c, m = (0.62, 0.52, 0.26), "metal"                      # the buckle
        else:
            c = (1.0, 0.0, 1.0)
        col.data[v.index].color = (c[0], c[1], c[2], MAT[m])


# ====================================================================== the skeleton and the weights
def weights(mesh):
    """Which joints carry each vertex, and how much (at most two, as the game's people are skinned)."""
    me = mesh.data
    reg = me.attributes["region"].data
    out = []
    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        side = "l" if p.x < 0.0 else "r"
        if r in (TORSO, CUIRASS, BEDROLL, STRAP, LACES):
            if p.z > 1.50 and r == TORSO:
                w = sstep(1.50, 1.58, p.z)
                out.append((("head", w), ("chest", 1.0 - w)))
            else:
                w = sstep(1.03, 1.23, p.z)
                out.append((("chest", w), ("pelvis", 1.0 - w)))
        elif r == SCARF:
            out.append((("chest", 1.0),))
        elif r == BELT:
            out.append((("pelvis", 1.0),))
        elif r == SKIRT:
            wl = clamp((1.0 - p.z) / 0.42, 0.0, 1.0) * 0.62 * clamp(abs(p.x) / 0.08, 0.0, 1.0)
            out.append((("pelvis", 1.0 - wl), ("thigh_" + side, wl)))
        elif r in (LEG_L, LEG_R):
            side = "l" if r == LEG_L else "r"
            if p.z > 0.94:
                w = sstep(0.94, 1.0, p.z)
                out.append((("pelvis", w), ("thigh_" + side, 1.0 - w)))
            elif p.z > 0.44:
                w = sstep(0.44, 0.58, p.z)
                out.append((("thigh_" + side, w), ("shin_" + side, 1.0 - w)))
            else:
                w = sstep(0.055, 0.125, p.z) if p.y < 0.03 else sstep(0.09, 0.16, p.z)
                out.append((("shin_" + side, w), ("foot_" + side, 1.0 - w)))
        elif r in (ARM_L, ARM_R, GUARD_L, GUARD_R):
            side = "l" if r in (ARM_L, GUARD_L) else "r"
            if r in (GUARD_L, GUARD_R):
                out.append((("uarm_" + side, 0.55), ("chest", 0.45)))
            elif p.z > 1.44:
                out.append((("uarm_" + side, 0.4), ("chest", 0.6)))
            elif p.z > 1.03:
                w = sstep(1.11, 1.23, p.z)
                out.append((("uarm_" + side, w), ("farm_" + side, 1.0 - w)))
            else:
                w = sstep(0.87, 0.93, p.z)
                out.append((("farm_" + side, w), ("hand_" + side, 1.0 - w)))
        elif r == HEAD:
            # the lower face goes with the jaw: sharply at the line between the lips, softly over the cheeks
            dz = p.z - (CZ - 0.0545)
            if abs(p.x) < 0.021 and p.y > 0.094 and abs(dz) < 0.012:
                w = 1.0 if dz < 0.0 else 0.0
            else:
                w = sstep(CZ - 0.040, CZ - 0.065, p.z) * sstep(-0.020, 0.030, p.y) * (1.0 - sstep(0.06, 0.085, abs(p.x)) * 0.6)
            # the skin under the brows goes a little with them
            for s, brow in ((-1.0, "brow_l"), (1.0, "brow_r")):
                b = math.exp(-(p - Vector((s * 0.034, 0.104, CZ + 0.045))).length_squared / (2 * 0.016 ** 2)) * 0.8
                if b > 0.05 and w < 0.01:
                    out.append(((brow, b), ("head", 1.0 - b)))
                    break
            else:
                out.append((("jaw", w), ("head", 1.0 - w)))
        elif r in (EYE_L, EYE_R, SCAR, LIP_UP):
            out.append((("head", 1.0),))
        elif r == LIP_LOW:
            out.append((("jaw", 1.0),))
        elif r in (LID_L, LASH_L):
            out.append((("lid_l", 1.0),))
        elif r in (LID_R, LASH_R):
            out.append((("lid_r", 1.0),))
        elif r == BROW_L:
            out.append((("brow_l", 1.0),))
        elif r == BROW_R:
            out.append((("brow_r", 1.0),))
        elif r == HAIR:
            w = sstep(CZ - 0.20, CZ - 0.08, p.z)
            out.append((("head", w), ("chest", 1.0 - w)))
        else:
            out.append((("head", 1.0),))
    return out


def rig(mesh):
    """The armature of the game's people, the skin weighted to it by the rules above."""
    pos = {n: Vector(p) for n, _parent, p in JOINTS}
    kids = {}
    for n, parent, _p in JOINTS:
        if parent:
            kids.setdefault(parent, []).append(n)
    tails = dict(head=(0.0, 0.0, 1.80), hand_l=(-0.24, 0.0, 0.80), hand_r=(0.24, 0.0, 0.80), foot_l=(-0.105, 0.15, 0.03),
                 foot_r=(0.105, 0.15, 0.03), jaw=(0.0, 0.10, 1.585), lid_l=(-0.036, 0.115, 1.689), lid_r=(0.036, 0.115, 1.689),
                 brow_l=(-0.036, 0.105, 1.715), brow_r=(0.036, 0.105, 1.715), chest=(0.0, 0.0, 1.54), pelvis=(0.0, 0.0, 1.17))
    bones = []
    for n, parent, p in JOINTS:
        t = tails.get(n)
        if t is None:
            t = pos[kids[n][0]] if n in kids else (p[0], p[1], p[2] + 0.05)
        bones.append((n, p, tuple(t), parent))
    arm = bpy.data.armatures.new(mesh.name + "Rig")
    ob = bpy.data.objects.new(mesh.name + "Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for n, h, t, parent in bones:
        b = arm.edit_bones.new(n)
        b.head, b.tail = Vector(h), Vector(t)
        if parent:
            b.parent = made[parent]
        made[n] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    groups = {n: mesh.vertex_groups.new(name=n) for n, _p, _q in JOINTS}
    for i, ws in enumerate(weights(mesh)):
        for j, w in ws:
            if w > 1e-4:
                groups[j].add([i], w, "REPLACE")
    mesh.parent = ob
    mod = mesh.modifiers.new("rig", "ARMATURE")
    mod.object = ob
    return ob


def export(path, mesh, rig_ob):
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    rig_ob.select_set(True)
    bpy.context.view_layer.objects.active = rig_ob
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_yup=True, export_def_bones=False, export_vertex_color="ACTIVE",
                              export_all_vertex_colors=False)
    print("%s: %d triangles, %d joints -> %s" % (os.path.basename(path), sum(len(p.vertices) - 2 for p in mesh.data.polygons),
                                                len(rig_ob.data.bones), path))


def preview_material(mesh):
    """For the pictures only: a material showing the vertex colours."""
    mat = bpy.data.materials.new("vc")
    mat.use_nodes = True
    nt = mat.node_tree
    attr = nt.nodes.new("ShaderNodeVertexColor")
    attr.layer_name = "Col"
    nt.links.new(attr.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    nt.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.8
    mesh.data.materials.append(mat)


def main():
    args = sys.argv[1:]
    folder = None
    if "--preview" in args:
        i = args.index("--preview")
        folder = args[i + 1]
        del args[i:i + 2]
    for name in args or list(WHO):
        kit.clear()
        mesh, look = build(name)
        paint(mesh, look, name)
        rig_ob = rig(mesh)
        if folder:
            preview_material(mesh)
            kit.previews(folder, name, mesh)
            face(folder, name, mesh)
            mesh.data.materials.clear()
        export(os.path.join(OUT, name + ".glb"), mesh, rig_ob)


def face(folder, name, mesh):
    """A close picture of the face (for looking at it)."""
    sc = bpy.context.scene
    cam = bpy.data.objects.new("facecam", bpy.data.cameras.new("facecam"))
    cam.data.lens = 85
    sc.collection.objects.link(cam)
    sc.camera = cam
    sun = bpy.data.objects.new("sun2", bpy.data.lights.new("sun2", "SUN"))
    sun.data.energy = 3.0
    sun.rotation_euler = Euler((math.radians(50), 0.0, math.radians(150)), "XYZ")
    sc.collection.objects.link(sun)
    for label, pos in (("face", (0.12, 0.62, CZ + 0.02)), ("face_side", (0.55, 0.12, CZ + 0.02))):
        cam.location = pos
        cam.rotation_euler = (Vector((0.0, 0.05, CZ - 0.01)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    bpy.data.objects.remove(sun)


if __name__ == "__main__":
    main()
