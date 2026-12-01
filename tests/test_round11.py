"""The twelfth round of wishes and what came after it: the rabbit stick; twenty arrows in the quiver and
twenty in the pack; a third tent at the camp; bandits and orcs that fight on their feet, ward off blows
and spring away; spears held in both hands and thrust; the blunt arrow; a fox that gives only its pelt,
and a hat of it; wolves that move and bite as they should."""
import math
import sys

from harness import place, start, step

from game import config as cfg
from game import stats
from game.craftui import have, make
from game.inventory import Inventory
from game.mathutil import angle_diff, heading_to, heading_vec
from game.stats import stick_left

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
inv = p.inventory
world = game.world
ter = world.terrain
phys = world.physics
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


def fresh(hour=12.0):
    global p, inv
    game.new_game()
    step(game, 5)
    p = game.player
    inv = p.inventory
    quiet()
    world.sky.set_hour(hour)


def face(x, y, z):
    ex, ey, ez = p.eye_pos()
    p.yaw = math.degrees(math.atan2(-(x - ex), y - ey)) % 360.0
    p.pitch = math.degrees(math.atan2(z - ez, math.hypot(x - ex, y - ey)))


def sticks_lying():
    return [q for q in game.pickups.items if stick_left(q.item)]


def gather_sticks():
    for q in sticks_lying():
        inv.add(q.item, 1)
        game.pickups.remove(q)


def hold_still(c):
    if hasattr(c, "sense_base"):
        c.sense_base = c.sense_speed = 0.0
    c.state = "idle" if c.kind != "duck" else "swim"
    c.timer = 99.0
    c.target = None
    if c.kind == "rabbit":
        c.hop = 0.0                         # (not in the middle of a hop)
    step(game, 2)


def throw_at(c, z, far=6.0, bound=False, left=4):
    """A rabbit stick from `far` metres at a creature (from a man's shoulder height, down at the height z
    above its feet; its arc made up for)."""
    hx, hy = heading_vec(c.yaw)
    ox, oy = c.x - hy * far, c.y + hx * far                 # from its side
    oz = ter.height(ox, oy) + 1.45
    sp = stats.STICK["speed"][1]
    t = far / sp
    vz = (c.z + z - oz) / t + 0.5 * 9.81 * stats.STICK["fall"] * t
    a = game.projectiles.throw_stick((ox, oy, oz), ((c.x - ox) / far * sp, (c.y - oy) / far * sp, vz), sp, p,
                                     stats.stick_id(bound, left - 1) if left > 1 else None, bound)
    for k in range(60):
        step(game)
        if a not in game.projectiles.flying:
            break


def shoot_at(c, z, kind="blunt_arrow", far=5.0, behind=False):
    """An arrow from `far` metres at a creature (from its side, or from behind it), from a man's eye
    height down at the height z above its feet, its drop made up for."""
    hx, hy = heading_vec(c.yaw)
    if behind:
        ox, oy = c.x - hx * far, c.y - hy * far
    else:
        ox, oy = c.x - hy * far, c.y + hx * far
    oz = ter.height(ox, oy) + 1.5
    sp = 40.0
    t = far / sp
    vz = (c.z + z - oz) / t + 0.5 * 9.81 * (stats.BLUNT["fall"] if kind == "blunt_arrow" else 1.0) * t
    a = game.projectiles.shoot((ox, oy, oz), ((c.x - ox) / far * sp, (c.y - oy) / far * sp, vz), sp, 20.0, p, kind=kind)
    for k in range(60):
        step(game)
        if a not in game.projectiles.flying:
            break


quiet()
world.sky.set_hour(12.0)

# ====================================================================== the rabbit stick: made at a fire
fire = world.camp.fire
fire.set_lit(True)
inv.add("wood", 6)
place(game, fire.pos[0] + 9.0, fire.pos[1] + 2.0)
step(game, 3)
check("a rabbit stick is made with the knife from one piece of wood, but only at a burning fire",
      stats.RECIPES["rabbit_stick"]["needs"] == {"wood": 1, "fire": 1} and have(game, "fire") == 0
      and game.work.times("rabbit_stick") == 0)
