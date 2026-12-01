"""The rules that changed after the first play: the bow carries further, a wound depends on where
the animal is hit, bigger animals give more meat, health comes back only from food and only bit by
bit, feet stand on the steps of the stair, grass stays where the ranger stands, and the pack leaves
the weapons as they are."""
import math
import sys

import numpy as np

from harness import place, shot, start, step

from game import config as cfg
from game import gfx as gfxmod
from game import humanoid as hum
from game import items
from game import tower as tw
from game.player import arrow_speed

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
world = game.world
phys = world.physics
fails = 0
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0
game.hud.clear_messages()


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def messages():
    return [line[2] for line in game.hud.lines]


def calm(c):
    """An animal that stands still and notices nothing, to be shot at exactly."""
    c.sense_base = 0.0
    c.sense_speed = 0.0
    c.state = "idle"
    c.timer = 9999.0
    c.graze = 0.0
    step(game, 2)


def arrow_at(c, target, power=1.0, dist=9.0, side=1.0):
    """Shoot an arrow of a given draw from the animal's flank at a point of it. Returns the health lost."""
    fx, fy = -math.sin(math.radians(c.yaw)), math.cos(math.radians(c.yaw))
    sx, sy = fy * side, -fx * side                          # sideways of the animal
    c.state = "idle"                                        # it stands while the arrow flies
    c.timer = 9999.0
    drop = 0.5 * 9.81 * (dist / arrow_speed(power)) ** 2    # what the arrow falls on its way
    origin = (target[0] + sx * dist, target[1] + sy * dist, target[2] + drop)
    before = c.health
    game.projectiles.shoot(origin, (-sx, -sy, 0.0), arrow_speed(power), 14.0 + 44.0 * power, p)
    for _ in range(40):
        step(game)
        if not game.projectiles.flying:
            break
    return before - c.health


# ====================================================================== the bow
check("a full draw sends the arrow off at 95 m/s, half as fast again as before", abs(arrow_speed(1.0) - 95.0) < 0.5
      and arrow_speed(1.0) > 1.5 * 62.0, "%.1f m/s" % arrow_speed(1.0))
check("a snap shot is as weak as it was", 36.0 < arrow_speed(0.45) < 42.0, "%.1f m/s" % arrow_speed(0.45))
lx, ly = cfg.LAKE_CENTER
west = None
for r in np.arange(5.0, 90.0, 0.5):
    if world.terrain.height(lx - r, ly) > 0.3:
        west = (lx - r, ly)
        break
place(game, west[0], west[1], 270.0, 6.0)                   # on the west shore, looking east over the water
p.select("bow")
step(game, 45)
inp.rmb_held = True
step(game, 70)
inp.rmb_held = False
step(game, 2)
arrow = game.projectiles.flying[0]
x0, y0 = arrow.x, arrow.y
step(game, 30)
flown = math.hypot(arrow.x - x0, arrow.y - y0) if game.projectiles.flying else 0.0
check("in half a second it is more than 40 m out over the lake", flown > 40.0, "%.1f m" % flown)
step(game, 200)
game.projectiles.clear()

# ====================================================================== animals
doe = game.creatures.by_id["deer_meadow_0"]
doe2 = game.creatures.by_id["deer_meadow_1"]
stag = game.creatures.by_id["deer_meadow_2"]
rabbit = game.creatures.by_id["rabbit_3"]
place(game, 120.0, -20.0)                                   # the ranger out of the way
for c in (doe, doe2, stag, rabbit):
    calm(c)
check("a stag is tougher than a doe, a doe far tougher than a rabbit",
      stag.max_health > doe.max_health >= 80.0 and rabbit.max_health < 15.0,
      "%.0f, %.0f, %.0f" % (stag.max_health, doe.max_health, rabbit.max_health))
meat = {c.id: dict(c.loot).get("raw_meat", 0) for c in (doe, stag, rabbit)}
check("the bigger the animal, the more meat", meat[stag.id] > meat[doe.id] > meat[rabbit.id] >= 1, str(meat))

