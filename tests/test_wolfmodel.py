"""The wolf drawn from a model file (models/wolf.glb, game/glbmodel.py, game/filebody.py): it is loaded
for every wolf, stands on the ground, keeps its shape through the trot, does not slide its feet, lies
on its side when dead, takes wounds and arrows, and a missing file brings back the wolf built from code."""
import math
import sys

import numpy as np
from harness import place, shot, start, step
from panda3d.core import NodePath

from game import filebody
from game.stats import WOLF_MODEL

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


def posed(w):
    """The wolf's vertices as the shader places them now (in the space of its node)."""
    m = w.fm.model
    mats = np.transpose(np.asarray(memoryview(w.bones4))[:m.count], (0, 2, 1)).astype(np.float64)
    h = np.c_[m.pos, np.ones(len(m.pos))]
    out = np.zeros((len(h), 3))
    for s in range(4):
        out += np.einsum("nij,nj->ni", mats[m.joints[:, s]], h)[:, :3] * m.weights[:, s:s + 1]
    return out


wolves = [c for c in game.creatures.all if c.kind == "wolf"]
check("every wolf, in the valley and in the pack beyond, is drawn from the file",
      len(wolves) >= 3 and all(getattr(w, "fm", None) is not None for w in wolves), str(len(wolves)))
w = wolves[0]
fm = w.fm
check("the model has its picture, 46 joints and a clip of steps", fm.texture is not None and fm.model.count == 46
      and fm.clip.count >= 10, "%d joints, %d frames" % (fm.model.count, fm.clip.count))
check("one cycle of the clip carries it about 1.8 m (a trot of about 2.7 m/s)",
      1.4 < fm.cycle < 2.2 and 2.2 < fm.clip_speed < 3.2, "%.2f m, %.2f m/s" % (fm.cycle, fm.clip_speed))

for c in game.creatures.all:
    c.think = lambda dt: None
px, py = 60.0, -30.0
place(game, px, py, yaw=0.0, pitch=-12.0)
phys = game.world.physics
w.x, w.y = px, py + 3.6
w.z = phys.terrain.height(w.x, w.y)


def pose(speed=0.0, low=0.0, strike=0.0, alive=True, death=0.0, cycle=None, yaw=90.0):
    w.yaw = w.move_h = yaw
    w.speed = speed
    w.head_low, w.strike, w.alive, w.death_anim, w.death_side = low, strike, alive, death, 1.0
    if cycle is not None:
        w.cycle = cycle
    w.place()
    w.animate(0.0)
    return posed(w)


v = pose()
size = v.max(axis=0) - v.min(axis=0)
check("standing: 1.5 m long, about 0.85 m high, its paws on the ground", abs(size[1] - 1.5) < 0.08
      and 0.75 < size[2] < 0.95 and abs(v[:, 2].min()) < 0.03, str(np.round(size, 3)) + " low %.3f" % v[:, 2].min())
check("it looks the way it goes (+Y): the head is at the front", v[v[:, 2] > 0.7][:, 1].mean() > 0.3)
lows, lens, highs = [], [], []
for k in range(16):
    v = pose(speed=fm.clip_speed, cycle=k / 16.0)
    lows.append(v[:, 2].min())
    lens.append(v[:, 1].max() - v[:, 1].min())
    highs.append(v[:, 2].max())
check("trotting it keeps its shape and touches the ground all through the cycle",
      max(abs(x) for x in lows) < 0.05 and min(lens) > 1.3 and max(lens) < 1.7 and min(highs) > 0.7,
      "low %.3f..%.3f, length %.2f..%.2f" % (min(lows), max(lows), min(lens), max(lens)))

# the feet do not slide: a paw on the ground moves back as fast as the body goes forward
m = fm.model
paw = [i for i, n in enumerate(m.joint_names) if "Digit02" in n]          # the toes
dt = 1.0 / 60.0
for sp in (1.5, fm.clip_speed, 3.6, 8.6):
    slips = []
    w.cycle = 0.0
    pose(speed=sp)
    prev = None
    for _ in range(120):
        w.speed = sp
        w.animate(dt)
        mats = w._mats
        pts = np.array([(mats[k] @ m.rest_frame[k][:, 3])[:3] for k in paw])
        if prev is not None:
            on = (pts[:, 2] < 0.035) & (prev[:, 2] < 0.035)
            for d in (pts[on, 1] - prev[on, 1]) / dt:
                slips.append(d + sp)                    # ground speed of a standing paw (0: no slide)
        prev = pts
    mean = float(np.mean(np.abs(slips))) if slips else 9.9
    if sp > 4.0:
        # the clip is a trot: at a full run there is no gallop to play, and the paws slide (a figure, not a check)
        print("info at %.1f m/s (a run, played with the trot) a paw on the ground slides %.2f m/s" % (sp, mean))
        continue
    check("at %.1f m/s a paw on the ground slides less than a quarter of the pace" % sp, mean < 0.25 * sp + 0.1,
          "%.2f m/s" % mean)

nose_i = int(np.argmax(pose()[:, 1]))                     # the tip of the nose, standing
v = pose(low=1.0)
w.animate(1.0)
v = posed(w)
nose = v[nose_i]
check("sniffing, the nose comes down near the ground", nose[2] < 0.35, "%.2f m" % nose[2])
v_up = pose(strike=0.0)
tongue = [i for i, n in enumerate(m.joint_names) if "HeadBone011" in n]
check("the tongue (hung from the root joint in the file) goes down with the head",
      all(k in fm.head and k in fm.neck for k in tongue))
v = pose(alive=False, death=1.0)
check("dead, it lies on its side: low, and not under the ground", v[:, 2].max() < 0.5 and v[:, 2].min() > -0.06,
      "%.2f..%.2f" % (v[:, 2].min(), v[:, 2].max()))

# a wound lands where it was struck, and an arrow moves with the body
pose()
w.wounds = []
fx, fy = math.cos(math.radians(w.yaw + 90.0)), math.sin(math.radians(w.yaw + 90.0))
hit = (w.x, w.y, w.z + 0.55)
w.wound(hit, (1.0, 0.0, 0.0), 0.06)
check("a wound is laid on the body", len(w.wounds) == 1)
arrow = NodePath("arrow")
arrow.reparentTo(game.gfx.render)
arrow.setPos(w.x, w.y, w.z + 0.6)
w.attach_arrow(arrow)
before = arrow.getPos(game.gfx.render)
pose(alive=False, death=1.0)
after = arrow.getPos(game.gfx.render)
check("an arrow in it falls with it", (after - before).length() > 0.1 and after.z < before.z,
      "%.2f m" % (after - before).length())
w.clear_arrows()

# it is drawn: a picture with it and without it
w.alive = True
pose()
step(game, 2)
pose()
a = shot(game, "wolf_file_shown")
w.node.hide()
step(game, 2)
b = shot(game, "wolf_file_hidden")
w.node.show()
from PIL import Image
ia = np.asarray(Image.open(a).convert("RGB"), dtype=np.int16)
ib = np.asarray(Image.open(b).convert("RGB"), dtype=np.int16)
changed = int((np.abs(ia - ib).sum(axis=2) > 40).sum())
check("it is drawn (and its shadow)", changed > 3000, "%d pixels" % changed)

# a missing file: the wolf built from code
bad = dict(WOLF_MODEL, file="models/no_such_wolf.glb")
check("a missing model file is no error: the wolf is built from code", filebody.file_model(bad) is None)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