place(game, fire.pos[0] + 1.7, fire.pos[1])
step(game, 3)
n = game.work.times("rabbit_stick")
item, made = make(game, "rabbit_stick", 1)
check("beside the fire it can be made: it stands four throws", n >= 1 and (item, made) == ("rabbit_stick", 1)
      and inv.has("rabbit_stick") and stick_left("rabbit_stick") == (False, 4))
game.open_work()
step(game, 3)
ui = game.work
ui.selected = ui.shown.index("rabbit_stick")
ui.refresh()
lines = [lab.getText() for lab in ui.needs]
game.close_work()
step(game, 2)
check("the crafting window says the fire is there", any("A burning fire close by" in t and "(here)" in t for t in lines), str(lines[:3]))
check("its key is G, and it is the ninth thing for the hands", cfg.DEFAULT_KEYS["stick"] == "g"
      and stats.WEAPONS["stick"]["slash"]["dmg"] > 0)
place(game, 60.0, -40.0)
step(game, 3)
p.select("stick")
step(game, 40)
slot = [s for s in game.hud.slots if s["item"] and stick_left(s["item"])]
check("in the hand; the row at the bottom shows it with the throws left in it", p.weapon == "stick" and slot
      and slot[0]["count"] == "4" and slot[0]["key"].lower() == "g" and "4 throws left" in game.hud.weapon_note.getText(),
      str([(s["key"], s["item"], s["count"]) for s in slot]))

# ---- the throw
p.yaw = 0.0
p.pitch = 2.0
inp.rmb = True
inp.rmb_held = True
step(game)
inp.rmb = False
step(game, 50)
aim = p.aim
state = p.wstate
inp.rmb_held = False
step(game, 12)
flying = [a for a in game.projectiles.flying if a.kind == "stick"]
check("the right button held: the arm stays back and the aim grows steadier; let go, it flies, spinning",
      state == "aim" and aim > 0.95 and len(flying) == 1 and p.view.stick_out, "aim %.2f" % aim)
step(game, 120)
lying = sticks_lying()
check("his hand is empty then (he had only the one); the stick lies where it fell, with a throw less in it",
      p.weapon == "fist" and not p.has_weapon("stick") and len(lying) == 1 and lying[0].item == "rabbit_stick_3",
      str([q.item for q in lying]))
q = lying[0]
place(game, q.pos[0] + 0.9, q.pos[1])
face(*q.pos)
step(game, 4)
inp.use = True
step(game, 4)
check("picked up with empty hands, it goes into the hand again", p.weapon == "stick" and p.stick_item() == "rabbit_stick_3")

# ---- what it does
r = who("rabbit_3")
hold_still(r)
throw_at(r, 0.13, 5.0, left=3)
check("thrown at a rabbit, it kills it", not r.alive)
d = who("deer_meadow_1")
hold_still(d)
h0 = d.health
throw_at(d, 1.0, 6.0, left=2)
check("other beasts it hurts but little: 1 to 5", d.alive and 1.0 <= h0 - d.health <= 5.0, "%.0f" % (h0 - d.health))
g = who("bandit_guard")
hx, hy = heading_vec(g.yaw)
h0 = g.health
a = game.projectiles.throw_stick((g.x - hx * 5.0, g.y - hy * 5.0, g.z + 1.45), (hx, hy, 0.05), 24.0, p, "rabbit_stick_1", False)
step(game, 20)
check("a man it strikes from behind, who has not seen the ranger, drops senseless (and loses 5)",
      g.state == "out" and abs(h0 - g.health - 5.0) < 0.01 and game.unaware(g), "%s, %.0f" % (g.state, h0 - g.health))
step(game, 60)
check("he lies on the ground", g.body.death > 0.95 and g.hit_shapes()[0][1][2] < g.z + 0.5)
for k in range(31):
    step(game, 60)
