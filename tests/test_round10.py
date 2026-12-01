"""The tenth round of wishes: foxes and ducks alive in the valley; blood on the bodies themselves; the
stranger's bed, his pipe, his song and his sleep; the glacier three times as large, with its canyon, its
gully, its bridge of ice and the dead man in the ice; the orcs' patrol on the trail."""
import math
import sys
from collections import deque

import numpy as np
import os

from harness import OUT, place, start, step
from panda3d.core import Filename
from PIL import Image

from game import config as cfg
from game import soundgen, stats
from game import sound as soundmod
from game.mathutil import heading_vec
from game.quests import QUESTS

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
inv = p.inventory
world = game.world
ter = world.terrain
phys = world.physics
lm = world.landmarks
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def who(cid):
    return game.creatures.by_id[cid]


def messages():
    return [line[2] for line in game.hud.lines]


def quiet():
    for c in game.creatures.all:
        c.sight = 0.0
        c.hearing = 0.0
    game.hud.clear_messages()


def face(x, y, z):
    ex, ey, ez = p.eye_pos()
    p.yaw = math.degrees(math.atan2(-(x - ex), y - ey)) % 360.0
    p.pitch = math.degrees(math.atan2(z - ez, math.hypot(x - ex, y - ey)))


def away(x, y):
    """Put the ranger somewhere without looking where he stands (he only has to be far, or near)."""
    p.x, p.y = x, y
    p.vx = p.vy = 0.0
    p.speed = 0.0


def live(creatures, seconds, dt=0.05, each=None):
    """Let some creatures live for a while, without the rest of the game."""
    for k in range(int(seconds / dt)):
        for c in creatures:
            c.update(dt)
        if each is not None:
            each(k * dt)


def walk(way, seconds, reach=1.2):
    """Walk the ranger along a way with the game's own movement: (arrived?, seconds, lowest, highest)."""
    leg = 0
    t0 = game.clock
    low = high = p.z
    while leg < len(way) and game.clock - t0 < seconds:
        tx, ty = way[leg]
        if math.hypot(tx - p.x, ty - p.y) < reach:
            leg += 1
            continue
        p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
        inp.move_y = 1.0
        step(game)
        low, high = min(low, p.z), max(high, p.z)
    inp.move_y = 0.0
    step(game, 5)
    return leg >= len(way), game.clock - t0, low, high


played = []
real_play = game.sound.play


def play(name, *a, **k):
    played.append(name)
    return real_play(name, *a, **k)


game.sound.play = play
quiet()
stats.BEAR["notice"] = 0.0
world.sky.set_hour(12.0)

# ====================================================================== foxes
foxes = [who("fox_%d" % k) for k in range(3)]
people = (cfg.CAMP_POS, cfg.TOWER_POS, (21.0, -27.0))
check("three foxes live in the woods, away from the camp, the tower and the herb woman's shore",
      all(f.alive and f.kind == "fox" and f.name == "Fox" for f in foxes)
      and all(min(math.hypot(f.x - x, f.y - y) for x, y in people) > 40.0 for f in foxes)
      and all(math.hypot(f.x, f.y) < cfg.PLAY_RADIUS - 8.0 and ter.height(f.x, f.y) > 0.5 for f in foxes),
      str([(round(f.x), round(f.y)) for f in foxes]))
f = foxes[0]
away(f.x + 80.0, f.y)
seen = set()
far_day = [0.0]


def watch(t, c=f, far=far_day):
    seen.add(c.state)
    far[0] = max(far[0], math.hypot(c.x - c.home[0], c.y - c.home[1]))


live([f], 200.0, each=watch)
check("by day a fox keeps near its den: it lies curled up, gets up, goes a few steps, puts its nose to the ground",
      {"rest", "walk", "sniff"} <= seen and "flee" not in seen and far_day[0] < 12.0, "%s, %.1f m from its den at most" % (sorted(seen), far_day[0]))
world.sky.set_hour(23.5)
far_night = [0.0]
live([f], 240.0, each=lambda t: watch(t, f, far_night))
check("from dusk to dawn it goes the round of its ground, at a trot",
      12.0 < far_night[0] <= stats.FOX["roam"] + 4.0, "%.1f m from its den at most (it may go %.0f m)" % (far_night[0], stats.FOX["roam"]))
world.sky.set_hour(12.0)
f.state = "idle"
f.timer = 30.0
f.lie = 0.0
away(f.x + 5.0, f.y)
f.sense_timer = 0.0
live([f], 0.3)
state = f.state
d0 = math.hypot(f.x - p.x, f.y - p.y)
live([f], 3.0)
d1 = math.hypot(f.x - p.x, f.y - p.y)
check("it sees the ranger at a dozen paces and is gone", state == "flee" and d1 > d0 + 12.0 and f.speed > 4.0,
      "state %s, from %.1f m to %.1f m in three seconds" % (state, d0, d1))
