"""The wolves and the bear: one way of building a four-legged body from a list of measures, one
way of moving it, and two minds. The wolves keep away from people; the bear keeps to its cave,
walks to the water to drink, and goes for a ranger who comes too near (but not for long)."""
import math

import numpy as np

from . import animals
from . import config as cfg
from .animals import Animal, _c, _set, _shade_by_height
from .mathutil import (angle_diff, clamp, damp, ease_in_out, four_legs, heading_to, heading_vec, lerp, mat_chain,
                       mat_rot_x, mat_rot_y, mat_translate, stride, turn_towards, wrap_angle)
from .meshgen import Mesh, ellipsoid, tube
from .skeleton import Skeleton
from .filebody import FileBody
from .stats import (ANIMALS, BEAR, BEAR_MODEL, FOX, FOX_MODEL, LION, LION_MODEL, SNEAK, WARG, WARG_MODEL, WOLF,
                    WOLF_MODEL)

# ====================================================================== the measures
# rings of the trunk, neck, head and tail: (y, z, half width, half height); +Y is forward
WOLF_BODY = dict(
    z=0.60,
    trunk=[(-0.50, 0.60, 0.05, 0.07), (-0.42, 0.60, 0.115, 0.135), (-0.22, 0.585, 0.130, 0.155),
           (0.05, 0.575, 0.135, 0.165), (0.26, 0.59, 0.135, 0.180), (0.40, 0.62, 0.085, 0.125)],
    neck=[(0.32, 0.64, 0.100, 0.125), (0.44, 0.72, 0.085, 0.100), (0.54, 0.79, 0.075, 0.085)],
    head=[(0.50, 0.81, 0.070, 0.075), (0.58, 0.82, 0.078, 0.080), (0.68, 0.79, 0.050, 0.050),
          (0.78, 0.765, 0.034, 0.032), (0.82, 0.76, 0.024, 0.022)],
    ear=dict(x=0.055, y=0.535, z=0.885, rx=0.030, ry=0.012, rz=0.062, lean=16.0),
    tail=[(-0.48, 0.63, 0.040, 0.040), (-0.60, 0.50, 0.062, 0.062), (-0.66, 0.34, 0.050, 0.050),
          (-0.67, 0.22, 0.016, 0.016)],
    front=dict(x=0.085, y=0.27, top=0.56, knee=0.29, r_top=0.062, r_knee=0.036, r_foot=0.030, paw=0.040),
    hind=dict(x=0.095, y=-0.36, y_knee=-0.44, top=0.58, knee=0.30, r_top=0.085, r_knee=0.038, r_foot=0.030, paw=0.040),
    coat=(0.44, 0.43, 0.42), back=(0.27, 0.27, 0.28), belly=(0.72, 0.70, 0.66), muzzle=(0.62, 0.60, 0.56),
)
BEAR_BODY = dict(
    z=0.84,
    trunk=[(-0.90, 0.84, 0.10, 0.13), (-0.82, 0.85, 0.24, 0.28), (-0.66, 0.86, 0.32, 0.36), (-0.40, 0.85, 0.36, 0.40),
           (-0.10, 0.84, 0.37, 0.41), (0.16, 0.86, 0.38, 0.43), (0.38, 0.89, 0.38, 0.45), (0.54, 0.91, 0.33, 0.39),
           (0.66, 0.92, 0.25, 0.30)],
    neck=[(0.52, 0.94, 0.27, 0.31), (0.74, 0.97, 0.22, 0.24), (0.90, 1.00, 0.185, 0.19)],
    head=[(0.84, 1.01, 0.175, 0.175), (0.98, 1.01, 0.185, 0.175), (1.12, 0.97, 0.120, 0.110),
          (1.24, 0.945, 0.082, 0.072), (1.29, 0.94, 0.058, 0.050)],
    ear=dict(x=0.135, y=0.93, z=1.175, rx=0.055, ry=0.022, rz=0.055, lean=24.0),
    tail=[(-0.86, 0.90, 0.06, 0.06), (-0.95, 0.86, 0.05, 0.05), (-0.99, 0.80, 0.02, 0.02)],
    front=dict(x=0.24, y=0.44, top=0.74, knee=0.38, r_top=0.165, r_knee=0.125, r_foot=0.112, paw=0.140),
    hind=dict(x=0.25, y=-0.60, y_knee=-0.66, top=0.76, knee=0.40, r_top=0.205, r_knee=0.130, r_foot=0.115, paw=0.145),
    coat=(0.27, 0.18, 0.11), back=(0.19, 0.13, 0.08), belly=(0.23, 0.15, 0.09), muzzle=(0.50, 0.37, 0.24),
)


def _scaled(body, k):
    """The same animal, k times as big."""
    out = {}
    for key, v in body.items():
        if key in ("coat", "back", "belly", "muzzle"):
            out[key] = v
        elif isinstance(v, dict):
            out[key] = {n: (q if n == "lean" else q * k) for n, q in v.items()}
        elif isinstance(v, list):
            out[key] = [tuple(q * k for q in row) for row in v]
        else:
            out[key] = v * k
    return out


BEAR_BODY = _scaled(BEAR_BODY, BEAR["size"])


def _fox_body():
    """A fox is built like a small, slender wolf with big ears and a long brush."""
    b = _scaled(WOLF_BODY, 0.56)
    b["trunk"] = [(y, z, rx * 0.90, rz * 0.92) for y, z, rx, rz in b["trunk"]]
    b["ear"] = dict(x=0.034, y=0.300, z=0.522, rx=0.026, ry=0.008, rz=0.054, lean=10.0)
    b["tail"] = [(-0.265, 0.350, 0.024, 0.024), (-0.360, 0.315, 0.050, 0.050), (-0.480, 0.265, 0.060, 0.060),
                 (-0.590, 0.225, 0.046, 0.046), (-0.660, 0.205, 0.012, 0.012)]
    b.update(coat=(0.80, 0.37, 0.11), back=(0.66, 0.27, 0.08), belly=(0.94, 0.91, 0.85), muzzle=(0.94, 0.91, 0.85))
    return b


FOX_BODY = _fox_body()


def _warg_body():
    """A warg is a wolf half as big again, heavier in the chest and the head, and near black."""
    b = _scaled(WOLF_BODY, WARG["size"])
    b["trunk"] = [(y, z, rx * 1.12, rz * 1.06) for y, z, rx, rz in b["trunk"]]
    b["neck"] = [(y, z, rx * 1.15, rz * 1.10) for y, z, rx, rz in b["neck"]]
    b["head"] = [(y, z, rx * 1.10, rz * 1.08) for y, z, rx, rz in b["head"]]
    for leg in ("front", "hind"):
        b[leg] = {n: (q * 1.15 if n.startswith("r_") or n == "paw" else q) for n, q in b[leg].items()}
    b.update(coat=(0.22, 0.21, 0.20), back=(0.12, 0.11, 0.11), belly=(0.34, 0.31, 0.28), muzzle=(0.28, 0.26, 0.24))
    return b


WARG_BODY = _warg_body()


def _dog_body():
    """Sammy, the camp's dog: a medium dog, a little smaller than a wolf, with a shorter muzzle, a rounder
    skull, ears that stand up, and a tail carried higher. Black, beige from the belly up to the mouth."""
    b = _scaled(WOLF_BODY, 0.80)
    b["trunk"] = [(y, z, rx * 1.05, rz * 1.02) for y, z, rx, rz in b["trunk"]]
    hy0 = b["head"][1][0]
    # the muzzle a fifth shorter, the skull a little higher
    b["head"] = [(hy0 + (y - hy0) * (0.80 if y > hy0 else 1.0), z + (0.01 if i < 2 else 0.0), rx * (1.10 if i < 2 else 1.22),
                  rz * (1.08 if i < 2 else 1.18)) for i, (y, z, rx, rz) in enumerate(b["head"])]
    e = b["ear"]                                    # pricked ears, big and broad at the base
    b["ear"] = dict(e, x=e["x"] * 1.15, z=e["z"] + 0.03, rx=e["rx"] * 2.0, ry=e["ry"] * 1.6, rz=e["rz"] * 1.5, lean=4.0)
    y0, z0 = b["tail"][0][0], b["tail"][0][1]
    b["tail"] = [(y0, z0, 0.030, 0.030), (y0 - 0.10, z0 + 0.02, 0.040, 0.040), (y0 - 0.19, z0 - 0.04, 0.036, 0.036),
                 (y0 - 0.25, z0 - 0.13, 0.014, 0.014)]
    b.update(coat=(0.07, 0.065, 0.06), back=(0.04, 0.04, 0.04), belly=(0.80, 0.66, 0.46), muzzle=(0.80, 0.66, 0.46))
    return b


DOG_BODY = _dog_body()
# the mountain lion: long and low, a small round head, short round ears, big paws and a long, thick tail
LION_BODY = dict(
    z=0.58,
    trunk=[(-0.58, 0.60, 0.05, 0.07), (-0.50, 0.60, 0.125, 0.150), (-0.30, 0.585, 0.135, 0.160),
           (-0.02, 0.565, 0.135, 0.160), (0.24, 0.575, 0.145, 0.175), (0.42, 0.60, 0.095, 0.135)],
    neck=[(0.36, 0.62, 0.115, 0.135), (0.50, 0.665, 0.100, 0.110), (0.60, 0.70, 0.092, 0.095)],
    head=[(0.56, 0.72, 0.100, 0.096), (0.65, 0.73, 0.108, 0.100), (0.74, 0.705, 0.068, 0.060),
          (0.785, 0.69, 0.048, 0.040), (0.805, 0.685, 0.030, 0.026)],
    ear=dict(x=0.068, y=0.625, z=0.820, rx=0.040, ry=0.014, rz=0.040, lean=22.0),
    tail=[(-0.56, 0.60, 0.045, 0.045), (-0.72, 0.49, 0.042, 0.042), (-0.84, 0.32, 0.040, 0.040),
          (-0.90, 0.17, 0.040, 0.040), (-0.88, 0.08, 0.042, 0.042)],
    front=dict(x=0.090, y=0.30, top=0.54, knee=0.27, r_top=0.064, r_knee=0.032, r_foot=0.028, paw=0.048),
    hind=dict(x=0.100, y=-0.42, y_knee=-0.52, top=0.58, knee=0.30, r_top=0.090, r_knee=0.030, r_foot=0.027, paw=0.045),
    coat=(0.62, 0.47, 0.30), back=(0.52, 0.38, 0.23), belly=(0.86, 0.80, 0.70), muzzle=(0.90, 0.86, 0.78),
)


def jaw_hinge(b):
    """Where the lower jaw turns: below and behind the eye, at the back of the mouth (the model of the beast
    has its skull this much fuller than the measures: see tools/models/animals.py)."""
    y, z, rx, rz = b["head"][1]
    return 0.0, y + rx * 1.15 * 0.15, z - rz * 1.1 * 0.45