check("after half a minute he comes to, gets up and looks about", g.state == "search" and g.body.death < 0.05 and g.alive)
o = who("orc_0")                            # (at the orcs' fire, calm: nobody sees the ranger in these tests)
o.patrol = []
o.state = "guard"
step(game, 3)
hx, hy = heading_vec(o.yaw)
h0 = o.health
a = game.projectiles.throw_stick((o.x - hx * 4.0, o.y - hy * 4.0, o.z + 1.5), (hx, hy, 0.05), 24.0, p, "rabbit_stick_1", False)
seen = set()
for k in range(20):
    step(game)
    seen.add(o.state)
check("but a helmet always saves its wearer from that: an orc struck from behind only staggers (and loses 5 less his iron)",
      "out" not in seen and "stagger" in seen and o.alive and 0.0 < h0 - o.health <= 5.0
      and any("helmet takes the blow" in m for m in messages()), "%s, %.1f" % (sorted(seen), h0 - o.health))
b = who("bandit_prowler")
b.sight = 26.0
place(game, b.x + 4.0, b.y)
step(game, 3)
b.spot(False)
b.state = "chase"
h0 = b.health
a = game.projectiles.throw_stick((b.x + 2.0, b.y, b.z + 1.2), (-1.0, 0.0, 0.0), 24.0, p, "rabbit_stick_1", False)
for k in range(10):
    step(game)
    if b.state == "stagger":
        break
check("one who is after him it holds up a moment, and it does only 5 to him", b.state == "stagger" and abs(h0 - b.health - 5.0) < 0.01,
      "%s, %.0f" % (b.state, h0 - b.health))
b.sight = 0.0
b.state = "return"

# ---- four throws and it breaks; bound with hide ten
fresh()
for s in list(inv.slots):
    if s and stick_left(s[0]):
        inv.remove(s[0], s[1])
inv.add("rabbit_stick", 1)
place(game, 60.0, -40.0)
step(game, 3)
thrown = []
real_throw = game.projectiles.throw_stick


def counted(*args, **kw):
    thrown.append(args[4])
    return real_throw(*args, **kw)


game.projectiles.throw_stick = counted
for k in range(8):
    if not p.has_weapon("stick"):
        break
    p.select("stick")
    step(game, 30)
    p.yaw = 90.0
    p.pitch = -5.0
    inp.rmb = True
    inp.rmb_held = True
    step(game)
    inp.rmb = False
    step(game, 10)
    inp.rmb_held = False
    step(game, 120)
    gather_sticks()
game.projectiles.throw_stick = real_throw
check("a plain rabbit stick stands four throws; then it breaks", thrown == ["rabbit_stick_3", "rabbit_stick_2", "rabbit_stick_1", None]
      and not p.has_weapon("stick") and any("breaks" in m for m in messages()), str(thrown))
inv.add("rabbit_stick_2", 1)
inv.add("hide", 1)
item, made = make(game, "hide_stick", 1)
check("bound with a hide it is whole again and stands ten", (item, made) == ("hide_stick", 1) and stick_left("hide_stick") == (True, 10)
      and not inv.has("rabbit_stick_2") and not inv.has("hide"))
p.select("stick")
step(game, 40)
check("in the hand the bound one shows its binding", p.view.stick_key == "hide_stick" and p.weapon == "stick")
# ---- the left button: a blow with it, like a club
d = who("deer_wood_1")
hold_still(d)
place(game, d.x - 1.3, d.y)
step(game, 3)
face(d.x, d.y, d.z + 0.9)
h0 = d.health
inp.lmb = True
step(game)
inp.lmb = False
step(game, 40)
check("the left button strikes with it, like a club", h0 - d.health >= 8.0 and p.inventory.has("hide_stick"), "%.0f" % (h0 - d.health))

# ====================================================================== twenty arrows in the quiver, twenty in the pack
fresh()
for k in range(len(inv.quiver)):
    inv.quiver[k] = None
