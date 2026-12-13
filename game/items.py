"""Item definitions and their procedural models.

Weapon models are built in a "grip frame": the hand holds the origin, the weapon's
length runs along +Y and a cutting edge points to -Z. The bow stands along Z with its
string towards -Y and shoots along +Y."""
import math

import numpy as np
from panda3d.core import LMatrix4f, LPoint3f, LVecBase3f, NodePath

from .mathutil import mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_scale, mat_translate
from .fileitems import file_tool
from .meshgen import Mesh, blob, box, cylinder, disc, ellipsoid, lathe, quad, tube
from .skeleton import Skeleton

# ---------------------------------------------------------------------------- definitions
from .stats import ITEMS, STICKS, stick_left

WEAPON_ORDER = ("fist", "knife", "axe", "pick", "bow", "crossbow", "flare", "striker", "rod", "pipe", "stick", "spear", "stone", "sling", "bomb",
                "firebomb", "musket", "monocular", "launcher")
WEAPON_NAMES = {"fist": "Fists", "knife": "Hunting knife", "axe": "Woodsman's axe", "pick": "Pick", "bow": "Yew longbow",
                "crossbow": "Crossbow",
                "flare": "Flare", "striker": "Flint and steel", "rod": "Fishing rod", "pipe": "Pipe",
                "stick": "Rabbit stick", "spear": "Throwing spear", "stone": "Stone", "sling": "Sling", "bomb": "Bomb",
                "firebomb": "Incendiary bomb", "musket": "Musket", "monocular": "Monocular",
                "launcher": "Rocket tube"}
# what lies in the pack for each thing that can be taken in the hands (where the names differ)
HELD_AS = {"flare": "flare", "burnt_stick": "flare", "firestriker": "striker", "rod": "rod", "pipe": "pipe",
           "javelin": "spear", "javelin_worn": "spear", "javelin_dull": "spear", "bomb": "bomb", "firebomb": "firebomb",
           "monocular": "monocular", "stone": "stone", "sling": "sling"}
ROD_LENGTH = 1.75
# the sling hangs from the hand along its -Z; the stone lies in its pouch here (tools/models/sling.py POUCH)
SLING_POUCH = (0.0, 0.0, -0.512)

STEEL = (0.74, 0.76, 0.80, 1.0)
STEEL_DARK = (0.42, 0.43, 0.46, 1.0)
WOOD = (0.50, 0.36, 0.22, 1.0)
WOOD_DARK = (0.30, 0.20, 0.12, 1.0)
LEATHER = (0.26, 0.17, 0.11, 1.0)

ARROW_LENGTH = 0.78
BOLT_LENGTH = 0.36              # a crossbow bolt, from its nock to its point


def item_name(item_id, count=1):
    d = ITEMS[item_id]
    if count == 1:
        return d["name"]
    return d.get("plural", d["name"] + "s")


# ---------------------------------------------------------------------------- weapons
def _blade(profile_spine, profile_edge, thick, color=STEEL):
    """A wedge shaped blade in the YZ plane: spine points and edge points (y, z)."""
    m = Mesh()
    n = len(profile_spine)
    left = []
    right = []
    edge = []
    for (sy, sz), (ey, ez) in zip(profile_spine, profile_edge):
        t = thick * (1.0 - 0.6 * (len(left) / max(n - 1, 1)))
        left.append((-t * 0.5, sy, sz))
        right.append((t * 0.5, sy, sz))
        edge.append((0.0, ey, ez))
    bright = (min(color[0] * 1.18, 1.0), min(color[1] * 1.18, 1.0), min(color[2] * 1.18, 1.0), 1.0)
    for i in range(n - 1):
        m.add_mesh(quad(left[i], left[i + 1], edge[i + 1], edge[i], color))           # left flat
        m.add_mesh(quad(right[i + 1], right[i], edge[i], edge[i + 1], color))         # right flat
        m.add_mesh(quad(left[i + 1], left[i], right[i], right[i + 1], bright))        # spine
    # close the heel
    m.add([left[0], edge[0], right[0]], (0, -1, 0), None, [(0, 1, 2)], color)
    return m


def build_knife():
    """The hunting knife: from its model file (made in Blender by tools/models/knife.py) when it is there."""
    from .personfile import read_static
    m = read_static("models/knife.glb")
    if m is not None:
        return m
    m = Mesh()
    m.add_mesh(tube([(0, -0.058, 0), (0, -0.02, 0), (0, 0.02, 0), (0, 0.056, 0)],
                    [(0.0115, 0.0155), (0.012, 0.0165), (0.0115, 0.016), (0.011, 0.0145)], segs=8,
                    cap_start=True, color=LEATHER, frame_x=(1, 0, 0)))
    for y in (-0.04, -0.015, 0.012, 0.038):
        m.add_mesh(tube([(0, y - 0.004, 0), (0, y + 0.004, 0)], [(0.0128, 0.0172), (0.0128, 0.0172)], segs=8,
                        color=(0.17, 0.11, 0.07, 1.0), frame_x=(1, 0, 0)))
    m.add_mesh(ellipsoid(0.014, 0.014, 0.019, 8, 5, STEEL_DARK, (0, -0.066, 0)))
    m.add_mesh(box(0.020, 0.012, 0.062, (0, 0.062, -0.003), STEEL_DARK))
    spine = [(0.068, 0.013), (0.16, 0.013), (0.24, 0.011), (0.285, 0.002), (0.318, -0.008)]
    edge = [(0.068, -0.019), (0.16, -0.020), (0.24, -0.018), (0.29, -0.013), (0.318, -0.008)]
    m.add_mesh(_blade(spine, edge, 0.0052))
    return m


def build_battleaxe():
    """Bjorn's battle axe (models/battleaxe.glb, made in Blender by tools/models/battleaxe.py), in the frame
    of the axe; without the file, the woodsman's axe stands in for it."""
    from .personfile import read_static
    m = read_static("models/battleaxe.glb")
    return m if m is not None else build_axe()


def build_orc_sword():
    """The orc brute's jagged sword (models/orc_sword.glb, made in Blender by tools/models/orc_sword.py), in
    the frame of Rayna's sword; without the file, her sword stands in for it."""
    from .personfile import read_static
    m = read_static("models/orc_sword.glb")
    return m if m is not None else build_sword()


def build_shield(kind):
    """A shield (from models/shield_<kind>.glb, made in Blender by tools/models/shield.py): its face to +Y,
    the grip behind its middle at the origin. Without the file: a plain round board with an iron rim."""
    from .personfile import read_static
    m = read_static("models/shield_%s.glb" % kind)
    if m is not None:
        return m
    r = {"buckler": 0.21, "round": 0.37, "kite": 0.40}[kind]
    m = Mesh()
    m.add_mesh(ellipsoid(r, 0.012, r * (1.3 if kind == "kite" else 1.0), 20, 6, WOOD, (0, 0, 0)))
    m.add_mesh(ellipsoid(r * 0.22, 0.03, r * 0.22, 12, 5, STEEL_DARK, (0, 0.01, 0)))
    return m


def build_from_file(name, r=0.01, color=None):
    """A thing from models/<name>.glb (made in Blender, see tools/models/musket.py); without the file a
    small stand-in."""
    from .personfile import read_static
    m = read_static("models/%s.glb" % name)
    if m is not None:
        return m
    m = Mesh()
    m.add_mesh(ellipsoid(r, r * 6 if name == "musket" else r, r, 8, 5, color or STEEL_DARK, (0, 0, 0)))
    return m


def build_axe():
    """The woodsman's axe: from its model file (made in Blender by tools/models/axe.py, in the frame of the axe
    built here) when it is there; else from a file ITEM_MODELS in stats.py names (fileitems.py); else built here."""
    from .personfile import read_static
    m = read_static("models/axe_ranger.glb")
    if m is not None:
        return m
    tool = file_tool("axe")
    if tool is not None:
        return tool.mesh.copy()
    return build_axe_code()


def build_axe_code():
    m = Mesh()
    pts = [(0, -0.16, 0.004), (0, 0.0, 0.0), (0, 0.18, -0.004), (0, 0.36, 0.0), (0, 0.50, 0.004)]
    radii = [(0.0145, 0.019), (0.013, 0.017), (0.0125, 0.0165), (0.013, 0.017), (0.014, 0.0185)]
    m.add_mesh(tube(pts, radii, segs=8, cap_start=True, cap_end=True, color=WOOD, frame_x=(1, 0, 0)))
    m.add_mesh(tube([(0, -0.13, 0.003), (0, -0.03, 0.0)], [(0.0158, 0.0205), (0.0145, 0.0185)], segs=8,
                    color=LEATHER, frame_x=(1, 0, 0)))
    # the head: an eye around the haft and a bearded blade towards -Z
    y0 = 0.435
    m.add_mesh(box(0.034, 0.058, 0.052, (0, y0, 0.002), STEEL_DARK))
    m.add_mesh(box(0.030, 0.050, 0.026, (0, y0, 0.038), STEEL_DARK))              # poll
    prof = [(-0.022, 0.030, y0 - 0.026, y0 + 0.026),
            (-0.060, 0.020, y0 - 0.034, y0 + 0.034),
            (-0.105, 0.010, y0 - 0.060, y0 + 0.058),
            (-0.142, 0.001, y0 - 0.090, y0 + 0.074)]
    for (z0, t0, a0, b0), (z1, t1, a1, b1) in zip(prof[:-1], prof[1:]):
        for s in (-1.0, 1.0):
            p = [(s * t0 * 0.5, a0, z0), (s * t0 * 0.5, b0, z0), (s * t1 * 0.5, b1, z1), (s * t1 * 0.5, a1, z1)]
            if s > 0:
                p = p[::-1]
            col = STEEL if z1 > -0.12 else (0.86, 0.88, 0.90, 1.0)
            m.add_mesh(quad(p[0], p[1], p[2], p[3], col))
        m.add_mesh(quad((-t0 * 0.5, b0, z0), (t0 * 0.5, b0, z0), (t1 * 0.5, b1, z1), (-t1 * 0.5, b1, z1), STEEL_DARK))
        m.add_mesh(quad((t0 * 0.5, a0, z0), (-t0 * 0.5, a0, z0), (-t1 * 0.5, a1, z1), (t1 * 0.5, a1, z1), STEEL_DARK))
    return m


def build_axe_shafting():
    """What the bound shaft adds to the axe (laid over build_axe). On an axe from a file it is fitted
    to that haft: as much thicker as the haft is, and its top just under the head's eye."""
    m = build_axe_shafting_code()
    tool = file_tool("axe")
    if tool is not None:
        k = tool.haft_radius / 0.0158                   # (the haft built here: 0.0125 .. 0.019, about 0.016)
        m.pos[:, 0] *= k
        m.pos[:, 2] *= k
        m.pos[:, 1] += tool.eye - 0.406                 # (the eye of the head built here begins at 0.406)
    return m


def build_axe_shafting_code():
    """A binding of hide cord wound tight round the haft below the head, with two strips of rawhide
    running up under it to the eye, and the whole grip wrapped in a spiral of leather."""
    m = Mesh()
    cord = (0.56, 0.44, 0.30, 1.0)
    cord_dark = (0.44, 0.33, 0.21, 1.0)
    strip = (0.66, 0.56, 0.40, 1.0)

    def haft(y):                                    # the half widths of the haft there (x, z)
        return float(np.interp(y, (-0.16, 0.0, 0.18, 0.36, 0.50), (0.0145, 0.013, 0.0125, 0.013, 0.014))), \
            float(np.interp(y, (-0.16, 0.0, 0.18, 0.36, 0.50), (0.019, 0.017, 0.0165, 0.017, 0.0185)))

    def loop(y0, y1, turns, lift, n=14):
        """A cord wound round the haft from y0 to y1 (lift: how far it stands off the wood)."""
        pts = []
        steps = max(2, int(turns * n))
        for i in range(steps + 1):
            t = i / steps
            a = t * turns * math.tau
            y = y0 + (y1 - y0) * t
            rx, rz = haft(y)
            pts.append((math.cos(a) * (rx + lift), y, math.sin(a) * (rz + lift)))
        return pts

    # rawhide strips (langets) up both flat sides of the haft into the eye of the head
    for sx in (-1.0, 1.0):
        rx, _rz = haft(0.36)
        m.add_mesh(box(0.003, 0.15, 0.016, (sx * (rx + 0.0012), 0.335, 0.0), strip))
    # the binding: tight turns of cord over the strips, from the head down a hand's breadth
    m.add_mesh(tube(loop(0.300, 0.404, 20, 0.0042), 0.0028, segs=4, color=cord))
    for y in (0.300, 0.404):                        # a darker turn at each end, where the cord is tied off
        m.add_mesh(tube(loop(y - 0.003, y + 0.003, 1.2, 0.0058), 0.0026, segs=4, color=cord_dark))
    # the grip: a spiral of leather strap over the whole lower haft, with its edges standing proud
    y0, y1 = -0.155, 0.10
    sleeve = []
    for i in range(9):
        y = y0 + (y1 - y0) * i / 8
        rx, rz = haft(y)
        sleeve.append(((0, y, 0.0), (rx + 0.0032, rz + 0.0032)))
    m.add_mesh(tube([q[0] for q in sleeve], [q[1] for q in sleeve], segs=10, cap_start=True,
                    color=(0.33, 0.22, 0.14, 1.0), frame_x=(1, 0, 0)))
    m.add_mesh(tube(loop(y0 + 0.004, y1 - 0.004, 9, 0.0046, 16), 0.0016, segs=4, color=(0.22, 0.14, 0.09, 1.0)))
    for y in (y0 + 0.004, y1 - 0.003):              # a turn of cord holds each end of the strap
        m.add_mesh(tube(loop(y - 0.003, y + 0.003, 2, 0.0052), 0.0022, segs=4, color=cord))
    return m


# the bow bends: grip, two limbs and the nocking point of the string are its joints
BOW_JOINTS = [("grip", None, (0.0, 0.0, 0.0)), ("upper", "grip", (0.0, 0.0, 0.10)),
              ("lower", "grip", (0.0, 0.0, -0.10)), ("nock", "grip", (0.0, -0.165, 0.0))]
BOW_SKEL = Skeleton(BOW_JOINTS)
BOW_TIP_Z = 0.74
BOW_BRACE = 0.165             # distance from the grip to the string at rest
BOW_DRAW_LENGTH = 0.50        # how far the string comes back at full draw
BOW_DRAW_BODY = 0.60          # ... in the hands of a body seen from outside: back to the archer's chin
BOW_LIMB_BEND = 15.0          # degrees each limb flexes at full draw
BOW_NOCK_Z = 0.084            # how high the arrow lies: on the rest above the grip; the string is nocked there


def _bow_limb_y(z):
    """Shape of the unstrung-looking D bow: the tips curve towards the archer."""
    t = abs(z) / BOW_TIP_Z
    return -BOW_BRACE * t ** 1.9


def build_bow():
    """The yew longbow: from its model file (made in Blender by tools/models/bow.py on the joints, the line and
    the weights of the bow built here) when it is there."""
    from .personfile import read
    m = read("models/bow.glb", {name: i for i, (name, _p, _q) in enumerate(BOW_JOINTS)})
    if m is not None:
        return m
    m = Mesh()
    n = 13
    zs = np.linspace(-BOW_TIP_Z, BOW_TIP_Z, n * 2 + 1)
    pts = [(0.0, _bow_limb_y(z), z) for z in zs]
    radii = []
    cols = []
    for z in zs:
        t = abs(z) / BOW_TIP_Z
        radii.append((0.0125 * (1.0 - 0.55 * t) + 0.002, 0.0155 * (1.0 - 0.6 * t) + 0.002))
        cols.append((0.46 - 0.05 * t, 0.31 - 0.04 * t, 0.16, 1.0))
    stave = tube(pts, radii, segs=7, cap_start=True, cap_end=True, ring_colors=cols, frame_x=(1, 0, 0))
    z = stave.pos[:, 2]
    w = np.clip((np.abs(z) - 0.06) / 0.10, 0.0, 1.0)
    stave.skin[:, 0] = np.where(z >= 0.0, 1, 2)
    stave.skin[:, 1] = 0
    stave.skin[:, 2] = w
    m.add_mesh(stave)
    grip = tube([(0, 0.0, -0.062), (0, 0.0, 0.062)], [(0.0165, 0.0195), (0.0165, 0.0195)], segs=8, color=LEATHER,
                frame_x=(1, 0, 0))
    grip.set_skin(0)
    m.add_mesh(grip)
    # the string: tip - nock - tip
    r = 0.0022
    sc = (0.86, 0.82, 0.70, 1.0)
    s = tube([(0, -BOW_BRACE, BOW_TIP_Z - 0.012), (0, -BOW_BRACE, 0.012), (0, -BOW_BRACE, -0.012),
              (0, -BOW_BRACE, -BOW_TIP_Z + 0.012)], [r, r, r, r], segs=4, color=sc)
    zz = s.pos[:, 2]
    s.skin[:, 0] = np.where(np.abs(zz) < 0.1, 3, np.where(zz > 0, 1, 2))
    s.skin[:, 1] = s.skin[:, 0]
    s.skin[:, 2] = 1.0
    m.add_mesh(s)
    wrap = tube([(0, -BOW_BRACE, -0.03), (0, -BOW_BRACE, 0.03)], [0.0034, 0.0034], segs=5,
                color=(0.50, 0.14, 0.10, 1.0))
    wrap.set_skin(3)
    m.add_mesh(wrap)
    return m


def _bow_file(name):
    """A part of the bow from its model file (tools/models/bow.py: on the bow's joints and weights), or None."""
    from .personfile import read
    return read("models/%s.glb" % name, {n: i for i, (n, _p, _q) in enumerate(BOW_JOINTS)})