def beast_joints(b):
    f, h, e = b["front"], b["hind"], b["ear"]
    return [
        ("body", None, (0.0, 0.0, b["z"])),
        ("neck", "body", (0.0, b["neck"][0][0], b["neck"][0][1])),
        ("head", "neck", (0.0, b["head"][0][0] + 0.02, b["head"][0][1])),
        ("ear_l", "head", (-e["x"], e["y"], e["z"] - e["rz"] * 0.6)),
        ("ear_r", "head", (e["x"], e["y"], e["z"] - e["rz"] * 0.6)),
        ("tail", "body", (0.0, b["tail"][0][0], b["tail"][0][1])),
        ("fl_u", "body", (-f["x"], f["y"], f["top"])),
        ("fl_l", "fl_u", (-f["x"], f["y"], f["knee"])),
        ("fr_u", "body", (f["x"], f["y"], f["top"])),
        ("fr_l", "fr_u", (f["x"], f["y"], f["knee"])),
        ("hl_u", "body", (-h["x"], h["y"], h["top"])),
        ("hl_l", "hl_u", (-h["x"], h["y_knee"], h["knee"])),
        ("hr_u", "body", (h["x"], h["y"], h["top"])),
        ("hr_l", "hr_u", (h["x"], h["y_knee"], h["knee"])),
        ("jaw", "head", jaw_hinge(b)),             # (last: the older joints keep their numbers)
    ]


def _rings(rings, color, j, segs=10, caps=(True, True)):
    m = tube([(0.0, y, z) for y, z, rx, rz in rings], [(rx, rz) for y, z, rx, rz in rings], segs=segs,
             cap_start=caps[0], cap_end=caps[1], color=color, frame_x=(1.0, 0.0, 0.0))
    return m.set_skin(j) if j is not None else m


def build_beast(b, skel):
    J = skel.index
    coat, back, belly, muzzle = b["coat"], b["back"], b["belly"], b["muzzle"]
    m = Mesh()
    # ---- trunk: pale below, dark along the back
    trunk = _rings(b["trunk"], _c(coat), J["body"], 14)
    zs = [r[1] - r[3] for r in b["trunk"]] + [r[1] + r[3] for r in b["trunk"]]
    _shade_by_height(trunk, min(zs) + 0.02, max(zs) - 0.04, belly, coat)
    top = trunk.nrm[:, 2] > 0.72
    trunk.col[top, :3] = back
    m.add_mesh(trunk)
    # ---- neck, between the body and the head
    neck = _rings(b["neck"], _c(coat), None, 10, (False, False))
    y = neck.pos[:, 1]
    y0, y1, y2 = b["neck"][0][0], b["neck"][1][0], b["neck"][2][0]
    low = y < y1
    neck.skin[:, 0] = np.where(low, J["neck"], J["head"])
    neck.skin[:, 1] = np.where(low, J["body"], J["neck"])
    neck.skin[:, 2] = np.where(low, np.clip((y - y0) / max(y1 - y0, 1e-3), 0.0, 1.0),
                               np.clip((y - y1) / max(y2 - y1, 1e-3), 0.0, 1.0) * 0.8)
    neck.col[neck.nrm[:, 2] > 0.72, :3] = back
    m.add_mesh(neck)
    # ---- head
    head = _rings(b["head"], _c(coat), None, 9)
    yh = head.pos[:, 1]
    snout = yh > b["head"][2][0] - 0.01
    head.col[snout, :3] = muzzle
    tip = b["head"][-1]
    head.add_mesh(ellipsoid(tip[2] * 1.05, tip[2] * 0.9, tip[3] * 1.0, 7, 5, (0.07, 0.06, 0.06, 1.0),
                            (0.0, tip[0] + tip[2] * 0.4, tip[1] + tip[3] * 0.25)))
    eye = b["head"][1]
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(eye[2] * 0.17, eye[2] * 0.2, eye[2] * 0.17, 6, 4, (0.05, 0.04, 0.03, 1.0),
                                (s * eye[2] * 0.78, eye[0] + eye[2] * 0.55, eye[1] + eye[3] * 0.36)))
    head.set_skin(J["head"])
    m.add_mesh(head)
    e = b["ear"]
    for s, j in ((-1.0, J["ear_l"]), (1.0, J["ear_r"])):
        ear = ellipsoid(e["rx"], e["ry"], e["rz"], 7, 5, _c(coat, 0.9), (0.0, 0.0, e["rz"] * 0.7))
        ear.col[ear.nrm[:, 1] > 0.3, :3] = muzzle
        ear.transform(mat_chain(mat_translate(s * e["x"], e["y"], e["z"] - e["rz"] * 0.7), mat_rot_y(s * e["lean"]),
                                mat_rot_x(-10.0)))
        ear.set_skin(j)
        m.add_mesh(ear)
    # ---- tail
    m.add_mesh(_rings(b["tail"], _c(coat, 0.92), J["tail"], 7))
    # ---- legs
    for prefix, x, d in (("fl", -1.0, b["front"]), ("fr", 1.0, b["front"]), ("hl", -1.0, b["hind"]), ("hr", 1.0, b["hind"])):
        ju, jl = J[prefix + "_u"], J[prefix + "_l"]
        hind = prefix[0] == "h"
        px = x * d["x"]
        yu = d["y"]
        yk = d.get("y_knee", yu)
        zu, zk = d["top"], d["knee"]
        foot_y = yk + (0.05 if hind else 0.0)
        rt, rk, rf = d["r_top"], d["r_knee"], d["r_foot"]
        upper = tube([(px * 0.85, yu, zu + rt * 0.9), (px, yu, zu - rt * 0.3), (px, (yu + yk) * 0.5, (zu + zk) * 0.5),
                      (px, yk, zk + 0.02)],
                     [(rt * 0.85, rt * 1.2), (rt, rt * 1.3), (rt * 0.7, rt * 0.85), (rk, rk * 1.1)], segs=8,
                     cap_start=True, color=_c(coat), frame_x=(1.0, 0.0, 0.0))
        z = upper.pos[:, 2]
        t = np.clip((z - (zu - 0.02)) / max(rt * 1.4, 0.05), 0.0, 1.0)
        upper.skin[:, 0] = J["body"]
        upper.skin[:, 1] = ju
        upper.skin[:, 2] = t * 0.75
        band = max(rk * 2.2, 0.08)
        low_part = z < zk + band
        tk = np.clip((z - (zk - band * 0.3)) / (band * 1.3), 0.0, 1.0)
        upper.skin[low_part, 0] = ju
        upper.skin[low_part, 1] = jl
        upper.skin[low_part, 2] = tk[low_part]
        m.add_mesh(upper)
        paw = d["paw"]
        lower = tube([(px, yk, zk + 0.02), (px, (yk + foot_y) * 0.5, zk * 0.5), (px, foot_y, paw * 0.9),
                      (px, foot_y + paw * 0.35, paw * 0.55), (px, foot_y + paw * 0.9, 0.0)],
                     [(rk, rk * 1.1), (rf, rf * 1.05), (rf * 1.05, rf * 1.1), (paw, paw * 0.75), (paw * 0.8, paw * 0.4)],
                     segs=7, cap_end=True, color=_c(coat, 0.9), frame_x=(1.0, 0.0, 0.0))
        zz = lower.pos[:, 2]
        lower.skin[:, 0] = ju
        lower.skin[:, 1] = jl
        lower.skin[:, 2] = np.clip((zz - (zk - band * 0.3)) / (band * 1.3), 0.0, 1.0)
        m.add_mesh(lower)
    return m


def build_fox():
    """The fox: red, with dark legs and a white tip to its brush."""
    m = build_beast(FOX_BODY, FOX_SKEL)
    y, z = m.pos[:, 1], m.pos[:, 2]
    knee = FOX_BODY["front"]["knee"]
    m.col[(z < knee * 1.12) & (y > FOX_BODY["tail"][0][0]), :3] = (0.14, 0.10, 0.08)       # the legs below the knee
    m.col[y < FOX_BODY["tail"][-2][0] - 0.004, :3] = (0.95, 0.93, 0.88)                    # the tip of the brush
    return m


WOLF_SKEL = Skeleton(beast_joints(WOLF_BODY))
BEAR_SKEL = Skeleton(beast_joints(BEAR_BODY))
FOX_SKEL = Skeleton(beast_joints(FOX_BODY))
WARG_SKEL = Skeleton(beast_joints(WARG_BODY))
LION_SKEL = Skeleton(beast_joints(LION_BODY))
DOG_SKEL = Skeleton(beast_joints(DOG_BODY))
animals.MODELS["wolf"] = lambda: build_beast(WOLF_BODY, WOLF_SKEL)
animals.MODELS["bear"] = lambda: build_beast(BEAR_BODY, BEAR_SKEL)
animals.MODELS["fox"] = build_fox
animals.MODELS["warg"] = lambda: build_beast(WARG_BODY, WARG_SKEL)
animals.MODELS["lion"] = lambda: build_beast(LION_BODY, LION_SKEL)


# ====================================================================== the body in motion
JAW_OPEN = 40.0                 # degrees the lower jaw drops, wide open
SIT_TIP = 30.0                  # sitting: degrees the body tips up,
SIT_HIND = (44.0, 30.0)         # the hind legs' upper and lower joints,
SIT_SHIFT = (0.02, 0.12)        # and how far it goes back and down (for a body 0.6 m high)


