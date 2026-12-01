"""The fourth round of wishes, part two: the cave and its bear, the wolves, the eagles and their
nest, diving and holding one's breath, the fish and the fishing rod, the trail to the lookout and
the stranger who waits there."""
import math
import sys

from harness import place, shot, start, step

from game import config as cfg
from game import stats
from game.pickups import worm_spots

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
        if c.hostile:
            c.sight = 0.0
    game.hud.clear_messages()


def face(x, y, z):
    ex, ey, ez = p.eye_pos()
    p.yaw = math.degrees(math.atan2(-(x - ex), y - ey)) % 360.0
    p.pitch = math.degrees(math.atan2(z - ez, math.hypot(x - ex, y - ey)))


def brightness(name, box=None):
    from PIL import Image
    im = Image.open(shot(game, name)).convert("L")
    w, h = im.size
    px = list(im.crop(box or (w // 4, h // 4, 3 * w // 4, 3 * h // 4)).getdata())
    return sum(px) / len(px)


quiet()
ux, uy = ter.cave["dir"]
floor = ter.cave["floor"]


def cv(along, side=0.0):
    return ux * along - uy * side, uy * along + ux * side


# ====================================================================== the cave
dx, dy, dz = lm.den
m0 = cfg.CAVE_MOUTH_R
g0 = ter.cave["gate_r"]
check("the cave runs into the cliff: its floor is level from the valley floor to the room at its end",
      abs(ter.height(*cv(m0 + 8.0)) - floor) < 0.05 and abs(ter.height(*cv(g0)) - floor) < 0.05
      and abs(ter.height(*cv(g0 - 6.0)) - floor) < 0.8,
      "floor %.1f m" % floor)
check("it lies in the mountain, not before it: the mountain's own surface runs over it, the cliff stands beside its mouth",
      math.hypot(dx, dy) > cfg.PLAY_RADIUS + 2.0 and ter.roof_at(*cv(m0 + 8.0)) > floor + 6.0
      and ter.height(*cv(m0 + 8.0, 9.0)) > floor + 6.0 and ter.height(*cv(m0 + 8.0, -9.0)) > floor + 6.0
      and ter.height(*cv(m0 + 1.0, 9.0)) > floor + 3.0 and ter.height(*cv(g0 - 3.0, 9.0)) < floor + 1.5,
      "den %.0f m from the middle of the valley, the mountain %.1f m above the floor" % (
          math.hypot(dx, dy), ter.roof_at(*cv(m0 + 8.0)) - floor))
lip = ter.cave["lip_r"]
check("no spur of rock stands in the valley any more", abs(ter.height(*cv(110.0)) - ter.height0(*cv(110.0))) < 0.05
      and abs(ter.height(*cv(104.0, 6.0)) - ter.height0(*cv(104.0, 6.0))) < 0.05)
bear = who("bear")
check("the bear lies in it", bear.alive and bear.state == "rest" and math.hypot(bear.x - dx, bear.y - dy) < 1.0
      and bear.max_health == stats.ANIMALS["bear"]["health"] >= 3 * stats.ANIMALS["stag"]["health"] - 10,
      "%s, %d health" % (bear.state, bear.max_health))
stats.BEAR["notice"] = 0.0                  # for now it does not mind the ranger
world.sky.set_hour(13.0)
gx, gy = cv(g0 - 7.0)
place(game, gx, gy)
face(dx, dy, dz + 1.0)
step(game, 6)
outside = brightness("view_cave_mouth", (0, 0, 960, 200))
mx, my = cv(cfg.CAVE_MOUTH_R + 2.5)
place(game, mx, my)
p.z = floor
face(dx, dy, dz + 0.8)
step(game, 6)
inside = brightness("view_cave_inside")
check("it is dark in there in the middle of the day", inside < 0.4 * outside and inside < 40, "%d inside, %d outside" % (inside, outside))
p.vz = 0.0
inp.jump = True
top = p.cam_z
for k in range(40):
    step(game)
    top = max(top, p.cam_z)
check("the ceiling is high enough to jump under", top - floor > 2.4 and top - floor < 3.0, "the eye rose to %.2f m" % (top - floor))
# ---- its roof is rock, not only a picture
rx, ry = cv(m0 + 6.0)
roof = world.cave_roof
top = roof.solids(rx, ry)
check("the rock over the cave is solid from wall to wall", len(top) == 1 and floor + 3.0 < top[0][0] < floor + 4.1
      and top[0][1] > floor + 6.0 and roof.solids(*cv(m0 + 6.0, 3.0)) and not roof.solids(*cv(g0 + 1.0))
      and not roof.solids(*cv(lip - 0.5)) and roof.solids(*cv(lip + 0.8)),
      "ceiling %.1f m, the mountain %.1f m above the floor, the mouth at %.1f m" % (top[0][0] - floor, top[0][1] - floor, lip))
check("what is drawn over the cave is the mountain's own surface (same heights, no step at its edge)",
      abs(ter.roof_at(rx, ry) - top[0][1]) < 1e-6 and abs(ter.roof_at(*cv(m0 + 6.0, 9.0)) - ter.height(*cv(m0 + 6.0, 9.0))) < 1e-6
      and len(ter.roof_patch()[0]) > 100 and len(ter.roof_patch()[1]) > 4)
p.x, p.y = rx, ry
p.z = top[0][1]
p.vz = 0.0
p.on_ground = True
p.cam_z = p.z + p.eye
step(game, 60)
check("a ranger on the rock above the cave walks on its roof and does not fall in", abs(p.z - top[0][1]) < 0.05,
      "%.1f m, the roof's top at %.1f m" % (p.z, top[0][1]))
h = phys.segment_hit((rx, ry, top[0][1] + 6.0), (rx, ry, floor + 0.5))
check("an arrow shot down at it stops on the rock", h is not None and h[1] == "stone"
      and abs(top[0][1] + 6.0 - (top[0][1] + 6.0 - floor - 0.5) * h[0] - top[0][1]) < 0.2)
check("and the bear in its den cannot be seen from up there", not phys.line_of_sight((dx, dy, dz + 1.0), (rx, ry, top[0][1] + 1.7)))
check("the mountain does not keep the bear from its cave", not phys.blocked_for_animals(*cv(g0))
      and not phys.blocked_for_animals(*cv(m0 + 8.0)) and not phys.blocked_for_animals(*cv(g0 - 9.0, 4.0)))
place(game, mx, my)
p.z = floor
x0, y0 = p.x, p.y
p.yaw = math.degrees(math.atan2(uy, ux)) % 360.0        # towards the side wall
inp.move_y = 1.0
step(game, 240)
inp.move_y = 0.0
side = abs(-(p.x) * uy + p.y * ux)
check("its walls stop the ranger", side < 6.0 and p.z < floor + 1.0, "%.1f m from the middle" % side)

# ====================================================================== the bear
stats.BEAR["notice"] = 15.0
check("the bear's numbers are in the stats file", stats.BEAR["damage"] > 20 and stats.BEAR["chase_seconds"] > 5
      and stats.BEAR["run"] < cfg.SPEED_SPRINT and stats.BEAR["run"] > cfg.SPEED_WALK)
# ---- it notices a ranger who walks up to it, not one who creeps
gx, gy = cv(g0 - 2.5)
bear.x, bear.y, bear.z = gx, gy, ter.height(gx, gy)
bear.state = "roam"
bear.lie = 0.0
bear.target = (gx, gy)
bear.pause = 99.0
bear.timer = 999.0
bear.drink_t = 999.0
sx, sy = cv(g0 - 13.0, 2.0)
place(game, sx, sy)
inp.duck = True
step(game, 40)
check("a ducking ranger ten metres away is not noticed", bear.state == "roam" and p.ducked, bear.state)
inp.duck = False
step(game, 40)
check("one who stands up is", bear.state in ("chase", "attack") and any("bear" in m.lower() for m in messages())
      and game.flags.get("bear_seen") and game.hunted(), bear.state)
check("the game's sounds say so", any(e[0] == "growl" for e in game.sound.log))
check("a ranger who is hunted by the bear cannot lie down to sleep", world.sky.set_hour(23.0) is None
      and game.cannot_sleep() == "You cannot sleep while you are hunted.")
world.sky.set_hour(13.0)
# ---- its blow
p.health = 100.0
t0 = game.clock
while p.health == 100.0 and game.clock - t0 < 8.0:
    step(game)
check("it comes and strikes: 28 points", abs(100.0 - p.health - stats.BEAR["damage"]) < 0.01, "lost %.0f after %.1f s" % (100.0 - p.health, game.clock - t0))
shot(game, "view_bear_attack")
# ---- it does not chase for ever
stats.BEAR["chase_seconds"] = 3.0
bear.state = "chase"
bear.chase_t = 0.0
bear.calm = 0.0
t0 = game.clock
while bear.state in ("chase", "attack") and game.clock - t0 < 12.0:
    fx, fy = bear.x - p.x, bear.y - p.y
    d = math.hypot(fx, fy) or 1.0
    ang = math.atan2(p.y - bear.y, p.x - bear.x)
    if d < 9.0:                                         # keep ahead of it, on a curve in front of the cave
        ang2 = math.atan2(p.y - gy, p.x - gx) + 0.03
        place(game, gx + math.cos(ang2) * 14.0, gy + math.sin(ang2) * 14.0)
    step(game)
gave_up = game.clock - t0
check("after a while it gives up", bear.state == "back" and 2.5 < gave_up < 6.0 and any("gives up" in m for m in messages()),
      "%s after %.1f s" % (bear.state, gave_up))
stats.BEAR["chase_seconds"] = 16.0
place(game, bear.x + 6.0 * -ux, bear.y + 6.0 * -uy)
step(game, 60)
check("and leaves the ranger alone for some time", bear.state in ("back", "rest") and bear.calm > 0.0, bear.state)
# ---- nor far from its cave
bear.calm = 0.0
bear.state = "chase"
bear.chase_t = 0.0
far = (bear.mouth[0] - ux * 60.0 - uy * 40.0, bear.mouth[1] - uy * 60.0 + ux * 40.0)
bear.x, bear.y = far
bear.z = ter.height(*far)
place(game, far[0] - ux * 12.0, far[1] - uy * 12.0)
step(game, 30)
check("it does not follow further than its leash", bear.state == "back", "%s, %.0f m from the cave" % (
    bear.state, math.hypot(bear.x - bear.mouth[0], bear.y - bear.mouth[1])))
# ---- it goes home, and to the water
place(game, -40.0, -90.0)
stats.BEAR["walk"] = 3.4
bear.calm = 0.0
bear.x, bear.y = cv(g0 - 29.5, -8.0)        # thirty metres before its cave
bear.z = ter.height(bear.x, bear.y)
bear.trail = []
t0 = game.clock
while bear.state != "rest" and game.clock - t0 < 80.0:
    step(game, 10)
check("left alone, it goes back into its cave and lies down", bear.state == "rest" and math.hypot(bear.x - dx, bear.y - dy) < 1.5,
      "%s after %.0f s, %.1f m from its den" % (bear.state, game.clock - t0, math.hypot(bear.x - dx, bear.y - dy)))
stats.BEAR["drink_seconds"] = 3.0
bear.drink_t = 0.0
t0 = game.clock
seen = set()
low = 0.0
wx, wy = bear.x, bear.y
while game.clock - t0 < 90.0:
    step(game, 10)
    seen.add(bear.state)
    if bear.state == "drink":
        low = max(low, bear._low)
        wx, wy = bear.x, bear.y
    if bear.state == "rest" and "drink" in seen:
        break
check("now and then it walks to the lake, drinks, and comes back", {"to_water", "drink", "back", "rest"} <= seen and low > 0.8
      and ter.height(wx, wy) < 1.0 and math.hypot(bear.x - dx, bear.y - dy) < 1.5,
      "%s; it drank where the ground is %.1f m high" % (sorted(seen), ter.height(wx, wy)))
stats.BEAR["walk"] = 1.3
check("it stays near its cave otherwise", stats.BEAR["roam"] < 20.0 and stats.BEAR["leash"] < 80.0)
# ---- no shooting it from the safety of the lake
wade = None
for r in range(5, 90):
    if -1.1 < ter.height(cfg.LAKE_CENTER[0] + r * 1.1, cfg.LAKE_CENTER[1] + r * 0.45) < -0.75:
        wade = (cfg.LAKE_CENTER[0] + r * 1.1, cfg.LAKE_CENTER[1] + r * 0.45)
        break
bx, by = cv(g0 - 7.5, -6.0)
bear.x, bear.y, bear.z = bx, by, ter.height(bx, by)
bear.state = "roam"
bear.target = (bx, by)
bear.pause = 999.0
bear.timer = bear.drink_t = 999.0
bear.calm = 0.0
bear.trail = []
bear.health = bear.max_health
place(game, wade[0], wade[1])
step(game, 3)
game.hud.clear_messages()
bear.take_damage(20.0, p, p.feet(), "arrow")
step(game, 5)
check("struck by a ranger who stands in the lake, the bear runs for its cave instead of the shore",
      bear.state == "back" and bear.fled and any("cannot get at you" in m for m in messages()), bear.state)
t0 = game.clock
while bear.state != "rest" and game.clock - t0 < 40.0:
    step(game, 10)
check("and is soon in a corner of its cave where no arrow from there can reach it", bear.state == "rest" and not bear.fled
      and not phys.line_of_sight((bear.x, bear.y, bear.z + 1.0), p.eye_pos()),
      "%s after %.0f s" % (bear.state, game.clock - t0))
place(game, *cv(g0 + 1.5))
step(game, 2)
bear.take_damage(20.0, p, p.feet(), "arrow")
step(game, 5)
check("a ranger on dry land it goes for as before", bear.state in ("chase", "attack"), bear.state)
# ---- hard to kill
bear.x, bear.y, bear.z = gx, gy, ter.height(gx, gy)
bear.state = "roam"
bear.lie = bear._lie = 0.0
bear.target = (gx, gy)
bear.pause = 999.0
bear.yaw = 0.0
bear.calm = 999.0
bear.health = bear.max_health
place(game, gx + 30.0, gy - 30.0)
step(game, 3)
shape = [s for s in bear.hit_shapes() if s[0] == "head"][0]
hx, hy, hz = shape[1]
game.projectiles.shoot((hx + 8.0, hy, hz + 0.04), (-1.0, 0.0, 0.0), 95.0, 58.0, p)
for k in range(30):
    step(game)
    if not game.projectiles.flying:
        break
lost = bear.max_health - bear.health
check("a full-drawn arrow to the head hurts it, but does not kill it", bear.alive and abs(lost - 58.0 * 1.4) < 0.5, "lost %.0f of %d" % (lost, bear.max_health))
check("struck, it goes for the ranger at once", bear.state in ("chase", "attack"))
bear.state = "roam"
bear.calm = 999.0
stats.CRIT["knife"]["sneak_kill"] = 1.0
p.select("knife")
step(game, 40)
bx, by = -math.sin(math.radians(bear.yaw)), math.cos(math.radians(bear.yaw))
place(game, bear.x - bx * 1.9, bear.y - by * 1.9)
face(bear.x, bear.y, bear.z + 0.8)
h0 = bear.health
inp.rmb = True
step(game, 60)
stats.CRIT["knife"]["sneak_kill"] = 0.0
check("no knife in the back fells it at a stroke", bear.alive and 0.0 < h0 - bear.health < 120.0, "lost %.0f" % (h0 - bear.health))
bear.take_damage(9999.0, p)
step(game, 90)
shot(game, "view_bear_dead")
check("when it is dead at last, the game knows", not bear.alive and game.flags.get("bear_dead"))
bear.interact(game)
check("skinned with the knife it gives a bear hide and much more meat than a stag",
      inv.count("bear_hide") == 1 and inv.count("raw_meat") == 16 > 6, "%d meat" % inv.count("raw_meat"))

# ====================================================================== the wolves
game.new_game()
step(game, 5)
quiet()
stats.BEAR["notice"] = 0.0
w0, w1 = who("wolf_0"), who("wolf_1")
check("two wolves live in the valley", w0.alive and w1.alive and w1.leader is w0
      and sum(1 for c in game.creatures.all if c.kind == "wolf" and c.pack == "valley") == 2)
cx, cy = cfg.CAMP_POS
tx, ty = cfg.TOWER_POS
check("they start far from the camp and the tower", all(math.hypot(w.x - cx, w.y - cy) > 80.0 and math.hypot(w.x - tx, w.y - ty) > 45.0
                                                         for w in (w0, w1)))
# ---- send the leader to a place beyond the camp: it must go round
place(game, 100.0, -60.0)
w0.x, w0.y = cx - 48.0, cy + 6.0
w0.z = ter.height(w0.x, w0.y)
w1.x, w1.y = cx - 51.0, cy + 9.0
w1.z = ter.height(w1.x, w1.y)
w0.state = w1.state = "prowl"
beyond = (cx + 46.0, cy - 4.0)
check("(there is no way through between the camp and the herb woman's shore: their berths meet)",
      not w0.clear_way(*beyond) and math.hypot(w0.SHUN[0][0] - w0.SHUN[2][0], w0.SHUN[0][1] - w0.SHUN[2][1]) < 2 * stats.WOLF["shun"])
w0.target = beyond
w0.timer = w1.timer = 0.0
w1.target = None
nearest = 999.0
gave_up = None
spots = []
t0 = game.clock
while game.clock - t0 < 75.0:
    step(game, 5)
    for w in (w0, w1):
        nearest = min(nearest, math.hypot(w.x - cx, w.y - cy))
    if gave_up is None and w0.target != beyond:
        gave_up = game.clock - t0
    if gave_up is not None and w0.target is not None and w0.target != beyond:
        break
check("a wolf sent to a place beyond the camp does not walk through the camp", nearest > stats.WOLF["shun"] - 4.0,
      "never nearer than %.0f m" % nearest)
check("it does not turn in circles before it for long either: it gives that way up", gave_up is not None and gave_up < 45.0,
      "after %s s" % ("%.0f" % gave_up if gave_up is not None else "-"))
nxt = w0.target
check("and sets out for a place it can reach across open land", nxt is not None and nxt != beyond and w0.clear_way(*nxt)
      and not w0.shunned(*nxt), str(nxt))
x0, y0 = w0.x, w0.y
t1 = game.clock
while game.clock - t1 < 60.0 and w0.target == nxt and math.hypot(w0.x - nxt[0], w0.y - nxt[1]) > 3.0:
    step(game, 5)
    nearest = min(nearest, math.hypot(w0.x - cx, w0.y - cy))
went = math.hypot(w0.x - x0, w0.y - y0)
left = math.hypot(w0.x - nxt[0], w0.y - nxt[1])
check("which it then reaches", left < 4.0 and nearest > stats.WOLF["shun"] - 4.0,
      "%.0f m walked in %.0f s, %.0f m left to go" % (went, game.clock - t1, left))
check("the second wolf keeps to the first", math.hypot(w1.x - w0.x, w1.y - w0.y) < 30.0, "%.0f m apart" % math.hypot(w1.x - w0.x, w1.y - w0.y))
# ---- they do not make way for the ranger (what follows when he does not back off: see test_round5.py).
# West of the lake, far from people: near the camp, the tower and Mira's shore they keep off.
for w, (x, y) in ((w0, (-86.0, -14.0)), (w1, (-89.0, -11.0))):
    w.x, w.y = x, y
    w.z = ter.height(x, y)
    w.state = "prowl"
    w.timer = 0.0
w1.target = None
w0.target = (w0.x, w0.y)
w0.pause = 60.0
check("(the place for this is far from people)", not w0.shunned(w0.x + 18.0, w0.y) and not w0.shunned(w0.x + 9.0, w0.y))
place(game, w0.x + 18.0, w0.y)
step(game, 150)
d1 = math.hypot(w0.x - p.x, w0.y - p.y)
check("a wolf stands and watches the ranger who comes within its distance", 14.0 < d1 < 21.0 and w0.state == "watch",
      "%.0f m, %s" % (d1, w0.state))
place(game, w0.x + 9.0, w0.y)
step(game, 90)
d2 = math.hypot(w0.x - p.x, w0.y - p.y)
check("and growls when he comes close: it does not run", d2 < 12.0 and w0.state == "warn", "%.0f m, %s" % (d2, w0.state))
w0.take_damage(999.0, p)
step(game, 60)
shot(game, "view_wolf_dead")
p.select("knife")
w0.interact(game)
check("a dead wolf gives a pelt and some meat", inv.count("wolf_pelt") == 1 and inv.count("raw_meat") == 2)

# ====================================================================== the eagles
wl = game.wildlife
wl.reset()
e0, e1 = wl.eagles[:2]
e0.timer = e1.timer = 999.0
check("two eagles are in the air (a third lies hurt by the river's spring)", len(wl.eagles) == 3
      and all(e.state == "soar" for e in wl.eagles[:2]) and wl.eagles[2].state == "hurt")
low = 999.0
track = []
for k in range(120):
    step(game, 10)
    for e in wl.eagles[:2]:
        low = min(low, e.z - ter.height(e.x, e.y))
    track.append((e0.x, e0.y))
moved = sum(math.hypot(track[i + 1][0] - track[i][0], track[i + 1][1] - track[i][1]) for i in range(len(track) - 1))
check("they circle high over the valley", low > 18.0 and moved > 120.0 and all(math.hypot(x, y) < 170.0 for x, y in track),
      "never lower than %.0f m above the land, %.0f m flown in 20 s" % (low, moved))
ex, ey, ez = wl.perch(0)
check("their nest lies on a crag in the mountains", math.hypot(ex, ey) > cfg.PLAY_RADIUS + 30.0 and ez > 55.0
      and ez > ter.height(ex * 0.93, ey * 0.93) + 8.0, "%.0f m up, %.0f m from the middle of the valley" % (ez, math.hypot(ex, ey)))
e0.timer = 0.0
t0 = game.clock
states = set()
while game.clock - t0 < 90.0 and e0.state != "perch":
    step(game, 10)
    states.add(e0.state)
check("now and then one flies home and settles on it", e0.state == "perch" and {"home", "land"} <= states
      and math.hypot(e0.x - ex, e0.y - ey) < 0.1 and abs(e0.z - ez) < 0.1, "%s after %.0f s" % (e0.state, game.clock - t0))
check("only one at a time", e1.state == "soar" and not wl.nest_free(e1))
lx, ly, lz = ter.lookout
place(game, lx, ly)
face(ex, ey, ez)
step(game, 30)
shot(game, "view_eagle_nest")
e0.timer = 0.5
step(game, 60)
t0 = game.clock
while game.clock - t0 < 30.0 and e0.state != "soar":
    step(game, 10)
check("after a rest it takes to the air again", e0.state == "soar" and e0.z > ez + 5.0, "%s, %.0f m above the nest" % (e0.state, e0.z - ez))
game.sound.log.clear()
e1.cry_t = 0.0
place(game, e1.x, e1.y)
step(game, 5)
check("an eagle's cry can be heard", any(n == "eagle" for n, _s, _p in game.sound.log))

# ====================================================================== diving
game.new_game()
step(game, 5)
quiet()
stats.BEAR["notice"] = 0.0
lkx, lky = cfg.LAKE_CENTER
purse = [q for q in game.pickups.items if q.fixed_id == "purse"]
check("a purse lies on the bed of the lake, where it is deep", len(purse) == 1 and purse[0].item == "coin" and purse[0].pos[2] < -4.0,
      "%.1f m down" % -purse[0].pos[2] if purse else "")
px_, py_, pz_ = purse[0].pos
place(game, px_ + 2.5, py_)
p.z = -1.4
step(game, 60)
check("in deep water the ranger swims with his head above it", p.swimming and not p.under and p.cam_z > cfg.WATER_LEVEL
      and p.breath == 1.0, "eye %.2f m" % p.cam_z)
inp.duck = True
t0 = game.clock
while p.z > ter.height(p.x, p.y) + 0.05 and game.clock - t0 < 8.0:
    step(game)
down = game.clock - t0
check("Ctrl takes him down to the bed of the lake", p.under and p.z < -4.5 and down < 6.0, "%.1f m in %.1f s" % (p.z, down))
check("he holds his breath: the air in his lungs gets less", 0.6 < p.breath < 0.99 and not game.hud.breath.root.isHidden(), "%.2f" % p.breath)
inp.duck = False
face(px_, py_, pz_)
inp.move_y = 1.0
step(game, 45)
inp.move_y = 0.0
face(px_, py_, pz_)
step(game, 3)
shot(game, "view_lake_bed")
check("the purse can be picked up down there", "Silver" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
step(game, 40)
check("28 silver coins", inv.count("coin") == 28 and game.flags.get("purse_found"), str(inv.count("coin")))
p.breath = 0.02
p.health = 100.0
inp.duck = True
step(game, 120)
lost = 100.0 - p.health
check("out of air, he drowns bit by bit", p.breath == 0.0 and abs(lost - stats.BREATH["drown"] * (2.0 - 0.02 * stats.BREATH["seconds"])) < 1.0
      and any("breath" in m for m in messages()), "lost %.1f in 2 s" % lost)
inp.duck = False
inp.rise = True
t0 = game.clock
while p.under and game.clock - t0 < 8.0:
    step(game)
inp.rise = False
check("Space brings him up", not p.under and game.clock - t0 < 5.0, "%.1f s" % (game.clock - t0))
h0 = p.health
step(game, int(stats.BREATH["recover"] * 60) + 10)
check("at the surface he gets his breath back and loses no more health", p.breath == 1.0 and p.health == h0
      and game.hud.breath.root.isHidden())
p.pitch = -50.0
inp.move_y = 1.0
step(game, 120)
inp.move_y = 0.0
check("swimming forward while looking down dives too", p.under and p.z < -2.5, "%.1f m" % p.z)
check("under water the breath lasts about half a minute", 20.0 <= stats.BREATH["seconds"] <= 45.0)
p.health = 3.0
p.breath = 0.0
inp.duck = True
step(game, 60)
inp.duck = False
check("a ranger who stays down drowns", not p.alive and game.state == "dead")

# ====================================================================== fishing
game.new_game()
step(game, 5)
quiet()
stats.BEAR["notice"] = 0.0
fish = [f for f in wl.fish if not f.river]          # (the lake's: those of the great river are tested in test_beyond2)
check("fish swim in the lake", len(fish) == stats.FISHING["fish"] and all(ter.height(f.x, f.y) < -0.5 and f.z < -0.2 for f in fish))
place(game, -60.0, -90.0)
step(game, 3)
far_hidden = all(f.node.isHidden() for f in fish)
place(game, cfg.LAKE_CENTER[0] - 35.0, cfg.LAKE_CENTER[1])
step(game, 3)
near = [f for f in fish if math.hypot(f.x - p.x, f.y - p.y) < 40.0]
check("only the fish near the ranger are drawn", far_hidden and near and all(not f.node.isHidden() for f in near),
      "%d near" % len(near))
spots = worm_spots(ter)
worms = [q for q in game.pickups.items if q.item == "worm"]
check("worms can be found in the damp earth by the shore", len(worms) >= 10 and all(0.3 < ter.height(x, y) < 1.2 for x, y in spots),
      str(len(worms)))
game.key_down("7")
game.key_up("7")
step(game, 5)
check("without a rod there is no fishing", p.weapon != "rod" and any("fishing rod" in m for m in messages()))
shore = None
for r in range(5, 90):
    if 0.2 < ter.height(lkx - r, lky) < 0.6:
        shore = (lkx - r, lky)
        break
place(game, shore[0], shore[1], -90.0, -4.0)
inv.add("rod", 1)
inv.remove("bread", 9)
game.key_down("7")
game.key_up("7")
step(game, 50)
check("key 7 takes the rod in the hands", p.weapon == "rod" and p.view.shown == "rod")
inp.lmb = True
step(game, 60)
check("without bait the line stays in", p.fish is None and any("no bait" in m for m in messages()))
inv.add("bread", 1)
inp.lmb = True
step(game, 60)
f = p.fish
check("a loaf of bread is crumbled for bait if there is nothing better", f is not None and f["bait"] == "crumbs"
      and inv.count("crumbs") == stats.FISHING["crumbs_per_bread"] and inv.count("bread") == 0)
check("the float lies on the water in front of the ranger", f is not None and ter.height(f["pos"][0], f["pos"][1]) < -0.3
      and f["pos"][0] > p.x + 3.0 and not p.float.isHidden() and not p.view.line.isHidden())
shot(game, "view_fishing")
lo, hi = stats.FISHING["wait"]["crumbs"]
check("crumbs make the fish wait longer than worms do", lo <= f["wait"] <= hi and stats.FISHING["wait"]["worm"][1] < hi
      and stats.FISHING["chance"]["worm"] > stats.FISHING["chance"]["crumbs"])
inp.rmb = True
step(game, 5)
check("the line can be reeled in; the bait is still on the hook", p.fish is None and inv.count("crumbs") == 4 and p.float.isHidden())
inv.add("worm", 2)
inp.lmb = True
step(game, 60)
f = p.fish
check("worms are taken before crumbs", f is not None and f["bait"] == "worm")
f["takes"] = True
f["wait"] = f["t"] + 0.2
step(game, 20)
check("when a fish bites the float goes under and the game says so", f["state"] == "bite" and any("bite" in m.lower() for m in messages())
      and p.float.getZ() < cfg.WATER_LEVEL - 0.05)
inp.lmb = True
step(game, 10)
check("a quick pull lands it", inv.count("fish") == 1 and inv.count("worm") == 1 and p.fish is None and game.flags.get("fish_caught")
      and sum(1 for q in fish if q.away > 0.0) == 1)
inp.lmb = True
step(game, 60)
f = p.fish
f["takes"] = True
f["wait"] = f["t"] + 0.1
step(game, int(stats.FISHING["strike"] * 60) + 30)
check("a slow one loses fish and bait", p.fish is None and inv.count("fish") == 1 and inv.count("worm") == 0
      and any("got away" in m for m in messages()))
inp.lmb = True
step(game, 60)
f = p.fish
f["takes"] = False
f["wait"] = f["t"] + 0.1
step(game, 20)
check("sometimes the bait is eaten off the hook", p.fish is None and inv.count("crumbs") == 3 and inv.count("fish") == 1)
p.yaw = 90.0
step(game, 2)
inp.lmb = True
step(game, 60)
check("a cast on to the land catches nothing and costs no bait", p.fish is None and inv.count("crumbs") == 3
      and any("water" in m for m in messages()))
p.yaw = -90.0
inp.lmb = True
step(game, 60)
inp.move_y = -1.0
step(game, 90)
inp.move_y = 0.0
check("walking away reels the line in", p.fish is None)

# ====================================================================== the river
import numpy as np
info = ter.river
sec = {q["kind"]: q for q in info["sections"]}
check("a river comes down from the mountains: its water runs downhill all the way from its spring to the lake",
      all((np.diff(q["z"]) <= 1e-6).all() for q in info["sections"]) and info["source"][2] > 30.0
      and math.hypot(info["source"][0], info["source"][1]) > 160.0 and abs(sec["lower"]["z"][-1] - cfg.WATER_LEVEL) < 0.01
      and ter.height(*info["mouth"]) < cfg.WATER_LEVEL,
      "from %.0f m up, %.0f m from the middle of the valley" % (info["source"][2], math.hypot(info["source"][0], info["source"][1])))
pcx, pcy, prad, zp = info["pond"]
fall = info["lip"][2] - zp
check("it drops over a small fall into a pond at the foot of the cliff", 2.5 < fall < 5.0 and zp - ter.height(pcx, pcy) > 0.7
      and abs(ter.water_level(pcx, pcy) - zp) < 0.01 and 118.0 < math.hypot(pcx, pcy) < cfg.PLAY_RADIUS,
      "the fall %.1f m, the pond %.1f m deep and %.0f m wide" % (fall, zp - ter.height(pcx, pcy), 2 * prad))
fdx, fdy, fdz = info["ford"]
check("it lies between the meadow and the way up: it crosses the trail from the meadow, and the climb at a ford",
      cfg.PASS_TRAIL[0][0] < info["crossing"][0] < cfg.PASS_TRAIL[-1][0]
      and min(math.hypot(fdx - qx, fdy - qy) for qx, qy in zip(*ter.pass_samples[:2])) < 0.6
      and 0.05 < ter.water_level(fdx, fdy) - ter.height(fdx, fdy) < 0.3,
      "crossing at (%.0f, %.0f), ford at (%.0f, %.0f), %.2f m of water over the trail" % (
          info["crossing"][0], info["crossing"][1], fdx, fdy, ter.water_level(fdx, fdy) - ter.height(fdx, fdy)))
k = len(sec["lower"]["x"]) // 2
sx_, sy_, sz_ = float(sec["lower"]["x"][k]), float(sec["lower"]["y"][k]), float(sec["lower"]["z"][k])
check("the land is cut for it: a bed under the water, banks above it", ter.height(sx_, sy_) < sz_ - 0.2
      and ter.height0(sx_, sy_) > sz_ and ter.in_river(sx_, sy_) and not ter.in_river(sx_ + 9.0, sy_ + 9.0)
      and ter.water_level(sx_ + 30.0, sy_ - 30.0) == cfg.WATER_LEVEL,
      "%.2f m deep in the middle" % (sz_ - ter.height(sx_, sy_)))
check("no tree, bush or grass stands in the water", not any(c.kind == "tree" and ter.in_river(c.x, c.y)
                                                             for cell in phys.grid.values() for c in cell))
world.sky.set_hour(13.0)
place(game, sx_, sy_)
step(game, 20)
check("the ranger wades through it with wet feet", game.sound.surface(p.x, p.y, p.z) == "water" and not p.swimming
      and abs(p.z - ter.height(sx_, sy_)) < 0.05)
place(game, pcx, pcy)
step(game, 20)
check("and through the pond: it is not deep enough to swim", not p.swimming and p.z < zp - 0.6)
p.inventory.add("bottle", 1) if not p.inventory.has("bottle") else None
p.bottle = 0
p.water = 40.0
place(game, sx_ + 1.6, sy_)
face(sx_, sy_, sz_)
step(game, 6)
check("he can drink from it and fill his bottle there", game.hud.prompt_text is not None
      and ("Drink" in game.hud.prompt_text or "Fill" in game.hud.prompt_text), repr(game.hud.prompt_text))
check("flat stones lie across it where the trail from the meadow meets it", len(lm.stepping) >= 5
      and all(any(c.kind == "rock" and abs(c.x - qx) < 0.01 and abs(c.top - qz) < 0.01 for c in phys.nearby(qx, qy, 0.5))
              for qx, qy, qz in lm.stepping) and all(qz > info["crossing"][2] for _qx, _qy, qz in lm.stepping))
cxr, cyr = info["crossing"][0], info["crossing"][1]
place(game, cxr - 5.0, cyr + 2.0)
face(info["lip"][0], info["lip"][1], (info["lip"][2] + zp) * 0.5)
step(game, 30)
from PIL import Image as _Image
im = _Image.open(shot(game, "view_waterfall")).convert("RGB")
w_, h_ = im.size
white = sum(1 for c in im.crop((w_ // 2 - 60, h_ // 2 - 90, w_ // 2 + 60, h_ // 2 + 90)).getdata() if min(c) > 150)
check("the fall shows white in the picture", white > 150, "%d bright pixels around the middle" % white)
check("the river runs in the map's picture too", bool(ter.river_mask(np.array([sx_]), np.array([sy_]))[0]))

# ====================================================================== the trail, the lookout, the stranger
game.new_game()
step(game, 5)
quiet()
stats.BEAR["notice"] = 0.0
px, py, pz = ter.pass_samples
route = [tuple(q) for q in cfg.PASS_TRAIL[1:]] + [(float(px[i]), float(py[i])) for i in range(6, len(px), 6)] + [(lx, ly)]
place(game, cfg.PASS_TRAIL[0][0], cfg.PASS_TRAIL[0][1])
world.sky.set_hour(10.0)
leg = 0
t0 = game.clock
stuck = 0
last = (p.x, p.y)
highest = 0.0
while leg < len(route) and game.clock - t0 < 90.0:
    tx, ty = route[leg]
    if math.hypot(tx - p.x, ty - p.y) < 1.6:
        leg += 1
        continue
    p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
    inp.move_y = 1.0
    step(game)
    highest = max(highest, p.z)
    if int(game.clock * 60) % 60 == 0:
        stuck = stuck + 1 if math.hypot(p.x - last[0], p.y - last[1]) < 0.5 else 0
        last = (p.x, p.y)
        if stuck > 3:
            break
inp.move_y = 0.0
step(game, 5)
took = game.clock - t0
check("the ranger can walk from the meadow path along the trail up to the lookout", leg == len(route) and stuck <= 3,
      "leg %d of %d after %.0f s, at (%.0f, %.0f, %.1f)" % (leg, len(route), took, p.x, p.y, p.z))
check("it lies outside the valley's ring, high above it", math.hypot(p.x, p.y) > cfg.PLAY_RADIUS + 30.0 and p.z > 28.0
      and abs(p.z - lz) < 0.3, "%.0f m out, %.0f m up" % (math.hypot(p.x, p.y), p.z))
check("the game marks the place", game.flags.get("seen_lookout"))
eye = (p.x, p.y, p.z + 1.7)
sees = [phys.line_of_sight(eye, (qx, qy, qz)) for qx, qy, qz in ((cfg.LAKE_CENTER[0], cfg.LAKE_CENTER[1], 0.5),
                                                              (cfg.TOWER_POS[0], cfg.TOWER_POS[1], 20.0))]
check("from there the eye goes over the lake to the tower", all(sees), str(sees))
face(cfg.LAKE_CENTER[0], cfg.LAKE_CENTER[1], 0.0)
step(game, 5)
shot(game, "view_lookout")
fire = world.lookout_fire
check("a fire burns on the lookout, and somebody keeps it", fire.lit and fire.kept
      and math.hypot(fire.pos[0] - lx, fire.pos[1] - ly) < cfg.LOOKOUT_RADIUS)
seen = 0
shores = 0
for k in range(24):
    a = k / 24.0 * math.tau
    for d in range(20, 80):
        sx = cfg.LAKE_CENTER[0] + math.cos(a) * d * 1.25
        sy = cfg.LAKE_CENTER[1] + math.sin(a) * d
        if ter.height(sx, sy) > 0.3:
            shores += 1
            seen += phys.line_of_sight((sx, sy, ter.height(sx, sy) + 1.7), (fire.pos[0], fire.pos[1], fire.pos[2] + 0.9))
            break
check("at night it can be seen from most of the lake's shore", seen * 2 > shores, "from %d of %d places" % (seen, shores))
# ... as a spot of warm light: look at it from the far side of the lake at midnight
vx_, vy_ = ter.lookout_view
d_ = 20.0
while ter.height(cfg.LAKE_CENTER[0] + vx_ * d_, cfg.LAKE_CENTER[1] + vy_ * d_) < 0.35 and d_ < 120.0:
    d_ += 0.5
far = (cfg.LAKE_CENTER[0] + vx_ * (d_ + 1.0), cfg.LAKE_CENTER[1] + vy_ * (d_ + 1.0))
place(game, far[0], far[1])
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
world.sky.set_hour(0.0)
game.hud.show(False)
step(game, 4)
from PIL import Image
im = Image.open(shot(game, "view_far_fire")).convert("RGB")
w_, h_ = im.size
warm = max(im.crop((w_ // 2 - 30, h_ // 2 - 30, w_ // 2 + 30, h_ // 2 + 30)).getdata(), key=lambda c: c[0] - c[2])
game.hud.show(True)
world.sky.set_hour(10.0)
check("from the far side of the lake it shows as a spot of warm light in the dark",
      warm[0] > 70 and warm[0] > 1.5 * warm[2] and warm[0] > warm[1], "the warmest pixel there: %s" % (warm,))
place(game, lx, ly)
step(game, 3)
lm_entry, lm_gap = lm.wall_gap
blocked = [i for i in range(len(px)) if cfg.LOOKOUT_RADIUS - 1.5 < math.hypot(px[i] - lx, py[i] - ly) < cfg.LOOKOUT_RADIUS + 1.0
           and any(c.kind == "rock" and math.hypot(c.x - px[i], c.y - py[i]) < c.r + 0.35
                   for c in phys.nearby(px[i], py[i], 1.5))]
check("the wall of stones leaves the way in open where the trail reaches the shelf", lm_entry is not None and not blocked,
      str(blocked))
man = who("stranger")
check("a stranger stands there and looks out over the valley", man.friendly and math.hypot(man.x - lx, man.y - ly) < cfg.LOOKOUT_RADIUS
      and abs(man.z - lz) < 0.2)
place(game, man.x - ter.lookout_view[0] * 1.8, man.y - ter.lookout_view[1] * 1.8)
face(man.x, man.y, man.z + 1.4)
step(game, 5)
shot(game, "view_stranger")
check("he can be spoken to", game.hud.prompt_text == "Talk to Stranger", repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
labels = [o[0] for o in game.dialogue.options]
check("he says little, and not who he is", game.state == "dialogue" and game.flags.get("stranger_met") and len(labels) == 5
      and "found the way" in game.dialogue.text.getText(), str(labels))
game.dialogue.choose(2)
step(game, 2)
check("what he waits for, he does not tell", "something to change" in game.dialogue.text.getText())
game.dialogue.choose(len(game.dialogue.options) - 1)        # (what he asks of the ranger: see test_round5.py)
step(game, 40)
st = {e[0]["id"]: e[1] for e in game.quests.status()}
check("the quest book notes it", game.state == "play" and st.get("pass") == "done" and st.get("stranger") == "open", str(st))
# ---- nothing holds him on the trail out there: only the lie of the land decides where he can go
from game.collision import MAX_SLOPE
i = 54
nx, ny = -(py[i + 1] - py[i - 1]), px[i + 1] - px[i - 1]
nn = math.hypot(nx, ny)
nx, ny = nx / nn, ny / nn
left_it = 0
for sgn in (1.0, -1.0):
    place(game, float(px[i]), float(py[i]))
    hp = p.health
    p.yaw = math.degrees(math.atan2(-(nx * sgn), ny * sgn)) % 360.0
    inp.move_y = 1.0
    step(game, 150)
    inp.move_y = 0.0
    off = float(((px - p.x) ** 2 + (py - p.y) ** 2).min()) ** 0.5
    gx_, gy_ = ter.gradient(p.x + nx * sgn * 0.8, p.y + ny * sgn * 0.8)
    steep = math.hypot(gx_, gy_) > MAX_SLOPE * 0.9
    left_it += off > 3.3
    check("on the mountainside the ranger can step off the trail as far as the land lets him (%s)" % (
        "to one side" if sgn > 0 else "to the other"), off > 3.3 or steep,
        "%.1f m from its middle, slope ahead %.2f" % (off, math.hypot(gx_, gy_)))
check("he did leave it", left_it >= 1)
# off the lookout's shelf, away from the trail, and back on to it
place(game, lx, ly)
vx, vy = ter.lookout_view
p.yaw = math.degrees(math.atan2(-vx, vy)) % 360.0           # out over the edge, towards the valley
inp.move_y = 1.0
for k in range(240):
    inp.jump = k % 30 < 3                               # the wall of stones is knee high: he jumps it
    step(game)
inp.move_y = 0.0
inp.jump = False
step(game, 60)
check("he can jump the lookout's low wall and go down the slope below it", math.hypot(p.x - lx, p.y - ly) > cfg.LOOKOUT_RADIUS + 2.0
      and p.alive, "%.1f m from its middle, %.0f health" % (math.hypot(p.x - lx, p.y - ly), p.health))
p.health = 100.0
# the cliff that rings the valley: down it he can come anywhere (and may be hurt), up it nowhere
place(game, 0.0, -100.0, 180.0)
inp.move_y = 1.0
inp.sprint = True
for k in range(900):
    inp.jump = k % 40 < 3                               # he runs at it and jumps at it, again and again
    step(game)
inp.move_y = 0.0
inp.sprint = False
inp.jump = False
step(game, 30)
check("the cliffs still close the valley: a ranger who runs and jumps at them does not get up",
      math.hypot(p.x, p.y) <= cfg.PLAY_RADIUS + 1.0 and p.z < ter.height(0.0, -118.0) + 4.5,
      "%.1f m out, %.1f m above the valley floor" % (math.hypot(p.x, p.y), p.z - ter.height(0.0, -118.0)))
tries = []
for ang in range(0, 360, 20):
    if 330.0 < ang + 7.0 or ang + 7.0 < 10.0:
        continue                                        # (there the trail leads up)
    deg = ang + 7.0
    if abs(deg - cfg.MINE_ANGLE) < 8.0:
        deg += 12.0                                     # (there the old mine goes in: he would walk into it)
    a = math.radians(deg)
    place(game, math.cos(a) * 112.0, math.sin(a) * 112.0)
    z0 = p.z
    p.yaw = math.degrees(math.atan2(-math.cos(a), math.sin(a))) % 360.0
    p.stamina = 100.0
    inp.move_y = 1.0
    inp.sprint = True
    for k in range(420):
        inp.jump = k % 35 < 3
        step(game)
    tries.append(round(p.z - z0, 1))
inp.move_y = 0.0
inp.sprint = False
inp.jump = False
check("... at sixteen places round the valley: nowhere does he gain more than a few steps of height", max(tries) < 3.6,
      "highest %.1f m above where he set out: %s" % (max(tries), tries))
p.health = 100.0
p.stamina = 100.0
a = math.radians(200.0)
place(game, math.cos(a) * 137.0, math.sin(a) * 137.0)
z_top = p.z
p.yaw = math.degrees(math.atan2(math.cos(a), -math.sin(a))) % 360.0     # back towards the valley
inp.move_y = 1.0
step(game, 300)
inp.move_y = 0.0
step(game, 60)
check("from the mountain he comes down over the cliff into the valley anywhere",
      math.hypot(p.x, p.y) < 127.0 and p.z < z_top - 5.0 and p.alive,
      "from %.1f m down to %.1f m, health %.0f" % (z_top, p.z, p.health))
p.health = 100.0
a = math.radians(-60.0)
place(game, math.cos(a) * 186.0, math.sin(a) * 186.0)
p.yaw = math.degrees(math.atan2(-math.cos(a), math.sin(a))) % 360.0
inp.move_y = 1.0
step(game, 240)
inp.move_y = 0.0
check("far out the world ends for him at a ring in the mountains", math.hypot(p.x, p.y) <= cfg.ROAM_RADIUS + 0.01,
      "%.1f m out" % math.hypot(p.x, p.y))
trees_up = [c for cell in phys.grid.values() for c in cell if c.kind == "tree" and 140.0 < math.hypot(c.x, c.y) < 180.0]
check("the trees of the mountainside are solid like the valley's", len(trees_up) > 200, "%d of them" % len(trees_up))
doe = who("deer_meadow_0")
doe.x, doe.y = -132.0, 0.0                  # pushed a little past the ring, far from the trail
doe.walk(1.0 / 60.0, 90.0, 2.0)
check("an animal that gets a hair past the ring is put back on it, not on to the trail",
      abs(math.hypot(doe.x, doe.y) - (cfg.PLAY_RADIUS - 1.0)) < 0.5 and doe.x < -100.0, "(%.0f, %.0f)" % (doe.x, doe.y))
check("saving", game.save_game("slot4"), "%s, alive %s, %s" % (game.state, p.alive, messages()[:2]))
check("loading", game.load_game("slot4"))
from game import savegame
check("the save knows the place by name", savegame.place_name(lx, ly) == "on the lookout"
      and savegame.place_name(float(px[50]), float(py[50])) == "on the mountain trail"
      and savegame.place_name(*cv(m0 + 2.0)) == "at the bear's cave")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