def build_bow_backing():
    """A hide laid on the back of the bow's limbs (the side away from the archer), pale against the wood: from
    its model file when it is there."""
    m = _bow_file("bow_backing")
    if m is not None:
        return m
    n = 13
    zs = [z for z in np.linspace(-BOW_TIP_Z, BOW_TIP_Z, n * 2 + 1)]
    hide = (0.80, 0.71, 0.54, 1.0)
    m = Mesh()
    for sign in (1.0, -1.0):
        part = [z for z in zs if z * sign >= 0.075]
        part.sort()
        pts = [(0.0, _bow_limb_y(z) + 0.0045, z) for z in part]
        radii = []
        for z in part:
            t = abs(z) / BOW_TIP_Z
            radii.append(((0.0125 * (1.0 - 0.55 * t) + 0.002) * 1.06, (0.0155 * (1.0 - 0.6 * t) + 0.002) * 0.80))
        limb = tube(pts, radii, segs=7, cap_start=True, cap_end=True, color=hide, frame_x=(1, 0, 0))
        zz = limb.pos[:, 2]
        w = np.clip((np.abs(zz) - 0.06) / 0.10, 0.0, 1.0)
        limb.skin[:, 0] = np.where(zz >= 0.0, 1, 2)
        limb.skin[:, 1] = 0
        limb.skin[:, 2] = w
        m.add_mesh(limb)
        # the bindings that hold it at the ends
        for z in (0.10 * sign, (BOW_TIP_Z - 0.07) * sign):
            t = abs(z) / BOW_TIP_Z
            r = (0.0155 * (1.0 - 0.6 * t) + 0.002) * 1.12
            band = tube([(0.0, _bow_limb_y(z), z - 0.012), (0.0, _bow_limb_y(z), z + 0.012)], [(r, r), (r, r)], segs=7,
                        color=(0.36, 0.24, 0.14, 1.0), frame_x=(1, 0, 0))
            bz = band.pos[:, 2]
            band.skin[:, 0] = np.where(bz >= 0.0, 1, 2)
            band.skin[:, 1] = 0
            band.skin[:, 2] = np.clip((np.abs(bz) - 0.06) / 0.10, 0.0, 1.0)
            m.add_mesh(band)
    return m


def build_bow_cord():
    """A reinforced string: thicker and darker than the plain one, which it covers (from its model file when it
    is there)."""
    m = _bow_file("bow_cord")
    if m is not None:
        return m
    r = 0.0036
    sc = (0.55, 0.43, 0.27, 1.0)
    s = tube([(0, -BOW_BRACE, BOW_TIP_Z - 0.012), (0, -BOW_BRACE, 0.012), (0, -BOW_BRACE, -0.012),
              (0, -BOW_BRACE, -BOW_TIP_Z + 0.012)], [r, r, r, r], segs=5, color=sc)
    zz = s.pos[:, 2]
    s.skin[:, 0] = np.where(np.abs(zz) < 0.1, 3, np.where(zz > 0, 1, 2))
    s.skin[:, 1] = s.skin[:, 0]
    s.skin[:, 2] = 1.0
    return s


def bow_bones(draw, world, bones, length=BOW_DRAW_LENGTH):
    """Skinning matrices of the bow for a draw amount 0 .. 1 (length: how far the string comes back)."""
    d = max(0.0, min(1.0, draw))
    pose = [LVecBase3f(0, 0, 0), LVecBase3f(0, BOW_LIMB_BEND * d, 0), LVecBase3f(0, -BOW_LIMB_BEND * d, 0),
            LVecBase3f(0, 0, 0)]
    BOW_SKEL.solve(pose, world)
    # the nock slides straight back
    nock = LMatrix4f.translateMat(0.0, -BOW_BRACE - length * d, 0.0)
    world[3].assign(nock)
    BOW_SKEL.skin(world, bones)
    return bones


def bow_nock_y(draw, length=BOW_DRAW_LENGTH):
    return -BOW_BRACE - length * max(0.0, min(1.0, draw))


def _arrow_body():
    """Shaft, nock and fletching, without a head. Origin at the nock, flying towards +Y."""
    m = Mesh()
    L = ARROW_LENGTH
    m.add_mesh(tube([(0, 0.0, 0), (0, L - 0.045, 0)], [0.0042, 0.0042], segs=5, cap_start=True,
                    color=(0.80, 0.70, 0.50, 1.0)))
    m.add_mesh(tube([(0, 0.0, 0), (0, 0.018, 0)], [0.0052, 0.0052], segs=5, color=(0.25, 0.18, 0.12, 1.0)))
    for i in range(3):
        a = i * 120.0 + 90.0
        col = (0.72, 0.16, 0.12, 1.0) if i == 0 else (0.86, 0.85, 0.80, 1.0)
        f = Mesh()
        f.add([(0, 0.028, 0.004), (0, 0.118, 0.004), (0, 0.104, 0.026), (0, 0.036, 0.030)], (1, 0, 0),
              None, [(0, 1, 2), (0, 2, 3)], col)
        f.double_sided()
        f.transform(mat_rot_y(a))
        m.add_mesh(f)
    return m


def build_arrow():
    """Origin at the nock, flying towards +Y. From its model file (made in Blender by tools/models/arrows.py, in
    this frame) when it is there."""
    from .personfile import read_static
    m = read_static("models/arrow.glb")
    if m is not None:
        return m
    m = _arrow_body()
    L = ARROW_LENGTH
    m.add_mesh(tube([(0, L - 0.060, 0), (0, L - 0.045, 0), (0, L - 0.040, 0), (0, L, 0)],
                    [0.0048, 0.0052, 0.0105, 0.0006], segs=6, color=STEEL_DARK))
    return m


# ---------------------------------------------------------------------------- other items
def build_apple():
    m = lathe([(0.0, -0.036), (0.022, -0.038), (0.040, -0.022), (0.046, 0.0), (0.040, 0.024), (0.022, 0.036),
               (0.006, 0.030), (0.0, 0.026)], 10, (0.78, 0.16, 0.12, 1.0))
    z = m.pos[:, 0]
    m.col[:, 0] = np.where(z > 0.0, 0.80, 0.70)
    m.col[:, 1] = np.where(z > 0.0, 0.16, 0.42)
    m.col[:, 2] = np.where(z > 0.0, 0.12, 0.14)
    m.add_mesh(tube([(0, 0, 0.026), (0.004, 0, 0.05)], [0.003, 0.002], segs=4, color=WOOD_DARK))
    return m


def build_porcini():
    """Two penny buns: a fat brown cap on a thick, pale, bulging stem."""
    m = Mesh()
    for (dx, dy, k, lean) in ((0.0, 0.0, 1.0, 0.0), (0.06, 0.035, 0.68, 9.0)):
        b = lathe([(0.0, 0.0), (0.022, 0.0), (0.030, 0.022), (0.026, 0.050), (0.019, 0.068), (0.019, 0.068),
                   (0.050, 0.064), (0.050, 0.064), (0.054, 0.074), (0.046, 0.090), (0.026, 0.100), (0.0, 0.104)],
                  12, (0.88, 0.84, 0.72, 1.0))
        z = b.pos[:, 2]
        cap = z > 0.066
        b.col[cap, :3] = (0.46, 0.28, 0.14)
        b.col[(z > 0.062) & (z < 0.0665), :3] = (0.82, 0.80, 0.56)          # the pale yellow pores beneath
        b.transform(mat_chain(mat_translate(dx, dy, 0.0), mat_rot_x(lean), mat_scale(k)))
        m.add_mesh(b)
    return m


def build_chanterelle():
    """A small cluster of golden funnels."""
    m = Mesh()
    gold = (0.96, 0.66, 0.16, 1.0)
    for i, (dx, dy, k, lean) in enumerate(((0.0, 0.0, 1.0, 0.0), (0.035, 0.02, 0.8, 14.0), (-0.03, 0.028, 0.72, -12.0),
                                           (0.01, -0.035, 0.62, 10.0))):
        f = lathe([(0.0, 0.0), (0.008, 0.0), (0.009, 0.022), (0.016, 0.036), (0.030, 0.046), (0.032, 0.050),
                   (0.026, 0.050), (0.0, 0.042)], 9, gold)
        f.col[f.pos[:, 2] < 0.02, :3] = (0.92, 0.62, 0.20)
        f.col[(f.pos[:, 2] > 0.045), :3] = (0.98, 0.72, 0.20)
        f.transform(mat_chain(mat_translate(dx, dy, 0.0), mat_rot_z(70.0 * i), mat_rot_y(lean), mat_scale(k)))
        m.add_mesh(f)
    return m


def build_fly_amanita():
    """A fly amanita, red with white flecks, on a white stem with a ring and a bulb; a smaller one
    still round beside it."""
    m = Mesh()
    white = (0.95, 0.94, 0.90, 1.0)
    red = (0.82, 0.10, 0.06, 1.0)
    for (dx, dy, k, open_) in ((0.0, 0.0, 1.0, True), (0.055, 0.03, 0.62, False)):
        h = 0.14 if open_ else 0.08
        b = lathe([(0.0, 0.0), (0.020, 0.0), (0.022, 0.012), (0.014, 0.026), (0.011, h * 0.6), (0.010, h)],
                  10, white)
        b.add_mesh(lathe([(0.011, h * 0.70), (0.022, h * 0.64), (0.012, h * 0.72)], 10, white))      # the ring
        if open_:
            cap = lathe([(0.012, h - 0.004), (0.060, h - 0.002), (0.060, h - 0.002), (0.062, h + 0.006),
                         (0.050, h + 0.018), (0.028, h + 0.026), (0.0, h + 0.029)], 14, red)
            cap.col[cap.pos[:, 2] < h, :3] = white[:3]
            spots = [(math.cos(a) * r, math.sin(a) * r) for r, n in ((0.0, 1), (0.025, 6), (0.045, 9))
                     for a in np.arange(n) * math.tau / n + r * 40.0]
        else:
            cap = ellipsoid(0.034, 0.034, 0.030, 10, 6, red, (0.0, 0.0, h + 0.012))
            cap.pos[:, 2] = np.maximum(cap.pos[:, 2], h - 0.004)
            spots = [(math.cos(a) * r, math.sin(a) * r) for r, n in ((0.0, 1), (0.020, 6)) for a in np.arange(n) * math.tau / n]
        b.add_mesh(cap)
        for sx, sy in spots:                        # the white flecks, set on the curve of the cap
            rr = math.hypot(sx, sy)
            if open_:
                z = h + float(np.interp(rr, (0.0, 0.028, 0.050, 0.062), (0.029, 0.026, 0.018, 0.006))) + 0.001
            else:
                z = h + 0.012 + 0.030 * math.sqrt(max(0.0, 1.0 - (rr / 0.034) ** 2))
            b.add_mesh(ellipsoid(0.0048, 0.0048, 0.0028, 5, 3, white, (sx, sy, z)))
        b.transform(mat_chain(mat_translate(dx, dy, 0.0), mat_scale(k)))
        m.add_mesh(b)
    return m


def build_moonshine():
    """Blue moonshine: a low cushion of narrow grey-green leaves with three flowers like stars, five
    pointed petals each, deep blue at the heart and pale at the tips."""
    m = Mesh()
    deep = (0.16, 0.30, 0.86, 1.0)
    pale = (0.62, 0.80, 1.0, 1.0)
    for k in range(9):
        lf = _leaf(0.06, 0.010, (0.34, 0.44, 0.36, 1.0))
        lf.transform(mat_chain(mat_rot_z(40.0 * k), mat_rot_x(16.0 + 9.0 * (k % 3))))
        m.add_mesh(lf)
    for i, (h, turn) in enumerate(((0.075, 0.0), (0.06, 130.0), (0.05, 250.0))):
        s = _stem(h, (0.30, 0.42, 0.30, 1.0), 0.008)
        top = (0.004, 0.0, h)
        for p in range(5):                          # the star: five pointed petals
            pts = [(0.0, 0.0, 0.0), (0.0085, 0.010, 0.002), (0.0, 0.030, 0.004), (-0.0085, 0.010, 0.002)]
            pet = Mesh()
            pet.add(pts, (0, 0, 1), None, [(0, 1, 2), (0, 2, 3)], deep)
            pet.col[2, :3] = pale[:3]              # (the tip is pale)
            pet.col[1, :3] = pet.col[3, :3] = [(a + b) * 0.5 for a, b in zip(deep[:3], pale[:3])]
            pet.double_sided()
            pet.transform(mat_chain(mat_translate(*top), mat_rot_z(p * 72.0), mat_rot_x(12.0)))
            s.add_mesh(pet)
        s.add_mesh(ellipsoid(0.0045, 0.0045, 0.003, 6, 3, (0.92, 0.96, 1.0, 1.0), (top[0], 0.0, h + 0.002)))
        s.transform(mat_chain(mat_rot_z(turn), mat_translate(0.018 * (i > 0), 0.0, 0.0)))
        m.add_mesh(s)
    return m


def build_hemp():
    """A stalk of hemp: hand-shaped leaves of seven fingers in pairs up the stem, a green head of seed."""
    m = Mesh()
    green = (0.30, 0.48, 0.20, 1.0)
    h = 1.25
    m.add_mesh(tube([(0, 0, 0), (0.02, 0.0, h * 0.5), (0.0, 0.01, h)], [0.010, 0.008, 0.004], segs=5, color=green))

    def hand(size, col):
        f = Mesh()
        for j, (a, ln) in enumerate(((0, 1.0), (-28, 0.86), (28, 0.86), (-56, 0.66), (56, 0.66), (-84, 0.40),
                                     (84, 0.40))):
            lf = _leaf(size * ln, size * ln * 0.22, col)
            lf.transform(mat_rot_z(a))
            f.add_mesh(lf)
        return f

    for k in range(6):
        z = 0.20 + k * 0.17
        size = 0.22 - 0.02 * k
        for side in (0.0, 180.0):
            leaf = hand(size, (0.22 + 0.02 * (k % 2), 0.46 + 0.03 * (k % 3), 0.16, 1.0))
            leaf.transform(mat_chain(mat_translate(0.0, 0.0, z), mat_rot_z(side + 90.0 * k), mat_rot_x(18.0 + 6.0 * k)))
            m.add_mesh(leaf)
    for k in range(9):                              # the seed head
        a = k * 2.4
        z = h - 0.18 + 0.02 * k
        r = 0.035 * (1.0 - k / 10.0)
        m.add_mesh(ellipsoid(0.016, 0.016, 0.03, 5, 4, (0.38, 0.52, 0.22, 1.0), (math.cos(a) * r, math.sin(a) * r, z)))
    return m


def build_duckweed():
    """A floating mat of tiny round leaves, lying flat on the water (z = 0 is the water's face)."""
    m = Mesh()
    rng = np.random.default_rng(77)
    for k in range(150):
        r = 0.28 * math.sqrt(rng.random())
        a = rng.random() * math.tau
        x, y = math.cos(a) * r, math.sin(a) * r * 0.8
        g = rng.uniform(0.86, 1.12)
        m.add_mesh(disc(rng.uniform(0.010, 0.017), 6, 0.002 + 0.001 * (k % 2),
                        (0.26 * g, 0.46 * g, 0.12 * g, 1.0)).transformed(mat_translate(x, y, 0.0)))
    return m


def build_bread():
    m = ellipsoid(0.11, 0.062, 0.046, 12, 7, (0.60, 0.40, 0.20, 1.0))
    up = np.clip(m.nrm[:, 2], 0.0, 1.0)
    m.col[:, 0] = 0.66 - 0.16 * up
    m.col[:, 1] = 0.47 - 0.17 * up
    m.col[:, 2] = 0.25 - 0.10 * up
    for x in (-0.05, 0.0, 0.05):
        s = box(0.012, 0.085, 0.006, (x, 0, 0.044), (0.84, 0.70, 0.46, 1.0))
        s.transform(mat_chain(mat_translate(x, 0, 0), mat_rot_z(28.0), mat_translate(-x, 0, 0)))
        m.add_mesh(s)
    return m


def _leaf(length, width, color):
    m = Mesh()
    pts = [(0, 0, 0), (width * 0.5, length * 0.35, 0.004), (0, length, 0.0), (-width * 0.5, length * 0.35, 0.004)]
    m.add(pts, (0, 0, 1), None, [(0, 1, 2), (0, 2, 3)], color)
    m.double_sided()
    return m


def build_herb():
    m = Mesh()
    rng = np.random.default_rng(5)
    green = (0.30, 0.50, 0.20, 1.0)
    for i in range(4):
        a = i * 1.7 + 0.3
        lean = 0.05 + 0.03 * rng.random()
        h = 0.20 + 0.10 * rng.random()
        top = (math.cos(a) * lean, math.sin(a) * lean, h)
        m.add_mesh(tube([(0, 0, 0), (top[0] * 0.4, top[1] * 0.4, h * 0.55), top], [0.0045, 0.0035, 0.0025], segs=4,
                        color=green))
        for k in range(2):
            lf = _leaf(0.075, 0.03, (0.26, 0.46 + 0.08 * k, 0.18, 1.0))
            lf.transform(mat_chain(mat_translate(top[0] * 0.3, top[1] * 0.3, h * (0.3 + 0.25 * k)),
                                   mat_rot_z(math.degrees(a) + 80.0 + 170.0 * k), mat_rot_x(38.0)))
            m.add_mesh(lf)
        for p in range(5):
            pet = _leaf(0.03, 0.016, (0.97, 0.97, 0.93, 1.0))
            pet.transform(mat_chain(mat_translate(*top), mat_rot_z(p * 72.0), mat_rot_x(14.0)))
            m.add_mesh(pet)
        m.add_mesh(ellipsoid(0.007, 0.007, 0.005, 6, 4, (0.95, 0.76, 0.18, 1.0), (top[0], top[1], top[2] + 0.004)))
    return m


def build_mushroom():
    m = lathe([(0.0, 0.0), (0.016, 0.0), (0.013, 0.03), (0.011, 0.062), (0.011, 0.062), (0.05, 0.058),
               (0.05, 0.058), (0.046, 0.074), (0.03, 0.092), (0.0, 0.10)], 10, (0.90, 0.86, 0.76, 1.0))
    cap = m.pos[:, 2] > 0.06
    top = m.pos[:, 2] > 0.064
    m.col[cap, 0] = 0.52
    m.col[cap, 1] = 0.30
    m.col[cap, 2] = 0.16
    m.col[cap & ~top, :3] = (0.86, 0.80, 0.66)
    small = lathe([(0.0, 0.0), (0.009, 0.0), (0.007, 0.03), (0.007, 0.03), (0.026, 0.028), (0.026, 0.028),
                   (0.018, 0.044), (0.0, 0.05)], 8, (0.52, 0.30, 0.16, 1.0))
    st = small.pos[:, 2] < 0.031
    small.col[st, :3] = (0.90, 0.86, 0.76)
    small.transform(mat_chain(mat_translate(0.05, 0.02, 0.0), mat_rot_x(-12.0)))
    m.add_mesh(small)
    return m


