"""The fox, the rabbit and the axe from model files (models/*.glb; game/filebody.py, game/fileitems.py):
each is loaded, stands on the ground in every pose it takes, keeps its shape while it moves, and the axe
lies in the frame of the axe built from code (so hands, belt, ground, pictures and its binding fit)."""
import sys

import numpy as np
from harness import place, start, step

from game import filebody, fileitems
from game.items import item_mesh, item_node
from game.stats import FOX_MODEL, ITEM_MODELS, RABBIT_MODEL

game = start(size=(960, 540), grass=0)
game.new_game()
game.world.sky.set_hour(11.0)
step(game, 5)
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def posed(a):
    m = a.fm.model
    mats = np.transpose(np.asarray(memoryview(a.bones4))[:m.count], (0, 2, 1)).astype(np.float64)
    h = np.c_[m.pos, np.ones(len(m.pos))]
    out = np.zeros((len(h), 3))
    for s in range(4):
        out += np.einsum("nij,nj->ni", mats[m.joints[:, s]], h)[:, :3] * m.weights[:, s:s + 1]
    return out


for c in game.creatures.all:
    c.think = lambda dt: None
place(game, 60.0, -30.0)


def pose(a, frames=1, dt=1 / 60.0, **attrs):
    for _ in range(frames):
        for k, v in attrs.items():
            setattr(a, k, v)
        a.move_h = a.yaw
        a.animate(dt)
    return posed(a)


# ====================================================================== the fox
foxes = [c for c in game.creatures.all if c.kind == "fox"]
check("every fox is drawn from the file", foxes and all(getattr(f, "fm", None) is not None for f in foxes), str(len(foxes)))
f = foxes[0]
base = dict(yaw=0.0, alive=True, lie=0.0, head_low=0.0, alert=0.0, death_anim=0.0)
v = pose(f, 30, **dict(base, speed=0.0))
size = v.max(axis=0) - v.min(axis=0)
check("standing: 1.1 m long, about 0.6 m high, on its feet", abs(size[1] - 1.1) < 0.1 and 0.5 < size[2] < 0.75
      and abs(v[:, 2].min()) < 0.04, str(np.round(size, 2)) + " low %.3f" % v[:, 2].min())
lows, highs, lens = [], [], []
for sp, n in ((1.0, 60), (3.0, 60), (5.5, 60)):
    for i in range(n):
        v = pose(f, 1, **dict(base, speed=sp))
        if i % 3 == 0:
            lows.append(v[:, 2].min())
            highs.append(v[:, 2].max())
            lens.append(v[:, 1].max() - v[:, 1].min())
check("walking, trotting and running its feet stay on the ground (not under it, not floating)",
      min(lows) > -0.06 and max(lows) < 0.08 and min(highs) > 0.45 and min(lens) > 0.85,
      "low %.3f..%.3f high from %.2f length from %.2f" % (min(lows), max(lows), min(highs), min(lens)))
v_stand = pose(f, 60, **dict(base, speed=0.0))
nose_i = int(np.argmax(v_stand[:, 1]))
v = pose(f, 120, **dict(base, speed=0.0, head_low=1.0))
check("sniffing, its nose comes down to the ground", v[nose_i, 2] < 0.2, "%.2f m" % v[nose_i, 2])
v = pose(f, 200, **dict(base, speed=0.0, lie=1.0))
check("lying, it is low and not under the ground", v[:, 2].max() < 0.48 and v[:, 2].min() > -0.07,
      "%.2f..%.2f" % (v[:, 2].min(), v[:, 2].max()))
v = pose(f, 80, **dict(base, speed=0.0, alive=False, death_anim=1.0))
check("dead, it lies on its side", v[:, 2].max() < 0.4 and v[:, 2].min() > -0.07,
      "%.2f..%.2f" % (v[:, 2].min(), v[:, 2].max()))
f.alive = True

# ====================================================================== the rabbit
rabbits = [c for c in game.creatures.all if c.kind == "rabbit"]
check("every rabbit is drawn from the file", rabbits and all(getattr(r, "fm", None) is not None for r in rabbits),
      str(len(rabbits)))