class Beast(Animal):
    """Walks, trots, runs, lowers its head, lies down, rears up and falls: wolves and bears."""
    body = WOLF_BODY
    walk_ref = 1.4              # the speed at which the walk is in full swing
    run_from, run_full = 3.2, 6.5
    swing_walk, swing_run = 22.0, 44.0
    bound = (2.0, 0.19)         # a bound at a run: so many leg lengths, and so much more for every m/s
    corpse_time = 600.0

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.J = self.skeleton.index
        self.head_low = 0.0         # 0 head up .. 1 muzzle at the ground (drinking, sniffing)
        self._low = 0.0
        self.lie = 0.0              # 0 standing .. 1 lying down
        self._lie = 0.0
        self.rear = 0.0             # 0 on four legs .. 1 reared up
        self._rear = 0.0
        self.sit = 0.0              # 0 standing .. 1 sitting on its haunches (the dog)
        self._sit = 0.0
        self.wag = 0.0              # 0 .. 1: how hard it wags its tail (the dog)
        self.gape = 0.0             # 0 .. 1: how far it opens its mouth (besides a bite: see animate)
        self._gape = 0.0
        self.strike = 0.0           # 0 .. 1 through a blow of the paw
        self.alert = 0.0
        self.death_side = 1.0
        self._turn_rate = 0.0       # degrees a second it turns (smoothed): it leans and looks into a turn
        self._last_yaw = yaw
        self._tail = 0.0            # the tail's sway, lagging behind the body
        self.animate(0.0)

    def animate(self, dt):
        self.anim_time += dt
        t = self.anim_time
        J = self.J
        pose = self.pose
        b = self.body
        sp = self.speed
        run = clamp((sp - self.run_from) / (self.run_full - self.run_from), 0.0, 1.0)
        # how fast it turns: it looks into a turn and leans into it, and turning on the spot it steps round
        # (its legs do not stand still while the body turns on them, as on a turntable)
        last = getattr(self, "_last_yaw", self.yaw)
        if dt > 0.0:
            rate = angle_diff(self.yaw, last) / dt
            self._turn_rate = damp(getattr(self, "_turn_rate", 0.0), clamp(rate, -500.0, 500.0), 7.0, dt)
        self._last_yaw = self.yaw
        spin = getattr(self, "_turn_rate", 0.0)
        turn = spin * clamp(sp / 1.0, 0.0, 1.0)             # (the lean: only on the move)
        pivot = clamp(abs(spin) / 90.0, 0.0, 1.0) * (1.0 - clamp(self.lie + self.sit, 0.0, 1.0)) * float(self.alive)
        sp_g = max(sp, 0.9 * pivot)                         # the pace its legs keep
        walk = clamp(sp_g / self.walk_ref, 0.0, 1.0) * (1.0 - run)
        trot = clamp((sp - self.walk_ref) / max(self.run_from - self.walk_ref, 0.1), 0.0, 1.0) * (1.0 - run)
        # the pace follows from the stride: walking, the legs swing so far and a foot is on the ground
        # half the time; at a run a bound is so long
        leg = (b["front"]["top"] + b["hind"]["top"]) * 0.5
        long_w, swing, duty = four_legs(sp_g, leg, self.swing_walk, self.walk_ref)
        long = long_w * (1.0 - run) + (self.bound[0] * leg + self.bound[1] * sp) * run
        # (going backwards, its face to the ranger: the legs step backwards)
        backward = sp > 0.05 and abs(angle_diff(self.move_h, self.yaw)) > 100.0
        self.phase += (-1.0 if backward else 1.0) * dt * math.tau * sp_g / long
        ph = self.phase
        if dt > 0.0:
            self._low = damp(self._low, self.head_low, 3.0, dt)
            self._lie = damp(self._lie, self.lie, 2.2, dt)
            self._rear = damp(self._rear, self.rear, 7.0, dt)
            self._sit = damp(self._sit, self.sit, 3.0, dt)
        else:
            self._low, self._lie, self._rear, self._sit = self.head_low, self.lie, self.rear, self.sit
        low = ease_in_out(self._low)
        lie = ease_in_out(self._lie)
        rear = ease_in_out(self._rear)
        c = math.cos(ph)
        aw = swing * (1.0 - run) * clamp(sp_g / 0.12, 0.0, 1.0) * (1.0 - 0.45 * pivot * (1.0 - clamp(sp, 0.0, 1.0)))
        ar = self.swing_run * run
        # walking: the legs of a diagonal go together; a foot on the ground moves back evenly
        da, ka = stride(ph, duty)
        db, kb = stride(ph + math.pi, duty)
        sa = (1.0 - 2.0 * ka) if da else -math.cos(math.pi * ka)
        sb = (1.0 - 2.0 * kb) if db else -math.cos(math.pi * kb)
        la = 0.0 if da else math.sin(math.pi * ka)
        lb = 0.0 if db else math.sin(math.pi * kb)
        if run > 0.01:
            f = math.sin(ph)
            h = math.sin(ph + 2.2)
            fl = fr = ar * f
            hl = hr = ar * h
            fl2 = fr2 = 50.0 * run * max(0.0, math.cos(ph))
            hl2 = hr2 = 46.0 * run * max(0.0, math.cos(ph + 2.2))
            fl += aw * sa
            fr += aw * sb
        else:
            fl, fr, hl, hr = aw * sa, aw * sb, aw * sb, aw * sa
            # (the legs fold more in the swing the faster it goes: a trot lifts its paws high; on the
            # ground a leg gives a little as the weight comes on it)
            fold = 1.0 + 0.9 * trot
            ga = 0.0 if not da else math.sin(math.pi * ka)
            gb = 0.0 if not db else math.sin(math.pi * kb)
            fl2 = (36.0 * fold * la + 6.0 * ga) * walk
            fr2 = (36.0 * fold * lb + 6.0 * gb) * walk
            hl2 = (34.0 * fold * lb + 7.0 * gb) * walk
            hr2 = (34.0 * fold * la + 7.0 * ga) * walk
        # lying: the legs fold under the body; reared up: the fore legs come off the ground
        blow = math.sin(clamp(self.strike, 0.0, 1.0) * math.pi)
        fl = lerp(fl, 62.0, lie) + rear * (48.0 + 34.0 * blow)
        fr = lerp(fr, 62.0, lie) + rear * (64.0 - 86.0 * ease_in_out(clamp(self.strike * 1.6, 0.0, 1.0)))
        hl = lerp(hl, -58.0, lie) - rear * 40.0             # the hind legs stay under the body
        hr = lerp(hr, -58.0, lie) - rear * 40.0
        fl2 = lerp(fl2, 118.0, lie) + rear * 30.0
        fr2 = lerp(fr2, 118.0, lie) + rear * 18.0
        hl2 = lerp(hl2, 112.0, lie)
        hr2 = lerp(hr2, 112.0, lie)
        sit = ease_in_out(self._sit) * (1.0 - lie)
        if sit > 0.0:
            # sitting: the body tips up about its middle, the fore legs stay straight under the chest, the hind
            # legs fold forward along the ground
            fl = lerp(fl, -SIT_TIP, sit)
            fr = lerp(fr, -SIT_TIP, sit)
            fl2 = lerp(fl2, 0.0, sit)
            fr2 = lerp(fr2, 0.0, sit)
            hl = lerp(hl, SIT_HIND[0], sit)
            hr = lerp(hr, SIT_HIND[0], sit)
            hl2 = lerp(hl2, SIT_HIND[1], sit)
            hr2 = lerp(hr2, SIT_HIND[1], sit)
        _set(pose, J["fl_u"], 0, fl, 0)
        _set(pose, J["fr_u"], 0, fr, 0)
        _set(pose, J["fl_l"], 0, -fl2, 0)
        _set(pose, J["fr_l"], 0, -fr2, 0)
        _set(pose, J["hl_u"], 0, hl, 0)
        _set(pose, J["hr_u"], 0, hr, 0)
        _set(pose, J["hl_l"], 0, hl2, 0)
        _set(pose, J["hr_l"], 0, hr2, 0)
        size = b["z"] / 0.6
        bounce = (0.07 * run * abs(math.sin(ph + 0.6)) + 0.010 * walk * math.cos(2.0 * ph)) * size
        belly = b["z"] - max(r[3] for r in b["trunk"])          # how far the belly is above the ground
        body_p = 4.5 * run * math.sin(ph + 1.1) + 40.0 * rear - 4.0 * low + SIT_TIP * sit
        lunge = 0.12 * math.sin(clamp(self.strike, 0.0, 1.0) * math.pi * 0.5) * size if getattr(self, "state", "") == "bite" else 0.0
        self.root_shift.set(0.0, -0.14 * rear * size - SIT_SHIFT[0] * sit * size + lunge,
                            bounce - (belly - 0.03) * lie + 0.265 * rear * size - SIT_SHIFT[1] * sit * size)
        breath = math.sin(t * 1.3) * 0.6
        state = getattr(self, "state", "")
        moving = clamp(walk + trot, 0.0, 1.0)
        # (the shoulders and hips rock: the body sways side to side with the stride, rolls with the legs on
        # the ground and dips twice a stride; it leans into a turn)
        body_p += (1.6 * walk + 1.4 * trot) * math.sin(2.0 * ph + 0.4)
        sway = (3.5 * walk + 2.0 * trot) * math.sin(ph)
        roll = (2.5 * walk + 2.0 * trot) * c - clamp(turn * 0.05, -9.0, 9.0) * (1.0 - lie)
        _set(pose, J["body"], sway * (1.0 - lie), body_p + breath * lie, roll)
        a = self.alert
        # a bite: the neck stretches out, the head comes up to open the jaws at him
        bite = clamp(self.strike, 0.0, 1.0) if state == "bite" else 0.0
        neck_p = -58.0 * low + 8.0 * a * (1.0 - low) - 10.0 * run - 26.0 * rear + 2.5 * math.sin(t * 0.8) * (1.0 - run)
        neck_p += (3.5 * walk + 4.5 * trot) * math.cos(2.0 * ph + 0.9) + 3.0 * run * math.sin(ph + 2.4) - 16.0 * bite
        look = clamp(spin * 0.18, -30.0, 30.0) * (1.0 - lie)     # (its head goes ahead of it into a turn)
        _set(pose, J["neck"], look * 0.55, neck_p - 14.0 * lie - 12.0 * sit, -sway * 0.6 - look * 0.15)
        _set(pose, J["head"], 10.0 * math.sin(t * 0.5) * (1.0 - a) * (1.0 - run) + look * 0.45,
             -26.0 * low - body_p * 0.4 - 10.0 * lie + 18.0 * bite, -roll * 0.5)
        # the mouth: open in a bite and a blow, bared in a snarl, and as the mind asks (panting, barking).
        # A bite opens wide as it springs and snaps shut on him (bitten), not half way through the spring
        if state == "bite":
            snap = 0.12 if getattr(self, "bitten", False) else ease_in_out(clamp(bite * 1.25, 0.0, 1.0))
            bite_gape, rate = snap, 38.0
        else:
            bite_gape, rate = blow, 14.0
        gape = max(self.gape, bite_gape, 0.45 + 0.08 * math.sin(t * 11.0) if state == "warn" else 0.0)
        if dt > 0.0:
            self._gape = damp(self._gape, gape, rate, dt)
        else:
            self._gape = gape
        _set(pose, J["jaw"], 0.0, -JAW_OPEN * self._gape, 0.0)
        twitch = max(0.0, math.sin(t * 2.1 + self.seed % 5) - 0.92) * 160.0
        fight = 1.0 if state in getattr(self, "FIGHT", ()) else 0.0     # (in a fight the ears lie back)
        ear_p = -14.0 * a * (1.0 - fight) + 38.0 * fight + 6.0 * run
        _set(pose, J["ear_l"], 0.0, ear_p + twitch, 10.0 * (1.0 - a) + 12.0 * fight)
        _set(pose, J["ear_r"], 0.0, ear_p + twitch * 0.5, -10.0 * (1.0 - a) - 12.0 * fight)
        wag = self.wag
        swing_t = (14.0 * walk + 10.0 * trot) * math.sin(ph - 0.8) - clamp(spin * 0.10, -25.0, 25.0)
        if dt > 0.0:
            self._tail = damp(getattr(self, "_tail", 0.0), swing_t, 10.0, dt)
        else:
            self._tail = swing_t
        _set(pose, J["tail"], self._tail + 34.0 * wag * math.sin(t * 15.0) + 4.0 * math.sin(t * 0.9) * (1.0 - moving),
             28.0 * run + 10.0 * a - 12.0 * lie + 18.0 * wag - SIT_TIP * sit * 0.8 + 5.0 * run * math.sin(ph + 1.5)
             - 14.0 * fight, 0.0)
        if not self.alive:
            k = ease_in_out(self.death_anim)
            side = self.death_side
            half = max(r[2] for r in b["trunk"])
            _set(pose, J["body"], 0.0, 0.0, 86.0 * k * side)
            self.root_shift.set(0.0, 0.0, -(b["z"] - half * 0.92) * k)
            _set(pose, J["neck"], 0.0, lerp(neck_p, -22.0, k), 0.0)
            _set(pose, J["head"], 0.0, lerp(0.0, 16.0, k), 0.0)
            for j, ang in (("fl_u", 26.0), ("fr_u", 10.0), ("hl_u", -16.0), ("hr_u", -28.0)):
                v = pose[J[j]]
                v.set(0.0, lerp(v[1], ang, k), 0.0)
            for j, ang in (("fl_l", -28.0), ("fr_l", -12.0), ("hl_l", 24.0), ("hr_l", 38.0)):
                v = pose[J[j]]
                v.set(0.0, lerp(v[1], ang, k), 0.0)
        self.apply_pose()

    def from_save(self, d):
        super().from_save(d)
        self.lie = self.rear = self.head_low = 0.0
        self.animate(0.0)