def build_meat(roast=False):
    c = (0.42, 0.22, 0.12, 1.0) if roast else (0.74, 0.28, 0.26, 1.0)
    m = blob(0.085, 0.055, 0.04, seed=3, subdiv=1, rough=0.16, color=c)
    m.uv[:] = 0.0
    if not roast:
        fat = blob(0.05, 0.02, 0.012, seed=4, subdiv=1, rough=0.2, color=(0.92, 0.86, 0.78, 1.0))
        fat.uv[:] = 0.0
        fat.translate(0.015, -0.03, 0.03)
        m.add_mesh(fat)
    m.add_mesh(tube([(0.06, 0, 0), (0.135, 0, 0.004)], [0.012, 0.010], segs=6, color=(0.92, 0.90, 0.82, 1.0)))
    m.add_mesh(ellipsoid(0.018, 0.016, 0.016, 6, 4, (0.94, 0.92, 0.85, 1.0), (0.14, 0.0, 0.005)))
    return m


def build_potion():
    m = lathe([(0.0, 0.0), (0.036, 0.0), (0.042, 0.02), (0.042, 0.07), (0.030, 0.10), (0.013, 0.115),
               (0.013, 0.15), (0.017, 0.153), (0.017, 0.153), (0.0, 0.153)], 10, (0.20, 0.52, 0.30, 1.0))
    neck = m.pos[:, 2] > 0.11
    m.col[neck, :3] = (0.55, 0.70, 0.62)
    m.add_mesh(cylinder(0.012, 0.014, 0.022, 7, color=(0.62, 0.48, 0.30, 1.0), z0=0.15))
    return m


def build_moon_potion(color, neck):
    """A healing draught's bottle filled with something brewed with blue moonshine."""
    m = build_potion()
    body = m.pos[:, 2] <= 0.11
    m.col[body, :3] = color
    m.col[~body & (m.pos[:, 2] < 0.15), :3] = neck
    return m


def build_rope():
    """A coil of cord."""
    col = (0.63, 0.51, 0.34, 1.0)
    m = Mesh()
    for k in range(4):
        r = 0.060 + 0.004 * (k % 2)
        z = 0.008 + k * 0.011
        pts = [(math.cos(a) * r, math.sin(a) * r, z + 0.003 * math.sin(a * 3.0))
               for a in np.linspace(0.0, math.tau * 0.96, 15) + k * 0.7]
        m.add_mesh(tube(pts, [0.0065] * len(pts), segs=5, color=col))
    m.add_mesh(tube([(0.062, 0.0, 0.030), (0.085, 0.03, 0.012), (0.10, 0.07, 0.006)], [0.0065, 0.006, 0.005],
                    segs=5, cap_end=True, color=col))
    return m


def build_trap(fallen=False):
    """The Paiute deadfall: a flat stone that leans on an upright stick; a slanting stick lies over the
    upright one, and a cord runs from its end to the bait peg under the stone. fallen: the stone
    lies flat, the sticks beside it."""
    stone = (0.40, 0.39, 0.37, 1.0)
    cord = (0.63, 0.51, 0.34, 1.0)
    m = Mesh()
    slab = blob(0.27, 0.21, 0.034, seed=77, subdiv=2, rough=0.16, color=stone, uv_scale=1.0)
    if fallen:
        slab.transform(mat_translate(0.0, 0.0, 0.045))
        m.add_mesh(slab)
        m.add_mesh(tube([(0.31, -0.10, 0.012), (0.34, 0.13, 0.012)], [0.011, 0.010], segs=5, cap_start=True,
                        cap_end=True, color=WOOD))
        m.add_mesh(tube([(-0.06, 0.25, 0.012), (0.21, 0.28, 0.012)], [0.010, 0.009], segs=5, cap_start=True,
                        cap_end=True, color=WOOD))
        return m
    lean = 34.0
    rise = 0.21 * math.sin(math.radians(lean))
    slab.transform(mat_chain(mat_translate(0.0, 0.0, rise + 0.02), mat_rot_x(lean)))
    m.add_mesh(slab)
    edge_y = 0.21 * math.cos(math.radians(lean))
    top = (0.0, edge_y - 0.03, 2.0 * rise)
    m.add_mesh(tube([(0.0, edge_y + 0.01, 0.0), top], [0.012, 0.010], segs=5, cap_end=True, color=WOOD))     # the upright
    lever_end = (0.0, edge_y + 0.14, 2.0 * rise - 0.07)
    m.add_mesh(tube([(0.0, edge_y - 0.09, 2.0 * rise + 0.035), lever_end], [0.009, 0.008], segs=5, cap_start=True,
                    cap_end=True, color=WOOD))                                                              # the lever
    peg = (0.0, edge_y - 0.05, 0.045)
    m.add_mesh(tube([lever_end, (0.0, edge_y + 0.05, 0.05), peg], [0.0032, 0.0032, 0.0032], segs=4, color=cord))
    m.add_mesh(tube([peg, (0.0, -0.02, 0.05)], [0.0055, 0.0045], segs=4, cap_end=True, color=WOOD))        # the bait stick
    return m


def build_meat_bait():
    m = build_meat(False)
    m.transform(mat_scale(0.55, 0.55, 0.55))
    m.add_mesh(tube([(0.0, 0.0, 0.0), (0.0, 0.0, 0.075)], [0.0045, 0.003], segs=4, cap_end=True, color=WOOD))
    return m


def build_flute():
    """A shepherd's flute of elder wood: it lies along Y, the mouth end at the origin."""
    wood = (0.70, 0.56, 0.36, 1.0)
    m = tube([(0.0, 0.0, 0.0), (0.0, 0.33, 0.0)], [0.011, 0.0125], segs=8, cap_start=True, cap_end=True, color=wood)
    for k in range(6):
        m.add_mesh(ellipsoid(0.0045, 0.0045, 0.002, 6, 3, (0.12, 0.09, 0.06, 1.0), (0.0, 0.10 + k * 0.034, 0.0115)))
    m.add_mesh(tube([(0.0, 0.035, 0.0), (0.0, 0.045, 0.0)], [0.0128, 0.0128], segs=8, color=(0.42, 0.30, 0.18, 1.0)))
    return m


def build_pelt(big=False, kind=None):
    rng = np.random.default_rng({"bear": 9, "wolf": 10, "fox": 11, "warg": 13, "lion": 14}.get(kind, 7 if big else 8))
    n = 20
    pts = []
    for i in range(n):
        a = i / n * math.tau
        r = 1.0 + 0.32 * math.cos(4.0 * (a - math.pi / 4)) + 0.10 * rng.random()
        pts.append((math.cos(a) * r * 0.62, math.sin(a) * r, 0.0))
    s = 0.34 if big else 0.14
    c0 = (0.60, 0.42, 0.26, 1.0) if big else (0.56, 0.54, 0.52, 1.0)
    c1 = (0.80, 0.72, 0.58, 1.0) if big else (0.84, 0.82, 0.80, 1.0)
    if kind == "bear":
        s, c0, c1 = 0.46, (0.22, 0.15, 0.10, 1.0), (0.36, 0.26, 0.17, 1.0)
    elif kind == "goat":
        s, c0, c1 = 0.28, (0.80, 0.78, 0.72, 1.0), (0.94, 0.93, 0.89, 1.0)
    elif kind == "wolf":
        s, c0, c1 = 0.26, (0.40, 0.40, 0.41, 1.0), (0.72, 0.71, 0.68, 1.0)
    elif kind == "warg":
        s, c0, c1 = 0.36, (0.13, 0.12, 0.12, 1.0), (0.30, 0.28, 0.26, 1.0)
    elif kind == "lion":
        s, c0, c1 = 0.30, (0.62, 0.46, 0.28, 1.0), (0.84, 0.74, 0.58, 1.0)
    elif kind == "fox":
        s, c0, c1 = 0.19, (0.74, 0.36, 0.13, 1.0), (0.92, 0.66, 0.40, 1.0)
    elif kind == "squirrel":
        s, c0, c1 = 0.10, (0.58, 0.28, 0.12, 1.0), (0.76, 0.44, 0.22, 1.0)
    m = Mesh()
    pos = [(0.0, 0.0, 0.012)] + pts
    col = [c0] + [c1] * n
    tri = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    m.add(pos, (0, 0, 1), None, tri, col)
    m.double_sided()
    m.transform(mat_scale(s, s, s))
    return m


def build_leather():
    """A piece of tanned leather folded once: smooth, even brown, no fur."""
    rng = np.random.default_rng(12)
    m = Mesh()
    for layer, (w, h, z, shade) in enumerate(((1.0, 0.70, 0.0, 1.0), (0.62, 0.66, 0.010, 1.12))):
        n = 16
        pts = []
        for i in range(n):
            a = i / n * math.tau
            # a squarish outline with a slightly wavy cut edge
            c, sn = math.cos(a), math.sin(a)
            k = 1.0 / max(abs(c), abs(sn)) ** 0.8
            r = k * (1.0 + 0.05 * rng.random())
            pts.append((c * r * w * 0.5 + (0.19 if layer else 0.0), sn * r * h * 0.5, z))
        c0 = tuple(min(1.0, v * shade) for v in (0.50, 0.31, 0.17)) + (1.0,)
        c1 = tuple(min(1.0, v * shade) for v in (0.44, 0.27, 0.14)) + (1.0,)
        cx = sum(p[0] for p in pts) / n
        m.add([(cx, 0.0, z + 0.002)] + pts, (0, 0, 1), None,
              [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)], [c0] + [c1] * n)
    m.double_sided()
    m.transform(mat_scale(0.26, 0.26, 0.26))
    return m


def build_antlers():
    m = Mesh()
    bone = (0.84, 0.78, 0.64, 1.0)
    for s in (-1.0, 1.0):
        beam = [(s * 0.03, 0, 0), (s * 0.09, -0.02, 0.10), (s * 0.15, 0.0, 0.22), (s * 0.16, 0.05, 0.33)]
        m.add_mesh(tube(beam, [0.016, 0.013, 0.010, 0.004], segs=5, color=bone))
        for (bx, by, bz), d in (((s * 0.09, -0.02, 0.10), (s * 0.02, 0.10, 0.06)),
                                ((s * 0.15, 0.0, 0.22), (s * 0.05, 0.09, 0.07)),
                                ((s * 0.12, -0.01, 0.16), (s * 0.07, -0.03, 0.08))):
            m.add_mesh(tube([(bx, by, bz), (bx + d[0], by + d[1], bz + d[2])], [0.009, 0.003], segs=4, color=bone))
    m.add_mesh(ellipsoid(0.05, 0.03, 0.02, 7, 4, (0.52, 0.40, 0.28, 1.0), (0, 0, -0.005)))
    return m


def build_coins():
    m = Mesh()
    silver = (0.80, 0.80, 0.76, 1.0)
    for x, y, z, rx in ((0, 0, 0, 0), (0.03, 0.012, 0.006, 8), (-0.022, 0.026, 0.004, -6), (0.006, -0.03, 0.010, 14)):
        c = lathe([(0.0, 0.0), (0.019, 0.0), (0.019, 0.0), (0.019, 0.004), (0.019, 0.004), (0.0, 0.004)], 10, silver)
        c.transform(mat_chain(mat_translate(x, y, z), mat_rot_x(rx)))
        m.add_mesh(c)
    return m


def build_pouch():
    m = lathe([(0.0, 0.0), (0.05, 0.004), (0.065, 0.035), (0.058, 0.075), (0.026, 0.098), (0.022, 0.105),
               (0.034, 0.125), (0.0, 0.118)], 10, (0.42, 0.28, 0.16, 1.0))
    tie = lathe([(0.027, 0.097), (0.031, 0.102), (0.027, 0.107)], 8, (0.75, 0.66, 0.42, 1.0))
    m.add_mesh(tie)
    return m


def build_amulet():
    m = lathe([(0.0, 0.0), (0.030, 0.0), (0.030, 0.0), (0.032, 0.003), (0.030, 0.006), (0.030, 0.006), (0.0, 0.006)],
              12, (0.80, 0.80, 0.76, 1.0))
    m.add_mesh(ellipsoid(0.012, 0.012, 0.007, 8, 4, (0.12, 0.62, 0.30, 1.0), (0, 0, 0.007)))
    ring = lathe([(0.008, -0.002), (0.011, 0.0), (0.008, 0.002)], 8, (0.72, 0.72, 0.68, 1.0))
    ring.transform(mat_chain(mat_translate(0, 0.036, 0.003), mat_rot_y(90.0)))
    m.add_mesh(ring)
    chain = tube([(0, 0.04, 0.003), (-0.03, 0.09, 0.003), (-0.02, 0.14, 0.003), (0.03, 0.15, 0.003),
                  (0.045, 0.10, 0.003), (0.012, 0.05, 0.003)], [0.0022] * 6, segs=4, color=(0.70, 0.70, 0.66, 1.0))
    m.add_mesh(chain)
    return m


def build_blunt_arrow():
    """An arrow with a blunt knob of antler for a head. Origin at the nock, flying towards +Y. From its model file
    (tools/models/arrows.py) when it is there."""
    from .personfile import read_static
    m = read_static("models/arrow_blunt.glb")
    if m is not None:
        return m
    m = _arrow_body()                                 # (the same shaft as an arrow, without the iron head)
    L = ARROW_LENGTH
    antler = (0.86, 0.80, 0.66, 1.0)
    m.add_mesh(tube([(0, L - 0.070, 0), (0, L - 0.052, 0), (0, L - 0.020, 0), (0, L - 0.004, 0)],
                    [0.0050, 0.0110, 0.0125, 0.0085], segs=8, cap_end=True, color=antler))
    m.add_mesh(tube([(0, L - 0.074, 0), (0, L - 0.060, 0)], [0.0052, 0.0060], segs=6, color=(0.30, 0.20, 0.13, 1.0)))
    return m


def build_fur_hat():
    """A round hat of red fox fur with flaps over the ears and a pale trim."""
    red = (0.76, 0.38, 0.15, 1.0)
    m = Mesh()
    dome = ellipsoid(0.105, 0.115, 0.085, 12, 8, red, (0.0, 0.0, 0.0))
    keep = dome.pos[:, 2] >= -0.004
    dome.pos[~keep, 2] = -0.004
    m.add_mesh(dome)
    m.add_mesh(tube([(0, 0, -0.015), (0, 0, 0.022)], [(0.118, 0.128), (0.116, 0.126)], segs=14, color=(0.90, 0.86, 0.78, 1.0)))
    for s in (-1.0, 1.0):
        flap = ellipsoid(0.020, 0.052, 0.062, 7, 5, red, (s * 0.100, -0.005, -0.040))
        m.add_mesh(flap)
    m.add_mesh(tube([(0.0, -0.10, 0.0), (0.02, -0.17, -0.03), (0.03, -0.22, -0.08)], [0.024, 0.030, 0.012], segs=7,
                    cap_end=True, ring_colors=[red, red, (0.95, 0.93, 0.88, 1.0)]))        # the brush hangs at the back
    m.translate(0.0, 0.0, 0.05)
    return m


def build_arrow_bundle(count=3):
    m = Mesh()
    a = build_arrow()
    for i in range(min(count, 5)):
        b = a.copy()
        b.transform(mat_chain(mat_translate((i - (min(count, 5) - 1) / 2.0) * 0.016, 0.0, 0.004 * (i % 2)),
                              mat_rot_z((i - 1) * 2.5), mat_rot_y(i * 40.0)))
        m.add_mesh(b)
    return m


def _build_stick(burnt):
    """The flare (a torch): a stick with a head of rag along +Y, held at the origin. Burnt, the head is a
    stump. From its model file (made in Blender by tools/models/torch.py) when it is there."""
    from .personfile import read_static
    m = read_static("models/torch_burnt.glb" if burnt else "models/torch.glb")
    if m is not None:
        return m
    m = Mesh()
    m.add_mesh(tube([(0, -0.10, 0), (0, 0.10, 0), (0, 0.34, 0)], [0.013, 0.012, 0.011], segs=7, cap_start=True,
                    color=WOOD_DARK if burnt else WOOD, frame_x=(1, 0, 0)))
    if burnt:
        m.add_mesh(ellipsoid(0.017, 0.035, 0.017, 7, 5, (0.06, 0.055, 0.05, 1.0), (0, 0.36, 0)))
    else:
        m.add_mesh(ellipsoid(0.027, 0.058, 0.027, 8, 6, (0.24, 0.20, 0.14, 1.0), (0, 0.385, 0)))
        for y in (0.35, 0.385, 0.42):
            m.add_mesh(tube([(0, y - 0.004, 0), (0, y + 0.004, 0)], [0.028, 0.028], segs=8,
                            color=(0.13, 0.10, 0.07, 1.0), frame_x=(1, 0, 0)))
    return m


def build_steel():
    from .personfile import read_static
    f = read_static("models/steel.glb")          # (made in Blender: tools/models/)
    if f is not None:
        return f
    m = Mesh()
    pts = [(0.032 * math.cos(a), 0.0, 0.032 * math.sin(a)) for a in np.linspace(-2.3, 2.3, 10)]
    m.add_mesh(tube(pts, [0.0055] * len(pts), segs=6, cap_start=True, cap_end=True, color=STEEL_DARK))
    return m


def build_flint():
    from .personfile import read_static
    f = read_static("models/flint.glb")          # (made in Blender: tools/models/)
    if f is not None:
        return f
    return ellipsoid(0.024, 0.012, 0.017, 7, 5, (0.27, 0.25, 0.27, 1.0), (0.0, 0.0, 0.0))


def build_firestriker():
    m = build_steel()
    f = build_flint()
    f.translate(0.062, 0.0, -0.012)
    m.add_mesh(f)
    return m


def build_bottle():
    """A leather bottle with a wooden stopper and a strap."""
    m = Mesh()
    hide = (0.40, 0.26, 0.15, 1.0)
    m.add_mesh(lathe([(0.0, 0.0), (0.045, 0.006), (0.064, 0.05), (0.066, 0.10), (0.052, 0.145), (0.026, 0.175),
                      (0.020, 0.20), (0.024, 0.215), (0.0, 0.215)], segs=12, color=hide))
    m.add_mesh(ellipsoid(0.016, 0.016, 0.018, 7, 5, WOOD, (0, 0, 0.226)))
    m.add_mesh(tube([(0, 0, 0.19 - 0.004), (0, 0, 0.19 + 0.004)], [0.027, 0.027], segs=10, color=LEATHER))
    strap = [(0.03 * math.cos(a) + 0.045, 0.0, 0.19 + 0.085 * math.sin(a)) for a in np.linspace(-1.2, 1.2, 7)]
    m.add_mesh(tube(strap, [0.005] * len(strap), segs=5, color=LEATHER))
    return m


