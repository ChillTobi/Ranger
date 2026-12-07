"""Build people in Blender and export them to models/<name>.glb (pip install bpy): Rayna and Nareen, the two
scouts, the folk of the hunters' camp: Garrick, Mira, Lilly and old Oswin, and the farm's: Amara, Bram and Tiko.

    python tools/models/people.py                     # all of them
    python tools/models/people.py --preview DIR rayna garrick

Each is built on the joints of the game's people (game/humanoid.py: JOINTS, with the face's jaw, eyelids and
brows), standing as the game's people stand at rest, arms down. The skin of every part goes with the joints
the game's own bodies give it (the hips and chest, the legs, the arms, the head); the lower face goes with the
jaw, the upper lids and lashes with the lids, the brows with the brow joints, so that the game can move the
face (facefile.py). Colours, and what each part is made of (the alpha: see MAT in game/figure.py), are
written into the vertices' colours, as the game's people have them.

What they wear follows their looks in game/humanoid.py (LOOKS): Garrick a brown jerkin over linen sleeves, a
green cloak, a hunting hat with a red feather, a black beard, an axe through his belt; Mira a linen blouse and
a long skirt, a green cloak, red hair loose over it, a necklace with a violet stone, a bag of herbs and a
knife; Lilly a dark red short tunic under a vest of fox fur, red hair in a tail, a knife; Oswin a tunic of
olive wool, bracers, white hair thin on top and a long white beard. (The quivers on Garrick's and Lilly's
backs are added by the game: models/quiver.glb.) The scouts (LOOKS["scout"], LOOKS["scout2"]): black boots,
brown trousers, a dark blue tunic under a cuirass of dark brown leather with guards on the shoulders, brown
gloves and bracers, a blue scarf, a bedroll slung across the back, a belt with a pouch, a knife and the
scabbard of a sword; fair hair (Rayna) or black (Nareen) falling below the shoulders, blue eyes and an old
scar on the left cheek (Rayna) or dark brown eyes (Nareen). The farm (LOOKS["farmwife"], "farmer", "farmboy"):
Amara a long madder-red dress under a linen apron tied behind, black hair loose down to her hips; Bram bald
under a wide felt hat, a linen shirt with its sleeves rolled up, braces; Tiko short black hair under a straw
hat, a blue-grey shirt with rolled sleeves. The bandits (LOOKS["bandit"], "bandit_archer", "bandit_brute"): a
hood over the head with its cape over the shoulders and a cloth over the lower face (the archer's quiver is
added by the game), or the brute: bare arms, a black beard and an iron cap with a nose guard."""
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
WHO = dict(rayna="scout", nareen="scout2", garrick="hunter", mira="herbalist", lilly="lilly", oswin="elder",
           amara="farmwife", bram="farmer", tiko="farmboy",
           bandit="bandit", bandit_archer="bandit_archer", bandit_brute="bandit_brute", selene="witch",
           ranger="ranger", ranger_f="ranger_f", bjorn="barbarian")
# what the looks do not say: a man's face and shoulders, an old one's, a grown woman's figure
PEOPLE = dict(garrick=dict(male=True), oswin=dict(male=True, old=True), mira=dict(bust=True), amara=dict(bust=True),
              bram=dict(male=True, rolled=True), tiko=dict(rolled=True),
              bandit=dict(male=True), bandit_archer=dict(male=True), bandit_brute=dict(male=True),
              selene=dict(bust=True), ranger=dict(male=True), ranger_f=dict(bust=True),
              bjorn=dict(male=True, muscle=True))

# the parts, each with its own number (a vertex attribute, so the colours and weights know what a vertex is)
TORSO, HEAD, LEG_L, LEG_R, ARM_L, ARM_R, HAIR, CUIRASS, SKIRT, EYE_L, EYE_R, LID_L, LID_R, BROW_L, BROW_R, \
    BELT, BEDROLL, STRAP, SCARF, LACES, GUARD_L, GUARD_R, LASH_L, LASH_R, SCAR, LIP_UP, LIP_LOW, \
    BEARD, MOUSTACHE, HAT, HATBAND, FEATHER, VEST, HEM, CLOAK, CLASP, NECKLACE, STONE, SHEATH, KNIFEGRIP, AXEHAFT, \
    AXEHEAD, BAG, HERBS, BAGSTRAP, TIE, APRON, BRACES, HOOD, MASK, HELMET, NOSEGUARD = range(52)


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


def nose(p, male=False):
    """The nose, grown out of the face: a surface in front of it (how far forward, for each point across and
    up the face) laid over the face with a soft join, so that it rises out of the cheeks and the brow with no
    edge. The bridge from between the eyes, widening down to a round tip; under the tip it turns back in to
    the lip; the wings of the nostrils swell on each side of the tip. Returns the new Y of the points."""
    import numpy as np
    m = 1.08 if male else 1.0
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    z_root, z_tip = CZ + 0.030, CZ - 0.016
    d_root, d_tip = 0.1060, 0.1060 + 0.0300 * m
    a = np.clip((z_root - z) / (z_root - z_tip), 0.0, 1.0)
    depth = d_root + (d_tip - d_root) * (0.85 * a + 0.15 * a * a)
    below = np.clip(z_tip - z, 0.0, None)
    depth = depth - below ** 2 / 0.0018                             # (below the tip the ridge falls away fast)
    w = (0.0062 + 0.0050 * a) * m                                   # half the width of the bridge
    ridge = depth - x ** 2 / (1.4 * w)

    def smax(a_, b_, k):
        h = np.clip(0.5 + 0.5 * (a_ - b_) / k, 0.0, 1.0)
        return b_ + (a_ - b_) * h + k * h * (1.0 - h)
    r = 0.0088 * m                                                  # the tip: a ball the ridge runs into
    q = r * r - x ** 2 - (z - (z_tip - 0.002)) ** 2
    tip = np.where(q > 0.0, d_tip + 0.0012 - r + np.sqrt(np.clip(q, 0.0, None)), 0.0)
    shape = smax(ridge, tip, 0.0030)
    for s in (-1.0, 1.0):                                           # the wings of the nostrils
        wing = 0.060 + 0.0665 * m * np.exp(-((x - s * 0.0105 * m) ** 2 / (2 * (0.0050 * m) ** 2) +
                                             (z - (CZ - 0.0225)) ** 2 / (2 * (0.0046 * m) ** 2)))
        shape = smax(shape, wing, 0.0030)
    front = y > 0.085
    return np.where(front, smax(y, shape, 0.0060), y)


def sculpted_head(e, male=False, old=False, edgy=False, fierce=False):
    """The skull and the face, sculpted from one dense sphere by moving its points: the jaw narrowed and
    brought forward, cheekbones, brows and chin pushed out, the sockets of the eyes, the hollows under the
    cheekbones and under the lower lip pressed in, a groove along the line between the lips."""
    import numpy as np
    bpy.ops.mesh.primitive_uv_sphere_add(segments=72, ring_count=54, radius=1.0)
    ob = bpy.context.active_object
    me = ob.data
    # finer where the nose is to grow out of the face (cut into a finer grid there, back onto the sphere)
    bm = bmesh.new()
    bm.from_mesh(me)

    def at_nose(v):
        return abs(v.co.x) < 0.30 and v.co.y > 0.70 and -0.42 < v.co.z < 0.40
    edges = [ed for ed in bm.edges if at_nose(ed.verts[0]) and at_nose(ed.verts[1])]
    bmesh.ops.subdivide_edges(bm, edges=edges, cuts=3, use_grid_fill=True)
    for v in bm.verts:
        v.co.normalize()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    bm.to_mesh(me)
    bm.free()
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
    narrow = (0.14 if edgy else 0.20) if male else (0.26 if edgy else 0.30)
    if fierce:
        narrow = 0.06                                       # (Bjorn: a broad jaw)
    p[:, 0] = c[0] + (p[:, 0] - c[0]) * (1.0 - narrow * below ** 1.5)   # the jaw narrows
    p[:, 1] += 0.012 * below                                                   # ... and comes a little forward
    if fierce:
        # (Bjorn, the user: "still too round") a blocky skull and a broad square jaw: the head's section
        # pushed from an ellipse towards a rounded square, at the sides and the back of the skull and all
        # round the jaw, but not round the eyes (they stay where they sit)
        q = (p - c) / np.array([rx, ry, rz])
        a, b, z_ = np.abs(q[:, 0]), np.abs(q[:, 1]), q[:, 2]
        n2 = np.sqrt(a * a + b * b) + 1e-9
        n4 = (a ** 4 + b ** 4) ** 0.25 + 1e-9
        w = np.maximum(np.clip((0.55 - q[:, 1]) / 0.30, 0.0, 1.0), np.clip((-z_ - 0.30) / 0.25, 0.0, 1.0))
        k = 1.0 + 0.75 * (n2 / n4 - 1.0) * w
        p[:, 0] = c[0] + (p[:, 0] - c[0]) * k
        p[:, 1] = c[1] + (p[:, 1] - c[1]) * k
        # ... and the jaw seen from the front: square at its angles, not tapering to the chin
        jaw = np.clip((-z_ - 0.25) / 0.35, 0.0, 1.0)
        a2, c2 = np.abs(q[:, 0]), np.abs(z_)
        m2 = np.sqrt(a2 * a2 + c2 * c2) + 1e-9
        m4 = (a2 ** 4 + c2 ** 4) ** 0.25 + 1e-9
        kj = 1.0 + 0.6 * (m2 / m4 - 1.0) * jaw
        p[:, 0] = c[0] + (p[:, 0] - c[0]) * kj
        p[:, 2] = c[2] + (p[:, 2] - c[2]) * (1.0 + 0.35 * (m2 / m4 - 1.0) * jaw)
        # ... and the crown: lower and flatter, square at its corners seen from the front and from the side
        top = np.clip((z_ - 0.20) / 0.40, 0.0, 1.0) * np.clip((0.62 - q[:, 1]) / 0.25, 0.0, 1.0)   # (not the brow)
        for i in (0, 1):
            h = np.abs(q[:, i])
            r2 = np.sqrt(h * h + z_ * z_) + 1e-9
            r4 = (h ** 4 + z_ ** 4) ** 0.25 + 1e-9
            kt = 1.0 + 0.55 * (r2 / r4 - 1.0) * top
            p[:, i] = c[i] + (p[:, i] - c[i]) * kt
        p[:, 2] = c[2] + (p[:, 2] - c[2]) * (1.0 - 0.10 * top)

    def bump(centre, sigma, amount):
        d2 = ((p - np.array(centre)) ** 2).sum(axis=1)
        return amount * np.exp(-d2 / (2.0 * sigma * sigma))
    out = np.zeros(n)
    for s in (-1.0, 1.0):
        out += bump((s * 0.056, 0.080, CZ - 0.004), 0.020, 0.0075)             # cheekbones
        out += bump((s * 0.036, 0.098, CZ + 0.020), 0.014 * e, -0.0068)        # the sockets of the eyes
        out += bump((s * 0.036, 0.102, CZ + 0.046), 0.016, 0.0035)             # the brow
        out += bump((s * 0.075, 0.060, CZ - 0.040), 0.020, -0.0040)            # under the cheekbones
    out += bump((0.0, 0.098, CZ - 0.104), 0.020, 0.0110 if male else 0.0080)  # the chin
    if male:
        for s in (-1.0, 1.0):
            out += bump((s * 0.030, 0.104, CZ + 0.040), 0.016, 0.0040)         # a heavier brow
            out += bump((s * 0.066, 0.040, CZ - 0.085), 0.020, 0.0045)         # the angle of the jaw
    if edgy:                                                                   # a harder, leaner face
        for s in (-1.0, 1.0):
            out += bump((s * 0.058, 0.078, CZ - 0.002), 0.016, 0.0040)          # higher, sharper cheekbones
            out += bump((s * 0.072, 0.058, CZ - 0.045), 0.016, -0.0035)         # deeper hollows under them
            out += bump((s * 0.034, 0.104, CZ + 0.042), 0.013, 0.0030 if male else 0.0015)   # the brow ridge
            out += bump((s * 0.064, 0.040, CZ - 0.088), 0.016, 0.0050 if male else 0.0022)   # the angle of the jaw
            out += bump((s * 0.013, 0.100, CZ - 0.106), 0.010, 0.0030 if male else 0.0015)   # a square chin
    if fierce:                                                                 # a scowl (Bjorn)
        for s in (-1.0, 1.0):
            out += bump((s * 0.026, 0.106, CZ + 0.043), 0.010, 0.0060)          # the brow, heavy and drawn down
            out += bump((s * 0.044, 0.104, CZ + 0.046), 0.011, 0.0035)
            out += bump((s * 0.040, 0.100, CZ + 0.008), 0.010, -0.0020)         # the eyes deep under it
            out += bump((s * 0.022, 0.112, CZ - 0.058), 0.007, -0.0018)         # the corners of the mouth, down
        out += bump((0.0, 0.110, CZ + 0.036), 0.007, 0.0030)                   # the frown bunched between the brows
        for s in (-1.0, 1.0):                                                  # hard planes: brow ridge, cheekbones,
            out += bump((s * 0.042, 0.100, CZ + 0.060), 0.016, 0.0030)          # the angles of the jaw, a square chin
            out += bump((s * 0.060, 0.080, CZ - 0.004), 0.011, 0.0085)
            out += bump((s * 0.072, 0.046, CZ - 0.074), 0.013, 0.0095)
            out += bump((s * 0.018, 0.100, CZ - 0.106), 0.010, 0.0060)
            out += bump((s * 0.068, 0.074, CZ - 0.038), 0.010, -0.0045)         # flat under the cheekbones
            out += bump((s * 0.074, 0.050, CZ + 0.042), 0.014, -0.0045)         # the temples drawn in
    if old:
        for s in (-1.0, 1.0):
            out += bump((s * 0.068, 0.068, CZ - 0.045), 0.016, -0.0035)        # the cheeks fallen in
            out += bump((s * 0.070, 0.050, CZ + 0.055), 0.016, -0.0025)        # the temples
    out += bump((0.0, 0.106, CZ + 0.004), 0.012, 0.0050)                       # the root of the nose
    out += bump((0.0, 0.108, CZ - 0.078), 0.012, -0.0030)                      # under the lower lip
    out += bump((0.0, 0.104, CZ - 0.054), 0.012, 0.0018)                       # the muzzle under the lips
    out += bump((0.0, 0.108, CZ - 0.0545), 0.0055, -0.0060)                    # the mouth, pressed in behind the lips
    p += nrm * out[:, None]
    p[:, 1] = nose(p, male)
    me.vertices.foreach_set("co", p.reshape(-1))
    me.update()
    return ob