# ====================================================================== the fox
class Fox(FileBody, Beast):
    """A red fox: small, quick and shy. By day it lies curled up near its den a good deal; from dusk
    to dawn it is about, trotting from place to place with its nose on the ground. It sees the ranger
    sooner than a rabbit does, watches him for a moment, and is gone."""
    kind = "fox"
    name = "Fox"
    model = "fox"
    file_spec = FOX_MODEL               # drawn from models/fox.glb when it is there (filebody.py)
    skeleton = FOX_SKEL
    body = FOX_BODY
    radius = 0.17
    height = 0.52
    max_health = ANIMALS["fox"]["health"]
    walk_speed = FOX["walk"]
    flee_speed = FOX["run"]
    turn_rate = 320.0
    sense_base = FOX["sense"]
    sense_speed = FOX["sense_speed"]
    roam = FOX["roam"]
    reach = 2.2
    respawn_time = 300.0
    corpse_time = 420.0
    walk_ref = 1.0
    run_from, run_full = 2.9, 6.0
    swing_walk, swing_run = 24.0, 46.0

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.loot = list(ANIMALS["fox"]["loot"])
        self.use_file_body()

    def loot_verb(self):
        return "Skin the fox"

    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        z = self.z
        if not self.alive:
            return [("body", (self.x - fx * 0.2, self.y - fy * 0.2, z + 0.10), (self.x + fx * 0.2, self.y + fy * 0.2, z + 0.10), 0.12)]
        low = 0.20 * self._lie
        return [("body", (self.x - fx * 0.21, self.y - fy * 0.21, z + 0.33 - low), (self.x + fx * 0.17, self.y + fy * 0.17, z + 0.33 - low), 0.115),
                ("head", (self.x + fx * 0.35, self.y + fy * 0.35, z + 0.45 - low), None, 0.075)]

    def hit_factor(self, pos, direction, zone, kind):
        return (1.6, "head") if zone == "head" else (1.0, None)

    def think(self, dt):
        st = self.state
        d = self.threat_dist
        notice = self.notice_radius()
        px, py, _ = self.game.player.feet()
        self.timer -= dt
        if st == "flee":
            self.lie = self.head_low = 0.0
            self.alert = 1.0
            sp = self.flee_speed * (1.0 if self.timer > 1.0 else 0.6) * (0.6 + 0.4 * self.health / self.max_health)
            if d < 30.0:
                self.heading = turn_towards(self.heading, heading_to(self.x - px, self.y - py), 90.0 * dt)
            self.go(dt, sp)
            if self.timer <= 0.0 and d > notice * 2.2:
                self.state = "watch"
                self.timer = self.rng.uniform(2.0, 4.0)
            elif self.timer <= -6.0:
                self.timer = 2.0
            return
        if d < notice:
            self.flee_from(px, py)
            return
        if d < notice * 1.7 and st != "watch":
            self.state = st = "watch"
            self.timer = self.rng.uniform(1.5, 3.5)
        if st == "watch":
            self.lie = self.head_low = 0.0
            self.alert = 1.0
            self.face(px, py, dt, 140.0)
            self.settle(dt)
            if self.timer <= 0.0:
                self.state = "idle" if d > notice * 1.7 else "watch"
                self.timer = self.rng.uniform(2.0, 6.0) if self.state == "idle" else 1.5
            return
        self.alert = 0.0
        by_night = self.game.world.sky.daylight < 0.5
        if st == "walk":
            self.lie = self.head_low = 0.0
            tx, ty = self.target
            self.heading = heading_to(tx - self.x, ty - self.y)
            self.go(dt, FOX["trot"] if by_night else self.walk_speed)
            if math.hypot(tx - self.x, ty - self.y) < 0.9 or self.timer <= 0.0:
                self.state = "sniff"
                self.timer = self.rng.uniform(1.5, 4.5)
        elif st == "sniff":
            self.head_low = 1.0                         # its nose on the ground
            self.settle(dt)
            if self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(0.5, 3.0)
        elif st == "rest":
            self.lie = 1.0
            self.settle(dt)
            if self.timer <= 0.0:
                self.state = "idle"
                self.timer = 1.0
        else:
            self.lie = self.head_low = 0.0
            self.settle(dt)
            if self.timer <= 0.0:
                home = math.hypot(self.x - self.home[0], self.y - self.home[1])
                if not by_night and home < 8.0 and self.rng.random() < 0.6:
                    self.state = "rest"
                    self.timer = self.rng.uniform(*FOX["rest"])
                else:
                    # by day it stays near the den, by night it goes the round of its ground
                    far = self.roam if by_night else 7.0
                    self.target = self.home
                    for _ in range(8):
                        a = self.rng.uniform(0.0, math.tau)
                        r = self.rng.uniform(3.0, far)
                        x, y = self.home[0] + math.cos(a) * r, self.home[1] + math.sin(a) * r
                        if not self.blocked(x, y):
                            self.target = (x, y)
                            break
                    self.state = "walk"
                    self.timer = 30.0

    def respawn(self):
        super().respawn()
        self.lie = self.head_low = 0.0