f.take_damage(9999.0, p, (p.x, p.y, p.z), "arrow")
live([f], 2.0)
before = {k: inv.count(k) for k in ("raw_meat", "fox_pelt")}
place(game, f.x - 0.9, f.y)
p.edge["knife"] = 1.0
verb = f.prompt(game)
f.interact(game)
got = {k: inv.count(k) - v for k, v in before.items()}
check("a fox gives its pelt (no meat since 0.12)", verb == "Skin the fox" and got == {"raw_meat": 0, "fox_pelt": 1}, "%s: %s" % (verb, got))

# ====================================================================== ducks
ducks = [who("duck_%d" % k) for k in range(5)]
flock = game.creatures.flock
wl = cfg.WATER_LEVEL
check("five ducks swim on the lake, drakes and ducks",
      all(d.alive and d.state == "swim" and abs(d.z - wl) < 1e-6 and ter.height(d.x, d.y) < wl - 0.3 for d in ducks)
      and sorted(d.name for d in ducks) == ["Drake", "Drake", "Drake", "Duck", "Duck"] and len(flock.spots) >= 10,
      "%d places on the water to come down at" % len(flock.spots))
away(flock.home[0] + 120.0, flock.home[1])
start_at = [(d.x, d.y) for d in ducks]
seen = set()
live(ducks, 150.0, each=lambda t: seen.update(d.state for d in ducks))
moved = [math.hypot(d.x - x, d.y - y) for d, (x, y) in zip(ducks, start_at)]
check("left alone they paddle about and dip for food, and stay on the water",
      seen == {"swim", "dab"} and max(moved) > 2.0 and all(ter.height(d.x, d.y) < wl - stats.DUCK["draught"] and d.z == wl for d in ducks)
      and all(math.hypot(d.x - flock.home[0], d.y - flock.home[1]) < stats.DUCK["roam"] + 6.0 for d in ducks),
      "%s, moved %.1f m at most" % (sorted(seen), max(moved)))
near = min(ducks, key=lambda d: d.x)
away(near.x - 8.0, near.y)
for d in ducks:
    d.sense_timer = 0.0
n0 = len(played)
live(ducks, 1.0)
up = [d.state for d in ducks]
check("when the ranger comes near they get up, all of them, with a clatter of wings",
      all(s == "fly" for s in up) and "flutter" in played[n0:] and all(d.wings_out and d.geom.isHidden() and not d.geom_fly.isHidden() for d in ducks),
      "%s; heard %s" % (up, sorted(set(played[n0:]))))
high = [0.0]
t_down = [None]


def flying(t):
    high[0] = max(high[0], max(d.z for d in ducks))
    if t_down[0] is None and all(d.state in ("swim", "dab") for d in ducks):
        t_down[0] = t


live(ducks, 60.0, each=flying)
dist = [math.hypot(d.x - p.x, d.y - p.y) for d in ducks]
check("they fly over the water and come down again far from him",
      t_down[0] is not None and min(dist) >= stats.DUCK["far"] * 0.9 and high[0] > 6.0
      and all(d.z == wl and ter.height(d.x, d.y) < wl - stats.DUCK["draught"] and not d.wings_out for d in ducks),
      "down after %s s, %.0f to %.0f m from him, %.1f m high" % (t_down[0], min(dist), max(dist), high[0]))
check("a duck and a wing beat can be heard", {"quack", "flutter", "song"} <= {s[0] for s in soundgen.SOUNDS} and {"quack", "flutter", "song"} <= set(soundmod.SHOTS))
v = ducks[1]
others = [d for d in ducks if d is not v]
v.take_damage(50.0, p, (p.x, p.y, p.z), "arrow")
live(ducks, 1.0)
check("one that is shot on the water lies there; the others get up", not v.alive and v.z == wl and all(d.state == "fly" for d in others),
      str([d.state for d in ducks]))
t = 0.0
while ter.height(v.x, v.y) < wl - stats.DUCK["wade"] and t < 400.0:
    live([v], 5.0)
    t += 5.0
check("it drifts to where a man can wade", ter.height(v.x, v.y) >= wl - stats.DUCK["wade"] - 0.02 and v.z == wl,
      "after %.0f s it lies where the water is %.2f m deep" % (t, wl - ter.height(v.x, v.y)))