def build_armor():
    """A leather jerkin, standing as if worn."""
    m = Mesh()
    hide = (0.36, 0.24, 0.15, 1.0)
    m.add_mesh(lathe([(0.15, 0.0), (0.17, 0.02), (0.165, 0.16), (0.185, 0.30), (0.20, 0.40), (0.12, 0.47),
                      (0.075, 0.48)], segs=12, color=hide))
    for z in (0.10, 0.22):
        m.add_mesh(tube([(0, 0, z - 0.012), (0, 0, z + 0.012)], [0.172, 0.176], segs=12, color=LEATHER))
    for s in (-1.0, 1.0):
        m.add_mesh(ellipsoid(0.075, 0.085, 0.045, 8, 5, (0.30, 0.20, 0.12, 1.0), (s * 0.185, 0.0, 0.415)))
    for z in (0.14, 0.24, 0.34):
        m.add_mesh(ellipsoid(0.012, 0.012, 0.012, 6, 4, (0.66, 0.56, 0.28, 1.0), (0.0, 0.178, z)))
    m.transform(mat_scale(1.0, 0.72, 1.0))
    return m


def build_blanket():
    """A rolled blanket, tied with two straps."""
    from .personfile import read_static
    f = read_static("models/bedroll.glb")       # (made in Blender: tools/models/tents.py)
    if f is not None:
        return f.set_alpha(1.0)
    m = Mesh()
    m.add_mesh(tube([(-0.22, 0, 0.09), (0.22, 0, 0.09)], [0.09, 0.09], segs=12, cap_start=True, cap_end=True,
                    color=(0.55, 0.30, 0.22, 1.0)))
    m.add_mesh(tube([(-0.222, 0, 0.09), (0.222, 0, 0.09)], [0.05, 0.05], segs=10, cap_start=True, cap_end=True,
                    color=(0.72, 0.62, 0.48, 1.0)))
    for x in (-0.12, 0.12):
        m.add_mesh(tube([(x - 0.012, 0, 0.09), (x + 0.012, 0, 0.09)], [0.094, 0.094], segs=12, color=LEATHER))
    return m


def _stem(height, color=(0.30, 0.48, 0.20, 1.0), lean=0.02):
    return tube([(0, 0, 0), (lean, 0, height * 0.55), (lean * 0.5, 0, height)], [0.0045, 0.0035, 0.0028], segs=4,
                color=color)


def build_yarrow():
    m = Mesh()
    rng = np.random.default_rng(31)
    for i in range(3):
        a = i * 2.1
        h = 0.34 + 0.08 * rng.random()
        s = _stem(h, lean=0.04)
        # a flat head of many small white flowers
        for k in range(7):
            b = k * 0.9
            r = 0.035 * (k > 0)
            s.add_mesh(ellipsoid(0.018, 0.018, 0.008, 6, 3, (0.95, 0.94, 0.88, 1.0),
                                 (0.02 + math.cos(b) * r, math.sin(b) * r, h + 0.004)))
        for k in range(3):
            lf = _leaf(0.07, 0.016, (0.33, 0.50, 0.26, 1.0))
            lf.transform(mat_chain(mat_translate(0.01, 0, h * (0.2 + 0.2 * k)), mat_rot_z(140.0 * k), mat_rot_x(50.0)))
            s.add_mesh(lf)
        s.transform(mat_chain(mat_rot_z(math.degrees(a)), mat_translate(0.03, 0.0, 0.0)))
        m.add_mesh(s)
    return m


def build_dandelion():
    """A rosette of leaves with three yellow flowers."""
    m = Mesh()
    for i, h in enumerate((0.22, 0.17, 0.25)):
        s = _stem(h, (0.42, 0.56, 0.30, 1.0), 0.015)
        top = (0.008, 0.0, h)
        s.add_mesh(ellipsoid(0.010, 0.010, 0.010, 6, 4, (0.36, 0.50, 0.24, 1.0), (top[0], 0, h - 0.004)))
        for k in range(16):                     # many narrow rays, a little cupped
            pet = _leaf(0.034, 0.011, (0.98, 0.80, 0.10, 1.0) if k % 2 else (1.0, 0.86, 0.16, 1.0))
            pet.transform(mat_chain(mat_translate(*top), mat_rot_z(k * 360.0 / 16), mat_rot_x(22.0)))
            s.add_mesh(pet)
        s.add_mesh(ellipsoid(0.011, 0.011, 0.006, 7, 3, (0.96, 0.70, 0.06, 1.0), (top[0], 0, h + 0.004)))
        s.transform(mat_chain(mat_rot_z(130.0 * i), mat_translate(0.035, 0.0, 0.0)))
        m.add_mesh(s)
    for k in range(7):
        lf = _leaf(0.14, 0.034, (0.27 + 0.03 * (k % 2), 0.50, 0.20, 1.0))         # (the rosette lies low)
        lf.transform(mat_chain(mat_rot_z(51.0 * k + 10.0), mat_rot_x(20.0 + 6.0 * (k % 3))))
        m.add_mesh(lf)
    return m


def build_thistle():
    m = Mesh()
    green = (0.34, 0.46, 0.30, 1.0)
    m.add_mesh(tube([(0, 0, 0), (0.01, 0, 0.25), (0.0, 0, 0.46)], [0.008, 0.007, 0.006], segs=5, color=green))
    m.add_mesh(ellipsoid(0.028, 0.028, 0.034, 8, 5, (0.36, 0.44, 0.28, 1.0), (0, 0, 0.475)))
    for k in range(10):
        a = k / 10 * math.tau
        m.add_mesh(tube([(math.cos(a) * 0.012, math.sin(a) * 0.012, 0.50),
                         (math.cos(a) * 0.035, math.sin(a) * 0.035, 0.555)], [0.005, 0.001], segs=3,
                        color=(0.62, 0.30, 0.66, 1.0)))
    m.add_mesh(ellipsoid(0.020, 0.020, 0.022, 6, 4, (0.66, 0.34, 0.70, 1.0), (0, 0, 0.525)))
    for k in range(6):
        lf = _leaf(0.12, 0.026, green)
        lf.transform(mat_chain(mat_translate(0, 0, 0.05 + 0.06 * k), mat_rot_z(137.0 * k), mat_rot_x(58.0)))
        m.add_mesh(lf)
    return m


def build_wild_garlic():
    m = Mesh()
    for k in range(5):
        lf = _leaf(0.20, 0.055, (0.22, 0.52 + 0.03 * (k % 2), 0.18, 1.0))
        lf.transform(mat_chain(mat_rot_z(72.0 * k + 8.0), mat_rot_x(24.0 + 9.0 * (k % 3))))
        m.add_mesh(lf)
    s = _stem(0.22, (0.36, 0.56, 0.26, 1.0), 0.01)
    for k in range(6):
        a = k / 6 * math.tau
        s.add_mesh(ellipsoid(0.012, 0.012, 0.007, 5, 3, (0.97, 0.97, 0.94, 1.0),
                             (math.cos(a) * 0.022, math.sin(a) * 0.022, 0.225)))
    m.add_mesh(s)
    return m


def build_berries():
    m = Mesh()
    rng = np.random.default_rng(12)
    for k in range(9):
        p = rng.normal(0.0, 0.016, 3)
        m.add_mesh(ellipsoid(0.011, 0.011, 0.011, 6, 4, (0.74, 0.10, 0.14, 1.0), (p[0], p[1], 0.014 + abs(p[2]))))
    lf = _leaf(0.05, 0.022, (0.24, 0.46, 0.18, 1.0))
    lf.transform(mat_chain(mat_translate(0.0, 0.0, 0.03), mat_rot_x(80.0)))
    m.add_mesh(lf)
    return m


def build_wood():
    """A few dry branches."""
    m = Mesh()
    bark = (0.36, 0.27, 0.18, 1.0)
    cut = (0.74, 0.62, 0.42, 1.0)
    for y, z, ln, r, turn in ((-0.035, 0.030, 0.46, 0.028, 4.0), (0.035, 0.027, 0.40, 0.025, -6.0),
                              (0.0, 0.074, 0.36, 0.022, 9.0)):
        st = tube([(-ln * 0.5, 0, 0), (0.0, 0.006, 0.004), (ln * 0.5, 0, 0)], [r, r * 0.95, r * 0.85], segs=6,
                  color=bark)
        st.add_mesh(tube([(-ln * 0.5 - 0.001, 0, 0), (-ln * 0.5, 0, 0)], [r * 0.01, r], segs=6, color=cut))
        st.add_mesh(tube([(ln * 0.5, 0, 0), (ln * 0.5 + 0.001, 0, 0)], [r * 0.85, r * 0.01], segs=6, color=cut))
        st.add_mesh(tube([(ln * 0.12, 0, 0), (ln * 0.22, 0.05, 0.03)], [r * 0.4, r * 0.2], segs=4, color=bark))
        st.transform(mat_chain(mat_translate(0.0, y, z), mat_rot_z(turn)))
        m.add_mesh(st)
    return m


def build_pot(spoon=True):
    """An iron pot with a bail, and a wooden spoon in it."""
    from .personfile import read_static
    f = read_static("models/pot.glb" if spoon else "models/pot_plain.glb")     # (made in Blender: tools/models/pot.py)
    if f is not None:
        return f
    iron = (0.17, 0.17, 0.19, 1.0)
    m = lathe([(0.0, 0.0), (0.075, 0.004), (0.110, 0.045), (0.118, 0.095), (0.104, 0.140), (0.108, 0.150),
               (0.108, 0.150), (0.094, 0.150), (0.094, 0.150), (0.098, 0.090), (0.085, 0.050), (0.0, 0.040)],
              segs=12, color=iron)
    bail = [(0.104 * math.cos(a), 0.0, 0.142 + 0.105 * math.sin(a)) for a in np.linspace(0.0, math.pi, 9)]
    m.add_mesh(tube(bail, [0.005] * len(bail), segs=5, color=(0.24, 0.24, 0.26, 1.0)))
    if spoon:
        sp = tube([(0.0, 0.0, 0.0), (0.0, 0.0, 0.20)], [0.006, 0.007], segs=5, cap_end=True, color=WOOD)
        sp.add_mesh(ellipsoid(0.020, 0.008, 0.028, 6, 4, WOOD, (0.0, 0.0, -0.02)))
        sp.transform(mat_chain(mat_translate(0.035, 0.03, 0.07), mat_rot_y(24.0), mat_rot_x(-14.0)))
        m.add_mesh(sp)
    return m


def build_potato():
    m = Mesh()
    skin = (0.64, 0.52, 0.34, 1.0)
    for x, y, s, turn in ((0.0, 0.0, 1.0, 20.0), (0.062, 0.03, 0.8, -40.0), (0.02, -0.055, 0.7, 70.0)):
        p = blob(0.046 * s, 0.032 * s, 0.028 * s, seed=21 + int(s * 10), subdiv=1, rough=0.12, color=skin)
        p.uv[:] = 0.0
        p.transform(mat_chain(mat_translate(x, y, 0.026 * s), mat_rot_z(turn)))
        m.add_mesh(p)
    return m


def build_oat():
    """A small linen bag, open at the top."""
    m = lathe([(0.0, 0.0), (0.045, 0.004), (0.058, 0.030), (0.054, 0.070), (0.040, 0.095), (0.046, 0.108),
               (0.046, 0.108), (0.036, 0.104), (0.0, 0.098)], 10, (0.78, 0.71, 0.54, 1.0))
    rng = np.random.default_rng(14)
    for _ in range(9):
        a = rng.random() * math.tau
        r = rng.random() * 0.028
        m.add_mesh(ellipsoid(0.006, 0.009, 0.004, 5, 3, (0.90, 0.82, 0.56, 1.0),
                             (math.cos(a) * r, math.sin(a) * r, 0.101)))
    return m


def build_cloth():
    m = Mesh()
    for k, (dx, turn) in enumerate(((0.0, 0.0), (0.006, 5.0), (-0.004, -4.0))):
        b = box(0.15, 0.10, 0.012, (dx, 0.0, 0.007 + 0.013 * k), (0.88 - 0.03 * k, 0.85 - 0.03 * k, 0.76 - 0.03 * k, 1.0))
        b.transform(mat_rot_z(turn))
        m.add_mesh(b)
    return m


def _bowl(inside):
    m = lathe([(0.0, 0.0), (0.045, 0.004), (0.085, 0.040), (0.095, 0.062), (0.095, 0.062), (0.086, 0.062),
               (0.086, 0.062), (0.074, 0.046), (0.0, 0.040)], 12, (0.46, 0.31, 0.18, 1.0))
    top = lathe([(0.0, 0.052), (0.080, 0.050)], 12, inside)
    m.add_mesh(top)
    return m


def build_stew():
    m = _bowl((0.44, 0.27, 0.13, 1.0))
    rng = np.random.default_rng(15)
    for k in range(9):
        a = rng.random() * math.tau
        r = rng.random() * 0.058
        col = ((0.36, 0.20, 0.12, 1.0), (0.80, 0.70, 0.42, 1.0), (0.30, 0.50, 0.20, 1.0))[k % 3]
        m.add_mesh(ellipsoid(0.014, 0.012, 0.009, 5, 3, col, (math.cos(a) * r, math.sin(a) * r, 0.056)))
    return m


def build_porridge():
    m = _bowl((0.88, 0.82, 0.66, 1.0))
    for a in (0.3, 2.2, 4.1, 5.4):
        m.add_mesh(ellipsoid(0.010, 0.010, 0.009, 5, 4, (0.74, 0.10, 0.14, 1.0),
                             (math.cos(a) * 0.035, math.sin(a) * 0.035, 0.058)))
    return m


def build_bandage():
    linen = (0.90, 0.87, 0.78, 1.0)
    m = tube([(-0.036, 0, 0.032), (0.036, 0, 0.032)], [0.032, 0.032], segs=10, cap_start=True, cap_end=True,
             color=linen)
    m.add_mesh(box(0.07, 0.06, 0.004, (0.0, 0.055, 0.004), linen))
    for x, y in ((-0.015, 0.05), (0.02, 0.07), (0.0, 0.035)):
        m.add_mesh(ellipsoid(0.008, 0.008, 0.002, 5, 3, (0.42, 0.56, 0.30, 1.0), (x, y, 0.0075)))
    return m


def build_antidote():
    m = lathe([(0.0, 0.0), (0.024, 0.0), (0.028, 0.012), (0.028, 0.052), (0.018, 0.074), (0.010, 0.084),
               (0.010, 0.104), (0.013, 0.106), (0.013, 0.106), (0.0, 0.106)], 10, (0.40, 0.30, 0.62, 1.0))
    neck = m.pos[:, 2] > 0.08
    m.col[neck, :3] = (0.66, 0.62, 0.78)
    m.add_mesh(cylinder(0.009, 0.011, 0.018, 7, color=(0.62, 0.48, 0.30, 1.0), z0=0.104))
    return m


def build_rod():
    """A hazel rod along +Y, held at the origin, its tip at (0, ROD_LENGTH, 0): made in Blender
    (tools/models/rod.py), or the plain stand-in below if the file is missing."""
    return _from_file("rod", _plain_rod)


def _plain_rod():
    m = Mesh()
    L = ROD_LENGTH
    m.add_mesh(tube([(0, -0.14, 0), (0, 0.10, 0), (0, L * 0.5, 0.004), (0, L, 0.0)], [0.012, 0.011, 0.007, 0.003],
                    segs=6, cap_start=True, cap_end=True, color=(0.42, 0.31, 0.19, 1.0), frame_x=(1, 0, 0)))
    m.add_mesh(tube([(0, -0.13, 0), (0, 0.06, 0)], [0.0155, 0.0145], segs=8, color=(0.62, 0.50, 0.34, 1.0),
                    frame_x=(1, 0, 0)))
    for y in (0.5, 0.95, 1.35, L - 0.01):
        m.add_mesh(tube([(0, y - 0.006, 0), (0, y + 0.006, 0)], [0.009 * (1.0 - 0.6 * y / L) + 0.002] * 2, segs=6,
                        color=(0.70, 0.66, 0.56, 1.0), frame_x=(1, 0, 0)))
    return m


def build_worm():
    """A little heap of damp earth with worms in it."""
    m = blob(0.085, 0.075, 0.032, seed=33, subdiv=1, rough=0.25, color=(0.19, 0.14, 0.10, 1.0))
    m.uv[:] = 0.0
    m.translate(0.0, 0.0, 0.012)
    pink = (0.82, 0.50, 0.47, 1.0)
    for (x, y, turn) in ((-0.02, 0.01, 20.0), (0.03, -0.015, 110.0)):
        w = tube([(-0.035, 0.0, 0.044), (-0.012, 0.012, 0.050), (0.012, -0.010, 0.049), (0.036, 0.004, 0.043)],
                 [0.0045, 0.0055, 0.0055, 0.004], segs=5, cap_start=True, cap_end=True, color=pink)
        w.transform(mat_chain(mat_translate(x, y, 0.0), mat_rot_z(turn)))
        m.add_mesh(w)
    return m


def build_crumbs():
    m = Mesh()
    rng = np.random.default_rng(17)
    for _ in range(12):
        p = rng.normal(0.0, 0.022, 2)
        s = rng.uniform(0.006, 0.012)
        m.add_mesh(ellipsoid(s, s * 0.9, s * 0.7, 5, 3, (0.80 - 0.2 * rng.random(), 0.64, 0.40, 1.0), (p[0], p[1], s * 0.6)))
    return m