# ====================================================================== the wolf
class Wolf(FileBody, Beast):
    kind = "wolf"
    name = "Wolf"
    model = "wolf"
    file_spec = WOLF_MODEL              # drawn from models/wolf.glb when it is there (filebody.py)
    skeleton = WOLF_SKEL
    body = WOLF_BODY
    radius = 0.30
    height = 0.90
    max_health = ANIMALS["wolf"]["health"]
    walk_speed = WOLF["walk"]
    flee_speed = WOLF["run"]
    turn_rate = 170.0
    respawn_time = 480.0
    reach = 2.4
    shy = False                                 # a wounded wolf fights on, until it has had enough
    wary = ("flee", "watch", "warn", "chase", "bite", "back", "circle")     # it has noticed the ranger: no blow out of nowhere
    FIGHT = ("chase", "bite", "back", "circle")             # the states of a wolf that is at him
    # places the wolves give a wide berth: the camp, the tower, the herb woman's shore
    SHUN = (cfg.CAMP_POS, cfg.TOWER_POS, (21.0, -27.0), cfg.WITCH_POS)
    pack = "valley"                             # which pack it belongs to (see beyond.py)
    S = WOLF                                    # its numbers (the warg and the mountain lion have their own)
    voice = 1.0                                 # the pitch of its growl, snarl and howl
    snarl = "wolf_snarl"                        # the sound it springs with
    TXT = dict(growl="A wolf growls at you. Back away, slowly.", come="The wolves come for you!",
               fire="The wolves shy back from the fire.", here="The wolves will not follow you here.",
               off="The wolves break off.", let="The wolves let you go.")

    def __init__(self, game, cid, x, y, yaw=0.0, leader=None):
        self.pouncing = False               # (the mountain lion's first leap: see the bite)
        self.leader = leader
        super().__init__(game, cid, x, y, yaw)
        self.loot = list(ANIMALS["wolf"]["loot"])
        self.state = "prowl"
        self.goal = None                    # the place the next three numbers belong to
        self.nearest = 0.0                  # how near it has come to that place
        self.stall = 0.0                    # seconds without coming nearer
        self.target = None
        self.timer = self.rng.uniform(2.0, 8.0)
        self.howl_t = self.rng.uniform(40.0, 120.0)
        self.warn_t = self.growl_t = self.chase_t = self.bite_t = self.stun = 0.0
        self.back_t = self.circle_t = self.round_t = 0.0
        self.bitten = False
        self.side = 1.0 if leader is None else -1.0
        self.use_file_body()

    def loot_verb(self):
        return "Skin the wolf"

    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        z = self.z
        k = self.body["z"] / 0.60                   # (a warg is a wolf, only bigger)
        if not self.alive:
            return [("body", (self.x - fx * 0.35 * k, self.y - fy * 0.35 * k, z + 0.16 * k),
                     (self.x + fx * 0.35 * k, self.y + fy * 0.35 * k, z + 0.16 * k), 0.20 * k)]
        return [("body", (self.x - fx * 0.38 * k, self.y - fy * 0.38 * k, z + 0.60 * k),
                 (self.x + fx * 0.30 * k, self.y + fy * 0.30 * k, z + 0.60 * k), 0.19 * k),
                ("head", (self.x + fx * 0.62 * k, self.y + fy * 0.62 * k, z + 0.80 * k), None, 0.12 * k)]

    def hit_factor(self, pos, direction, zone, kind):
        return (1.6, "head") if zone == "head" else (1.0, None)

    # ------------------------------------------------------------------ where a wolf will not go
    def shunned(self, x, y, margin=0.0):
        r = self.S["shun"] + margin
        for sx, sy in self.SHUN:
            if (x - sx) ** 2 + (y - sy) ** 2 < r * r:
                return True
        return False

    def _pick(self):
        """A place to prowl to: far enough to be a walk, not in the water, not near people."""
        if self.leader is not None and self.leader.alive and self.leader.target is not None:
            lx, ly = self.leader.target                 # the second wolf keeps to the first
            for _ in range(6):
                a = self.rng.uniform(0.0, math.tau)
                x, y = lx + math.cos(a) * 7.0, ly + math.sin(a) * 7.0
                if not self.blocked(x, y) and not self.shunned(x, y):
                    return x, y
        for _ in range(40):
            a = self.rng.uniform(0.0, math.tau)
            d = 112.0 * math.sqrt(self.rng.random())
            x, y = math.cos(a) * d, math.sin(a) * d
            far = math.hypot(x - self.x, y - self.y)
            if (30.0 < far < 110.0 and not self.blocked(x, y) and not self.shunned(x, y)
                    and self.clear_way(x, y)):
                return x, y
        return self.home

    def clear_way(self, x, y):
        """Is the straight way from here to (x, y) open land: no place of people on it, no water?
        (A wolf steers round a tree, but it finds no way round the camp: where the berths of two
        places meet there is none.)"""
        dx, dy = x - self.x, y - self.y
        far = math.hypot(dx, dy)
        n = max(1, int(far / 4.0))
        for i in range(1, n + 1):
            t = i / n
            px, py = self.x + dx * t, self.y + dy * t
            # (near where it stands the wolf may be as close to people as it is)
            if self.shunned(px, py, 6.0 if far * t > 12.0 else 0.0) or self.blocked(px, py):
                return False
        return True

    def around(self, heading, speed):
        """A trunk or a rock in the way: the nearest heading to either side that goes past it."""
        phys = self.game.world.physics
        look = self.radius + 0.45 + speed * 0.12
        for off in (0.0, 30.0, -30.0, 60.0, -60.0, 95.0, -95.0, 135.0, -135.0):
            h = wrap_angle(heading + off * self.side)
            fx, fy = heading_vec(h)
            free = True
            for k in (0.45, 1.0):
                x, y = self.x + fx * look * k, self.y + fy * look * k
                for c in phys.nearby(x, y, self.radius + 0.7):
                    if c.top > self.z + 0.3 and (c.x - x) ** 2 + (c.y - y) ** 2 < (c.r + self.radius + 0.05) ** 2:
                        free = False
                        break
                if not free:
                    break
            if free:
                return h
        return heading

    def steer_clear(self, speed):
        """Like every animal, but people's places count as walls too; and it goes round trees and rocks."""
        super().steer_clear(speed)
        self.heading = self.around(self.heading, speed)
        look = 6.0 + speed
        if self.state in self.FIGHT:
            # going for him: it looks no further than to where he stands. (Beyond him the look fell into the
            # people's places when he stood a little outside them, and it turned away just before the bite;
            # where he stands is not shunned, or it would not have come for him.)
            look = min(look, max(1.0, self.threat_dist - 1.0))
        fx, fy = heading_vec(self.heading)
        if not self.shunned(self.x + fx * look, self.y + fy * look):
            return
        for off in (40.0, -40.0, 80.0, -80.0, 130.0, -130.0, 180.0):
            h = wrap_angle(self.heading + off)
            fx, fy = heading_vec(h)
            if (not self.shunned(self.x + fx * look, self.y + fy * look)
                    and not self.blocked(self.x + fx * 3.0, self.y + fy * 3.0)):
                self.heading = h
                return

    # ------------------------------------------------------------------ mind
    def hunting(self):
        return self.state in self.FIGHT

    def startle(self, x, y):
        pass                        # a deer that bolts near by does not send a wolf running

    def _afraid(self):
        """Wolves attack nobody who has fire by him, or who stands among people."""
        game = self.game
        p = game.player
        if p.flare_lit:
            return True
        if self.shunned(p.x, p.y):
            return True
        r2 = self.S["fire_fear"] ** 2
        return any(f.lit and (f.pos[0] - p.x) ** 2 + (f.pos[1] - p.y) ** 2 < r2 for f in game.world.fires)

    def _others(self):
        return [c for c in self.game.creatures.all if c.kind == self.kind and c is not self and c.alive and c.pack == self.pack]

    def _warn(self):
        game = self.game
        first = not any(c.state == "warn" or c.state in self.FIGHT for c in self._others())
        self.state = "warn"
        self.warn_t = 0.0
        self.growl_t = 0.0
        if first:
            game.message(self.TXT["growl"])

    def _attack(self):
        game = self.game
        first = not any(c.state in self.FIGHT for c in self._others())
        self.state = "chase"
        self.chase_t = 0.0
        self.stun = 0.0
        self.side = self.rng.choice((-1.0, 1.0))
        if first:
            game.flags["wolves_fought"] = True
            game.sound.play(self.snarl, 0.95, (self.x, self.y, self.z + 0.6), self.voice)
            game.hud.spotted()
            game.message(self.TXT["come"])

    def _break_off(self, why=None):
        p = self.game.player
        if why and not any(c.state in self.FIGHT for c in self._others()):
            self.game.message(why)
        self.flee_from(p.x, p.y)
        self.timer = self.rng.uniform(5.0, 8.0)
        self.strike = self.rear = 0.0
        self.pouncing = False

    def on_hurt(self, amount, attacker, origin, kind):
        game = self.game
        game.creatures.alarm_animals(self.x, self.y, 26.0, self.x, self.y, self)
        if not self.alive:
            return
        p = game.player
        if self.health < self.S["flee_health"] * self.max_health:
            self._break_off()
            self.timer = 9.0
            return
        if attacker is p and not self._afraid() and self.threat_dist < 60.0:
            if self.state not in self.FIGHT:
                self._attack()
            for c in self._others():                    # the pack stands by its own
                if c.state not in self.FIGHT and c.state != "flee" and c.threat_dist < 70.0:
                    c._attack()
        elif self.state not in self.FIGHT:
            ox, oy = (origin[0], origin[1]) if origin is not None else (p.x, p.y)
            self.flee_from(ox, oy, 1.5)

    def think(self, dt):
        game = self.game
        p = game.player
        px, py, pz = p.feet()
        if self.state in self.FIGHT:
            # (in a fight: how far he is now, not a fifth of a second ago)
            self.threat_dist = math.hypot(px - self.x, py - self.y) if p.alive else 999.0
        d = self.threat_dist
        k = SNEAK["animals"] + 0.15 if p.ducked else 1.0
        keep = self.S["keep_away"] * k
        st = self.state
        self.timer -= dt
        self.head_low = 0.0
        self.alert = damp(self.alert, 1.0 if (st in ("watch", "warn", "flee") or st in self.FIGHT) else 0.0, 4.0, dt)
        if st != "bite":
            self.strike = 0.0
        if st == "flee":
            if d < 34.0:
                self.heading = turn_towards(self.heading, heading_to(self.x - px, self.y - py), 90.0 * dt)
            self.go(dt, self.flee_speed * (0.65 + 0.35 * self.health / self.max_health))
            if self.timer <= 0.0 and d > keep + 8.0:
                self.state = "watch"
                self.timer = self.rng.uniform(3.0, 6.0)
            return
        # ---- the fight: in, a bite, back out of his reach, round him, and in again
        if st in self.FIGHT:
            self.chase_t += dt
            if st != "bite":
                if not p.alive:
                    self.state = "watch"
                    self.timer = 4.0
                    return
                if self.health < self.S["flee_health"] * self.max_health:
                    self._break_off()
                    return
                if self._afraid():
                    self._break_off(self.TXT["fire"] if (p.flare_lit or not self.shunned(p.x, p.y)) else self.TXT["here"])
                    return
                if self.chase_t > self.S["chase_seconds"] or d > self.S["lose"] or p.swimming:
                    self._break_off(self.TXT["off"])
                    return
        if st == "bite":
            self.bite_t += dt
            t = self.bite_t
            S = self.S
            # (the mountain lion's first leap from hiding is longer, faster and harder than a bite)
            pounce = self.pouncing
            wind, rec = (S["pounce_windup"], S["pounce_recover"]) if pounce else (S["windup"], S["recover"])
            self.strike = clamp(t / wind, 0.0, 1.0) if t < wind else clamp(1.0 - (t - wind) / 0.3, 0.0, 1.0)
            if t < wind:
                # the leap: straight at him, its face to him, and not into him
                self.heading = heading_to(px - self.x, py - self.y)
                self.face(px, py, dt, 600.0)
                if pounce:
                    self.rear = 0.45 * math.sin(math.pi * t / wind)       # (in the air: the fore legs up)
                if d > 1.15:
                    self.walk(dt, self.heading, S["pounce_speed"] if pounce else 3.0)
                else:
                    self.settle(dt)
            else:
                self.rear = 0.0
                self.settle(dt)
                if not self.bitten:
                    self.bitten = True
                    ang = abs(angle_diff(heading_to(px - self.x, py - self.y), self.yaw))
                    game.sound.play("swing_light", 0.8, (self.x, self.y, self.z + 0.6), 1.3)
                    if p.alive and d < S["reach"] + 0.35 and ang < 70.0 and abs(pz - self.z) < 1.5:
                        if p.take_hit(S["pounce_damage"] if pounce else S["damage"], self, foe=self.kind) == "parried":
                            self.stun = 1.0
            if t >= wind + rec:
                self.pouncing = False
                self.state = "back"
                self.back_t = 0.0
            return
        if st == "back":
            # out of his reach again: a few quick steps back, its face to him (a wolf whose bite was
            # parried staggers first); then round him (see circle: it goes out to the ring as it goes)
            if self.stun > 0.0:
                self.stun -= dt
                self.settle(dt)
                return
            self.back_t += dt
            away = heading_to(self.x - px, self.y - py)
            if self.back_t < self.S["back_time"]:
                self.face(px, py, dt, 400.0)
                self.heading = away
                self.walk(dt, away, self.S["back_speed"])
            else:
                # then it turns and trots out to its ring, a little to one side
                self.heading = wrap_angle(away + 35.0 * self.side)
                self.go(dt, self.S["out_speed"])
            if d >= self.S["circle_at"] - 0.6 or self.back_t > self.S["back_time"] + 1.6:
                self.state = "circle"
                self.round_t = 0.0
                self.circle_t = self.rng.uniform(*self.S["circle"])
                if self.rng.random() < 0.35:
                    self.side = -self.side
            return
        if st == "circle":
            # round him at a few paces, to a point a little further on the ring each moment
            self.round_t += dt
            ring = self.S["circle_at"]
            a = math.atan2(self.y - py, self.x - px) + self.side * 0.7
            self.heading = heading_to(px + math.cos(a) * ring - self.x, py + math.sin(a) * ring - self.y)
            self.go(dt, self.S["circle_speed"])
            # it comes in again when it has gone round long enough (not while the other wolf is at
            # him, for a moment or two), or sooner if he turns his back to it
            turned = abs(angle_diff(heading_to(self.x - px, self.y - py), p.yaw)) > self.S["behind"]
            busy = any(c.state in ("chase", "bite") and c.threat_dist < 4.0 for c in self._others())
            if (self.round_t > self.circle_t and not (busy and self.round_t < self.circle_t + 1.5)) \
                    or (turned and self.round_t > 0.8):
                self.state = "chase"
            return
        if st == "chase":
            if self.stun > 0.0:
                self.stun -= dt
                self.settle(dt)
                return
            if d < self.S["reach"] and abs(pz - self.z) < 1.5:
                self.state = "bite"
                self.bite_t = 0.0
                self.bitten = False
                return
            # they come at him from two sides
            fx, fy = heading_vec(heading_to(px - self.x, py - self.y))
            off = 2.2 * self.side * clamp((d - 2.0) / 6.0, 0.0, 1.0)
            self.heading = heading_to(px - fy * off - self.x, py + fx * off - self.y)
            x0, y0 = self.x, self.y
            sp = self.S["run"] if d > 3.5 else 4.2
            self.go(dt, sp)
            # (no headway, something in the way: the other side round it)
            if dt > 0.0 and math.hypot(self.x - x0, self.y - y0) < 0.2 * sp * dt:
                self.stall += dt
                if self.stall > 0.6:
                    self.stall = 0.0
                    self.side = -self.side
            else:
                self.stall = max(0.0, self.stall - dt)
            return
        afraid = self._afraid()
        if st == "warn":
            self.face(px, py, dt, 220.0)
            self.settle(dt)
            self.head_low = 0.55
            self.warn_t += dt
            self.growl_t -= dt
            if self.growl_t <= 0.0:
                self.growl_t = self.rng.uniform(2.6, 3.4) / self.voice     # a growl lasts 2.5 s, longer from a deep voice
                game.sound.play("wolf_growl", 0.75, (self.x, self.y, self.z + 0.6), self.voice)
            pack = any(c.state in self.FIGHT for c in self._others())
            if not p.alive or afraid or d > keep:
                self.state = "watch"
                self.timer = self.rng.uniform(3.0, 6.0)
                if p.alive and not afraid and not any(c.state == "warn" for c in self._others()):
                    game.message(self.TXT["let"])
            elif d < self.S["attack_at"] * k or self.warn_t > self.S["warn_seconds"] or pack:
                self._attack()
            return
        if p.alive and not afraid:
            pack = [c.state for c in self._others() if c.threat_dist < keep + 20.0]
            if d < self.S["warn"] * k or ("warn" in pack and d < keep):
                self._warn()
                return
            if any(s in self.FIGHT for s in pack) and d < self.S["lose"]:
                self._attack()
                return
        elif afraid and d < self.S["flee"]:
            self.flee_from(px, py)                      # fire: it keeps well away
            self.timer = self.rng.uniform(3.0, 5.0)
            return
        if d < keep:
            if st != "watch":                           # near enough to mind him: it stops and watches
                self.state = "watch"
                self.timer = self.rng.uniform(4.0, 8.0)
            st = "watch"
        if st == "watch":
            self.face(px, py, dt, 120.0)
            self.settle(dt)
            if (self.timer <= 0.0 and d >= keep) or d > keep + 30.0:
                self.state = "prowl"
                self.target = None
            return
        # prowling: from place to place, a sniff at the ground now and then
        if self.target is None:
            self.target = self._pick()
            self.pause = 0.0
        tx, ty = self.target
        far = math.hypot(tx - self.x, ty - self.y)
        self.pause = getattr(self, "pause", 0.0) - dt
        # a wolf that makes no headway (something it will not pass lies in its way) gives this way up
        if self.goal is not self.target:
            self.goal = self.target
            self.nearest = far
            self.stall = 0.0
        elif far < self.nearest - 1.0:
            self.nearest = far
            self.stall = 0.0
        elif far >= 2.0 and self.pause <= 0.0:
            self.stall += dt
            if self.stall > self.S["give_up"]:
                self.target = None
                self.timer = 0.0
                return
        if far < 2.0 or self.timer < -60.0:
            if self.pause < -1.0:                       # arrived: stand, sniff, look about, then on
                self.pause = self.rng.uniform(4.0, 12.0)
            self.settle(dt)
            self.head_low = 1.0 if (self.pause > 2.0 and int(self.pause) % 5 < 2) else 0.0
            if self.pause <= 0.0:
                self.target = None
                self.timer = 0.0
            return
        self.heading = heading_to(tx - self.x, ty - self.y)
        lead = self.leader is not None and self.leader.alive
        speed = self.S["trot"] if (far > 25.0 or (lead and far > 9.0)) else self.walk_speed
        self.go(dt, speed)
        # the night belongs to them
        self.howl_t -= dt
        if self.howl_t <= 0.0:
            self.howl_t = self.rng.uniform(70.0, 170.0)
            if game.world.sky.daylight < 0.15 and self.leader is None:
                game.sound.play("howl", self.rng.uniform(0.8, 1.0), (self.x, self.y, self.z + 0.8), self.voice, vary=0.03)

    def respawn(self):
        super().respawn()
        self.state = "prowl"
        self.target = None

    def from_save(self, d):
        super().from_save(d)
        self.state = "prowl" if self.alive else "dead"
        self.target = None


