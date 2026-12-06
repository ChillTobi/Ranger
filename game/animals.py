"""Deer, rabbits, squirrels and adders: skinned models, procedural gaits and a shy, wary mind."""
import math
import random

import numpy as np
from panda3d.core import BoundingSphere, LMatrix4f, LPoint3f, LVecBase3f

from .creature import Creature
from .mathutil import (clamp, damp, ease_in_out, four_legs, heading_to, heading_vec, lerp, stride, turn_towards,
                       wrap_angle)
from .meshgen import SKINS, Mesh, ellipsoid, tube
from .skeleton import Skeleton
from . import config as cfg
from .filebody import FileBody
from .stats import (ADDER, GOAT, EDGE, ANIMALS, BLUNT, BOAR_MODEL, BOAR, DEER_HIT, DOE_MODEL, PIG_HIT, FIRE_ARROW, GOAT_MODEL,
                    RABBIT_MODEL, SNEAK, SOW_MODEL, SQUIRREL_MODEL, STAG_MODEL, STALK)

# ====================================================================== deer model
DEER_JOINTS = [
    ("body", None, (0.0, 0.0, 0.97)),
    ("neck", "body", (0.0, 0.44, 1.10)),
    ("head", "neck", (0.0, 0.62, 1.50)),
    ("ear_l", "head", (-0.060, 0.60, 1.60)),
    ("ear_r", "head", (0.060, 0.60, 1.60)),
    ("tail", "body", (0.0, -0.66, 1.10)),
    ("fl_u", "body", (-0.105, 0.36, 0.88)),
    ("fl_l", "fl_u", (-0.105, 0.37, 0.46)),
    ("fr_u", "body", (0.105, 0.36, 0.88)),
    ("fr_l", "fr_u", (0.105, 0.37, 0.46)),
    ("hl_u", "body", (-0.115, -0.47, 0.92)),
    ("hl_l", "hl_u", (-0.115, -0.57, 0.47)),
    ("hr_u", "body", (0.115, -0.47, 0.92)),
    ("hr_l", "hr_u", (0.115, -0.57, 0.47)),
]
DEER = Skeleton(DEER_JOINTS)
DJ = DEER.index

COAT = (0.53, 0.37, 0.24)
COAT_DARK = (0.42, 0.28, 0.17)
BELLY = (0.86, 0.79, 0.66)
WHITE = (0.95, 0.93, 0.88)
HOOF = (0.12, 0.10, 0.09)
BONE = (0.84, 0.78, 0.64)
GOAT_COAT = (0.86, 0.85, 0.80)
GOAT_DARK = (0.70, 0.68, 0.62)
GOAT_BELLY = (0.93, 0.92, 0.88)
GOAT_HORN = (0.30, 0.27, 0.22)


def _c(rgb, k=1.0):
    return (rgb[0] * k, rgb[1] * k, rgb[2] * k, 1.0)


def _shade_by_height(mesh, z_low, z_high, low, high):
    t = np.clip((mesh.pos[:, 2] - z_low) / (z_high - z_low), 0.0, 1.0)
    for k in range(3):
        mesh.col[:, k] = low[k] + (high[k] - low[k]) * t


def _blend_y(mesh, j_back, j_front, y0, y1):
    t = np.clip((mesh.pos[:, 1] - y0) / (y1 - y0), 0.0, 1.0)
    mesh.skin[:, 0] = j_front
    mesh.skin[:, 1] = j_back
    mesh.skin[:, 2] = t


def _blend_z(mesh, j_low, j_high, z0, z1):
    t = np.clip((mesh.pos[:, 2] - z0) / (z1 - z0), 0.0, 1.0)
    mesh.skin[:, 0] = j_high
    mesh.skin[:, 1] = j_low
    mesh.skin[:, 2] = t


def build_deer(buck=False, goat=False):
    coat_, dark_, belly_ = (GOAT_COAT, GOAT_DARK, GOAT_BELLY) if goat else (COAT, COAT_DARK, BELLY)
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    body = tube([(0, -0.70, 1.02), (0, -0.60, 1.01), (0, -0.40, 0.99), (0, -0.10, 0.96), (0, 0.20, 0.96),
                 (0, 0.42, 0.99), (0, 0.54, 1.02)],
                [(0.07, 0.09), (0.165, 0.185), (0.195, 0.215), (0.205, 0.225), (0.205, 0.235), (0.17, 0.225),
                 (0.10, 0.15)], segs=12, cap_start=True, cap_end=True, color=_c(coat_), frame_x=fx)
    _shade_by_height(body, 0.76, 1.08, belly_, coat_)
    rump = body.pos[:, 1] < -0.60
    body.col[rump, :3] = WHITE
    body.set_skin(DJ["body"])
    m.add_mesh(body)

    neck = tube([(0, 0.40, 1.04), (0, 0.50, 1.20), (0, 0.58, 1.36), (0, 0.615, 1.47)],
                [(0.115, 0.15), (0.095, 0.115), (0.078, 0.092), (0.070, 0.082)], segs=10, color=_c(coat_), frame_x=fx)
    front = neck.nrm[:, 1] > 0.5
    neck.col[front, :3] = np.array(belly_) * 0.98
    z = neck.pos[:, 2]
    low = z < 1.25
    t_base = np.clip((z - 1.02) / 0.18, 0.0, 1.0)
    t_top = np.clip((z - 1.40) / 0.08, 0.0, 1.0)
    neck.skin[:, 0] = np.where(low, DJ["neck"], DJ["head"])
    neck.skin[:, 1] = np.where(low, DJ["body"], DJ["neck"])
    neck.skin[:, 2] = np.where(low, t_base, t_top)
    m.add_mesh(neck)

    head = tube([(0, 0.555, 1.49), (0, 0.63, 1.505), (0, 0.73, 1.475), (0, 0.83, 1.435), (0, 0.875, 1.42)],
                [(0.066, 0.078), (0.078, 0.088), (0.060, 0.066), (0.042, 0.046), (0.030, 0.034)], segs=9,
                cap_start=True, cap_end=True, color=_c(coat_), frame_x=fx)
    under = head.nrm[:, 2] < -0.4
    head.col[under, :3] = belly_
    head.add_mesh(ellipsoid(0.030, 0.022, 0.026, 7, 5, (0.08, 0.07, 0.07, 1.0), (0.0, 0.885, 1.425)))
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.016, 0.02, 0.018, 6, 4, (0.05, 0.04, 0.04, 1.0), (s * 0.068, 0.675, 1.515)))
    head.set_skin(DJ["head"])
    m.add_mesh(head)
    for s, j in ((-1.0, DJ["ear_l"]), (1.0, DJ["ear_r"])):
        ear = ellipsoid(0.034, 0.012, 0.085, 7, 5, _c(coat_, 0.92), (0.0, 0.0, 0.07))
        inner = ear.nrm[:, 1] > 0.3
        ear.col[inner, :3] = (0.80, 0.62, 0.52)
        from .mathutil import mat_chain, mat_rot_y, mat_rot_x, mat_translate
        ear.transform(mat_chain(mat_translate(s * 0.060, 0.60, 1.585), mat_rot_y(s * 42.0), mat_rot_x(-14.0)))
        ear.set_skin(j)
        m.add_mesh(ear)
    if goat:
        for s in (-1.0, 1.0):                               # two ridged horns swept back
            horn = tube([(s * 0.034, 0.600, 1.565), (s * 0.046, 0.545, 1.690), (s * 0.062, 0.455, 1.765),
                         (s * 0.074, 0.365, 1.745)], [0.021, 0.018, 0.012, 0.004], segs=6, color=_c(GOAT_HORN))
            horn.set_skin(DJ["head"])
            m.add_mesh(horn)
    if buck:
        for s in (-1.0, 1.0):
            beam = [(s * 0.036, 0.605, 1.565), (s * 0.085, 0.565, 1.70), (s * 0.155, 0.585, 1.82), (s * 0.165, 0.67, 1.92)]
            a = tube(beam, [0.017, 0.014, 0.011, 0.004], segs=5, color=_c(BONE))
            for (bx, by, bz), d in (((s * 0.085, 0.565, 1.70), (s * 0.015, 0.11, 0.07)),
                                    ((s * 0.155, 0.585, 1.82), (s * 0.06, -0.06, 0.10)),
                                    ((s * 0.12, 0.575, 1.76), (s * 0.02, 0.10, 0.09))):
                a.add_mesh(tube([(bx, by, bz), (bx + d[0], by + d[1], bz + d[2])], [0.010, 0.003], segs=4, color=_c(BONE)))
            a.set_skin(DJ["head"])
            m.add_mesh(a)
    tail = tube([(0, -0.70, 1.10), (0, -0.745, 1.04), (0, -0.755, 0.96)], [(0.035, 0.022), (0.04, 0.022), (0.012, 0.01)],
                segs=6, cap_end=True, color=_c(dark_), frame_x=fx)
    back = tail.nrm[:, 1] < -0.2
    tail.col[back, :3] = WHITE
    tail.set_skin(DJ["tail"])
    m.add_mesh(tail)

    for prefix, x, yu, yl, zu, zl, thick in (("fl", -0.105, 0.36, 0.37, 0.88, 0.46, 0.066), ("fr", 0.105, 0.36, 0.37, 0.88, 0.46, 0.066),
                                             ("hl", -0.115, -0.47, -0.57, 0.92, 0.47, 0.092), ("hr", 0.115, -0.47, -0.57, 0.92, 0.47, 0.092)):
        ju = DJ[prefix + "_u"]
        jl = DJ[prefix + "_l"]
        hind = prefix[0] == "h"
        foot_y = yl + (0.05 if hind else 0.0)
        upper = tube([(x * 0.85, yu, zu + 0.10), (x, yu, zu - 0.04), (x, (yu + yl) * 0.5, (zu + zl) * 0.5), (x, yl, zl + 0.03)],
                     [(thick * 0.9, thick * 1.25), (thick, thick * 1.35), (thick * 0.62, thick * 0.78), (0.036, 0.040)],
                     segs=7, cap_start=True, color=_c(coat_), frame_x=fx)
        z = upper.pos[:, 2]
        t = np.clip((z - (zu - 0.02)) / 0.14, 0.0, 1.0)
        upper.skin[:, 0] = DJ["body"]
        upper.skin[:, 1] = ju
        upper.skin[:, 2] = t * 0.75
        low_part = z < zl + 0.10
        tk = np.clip((z - (zl - 0.03)) / 0.12, 0.0, 1.0)
        upper.skin[low_part, 0] = ju
        upper.skin[low_part, 1] = jl
        upper.skin[low_part, 2] = tk[low_part]
        m.add_mesh(upper)
        lower = tube([(x, yl, zl + 0.03), (x, (yl + foot_y) * 0.5, zl * 0.55), (x, foot_y, 0.075), (x, foot_y, 0.07),
                      (x, foot_y + 0.012, 0.0)],
                     [(0.034, 0.038), (0.025, 0.028), (0.024, 0.027), (0.030, 0.034), (0.026, 0.032)], segs=6,
                     cap_end=True, ring_colors=[_c(coat_), _c(coat_, 0.92), _c(coat_, 0.85), _c(HOOF), _c(HOOF)],
                     frame_x=fx)
        zz = lower.pos[:, 2]
        tk = np.clip((zz - (zl - 0.03)) / 0.12, 0.0, 1.0)
        lower.skin[:, 0] = ju
        lower.skin[:, 1] = jl
        lower.skin[:, 2] = tk
        m.add_mesh(lower)
    return m