def face_shapes(male=False):
    """The lips (the upper with its bow) and the ears: smooth shapes laid on the
    sculpted face, as the game's detailed heads have them (figure.py)."""
    out = []                                        # (the nose is sculpted into the head: see nose())
    for s in (-1.0, 1.0):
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
    who = PEOPLE.get(name, {})
    male, old = who.get("male", False), who.get("old", False)
    k = look.get("build", 1.0)
    e = look.get("eye_size", 1.0)
    robe, short = look.get("robe", False), look.get("short_tunic", False)
    parts = []

    # ---- the torso, with the neck (the tunic, the skin of the neck); a man's shoulders a little broader
    sh = 1.06 if male else 1.0
    muscle = who.get("muscle", False)
    if muscle:
        sh = 1.13                                       # (a strong man: broad in the shoulders)
    torso = [(0.90, 0.150, 0.105), (0.96, 0.168, 0.118), (1.04, 0.160, 0.112), (1.12, 0.150, 0.106), (1.24, 0.170 * sh, 0.118),
             (1.36, 0.186 * sh, 0.124), (1.44, 0.188 * sh, 0.114), (1.495, 0.120, 0.090), (1.53, 0.064, 0.062), (1.60, 0.050, 0.050)]
    obs = rings([(z, rx * k, ry * k, 0.004 if z > 1.2 else 0.0) for z, rx, ry in torso])
    if not look.get("armor"):                           # the shoulders, rounded over into the arms
        obs += [blob((s * 0.165 * k * sh, 0.0, 1.455), (0.070 * k, 0.064 * k, 0.052)) for s in (-1.0, 1.0)]
    if who.get("bust"):
        obs += [blob((s * 0.068 * k, 0.098 * k, 1.325), (0.058 * k, 0.040 * k, 0.050)) for s in (-1.0, 1.0)]
    if muscle:                                          # the chest under the tunic, and the neck thick to the shoulders
        obs += [blob((s * 0.078 * k, 0.092 * k, 1.34), (0.078 * k, 0.040 * k, 0.060)) for s in (-1.0, 1.0)]
        obs += [blob((s * 0.085, -0.010, 1.495), (0.080, 0.060, 0.040)) for s in (-1.0, 1.0)]
    parts.append(part(obs, TORSO, 0.004, 3000))

    # ---- the head: one dense sphere sculpted into a skull and a face (no remesh: clean, even skin), with the
    # nose, the lips and the ears as smooth shapes of their own on it
    shapes, lips = face_shapes(male)
    fierce = look.get("fierce", False)
    parts.append(part([sculpted_head(e, male, old, look.get("edgy", False), fierce)] + shapes, HEAD))
    parts += lips

    # ---- the eyes, the upper lids (which close), the lashes, the brows
    for s, eid, lid, lash, brow in ((-1.0, EYE_L, LID_L, LASH_L, BROW_L), (1.0, EYE_R, LID_R, LASH_R, BROW_R)):
        ex, ey, ez = s * 0.036, 0.0975, CZ + 0.021
        # (its pole looks forward: the rings of the mesh round the pupil make the iris round)
        # (a deep-set eye, look "eye_turn": turned a little outward, so that its iris sits in the middle of the
        # opening seen from before; the pole turns with it, and the iris stays round on its rings)
        eye = blob((ex, ey, ez), (0.0128 * e, 0.0098 * e, 0.0090 * e), (-90.0, 0.0, -s * look.get("eye_turn", 0.0)),
                   segs=28 if look.get("eye_turn") else 20, rings=22 if look.get("eye_turn") else 16)
        parts.append(part([eye], eid))
        lidob = blob((0.0, 0.0, 0.0), (0.0142 * e, 0.0106 * e, 0.0114 * e), segs=20, rings=14)
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        cut(lidob, lambda c, e=e: c.z < 0.0034 * e or c.y < -0.004 * e)
        lidob.location = (ex, ey + 0.0004 * e, ez + (0.0004 - (0.0018 if fierce else 0.0)) * e)
        parts.append(part([lidob], lid))
        arc = [(ex + s * 0.0125 * e * math.cos(a), ey + (0.0074 + 0.0028 * math.sin(a)) * e,
                ez + (0.0040 + 0.0042 * math.sin(a) - (0.0018 if fierce else 0.0)) * e)
               for a in [0.15 + i * (math.pi - 0.3) / 8 for i in range(9)]]
        parts.append(part([curve(arc, [0.0009 if not male else 0.0007] * 9, 2)], lash))
        low = [(ex + s * 0.0118 * e * math.cos(a), ey + (0.0068 + 0.0020 * math.sin(a)) * e,
                ez - (0.0060 + 0.0016 * math.sin(a)) * e) for a in [0.3 + i * (math.pi - 0.6) / 6 for i in range(7)]]
        parts.append(part([curve(low, [0.0014] * 7, 2)], HEAD))
        bw = look.get("brows", 1.35 if male else 1.0)                   # (a man's brows heavier, and lower)
        arch = (0.006 if male else 0.010) * (0.6 if look.get("edgy") else 1.0)     # (an edgy face: straighter brows)
        low_ = (0.004 if male else 0.0) + (0.002 if look.get("edgy") else 0.0)
        bpts = [(s * (0.016 + 0.034 * t), 0.108 + 0.0016 * (bw - 1.0) + ((0.0055 if male else 0.0030) if look.get("edgy") else 0.0) - 0.012 * t * t
                 + ((0.0070 - 0.0025 * t) if fierce else 0.0),                 # (out on the heavier brow)
                 CZ + 0.040 - low_ + 0.010 * (e - 1.0) + arch * math.sin(t * math.pi * 0.85)
                 - ((0.012 * (1.0 - t) ** 1.4 - 0.002 * t) if fierce else 0.0))
                for t in [i / 5.0 for i in range(6)]]
        parts.append(part([curve(bpts, [r * bw for r in (0.0034, 0.0036, 0.0032, 0.0028, 0.0022, 0.0010)], 3)], brow))
    if look.get("scar"):
        pts = []
        for t in [i / 7.0 for i in range(8)]:
            x, z = -0.043 - 0.019 * t, CZ + 0.004 - 0.050 * t
            pts.append((x, skull_y(x * 0.98, z, CZ) + 0.0030 - 0.004 * t, z))
        parts.append(part([curve(pts, [0.0006, 0.0011, 0.0013, 0.0013, 0.0012, 0.0011, 0.0008, 0.0004], 2)], SCAR))

    if not look.get("hood") or look.get("hood_down"):   # (under a hood the hair does not show)
        parts += hair(look, who)
    if look.get("hood"):
        parts += hood(look.get("hood_down", False))
    if look.get("mask"):
        parts += face_mask(e, male)
    if look.get("helmet"):
        parts += helmet()
    if look.get("beard"):
        parts += beard(old)
    if look.get("hat"):
        parts += hat(look.get("hat_style"), look.get("bald", False))

    # ---- the legs: trousers, and boots with a folded cuff; the foot forward
    for s, rid in ((-1.0, LEG_L), (1.0, LEG_R)):
        def xf(z, s=s):
            return s * (0.105 - 0.005 * clamp((z - 0.51) / 0.43, 0.0, 1.0))
        lr = [(0.99, 0.086, 0.094), (0.87, 0.087, 0.093), (0.70, 0.074, 0.080), (0.56, 0.060, 0.064, 0.005),
              (0.51, 0.058, 0.062, 0.008), (0.44, 0.058, 0.065), (0.375, 0.068, 0.076, -0.010), (0.33, 0.066, 0.074, -0.010),
              (0.20, 0.054, 0.059, -0.004), (0.11, 0.048, 0.052), (0.05, 0.048, 0.053)]
        if look.get("big_boots"):                       # (big boots: wider, and higher up the calf)
            lr = [(z, rx * (1.16 if z < 0.47 else 1.0), ry * (1.16 if z < 0.47 else 1.0)) + tuple(rest)
                  for z, rx, ry, *rest in lr]
        obs = rings(lr, xf, step=0.008)
        x = s * 0.105
        obs += chain([(x, -0.060, 0.050), (x, 0.000, 0.052), (x, 0.085, 0.046), (x + s * 0.004, 0.165, 0.036),
                      (x + s * 0.006, 0.212, 0.030)], [0.042, 0.050, 0.048, 0.040, 0.026], step=0.008, squash=(1.0, 0.95))
        for (sx, sy), r in zip(((x, -0.066), (x, -0.030), (x, 0.010), (x, 0.050), (x, 0.090), (x + s * 0.003, 0.130),
                                (x + s * 0.005, 0.170), (x + s * 0.006, 0.205)),
                               (0.042, 0.048, 0.050, 0.051, 0.051, 0.048, 0.042, 0.030)):
            obs.append(blob((sx, sy, 0.016), (r, r * 0.9, 0.016)))                               # the sole
        parts.append(part(obs, rid, 0.004, 2200))

    # ---- the tunic's skirt: to above the knee, to mid thigh (a short tunic), or a long skirt to the ankles
    if robe:
        sr = [(1.05, 0.166, 0.118), (0.92, 0.200, 0.150), (0.70, 0.235, 0.185), (0.45, 0.262, 0.215), (0.16, 0.285, 0.240),
              (0.13, 0.283, 0.238)]
    elif look.get("fur_skirt"):                     # (a fur wrapped all round, down to the knees)
        sr = [(1.06, 0.166, 0.120), (0.94, 0.198, 0.146), (0.80, 0.222, 0.168), (0.66, 0.232, 0.178),
              (0.55, 0.236, 0.182)]
    elif short:
        sr = [(1.05, 0.166, 0.118), (0.92, 0.196, 0.142), (0.79, 0.214, 0.158)]
    else:
        sr = [(1.05, 0.166, 0.118), (0.92, 0.198, 0.144), (0.76, 0.222, 0.166), (0.62, 0.234, 0.178)]
    fk = 1.07 if look.get("fur_skirt") else 1.0         # (a fur wrapped round the waist, over the trousers)
    obs = rings([(z, rx * k * fk, ry * k * fk) for z, rx, ry in sr], step=0.010)
    sk = part(obs, SKIRT, 0.005, 2400 if robe else 1600)
    if look.get("fur_skirt"):
        for v in sk.data.vertices:                      # (tufted, its lower edge ragged)
            n = v.normal
            v.co += n * 0.004 * math.sin(v.co.x * 260.0 + math.sin(v.co.z * 150.0) * 2.0) * math.sin(v.co.y * 230.0 + v.co.z * 80.0)
            if v.co.z < 0.58:
                v.co.z -= 0.014 * (0.5 + 0.5 * math.sin(math.atan2(v.co.y, v.co.x) * 11.0))
    if robe:                                        # (folds down the long skirt)
        for v in sk.data.vertices:
            a = math.atan2(v.co.y, v.co.x)
            f = 0.006 * clamp((1.0 - v.co.z) / 0.6, 0.0, 1.0) * math.sin(a * 9.0)
            v.co.x += math.cos(a) * f
            v.co.y += math.sin(a) * f
    parts.append(sk)

    # ---- the arms: sleeves, bracers, hands (gloved, or bare) with a thumb
    for s, rid in ((-1.0, ARM_L), (1.0, ARM_R)):
        def xf(z, s=s):
            return s * (0.205 * (sh if z > 1.33 else 1.0) + 0.030 * clamp((1.46 - z) / 0.56, 0.0, 1.0)) * k
        top = [(1.50, 0.050, 0.054), (1.455, 0.066, 0.068)] if look.get("armor") else [(1.492, 0.018, 0.020), (1.475, 0.040, 0.044), (1.452, 0.056, 0.060), (1.43, 0.062, 0.064)]
        rolled = who.get("rolled", False)
        ar = top + [(1.33, 0.057, 0.060), (1.21, 0.049, 0.052)] + ([(1.20, 0.058, 0.061), (1.175, 0.057, 0.060)] if rolled else []) + [(1.17, 0.047, 0.050),
              (1.10, 0.052 if look.get("bracers") or look.get("gloves") else 0.048, 0.055),
              (1.02, 0.049 if look.get("bracers") else 0.045, 0.052), (0.94, 0.041, 0.044), (0.90, 0.032, 0.035)]
        if muscle:                                      # thick arms: the upper arm most, the forearm too
            ar = [(z, rx * (1.24 if z > 1.17 else 1.14 if z > 0.95 else 1.06), ry * (1.24 if z > 1.17 else 1.14 if z > 0.95 else 1.06))
                  for z, rx, ry in ar]
        obs = rings(ar, xf, step=0.007)
        if muscle:                                      # the biceps in front, the triceps behind, the forearm's swell
            obs.append(blob((xf(1.27), 0.026, 1.27), (0.052, 0.046, 0.075)))
            obs.append(blob((xf(1.31), -0.024, 1.31), (0.050, 0.044, 0.080)))
            obs.append(blob((xf(1.08), 0.010, 1.08), (0.052, 0.054, 0.060)))
        hx = s * 0.236 * k
        bare = not look.get("gloves")
        obs.append(blob((hx, 0.006, 0.842), (0.026 if bare else 0.028, 0.043 if bare else 0.045, 0.060)))
        obs.append(blob((hx - s * 0.006, 0.048, 0.866), (0.013 if bare else 0.014, 0.021, 0.031)))  # the thumb
        parts.append(part(obs, rid, 0.0032, 2200))

    # ---- what is worn over the tunic: a cuirass (the scouts), a fur vest (Lilly), a cloak (Garrick, Mira)
    if look.get("armor"):
        ar = [(1.02, 0.176, 0.128), (1.12, 0.162, 0.118), (1.24, 0.182, 0.130), (1.36, 0.202, 0.140), (1.44, 0.200, 0.128),
              (1.475, 0.150, 0.104)]
        parts.append(part(rings([(z, rx * k, ry * k, 0.004 if z > 1.2 else 0.0) for z, rx, ry in ar], step=0.008), CUIRASS, 0.004, 2600))
        parts.append(part([blob((0.0, 0.142 * k, 1.16 + i * 0.08), (0.025, 0.005, 0.005)) for i in range(3)], LACES))
        for s, rid in ((-1.0, GUARD_L), (1.0, GUARD_R)):
            obs = [dome((s * (0.212 + 0.016 * i) * k, 0.0, z), r, r * 0.6, (0.0, s * 28.0, 0.0))
                   for i, (z, r) in enumerate(((1.462, 0.094), (1.395, 0.084)))]
            parts.append(part(obs, rid, 0.003, 700, smooth=0))
    if look.get("vest"):
        parts += vest(k * (1.06 if muscle else 1.0), open_front=muscle)
    if look.get("cloak"):
        cl = cloak(robe, k)
        if look.get("gold"):                    # (Selene's cloak has no clasp over her necklace)
            bpy.data.objects.remove(cl.pop(), do_unlink=True)
        parts += cl

    # ---- the scarf: a roll round the neck, a knot at the left of the throat, two ends hanging
    if look.get("scarf"):
        obs = [blob((math.cos(a) * 0.072, math.sin(a) * 0.070 + 0.004, 1.52 + 0.012 * math.sin(a)), (0.028, 0.028, 0.026))
               for a in [i * math.tau / 24 for i in range(24)]]
        obs.append(blob((-0.040, 0.085, 1.50), (0.028, 0.024, 0.026)))
        obs += chain([(-0.040, 0.095, 1.49), (-0.050, 0.140, 1.40), (-0.055, 0.150, 1.33)], [0.020, 0.018, 0.014], step=0.006,
                     squash=(1.3, 0.5))
        obs += chain([(-0.030, 0.095, 1.49), (-0.010, 0.140, 1.42), (0.000, 0.150, 1.36)], [0.018, 0.016, 0.012], step=0.006,
                     squash=(1.3, 0.5))
        parts.append(part(obs, SCARF, 0.003, 1400))
    if look.get("necklace"):
        cord = []
        for i in range(17):
            a = i / 16 * math.tau
            front = max(0.0, math.sin(a))
            cord.append((math.cos(a) * 0.070, 0.012 + math.sin(a) * 0.068 + 0.040 * front ** 2, 1.505 - 0.080 * front ** 2))
        parts.append(part([curve(cord, [0.0022] * len(cord), 2)], NECKLACE))
        parts.append(part([blob((0.0, 0.128, 1.405), (0.011, 0.007, 0.016), segs=12, rings=8)], STONE))
        if look.get("gold"):                    # a golden setting round the stone, and a little loop for the chain
            rim = [(math.sin(a) * 0.0135, 0.1265 + 0.0015 * math.cos(2.0 * a), 1.405 + math.cos(a) * 0.0195)
                   for a in [i / 20 * math.tau for i in range(21)]]
            loop = [(0.0, 0.124 + 0.004 * math.sin(a), 1.4285 + 0.0045 + 0.0045 * math.cos(a)) for a in [i / 10 * math.tau for i in range(11)]]
            parts.append(part([curve(rim, [0.0030] * len(rim), 2), curve(loop, [0.0014] * len(loop), 2)], CLASP))

    # ---- the bedroll across the back, from the right shoulder to the left hip; its ties and its strap
    if look.get("bedroll"):
        parts.append(part(chain([(0.17, -0.15, 1.44), (0.0, -0.18, 1.25), (-0.17, -0.165, 1.06)], [0.064, 0.068, 0.064],
                                step=0.010), BEDROLL, 0.005, 1400))
        obs = []
        for t in (0.18, 0.82):
            x, y, z = 0.17 - 0.34 * t, -0.15 - 0.03 * math.sin(t * math.pi) - 0.015 * t, 1.44 - 0.38 * t
            obs += chain([(x + 0.02, y, z + 0.02), (x - 0.02, y, z - 0.02)], [0.071, 0.071], step=0.008)
        parts.append(part(obs, STRAP, 0.004, 700))
        parts.append(part(chain([(0.17, -0.12, 1.47), (0.12, 0.10, 1.40), (0.0, 0.152, 1.25), (-0.12, 0.13, 1.10),
                                 (-0.17, -0.10, 1.04)], [0.012] * 5, step=0.006, squash=(1.0, 0.6)), STRAP, 0.003, 700))

    # ---- the apron (Amara): a sheet of linen over the front of the skirt, from the waist to the shins, tied
    # behind; the braces (Bram): two straps over the shoulders, crossed on the back
    if look.get("apron"):
        parts += apron(k)
    if look.get("braces"):
        parts += braces(k)

    # ---- the belt with its buckle and the pouch; what hangs from it
    obs = [blob((math.cos(a) * 0.172 * k, math.sin(a) * 0.128 * k, 1.00), (0.014, 0.014, 0.022))
           for a in [i * math.tau / 36 for i in range(36)]]
    obs.append(blob((0.0, 0.130 * k, 1.00), (0.026, 0.008, 0.026)))
    obs.append(blob((0.135 * k, 0.085 * k, 0.975), (0.044, 0.026, 0.052)))
    if look.get("scout_knife"):
        obs += chain([(0.150, -0.075, 1.03), (0.150, -0.075, 0.88)], [0.016, 0.012], step=0.006, squash=(0.7, 1.4))
        obs += chain([(0.150, -0.075, 1.03), (0.150, -0.075, 1.12)], [0.012, 0.011], step=0.006)
    if look.get("scabbard"):
        obs += chain([(-0.215, 0.008, 0.995), (-0.215, -0.083, 0.19)], [0.014, 0.010], step=0.008, squash=(0.6, 2.0))
    parts.append(part(obs, BELT, 0.003, 2200))
    if look.get("knife"):
        parts += belt_knife(k)
    if look.get("belt_axe"):
        parts += belt_axe(k)
    if look.get("bag"):
        parts += herb_bag(k)

    mesh = kit._join(parts, name.capitalize())
    bpy.ops.object.shade_smooth()
    return mesh, look