head, heart = doe.vitals()
fx, fy = -math.sin(math.radians(doe.yaw)), math.cos(math.radians(doe.yaw))
flank = (fy, -fx, 0.0)                                      # an arrow flying in from the side
into = (-flank[0], -flank[1], 0.0)
skin = (heart[0] + flank[0] * 0.27, heart[1] + flank[1] * 0.27, heart[2])
f_heart, n_heart = doe.hit_factor(skin, into, "body", "arrow")
haunch = (doe.x - fx * 0.36 + flank[0] * 0.27, doe.y - fy * 0.36 + flank[1] * 0.27, doe.z + 0.97)
f_haunch, n_haunch = doe.hit_factor(haunch, into, "body", "arrow")
f_head, n_head = doe.hit_factor((head[0] + flank[0] * 0.15, head[1] + flank[1] * 0.15, head[2]), into, "head", "arrow")
mid = (doe.x - fx * 0.05 + flank[0] * 0.27, doe.y - fy * 0.05 + flank[1] * 0.27, doe.z + 0.97)
f_mid, _ = doe.hit_factor(mid, into, "body", "arrow")
check("the nearer to the heart or the head, the worse the wound",
      f_head > f_heart > f_mid > f_haunch and f_heart > 2.2 and f_haunch < 0.8 and n_heart == "heart"
      and n_head == "head" and n_haunch is None,
      "head %.2f, heart %.2f, belly %.2f, haunch %.2f" % (f_head, f_heart, f_mid, f_haunch))

# a doe hit in the haunch
lost = arrow_at(doe, (doe.x - fx * 0.36, doe.y - fy * 0.36, doe.z + 0.97))
check("a full draw into the haunch wounds a doe but does not kill her", doe.alive and 30.0 < lost < 60.0
      and doe.state == "flee", "lost %.0f of %.0f, %s" % (lost, doe.max_health, doe.state))
check("and the game says so", any("wounded" in t for t in messages()), str(messages()))
step(game, 40)
fast = doe.flee_speed
check("a wounded doe cannot run as fast", 2.0 < doe.speed < 0.9 * fast, "%.1f of %.1f m/s" % (doe.speed, fast))
doe.state = "idle"
calm(doe)
head, heart = doe.vitals()
lost2 = arrow_at(doe, heart)
check("a second arrow, through the heart, brings her down", not doe.alive, "lost %.0f" % lost2)

# a fresh doe, heart first
calm(doe2)
doe2.health = doe2.max_health
head, heart = doe2.vitals()
lost = arrow_at(doe2, heart)
check("one full draw through the heart kills a doe outright", not doe2.alive and lost >= doe2.max_health - 0.01
      and any("heart" in t for t in messages()), "lost %.0f, %s" % (lost, messages()[:2]))
# the stag: a snap shot at the heart is not enough, a full draw at the head is
calm(stag)
stag.health = stag.max_health
head, heart = stag.vitals()
lost = arrow_at(stag, heart, power=0.45)
check("a snap shot does not kill a stag even through the heart", stag.alive and lost > 40.0, "lost %.0f of %.0f" % (lost, stag.max_health))
stag.state = "idle"
calm(stag)
head, heart = stag.vitals()
arrow_at(stag, head)
check("a full draw to the head does", not stag.alive)
calm(rabbit)
rabbit.hop = 0.0
game.projectiles.shoot((rabbit.x, rabbit.y + 0.6, rabbit.z + 2.0), (0.0, -0.6, -1.86), arrow_speed(0.45), 33.8, p)
step(game, 20)
check("any arrow kills a rabbit", not rabbit.alive)

# skinning
step(game, 80)
inv = p.inventory
got = {}
for c in (doe2, stag, rabbit):
    before = {k: inv.count(k) for k in ("raw_meat", "hide", "pelt", "antlers")}
    c.interact(game)
    got[c.id] = {k: inv.count(k) - v for k, v in before.items() if inv.count(k) - v}
check("skinning gives 4 meat and a hide for a doe, 6 meat, a hide and antlers for a stag, 1 meat and a pelt for a rabbit",
      got[doe2.id] == {"raw_meat": 4, "hide": 1} and got[stag.id] == {"raw_meat": 6, "hide": 1, "antlers": 1}
      and got[rabbit.id] == {"raw_meat": 1, "pelt": 1}, str(got))

# ====================================================================== health
game.hud.clear_messages()
inv.clear()
for item, n in (("apple", 3), ("bread", 1), ("potion", 1), ("roast_meat", 1)):
    inv.add(item, n)