# ====================================================================== wild pig model
# a wild pig: the deer's joints (so it moves as a deer does), but low, long and heavy: short legs, a big head
# on a short neck, a long snout
PIG_JOINTS = [
    ("body", None, (0.0, 0.0, 0.56)),
    ("neck", "body", (0.0, 0.30, 0.60)),
    ("head", "neck", (0.0, 0.50, 0.58)),
    ("ear_l", "head", (-0.075, 0.50, 0.70)),
    ("ear_r", "head", (0.075, 0.50, 0.70)),
    ("tail", "body", (0.0, -0.50, 0.62)),
    ("fl_u", "body", (-0.105, 0.30, 0.46)),
    ("fl_l", "fl_u", (-0.105, 0.31, 0.24)),
    ("fr_u", "body", (0.105, 0.30, 0.46)),
    ("fr_l", "fr_u", (0.105, 0.31, 0.24)),
    ("hl_u", "body", (-0.115, -0.34, 0.50)),
    ("hl_l", "hl_u", (-0.115, -0.40, 0.25)),
    ("hr_u", "body", (0.115, -0.34, 0.50)),
    ("hr_l", "hr_u", (0.115, -0.40, 0.25)),
]
PIG = Skeleton(PIG_JOINTS)
PIG_COAT = (0.30, 0.25, 0.21)


def build_pig():
    """A plain wild pig built from code (drawn only when its model file is missing)."""
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    body = tube([(0, -0.52, 0.58), (0, -0.40, 0.58), (0, -0.05, 0.57), (0, 0.25, 0.60), (0, 0.36, 0.60)],
                [(0.08, 0.10), (0.18, 0.22), (0.20, 0.25), (0.19, 0.26), (0.14, 0.20)], segs=12, cap_start=True,
                cap_end=True, color=_c(PIG_COAT), frame_x=fx)
    body.set_skin(DJ["body"])
    m.add_mesh(body)
    head = tube([(0, 0.32, 0.62), (0, 0.48, 0.58), (0, 0.66, 0.50), (0, 0.72, 0.47)],
                [(0.12, 0.15), (0.10, 0.12), (0.055, 0.06), (0.05, 0.05)], segs=10, cap_start=True, cap_end=True,
                color=_c(PIG_COAT, 0.9), frame_x=fx)
    head.set_skin(DJ["head"])
    m.add_mesh(head)
    for prefix, x, y, top, knee in (("fl", -0.105, 0.30, 0.46, 0.24), ("fr", 0.105, 0.30, 0.46, 0.24),
                                    ("hl", -0.115, -0.34, 0.50, 0.25), ("hr", 0.115, -0.34, 0.50, 0.25)):
        up = tube([(x, y, top + 0.06), (x, y, knee)], [0.06, 0.035], segs=7, color=_c(PIG_COAT))
        up.set_skin(DJ[prefix + "_u"])
        lo = tube([(x, y, knee), (x, y + 0.02, 0.0)], [0.03, 0.025], segs=6, cap_end=True, color=_c(HOOF))
        lo.set_skin(DJ[prefix + "_l"])
        m.add_mesh(up)
        m.add_mesh(lo)
    return m


# ====================================================================== horse model
def build_horse(coat, dark, mane, socks=False, blaze=False):
    """A horse on the deer's skeleton (drawn half as large again: see farmfolk.Horse): a heavy body, a thick
    neck with a mane, a long head, and a long tail. coat: its colour; dark: the legs below the knee; mane:
    mane and tail."""
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    body = tube([(0, -0.66, 1.02), (0, -0.58, 1.02), (0, -0.40, 0.99), (0, -0.10, 0.96), (0, 0.20, 0.97),
                 (0, 0.40, 1.00), (0, 0.52, 1.04)],
                [(0.10, 0.10), (0.20, 0.21), (0.235, 0.245), (0.245, 0.255), (0.245, 0.26), (0.21, 0.25),
                 (0.12, 0.16)], segs=14, cap_start=True, cap_end=True, color=_c(coat), frame_x=fx)
    _shade_by_height(body, 0.74, 1.10, [c * 0.82 for c in coat], coat)
    body.set_skin(DJ["body"])
    m.add_mesh(body)
    neck = tube([(0, 0.36, 1.06), (0, 0.46, 1.22), (0, 0.54, 1.38), (0, 0.60, 1.50)],
                [(0.10, 0.17), (0.085, 0.15), (0.075, 0.12), (0.068, 0.095)], segs=11, color=_c(coat), frame_x=fx)
    z = neck.pos[:, 2]
    low = z < 1.28
    neck.skin[:, 0] = np.where(low, DJ["neck"], DJ["head"])
    neck.skin[:, 1] = np.where(low, DJ["body"], DJ["neck"])
    neck.skin[:, 2] = np.where(low, np.clip((z - 1.04) / 0.18, 0.0, 1.0), np.clip((z - 1.42) / 0.08, 0.0, 1.0))
    m.add_mesh(neck)
    # the mane: a crest of hair along the top of the neck, falling to one side
    mn = tube([(0.015, 0.33, 1.18), (0.02, 0.42, 1.33), (0.02, 0.50, 1.47), (0.015, 0.56, 1.585)],
              [(0.03, 0.05), (0.032, 0.05), (0.03, 0.045), (0.025, 0.03)], segs=6, cap_start=True, cap_end=True,
              color=_c(mane), frame_x=fx)
    mn.translate(0.0, -0.06, 0.04)
    z = mn.pos[:, 2]
    low = z < 1.36
    mn.skin[:, 0] = np.where(low, DJ["neck"], DJ["head"])
    mn.skin[:, 1] = np.where(low, DJ["body"], DJ["neck"])
    mn.skin[:, 2] = np.where(low, 1.0, np.clip((z - 1.46) / 0.08, 0.0, 1.0))
    m.add_mesh(mn)
    head = tube([(0, 0.56, 1.56), (0, 0.62, 1.55), (0, 0.72, 1.48), (0, 0.84, 1.38), (0, 0.90, 1.33), (0, 0.925, 1.31)],
                [(0.062, 0.075), (0.066, 0.080), (0.054, 0.066), (0.046, 0.054), (0.048, 0.050), (0.036, 0.040)],
                segs=10, cap_start=True, cap_end=True, color=_c(coat), frame_x=fx)
    if blaze:                                       # a white stripe down the face
        front = (head.nrm[:, 2] > 0.55) & (np.abs(head.pos[:, 0]) < 0.03)
        head.col[front, :3] = (0.92, 0.90, 0.86)
    muzzle = head.pos[:, 1] > 0.86
    head.col[muzzle, :3] = np.array(coat) * 0.55
    for s_ in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.016, 0.02, 0.018, 6, 4, (0.04, 0.03, 0.03, 1.0), (s_ * 0.066, 0.66, 1.545)))
        head.add_mesh(ellipsoid(0.010, 0.012, 0.010, 5, 3, (0.06, 0.05, 0.05, 1.0), (s_ * 0.022, 0.928, 1.322)))
    head.add_mesh(tube([(0.0, 0.57, 1.63), (0.0, 0.66, 1.58)], [(0.035, 0.02), (0.02, 0.01)], segs=5, cap_end=True,
                       color=_c(mane), frame_x=fx))     # the forelock
    head.set_skin(DJ["head"])
    m.add_mesh(head)
    from .mathutil import mat_chain, mat_rot_y, mat_rot_x, mat_translate
    for s_, j in ((-1.0, DJ["ear_l"]), (1.0, DJ["ear_r"])):
        ear = ellipsoid(0.022, 0.014, 0.060, 6, 4, _c(coat, 0.92), (0.0, 0.0, 0.05))
        ear.transform(mat_chain(mat_translate(s_ * 0.045, 0.585, 1.61), mat_rot_y(s_ * 14.0), mat_rot_x(-6.0)))
        ear.set_skin(j)
        m.add_mesh(ear)
    tail = tube([(0, -0.66, 1.06), (0, -0.74, 1.02), (0, -0.79, 0.86), (0, -0.80, 0.62), (0, -0.78, 0.44)],
                [(0.05, 0.05), (0.065, 0.06), (0.075, 0.06), (0.07, 0.05), (0.03, 0.02)], segs=7, cap_end=True,
                color=_c(mane), frame_x=fx)
    tail.set_skin(DJ["tail"])
    m.add_mesh(tail)
    for prefix, x, yu, yl, zu, zl, thick in (("fl", -0.12, 0.36, 0.37, 0.88, 0.46, 0.085), ("fr", 0.12, 0.36, 0.37, 0.88, 0.46, 0.085),
                                             ("hl", -0.13, -0.47, -0.57, 0.92, 0.47, 0.11), ("hr", 0.13, -0.47, -0.57, 0.92, 0.47, 0.11)):
        ju = DJ[prefix + "_u"]
        jl = DJ[prefix + "_l"]
        hind = prefix[0] == "h"
        foot_y = yl + (0.05 if hind else 0.0)
        upper = tube([(x * 0.85, yu, zu + 0.10), (x, yu, zu - 0.04), (x, (yu + yl) * 0.5, (zu + zl) * 0.5), (x, yl, zl + 0.03)],
                     [(thick * 0.9, thick * 1.25), (thick, thick * 1.35), (thick * 0.62, thick * 0.78), (0.045, 0.050)],
                     segs=8, cap_start=True, color=_c(coat), frame_x=fx)
        z = upper.pos[:, 2]
        t = np.clip((z - (zu - 0.02)) / 0.14, 0.0, 1.0)
        upper.skin[:, 0] = DJ["body"]
        upper.skin[:, 1] = ju
        upper.skin[:, 2] = t * 0.75
        low_part = z < zl + 0.10
        tk = np.clip((z - (zl - 0.03)) / 0.12, 0.0, 1.0)
        upper.skin[low_part, 0] = ju
        upper.skin[low_part, 1] = jl
        upper.skin[low_part, 2] = tk[low_part]
        m.add_mesh(upper)
        leg = _c((0.92, 0.90, 0.86)) if socks and prefix in ("fl", "hr") else _c(dark)
        lower = tube([(x, yl, zl + 0.03), (x, (yl + foot_y) * 0.5, zl * 0.55), (x, foot_y, 0.10), (x, foot_y, 0.085),
                      (x, foot_y + 0.012, 0.0)],
                     [(0.042, 0.046), (0.034, 0.038), (0.040, 0.044), (0.046, 0.050), (0.044, 0.050)], segs=7,
                     cap_end=True, ring_colors=[_c(coat), leg, leg, _c(HOOF), _c(HOOF)], frame_x=fx)
        zz = lower.pos[:, 2]
        lower.skin[:, 0] = ju
        lower.skin[:, 1] = jl
        lower.skin[:, 2] = np.clip((zz - (zl - 0.03)) / 0.12, 0.0, 1.0)
        m.add_mesh(lower)
    return m


# ====================================================================== rabbit model
RABBIT_JOINTS = [
    ("body", None, (0.0, 0.0, 0.105)),
    ("head", "body", (0.0, 0.115, 0.165)),
    ("ear_l", "head", (-0.020, 0.105, 0.225)),
    ("ear_r", "head", (0.020, 0.105, 0.225)),
    ("front", "body", (0.0, 0.095, 0.075)),
    ("hind", "body", (0.0, -0.075, 0.085)),
]
RABBIT = Skeleton(RABBIT_JOINTS)
RJ = RABBIT.index
FUR = (0.56, 0.49, 0.42)
FUR_LIGHT = (0.80, 0.75, 0.68)


