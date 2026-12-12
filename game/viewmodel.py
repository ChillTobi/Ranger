"""First person arms, hands and weapons.

Both arms are skinned meshes with real fingers. A pose only says where each hand is and
how it is turned (in camera space: x right, y forward, z up); two-bone IK finds the elbow.
Hand frame: +Y from the wrist to the knuckles, +Z the back of the hand, the thumb on -X
(right hand) or +X (left hand)."""
import math

import numpy as np
from panda3d.core import (BitMask32, ColorBlendAttrib, NodePath, TransparencyAttrib,
                          LMatrix3f, LMatrix4f, LPoint3f, LQuaternionf, LVecBase3f, LVector3f,
                          OmniBoundingVolume, composeMatrix)

from .items import ARROW_LENGTH, BOMB_FUSE, LAUNCHER_AXIS_Z, LAUNCHER_MUZZLE, ROCKET_FUSE, FIREBOMB_RAG, BOW_NOCK_Z, BowModel, CrossbowModel, ROD_LENGTH, SLING_POUCH, bow_nock_y, make_item
from . import config as cfg
from .mathutil import clamp, damp, ease_in, ease_in_out, ease_out, mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_translate, smoothstep
from .meshgen import Mesh, card, ellipsoid, flame_cards, tube
from .skeleton import Skeleton

LU = 0.30           # upper arm
LF = 0.27           # forearm
WRIST_Y = LU + LF

SKIN = (0.86, 0.66, 0.52, 1.0)
SLEEVE = (0.20, 0.30, 0.17, 1.0)
BRACER = (0.30, 0.20, 0.13, 1.0)
STRAP = (0.17, 0.11, 0.07, 1.0)
GLOVE = (0.44, 0.31, 0.20, 1.0)

# finger: (name, knuckle (x, y, z), phalanx lengths, radius)
FINGERS = [
    ("index", (-0.031, 0.666, 0.000), (0.040, 0.025, 0.022), 0.0090),
    ("middle", (-0.010, 0.670, 0.002), (0.043, 0.028, 0.024), 0.0092),
    ("ring", (0.011, 0.666, 0.000), (0.039, 0.026, 0.022), 0.0087),
    ("pinky", (0.031, 0.655, -0.003), (0.030, 0.020, 0.019), 0.0078),
]
THUMB_BASE = (-0.031, 0.596, -0.010)
THUMB_DIR = (-0.56, 0.82, -0.10)
THUMB_LEN = (0.040, 0.031)

ONE = LVecBase3f(1, 1, 1)
ZERO = LVecBase3f(0, 0, 0)


def _norm(v):
    n = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    return (v[0] / n, v[1] / n, v[2] / n)


def _arm_joints(side):
    s = side
    td = _norm(THUMB_DIR)
    t1 = THUMB_BASE
    t2 = (t1[0] + td[0] * THUMB_LEN[0], t1[1] + td[1] * THUMB_LEN[0], t1[2] + td[2] * THUMB_LEN[0])
    joints = [("uarm", None, (0.0, 0.0, 0.0)), ("farm", "uarm", (0.0, LU, 0.0)), ("hand", "farm", (0.0, WRIST_Y, 0.0)),
              ("thumb1", "hand", (t1[0] * s, t1[1], t1[2])), ("thumb2", "thumb1", (t2[0] * s, t2[1], t2[2]))]
    for name, (x, y, z), lens, r in FINGERS:
        joints.append((name + "1", "hand", (x * s, y, z)))
        joints.append((name + "2", name + "1", (x * s, y + lens[0], z)))
        joints.append((name + "3", name + "2", (x * s, y + lens[0] + lens[1], z)))
    return joints


def _ring_skin(mesh, segs, rings):
    """rings: list of (joint a, joint b, weight of a) per ring of a tube; the cap follows the last."""
    n = len(rings)
    per = segs + 1
    for i, (a, b, w) in enumerate(rings):
        sl = slice(i * per, (i + 1) * per)
        mesh.skin[sl, 0] = a
        mesh.skin[sl, 1] = b
        mesh.skin[sl, 2] = w
    a, b, w = rings[-1]
    mesh.skin[n * per:, 0] = a
    mesh.skin[n * per:, 1] = b
    mesh.skin[n * per:, 2] = w