# ====================================================================== the warg (the user's wish)
class Warg(Wolf):
    """A wolf half as big again, near black, of a pack in the mountains up the north path (beyond.py). It
    warns only for a moment, comes from further off, bites harder and chases longer: the wolf's mind on
    the warg's numbers (stats.WARG)."""
    kind = "warg"
    name = "Warg"
    model = "warg"
    file_spec = WARG_MODEL
    skeleton = WARG_SKEL
    body = WARG_BODY
    radius = 0.42
    height = 1.30
    max_health = ANIMALS["warg"]["health"]
    walk_speed = WARG["walk"]
    flee_speed = WARG["run"]
    turn_rate = 150.0
    respawn_time = 900.0
    reach = 3.0
    S = WARG
    voice = 0.72
    bound = (2.0, 0.17)
    swing_walk, swing_run = 20.0, 40.0
    walk_ref = 1.6
    run_from, run_full = 3.6, 7.2
    TXT = dict(growl="A warg growls at you, deep in its chest. Back away, now.", come="The wargs come for you!",
               fire="The wargs shy back from the fire.", here="The wargs will not follow you here.",
               off="The wargs break off.", let="The wargs let you go.")

    def __init__(self, game, cid, x, y, yaw=0.0, leader=None):
        super().__init__(game, cid, x, y, yaw, leader)
        self.loot = list(ANIMALS["warg"]["loot"])
        self.tallow = ANIMALS["warg"].get("tallow")

    def loot_verb(self):
        return "Skin the warg"


# ====================================================================== the mountain lion (the user's wish)
class Lion(Wolf):
    """A mountain lion in the heights along the high trail, where the goats live. It gives no warning:
    it stalks the ranger, crouched, and leaps on him from behind when it is near enough. When he looks at
    it, it freezes; stared at long enough, it slinks off and leaves him be for a while. Once it has leapt,
    or when he hurts it, it fights like a wolf (stats.LION); it gives up sooner."""
    kind = "lion"
    name = "Mountain lion"
    model = "lion"
    file_spec = LION_MODEL
    skeleton = LION_SKEL
    body = LION_BODY
    radius = 0.30
    height = 0.80
    max_health = ANIMALS["lion"]["health"]
    walk_speed = LION["walk"]
    flee_speed = LION["run"]
    turn_rate = 220.0
    respawn_time = 1200.0
    reach = 2.6
    free = True                                 # it lives in the heights, outside the valley's ring
    S = LION
    voice = 1.0                                 # it has its own cry (no longer the wolf's, pitched up)
    snarl = "lion_snarl"
    walk_ref = 1.3
    run_from, run_full = 3.0, 7.0
    swing_walk, swing_run = 22.0, 48.0
    bound = (2.3, 0.20)
    TXT = dict(growl="", come="The mountain lion turns on you!", fire="The mountain lion shies back from the fire.",
               here="The mountain lion will not follow you here.", off="The mountain lion breaks off and is gone.",
               let="")

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.loot = list(ANIMALS["lion"]["loot"])
        self.calm = 0.0                     # seconds it leaves the ranger alone yet
        self.stare = 0.0                    # how long he has looked at it
        self.unwatched = 0.0                   # how long he has not looked at it (while it keeps still)
        self.told = False

    def loot_verb(self):
        return "Skin the mountain lion"

    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        z = self.z
        if not self.alive:
            return [("body", (self.x - fx * 0.42, self.y - fy * 0.42, z + 0.16), (self.x + fx * 0.36, self.y + fy * 0.36, z + 0.16), 0.19)]
        low = 0.16 * self._lie
        return [("body", (self.x - fx * 0.46, self.y - fy * 0.46, z + 0.57 - low), (self.x + fx * 0.36, self.y + fy * 0.36, z + 0.57 - low), 0.18),
                ("head", (self.x + fx * 0.70, self.y + fy * 0.70, z + 0.71 - low), None, 0.11)]

    # ------------------------------------------------------------------ where it goes
    def blocked(self, x, y):
        """Off the land, in water, on the ice, too steep even for it, down in the valley, or too far from home."""
        world = self.game.world
        ter = world.terrain
        if world.physics.roam(x, y) != (x, y) or math.hypot(x, y) < cfg.PLAY_RADIUS + 3.0:
            return True
        if math.hypot(x - self.home[0], y - self.home[1]) > self.S["roam"]:
            return True
        if ter.in_river(x, y) or ter.ice_at(x, y) > 0.5:
            return True
        gx, gy = ter.gradient(x, y)
        return gx * gx + gy * gy > 1.05

    def _pick(self):
        hx, hy = self.home
        for _ in range(40):
            a = self.rng.uniform(0.0, math.tau)
            d = self.S["roam"] * math.sqrt(self.rng.random())
            x, y = hx + math.cos(a) * d, hy + math.sin(a) * d
            if 12.0 < math.hypot(x - self.x, y - self.y) and not self.blocked(x, y) and self.clear_way(x, y):
                return x, y
        return self.home

    # ------------------------------------------------------------------ mind
    def _watched(self, px, py, d):
        """Does the ranger look at it?"""
        p = self.game.player
        return d < self.S["stare_dist"] and abs(angle_diff(heading_to(self.x - px, self.y - py), p.yaw)) < self.S["eyes"]

    def _give_up(self, px, py):
        self.flee_from(px, py)
        self.timer = self.rng.uniform(4.0, 6.0)
        self.calm = self.S["calm"]
        self.lie = 0.0
        self.game.message("The mountain lion turns and slinks away.")

    def _pounce(self):
        game = self.game
        self.state = "bite"
        self.pouncing = True
        self.bite_t = 0.0
        self.bitten = False
        self.chase_t = 0.0
        self.stun = 0.0
        self.lie = 0.0
        self.side = self.rng.choice((-1.0, 1.0))
        game.sound.play(self.snarl, 1.0, (self.x, self.y, self.z + 0.6), self.voice)
        game.hud.spotted()
        game.message("A mountain lion leaps at you!")

    def on_hurt(self, amount, attacker, origin, kind):
        self.calm = 0.0
        self.lie = 0.0
        super().on_hurt(amount, attacker, origin, kind)

    def think(self, dt):
        st = self.state
        self.calm = max(0.0, self.calm - dt)
        if st == "flee" or st in self.FIGHT:
            self.lie = 0.0
            Wolf.think(self, dt)
            return
        game = self.game
        p = game.player
        px, py, pz = p.feet()
        d = self.threat_dist
        S = self.S
        self.timer -= dt
        self.strike = 0.0
        self.rear = 0.0
        sneak = SNEAK["animals"] + 0.15 if p.ducked else 1.0
        afraid = self._afraid()
        near = d < S["notice"] * sneak or (st in ("stalk", "freeze") and d < S["notice"] * 1.4)
        hunt = (p.alive and not afraid and not p.swimming and self.calm <= 0.0 and near and abs(pz - self.z) < 6.0
                and not self.blocked(px, py))
        if st in ("stalk", "freeze") and not hunt:
            self.state = st = "prowl"
            self.target = None
            self.lie = self.head_low = 0.0
            if afraid and d < S["flee"]:
                self.flee_from(px, py)
                return
        if hunt and st not in ("stalk", "freeze"):
            self.state = st = "stalk"
            self.stare = self.unwatched = 0.0
            self.told = False
        if st in ("stalk", "freeze"):
            self.alert = damp(self.alert, 1.0, 4.0, dt)
            watched = self._watched(px, py, d)
            if not self.told and d < 22.0:
                self.told = True
                game.message("You have the feeling that something is watching you.")
            if st == "freeze":
                # he looks at it: it keeps still, low, its eyes on him
                self.lie, self.head_low = 0.55, 0.25
                self.face(px, py, dt, 90.0)
                self.settle(dt)
                if watched:
                    self.stare += dt
                    self.unwatched = 0.0
                else:
                    self.unwatched += dt
                if self.stare > S["stare"]:
                    self._give_up(px, py)
                elif d < S["pounce_at"] * 0.6:
                    self._pounce()                      # he walks up to it: it springs
                elif self.unwatched > 0.7:
                    self.state = "stalk"
                return
            # stalking: crouched, nearer, and nearer
            if watched:
                self.state = "freeze"
                self.unwatched = 0.0
                return
            if d < S["pounce_at"]:
                self._pounce()
                return
            self.lie, self.head_low = 0.35, 0.3
            self.heading = heading_to(px - self.x, py - self.y)
            self.go(dt, S["stalk_far"] if d > 20.0 else S["stalk"])
            return
        self.alert = damp(self.alert, 0.0, 2.0, dt)
        # resting: by day it lies up a good while now and then
        if st == "rest":
            self.lie, self.head_low = 1.0, 0.0
            self.settle(dt)
            if self.timer <= 0.0:
                self.state = "prowl"
                self.target = None
                self.lie = 0.0
            return
        self.lie = 0.0
        if st != "prowl":
            self.state = "prowl"
            self.target = None
        if self.target is None and self.timer > -1.0 and game.world.sky.daylight > 0.5 and self.rng.random() < 0.35:
            self.state = "rest"                         # (arrived somewhere, by day: it may lie up there)
            self.timer = self.rng.uniform(40.0, 110.0)
            return
        # prowling: the wolf's way of going from place to place (it does not howl, nor warn)
        self.howl_t = 999.0
        self.timer += dt                                # (the wolf's mind counts it down itself)
        Wolf.think(self, dt)
        if self.state == "watch":                      # (the wolf's watching is not the lion's way)
            self.state = "prowl"

    def respawn(self):
        super().respawn()
        self.calm = 0.0
        self.lie = 0.0

    def from_save(self, d):
        super().from_save(d)
        self.calm = 0.0