def build_rabbit():
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    body = tube([(0, -0.165, 0.10), (0, -0.12, 0.115), (0, -0.03, 0.125), (0, 0.06, 0.12), (0, 0.125, 0.125)],
                [(0.030, 0.035), (0.078, 0.088), (0.080, 0.090), (0.062, 0.070), (0.036, 0.042)], segs=9,
                cap_start=True, cap_end=True, color=_c(FUR), frame_x=fx)
    _shade_by_height(body, 0.04, 0.16, FUR_LIGHT, FUR)
    body.set_skin(RJ["body"])
    m.add_mesh(body)
    m.add_mesh(ellipsoid(0.030, 0.030, 0.030, 7, 5, _c(WHITE), (0.0, -0.178, 0.125)).set_skin(RJ["body"]))
    head = ellipsoid(0.046, 0.062, 0.050, 9, 6, _c(FUR), (0.0, 0.165, 0.180))
    head.add_mesh(ellipsoid(0.012, 0.010, 0.010, 5, 4, (0.25, 0.14, 0.12, 1.0), (0.0, 0.226, 0.172)))
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.009, 0.011, 0.011, 5, 4, (0.05, 0.04, 0.04, 1.0), (s * 0.039, 0.180, 0.196)))
    head.set_skin(RJ["head"])
    m.add_mesh(head)
    from .mathutil import mat_chain, mat_rot_x, mat_rot_y, mat_translate
    for s, j in ((-1.0, RJ["ear_l"]), (1.0, RJ["ear_r"])):
        ear = ellipsoid(0.018, 0.008, 0.062, 6, 5, _c(FUR, 0.95), (0.0, 0.0, 0.058))
        inner = ear.nrm[:, 1] > 0.3
        ear.col[inner, :3] = (0.84, 0.64, 0.58)
        ear.transform(mat_chain(mat_translate(s * 0.020, 0.105, 0.222), mat_rot_y(s * 10.0), mat_rot_x(-12.0)))
        ear.set_skin(j)
        m.add_mesh(ear)
    for s in (-1.0, 1.0):
        fl = tube([(s * 0.034, 0.10, 0.085), (s * 0.036, 0.115, 0.03), (s * 0.036, 0.135, 0.0)], [0.02, 0.014, 0.014],
                  segs=5, cap_end=True, color=_c(FUR, 0.95))
        fl.set_skin(RJ["front"])
        m.add_mesh(fl)
        th = ellipsoid(0.036, 0.062, 0.055, 7, 5, _c(FUR, 0.97), (s * 0.062, -0.075, 0.075))
        th.set_skin(RJ["hind"], RJ["body"], 0.6)
        m.add_mesh(th)
        ft = ellipsoid(0.020, 0.058, 0.014, 6, 4, _c(FUR_LIGHT), (s * 0.064, -0.035, 0.014))
        ft.set_skin(RJ["hind"])
        m.add_mesh(ft)
    return m


# ====================================================================== squirrel model
SQUIRREL_JOINTS = [
    ("body", None, (0.0, 0.0, 0.075)),
    ("head", "body", (0.0, 0.080, 0.110)),
    ("front", "body", (0.0, 0.060, 0.060)),
    ("hind", "body", (0.0, -0.050, 0.065)),
    ("tail0", "body", (0.0, -0.095, 0.085)),
    ("tail1", "tail0", (0.0, -0.135, 0.150)),
    ("tail2", "tail1", (0.0, -0.120, 0.235)),
]
SQUIRREL = Skeleton(SQUIRREL_JOINTS)
SJ = SQUIRREL.index
SQ_FUR = (0.62, 0.30, 0.13)
SQ_DARK = (0.46, 0.21, 0.09)
SQ_BELLY = (0.93, 0.89, 0.80)


def build_squirrel():
    """A red squirrel: a slim body with a white belly, a round head with tufted ears, and a great bushy
    tail in three joints that it carries curled up over its back."""
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    body = tube([(0, -0.105, 0.075), (0, -0.07, 0.083), (0, -0.01, 0.086), (0, 0.045, 0.084), (0, 0.075, 0.090)],
                [(0.022, 0.024), (0.040, 0.044), (0.042, 0.046), (0.034, 0.038), (0.022, 0.026)], segs=10,
                cap_start=True, cap_end=True, color=_c(SQ_FUR), frame_x=fx)
    _shade_by_height(body, 0.045, 0.085, SQ_BELLY, SQ_FUR)
    _blend_y(body, SJ["hind"], SJ["body"], -0.09, -0.04)
    m.add_mesh(body)
    head = ellipsoid(0.028, 0.036, 0.029, 10, 7, _c(SQ_FUR), (0.0, 0.098, 0.118))
    _shade_by_height(head, 0.098, 0.118, SQ_BELLY, SQ_FUR)
    head.add_mesh(ellipsoid(0.014, 0.016, 0.013, 7, 5, _c(SQ_FUR, 1.05), (0.0, 0.128, 0.110)))       # the muzzle
    head.add_mesh(ellipsoid(0.005, 0.004, 0.004, 5, 4, (0.12, 0.08, 0.07, 1.0), (0.0, 0.143, 0.112)))  # the nose
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.008, 0.007, 0.008, 6, 4, (0.94, 0.90, 0.84, 1.0), (s * 0.020, 0.112, 0.128)))
        head.add_mesh(ellipsoid(0.0065, 0.006, 0.0068, 6, 4, (0.03, 0.03, 0.03, 1.0), (s * 0.023, 0.115, 0.129)))
        ear = ellipsoid(0.008, 0.004, 0.015, 6, 4, _c(SQ_FUR, 0.95), (s * 0.017, 0.090, 0.152))
        ear.add_mesh(tube([(s * 0.017, 0.090, 0.164), (s * 0.019, 0.088, 0.180)], [0.004, 0.0008], segs=4,
                          color=_c(SQ_DARK)))                                                       # the tufts
        head.add_mesh(ear)
    head.set_skin(SJ["head"])
    m.add_mesh(head)
    for s in (-1.0, 1.0):
        fl = tube([(s * 0.020, 0.058, 0.070), (s * 0.022, 0.066, 0.035), (s * 0.022, 0.076, 0.006)],
                  [0.009, 0.0065, 0.006], segs=5, cap_end=True, color=_c(SQ_FUR, 0.92))
        fl.set_skin(SJ["front"])
        m.add_mesh(fl)
        th = ellipsoid(0.020, 0.036, 0.032, 7, 5, _c(SQ_FUR, 0.96), (s * 0.030, -0.052, 0.058))
        th.set_skin(SJ["hind"], SJ["body"], 0.7)
        m.add_mesh(th)
        ft = ellipsoid(0.010, 0.030, 0.007, 6, 4, _c(SQ_DARK), (s * 0.032, -0.028, 0.007))
        ft.set_skin(SJ["hind"])
        m.add_mesh(ft)
    # the tail: one bushy, tapering body along a curve up over the back, with softer puffs along its sides;
    # each part follows the joint nearest to it
    path = [(0.0, -0.096, 0.080), (0.0, -0.124, 0.108), (0.0, -0.140, 0.150), (0.0, -0.140, 0.192),
            (0.0, -0.128, 0.234), (0.0, -0.106, 0.268), (0.0, -0.078, 0.290), (0.0, -0.052, 0.296)]
    radii = [(0.012, 0.012), (0.030, 0.026), (0.042, 0.034), (0.048, 0.038), (0.050, 0.038), (0.046, 0.034),
             (0.034, 0.026), (0.012, 0.010)]
    tail = tube(path, radii, segs=12, cap_start=True, cap_end=True, color=_c(SQ_FUR), frame_x=fx)
    rng = np.random.default_rng(5)
    for (x, y, z), (rx, ry) in zip(path[1:-1], radii[1:-1]):
        for side in (-1.0, 1.0):
            tail.add_mesh(ellipsoid(rx * 0.55, ry * 0.8, ry * 0.8, 7, 5, _c(SQ_FUR, rng.uniform(0.94, 1.08)),
                                    (side * rx * 0.55, y + rng.uniform(-0.006, 0.006), z)))
    zz = tail.pos[:, 2]
    tail.col[:, :3] *= np.clip(0.88 + (zz - 0.08) * 0.6, 0.88, 1.06)[:, None]      # (darker at the root)
    tail.skin[:, 0] = np.where(zz < 0.12, SJ["tail0"], np.where(zz < 0.205, SJ["tail1"], SJ["tail2"]))
    tail.skin[:, 1] = tail.skin[:, 0]
    tail.skin[:, 2] = 1.0
    m.add_mesh(tail)
    return m


# ====================================================================== adder model
# a chain of joints from the tail (the root) to the head, along +y; the body bends at each
SNAKE_N = 10
SNAKE_LEN = 0.86
SNAKE_JOINTS = [("s0", None, (0.0, -SNAKE_LEN * 0.5, 0.022))]
for _i in range(1, SNAKE_N):
    SNAKE_JOINTS.append(("s%d" % _i, "s%d" % (_i - 1), (0.0, -SNAKE_LEN * 0.5 + _i * SNAKE_LEN / (SNAKE_N - 1) * 0.94,
                                                      0.022)))
SNAKE = Skeleton(SNAKE_JOINTS)
SNAKE_BACK = (0.48, 0.44, 0.30)
SNAKE_ZIG = (0.12, 0.10, 0.08)
SNAKE_BELLY = (0.62, 0.58, 0.46)


def build_snake():
    """An adder: a body thick in the middle and tapering to the tail, a broad flat head, a dark zigzag
    down the back. Each part follows the joints of the chain nearest to it."""
    m = Mesh()
    ys = [j[2][1] for j in SNAKE_JOINTS]
    y0, y1 = -SNAKE_LEN * 0.5 - 0.02, ys[-1] + 0.02
    n = 26
    pts, radii = [], []
    for i in range(n):
        t = i / (n - 1)
        y = y0 + (y1 - y0) * t
        r = 0.024 * (math.sin(min(1.0, t * 1.25) * math.pi * 0.95) ** 0.6) + 0.003
        pts.append((0.0, y, 0.022))
        radii.append((r, r * 0.80))
    body = tube(pts, radii, segs=10, cap_start=True, color=_c(SNAKE_BACK), frame_x=(1.0, 0.0, 0.0))
    # the zigzag down the back, the paler belly
    yv = body.pos[:, 1]
    nx = body.nrm[:, 0]
    nz = body.nrm[:, 2]
    zig = 0.55 * np.sin(yv * 72.0)
    dark = (np.abs(nx - zig) < 0.30) & (nz > 0.15)
    body.col[dark, :3] = SNAKE_ZIG
    body.col[nz < -0.35, :3] = SNAKE_BELLY
    # skinned along the chain: each vertex between the two joints it lies between
    seg = ys[1] - ys[0]
    u = np.clip((yv - ys[0]) / seg, 0.0, SNAKE_N - 1.0)
    a = np.clip(np.floor(u - 0.5), 0, SNAKE_N - 2).astype(np.int64)
    w = np.clip((u - 0.5) - a, 0.0, 1.0)
    body.skin[:, 0] = a + 1
    body.skin[:, 1] = a
    body.skin[:, 2] = w
    m.add_mesh(body)
    head = ellipsoid(0.026, 0.040, 0.016, 10, 6, _c(SNAKE_BACK), (0.0, ys[-1] + 0.040, 0.026))
    hn = head.nrm[:, 2]
    head.col[hn < -0.3, :3] = SNAKE_BELLY
    head.add_mesh(ellipsoid(0.010, 0.016, 0.003, 6, 4, _c(SNAKE_ZIG), (0.0, ys[-1] + 0.036, 0.041)))   # a dark mark
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.005, 0.005, 0.005, 6, 4, (0.55, 0.16, 0.06, 1.0), (s * 0.018, ys[-1] + 0.056, 0.032)))
        head.add_mesh(ellipsoid(0.0022, 0.0030, 0.0030, 4, 3, (0.02, 0.02, 0.02, 1.0), (s * 0.0215, ys[-1] + 0.058, 0.033)))
    head.set_skin(SNAKE_N - 1)
    m.add_mesh(head)
    return m


_NODES = {}


# the builders of the animals' meshes by name (beasts.py adds the wolf and the bear)
MODELS = {"rabbit": build_rabbit, "squirrel": build_squirrel, "snake": build_snake, "deer": lambda: build_deer(False), "buck": lambda: build_deer(True),
          "goat": lambda: build_deer(False, goat=True), "pig": build_pig,
          "horse_bay": lambda: build_horse((0.42, 0.24, 0.13), (0.10, 0.08, 0.07), (0.07, 0.06, 0.05), blaze=True),
          "horse_grey": lambda: build_horse((0.70, 0.69, 0.66), (0.44, 0.43, 0.42), (0.86, 0.85, 0.82), socks=True)}