place(game, 62.0, -40.0, 0.0, 0.0)
p.health = 50.0
step(game, 60 * 30)
check("health does not come back by itself", p.health == 50.0, "%.2f after half a minute" % p.health)
check("an apple is eaten", p.use_item("apple") and inv.count("apple") == 2)
check("but its health does not come at once", p.health == 50.0 and abs(p.pending_heal() - 10.0) < 1e-6)
step(game, 1)
check("the bar shows what is still to come", not game.hud.health.more.isHidden())
step(game, 60 * 4 - 1)
check("after half of its time, half of it is there", abs(p.health - 55.0) < 0.2, "%.2f" % p.health)
step(game, 60 * 5)
check("an apple gives 10 health over 8 seconds, and no more", abs(p.health - 60.0) < 1e-6 and p.pending_heal() == 0.0,
      "%.2f" % p.health)
step(game, 60 * 5)
check("then it stops", abs(p.health - 60.0) < 1e-6 and game.hud.health.more.isHidden())
p.health = 20.0
p.use_item("bread")
step(game, 60 * 4)
bread = p.health - 20.0
p.healing = []
p.health = 20.0
p.use_item("potion")
step(game, 60 * 4)
draught = p.health - 20.0
check("every food has its own amount and its own pace", abs(bread - 22.0 * 4 / 16) < 0.2 and abs(draught - 75.0 * 4 / 10) < 0.3,
      "in 4 s: bread %.1f, healing draught %.1f" % (bread, draught))
step(game, 60 * 7)
check("a healing draught gives 75 in all", abs(p.health - 95.0) < 1e-6, "%.2f" % p.health)
p.health = 30.0
p.use_item("roast_meat")
p.use_item("apple")
check("what is eaten together adds up", abs(p.pending_heal() - 48.0) < 1e-6)
step(game, 60 * 40)
check("and all of it arrives, one after the other", abs(p.health - 78.0) < 1e-6, "%.2f" % p.health)
p.health = 95.0
p.stamina = 100.0
inv.add("apple", 3)
ok1 = p.use_item("apple")
ok2 = p.use_item("apple")
check("food is not eaten when what is on its way already fills the bar", ok1 and not ok2 and inv.count("apple") == 3,
      "%s %s, %d apples" % (ok1, ok2, inv.count("apple")))
step(game, 60 * 9)
check("health never goes over 100", p.health == 100.0)
p.health = 40.0
p.healing = []
p.use_item("apple")
step(game, 60)
left = p.pending_heal()
check("saving", game.save_game("slot4"))
p.healing = []
check("loading", game.load_game("slot4"))
check("food that was at work is still at work in a loaded game", abs(p.pending_heal() - left) < 0.02, "%.2f" % p.pending_heal())

# ====================================================================== the stair
tower = world.tower
rise = tw.FLOOR_H / tw.STEPS
span = tw.STAIR_A1 - tw.STAIR_A0
tops = [tower.stair_height(tw.STAIR_A0 + (k + 0.5) * span / tw.STEPS) for k in range(tw.STEPS)]
check("the stair is as high as its steps are drawn, step by step",
      all(abs(t - (k + 1) * rise) < 1e-9 for k, t in enumerate(tops)), "%.2f .. %.2f" % (tops[0], tops[-1]))
for c in game.creatures.all:
    c.alive = False
    c.removed = True
    c.node.hide()
ang = tw.STAIR_A0 + 2.4 * span / tw.STEPS
x, y, _ = tower.point(ang, (tw.RS + tw.RI) * 0.5)
p.x, p.y = x, y
p.z = tower.base + tower.stair_height(ang)
p.body_z = p.z
p.on_ground = True
p.vx = p.vy = p.vz = 0.0
off = 0.0
sunk = 0.0
lifted = 0.0
body = p.body
for i in range(150):
    a = tower.angle_of(p.x, p.y)
    ar = math.radians(a + tw.ANG0)
    r = math.hypot(p.x - tower.cx, p.y - tower.cy)
    want = (tw.RS + tw.RI) * 0.5
    tx = -math.sin(ar) + (want - r) * math.cos(ar) * 0.8
    ty = math.cos(ar) + (want - r) * math.sin(ar) * 0.8
    p.yaw = math.degrees(math.atan2(-tx, ty)) % 360.0
    p.pitch = -70.0
    inp.move_y = 1.0
    step(game)
    k = (p.z - tower.base) / rise
    off = max(off, abs(k - round(k)))
    for foot in (hum.FOOT_L, hum.FOOT_R):
        pos = body.joint_pos(foot)
        ground = phys.ground(pos[0], pos[1], body.root.getZ())
        sunk = max(sunk, ground + hum.ANKLE - pos[2])
    lifted = max(lifted, max(body._lift))
    if i == 60:
        shot(game, "view_stair_feet")
