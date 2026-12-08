"""Procedural people: one skinned mesh family for the player's own body, the friendly
folk and the bandits, with procedural animation (walk, run, sneak, strike, block, draw a
bow, flinch, fall)."""
import math

import numpy as np
from panda3d.core import BitMask32, BoundingSphere, GeomNode, LMatrix4f, LPoint3f, LVecBase3f, composeMatrix

from . import config as cfg
from .mathutil import (clamp, damp, ease_in, ease_in_out, ease_out, lerp, mat_chain, mat_rot_x, mat_rot_y,
                       mat_rot_z, mat_translate, smoothstep, stride)
from . import figure as fig
from .meshgen import Mesh, box, cylinder, ellipsoid, lathe, tube
from .skeleton import Skeleton

JOINTS = [
    ("pelvis", None, (0.0, 0.0, 0.98)),
    ("chest", "pelvis", (0.0, 0.0, 1.17)),
    ("head", "chest", (0.0, 0.0, 1.54)),
    ("uarm_l", "chest", (-0.205, 0.0, 1.46)),
    ("farm_l", "uarm_l", (-0.225, 0.0, 1.17)),
    ("hand_l", "farm_l", (-0.235, 0.0, 0.90)),
    ("uarm_r", "chest", (0.205, 0.0, 1.46)),
    ("farm_r", "uarm_r", (0.225, 0.0, 1.17)),
    ("hand_r", "farm_r", (0.235, 0.0, 0.90)),
    ("thigh_l", "pelvis", (-0.10, 0.0, 0.94)),
    ("shin_l", "thigh_l", (-0.105, 0.0, 0.51)),
    ("foot_l", "shin_l", (-0.105, 0.0, 0.09)),
    ("thigh_r", "pelvis", (0.10, 0.0, 0.94)),
    ("shin_r", "thigh_r", (0.105, 0.0, 0.51)),
    ("foot_r", "shin_r", (0.105, 0.0, 0.09)),
    # the face (only a person drawn from a model file has skin on these; see facefile.py): the jaw turns about
    # the hinge before the ears, each upper eyelid about its eye, each brow about a point behind it
    ("jaw", "head", (0.0, 0.010, 1.636)),
    ("lid_l", "head", (-0.036, 0.0975, 1.689)),
    ("lid_r", "head", (0.036, 0.0975, 1.689)),
    ("brow_l", "head", (-0.036, 0.050, 1.700)),
    ("brow_r", "head", (0.036, 0.050, 1.700)),
]
SKEL = Skeleton(JOINTS)
J = SKEL.index
PELVIS, CHEST, HEAD = J["pelvis"], J["chest"], J["head"]
UARM_L, FARM_L, HAND_L = J["uarm_l"], J["farm_l"], J["hand_l"]
UARM_R, FARM_R, HAND_R = J["uarm_r"], J["farm_r"], J["hand_r"]
THIGH_L, SHIN_L, FOOT_L = J["thigh_l"], J["shin_l"], J["foot_l"]
THIGH_R, SHIN_R, FOOT_R = J["thigh_r"], J["shin_r"], J["foot_r"]
JAW, LID_L, LID_R, BROW_L, BROW_R = J["jaw"], J["lid_l"], J["lid_r"], J["brow_l"], J["brow_r"]

LEG_UP = 0.43               # hip to knee (from the joint list above)
LEG_LOW = 0.42              # knee to ankle
ANKLE = 0.09                # the ankle joint above the sole
LEG = LEG_UP + LEG_LOW
# the stride of a walker and of a runner (for a body of size 1, speeds in m/s):
#   length of a whole stride (two steps) = a + b * speed
#   contact: the longest way a foot stays on the ground in one step (the leg reaches no further)
#   front: the part of that way that lies before the hips
#   heel: how high the heel comes off the ground at the end of the step; clear: the foot in the air
GAIT = dict(
    walk=dict(a=0.72, b=0.50, contact=0.80, front=0.50, heel=0.045, clear=0.06),
    run=dict(a=1.25, b=0.45, contact=0.76, front=0.40, heel=0.12, clear=0.22),
    change=(2.3, 3.6),          # between these speeds a walk turns into a run
    hip_run=(0.800, 0.024),     # a runner's hips above the ground, and how far they rise in the air
)


def gait(v, crouch=0.0):
    """The stride at a speed: (length, part of it a foot is on the ground, how far it reaches
    forward of the hips, how far back, how much of a run it is 0 .. 1)."""
    w, r = GAIT["walk"], GAIT["run"]
    g = smoothstep(GAIT["change"][0], GAIT["change"][1], v)
    length = lerp(w["a"] + w["b"] * v, r["a"] + r["b"] * v, g)
    contact = lerp(min(length * 0.5, w["contact"]), min(length * 0.5, r["contact"]), g)
    front = contact * lerp(w["front"], r["front"], g)
    return length, contact / length, front, contact - front, g

# where a held item sits in the hand joint's frame (the arm hangs down in the bind pose)
GRIP_OFFSET = LVecBase3f(0.0, 0.02, -0.075)
# a shield on the left arm (hold_shield; fitted by numbers): the upper arm, the forearm and the hand ready to
# fight (the fist before the left side of the chest, the shield before the body), carried at rest (lower, by
# the hip), and raised against a blow (before the face); and how the shield sits in the fist (its face to +Y,
# its grip at its origin: see items.build_shield) so that in the guard it faces forward and stands upright
SHIELD_GUARD = ([-14.5, -4.3, -5.7], [-5.6, 84.0, 0.0], [0.0, 0.0, 0.0])
SHIELD_REST = ([5.6, -15.4, 0.3], [-11.1, 66.5, 0.0], [0.5, 27.2, -14.6])
SHIELD_BLOCK = ([-15.0, 12.1, -5.4], [-8.9, 101.6, 0.0], [4.1, -33.0, 6.8])
SHIELD_GRIP_HPR = (59.87, -67.18, 64.24)
SHIELD_GRIP_POS = (0.0, 0.0, 0.0)
# the spear in both hands (see fit_spear.py): left upper arm, forearm, hand, right upper arm, forearm, hand.
# The guard (its point to the foe), drawn back for a thrust, the thrust, and held across to ward off a blow
SPEAR_GUARD = ([-9.2, 17.0, -5.0], [4.3, 56.3, 0.0], [52.9, -41.2, 7.3], [50.0, -5.9, 32.0], [-33.4, 88.7, 0.0], [46.7, -58.2, 26.3])
SPEAR_BACK = ([-5.6, 21.5, -3.0], [4.2, 48.9, 0.0], [59.9, -43.2, 7.2], [54.2, -25.2, 40.8], [-32.7, 100.9, 0.0], [52.0, -49.3, 23.8])
SPEAR_THRUST = ([2.0, 57.1, -20.5], [-4.5, 23.4, 0.0], [39.6, -43.6, 10.0], [28.5, 39.0, 29.4], [-45.6, 67.7, 0.0], [60.3, -61.9, -9.1])
SPEAR_BLOCK = ([4.8, 4.6, -3.8], [13.6, 142.2, 0.0], [60.0, -35.7, -3.9], [47.4, 1.1, -1.4], [-29.5, 83.6, 0.0], [49.3, 3.2, 31.7])
SPEAR_TWIST = (-30.0, -36.0, -10.0)     # how far the chest is turned: in the guard, drawn back, at the thrust
# poses of the right arm with the pipe: (upper arm, forearm, hand) as heading, pitch, roll each;
# resting before the chest, and at the mouth
SMOKE_LOW = ([-8.0, 30.0, -8.0], [20.0, 100.0, 0.0], [0.0, 40.0, 0.0])
SMOKE_UP = ([-9.8, 60.6, 7.4], [55.0, 108.9, 0.0], [15.8, -13.3, -34.4])
# both arms with the flute: left upper arm, left forearm, right upper arm, right forearm, left hand, right hand
FLUTE = ([1.5, 58.0, 2.5], [-57.1, 115.6, 0.0], [35.7, 51.0, -42.4], [50.0, 99.9, 0.0], [1.4, -3.2, -0.1], [-6.8, 0.3, -49.9])
# carving: the left arm that holds the wood, and the right arm with the knife at the two ends of a
# stroke (upper arm, forearm, hand each)
CARVE_L = ([-1.4, 3.7, -23.6], [-12.5, 84.7, 0.0], [-13.9, 29.6, -10.1])
CARVE_A = ([-13.7, -11.4, -1.1], [64.4, 106.8, 0.0], [10.2, -60.4, -57.3])
CARVE_B = ([-18.9, -4.7, 10.9], [63.8, 101.5, 0.0], [11.3, -60.7, -57.4])
# stirring a pot, bent over it: the left arm, and the right arm at four points of the spoon's round
STIR_L = ([6.0, 14.0, 8.0], [10.0, 40.0, 0.0], [0.0, 0.0, 0.0])
STIR = (([-6.0, 61.4, 27.4], [-29.6, 11.5, 0.0], [-60.0, -60.9, 13.2]),
        ([-17.3, 67.5, 37.2], [-31.0, 2.7, 0.0], [-60.2, -62.8, 11.0]),
        ([-18.0, 64.2, 42.4], [-32.1, 3.0, 0.0], [-60.2, -61.6, 10.2]),
        ([-17.8, 61.6, 44.3], [-34.0, 4.7, 0.0], [-60.1, -50.0, 11.5]))
# an archer: the bow arm (upper arm, forearm); the turn of the chest and of the head (heading, and its tilt)
# (fitted by numbers, fit_draw: side-on, the bow upright, the nock under the chin, the arrow level and
# straight ahead; the string hand on the nock all through the draw, its elbow at the arrow's height)
DRAW_AIM = ([34.0, 109.8, 60.0], [-23.9, -10.0, 0.0])        # (the bow held upright: about 6 degrees off)
DRAW_TURN = (-90.0, 62.1, -25.0)
# the string arm of an archer (upper arm, forearm) at a draw of 0, 1/4, 1/2, 3/4 and full (see _draw_arm)
DRAW_PULL = ([-71.2, 85.3, 169.0], [-71.2, 85.3, 169.0], [-81.1, 83.2, 158.7], [-94.1, 81.8, 145.4],
             [-103.3, 78.6, 136.0])
DRAW_FOLD = ([87.2, -2.6, 0.0], [87.2, -2.6, 0.0], [92.4, 37.8, 0.0], [89.7, 91.0, 0.0], [87.2, 126.6, 0.0])


def _draw_arm(d):
    """The string arm (upper arm, forearm) at a draw amount 0 .. 1: between the keys of DRAW_PULL and
    DRAW_FOLD, which stand at even steps of the draw."""
    n = len(DRAW_PULL) - 1
    q = min(max(d, 0.0), 1.0) * n
    i = min(int(q), n - 1)
    f = q - i
    return _mix3(DRAW_PULL[i], DRAW_PULL[i + 1], f), _mix3(DRAW_FOLD[i], DRAW_FOLD[i + 1], f)


# scraping a hide stretched on an upright frame: the left hand holds the frame's edge; the right arm with
# the knife at the top and at the bottom of a stroke (upper arm, forearm, hand each)
SCRAPE_L = ([16.0, 58.0, 14.0], [12.0, 38.0, 0.0], [0.0, 10.0, 0.0])
SCRAPE_A = ([-8.0, 88.0, 18.0], [-18.0, 34.0, 0.0], [-30.0, -40.0, 10.0])
SCRAPE_B = ([-4.0, 46.0, 18.0], [-22.0, 58.0, 0.0], [-30.0, -55.0, 10.0])
# digging: both hands on the spade's shaft before the body, high and low on it (lifted, and pushed down)
DIG_L = ([8.0, 58.0, 18.0], [16.0, 58.0, 0.0], [0.0, 0.0, 0.0])
DIG_L2 = ([4.0, 34.0, 14.0], [14.0, 30.0, 0.0])
DIG_R = ([-6.0, 46.0, -14.0], [-10.0, 40.0, 0.0], [0.0, 0.0, 0.0])
DIG_R2 = ([-4.0, 22.0, -10.0], [-8.0, 14.0, 0.0])
# eating: the bowl in the left hand before the chest; the right arm with the spoon in the bowl, and at the mouth
EAT_L = ([-13.8, -0.2, -36.8], [5.2, 106.4, 0.0], [39.6, 1.8, -4.5])
EAT_A = ([8.4, 55.3, -13.2], [47.1, 86.4, 0.0], [60.4, 17.8, 28.5])
EAT_B = ([-8.8, 70.7, -4.9], [49.0, 121.9, 0.0], [16.6, -26.6, 7.7])