def solid(ob, thick, offset=-1.0):
    """Give a sheet a thickness (so that it is not seen through from behind or from inside)."""
    m = ob.modifiers.new("solid", "SOLIDIFY")
    m.thickness = thick
    m.offset = offset
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=m.name)
    return ob


def sheet_tube(prof, segs, name, yc=0.0):
    """An open tube of elliptical rings (z, rx, ry), bottom to top."""
    bm = bmesh.new()
    rows = [[bm.verts.new((rx * math.cos(i / segs * math.tau), yc + ry * math.sin(i / segs * math.tau), z)) for i in range(segs)]
            for z, rx, ry in prof]
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def hood(down=False):
    """A bandit's hood: a cowl over the head, open round the face, and its cape over the shoulders. Down (the
    ranger's): the cape, and the cowl lying folded behind the neck."""
    if down:
        cape = sheet_tube([(1.415, 0.250, 0.158), (1.455, 0.243, 0.152), (1.50, 0.192, 0.132), (1.55, 0.112, 0.106),
                           (1.585, 0.080, 0.084)], 36, "cape", yc=-0.006)
        sub = cape.modifiers.new("s", "SUBSURF")
        sub.levels = 1
        bpy.context.view_layer.objects.active = cape
        bpy.ops.object.modifier_apply(modifier=sub.name)
        solid(cape, 0.006, 1.0)
        roll = [blob((0.0, -0.105, 1.545), (0.105, 0.060, 0.050), segs=28, rings=16),
                blob((0.0, -0.145, 1.505), (0.085, 0.040, 0.060), segs=24, rings=14)]
        return [part([cape] + roll, HOOD, 0.004, 2400)]
    cowl = blob((0.0, -0.006, CZ + 0.022), (0.113, 0.126, 0.136), segs=36, rings=26)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    cut(cowl, lambda c: c.z < CZ - 0.095 or
        (c.y > 0.02 and (c.x / 0.072) ** 2 + ((c.z - (CZ - 0.012)) / 0.094) ** 2 < 1.0))
    # the cut leaves a stepped edge: lay the edge round the face on a clean oval, the hem level
    bm = bmesh.new()
    bm.from_mesh(cowl.data)
    c0 = Vector((0.0, -0.006, CZ + 0.022))
    rad = Vector((0.113, 0.126, 0.136))
    for v in bm.verts:
        if not any(e.is_boundary for e in v.link_edges):
            continue
        x, z = v.co.x, v.co.z
        if v.co.y > 0.0 and z > CZ - 0.105:                        # round the face
            dz = z - (CZ - 0.012)
            q = math.sqrt((x / 0.072) ** 2 + (dz / 0.094) ** 2) or 1.0
            x, z = x / q, CZ - 0.012 + dz / q
        else:                                                       # the hem round the neck
            z = CZ - 0.095
        t = 1.0 - ((x - c0.x) / rad.x) ** 2 - ((z - c0.z) / rad.z) ** 2
        y = c0.y + rad.y * math.sqrt(max(t, 0.0)) * (1.0 if v.co.y >= c0.y else -1.0)
        v.co = Vector((x, y, z))
    bm.to_mesh(cowl.data)
    bm.free()
    for v in cowl.data.vertices:                                   # (it sags a little to a soft point at the back)
        v.co.y -= 0.018 * sstep(CZ + 0.06, CZ + 0.15, v.co.z) * sstep(0.0, -0.10, v.co.y)
    solid(cowl, 0.006)
    cape = sheet_tube([(1.415, 0.250, 0.158), (1.455, 0.243, 0.152), (1.50, 0.192, 0.132), (1.55, 0.102, 0.100),
                       (1.592, 0.068, 0.078)], 36, "cape", yc=-0.006)
    sub = cape.modifiers.new("s", "SUBSURF")
    sub.levels = 1
    bpy.context.view_layer.objects.active = cape
    bpy.ops.object.modifier_apply(modifier=sub.name)
    solid(cape, 0.006, 1.0)
    return [part([cowl, cape], HOOD)]