def build_fish(roast=False, skinned=False):
    """A lake trout along +Y, its nose at the front. With skinned=True the body bends at two joints."""
    back = (0.45, 0.30, 0.16, 1.0) if roast else (0.30, 0.38, 0.36, 1.0)
    belly = (0.62, 0.44, 0.24, 1.0) if roast else (0.80, 0.82, 0.78, 1.0)
    pts = [(0, 0.150, 0.0), (0, 0.128, 0.0), (0, 0.075, 0.002), (0, 0.0, 0.003), (0, -0.075, 0.0), (0, -0.125, 0.0)]
    radii = [(0.004, 0.006), (0.013, 0.020), (0.021, 0.036), (0.022, 0.040), (0.013, 0.026), (0.005, 0.010)]
    m = tube(pts, radii, segs=8, cap_start=True, cap_end=True, color=back, frame_x=(1, 0, 0))
    low = m.nrm[:, 2] < -0.15
    m.col[low, :3] = belly[:3]
    fin = (0.34, 0.30, 0.22, 1.0) if roast else (0.36, 0.42, 0.38, 1.0)
    tail = Mesh()
    tail.add([(0, -0.118, 0.0), (0, -0.185, 0.045), (0, -0.165, 0.0), (0, -0.185, -0.045)], (1, 0, 0), None,
             [(0, 1, 2), (0, 2, 3)], fin)
    tail.double_sided()
    m.add_mesh(tail)
    top = Mesh()
    top.add([(0, 0.03, 0.038), (0, -0.045, 0.066), (0, -0.06, 0.030)], (1, 0, 0), None, [(0, 1, 2)], fin)
    top.double_sided()
    m.add_mesh(top)
    if not roast:
        for s in (-1.0, 1.0):
            m.add_mesh(ellipsoid(0.004, 0.005, 0.005, 5, 4, (0.05, 0.05, 0.05, 1.0), (s * 0.014, 0.118, 0.008)))
    if skinned:
        # joints: 0 the head and body, 1 the hind body, 2 the tail
        y = m.pos[:, 1]
        t1 = np.clip((0.02 - y) / 0.07, 0.0, 1.0)
        t2 = np.clip((-0.07 - y) / 0.06, 0.0, 1.0)
        m.skin[:, 0] = np.where(y < -0.07, 2, 1)
        m.skin[:, 1] = np.where(y < -0.07, 1, 0)
        m.skin[:, 2] = np.where(y < -0.07, t2, t1)
        return m
    m.transform(mat_chain(mat_translate(0.0, 0.0, 0.022), mat_rot_y(90.0)))        # lying on its side
    if roast:
        m.add_mesh(tube([(0.0, -0.24, 0.022), (0.0, 0.20, 0.022)], [0.004, 0.003], segs=4, color=WOOD_DARK))
    return m


def build_float():
    """The float of the fishing line, red above the water, pale below (tools/models/rod.py)."""
    return _from_file("float", _plain_float)


def _plain_float():
    m = lathe([(0.0, -0.040), (0.011, -0.024), (0.016, 0.0), (0.012, 0.020), (0.004, 0.034), (0.0025, 0.075),
               (0.0, 0.076)], 8, (0.90, 0.88, 0.80, 1.0))
    top = m.pos[:, 2] > 0.001
    m.col[top, :3] = (0.86, 0.14, 0.10)
    return m


def build_blanket_flat():
    """The blanket rolled out on the ground: its middle at the origin, its length along Y."""
    from .personfile import read_static
    f = read_static("models/blanket.glb")       # (made in Blender: tools/models/tents.py)
    if f is not None:
        return f.set_alpha(1.0)
    m = Mesh()
    wool = (0.55, 0.30, 0.22, 1.0)
    cream = (0.74, 0.64, 0.50, 1.0)
    m.add_mesh(box(0.86, 1.86, 0.030, (0.0, 0.0, 0.018), wool, uv_scale=0.0))
    for y in (-0.80, -0.68, 0.68, 0.80):
        m.add_mesh(box(0.864, 0.05, 0.034, (0.0, y, 0.018), cream, uv_scale=0.0))
    # one end is folded back, as a pillow
    m.add_mesh(box(0.80, 0.26, 0.05, (0.0, 0.76, 0.055), (0.50, 0.27, 0.20, 1.0), uv_scale=0.0))
    return m


def build_pipe():
    """Held by the bowl: the bowl stands at the origin, the stem runs back (-Y) to the mouth."""
    from .personfile import read_static
    f = read_static("models/pipe.glb")          # (made in Blender: tools/models/)
    if f is not None:
        return f
    wood = (0.36, 0.20, 0.11, 1.0)
    m = lathe([(0.0, -0.012), (0.014, -0.012), (0.019, 0.0), (0.019, 0.026), (0.016, 0.030), (0.016, 0.030),
               (0.012, 0.030), (0.012, 0.030), (0.010, 0.006), (0.0, 0.004)], 9, wood)
    m.add_mesh(lathe([(0.0, 0.020), (0.0115, 0.022)], 8, (0.10, 0.08, 0.07, 1.0)))       # the leaf in it
    stem = tube([(0.0, -0.012, -0.002), (0.0, -0.06, 0.004), (0.0, -0.115, 0.016), (0.0, -0.150, 0.020)],
                [0.0075, 0.0055, 0.0045, 0.0040], segs=6, cap_end=True, color=wood)
    m.add_mesh(stem)
    bit = tube([(0.0, -0.132, 0.018), (0.0, -0.152, 0.020)], [0.0050, 0.0048], segs=6, cap_end=True,
               color=(0.10, 0.09, 0.08, 1.0))
    m.add_mesh(bit)
    return m


def build_rose_hip():
    m = Mesh()
    red = (0.78, 0.12, 0.08, 1.0)
    for x, y, turn in ((0.0, 0.0, 0.0), (0.03, 0.012, 80.0), (-0.012, 0.03, 200.0), (0.02, -0.026, 300.0)):
        hip = ellipsoid(0.011, 0.011, 0.015, 7, 5, red, (0.0, 0.0, 0.013))
        hip.add_mesh(ellipsoid(0.004, 0.004, 0.004, 5, 3, (0.20, 0.14, 0.08, 1.0), (0.0, 0.0, 0.028)))
        hip.transform(mat_chain(mat_translate(x, y, 0.004), mat_rot_z(turn), mat_rot_x(72.0)))
        m.add_mesh(hip)
    return m


def build_honey():
    """A piece of comb, honey running from one corner."""
    m = box(0.085, 0.060, 0.022, (0.0, 0.0, 0.014), (0.86, 0.60, 0.14, 1.0))
    m.add_mesh(ellipsoid(0.020, 0.014, 0.004, 8, 3, (0.80, 0.50, 0.08, 1.0), (0.040, -0.026, 0.004)))
    for ix in range(4):
        for iy in range(3):
            m.add_mesh(ellipsoid(0.007, 0.007, 0.002, 6, 2, (0.62, 0.38, 0.06, 1.0),
                                 (-0.030 + ix * 0.020 + (iy % 2) * 0.008, -0.018 + iy * 0.018, 0.0255)))
    return m


def build_honeycomb_nest():
    """The wild bees' nest as it hangs in the hollow of a trunk (the trunk is behind it, -Y)."""
    wax = (0.84, 0.62, 0.20, 1.0)
    m = Mesh()
    m.add_mesh(ellipsoid(0.13, 0.05, 0.17, 8, 6, (0.10, 0.07, 0.05, 1.0), (0.0, -0.02, 0.0)))     # the dark of the hollow
    for k, (x, w, h) in enumerate(((-0.06, 0.035, 0.20), (-0.02, 0.040, 0.26), (0.025, 0.040, 0.24), (0.065, 0.032, 0.17))):
        m.add_mesh(ellipsoid(w * 0.5, 0.022, h * 0.5, 6, 5, wax if k % 2 else (0.74, 0.52, 0.14, 1.0), (x, 0.022, 0.03 - h * 0.12)))
    return m


def build_rose_tea():
    """A wooden cup of red tea."""
    m = lathe([(0.0, 0.0), (0.030, 0.0), (0.040, 0.050), (0.042, 0.080), (0.042, 0.080), (0.036, 0.080),
               (0.036, 0.080), (0.032, 0.060), (0.0, 0.058)], 10, (0.50, 0.34, 0.20, 1.0))
    m.add_mesh(lathe([(0.0, 0.070), (0.035, 0.070)], 10, (0.66, 0.16, 0.12, 1.0)))
    return m


def build_spear():
    """An orc's spear, held a third of the way up: the shaft runs along +Y, the iron leaf at its end. From its
    model file (made in Blender by tools/models/spear.py) when it is there."""
    from .personfile import read_static
    f = read_static("models/orc_spear.glb")
    if f is not None:
        return f
    m = tube([(0, -0.72, 0), (0, 1.34, 0)], [0.017, 0.015], segs=6, cap_start=True, color=(0.30, 0.22, 0.15, 1.0))
    m.add_mesh(tube([(0, 1.30, 0), (0, 1.36, 0), (0, 1.40, 0)], [0.020, 0.022, 0.012], segs=6, color=STEEL_DARK))
    leaf = Mesh()
    leaf.add([(0, 1.38, 0.0), (0.034, 1.47, 0.0), (0, 1.70, 0.0), (-0.034, 1.47, 0.0), (0, 1.48, 0.010), (0, 1.48, -0.010)],
             [(0, 0, 1)] * 6, None, [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)],
             STEEL)
    leaf.flat_shade()
    m.add_mesh(leaf)
    m.add_mesh(tube([(0, 1.22, 0), (0, 1.30, 0)], [0.020, 0.020], segs=6, color=(0.50, 0.14, 0.10, 1.0)))     # a red binding
    return m


def build_horn():
    m = Mesh()
    for x, turn in ((-0.03, 12.0), (0.04, -20.0)):
        pts = [(0.0, 0.0, 0.016), (0.0, 0.06, 0.022), (0.006, 0.12, 0.040), (0.012, 0.165, 0.070)]
        h = tube(pts, [0.018, 0.015, 0.010, 0.002], segs=6, cap_start=True, color=(0.34, 0.30, 0.24, 1.0))
        for k in range(4):
            y = 0.025 + 0.03 * k
            h.add_mesh(lathe([(0.0165 - 0.002 * k, -0.003), (0.019 - 0.002 * k, 0.0), (0.0165 - 0.002 * k, 0.003)], 6,
                             (0.26, 0.23, 0.18, 1.0)).transformed(mat_chain(mat_translate(0.0, y, 0.016 + 0.002 * k),
                                                                             mat_rot_x(-90.0))))
        h.transform(mat_chain(mat_translate(x, 0.0, 0.0), mat_rot_z(turn)))
        m.add_mesh(h)
    return m


def build_nugget(color=(0.62, 0.63, 0.66, 1.0)):
    m = Mesh()
    for k, (x, y, s) in enumerate(((0.0, 0.0, 1.0), (0.03, 0.012, 0.7), (-0.012, 0.028, 0.6))):
        b = blob(0.020 * s, 0.016 * s, 0.013 * s, seed=81 + k, subdiv=1, rough=0.30, color=color)
        b.uv[:] = 0.0
        b.translate(x, y, 0.011 * s)
        m.add_mesh(b)
    return m


def build_whetstone():
    m = box(0.11, 0.045, 0.022, (0.0, 0.0, 0.011), (0.55, 0.56, 0.58, 1.0))
    m.add_mesh(box(0.10, 0.040, 0.004, (0.0, 0.0, 0.024), (0.66, 0.67, 0.68, 1.0)))
    return m


def build_letter():
    """A folded sheet with what is left of a seal."""
    m = Mesh()
    m.add_mesh(box(0.17, 0.115, 0.007, (0.0, 0.0, 0.004), (0.84, 0.80, 0.68, 1.0), uv_scale=0.0))
    m.add_mesh(box(0.17, 0.050, 0.004, (0.0, -0.020, 0.0095), (0.78, 0.74, 0.62, 1.0), uv_scale=0.0))
    m.add_mesh(ellipsoid(0.016, 0.016, 0.005, 8, 4, (0.52, 0.10, 0.08, 1.0), (0.0, 0.004, 0.012)))
    return m


def build_rabbit_stick(bound=False):
    """A throwing club of fire-hardened wood, flat and a little bent: held at one end (the origin), it
    runs along +Y and bows out towards +X; it is thin along Z."""
    wood = (0.30, 0.20, 0.12, 1.0)
    pts = []
    for k in range(9):
        t = k / 8.0
        pts.append((0.028 * math.sin(math.pi * t), -0.06 + 0.52 * t, 0.0))
    radii = [(0.012, 0.008)] + [(0.020, 0.011)] * 7 + [(0.014, 0.009)]
    m = tube(pts, radii, segs=8, cap_start=True, cap_end=True, color=wood, frame_x=(1.0, 0.0, 0.0))
    # the fire has darkened it here and there
    burnt = (np.sin(m.pos[:, 1] * 41.0) + np.sin(m.pos[:, 1] * 17.0 + 1.3)) > 1.25
    m.col[burnt, :3] = (0.17, 0.11, 0.07)
    if bound:
        for t in (0.12, 0.50, 0.86):
            x = 0.028 * math.sin(math.pi * t)
            y = -0.06 + 0.52 * t
            m.add_mesh(tube([(x, y - 0.03, 0.0), (x, y + 0.03, 0.0)], [(0.023, 0.014), (0.023, 0.014)], segs=8,
                            cap_start=True, cap_end=True, color=(0.62, 0.48, 0.32, 1.0), frame_x=(1.0, 0.0, 0.0)))
    return m


def build_boots(nailed=False):
    """A pair of high boots standing side by side (nailed: heavier, with iron under the soles)."""
    m = Mesh()
    leather = (0.21, 0.16, 0.12, 1.0) if nailed else (0.30, 0.20, 0.12, 1.0)
    if nailed:
        for sx in (-0.07, 0.07):
            m.add_mesh(box(0.108, 0.225, 0.010, (sx, 0.052, -0.003), (0.36, 0.37, 0.39, 1.0)))
            for ny in (-0.03, 0.03, 0.09, 0.14):
                m.add_mesh(box(0.112, 0.012, 0.012, (sx, ny, 0.004), (0.50, 0.51, 0.53, 1.0)))
    for sx in (-0.07, 0.07):
        shaft = lathe([(0.0, 0.05), (0.052, 0.05), (0.050, 0.16), (0.056, 0.30), (0.060, 0.33), (0.060, 0.33),
                       (0.050, 0.33), (0.0, 0.32)], 9, leather)
        shaft.translate(sx, 0.0, 0.0)
        m.add_mesh(shaft)
        foot = ellipsoid(0.052, 0.105, 0.045, 8, 5, leather, (sx, 0.055, 0.045))
        m.add_mesh(foot)
        m.add_mesh(box(0.100, 0.215, 0.014, (sx, 0.052, 0.007), (0.14, 0.10, 0.07, 1.0)))
        m.add_mesh(box(0.104, 0.012, 0.03, (sx, 0.0, 0.30), (0.50, 0.38, 0.22, 1.0)))
    return m


def _cloak(cloth, trim):
    """A folded cloak with its hood on top."""
    m = Mesh()
    for k, (w, d) in enumerate(((0.30, 0.22), (0.28, 0.20), (0.26, 0.19))):
        m.add_mesh(box(w, d, 0.022, (0.0, 0.0, 0.012 + 0.023 * k),
                       (cloth[0] * (1.0 - 0.06 * k), cloth[1] * (1.0 - 0.06 * k), cloth[2] * (1.0 - 0.06 * k), 1.0)))
    hood = ellipsoid(0.085, 0.10, 0.055, 9, 5, cloth, (0.0, 0.02, 0.095))
    m.add_mesh(hood)
    m.add_mesh(box(0.30, 0.012, 0.070, (0.0, -0.105, 0.036), trim))
    clasp = lathe([(0.0, 0.0), (0.016, 0.0), (0.016, 0.006), (0.0, 0.006)], 8, (0.74, 0.62, 0.30, 1.0))
    clasp.transform(mat_chain(mat_translate(0.0, -0.112, 0.05), mat_rot_x(90.0)))
    m.add_mesh(clasp)
    return m


def build_cloak():
    return _cloak((0.34, 0.40, 0.30, 1.0), (0.26, 0.31, 0.23, 1.0))


def build_watcher_cloak():
    m = _cloak((0.16, 0.15, 0.19, 1.0), (0.11, 0.10, 0.13, 1.0))
    for k in range(5):                                  # feathers along the hem
        f = build_feather((0.36, 0.26, 0.17, 1.0), 0.09)
        f.transform(mat_chain(mat_translate(-0.11 + 0.055 * k, -0.118, 0.012), mat_rot_x(-76.0), mat_rot_z(180.0)))
        m.add_mesh(f)
    return m


def build_feather(color=(0.80, 0.80, 0.78, 1.0), length=0.16):
    """Lying flat, the quill at the origin, the tip towards +Y."""
    m = tube([(0, 0, 0.004), (0, length, 0.004)], [0.0016, 0.0006], segs=4, color=(0.90, 0.88, 0.80, 1.0))
    dark = (color[0] * 0.72, color[1] * 0.72, color[2] * 0.72, 1.0)
    for side, col in ((-1.0, color), (1.0, dark)):
        v = Mesh()
        w = length * 0.16
        v.add([(0, length * 0.16, 0.004), (side * w, length * 0.36, 0.004), (side * w * 0.9, length * 0.80, 0.004),
               (0, length * 0.99, 0.004)], (0, 0, 1), None, [(0, 1, 2), (0, 2, 3)], col)
        v.double_sided()
        m.add_mesh(v)
    return m


def build_eagle_feather():
    m = build_feather((0.42, 0.30, 0.18, 1.0), 0.24)
    thong = tube([(0, 0.0, 0.004), (0.02, -0.03, 0.004), (0.06, -0.035, 0.004), (0.085, -0.01, 0.004),
                  (0.07, 0.03, 0.004), (0.025, 0.025, 0.004)], [0.0018] * 6, segs=4, color=(0.30, 0.20, 0.12, 1.0))
    m.add_mesh(thong)
    m.add_mesh(ellipsoid(0.006, 0.006, 0.005, 6, 4, (0.20, 0.50, 0.62, 1.0), (0.0, 0.006, 0.006)))
    return m


def build_herb_bag():
    linen = (0.74, 0.69, 0.52, 1.0)
    m = lathe([(0.0, 0.0), (0.060, 0.004), (0.078, 0.040), (0.074, 0.095), (0.050, 0.130), (0.030, 0.140),
               (0.036, 0.158), (0.036, 0.158), (0.0, 0.150)], 10, linen)
    m.add_mesh(lathe([(0.031, 0.136), (0.036, 0.140), (0.031, 0.144)], 10, (0.34, 0.24, 0.14, 1.0)))
    for a, col in ((0.4, (0.30, 0.50, 0.22, 1.0)), (2.3, (0.36, 0.56, 0.24, 1.0)), (4.4, (0.26, 0.44, 0.20, 1.0))):
        leaf = _leaf(0.07, 0.022, col)
        leaf.transform(mat_chain(mat_translate(math.cos(a) * 0.012, math.sin(a) * 0.012, 0.150),
                                 mat_rot_z(math.degrees(a)), mat_rot_x(62.0)))
        m.add_mesh(leaf)
    m.add_mesh(box(0.05, 0.004, 0.05, (0.0, -0.077, 0.060), (0.62, 0.57, 0.42, 1.0)))
    return m


