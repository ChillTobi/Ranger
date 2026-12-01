"""The finer parts of a person drawn in detail (a look with detail=True, see LOOKS in humanoid.py): a
sculpted head with real eyes, lips and a nose, hair in locks, and the stitching, rivets, straps, soles
and fingers of what they wear.

Every vertex here also says what it is made of, in the alpha of its colour (MAT): the shader lays a
fine pattern of its own on each (a weave on cloth, grain on leather, streaks along hair). A colour
alpha of 1 means plain, as every person not drawn in detail is."""
import math

import numpy as np

from .mathutil import mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_translate, normalize
from .meshgen import Mesh, box, disc, ellipsoid, lathe, tube

# the material of a vertex, as the alpha of its colour (the shader reads it back: round(alpha * 10))
MAT = dict(plain=1.0, cloth=0.9, leather=0.8, hair=0.7, metal=0.6, skin=0.5, wool=0.4)


def mat(mesh, kind):
    """Say what a mesh is made of."""
    mesh.col[:, 3] = MAT[kind]
    return mesh


def _c(rgb, k=1.0, kind="plain"):
    return (rgb[0] * k, rgb[1] * k, rgb[2] * k, MAT[kind])


def _bump(p, centre, sigma):
    d2 = ((p - np.asarray(centre)) ** 2).sum(axis=1)
    return np.exp(-d2 / (2.0 * sigma * sigma))


# ====================================================================== the head
SKULL = (0.092, 0.107, 0.122)
SKULL_Y = 0.012


def skull_y(x, z, cz):
    """How far forward the face is at (x, z) (on the plain ellipsoid, before it is shaped)."""
    rx, ry, rz = SKULL
    q = 1.0 - (x / rx) ** 2 - ((z - cz) / rz) ** 2
    return SKULL_Y + ry * math.sqrt(max(q, 0.0))