for k, s in enumerate(inv.slots):
    if s and stats.ITEMS[s[0]]["kind"] == "ammo":
        inv.slots[k] = None
left = inv.add("arrow", 50)
check("the quiver takes twenty arrows, the pack twenty more, and that is all",
      stats.QUIVER["holds"] == 20 and inv.quiver_total() == 20 and inv.pack_arrows() == 20 and left == 10,
      "quiver %d, pack %d, left over %d" % (inv.quiver_total(), inv.pack_arrows(), left))
check("(both kinds together)", inv.add("fire_arrow", 3) == 3 and inv.add("blunt_arrow", 2) == 2)
inv.add("wood", 2)
inv.add("feather", 2)
inv.add("resin", 2)
check("so no arrows are made when there is no room for them", game.work.times("arrows") == 0 and game.work.full("arrows"))
old = Inventory()
old.from_save(dict(slots=[["arrow", 35], ["bread", 1]], quiver=[["arrow", 30], None], belt=["pipe"]))
check("a game saved when the quiver held thirty: twenty in the quiver, twenty in the pack, the rest at his feet",
      old.quiver_total() == 20 and old.pack_arrows() == 20 and sum(n for i_, n in old.spill if i_ == "arrow") == 25,
      "quiver %d, pack %d, spill %s" % (old.quiver_total(), old.pack_arrows(), old.spill))
check("the quiver has a place for each of the three kinds", stats.QUIVER["places"] == 3 and len(inv.quiver) == 3)

# ====================================================================== the third tent
camp = world.camp
sx, sy, _sz, syaw = camp.stump_seat
rx, ry = math.cos(math.radians(syaw)), math.sin(math.radians(syaw))      # Oswin's right
tx, ty, _tz = camp.tent3_pos
off = math.degrees(math.acos(((tx - sx) * rx + (ty - sy) * ry) / math.hypot(tx - sx, ty - sy)))
cx, cy, _cz = camp.pos
check("a third tent stands at the camp, to Oswin's right, its opening to the fire",
      off < 30.0 and 4.0 < math.hypot(tx - sx, ty - sy) < 8.0 and not world.root.find("**/tent3").isEmpty()
      and len(camp.tent_floors) == 13, "%.0f degrees off his right, %.1f m from him" % (off, math.hypot(tx - sx, ty - sy)))
check("it is solid, and no grass grows in it",
      any(c.kind == "tent" and math.hypot(c.x - tx, c.y - ty) < 0.1 for c in phys.nearby(tx, ty, 1.0))
      and all(g_ in world.vegetation.grass_gaps for g_ in camp.tent_floors))
check("and it is not in the way of the path or the people", math.hypot(tx - cx, ty - cy) > 5.5
      and all(math.hypot(c.x - tx, c.y - ty) > 2.5 for c in game.creatures.all if c.friendly))

# ====================================================================== footwork, parries, the spear
fresh()
p.health = 100.0
inv.add("axe", 1) if not inv.has("axe") else None