def build_resin():
    amber = (0.86, 0.56, 0.14, 1.0)
    m = blob(0.030, 0.026, 0.020, seed=71, subdiv=1, rough=0.25, color=amber)
    m.uv[:] = 0.0
    m.translate(0.0, 0.0, 0.016)
    drop = ellipsoid(0.011, 0.011, 0.016, 6, 4, (0.94, 0.68, 0.22, 1.0), (0.024, 0.012, 0.012))
    m.add_mesh(drop)
    return m


def build_resin_bark():
    """Resin as it sits on a trunk: a lump with a run below it. The trunk is behind it (-Y)."""
    amber = (0.88, 0.58, 0.14, 1.0)
    m = blob(0.036, 0.020, 0.044, seed=72, subdiv=1, rough=0.22, color=amber)
    m.uv[:] = 0.0
    m.add_mesh(ellipsoid(0.012, 0.010, 0.050, 6, 4, (0.94, 0.70, 0.24, 1.0), (0.006, 0.0, -0.06)))
    m.add_mesh(ellipsoid(0.008, 0.007, 0.028, 5, 3, (0.94, 0.70, 0.24, 1.0), (-0.016, 0.0, -0.045)))
    return m


def build_wire():
    m = Mesh()
    for k in range(4):
        m.add_mesh(lathe([(0.046 - 0.003 * k, 0.004 + 0.007 * k), (0.050 - 0.003 * k, 0.007 + 0.007 * k),
                          (0.046 - 0.003 * k, 0.010 + 0.007 * k)], 12, (0.46, 0.47, 0.50, 1.0)))
    m.add_mesh(tube([(0.047, 0.0, 0.03), (0.07, 0.03, 0.03), (0.09, 0.02, 0.012)], [0.003] * 3, segs=4,
                    color=(0.46, 0.47, 0.50, 1.0)))
    return m


def build_fire_arrow():
    """An arrow with a wrapped head of resin-soaked linen (origin at the nock, flying towards +Y): made in
    Blender (tools/models/arrows.py), else built here."""
    from .personfile import read_static
    f = read_static("models/arrow_fire.glb")
    if f is not None:
        return f
    m = build_arrow().copy()
    L = ARROW_LENGTH
    wrap = tube([(0, L - 0.115, 0), (0, L - 0.100, 0), (0, L - 0.040, 0), (0, L - 0.028, 0)],
                [0.006, 0.017, 0.019, 0.008], segs=7, color=(0.34, 0.24, 0.12, 1.0))
    m.add_mesh(wrap)
    for y in (L - 0.092, L - 0.068, L - 0.046):
        m.add_mesh(lathe([(0.0185, -0.003), (0.0205, 0.0), (0.0185, 0.003)], 7, (0.50, 0.50, 0.53, 1.0),
                         ).transformed(mat_chain(mat_translate(0, y, 0), mat_rot_x(-90.0))))
    return m


def build_carrot():
    m = Mesh()
    for x, turn, s in ((0.0, 0.0, 1.0), (0.035, 22.0, 0.85)):
        root = tube([(0, 0.0, 0.016), (0, 0.06, 0.016), (0, 0.13, 0.014)], [0.016 * s, 0.012 * s, 0.002], segs=6,
                    cap_start=True, color=(0.88, 0.78, 0.56, 1.0))
        for k in range(3):
            leaf = _leaf(0.09, 0.014, (0.30, 0.52, 0.22, 1.0))
            leaf.transform(mat_chain(mat_translate(0, 0.0, 0.016), mat_rot_z(180.0 + (k - 1) * 28.0), mat_rot_x(10.0)))
            root.add_mesh(leaf)
        root.transform(mat_chain(mat_translate(x, 0.0, 0.0), mat_rot_z(turn)))
        m.add_mesh(root)
    return m


def build_carrot_plant():
    """The plant as it stands in the meadow: feathery leaves and a white umbel."""
    m = Mesh()
    for k in range(6):
        leaf = _leaf(0.22, 0.05, (0.26, 0.50, 0.20, 1.0))
        leaf.transform(mat_chain(mat_rot_z(k * 60.0 + 12.0), mat_rot_x(38.0)))
        m.add_mesh(leaf)
    m.add_mesh(_stem(0.34))
    m.add_mesh(ellipsoid(0.05, 0.05, 0.014, 8, 3, (0.94, 0.93, 0.86, 1.0), (0.0, 0.0, 0.345)))
    return m


def build_acorn(color=(0.56, 0.40, 0.20, 1.0), cup=(0.36, 0.27, 0.16, 1.0)):
    m = Mesh()
    for x, y, turn, tip in ((0.0, 0.0, 0.0, 70.0), (0.034, 0.014, 130.0, 84.0), (-0.012, 0.036, 250.0, 60.0),
                            (0.03, -0.03, 40.0, 80.0)):
        nut = ellipsoid(0.010, 0.010, 0.016, 7, 5, color, (0.0, 0.0, 0.014))
        nut.add_mesh(ellipsoid(0.0115, 0.0115, 0.008, 7, 3, cup, (0.0, 0.0, 0.004)))
        nut.transform(mat_chain(mat_translate(x, y, 0.010), mat_rot_z(turn), mat_rot_x(tip)))
        m.add_mesh(nut)
    return m


def build_walnut():
    """A few walnuts in their wrinkled brown shells, and one still in its split green husk."""
    m = Mesh()
    rng = np.random.default_rng(23)
    shell = (0.74, 0.60, 0.42, 1.0)
    for x, y, turn, tip in ((0.0, 0.0, 0.0, 10.0), (0.038, 0.012, 120.0, 70.0), (-0.016, 0.036, 230.0, 30.0),
                            (0.026, -0.034, 40.0, 85.0)):
        nut = ellipsoid(0.016, 0.015, 0.019, 9, 7, shell, (0.0, 0.0, 0.0))
        z = nut.pos[:, 2] / 0.019
        a = np.arctan2(nut.pos[:, 1], nut.pos[:, 0])
        bumps = 1.0 + 0.07 * np.sin(a * 7.0 + z * 5.0) * np.sqrt(np.clip(1.0 - z * z, 0.0, 1.0))
        nut.pos[:, 0] *= bumps
        nut.pos[:, 1] *= bumps
        dark = 0.86 + 0.14 * np.sin(a * 7.0 + z * 5.0)
        nut.col[:, :3] *= dark[:, None]
        nut.col[np.abs(nut.pos[:, 1]) < 0.0022, :3] = (0.42, 0.31, 0.19)       # the seam round the shell
        nut.transform(mat_chain(mat_translate(x, y, 0.016), mat_rot_z(turn + rng.uniform(-20, 20)), mat_rot_x(tip)))
        m.add_mesh(nut)
    husk = ellipsoid(0.022, 0.021, 0.024, 9, 7, (0.34, 0.44, 0.18, 1.0), (0.0, 0.0, 0.0))
    husk.col[husk.pos[:, 2] > 0.012, :3] = (0.26, 0.22, 0.12)                 # split and browning at the top
    husk.transform(mat_translate(-0.040, -0.018, 0.020))
    m.add_mesh(husk)
    return m


def build_sword():
    """Rayna's sword: a straight double-edged blade, a crossguard, a leather-wrapped grip and a round
    pommel. Held like the axe: the grip at the origin, the blade along +Y."""
    from .personfile import read_static
    f = read_static("models/sword.glb")          # (made in Blender: tools/models/)
    if f is not None:
        return f
    m = Mesh()
    m.add_mesh(tube([(0, -0.10, 0), (0, 0.0, 0), (0, 0.06, 0)], [0.015, 0.016, 0.015], segs=7, color=LEATHER))
    m.add_mesh(ellipsoid(0.022, 0.02, 0.022, 8, 5, STEEL_DARK, (0.0, -0.115, 0.0)))
    m.add_mesh(box(0.024, 0.022, 0.18, (0.0, 0.075, 0.0), STEEL_DARK))                   # the crossguard
    blade = Mesh()
    L = 0.76
    for s in (-1.0, 1.0):                         # two faces, a ridge down the middle
        p = [(0.0, 0.09, s * 0.024), (s * 0.006, 0.09, 0.0), (s * 0.006, 0.09 + L * 0.85, 0.0),
             (0.0, 0.09 + L * 0.85, s * 0.018), (0.0, 0.09 + L, 0.0)]
        blade.add_mesh(quad(p[0], p[1], p[2], p[3], STEEL))
        blade.add_mesh(quad((0.0, 0.09, s * 0.024), (0.0, 0.09 + L * 0.85, s * 0.018), (-s * 0.006, 0.09 + L * 0.85, 0.0),
                            (-s * 0.006, 0.09, 0.0), STEEL))
        tip = Mesh()
        tip.add([p[2], p[3], p[4]], (1, 0, 0), None, [(0, 1, 2)], STEEL)
        tip.double_sided()
        blade.add_mesh(tip)
        tip2 = Mesh()
        tip2.add([(-s * 0.006, 0.09 + L * 0.85, 0.0), (0.0, 0.09 + L * 0.85, s * 0.018), p[4]], (1, 0, 0), None,
                 [(0, 1, 2)], STEEL)
        tip2.double_sided()
        blade.add_mesh(tip2)
    blade.double_sided()
    m.add_mesh(blade)
    return m


def build_javelin(head=STEEL_DARK):
    """A short throwing spear. Laid out like an arrow (its head at ARROW_LENGTH along +Y), so that it
    flies and sticks like one; the shaft runs on back past the origin. (A worn or blunt one: a duller head.)
    From its model file (made in Blender by tools/models/spear.py) when it is there."""
    from .personfile import read_static
    m = read_static("models/javelin.glb")
    if m is not None:
        if head != STEEL_DARK:                  # worn or blunt: the bright edges gone grey and dull
            metal = np.abs(m.col[:, 3] - 0.6) < 0.02
            m.col[metal, :3] = m.col[metal, :3] * 0.35 + np.array(head[:3], np.float32) * 0.65
        return m
    m = Mesh()
    L = ARROW_LENGTH
    m.add_mesh(tube([(0, -0.48, 0), (0, L - 0.10, 0)], [0.0105, 0.0115], segs=7, cap_start=True,
                    color=(0.62, 0.50, 0.34, 1.0)))
    m.add_mesh(tube([(0, -0.02, 0), (0, 0.10, 0)], [0.0135, 0.0135], segs=7, color=LEATHER))        # the grip
    m.add_mesh(tube([(0, L - 0.12, 0), (0, L - 0.09, 0), (0, L - 0.07, 0), (0, L, 0)],
                    [0.012, 0.012, 0.020, 0.0008], segs=6, color=head))
    return m


def build_snake_hide():
    """An adder's skin, flattened and dried, lying in a loose S; the dark zigzag down its middle."""
    m = Mesh()
    n = 24
    pts, radii = [], []
    for i in range(n):
        t = i / (n - 1)
        pts.append((0.06 * math.sin(t * math.pi * 2.0), -0.26 + 0.52 * t, 0.004))
        w = 0.040 * math.sin(min(1.0, t * 1.2) * math.pi * 0.95) ** 0.6 + 0.004
        radii.append((w, 0.003))
    strip = tube(pts, radii, segs=8, cap_start=True, cap_end=True, color=(0.56, 0.52, 0.38, 1.0),
                 frame_x=(1.0, 0.0, 0.0))
    y = strip.pos[:, 1]
    x = strip.pos[:, 0] - 0.06 * np.sin((y + 0.26) / 0.52 * math.pi * 2.0)
    dark = np.abs(x - 0.018 * np.sin(y * 70.0)) < 0.010
    strip.col[dark, :3] = (0.14, 0.12, 0.09)
    m.add_mesh(strip)
    return m


def build_acorn_brew():
    m = lathe([(0.0, 0.0), (0.026, 0.0), (0.031, 0.014), (0.031, 0.060), (0.020, 0.082), (0.011, 0.092),
               (0.011, 0.110), (0.014, 0.112), (0.014, 0.112), (0.0, 0.112)], 10, (0.20, 0.13, 0.08, 1.0))
    neck = m.pos[:, 2] > 0.088
    m.col[neck, :3] = (0.52, 0.44, 0.34)
    m.add_mesh(cylinder(0.010, 0.012, 0.018, 7, color=(0.62, 0.48, 0.30, 1.0), z0=0.110))
    return m


def build_ranger_stew():
    m = _bowl((0.50, 0.30, 0.12, 1.0))
    rng = np.random.default_rng(16)
    for k in range(10):
        a = rng.random() * math.tau
        r = rng.random() * 0.058
        col = ((0.36, 0.20, 0.12, 1.0), (0.92, 0.70, 0.36, 1.0), (0.30, 0.50, 0.20, 1.0))[k % 3]
        m.add_mesh(ellipsoid(0.014, 0.012, 0.009, 5, 3, col, (math.cos(a) * r, math.sin(a) * r, 0.056)))
    return m


def build_ladle():
    """A long wooden spoon for the pot: held near its end, the bowl of it out along +Y."""
    m = tube([(0.0, -0.06, 0.0), (0.0, 0.31, 0.0)], [0.0085, 0.0070], segs=6, cap_start=True, color=WOOD)
    m.add_mesh(ellipsoid(0.026, 0.034, 0.010, 7, 4, WOOD, (0.0, 0.335, -0.003)))
    return m


def build_bowl():
    """A wooden bowl of stew: held from below, the rim up (+Z)."""
    wood = (0.50, 0.35, 0.21, 1.0)
    m = lathe([(0.0, 0.0), (0.040, 0.0), (0.066, 0.024), (0.074, 0.052), (0.074, 0.052), (0.068, 0.052),
               (0.068, 0.052), (0.060, 0.030), (0.0, 0.022)], 11, wood)
    m.add_mesh(lathe([(0.0, 0.040), (0.064, 0.040)], 11, (0.52, 0.30, 0.14, 1.0)))       # what is in it
    return m


def build_spoon():
    """A wooden spoon to eat with: held at its end, the bowl of it out along +Y."""
    m = tube([(0.0, -0.035, 0.0), (0.0, 0.105, 0.0)], [0.0050, 0.0045], segs=5, cap_start=True, color=WOOD)
    m.add_mesh(ellipsoid(0.014, 0.020, 0.006, 6, 4, WOOD, (0.0, 0.122, -0.002)))
    return m


def build_spade():
    """The farmer's spade: held about the middle of its shaft, the blade out along +Y, a cross grip at the end."""
    shaft = (0.52, 0.40, 0.26, 1.0)
    m = tube([(0.0, -0.62, 0.0), (0.0, 0.62, 0.0)], [0.017, 0.019], segs=7, cap_start=True, color=shaft)
    m.add_mesh(tube([(-0.075, -0.64, 0.0), (0.075, -0.64, 0.0)], [0.015, 0.015], segs=6, cap_start=True, cap_end=True,
                    color=shaft))
    m.add_mesh(box(0.19, 0.26, 0.012, (0.0, 0.76, 0.0), (0.40, 0.40, 0.42, 1.0)))
    m.add_mesh(box(0.20, 0.03, 0.03, (0.0, 0.63, 0.0), (0.30, 0.30, 0.32, 1.0)))
    return m


def build_tallow():
    """A lump of hard white fat."""
    m = blob(0.045, 0.036, 0.026, seed=31, subdiv=1, rough=0.16, color=(0.93, 0.90, 0.80, 1.0))
    m.translate(0.0, 0.0, 0.022)
    return m


def build_hide_glue():
    """A small clay pot of brown glue, a stick in it."""
    clay = (0.56, 0.36, 0.24, 1.0)
    m = lathe([(0.0, 0.0), (0.030, 0.0), (0.040, 0.030), (0.036, 0.062), (0.028, 0.070), (0.028, 0.070),
               (0.023, 0.070), (0.023, 0.070), (0.030, 0.030), (0.0, 0.022)], 9, clay)
    m.add_mesh(lathe([(0.0, 0.056), (0.024, 0.056)], 9, (0.33, 0.20, 0.09, 1.0)))
    m.add_mesh(tube([(0.004, 0.0, 0.03), (0.022, 0.004, 0.115)], [0.004, 0.0035], segs=5, cap_end=True, color=WOOD))
    return m


def build_carving():
    """What the old man carves: a small wooden bird, half done."""
    wood = (0.74, 0.60, 0.40, 1.0)
    m = ellipsoid(0.022, 0.040, 0.022, 7, 5, wood, (0.0, 0.0, 0.0))
    m.add_mesh(ellipsoid(0.014, 0.016, 0.014, 6, 4, wood, (0.0, 0.040, 0.016)))
    m.add_mesh(tube([(0, 0.052, 0.016), (0, 0.068, 0.012)], [0.005, 0.001], segs=4, color=(0.64, 0.50, 0.32, 1.0)))
    m.add_mesh(box(0.030, 0.040, 0.030, (0.0, -0.052, 0.0), (0.66, 0.52, 0.34, 1.0)))
    return m


def _from_file(name, fallback):
    """A model made in Blender (tools/models/powder.py), or a plain stand-in if the file is missing."""
    from .personfile import read_static
    m = read_static("models/%s.glb" % name)
    return m if m is not None else fallback()


def build_bomb():
    """The powder bomb: its middle at the origin, the fuse up (+Z), its tip at BOMB_FUSE."""
    return _from_file("bomb", lambda: ellipsoid(0.058, 0.058, 0.054, 12, 8, (0.62, 0.36, 0.22, 1.0), (0, 0, 0)))


BOMB_FUSE = (0.030, 0.0, 0.118)


def build_rocket():
    """The fireworks rocket (models/rocket.glb, made in Blender by tools/models/rocket.py): upright, the foot of
    its guide stick at the origin; the end of its fuse at ROCKET_FUSE, the foot of its tube at ROCKET_NOZZLE."""
    def stand_in():
        m = Mesh()
        m.add_mesh(ellipsoid(0.02, 0.02, 0.13, 10, 6, (0.70, 0.10, 0.08, 1.0), (0.0, 0.0, 0.63)))
        m.add_mesh(ellipsoid(0.006, 0.005, 0.33, 6, 4, (0.62, 0.48, 0.30, 1.0), (0.028, 0.0, 0.33)))
        return m
    return _from_file("rocket", stand_in)