def detailed_head(look, cz):
    """The head of a person drawn in detail, in the bind pose: skull, face, eyes, nose, lips, ears,
    brows (and a scar, if the look has one). Not yet skinned (the caller skins it to the head)."""
    skin = look["skin"]
    hair = look["hair"]
    eyes = look.get("eyes", (0.30, 0.22, 0.14))
    m = Mesh()
    rx, ry, rz = SKULL
    skull = ellipsoid(rx, ry, rz, 26, 18, _c(skin, kind="skin"), (0.0, SKULL_Y, cz))
    p = skull.pos.astype(np.float64)
    rel = p - np.array([0.0, SKULL_Y, cz])
    below = np.clip(-rel[:, 2] / rz, 0.0, 1.0)
    p[:, 0] *= 1.0 - 0.27 * below ** 1.5                  # the jaw narrows
    p[:, 1] += 0.012 * below
    n = skull.nrm.astype(np.float64)
    out = np.zeros(len(p))
    e = look.get("eye_size", 1.0)
    for s in (-1.0, 1.0):
        out += 0.0075 * _bump(p, (s * 0.056, 0.080, cz - 0.004), 0.020)       # cheekbones
        out -= 0.0060 * _bump(p, (s * 0.036, 0.098, cz + 0.020), 0.014 * e)   # the sockets of the eyes
        out += 0.0035 * _bump(p, (s * 0.036, 0.102, cz + 0.046), 0.016)       # the brow
        out -= 0.0040 * _bump(p, (s * 0.075, 0.060, cz - 0.040), 0.020)       # under the cheekbones
    out += 0.0080 * _bump(p, (0.0, 0.098, cz - 0.104), 0.020)                  # the chin
    out += 0.0050 * _bump(p, (0.0, 0.106, cz + 0.004), 0.012)                  # the root of the nose
    out -= 0.0030 * _bump(p, (0.0, 0.108, cz - 0.078), 0.012)                  # under the lower lip
    p += n * out[:, None]
    skull.pos = p.astype(np.float32)
    front = np.clip((skull.pos[:, 1] - 0.06) / 0.05, 0.0, 1.0)
    cheek = sum(_bump(skull.pos.astype(np.float64), (s * 0.058, 0.085, cz - 0.020), 0.018) for s in (-1.0, 1.0))
    skull.col[:, 0] = np.clip(skull.col[:, 0] * (1.0 + 0.025 * cheek), 0.0, 1.0)  # a little colour in the cheeks
    skull.col[:, 1] *= 1.0 - 0.02 * cheek
    skull.col[:, :3] *= (0.94 + 0.06 * front)[:, None]
    skull.smooth_shade(weld=True)
    m.add_mesh(skull)

    # ---- the eyes: the white, the coloured ring, the pupil and a glint; the lids and the lashes (all of it
    # sized by the look's eye_size)
    e = look.get("eye_size", 1.0)
    for s in (-1.0, 1.0):
        ex, ey, ez = s * 0.036, 0.0975, cz + 0.021
        m.add_mesh(ellipsoid(0.0128 * e, 0.0090 * e, 0.0098 * e, 14, 10, _c((0.93, 0.91, 0.88), kind="plain"),
                             (ex, ey, ez)))
        iris = disc(0.0064 * e, 16, 0.0, _c(eyes, kind="plain"))
        ring = disc(0.0070 * e, 16, -0.0003, _c(eyes, 0.55, kind="plain"))       # (the rim of the iris, darker)
        pupil = disc(0.0027 * e, 12, 0.0004, (0.03, 0.03, 0.04, 1.0))
        glint = disc(0.0012 * e, 6, 0.0007, (1.0, 1.0, 1.0, 1.0))
        glint.translate((s * 0.0018 + 0.0012) * e, 0.0018 * e, 0.0)
        for part in (ring, iris, pupil, glint):
            part.transform(mat_chain(mat_translate(ex, ey + 0.0088 * e, ez), mat_rot_x(-90.0)))
            m.add_mesh(part)
        # the upper lid covers the top of the eye; the lower one is a soft rim under it
        lid = ellipsoid(0.0142 * e, 0.0104 * e, 0.0112 * e, 16, 10, _c(skin, 0.97, kind="skin"),
                        (ex, ey + 0.0004 * e, ez + 0.0004 * e))
        cen = lid.pos[lid.tri].mean(axis=1)
        lid.tri = lid.tri[(cen[:, 2] > ez + 0.0034 * e) & (cen[:, 1] > ey - 0.004 * e)]
        m.add_mesh(lid)
        arc = [(ex + s * 0.0125 * e * math.cos(a), ey + (0.0072 + 0.0028 * math.sin(a)) * e,
                ez + (0.0040 + 0.0042 * math.sin(a)) * e) for a in np.linspace(0.15, math.pi - 0.15, 9)]
        m.add_mesh(tube(arc, 0.0008 * e, segs=4, color=(0.12, 0.09, 0.06, 1.0)))         # the lashes
        low = [(ex + s * 0.0118 * e * math.cos(a), ey + (0.0066 + 0.0020 * math.sin(a)) * e,
                ez - (0.0060 + 0.0016 * math.sin(a)) * e) for a in np.linspace(0.3, math.pi - 0.3, 7)]
        m.add_mesh(tube(low, 0.0014, segs=4, color=_c(skin, 0.93, kind="skin")))
        # the brow: an arch of hair, thicker at its inner end
        bpts = [(s * (0.016 + 0.034 * t), 0.106 - 0.012 * t * t,
                 cz + 0.040 + 0.010 * (e - 1.0) + 0.010 * math.sin(t * math.pi * 0.85))
                for t in np.linspace(0.0, 1.0, 6)]
        m.add_mesh(tube(bpts, [0.0034, 0.0034, 0.0030, 0.0026, 0.0020, 0.0012], segs=5,
                        color=_c(hair, 0.62, kind="hair")))

    # ---- the nose: bridge, tip, wings and nostrils
    m.add_mesh(tube([(0.0, 0.106, cz + 0.026), (0.0, 0.117, cz + 0.002), (0.0, 0.126, cz - 0.016)],
                    [(0.0062, 0.0050), (0.0072, 0.0060), (0.0090, 0.0070)], segs=10,
                    color=_c(skin, 0.98, kind="skin"), frame_x=(1.0, 0.0, 0.0)))
    m.add_mesh(ellipsoid(0.0098, 0.0088, 0.0085, 10, 7, _c(skin, 0.98, kind="skin"), (0.0, 0.1265, cz - 0.019)))
    for s in (-1.0, 1.0):
        m.add_mesh(ellipsoid(0.0058, 0.0060, 0.0052, 8, 6, _c(skin, 0.96, kind="skin"), (s * 0.0090, 0.1180, cz - 0.024)))
        m.add_mesh(ellipsoid(0.0030, 0.0030, 0.0016, 6, 4, (0.24, 0.14, 0.12, 1.0), (s * 0.0052, 0.1235, cz - 0.0285)))

    # ---- the mouth: two lips and the line between them
    lip = (skin[0] * 0.92, skin[1] * 0.74, skin[2] * 0.72)
    upper = ellipsoid(0.0180, 0.0055, 0.0038, 14, 6, _c(lip, kind="skin"), (0.0, 0.1102, cz - 0.0500))
    upper.pos[:, 2] += 0.0014 * np.exp(-(upper.pos[:, 0] / 0.006) ** 2)          # the bow of the upper lip
    m.add_mesh(upper)
    m.add_mesh(ellipsoid(0.0160, 0.0062, 0.0046, 14, 6, _c(lip, 0.96, kind="skin"), (0.0, 0.1082, cz - 0.0588)))
    m.add_mesh(tube([(-0.0175, 0.1088, cz - 0.0543), (0.0, 0.1132, cz - 0.0546), (0.0175, 0.1088, cz - 0.0543)],
                    0.0008, segs=4, color=_c(skin, 0.42, kind="plain")))

    # ---- the ears
    for s in (-1.0, 1.0):
        ear = ellipsoid(0.0095, 0.0195, 0.0290, 10, 8, _c(skin, 0.94, kind="skin"), (s * 0.0905, 0.004, cz - 0.002))
        ear.transform(mat_chain(mat_translate(s * 0.0905, 0.004, cz - 0.002), mat_rot_z(s * -12.0),
                                mat_translate(-s * 0.0905, -0.004, -(cz - 0.002))))
        m.add_mesh(ear)
        m.add_mesh(ellipsoid(0.0040, 0.0120, 0.0190, 8, 6, _c(skin, 0.70, kind="skin"),
                             (s * 0.0985, 0.006, cz - 0.002)))

    # ---- a scar: a thin pale line down the left cheek, raised a little from the skin
    if look.get("scar"):
        pts = []
        for t in np.linspace(0.0, 1.0, 8):
            x = -0.043 - 0.019 * t
            z = cz + 0.004 - 0.050 * t
            pts.append((x, skull_y(x * 0.98, z, cz) + 0.0045 - 0.006 * t, z))
        m.add_mesh(tube(pts, [0.0012, 0.0018, 0.0020, 0.0020, 0.0019, 0.0017, 0.0014, 0.0008], segs=5,
                        color=_c((min(1.0, skin[0] * 1.04), min(1.0, skin[1] * 1.02), min(1.0, skin[2] * 1.08)), kind="skin")))
    return m