before = {k: inv.count(k) for k in ("raw_meat", "feather")}
away(v.x + 0.7, v.y)
verb = v.prompt(game)
v.interact(game)
got = {k: inv.count(k) - b for k, b in before.items()}
check("a duck gives one piece of meat and three feathers", verb == "Pluck the duck" and got == {"raw_meat": 1, "feather": 3}, "%s: %s" % (verb, got))
d = others[0]
if d.state != "fly":
    d.flee_from(p.x, p.y)
live([d], 3.0)
z_shot = d.z
d.take_damage(50.0, p, (p.x, p.y, p.z), "arrow")
live([d], 5.0)
check("one that is shot in the air falls", z_shot > 3.0 and not d.alive and abs(d.z - d.floor()) < 0.02, "from %.1f m to %.2f m" % (z_shot, d.z))

# ====================================================================== blood on the bodies themselves
game.new_game()
step(game, 5)
p = game.player
inv = p.inventory
quiet()
world.sky.set_hour(12.0)
deer = who("deer_meadow_0")
check("a body shows no wound to begin with", deer.wounds == [] and who("bandit_guard").wounds == [])
away(deer.x + 60.0, deer.y + 60.0)
fx, fy = heading_vec(deer.yaw)
rx, ry = fy, -fx                                   # its right side
game.projectiles.shoot((deer.x + rx * 6.0, deer.y + ry * 6.0, deer.z + 0.98), (-rx, -ry, 0.0), 60.0, 5.0, p)
step(game, 20)
w = deer.wounds[0] if deer.wounds else (0.0, 0.0, 0.0, 0.0)
check("an arrow that goes home leaves a wound on the skin where it went in: on the flank it struck",
      len(deer.wounds) == 1 and deer.alive and 0.10 < w[0] < 0.26 and 0.75 < w[2] < 1.20 and abs(w[3] - stats.BLOOD["wound"]["arrow"]) < 1e-6,
      "in the body's own space: %s" % [round(q, 2) for q in w])
bandit = who("bandit_guard")
fx, fy = heading_vec(bandit.yaw)