def face_mask(e, male):
    """A cloth over the lower face, from the bridge of the nose to under the chin, hanging straight down from
    the tip of the nose (not pressed into the mouth): a regular sheet laid onto the face and smoothed."""
    face = sculpted_head(e, male)
    bm = bmesh.new()
    na, nz = 40, 26
    rows = []
    for j in range(nz + 1):
        row = []
        for i in range(na + 1):
            u = -1.0 + 2.0 * i / na
            a = u * 1.55                                            # round the face, to the ears
            top = CZ + 0.004 - 0.030 * u * u
            z = CZ - 0.132 + (top - (CZ - 0.132)) * j / nz
            row.append(bm.verts.new((0.20 * math.sin(a), 0.012 + 0.20 * math.cos(a), z)))
        rows.append(row)
    for a_, b_ in zip(rows[:-1], rows[1:]):
        for i in range(na):
            bm.faces.new((a_[i], a_[i + 1], b_[i + 1], b_[i]))
    me = bpy.data.meshes.new("mask")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("mask", me)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.update()
    for v in ob.data.vertices:                                     # each point straight in onto the face
        out = Vector((v.co.x, v.co.y - 0.012, 0.0)).normalized()
        hit, loc, _n, _i = face.ray_cast(v.co, -out)
        if hit:
            v.co = loc + out * 0.0065
        else:                                                       # (past the ears: close round the head)
            v.co = Vector((0.0, 0.012, v.co.z)) + out * 0.100
    bpy.data.objects.remove(face, do_unlink=True)
    bpy.context.view_layer.objects.active = ob
    for v in ob.data.vertices:                                     # hung from the nose
        lin = 0.1440 + (0.1220 - 0.1440) * clamp((CZ - 0.016 - v.co.z) / 0.085, 0.0, 1.0)
        drape = lin - v.co.x ** 2 / 0.05
        if v.co.z < CZ - 0.008:
            v.co.y = max(v.co.y, drape)
    sm = ob.modifiers.new("smooth", "LAPLACIANSMOOTH")
    sm.iterations = 3
    sm.lambda_factor = 0.4
    bpy.ops.object.modifier_apply(modifier=sm.name)
    solid(ob, 0.003)
    return [part([ob], MASK)]


def helmet():
    """The brute's iron cap: round, with a rim at the brow, and a nose guard down over the bridge of the nose."""
    prof = [(0.0, 0.114), (0.010, 0.113), (0.013, 0.106), (0.050, 0.105), (0.090, 0.089), (0.118, 0.062),
            (0.136, 0.032), (0.143, 0.001)]
    cap = sheet_tube([(CZ + 0.030 + z, r, r * 1.10) for z, r in prof], 40, "cap", yc=-0.004)
    solid(cap, 0.004)
    guard = curve([(0.0, 0.120, CZ + 0.042), (0.0, 0.118, CZ + 0.020), (0.0, 0.130, CZ + 0.000), (0.0, 0.138, CZ - 0.012)],
                  [0.0050, 0.0050, 0.0046, 0.0040], 2)
    return [part([cap], HELMET), part([guard], NOSEGUARD)]