LOOKS = {
    # the ranger: a man or a woman (chosen for a new game): a green tunic, the green hood down on the
    # shoulders, bracers and the quiver; he with short brown hair and a beard, she with her hair in a tail
    "ranger": dict(skin=(0.86, 0.66, 0.52), hair=(0.30, 0.20, 0.12), tunic=(0.24, 0.36, 0.20),
                   sleeves=(0.20, 0.30, 0.17), trousers=(0.33, 0.25, 0.17), boots=(0.20, 0.14, 0.10),
                   belt=(0.16, 0.11, 0.08), hood=(0.20, 0.31, 0.17), hood_down=True, bracers=(0.30, 0.20, 0.13),
                   quiver=True, stubble=(0.24, 0.19, 0.16), brows=1.75, edgy=True, knife=True, eyes=(0.30, 0.40, 0.26), eye_size=1.25,
                   file="models/ranger.glb"),
    "ranger_f": dict(skin=(0.88, 0.68, 0.55), hair=(0.34, 0.21, 0.11), tunic=(0.24, 0.36, 0.20),
                     sleeves=(0.20, 0.30, 0.17), trousers=(0.33, 0.25, 0.17), boots=(0.20, 0.14, 0.10),
                     belt=(0.16, 0.11, 0.08), hood=(0.20, 0.31, 0.17), hood_down=True, bracers=(0.30, 0.20, 0.13),
                     quiver=True, ponytail=True, edgy=True, knife=True, build=0.92, eyes=(0.30, 0.40, 0.26), eye_size=1.25,
                     file="models/ranger_f.glb"),
    # Garrick: a black beard, a dark green cloak, an axe on his belt and the quiver on his back
    "hunter": dict(skin=(0.82, 0.62, 0.50), hair=(0.11, 0.10, 0.09), tunic=(0.44, 0.32, 0.20),
                   sleeves=(0.52, 0.47, 0.38), trousers=(0.27, 0.26, 0.22), boots=(0.19, 0.14, 0.10),
                   belt=(0.14, 0.10, 0.08), beard=(0.08, 0.07, 0.07), hat=(0.26, 0.34, 0.20),
                   bracers=(0.26, 0.18, 0.12), quiver=True, cloak=(0.15, 0.26, 0.16), belt_axe=True,
                  eyes=(0.26, 0.18, 0.11), eye_size=1.25, file="models/garrick.glb"),
    # Mira: a long light brown skirt, a dark green cloak, black boots, a knife on her belt, a necklace with a
    # violet stone, a bag over her shoulder with herbs looking out of it, long red hair hanging loose
    "herbalist": dict(skin=(0.90, 0.72, 0.60), hair=(0.58, 0.20, 0.08), tunic=(0.78, 0.72, 0.60),
                      sleeves=(0.80, 0.75, 0.64), trousers=(0.64, 0.52, 0.38), boots=(0.07, 0.07, 0.07),
                      belt=(0.36, 0.22, 0.12), robe=True, skirt=(0.66, 0.53, 0.38), hair_loose=True,
                      cloak=(0.15, 0.29, 0.18), knife=True, necklace=(0.52, 0.22, 0.72), bag=(0.50, 0.38, 0.24),
                      build=0.92, eyes=(0.30, 0.46, 0.28), eye_size=1.25, file="models/mira.glb"),
    # Lilly, Mira's and Garrick's daughter: brown trousers and boots, a dark red tunic, a fox fur vest, a
    # knife and a pouch on her belt, long red hair bound into a tail
    "lilly": dict(skin=(0.92, 0.75, 0.63), hair=(0.62, 0.22, 0.09), tunic=(0.44, 0.10, 0.10),
                  sleeves=(0.40, 0.09, 0.09), trousers=(0.36, 0.25, 0.15), boots=(0.30, 0.20, 0.12),
                  belt=(0.20, 0.13, 0.08), vest=(0.72, 0.38, 0.15), knife=True, ponytail=True, short_tunic=True,
                  quiver=True, build=0.88,
                  eyes=(0.28, 0.46, 0.26), eye_size=1.25, file="models/lilly.glb"),
    "elder": dict(skin=(0.78, 0.61, 0.50), hair=(0.88, 0.87, 0.85), tunic=(0.33, 0.30, 0.20),
                  sleeves=(0.46, 0.40, 0.29), trousers=(0.26, 0.23, 0.18), boots=(0.20, 0.14, 0.10),
                  belt=(0.16, 0.11, 0.08), beard=(0.90, 0.89, 0.87), bracers=(0.24, 0.17, 0.11), build=1.05,
                  eyes=(0.40, 0.50, 0.58), eye_size=1.25, file="models/oswin.glb"),
    "stranger": dict(skin=(0.80, 0.64, 0.53), hair=(0.60, 0.59, 0.58), tunic=(0.17, 0.16, 0.20),
                     sleeves=(0.15, 0.14, 0.18), trousers=(0.14, 0.13, 0.15), boots=(0.13, 0.11, 0.10),
                     belt=(0.30, 0.22, 0.12), hood=(0.15, 0.14, 0.18), beard=(0.72, 0.71, 0.70), robe=True),
    "orc": dict(skin=(0.42, 0.50, 0.34), hair=(0.08, 0.08, 0.07), tunic=(0.31, 0.32, 0.35),
                sleeves=(0.42, 0.50, 0.34), trousers=(0.22, 0.19, 0.16), boots=(0.12, 0.10, 0.09),
                belt=(0.36, 0.24, 0.12), mask=None, bracers=(0.33, 0.34, 0.37), helmet=True, tusks=True, build=1.24),
    # the orc brute (the user's wish, 2026-12-06): the biggest of them, in heavy iron: a cuirass with a ridge,
    # great spiked pauldrons, a gorget, a mail skirt and mail sleeves, greaves with knee cops, iron bracers,
    # and a heavy helmet with cheek guards and a spiked comb (his jagged sword and his shield: see npc.py)
    "orc_brute": dict(skin=(0.36, 0.44, 0.29), hair=(0.07, 0.07, 0.06), tunic=(0.20, 0.19, 0.20),
                      sleeves=(0.33, 0.34, 0.36), skirt=(0.31, 0.32, 0.34), trousers=(0.17, 0.15, 0.13),
                      boots=(0.11, 0.09, 0.08), belt=(0.24, 0.16, 0.09), mask=None, bracers=(0.30, 0.31, 0.33),
                      armor=(0.29, 0.30, 0.33), plate=(0.29, 0.30, 0.33), helmet=True, tusks=True, build=1.34),
    "orc_archer": dict(skin=(0.46, 0.52, 0.36), hair=(0.08, 0.08, 0.07), tunic=(0.27, 0.24, 0.19),
                       sleeves=(0.30, 0.31, 0.34), trousers=(0.21, 0.19, 0.16), boots=(0.12, 0.10, 0.09),
                       belt=(0.14, 0.11, 0.09), mask=None, bracers=(0.33, 0.34, 0.37), helmet=True, tusks=True,
                       quiver=True, build=1.14),
    # Rayna, the scout: black boots, brown trousers, a dark blue tunic under dark brown leather armour with
    # guards on the shoulders, brown gloves, a blue scarf round the neck, fair hair to below the shoulders,
    # blue eyes, a scar on the left cheek; a bedroll slung over her shoulder, a pouch and a knife on her belt
    "scout": dict(skin=(0.88, 0.70, 0.58), hair=(0.86, 0.72, 0.44), tunic=(0.13, 0.17, 0.32),
                  sleeves=(0.13, 0.17, 0.32), trousers=(0.36, 0.25, 0.15), boots=(0.07, 0.07, 0.07),
                  belt=(0.20, 0.13, 0.08), long_hair=True, build=0.92, eyes=(0.22, 0.42, 0.78),
                  gloves=(0.36, 0.24, 0.14), armor=(0.25, 0.16, 0.10), scar=True, bedroll=(0.45, 0.40, 0.33),
                  eye_size=1.25,
                  scout_knife=True, scabbard=True, bracers=(0.25, 0.16, 0.10), scarf=(0.20, 0.36, 0.64), detail=True,
                  seed=11, file="models/rayna.glb"),
    # Nareen, Rayna's companion on the scout: dressed and armed alike, with black hair, a light brown
    # face and dark brown eyes (and no scar)
    "scout2": dict(skin=(0.80, 0.60, 0.45), hair=(0.075, 0.065, 0.065), tunic=(0.13, 0.17, 0.32),
                   sleeves=(0.13, 0.17, 0.32), trousers=(0.36, 0.25, 0.15), boots=(0.07, 0.07, 0.07),
                   belt=(0.20, 0.13, 0.08), long_hair=True, build=0.92, eyes=(0.30, 0.19, 0.10),
                   gloves=(0.36, 0.24, 0.14), armor=(0.25, 0.16, 0.10), bedroll=(0.45, 0.40, 0.33),
                   eye_size=1.25,
                   scout_knife=True, scabbard=True, bracers=(0.25, 0.16, 0.10), scarf=(0.20, 0.36, 0.64), detail=True,
                   seed=23, file="models/nareen.glb"),
    # the farm east of the fields (the user's wish): brown-skinned folk (a little lighter, the user's wish too).
    # Amara keeps the kitchen: a long dress of a deep madder red with an apron, black hair loose down to her hips
    "farmwife": dict(skin=(0.3825, 0.259, 0.183), hair=(0.05, 0.045, 0.045), tunic=(0.56, 0.24, 0.15),
                     sleeves=(0.58, 0.27, 0.17), trousers=(0.40, 0.26, 0.16), boots=(0.20, 0.14, 0.10),
                     belt=(0.80, 0.76, 0.66), robe=True, skirt=(0.46, 0.20, 0.13), hair_hips=True,
                     apron=(0.86, 0.83, 0.74), eyes=(0.30, 0.19, 0.10), build=0.92,
                     eye_size=1.25, file="models/amara.glb"),
    # Bram, the farmer: bald, a wide-brimmed hat of felt, a linen shirt with rolled sleeves, braces
    "farmer": dict(skin=(0.361, 0.2465, 0.170), hair=(0.06, 0.05, 0.05), tunic=(0.80, 0.76, 0.64),
                   sleeves=(0.80, 0.76, 0.64), trousers=(0.34, 0.27, 0.18), boots=(0.22, 0.16, 0.11),
                   belt=(0.30, 0.20, 0.12), bald=True, hat=(0.30, 0.24, 0.17), hat_style="brim",
                   short_tunic=True, braces=(0.28, 0.20, 0.12), eyes=(0.26, 0.17, 0.09), build=1.06,
                   eye_size=1.25, file="models/bram.glb"),
    # Tiko, their son: short black hair under a straw hat, a blue-grey shirt
    "farmboy": dict(skin=(0.374, 0.255, 0.1785), hair=(0.04, 0.035, 0.035), tunic=(0.42, 0.50, 0.58),
                    sleeves=(0.42, 0.50, 0.58), trousers=(0.36, 0.30, 0.22), boots=(0.24, 0.17, 0.11),
                    belt=(0.30, 0.20, 0.12), hat=(0.88, 0.76, 0.46), hat_style="straw", short_tunic=True,
                    eyes=(0.28, 0.18, 0.10), build=0.88, eye_size=1.25, file="models/tiko.glb"),
    # Selene, the witch in the wood (in her thirties): long black curly hair, a dark violet dress to the
    # ankles, black boots, a black belt and a black cloak, a red stone in gold on a golden chain; grey-green eyes
    "witch": dict(skin=(0.86, 0.66, 0.54), necklace=(0.62, 0.05, 0.07), gold=True, hair=(0.035, 0.03, 0.035), tunic=(0.21, 0.08, 0.27),
                  sleeves=(0.19, 0.075, 0.25), trousers=(0.17, 0.065, 0.22), boots=(0.045, 0.04, 0.045),
                  belt=(0.05, 0.045, 0.05), robe=True, skirt=(0.185, 0.07, 0.245), curls=True,
                  cloak=(0.05, 0.045, 0.055), eyes=(0.36, 0.46, 0.40), build=0.92, eye_size=1.25,
                  file="models/selene.glb"),
    "bandit": dict(skin=(0.78, 0.60, 0.48), hair=(0.12, 0.10, 0.09), tunic=(0.22, 0.20, 0.19),
                   sleeves=(0.30, 0.24, 0.20), trousers=(0.20, 0.18, 0.16), boots=(0.12, 0.10, 0.09),
                   belt=(0.32, 0.12, 0.10), hood=(0.17, 0.15, 0.15), mask=(0.34, 0.10, 0.09),
                   bracers=(0.14, 0.12, 0.11), eye_size=1.25, file="models/bandit.glb"),
    "bandit_archer": dict(skin=(0.45, 0.31, 0.22), hair=(0.07, 0.06, 0.05), tunic=(0.30, 0.26, 0.20),
                          sleeves=(0.24, 0.22, 0.19), trousers=(0.22, 0.20, 0.17), boots=(0.13, 0.10, 0.09),
                          belt=(0.12, 0.10, 0.09), hood=(0.26, 0.22, 0.17), mask=(0.16, 0.16, 0.17),
                          bracers=(0.14, 0.12, 0.11), quiver=True, build=0.96, eye_size=1.25,
                          file="models/bandit_archer.glb"),
    "bandit_brute": dict(skin=(0.74, 0.56, 0.45), hair=(0.10, 0.09, 0.08), tunic=(0.28, 0.17, 0.13),
                         sleeves=(0.74, 0.56, 0.45), trousers=(0.18, 0.17, 0.16), boots=(0.11, 0.09, 0.08),
                         belt=(0.10, 0.09, 0.08), beard=(0.11, 0.10, 0.09), mask=None, bracers=(0.12, 0.11, 0.10),
                         helmet=True,
                         build=1.12, eye_size=1.25, file="models/bandit_brute.glb"),
    # Bjorn, the barbarian (the user's wish, 2026-12-06): big and muscular, bald, a short black beard, a tattoo
    # over the left side of his face up on to his scalp and on both arms; a grey tunic with short sleeves to show
    # his arms, a fur round his waist, a fur vest open over the tunic, leather guards on the forearms, brown
    # trousers, big brown boots, a knife on his belt (his battle axe and his round shield are added by the game)
    "barbarian": dict(skin=(0.80, 0.60, 0.47), hair=(0.08, 0.07, 0.07), tunic=(0.40, 0.40, 0.39),
                      sleeves=(0.40, 0.40, 0.39), trousers=(0.34, 0.23, 0.13), boots=(0.33, 0.20, 0.10),
                      belt=(0.17, 0.11, 0.07), beard=(0.07, 0.06, 0.06), bracers=(0.24, 0.16, 0.10),
                      vest=(0.30, 0.22, 0.15), hem=(0.24, 0.18, 0.12), fur_skirt=(0.44, 0.38, 0.30), tattoo=(0.10, 0.14, 0.22),
                      short_sleeves=True, short_tunic=True, big_boots=True, knife=True, bald=True, edgy=True,
                      fierce=True, brows=1.6,
                      build=1.16, eyes=(0.30, 0.48, 0.62), eye_size=1.35, iris=0.87, eye_turn=14.0, file="models/bjorn.glb"),
}