r = rabbits[0]
rb = dict(yaw=0.0, alive=True, death_anim=0.0, state="idle", hop_speed=3.0)
v = pose(r, 10, **dict(rb, hop=0.0, speed=0.0))
size = v.max(axis=0) - v.min(axis=0)
check("sitting: 0.42 m long, ears up to about 0.35 m, on the ground", abs(size[1] - 0.42) < 0.05
      and 0.25 < size[2] < 0.42 and abs(v[:, 2].min()) < 0.02, str(np.round(size, 3)))
ups, lens = [], []
for h in np.linspace(0.05, 0.95, 10):
    v = pose(r, 1, **dict(rb, hop=float(h), speed=3.0))
    ups.append(v[:, 2].min())
    lens.append(v[:, 1].max() - v[:, 1].min())
check("in a hop it leaves the ground and comes down again, keeping its shape", max(ups) > 0.04 and ups[-1] < 0.04
      and min(ups) > -0.03 and 0.34 < min(lens) and max(lens) < 0.6,
      "lift %.3f..%.3f length %.2f..%.2f" % (min(ups), max(ups), min(lens), max(lens)))
v_sit = pose(r, 60, **dict(rb, hop=0.0, speed=0.0))
v = pose(r, 60, **dict(rb, hop=0.0, speed=0.0, state="watch"))
check("watching, it sits up (its head higher than sitting)", v[:, 2].max() > v_sit[:, 2].max() + 0.04,
      "%.2f against %.2f" % (v[:, 2].max(), v_sit[:, 2].max()))
v = pose(r, 60, **dict(rb, hop=0.0, speed=0.0, alive=False, death_anim=1.0))
check("dead, it lies on its side", v[:, 2].max() < 0.22 and v[:, 2].min() > -0.05,
      "%.2f..%.2f" % (v[:, 2].min(), v[:, 2].max()))
r.alive = True

# ====================================================================== the axe
tool = fileitems.file_tool("axe")
check("the axe comes from the file, with its picture", tool is not None and tool.make_texture() is not None)
m = item_mesh("axe")
lo, hi = m.pos.min(axis=0), m.pos.max(axis=0)
check("it lies like the axe built from code: haft along +Y from -0.16 to 0.50, the edge towards -Z",
      abs(lo[1] + 0.16) < 0.005 and abs(hi[1] - 0.50) < 0.005 and -lo[2] > hi[2] * 1.4,
      "y %.3f..%.3f z %.3f..%.3f" % (lo[1], hi[1], lo[2], hi[2]))
top = m.pos[m.pos[:, 1] > hi[1] - 0.18]
check("the head is at the top: there it is wide, the haft below it slim",
      (top[:, 2].max() - top[:, 2].min()) > 0.12 and tool.haft_radius < 0.04, "haft r %.3f" % tool.haft_radius)
grip = m.pos[(m.pos[:, 1] > -0.12) & (m.pos[:, 1] < 0.15)]
check("where the hand holds it (y -0.12 .. 0.15) there is only the haft, not the head",
      len(grip) == 0 or np.hypot(grip[:, 0], grip[:, 2]).max() < 0.045,
      "%.3f m from the axis" % (np.hypot(grip[:, 0], grip[:, 2]).max() if len(grip) else 0.0))
sh = item_mesh("axe_shafting")
y0, y1 = 0.2 * tool.eye - 0.04, tool.eye                # (the binding's stretch on the haft)
band = sh.pos[(sh.pos[:, 1] > tool.eye - 0.10) & (sh.pos[:, 1] < tool.eye - 0.01)]
rad = np.hypot(band[:, 0], band[:, 2])
check("its binding (a bound shaft) sits on this haft, under the head", len(band) > 20
      and rad.min() > tool.haft_radius * 0.9 and sh.pos[:, 1].max() < tool.eye + 0.03,
      "cord at %.3f..%.3f m from the axis, haft %.3f" % (rad.min(), rad.max(), tool.haft_radius))
from panda3d.core import TextureAttrib
check("the axe's node carries its own picture", item_node("axe").hasAttrib(TextureAttrib))

# ====================================================================== missing files
check("a missing fox or rabbit file is no error: the animal is built from code",
      filebody.file_model(dict(FOX_MODEL, file="models/none.glb")) is None
      and filebody.file_model(dict(RABBIT_MODEL, file="models/none2.glb")) is None)
ITEM_MODELS["test_tool"] = dict(file="models/none3.glb", length=0.5, foot=0.0)
check("a missing tool file is no error", fileitems.file_tool("test_tool") is None)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