def hair(look, who):
    """The hair: a cap over the crown, the back and the temples (it lies behind the face: where its front sinks
    under the skin of the brow and the temples, the face's own skin makes the hairline), and what falls from
    it: long hair behind the shoulders (the scouts), hanging loose to between the shoulder blades with a lock
    by each cheek (Mira), bound in a tail (Lilly), or short (Garrick, under his hat; Oswin, white and thin
    on top)."""
    if look.get("bald"):
        return []
    out = []
    style = ("long" if look.get("long_hair") else "loose" if look.get("hair_loose") else "tail" if look.get("ponytail")
             else "hips" if look.get("hair_hips") else "curls" if look.get("curls") else "short")
    cap = blob((0.0, -0.008, CZ + 0.024), (0.100, 0.110, 0.118))
    obs = [cap]
    if style == "long":
        obs += chain([(0.0, -0.070, CZ + 0.020), (0.0, -0.108, CZ - 0.090), (0.0, -0.126, 1.44), (0.0, -0.138, 1.34)],
                     [0.062, 0.064, 0.058, 0.040], step=0.008, squash=(1.55, 0.7))
        for s in (-1.0, 1.0):
            obs += chain([(s * 0.078, -0.010, CZ - 0.010), (s * 0.088, -0.060, CZ - 0.110), (s * 0.098, -0.095, 1.45)],
                         [0.026, 0.024, 0.014], step=0.006)
    elif style == "loose":
        # (it falls over the cloak)
        obs += chain([(0.0, -0.070, CZ + 0.030), (0.0, -0.118, CZ - 0.080), (0.0, -0.205, 1.45), (0.0, -0.228, 1.30),
                      (0.0, -0.232, 1.20)], [0.064, 0.068, 0.064, 0.054, 0.030], step=0.008, squash=(1.65, 0.62))
        for s in (-1.0, 1.0):
            obs += chain([(s * 0.080, 0.000, CZ - 0.000), (s * 0.094, 0.006, CZ - 0.110), (s * 0.112, 0.030, 1.46),
                          (s * 0.108, 0.060, 1.36)], [0.026, 0.026, 0.022, 0.010], step=0.006)
    elif style == "hips":
        # (black, heavy, falling straight down the back to the hips; a lock in front of each shoulder)
        obs += chain([(0.0, -0.070, CZ + 0.030), (0.0, -0.112, CZ - 0.080), (0.0, -0.150, 1.44), (0.0, -0.160, 1.28),
                      (0.0, -0.170, 1.12), (0.0, -0.176, 1.00), (0.0, -0.172, 0.94)],
                     [0.064, 0.068, 0.062, 0.058, 0.054, 0.046, 0.026], step=0.008, squash=(1.75, 0.55))
        for s in (-1.0, 1.0):
            obs += chain([(s * 0.080, 0.000, CZ - 0.000), (s * 0.096, 0.008, CZ - 0.110), (s * 0.124, 0.030, 1.44),
                          (s * 0.120, 0.060, 1.32)], [0.026, 0.026, 0.022, 0.010], step=0.006)
    elif style == "curls":
        # (a heavy mass of curls, fuller than the head, down to between the shoulder blades and over them)
        obs.append(blob((0.0, -0.014, CZ + 0.028), (0.110, 0.119, 0.126)))
        obs += chain([(0.0, -0.075, CZ + 0.030), (0.0, -0.128, CZ - 0.070), (0.0, -0.198, 1.44), (0.0, -0.215, 1.30),
                      (0.0, -0.212, 1.20)], [0.074, 0.080, 0.074, 0.060, 0.034], step=0.008, squash=(1.85, 0.66))
        for s in (-1.0, 1.0):
            obs += chain([(s * 0.090, 0.000, CZ - 0.000), (s * 0.112, 0.004, CZ - 0.110), (s * 0.140, 0.020, 1.45),
                          (s * 0.136, 0.050, 1.35)], [0.034, 0.034, 0.028, 0.012], step=0.006)
    elif style == "tail":
        obs += chain([(0.0, -0.090, CZ + 0.000), (0.0, -0.104, CZ - 0.040)], [0.050, 0.040], step=0.006, squash=(1.2, 0.9))
    else:
        obs += chain([(0.0, -0.070, CZ + 0.020), (0.0, -0.100, CZ - 0.070), (0.0, -0.096, CZ - 0.105)],
                     [0.060, 0.058, 0.040], step=0.008, squash=(1.45, 0.7))
        for s in (-1.0, 1.0):
            obs += chain([(s * 0.080, -0.012, CZ - 0.004), (s * 0.084, -0.030, CZ - 0.060)], [0.022, 0.016], step=0.006)
    h = part(obs, HAIR, 0.0032, 4500)
    out.append(h)
    locks = []
    if style == "long":
        locks.append(curve([(0.045, 0.070, CZ + 0.095), (0.000, 0.100, CZ + 0.078), (-0.050, 0.097, CZ + 0.058),
                            (-0.084, 0.060, CZ + 0.030)], [0.012, 0.013, 0.010, 0.004], 3))          # the fringe, swept left
        for i in range(9):                                                                          # locks down the back
            a = -0.8 + i * 0.2
            x0 = math.sin(a) * 0.09
            locks.append(curve([(x0, -0.05 - 0.04 * math.cos(a), CZ + 0.05), (x0 * 1.1, -0.11 - 0.02 * math.cos(a), CZ - 0.07),
                                (x0 * 1.15, -0.13, 1.45), (x0 * 1.1 + 0.01 * (i % 3 - 1), -0.142, 1.33 - 0.01 * (i % 2))],
                               [0.012, 0.013, 0.011, 0.003], 2))
    elif style == "loose":
        locks.append(curve([(-0.040, 0.080, CZ + 0.098), (0.010, 0.104, CZ + 0.080), (0.060, 0.094, CZ + 0.056),
                            (0.086, 0.050, CZ + 0.020)], [0.012, 0.013, 0.010, 0.004], 3))          # parted, to the right
        for i in range(11):
            a = -1.0 + i * 0.2
            x0 = math.sin(a) * 0.10
            end = 1.19 + 0.02 * (i % 3)
            locks.append(curve([(x0, -0.05 - 0.04 * math.cos(a), CZ + 0.06), (x0 * 1.15, -0.125 - 0.02 * math.cos(a), CZ - 0.07),
                                (x0 * 1.25 + 0.006 * (i % 2), -0.222, 1.40), (x0 * 1.2, -0.240, end + 0.08),
                                (x0 * 1.15 + 0.012 * (i % 3 - 1), -0.240, end)], [0.012, 0.014, 0.013, 0.010, 0.003], 2))
        for s in (-1.0, 1.0):                                                                       # by the cheeks, waved
            for j in range(2):
                locks.append(curve([(s * (0.082 + 0.008 * j), 0.010 + 0.012 * j, CZ + 0.02),
                                    (s * (0.100 + 0.006 * j), 0.004 + 0.012 * j, CZ - 0.11),
                                    (s * (0.118 + 0.004 * j), 0.040 + 0.010 * j, 1.44), (s * (0.110 + 0.004 * j), 0.066, 1.35)],
                                   [0.010, 0.012, 0.010, 0.003], 2))
    elif style == "hips":
        locks.append(curve([(0.000, 0.084, CZ + 0.100), (0.040, 0.100, CZ + 0.082), (0.072, 0.086, CZ + 0.054),
                            (0.088, 0.046, CZ + 0.018)], [0.011, 0.012, 0.010, 0.004], 3))          # parted in the middle
        locks.append(curve([(0.000, 0.084, CZ + 0.100), (-0.040, 0.100, CZ + 0.082), (-0.072, 0.086, CZ + 0.054),
                            (-0.088, 0.046, CZ + 0.018)], [0.011, 0.012, 0.010, 0.004], 3))
        for i in range(13):                                                                         # down the back
            a = -1.1 + i * (2.2 / 12)
            x0 = math.sin(a) * 0.11
            end = 0.94 + 0.02 * (i % 3)
            locks.append(curve([(x0, -0.05 - 0.04 * math.cos(a), CZ + 0.06), (x0 * 1.15, -0.120 - 0.02 * math.cos(a), CZ - 0.07),
                                (x0 * 1.3 + 0.006 * (i % 2), -0.160, 1.40), (x0 * 1.25, -0.172, 1.18),
                                (x0 * 1.15 + 0.010 * (i % 3 - 1), -0.180, end)], [0.012, 0.014, 0.013, 0.011, 0.003], 2))
    elif style == "curls":
        def ringlet(path, r, turns, phase, thick):
            """A lock twisting down a path: a corkscrew of radius r round it."""
            pts, rad = [], []
            n = len(path) - 1
            steps = int(turns * 5) + 2
            for j in range(steps):
                t = j / (steps - 1)
                k_ = min(int(t * n), n - 1)
                u = t * n - k_
                a_, b_ = Vector(path[k_]), Vector(path[k_ + 1])
                c_ = a_ + (b_ - a_) * u
                w = phase + t * turns * math.tau
                rr = r * min(1.0, 0.3 + t * 2.0)
                pts.append((c_.x + math.cos(w) * rr, c_.y + math.sin(w) * rr * 0.8, c_.z + math.sin(w * 0.5) * rr * 0.3))
                rad.append(thick * (1.0 - 0.75 * t ** 3))
            return curve(pts, rad, 2)
        for s in (-1.0, 1.0):                                                                       # the curls on the brow
            for j in range(3):
                x = s * (0.018 + 0.026 * j)
                locks.append(ringlet([(x, 0.088 - 0.010 * j, CZ + 0.104 - 0.008 * j), (x + s * 0.020, 0.100 - 0.012 * j, CZ + 0.070 - 0.010 * j),
                                      (x + s * 0.040, 0.090 - 0.016 * j, CZ + 0.050 - 0.012 * j)], 0.007, 1.4, j * 1.3, 0.0105))
        for i in range(15):                                                                         # down the back
            a = -1.25 + i * (2.5 / 14)
            x0 = math.sin(a) * 0.125
            end = 1.16 + 0.035 * ((i * 7) % 3) - 0.02 * math.cos(a)
            back = -0.09 - 0.06 * math.cos(a)
            locks.append(ringlet([(x0 * 0.8, back + 0.04, CZ + 0.06), (x0 * 1.1, back - 0.06, CZ - 0.07),
                                  (x0 * 1.35, -0.205 * math.cos(a) + 0.04 * abs(math.sin(a)), 1.42),
                                  (x0 * 1.30 + 0.008 * (i % 3 - 1), -0.215 * math.cos(a) + 0.05 * abs(math.sin(a)), end)],
                                 0.014 + 0.002 * (i % 2), 3.5 + (i % 2), i * 1.7, 0.017))
        for s in (-1.0, 1.0):                                                                       # by the cheeks, over the shoulders
            for j in range(3):
                locks.append(ringlet([(s * (0.088 + 0.010 * j), 0.012 + 0.010 * j, CZ + 0.03),
                                      (s * (0.112 + 0.010 * j), 0.006 + 0.010 * j, CZ - 0.10),
                                      (s * (0.142 + 0.006 * j), 0.030 + 0.010 * j, 1.44),
                                      (s * (0.140 + 0.006 * j), 0.060 + 0.006 * j, 1.31 + 0.02 * j)],
                                     0.012, 3.0 + j * 0.5, j * 2.1 + (s + 1.0), 0.014))
    elif style == "tail":
        locks.append(curve([(-0.070, 0.070, CZ + 0.090), (-0.020, 0.100, CZ + 0.082), (0.040, 0.096, CZ + 0.070),
                            (0.080, 0.060, CZ + 0.040)], [0.009, 0.010, 0.008, 0.003], 3))         # a short fringe
        for i in range(7):                                                                          # the tail
            dx = (i - 3) * 0.006
            locks.append(curve([(dx * 0.5, -0.112, CZ - 0.030), (dx, -0.150, CZ - 0.12), (dx * 1.3, -0.150, CZ - 0.26),
                                (dx * 1.1 + 0.004 * (i % 2), -0.132, CZ - 0.40), (dx * 0.6, -0.118, CZ - 0.47 + 0.01 * (i % 3))],
                               [0.014, 0.016, 0.014, 0.009, 0.002], 2))
        out.append(part([blob((0.0, -0.108, CZ - 0.034), (0.024, 0.016, 0.016))], TIE))
    else:
        for i in range(7):                                                                          # short, at the nape
            a = -0.9 + i * 0.3
            x0 = math.sin(a) * 0.085
            locks.append(curve([(x0, -0.06 - 0.03 * math.cos(a), CZ + 0.03), (x0 * 1.1, -0.100, CZ - 0.06),
                                (x0 * 1.05, -0.098, CZ - 0.115)], [0.010, 0.011, 0.003], 2))
    if locks:
        out.append(part(locks, HAIR))
    return out