def blood_seen():
    """How much of the picture before the bandit is the colour of blood."""
    game.state = "menu"
    game.hud.show(False)
    p.view.set_visible(False)
    game.camera.setPos(bandit.x + fx * 2.3, bandit.y + fy * 2.3, bandit.z + 1.25)
    game.camera.lookAt(bandit.x, bandit.y, bandit.z + 1.1)
    game.graphicsEngine.renderFrame()              # (a picture from this place, not from the ranger's eyes)
    game.graphicsEngine.renderFrame()
    path = os.path.join(OUT, "wound_bandit.png")
    game.win.saveScreenshot(Filename.fromOsSpecific(path))
    im = Image.open(path).convert("RGB")
    game.hud.show(True)
    p.view.set_visible(True)
    game.state = "play"
    a = np.asarray(im.crop((im.size[0] // 2 - 110, im.size[1] // 2 - 170, im.size[0] // 2 + 110, im.size[1] // 2 + 170))).astype(int)
    # (dull red, as it comes out in the shade: the bandit's sash and scarf have that colour too)
    return int(((a[:, :, 0] > 70) & (a[:, :, 1] < 0.62 * a[:, :, 0]) & (a[:, :, 2] < 0.72 * a[:, :, 0])).sum())


place(game, bandit.x + 30.0, bandit.y + 30.0)
step(game, 3)
red0 = blood_seen()
front = (bandit.x + fx * 0.3, bandit.y + fy * 0.3, bandit.z + 1.22)
bandit.wound(front, (-fx, -fy, 0.0), stats.BLOOD["wound"]["axe"])
step(game, 3)
red1 = blood_seen()
check("a blow of the axe to the chest shows on the chest: blood, with a run below it", len(bandit.wounds) == 1 and red1 > red0 + 150,
      "%d pixels of that colour before, %d after" % (red0, red1))
for k in range(6):
    bandit.wound((bandit.x + fx * 0.3, bandit.y + fy * 0.3, bandit.z + 0.5 + 0.15 * k), (-fx, -fy, 0.0), 0.05)
check("a body shows four wounds at most: the newest", len(bandit.wounds) == 4)
kept = [list(q) for q in bandit.wounds]
check("saving", game.save_game("slot5"))
bandit.wounds = []
bandit.show_wounds()
check("loading", game.load_game("slot5"))
step(game, 3)
p = game.player
inv = p.inventory
bandit = who("bandit_guard")
deer = who("deer_meadow_0")
check("wounds are kept in a saved game", len(bandit.wounds) == 4 and np.allclose(bandit.wounds, kept, atol=1e-4) and len(deer.wounds) == 1)
deer.take_damage(9999.0, p, None, "melee")
deer.respawn()
check("the deer that comes in its place has none", deer.wounds == [] and deer.alive)
check("friends are never struck, so they never bleed", who("garrick").ray_hit((0, 0, 0), (1, 0, 0), 5.0) is None and who("garrick").wounds == [])

# ====================================================================== the stranger's bed, his pipe, his song, his sleep
quiet()
s = who("stranger")
bed = game.stranger_bed
fire = world.lookout_fire
lx, ly, lz = ter.lookout
world.sky.set_hour(15.0)
s.snap()
place(game, lx - ter.lookout_view[0] * 4.0, ly - ter.lookout_view[1] * 4.0)
step(game, 5)
far_fire = math.hypot(bed.pos[0] - fire.pos[0], bed.pos[1] - fire.pos[1])
check("his bed lies beside his fire on the lookout: a blanket on a fur",
      1.8 < far_fire < stats.FIRE["sleep_reach"] and not world.root.find("**/stranger_fur").isEmpty()
      and math.hypot(bed.pos[0] - lx, bed.pos[1] - ly) < cfg.LOOKOUT_RADIUS - 0.8, "%.1f m from the fire" % far_fire)
check("by day he stands at the wall and looks out; his bed is free",
      s.doing == "day" and s.body.sit == 0.0 and s.body.lie == 0.0 and math.hypot(s.x - s.stand[0], s.y - s.stand[1]) < 0.1
      and s.prompt(game) == "Talk to Stranger" and bed.prompt(game) == "Sleep on the stranger's blanket")
blankets = inv.count("blanket")
loose = [q for q in game.pickups.items if q.item == "blanket" and math.hypot(q.pos[0] - bed.pos[0], q.pos[1] - bed.pos[1]) < 4.0]
place(game, bed.pos[0] - 1.2, bed.pos[1])
face(*bed.pos)
step(game, 4)
target = game.target
inp.use = True
step(game, 4)
check("the ranger may lie down on it (he is asked until when), but it is not his to take",
      target is bed and game.state == "dialogue" and game.dialogue.npc is game.rest and inv.count("blanket") == blankets and not loose,
      "looking at %s, state %s" % (type(target).__name__, game.state))
game.end_dialogue()
step(game, 2)
world.sky.set_hour(21.0)
s.snap()
away(lx - 40.0, ly + 40.0)
n0 = len(played)
acts = set()
live([s], 70.0, each=lambda t: acts.add((s.body.action, round(s.body.action_t, 1))))
songs = played[n0:].count("song")
check("in the evening he sits on the log by his fire with his pipe, and sings a few bars now and then",
      s.doing == "fire" and s.body.sit > 0.95 and s.has_pipe and math.hypot(s.x - s.seat[0], s.y - s.seat[1]) < 0.05
      and 2 <= songs <= 5 and game.flags.get("song_heard") and len({a for a in acts if a[0] == "smoke"}) > 5 and s.prompt(game) == "Talk to Stranger",
      "%d songs in 70 s, poses of the pipe hand: %d" % (songs, len(acts)))
world.sky.set_hour(23.1)
live([s], 15.0)
check("at eleven he lies down on his bed and sleeps: he is not spoken to, and his bed is taken",
      s.doing == "sleep" and s.body.lie > 0.97 and s.asleep and not s.has_pipe and s.prompt(game) is None and bed.prompt(game) is None
      and math.hypot(s.x - bed.pos[0], s.y - bed.pos[1]) < 0.8, "lying %.2f, %.2f m from the middle of the bed" % (s.body.lie, math.hypot(s.x - bed.pos[0], s.y - bed.pos[1])))
n0 = len(played)
live([s], 40.0)
check("and he neither smokes nor sings in his sleep", "song" not in played[n0:] and s.body.action is None)
world.sky.set_hour(6.1)
live([s], 15.0)
check("at six he is up again and back at the wall", s.doing == "day" and s.body.lie < 0.02 and not s.asleep
      and math.hypot(s.x - s.stand[0], s.y - s.stand[1]) < 0.35 and bed.prompt(game) == "Sleep on the stranger's blanket")
world.sky.set_hour(21.0)
s.snap()
away(bed.pos[0], bed.pos[1])
world.sky.set_hour(23.3)
live([s], 12.0)
check("if the ranger lies in his bed at eleven, he nods off on the log instead",
      s.doing == "doze" and s.asleep and s.body.sit > 0.95 and s.body.lie < 0.02 and s.prompt(game) is None)
away(lx - 40.0, ly + 40.0)
live([s], 12.0)
check("and goes to bed when it is free again", s.doing == "sleep" and s.body.lie > 0.9)
world.sky.set_hour(22.0)
s.snap()
place(game, bed.pos[0] - 0.4, bed.pos[1])
step(game, 3)
p.health = 30.0
game.sleep(False, 6.5)
step(game, 220)
check("a night on his bed, by his fire, is a warm one", game.state == "play" and p.health > 99.0 and s.doing == "day"
      and abs(world.sky.hour - 6.5) < 0.2, "health %.0f at %.1f h" % (p.health, world.sky.hour))
world.sky.set_hour(12.0)

# ====================================================================== the glacier
ice = (ter.ice_map > 0.5) & (ter.cap_mask < 0.01)          # (the glacier and its field: not the sheet over the north)
area = float(ice.sum()) * ter.step ** 2
check("the glacier is about three times as large as it was (3600 square metres)", 2.5 * 3600.0 <= area <= 3.3 * 3600.0, "%.0f square metres" % area)
check("it reaches far to the north, up to mountains that were not there",
      ter.ice_at(250.0, 0.0) > 0.5 and ter.ice_at(250.0, 45.0) > 0.5 and ter.height(250.0, 80.0) > 80.0 and ter.ice_at(250.0, 80.0) < 0.5,
      "the land at (250, 80): %.0f m" % ter.height(250.0, 80.0))
sx, sy, sz = ter.river["source"]
check("the old tongue below the icefall is as it was, and the river still comes out of its snout",
      ter.ice_at(200.0, -60.0) > 0.5 and abs(ter.height(200.0, -60.0) - 57.67) < 0.05 and math.hypot(sx - 177.5, sy + 55.0) < 0.05
      and abs(sz - 45.86) < 0.05 and abs(ter.high_top[2] - 64.26) < 0.05 and abs(ter.orc_post[2] - 62.42) < 0.05,
      "ice at (200, -60): %.1f m; the spring at (%.1f, %.1f, %.1f)" % (ter.height(200.0, -60.0), sx, sy, sz))
icefall = ter.height(233.0, -60.0) - ter.height(224.0, -60.0)
check("an icefall across the tongue: above it the ice lies higher", icefall > 5.0 and ter.height(233.0, -60.0) > cfg.ICE["level"] - 1.0, "%.1f m" % icefall)
txs = [q[0] for q in cfg.GLACIER_TRAIL]
tys = [q[1] for q in cfg.GLACIER_TRAIL]
walls = []
for x in (238, 241, 244, 247, 265):                  # (between 250 and 263 the gully opens the northern wall)
    ty = float(np.interp(x, txs, tys))
    z = ter.height(x, ty)
    walls.append((ter.height(x, ty + 8.0) - z, ter.height(x, ty - 8.0) - z, ter.ice_at(x, ty + 8.0), ter.ice_at(x, ty - 8.0), ter.ice_at(x, ty)))
check("south of the trail lies ice too: for a stretch the trail runs in a canyon between two walls of ice",
      all(n > 5.0 and s_ > 5.0 and a > 0.5 and b > 0.5 and c < 0.5 for n, s_, a, b, c in walls),
      "walls of %.1f to %.1f m" % (min(min(q[0], q[1]) for q in walls), max(max(q[0], q[1]) for q in walls)))
for cid in ("orc_0", "orc_1", "orc_archer"):         # (nobody disturbs the walks)
    who(cid).take_damage(99999.0, None, None, "melee")
step(game, 3)
(rx0, ry0), (rx1, ry1) = cfg.ICE_RAMP[0], cfg.ICE_RAMP[-1]
held = []
for name, (ax, ay, gx, gy) in (("north", (246.0, -89.2, 246.5, -80.0)), ("south", (246.0, -89.2, 246.5, -99.0)),
                                ("west end", (231.5, -92.0, 236.0, -84.0)), ("east end", (270.5, -88.0, 266.0, -81.0))):
    place(game, ax, ay)
    step(game, 3)
    z0 = p.z
    ok, t, lo, hi = walk([(gx, gy)], 6.0)
    held.append((name, round(hi - z0, 1)))
check("the walls of ice cannot be climbed", all(rise < 1.5 for _n, rise in held), str(held))
place(game, rx0 - 2.0, ry0 - 0.2)
step(game, 3)
z0 = p.z
game.flags.pop("seen_ice", None)
ok, t, lo, hi = walk([cfg.ICE_RAMP[1], (rx1, ry1), (rx1 - 2.0, ry1 + 6.0)], 40.0)
step(game, 40)
check("a gully in the canyon's northern wall is the way up on to the ice", ok and p.z > z0 + 6.0 and ter.ice_at(p.x, p.y) > 0.5
      and game.flags.get("seen_ice"), "from %.1f m up to %.1f m in %.1f s" % (z0, p.z, t))
ok, t, lo, hi = walk([(rx1, ry1), cfg.ICE_RAMP[1], (rx0, ry0 - 0.5)], 40.0)
check("and down again", ok and abs(p.z - z0) < 0.6 and p.health > 99.0, "%.1f m, health %.0f" % (p.z, p.health))

# the walk search: is the gully the only way up?
hmap = ter.hmap
gy_, gx_ = np.gradient(hmap.astype(np.float64), ter.step)
steepness = np.hypot(gx_, gy_)
xs = -ter.half + np.arange(hmap.shape[1]) * ter.step
ys = -ter.half + np.arange(hmap.shape[0]) * ter.step
X, Y = np.meshgrid(xs, ys)
x0, x1, y0, y1 = cfg.HIGH_EAST
room = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1) & (X > 150.0)


def cell(x, y):
    return int(round((y + ter.half) / ter.step)), int(round((x + ter.half) / ter.step))


def reach(start_at, closed=None, lenient=1.3):
    """Where a walker gets from a place: down any drop, but up only where the land is not too steep
    (the game stops him at 1.15; this search lets him try at 1.3)."""
    got = np.zeros(hmap.shape, dtype=bool)
    q = deque([cell(*start_at)])
    got[q[0]] = True
    while q:
        i, j = q.popleft()
        z = hmap[i, j]
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a, b = i + di, j + dj
            if 0 <= a < hmap.shape[0] and 0 <= b < hmap.shape[1] and not got[a, b] and room[a, b]:
                if closed is not None and closed[a, b]:
                    continue
                if hmap[a, b] <= z + 0.02 or steepness[a, b] < lenient:
                    got[a, b] = True
                    q.append((a, b))
    return got


level = cfg.ICE["level"]
upper = ice & (X > 215.0) & (Y > -92.0) & (hmap > level - 1.5)
tier2 = upper & (hmap > level + cfg.ICE["rise"][0] * (Y + 86.0) + cfg.ICE["rise"][1] * (X - 230.0) + 4.0)
tier1 = upper & ~tier2
south = ice & (Y < -91.0) & (X > 228.0) & (hmap > level - 1.5)
d_ramp = np.full(hmap.shape, 99.0)
for (ax, ay), (bx, by) in zip(cfg.ICE_RAMP[:-1], cfg.ICE_RAMP[1:]):
    vx, vy = bx - ax, by - ay
    tt = np.clip(((X - ax) * vx + (Y - ay) * vy) / (vx * vx + vy * vy), 0.0, 1.0)
    d_ramp = np.minimum(d_ramp, np.hypot(X - (ax + vx * tt), Y - (ay + vy * tt)))
top = (cfg.HIGH_TOP[0], cfg.HIGH_TOP[1])
got = reach(top)
check("from the top of the pass a walker comes on to the field of ice, and to the orcs' place and the far meadow as before",
      (got & tier1).sum() > 0.9 * tier1.sum() and got[cell(*cfg.ORC_POST)] and got[cell(*cfg.FAR_MEADOW)] and got[cell(*cfg.ICE_MAN)],
      "%d %% of the field" % (100 * (got & tier1).sum() / tier1.sum()))
shut = reach(top, closed=d_ramp < 3.6)
check("with the gully shut there is no way up: the canyon is the only access",
      (shut & upper).sum() == 0 and shut[cell(*cfg.ORC_POST)], "%d places of the upper ice reached" % (shut & upper).sum())
check("above the upper icefall nobody comes, and on the ice south of the trail only over the bridge",
      (got & tier2).sum() == 0 and (got & south).sum() == 0 and tier2.sum() > 800 and south.sum() > 200,
      "%d and %d places reached of %d and %d" % ((got & tier2).sum(), (got & south).sum(), tier2.sum(), south.sum()))
back = reach((cfg.ORC_POST[0], cfg.ORC_POST[1]))
check("and the trail is open both ways", back[cell(*top)])

# the bridge of ice
br = lm.ice_bridge
under, over = br.profile(0.0)
floor = ter.height(br.cx, br.cy)
ends = (ter.height(*br.world(br.half, 0.0)), ter.height(*br.world(-br.half, 0.0)))
check("a bridge of ice spans the canyon, from wall to wall, high over the trail",
      under - floor > 4.5 and 1.2 < over - under < 2.5 and abs(br.profile(br.half)[1] - ends[0]) < 0.05 and abs(br.profile(-br.half)[1] - ends[1]) < 0.05
      and min(ends) > floor + 6.0 and not world.root.find("**/glacier_things").isEmpty(),
      "the trail at %.1f m, its underside at %.1f m, its top at %.1f m, the ice at its ends at %.1f and %.1f m" % (floor, under, over, ends[0], ends[1]))
hit = phys.segment_hit((br.cx, br.cy, over + 3.0), (br.cx, br.cy, floor + 0.5))
check("it is solid: it carries a man, stops an arrow, and leaves room under it",
      abs(phys.ground(br.cx, br.cy, over + 0.2) - over) < 1e-6 and abs(phys.ground(br.cx, br.cy, floor + 0.2) - floor) < 1e-6
      and hit is not None and hit[1] == "stone" and abs(over + 3.0 - hit[0] * (over + 2.5 - floor) - over) < 0.2
      and phys.ceiling(br.cx, br.cy, floor, cfg.PLAYER_HEIGHT if hasattr(cfg, "PLAYER_HEIGHT") else 1.8) is None, str(hit))
ux, uy = br.ay, -br.ax
place(game, br.cx - ux * 9.0, br.cy - uy * 9.0)
step(game, 3)
ok1, t1, lo1, hi1 = walk([(br.cx + ux * 9.0, br.cy + uy * 9.0)], 15.0)
ok2, t2, lo2, hi2 = walk([(br.cx - ux * 9.0, br.cy - uy * 9.0)], 15.0)
check("the trail runs on under it", ok1 and ok2 and hi1 - lo1 < 0.5, "%.1f s and %.1f s" % (t1, t2))
place(game, rx1, ry1)
step(game, 3)
n_end = br.world(br.half + 2.0, 0.0)
s_end = br.world(-br.half - 3.0, 0.0)
ok, t, lo, hi = walk([n_end], 30.0)
ok2, t2, lo2, hi2 = walk([s_end], 20.0)
check("and from the field of ice a man walks over it to the ice south of the canyon",
      ok and ok2 and lo2 > floor + 6.0 and hi2 <= over + 0.2 and p.health > 99.0 and ter.ice_at(p.x, p.y) > 0.5 and p.y < br.cy - br.half,
      "heights on the way over: %.1f to %.1f m" % (lo2, hi2))
finds = lm.ice_finds
pack = sorted((q.item, q.count) for q in game.pickups.items if q.fixed_id in ("ice_flares", "ice_arrows", "ice_cloth"))
ok, t, lo, hi = walk([(finds["flares"][0], finds["flares"][1])], 15.0, 1.0)
check("a pack lies there: flares, arrows, linen", ok and pack == [("arrow", 10), ("cloth", 2), ("flare", 2)]
      and math.hypot(finds["flares"][0] - p.x, finds["flares"][1] - p.y) < 1.2, str(pack))
flares = inv.count("flare")
q = next(q for q in game.pickups.items if q.fixed_id == "ice_flares")
face(*q.pos)
step(game, 4)
inp.use = True
step(game, 4)
check("it can be taken", inv.count("flare") == flares + 2, "looking at %s" % getattr(game.target, "item", game.target))
ok, t, lo, hi = walk([s_end, n_end], 30.0)
check("and the way back over the bridge holds as well", ok and p.z > floor + 6.0)

# the dead man in the ice
mx, my, mz = lm.ice_man
ok, t, lo, hi = walk([(250.0, -40.0), (mx + 1.2, my - 1.5)], 90.0, 1.3)
by_him = sorted((q.item, q.count) for q in game.pickups.items if q.fixed_id in ("ice_letter", "ice_purse", "ice_boots", "ice_rope")
                and math.hypot(q.pos[0] - mx, q.pos[1] - my) < 2.0)
check("far up the ice, under the upper icefall, lies a dead man with what he had: a letter, a purse, nailed boots, rope",
      ok and by_him == [("coin", 46), ("letter", 1), ("nail_boots", 1), ("rope", 3)] and my > 0.0 and ter.ice_at(mx, my) > 0.5,
      "%s, reached in %.0f s" % (by_him, t))
book = {q["id"]: q for q in QUESTS}["ice"]
check("the quest book knows of the glacier by now", book["known"](game) and not book["done"](game) and "gully" in book["text"](game))
coins = inv.coins
for fid in ("ice_purse", "ice_letter", "ice_boots", "ice_rope"):
    q = next(q for q in game.pickups.items if q.fixed_id == fid)
    place(game, q.pos[0] + 0.9, q.pos[1] - 0.6)
    face(*q.pos)
    step(game, 4)
    inp.use = True
    step(game, 4)
step(game, 40)
text = book["text"](game)
check("his things can be taken, and the letter is in the quest book",
      inv.coins == coins + 46 and inv.count("letter") == 1 and inv.count("nail_boots") == 1 and inv.count("rope") == 3
      and game.flags.get("ice_letter") and book["done"](game) and "captain of the watch" in text and "pack" not in text.split("came to the valley")[1],
      "coins +%d, letter %d, boots %d, rope %d" % (inv.coins - coins, inv.count("letter"), inv.count("nail_boots"), inv.count("rope")))
place(game, mx + 1.2, my - 1.5)
step(game, 3)
z0 = p.z
ok, t, lo, hi = walk([(mx, my + 16.0)], 12.0)
check("the upper icefall stops him: no way up there", hi - z0 < 2.0 and p.y < cfg.HIGH_EAST[3] + 0.01, "he comes to y = %.1f and rises %.1f m" % (p.y, hi - z0))


def dash():
    """How far he gets in half a second from a stand, on the ice."""
    place(game, 250.0, -40.0)
    step(game, 30)
    p.vx = p.vy = 0.0
    p.yaw = 0.0
    y_ = p.y
    inp.move_y = 1.0
    step(game, 30)
    inp.move_y = 0.0
    far_ = p.y - y_
    step(game, 30)
    return far_


bare = dash()
inv.remove("nail_boots", 1)
inv.worn["boots"] = "nail_boots"
shod = dash()
inv.worn["boots"] = None
check("on the ice the feet find little hold; with the dead man's nailed boots they do",
      shod > 1.6 * bare and stats.ITEMS["nail_boots"]["kind"] == "boots" and inv.amount("grip") == 0.0,
      "half a second from a stand: %.2f m without, %.2f m with them" % (bare, shod))

# ====================================================================== the orcs' patrol
game.new_game()
step(game, 5)
p = game.player
inv = p.inventory
quiet()
world.sky.set_hour(10.0)
a, b, arch = who("orc_0"), who("orc_1"), who("orc_archer")
fx, fy, _fz = lm.orc_fire
post = (arch.x, arch.y)
check("a new game finds the orcs at their fire", math.hypot(a.x - fx, a.y - fy) < 5.0 and math.hypot(b.x - fx, b.y - fy) < 5.0)
west = [0.0]
east = [0.0]
apart = []
near_ice = [99.0]


def round_(t):
    far = math.hypot(a.x - fx, a.y - fy)
    if a.x < fx:
        west[0] = max(west[0], far)
    else:
        east[0] = max(east[0], far)
    apart.append(math.hypot(a.x - b.x, a.y - b.y))
    if int(t * 20) % 40 == 0:
        for r in (4.0, 8.0, 12.0):
            for k in range(8):
                if ter.ice_at(a.x + math.cos(k * 0.785) * r, a.y + math.sin(k * 0.785) * r) > 0.5:
                    near_ice[0] = min(near_ice[0], r)


live([a, b, arch], 420.0, each=round_)
mid = sorted(apart)[len(apart) // 2]
check("the two with spears keep a patrol on the trail: down towards the far meadow and back, and a little way towards the glacier",
      east[0] > stats.ORC["east"] - 8.0 and stats.ORC["west"] - 4.0 < west[0] < stats.ORC["west"] + 4.0,
      "%.0f m towards the far meadow, %.0f m towards the glacier" % (east[0], west[0]))
check("but not all the way to the glacier", near_ice[0] > 12.0 and west[0] < 20.0, "the ice was never within 12 m of them")
check("one goes a few steps behind the other, and the archer stays on his rocks",
      2.5 < mid < 5.5 and max(apart) < 9.0 and math.hypot(arch.x - post[0], arch.y - post[1]) < 0.5 and a.state == "guard" and b.state == "guard",
      "mostly %.1f m apart, %.1f m at most" % (mid, max(apart)))
world.sky.set_hour(23.0)
live([a, b, arch], 300.0)
check("by night they stay at their fire", math.hypot(a.x - fx, a.y - fy) < 6.0 and math.hypot(b.x - fx, b.y - fy) < 8.0 and a.speed == 0.0,
      "%.1f m and %.1f m from it" % (math.hypot(a.x - fx, a.y - fy), math.hypot(b.x - fx, b.y - fy)))
world.sky.set_hour(10.0)
a.timer = 0.0
live([a, b], 30.0)
hx, hy = heading_vec(a.yaw)
place(game, a.x + hx * 11.0, a.y + hy * 11.0)        # in the first one's way
a.sight = b.sight = stats.ORC["sight"]
live([a, b], 4.0)
check("on patrol they see a ranger who stands in their way", a.state in ("alert", "chase", "attack") or b.state in ("alert", "chase", "attack"),
      "%s, %s" % (a.state, b.state))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