inp.move_y = 0.0
check("climbing, the ranger stands on a step at every moment", off < 1e-6 and p.z - tower.base > 4.0,
      "reached %.2f m" % (p.z - tower.base))
check("no foot sinks into a step", sunk < 0.05, "deepest %.3f m" % sunk)
check("because the leg that leads is lifted onto the next step", lifted > 0.08, "by up to %.2f m" % lifted)
cx, cy = cfg.CAMP_POS
place(game, cx - 2.0, cy - 6.0, 270.0, 0.0)                 # the camp stands on levelled ground
step(game, 30)
inp.move_y = 1.0
flat = 0.0
for i in range(40):
    step(game)
    flat = max(flat, max(body._lift), abs(body._drop))
inp.move_y = 0.0
check("on level ground the legs are left alone", flat < 0.06, "%.3f m" % flat)

# ====================================================================== grass at the feet
from PIL import Image

gx, gy = 62.0, -40.0
for k in range(400):                        # a grassy place: no path, no gap that was left for plants
    a, r = k * 2.4, 1.2 * math.sqrt(k)
    gx, gy = 60.0 + math.cos(a) * r, -50.0 + math.sin(a) * r
    ter = world.terrain
    if (ter.mask_at(ter.mask_grass, gx, gy) > 0.9 and ter.mask_at(ter.path_dist, gx, gy) > 6.0
            and all(math.hypot(gx - qx, gy + 2.0 - qy) > qr + 3.5 for qx, qy, qr in world.vegetation.grass_gaps)
            and all(math.hypot(gx - q.pos[0], gy - q.pos[1]) > 5.0 for q in game.pickups.items)):
        break
place(game, gx, gy, 0.0, -58.0)
p.select("fist")
game.hud.show(False)
step(game, 30)
with_grass = np.asarray(Image.open(shot(game, "view_grass_down")).convert("L"), dtype=np.float32)
game.settings["grass"] = 0
world.vegetation.apply_grass_setting()
step(game, 5)
without = np.asarray(Image.open(shot(game, "view_grass_down_off")).convert("L"), dtype=np.float32)
game.settings["grass"] = 2
world.vegetation.apply_grass_setting()
game.hud.show(True)
h, w = with_grass.shape
near = np.abs(with_grass - without)[int(h * 0.15):int(h * 0.75), w // 6:5 * w // 6]   # the ground a few steps ahead
for a, b in ((0.0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.0)):
    band = np.abs(with_grass - without)[int(h * a):int(h * b)]
    print("   rows %.2f-%.2f: mean %.1f, changed %.0f %%" % (a, b, band.mean(), 100 * (band > 12).mean()))
check("looking down, there is grass right in front of the feet", float(near.mean()) > 4.0 and float((near > 12.0).mean()) > 0.10,
      "it changes %.0f %% of the picture there" % (100.0 * float((near > 12.0).mean())))

# ====================================================================== the pack and the weapons
p.select("knife")
step(game, 40)
before = {k: n.getTransform().isIdentity() for k, n in items._NODES.items()}
game.open_inventory()
step(game, 5)
for i in range(len(inv.slots)):
    game.inventory_ui.select(i)
game.close_inventory()
step(game, 5)
turned = [k for k, n in items._NODES.items() if not n.getTransform().isIdentity()]
check("opening the pack does not turn the knife, the axe or the arrows in the world", all(before.values()) and not turned,
      "turned: %s" % turned)

# ====================================================================== full screen
size = gfxmod.screen_size()
check("the size of the screen is known for a start in full screen", size is not None and size[0] >= 640 and size[1] >= 480,
      str(size))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