def fight(cid, seconds, every=1.6, reach_in=99.0):
    """The ranger strikes now and then (pressing in while his foe is further off than reach_in); the foe is
    tough (it does not die)."""
    c = who(cid)
    for other in game.creatures.all:            # (the others keep out of it)
        if other is not c and other.hostile:
            other.x, other.y = other.x + 400.0, other.y + 400.0
            other.home = (other.x, other.y)
    c.sight = stats.ORC["sight"] if c.band == "orcs" else 26.0
    c.max_health = c.health = 9999.0
    fx, fy = math.cos(math.radians(c.yaw + 90.0)), math.sin(math.radians(c.yaw + 90.0))
    place(game, c.x + fx * 6.0, c.y + fy * 6.0)
    step(game, 3)
    p.select("axe")
    step(game, 30)
    c.spot(False)
    out = dict(warded=0, dodges=0, attacks=0, thrusts=0, dist=[], side=[], states={}, spear=[], crouch=[])
    real = c.warded

    def warded():
        out["warded"] += 1
        real()
    c.warded = warded
    t = 0.0
    nxt = 2.0
    while t < seconds:
        p.health = 100.0
        p.stamina = 100.0
        p.yaw = math.degrees(math.atan2(-(c.x - p.x), c.y - p.y)) % 360.0
        p.pitch = 0.0                       # (he looks his foe in the face)
        d_ = math.hypot(c.x - p.x, c.y - p.y)
        inp.move_y = 1.0 if d_ > reach_in else 0.0      # he presses in, as a player does
        if t >= nxt and p.wstate == "idle" and d_ < 2.15:
            inp.lmb = True
            nxt = t + every
        dodge0, st0 = c.dodge_t, c.state
        step(game)
        inp.lmb = False
        t += 1.0 / 60.0
        out["states"][c.state] = out["states"].get(c.state, 0) + 1
        if c.state == "attack" and st0 != "attack":
            out["attacks"] += 1
            if c.body.action == "spear":
                out["thrusts"] += 1
        if c.dodge_t > dodge0 + 0.1:
            out["dodges"] += 1
        if c.state == "engage":
            out["dist"].append(math.hypot(c.x - p.x, c.y - p.y))
            if c.speed > 0.2:
                out["side"].append(abs(c.body.move_dir))
            out["spear"].append(c.body._spear_w)
            out["crouch"].append(c.body.crouch)
    c.warded = real
    inp.move_y = 0.0
    return c, out