def _node(key):
    if key not in _NODES:
        _NODES[key] = MODELS[key]().to_node(key, skinned=True)
    return _NODES[key]


def _set(pose, j, h, p, r):
    pose[j].set(h, p, r)


# ====================================================================== behaviour
class Animal(Creature):
    """Shared senses and steering of the wild animals."""
    tallow = None                  # (how often it has tallow, (at least, at most)): see ANIMALS in stats.py
    walk_speed = 1.2
    flee_speed = 9.0
    turn_rate = 200.0
    sense_base = 12.0              # metres at which a motionless ranger is noticed
    sense_speed = 3.4              # extra metres per m/s the ranger moves
    roam = 18.0
    respawn_time = 200.0
    corpse_time = 420.0
    skeleton = None
    model = None

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.rng = random.Random(self.seed)
        self.state = "idle"
        self.timer = self.rng.uniform(1.0, 6.0)
        self.heading = yaw
        self.target = None
        self.alarm = 0.0
        self.node = game.creature_root.attachNewNode(self.kind + "_" + str(cid))
        self.geom = self.node.attachNewNode(_node(self.model))
        self.node.setShader(game.gfx.shaders.get("skinned"))
        self.node.setTexture(game.gfx.tex.detail)
        self.node.setTag("shadow", "skin")
        self.node.node().setBounds(BoundingSphere(LPoint3f(0, 0, self.height * 0.5), self.height * 1.6))
        self.node.node().setFinal(True)
        self.pose = self.skeleton.new_pose()
        self.world = [LMatrix4f() for _ in range(self.skeleton.count)]
        self.bones = self.skeleton.new_bones()
        self.root_shift = LVecBase3f(0, 0, 0)
        self.anim_time = self.rng.uniform(0.0, 10.0)
        self.phase = self.rng.uniform(0.0, 6.0)
        self.beat = 0                   # counts the hoofbeats
        self.gait = 0.0
        self.pitch = 0.0
        self.sense_timer = self.rng.uniform(0.0, 0.3)
        self.threat_dist = 999.0
        self.slow_t = 0.0                   # dazed (a blunt arrow): it runs at a part of its pace

    def daze(self, seconds):
        self.slow_t = max(self.slow_t, seconds)

    # ------------------------------------------------------------------ senses
    def notice_radius(self):
        p = self.game.player
        r = self.sense_base + self.sense_speed * p.speed
        if p.ducked:
            r *= SNEAK["animals"]
        return r * p.inventory.factor("quiet")

    def sense(self, dt):
        self.sense_timer -= dt
        if self.sense_timer > 0.0:
            return
        self.sense_timer = 0.2
        p = self.game.player
        px, py, _ = p.feet()
        self.threat_dist = math.hypot(px - self.x, py - self.y) if p.alive else 999.0

    def startle(self, x, y):
        """Something frightening happened at (x, y)."""
        if not self.alive:
            return
        self.flee_from(x, y, 1.0)

    def panic(self, seconds, origin):
        """Burning, it bolts (and keeps running while it burns)."""
        self.flee_from(origin[0], origin[1], max(1.0, seconds / 4.5))

    def flee_from(self, x, y, strength=1.0):
        away = heading_to(self.x - x, self.y - y)
        self.heading = wrap_angle(away + self.rng.uniform(-28.0, 28.0))
        self.state = "flee"
        self.timer = self.rng.uniform(3.5, 6.0) * strength
        self.alarm = 1.0

    def steer_clear(self, speed):
        """Turn away from water, cliffs and walls ahead."""
        look = 1.6 + speed * 0.45
        fx, fy = heading_vec(self.heading)
        if not self.blocked(self.x + fx * look, self.y + fy * look):
            return
        for off in (35.0, -35.0, 75.0, -75.0, 125.0, -125.0, 180.0):
            h = wrap_angle(self.heading + off)
            fx, fy = heading_vec(h)
            if not self.blocked(self.x + fx * look, self.y + fy * look):
                self.heading = h
                return

    def blocked(self, x, y):
        """Where it will not go (water, cliffs, the tower, outside the valley's ring)."""
        return self.game.world.physics.blocked_for_animals(x, y)

    def go(self, dt, speed):
        if self.slow_t > 0.0:
            speed *= BLUNT["slow"]
        self.steer_clear(speed)
        self.yaw = turn_towards(self.yaw, self.heading, self.turn_rate * dt * (1.0 + speed * 0.25))
        self.walk(dt, self.yaw, speed)

    def pick_roam_target(self):
        for _ in range(8):
            a = self.rng.uniform(0.0, math.tau)
            d = self.rng.uniform(4.0, self.roam)
            x = self.home[0] + math.cos(a) * d
            y = self.home[1] + math.sin(a) * d
            if not self.blocked(x, y):
                return x, y
        return self.home

    # ------------------------------------------------------------------ damage
    def on_hurt(self, amount, attacker, origin, kind):
        ox, oy = (origin[0], origin[1]) if origin is not None else (self.x + 1.0, self.y)
        self.flee_from(ox, oy, 1.5)
        self.game.creatures.alarm_animals(self.x, self.y, 26.0, ox, oy, self)

    def on_death(self, attacker):
        self.state = "dead"
        self.speed = 0.0
        self.death_side = self.rng.choice((-1.0, 1.0))
        big = self.height > 1.0
        self.game.sound.play("body_fall", 0.8 if big else 0.3, (self.x, self.y, self.z + 0.2),
                             1.1 if big else 1.5, delay=0.3)

    def respawn(self):
        super().respawn()
        self.state = "idle"
        self.timer = 3.0
        self.death_anim = 0.0
        self.node.setPos(self.x, self.y, self.z)

    def from_save(self, d):
        super().from_save(d)
        self.heading = self.yaw
        self.state = "idle" if self.alive else "dead"
        self.death_side = 1.0
        self.place()
        self.animate(0.0)

    def place(self):
        self.node.setPos(self.x, self.y, self.z)
        self.node.setH(self.yaw)

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        if not self.alive:
            self.death_anim = min(1.0, self.death_anim + dt / 0.8)
            self.update_dead(dt)
            if not self.removed and self.dead_time <= self.corpse_time:
                self.settle(dt)
                self.place()
                if self.death_anim < 1.0 or self.dead_time < 1.2:
                    self.animate(dt)
            return
        self.bleed(dt)
        if not self.alive:
            return
        self.slow_t = max(0.0, self.slow_t - dt)
        self.sense(dt)
        self.think(dt)
        self.place()
        # animals far away are posed less often
        d = self.threat_dist
        if d < 70.0 or (int(self.anim_time * 10.0) & 3) == 0:
            self.animate(dt)
        else:
            self.anim_time += dt

    def think(self, dt):
        raise NotImplementedError

    def animate(self, dt):
        raise NotImplementedError

    def apply_pose(self):
        self.skeleton.solve(self.pose, self.world, self.root_shift)
        self.skeleton.skin(self.world, self.bones)
        self.node.setShaderInput("bones", self.bones)
        self.carry_arrows()

    def joint_world(self):
        return self.world

    def skin(self):
        return SKINS.get(self.model), self.node, self.bones

    def interact(self, game):
        """Skinning is knife work."""
        if not self.alive and not self.looted:
            p = game.player
            if not p.inventory.has("knife"):
                game.message("You need a knife to skin the %s." % self.name.lower())
                return
            if p.weapon != "knife":
                p.select("knife")
            # tallow: a deer has some now and then, a bear always (none of it is left in one that burnt)
            if self.tallow and not self.scorched and game.rng.random() < self.tallow[0]:
                self.loot = list(self.loot) + [("tallow", game.rng.randint(self.tallow[1][0], self.tallow[1][1]))]
            self.tallow = None
            # fire spoils the kill: charred meat, and often a scorched hide
            if self.scorched:
                loot = []
                lost = False
                for item, count in self.loot:
                    if item == "raw_meat":
                        count = max(0, count - FIRE_ARROW["spoil_meat"] * self.scorched)
                    elif any(game.rng.random() < FIRE_ARROW["spoil_hide"] for _ in range(self.scorched)):
                        count = 0
                        lost = True
                    if count > 0:
                        loot.append((item, count))
                self.loot = loot
                self.scorched = 0
                game.message("The fire has charred the meat." + (" The hide is scorched: worth nothing." if lost else ""))
            # a dull knife spoils the work: half the meat, and the skin is torn more often than not
            if p.edge["knife"] < EDGE["dull"]:
                loot = []
                torn = False
                for item, count in self.loot:
                    if item == "raw_meat":
                        loot.append((item, (count + 1) // 2))
                    elif game.rng.random() < EDGE["dull_hide"]:
                        loot.append((item, count))
                    else:
                        torn = True
                self.loot = loot
                game.message("Your knife is dull: it tears more than it cuts." + (" The skin is ruined." if torn else ""))
            p.wear_edge("skin", "knife")
        super().interact(game)


class Deer(FileBody, Animal):
    kind = "deer"
    name = "Deer"
    skeleton = DEER
    radius = 0.42
    height = 1.45
    lie_drop = 0.74                 # how far the body comes down when it lies on its side (dead)
    HIT = DEER_HIT                  # where a hit hurts it most (see hit_factor)
    wound_slow = 0.38               # how much slower it runs, badly wounded
    max_health = ANIMALS["doe"]["health"]
    walk_speed = 1.25
    flee_speed = 9.6
    sense_base = 13.0
    sense_speed = 4.2
    roam = 22.0
    model_key = None                # (a kind of deer with a model of its own names it here)
    file_model = None               # ... and the spec of its model file (else the doe's or the stag's)
    use_files = True                # drawn from a model file (filebody.py) when there is one

    def __init__(self, game, cid, x, y, yaw=0.0, buck=False):
        self.model = self.model_key or ("buck" if buck else "deer")
        self.buck = buck
        super().__init__(game, cid, x, y, yaw)
        # a big animal gives more meat than a small one, and takes more killing
        if buck:
            self.name = "Stag"
            self.max_health = self.health = ANIMALS["stag"]["health"]
            self.loot = list(ANIMALS["stag"]["loot"])
        else:
            self.loot = list(ANIMALS["doe"]["loot"])
        self.tallow = ANIMALS["stag" if buck else "doe"].get("tallow")
        self.graze = 1.0
        self.watch = 0.0
        self.look_t = 0.0                   # until it raises its head again
        self.near_t = False                 # is the ranger near enough for that?
        self.stare_t = 0.0                  # how long it has been staring
        self.ear = 0.0
        self.death_side = 1.0
        self.animate(0.0)
        if self.use_files:
            self.file_spec = self.file_model or (STAG_MODEL if buck else DOE_MODEL)
            self.use_file_body()

    def loot_verb(self):
        return "Skin the " + ("stag" if self.buck else "deer")

    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        z = self.z
        if not self.alive:
            return [("body", (self.x - fx * 0.4, self.y - fy * 0.4, z + 0.22), (self.x + fx * 0.4, self.y + fy * 0.4, z + 0.22), 0.26)]
        hx = self.x + fx * 0.72
        hy = self.y + fy * 0.72
        hz = z + lerp(1.50, 0.62, self.graze)
        return [("body", (self.x - fx * 0.42, self.y - fy * 0.42, z + 0.97), (self.x + fx * 0.32, self.y + fy * 0.32, z + 0.97), 0.27),
                ("head", (hx, hy, hz), None, 0.15),
                ("body", (self.x + fx * 0.42, self.y + fy * 0.42, z + 1.05), (hx, hy, hz), 0.11)]

    def vitals(self):
        """The two places where a hit kills: the head, and the heart low in the chest."""
        fx, fy = heading_vec(self.yaw)
        head = (self.x + fx * 0.72, self.y + fy * 0.72, self.z + lerp(1.50, 0.62, self.graze))
        heart = (self.x + fx * 0.20, self.y + fy * 0.20, self.z + 0.90)
        return head, heart

    def hit_factor(self, pos, direction, zone, kind):
        """The nearer a blade or an arrow passes to the head or the heart, the worse the wound:
        about three times the harm through the middle of them, less than the plain harm in the
        belly or the haunch."""
        reach = 0.35 if kind == "arrow" else 0.15       # how deep it goes in
        best = 0.0
        note = None
        h = self.HIT
        for name, (vx, vy, vz), width, weight in zip(("head", "heart"), self.vitals(),
                                                     (h["head_width"], h["heart_width"]), (h["head"], h["heart"])):
            rx, ry, rz = vx - pos[0], vy - pos[1], vz - pos[2]
            t = clamp(rx * direction[0] + ry * direction[1] + rz * direction[2], 0.0, reach)
            miss = math.sqrt((rx - direction[0] * t) ** 2 + (ry - direction[1] * t) ** 2
                             + (rz - direction[2] * t) ** 2)
            f = weight * math.exp(-(miss / width) ** 2)
            if f > best:
                best = f
                note = name if miss < 0.6 * width else None
        return h["base"] + best, note

    def think(self, dt):
        st = self.state
        d = self.threat_dist
        notice = self.notice_radius()
        px, py, _ = self.game.player.feet()
        self.timer -= dt
        self.alarm = max(0.0, self.alarm - dt * 0.15)
        if st == "flee":
            sp = self.flee_speed * (1.0 if self.timer > 1.0 else 0.6)
            sp *= 1.0 - self.wound_slow + self.wound_slow * self.health / self.max_health      # a wounded deer cannot run as fast
            if d < 30.0:
                # keep running away, but do not turn sharply at speed
                away = heading_to(self.x - px, self.y - py)
                self.heading = turn_towards(self.heading, away, 70.0 * dt)
            self.go(dt, sp)
            if self.timer <= 0.0 and d > 34.0:
                self.state = "watch"
                self.timer = self.rng.uniform(3.0, 6.0)
            elif self.timer <= -6.0:
                self.timer = 2.0
            return
        # stalking (see STALK): a ducking ranger is made out only when he moves while it stares
        p = self.game.player
        stalk = p.ducked
        look = notice * STALK["look"]
        if stalk and st != "watch":
            notice *= STALK["duck"]
        if d < notice:
            self.flee_from(px, py)
            self.game.creatures.alarm_animals(self.x, self.y, 20.0, px, py, self)
            return
        if d < look:
            if not self.near_t:                     # he has come near: it soon raises its head
                self.look_t = self.rng.uniform(*STALK["first"])
            self.near_t = True
            self.look_t -= dt
        else:
            self.near_t = False
        if st != "watch" and d < look and (not stalk or self.look_t <= 0.0):
            self.state = "watch"
            self.timer = self.rng.uniform(*STALK["stare"])
            self.stare_t = 0.0
            st = "watch"
        if st == "watch":
            self.stare_t += dt
            if stalk and d < look and self.stare_t > STALK["grace"] and p.speed > STALK["still"]:
                self.flee_from(px, py)                      # it saw him move
                self.game.creatures.alarm_animals(self.x, self.y, 20.0, px, py, self)
                return
            self.face(px, py, dt, 90.0)
            self.settle(dt)
            if self.timer <= 0.0:
                if stalk:                                   # he kept still: it grazes on
                    self.state = "idle"
                    self.timer = self.rng.uniform(3.0, 9.0)
                    self.look_t = self.rng.uniform(*STALK["every"])
                else:
                    self.state = "idle" if d > look else "watch"
                    self.timer = self.rng.uniform(3.0, 9.0) if self.state == "idle" else 2.0
        elif st == "walk":
            tx, ty = self.target
            self.heading = heading_to(tx - self.x, ty - self.y)
            self.go(dt, self.walk_speed)
            if math.hypot(tx - self.x, ty - self.y) < 1.2 or self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(5.0, 14.0)
        else:
            self.settle(dt)
            if self.timer <= 0.0:
                self.target = self.pick_roam_target()
                self.state = "walk"
                self.timer = 20.0

    def animate(self, dt):
        self.anim_time += dt
        t = self.anim_time
        pose = self.pose
        sp = self.speed
        run = clamp((sp - 3.0) / 4.0, 0.0, 1.0)
        walk = clamp(sp / 1.2, 0.0, 1.0) * (1.0 - run)
        # the pace follows from the stride: walking, the legs swing so far and a foot is on the ground
        # half the time; in flight a bound is so long (the legs are 0.9 m long, for a deer of size 1)
        size = getattr(self, "scale", 1.0)
        long_w, swing, duty = four_legs(sp, 0.9 * size, 21.0, 1.2)
        long = long_w * (1.0 - run) + (1.9 * size + 0.28 * sp) * run
        self.phase += dt * math.tau * sp / long
        ph = self.phase
        beat = int(ph / math.pi)
        if beat != self.beat:
            self.beat = beat
            if run > 0.3 and self.alive:            # a deer in flight drums on the ground
                self.game.sound.play("hoof", 0.85, (self.x, self.y, self.z + 0.1), 1.0 / max(0.8, size), 0.08)
        grazing = 1.0 if (self.state == "idle" and self.alive) else 0.0
        if self.state == "idle" and math.sin(t * 0.23 + self.seed % 7) > 0.72:
            grazing = 0.0               # lifts its head now and then
        self.graze = damp(self.graze, grazing, 2.2, dt) if dt > 0 else grazing
        g = ease_in_out(self.graze)
        # ears and tail are never quite still
        ear_twitch = max(0.0, math.sin(t * 2.3 + self.phase * 0.01) - 0.9) * 180.0
        tail_flick = max(0.0, math.sin(t * 1.7 + 1.0) - 0.93) * 500.0
        alert = 1.0 if self.state in ("watch", "flee") else 0.0
        self.watch = damp(self.watch, alert, 6.0, dt) if dt > 0 else alert

        # legs
        c = math.cos(ph)
        aw = swing * (1.0 - run) * clamp(sp / 0.12, 0.0, 1.0)
        ar = 42.0 * run
        # walking: the legs of a diagonal go together; a foot on the ground moves back evenly
        da, ka = stride(ph, duty)
        db, kb = stride(ph + math.pi, duty)
        sa = (1.0 - 2.0 * ka) if da else -math.cos(math.pi * ka)
        sb = (1.0 - 2.0 * kb) if db else -math.cos(math.pi * kb)
        la = 0.0 if da else math.sin(math.pi * ka)
        lb = 0.0 if db else math.sin(math.pi * kb)
        if run > 0.01:
            # gallop: the fore pair and the hind pair work against each other
            f = math.sin(ph)
            h = math.sin(ph + 2.2)
            fl = fr = ar * f
            hl = hr = ar * h
            fk = 55.0 * run * max(0.0, math.cos(ph))
            hk = 50.0 * run * max(0.0, math.cos(ph + 2.2))
            fl2 = fr2 = fk
            hl2 = hr2 = hk
            fl += aw * sa
            fr += aw * sb
        else:
            fl = aw * sa
            fr = aw * sb
            hl = aw * sb
            hr = aw * sa
            fl2 = 32.0 * walk * la
            fr2 = 32.0 * walk * lb
            hl2 = 30.0 * walk * lb
            hr2 = 30.0 * walk * la
        # grazing: the fore legs give a little so the muzzle reaches down
        _set(pose, DJ["fl_u"], 0, fl + 6.0 * g, 0)
        _set(pose, DJ["fr_u"], 0, fr - 4.0 * g, 0)
        _set(pose, DJ["fl_l"], 0, -fl2 - 4.0 * g, 0)
        _set(pose, DJ["fr_l"], 0, -fr2, 0)
        _set(pose, DJ["hl_u"], 0, hl, 0)
        _set(pose, DJ["hr_u"], 0, hr, 0)
        _set(pose, DJ["hl_l"], 0, hl2, 0)
        _set(pose, DJ["hr_l"], 0, hr2, 0)
        bounce = 0.11 * run * abs(math.sin(ph + 0.6)) + 0.012 * walk * math.cos(2.0 * ph)
        body_p = 5.5 * run * math.sin(ph + 1.1) - 5.0 * g
        self.root_shift.set(0.0, 0.0, bounce - 0.03 * g)
        _set(pose, DJ["body"], 0.0, body_p, 1.5 * walk * c)
        neck_p = -92.0 * g + 10.0 * self.watch * (1.0 - g) - 16.0 * run + 3.0 * math.sin(t * 0.9) * (1.0 - run)
        _set(pose, DJ["neck"], 0.0, neck_p, 0.0)
        _set(pose, DJ["head"], 14.0 * math.sin(t * 0.6) * g * 0.4, -34.0 * g - body_p * 0.6 + 6.0 * run, 0.0)
        _set(pose, DJ["ear_l"], 0.0, -20.0 * self.watch + ear_twitch, 18.0 * (1.0 - self.watch))
        _set(pose, DJ["ear_r"], 0.0, -20.0 * self.watch + ear_twitch * 0.6, -18.0 * (1.0 - self.watch))
        _set(pose, DJ["tail"], 0.0, 70.0 * self.watch * run + tail_flick * 0.1 + 30.0 * self.watch, tail_flick)
        sl = getattr(self, "sleep_w", 0.0)
        if sl > 0.001 and self.alive:
            # asleep (a wild pig at night): lying on its side, its legs out, its head down, breathing slowly
            k = ease_in_out(sl)
            side = self.death_side
            breath = math.sin(t * 1.6) * 1.5
            _set(pose, DJ["body"], 0.0, 0.0, (80.0 + breath) * k * side)
            self.root_shift.set(0.0, 0.0, lerp(self.root_shift[2], -self.lie_drop * 0.95, k))
            _set(pose, DJ["neck"], 0.0, lerp(neck_p, -20.0, k), 0.0)
            _set(pose, DJ["head"], 0.0, lerp(pose[DJ["head"]][1], 12.0, k), 0.0)
            for j, a in (("fl_u", 22.0), ("fr_u", 14.0), ("hl_u", -14.0), ("hr_u", -24.0)):
                v = pose[DJ[j]]
                v.set(0.0, lerp(v[1], a, k), 0.0)
            for j, a in (("fl_l", -26.0), ("fr_l", -16.0), ("hl_l", 22.0), ("hr_l", 32.0)):
                v = pose[DJ[j]]
                v.set(0.0, lerp(v[1], a, k), 0.0)
        if not self.alive:
            k = ease_in_out(self.death_anim)
            side = self.death_side
            _set(pose, DJ["body"], 0.0, 0.0, 86.0 * k * side)
            self.root_shift.set(0.0, 0.0, -self.lie_drop * k)
            _set(pose, DJ["neck"], 0.0, lerp(neck_p, -28.0, k), 0.0)
            _set(pose, DJ["head"], 0.0, lerp(0.0, 20.0, k), 0.0)
            for j, a in (("fl_u", 28.0), ("fr_u", 12.0), ("hl_u", -18.0), ("hr_u", -30.0)):
                v = pose[DJ[j]]
                v.set(0.0, lerp(v[1], a, k), 0.0)
            for j, a in (("fl_l", -30.0), ("fr_l", -12.0), ("hl_l", 26.0), ("hr_l", 40.0)):
                v = pose[DJ[j]]
                v.set(0.0, lerp(v[1], a, k), 0.0)
        self.apply_pose()


class Goat(Deer):
    """A wild goat of the mountains: smaller than a deer, white, horned, and with sharper eyes."""
    kind = "goat"
    name = "Mountain goat"
    model_key = "goat"
    file_model = GOAT_MODEL
    free = True                     # it lives in the heights, outside the valley's ring
    scale = 0.80
    radius = 0.36
    height = 1.15
    max_health = ANIMALS["goat"]["health"]
    flee_speed = GOAT["flee_speed"]
    sense_base = Deer.sense_base * GOAT["sight"]
    sense_speed = Deer.sense_speed * GOAT["sight"]
    roam = 24.0
    respawn_time = 600.0

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, buck=False)
        self.name = "Mountain goat"
        self.max_health = self.health = ANIMALS["goat"]["health"]
        self.loot = list(ANIMALS["goat"]["loot"])
        self.tallow = ANIMALS["goat"].get("tallow")
        self.node.setScale(self.scale)

    def loot_verb(self):
        return "Skin the goat"

    def hit_shapes(self):
        k = self.scale
        out = []
        for name, a, b, r in super().hit_shapes():
            a = (self.x + (a[0] - self.x) * k, self.y + (a[1] - self.y) * k, self.z + (a[2] - self.z) * k)
            if b is not None:
                b = (self.x + (b[0] - self.x) * k, self.y + (b[1] - self.y) * k, self.z + (b[2] - self.z) * k)
            out.append((name, a, b, r * k))
        return out

    def _bad(self, x, y):
        """No place for a goat: off the land, in water, on the ice, or too steep even for it."""
        world = self.game.world
        ter = world.terrain
        if world.physics.roam(x, y) != (x, y) or math.hypot(x, y) < cfg.PLAY_RADIUS + 3.0:
            return True
        if ter.in_river(x, y) or ter.ice_at(x, y) > 0.5:
            return True
        gx, gy = ter.gradient(x, y)
        return gx * gx + gy * gy > 1.05

    def steer_clear(self, speed):
        look = 1.6 + speed * 0.45
        fx, fy = heading_vec(self.heading)
        if not self._bad(self.x + fx * look, self.y + fy * look):
            return
        for off in (35.0, -35.0, 75.0, -75.0, 125.0, -125.0, 180.0):
            h = wrap_angle(self.heading + off)
            fx, fy = heading_vec(h)
            if not self._bad(self.x + fx * look, self.y + fy * look):
                self.heading = h
                return

    def pick_roam_target(self):
        for _ in range(8):
            a = self.rng.uniform(0.0, math.tau)
            d = self.rng.uniform(4.0, self.roam)
            x = self.home[0] + math.cos(a) * d
            y = self.home[1] + math.sin(a) * d
            if not self._bad(x, y):
                return x, y
        return self.home

    def respawn(self):
        super().respawn()
        self.node.setScale(self.scale)


class WildPig(Deer):
    """A wild pig (the user's wish): a boar, a sow or a piglet. It lives in the woods in a small sounder and
    goes about as a deer does, its snout in the earth (a deer grazing), looking up now and then, and runs
    when it notices the ranger: low, heavy and short in the leg, it runs slower than a deer."""
    kind = "pig"
    name = "Wild pig"
    model_key = "pig"
    skeleton = PIG
    scale = 0.6                     # (its legs: how long its stride is, against a deer's)
    radius = 0.34
    height = 0.92
    walk_speed = 0.8
    flee_speed = 7.2
    sense_base = 11.0
    sense_speed = 3.6
    roam = 18.0
    respawn_time = 500.0
    lie_drop = 0.31                 # (lying on its side: its body 0.56 m up comes down to half its width, 0.25 m)
    HIT = PIG_HIT                   # tough: see stats.PIG_HIT
    wound_slow = 0.0                # hit, it runs on as fast as ever (the user's wish)

    def __init__(self, game, cid, x, y, yaw=0.0, kind="sow"):
        self.pig = kind                         # boar, sow or piglet
        self.file_model = BOAR_MODEL if kind == "boar" else SOW_MODEL
        self.small = 0.55 if kind == "piglet" else 1.0
        super().__init__(game, cid, x, y, yaw, buck=False)
        a = ANIMALS[kind]
        self.name = {"boar": "Boar", "sow": "Wild sow", "piglet": "Piglet"}[kind]
        self.max_health = self.health = a["health"]
        self.loot = list(a["loot"])
        self.tallow = a.get("tallow")
        self.node.setScale(self.small)
        self.voice_t = self.rng.uniform(1.0, 8.0)       # (when it grunts next)
        self.snorted = False
        self.sleep_w = 0.0                              # 0 awake .. 1 lying asleep
        self.snore_t = 0.0
        self.passes = 0                                 # (a boar: how many more times it charges)
        self.rolled = False                             # (has it made up its mind about the ranger this time?)
        self.stun = self.charge_t = self.charge_went = self.charge_len = self.stall = 0.0
        self.charge_h = 0.0
        self.charge_to = (x, y)
        self.charge_hit = False

    def loot_verb(self):
        return "Skin the " + {"boar": "boar", "sow": "sow", "piglet": "piglet"}[self.pig]

    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        z = self.z
        k = self.small
        if not self.alive:
            return [("body", (self.x - fx * 0.4 * k, self.y - fy * 0.4 * k, z + 0.2 * k),
                     (self.x + fx * 0.4 * k, self.y + fy * 0.4 * k, z + 0.2 * k), 0.24 * k)]
        hx, hy = self.x + fx * 0.60 * k, self.y + fy * 0.60 * k
        hz = z + lerp(0.58, 0.30, self.graze) * k
        return [("body", (self.x - fx * 0.40 * k, self.y - fy * 0.40 * k, z + 0.58 * k),
                 (self.x + fx * 0.30 * k, self.y + fy * 0.30 * k, z + 0.60 * k), 0.25 * k),
                ("head", (hx, hy, hz), None, 0.14 * k)]

    def vitals(self):
        fx, fy = heading_vec(self.yaw)
        k = self.small
        head = (self.x + fx * 0.60 * k, self.y + fy * 0.60 * k, self.z + lerp(0.58, 0.30, self.graze) * k)
        heart = (self.x + fx * 0.22 * k, self.y + fy * 0.22 * k, self.z + 0.45 * k)
        return head, heart

    # ------------------------------------------------------------------ the boar's charge (the user's wish)
    def _charge(self):
        """Lower the head, and then straight at where he stands now, and on past it."""
        p = self.game.player
        self.state = "charge"
        self.charge_t = 0.0
        self.charge_hit = False
        h = heading_to(p.x - self.x, p.y - self.y)
        fx, fy = heading_vec(h)
        d = math.hypot(p.x - self.x, p.y - self.y)
        self.charge_h = h
        self.charge_to = (p.x + fx * BOAR["overrun"], p.y + fy * BOAR["overrun"])
        self.charge_len = d + BOAR["overrun"]
        self.charge_went = 0.0
        self.stall = 0.0
        self.game.sound.play("snort", 1.0, (self.x, self.y, self.z + 0.5), 0.8)

    def _start_charging(self):
        if self.passes <= 0:
            self.passes = self.rng.randint(*BOAR["passes"])
        self._charge()
        if not self.game.flags.get("boar_charged"):
            self.game.flags["boar_charged"] = True
            self.game.message("The boar charges! Step aside.")

    def on_hurt(self, amount, attacker, origin, kind):
        if (self.pig == "boar" and self.alive and attacker is self.game.player and self.state not in ("charge", "turn")
                and self.threat_dist < BOAR["charge_range"]):
            self.sleep_w = 0.0
            self.game.creatures.alarm_animals(self.x, self.y, 26.0, self.x, self.y, self)
            self._start_charging()
            return
        super().on_hurt(amount, attacker, origin, kind)
        # a piglet hurt or killed by the ranger: its mother comes to defend it (the user's wish)
        if self.pig == "piglet" and attacker is self.game.player:
            sow = self._mother()
            if sow is not None:
                sow._defend()

    def _mother(self):
        """The nearest living sow within BOAR["mother"] metres (the sounder's sow)."""
        best, far = None, BOAR["mother"]
        for c in self.game.creatures.all:
            if isinstance(c, WildPig) and c.pig == "sow" and c.alive:
                d = math.hypot(c.x - self.x, c.y - self.y)
                if d < far:
                    best, far = c, d
        return best

    def _defend(self):
        """A sow whose piglet was hurt: she goes for the ranger as a boar does."""
        p = self.game.player
        if self.state in ("charge", "turn") or not p.alive or math.hypot(p.x - self.x, p.y - self.y) > BOAR["charge_range"]:
            return
        self.sleep_w = 0.0
        if self.passes <= 0:
            self.passes = self.rng.randint(*BOAR["passes"])
        self._charge()
        if not self.game.flags.get("sow_defends"):
            self.game.flags["sow_defends"] = True
            self.game.message("The sow comes to defend her young!")

    def _charging(self, dt):
        """The charge and the turn after it. Returns True while it is at it."""
        game = self.game
        p = game.player
        if self.state == "turn":
            self.settle(dt)
            self.face(p.x, p.y, dt, 160.0)
            self.charge_t += dt
            if self.charge_t >= BOAR["turn"]:
                if self.passes > 0 and p.alive and math.hypot(p.x - self.x, p.y - self.y) < BOAR["charge_range"] \
                        and not p.flare_lit:
                    self._charge()
                else:
                    self.state = "idle"
                    self.flee_from(p.x, p.y)
            return True
        if self.state != "charge":
            return False
        self.charge_t += dt
        if self.charge_t < BOAR["windup"]:
            # head down, a scrape of the hoof: it faces the line it will run
            self.settle(dt)
            self.yaw = turn_towards(self.yaw, self.charge_h, 400.0 * dt)
            return True
        if self.stun > 0.0:
            self.stun -= dt
            self.settle(dt)
            if self.stun <= 0.0:
                self._end_pass()
            return True
        x0, y0 = self.x, self.y
        self.heading = self.charge_h
        self.yaw = turn_towards(self.yaw, self.charge_h, 400.0 * dt)
        self.walk(dt, self.yaw, BOAR["speed"])
        went = math.hypot(self.x - x0, self.y - y0)
        self.charge_went += went
        # (a tree or a rock stops it: then it turns)
        self.stall = self.stall + dt if went < 0.3 * BOAR["speed"] * dt else 0.0
        px, py, pz = p.feet()
        if not self.charge_hit and p.alive and math.hypot(px - self.x, py - self.y) < BOAR["reach"] \
                and abs(pz - self.z) < 1.2:
            self.charge_hit = True
            res = p.take_hit(BOAR["damage"], self, foe="boar")
            if res == "parried":
                self.stun = BOAR["stun"]
                return True
            if res == "hit":
                p.buffs["dazed"] = list(BOAR["slow"])
                p.shake = max(p.shake, 0.5)
                p.view.punch(1.0)
                if not game.flags.get("boar_hit"):
                    game.flags["boar_hit"] = True
                    game.message("The boar's tusks rip into you!")
        if self.charge_went >= self.charge_len or self.stall > 0.4 or self.charge_t > 6.0:
            self._end_pass()
        return True

    def _end_pass(self):
        self.passes -= 1
        self.state = "turn"
        self.charge_t = 0.0
        self.stun = 0.0

    def think(self, dt):
        """As a deer, and it is heard: grunting now and then as it roots about, a snort when it bolts (the
        user's wish). At night it lies down on its side where it is and sleeps, snoring; a sleeping pig notices
        the ranger later, and when it does, or is hurt, it is up and away."""
        game = self.game
        pitch = {"boar": 0.85, "sow": 1.0, "piglet": 1.55}[self.pig]
        pos = (self.x, self.y, self.z + 0.5 * self.small)
        if self.alive and self._charging(dt):
            self.sleep_w = damp(self.sleep_w, 0.0, 5.0, dt)
            return
        # a boar that the ranger comes too near may go for him instead of running (once each time he comes)
        if self.pig == "boar" and self.alive and self.state != "flee":
            p = game.player
            d = math.hypot(p.x - self.x, p.y - self.y)
            if d < BOAR["near"] and p.alive and not p.flare_lit and self.threat_dist < self.notice_radius():
                if not self.rolled:
                    self.rolled = True
                    if self.rng.random() < BOAR["near_chance"]:
                        self.sleep_w = 0.0
                        self._start_charging()
                        return
            elif d > BOAR["near"] + 4.0:
                self.rolled = False
        night = game.world.sky.daylight < 0.25
        asleep = self.state == "sleep"
        self.sleep_w = damp(self.sleep_w, 1.0 if asleep else 0.0, 0.9 if asleep else 5.0, dt)
        if night and self.alive and self.state not in ("flee", "watch"):
            p = game.player
            if not (p.alive and self.threat_dist < self.notice_radius() * 0.45):
                if not asleep:
                    self.state = "sleep"
                    self.snore_t = self.rng.uniform(1.5, 4.0)
                    self.death_side = self.rng.choice((-1.0, 1.0))
                self.settle(dt)
                if self.sleep_w > 0.8:
                    self.snore_t -= dt
                    if self.snore_t <= 0.0:
                        self.snore_t = self.rng.uniform(2.4, 3.6)
                        game.sound.play("pig_snore", self.rng.uniform(0.6, 0.85) * self.small ** 0.5, pos,
                                        pitch * self.rng.uniform(0.96, 1.04))
                return
            if asleep:
                self.state = "idle"
                self.flee_from(p.x, p.y)                # woken: up and away
        elif asleep:
            self.state = "idle"                         # morning (or something else woke it)
            self.timer = 0.0
        super().think(dt)
        if not self.alive:
            return
        if self.state == "flee":
            if not self.snorted:
                self.snorted = True
                game.sound.play("snort", 0.9 * self.small ** 0.5, pos, pitch)
            return
        self.snorted = False
        self.voice_t -= dt
        if self.voice_t <= 0.0:
            self.voice_t = self.rng.uniform(4.0, 12.0)
            game.sound.play("grunt", self.rng.uniform(0.5, 0.85) * self.small ** 0.5, pos, pitch * self.rng.uniform(0.94, 1.06))

    def respawn(self):
        super().respawn()
        self.node.setScale(self.small)


class Rabbit(FileBody, Animal):
    kind = "rabbit"
    name = "Rabbit"
    model = "rabbit"
    file_spec = RABBIT_MODEL            # drawn from models/rabbit.glb when it is there (filebody.py)
    skeleton = RABBIT
    radius = 0.14
    height = 0.30
    max_health = ANIMALS["rabbit"]["health"]
    walk_speed = 1.6
    flee_speed = 6.6
    turn_rate = 420.0
    sense_base = 5.0
    sense_speed = 1.6
    roam = 11.0
    reach = 2.2
    respawn_time = 150.0

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.loot = list(ANIMALS["rabbit"]["loot"])
        self.hop = 0.0                 # 0 .. 1 through the current hop, 0 = on the ground
        self.hop_speed = 0.0
        self.upright = 0.0
        self.death_side = 1.0
        self.zig = 0.0
        self.animate(0.0)
        self.use_file_body()

    def loot_verb(self):
        return "Skin the rabbit"

    def hit_shapes(self):
        return [("body", (self.x, self.y, self.z + 0.12 + 0.10 * math.sin(self.hop * math.pi)), None, 0.17)]

    def think(self, dt):
        d = self.threat_dist
        notice = self.notice_radius()
        px, py, _ = self.game.player.feet()
        self.timer -= dt
        st = self.state
        if st != "flee" and d < notice:
            self.flee_from(px, py, 0.6)
            st = "flee"
        hopping = self.hop > 0.0
        want = 0.0
        if st == "flee":
            want = self.flee_speed
            self.zig -= dt
            if self.zig <= 0.0 and not hopping:
                away = heading_to(self.x - px, self.y - py) if d < 25.0 else self.heading
                self.heading = wrap_angle(away + self.rng.uniform(-55.0, 55.0))
                self.zig = self.rng.uniform(0.3, 0.8)
            if self.timer <= 0.0 and d > notice * 2.2:
                self.state = "watch"
                self.timer = self.rng.uniform(2.0, 5.0)
        elif st == "walk":
            tx, ty = self.target
            if not hopping:
                self.heading = heading_to(tx - self.x, ty - self.y) + self.rng.uniform(-15.0, 15.0)
            want = self.walk_speed
            if math.hypot(tx - self.x, ty - self.y) < 0.6 or self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(2.0, 7.0)
        elif st == "watch":
            if self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(1.0, 5.0)
        else:
            if d < notice * 1.8:
                self.state = "watch"
                self.timer = self.rng.uniform(1.5, 4.0)
            elif self.timer <= 0.0:
                self.target = self.pick_roam_target()
                self.state = "walk"
                self.timer = 8.0
        # movement happens in hops
        if hopping:
            dur = 0.24 if self.hop_speed > 3.0 else 0.34
            self.hop += dt / dur
            self.go(dt, self.hop_speed)
            if self.hop >= 1.0:
                self.hop = 0.0
                self.pause = 0.02 if st == "flee" else self.rng.uniform(0.08, 0.5)
        else:
            self.settle(dt)
            self.pause = getattr(self, "pause", 0.0) - dt
            if want > 0.0 and self.pause <= 0.0:
                self.hop = 0.001
                self.hop_speed = want
                self.yaw = turn_towards(self.yaw, self.heading, 70.0)

    def animate(self, dt):
        self.anim_time += dt
        t = self.anim_time
        pose = self.pose
        h = self.hop
        air = math.sin(h * math.pi) if h > 0.0 else 0.0
        fast = clamp(self.hop_speed / 6.0, 0.3, 1.0)
        up = 1.0 if (self.state == "watch" and h <= 0.0 and self.alive) else 0.0
        self.upright = damp(self.upright, up, 7.0, dt) if dt > 0 else up
        u = self.upright
        nose = math.sin(t * 9.0) * 1.5
        pitch = (16.0 * math.cos(h * math.pi)) * (1.0 if h > 0.0 else 0.0) * fast + 46.0 * u
        self.root_shift.set(0.0, 0.0, 0.13 * air * fast + 0.045 * u)
        _set(pose, RJ["body"], 0.0, pitch, 0.0)
        _set(pose, RJ["head"], 14.0 * math.sin(t * 0.8) * u, -pitch * 0.75 + nose, 0.0)
        ear = -34.0 * air * fast + 10.0 * u + max(0.0, math.sin(t * 1.9) - 0.92) * 150.0
        _set(pose, RJ["ear_l"], 0.0, ear, 6.0)
        _set(pose, RJ["ear_r"], 0.0, ear * 0.9, -6.0)
        _set(pose, RJ["front"], 0.0, (40.0 * (h - 0.5) * 2.0 * (1.0 if h > 0.0 else 0.0)) * fast + 24.0 * u, 0.0)
        _set(pose, RJ["hind"], 0.0, (-62.0 * air + 24.0 * h) * fast * (1.0 if h > 0.0 else 0.0) - 34.0 * u, 0.0)
        if not self.alive:
            k = ease_in_out(self.death_anim)
            _set(pose, RJ["body"], 0.0, 0.0, 88.0 * k * self.death_side)
            self.root_shift.set(0.0, 0.0, -0.045 * k)
            _set(pose, RJ["hind"], 0.0, -30.0 * k, 0.0)
            _set(pose, RJ["front"], 0.0, 20.0 * k, 0.0)
        self.apply_pose()


class Squirrel(FileBody, Animal):
    """A red squirrel that keeps to one tree. It forages in the grass near it, sits up to nibble and flicks
    its tail; startled, it runs for its tree and up the trunk, waits there until the ranger has gone some
    way off, and comes down again. Up the tree it can still be shot, and falls."""
    kind = "squirrel"
    name = "Squirrel"
    model = "squirrel"
    skeleton = SQUIRREL
    radius = 0.10
    height = 0.22
    max_health = ANIMALS["squirrel"]["health"]
    walk_speed = 1.3
    flee_speed = 5.2
    turn_rate = 480.0
    sense_base = 7.0
    sense_speed = 2.0
    roam = 6.0
    reach = 2.2
    respawn_time = 180.0

    def __init__(self, game, cid, x, y, yaw=0.0, tree=None):
        super().__init__(game, cid, x, y, yaw)
        self.loot = list(ANIMALS["squirrel"]["loot"])
        self.tree = tree or (x, y, 0.3)         # (x, y, radius) of its tree
        self.hop = 0.0
        self.hop_speed = 0.0
        self.upright = 0.0
        self.vertical = 0.0                     # 0 on the ground .. 1 on the trunk, head up
        self.top = 0.0                          # how high up the trunk it goes this time
        self.death_side = 1.0
        self.zig = 0.0
        self.animate(0.0)
        self.file_spec = SQUIRREL_MODEL
        self.use_file_body()

    def loot_verb(self):
        return "Skin the squirrel"

    def hit_shapes(self):
        z = self.z + 0.07 + 0.06 * self.vertical + 0.08 * math.sin(self.hop * math.pi)
        return [("body", (self.x, self.y, z), None, 0.12)]

    # ------------------------------------------------------------------ the tree
    def trunk_point(self):
        """Where on its tree's bark it climbs: on the side towards where it is."""
        tx, ty, tr = self.tree
        a = math.atan2(self.y - ty, self.x - tx)
        return tx + math.cos(a) * (tr + 0.08), ty + math.sin(a) * (tr + 0.08)

    def on_trunk(self):
        return self.state in ("climb", "perch", "descend")

    def flee_from(self, x, y, strength=1.0):
        """Frightened: up the tree (or further up, if it is coming down)."""
        self.alarm = 1.0
        if self.state in ("climb", "perch"):
            self.timer = max(self.timer, 6.0)
            return
        if self.state == "descend":
            self.state = "climb"
            return
        self.state = "flee"
        self.timer = 8.0

    def pick_roam_target(self):
        tx, ty, tr = self.tree
        phys = self.game.world.physics
        for _ in range(8):
            a = self.rng.uniform(0.0, math.tau)
            d = self.rng.uniform(tr + 1.0, tr + self.roam)
            x, y = tx + math.cos(a) * d, ty + math.sin(a) * d
            if not phys.blocked_for_animals(x, y):
                return x, y
        return self.home

    # ------------------------------------------------------------------ thinking
    def think(self, dt):
        d = self.threat_dist
        notice = self.notice_radius()
        self.timer -= dt
        st = self.state
        if st in ("climb", "perch", "descend"):
            self._trunk(dt, d, notice)
            return
        if st != "flee" and d < notice:
            px, py, _ = self.game.player.feet()
            self.flee_from(px, py)
            st = self.state
        hopping = self.hop > 0.0
        want = 0.0
        if st == "flee":
            cx, cy = self.trunk_point()
            if math.hypot(cx - self.x, cy - self.y) < 0.35 or self.timer <= 0.0:
                self.state = "climb"
                self.hop = 0.0
                self.x, self.y = cx, cy
                ground = self.game.world.terrain.height(cx, cy)
                self.top = ground + self.rng.uniform(2.4, 4.2)
                return
            self.heading = heading_to(cx - self.x, cy - self.y)
            want = self.flee_speed
        elif st == "walk":
            tx, ty = self.target
            if not hopping:
                self.heading = heading_to(tx - self.x, ty - self.y) + self.rng.uniform(-20.0, 20.0)
            want = self.walk_speed
            if math.hypot(tx - self.x, ty - self.y) < 0.5 or self.timer <= 0.0:
                self.state = "forage"
                self.timer = self.rng.uniform(3.0, 9.0)
        elif st in ("forage", "watch"):
            if d < notice * 1.6 and st == "forage":
                self.state = "watch"
                self.timer = self.rng.uniform(1.5, 3.5)
            elif self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(0.5, 3.0)
        else:
            if self.timer <= 0.0:
                self.target = self.pick_roam_target()
                self.state = "walk"
                self.timer = 7.0
        # on the ground it moves in quick bounds
        if hopping:
            dur = 0.18 if self.hop_speed > 3.0 else 0.26
            self.hop += dt / dur
            # (running for its tree it does not steer round the trunk it is making for)
            if st == "flee":
                self.yaw = turn_towards(self.yaw, self.heading, self.turn_rate * dt * 2.0)
                self.walk(dt, self.yaw, self.hop_speed)
            else:
                self.go(dt, self.hop_speed)
            if self.hop >= 1.0:
                self.hop = 0.0
                self.pause = 0.0 if st == "flee" else self.rng.uniform(0.05, 0.35)
        else:
            self.settle(dt)
            self.pause = getattr(self, "pause", 0.0) - dt
            if want > 0.0 and self.pause <= 0.0:
                self.hop = 0.001
                self.hop_speed = want
                self.yaw = turn_towards(self.yaw, self.heading, 90.0)

    def _trunk(self, dt, d, notice):
        """Up the tree, waiting there, and down again."""
        tx, ty, _tr = self.tree
        self.yaw = turn_towards(self.yaw, heading_to(tx - self.x, ty - self.y), 720.0 * dt)
        self.speed = 0.0
        ground = self.game.world.terrain.height(self.x, self.y)
        if self.state == "climb":
            self.z = min(self.top, self.z + 2.8 * dt)
            self.speed = 2.8
            if self.z >= self.top - 1e-3:
                self.state = "perch"
                self.timer = self.rng.uniform(6.0, 12.0)
        elif self.state == "perch":
            if d < notice * 2.5:
                self.timer = max(self.timer, 3.0)           # it does not come down while he is near
            if self.timer <= 0.0:
                self.state = "descend"
        else:
            if d < notice:
                self.state = "climb"
                return
            self.z = max(ground, self.z - 1.6 * dt)
            self.speed = 1.6
            if self.z <= ground + 1e-3:
                self.state = "idle"
                self.timer = self.rng.uniform(1.0, 3.0)
                ax, ay = heading_vec(self.yaw + 180.0)       # (a step back from the bark)
                self.x += ax * 0.12
                self.y += ay * 0.12

    # ------------------------------------------------------------------ the body
    def animate(self, dt):
        self.anim_time += dt
        t = self.anim_time
        pose = self.pose
        h = self.hop
        air = math.sin(h * math.pi) if h > 0.0 else 0.0
        fast = clamp(self.hop_speed / 5.0, 0.3, 1.0)
        trunk = 1.0 if (self.alive and self.on_trunk()) else 0.0
        sit = 1.0 if (self.alive and self.state in ("forage", "watch") and h <= 0.0) else 0.0
        k = 7.0 * dt if dt > 0 else 1.0
        self.upright += (sit - self.upright) * min(1.0, k)
        self.vertical += (trunk - self.vertical) * min(1.0, k * 1.6)
        u, v = self.upright, self.vertical
        nibble = math.sin(t * 13.0) * 4.0 * (1.0 if self.state == "forage" else 0.0)
        climbing = self.speed > 0.1 and v > 0.5
        pitch = 14.0 * math.cos(h * math.pi) * (1.0 if h > 0.0 else 0.0) * fast + 52.0 * u * (1.0 - v) + 90.0 * v
        self.root_shift.set(0.0, -0.05 * v, 0.10 * air * fast + 0.03 * u + 0.02 * v)
        _set(pose, SJ["body"], 0.0, pitch, 0.0)
        look = 18.0 * math.sin(t * 0.9) * (u + v)
        _set(pose, SJ["head"], look, -pitch * 0.7 + nibble + (25.0 * v if not climbing else 10.0 * v), 0.0)
        step = math.sin(t * 22.0) if climbing else 0.0
        _set(pose, SJ["front"], 0.0, (36.0 * (h - 0.5) * 2.0 * (1.0 if h > 0.0 else 0.0)) * fast + 70.0 * u * (1.0 - v)
             + 30.0 * step, 0.0)
        _set(pose, SJ["hind"], 0.0, (-50.0 * air + 20.0 * h) * fast * (1.0 if h > 0.0 else 0.0) - 50.0 * u * (1.0 - v)
             - 30.0 * step, 0.0)
        # the tail: curled up over the back when it sits, streaming out behind when it runs, hanging below it
        # on the trunk; and now and then a flick
        flick = max(0.0, math.sin(t * 2.3 + self.seed % 5) - 0.85) * 120.0
        run = clamp(self.hop_speed / 5.0, 0.0, 1.0) * (1.0 if h > 0.0 else 0.0)
        _set(pose, SJ["tail0"], 0.0, -40.0 * run - 30.0 * v + 8.0 * u + flick * 0.4, 0.0)
        _set(pose, SJ["tail1"], 0.0, -25.0 * run - 25.0 * v + 10.0 * u + flick * 0.3, 0.0)
        _set(pose, SJ["tail2"], 0.0, -20.0 * run - 10.0 * v + 15.0 * u + flick * 0.5, 0.0)
        if not self.alive:
            kd = ease_in_out(self.death_anim)
            _set(pose, SJ["body"], 0.0, 0.0, 88.0 * kd * self.death_side)
            self.root_shift.set(0.0, 0.0, -0.035 * kd)
            _set(pose, SJ["tail0"], 0.0, -45.0 * kd, 0.0)
            _set(pose, SJ["tail1"], 0.0, -30.0 * kd, 0.0)
            _set(pose, SJ["tail2"], 0.0, -10.0 * kd, 0.0)
        self.apply_pose()


class Snake(Animal):
    """An adder, in the warm grass of the great meadow beyond the pass. It lies coiled in the sun or slides
    about near its place.
    Come near and it raises its head and hisses; come nearer and it strikes. Half its bites carry venom
    (FOES["snake"]). Struck, it bites back if it can, else it slides away. Its numbers: stats.ADDER."""
    kind = "snake"
    name = "Adder"
    model = "snake"
    skeleton = SNAKE
    radius = 0.12
    height = 0.10
    max_health = ANIMALS["snake"]["health"]
    walk_speed = 0.45
    flee_speed = 1.3
    turn_rate = 160.0
    roam = 5.0
    reach = 2.0
    respawn_time = 300.0
    shy = False                         # (it does not run from every noise like a deer)
    foe = "snake"
    free = True                         # it lives on the great meadow beyond the pass, outside the valley's ring

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.loot = list(ANIMALS["snake"]["loot"])
        self.state = "coil"
        self.timer = self.rng.uniform(5.0, 20.0)
        self.coil = 1.0                 # 0 stretched out .. 1 coiled up
        self.rise = 0.0                 # 0 flat .. 1 head raised to strike
        self.strike_t = -1.0
        self.bitten = False
        self.cool = 0.0
        self.death_side = 1.0
        self.hiss_t = 0.0
        self.animate(0.0)

    def loot_verb(self):
        return "Skin the adder"

    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        k = 0.15 + 0.35 * (1.0 - self.coil)
        z = self.z + 0.04 + 0.05 * self.rise
        return [("body", (self.x - fx * k, self.y - fy * k, self.z + 0.04), (self.x + fx * k, self.y + fy * k, z), 0.09)]

    def flee_from(self, x, y, strength=1.0):
        """An adder does not bolt at a noise: it only slides off when it is struck and cannot strike back."""
        self.alarm = 1.0

    def on_hurt(self, amount, attacker, origin, kind):
        self.alarm = 1.0
        if self.threat_dist < ADDER["strike"] + 0.4:
            self.state = "alert"
            self.timer = 0.0
            self.cool = 0.0
        else:
            ox, oy = (origin[0], origin[1]) if origin is not None else (self.x + 1.0, self.y)
            self.heading = heading_to(self.x - ox, self.y - oy)
            self.state = "slide"
            self.timer = self.rng.uniform(4.0, 7.0)

    # ------------------------------------------------------------------ thinking
    def think(self, dt):
        p = self.game.player
        px, py, pz = p.feet()
        d = self.threat_dist
        self.timer -= dt
        self.cool = max(0.0, self.cool - dt)
        st = self.state
        if st == "strike":
            self._strike(dt, p)
            return
        if d < ADDER["warn"] and abs(pz - self.z) < 1.2 and st not in ("slide",):
            if st != "alert":
                self.state = st = "alert"
                self.game.flags["snake_seen"] = True
            self.face(px, py, dt, 220.0)
            self.settle(dt)
            self.hiss_t -= dt
            if self.hiss_t <= 0.0:
                self.hiss_t = self.rng.uniform(1.2, 2.2)
                self.game.sound.play("sizzle", 0.35, (self.x, self.y, self.z + 0.1), 1.9)
            if d < ADDER["strike"] and self.cool <= 0.0 and p.alive:
                self.state = "strike"
                self.strike_t = 0.0
                self.bitten = False
            return
        if st == "alert":
            self.state = "coil"
            self.timer = self.rng.uniform(4.0, 10.0)
        if st == "slide":
            self.go(dt, self.flee_speed)
            if self.timer <= 0.0:
                self.state = "coil"
                self.timer = self.rng.uniform(8.0, 20.0)
        elif st == "crawl":
            tx, ty = self.target
            self.heading = heading_to(tx - self.x, ty - self.y)
            self.go(dt, self.walk_speed)
            if math.hypot(tx - self.x, ty - self.y) < 0.4 or self.timer <= 0.0:
                self.state = "coil"
                self.timer = self.rng.uniform(10.0, 30.0)
        else:
            self.settle(dt)
            if self.timer <= 0.0:
                self.target = self.pick_roam_target()
                self.state = "crawl"
                self.timer = 15.0

    def _strike(self, dt, p):
        """It draws back its head and lunges: if the ranger is still within reach, it bites."""
        self.strike_t += dt
        t = self.strike_t
        px, py, _pz = p.feet()
        self.face(px, py, dt, 300.0)
        self.settle(dt)
        if not self.bitten and t >= ADDER["windup"]:
            self.bitten = True
            self.game.sound.play("sizzle", 0.5, (self.x, self.y, self.z + 0.1), 2.4)
            if self.threat_dist < ADDER["strike"] + 0.35 and p.alive:
                result = p.take_hit(ADDER["damage"], self, kind="melee", foe=self.foe)
                if result == "hit":
                    self.game.message("The adder bites!")
        if t >= ADDER["windup"] + ADDER["recover"]:
            self.state = "alert"
            self.cool = ADDER["cooldown"]

    # ------------------------------------------------------------------ the body
    def animate(self, dt):
        self.anim_time += dt
        t = self.anim_time
        pose = self.pose
        st = self.state if self.alive else "dead"
        coil_to = 1.0 if st == "coil" else 0.0
        rise_to = 1.0 if st in ("alert", "strike") else 0.0
        k = min(1.0, (dt if dt > 0 else 1.0) * 3.0)
        self.coil += (coil_to - self.coil) * k
        self.rise += (rise_to - self.rise) * min(1.0, k * 2.0)
        moving = st in ("crawl", "slide")
        wave = 0.0 if not moving else 1.0
        speed = 7.0 if st == "slide" else 4.0
        lunge = 0.0
        if st == "strike":
            f = self.strike_t / ADDER["windup"]
            lunge = -0.6 if f < 0.75 else (1.0 if f < 1.25 else max(0.0, 1.0 - (f - 1.25) * 2.0))
        for i in range(SNAKE_N):
            u = i / (SNAKE_N - 1)
            # coiled: every joint turns alike, a loop; moving: a wave running from head to tail; raised:
            # the front of the body lifts in an S, ready to strike
            # (the coil tightens towards the head, a spiral, and the head rests up on top of it)
            h = self.coil * (30.0 + 26.0 * u) + wave * 34.0 * math.sin(t * speed - u * 7.5) * (0.4 + 0.6 * u)
            front = max(0.0, (u - 0.55) / 0.45)
            p_ = -self.rise * (40.0 * front if u < 0.85 else -30.0) - lunge * 25.0 * front
            p_ -= self.coil * (9.0 if u > 0.6 else 0.0)
            if self.rise > 0.01 and u >= 0.55:
                h += self.rise * 25.0 * math.sin(u * 9.0)
            if not self.alive:
                h = 12.0 * math.sin(u * 5.0 + self.seed % 3)
                p_ = 0.0
            roll = 170.0 * ease_in_out(self.death_anim) * self.death_side if (i == 0 and not self.alive) else 0.0
            _set(pose, i, h if i > 0 else 0.0, p_ if i > 0 else 0.0, roll)       # (dead: belly up)
        self.root_shift.set(0.0, 0.0, 0.0)
        self.apply_pose()