# ====================================================================== hair
# the cuirass and the bedroll on the back, as humanoid.py builds them: hair falling down the back lies on them
ARMOR_BACK = ((1.02, 0.128), (1.12, 0.118), (1.24, 0.130), (1.36, 0.140), (1.44, 0.128), (1.475, 0.104), (1.60, 0.07))
BEDROLL = (((0.17, -0.15, 1.44), (0.0, -0.18, 1.25), (-0.17, -0.165, 1.06)), 0.068)


def back_y(x, z, look):
    """How far back (y) hair must lie at (x, z) to lie on the cuirass and the bedroll, not in them. (The
    body is drawn narrower by its build, the head and its hair are not: the answer is for the body as drawn.)"""
    k = look.get("build", 1.0)
    x = x / k
    zs = [a for a, _b in ARMOR_BACK]
    ry = float(np.interp(z, zs, [b for _a, b in ARMOR_BACK]))
    y = -(ry + (0.004 if z > 1.2 else 0.0)) - 0.014
    if look.get("bedroll"):
        pts, r = BEDROLL
        r += 0.014
        for (ax, ay, az), (bx, by, bz) in zip(pts[:-1], pts[1:]):
            dx, dz = bx - ax, bz - az
            t = np.clip(((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz), 0.0, 1.0)
            px, py, pz = ax + dx * t, ay + (by - ay) * t, az + dz * t
            d = math.hypot(x - px, z - pz)
            if d < r:
                y = min(y, py - math.sqrt(r * r - d * d))
    return y * k


def detailed_hair(look, cz, rng):
    """Hair in locks: a cap over the crown with a hairline, a fringe swept across the brow from a part on
    the right, a lock that frames the right of the face, and long locks falling behind the shoulders."""
    hair = look["hair"]
    m = Mesh()

    def strand_col(k=1.0):
        return _c(hair, k * rng.uniform(0.84, 1.12), kind="hair")

    # the cap: what the hair lies on, over the crown, the back and the temples (not the face, nor the ears)
    cap = ellipsoid(0.0985, 0.1135, 0.1290, 48, 32, _c(hair, 0.82, kind="hair"), (0.0, 0.004, cz + 0.010))
    # (where there is no hair, the cap is drawn back inside the head: so the hair rises out of the skin
    # along a smooth hairline instead of ending in the steps of its triangles)
    cpos = cap.pos.astype(np.float64)
    x, y, z = cpos[:, 0], cpos[:, 1] - 0.004, cpos[:, 2] - cz
    hairline = 0.056 + 0.022 * np.clip(np.abs(x) / 0.06, 0.0, 1.0) ** 2         # higher at the temples
    keep = (z > hairline) | ((y < 0.035) & (z > -0.005)) | ((y < -0.010) & (z > -0.120))
    keep &= ~((np.abs(x) > 0.075) & (y > -0.012) & (y < 0.030) & (z < 0.030) & (z > -0.045))    # the ears stay bare
    centre = np.array([0.0, 0.004, cz + 0.010])
    cpos[~keep] = centre + (cpos[~keep] - centre) * 0.86
    cap.pos = cpos.astype(np.float32)
    cen = cap.pos[cap.tri].mean(axis=1)
    cap.tri = cap.tri[((cen - centre) ** 2).sum(axis=1) > (0.088 ** 2)]          # (what lies wholly inside goes)
    m.add_mesh(cap)
    # a little more on top: the hair has body
    top = ellipsoid(0.101, 0.116, 0.130, 20, 12, _c(hair, 0.92, kind="hair"), (0.0, 0.000, cz + 0.016))
    cen = top.pos[top.tri].mean(axis=1)
    top.tri = top.tri[(cen[:, 2] - cz > 0.075) & (cen[:, 1] < 0.09)]
    m.add_mesh(top)

    def lock(points, width, thick, col, segs=5):
        n = len(points)
        radii = [(width * (1.0 - 0.75 * (i / (n - 1)) ** 1.6), thick * (1.0 - 0.6 * i / (n - 1))) for i in range(n)]
        pts = np.asarray(points, dtype=np.float64)
        d = pts[-1] - pts[0]
        side = normalize(np.cross(d, (0.0, 0.0, 1.0))) if abs(d[2]) < 0.9 * np.linalg.norm(d) else np.array([1.0, 0.0, 0.0])
        if np.linalg.norm(side) < 0.5:
            side = np.array([1.0, 0.0, 0.0])
        return tube(points, radii, segs=segs, cap_end=True, color=col, frame_x=tuple(side))

    # the long locks: from round the back of the head (behind the ears), down behind the shoulders on to
    # the back, lying on the cuirass and over the bedroll
    n = 62
    for i in range(n):
        t = i / (n - 1)
        a = math.radians(98.0 + 164.0 * t + rng.uniform(-5.0, 5.0))      # (0: the face; 180: the back)
        ca, sa = math.cos(a), math.sin(a)
        rz0 = rng.uniform(-0.005, 0.060)
        k = 1.0 - 0.3 * (rz0 / 0.13)
        sx, sy = sa * 0.101 * k, ca * 0.114 * k + 0.004
        root = (sx, sy, cz + rz0)
        end_z = cz - rng.uniform(0.24, 0.36)                             # (the ends ragged, not cut straight)
        ex = float(np.clip(sx * 1.05, -0.10, 0.10))
        pts = [root, (sx * 1.08, sy * 1.04 - 0.006, cz - 0.050)]
        for z, xk in ((cz - 0.120, 1.0), (cz - 0.190, 1.0), (end_z, 0.96)):
            x = ex * xk if z < cz - 0.15 else float(np.clip(sx * 1.08, -0.10, 0.10))
            y = min(back_y(x, z, look), sy * 0.5 - 0.06) - rng.uniform(0.0, 0.008)
            pts.append((x, y, z))
        m.add_mesh(lock(pts, rng.uniform(0.0130, 0.0170), 0.0042, strand_col()))
    # the fringe: from a part on the right of the crown, swept across the brow to the left temple
    for k in range(6):
        u = k / 5.0
        sx = 0.030 - 0.004 * k
        pts = [(sx, 0.020, cz + 0.128),
               (sx - 0.018, 0.075, cz + 0.104 - 0.004 * u),
               (sx - 0.046 - 0.006 * k, 0.101 + 0.002 * u, cz + 0.070 - 0.004 * k),
               (-0.068 - 0.004 * k, 0.082, cz + 0.040 - 0.006 * k)]
        m.add_mesh(lock(pts, 0.012, 0.0035, strand_col(1.05)))
    # a lock that falls down the right of the face, to the jaw
    for k in range(3):
        pts = [(0.050 + 0.006 * k, 0.076, cz + 0.100), (0.080 + 0.004 * k, 0.074 - 0.006 * k, cz + 0.040),
               (0.088 + 0.002 * k, 0.054 - 0.008 * k, cz - 0.030), (0.084 - 0.002 * k, 0.040 - 0.008 * k, cz - 0.100)]
        m.add_mesh(lock(pts, 0.014, 0.0045, strand_col(1.02)))
    return m


# ====================================================================== the scarf
def detailed_scarf(look):
    """A scarf wound twice round the neck, knotted at the left of the throat, its two ends hanging down
    over the chest. (It goes with the collar, which is not narrowed with the body: so where it lies on
    the armour, it is put where the narrowed armour is.)"""
    col = look["scarf"]
    k = look.get("build", 1.0)
    m = Mesh()
    # two turns round the neck, a little loose and uneven
    for i, (z, r, tilt) in enumerate(((1.500, 0.074, 4.0), (1.548, 0.068, -5.0))):
        n = 28
        pts = []
        for j in range(n + 1):
            a = j / n * math.tau + math.pi            # (it starts and ends at the back, where its seam is hidden)
            rr = r * (1.0 + 0.04 * math.sin(a * 3.0 + i))
            x, y = math.sin(a) * rr, math.cos(a) * rr * 0.96 + 0.004
            pts.append((x, y, z + math.radians(tilt) * y + 0.004 * math.sin(a * 2.0 + i)))
        w = 0.024 - 0.003 * i                         # (a band of cloth, wider than it is thick)
        m.add_mesh(tube(pts, [(w, 0.010)] * len(pts), segs=12, color=_c(col, 1.0 - 0.08 * i, kind="cloth"),
                        frame_x=(0.0, 0.0, 1.0)))
    # the knot, at the left of the throat
    kx, ky, kz = -0.034, 0.070, 1.490
    m.add_mesh(ellipsoid(0.019, 0.016, 0.017, 12, 8, _c(col, 0.92, kind="cloth"), (kx, ky, kz)))
    # the two ends, hanging down over the armour (its front, as narrowed with the body)
    zs = (1.02, 1.12, 1.24, 1.36, 1.44, 1.475)
    ry = (0.128, 0.118, 0.130, 0.140, 0.128, 0.104)

    def front(x, z):
        return (float(np.interp(z, zs, ry)) + (0.004 if z > 1.2 else 0.0)) * k + 0.010

    for (dx, ln, w, kk) in ((-0.012, 0.20, 0.028, 1.0), (0.016, 0.15, 0.024, 0.9)):
        pts = []
        for t in np.linspace(0.0, 1.0, 7):
            z = kz - 0.012 - ln * t
            x = kx + dx * t + 0.006 * math.sin(t * 3.0)
            y = max(front(x, z), ky - 0.004) if z < 1.47 else ky + 0.004 - 0.02 * t
            pts.append((x, y, z))
        end = tube(pts, [(w * (0.8 + 0.2 * t), 0.004) for t in np.linspace(0.0, 1.0, 7)], segs=8, cap_end=True,
                   color=_c(col, kk, kind="cloth"), frame_x=(1.0, 0.0, 0.0))
        m.add_mesh(end)
        # a fringe at the end
        x, y, z = pts[-1]
        for f in range(5):
            fx = x + (f - 2) * w * 0.32
            m.add_mesh(tube([(fx, y, z), (fx, y + 0.001, z - 0.018)], 0.0018, segs=4,
                            color=_c(col, kk * 0.9, kind="cloth")))
    return m


# ====================================================================== what they wear
def detailed_gear(look, body, arms, joints):
    """The fine things of what a person drawn in detail wears, added to `body` and `arms` (skinned here):
    soles, folded cuffs and straps on the boots; gloves with fingers; stitched seams, rivets and an edge
    on the leather armour, strips of leather hanging from it over the hips, a third plate on each shoulder;
    a proper buckle, the flap of the pouch, stripes in the bedroll."""
    J = joints
    boots = look["boots"]
    belt = look["belt"]
    armor = look.get("armor")
    iron = (0.42, 0.42, 0.44)
    brass = (0.62, 0.50, 0.26)

    # ---- the boots: a thick sole and heel, a cuff folded down at the top, a strap and buckle at the ankle
    for s, shin, foot in ((-1.0, J["shin_l"], J["foot_l"]), (1.0, J["shin_r"], J["foot_r"])):
        x = s * 0.105
        sole = tube([(x, -0.072, 0.016), (x, 0.0, 0.016), (x, 0.10, 0.014), (x + s * 0.004, 0.17, 0.012),
                     (x + s * 0.006, 0.222, 0.012)],
                    [(0.043, 0.015), (0.050, 0.016), (0.052, 0.015), (0.049, 0.014), (0.032, 0.012)], segs=12,
                    cap_start=True, cap_end=True, color=_c(boots, 0.55, kind="leather"), frame_x=(1.0, 0.0, 0.0))
        sole.set_skin(foot)
        body.add_mesh(sole)
        xs = s * 0.1035
        cuff = tube([(xs, -0.010, 0.375), (xs, -0.010, 0.330)], [(0.068, 0.076), (0.071, 0.079)], segs=16,
                    cap_start=True, color=_c(boots, 1.25, kind="leather"), frame_x=(1.0, 0.0, 0.0))
        cuff.set_skin(shin)
        body.add_mesh(cuff)
        xa = s * 0.105
        strap = tube([(xa, -0.004, 0.115), (xa, -0.004, 0.095)], [(0.0505, 0.0545)] * 2, segs=16,
                     color=_c(belt, 0.9, kind="leather"), frame_x=(1.0, 0.0, 0.0))
        strap.add_mesh(box(0.010, 0.020, 0.022, (xa + s * 0.050, 0.004, 0.105), _c(iron, kind="metal")))
        strap.set_skin(foot)
        body.add_mesh(strap)

    # ---- the gloves: four fingers and a thumb on each hand, a cuff at the wrist
    gl = look.get("gloves", look["skin"])
    for s, hand_j, farm_j in ((-1.0, J["hand_l"], J["farm_l"]), (1.0, J["hand_r"], J["farm_r"])):
        hx = s * 0.236
        h = Mesh()
        # the fingers close round what the hand holds: a grip along y, under the palm (see GRIP_OFFSET)
        gz = 0.822
        for k in range(4):
            fy = 0.024 - 0.0135 * k
            rr = 0.024 - 0.001 * abs(k - 1.5)
            pts = [(hx + s * rr * math.cos(th), fy, gz + rr * math.sin(th))
                   for th in np.radians((35.0, -40.0, -110.0, -170.0))]
            h.add_mesh(tube(pts, [0.0080, 0.0076, 0.0070, 0.0060], segs=7, cap_end=True,
                            color=_c(gl, 0.96, kind="leather")))
        h.add_mesh(tube([(hx - s * 0.016, 0.040, 0.858), (hx - s * 0.024, 0.050, 0.838), (hx - s * 0.022, 0.050, 0.818)],
                        [0.0090, 0.0080, 0.0068], segs=7, cap_end=True, color=_c(gl, 0.96, kind="leather")))
        h.set_skin(hand_j)
        arms.add_mesh(h)
        cuff = tube([(s * 0.235, 0.0, 0.935), (s * 0.235, 0.0, 0.900)], [(0.040, 0.043), (0.044, 0.047)], segs=14,
                    cap_start=True, color=_c(gl, 1.12, kind="leather"), frame_x=(1.0, 0.0, 0.0))
        cuff.set_skin(farm_j)
        arms.add_mesh(cuff)

    # ---- the belt: a buckle with a frame and a tongue, and the pouch's flap with a toggle
    buckle = Mesh()
    for dx, dz, w, hgt in ((-0.025, 0.0, 0.006, 0.058), (0.025, 0.0, 0.006, 0.058), (0.0, 0.026, 0.056, 0.006),
                           (0.0, -0.026, 0.056, 0.006)):
        buckle.add_mesh(box(w, 0.010, hgt, (dx, 0.130, 1.040 + dz), _c(brass, kind="metal")))
    buckle.add_mesh(box(0.004, 0.012, 0.050, (0.0, 0.133, 1.040), _c(brass, 0.8, kind="metal")))
    buckle.set_skin(J["pelvis"])
    body.add_mesh(buckle)
    flap = box(0.090, 0.016, 0.046, (0.135, 0.112, 1.008), _c(belt, 1.05, kind="leather"))
    flap.add_mesh(ellipsoid(0.007, 0.006, 0.007, 6, 4, _c(brass, kind="metal"), (0.135, 0.121, 0.992)))
    flap.set_skin(J["pelvis"])
    body.add_mesh(flap)

    if armor:
        trim = _c(armor, 0.62, kind="leather")
        # an edge of darker leather round the neck, the arm holes and the bottom of the cuirass
        edge = Mesh()
        for z, rx_, ry_ in ((1.020, 0.178, 0.130), (1.470, 0.152, 0.108)):
            edge.add_mesh(tube([(0.0, 0.0, z + 0.008), (0.0, 0.0, z - 0.008)], [(rx_ + 0.004, ry_ + 0.004)] * 2,
                               segs=24, color=trim, frame_x=(1.0, 0.0, 0.0)))
        # seams stitched down the sides and the front; rivets along the bottom edge
        az = (1.02, 1.12, 1.24, 1.36, 1.44, 1.475)
        arx = (0.176, 0.162, 0.182, 0.202, 0.200, 0.150)
        ary = (0.128, 0.118, 0.130, 0.140, 0.128, 0.104)
        for sx in (-1.0, 1.0):
            for k in range(15):
                z = 1.04 + k * 0.028
                rx_ = float(np.interp(z, az, arx))
                ry_ = float(np.interp(z, az, ary))
                x = sx * 0.055
                y = ry_ * math.sqrt(max(0.0, 1.0 - (x / rx_) ** 2)) + (0.004 if z > 1.2 else 0.0) + 0.0015
                edge.add_mesh(box(0.0032, 0.004, 0.011, (x, y, z), _c(armor, 1.45, kind="leather")))
        for k in range(16):
            a = k / 16.0 * math.tau
            edge.add_mesh(ellipsoid(0.0055, 0.0055, 0.0055, 6, 4, _c(iron, kind="metal"),
                                    (math.sin(a) * 0.182, math.cos(a) * 0.134, 1.034)))
        lo = edge.pos[:, 2] < 1.13
        edge.skin[:, 0] = np.where(lo, J["pelvis"], J["chest"])
        edge.skin[:, 1] = J["chest"]
        edge.skin[:, 2] = 1.0
        body.add_mesh(edge)
        # strips of leather hanging from the cuirass over the hips and the top of the thighs
        for k in range(10):
            a = math.radians((k / 10.0) * 360.0 + 18.0)
            ca, sa = math.cos(a), math.sin(a)
            if abs(sa) > 0.97:
                continue                                    # (none right over the hip bones' sides)
            px, py = sa * 0.184, ca * 0.140
            st = tube([(px, py, 1.020), (px * 1.06, py * 1.06, 0.940), (px * 1.12, py * 1.12, 0.860)],
                      [(0.030, 0.006), (0.031, 0.006), (0.029, 0.006)], segs=6, cap_end=True,
                      color=_c(armor, 0.92 if k % 2 else 1.0, kind="leather"), frame_x=(ca, -sa, 0.0))
            st.add_mesh(ellipsoid(0.005, 0.005, 0.005, 6, 4, _c(iron, kind="metal"), (px * 1.02, py * 1.02, 1.000)))
            z = st.pos[:, 2]
            w = np.clip((1.0 - z) / 0.16, 0.0, 1.0) * 0.55
            st.skin[:, 0] = J["pelvis"]
            st.skin[:, 1] = J["thigh_l"] if px < 0.0 else J["thigh_r"]
            st.skin[:, 2] = 1.0 - w
            body.add_mesh(st)
        # a third plate below each shoulder guard
        for s, ua in ((-1.0, J["uarm_l"]), (1.0, J["uarm_r"])):
            r = 0.072
            pl = lathe([(r, 0.0), (r * 0.97, r * 0.18), (r * 0.80, r * 0.40), (r * 0.45, r * 0.56), (0.0, r * 0.60)],
                       16, _c(armor, 0.78, kind="leather"))
            pl.add_mesh(lathe([(r * 1.01, -0.004), (r * 1.01, 0.006)], 16, trim))
            pl.transform(mat_chain(mat_translate(s * 0.240, 0.0, 1.330), mat_rot_y(s * 34.0)))
            inner = pl.copy().flip()
            inner.tint((0.5, 0.5, 0.5))
            pl.add_mesh(inner)
            pl.skin[:, 0] = ua
            pl.skin[:, 1] = J["chest"]
            pl.skin[:, 2] = 0.70
            arms.add_mesh(pl)

    roll = look.get("bedroll")
    if roll:
        # stripes woven across the bedroll
        st = Mesh()
        for t in (0.34, 0.50, 0.66):
            x0, y0, z0 = 0.17 - 0.34 * t, -0.15 - 0.03 * math.sin(t * math.pi) - 0.015 * t, 1.44 - 0.38 * t
            st.add_mesh(tube([(x0 + 0.010, y0, z0 + 0.010), (x0 - 0.010, y0, z0 - 0.010)], [0.0695, 0.0695], segs=14,
                             color=_c((0.52, 0.18, 0.12), kind="wool")))
        lo = st.pos[:, 2] < 1.13
        st.skin[:, 0] = np.where(lo, J["pelvis"], J["chest"])
        st.skin[:, 1] = J["chest"]
        st.skin[:, 2] = 1.0
        body.add_mesh(st)