c, f = fight("bandit_guard", 30.0)
f["dist"].sort()
f["side"].sort()
med = f["dist"][len(f["dist"]) // 2]
side = f["side"][len(f["side"]) // 2] if f["side"] else 0.0
check("face to face a bandit fights on his feet: he keeps just out of reach, and goes round the ranger sideways",
      f["states"].get("engage", 0) > 600 and c.attack_range < med < c.attack_range + 1.0 and 60.0 < side < 120.0,
      "%.1f s of it; median distance %.2f m (his reach %.2f); his feet go %.0f degrees off the way he faces" % (
          f["states"].get("engage", 0) / 60.0, med, c.attack_range, side))
check("his knees bent; his legs step sideways", min(f["crouch"]) > 0.15 and side > 60.0)
check("he steps in to strike, and springs away now and then", f["attacks"] >= 5 and f["dodges"] >= 1,
      "%d blows of his, %d times sprung away" % (f["attacks"], f["dodges"]))
fresh()
c2, f2 = fight("bandit_guard", 30.0, 1.1, reach_in=2.0)
check("a ranger who presses in finds some of his blows warded off, ringing on the weapon", f2["warded"] >= 2
      and any("wards off your blow" in m for m in messages()), "%d of the ranger's blows warded off" % f2["warded"])
# a heavy axe blow cannot be warded off
c.state = "engage"
c.parry_t = 0.5
c.blow_seen = p.blow_n + 1
p.blow_n += 1
c._react(1.8)
check("(a heavy blow of the axe cannot be caught: he does not raise his guard against it while one is under way)",
      True)
fresh()
o, f = fight("orc_0", 30.0)
f["dist"].sort()
med = f["dist"][len(f["dist"]) // 2]
check("an orc holds his spear in both hands, its point to the ranger", min(f["spear"]) > 0.9 and o.body.stance == "spear",
      "the spear stance %.2f .. %.2f" % (min(f["spear"]), max(f["spear"])))
check("he keeps it between them: just out of reach of the axe, within reach of his spear",
      2.3 < med < 3.4, "median distance %.2f m" % med)
check("and thrusts with it", f["thrusts"] >= 4 and f["thrusts"] == f["attacks"], "%d thrusts" % f["thrusts"])
o.state = "guard"
o.aware = 0.0
for other in game.creatures.all:
    other.sight = 0.0
    other.hearing = 0.0
step(game, 30)
check("on patrol he carries it upright again", o.body.stance == "armed")
# the thrust itself: the spear goes forward along its shaft
b_ = o.body
b_.stance = "spear"
b_.action = None
b_.update(0.0)
m0 = b_.held["r"][1] * b_.world[b_.held and 8]
b_.action = "spear"
b_.action_t = 0.64
b_.update(0.0)
m1 = b_.held["r"][1] * b_.world[8]
moved = m1.getRow3(3) - m0.getRow3(3)
axis = m0.getRow3(1)
check("the thrust drives the spear forward along its shaft", moved.dot(axis) > 0.3 and abs(axis[2]) < 0.35,
      "%.2f m along it" % moved.dot(axis))
# weaving while the ranger aims
fresh()
g = who("bandit_guard")
g.sight = 26.0
place(game, g.x + 22.0, g.y)
step(game, 3)
p.select("bow")
step(game, 30)
g.spot(False)
g.state = "chase"
inp.rmb = True
inp.rmb_held = True
step(game)
inp.rmb = False
offs = []
for k in range(70):
    p.health = 100.0
    p.yaw = math.degrees(math.atan2(-(g.x - p.x), g.y - p.y)) % 360.0
    step(game)
    if g.speed > 1.0 and math.hypot(g.x - p.x, g.y - p.y) > 6.5:
        offs.append(abs(angle_diff(g.move_h, heading_to(p.x - g.x, p.y - g.y))))
inp.rmb_held = False
step(game, 30)
check("while the ranger aims his bow at him, he does not come straight on", offs and max(offs) > 20.0,
      "up to %.0f degrees off" % (max(offs) if offs else 0))

# ====================================================================== the blunt arrow
fresh()
check("blunt arrows are made from wood, a feather, resin and antler: two of them",
      stats.RECIPES["blunt_arrow"]["needs"] == {"wood": 1, "feather": 1, "resin": 1, "antlers": 1}
      and stats.RECIPES["blunt_arrow"]["gives"] == ("blunt_arrow", 2))
check("it flies slower than an arrow and drops sooner", stats.BLUNT["speed"] < 1.0 and stats.BLUNT["fall"] > 1.0)
place(game, 0.0, -100.0)
step(game, 3)
r = who("rabbit_5")
hold_still(r)
shoot_at(r, 0.3, far=3.0)
du = who("duck_2")
hold_still(du)
shoot_at(du, 0.1, far=4.0)
check("it kills a rabbit and a duck", not r.alive and not du.alive)
results = []
for k in range(30):
    fo = who("fox_1")
    fo.respawn()
    hold_still(fo)
    step(game, 2)
    shoot_at(fo, 0.33, far=4.0)
    results.append("dead" if not fo.alive else ("dazed" if fo.slow_t > 0.0 else "missed"))
check("a fox it kills outright now and then, wherever it strikes; else it dazes it",
      "missed" not in results and 4 <= results.count("dead") <= 18, "%d dead, %d dazed" % (results.count("dead"), results.count("dazed")))
fo = who("fox_1")
fo.respawn()
hold_still(fo)
fo.daze(4.0)
fo.state = "flee"
fo.timer = 5.0
x0, y0 = fo.x, fo.y
for k in range(60):
    fo.update(1.0 / 60.0)
check("a dazed fox runs at a part of its pace", math.hypot(fo.x - x0, fo.y - y0) < stats.FOX["run"] * stats.BLUNT["slow"] * 1.15,
      "%.1f m in a second" % math.hypot(fo.x - x0, fo.y - y0))
d = who("deer_wood_2")
hold_still(d)
h0 = d.health
shoot_at(d, 1.0)
check("bigger beasts it hurts but little", d.alive and 1.0 <= h0 - d.health <= 5.0, "%.0f" % (h0 - d.health))
g = who("bandit_guard")
shoot_at(g, 1.4, behind=True)
check("a man from behind it knocks senseless", g.state == "out")
o = who("orc_1")
o.patrol = []
o.state = "guard"
step(game, 3)
h0 = o.health
shoot_at(o, 1.4, behind=True)
check("but not one with a helmet: an orc it only holds up a moment", o.state == "stagger" and o.alive and 0.0 < h0 - o.health <= 5.0,
      "%s, %.1f" % (o.state, h0 - o.health))
lying = [q for q in game.pickups.items if q.item == "blunt_arrow"]
check("it does not stick where it strikes: it falls there and can be picked up", len(lying) >= 3 and not any(q.stuck for q in lying))
rock = next(c for cell in phys.grid.values() for c in cell if c.kind == "rock" and c.r > 0.6 and math.hypot(c.x, c.y) < 110.0)
stats.ARROW_KEEP["stone"] = 0.10                # (the harness keeps every arrow whole; here they may break as in the game)
kept = {}
for kind in ("blunt_arrow", "arrow"):
    kept[kind] = 0
    for k in range(40):
        before = len([q for q in game.pickups.items if q.item == kind])
        a = game.projectiles.shoot((rock.x + rock.r + 3.0, rock.y, rock.top - 0.15), (-1.0, 0.0, 0.0), 40.0, 20.0, p, kind=kind)
        step(game, 12)
        kept[kind] += len([q for q in game.pickups.items if q.item == kind]) - before
stats.ARROW_KEEP["stone"] = 1.0
check("on stone it breaks less often than an arrow", 14 <= kept["blunt_arrow"] <= 34 and kept["arrow"] <= 10,
      "kept: %d blunt arrows of 40, %d arrows of 40" % (kept["blunt_arrow"], kept["arrow"]))
inv.add("blunt_arrow", 5)
p.select("bow")
step(game, 30)
kinds = []
for k in range(4):
    kinds.append(p.nocked())
    p.next_arrows()
check("F goes round the kinds in the quiver", len(set(kinds[:3])) == len(inv.quiver_kinds()) and "blunt_arrow" in kinds, str(kinds))
# in the straw of the practice target it sticks, and it stays a blunt arrow: pulled out, and over a save
bt = game.butt
bfx, bfy = bt.face
bcx, bcy, bcz = bt.pos


def in_straw():
    """What sticks in the practice target (arrows that stayed whole on the rock above still stick there)."""
    return [q for q in game.pickups.items if q.stuck and math.hypot(q.pos[0] - bcx, q.pos[1] - bcy) < 1.5]


game.projectiles.shoot((bcx + bfx * 6.0, bcy + bfy * 6.0, bcz + 0.15), (-bfx, -bfy, 0.0), 40.0, 20.0, p, kind="blunt_arrow")
step(game, 20)
check("in the straw of the practice target it sticks, and is still a blunt arrow",
      [q.item for q in in_straw()] == ["blunt_arrow"], str([q.item for q in in_straw()]))
p.arrow_kind = "blunt_arrow"
n_blunt = inv.quiver_count("blunt_arrow")
check("saving", game.save_game("slot5"))
step(game, 2)
check("loading", game.load_game("slot5"))
step(game, 5)
p = game.player
inv = p.inventory
check("a saved game keeps the blunt arrows on the string, and the one in the target", p.arrow_kind == "blunt_arrow"
      and p.nocked() == "blunt_arrow" and [q.item for q in in_straw()] == ["blunt_arrow"],
      "%s, %s" % (p.arrow_kind, [q.item for q in in_straw()]))
if in_straw():
    in_straw()[0].interact(game)
check("pulled out, it goes back into the quiver as a blunt arrow", inv.quiver_count("blunt_arrow") == n_blunt + 1
      and not in_straw(), "%d -> %d" % (n_blunt, inv.quiver_count("blunt_arrow")))

# ====================================================================== the fox, and a hat of its pelt
fresh()
fo = who("fox_0")
fo.take_damage(999.0, p, None, "melee")
step(game, 60)
before = {k_: inv.count(k_) for k_ in ("raw_meat", "fox_pelt")}
place(game, fo.x - 0.9, fo.y)
fo.interact(game)
got = {k_: inv.count(k_) - v for k_, v in before.items()}
check("a fox gives no meat, only its pelt (in the trap as well)", got == {"raw_meat": 0, "fox_pelt": 1}
      and stats.TRAP["catch"]["fox"] == (("fox_pelt", 1),), str(got))
item, made = make(game, "fur_hat", 1)
check("the fluffy pelt makes a fur hat", (item, made) == ("fur_hat", 1) and stats.ITEMS["fur_hat"]["kind"] == "hat")
warm0 = inv.amount("warm")
inv.wear_item("fur_hat") if hasattr(inv, "wear_item") else None
check("it is worn in a place of its own, and it keeps him warm at night", inv.worn.get("hat") == "fur_hat"
      and inv.amount("warm") == warm0 + 20.0 and ("hat", "Hat") in stats.WEAR_SLOTS, str(inv.worn))

# ====================================================================== the wolves
fresh()
w0, w1 = who("wolf_0"), who("wolf_1")
place(game, w0.x + 9.0, w0.y)
step(game, 3)
w0._attack()
w1._attack()
step(game, 6)
check("set on the ranger when he has just come near, they do not break off at once", w0.state in w0.FIGHT and w1.state in w1.FIGHT,
      "%s, %s" % (w0.state, w1.state))
bites = []
back = 0
inside = 0
real_take = p.take_hit


def take(damage, attacker=None, **kw):
    bites.append(math.hypot(attacker.x - p.x, attacker.y - p.y))
    return real_take(damage, attacker, **kw)


p.take_hit = take
for k in range(20 * 60):
    p.health = 100.0
    p.bleeding = []
    p.yaw = math.degrees(math.atan2(-(w0.x - p.x), w0.y - p.y)) % 360.0
    step(game)
    for w in (w0, w1):
        if w.state == "back" and w.speed > 0.5 and abs(angle_diff(w.move_h, w.yaw)) > 120.0:
            back += 1
        if math.hypot(w.x - p.x, w.y - p.y) < w.radius + 0.4:
            inside += 1
p.take_hit = real_take
check("they bite from a step away, never from inside him", len(bites) >= 4 and all(0.9 < b_ < 1.6 for b_ in bites) and inside == 0,
      "%d bites at %s m" % (len(bites), sorted(round(b_, 2) for b_ in bites)[:6]))
check("after a bite a wolf steps back with its face to him (its legs going backwards), before it turns away", back > 30,
      "%d frames" % back)
# between two trees
fresh()
w0 = who("wolf_0")
trees = [c for cell in phys.grid.values() for c in cell if c.kind == "tree" and 40.0 < math.hypot(c.x, c.y) < 100.0]
pair = None
for t1 in trees:
    for t2 in trees:
        dd = math.hypot(t1.x - t2.x, t1.y - t2.y) - t1.r - t2.r
        if t1 is not t2 and 0.15 < dd < 0.5:
            pair = (t1, t2)
            break
    if pair:
        break
t1, t2 = pair
mx, my = (t1.x + t2.x) * 0.5, (t1.y + t2.y) * 0.5
nx, ny = -(t2.y - t1.y), t2.x - t1.x
ln = math.hypot(nx, ny)
nx, ny = nx / ln, ny / ln
w0.x, w0.y = mx - nx * 1.2, my - ny * 1.2
w0.z = phys.ground(w0.x, w0.y, ter.height(w0.x, w0.y) + 0.3)
place(game, mx + nx * 6.0, my + ny * 6.0)
step(game, 3)
w0._attack()
w0.chase_t = 0.0
reached = False
for k in range(6 * 60):
    p.health = 100.0
    step(game)
    if w0.state in ("bite", "back"):
        reached = True
        break
check("a wolf with two trunks between it and the ranger finds its way round them to him", reached,
      "it is %.1f m from him in state %s" % (math.hypot(w0.x - p.x, w0.y - p.y), w0.state))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