# ====================================================================== mesh
def _c(rgb, k=1.0):
    return (rgb[0] * k, rgb[1] * k, rgb[2] * k, 1.0)


def _weight_split(mesh, j_low, j_high, z_split, band):
    """Vertices below z_split follow j_low, above j_high, blended across +-band."""
    z = mesh.pos[:, 2]
    t = np.clip((z - (z_split - band)) / (2.0 * band), 0.0, 1.0)
    t = t * t * (3.0 - 2.0 * t)
    mesh.skin[:, 0] = j_high
    mesh.skin[:, 1] = j_low
    mesh.skin[:, 2] = t
    return mesh


def _limb(rings, x_fn, colors, segs=9, cap_top=True):
    """Tube through rings (z, rx, ry) from the top down, centred on x_fn(z)."""
    pts = [(x_fn(z), yoff, z) for z, rx, ry, yoff in rings]
    radii = [(rx, ry) for z, rx, ry, yoff in rings]
    return tube(pts, radii, segs=segs, cap_start=cap_top, ring_colors=colors, frame_x=(1.0, 0.0, 0.0))


def _cloak(color, robe):
    """A cloak hanging from the shoulders: round the back and the sides, open in front, down to the calves
    (to the ankles over a long skirt). Its top goes with the chest, its hem with the hips."""
    rows = [(1.53, 0.110, 0.090), (1.47, 0.205, 0.135), (1.36, 0.235, 0.160), (1.10, 0.245, 0.180),
            (0.80, 0.270, 0.215), (0.32 if robe else 0.50, 0.300, 0.245)]
    arc = np.radians(np.linspace(150.0, 390.0, 15))     # from the left front, round the back, to the right front
    pos, col = [], []
    for k, (z, rx, ry) in enumerate(rows):
        shade = 1.0 - 0.10 * k / (len(rows) - 1)
        for a in arc:
            pos.append((math.cos(a) * rx, math.sin(a) * ry - 0.012, z))
            col.append((color[0] * shade, color[1] * shade, color[2] * shade, 1.0))
    m = len(arc)
    tri = []
    for k in range(len(rows) - 1):
        for j in range(m - 1):
            a0, b0 = k * m + j, k * m + j + 1
            a1, b1 = a0 + m, b0 + m
            tri += [(a0, a1, b0), (b0, a1, b1)]
    mesh = Mesh()
    pos = np.array(pos, dtype=np.float32)
    mesh.add(pos, np.zeros_like(pos), None, np.array(tri, dtype=np.uint32), np.array(col, dtype=np.float32))
    mesh.smooth_shade(weld=False)
    inner = mesh.copy().flip()
    inner.tint((0.62, 0.62, 0.62))
    mesh.add_mesh(inner)
    mesh.add_mesh(ellipsoid(0.022, 0.012, 0.022, 6, 4, (0.70, 0.58, 0.28, 1.0), (0.0, 0.112, 1.47)))   # the clasp
    _weight_split(mesh, PELVIS, CHEST, 1.13, 0.20)
    return mesh


def _quiver_on_back():
    """The quiver on the back with its strap across the chest, carried by the chest."""
    from .personfile import read_static
    q = read_static("models/quiver.glb") or _quiver_code()      # (made in Blender: tools/models/quiver.py)
    q.transform(mat_chain(mat_translate(0.04, -0.158, 1.05), mat_rot_y(-24.0), mat_rot_x(-6.0)))
    strap = tube([(0.14, 0.11, 1.10), (0.02, 0.135, 1.30), (-0.13, 0.10, 1.44), (-0.15, -0.06, 1.47),
                  (-0.02, -0.13, 1.36), (0.10, -0.125, 1.16), (0.15, 0.0, 1.07), (0.14, 0.11, 1.10)],
                 [0.016] * 8, segs=4, color=(0.24, 0.16, 0.10, 1.0))
    q.add_mesh(strap)
    q.set_skin(CHEST)
    return q


def _quiver_code():
    """The quiver built in code (when models/quiver.glb is missing): its base at the origin, along +Z."""
    q = cylinder(0.052, 0.058, 0.50, 8, cap_bottom=True, cap_top=True, color=(0.30, 0.20, 0.12, 1.0))
    for k in range(4):
        a = k * 1.7
        shaft = cylinder(0.006, 0.006, 0.20, 4, color=(0.78, 0.70, 0.52, 1.0), z0=0.46)
        shaft.translate(math.cos(a) * 0.022, math.sin(a) * 0.022, 0.0)
        q.add_mesh(shaft)
        fl = box(0.004, 0.035, 0.09, (math.cos(a) * 0.022, math.sin(a) * 0.022, 0.61),
                 (0.82, 0.80, 0.76, 1.0) if k % 2 else (0.60, 0.20, 0.16, 1.0))
        q.add_mesh(fl)
    return q