def beard(old):
    """A full beard over the jaw and the chin, and a moustache over the lip (Garrick's black and close;
    Oswin's white and long, down on to his chest)."""
    obs = []
    for s in (-1.0, 1.0):
        obs += chain([(s * 0.086, 0.010, CZ - 0.020), (s * 0.080, 0.050, CZ - 0.070), (s * 0.050, 0.088, CZ - 0.098),
                      (0.0, 0.100, CZ - 0.110)], [0.016, 0.020, 0.022, 0.024], step=0.005)
        obs.append(blob((s * 0.062, 0.084, CZ - 0.058), (0.020, 0.016, 0.026)))       # the cheeks below the cheekbones
    obs.append(blob((0.0, 0.104, CZ - 0.102), (0.034, 0.022, 0.030)))                 # the chin
    if old:
        obs += chain([(0.0, 0.104, CZ - 0.110), (0.0, 0.110, CZ - 0.170), (0.0, 0.112, CZ - 0.240), (0.0, 0.118, CZ - 0.300)],
                     [0.040, 0.044, 0.034, 0.010], step=0.006, squash=(1.2, 0.6))
    b = part(obs, BEARD, 0.0028, 3000)
    cut(b, lambda c: c.y > 0.090 and abs(c.x) < 0.022 and c.z > CZ - 0.072)          # (the mouth stays free)
    mo = []
    for s in (-1.0, 1.0):
        mo.append(curve([(0.0, 0.124, CZ - 0.040), (s * 0.014, 0.121, CZ - 0.044), (s * 0.024, 0.112, CZ - 0.054),
                         (s * 0.028, 0.104, CZ - 0.070 - (0.02 if old else 0.0))], [0.0052, 0.0058, 0.0046, 0.0018], 3))
    return [b, part(mo, MOUSTACHE)]