# ====================================================================== the bear
class Bear(FileBody, Beast):
    kind = "bear"
    name = "Bear"
    model = "bear"
    file_spec = BEAR_MODEL              # drawn from models/bear.glb when it is there (filebody.py)
    skeleton = BEAR_SKEL
    body = BEAR_BODY
    size = BEAR["size"]
    radius = 0.62 * BEAR["size"]
    height = 1.35 * BEAR["size"]
    max_health = ANIMALS["bear"]["health"]
    walk_speed = BEAR["walk"]
    flee_speed = BEAR["run"]
    turn_rate = 130.0
    walk_ref = 1.3
    run_from, run_full = 2.6, 5.6
    swing_walk, swing_run = 19.0, 38.0
    bound = (2.2, 0.22)
    respawn_time = 0.0              # there is only this one
    corpse_time = 1500.0
    reach = 3.2
    shy = False                     # wounded, it does not run
    tough = True                    # no knife in the dark kills it outright
    wary = ("chase", "attack", "stagger")       # in every other state it has not noticed the ranger

    def __init__(self, game, cid, x, y, yaw=0.0):
        lm = game.world.landmarks
        self.den = lm.den
        self.mouth = lm.cave_mouth
        super().__init__(game, cid, x, y, yaw)
        self.home = (self.mouth[0], self.mouth[1])
        self.loot = list(ANIMALS["bear"]["loot"])
        self.tallow = ANIMALS["bear"].get("tallow")
        self.state = "rest"
        self.lie = 1.0
        self.timer = self.rng.uniform(30.0, 70.0)
        self.drink_t = self.rng.uniform(*BEAR["drink_every"]) * 0.5
        self.calm = 0.0             # seconds in which it leaves the ranger alone
        self.chase_t = 0.0
        self.stuck_t = 0.0
        self.attack_t = 0.0
        self.struck = False
        self.stagger_t = 0.0
        self.use_file_body()
        self.sight_t = 0.0
        self.sees = False
        self.water = self._find_water()
        self.target = None
        self.trail = []             # the way it came from its cave: it goes home the same way
        self.fled = False           # it is running home from arrows it cannot answer
        self.refuge = self.den[:2]  # ... to a corner where they cannot reach it
        self.lost_t = 0.0           # seconds without getting any nearer to home
        self.animate(0.0)

    def loot_verb(self):
        return "Skin the bear"

    def flee_from(self, x, y, strength=1.0):
        pass                        # a bear does not bolt at a noise

    def hunting(self):
        return self.state in ("chase", "attack")

    def _find_water(self):
        """The spot on the lake's shore nearest to the cave."""
        ter = self.game.world.terrain
        mx, my = self.mouth[0], self.mouth[1]
        lx, ly = cfg.LAKE_CENTER
        dx, dy = lx - mx, ly - my
        ln = math.hypot(dx, dy)
        dx, dy = dx / ln, dy / ln
        for k in range(int(ln)):
            x, y = mx + dx * k, my + dy * k
            if ter.height(x, y) < 0.32:
                return x, y
        return mx + dx * 20.0, my + dy * 20.0

    # ------------------------------------------------------------------ hits
    def hit_shapes(self):
        fx, fy = heading_vec(self.yaw)
        z = self.z
        k = self.size
        if not self.alive:
            return [("body", (self.x - fx * 0.6 * k, self.y - fy * 0.6 * k, z + 0.36 * k),
                     (self.x + fx * 0.6 * k, self.y + fy * 0.6 * k, z + 0.36 * k), 0.42 * k)]
        drop = 0.42 * k * self._lie
        up = 0.45 * k * self._rear
        return [("body", (self.x - fx * 0.62 * k, self.y - fy * 0.62 * k, z + 0.86 * k - drop),
                 (self.x + fx * 0.42 * k, self.y + fy * 0.42 * k, z + 0.90 * k - drop + up), 0.44 * k),
                ("head", (self.x + fx * 1.06 * k, self.y + fy * 1.06 * k, z + 0.98 * k - drop + up * 1.6), None, 0.23 * k)]

    def hit_factor(self, pos, direction, zone, kind):
        # a hit to its head hurts it more, but no single arrow fells a bear
        return (1.4, "skull") if zone == "head" else (1.0, None)

    def _out_of_reach(self):
        """Is the ranger where the bear will not go: in the lake?"""
        p = self.game.player
        return p.swimming or self.game.world.terrain.height(p.x, p.y) < -0.55

    def _refuge(self):
        """A corner at the back of the cave that cannot be seen from where the ranger is (else the den)."""
        game = self.game
        ter = game.world.terrain
        ux, uy = ter.cave["dir"]
        floor = ter.cave["floor"]
        eye = game.player.eye_pos()
        m0 = cfg.CAVE_MOUTH_R
        for along, side in ((m0 + 8.5, 3.9), (m0 + 8.5, -3.9), (m0 + 11.0, 3.4), (m0 + 11.0, -3.4)):
            x, y = ux * along - uy * side, uy * along + ux * side
            if not game.world.physics.line_of_sight((x, y, floor + 1.0), eye):
                return x, y
        return self.den[0], self.den[1]

    def _run_home(self):
        self.state = "back"
        self.refuge = self._refuge()
        self.fled = True
        self.calm = 6.0
        self.sees = False
        self.lost_t = 0.0
        self.rear = 0.0

    def on_hurt(self, amount, attacker, origin, kind):
        game = self.game
        game.creatures.alarm_animals(self.x, self.y, 30.0, self.x, self.y, self)
        if attacker is game.player and self.alive:
            self.calm = 0.0
            if self._out_of_reach():
                if self.state != "back" or not self.fled:
                    game.message("The bear cannot get at you. It runs for its cave.")
                self._run_home()                # it will not stand at the shore to be shot
            elif self.state not in ("chase", "attack", "stagger"):
                self._go_for_him()
            else:
                self.chase_t = min(self.chase_t, BEAR["chase_seconds"] * 0.5)

    def on_death(self, attacker):
        super().on_death(attacker)
        self.lie = self.rear = 0.0
        self.game.flags["bear_dead"] = True

    # ------------------------------------------------------------------ senses
    def _look(self, dt):
        """Does it notice the ranger? (Asleep in its den it notices only half as far.)"""
        game = self.game
        p = game.player
        if not p.alive or self.calm > 0.0:
            self.sees = False
            return False
        self.sight_t -= dt
        if self.sight_t > 0.0:
            return self.sees
        self.sight_t = 0.2
        self.sees = False
        d = self.threat_dist
        reach = BEAR["notice"] * (SNEAK["animals"] + 0.1 if p.ducked else 1.0)
        if self.state == "rest":
            reach *= 0.5
        if d > reach:
            return False
        eye = (self.x, self.y, self.z + 1.0 - 0.4 * self._lie)
        self.sees = d < 3.5 or game.world.physics.line_of_sight(eye, p.chest())
        return self.sees

    def _go_for_him(self):
        game = self.game
        self.fled = False
        self.state = "chase"
        self.chase_t = 0.0
        self.stuck_t = 0.0
        self.lie = 0.0
        self.head_low = 0.0
        game.flags["bear_seen"] = True
        game.sound.play("growl", 1.0, (self.x, self.y, self.z + 1.0))
        game.hud.spotted()
        game.message("The bear comes for you!")

    # ------------------------------------------------------------------ getting about
    def _in_cut(self, x, y):
        """Is a place in the cut that leads into the rock, or in the cave behind it?"""
        cave = self.game.world.terrain.cave
        ux, uy = cave["dir"]
        return x * ux + y * uy > cave["gate_r"] + 1.0 and abs(-x * uy + y * ux) < 5.5

    def _remember(self):
        """Note where it walks while it is away from the cave, a mark every few steps."""
        if self._in_cut(self.x, self.y):
            self.trail = []
            return
        if not self.trail or math.hypot(self.x - self.trail[-1][0], self.y - self.trail[-1][1]) > 2.5:
            self.trail.append((self.x, self.y))
            if len(self.trail) > 160:
                self.trail = self.trail[::2]

    def _go_home(self, dt, speed):
        """Back to the den, along the way it came. Returns the distance that is left."""
        x0, y0 = self.x, self.y
        while self.trail and math.hypot(self.x - self.trail[-1][0], self.y - self.trail[-1][1]) < 1.6:
            self.trail.pop()
        if self.trail and not self._in_cut(self.x, self.y):
            tx, ty = self.trail[-1]
            self.heading = heading_to(tx - self.x, ty - self.y)
            self.yaw = turn_towards(self.yaw, self.heading, self.turn_rate * dt * (1.0 + speed * 0.2))
            self.walk(dt, self.yaw, speed)
        else:
            goal = self.refuge if self.fled else self.den
            self._walk_to(dt, goal[0], goal[1], speed)
        # a bear that cannot find its way (a boulder, a bay of the lake): forget the next mark; and if
        # nothing helps while nobody is near to see it, it is simply home
        moved = math.hypot(self.x - x0, self.y - y0)
        self.lost_t = self.lost_t + dt if moved < 0.3 * speed * dt else max(0.0, self.lost_t - dt)
        if self.lost_t > 2.5 and self.trail:
            self.trail.pop()
            self.lost_t = 1.0
        elif self.lost_t > 9.0 and self.threat_dist > 45.0:
            self.x, self.y = self.game.world.terrain.cave["gate"]
            self.z = self.game.world.terrain.height(self.x, self.y)
            self.trail = []
            self.lost_t = 0.0
        goal = self.refuge if self.fled else self.den
        return math.hypot(goal[0] - self.x, goal[1] - self.y)

    def _walk_to(self, dt, tx, ty, speed):
        """One step towards a place. The way into the cave and out of it runs through the gate at
        the open end of the cut, along its middle. Returns the distance that is left."""
        here = self._in_cut(self.x, self.y)
        there = self._in_cut(tx, ty)
        gx, gy = tx, ty
        if here != there:
            ax, ay = self.game.world.terrain.cave["gate"]       # the gate
            if math.hypot(ax - self.x, ay - self.y) > 1.2:
                gx, gy = ax, ay
        self.heading = heading_to(gx - self.x, gy - self.y)
        if not here and not there:
            self.steer_clear(speed)
        self.yaw = turn_towards(self.yaw, self.heading, self.turn_rate * dt * (1.0 + speed * 0.2))
        self.walk(dt, self.yaw, speed)
        return math.hypot(tx - self.x, ty - self.y)

    # ------------------------------------------------------------------ mind
    def think(self, dt):
        game = self.game
        p = game.player
        px, py, pz = p.feet()
        st = self.state
        d = self.threat_dist
        self.calm = max(0.0, self.calm - dt)
        self.timer -= dt
        self.alert = damp(self.alert, 1.0 if st in ("chase", "attack") else 0.0, 4.0, dt)
        if st in ("chase", "attack", "stagger"):
            self.lie = 0.0
            self.head_low = 0.0
        if st in ("chase", "roam", "to_water"):
            self._remember()
        if st == "chase":
            self.rear = 0.0
            self.chase_t += dt
            from_home = math.hypot(self.x - self.mouth[0], self.y - self.mouth[1])
            ter = game.world.terrain
            fx, fy = heading_vec(heading_to(px - self.x, py - self.y))
            wet = ter.height(self.x + fx * 1.6, self.y + fy * 1.6) < -0.55      # it will not swim after him
            x0, y0 = self.x, self.y
            if d < BEAR["reach"] - 0.5 and abs(pz - self.z) < 1.6:
                self.face(px, py, dt, 260.0)
                self.settle(dt)
                if abs(angle_diff(heading_to(px - self.x, py - self.y), self.yaw)) < 30.0:
                    self.state = "attack"
                    self.attack_t = 0.0
                    self.struck = False
                    game.sound.play("bear_grunt", 0.8, (self.x, self.y, self.z + 1.0))
            elif wet:
                self.face(px, py, dt, 160.0)
                self.settle(dt)
            else:
                self._walk_to(dt, px, py, BEAR["run"] if d > 3.0 else 2.4)
            moved = math.hypot(self.x - x0, self.y - y0)
            self.stuck_t = self.stuck_t + dt if (moved < 0.6 * dt and d > BEAR["reach"]) else max(0.0, self.stuck_t - dt)
            if (not p.alive or self.chase_t > BEAR["chase_seconds"] or from_home > BEAR["leash"]
                    or self.stuck_t > (1.5 if wet else 3.5)):
                self.state = "back"
                self.calm = BEAR["calm_seconds"]
                self.sees = False
                self.lost_t = 0.0
                if p.alive:
                    game.message("The bear gives up and turns back.")
            return
        if st == "attack":
            self.attack_t += dt
            t = self.attack_t
            wind, rec = BEAR["windup"], BEAR["recover"]
            self.rear = 1.0 if t < wind + 0.25 else 0.0
            self.strike = clamp((t - wind * 0.55) / (wind * 0.75), 0.0, 1.0)
            self.settle(dt)
            if t < wind:
                self.face(px, py, dt, 200.0)
            elif not self.struck:
                self.struck = True
                ang = abs(angle_diff(heading_to(px - self.x, py - self.y), self.yaw))
                if p.alive and d < BEAR["reach"] + 0.25 and ang < 60.0 and abs(pz - self.z) < 1.8:
                    if p.take_hit(BEAR["damage"], self, foe="bear") == "parried":
                        self.state = "stagger"
                        self.stagger_t = 1.1
                        self.rear = 0.0
                        return
                game.sound.play("swing_heavy", 1.0, (self.x, self.y, self.z + 1.2), 0.8)
            if t >= wind + rec:
                self.state = "chase"
                self.strike = 0.0
            return
        if st == "stagger":
            self.settle(dt)
            self.stagger_t -= dt
            if self.stagger_t <= 0.0:
                self.state = "chase"
            return
        # ---- at peace: does it notice him?
        if self._look(dt):
            self._go_for_him()
            return
        self.rear = 0.0
        if st == "back":
            left = self._go_home(dt, BEAR["run"] if self.fled else BEAR["walk"] * 1.5)
            if left < 1.2:
                self.fled = False
                self.state = "rest"
                self.timer = self.rng.uniform(60.0, 120.0)
                self.health = min(self.max_health, self.health + 25.0)
        elif st == "rest":
            self.lie = 1.0
            self.settle(dt)
            self.drink_t -= dt
            if self.drink_t <= 0.0:
                self.state = "to_water"
                self.lie = 0.0
            elif self.timer <= 0.0:
                self.state = "roam"
                self.lie = 0.0
                self.target = None
                self.timer = self.rng.uniform(40.0, 80.0)
        elif st == "roam":
            self.lie = 0.0
            self.drink_t -= dt
            if self.target is None:
                a = self.rng.uniform(0.0, math.tau)
                r = self.rng.uniform(3.0, BEAR["roam"])
                x, y = self.mouth[0] + math.cos(a) * r, self.mouth[1] + math.sin(a) * r
                if not game.world.physics.blocked_for_animals(x, y) and game.world.terrain.height(x, y) < self.mouth[2] + 1.5:
                    self.target = (x, y)
                    self.pause = self.rng.uniform(3.0, 9.0)
                else:
                    self.settle(dt)
            elif self._walk_to(dt, self.target[0], self.target[1], BEAR["walk"]) < 1.2:
                self.pause -= dt
                self.head_low = 1.0 if self.pause > 2.0 else 0.0
                if self.pause <= 0.0:
                    self.target = None
            if self.drink_t <= 0.0:
                self.state = "to_water"
                self.head_low = 0.0
            elif self.timer <= 0.0:
                self.state = "back"
                self.lost_t = 0.0
        elif st == "to_water":
            if self._walk_to(dt, self.water[0], self.water[1], BEAR["walk"]) < 1.6 or self.timer < -240.0:
                self.state = "drink"
                self.timer = BEAR["drink_seconds"]
        elif st == "drink":
            self.settle(dt)
            self.head_low = 1.0
            if self.timer <= 0.0:
                self.head_low = 0.0
                self.state = "back"
                self.lost_t = 0.0
                self.drink_t = self.rng.uniform(*BEAR["drink_every"])

    def steer_clear(self, speed):
        """Its own cave and the way to the water are no obstacle to it; the lake is."""
        ter = self.game.world.terrain
        look = 1.8 + speed * 0.4
        fx, fy = heading_vec(self.heading)
        if ter.height(self.x + fx * look, self.y + fy * look) > -0.25:
            return
        for off in (35.0, -35.0, 75.0, -75.0, 125.0, -125.0, 180.0):
            h = wrap_angle(self.heading + off)
            fx, fy = heading_vec(h)
            if ter.height(self.x + fx * look, self.y + fy * look) > -0.25:
                self.heading = h
                return

    def walk(self, dt, heading, speed, bound=None):
        # its cave lies in the mountain, beyond the ring that keeps other animals in the valley
        moved = super().walk(dt, heading, speed, bound or cfg.CAVE_BACK_R + 8.0)
        beat = int(self.phase / math.pi)
        if beat != self.beat:
            self.beat = beat
            if self.speed > 0.8 and self.alive:
                self.game.sound.play("paw", 0.9 if self.speed > 3.0 else 0.5, (self.x, self.y, self.z + 0.1), 0.9, 0.08)
        return moved

    def to_save(self):
        d = super().to_save()
        d["drink_t"] = round(self.drink_t, 1)
        return d

    def from_save(self, d):
        super().from_save(d)
        self.state = "back" if self.alive else "dead"
        self.lie = 0.0
        self.calm = 5.0
        self.drink_t = float(d.get("drink_t", self.drink_t))
        self.animate(0.0)