def build_humanoid(look):
    """Returns {"body": Mesh, "head": Mesh, "arms": Mesh} in the bind pose: from the look's model file when it
    names one and the file is there (personfile.py), else built here."""
    if look.get("file"):
        from .personfile import load
        parts = load(look["file"], J)
        if parts is not None:
            if look.get("quiver"):                  # (the quiver is not in the person's file)
                parts["body"].add_mesh(_quiver_on_back())
            return parts
    skin = look["skin"]
    tunic = look["tunic"]
    sleeves = look.get("sleeves", tunic)
    trousers = look["trousers"]
    boots = look["boots"]
    belt = look["belt"]
    hair = look["hair"]
    robe = look.get("robe", False)
    detail = look.get("detail", False)          # drawn in detail (figure.py): finer, and with more on it

    def segs(n):
        return int(round(n * 1.7)) if detail else n

    def mat(mesh, kind):
        """What a part is made of, for the patterns the shader lays on a person drawn in detail."""
        if detail:
            fig.mat(mesh, kind)
        return mesh

    body = Mesh()
    head = Mesh()
    arms = Mesh()

    # ---------------- legs and feet
    for s, thigh, shin, foot in ((-1.0, THIGH_L, SHIN_L, FOOT_L), (1.0, THIGH_R, SHIN_R, FOOT_R)):
        def xf(z, s=s):
            return s * (0.105 - 0.005 * clamp((z - 0.51) / 0.43, 0.0, 1.0))
        tro = _c(trousers)
        boo = _c(boots)
        rings = [(0.99, 0.086, 0.094, 0.0), (0.87, 0.087, 0.093, 0.0), (0.70, 0.074, 0.080, 0.0),
                 (0.56, 0.060, 0.064, 0.005), (0.51, 0.058, 0.062, 0.008), (0.44, 0.058, 0.065, 0.0),
                 (0.37, 0.060, 0.070, -0.012), (0.345, 0.058, 0.066, -0.010)]
        cols = [tro] * len(rings)
        leg = mat(_limb(rings, xf, cols, segs=segs(9)), "cloth")
        rings2 = [(0.35, 0.064, 0.072, -0.010), (0.33, 0.063, 0.071, -0.010), (0.20, 0.052, 0.057, -0.004),
                  (0.11, 0.046, 0.050, 0.0), (0.05, 0.047, 0.052, 0.0)]
        boot = mat(_limb(rings2, xf, [boo] * len(rings2), segs=segs(9), cap_top=True), "leather")
        leg.add_mesh(boot)
        z = leg.pos[:, 2]
        upper = z > 0.30
        t_knee = np.clip((z - (0.51 - 0.07)) / 0.14, 0.0, 1.0)
        t_knee = t_knee * t_knee * (3.0 - 2.0 * t_knee)
        t_ank = np.clip((z - (0.09 - 0.035)) / 0.07, 0.0, 1.0)
        leg.skin[:, 0] = np.where(upper, thigh, shin)
        leg.skin[:, 1] = np.where(upper, shin, foot)
        leg.skin[:, 2] = np.where(upper, t_knee, t_ank)
        body.add_mesh(leg)
        x = s * 0.105
        ft = tube([(x, -0.068, 0.046), (x, -0.01, 0.050), (x, 0.085, 0.046), (x + s * 0.004, 0.165, 0.036),
                   (x + s * 0.006, 0.215, 0.028)],
                  [(0.040, 0.040), (0.047, 0.049), (0.050, 0.043), (0.048, 0.033), (0.032, 0.022)],
                  segs=segs(8), cap_start=True, cap_end=True, color=_c(boots, 0.9))
        mat(ft, "leather")
        ft.set_skin(foot)
        body.add_mesh(ft)

    # ---------------- torso
    tun = _c(tunic)
    rings = [(0.90, 0.150, 0.105), (0.96, 0.168, 0.118), (1.04, 0.160, 0.112), (1.12, 0.150, 0.106),
             (1.24, 0.170, 0.118), (1.36, 0.190, 0.128), (1.44, 0.192, 0.116), (1.495, 0.120, 0.090),
             (1.53, 0.064, 0.062)]
    torso = tube([(0.0, 0.004 if z > 1.2 else 0.0, z) for z, rx, ry in rings], [(rx, ry) for z, rx, ry in rings],
                 segs=segs(12), cap_start=True, cap_end=True, color=tun, frame_x=(1.0, 0.0, 0.0))
    mat(torso, "cloth")
    _weight_split(torso, PELVIS, CHEST, 1.13, 0.10)
    body.add_mesh(torso)

    # ---------------- the tunic's skirt (or a long robe)
    if robe:
        srings = [(1.05, 0.166, 0.118), (0.92, 0.200, 0.150), (0.70, 0.235, 0.185), (0.45, 0.262, 0.215),
                  (0.16, 0.285, 0.240)]
    elif look.get("short_tunic"):                   # (to the middle of the thigh: the trousers show)
        srings = [(1.05, 0.166, 0.118), (0.92, 0.196, 0.142), (0.79, 0.214, 0.158)]
    else:
        srings = [(1.05, 0.166, 0.118), (0.92, 0.196, 0.142), (0.76, 0.218, 0.162), (0.61, 0.232, 0.176)]
    scol = [_c(look.get("skirt", tunic), 1.0 - 0.10 * i / (len(srings) - 1)) for i in range(len(srings))]
    skirt = tube([(0.0, 0.0, z) for z, rx, ry in srings], [(rx, ry) for z, rx, ry in srings], segs=segs(14),
                 ring_colors=scol, frame_x=(1.0, 0.0, 0.0))
    mat(skirt, "cloth")
    inner = skirt.copy().flip()
    inner.tint((0.55, 0.55, 0.55))
    skirt.add_mesh(inner)
    z = skirt.pos[:, 2]
    x = skirt.pos[:, 0]
    w_leg = np.clip((1.0 - z) / 0.42, 0.0, 1.0) * (0.72 if robe else 0.62)
    w_leg *= np.clip(np.abs(x) / 0.08, 0.0, 1.0)
    low = z < 0.50
    skirt.skin[:, 0] = PELVIS
    skirt.skin[:, 1] = np.where(x < 0.0, np.where(low, SHIN_L, THIGH_L), np.where(low, SHIN_R, THIGH_R))
    skirt.skin[:, 2] = 1.0 - w_leg
    body.add_mesh(skirt)

    # ---------------- a fur vest over the tunic
    vest = look.get("vest")
    if vest:
        vr = [(1.00, 0.170, 0.122), (1.10, 0.160, 0.116), (1.24, 0.180, 0.126), (1.36, 0.200, 0.136), (1.45, 0.200, 0.124)]
        vcol = [_c(vest, 0.86 + 0.14 * ((k * 7) % 3) / 2.0) for k in range(len(vr))]
        v = tube([(0.0, 0.004 if z > 1.2 else 0.0, z) for z, rx, ry in vr], [(rx, ry) for z, rx, ry in vr], segs=12,
                 ring_colors=vcol, frame_x=(1.0, 0.0, 0.0))
        for z, rx, ry in (vr[0], vr[-1]):           # pale fur at the hems
            v.add_mesh(tube([(0.0, 0.0, z - 0.012), (0.0, 0.0, z + 0.012)], [(rx + 0.012, ry + 0.012)] * 2, segs=12,
                            color=(0.92, 0.86, 0.76, 1.0), frame_x=(1.0, 0.0, 0.0)))
        _weight_split(v, PELVIS, CHEST, 1.13, 0.10)
        body.add_mesh(v)

    # ---------------- a cloak from the shoulders down to the calves, open in front
    cloak = look.get("cloak")
    if cloak:
        body.add_mesh(_cloak(cloak, robe))

    # ---------------- belt
    b = tube([(0, 0, 1.005), (0, 0, 1.075)], [(0.173, 0.125), (0.168, 0.121)], segs=segs(14), color=_c(belt),
             frame_x=(1.0, 0.0, 0.0))
    mat(b, "leather")
    b.set_skin(PELVIS)
    body.add_mesh(b)
    buckle = box(0.05, 0.012, 0.05, (0.0, 0.125, 1.04), (0.62, 0.52, 0.26, 1.0))
    buckle.set_skin(PELVIS)
    body.add_mesh(buckle)
    pouch = box(0.085, 0.05, 0.10, (0.135, 0.085, 0.975), _c(belt, 1.25))
    mat(pouch, "leather")
    pouch.set_skin(PELVIS)
    body.add_mesh(pouch)
    if look.get("knife"):                           # a knife in its sheath, on the left hip
        kn = box(0.034, 0.022, 0.15, (0.0, 0.0, -0.075), (0.16, 0.11, 0.07, 1.0))
        kn.add_mesh(cylinder(0.013, 0.012, 0.085, 6, cap_bottom=True, cap_top=True, color=(0.30, 0.20, 0.12, 1.0)))
        kn.add_mesh(box(0.05, 0.016, 0.012, (0.0, 0.0, 0.0), (0.55, 0.52, 0.46, 1.0)))
        kn.transform(mat_chain(mat_translate(-0.150, 0.075, 1.02), mat_rot_y(-14.0)))
        kn.set_skin(PELVIS)
        body.add_mesh(kn)
    if look.get("belt_axe"):                        # an axe through a loop of the belt, on the right hip
        ax = tube([(0.0, 0.0, 0.08), (0.0, 0.0, -0.42)], [0.014, 0.012], segs=6, cap_start=True, cap_end=True,
                  color=(0.42, 0.29, 0.17, 1.0))
        ax.add_mesh(box(0.02, 0.13, 0.07, (0.0, 0.055, 0.06), (0.50, 0.51, 0.54, 1.0)))
        ax.add_mesh(box(0.012, 0.03, 0.10, (0.0, 0.125, 0.06), (0.66, 0.67, 0.70, 1.0)))       # the edge
        ax.transform(mat_chain(mat_translate(0.180, 0.030, 1.03), mat_rot_y(10.0)))
        ax.set_skin(PELVIS)
        body.add_mesh(ax)
    bag = look.get("bag")
    if bag:                                         # a bag on the right hip, its strap over the left shoulder
        bg = box(0.17, 0.075, 0.15, (0.0, 0.0, 0.0), _c(bag))
        bg.add_mesh(box(0.175, 0.08, 0.04, (0.0, 0.0, 0.065), _c(bag, 0.8)))
        for hx, hy, hz, c in ((-0.05, 0.0, 0.11, (0.30, 0.50, 0.20)), (0.0, 0.01, 0.13, (0.38, 0.58, 0.24)),
                              (0.05, -0.01, 0.10, (0.26, 0.44, 0.18)), (0.025, 0.012, 0.12, (0.85, 0.82, 0.70))):
            bg.add_mesh(ellipsoid(0.014, 0.010, 0.05, 5, 4, (c[0], c[1], c[2], 1.0), (hx, hy, hz)))      # herbs
        bg.transform(mat_translate(0.215, 0.02, 0.93))
        bg.set_skin(PELVIS)
        body.add_mesh(bg)
        st = tube([(0.20, 0.03, 1.00), (0.17, 0.12, 1.22), (0.02, 0.145, 1.36), (-0.14, 0.10, 1.47), (-0.17, -0.04, 1.47),
                   (-0.05, -0.13, 1.34), (0.12, -0.10, 1.12), (0.20, 0.0, 1.00)], [0.014] * 8, segs=4, color=_c(bag, 0.7))
        st.set_skin(CHEST)
        body.add_mesh(st)
    if look.get("scout_knife"):
        # a knife in its sheath on the right hip, behind the pouch
        kx, ky = 0.150, -0.075
        kn = box(0.024, 0.040, 0.15, (kx, ky, 0.955), _c(belt, 0.8))
        kn.add_mesh(tube([(kx, ky, 1.03), (kx, ky, 1.12)], [0.012, 0.011], segs=6, color=(0.32, 0.22, 0.14, 1.0)))
        kn.add_mesh(box(0.012, 0.05, 0.012, (kx, ky, 1.034), (0.40, 0.40, 0.42, 1.0)))
        mat(kn, "leather")
        kn.set_skin(PELVIS)
        body.add_mesh(kn)
    if look.get("scabbard"):
        # the sword's scabbard on the left hip, hanging down and a little back (the sword sits in it
        # while it is not drawn: see Scout in npc.py)
        sb = tube([(-0.215, 0.008, 0.995), (-0.215, -0.083, 0.19)], [(0.011, 0.030), (0.009, 0.022)], segs=6,
                  cap_end=True, color=_c(belt, 0.85), frame_x=(1.0, 0.0, 0.0))
        sb.add_mesh(tube([(-0.215, 0.008, 1.00), (-0.215, -0.001, 0.92)], [(0.014, 0.034)] * 2, segs=6,
                         color=(0.40, 0.36, 0.30, 1.0), frame_x=(1.0, 0.0, 0.0)))        # the throat, in iron
        mat(sb, "leather")
        sb.set_skin(PELVIS)
        body.add_mesh(sb)
    armor = look.get("armor")
    if armor:
        # a cuirass of boiled leather over the tunic, with a darker edge
        arings = [(1.02, 0.176, 0.128), (1.12, 0.162, 0.118), (1.24, 0.182, 0.130), (1.36, 0.202, 0.140),
                  (1.44, 0.200, 0.128), (1.475, 0.150, 0.104)]
        acol = [_c(armor, 0.8)] + [_c(armor)] * (len(arings) - 2) + [_c(armor, 0.8)]
        cu = tube([(0.0, 0.004 if z > 1.2 else 0.0, z) for z, rx, ry in arings], [(rx, ry) for z, rx, ry in arings],
                  segs=segs(12), ring_colors=acol, frame_x=(1.0, 0.0, 0.0))
        mat(cu, "leather")
        _weight_split(cu, PELVIS, CHEST, 1.13, 0.10)
        body.add_mesh(cu)
        for k in range(3):                          # laced up the front
            lace = box(0.05, 0.008, 0.008, (0.0, 0.148, 1.16 + k * 0.08), (0.12, 0.08, 0.05, 1.0))
            lace.set_skin(CHEST)
            body.add_mesh(lace)
    roll = look.get("bedroll")
    if roll:
        # a rolled blanket slung across the back from the right shoulder to the left hip, on a strap
        br = tube([(0.17, -0.15, 1.44), (0.0, -0.18, 1.25), (-0.17, -0.165, 1.06)], [0.064, 0.068, 0.064], segs=segs(10),
                  cap_start=True, cap_end=True, color=_c(roll))
        for t in (0.18, 0.82):                      # two ties round the roll
            x, y, z = 0.17 - 0.34 * t, -0.15 - 0.03 * math.sin(t * math.pi) - 0.015 * t, 1.44 - 0.38 * t
            br.add_mesh(tube([(x + 0.02, y, z + 0.02), (x - 0.02, y, z - 0.02)], [0.070, 0.070], segs=10,
                             color=_c(belt, 0.9)))
        br.add_mesh(tube([(0.17, -0.12, 1.47), (0.12, 0.10, 1.40), (0.0, 0.150, 1.25), (-0.12, 0.13, 1.10),
                          (-0.17, -0.10, 1.04)], [0.014] * 5, segs=4, color=_c(belt, 0.9)))
        mat(br, "wool")
        _weight_split(br, PELVIS, CHEST, 1.13, 0.10)
        body.add_mesh(br)

    plate = look.get("plate")
    if plate:
        iron, hi = _c(plate), _c(plate, 1.35)
        for s, thigh, shin in ((-1.0, THIGH_L, SHIN_L), (1.0, THIGH_R, SHIN_R)):
            x = s * 0.103
            gr = _limb([(0.475, 0.068, 0.076, -0.002), (0.37, 0.068, 0.080, -0.010), (0.22, 0.060, 0.068, -0.004),
                        (0.125, 0.056, 0.060, 0.0)], lambda z, x=x: x, [hi, iron, iron, _c(plate, 0.8)], segs=segs(9),
                       cap_top=False)
            gr.set_skin(shin)
            body.add_mesh(gr)
            cop = ellipsoid(0.052, 0.034, 0.058, 9, 6, hi, (x, 0.050, 0.515))       # the knee cop
            cop.add_mesh(ellipsoid(0.014, 0.012, 0.014, 6, 4, _c(plate, 0.7), (x, 0.084, 0.515)))
            cop.skin[:, 0] = shin
            cop.skin[:, 1] = thigh
            cop.skin[:, 2] = 0.5
            body.add_mesh(cop)
        ridge = tube([(0.0, 0.124, 1.04), (0.0, 0.132, 1.20), (0.0, 0.150, 1.36), (0.0, 0.140, 1.44)],
                     [0.012, 0.013, 0.013, 0.010], segs=6, color=hi)
        _weight_split(ridge, PELVIS, CHEST, 1.13, 0.10)
        body.add_mesh(ridge)
        for z, rx, ry in ((1.03, 0.178, 0.130), (1.465, 0.180, 0.118)):    # a rolled rim at its hem and its neck
            rim = tube([(0.0, 0.0, z - 0.012), (0.0, 0.0, z + 0.012)], [(rx + 0.008, ry + 0.008)] * 2, segs=segs(14),
                       color=_c(plate, 0.75), frame_x=(1.0, 0.0, 0.0))
            _weight_split(rim, PELVIS, CHEST, 1.13, 0.10)
            body.add_mesh(rim)
        gorget = tube([(0.0, 0.004, 1.45), (0.0, 0.006, 1.535)], [(0.112, 0.094), (0.074, 0.070)], segs=segs(12),
                      color=iron, frame_x=(1.0, 0.0, 0.0))
        gorget.set_skin(CHEST)
        body.add_mesh(gorget)

    # ---------------- neck
    neck = mat(tube([(0, 0.004, 1.49), (0, 0.006, 1.60)], [0.056, 0.052], segs=segs(8), color=_c(skin, 0.94)), "skin")
    _weight_split(neck, CHEST, HEAD, 1.545, 0.03)
    collar = Mesh()                 # neck, cowl and scarf: hidden together with the head in first person
    collar.add_mesh(neck)

    # ---------------- a quiver on the back
    if look.get("quiver"):
        body.add_mesh(_quiver_on_back())
    # ---------------- cowl of a hood
    hood = look.get("hood")
    if hood:
        cowl = tube([(0, 0.0, 1.62), (0, 0.0, 1.56), (0, 0.0, 1.48), (0, 0.0, 1.415)],
                    [(0.085, 0.09), (0.12, 0.115), (0.205, 0.14), (0.228, 0.152)], segs=12, color=_c(hood, 0.95),
                    frame_x=(1.0, 0.0, 0.0))
        cowl.set_skin(CHEST)
        collar.add_mesh(cowl)
    neck_lace = look.get("necklace")
    if neck_lace:                                   # a thin cord round the neck, a violet stone on the breast
        cord = []
        for a in np.linspace(0.0, math.tau, 17):
            front = max(0.0, math.sin(a))
            cord.append((math.cos(a) * 0.074, 0.010 + math.sin(a) * 0.072 + 0.035 * front ** 2, 1.50 - 0.075 * front ** 2))
        nl = tube(cord, [0.004] * len(cord), segs=4, color=(0.30, 0.22, 0.14, 1.0))
        nl.add_mesh(ellipsoid(0.016, 0.010, 0.022, 7, 5, (neck_lace[0], neck_lace[1], neck_lace[2], 1.0), (0.0, 0.122, 1.41)))
        nl.set_skin(CHEST)
        collar.add_mesh(nl)
    scarf = look.get("scarf")
    if scarf and detail:
        sc = fig.detailed_scarf(look)
        sc.set_skin(CHEST)
        collar.add_mesh(sc)
    elif scarf:
        sc = tube([(0, 0.0, 1.585), (0, 0.0, 1.53), (0, 0.0, 1.46)], [(0.075, 0.08), (0.10, 0.10), (0.16, 0.125)],
                  segs=10, color=_c(scarf), frame_x=(1.0, 0.0, 0.0))
        sc.set_skin(CHEST)
        collar.add_mesh(sc)

    # ---------------- head
    cz = 1.668
    if detail:
        head.add_mesh(fig.detailed_head(look, cz))
    skull = ellipsoid(0.092, 0.107, 0.122, 12, 9, _c(skin), (0.0, 0.012, cz))
    p = skull.pos
    below = np.clip((cz - p[:, 2]) / 0.122, 0.0, 1.0)
    p[:, 0] *= 1.0 - 0.26 * below ** 1.5            # jaw narrows
    p[:, 1] += 0.012 * below
    skull.smooth_shade(weld=True)
    if not detail:
        head.add_mesh(skull)
        head.add_mesh(ellipsoid(0.015, 0.024, 0.030, 6, 5, _c(skin, 0.95), (0.0, 0.122, cz - 0.016)))  # nose
    for s in ((-1.0, 1.0) if not detail else ()):
        head.add_mesh(ellipsoid(0.015, 0.008, 0.011, 6, 4, (0.94, 0.93, 0.90, 1.0), (s * 0.036, 0.101, cz + 0.022)))
        head.add_mesh(ellipsoid(0.008, 0.006, 0.009, 5, 4, _c(look.get("eyes", (0.10, 0.08, 0.07))),
                                (s * 0.036, 0.107, cz + 0.022)))
        head.add_mesh(box(0.038, 0.012, 0.008, (s * 0.036, 0.105, cz + 0.044), _c(hair, 0.8)))            # brow
        head.add_mesh(ellipsoid(0.012, 0.022, 0.03, 5, 4, _c(skin, 0.92), (s * 0.090, 0.004, cz)))        # ear
    if not detail:
        head.add_mesh(box(0.042, 0.008, 0.007, (0.0, 0.108, cz - 0.058), _c(skin, 0.55)))                 # mouth
    if look.get("scar") and not detail:
        # an old scar down the left cheek, from below the eye towards the jaw
        sc = box(0.0035, 0.008, 0.066, (0.0, 0.0, 0.0), (0.80, 0.52, 0.48, 1.0))
        sc.transform(mat_chain(mat_translate(-0.050, 0.0975, cz - 0.022), mat_rot_z(-34.0), mat_rot_y(-16.0)))
        head.add_mesh(sc)

    def shell(rx, ry, rz, center, color, keep):
        m = ellipsoid(rx, ry, rz, 12, 9, color, center)
        cen = m.pos[m.tri].mean(axis=1)
        m.tri = m.tri[keep(cen)]
        back = m.copy().flip()
        back.tint((0.5, 0.5, 0.5))
        m.add_mesh(back)
        return m

    if hood:
        head.add_mesh(shell(0.114, 0.130, 0.146, (0.0, -0.004, cz + 0.008), _c(hood),
                            lambda c: ~((c[:, 1] > 0.045) & (c[:, 2] < cz + 0.085))))
    elif not detail and not look.get("bald"):
        head.add_mesh(shell(0.099, 0.114, 0.128, (0.0, 0.004, cz + 0.008), _c(hair),
                            lambda c: (c[:, 2] > cz + 0.052) | ((c[:, 1] < 0.012) & (c[:, 2] > cz - 0.075))))
        if look.get("hair_loose"):
            # long hair hanging loose: down the back to between the shoulder blades, and a lock beside each cheek
            lh = tube([(0, -0.070, cz + 0.06), (0, -0.112, cz - 0.08), (0, -0.124, cz - 0.24), (0, -0.112, cz - 0.42),
                       (0, -0.098, cz - 0.50)],
                      [(0.100, 0.050), (0.120, 0.058), (0.118, 0.050), (0.100, 0.038), (0.070, 0.020)], segs=10,
                      cap_end=True, color=_c(hair, 0.95), frame_x=(1.0, 0.0, 0.0))
            head.add_mesh(lh)
            for s_ in (-1.0, 1.0):
                head.add_mesh(tube([(s_ * 0.082, 0.020, cz + 0.02), (s_ * 0.096, 0.012, cz - 0.10), (s_ * 0.100, -0.002, cz - 0.22)],
                                   [(0.024, 0.030), (0.026, 0.032), (0.012, 0.016)], segs=6, cap_end=True,
                                   color=_c(hair, 0.9), frame_x=(1.0, 0.0, 0.0)))
        if look.get("ponytail"):
            # long hair bound into a tail at the back of the head
            head.add_mesh(tube([(0, -0.098, cz - 0.005), (0, -0.112, cz - 0.03)], [0.034, 0.032], segs=8,
                               color=(0.22, 0.14, 0.08, 1.0)))
            head.add_mesh(tube([(0, -0.105, cz - 0.02), (0, -0.140, cz - 0.12), (0, -0.142, cz - 0.26), (0, -0.124, cz - 0.40),
                                (0, -0.110, cz - 0.46)], [0.032, 0.034, 0.028, 0.018, 0.006], segs=8, cap_end=True,
                               color=_c(hair, 0.95)))
        if look.get("long_hair"):
            lh = tube([(0, -0.085, cz + 0.02), (0, -0.115, cz - 0.10), (0, -0.125, cz - 0.24), (0, -0.115, cz - 0.36)],
                      [(0.085, 0.045), (0.095, 0.05), (0.085, 0.045), (0.05, 0.03)], segs=8, cap_end=True,
                      color=_c(hair, 0.95), frame_x=(1.0, 0.0, 0.0))
            head.add_mesh(lh)
    beard = look.get("beard")
    if beard:
        bd = ellipsoid(0.074, 0.062, 0.082, 9, 6, _c(beard), (0.0, 0.070, cz - 0.098))
        head.add_mesh(bd)
        head.add_mesh(box(0.07, 0.018, 0.016, (0.0, 0.112, cz - 0.045), _c(beard)))       # moustache
    if look.get("tusks"):
        for s in (-1.0, 1.0):                               # two tusks from the lower jaw
            head.add_mesh(tube([(s * 0.036, 0.100, cz - 0.082), (s * 0.044, 0.116, cz - 0.050), (s * 0.046, 0.118, cz - 0.022)],
                               [0.011, 0.008, 0.002], segs=5, color=(0.90, 0.87, 0.76, 1.0)))
        head.add_mesh(box(0.11, 0.03, 0.022, (0.0, 0.100, cz + 0.034), _c(skin, 0.85)))      # a heavy brow
    mask = look.get("mask")
    if mask:
        head.add_mesh(shell(0.098, 0.116, 0.070, (0.0, 0.014, cz - 0.060), _c(mask),
                            lambda c: (c[:, 1] > -0.02) & (c[:, 2] < cz - 0.005)))
    if look.get("helmet"):
        # an iron cap with a rim and a nose guard
        iron = (0.46, 0.47, 0.50, 1.0)
        cap = lathe([(0.132, 0.0), (0.128, 0.012), (0.118, 0.014), (0.116, 0.07), (0.095, 0.125), (0.05, 0.158),
                     (0.0, 0.166)], 12, iron)
        cap.transform(mat_translate(0.0, 0.0, cz + 0.035))
        head.add_mesh(cap)
        head.add_mesh(box(0.022, 0.012, 0.10, (0.0, 0.116, cz + 0.0), (0.38, 0.39, 0.42, 1.0)))
        if look.get("plate"):                           # heavy: cheek guards, and a comb with spikes along it
            for s in (-1.0, 1.0):
                ch = box(0.012, 0.085, 0.105, (0.0, 0.0, 0.0), (0.40, 0.41, 0.44, 1.0))
                ch.transform(mat_chain(mat_translate(s * 0.118, 0.040, cz - 0.030), mat_rot_y(s * -10.0)))
                head.add_mesh(ch)
            head.add_mesh(box(0.020, 0.26, 0.030, (0.0, 0.0, cz + 0.190), (0.36, 0.37, 0.40, 1.0)))
            for k, y in enumerate((-0.08, -0.025, 0.03, 0.085)):
                sp = lathe([(0.013, 0.0), (0.0, 0.045 + 0.012 * (k in (1, 2)))], 6, (0.40, 0.41, 0.44, 1.0))
                sp.transform(mat_translate(0.0, y, cz + 0.200))
                head.add_mesh(sp)
    hat = look.get("hat")
    if hat and look.get("hat_style") in ("brim", "straw"):
        # a farmer's hat: a wide brim and a round crown with a band (felt), or wider still and flat (straw)
        straw = look["hat_style"] == "straw"
        rim = 0.25 if straw else 0.215
        crown = [(rim, 0.0), (rim - 0.01, 0.010), (0.112, 0.018), (0.112, 0.018), (0.108, 0.075 if straw else 0.095),
                 (0.090, 0.105 if straw else 0.135), (0.0, 0.112 if straw else 0.145)]
        hm = lathe(crown, 14, _c(hat))
        hm.add_mesh(lathe([(0.112, 0.016), (rim, -0.004)], 14, _c(hat, 0.62)))
        hm.add_mesh(lathe([(0.1135, 0.02), (0.1125, 0.045)], 14, (0.30, 0.18, 0.10, 1.0) if straw else (0.14, 0.11, 0.09, 1.0)))
        if straw:                                       # (the brim a little ragged, and turned down at front)
            p_ = hm.pos
            r_ = np.hypot(p_[:, 0], p_[:, 1])
            out = r_ > 0.15
            p_[out, 2] -= 0.025 * np.clip(p_[out, 1] / rim, 0.0, 1.0)
        hm.transform(mat_chain(mat_translate(0.0, 0.0, cz + (0.075 if look.get("bald") else 0.085)), mat_rot_x(-6.0)))
        head.add_mesh(hm)
    elif hat:
        hm = lathe([(0.185, 0.0), (0.175, 0.012), (0.105, 0.02), (0.105, 0.02), (0.098, 0.07), (0.07, 0.13),
                    (0.02, 0.175), (0.0, 0.18)], 12, _c(hat))
        under = lathe([(0.105, 0.019), (0.185, -0.001)], 12, _c(hat, 0.6))
        hm.add_mesh(under)
        hm.transform(mat_chain(mat_translate(0.0, 0.0, cz + 0.085), mat_rot_x(-9.0)))
        feather = box(0.012, 0.19, 0.045, (0.085, -0.06, cz + 0.16), (0.72, 0.16, 0.12, 1.0))
        feather.transform(mat_chain(mat_translate(0, 0, cz + 0.16), mat_rot_x(28.0), mat_translate(0, 0, -(cz + 0.16))))
        hm.add_mesh(feather)
        head.add_mesh(hm)
    head.set_skin(HEAD)
    head.add_mesh(collar)
    if look.get("hair_hips") and not detail:
        # long hair hanging loose down the back to the hips: with the head at the top, the back below it
        hh = tube([(0, -0.050, cz + 0.105), (0, -0.104, cz + 0.02), (0, -0.128, cz - 0.10), (0, -0.150, 1.43),
                   (0, -0.158, 1.28), (0, -0.166, 1.12), (0, -0.176, 0.98), (0, -0.172, 0.92)],
                  [(0.100, 0.050), (0.118, 0.060), (0.122, 0.052), (0.132, 0.040), (0.128, 0.036), (0.120, 0.034),
                   (0.110, 0.030), (0.060, 0.012)], segs=10, cap_end=True, color=_c(hair, 0.95), frame_x=(1.0, 0.0, 0.0))
        hh.add_mesh(shell(0.101, 0.116, 0.130, (0.0, 0.004, cz + 0.008), _c(hair),
                          lambda c: (c[:, 2] > cz + 0.040) | ((c[:, 1] < 0.020) & (c[:, 2] > cz - 0.085))))
        for s_ in (-1.0, 1.0):                          # a lock in front of each shoulder
            hh.add_mesh(tube([(s_ * 0.084, 0.030, cz + 0.02), (s_ * 0.104, 0.010, cz - 0.12), (s_ * 0.13, 0.02, 1.42),
                              (s_ * 0.12, 0.06, 1.30)], [(0.026, 0.030), (0.030, 0.032), (0.030, 0.026), (0.010, 0.010)],
                             segs=6, cap_end=True, color=_c(hair, 0.9), frame_x=(1.0, 0.0, 0.0)))
        z = hh.pos[:, 2]
        top = z > 1.47
        hh.skin[:, 0] = np.where(top, HEAD, CHEST)
        hh.skin[:, 1] = np.where(top, CHEST, PELVIS)
        hh.skin[:, 2] = np.where(top, np.clip((z - 1.47) / 0.12, 0.0, 1.0), np.clip((z - 1.02) / 0.30, 0.0, 1.0))
        head.add_mesh(hh)
    apron = look.get("apron")
    if apron:
        ap = Mesh()
        ap.add(np.array([(-0.17, 0.0, 1.08), (0.17, 0.0, 1.08), (0.24, 0.0, 0.36), (-0.24, 0.0, 0.36)]),
               np.array([(0.0, 1.0, 0.0)] * 4), None, [(0, 2, 1), (0, 3, 2)], _c(apron))
        ys_ = np.interp(ap.pos[:, 2], [0.36, 0.70, 0.92, 1.08], [0.255, 0.205, 0.165, 0.130])
        ap.pos[:, 1] = ys_
        ap.double_sided()
        ap.set_skin(PELVIS)
        body.add_mesh(ap)
    braces = look.get("braces")
    if braces:
        for s_ in (-1.0, 1.0):
            body.add_mesh(tube([(s_ * 0.085, 0.120, 1.05), (s_ * 0.095, 0.136, 1.30), (s_ * 0.105, 0.11, 1.46),
                                (s_ * 0.08, -0.04, 1.51), (s_ * 0.075, -0.138, 1.30), (s_ * 0.075, -0.123, 1.05)],
                               [0.012] * 6, segs=4, color=_c(braces)).set_skin(CHEST))
    if detail and not hood:
        # the hair: on the head it goes with the head; where it falls on to the back, with the chest
        hm_ = fig.detailed_hair(look, cz, np.random.default_rng(look.get("seed", 5)))
        z = hm_.pos[:, 2]
        hm_.skin[:, 0] = HEAD
        hm_.skin[:, 1] = CHEST
        hm_.skin[:, 2] = np.clip((z - (cz - 0.20)) / 0.12, 0.0, 1.0)
        head.add_mesh(hm_)

    # ---------------- arms and hands
    bracers = look.get("bracers")
    for s, ua, fa, ha in ((-1.0, UARM_L, FARM_L, HAND_L), (1.0, UARM_R, FARM_R, HAND_R)):
        def xf(z, s=s):
            return s * (0.205 + 0.030 * clamp((1.46 - z) / 0.56, 0.0, 1.0))
        slv = _c(sleeves)
        rings = [(1.50, 0.050, 0.054, 0.0), (1.455, 0.066, 0.068, 0.0), (1.33, 0.057, 0.060, 0.0),
                 (1.21, 0.049, 0.052, 0.0), (1.17, 0.047, 0.050, 0.0), (1.12, 0.047, 0.050, 0.0),
                 (1.03, 0.043, 0.046, 0.0), (0.935, 0.035, 0.038, 0.0)]
        cols = [slv] * len(rings)
        arm = mat(_limb(rings, xf, cols, segs=segs(8)), "cloth")
        if bracers:
            br = _limb([(1.10, 0.050, 0.053, 0.0), (1.02, 0.047, 0.050, 0.0), (0.94, 0.039, 0.042, 0.0),
                        (0.925, 0.037, 0.040, 0.0)], xf, [_c(bracers)] * 4, segs=segs(8), cap_top=False)
            mat(br, "leather")
            arm.add_mesh(br)
        hand_col = look.get("gloves", skin)
        wrist = _limb([(0.945, 0.032, 0.035, 0.0), (0.90, 0.030, 0.034, 0.0)], xf, [_c(hand_col)] * 2, segs=segs(7),
                      cap_top=False)
        mat(wrist, "leather" if "gloves" in look else "skin")
        arm.add_mesh(wrist)
        z = arm.pos[:, 2]
        upper = z > 1.035
        t_el = np.clip((z - (1.17 - 0.06)) / 0.12, 0.0, 1.0)
        t_el = t_el * t_el * (3.0 - 2.0 * t_el)
        t_wr = np.clip((z - (0.90 - 0.03)) / 0.06, 0.0, 1.0)
        arm.skin[:, 0] = np.where(upper, ua, fa)
        arm.skin[:, 1] = np.where(upper, fa, ha)
        arm.skin[:, 2] = np.where(upper, t_el, t_wr)
        # the shoulder follows the chest a little so it does not tear open
        sh = z > 1.44
        arm.skin[sh, 0] = ua
        arm.skin[sh, 1] = CHEST
        arm.skin[sh, 2] = 0.6
        arms.add_mesh(arm)
        if armor:
            # a guard of hardened leather over the shoulder, in two overlapping plates (of iron, bigger, in
            # three plates and with a spike on top: plate)
            plates = ((1.462, 0.094), (1.395, 0.084))
            if look.get("plate"):
                plates = ((1.468, 0.124), (1.392, 0.112), (1.318, 0.098))
            for k, (z, r) in enumerate(plates):
                pl = lathe([(r, 0.0), (r * 0.97, r * 0.18), (r * 0.80, r * 0.40), (r * 0.45, r * 0.56), (0.0, r * 0.60)],
                           segs(12), _c(armor, 1.0 - 0.14 * k))
                pl.add_mesh(lathe([(r * 1.01, -0.004), (r * 1.01, 0.006)], segs(12), _c(armor, 0.62)))  # the edge
                if look.get("plate") and k == 0:
                    pl.add_mesh(lathe([(r * 0.16, r * 0.52), (0.0, r * 0.52 + 0.085)], 7, _c(armor, 1.3)))
                mat(pl, "leather")
                pl.transform(mat_chain(mat_translate(s * (0.212 + 0.016 * k + (0.014 if look.get("plate") else 0.0)), 0.0, z),
                                       mat_rot_y(s * 28.0)))
                inner = pl.copy().flip()
                inner.tint((0.5, 0.5, 0.5))
                pl.add_mesh(inner)
                pl.skin[:, 0] = ua
                pl.skin[:, 1] = CHEST
                pl.skin[:, 2] = 0.55
                arms.add_mesh(pl)
        hx = s * 0.236
        hand = ellipsoid(0.027, 0.044, 0.060, segs(8), segs(6), _c(hand_col), (hx, 0.006, 0.842))
        if not detail:                      # (a hand drawn in detail has a thumb of its own, see figure.py)
            hand.add_mesh(ellipsoid(0.014, 0.022, 0.032, 6, 4, _c(hand_col), (hx - s * 0.006, 0.048, 0.868)))
        mat(hand, "leather" if "gloves" in look else "skin")
        hand.set_skin(ha)
        arms.add_mesh(hand)

    if detail:
        fig.detailed_gear(look, body, arms, J)
    build = look.get("build", 1.0)
    if build != 1.0:
        # width only; the joints stay where they are
        for part in (body, arms):
            part.pos[:, 0] *= build
            part.pos[:, 1] *= build
    return {"body": body, "head": head, "arms": arms}