def hat(style=None, bald=False):
    """Garrick's hunting hat: a felt crown with a brim turned a little up at the back, a band, and a red
    feather stuck in the band. Or a farmer's hat (Bram): a wide brim of felt, a round crown with a band; or a
    straw hat (Tiko): wider still and flatter, its brim turned down a little at the front."""
    if style == "straw":
        prof = [(0.250, 0.0), (0.244, 0.008), (0.112, 0.018), (0.108, 0.024), (0.106, 0.060), (0.094, 0.092),
                (0.060, 0.110), (0.020, 0.116), (0.001, 0.117)]
    elif style == "brim":
        prof = [(0.215, 0.0), (0.208, 0.010), (0.112, 0.018), (0.108, 0.024), (0.106, 0.080), (0.096, 0.122),
                (0.060, 0.142), (0.020, 0.148), (0.001, 0.149)]
    else:
        prof = [(0.185, 0.0), (0.178, 0.010), (0.110, 0.018), (0.104, 0.024), (0.100, 0.070), (0.080, 0.122),
                (0.040, 0.166), (0.010, 0.178), (0.001, 0.180)]
    rim, inner = prof[0][0], prof[2][0] - 0.006
    segs = 28
    bm = bmesh.new()
    rows = [[bm.verts.new((r * math.cos(i / segs * math.tau), r * math.sin(i / segs * math.tau) * 1.08, z)) for i in range(segs)]
            for r, z in prof]
    under = [[bm.verts.new((r * math.cos(i / segs * math.tau), r * math.sin(i / segs * math.tau) * 1.08, z)) for i in range(segs)]
             for r, z in ((inner, 0.017), (rim - 0.002, -0.002))]
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(segs):
            bm.faces.new((a[i], a[(i + 1) % segs], b[(i + 1) % segs], b[i]))
    for i in range(segs):
        bm.faces.new((under[0][i], under[1][i], under[1][(i + 1) % segs], under[0][(i + 1) % segs]))
        bm.faces.new((rows[0][i], under[1][i], under[1][(i + 1) % segs], rows[0][(i + 1) % segs])[::-1])
    if style in ("brim", "straw"):                      # the lining, closing the crown (no pale inside under the brim)
        bm.faces.new(under[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new("hat")
    bm.to_mesh(me)
    bm.free()
    h = bpy.data.objects.new("hat", me)
    bpy.context.scene.collection.objects.link(h)
    for v in h.data.vertices:
        r = math.hypot(v.co.x, v.co.y)
        if r <= 0.11:
            continue
        if style == "straw":                            # down a little at the front, ragged at the edge
            v.co.z -= 0.026 * max(0.0, v.co.y / rim) * (r - 0.11) / (rim - 0.11)
            v.co.z += 0.004 * math.sin(math.atan2(v.co.y, v.co.x) * 23.0) * (r - 0.11) / (rim - 0.11)
        elif style == "brim":                           # a soft brim: down at front and back, up at the sides
            a = math.atan2(v.co.y, v.co.x)
            v.co.z += (0.012 * math.cos(2.0 * a) - 0.004) * (r - 0.11) / (rim - 0.11)
        else:                                           # the brim up at the back, down a little at the front
            v.co.z += (0.030 * max(0.0, -v.co.y / 0.2) - 0.010 * max(0.0, v.co.y / 0.2)) * (r - 0.11) / 0.075
    sub = h.modifiers.new("s", "SUBSURF")
    sub.levels = 1
    bpy.context.view_layer.objects.active = h
    bpy.ops.object.select_all(action="DESELECT")
    h.select_set(True)
    bpy.ops.object.modifier_apply(modifier=sub.name)
    br = prof[3][0] + 0.0005
    band = curve([(br * math.cos(i / 24 * math.tau), br * 1.08 * math.sin(i / 24 * math.tau), 0.034) for i in range(25)],
                 [0.012] * 25, 2)
    for v in band.data.vertices:                        # (flat against the crown)
        r = math.hypot(v.co.x, v.co.y / 1.08)
        if r > 0.1:
            s = (br + (r - br) * 0.25) / r
            v.co.x *= s
            v.co.y *= s
    if style in ("brim", "straw"):
        out = []
        for ob, rid in ((h, HAT), (band, HATBAND)):
            ob.rotation_euler = (math.radians(-6.0), 0.0, 0.0)
            ob.location = (0.0, 0.0, CZ + (0.075 if bald else 0.085))
            out.append(part([ob], rid))
        return out
    # the feather: a quill with a vane, stuck in the band at the left and sweeping back
    fb = bmesh.new()
    pts = []
    for i in range(9):
        t = i / 8
        x = -0.104 - 0.010 * t
        y = 0.020 - 0.190 * t
        z = 0.040 + 0.085 * t - 0.040 * t * t
        w = 0.018 * math.sin(math.pi * min(1.0, t * 1.1)) + 0.002
        pts.append(((x, y, z - w * 0.3), (x - 0.004, y + 0.004, z + w)))
    vs = [(fb.verts.new(a), fb.verts.new(b)) for a, b in pts]
    for (a0, b0), (a1, b1) in zip(vs[:-1], vs[1:]):
        fb.faces.new((a0, a1, b1, b0))
    fme = bpy.data.meshes.new("feather")
    fb.to_mesh(fme)
    fb.free()
    fo = bpy.data.objects.new("feather", fme)
    bpy.context.scene.collection.objects.link(fo)
    sol = fo.modifiers.new("t", "SOLIDIFY")
    sol.thickness = 0.0015
    bpy.ops.object.select_all(action="DESELECT")
    fo.select_set(True)
    bpy.context.view_layer.objects.active = fo
    bpy.ops.object.modifier_apply(modifier=sol.name)
    out = []
    for ob, rid in ((h, HAT), (band, HATBAND), (fo, FEATHER)):
        ob.rotation_euler = (math.radians(-9.0), 0.0, 0.0)
        ob.location = (0.0, 0.0, CZ + 0.085)
        out.append(part([ob], rid))
    return out


def apron(k):
    """A linen apron over the front of the long skirt: a sheet hanging from the waist to the shins, following
    the skirt's curve, a little thickness, soft folds; its strings round the waist and a bow at the back."""
    import numpy as np
    bm = bmesh.new()
    zs = [1.06, 0.98, 0.88, 0.76, 0.64, 0.52, 0.42, 0.36]
    n = 13
    rows = []
    for z in zs:
        t = (1.06 - z) / 0.70
        half = (0.15 + 0.10 * t) * k                    # wider towards the hem
        ry = float(np.interp(z, [0.36, 0.70, 0.92, 1.06], [0.226, 0.192, 0.152, 0.124])) * k
        rx = float(np.interp(z, [0.36, 0.70, 0.92, 1.06], [0.272, 0.240, 0.204, 0.172])) * k
        row = []
        for i in range(n):
            x = -half + 2.0 * half * i / (n - 1)
            u = clamp(x / rx, -0.98, 0.98)
            y = ry * math.sqrt(1.0 - u * u) + 0.010 + 0.006 * t * math.sin(i * 1.9)
            row.append(bm.verts.new((x, y, z)))
        rows.append(row)
    for a, b in zip(rows[:-1], rows[1:]):
        for i in range(n - 1):
            bm.faces.new((a[i], a[i + 1], b[i + 1], b[i]))
    me = bpy.data.meshes.new("apron")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("apron", me)
    bpy.context.scene.collection.objects.link(ob)
    sub = ob.modifiers.new("s", "SUBSURF")
    sub.levels = 1
    sol = ob.modifiers.new("t", "SOLIDIFY")
    sol.thickness = 0.004
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    strings = [blob((math.cos(a) * 0.176 * k, math.sin(a) * 0.132 * k, 1.045), (0.010, 0.010, 0.008))
               for a in [i * math.tau / 36 for i in range(36)]]
    strings += [blob((s * 0.030, -0.140 * k, 1.045), (0.026, 0.010, 0.016)) for s in (-1.0, 1.0)]     # the bow
    strings += chain([(0.0, -0.140 * k, 1.04), (0.012, -0.146 * k, 0.94)], [0.008, 0.006], step=0.005)
    strings += chain([(0.0, -0.140 * k, 1.04), (-0.014, -0.146 * k, 0.95)], [0.008, 0.006], step=0.005)
    return [part([ob], APRON), part(strings, APRON, 0.003, 900)]


def braces(k):
    """Two leather straps from the front of the trousers over the shoulders and down the back to the
    trousers again, their buttons in front."""
    out = []
    for s in (-1.0, 1.0):
        pts = [(s * 0.085, 0.122, 1.04), (s * 0.095, 0.140, 1.28), (s * 0.104, 0.118, 1.44), (s * 0.090, 0.0, 1.505),
               (s * 0.080, -0.110, 1.44), (s * 0.075, -0.130, 1.28), (s * 0.075, -0.120, 1.04)]
        st = curve([(x * k, y * k, z) for x, y, z in pts], [0.010] * 7, 2)
        out.append(st)
        out.append(blob((s * 0.085 * k, 0.128 * k, 1.05), (0.008, 0.005, 0.008)))
    return [part(out, BRACES, 0.0025, 900)]


def vest(k, open_front=False):
    """Lilly's vest of fox fur over her tunic, open a little at the throat, pale fur at its hems and round the
    arm holes. (Bjorn's, open_front: open all down the front, over his tunic.)"""
    vr = [(1.00, 0.176, 0.128), (1.10, 0.166, 0.122), (1.24, 0.186, 0.132), (1.36, 0.204, 0.140), (1.45, 0.202, 0.128),
          (1.48, 0.160, 0.106)]
    v = part(rings([(z, rx * k, ry * k, 0.004 if z > 1.2 else 0.0) for z, rx, ry in vr], step=0.008), VEST, 0.0035, 3000)
    if open_front:
        cut(v, lambda c: c.y > 0.06 * k and abs(c.x) < 0.060 + 0.03 * max(0.0, c.z - 1.30) / 0.18)
    else:
        cut(v, lambda c: c.y > 0.10 * k and c.z > 1.36 and abs(c.x) < 0.035)              # open at the throat
    for vv in v.data.vertices:                          # (the fur: tufted)
        n = vv.normal
        vv.co += n * 0.0025 * math.sin(vv.co.x * 310.0 + math.sin(vv.co.z * 170.0) * 2.0) * math.sin(vv.co.y * 270.0 + vv.co.z * 90.0)
    if open_front:
        return [v]                                      # (no trim: the fur round his waist is below it)
    hem = []
    for i in range(32):
        a = i / 32 * math.tau
        hem.append(blob((math.cos(a) * 0.182 * k, math.sin(a) * 0.134 * k, 1.005), (0.020, 0.020, 0.018)))
    return [v, part(hem, HEM, 0.004, 900)]


def cloak(robe, k):
    """A cloak hanging from the shoulders: round the back and the sides, open in front, down to the calves (to
    the ankles over a long skirt), with a clasp at the throat. A sheet, given a little thickness, with soft
    folds."""
    rows = [(1.565, 0.110, 0.094), (1.54, 0.240, 0.150), (1.50, 0.300, 0.176), (1.42, 0.312, 0.186), (1.25, 0.308, 0.192),
            (1.00, 0.306, 0.204), (0.80, 0.310, 0.224), (0.32 if robe else 0.50, 0.324, 0.254)]
    bm = bmesh.new()
    n = 31
    vs = []
    for z, rx, ry in rows:
        ring = []
        for i in range(n):
            a = math.radians(150.0 + 240.0 * i / (n - 1))
            fold = 0.010 * clamp((1.40 - z) / 0.6, 0.0, 1.0) * math.sin(i * 1.6)
            ring.append(bm.verts.new((math.cos(a) * (rx * k + fold), math.sin(a) * (ry * k + fold) - 0.014, z)))
        vs.append(ring)
    for a, b in zip(vs[:-1], vs[1:]):
        for i in range(n - 1):
            bm.faces.new((a[i], b[i], b[i + 1], a[i + 1]))
    me = bpy.data.meshes.new("cloak")
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new("cloak", me)
    bpy.context.scene.collection.objects.link(ob)
    sub = ob.modifiers.new("s", "SUBSURF")
    sub.levels = 1
    sol = ob.modifiers.new("t", "SOLIDIFY")
    sol.thickness = 0.006
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    clasp = blob((0.0, 0.114, 1.47), (0.020, 0.010, 0.020), segs=16, rings=8)
    return [part([ob], CLOAK), part([clasp], CLASP)]


def belt_knife(k):
    """A knife in its sheath on the left hip, tilted a little forward."""
    obs = chain([(-0.150 * k, 0.080 * k, 1.00), (-0.170 * k, 0.090 * k, 0.86)], [0.017, 0.010], step=0.005, squash=(0.6, 1.3))
    grip = chain([(-0.148 * k, 0.078 * k, 1.01), (-0.138 * k, 0.074 * k, 1.09)], [0.011, 0.012], step=0.005)
    return [part(obs, SHEATH, 0.0025, 500), part(grip, KNIFEGRIP, 0.0025, 400),
            part([blob((-0.148 * k, 0.078 * k, 1.012), (0.024, 0.010, 0.006))], AXEHEAD)]


def belt_axe(k):
    """Garrick's axe through a loop of his belt on the right hip: the haft hanging down, the head up."""
    x, y = 0.182 * k, 0.036 * k
    haft = chain([(x, y, 1.12), (x + 0.02, y, 0.64)], [0.013, 0.011], step=0.006)
    head = [blob((x - 0.004, y + 0.050, 1.10), (0.010, 0.050, 0.030)), blob((x - 0.004, y + 0.098, 1.098), (0.006, 0.018, 0.050)),
            blob((x - 0.004, y + 0.006, 1.10), (0.014, 0.020, 0.032))]
    loop = [blob((x, y, 1.02), (0.022, 0.020, 0.014))]
    return [part(haft, AXEHAFT, 0.003, 600), part(head, AXEHEAD, 0.0025, 700), part(loop, BELT, 0.003, 300)]


def herb_bag(k):
    """Mira's bag on her right hip, its flap over, herbs looking out of it, its strap over the left shoulder."""
    bag = [blob((0.215 * k, 0.020, 0.930), (0.085, 0.040, 0.072))]
    flap = [blob((0.215 * k, 0.040, 0.975), (0.088, 0.030, 0.030))]
    herbs = []
    for hx, hy, hz, ln in ((-0.05, 0.0, 0.99, 0.10), (0.0, 0.01, 1.00, 0.12), (0.05, -0.01, 0.99, 0.09), (0.025, 0.012, 0.995, 0.11)):
        herbs.append(curve([(0.215 * k + hx, 0.010 + hy, hz), (0.215 * k + hx * 1.3, 0.010 + hy, hz + ln * 0.6),
                            (0.215 * k + hx * 1.6, 0.020 + hy, hz + ln)], [0.006, 0.010, 0.004], 2))
    strap = curve([(0.20, 0.035, 1.00), (0.17, 0.125, 1.22), (0.02, 0.150, 1.36), (-0.14, 0.105, 1.47), (-0.17, -0.04, 1.48),
                   (-0.05, -0.135, 1.34), (0.12, -0.105, 1.12), (0.20, 0.0, 1.00)], [0.010] * 8, 2)
    for v in strap.data.vertices:
        v.co.x *= k
    return [part(bag + flap, BAG, 0.004, 1200), part(herbs, HERBS), part([strap], BAGSTRAP)]


# ====================================================================== colours and what things are made of
def paint(mesh, look, name):
    me = mesh.data
    reg = me.attributes["region"].data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    skin, hair, eyes = look["skin"], look["hair"], look.get("eyes", (0.3, 0.2, 0.1))
    tunic, armor, belt = look["tunic"], look.get("armor", (0.25, 0.16, 0.10)), look["belt"]
    old = PEOPLE.get(name, {}).get("old", False)
    lip = (skin[0] * 0.92, skin[1] * 0.76, skin[2] * 0.76)

    def shade(c, f):
        return (min(1.0, c[0] * f), min(1.0, c[1] * f), min(1.0, c[2] * f))

    def noise(p, s):
        return 0.5 + 0.5 * math.sin(p.x * s * 1.7 + math.sin(p.z * s * 0.9) * 2.0 + p.y * s * 1.3)

    # freckles: round brown dots over the bridge of the nose and the upper cheeks, (x, z, radius, depth)
    dots = []
    if look.get("freckles"):
        import random as _r
        fr = _r.Random(77)
        while len(dots) < 22:
            side = fr.choice((-1.0, 0.0, 1.0))
            cx_, cz_, sx_, sz_ = (0.0, CZ - 0.004, 0.016, 0.014) if side == 0.0 else (side * 0.044, CZ - 0.014, 0.020, 0.014)
            x_, z_ = fr.gauss(cx_, sx_), fr.gauss(cz_, sz_)
            if abs(x_) < 0.075 and CZ - 0.040 < z_ < CZ + 0.008 and all((x_ - q[0]) ** 2 + (z_ - q[1]) ** 2 > 0.0085 ** 2 for q in dots):
                dots.append((x_, z_, fr.uniform(0.0048, 0.0062), fr.uniform(0.12, 0.19)))
    def mix3(a, b, t):
        return tuple(a[i] * (1.0 - t) + b[i] * t for i in range(3))

    def tattoo_face(p):
        """Bjorn's tattoo: on the left side of his face, from the jaw over the temple and up on to his bald
        scalp, a pattern of bold curving bands (not over the eye, the lips or the nose)."""
        q = p - Vector((0.0, 0.0, CZ))
        if q.x > -0.022 + 0.015 * max(0.0, q.z - 0.06) / 0.06 or q.z < -0.075 or q.y < -0.075 + 0.05 * max(0.0, q.z) / 0.12:
            return False
        if (p - Vector((-0.036, 0.0975, CZ + 0.021))).length < 0.024:       # (round the eye)
            return False
        if q.y > 0.09 and q.z < -0.035:                                    # (the mouth's corner)
            return False
        # bold sweeping bands, curving up from the jaw over the temple and the scalp (like flames, or
        # the knotwork of the north), and a line along their inner edge
        a = math.atan2(q.z + 0.03, -q.x)
        rr = (q - Vector((-0.02, 0.02, -0.03))).length
        band = math.sin(a * 4.0 + rr * 52.0 + math.sin(q.y * 32.0) * 1.5)
        edge = abs(q.x + 0.022) < 0.0045 and q.z > -0.06
        return band > 0.30 or edge

    def tattoo_arm(p):
        """On both upper arms: two bands round the arm, and a row of interlocking hooks between them."""
        z = p.z
        if abs(z - 1.30) < 0.007 or abs(z - 1.135) < 0.007:
            return True
        if 1.145 < z < 1.29:
            a = math.atan2(p.y, abs(p.x) - 0.24)
            return math.sin(a * 4.0 + z * 85.0) * math.sin(z * 110.0 + a) > 0.42
        return False

    for v in me.vertices:
        p = v.co
        r = int(round(reg[v.index].value))
        m = "plain"
        if r == TORSO:
            neck = p.z > 1.47 and (p.z > 1.51 or math.hypot(p.x, p.y * 1.2) < 0.090)    # (not the shoulders' tops)
            c, m = (skin, "skin") if neck else (tunic, "cloth")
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
            if look.get("stubble") and p.y > 0.0:
                # a shaved beard: the dark of the stubble over the jaw, the chin, the upper lip and the cheeks
                jaw = min(1.0, max(0.0, (CZ - 0.018 - p.z) / 0.026)) ** 1.2           # (from under the cheekbones down)
                lipzone = abs(p.x) < 0.024 and CZ - 0.050 < p.z < CZ - 0.036   # (the moustache's place)
                side = max(0.0, min(1.0, (p.y + 0.0) / 0.03))
                if (dz > 0 and abs(p.x) < 0.017 and dz < 0.0064) or (dz <= 0 and abs(p.x) < 0.016 and dz > -0.0075):
                    k_ = 0.0                                                   # (not on the lips)
                else:
                    k_ = max(jaw, 0.85 if lipzone else 0.0) * side
                if p.z < CZ - 0.125:
                    k_ *= max(0.0, 1.0 - (CZ - 0.125 - p.z) / 0.012)            # (fading down the throat)
                if k_ > 0.0:
                    sc = look["stubble"]
                    k_ *= 0.44 * (0.85 + 0.3 * noise(p, 420.0))
                    c = tuple(c[i] * (1.0 - k_) + sc[i] * k_ for i in range(3))
            if dots and p.y > 0.05:
                for fx_, fz_, fr_, fk_ in dots:
                    d_ = ((p.x - fx_) ** 2 + (p.z - fz_) ** 2) / (fr_ * fr_)
                    if d_ < 1.0:
                        k_ = 1.0 - fk_ * (1.0 - d_) ** 0.6
                        c = (c[0] * k_, c[1] * (k_ - 0.05 * (1.0 - d_)), c[2] * (k_ - 0.09 * (1.0 - d_)))
                        break
            if p.y < 0.07:
                c = shade(c, 0.96)
            if look.get("fierce") and p.y > 0.09 and CZ + 0.020 < p.z < CZ + 0.048 and 0.004 < abs(p.x) < 0.0085:
                c = shade(c, 0.78)                                      # the frown's lines
            if look.get("tattoo") and tattoo_face(p):
                c, m = mix3(c, look["tattoo"], 0.82), "skin"
            if old and p.y > 0.06 and CZ + 0.050 < p.z < CZ + 0.095 and abs(p.x) < 0.05:
                if math.sin(p.z * 520.0) > 0.75:                        # lines across the brow
                    c = shade(c, 0.86)
        elif r in (LIP_UP, LIP_LOW):
            c, m = lip, "skin"
        elif r in (EYE_L, EYE_R):
            s = -1.0 if r == EYE_L else 1.0
            e_ = look.get("eye_size", 1.0)
            q = p - Vector((s * 0.036, 0.0975, CZ + 0.021))
            if look.get("eye_turn"):                            # (turned back with the eye: see the eyes above)
                a_ = math.radians(s * look["eye_turn"])
                q = Vector((q.x * math.cos(a_) - q.y * math.sin(a_), q.x * math.sin(a_) + q.y * math.cos(a_), q.z))
            fwd = Vector((q.x / 0.0128, q.y / 0.0090, q.z / 0.0098)).normalized().y if q.length > 0 else 0.0
            c = (0.93, 0.91, 0.88)
            iris = look.get("iris", 0.80)                       # (where the iris begins: higher, a smaller iris)
            if fwd > iris:
                c = shade(eyes, 0.40 if look.get("iris") else 0.55)     # (its rim)
            if fwd > iris + 0.03:
                c = eyes
            if fwd > iris + (0.10 if look.get("iris") else 0.155):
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
        elif r in (LEG_L, LEG_R) and look.get("big_boots"):
            if p.z > 0.47:
                c, m = look["trousers"], "cloth"
            elif p.z > 0.42:
                c, m = shade(look["boots"], 1.35), "leather"                # the cuff, turned down
            elif p.z < 0.026:
                c, m = (0.06, 0.05, 0.04), "leather"
            else:
                c, m = shade(look["boots"], 0.92 + 0.12 * noise(p, 90.0)), "leather"
        elif r in (LEG_L, LEG_R):
            if p.z > 0.375:
                c, m = look["trousers"], "cloth"
            elif p.z > 0.33:
                c, m = shade(look["boots"], 1.6), "leather"
            elif p.z < 0.026:
                c, m = (0.05, 0.05, 0.05), "leather"
            else:
                c, m = look["boots"], "leather"
        elif r == SKIRT and look.get("fur_skirt"):
            c, m = shade(look["fur_skirt"], 0.78 + 0.34 * noise(p, 300.0)), "hair"
        elif r == SKIRT:
            c, m = shade(look.get("skirt", tunic), 0.95 - 0.08 * clamp((1.05 - p.z) / 0.43, 0.0, 1.0)), "cloth"
        elif r in (ARM_L, ARM_R) and PEOPLE.get(name, {}).get("rolled"):
            if p.z > 1.165:                                             # rolled up above the elbow
                c, m = shade(look["sleeves"], 0.88 if p.z < 1.21 else 1.0), "cloth"
            else:
                c, m = skin, "skin"
        elif r in (ARM_L, ARM_R) and look.get("short_sleeves"):
            if p.z > 1.335:
                c, m = shade(look["sleeves"], 0.85 if p.z < 1.35 else 1.0), "cloth"     # short sleeves, hemmed
            elif p.z > 1.10:
                c, m = skin, "skin"
                if look.get("tattoo") and tattoo_arm(p):
                    c = mix3(c, look["tattoo"], 0.80)
            elif p.z > 0.93:
                c, m = look["bracers"], "leather"
                if abs(p.z - 1.0) < 0.006 or abs(p.z - 1.075) < 0.006:
                    c = shade(look["bracers"], 0.6)                     # its laces
            else:
                c, m = skin, "skin"
        elif r in (ARM_L, ARM_R):
            if p.z > 1.10:
                c, m = look["sleeves"], "cloth"
            elif p.z > 0.93:
                c, m = (look["bracers"], "leather") if look.get("bracers") else (shade(look["sleeves"], 0.92), "cloth")
            elif look.get("gloves"):
                c, m = look["gloves"], "leather"
            else:
                c, m = skin, "skin"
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
        elif r in (BEARD, MOUSTACHE):
            c, m = shade(look["beard"], 0.85 + 0.30 * noise(p, 260.0)), "hair"
        elif r == HAT:
            c, m = shade(look["hat"], 0.80 if p.z < CZ + 0.105 and math.hypot(p.x, p.y) > 0.11 else 1.0), "wool"
            if look.get("hat_style") in ("brim", "straw") and math.hypot(p.x, p.y) < 0.104 and p.z < CZ + 0.10:
                c = shade(look["hat"], 0.35)                            # the lining
            if look.get("hat_style") == "straw":            # plaited: rings of straw round the crown and the brim
                rr = math.hypot(p.x, p.y)
                c = shade(c, 0.86 + 0.16 * (0.5 + 0.5 * math.sin(rr * 520.0 + p.z * 300.0)) + 0.06 * noise(p, 900.0))
                m = "cloth"
        elif r == HATBAND:
            c, m = ((0.36, 0.14, 0.10), "cloth") if look.get("hat_style") == "straw" else ((0.14, 0.11, 0.09), "leather")
        elif r == APRON:
            c, m = shade(look["apron"], 0.94 + 0.06 * noise(p, 220.0)), "cloth"
        elif r == HOOD:
            c, m = shade(look["hood"], 0.90 + 0.12 * noise(p, 160.0)), "wool"
        elif r == MASK:
            c, m = shade(look["mask"], 0.88 + 0.14 * noise(p, 300.0)), "cloth"
        elif r == HELMET:
            c, m = shade((0.46, 0.47, 0.50), 0.82 + 0.22 * noise(p, 120.0)), "metal"
            if p.z < CZ + 0.050:
                c = shade(c, 0.85)                                      # the rim
        elif r == NOSEGUARD:
            c, m = (0.38, 0.39, 0.42), "metal"
        elif r == BRACES:
            c, m = (look["braces"], "leather") if math.hypot(p.x, p.y) > 0.02 else ((0.62, 0.52, 0.26), "metal")
        elif r == FEATHER:
            c = (0.72, 0.16, 0.12) if noise(p, 400.0) > 0.2 else (0.20, 0.12, 0.10)
        elif r == VEST:
            c, m = shade(look["vest"], 0.80 + 0.30 * noise(p, 300.0)), "hair"
        elif r == HEM:
            c, m = shade(look.get("hem", (0.92, 0.86, 0.76)), 0.90 + 0.12 * noise(p, 300.0)), "hair"
        elif r == CLOAK:
            c, m = shade(look["cloak"], 1.0 - 0.12 * clamp((1.4 - p.z) / 0.9, 0.0, 1.0)), "wool"
        elif r == CLASP:
            c, m = (0.70, 0.58, 0.28), "metal"
        elif r == NECKLACE:
            c, m = ((0.70, 0.58, 0.28), "metal") if look.get("gold") else ((0.30, 0.22, 0.14), m)
        elif r == STONE:
            c = look["necklace"]
        elif r == SHEATH:
            c, m = shade(belt, 0.8), "leather"
        elif r == KNIFEGRIP:
            c = (0.30, 0.20, 0.12)
        elif r == AXEHAFT:
            c = (0.46, 0.33, 0.20)
        elif r == AXEHEAD:
            c, m = ((0.70, 0.71, 0.73) if p.y > 0.12 else (0.40, 0.41, 0.44)), "metal"
        elif r == BAG:
            c, m = shade(look["bag"], 0.8 if p.z > 0.96 else 1.0), "leather"
        elif r == HERBS:
            c = (0.30, 0.50, 0.20) if p.x < 0.22 else ((0.85, 0.82, 0.70) if p.z > 1.06 else (0.38, 0.58, 0.24))
        elif r == BAGSTRAP:
            c, m = shade(look["bag"], 0.7), "leather"
        elif r == TIE:
            c, m = (0.22, 0.14, 0.08), "leather"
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
        if r in (TORSO, CUIRASS, BEDROLL, STRAP, LACES, VEST, HEM):
            if p.z > 1.50 and r == TORSO:
                w = sstep(1.50, 1.58, p.z)
                out.append((("head", w), ("chest", 1.0 - w)))
            else:
                w = sstep(1.03, 1.23, p.z)
                out.append((("chest", w), ("pelvis", 1.0 - w)))
        elif r in (SCARF, NECKLACE, STONE, CLASP):
            out.append((("chest", 1.0),))
        elif r == CLOAK:
            w = sstep(0.93, 1.33, p.z)
            out.append((("chest", w), ("pelvis", 1.0 - w)))
        elif r in (SHEATH, KNIFEGRIP, AXEHAFT, AXEHEAD, BAG, HERBS):
            out.append((("pelvis", 1.0),))
        elif r == BAGSTRAP:
            w = sstep(1.05, 1.25, p.z)
            out.append((("chest", w), ("pelvis", 1.0 - w)))
        elif r == HOOD:
            w = sstep(1.50, 1.585, p.z)
            out.append((("head", w), ("chest", 1.0 - w)))
        elif r == MASK:
            w = sstep(CZ - 0.040, CZ - 0.075, p.z) * sstep(0.000, 0.050, p.y)
            out.append((("jaw", w), ("head", 1.0 - w)))
        elif r in (HAT, HATBAND, FEATHER, MOUSTACHE, TIE, HELMET, NOSEGUARD):
            out.append((("head", 1.0),))
        elif r == BEARD:
            # below the mouth it goes with the jaw (the chin, and a long beard's length); over the cheeks with the head
            w = sstep(CZ - 0.040, CZ - 0.075, p.z) * sstep(0.000, 0.050, p.y)
            out.append((("jaw", w), ("head", 1.0 - w)))
        elif r == BELT:
            out.append((("pelvis", 1.0),))
        elif r == BRACES:
            w = sstep(1.03, 1.23, p.z)
            out.append((("chest", w), ("pelvis", 1.0 - w)))
        elif r in (SKIRT, APRON):
            robe = p.z < 0.55
            wl = clamp((1.0 - p.z) / 0.42, 0.0, 1.0) * (0.72 if robe else 0.62) * clamp(abs(p.x) / 0.08, 0.0, 1.0)
            out.append((("pelvis", 1.0 - wl), (("shin_" if p.z < 0.50 else "thigh_") + side, wl)))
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
    for label, pos in (("face", (0.12, 0.62, CZ + 0.02)), ("face_side", (0.55, 0.12, CZ + 0.02)),
                       ("face_left", (-0.50, 0.30, CZ + 0.08))):
        cam.location = pos
        cam.rotation_euler = (Vector((0.0, 0.05, CZ - 0.01)) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    bpy.data.objects.remove(sun)


if __name__ == "__main__":
    main()
