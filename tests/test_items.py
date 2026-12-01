"""The second round of wishes: solid steps, calling off a drawn bow, arrows that break, ducking,
the flare and the fire striker, the water bottle and thirst."""
import math
import sys

import numpy as np
from PIL import Image

from harness import place, shot, start, step

from game import config as cfg
from game import stats
from game import tower as tw
from game.meshgen import Mesh
from game.player import arrow_speed

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
inv = p.inventory
world = game.world
phys = world.physics
tower = world.tower
fails = 0
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0
game.hud.clear_messages()
stats.NOISE["arrow_people"] = 0.0           # here nobody goes to look where an arrow struck


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def messages():
    return [line[2] for line in game.hud.lines]


def lightness(name):
    im = np.asarray(Image.open(shot(game, name)).convert("L"), dtype=np.float32)
    return float(im[im.shape[0] // 2:].mean())


# ====================================================================== the steps of the stair
block = Mesh()
tower._block(block, 10.0, 30.0, 0.0, 1.0, faces="oitbse", sub=2)
v = block.pos.astype(np.float64)
t = block.tri.astype(int)
faces = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
agree = np.einsum("ij,ij->i", faces, block.nrm[t[:, 0]].astype(np.float64))
check("every face of a stone block faces outward, so no step can be looked through", bool((agree > 0.0).all()),
      "%d of %d" % (int((agree > 0.0).sum()), len(agree)))

# ====================================================================== calling off a drawn bow
place(game, 62.0, -40.0, 0.0, 5.0)
p.select("bow")
step(game, 45)
a0 = p.arrows()
inp.rmb_held = True
step(game, 50)
drawn = p.draw
inp.lmb = True
step(game, 1)
step(game, 40)
check("a left click calls off a drawn bow, and it stays down while the right button is still held",
      drawn > 0.4 and p.wstate == "idle" and p.draw < 0.05 and p.arrows() == a0,
      "%.2f then %.2f, %s" % (drawn, p.draw, p.wstate))
inp.rmb_held = False
step(game, 5)
inp.rmb_held = True
step(game, 30)
check("after letting go, the bow can be drawn again", p.wstate == "draw" and p.draw > 0.2)
inp.lmb = True
step(game, 2)
inp.rmb_held = False
step(game, 20)
game.projectiles.clear()

# ====================================================================== arrows that break
check("the chances are in the stats file", set(stats.ARROW_KEEP) == {"wood", "stone", "creature", "ground"})
trees = [c for c in phys.nearby(62.0, -40.0, 45.0) if c.kind == "tree" and world.terrain.height(c.x, c.y) > 0.5]
tree = min(trees, key=lambda c: math.hypot(c.x - 62.0, c.y + 40.0))
tree_z = world.terrain.height(tree.x, tree.y) + 1.4
kept = {}
for what, chance in (("wood", 0.80), ("ground", 0.50), ("stone", 0.10)):
    stats.ARROW_KEEP[what] = chance
    n0 = len([q for q in game.pickups.items if q.stuck])
    for k in range(60):
        if what == "wood":
            game.projectiles.shoot((tree.x + 3.0, tree.y, tree_z), (-1.0, 0.0, 0.0), 60.0, 10.0, p)
        elif what == "ground":
            gx = 64.0 + 0.2 * k
            game.projectiles.shoot((gx, -44.0, world.terrain.height(gx, -44.0) + 2.0), (0.0, 0.0, -1.0), 60.0, 10.0, p)
        else:
            x, y, z = tower.point(100.0, tw.RO + 3.0, 2.0)
            game.projectiles.shoot((x, y, z), (tower.cx - x, tower.cy - y, 0.0), 60.0, 10.0, p)
        step(game, 8)
    kept[what] = len([q for q in game.pickups.items if q.stuck]) - n0
    stats.ARROW_KEEP[what] = 1.0
    for q in [q for q in game.pickups.items if q.stuck]:
        game.pickups.remove(q)
check("of 60 arrows about 48 stay whole in wood, 30 in the ground and 6 on stone",
      38 <= kept["wood"] <= 56 and 20 <= kept["ground"] <= 40 and 1 <= kept["stone"] <= 14, str(kept))
deer = game.creatures.by_id["deer_wood_3"]
deer.sense_base = deer.sense_speed = 0.0
deer.state = "idle"
deer.timer = 9999.0
deer.graze = 0.0
step(game, 2)
heart = deer.vitals()[1]
fx, fy = -math.sin(math.radians(deer.yaw)), math.cos(math.radians(deer.yaw))
stats.ARROW_KEEP["creature"] = 0.0
game.projectiles.shoot((heart[0] + fy * 8.0, heart[1] - fx * 8.0, heart[2] + 0.04), (-fy, fx, 0.0), arrow_speed(1.0), 58.0, p)
step(game, 30)
check("an arrow that breaks in an animal does not come back with the skinning", not deer.alive and deer.stuck_arrows == 0,
      "alive %s, arrows %d" % (deer.alive, deer.stuck_arrows))
stats.ARROW_KEEP["creature"] = 1.0

# ====================================================================== ducking
g = game.creatures.by_id["bandit_guard"]
g.sight = 26.0
times = {}
fx, fy = -math.sin(math.radians(g.yaw)), math.cos(math.radians(g.yaw))
for ducked in (False, True):
    g.state = "guard"
    g.aware = 0.0
    place(game, g.x + fx * 13.0, g.y + fy * 13.0)
    inp.duck = ducked
    for i in range(500):
        step(game)
        if g.aware >= 1.0 or g.state != "guard":
            break
    times[ducked] = i
    g.state = "guard"
    g.aware = 0.0
    place(game, 62.0, -40.0)
    step(game, 5)
inp.duck = False
step(game, 30)
g.sight = 0.0
check("13 m in front of a guard: upright the ranger is found out, ducking he is not",
      times[False] < 200 and times[True] >= 499, str(times))
doe = game.creatures.by_id["deer_wood_0"]
r_up = doe.notice_radius()
inp.duck = True
step(game, 30)
r_down = doe.notice_radius()
inp.duck = False
step(game, 30)
check("a deer notices a ducking ranger at well under half the distance", r_down < 0.45 * r_up,
      "%.1f m against %.1f m" % (r_down, r_up))

# ====================================================================== the flare and the fire striker
place(game, 62.0, -40.0, 0.0, 0.0)
world.sky.set_hour(0.5)
step(game, 10)
check("the ranger sets out with a flare, a fire striker and a water bottle",
      inv.has("flare") and inv.has("firestriker") and inv.has("bottle"))
game.key_down("5")
game.key_up("5")
step(game, 40)
dark = lightness("view_flare_dark")
check("key 5 takes the flare in the hand, unlit", p.weapon == "flare" and not p.flare_lit)
check("it can be lit", p.light_flare() and p.flare_lit)
step(game, 40)
lit = lightness("view_flare_lit")
check("and the night around the ranger becomes bright", lit > dark * 1.4 and lit > dark + 12.0,
      "%.0f against %.0f" % (lit, dark))
left0 = p.flare_left
step(game, 120)
check("it burns down while it is lit", abs((left0 - p.flare_left) - 2.0) < 0.05, "%.2f s in 2 s" % (left0 - p.flare_left))
p.select("knife")
step(game, 60)
left1 = p.flare_left
step(game, 60)
check("put away, it goes out and keeps what is left", not p.flare_lit and p.flare_left == left1)
dmg = {}
for burning in (False, True):
    p.select("flare")
    step(game, 40)
    if burning:
        p.light_flare()
        step(game, 5)
    g.max_health = g.health = 500.0
    g.state = "guard"
    g.aware = 0.0
    gx, gy = -math.sin(math.radians(g.yaw)), math.cos(math.radians(g.yaw))
    place(game, g.x + gx * 1.3, g.y + gy * 1.3)
    ex, ey, ez = p.eye_pos()
    p.yaw = math.degrees(math.atan2(-(g.x - ex), g.y - ey)) % 360.0
    p.pitch = -12.0
    g.aware = 1.0
    g.state = "chase"                       # he knows: a plain blow, not a sneak attack
    g.footwork = False                      # (and he takes it: no warding off, no springing away)
    g.attack_cd = 9.0
    step(game, 1)
    h0 = g.health
    inp.lmb = True
    step(game, 40)
    dmg[burning] = h0 - g.health
    p.select("fist")
    step(game, 30)
check("a blow with the burning flare does its fire damage on top",
      dmg[False] > 5.0 and abs(dmg[True] - dmg[False] - stats.FLARE["fire_damage"]) < 0.01, str(dmg))
g.alive = False
g.removed = True
g.node.hide()
place(game, 62.0, -40.0, 0.0, 0.0)
p.light_flare()
p.flare_left = 0.4
step(game, 60)
check("after three minutes in all it is a burnt stick: no light, still a weapon",
      stats.FLARE["burn_seconds"] == 180.0 and not p.flare_lit and not inv.has("flare") and inv.has("burnt_stick")
      and p.weapon == "flare" and p.has_weapon("flare"))
check("which cannot be lit any more", not p.light_flare() and not p.flare_lit)
game.give("flare", 1)
step(game, 2)
check("a new flare burns its full time again", inv.has("flare") and p.flare_left == stats.FLARE["burn_seconds"])
fxp, fyp, fzp = world.fires[0].pos
place(game, fxp + 1.4, fyp + 0.2)
ex, ey, ez = p.eye_pos()
p.yaw = math.degrees(math.atan2(-(fxp - ex), fyp - ey)) % 360.0
p.pitch = -35.0
p.select("flare")
step(game, 40)
check("at a fire the flare can be lit too", "Light the flare" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("and it is", p.flare_lit)
p.select("fist")
world.sky.set_hour(14.0)

# ====================================================================== water
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 5)
p.water = 100.0
step(game, 600)
per_min = (100.0 - p.water) * 6.0
check("the ranger grows thirsty with time", abs(per_min - 100.0 / stats.WATER["minutes"]) < 0.05,
      "%.2f points a minute" % per_min)
full = stats.WATER["bottle_drinks"]
check("a full bottle is not drunk from without thirst", p.bottle == full and not p.use_item("bottle") and p.bottle == full)
p.water = 30.0
check("a drink from the bottle quenches", p.use_item("bottle") and abs(p.water - 30.0 - stats.WATER["drink"]) < 0.01
      and p.bottle == full - 1)
p.water = 10.0
p.stamina = 20.0
p.stamina_delay = 0.0
step(game, 60)
thirsty = p.stamina - 20.0
p.water = 100.0
p.stamina = 20.0
p.stamina_delay = 0.0
step(game, 60)
fresh = p.stamina - 20.0
check("a thirsty ranger gets his breath back more slowly", 0.0 < thirsty < 0.7 * fresh,
      "%.1f against %.1f a second" % (thirsty, fresh))
p.water = 0.0
p.health = 60.0
step(game, 240)
check("with no water at all he loses health, slowly", 58.5 < p.health < 59.5 and any("parched" in m for m in messages()),
      "%.2f" % p.health)
p.health = stats.WATER["parched_floor"]
step(game, 120)
check("but thirst alone does not kill", p.health == stats.WATER["parched_floor"] and p.alive)
p.bottle = 0
check("an empty bottle gives nothing", not p.use_item("bottle"))
lx, ly = cfg.LAKE_CENTER
west = None
for r in np.arange(5.0, 90.0, 0.5):
    if world.terrain.height(lx - r, ly) > 0.3:
        west = (lx - r - 2.0, ly)
        break
place(game, west[0], west[1], 270.0, -42.0)
for i in range(120):
    inp.move_y = 1.0
    step(game)
    if "Drink" in game.hud.prompt_text:
        break
inp.move_y = 0.0
step(game, 3)
check("at the water's edge the ranger can drink and fill the bottle", "fill the bottle" in game.hud.prompt_text,
      repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("which quenches him and fills it", p.water > 99.9 and p.bottle == full, "%.2f, %d" % (p.water, p.bottle))
p.water = 55.0
p.bottle = 2
p.flare_left = 77.0
check("saving", game.save_game("slot5"))
game.new_game()
check("loading", game.load_game("slot5"))
check("thirst, the drinks in the bottle and the flare's time are kept in a saved game",
      abs(p.water - 55.0) < 0.5 and p.bottle == 2 and abs(p.flare_left - 77.0) < 0.2,
      "%.1f %d %.1f" % (p.water, p.bottle, p.flare_left))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