_MESH_CACHE = {}


def humanoid_nodes(look_name):
    if look_name not in _MESH_CACHE:
        parts = build_humanoid(LOOKS[look_name])
        _MESH_CACHE[look_name] = {k: v.to_node(look_name + "_" + k, skinned=True) for k, v in parts.items()}
    return _MESH_CACHE[look_name]


def skin_table(look_name):
    """(positions, skin) of a person's whole mesh as it was built: what a wound is laid on."""
    key = look_name + " skin"
    if key not in _MESH_CACHE:
        humanoid_nodes(look_name)
        from .meshgen import SKINS
        parts = [SKINS[look_name + "_" + k] for k in ("body", "head", "arms")]
        _MESH_CACHE[key] = (np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]))
    return _MESH_CACHE[key]


def humanoid_whole(look_name):
    """Body, head and arms as one mesh. Every mesh costs time in each picture a frame is made of
    (the view, the shadow map, the lake's mirror image), so whoever never has to hide his head is
    drawn in one piece."""
    key = look_name + " whole"
    if key not in _MESH_CACHE:
        nodes = humanoid_nodes(look_name)
        whole = GeomNode(look_name + "_whole")
        for part in ("body", "head", "arms"):
            whole.addGeomsFrom(nodes[part])
        whole.unify(1 << 20, False)
        _MESH_CACHE[key] = whole
    return _MESH_CACHE[key]