ROCKET_FUSE = (0.006, 0.0, 0.455)
FIREBOMB_RAG = (0.014, 0.0, 0.172)          # (the top of the rag in the incendiary bomb's neck: there it burns)


def _bottle(name, r, h, colour):
    """A bottle, a flask, a mug: from its model file (tools/models/bottles.py), else a plain stand-in."""
    return _from_file(name, lambda: ellipsoid(r, r, h * 0.5, 12, 8, colour, (0.0, 0.0, h * 0.5)))
ROCKET_NOZZLE = (0.0, 0.0, 0.50)
LAUNCHER_AXIS_Z = 0.042         # the rocket tube's axis above its grip (tools/models/launcher.py)
LAUNCHER_MUZZLE = 0.478         # and its muzzle, ahead of the grip


def build_black_powder():
    return blob(0.03, 0.03, 0.012, seed=3, subdiv=1, rough=0.15, color=(0.14, 0.14, 0.15, 1.0))


def build_crossbow():
    """The crossbow (models/crossbow.glb, made in Blender by tools/models/crossbow.py): the right hand's grip
    on the stock at the origin, shooting along +Y, up +Z; unstrung (the string is drawn by CrossbowModel).
    Without the file: a plain stand-in."""
    from .personfile import read_static
    m = read_static("models/crossbow.glb")
    if m is not None:
        return m
    m = Mesh()
    m.add_mesh(box(0.045, 0.70, 0.05, (0.0, 0.07, 0.0), WOOD))
    m.add_mesh(tube([(-0.33, 0.40, 0.01), (0.0, 0.42, 0.01), (0.33, 0.40, 0.01)], [0.012] * 3, segs=6, color=STEEL_DARK))
    return m


def build_bolt():
    """A crossbow bolt, in the frame of the arrows (its head at ARROW_LENGTH along +Y, so that its flight and
    where it sticks go as an arrow's); its nock BOLT_LENGTH behind the head (tools/models/arrows.py)."""
    def code():
        L = ARROW_LENGTH
        m = tube([(0, L - BOLT_LENGTH, 0), (0, L - 0.05, 0)], [0.0055, 0.0060], segs=6, color=WOOD)
        m.add_mesh(tube([(0, L - 0.05, 0), (0, L, 0)], [0.0070, 0.0008], segs=4, color=STEEL))
        return m
    return _from_file("bolt", code)


def build_bodkin():
    """A bodkin arrow: origin at the nock, flying towards +Y (tools/models/arrows.py)."""
    return _from_file("arrow_bodkin", build_arrow)


def build_iron_tip():
    return _from_file("iron_tip", lambda: tube([(0, -0.036, 0), (0, -0.012, 0), (0, 0.036, 0)], [0.005, 0.005, 0.0004],
                                                   segs=4, color=STEEL))


def build_charcoal():
    return _from_file("charcoal", lambda: blob(0.03, 0.018, 0.016, seed=5, subdiv=1, rough=0.2,
                                               color=(0.09, 0.085, 0.08, 1.0)))


def build_sulfur():
    return _from_file("sulfur", lambda: blob(0.03, 0.024, 0.018, seed=6, subdiv=1, rough=0.3,
                                             color=(0.94, 0.82, 0.16, 1.0)))


def build_potassium():
    return _from_file("potassium", lambda: blob(0.03, 0.03, 0.016, seed=7, subdiv=1, rough=0.3,
                                                color=(0.88, 0.87, 0.82, 1.0)))


def build_vent():
    return _from_file("vent", lambda: blob(1.2, 1.2, 0.4, seed=8, subdiv=2, rough=0.2,
                                           color=(0.30, 0.27, 0.25, 1.0)))


BUILDERS = {
    "rocket": build_rocket, "black_powder": build_black_powder,
    "oil": lambda: _bottle("oil", 0.04, 0.15, (0.66, 0.44, 0.28, 1.0)),
    "bottle_empty": lambda: _bottle("bottle_empty", 0.04, 0.26, (0.20, 0.42, 0.22, 1.0)),
    "wine": lambda: _bottle("wine", 0.04, 0.27, (0.10, 0.12, 0.08, 1.0)),
    "ale_bottle": lambda: _bottle("ale_bottle", 0.047, 0.2, (0.42, 0.26, 0.13, 1.0)),
    "ale_mug": lambda: _bottle("ale_mug", 0.05, 0.14, (0.50, 0.34, 0.18, 1.0)),
    "firebomb": lambda: _from_file("firebomb", lambda: ellipsoid(0.04, 0.04, 0.13, 12, 8, (0.2, 0.4, 0.2, 1.0),
                                                                 (0.0, 0.0, 0.0))),
    "stone": lambda: build_from_file("stone", 0.03, (0.38, 0.37, 0.34, 1.0)),
    "sling": lambda: build_from_file("sling", 0.02, (0.40, 0.25, 0.14, 1.0)),
    "bomb": build_bomb, "charcoal": build_charcoal, "sulfur": build_sulfur, "potassium": build_potassium,
    "vent": build_vent, "bodkin": build_bodkin, "iron_tip": build_iron_tip,
    "pick": lambda: build_from_file("pick", 0.02), "iron_ore": lambda: build_from_file("iron_ore", 0.05, (0.44, 0.22, 0.13, 1.0)),
    "iron_bar": lambda: build_from_file("iron_bar", 0.03), "bronze_bar": lambda: build_from_file("bronze_bar", 0.03),
    "hammer": lambda: build_from_file("hammer", 0.02), "anvil": lambda: build_from_file("anvil", 0.2),
    "forge": lambda: build_from_file("forge", 0.4), "forge_coals": lambda: build_from_file("forge_coals", 0.2),
    "forge_coals_hot": lambda: build_from_file("forge_coals_hot", 0.2),
    "dog_stick": lambda: build_from_file("dog_stick", 0.012),
    "grindstone": lambda: build_from_file("grindstone", 0.3), "grindstone_wheel": lambda: build_from_file("grindstone_wheel", 0.3),
    **{k: (lambda k=k: build_from_file(k, 0.05)) for k in ("copper_ore", "tin_ore", "rock_salt", "vein_gold", "vein_silver")},
    **{g: (lambda g=g: build_from_file("gem_" + g, 0.01)) for g in ("ruby", "sapphire", "emerald", "amethyst", "topaz")},
    **{"crystals_" + g: (lambda g=g: build_from_file("crystals_" + g, 0.04))
       for g in ("ruby", "sapphire", "emerald", "amethyst", "topaz")},
    "spear": build_spear, "horn": build_horn, "goat_hide": lambda: build_pelt(kind="goat"),
    "silver_ore": build_nugget, "gold_nugget": lambda: build_nugget((0.92, 0.72, 0.20, 1.0)),
    "rose_hip": build_rose_hip, "honey": build_honey, "honey_nest": build_honeycomb_nest, "rose_tea": build_rose_tea,
    "pipe": build_pipe, "spade": build_spade, "ladle": build_ladle, "bowl": build_bowl, "spoon": build_spoon,
    "bow_backing": build_bow_backing, "bow_cord": build_bow_cord, "tallow": build_tallow, "hide_glue": build_hide_glue,
    "whetstone": build_whetstone, "boots": build_boots, "cloak": build_cloak, "watcher_cloak": build_watcher_cloak,
    "nail_boots": lambda: build_boots(True), "letter": build_letter,
    "blunt_arrow": build_blunt_arrow, "fur_hat": build_fur_hat, "bycocket": lambda: build_from_file("bycocket", 0.11, (0.17, 0.27, 0.12, 1.0)),
    "iron_helm": lambda: build_from_file("iron_helm", 0.11, (0.46, 0.47, 0.50, 1.0)),
    "plate_jerkin": lambda: build_from_file("plate_jerkin", 0.16, (0.30, 0.19, 0.11, 1.0)),
    "greave_boots": lambda: build_from_file("greave_boots", 0.08, (0.30, 0.19, 0.11, 1.0)),
    "launcher": lambda: build_from_file("launcher", 0.04, (0.36, 0.37, 0.40, 1.0)),
    "plate_armour": lambda: build_from_file("plate_armour", 0.17, (0.46, 0.47, 0.50, 1.0)),
    "chain_jerkin": lambda: build_from_file("chain_jerkin", 0.16, (0.44, 0.45, 0.48, 1.0)),
    "heavy_trousers": lambda: build_from_file("heavy_trousers", 0.12, (0.19, 0.12, 0.07, 1.0)),
    "plated_trousers": lambda: build_from_file("plated_trousers", 0.12, (0.30, 0.19, 0.11, 1.0)),
    "eagle_feather": build_eagle_feather, "herb_bag": build_herb_bag, "resin": build_resin,
    "resin_bark": build_resin_bark, "feather": build_feather, "wire": build_wire, "fire_arrow": build_fire_arrow,
    "cattail_root": lambda: build_from_file("cattail_root", 0.015, (0.86, 0.80, 0.66, 1.0)),
    "roast_cattail": lambda: build_from_file("cattail_root", 0.015, (0.86, 0.80, 0.66, 1.0)).tint((0.55, 0.40, 0.26, 1.0)),
    "cattail_plant": lambda: build_from_file("cattail_plant", 0.03, (0.30, 0.48, 0.16, 1.0)),
    "bog_myrtle": lambda: build_from_file("bog_myrtle", 0.02, (0.36, 0.44, 0.30, 1.0)),
    "bog_myrtle_plant": lambda: build_from_file("bog_myrtle_plant", 0.12, (0.36, 0.44, 0.30, 1.0)),
    "sundew": lambda: build_from_file("sundew", 0.015, (0.70, 0.12, 0.10, 1.0)),
    "sundew_plant": lambda: build_from_file("sundew_plant", 0.06, (0.44, 0.56, 0.20, 1.0)),
    "panther_cap": lambda: build_from_file("panther_cap", 0.03, (0.40, 0.28, 0.16, 1.0)),
    "fen_fire": lambda: build_from_file("fen_fire", 0.04, (0.55, 0.95, 0.82, 1.0)),
    "bog_salve": lambda: build_from_file("bog_salve", 0.03, (0.58, 0.40, 0.27, 1.0)),
    "fen_draught": lambda: build_moon_potion((0.36, 0.92, 0.74), (0.74, 1.0, 0.90)),
    "carrot": build_carrot, "carrot_plant": build_carrot_plant, "acorn": build_acorn, "walnut": build_walnut,
    "sword": build_sword, "javelin": build_javelin, "snake_hide": build_snake_hide,
    "javelin_worn": lambda: build_javelin((0.36, 0.35, 0.34, 1.0)),
    "javelin_dull": lambda: build_javelin((0.30, 0.27, 0.24, 1.0)),
    "roast_acorn": lambda: build_acorn((0.30, 0.19, 0.10, 1.0), (0.20, 0.14, 0.08, 1.0)),
    "acorn_brew": build_acorn_brew, "ranger_stew": build_ranger_stew, "carving": build_carving,
    "wood": build_wood, "pot": build_pot, "potato": build_potato, "oat": build_oat, "cloth": build_cloth,
    "stew": build_stew, "porridge": build_porridge, "bandage": build_bandage, "antidote": build_antidote,
    "rod": build_rod, "worm": build_worm, "crumbs": build_crumbs, "fish": build_fish,
    "roast_fish": lambda: build_fish(True), "bear_hide": lambda: build_pelt(kind="bear"),
    "wolf_pelt": lambda: build_pelt(kind="wolf"), "blanket_flat": build_blanket_flat,
    "warg_pelt": lambda: build_pelt(kind="warg"), "lion_pelt": lambda: build_pelt(kind="lion"),
    "pot_plain": lambda: build_pot(False), "fish_swim": lambda: build_fish(skinned=True), "float": build_float,
    "armor": build_armor, "blanket": build_blanket, "yarrow": build_yarrow, "dandelion": build_dandelion,
    "thistle": build_thistle, "wild_garlic": build_wild_garlic, "berries": build_berries,
    "flare": lambda: _build_stick(False), "burnt_stick": lambda: _build_stick(True),
    "firestriker": build_firestriker, "steel": build_steel, "flint": build_flint, "bottle": build_bottle,
    "knife": build_knife, "axe": build_axe, "axe_shafting": build_axe_shafting, "battleaxe": build_battleaxe, "orc_sword": build_orc_sword, "crossbow": build_crossbow, "bolt": build_bolt, "bow": build_bow, "arrow": build_arrow,
    "apple": build_apple, "bread": build_bread, "herb": build_herb, "mushroom": build_mushroom,
    "porcini": build_porcini, "chanterelle": build_chanterelle, "fly_amanita": build_fly_amanita, "hemp": build_hemp,
    "duckweed": build_duckweed, "moonshine": build_moonshine,
    "moon_draught": lambda: build_moon_potion((0.22, 0.42, 0.92), (0.66, 0.78, 0.96)),
    "moon_ward": lambda: build_moon_potion((0.86, 0.62, 0.20), (0.62, 0.76, 0.98)),
    "raw_meat": lambda: build_meat(False), "roast_meat": lambda: build_meat(True), "potion": build_potion,
    "pelt": lambda: build_pelt(False), "hide": lambda: build_pelt(True), "leather": build_leather, "antlers": build_antlers,
    "coin": build_coins, "amulet": build_amulet, "arrows": build_arrow_bundle, "pouch": build_pouch,
    "rope": build_rope, "trap": build_trap, "trap3": build_trap, "trap2": build_trap, "trap1": build_trap,
    "trap_fallen": lambda: build_trap(True), "meat_bait": build_meat_bait,
    "fox_pelt": lambda: build_pelt(kind="fox"), "flute": build_flute,
    "squirrel_pelt": lambda: build_pelt(kind="squirrel"),
    "shield_buckler": lambda: build_shield("buckler"), "shield_round": lambda: build_shield("round"),
    "shield_kite": lambda: build_shield("kite"),
    "musket": lambda: build_from_file("musket", 0.03, WOOD),
    "bullet": lambda: build_from_file("bullets", 0.02), "monocular": lambda: build_from_file("monocular", 0.015), "musket_ball": lambda: build_from_file("musket_ball", 0.0085, (0.42, 0.43, 0.45, 1.0)),
}

for _i in STICKS:
    BUILDERS[_i] = (lambda b=stick_left(_i)[0]: build_rabbit_stick(b))
    HELD_AS[_i] = "stick"