def build_arm():
    """The right arm in its bind pose: straight along +Y from the shoulder."""
    J = {name: i for i, (name, _, _) in enumerate(_arm_joints(1.0))}
    UA, FA, HA = J["uarm"], J["farm"], J["hand"]
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    # upper arm and forearm sleeve
    arm = tube([(0, -0.16, 0), (0, 0.0, 0), (0, 0.15, 0), (0, 0.26, 0), (0, 0.30, 0), (0, 0.34, 0), (0, 0.41, 0)],
               [(0.058, 0.056), (0.060, 0.058), (0.054, 0.052), (0.049, 0.047), (0.048, 0.046), (0.049, 0.047),
                (0.046, 0.043)], segs=10, cap_start=True, color=SLEEVE, frame_x=fx)
    y = arm.pos[:, 1]
    t = np.clip((y - 0.25) / 0.10, 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    arm.skin[:, 0] = FA
    arm.skin[:, 1] = UA
    arm.skin[:, 2] = t
    m.add_mesh(arm)
    # leather bracer with two straps
    br = tube([(0, 0.395, 0), (0, 0.41, 0), (0, 0.47, 0), (0, 0.535, 0), (0, 0.548, 0)],
              [(0.047, 0.044), (0.050, 0.047), (0.044, 0.040), (0.035, 0.029), (0.032, 0.026)], segs=10, color=BRACER,
              frame_x=fx, cap_start=True)
    br.set_skin(FA)
    m.add_mesh(br)
    for yy, rr in ((0.425, (0.0505, 0.0475)), (0.505, (0.0405, 0.0355))):
        st = tube([(0, yy - 0.009, 0), (0, yy + 0.009, 0)], [rr, (rr[0] - 0.002, rr[1] - 0.002)], segs=10, color=STRAP,
                  frame_x=fx)
        st.set_skin(FA)
        m.add_mesh(st)
        bk = tube([(0, yy - 0.007, rr[1] + 0.001), (0, yy + 0.007, rr[1] + 0.001)], [0.006, 0.006], segs=4,
                  cap_start=True, cap_end=True, color=(0.62, 0.55, 0.34, 1.0))
        bk.set_skin(FA)
        m.add_mesh(bk)
    # wrist and palm (a fingerless glove)
    wr = tube([(0, 0.540, 0), (0, 0.560, 0), (0, 0.578, 0)], [(0.030, 0.023), (0.028, 0.0205), (0.029, 0.019)],
              segs=10, color=SKIN, frame_x=fx)
    yw = wr.pos[:, 1]
    tw = np.clip((yw - 0.545) / 0.035, 0.0, 1.0)
    wr.skin[:, 0] = HA
    wr.skin[:, 1] = FA
    wr.skin[:, 2] = tw
    m.add_mesh(wr)
    palm = tube([(0, 0.572, -0.001), (0, 0.592, -0.002), (0, 0.625, -0.002), (0.0005, 0.655, -0.001),
                 (0.0005, 0.672, 0.0)],
                [(0.0295, 0.0195), (0.0365, 0.0180), (0.0425, 0.0160), (0.0445, 0.0135), (0.0435, 0.0115)], segs=10,
                cap_start=True, cap_end=True, color=SKIN, frame_x=fx)
    palm.set_skin(HA)
    m.add_mesh(palm)
    thenar = ellipsoid(0.0165, 0.029, 0.0145, 8, 5, SKIN, (-0.027, 0.606, -0.0125))
    thenar.set_skin(HA)
    m.add_mesh(thenar)
    wrap = tube([(0, 0.598, -0.002), (0, 0.612, -0.002), (0, 0.634, -0.002), (0, 0.646, -0.0015)],
                [(0.0385, 0.0190), (0.0420, 0.0186), (0.0448, 0.0172), (0.0452, 0.0158)], segs=10, color=GLOVE,
                frame_x=fx)
    wrap.set_skin(HA)
    m.add_mesh(wrap)
    for kx, ky, kz, kr in ((-0.031, 0.668, 0.006, 0.0105), (-0.010, 0.672, 0.008, 0.011), (0.011, 0.668, 0.006, 0.0102),
                           (0.031, 0.657, 0.003, 0.0092)):
        kn = ellipsoid(kr, kr * 1.1, kr * 0.8, 6, 4, SKIN, (kx, ky, kz))
        kn.set_skin(HA)
        m.add_mesh(kn)
    # fingers
    segs = 6
    for name, (x, yk, z), lens, r in FINGERS:
        j1, j2, j3 = J[name + "1"], J[name + "2"], J[name + "3"]
        y1 = yk
        y2 = yk + lens[0]
        y3 = y2 + lens[1]
        y4 = y3 + lens[2]
        pts = [(x, y1 - 0.006, z), (x, (y1 + y2) * 0.5, z), (x, y2, z), (x, (y2 + y3) * 0.5, z), (x, y3, z),
               (x, (y3 + y4) * 0.5, z), (x, y4 - 0.006, z), (x, y4, z)]
        radii = [r * 1.06, r * 1.0, r * 1.02, r * 0.94, r * 0.95, r * 0.88, r * 0.80, r * 0.42]
        f = tube(pts, radii, segs=segs, cap_end=True, color=SKIN, frame_x=fx)
        _ring_skin(f, segs, [(j1, HA, 0.55), (j1, j1, 1.0), (j2, j1, 0.5), (j2, j2, 1.0), (j3, j2, 0.5),
                             (j3, j3, 1.0), (j3, j3, 1.0), (j3, j3, 1.0)])
        m.add_mesh(f)
    # thumb
    td = np.array(_norm(THUMB_DIR))
    t1 = np.array(THUMB_BASE)
    t2 = t1 + td * THUMB_LEN[0]
    t3 = t2 + td * THUMB_LEN[1]
    pts = [t1 - td * 0.008, (t1 + t2) * 0.5, t2, (t2 + t3) * 0.5, t3 - td * 0.006, t3]
    radii = [0.0128, 0.0118, 0.0112, 0.0102, 0.0090, 0.0048]
    th = tube(pts, radii, segs=segs, cap_end=True, color=SKIN, frame_x=fx)
    _ring_skin(th, segs, [(J["thumb1"], HA, 0.6), (J["thumb1"], J["thumb1"], 1.0), (J["thumb2"], J["thumb1"], 0.5),
                          (J["thumb2"], J["thumb2"], 1.0), (J["thumb2"], J["thumb2"], 1.0),
                          (J["thumb2"], J["thumb2"], 1.0)])
    m.add_mesh(th)
    return m


_ARM_NODES = {}


ARM_FILE = "models/ranger_arm.glb"     # the arm made in Blender (tools/models/arms.py); without it, build_arm()


def _arm_node(side):
    if side not in _ARM_NODES:
        from .personfile import read
        mesh = read(ARM_FILE, {name: i for i, (name, _p, _q) in enumerate(_arm_joints(1.0))}) or build_arm()
        if side < 0:
            mesh.pos[:, 0] *= -1.0
            mesh.nrm[:, 0] *= -1.0
            mesh.tri = mesh.tri[:, ::-1].copy()
        _ARM_NODES[side] = mesh.to_node("arm_r" if side > 0 else "arm_l", skinned=True)
    return _ARM_NODES[side]


def _axes_mat(x, y, z, p):
    return LMatrix4f(x[0], x[1], x[2], 0.0, y[0], y[1], y[2], 0.0, z[0], z[1], z[2], 0.0, p[0], p[1], p[2], 1.0)


class HandPose:
    """Where a hand is: position, orientation, how far the fingers and the thumb are curled."""
    __slots__ = ("pos", "quat", "curl", "thumb")

    def __init__(self, pos, quat, curl=1.0, thumb=1.0):
        self.pos = LVector3f(*pos) if not isinstance(pos, LVector3f) else LVector3f(pos)
        self.quat = LQuaternionf(quat)
        self.curl = curl
        self.thumb = thumb

    def copy(self):
        return HandPose(self.pos, self.quat, self.curl, self.thumb)


def hand(side, pos, thumb_dir, knuckle_dir, curl=1.0, thumb=None):
    """A hand pose from two directions: where the thumb side of the fist points and where
    the knuckles point (made perpendicular)."""
    t = LVector3f(*thumb_dir)
    t.normalize()
    k = LVector3f(*knuckle_dir)
    k = k - t * k.dot(t)
    k.normalize()
    x = t * (-1.0 if side > 0 else 1.0)
    z = x.cross(k)
    q = LQuaternionf()
    q.setFromMatrix(LMatrix3f(x[0], x[1], x[2], k[0], k[1], k[2], z[0], z[1], z[2]))
    return HandPose(pos, q, curl, curl if thumb is None else thumb)


def mix_hand(a, b, t, out=None):
    if out is None:
        out = a.copy()
    out.pos = a.pos + (b.pos - a.pos) * t
    qa = a.quat
    qb = b.quat
    if qa.dot(qb) < 0.0:
        qb = qb * -1.0
    q = qa * (1.0 - t) + qb * t
    q.normalize()
    out.quat = q
    out.curl = a.curl + (b.curl - a.curl) * t
    out.thumb = a.thumb + (b.thumb - a.thumb) * t
    return out


class ViewArm:
    def __init__(self, gfx, parent, side):
        self.side = side
        self.skel = Skeleton(_arm_joints(side))
        self.node = parent.attachNewNode(_arm_node(side))
        self.node.setShader(gfx.shaders.get("skinned"))
        self.node.setTexture(gfx.tex.detail)
        self.node.node().setBounds(OmniBoundingVolume())
        self.node.node().setFinal(True)
        self.world = [LMatrix4f() for _ in range(self.skel.count)]
        self.bones = self.skel.new_bones()
        self.shoulder = LVector3f(0.19 * side, -0.04, -0.20)
        self.pole = LVector3f(0.62 * side, -0.30, -0.72)
        self._tmp = LMatrix4f()
        self._rot = LMatrix3f()
        self.J = self.skel.index

    def solve(self, pose, shoulder_shift=None):
        side = self.side
        W = pose.pos
        S = LVector3f(self.shoulder)
        if shoulder_shift is not None:
            S += shoulder_shift
        d = W - S
        dist = d.length()
        reach = LU + LF - 0.006
        if dist > reach:
            S = W - d * (reach / dist)
            d = W - S
            dist = reach
        elif dist < 0.16:
            S = W - (d / max(dist, 1e-5)) * 0.16
            d = W - S
            dist = 0.16
        dn = d / dist
        a = (LU * LU - LF * LF + dist * dist) / (2.0 * dist)
        h = math.sqrt(max(LU * LU - a * a, 0.0))
        p = self.pole - dn * self.pole.dot(dn)
        if p.lengthSquared() < 1e-8:
            p = LVector3f(side, 0, 0)
        p.normalize()
        E = S + dn * a + p * h
        pose.quat.extractToMatrix(self._rot)
        hx = self._rot.getRow(0)
        hy = self._rot.getRow(1)
        hz = self._rot.getRow(2)
        # upper arm
        uy = E - S
        uy.normalize()
        ux = uy.cross(LVector3f(0, 0, 1))
        if ux.lengthSquared() < 1e-6:
            ux = LVector3f(1, 0, 0)
        ux.normalize()
        uz = ux.cross(uy)
        # forearm: twists with the hand
        fy = W - E
        fy.normalize()
        fx = hx - fy * hx.dot(fy)
        if fx.lengthSquared() < 1e-6:
            fx = LVector3f(ux)
        fx.normalize()
        fz = fx.cross(fy)
        w = self.world
        w[0].assign(_axes_mat(ux, uy, uz, S))
        w[1].assign(_axes_mat(fx, fy, fz, E))
        w[2].assign(_axes_mat(hx, hy, hz, W))
        # fingers
        skel = self.skel
        off = skel.offset
        par = skel.parent
        c = pose.curl
        tc = pose.thumb
        J = self.J
        tmp = self._tmp
        hpr = LVecBase3f()
        for name, k1, k2, k3 in (("index", 74.0, 96.0, 62.0), ("middle", 78.0, 98.0, 64.0),
                                 ("ring", 80.0, 99.0, 66.0), ("pinky", 82.0, 100.0, 68.0)):
            j = J[name + "1"]
            for n, k in enumerate((k1, k2, k3)):
                hpr.set(0.0, -k * c, 0.0)
                composeMatrix(tmp, ONE, ZERO, hpr, off[j + n])
                w[j + n].assign(tmp * w[par[j + n]])
        j = J["thumb1"]
        hpr.set(-34.0 * tc * side, -18.0 * tc, -62.0 * tc * side)
        composeMatrix(tmp, ONE, ZERO, hpr, off[j])
        w[j].assign(tmp * w[par[j]])
        hpr.set(-46.0 * tc * side, 0.0, -20.0 * tc * side)
        composeMatrix(tmp, ONE, ZERO, hpr, off[j + 1])
        w[j + 1].assign(tmp * w[j])
        skel.skin(w, self.bones)
        self.node.setShaderInput("bones", self.bones)

    def hand_mat(self):
        return self.world[2]


# ====================================================================== grips
# weapon frame -> hand frame (rows: images of the weapon's X, Y, Z axes, then the position)
GRIP_R = LMatrix4f(0, 0, 1, 0, -1, 0, 0, 0, 0, -1, 0, 0, 0.004, 0.064, -0.031, 1)
# the pipe is held by its bowl, in the crook of the half curled fingers, the thumb against its side:
# the bowl opens to where the thumb points, the stem runs back past the heel of the hand to the mouth
PIPE_AT = (-0.030, 0.095, -0.036)       # where the bowl sits, in the hand's frame
PIPE_CURL = 0.60                        # how far the fingers close round it
# the bomb lies in the hand: its pot on the fingers, a little forward of the grip, the fuse up
GRIP_BOMB = LMatrix4f.scaleMat(0.72) * LMatrix4f.translateMat(0.0, 0.030, 0.022) * GRIP_R
GRIP_STONE = LMatrix4f.scaleMat(0.82) * LMatrix4f.translateMat(0.0, 0.028, 0.012) * GRIP_R
GRIP_PIPE = LMatrix4f(0, 0, 1, 0, 0, 1, 0, 0, -1, 0, 0, 0, PIPE_AT[0], PIPE_AT[1], PIPE_AT[2], 1)
# (the hand holds the bow below its middle, the grip's upper end at the top of the fist, so that the arrow,
# on the rest above the grip, lies on the fist (on the index finger and the thumb) and not above it)
BOW_HAND_UP = 0.076         # how much higher on the bow the hand holds it than it did (it held it too low)
GRIP_L_BOW = LMatrix4f(0, 0, -1, 0, 0, 1, 0, 0, 1, 0, 0, 0, 0.044 - BOW_HAND_UP, 0.066, -0.029, 1)
ARROW_REST_X = -0.017        # the arrow lies on the left side of the stave, on the rest above the grip
ARROW_REST_Z = BOW_NOCK_Z    # (not through the bow hand)


def place_nocked(node, draw):
    """The arrow on the bow: its nock on the string (in the bow's middle, x = 0), its shaft lying on the
    rest beside the stave (ARROW_REST_X): so it lies a little aslant, as a real one does (the user saw a gap
    between the nock and the string when it lay parallel to the bow, beside the string)."""
    y = bow_nock_y(draw, VIEW_DRAW_LENGTH)
    node.setPos(0.0, y, ARROW_REST_Z)
    node.setHpr(math.degrees(math.atan2(-ARROW_REST_X, -y)), 0.0, 0.0)
# where the string runs through the drawing hand, from the hand's middle towards its thumb side: between the
# index finger and the middle finger (FINGERS: index at 0.031, middle at 0.010 across the hand)
STRING_BELOW_INDEX = 0.5 * (-FINGERS[0][1][0] - FINGERS[1][1][0])
# how far the string comes back in the view at full draw: less than on the real bow, so that the drawing hand
# stops in front of the eye and is seen holding the arrow (the user's wish; at the bow's own length it
# came back to the eye itself, out of sight)
VIEW_DRAW_LENGTH = 0.36


# ====================================================================== poses
R, L = 1.0, -1.0


def _p(right, left):
    return {"r": right, "l": left}


def _fist_r(pos, kn=(-0.22, 0.90, 0.38), th=(-0.38, -0.25, 0.89)):
    return hand(R, pos, th, kn, 1.0)


def _fist_l(pos, kn=(0.22, 0.90, 0.38), th=(0.38, -0.25, 0.89)):
    return hand(L, pos, th, kn, 1.0)


def _bow_l(pos, th, kn):
    """The bow hand, BOW_HAND_UP further up the bow (along the thumb: the hand's X, the bow's length), so that
    with GRIP_L_BOW the bow itself stays where it was and the fist comes up under the arrow."""
    t = LVector3f(*th)
    t.normalize()
    return hand(L, tuple(LVector3f(*pos) + t * BOW_HAND_UP), th, kn)


REST_L = hand(L, (-0.25, 0.33, -0.30), (0.5, 0.5, 0.7), (0.2, 0.85, 0.3), 0.45, 0.3)
REST_R = hand(R, (0.25, 0.33, -0.30), (-0.5, 0.5, 0.7), (-0.2, 0.85, 0.3), 0.45, 0.3)

POSES = {
    "fist": {
        "idle": _p(_fist_r((0.195, 0.42, -0.185)), _fist_l((-0.195, 0.44, -0.185))),
        "sprint": _p(_fist_r((0.24, 0.37, -0.25), (-0.1, 0.9, 0.4)), _fist_l((-0.24, 0.37, -0.25), (0.1, 0.9, 0.4))),
        # LMB: right hook / cross
        "slash_a": _p(_fist_r((0.30, 0.27, -0.13), (-0.3, 0.75, 0.55), (-0.5, 0.2, 0.85)),
                      _fist_l((-0.17, 0.40, -0.15))),
        "slash_b": _p(_fist_r((-0.02, 0.74, -0.03), (-0.35, 0.93, 0.05), (-0.75, -0.25, 0.6)),
                      _fist_l((-0.20, 0.34, -0.20))),
        "slash_c": _p(_fist_r((-0.14, 0.58, -0.10), (-0.6, 0.78, 0.0), (-0.6, -0.4, 0.7)),
                      _fist_l((-0.20, 0.36, -0.20))),
        # RMB: straight left jab
        "stab_a": _p(_fist_r((0.21, 0.36, -0.17)), _fist_l((-0.19, 0.30, -0.15), (0.05, 0.9, 0.42))),
        "stab_b": _p(_fist_r((0.22, 0.34, -0.18)), _fist_l((-0.03, 0.78, -0.045), (0.1, 0.99, 0.05), (0.8, -0.1, 0.6))),
        "block": _p(_fist_r((0.105, 0.36, -0.035), (-0.12, 0.25, 0.96), (-0.9, 0.35, 0.1)),
                    _fist_l((-0.105, 0.38, -0.035), (0.12, 0.25, 0.96), (0.9, 0.35, 0.1))),
    },
    "knife": {
        "idle": _p(hand(R, (0.200, 0.46, -0.172), (-0.22, 0.68, 0.70), (-0.28, 0.64, -0.71)), REST_L),
        "sprint": _p(hand(R, (0.25, 0.37, -0.24), (-0.5, 0.82, 0.25), (0.2, 0.35, -0.9)), REST_L),
        "slash_a": _p(hand(R, (0.30, 0.38, -0.05), (0.55, 0.15, 0.82), (-0.35, 0.90, 0.25)), REST_L),
        "slash_b": _p(hand(R, (0.04, 0.62, -0.10), (-0.50, 0.80, 0.33), (-0.80, -0.40, -0.40)), REST_L),
        "slash_c": _p(hand(R, (-0.17, 0.50, -0.17), (-0.95, 0.28, 0.10), (-0.20, -0.75, -0.60)), REST_L),
        "stab_a": _p(hand(R, (0.25, 0.24, -0.15), (-0.05, 0.99, 0.12), (0.10, 0.10, -0.99)), REST_L),
        "stab_b": _p(hand(R, (0.06, 0.74, -0.075), (-0.06, 0.995, 0.06), (0.25, 0.05, -0.97)), REST_L),
        "block": _p(hand(R, (0.13, 0.46, -0.04), (-0.93, 0.10, 0.36), (-0.05, 0.99, 0.10)),
                    hand(L, (-0.17, 0.40, -0.13), (0.4, 0.3, 0.86), (0.2, 0.9, 0.3), 0.35, 0.2)),
    },
    "axe": {
        "idle": _p(hand(R, (0.225, 0.47, -0.185), (-0.20, 0.50, 0.84), (-0.34, 0.77, -0.54)), REST_L),
        "sprint": _p(hand(R, (0.26, 0.38, -0.25), (-0.45, 0.80, 0.40), (0.2, 0.45, -0.87)), REST_L),
        "slash_a": _p(hand(R, (0.31, 0.24, 0.07), (0.25, -0.50, 0.83), (0.0, 0.86, 0.51)), REST_L),
        "slash_b": _p(hand(R, (0.10, 0.56, -0.12), (-0.28, 0.84, 0.46), (-0.20, 0.42, -0.885)), REST_L),
        "slash_c": _p(hand(R, (-0.04, 0.58, -0.27), (-0.42, 0.85, -0.32), (-0.25, -0.45, -0.86)), REST_L),
        "stab_a": _p(hand(R, (0.25, 0.20, -0.20), (-0.04, 0.99, 0.14), (0.0, 0.14, -0.99)), REST_L),
        "stab_b": _p(hand(R, (0.13, 0.58, -0.15), (-0.08, 0.99, 0.10), (0.0, 0.10, -0.99)), REST_L),
        # the guard: the axe held across in the right hand, the free hand stays low
        "block": _p(hand(R, (0.16, 0.46, -0.07), (-0.985, 0.05, 0.16), (0.0, 0.97, 0.24)), REST_L),
        # the back-hand slash, from left to right
        "slash2_a": _p(hand(R, (-0.10, 0.34, 0.06), (-0.45, -0.40, 0.80), (0.25, 0.86, 0.45)), REST_L),
        "slash2_b": _p(hand(R, (0.10, 0.58, -0.10), (0.10, 0.86, 0.50), (0.45, 0.35, -0.82)), REST_L),
        "slash2_c": _p(hand(R, (0.33, 0.48, -0.25), (0.30, 0.88, -0.36), (0.60, -0.40, -0.69)), REST_L),
        # drawn back for the heavy blow
        "charge": _p(hand(R, (0.29, 0.33, 0.03), (0.34, -0.38, 0.86), (0.0, 0.90, 0.44)), REST_L),
    },
    "bow": {
        # carried low on the right and canted; drawn, it comes to the middle, a little low so that the arm does not hide the mark, and stands upright (the bow
        # hand's poses are where the bow is: _bow_l moves the hand up it, so that the bow stays where it was)
        "idle": _p(REST_R, _bow_l((0.13, 0.52, -0.20), (0.74, 0.10, 0.66), (0.06, 0.98, 0.12))),
        "sprint": _p(REST_R, _bow_l((0.06, 0.44, -0.26), (0.86, 0.15, 0.48), (0.04, 0.96, 0.28))),
        "draw": _p(REST_R, _bow_l((0.035, 0.66, -0.155), (0.05, 0.03, 0.998), (-0.106, 0.993, 0.045))),
        "block": _p(REST_R, _bow_l((0.13, 0.52, -0.20), (0.74, 0.10, 0.66), (0.06, 0.98, 0.12))),
    },
}

POSES["flare"] = POSES["axe"]          # the flare is held and swung like the axe
POSES["pick"] = POSES["axe"]           # (and so is the pick)
# flint and steel: the flint in the left hand, the steel struck down along it with the right
_FLINT = hand(L, (-0.07, 0.44, -0.165), (0.45, 0.35, 0.82), (0.25, 0.92, 0.30), 0.9, 0.9)
_STEEL_UP = hand(R, (0.10, 0.43, -0.07), (-0.55, 0.30, 0.78), (-0.25, 0.92, -0.30))
_STEEL_DOWN = hand(R, (0.02, 0.45, -0.20), (-0.60, 0.55, 0.58), (-0.20, 0.60, -0.77))
_STEEL_REST = hand(R, (0.09, 0.44, -0.13), (-0.55, 0.35, 0.76), (-0.25, 0.90, -0.36))
POSES["striker"] = {
    "idle": _p(_STEEL_REST, _FLINT), "sprint": _p(REST_R, REST_L), "block": _p(_STEEL_REST, _FLINT),
    "slash_a": _p(_STEEL_UP, _FLINT), "slash_b": _p(_STEEL_DOWN, _FLINT), "slash_c": _p(_STEEL_DOWN, _FLINT),
}

# the fishing rod: carried pointing forward and up; the cast swings it back over the shoulder and
# flicks it out ("slash"); while the line is out it is held a little lower ("block")
POSES["rod"] = {
    "idle": _p(hand(R, (0.20, 0.44, -0.21), (-0.10, 0.85, 0.52), (-0.25, 0.50, -0.83)), REST_L),
    "sprint": _p(hand(R, (0.25, 0.37, -0.25), (-0.30, 0.90, 0.30), (0.10, 0.30, -0.95)), REST_L),
    "slash_a": _p(hand(R, (0.27, 0.30, -0.02), (0.05, -0.30, 0.95), (-0.20, 0.93, 0.30)), REST_L),
    "slash_b": _p(hand(R, (0.17, 0.56, -0.15), (-0.08, 0.96, 0.26), (-0.20, 0.25, -0.94)), REST_L),
    "slash_c": _p(hand(R, (0.17, 0.58, -0.19), (-0.08, 0.99, 0.10), (-0.20, 0.10, -0.97)), REST_L),
    "block": _p(hand(R, (0.19, 0.50, -0.20), (-0.07, 0.93, 0.36), (-0.25, 0.36, -0.90)), REST_L),
}

def pipe_hand(bowl, up, stem):
    """The right hand with the pipe in it: where the bowl is (in the arms' space), which way it opens,
    and where its stem points."""
    u = LVector3f(*up)
    u.normalize()
    s = LVector3f(*stem)
    s = s - u * s.dot(u)
    s.normalize()
    hx, hy = u * -1.0, s * -1.0
    hz = hx.cross(hy)
    w = LVector3f(*bowl) - (hx * PIPE_AT[0] + hy * PIPE_AT[1] + hz * PIPE_AT[2])
    return hand(R, (w[0], w[1], w[2]), (u[0], u[1], u[2]), (hy[0], hy[1], hy[2]), PIPE_CURL, 0.05)


# the pipe: carried low in the right hand; a draw brings it to the mouth (under the eyes) and tips
# the bowl towards the eye, so that the leaf is seen to glow; then it sinks again while the smoke is
# blown out. (PIPE_BOWL: where the bowl is in each of these, for whoever wants to know.)
PIPE_BOWL = {"low": (0.105, 0.500, -0.135), "up": (0.010, 0.330, -0.105), "look": (0.010, 0.315, -0.118)}
_PIPE_LOW = pipe_hand(PIPE_BOWL["low"], (-0.10, 0.05, 0.99), (0.50, -0.85, -0.12))
_PIPE_UP = pipe_hand(PIPE_BOWL["up"], (-0.05, 0.06, 0.99), (0.04, -0.99, 0.10))
_PIPE_LOOK = pipe_hand(PIPE_BOWL["look"], (-0.03, -0.66, 0.75), (0.04, -0.75, -0.66))
POSES["pipe"] = {
    "idle": _p(_PIPE_LOW, REST_L), "sprint": _p(REST_R, REST_L), "block": _p(_PIPE_LOW, REST_L),
    "slash_a": _p(_PIPE_UP, REST_L), "slash_b": _p(_PIPE_LOOK, REST_L), "slash_c": _p(_PIPE_LOW, REST_L),
}

# the rabbit stick: held and swung like the axe; for a throw the arm is drawn back to the right ("aim")
# and sweeps across, letting go as it passes the middle
POSES["stick"] = dict(POSES["axe"])
POSES["stick"]["aim"] = POSES["axe"]["slash_a"]
POSES["stick"]["idle"] = POSES["knife"]["idle"]       # (carried forward, not raised like the axe)
POSES["stick"]["sprint"] = POSES["knife"]["sprint"]
POSES["musket"] = dict(POSES["knife"])                 # (the hands go where the musket is: see MUSKET_VIEW)
POSES["launcher"] = dict(POSES["knife"])               # (the right hand goes where the tube is: see LAUNCH_VIEW)
POSES["monocular"] = dict(POSES["knife"])              # (the hand goes where the monocular is: see MONO_VIEW)
# the bomb: carried in the hand like the rabbit stick and thrown the same way
POSES["bomb"] = dict(POSES["stick"])
# ... but held up at the right, well in view, while its fuse burns and the throw is aimed
POSES["bomb"]["aim"] = _p(hand(R, (0.235, 0.38, -0.085), (-0.15, 0.35, 0.92), (-0.20, 0.90, -0.35)), REST_L)
POSES["firebomb"] = POSES["bomb"]          # (the incendiary bomb: the same)
# the stone: held and thrown like the bomb; the left button smashes with it as the rabbit stick strikes
POSES["stone"] = dict(POSES["bomb"])
# the sling: it hangs from the right fist as the bomb is carried; whirled, the fist is raised over the
# right shoulder (and goes round in a small circle, see SLING_WHIRL), then comes through for the loose as a
# throw does; the left button lashes out with it as the rabbit stick strikes
POSES["sling"] = dict(POSES["bomb"])
POSES["sling"]["aim"] = _p(hand(R, (0.22, 0.36, -0.02), (-0.10, 0.25, 0.96), (-0.15, 0.95, -0.25)), REST_L)
# the sling whirled: the plane it goes round in (its normal: up, tipped forward so that the pouch passes
# low in front of the eyes and the cords flash through the view), how often it goes round is the player's
# (stats.SLING), and the circle the fist itself makes
SLING_WHIRL = dict(normal=(-0.22, 0.45, 0.87), fist=0.045)

# the throwing spear: carried low at the right side, its point forward; the left button thrusts it straight
# out; the guard holds it across. For a throw it is drawn back over the shoulder, the point forward and a
# little up ("aim"), then the arm comes through ("slash_b") and follows on down ("slash_c")
_SPEAR_IDLE = hand(R, (0.21, 0.40, -0.21), (-0.06, 0.97, 0.20), (0.25, 0.10, -0.96))
POSES["spear"] = {
    "idle": _p(_SPEAR_IDLE, REST_L),
    "sprint": _p(hand(R, (0.25, 0.34, -0.26), (-0.04, 0.90, -0.42), (0.30, 0.35, -0.89)), REST_L),
    "stab_a": _p(hand(R, (0.24, 0.24, -0.17), (-0.05, 0.99, 0.10), (0.25, 0.05, -0.97)), REST_L),
    "stab_b": _p(hand(R, (0.09, 0.80, -0.10), (-0.07, 0.995, 0.06), (0.25, 0.05, -0.97)), REST_L),
    "block": _p(hand(R, (0.16, 0.44, -0.08), (-0.985, 0.05, 0.16), (0.0, 0.97, 0.24)), REST_L),
    "aim": _p(hand(R, (0.25, 0.17, -0.03), (-0.10, 0.985, 0.08), (0.35, 0.0, 0.94)),
              hand(L, (-0.22, 0.42, -0.24), (0.5, 0.5, 0.7), (0.2, 0.85, 0.3), 0.55, 0.3)),
    "slash_a": _p(hand(R, (0.25, 0.17, -0.03), (-0.10, 0.985, 0.08), (0.35, 0.0, 0.94)), REST_L),
    "slash_b": _p(hand(R, (0.12, 0.66, 0.0), (-0.05, 0.99, -0.05), (0.30, 0.0, 0.95)), REST_L),
    "slash_c": _p(hand(R, (0.05, 0.58, -0.22), (-0.10, 0.80, -0.59), (0.30, 0.50, 0.81)), REST_L),
}

# the crossbow: where it is in the arms' space (position; heading, pitch, roll) carried ready, aimed (the
# eye looks along the top of its stock), tipped nose down to span it (the foot in the stirrup), and lowered for
# a sprint. The hands go where it is: the right on its grip (GRIP_R), the left under the fore-stock at
# XBOW_LEFT (crossbow frame)
XBOW_VIEW = dict(
    idle=((0.15, 0.44, -0.235), (4.0, 4.0, -8.0)),
    aim=((0.0, 0.30, -0.150), (0.0, 3.5, 0.0)),
    span=((0.12, 0.52, -0.300), (14.0, -24.0, -16.0)),
    sprint=((0.20, 0.28, -0.30), (16.0, -16.0, -22.0)),
)
XBOW_LEFT = (0.0, 0.265, -0.010)
POSES["crossbow"] = {"idle": _p(REST_R, REST_L), "sprint": _p(REST_R, REST_L), "block": _p(REST_R, REST_L)}


def _xbow_hands(m):
    """The hands on the crossbow placed by matrix m: the right in its grip, the left under the fore-stock."""
    inv = LMatrix4f(GRIP_R)
    inv.invertInPlace()
    h = inv * m
    q = LQuaternionf()
    q.setFromMatrix(h.getUpper3())
    right = HandPose(LVector3f(h.getRow3(3)), q, 1.0, 1.0)
    fwd, up, side = m.xformVec(LVector3f(0, 1, 0)), m.xformVec(LVector3f(0, 0, 1)), m.xformVec(LVector3f(1, 0, 0))
    t = fwd * 0.9 + up * 0.15
    t.normalize()
    k = up * -0.96 - side * 0.25
    k = k - t * k.dot(t)
    k.normalize()
    p = LVector3f(m.xformPoint(LPoint3f(*XBOW_LEFT)))
    # (the fist round the fore-stock, its knuckles down and out: it holds it from below. It was put 6 cm
    # against the knuckles, which set it on top of the stock and laid the forearm over it)
    pos = p + k * 0.012
    return right, hand(L, pos, t, k, 0.85, 0.7)


# attack animations: (time 0..1, pose name, easing into this key)
ANIMS = {
    "slash": [(0.0, "idle", None), (0.36, "slash_a", ease_out), (0.56, "slash_b", ease_in), (0.72, "slash_c", ease_out),
              (1.0, "idle", ease_in_out)],
    "stab": [(0.0, "idle", None), (0.34, "stab_a", ease_out), (0.52, "stab_b", ease_in), (0.66, "stab_b", None),
             (1.0, "idle", ease_in_out)],
    # the second of two quick slashes comes back the other way (weapons without it use "slash")
    "slash2": [(0.0, "idle", None), (0.36, "slash2_a", ease_out), (0.56, "slash2_b", ease_in),
               (0.72, "slash2_c", ease_out), (1.0, "idle", ease_in_out)],
    # the heavy blow starts from the drawn-back axe and takes long to recover from
    "heavy": [(0.0, "charge", None), (0.30, "slash_b", ease_in), (0.44, "slash_c", ease_out), (0.62, "slash_c", None),
              (1.0, "idle", ease_in_out)],
    # a throw of the rabbit stick, from the drawn-back arm (it lets go at 0.28, see STICK["release"])
    "throw": [(0.0, "aim", None), (0.28, "slash_b", ease_in), (0.48, "slash_c", ease_out), (1.0, "idle", ease_in_out)],
    # a draw at the pipe: up to the mouth, the bowl tipped to the eye while he draws, and down again
    "puff": [(0.0, "idle", None), (0.28, "slash_a", ease_out), (0.40, "slash_b", ease_in_out), (0.60, "slash_b", None),
             (0.76, "slash_c", ease_in_out), (1.0, "idle", ease_in_out)],
}
PUFF_GLOW = (0.30, 0.42, 0.57, 0.66)    # the leaf glows: from, full from, full until, gone (of the draw)
# a shield strapped to the left forearm (the arm runs along the back of it, the hand in the grip): where
# the left hand is, carried low at the side and held up with the guard, and where the face of the shield
# then looks. With the guard the arm comes across before the body and the shield turns in, its face
# from the side round to the front and a little over to the right.
SHIELD_ARM = dict(
    carry=((-0.27, 0.34, -0.40), (-1.0, 0.25, 0.05)),
    guard=((0.03, 0.42, -0.11), (0.35, 1.0, 0.06)),
)
# (a bigger shield is held further out and more to the left: the eye looks past its right edge)
SHIELD_GUARD = {"shield_buckler": (0.03, 0.42, -0.11), "shield_round": (-0.15, 0.56, -0.33),
                "shield_kite": (-0.13, 0.56, -0.41)}
SHIELD_ALONG = {"shield_buckler": 0.06, "shield_round": 0.11, "shield_kite": 0.11}   # hand to the middle
SHIELD_OFF = {"shield_buckler": 0.040, "shield_round": 0.044, "shield_kite": 0.046}   # forearm to the board
SHIELDS_SEEN = tuple(SHIELD_ALONG)
# the musket in the arms' space: where its wrist (the right hand's grip) is, and its turn (h, p, r): at the
# hip, at the shoulder with the eye along the sights, and stood up before him to be loaded. Where the
# hands hold it, in its own frame: the right at the wrist, the left under the fore-end.
MUSKET_VIEW = dict(hip=((0.19, 0.30, -0.27), (11.0, 7.0, -14.0)), aim=((0.0, 0.27, -0.060), (0.0, 0.0, 0.0)),
                   load=((0.12, 0.40, -0.66), (8.0, 64.0, -14.0)))
MUSKET_HANDS = dict(right=(0.0, -0.025, -0.020), left=(0.0, 0.40, -0.005), load_left=(0.0, 0.30, -0.005))
# the monocular in the arms' space, the middle of its wrap and its turn (h, p, r): held low at the right, and
# at the eye (its eyepiece just before it). The hand holds it round the wrap, a little behind and below.
MONO_VIEW = dict(low=((0.13, 0.36, -0.14), (-16.0, 10.0, 0.0)), eye=((0.0, 0.12, 0.0), (0.0, 0.0, 0.0)))
MONO_HAND = (0.0, -0.012, -0.030)
# the rocket tube in the arms' space, its grip and its turn (h, p, r): carried low at the right, the muzzle a
# little down, and up on the right shoulder, the eye looking past it. One hand only, the right, on the grip.
LAUNCH_VIEW = dict(low=((0.21, 0.30, -0.27), (6.0, -4.0, -8.0)), aim=((0.085, 0.38, -0.137), (-1.5, 0.6, 0.0)))
LAUNCH_HAND = (0.0, 0.0, -0.012)
# the rocket in the tube: its stick inside, the fuse just out of the muzzle, the head before it
LAUNCH_ROCKET_Y = LAUNCHER_MUZZLE - ROCKET_FUSE[2] + 0.03


class ViewModel:
    """The player's arms as seen through their own eyes."""

    def __init__(self, gfx):
        self.gfx = gfx
        self.root = gfx.vm_root.attachNewNode("arms")
        self.right = ViewArm(gfx, self.root, R)
        self.left = ViewArm(gfx, self.root, L)
        self.models = {"knife": make_item(gfx, "knife", self.root), "axe": make_item(gfx, "axe", self.root),
                       "pick": make_item(gfx, "pick", self.root),
                       "flare": make_item(gfx, "flare", self.root),
                       "steel": make_item(gfx, "steel", self.root), "flint": make_item(gfx, "flint", self.root),
                       "burnt_stick": make_item(gfx, "burnt_stick", self.root),
                       "rod": make_item(gfx, "rod", self.root), "pipe": make_item(gfx, "pipe", self.root),
                       "rabbit_stick": make_item(gfx, "rabbit_stick", self.root),
                       "hide_stick": make_item(gfx, "hide_stick", self.root),
                       "javelin": make_item(gfx, "javelin", self.root), "bomb": make_item(gfx, "bomb", self.root),
                       "firebomb": make_item(gfx, "firebomb", self.root), "stone": make_item(gfx, "stone", self.root),
                       "sling": make_item(gfx, "sling", self.root)}
        self.sling_stone = make_item(gfx, "stone", self.models["sling"])        # (the stone in its pouch)
        self.sling_stone.setPos(*SLING_POUCH)
        self.sling_stone.setScale(0.8)
        self.shields = {k: make_item(gfx, k, self.root) for k in SHIELDS_SEEN}
        self.musket = make_item(gfx, "musket", self.root)
        self.mono = make_item(gfx, "monocular", self.root)
        self.launcher = make_item(gfx, "launcher", self.root)
        self.launch_rocket = make_item(gfx, "rocket", self.launcher)
        self.launch_rocket.setPosHpr(0.0, LAUNCH_ROCKET_Y, LAUNCHER_AXIS_Z, 0.0, -90.0, 0.0)
        self.launch_aim = 0.0               # 0 carried .. 1 at the shoulder (set by the player)
        self.launch_lit = False             # the fuse of the rocket in it burns
        self.launch_loaded = False          # a rocket sits in it
        self.mono_up = 0.0                  # 0 held low .. 1 at the eye
        self.musket_aim = 0.0               # 0 at the hip .. 1 at the shoulder
        self.musket_load = -1.0             # how far the loading is (0 .. 1), -1 when he does not load
        self.load_w = 0.0                   # (eases into the pose for loading)
        self.xbow = CrossbowModel(gfx, self.root)
        self.xbow.node.hide()
        self.xbow_span = 0.0                # 0 slack .. 1 spanned (set by the player)
        self.xbow_bolt = False              # a bolt lies on it
        self.xbow_at = None                 # where it is now: [position, hpr]
        self.shield = None                  # the shield on the left arm (None: none, or not with this weapon)
        self.guard = 0.0                    # 0 carried low .. 1 held up
        self.stick_key = "rabbit_stick"     # which rabbit stick is in the hand: bound with hide or not
        self.stick_out = False              # it has left the hand (thrown) and the next is not there yet
        self.spear_out = False              # (the same for the throwing spear)
        self.bomb_out = False               # (and for the bomb)
        self.stone_out = False              # (and for the stone)
        self.sling_whirl = False            # the sling is whirled round (set by the player)
        self.sling_turn = 0.0               # how many times it has gone round
        self.sling_loaded = False           # a stone lies in its pouch
        self.sling_w = 0.0                  # (eases from hanging into the whirl and back)
        self.sling_at = LVector3f(0.0, 0.0, -1.0)      # which way it points from the fist now
        self.bomb_lit = False               # the fuse of the bomb in the hand burns
        # the fishing line: a thread from the tip of the rod to the float
        self.line = self.root.attachNewNode(tube([(0, 0, 0), (0, 1, 0)], [0.0011, 0.0011], segs=4,
                                                 color=(0.86, 0.85, 0.78, 1.0)).to_node("fishing_line"))
        self.line.setShader(gfx.shaders.get("object"))
        self.line.setTexture(gfx.tex.white)
        self.line.node().setBounds(OmniBoundingVolume())
        self.line.node().setFinal(True)
        self.line.hide()
        self.line_to = None             # where the line ends, in the arms' own space (None: no line out)
        # the flame on the head of the flare: layered, turned to face the eye each frame (see update)
        flames = flame_cards(0.17, 0.30, seed=0.4, depth=0.016)
        # the leaf in the pipe glows at a draw: a red glow that lies on it, and a paler one over the bowl
        glow = Mesh()
        for size, z, col in ((0.030, 0.0, (1.0, 0.36, 0.06, 1.0)), (0.017, 0.001, (1.0, 0.78, 0.36, 1.0)),
                             (0.062, 0.0085, (1.0, 0.42, 0.10, 0.30))):
            c = card(size, size, col, pivot_bottom=False)
            c.transform(mat_chain(mat_translate(0.0, 0.0, z), mat_rot_x(-90.0)))
            glow.add_mesh(c)
        self.ember = self.models["pipe"].attachNewNode(glow.to_node("pipe_glow"))
        self.ember.setPos(0.0, 0.0, 0.0235)
        self.ember.setShader(gfx.shaders.get("sprite_glow"))
        self.ember.setTexture(gfx.tex.dot, 1)
        self.ember.setTwoSided(True)
        self.ember.setTransparency(TransparencyAttrib.MAlpha)
        self.ember.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                                   ColorBlendAttrib.OOne))
        self.ember.setDepthWrite(False)
        self.ember.setBin("fixed", 20)
        self.ember.hide()
        self.pipe_glow = 0.0            # 0 .. 1: how hard the ranger draws at his pipe
        self.flame_at = self.models["flare"].attachNewNode("flare_flame_at")
        self.flame_at.setPos(0.0, 0.385, 0.0)                               # the middle of the wound head
        self.flame = self.flame_at.attachNewNode(flames.to_node("flare_flame"))
        self.flame.setShader(gfx.shaders.get("flame"))
        self.flame.setTwoSided(True)
        self.flame.setTransparency(TransparencyAttrib.MAlpha)
        self.flame.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                                   ColorBlendAttrib.OOne))
        self.flame.setDepthWrite(False)
        self.flame.setBin("fixed", 20)
        self.flame.hide(BitMask32(cfg.MASK_SHADOW))
        self.flame.hide()
        self.flare_key = "flare"        # which stick is in the hand: "flare" or "burnt_stick"
        self.flare_lit = False
        self.bow = BowModel(gfx, self.root, VIEW_DRAW_LENGTH)
        self.eye = gfx.vm_cam
        self.arrows = {"arrow": make_item(gfx, "arrow", self.bow.node), "fire_arrow": make_item(gfx, "fire_arrow", self.bow.node),
                       "blunt_arrow": make_item(gfx, "blunt_arrow", self.bow.node),
                       "bodkin": make_item(gfx, "bodkin", self.bow.node)}
        self.arrow = self.arrows["arrow"]
        self.arrow_kind = "arrow"       # the kind of arrow on the string
        self.arrow_lit = False          # a fire arrow burns once the bow is drawn
        for a in self.arrows.values():
            place_nocked(a, 0.0)
            a.hide()
        # the flame on the head of a fire arrow: layered tongues of fire turned to face the eye each frame
        # (see update), so that no edge of a card is ever seen
        fl = flame_cards(0.12, 0.25, seed=0.0, depth=0.012)
        self.arrow_flame_at = self.arrows["fire_arrow"].attachNewNode("arrow_flame_at")
        self.arrow_flame_at.setPos(0.0, ARROW_LENGTH - 0.072, 0.0)          # the middle of the wrap
        self.arrow_flame = self.arrow_flame_at.attachNewNode(fl.to_node("arrow_flame"))
        self.arrow_flame.setShader(gfx.shaders.get("flame"))
        self.arrow_flame.setTwoSided(True)
        self.arrow_flame.setTransparency(TransparencyAttrib.MAlpha)
        self.arrow_flame.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                                         ColorBlendAttrib.OOne))
        self.arrow_flame.setDepthWrite(False)
        self.arrow_flame.setBin("fixed", 20)
        self.arrow_flame.hide()
        # the burning fuse of the bomb: a small sputtering flame, and a glow round it
        fl = flame_cards(0.022, 0.040, seed=0.7, depth=0.004)
        self.fuse_at = self.models["bomb"].attachNewNode("fuse_at")
        self.fuse_at.setPos(*BOMB_FUSE)
        self.fuse_flame = self.fuse_at.attachNewNode(fl.to_node("fuse_flame"))
        self.fuse_flame.setShader(gfx.shaders.get("flame"))
        glow = card(0.06, 0.06, (1.0, 0.62, 0.20, 0.55), pivot_bottom=False)
        self.fuse_glow = self.fuse_at.attachNewNode(glow.to_node("fuse_glow"))
        self.fuse_glow.setShader(gfx.shaders.get("sprite_glow"))
        self.fuse_glow.setTexture(gfx.tex.dot, 1)
        for n in (self.fuse_flame, self.fuse_glow):
            n.setTwoSided(True)
            n.setTransparency(TransparencyAttrib.MAlpha)
            n.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                              ColorBlendAttrib.OOne))
            n.setDepthWrite(False)
            n.setBin("fixed", 21)
        self.fuse_at.hide()
        # the burning rag of the incendiary bomb: a bigger flame
        self.rag_at = self.models["firebomb"].attachNewNode("rag_at")
        self.rag_at.setPos(*FIREBOMB_RAG)
        self.rag_flame = self.rag_at.attachNewNode(flame_cards(0.034, 0.075, seed=1.3, depth=0.006).to_node("rag_flame"))
        self.rag_flame.setShader(gfx.shaders.get("flame"))
        glow = card(0.10, 0.10, (1.0, 0.58, 0.18, 0.55), pivot_bottom=False)
        self.rag_glow = self.rag_at.attachNewNode(glow.to_node("rag_glow"))
        self.rag_glow.setShader(gfx.shaders.get("sprite_glow"))
        self.rag_glow.setTexture(gfx.tex.dot, 1)
        for n in (self.rag_flame, self.rag_glow):
            n.setTwoSided(True)
            n.setTransparency(TransparencyAttrib.MAlpha)
            n.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                              ColorBlendAttrib.OOne))
            n.setDepthWrite(False)
            n.setBin("fixed", 21)
        self.rag_at.hide()
        # the fuse of the rocket in the tube: the same small flame as the bomb's
        self.lfuse_at = self.launch_rocket.attachNewNode("lfuse_at")
        self.lfuse_at.setPos(*ROCKET_FUSE)
        self.lfuse_flame = self.lfuse_at.attachNewNode(fl.to_node("lfuse_flame"))
        self.lfuse_flame.setShader(gfx.shaders.get("flame"))
        glow = card(0.06, 0.06, (1.0, 0.62, 0.20, 0.55), pivot_bottom=False)
        self.lfuse_glow = self.lfuse_at.attachNewNode(glow.to_node("lfuse_glow"))
        self.lfuse_glow.setShader(gfx.shaders.get("sprite_glow"))
        self.lfuse_glow.setTexture(gfx.tex.dot, 1)
        for n in (self.lfuse_flame, self.lfuse_glow):
            n.setTwoSided(True)
            n.setTransparency(TransparencyAttrib.MAlpha)
            n.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                              ColorBlendAttrib.OOne))
            n.setDepthWrite(False)
            n.setBin("fixed", 21)
        self.lfuse_at.hide()
        for n in (list(self.models.values()) + list(self.shields.values()) +
                  [self.bow.node, self.musket, self.mono, self.launcher]):
            n.node().setBounds(OmniBoundingVolume())
            n.node().setFinal(True)
            n.hide()
        self.weapon = "fist"
        self.shown = "fist"
        self.raise_t = 1.0            # 0 lowered out of view .. 1 ready
        self.cur_r = POSES["fist"]["idle"]["r"].copy()
        self.cur_l = POSES["fist"]["idle"]["l"].copy()
        self._tr = self.cur_r.copy()
        self._tl = self.cur_l.copy()
        self.sway_x = 0.0
        self.sway_z = 0.0
        self.kick = 0.0
        self.time = 0.0
        self.sprint_w = 0.0
        self.visible = True
        self._first = True

    def set_visible(self, flag):
        if flag != self.visible:
            self.visible = flag
            if flag:
                self.root.show()
            else:
                self.root.hide()

    def _show_weapon(self, weapon):
        self.shown = weapon
        key = self.flare_key if weapon == "flare" else (self.stick_key if weapon == "stick" else
                                                        ("javelin" if weapon == "spear" else weapon))
        for k, n in self.models.items():
            if k == key or (weapon == "striker" and k in ("steel", "flint")):
                n.show()
            else:
                n.hide()
        if weapon == "bow":
            self.bow.node.show()
        else:
            self.bow.node.hide()
        if weapon == "musket":
            self.musket.show()
        else:
            self.musket.hide()
        if weapon == "launcher":
            self.launcher.show()
        else:
            self.launcher.hide()
        if weapon == "monocular":
            self.mono.show()
        else:
            self.mono.hide()
        if weapon == "crossbow":
            self.xbow.node.show()
        else:
            self.xbow.node.hide()

    def _eval(self, weapon, state, t, draw):
        """Target hand poses for a weapon state."""
        table = POSES[weapon]
        tr, tl = self._tr, self._tl
        if state == "slash2" and "slash2_a" not in table:
            state = "slash"
        if weapon == "pipe" and state == "slash":
            state = "puff"
        if state in ("charge", "aim"):
            a = table.get(state, table["idle"])
            mix_hand(a["r"], a["r"], 0.0, tr)
            mix_hand(a["l"], a["l"], 0.0, tl)
            return tr, tl
        if state in ANIMS:
            keys = ANIMS[state]
            prev = keys[0]
            for key in keys[1:]:
                if t <= key[0]:
                    k = (t - prev[0]) / max(key[0] - prev[0], 1e-5)
                    if key[2] is not None:
                        k = key[2](k)
                    a = table[prev[1]]
                    b = table[key[1]]
                    mix_hand(a["r"], b["r"], k, tr)
                    mix_hand(a["l"], b["l"], k, tl)
                    return tr, tl
                prev = key
            a = table["idle"]
        elif state == "block":
            a = table["block"]
        elif weapon == "bow" and draw > 0.001:
            d = ease_out(clamp(draw / 0.55, 0.0, 1.0))
            mix_hand(table["idle"]["l"], table["draw"]["l"], d, tl)
            tr.pos = LVector3f(table["idle"]["r"].pos)
            tr.quat = LQuaternionf(table["idle"]["r"].quat)
            tr.curl = table["idle"]["r"].curl
            tr.thumb = table["idle"]["r"].thumb
            return tr, tl
        else:
            a = table["idle"]
        mix_hand(a["r"], a["r"], 0.0, tr)
        mix_hand(a["l"], a["l"], 0.0, tl)
        return tr, tl

    def update(self, dt, weapon, state="idle", t=0.0, draw=0.0, has_arrow=True, move=0.0, phase=0.0,
               sprint=False, look_dx=0.0, look_dy=0.0, airborne=0.0, loose=0.0):
        """Pose and draw the arms.
        weapon: fist / knife / axe / bow. state: idle, slash, stab, block. t: progress of an attack.
        draw: bow draw 0..1. loose: > 0 right after an arrow left the string."""
        self.time += dt
        # ---- changing weapons: lower, swap, raise
        if weapon != self.weapon:
            self.weapon = weapon
        if self.shown != self.weapon:
            self.raise_t = max(0.0, self.raise_t - dt / 0.16)
            if self.raise_t <= 0.0:
                self._show_weapon(self.weapon)
        else:
            self.raise_t = min(1.0, self.raise_t + dt / 0.22)
        wpn = self.shown
        shield = self.shield if wpn == self.weapon else None
        tr, tl = self._eval(wpn, "idle" if (shield and state == "block") else state, t, draw)
        tr = tr.copy()
        tl = tl.copy()

        # ---- sprinting lowers the hands
        self.sprint_w = damp(self.sprint_w, 1.0 if (sprint and state == "idle" and draw <= 0.0) else 0.0, 9.0, dt)
        if self.sprint_w > 0.01:
            sp = POSES[wpn]["sprint"]
            mix_hand(tr, sp["r"], self.sprint_w, tr)
            mix_hand(tl, sp["l"], self.sprint_w, tl)

        # ---- the bow: the string hand and the arrow
        bow_draw = draw if wpn == "bow" else 0.0
        if wpn == "bow":
            self.bow.set_draw(bow_draw)
            for kind, node in self.arrows.items():
                if kind == self.arrow_kind and has_arrow and loose <= 0.0:
                    node.show()
                    place_nocked(node, bow_draw)
                else:
                    node.hide()
            if self.arrow_lit and self.arrow_kind == "fire_arrow":
                self.arrow_flame.show()
                self.face_flame(self.arrow_flame, dt, 0.0)
            else:
                self.arrow_flame.hide()

        # ---- follow the targets quickly but without snapping
        k = 1.0 if self._first else 1.0 - math.exp(-dt * (34.0 if state in ("slash", "stab") else 20.0))
        self._first = False
        mix_hand(self.cur_r, tr, k, self.cur_r)
        mix_hand(self.cur_l, tl, k, self.cur_l)

        # ---- procedural motion: breathing, steps, mouse lag, jumps
        self.sway_x = damp(self.sway_x, clamp(look_dx * 0.0016, -0.045, 0.045), 9.0, dt)
        self.sway_z = damp(self.sway_z, clamp(look_dy * 0.0016, -0.035, 0.035), 9.0, dt)
        self.kick = max(0.0, self.kick - dt * 5.0)
        calm = 1.0 - 0.75 * clamp(draw, 0.0, 1.0)
        bob_x = math.cos(phase) * 0.0075 * move * calm
        bob_z = -abs(math.sin(phase)) * 0.011 * move * calm
        breath = math.sin(self.time * 1.7) * 0.0028
        lower = (1.0 - ease_in_out(self.raise_t)) * 0.42
        off = LVector3f(bob_x - self.sway_x, -self.kick * 0.035, bob_z + breath + self.sway_z - lower
                        - 0.035 * airborne)
        pr = self.cur_r.copy()
        pl = self.cur_l.copy()
        pr.pos += off
        pl.pos += off

        # ---- the crossbow: placed by itself, the hands on it
        if wpn == "crossbow":
            v = XBOW_VIEW
            if state == "span":
                w = smoothstep(0.0, 0.16, t) * (1.0 - smoothstep(0.84, 1.0, t))
                tgt = [_lerp3(v["idle"][i], v["span"][i], w) for i in range(2)]
            else:
                a = ease_in_out(clamp(draw, 0.0, 1.0))
                tgt = [_lerp3(v["idle"][i], v["aim"][i], a) for i in range(2)]
            if self.sprint_w > 0.01:
                tgt = [_lerp3(tgt[i], v["sprint"][i], self.sprint_w) for i in range(2)]
            if self.xbow_at is None:
                self.xbow_at = [list(tgt[0]), list(tgt[1])]
            kx = 1.0 - math.exp(-dt * 16.0)
            self.xbow_at = [_lerp3(self.xbow_at[i], tgt[i], kx) for i in range(2)]
            m = LMatrix4f()
            p_ = self.xbow_at[0]
            composeMatrix(m, LVecBase3f(1, 1, 1), LVecBase3f(0, 0, 0), LVecBase3f(*self.xbow_at[1]),
                          LVecBase3f(p_[0] + off[0], p_[1] + off[1], p_[2] + off[2]))
            self.xbow.node.setMat(m)
            self.xbow.set_span(self.xbow_span)
            self.xbow.show_bolt(self.xbow_bolt)
            pr, pl = _xbow_hands(m)

        # ---- the shield: the left hand goes where the arm carries it or holds it up
        self.guard = damp(self.guard, 1.0 if (shield and state == "block") else 0.0, 16.0, dt)
        g = ease_in_out(self.guard)
        if shield:
            c_pos, g_pos = SHIELD_ARM["carry"][0], SHIELD_GUARD[shield]
            pl.pos = LVector3f(*[a + (b - a) * g for a, b in zip(c_pos, g_pos)]) + off
            pl.pos.z -= 0.16 * self.sprint_w

        # ---- the musket: placed first, the hands go where they hold it
        if wpn == "musket":
            self.load_w = damp(self.load_w, 1.0 if self.musket_load >= 0.0 else 0.0, 7.0, dt)
            a = ease_in_out(clamp(self.musket_aim, 0.0, 1.0)) * (1.0 - self.load_w)
            (p0, h0), (p1, h1), (p2, h2) = MUSKET_VIEW["hip"], MUSKET_VIEW["aim"], MUSKET_VIEW["load"]
            pos = [x0 + (x1 - x0) * a for x0, x1 in zip(p0, p1)]
            hpr = [x0 + (x1 - x0) * a for x0, x1 in zip(h0, h1)]
            pos = [x + (x2 - x) * self.load_w for x, x2 in zip(pos, p2)]
            hpr = [x + (x2 - x) * self.load_w for x, x2 in zip(hpr, h2)]
            hpr[1] += self.kick * 9.0                       # (the muzzle jumps at the shot)
            self.musket.setPosHpr(LVector3f(*pos) + off * (1.0 - 0.7 * a), LVector3f(*hpr))
            rh = LPoint3f(*MUSKET_HANDS["right"])
            lh = LPoint3f(*MUSKET_HANDS["left"])
            if self.musket_load >= 0.0:
                lh = LPoint3f(*MUSKET_HANDS["load_left"])
                u = self.musket_load
                if 0.25 < u < 0.85:                         # the ramrod: the right hand up and down at the muzzle
                    s = abs(math.sin((u - 0.25) / 0.6 * math.pi * 3.0))
                    rh = rh + (LPoint3f(0.02, 1.02 - 0.30 * s, 0.0) - rh) * self.load_w
                elif u >= 0.85:                             # powder in the pan, the cock drawn back
                    rh = rh + LVector3f(0.03, 0.08, 0.03) * self.load_w
            pr.pos = LVector3f(self.root.getRelativePoint(self.musket, rh))
            pl.pos = LVector3f(self.root.getRelativePoint(self.musket, lh))

        # ---- the monocular: placed first, the right hand round its wrap; at the eye the arms are not seen
        if wpn == "monocular":
            a = ease_in_out(clamp(self.mono_up, 0.0, 1.0))
            (p0, h0), (p1, h1) = MONO_VIEW["low"], MONO_VIEW["eye"]
            pos = LVector3f(*[x0 + (x1 - x0) * a for x0, x1 in zip(p0, p1)]) + off * (1.0 - a)
            self.mono.setPosHpr(pos, LVector3f(*[x0 + (x1 - x0) * a for x0, x1 in zip(h0, h1)]))
            pr.pos = LVector3f(self.root.getRelativePoint(self.mono, LPoint3f(*MONO_HAND)))
        # ---- the rocket tube: placed first, the right hand on its grip, the left hand at rest
        if wpn == "launcher":
            a = ease_in_out(clamp(self.launch_aim, 0.0, 1.0))
            (p0, h0), (p1, h1) = LAUNCH_VIEW["low"], LAUNCH_VIEW["aim"]
            pos = LVector3f(*[x0 + (x1 - x0) * a for x0, x1 in zip(p0, p1)]) + off * (1.0 - 0.7 * a)
            hpr = [x0 + (x1 - x0) * a for x0, x1 in zip(h0, h1)]
            hpr[1] += self.kick * 12.0                      # (the tube jumps at the shot)
            if self.launch_lit:                             # (and trembles a little while the fuse spits)
                hpr[0] += 0.25 * math.sin(self.time * 31.0)
                hpr[1] += 0.25 * math.sin(self.time * 27.0 + 1.0)
            self.launcher.setPosHpr(pos, LVector3f(*hpr))
            pr.pos = LVector3f(self.root.getRelativePoint(self.launcher, LPoint3f(*LAUNCH_HAND)))
            if self.launch_loaded:
                self.launch_rocket.show()
            else:
                self.launch_rocket.hide()
            if self.launch_lit and self.launch_loaded:
                self.lfuse_at.show()
                self.face_flame(self.lfuse_flame, dt, 2.5)
                spit = 0.8 + 0.5 * abs(math.sin(self.time * 37.0) * math.sin(self.time * 23.0 + 1.0))
                self.lfuse_flame.setScale(self.lfuse_flame.getScale() * spit)
                self.lfuse_glow.setHpr(NodePath(), self.gfx.vm_root.getH(), self.gfx.vm_root.getP(), 0.0)
                self.lfuse_glow.setScale(0.8 + 0.4 * spit)
            else:
                self.lfuse_at.hide()
        hide = wpn == "monocular" and self.mono_up > 0.85
        if hide or not self.visible:
            self.root.hide()
        else:
            self.root.show()

        # ---- solve the arms
        self.left.solve(pl)
        for k, n in self.shields.items():
            if k != shield:
                n.hide()
                continue
            n.show()
            # strapped to the forearm, the board just before it; it stands upright (the arm bends at the wrist
            # in the straps), its face turned from the side to the front as the guard comes up
            w_ = self.left.world
            elbow, wrist = LVector3f(w_[1].getRow3(3)), LVector3f(w_[2].getRow3(3))
            ax = wrist - elbow
            ax.normalize()
            d0, d1 = SHIELD_ARM["carry"][1], SHIELD_ARM["guard"][1]
            face = LVector3f(*[a + (b - a) * g for a, b in zip(d0, d1)])
            face.normalize()
            up = LVector3f(0.0, 0.0, 1.0) - face * face.z
            up.normalize()
            side = face.cross(up)
            o = wrist - ax * SHIELD_ALONG[k] + face * SHIELD_OFF[k]
            n.setMat(LMatrix4f(side[0], side[1], side[2], 0.0, face[0], face[1], face[2], 0.0,
                               up[0], up[1], up[2], 0.0, o[0], o[1], o[2], 1.0))
        if wpn == "bow":
            self.bow.node.setMat(GRIP_L_BOW * self.left.hand_mat())
            self._turn_arrow()
            # (an arrow on the string: the string hand holds it there, drawn or not; the user's wish)
            self.nocked_w = damp(getattr(self, "nocked_w", 0.0), 1.0 if (has_arrow and loose <= 0.0) else 0.0, 10.0, dt)
            if bow_draw > 0.02 or loose > 0.0 or self.nocked_w > 0.01:
                # the string hand rides on the nocking point
                m = self.bow.node.getMat()
                nock = m.xformPoint(LPoint3f(ARROW_REST_X * 0.3, bow_nock_y(bow_draw, VIEW_DRAW_LENGTH) - 0.012, ARROW_REST_Z))
                fwd = m.xformVec(LVector3f(0, 1, 0))
                up = m.xformVec(LVector3f(0, 0, 1))
                side = m.xformVec(LVector3f(1, 0, 0))
                thumb = up * 1.0 + fwd * -0.25
                thumb.normalize()
                # the string is held between the index finger (above the arrow's nock) and the other fingers
                # (below it): the hand sits lower by the step from its middle to between index and middle finger.
                # Its knuckles are just in front of the string and to the right of it, so that the fingers reach
                # round it and it lies in their bend (side 0.118, fwd 0.016: measured on the hand's joints; with
                # less the string ran through the palm)
                grab = hand(R, nock + side * 0.118 + fwd * 0.016 - thumb * STRING_BELOW_INDEX, thumb,
                            side * -1.0 + fwd * 0.25, 0.62, 0.35)
                w = max(smoothstep(0.02, 0.22, bow_draw), self.nocked_w) if loose <= 0.0 else 0.0
                if loose > 0.0:
                    # the fingers fly open and the hand recoils
                    grab = hand(R, nock + side * 0.09 - fwd * 0.05 - thumb * STRING_BELOW_INDEX, up * 1.0 + fwd * -0.2,
                                side * -1.0 + fwd * 0.3, 0.12, 0.1)
                    w = clamp(loose, 0.0, 1.0)
                mix_hand(pr, grab, w, pr)
        if wpn == "sling":
            # whirled, the fist goes round in a small circle with the sling (a little ahead of the pouch)
            self.sling_w = damp(self.sling_w, 1.0 if self.sling_whirl else 0.0, 7.0, dt)
            e1, e2 = self._sling_plane()
            a = math.tau * self.sling_turn
            pr.pos += (e1 * math.cos(a + 0.6) + e2 * math.sin(a + 0.6)) * (SLING_WHIRL["fist"] * self.sling_w)
        self.right.solve(pr)
        if wpn == "flare":
            for k in ("flare", "burnt_stick"):          # a flare that burns out turns into its stump
                if k == self.flare_key:
                    self.models[k].show()
                else:
                    self.models[k].hide()
            if self.flare_lit and self.flare_key == "flare":
                self.flame.show()
                self.face_flame(self.flame, dt, 1.0)
            else:
                self.flame.hide()
        if wpn == "striker":
            self.models["flint"].setMat(LMatrix4f.translateMat(0.0, 0.070, -0.030) * self.left.hand_mat())
        if wpn == "stick":
            for k in ("rabbit_stick", "hide_stick"):            # the one in the hand; none while it flies
                if k == self.stick_key and not self.stick_out:
                    self.models[k].show()
                else:
                    self.models[k].hide()
        if wpn in ("bomb", "firebomb"):
            at, flame, glow = ((self.fuse_at, self.fuse_flame, self.fuse_glow) if wpn == "bomb" else
                               (self.rag_at, self.rag_flame, self.rag_glow))
            if self.bomb_out:
                self.models[wpn].hide()
            else:
                self.models[wpn].show()
            if self.bomb_lit and not self.bomb_out:
                at.show()
                self.face_flame(flame, dt, 2.0)
                spit = 0.8 + 0.5 * abs(math.sin(self.time * 37.0) * math.sin(self.time * 23.0 + 1.0))
                if wpn == "firebomb":
                    spit = 0.85 + 0.25 * abs(math.sin(self.time * 17.0) * math.sin(self.time * 11.0 + 1.0))
                flame.setScale(flame.getScale() * spit)
                glow.setHpr(NodePath(), self.gfx.vm_root.getH(), self.gfx.vm_root.getP(), 0.0)
                glow.setScale(0.8 + 0.4 * spit)
            else:
                at.hide()
        if wpn != "bomb":
            self.fuse_at.hide()
        if wpn != "firebomb":
            self.rag_at.hide()
        if wpn == "stone":
            if self.stone_out:
                self.models["stone"].hide()
            else:
                self.models["stone"].show()
        if wpn == "spear":
            if self.spear_out:
                self.models["javelin"].hide()
            else:
                self.models["javelin"].show()
        node = self.models.get({"flare": self.flare_key, "striker": "steel", "stick": self.stick_key,
                                "spear": "javelin"}.get(wpn, wpn))
        if node is not None:
            node.setMat({"pipe": GRIP_PIPE, "bomb": GRIP_BOMB, "firebomb": GRIP_BOMB, "stone": GRIP_STONE}.get(wpn, GRIP_R) * self.right.hand_mat())
            if wpn == "bomb":
                # a round pot: it goes where the hand goes, but always stands upright, its fuse up and
                # bending off to the right, a little turned to the eye
                node.setPosHprScale(node.getPos(), (-20.0, 8.0, 0.0), (0.72, 0.72, 0.72))
            elif wpn == "firebomb":
                # the bottle upright in the fist, its neck and the rag up, leaning a little away
                node.setPosHprScale(node.getPos(), (-20.0, 8.0, -12.0), (0.8, 0.8, 0.8))
            elif wpn == "sling":
                self._place_sling(node, dt)
        if wpn == "pipe" and self.pipe_glow > 0.03:
            self.ember.show()
            flick = 0.92 + 0.08 * math.sin(self.time * 31.0)
            self.ember.setScale((0.25 + 0.75 * self.pipe_glow) * flick)
        else:
            self.ember.hide()
        if wpn == "rod" and self.line_to is not None:
            tip = node.getMat().xformPoint(LPoint3f(0.0, ROD_LENGTH, 0.0))
            end = LPoint3f(*self.line_to)
            self.line.setPos(tip)
            self.line.lookAt(end)
            self.line.setScale(1.0, max((end - tip).length(), 0.01), 1.0)
            self.line.show()
        else:
            self.line.hide()

    def _sling_plane(self):
        """Two directions across the plane the sling is whirled in (in the arms' space)."""
        n = LVector3f(*SLING_WHIRL["normal"])
        n.normalize()
        e1 = LVector3f(1.0, 0.0, 0.0) - n * n[0]
        e1.normalize()
        return e1, n.cross(e1)

    def _place_sling(self, node, dt):
        """The sling from the fist: its loop in the hand, hanging down (as things hang, whichever way the
        eyes look, and swinging a little as he turns and walks), or whirled round; the stone in its pouch
        until it is loosed."""
        fist = self.right.hand_mat().xformPoint(LPoint3f(GRIP_R.getRow3(3)))
        down = self.root.getRelativeVector(NodePath(), LVector3f(0.0, 0.0, -1.0))
        down += LVector3f(self.sway_x * 3.0, 0.0, 0.0)                 # (it lags behind a turn)
        down.normalize()
        e1, e2 = self._sling_plane()
        a = math.tau * self.sling_turn
        out = e1 * math.cos(a) + e2 * math.sin(a)
        w = smoothstep(0.0, 1.0, self.sling_w)
        want = down * (1.0 - w) + out * w
        if want.length() < 1e-4:
            want = out
        want.normalize()
        if w > 0.5:
            self.sling_at = want                # (whirled: it goes where the turn carries it)
        else:
            self.sling_at = self.sling_at + (want - self.sling_at) * min(1.0, dt * 9.0)
            self.sling_at.normalize()
        z = self.sling_at * -1.0               # (the sling's own -Z runs from the loop to the pouch)
        x = (e2 * math.cos(a) - e1 * math.sin(a)) * w + LVector3f(1.0, 0.0, 0.0) * (1.0 - w)
        x = x - z * x.dot(z)
        if x.length() < 1e-4:
            x = LVector3f(0.0, 1.0, 0.0) - z * z[1]
        x.normalize()
        y = z.cross(x)
        node.setMat(LMatrix4f(x[0], x[1], x[2], 0.0, y[0], y[1], y[2], 0.0, z[0], z[1], z[2], 0.0,
                              fist[0], fist[1], fist[2], 1.0))
        if self.sling_loaded:
            self.sling_stone.show()
        else:
            self.sling_stone.hide()

    def face_flame(self, node, dt, phase):
        """Turn a flame in the hand upright in the world (the view's root carries the camera's turn) and to
        face the eye; it flickers, taller and lower, and sways a little."""
        t = self.time + phase * 3.1
        vm = self.gfx.vm_root
        node.setHpr(NodePath(), vm.getH(), vm.getP(), 4.0 * math.sin(t * 5.3))
        tall = 1.0 + 0.10 * math.sin(t * 17.0) + 0.07 * math.sin(t * 29.0 + 1.3) + 0.05 * math.sin(t * 7.1)
        node.setScale(0.95 + 0.06 * math.sin(t * 11.0), 1.0, tall)

    def _turn_arrow(self):
        """Roll the arrow on the string about its shaft so that its cock feather (the red one, at the arrow's
        +Z) points towards the eye, as the archer nocks it."""
        node = self.arrows.get(self.arrow_kind)
        if node is None or node.isHidden():
            return
        eye = self.bow.node.getRelativePoint(self.eye, LPoint3f(0.0, 0.0, 0.0))
        dx, dz = eye.x - ARROW_REST_X, eye.z - ARROW_REST_Z
        if dx * dx + dz * dz < 1e-8:
            return
        r = math.degrees(math.atan2(dx, dz))
        node.setR(r)
        v = node.getMat().xformVec(LVector3f(0.0, 0.0, 1.0))
        if v.x * dx + v.z * dz < 0.0:               # (whichever way the roll turns)
            node.setR(-r)

    def arrow_head_world(self):
        """Where the head of the arrow on the string is, in the world (for the sparks of a burning one)."""
        p = self.arrow_flame_at.getPos(NodePath())
        return p[0], p[1], p[2]

    def punch(self, amount=1.0):
        """A short recoil of the arms (bow release, parry impact)."""
        self.kick = max(self.kick, amount)


def _lerp3(a, b, t):
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]