# ====================================================================== animation
# asleep on the side (Body.curl): the knees drawn up, the arms bent before the chest
CURL = dict(thigh_l=(0, 52, 6), thigh_r=(0, 40, -4), shin_l=(0, -78, 0), shin_r=(0, -64, 0), chest=10.0, head=(0, 14, 0),
            uarm_l=(0, 0, -60), uarm_r=(0, 0, 60), farm_l=(0, 90, 0), farm_r=(0, 90, 0))


def _set(pose, j, h, p, r):
    v = pose[j]
    v.set(h, p, r)


class Humanoid:
    """A visible person. Game logic sets the public animation inputs, update() poses the mesh."""

    def __init__(self, gfx, parent, look="ranger", scale=1.0, whole=False):
        """whole: drawn in one piece (not for the ranger: see set_first_person)."""
        self.gfx = gfx
        self.root = parent.attachNewNode("humanoid")
        self.root.setScale(scale)
        self.scale = scale
        self.look = look
        self.whole = whole
        if whole:
            self.body_np = self.head_np = self.arms_np = self.root.attachNewNode(humanoid_whole(look))
        else:
            nodes = humanoid_nodes(look)
            self.body_np = self.root.attachNewNode(nodes["body"])
            self.head_np = self.root.attachNewNode(nodes["head"])
            self.arms_np = self.root.attachNewNode(nodes["arms"])
        self.root.setShader(gfx.shaders.get("skinned"))
        self.root.setTexture(gfx.tex.detail)
        self.root.setTag("shadow", "skin")
        self.root.node().setBounds(BoundingSphere(LPoint3f(0, 0, 0.9), 1.9))
        self.root.node().setFinal(True)
        self.pose = SKEL.new_pose()
        self.world = [LMatrix4f() for _ in range(SKEL.count)]
        self.bones = SKEL.new_bones()
        self.root_shift = LVecBase3f(0, 0, 0)
        self.held = {}                    # "r"/"l"/a place -> (NodePath, LMatrix4f grip, joint)
        self.shield = False               # a shield on the left arm (hold_shield): the arm is posed for it

        # ---- animation inputs
        self.speed = 0.0                  # horizontal speed in m/s
        self.phase = 0.0                  # walk cycle phase (radians)
        self.crouch = 0.0                 # 0 standing .. 1 ducked
        self.stance = "idle"              # idle, armed, bow
        self.action = None                # slash, stab, block, bow_draw, bow_loose, hit, talk, carve
        self.sit = 0.0                    # 0 standing .. 1 seated on a log or a stump
        self.move_dir = 0.0               # which way he goes, against the way he faces (degrees, + to his right)
        self._spear_w = 0.0
        self.lie = 0.0                    # 0 up .. 1 lying on the back, asleep
        self.curl = 0.0                   # 0 .. 1 lying curled, the knees drawn up and the arms before her
                                          # (asleep on her side: the owner turns the body over, see selene.py)
        self.action_t = 0.0               # 0 .. 1 progress of the action
        self.block = 0.0                  # 0 .. 1 how far the guard is raised
        self.draw = 0.0                   # 0 .. 1 bow draw
        self.look_h = 0.0                 # head turn towards a target (degrees)
        self.look_p = 0.0
        self.death = 0.0                  # 0 alive .. 1 lying on the ground
        self.death_side = 1.0
        self.flinch = 0.0                 # decays by itself
        # ---- the face (only a person drawn from a model file has skin on its joints: see personfile.py)
        self.speech = 0.0                 # 0 .. 1: how far the mouth is open for the words being spoken now
        self._jaw = 0.0
        self._brow = 0.0
        self._blink = 0.0                 # 0 open .. 1 shut
        self._blink_t = 2.0 + 3.0 * np.random.random()
        self.time = np.random.random() * 10.0
        self.airborne = 0.0
        self._armed_w = 0.0
        # ground_fn(x, y, feet) gives the height of what lies under a point; with it the feet are
        # put on the step or the slope they really stand on (see _plant_feet)
        self.ground_fn = None
        self._lift = [0.0, 0.0]
        self._drop = 0.0
        self.update(0.0)

    # ------------------------------------------------------------------ items in the hands
    def hold(self, side, node, hpr=(0, 0, 0), pos=(0, 0, 0), joint=None):
        """Attach a NodePath to a hand ('r' or 'l'); None removes it. With `joint`, `side` is only a name
        for the place, and the thing follows that joint (a spear carried on the back: CHEST)."""
        old = self.held.pop(side, None)
        if old is not None:
            old[0].detachNode()
        if side == "l":
            self.shield = False
        if node is None:
            return
        node.reparentTo(self.root)
        if self.whole:
            node.hide(BitMask32(cfg.MASK_REFLECT))      # (too small a thing for the lake's mirror image)
        grip = LMatrix4f()
        off = GRIP_OFFSET if joint is None else (0.0, 0.0, 0.0)
        composeMatrix(grip, LVecBase3f(1, 1, 1), LVecBase3f(0, 0, 0), LVecBase3f(*hpr),
                      LVecBase3f(off[0] + pos[0], off[1] + pos[1], off[2] + pos[2]))
        if joint is None:
            joint = HAND_R if side == "r" else HAND_L
        self.held[side] = (node, grip, joint)

    def hold_shield(self, node, ahead=0.0):
        """A shield on the left arm, gripped behind its middle, its face forward; the arm is then held for it
        (SHIELD_GUARD with a weapon ready, SHIELD_REST without, SHIELD_BLOCK against a blow). `ahead`: so
        much further out before the fist (a big hand that would come through the board)."""
        self.hold("l", node, hpr=SHIELD_GRIP_HPR, pos=SHIELD_GRIP_POS)
        self.shield = node is not None
        if node is not None and ahead:
            n, grip, joint = self.held["l"]
            self.held["l"] = (n, LMatrix4f.translateMat(0.0, ahead, 0.0) * grip, joint)

    def hand_world(self, side):
        return self.world[HAND_R if side == "r" else HAND_L]

    def joint_pos(self, joint):
        """World (render) space position of a joint."""
        m = self.world[joint]
        return self.root.getMat(self.gfx.render).xformPoint(LPoint3f(m.getCell(3, 0), m.getCell(3, 1), m.getCell(3, 2)))

    # ------------------------------------------------------------------ posing
    def update(self, dt):
        self.time += dt
        t = self.time
        pose = self.pose
        speed = self.speed
        run = clamp((speed - 2.6) / 3.2, 0.0, 1.0)
        walk = clamp(speed / 2.0, 0.0, 1.0)
        cr = self.crouch
        # ---- the stride: its length follows from the speed, the pace from its length. That keeps
        # a foot that stands on the ground where it stands (see GAIT)
        v = speed / self.scale
        length, duty, front, back, g = gait(v, cr)
        # going sideways (a fighter keeps his face to his foe): shorter steps and more of them, and the
        # feet set wider apart, so that they do not cross
        md = math.radians(self.move_dir) if v > 0.05 else 0.0
        lateral = abs(math.sin(md))
        if lateral > 0.01:
            k = 1.0 - 0.55 * lateral
            length *= k
            front *= k
            back *= k
        cos_md, sin_md = math.cos(md), math.sin(md)
        self.phase += dt * math.tau * v / length
        ph = self.phase
        s = math.sin(ph)
        c = math.cos(ph)
        idle = 1.0 - walk
        breath = math.sin(t * 1.7)
        moving = smoothstep(0.03, 0.35, v)
        front *= moving
        back *= moving
        gm = g * moving
        heel_h = lerp(GAIT["walk"]["heel"], GAIT["run"]["heel"], g) * moving
        clear = lerp(GAIT["walk"]["clear"], GAIT["run"]["clear"], g) * moving

        # ---- the hips above the ground. Walking, they are highest over the leg that stands and
        # lowest when both feet are down, just low enough for the legs to reach that far; running,
        # they are lowest over the leg that stands and highest in the air
        far = max(front, back)
        dip = LEG - math.sqrt(max((LEG - 0.003) ** 2 - far * far, 0.2))
        hip_w = LEG - 0.002 - 0.58 * dip + 0.42 * dip * math.cos(2.0 * ph)
        hip_r = GAIT["hip_run"][0] - GAIT["hip_run"][1] * math.cos(2.0 * ph)
        hip = lerp(hip_w, hip_r, gm) - 0.36 * cr
        hips_p = -2.0 * run
        self.root_shift.set(0.0, -0.06 * cr, hip - LEG - 0.01 * idle * (breath * 0.3))

        # ---- legs: each foot has its place (before or behind the hips, on the ground or in the
        # air), and hip and knee bend so that it is there
        for thigh, shin, foot, psi, side in ((THIGH_L, SHIN_L, FOOT_L, ph, 1.0), (THIGH_R, SHIN_R, FOOT_R, ph + math.pi, -1.0)):
            down, k = stride(psi, duty)
            if down:
                ay = front - (front + back) * k
                az = heel_h * smoothstep(0.60, 1.0, k)
                tilt = 10.0 * moving * (1.0 - smoothstep(0.0, 0.22, k)) - math.degrees(math.asin(min(az / 0.17, 0.85)))
            else:
                ay = -back + (front + back) * (0.5 - 0.5 * math.cos(math.pi * k))
                az = heel_h * (1.0 - smoothstep(0.0, 0.40, k)) + clear * math.sin(math.pi * k)
                tilt = lerp(-math.degrees(math.asin(min(heel_h / 0.17, 0.85))), 10.0 * moving, smoothstep(0.15, 0.90, k))
            dy = ay * cos_md + 0.06 * cr
            dz = az - hip
            # (the part of the step that goes to the side swings the leg out from the hip)
            roll = -math.degrees(math.atan2(ay * sin_md, max(hip - az, 0.3))) + (2.0 * idle + 7.0 * lateral * moving) * side
            dist = clamp(math.hypot(dy, dz), 0.20, LEG - 0.002)
            lean = math.atan2(dy, -dz)
            fold = math.acos(clamp((LEG_UP * LEG_UP + dist * dist - LEG_LOW * LEG_LOW) / (2.0 * LEG_UP * dist), -1.0, 1.0))
            knee = math.acos(clamp((LEG_UP * LEG_UP + LEG_LOW * LEG_LOW - dist * dist) / (2.0 * LEG_UP * LEG_LOW), -1.0, 1.0))
            p_thigh = math.degrees(lean + fold)
            p_shin = -math.degrees(math.pi - knee)
            _set(pose, thigh, 0.0, p_thigh - hips_p, roll)
            _set(pose, shin, 0.0, p_shin, 0.0)
            _set(pose, foot, 0.0, tilt - p_thigh - p_shin, -roll)

        # ---- pelvis and spine
        _set(pose, PELVIS, 4.5 * s * walk, hips_p, 2.2 * c * walk)
        lean = -(3.0 * walk + 9.0 * run + 24.0 * cr)
        _set(pose, CHEST, -8.0 * s * walk, lean + 0.9 * breath * idle, -2.0 * c * walk)
        _set(pose, HEAD, clamp(self.look_h, -70.0, 70.0), -lean * 0.75 + clamp(self.look_p, -40.0, 40.0), 0.0)

        # ---- seated: the thighs level, the shins down, a little bowed forward
        st = self.sit
        if st > 0.0:
            for jt, js, jf, side in ((THIGH_L, SHIN_L, FOOT_L, 1.0), (THIGH_R, SHIN_R, FOOT_R, -1.0)):
                pose[jt].set(0.0, lerp(pose[jt][1], 84.0, st), lerp(pose[jt][2], 9.0 * side, st))
                pose[js].set(0.0, lerp(pose[js][1], -84.0, st), 0.0)
                pose[jf].set(0.0, lerp(pose[jf][1], 2.0, st), 0.0)
            self.root_shift.set(0.0, self.root_shift[1], lerp(self.root_shift[2], -0.445, st))
            pose[CHEST].setY(pose[CHEST][1] - 11.0 * st)
            pose[HEAD].setY(pose[HEAD][1] + 6.0 * st)

        # ---- arms: swing with the stride
        a_amp = (20.0 + 22.0 * run) * walk
        el = 10.0 + 58.0 * run + 6.0 * walk
        ual = [0.0, -a_amp * s + 3.0 * cr * 0, 3.0 + 1.5 * breath * idle]
        uar = [0.0, a_amp * s, -3.0 - 1.5 * breath * idle]
        fal = [0.0, el + 8.0 * max(0.0, -s) * walk, 0.0]
        far = [0.0, el + 8.0 * max(0.0, s) * walk, 0.0]
        hl = [0.0, 0.0, 0.0]
        hr = [0.0, 0.0, 0.0]
        chest_h = 0.0
        chest_p = 0.0

        # ---- stance: a weapon held ready
        armed = 1.0 if self.stance == "armed" else 0.0
        self._armed_w = damp(self._armed_w, armed, 8.0, dt) if dt > 0 else armed
        w = self._armed_w
        if w > 0.01:
            sw = 0.35 * a_amp * s
            uar = _mix3(uar, [-6.0, 24.0 + sw, -10.0], w)
            far = _mix3(far, [-12.0, 78.0, 0.0], w)
            if not self.shield:
                ual = _mix3(ual, [0.0, 10.0 - sw, 8.0], w * 0.6)
                fal = _mix3(fal, [10.0, 48.0, 0.0], w * 0.6)
        if self.shield:
            # the shield before him: raised ready with a weapon in the other hand, else carried by the hip
            g, r = SHIELD_GUARD, SHIELD_REST
            sw = 0.15 * a_amp * s
            ual = [lerp(r[0][i], g[0][i], w) - (sw if i == 1 else 0.0) for i in range(3)]
            fal = [lerp(r[1][i], g[1][i], w) for i in range(3)]
            hl = [lerp(r[2][i], g[2][i], w) for i in range(3)]
        if self.stance == "bow":
            # bow carried low in the left hand
            ual = _mix3(ual, [0.0, 18.0, 10.0], 0.9)
            fal = _mix3(fal, [18.0, 62.0, 0.0], 0.9)
        # a spear in both hands, its point to the foe
        sp_t = 1.0 if self.stance == "spear" else 0.0
        self._spear_w = damp(self._spear_w, sp_t, 7.0, dt) if dt > 0 else sp_t
        sw = self._spear_w
        if sw > 0.01:
            q = SPEAR_GUARD
            ual, fal, hl = _mix3(ual, q[0], sw), _mix3(fal, q[1], sw), _mix3(hl, q[2], sw)
            uar, far, hr = _mix3(uar, q[3], sw), _mix3(far, q[4], sw), _mix3(hr, q[5], sw)
            chest_h += SPEAR_TWIST[0] * sw                  # half turned, the left shoulder to the foe
            pose[HEAD].setX(pose[HEAD][0] - SPEAR_TWIST[0] * sw)    # (the head still looks at him)

        # ---- actions
        act = self.action
        a = self.action_t
        if act == "slash":
            if a < 0.42:                                   # wind up
                k = ease_out(a / 0.42)
                uar = _mix3(uar, [-28.0, 150.0, -38.0], k)
                far = _mix3(far, [0.0, 78.0, 0.0], k)
                chest_h = -22.0 * k
                chest_p = 6.0 * k
            else:
                k = ease_out((a - 0.42) / 0.30)
                back = smoothstep(0.80, 1.0, a)
                up = [-28.0, 150.0, -38.0]
                down = [34.0, 30.0, 26.0]
                uar = _mix3(_mix3(up, down, k), uar, back)
                far = _mix3(_mix3([0.0, 78.0, 0.0], [0.0, 22.0, 0.0], k), far, back)
                chest_h = lerp(lerp(-22.0, 30.0, k), 0.0, back)
                chest_p = lerp(lerp(6.0, -14.0, k), 0.0, back)
        elif act == "stab":
            if a < 0.40:
                k = ease_out(a / 0.40)
                uar = _mix3(uar, [-10.0, -32.0, -16.0], k)
                far = _mix3(far, [-8.0, 112.0, 0.0], k)
                chest_h = -26.0 * k
            else:
                k = ease_out((a - 0.40) / 0.22)
                back = smoothstep(0.78, 1.0, a)
                uar = _mix3(_mix3([-10.0, -32.0, -16.0], [10.0, 82.0, 4.0], k), uar, back)
                far = _mix3(_mix3([-8.0, 112.0, 0.0], [0.0, 10.0, 0.0], k), far, back)
                chest_h = lerp(lerp(-26.0, 24.0, k), 0.0, back)
                chest_p = lerp(-10.0 * k, 0.0, back)
        elif act == "spear":
            # the thrust: drawn back a little, driven forward along the shaft, held a moment, and back
            g0, g1, g2 = SPEAR_TWIST
            if a < 0.40:
                k = ease_in_out(a / 0.40)
                q = _mix6(SPEAR_GUARD, SPEAR_BACK, k)
                twist = lerp(g0, g1, k)
            elif a < 0.56:
                k = ease_in(clamp((a - 0.40) / 0.16, 0.0, 1.0))
                q = _mix6(SPEAR_BACK, SPEAR_THRUST, k)
                twist = lerp(g1, g2, k)
            elif a < 0.72:
                q = SPEAR_THRUST
                twist = g2
            else:
                k = ease_in_out(clamp((a - 0.72) / 0.28, 0.0, 1.0))
                q = _mix6(SPEAR_THRUST, SPEAR_GUARD, k)
                twist = lerp(g2, g0, k)
            ual, fal, hl, uar, far, hr = (list(v) for v in q)
            chest_h += (twist - g0) * self._spear_w             # (the guard's turn is in already)
            lunge = smoothstep(0.40, 0.56, a) * (1.0 - smoothstep(0.72, 1.0, a))
            chest_p -= 10.0 * lunge
            self.root_shift.setY(self.root_shift[1] + 0.12 * lunge)
        elif act == "talk":
            g = math.sin(a * math.tau * 2.0)
            uar = _mix3(uar, [-10.0, 30.0 + 8.0 * g, -14.0], 0.9)
            far = _mix3(far, [-20.0, 82.0 + 14.0 * g, 0.0], 0.9)
        elif act == "smoke":
            # the left hand rests on the knee; the right brings the pipe to the mouth, holds, and sinks again
            # (resting, the hand holds the pipe before the chest, the wrist bent so that the bowl stands upright)
            up = smoothstep(0.08, 0.26, a) * (1.0 - smoothstep(0.50, 0.72, a))
            ual = [10.0, 26.0, 10.0]
            fal = [24.0, 70.0, 0.0]
            uar = _mix3(SMOKE_LOW[0], SMOKE_UP[0], up)
            far = _mix3(SMOKE_LOW[1], SMOKE_UP[1], up)
            hr = _mix3(SMOKE_LOW[2], SMOKE_UP[2], up)
            pose[HEAD].setY(pose[HEAD][1] - 4.0 + 6.0 * up)
        elif act == "flute":
            # a flute before the lips, both hands on it; the player sways a little with the tune
            g = math.sin(a * math.tau)
            ual, fal, uar, far = (list(v) for v in FLUTE[:4])
            hl, hr = list(FLUTE[4]), list(FLUTE[5])
            chest_p -= 3.0 + 2.0 * g
            pose[HEAD].setY(pose[HEAD][1] - 7.0 + 3.0 * g)
        elif act == "carve":
            # both hands before the belly: the left holds the wood, the right pushes the knife along
            # it, lifts it and sets it on again
            k = smoothstep(0.10, 0.55, a) * (1.0 - smoothstep(0.70, 0.95, a))
            ual, fal, hl = (list(v) for v in CARVE_L)
            uar = _mix3(CARVE_A[0], CARVE_B[0], k)
            far = _mix3(CARVE_A[1], CARVE_B[1], k)
            hr = _mix3(CARVE_A[2], CARVE_B[2], k)
            back = smoothstep(0.62, 0.80, a) * (1.0 - smoothstep(0.88, 1.0, a))     # the blade comes back clear of the wood
            uar[1] += 5.0 * back
            chest_p -= 5.0
            pose[HEAD].setY(pose[HEAD][1] - 16.0)       # he looks at his work
        elif act == "cook":
            # bent over the pot, the right hand takes the long spoon round and round in it
            q = (a % 1.0) * 4.0
            i = int(q) % 4
            f = q - int(q)
            f = f * f * (3.0 - 2.0 * f)
            ual, fal, hl = (list(v) for v in STIR_L)
            uar = _mix3(STIR[i][0], STIR[(i + 1) % 4][0], f)
            far = _mix3(STIR[i][1], STIR[(i + 1) % 4][1], f)
            hr = _mix3(STIR[i][2], STIR[(i + 1) % 4][2], f)
            chest_p -= 20.0
            pose[HEAD].setY(pose[HEAD][1] - 6.0)
        elif act == "scrape":
            # the knife goes slowly down the hide, then quickly up again
            k = smoothstep(0.0, 0.70, a) * (1.0 - smoothstep(0.78, 1.0, a))
            ual, fal, hl = (list(v) for v in SCRAPE_L)
            uar = _mix3(SCRAPE_A[0], SCRAPE_B[0], k)
            far = _mix3(SCRAPE_A[1], SCRAPE_B[1], k)
            hr = _mix3(SCRAPE_A[2], SCRAPE_B[2], k)
            chest_p -= 4.0 + 4.0 * k
            pose[HEAD].setY(pose[HEAD][1] - 6.0 - 6.0 * k)
        elif act == "dig":
            # a spade in both hands: pushed down into the earth, levered back, and lifted for the next cut
            down = smoothstep(0.0, 0.40, a) * (1.0 - smoothstep(0.80, 1.0, a))
            lever = smoothstep(0.45, 0.65, a) * (1.0 - smoothstep(0.80, 0.95, a))
            ual = _mix3(DIG_L[0], DIG_L2[0], down)
            fal = _mix3(DIG_L[1], DIG_L2[1], down)
            hl = list(DIG_L[2])
            uar = _mix3(DIG_R[0], DIG_R2[0], down)
            far = _mix3(DIG_R[1], DIG_R2[1], down)
            hr = list(DIG_R[2])
            uar[1] -= 14.0 * lever
            ual[1] -= 14.0 * lever
            chest_p -= 14.0 + 16.0 * down - 8.0 * lever
            pose[HEAD].setY(pose[HEAD][1] - 10.0)
        elif act == "gather":
            # down on the knees: the right hand takes a root from the earth and drops it in the basket
            g = smoothstep(0.0, 0.35, a) * (1.0 - smoothstep(0.55, 0.85, a))
            ual = [8.0, 52.0, 10.0]
            fal = [20.0, 40.0, 0.0]
            uar = _mix3([-8.0, 40.0, 14.0], [-4.0, 74.0, 10.0], g)
            far = _mix3([-22.0, 50.0, 0.0], [-10.0, 8.0, 0.0], g)
            hr = [0.0, -10.0 * g, 0.0]
            chest_p -= 18.0 + 14.0 * g
            chest_h += 10.0 * g
            pose[HEAD].setY(pose[HEAD][1] - 18.0)
        elif act == "eat":
            # the bowl in the left hand; the spoon goes into it, up to the mouth, and back
            up = smoothstep(0.18, 0.40, a) * (1.0 - smoothstep(0.60, 0.82, a))
            ual, fal, hl = (list(v) for v in EAT_L)
            uar = _mix3(EAT_A[0], EAT_B[0], up)
            far = _mix3(EAT_A[1], EAT_B[1], up)
            hr = _mix3(EAT_A[2], EAT_B[2], up)
            pose[HEAD].setY(pose[HEAD][1] - 8.0 + 6.0 * up)
        if self.block > 0.01 and self._spear_w > 0.5:
            # the spear held across before him, in both hands
            k = ease_out(self.block)
            q = SPEAR_BLOCK
            ual, fal, hl = _mix3(ual, q[0], k), _mix3(fal, q[1], k), _mix3(hl, q[2], k)
            uar, far, hr = _mix3(uar, q[3], k), _mix3(far, q[4], k), _mix3(hr, q[5], k)
        elif self.block > 0.01:
            k = ease_out(self.block)
            uar = _mix3(uar, [26.0, 62.0, 20.0], k)
            far = _mix3(far, [-52.0, 96.0, 0.0], k)
            if self.shield:                                # (the shield up before the face)
                ual, fal, hl = _mix3(ual, SHIELD_BLOCK[0], k), _mix3(fal, SHIELD_BLOCK[1], k), _mix3(hl, SHIELD_BLOCK[2], k)
            else:
                ual = _mix3(ual, [-16.0, 48.0, -12.0], k)
                fal = _mix3(fal, [44.0, 98.0, 0.0], k)
            chest_p -= 6.0 * k
        if self.draw > 0.005 or act == "bow_loose":
            d = ease_in_out(self.draw)
            # side-on archer: bow arm out, string hand to the cheek
            k = 1.0 if act != "bow_loose" else 1.0 - smoothstep(0.35, 1.0, a)
            ual = _mix3(ual, DRAW_AIM[0], k)
            fal = _mix3(fal, DRAW_AIM[1], k)
            pull, fold = _draw_arm(1.0 if act == "bow_loose" else d)     # (loosed: from the full draw)
            if act == "bow_loose":
                rel = ease_out(clamp(a / 0.2, 0.0, 1.0))
                # (the string hand opens and springs back a little past the face)
                pull = _mix3(pull, [DRAW_PULL[-1][0] - 14.0, DRAW_PULL[-1][1], DRAW_PULL[-1][2]], rel)
                fold = _mix3(fold, [DRAW_FOLD[-1][0], DRAW_FOLD[-1][1] - 40.0, 0.0], rel)
            uar = _mix3(uar, pull, k)
            far = _mix3(far, fold, k)
            chest_h += DRAW_TURN[0] * k
            pose[HEAD].setX(pose[HEAD][0] + DRAW_TURN[1] * k)
            pose[HEAD].setY(pose[HEAD][1] + DRAW_TURN[2] * k)
        if self.flinch > 0.0:
            f = self.flinch
            chest_p += 16.0 * f
            pose[HEAD].setY(pose[HEAD][1] + 14.0 * f)
            uar[1] -= 20.0 * f
            ual[1] -= 20.0 * f
            self.flinch = max(0.0, f - dt * 3.2)
        if self.airborne > 0.0:
            k = self.airborne
            uar = _mix3(uar, [0.0, 30.0, -34.0], k * 0.7)
            ual = _mix3(ual, [0.0, 30.0, 34.0], k * 0.7)

        _set(pose, UARM_L, *ual)
        _set(pose, FARM_L, *fal)
        _set(pose, HAND_L, *hl)
        _set(pose, UARM_R, *uar)
        _set(pose, FARM_R, *far)
        _set(pose, HAND_R, *hr)
        ch = pose[CHEST]
        ch.set(ch[0] + chest_h, ch[1] + chest_p, ch[2])

        # ---- dying: topple over and lie still
        if self.death > 0.0:
            d = self.death
            fall = ease_in_out(clamp(d / 0.75, 0.0, 1.0))
            settle = 1.0 - 0.06 * math.sin(clamp((d - 0.75) / 0.25, 0.0, 1.0) * math.pi)
            ang = 88.0 * fall * settle
            pose[PELVIS].set(pose[PELVIS][0] * (1 - fall) + 14.0 * fall * self.death_side,
                             ang * self.death_side * 0.0 + ang, pose[PELVIS][2] * (1 - fall))
            self.root_shift.set(0.0, -0.55 * fall, self.root_shift[2] * (1 - fall) - 0.80 * fall)
            for j, tgt in ((THIGH_L, (0, 8, 6)), (THIGH_R, (0, 22, -8)), (SHIN_L, (0, -14, 0)), (SHIN_R, (0, -40, 0)),
                           (FOOT_L, (0, 30, 0)), (FOOT_R, (0, 30, 0)), (CHEST, (6, 4, 0)), (HEAD, (24, 6, 0)),
                           (UARM_L, (0, -18, 58)), (UARM_R, (0, -10, -44)), (FARM_L, (0, 30, 0)), (FARM_R, (0, 46, 0))):
                v = pose[j]
                v.set(lerp(v[0], tgt[0], fall), lerp(v[1], tgt[1], fall), lerp(v[2], tgt[2], fall))

        # ---- asleep: on the back, the legs stretched out, the arms beside the body (he lies behind
        # the place he stood at: his head 1.3 m back, his feet 0.4 m in front of it)
        if self.lie > 0.0 and self.death <= 0.0:
            k = ease_in_out(clamp(self.lie, 0.0, 1.0))
            breath_ = 1.2 * math.sin(self.time * 0.9) if hasattr(self, "time") else 0.0
            pose[PELVIS].set(pose[PELVIS][0] * (1 - k), lerp(pose[PELVIS][1], 88.0, k), pose[PELVIS][2] * (1 - k))
            self.root_shift.set(0.0, -0.55 * k, self.root_shift[2] * (1 - k) - 0.80 * k)
            for j, tgt in ((THIGH_L, (0, 4, 4)), (THIGH_R, (0, 7, -4)), (SHIN_L, (0, -6, 0)), (SHIN_R, (0, -12, 0)),
                           (FOOT_L, (0, 28, 0)), (FOOT_R, (0, 28, 0)), (CHEST, (0, 2 + breath_, 0)), (HEAD, (12, 6, 0)),
                           (UARM_L, (0, 6, 12)), (UARM_R, (0, 6, -12)), (FARM_L, (0, 14, 0)), (FARM_R, (0, 14, 0)),
                           (HAND_L, (0, 0, 0)), (HAND_R, (0, 0, 0))):
                v = pose[j]
                v.set(lerp(v[0], tgt[0], k), lerp(v[1], tgt[1], k), lerp(v[2], tgt[2], k))
            c = self.curl * k
            if c > 0.0:
                for j, tgt in ((THIGH_L, CURL["thigh_l"]), (THIGH_R, CURL["thigh_r"]), (SHIN_L, CURL["shin_l"]), (SHIN_R, CURL["shin_r"]),
                               (FOOT_L, (0, 18, 0)), (FOOT_R, (0, 18, 0)), (CHEST, (0, CURL["chest"] + breath_, 0)),
                               (HEAD, CURL["head"]), (UARM_L, CURL["uarm_l"]), (UARM_R, CURL["uarm_r"]), (FARM_L, CURL["farm_l"]),
                               (FARM_R, CURL["farm_r"])):
                    v = pose[j]
                    v.set(lerp(v[0], tgt[0], c), lerp(v[1], tgt[1], c), lerp(v[2], tgt[2], c))

        self._face(pose, dt)
        SKEL.solve(pose, self.world, self.root_shift)
        if (self.ground_fn is not None and self.death <= 0.0 and self.airborne < 0.5 and self.sit < 0.5
                and self.lie < 0.01):
            if self._plant_feet(dt):
                SKEL.solve(pose, self.world, self.root_shift)
        else:
            self._lift[0] = self._lift[1] = self._drop = 0.0
        SKEL.skin(self.world, self.bones)
        self.root.setShaderInput("bones", self.bones)
        for node, grip, joint in self.held.values():
            node.setMat(grip * self.world[joint])

    def _face(self, pose, dt):
        """The face: the jaw follows the words being said (it opens quickly and closes a little slower), the
        brows go up on the loud ones, and the eyes blink now and then (and stay shut in sleep and in death)."""
        if dt > 0.0:
            s = clamp(self.speech, 0.0, 1.0)
            self._jaw += (s - self._jaw) * min(1.0, dt * (30.0 if s > self._jaw else 16.0))
            loud = max(0.0, s - 0.75) * 4.0
            self._brow = max(loud, self._brow - dt * 1.6)
            self._blink_t -= dt
            if self._blink_t <= 0.0:
                self._blink_t = 2.2 + 4.0 * np.random.random()
            # (a blink: shut in 0.06 s, open again in 0.12)
            b = 0.18 - self._blink_t if self._blink_t < 0.18 else -1.0
            self._blink = clamp(1.0 - abs(b - 0.06) / (0.06 if b < 0.06 else 0.12), 0.0, 1.0) if b >= 0.0 else 0.0
        shut = 1.0 if (self.lie > 0.5 or self.death > 0.3) else self._blink
        _set(pose, JAW, 0.0, -14.0 * self._jaw, 0.0)
        for lid in (LID_L, LID_R):
            _set(pose, lid, 0.0, -40.0 * shut, 0.0)
        for brow in (BROW_L, BROW_R):
            _set(pose, brow, 0.0, 5.0 * self._brow, 0.0)

    def _plant_feet(self, dt):
        """Stand on what is really under each foot. On a stair or a slope one foot is higher than
        the other: the hips come down to the lower foot, and the knee of the other leg bends until
        its foot is on its own step instead of inside it. Returns True if the pose was changed."""
        root = self.root
        sc = self.scale
        rx, ry, rz = root.getX(), root.getY(), root.getZ()
        hr = math.radians(root.getH())
        ch, sh = math.cos(hr), math.sin(hr)
        world = self.world
        ground = self.ground_fn
        ahead = 0.14 if self.speed > 0.4 else 0.0       # a walking foot rises before it meets the step
        feet = []
        low = rz
        for thigh, shin, foot in ((THIGH_L, SHIN_L, FOOT_L), (THIGH_R, SHIN_R, FOOT_R)):
            m = world[foot]
            ax, ay, az = m.getCell(3, 0), m.getCell(3, 1), m.getCell(3, 2)
            wx = rx + (ax * ch - ay * sh) * sc
            wy = ry + (ax * sh + ay * ch) * sc
            g = ground(wx, wy, rz)
            if g < rz - 0.45:
                g = rz                                  # nothing within reach under this foot
            up = g
            if ahead:
                up = max(g, ground(wx - sh * ahead, wy + ch * ahead, rz))
            feet.append((thigh, shin, foot, ay, az, up))
            low = min(low, g)
        k = min(1.0, dt * 16.0) if dt > 0.0 else 1.0
        self._drop += (low - rz - self._drop) * k
        drop = self._drop
        changed = False
        if abs(drop) > 0.002:
            self.root_shift.setZ(self.root_shift[2] + drop / sc)
            changed = True
        pose = self.pose
        for i, (thigh, shin, foot, ay, az, up) in enumerate(feet):
            # how far the ankle has to come up so that the sole is on the ground under it
            need = clamp((up - rz - drop) / sc + ANKLE - az, 0.0, 0.42)
            cur = self._lift[i]
            cur += (need - cur) * (min(1.0, dt * (30.0 if need > cur else 14.0)) if dt > 0.0 else 1.0)
            self._lift[i] = cur
            if cur < 0.004:
                continue
            hip = world[thigh]
            dy = ay - hip.getCell(3, 1)
            dz = az + cur - hip.getCell(3, 2)
            dist = clamp(math.hypot(dy, dz), 0.14, LEG_UP + LEG_LOW - 0.004)
            lean = math.atan2(dy, -dz)                  # the line from hip to ankle, forward of straight down
            fold = math.acos(clamp((LEG_UP * LEG_UP + dist * dist - LEG_LOW * LEG_LOW) / (2.0 * LEG_UP * dist),
                                   -1.0, 1.0))
            knee = math.acos(clamp((LEG_UP * LEG_UP + LEG_LOW * LEG_LOW - dist * dist) / (2.0 * LEG_UP * LEG_LOW),
                                   -1.0, 1.0))
            p_thigh = math.degrees(lean + fold)         # in the body's frame
            p_shin = -math.degrees(math.pi - knee)
            hips = pose[PELVIS][1]
            sole = hips + pose[thigh][1] + pose[shin][1] + pose[foot][1]     # the foot keeps its tilt
            pose[thigh].setY(p_thigh - hips)
            pose[shin].setY(p_shin)
            pose[foot].setY(sole - p_thigh - p_shin)
            changed = True
        return changed

    def set_first_person(self, flag):
        """Hide the head and arms from the main camera (they still cast a shadow)."""
        mask = BitMask32(cfg.MASK_MAIN)
        if flag:
            self.head_np.hide(mask)
            self.arms_np.hide(mask)
        else:
            self.head_np.show(mask)
            self.arms_np.show(mask)

    def destroy(self):
        self.root.removeNode()


def _mix3(a, b, t):
    return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]


def _mix6(a, b, t):
    return tuple(_mix3(a[i], b[i], t) for i in range(6))