# how an item lies on the ground: (heading, pitch, roll), lift above the ground
GROUND_POSE = {
    "crossbow": ((20, 0, 0), 0.03), "bolt": ((15, 0, 0), 0.008),
    "bodkin": ((15, 0, 0), 0.012), "iron_tip": ((30, 0, 0), 0.006),
    "hammer": ((-30, 0, 90), 0.016), "pick": ((-30, 0, 90), 0.02), "iron_ore": ((0, 0, 0), 0.0), "iron_bar": ((25, 0, 0), 0.0), "bronze_bar": ((25, 0, 0), 0.0),
    "shield_buckler": ((0, 90, 0), 0.040), "shield_round": ((0, 90, 0), 0.042), "shield_kite": ((0, 90, 0), 0.050),
    "monocular": ((30, 0, 0), 0.020), "musket": ((20, 0, 90), 0.025), "bullet": ((0, 0, 0), 0.0),
    "rocket": ((0, 90, 0), 0.023), "black_powder": ((0, 0, 0), 0.0),
    "oil": ((0, 0, 0), 0.0), "ale_mug": ((0, 0, 0), 0.0), "bottle_empty": ((20, 90, 0), 0.040),
    "wine": ((20, 90, 0), 0.041), "ale_bottle": ((20, 90, 0), 0.047), "firebomb": ((20, 90, 0), 0.040),
    "bomb": ((0, 0, 0), 0.052), "stone": ((0, 0, 0), 0.022), "sling": ((0, 0, 90), 0.028), "charcoal": ((0, 0, 0), 0.0), "sulfur": ((0, 0, 0), 0.0), "potassium": ((0, 0, 0), 0.0),
    "rope": ((0, 0, 0), 0.0), "trap": ((0, 0, 0), 0.0), "trap3": ((0, 0, 0), 0.0), "trap2": ((0, 0, 0), 0.0),
    "trap1": ((0, 0, 0), 0.0), "trap_fallen": ((0, 0, 0), 0.0), "meat_bait": ((0, 0, 0), 0.0),
    "fox_pelt": ((25, 0, 0), 0.012), "flute": ((30, 0, 0), 0.012), "squirrel_pelt": ((25, 0, 0), 0.01),
    "horn": ((20, 0, 0), 0.0), "goat_hide": ((25, 0, 0), 0.012), "silver_ore": ((0, 0, 0), 0.0),
    "gold_nugget": ((0, 0, 0), 0.0),
    "rose_hip": ((0, 0, 0), 0.0), "honey": ((20, 0, 0), 0.0), "rose_tea": ((0, 0, 0), 0.0),
    "pipe": ((30, 0, 0), 0.014),
    "whetstone": ((25, 0, 0), 0.0), "boots": ((20, 0, 0), 0.0), "cloak": ((15, 0, 0), 0.0),
    "nail_boots": ((20, 0, 0), 0.006), "letter": ((35, 0, 0), 0.0),
    "blunt_arrow": ((15, 0, 0), 0.012), "fur_hat": ((0, 0, 0), 0.0), "bycocket": ((0, 0, 0), 0.0), "iron_helm": ((0, 0, 0), 0.0),
    "plate_jerkin": ((0, 0, 0), 0.0), "greave_boots": ((20, 0, 0), 0.006),
    "plate_armour": ((0, 0, 0), 0.0), "chain_jerkin": ((0, 0, 0), 0.0), "launcher": ((20, 0, 0), 0.045),
    "heavy_trousers": ((20, -90, 0), 0.075), "plated_trousers": ((20, -90, 0), 0.085),
    "watcher_cloak": ((15, 0, 0), 0.0), "eagle_feather": ((40, 0, 0), 0.0), "herb_bag": ((0, 0, 0), 0.0),
    "resin": ((0, 0, 0), 0.0), "feather": ((40, 0, 0), 0.0), "wire": ((0, 0, 0), 0.0),
    "fire_arrow": ((15, 0, 0), 0.02), "carrot": ((30, 0, 0), 0.0), "acorn": ((0, 0, 0), 0.0), "walnut": ((0, 0, 0), 0.0),
    "sword": ((0, 0, 0), 0.02), "javelin": ((0, 0, 0), 0.012), "snake_hide": ((0, 0, 0), 0.0), "javelin_worn": ((0, 0, 0), 0.012),
    "javelin_dull": ((0, 0, 0), 0.012),
    "roast_acorn": ((0, 0, 0), 0.0), "cattail_root": ((0, 0, 0), 0.0), "roast_cattail": ((0, 0, 0), 0.0),
    "cattail_plant": ((0, 0, 0), 0.0), "bog_myrtle": ((0, 0, 0), 0.0), "bog_myrtle_plant": ((0, 0, 0), 0.0),
    "sundew": ((0, 0, 0), 0.0), "sundew_plant": ((0, 0, 0), 0.0), "fen_fire": ((20, 90, 0), 0.040),
    "bog_salve": ((0, 0, 0), 0.0), "fen_draught": ((0, 0, 0), 0.0), "acorn_brew": ((0, 0, 0), 0.0), "ranger_stew": ((0, 0, 0), 0.0),
    "wood": ((35, 0, 0), 0.0), "pot": ((0, 0, 0), 0.0), "potato": ((0, 0, 0), 0.0), "oat": ((0, 0, 0), 0.0),
    "cloth": ((20, 0, 0), 0.0), "stew": ((0, 0, 0), 0.0), "porridge": ((0, 0, 0), 0.0), "bandage": ((30, 0, 0), 0.0),
    "antidote": ((0, 0, 0), 0.0), "rod": ((25, 0, 0), 0.016), "worm": ((0, 0, 0), 0.0), "crumbs": ((0, 0, 0), 0.0),
    "fish": ((40, 0, 0), 0.0), "roast_fish": ((40, 0, 0), 0.0), "bear_hide": ((25, 0, 0), 0.014),
    "wolf_pelt": ((25, 0, 0), 0.012), "blanket_flat": ((0, 0, 0), 0.0),
    "warg_pelt": ((25, 0, 0), 0.014), "lion_pelt": ((25, 0, 0), 0.013),
    "armor": ((0, 0, 0), 0.0), "blanket": ((30, 0, 0), 0.0), "yarrow": ((0, 0, 0), 0.0), "dandelion": ((0, 0, 0), 0.0),
    "porcini": ((0, 0, 0), 0.0), "chanterelle": ((0, 0, 0), 0.0), "fly_amanita": ((0, 0, 0), 0.0),
    "panther_cap": ((0, 0, 0), 0.0),
    "hemp": ((0, 0, 0), 0.0), "duckweed": ((0, 0, 0), 0.0), "moonshine": ((0, 0, 0), 0.0),
    "moon_draught": ((0, 0, 0), 0.0), "moon_ward": ((0, 0, 0), 0.0),
    "thistle": ((0, 0, 0), 0.0), "wild_garlic": ((0, 0, 0), 0.0), "berries": ((0, 0, 0), 0.0),
    "flare": ((20, 0, 90), 0.014), "burnt_stick": ((20, 0, 90), 0.014), "firestriker": ((0, 90, 0), 0.008),
    "bottle": ((0, 0, 0), 0.0),
    "knife": ((20, 0, 90), 0.012), "axe": ((-30, 0, 90), 0.02), "bow": ((40, 90, 0), 0.02),
    "arrow": ((15, 0, 0), 0.012), "arrows": ((15, 0, 0), 0.014), "apple": ((0, 0, 0), 0.036),
    "bread": ((30, 0, 0), 0.044), "herb": ((0, 0, 0), 0.0), "mushroom": ((0, 0, 0), 0.0),
    "raw_meat": ((40, 0, 0), 0.03), "roast_meat": ((40, 0, 0), 0.03), "potion": ((0, 0, 0), 0.0),
    "pelt": ((25, 0, 0), 0.01), "hide": ((25, 0, 0), 0.012), "leather": ((25, 0, 0), 0.012), "antlers": ((0, 0, 0), 0.02),
    "coin": ((0, 0, 0), 0.0), "amulet": ((0, 0, 0), 0.006), "pouch": ((0, 0, 0), 0.0),
}

for _i in STICKS:
    GROUND_POSE[_i] = ((0, 0, 0), 0.012)

# how an item is shown in an inventory slot: model (heading, pitch, roll), turn in the screen plane,
# and how much of the slot it fills. The viewer looks along +Y.
ICON_POSE = {
    "crossbow": ((-90, 0, 0), -35, 0.96), "bolt": ((-90, 0, 0), -42, 0.70),
    "bodkin": ((-90, 0, 0), -42, 0.92), "iron_tip": ((-90, 0, 0), -42, 0.80),
    "hammer": ((-90, 0, 0), -52, 0.80), "pick": ((-90, 0, 0), -52, 0.92), "iron_ore": ((0, 46, 0), 0, 0.70), "iron_bar": ((0, 40, 0), 25, 0.85), "bronze_bar": ((0, 40, 0), 25, 0.85),
    "copper_ore": ((0, 46, 0), 0, 0.70), "tin_ore": ((0, 46, 0), 0, 0.70), "rock_salt": ((0, 46, 0), 0, 0.70),
    "ruby": ((0, 50, 0), 0, 0.55), "sapphire": ((0, 50, 0), 0, 0.55), "emerald": ((0, 50, 0), 0, 0.55),
    "amethyst": ((0, 50, 0), 0, 0.55), "topaz": ((0, 50, 0), 0, 0.55),
    "shield_buckler": ((160, 0, 0), 0, 0.84), "shield_round": ((160, 0, 0), 0, 0.88),
    "shield_kite": ((160, 0, 0), 0, 0.90),
    "monocular": ((90, 0, 0), -30, 0.92), "musket": ((90, 0, 0), -38, 0.96), "bullet": ((0, 50, 0), 0, 0.66),
    "rocket": ((0, 0, 0), -40, 0.96), "black_powder": ((0, 40, 0), 0, 0.70),
    "oil": ((0, 12, 0), 0, 0.80), "bottle_empty": ((0, 10, 0), 0, 0.92), "wine": ((0, 10, 0), 0, 0.92),
    "ale_bottle": ((0, 10, 0), 0, 0.84), "ale_mug": ((30, 12, 0), 0, 0.84), "firebomb": ((0, 10, 0), -18, 0.94),
    "bomb": ((0, 16, 0), 0, 0.82), "stone": ((0, 30, 0), 20, 0.70), "sling": ((0, 0, 0), -28, 0.94), "charcoal": ((0, 40, 0), 0, 0.72), "sulfur": ((0, 40, 0), 0, 0.70),
    "potassium": ((0, 20, 0), 0, 0.74),
    "horn": ((0, 70, 0), -30, 0.84), "goat_hide": ((0, 74, 0), 0, 0.84), "silver_ore": ((0, 46, 0), 0, 0.60),
    "gold_nugget": ((0, 46, 0), 0, 0.60),
    "rose_hip": ((0, 50, 0), 0, 0.62), "honey": ((0, 56, 0), 0, 0.84), "rose_tea": ((0, 26, 0), 0, 0.72),
    "pipe": ((90, 0, 0), -16, 0.90),
    "rope": ((0, 58, 0), 0, 0.80), "trap": ((-60, 14, 0), 0, 0.92), "trap3": ((-60, 14, 0), 0, 0.92),
    "trap2": ((-60, 14, 0), 0, 0.92), "trap1": ((-60, 14, 0), 0, 0.92), "meat_bait": ((0, 48, 0), -12, 0.70),
    "fox_pelt": ((0, 74, 0), 0, 0.84), "flute": ((-90, 0, 0), -42, 0.92), "squirrel_pelt": ((0, 74, 0), 0, 0.78),
    "whetstone": ((30, 40, 0), -14, 0.84), "boots": ((-150, 6, 0), 0, 0.82), "cloak": ((0, 44, 0), 0, 0.88),
    "nail_boots": ((-150, 6, 0), 0, 0.82), "letter": ((0, 62, 0), -14, 0.80),
    "blunt_arrow": ((-90, 0, 0), -42, 0.92), "fur_hat": ((0, 18, 0), 0, 0.84), "bycocket": ((-30, 18, 0), 0, 0.90), "iron_helm": ((-20, 18, 0), 0, 0.84),
    "plate_jerkin": ((180, 4, 0), 0, 0.84), "greave_boots": ((-150, 6, 0), 0, 0.82),
    "plate_armour": ((180, 4, 0), 0, 0.84), "chain_jerkin": ((180, 4, 0), 0, 0.84),
    "launcher": ((90, 0, 0), -30, 0.96),
    "heavy_trousers": ((180, 4, 0), 0, 0.90), "plated_trousers": ((180, 4, 0), 0, 0.90),
    "watcher_cloak": ((0, 44, 0), 0, 0.88), "eagle_feather": ((0, 86, 0), -38, 0.92), "herb_bag": ((0, 12, 0), 0, 0.80),
    "resin": ((0, 40, 0), 0, 0.62), "feather": ((0, 86, 0), -40, 0.92), "wire": ((0, 50, 0), 0, 0.74),
    "fire_arrow": ((-90, 0, 0), -42, 0.92), "carrot": ((0, 80, 0), -36, 0.88), "acorn": ((0, 50, 0), 0, 0.66), "walnut": ((0, 40, 0), 0, 0.66),
    "javelin": ((-90, 0, 0), -42, 0.92), "sword": ((-90, 0, 0), -42, 0.92), "snake_hide": ((0, 60, 0), 0, 0.90),
    "javelin_worn": ((-90, 0, 0), -42, 0.92), "javelin_dull": ((-90, 0, 0), -42, 0.92),
    "roast_acorn": ((0, 50, 0), 0, 0.66), "cattail_root": ((0, 0, 0), 30, 0.82), "roast_cattail": ((0, 0, 0), 30, 0.82),
    "bog_myrtle": ((0, 0, 0), 30, 0.86), "sundew": ((0, 40, 0), 0, 0.70), "fen_fire": ((0, 10, 0), 0, 0.92),
    "bog_salve": ((0, 26, 0), 0, 0.72), "fen_draught": ((0, 10, 0), 0, 0.80),
    "acorn_brew": ((0, 10, 0), 0, 0.74), "ranger_stew": ((0, 36, 0), 0, 0.80),
    "wood": ((20, 30, 0), -18, 0.90), "pot": ((0, 14, 0), 0, 0.84), "potato": ((0, 40, 0), 0, 0.72),
    "oat": ((0, 14, 0), 0, 0.74), "cloth": ((20, 42, 0), 0, 0.82), "stew": ((0, 36, 0), 0, 0.80),
    "porridge": ((0, 36, 0), 0, 0.80), "bandage": ((30, 36, 0), 0, 0.78), "antidote": ((0, 10, 0), 0, 0.74),
    "rod": ((-90, 0, 0), -42, 0.96), "worm": ((0, 46, 0), 0, 0.70), "crumbs": ((0, 50, 0), 0, 0.60),
    "fish": ((0, 78, 0), -20, 0.90), "roast_fish": ((0, 78, 0), -20, 0.92), "bear_hide": ((0, 74, 0), 0, 0.90),
    "wolf_pelt": ((0, 74, 0), 0, 0.84), "warg_pelt": ((0, 74, 0), 0, 0.90), "lion_pelt": ((0, 74, 0), 0, 0.88),
    "armor": ((180, 4, 0), 0, 0.84), "blanket": ((0, 10, 0), -14, 0.86), "yarrow": ((0, 8, 0), 0, 0.84),
    "dandelion": ((0, 12, 0), 0, 0.80),
    "porcini": ((30, 14, 0), 0, 0.72), "chanterelle": ((30, 18, 0), 0, 0.70), "fly_amanita": ((30, 12, 0), 0, 0.78),
    "panther_cap": ((30, 12, 0), 0, 0.78),
    "hemp": ((0, 8, 0), 0, 0.90), "duckweed": ((0, 60, 0), 0, 0.80), "moonshine": ((0, 40, 0), 0, 0.74),
    "moon_draught": ((0, 10, 0), 0, 0.80), "moon_ward": ((0, 10, 0), 0, 0.80), "thistle": ((0, 6, 0), 0, 0.88), "wild_garlic": ((0, 26, 0), 0, 0.82),
    "berries": ((0, 40, 0), 0, 0.60),
    "flare": ((-90, 0, 0), -42, 0.92), "burnt_stick": ((-90, 0, 0), -42, 0.92), "firestriker": ((0, 0, 0), 0, 0.66),
    "bottle": ((0, 8, 0), 0, 0.80),
    "knife": ((-90, 0, 0), -42, 0.92), "axe": ((-90, 0, 0), -52, 0.92), "bow": ((90, 0, 0), -24, 0.95),
    "arrow": ((-90, 0, 0), -42, 0.92), "apple": ((25, 22, 0), 0, 0.62), "bread": ((20, 32, 0), 0, 0.84),
    "herb": ((0, 12, 0), 0, 0.80), "mushroom": ((30, 14, 0), 0, 0.72), "raw_meat": ((0, 48, 0), -12, 0.84),
    "roast_meat": ((0, 48, 0), -12, 0.84), "potion": ((0, 10, 0), 0, 0.78), "pelt": ((0, 74, 0), 0, 0.80),
    "hide": ((0, 74, 0), 0, 0.86), "leather": ((0, 74, 0), 0, 0.80), "antlers": ((0, 8, 0), 0, 0.80), "coin": ((0, 58, 0), 0, 0.64),
    "amulet": ((0, 76, 0), 0, 0.80),
}
# (a rabbit stick runs along +Y, away from the viewer: shown end on it filled the slot with its thickness)
for _i in STICKS:
    ICON_POSE[_i] = ((-90, 0, 0), -38, 0.88)

_MESHES = {}
_NODES = {}


def item_mesh(key):
    if key not in _MESHES:
        _MESHES[key] = BUILDERS[key]()
    return _MESHES[key]


def item_node(key, skinned=False):
    """A shared GeomNode for an item model."""
    k = (key, skinned)
    if k not in _NODES:
        node = item_mesh(key).to_node("item_" + key, skinned=skinned)
        tool = file_tool(key)
        if tool is not None and tool.make_texture() is not None:
            # its own picture, on the GeomNode itself: it wins over the plain white the holders set
            from panda3d.core import TextureAttrib
            node.setAttrib(TextureAttrib.make(tool.make_texture()))
        _NODES[k] = node
    return _NODES[k]


def make_item(gfx, key, parent=None):
    """A NodePath showing an item with the world shader (rigid; the bow stays strung at rest)."""
    np_ = NodePath("item_" + key)              # every instance gets its own transform
    np_.attachNewNode(item_node(key))
    if parent is not None:
        np_.reparentTo(parent)
    np_.setShader(gfx.shaders.get("object"))
    np_.setTexture(gfx.tex.white)
    return np_


# the crossbow's string (tools/models/crossbow.py): where it is tied on the prod's tips, slack and spanned, and
# the nut that holds it spanned; where the bolt lies (its nock against the nut)
XBOW_TIP = ((0.343, 0.434, 0.024), (0.330, 0.400, 0.024))
XBOW_NUT = (0.0, 0.112, 0.027)
XBOW_TOP = 0.020


class CrossbowModel:
    """The crossbow with its string, slack or spanned (set_span), and a bolt on it (show_bolt)."""

    def __init__(self, gfx, parent=None):
        self.node = make_item(gfx, "crossbow", parent)
        seg = tube([(0, 0, 0), (0, 1, 0)], [0.0018, 0.0018], segs=4, color=(0.78, 0.74, 0.62, 1.0)).to_node("xbow_string")
        self.strings = [self.node.attachNewNode("string_%d" % k) for k in range(2)]
        for s in self.strings:
            s.attachNewNode(seg)
        self.bolt = make_item(gfx, "bolt", self.node)
        self.bolt.setPos(0.0, XBOW_NUT[1] + 0.004 - (ARROW_LENGTH - BOLT_LENGTH), XBOW_TOP + 0.0068)
        self.span = -1.0
        self.set_span(0.0)

    def set_span(self, t):
        """0: the string slack between the prod's tips; 1: drawn back into the nut (the prod bent)."""
        if abs(t - self.span) < 1e-4:
            return
        self.span = t
        (x0, y0, z0), (x1, y1, z1) = XBOW_TIP
        tx, ty, tz = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, z0 + (z1 - z0) * t
        mid = LPoint3f(0.0, y0 + (XBOW_NUT[1] - y0) * t, z0 + (XBOW_NUT[2] - z0) * t)
        for s, side in zip(self.strings, (-1.0, 1.0)):
            tip = LPoint3f(side * tx, ty, tz)
            s.setPos(tip)
            s.lookAt(mid)
            s.setScale(1.0, max((mid - tip).length(), 0.001), 1.0)

    def show_bolt(self, flag):
        if flag:
            self.bolt.show()
        else:
            self.bolt.hide()


class BowModel:
    """The bow with a string that follows the draw."""

    def __init__(self, gfx, parent=None, length=BOW_DRAW_LENGTH):
        self.node = NodePath("bow")
        self.length = length
        self.node.attachNewNode(item_node("bow", skinned=True))
        if parent is not None:
            self.node.reparentTo(parent)
        self.node.setShader(gfx.shaders.get("skinned"))
        self.node.setShaderInput("u_wound", gfx.no_wounds)      # (the wounds of the one who holds it are not the bow's)
        self.node.setTexture(gfx.tex.white)
        self.node.setTag("shadow", "skin")
        self.world = [LMatrix4f() for _ in range(BOW_SKEL.count)]
        self.bones = BOW_SKEL.new_bones()
        self.extra = {}                 # what was done to this bow, and shows: "backing", "string" -> node
        self.draw = -1.0
        self.set_draw(0.0)

    def set_upgrades(self, ups):
        """Show (or take away) the hide on the bow's back and the reinforced string."""
        for name, key in (("backing", "bow_backing"), ("string", "bow_cord")):
            if name in ups and name not in self.extra:
                self.extra[name] = self.node.attachNewNode(item_node(key, skinned=True))
            elif name not in ups and name in self.extra:
                self.extra.pop(name).removeNode()

    def set_draw(self, d):
        if abs(d - self.draw) < 1e-4:
            return
        self.draw = d
        bow_bones(d, self.world, self.bones, self.length)
        self.node.setShaderInput("bones", self.bones)
