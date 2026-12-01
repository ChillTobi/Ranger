"""After the twelfth round: stalking deer (a ducking ranger who keeps still while a deer stares is not
made out); flares that burn without end in the camp's and the mine's holders and where the bandits lit
them; the bandits light the tower's flares at nightfall, and in the morning they go out."""
import math
import sys

from harness import place, start, step

from game import stats
from game.mathutil import heading_vec

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
world = game.world
fails = 0
HOLD = stats.HOLDER
FULL = stats.FLARE["burn_seconds"]


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def who(cid):
    return game.creatures.by_id[cid]


def holder(hid):
    return [h for h in game.holders.all if h.id == hid][0]


def fresh(hour=12.0):
    global p
    game.new_game()
    step(game, 5)
    p = game.player
    world.sky.set_hour(hour)
    game.hud.clear_messages()


# ====================================================================== stalking a deer
def lone_deer():
    """A deer in the meadow or the wood, with every other animal deaf and blind (so that only it counts)."""
    deer = [c for c in game.creatures.all if c.kind == "deer" and c.alive]
    c = deer[0]
    for o in game.creatures.all:
        if o is not c and hasattr(o, "sense_base"):
            o.sense_base = o.sense_speed = 0.0
        if o is not c and getattr(o, "kind", "") in ("deer", "goat", "rabbit", "fox"):
            o.state = "idle"
            o.timer = 99.0
    c.state = "idle"
    c.timer = 99.0
    c.target = None
    return c


def walk_up(c, ducked, freeze, start_at=30.0, seconds=60.0):
    """Walk (ducking or not) straight at the deer from the way it faces. freeze: stand still while it
    stares. Returns (distance at which it ran or None, the closest he got, how often it stared, how often
    it grazed on after a stare, the deer's state as it ran)."""
    fx, fy = heading_vec(c.yaw)
    sx, sy = c.x + fx * start_at, c.y + fy * start_at
    place(game, sx, sy)
    c.state = "idle"
    c.timer = 99.0
    c.target = None
    inp.duck = ducked
    inp.move_y = 0.0
    step(game, 20)
    stares = grazed = 0
    closest = 999.0
    was = c.state
    ran = None
    before = c.state
    for k in range(int(seconds * 60)):
        p.yaw = math.degrees(math.atan2(-(c.x - p.x), c.y - p.y))
        inp.move_y = 0.0 if (freeze and c.state == "watch") else 1.0
        before = c.state
        step(game)
        d = math.hypot(c.x - p.x, c.y - p.y)
        closest = min(closest, d)
        if c.state == "watch" and was != "watch":
            stares += 1
        if was == "watch" and c.state == "idle":
            grazed += 1
        was = c.state
        if c.state == "flee":
            ran = d
            break
        if d < 2.5:
            break
    inp.move_y = 0.0
    inp.duck = False
    step(game, 5)
    return ran, closest, stares, grazed, before


fresh()
c = lone_deer()
ran, closest, stares, grazed, before = walk_up(c, ducked=True, freeze=True)
check("a ducking ranger who keeps still whenever the deer stares at him is not made out: it grazes on",
      stares >= 2 and grazed >= 1, "%d stares, %d times it grazed on" % (stares, grazed))
check("so he creeps up to about 6 m before it runs", ran is not None and 4.5 < ran < 6.6, "ran at %s m, closest %.1f m" % (None if ran is None else round(ran, 1), closest))

fresh()
c = lone_deer()
ran, closest, stares, grazed, before = walk_up(c, ducked=True, freeze=False)
check("but one who goes on creeping while it stares is seen, and it runs (at once, well before 6 m)",
      ran is not None and ran > 8.0 and before == "watch" and stares == 1, "ran at %s m, it was %s" % (
          None if ran is None else round(ran, 1), before))

fresh()
c = lone_deer()
ran, closest, stares, grazed, before = walk_up(c, ducked=False, freeze=False, start_at=38.0)
check("a ranger walking upright it sees as before: it runs at about 30 m",
      ran is not None and 26.0 < ran < 34.0, "ran at %s m, closest %.1f m" % (None if ran is None else round(ran, 1), closest))
check("the numbers stand in stats.py (STALK)", stats.STALK["duck"] == 0.7 and stats.STALK["look"] == 1.6)

# ====================================================================== flares without end
fresh(12.0)
camp, mine = holder("camp"), holder("mine_1")
check("the camp's and the mine's holders are endless ones, the tower's are the bandits'",
      camp.endless and mine.endless and holder("mine_gate").endless and holder("mine_2").endless
      and not any(holder(h).endless for h in HOLD["bandits"]))
camp.light()
mine.light()
door = holder("tower_door")
door.light()                                # (the ranger lights one at the tower himself, by day)
step(game, 60 * 12)
check("in them a flare burns on without burning down", camp.lit and mine.lit and camp.left == FULL and mine.left == FULL,
      "%.0f / %.0f s left" % (camp.left, mine.left))
check("but one the ranger lit at the tower burns down as a flare does", door.lit and door.left < FULL - 11.0, "%.0f s left" % door.left)
game.holders.sleep(4 * 3600.0)
check("also while he sleeps", camp.lit and camp.left == FULL and door.what == "burnt_stick",
      "%s, %s" % (camp.what, door.what))

# ====================================================================== the bandits light the tower's flares
fresh(12.0)
for cid in ("bandit_guard", "bandit_prowler", "bandit_brute", "bandit_archer"):
    who(cid).sight = 0.0                    # (nobody sees the ranger in these tests)
tower = world.tower
place(game, tower.cx + 45.0, tower.cy + 10.0)
step(game, 60 * 3)
theirs = [holder(h) for h in HOLD["bandits"]]
check("by day the tower's flares stand in their holders, unlit", all(h.what == "flare" and not h.lit for h in theirs))
world.sky.set_hour(18.45)
step(game, 60 * 2)
check("and stay so until half past six", not any(h.lit for h in theirs))
world.sky.set_hour(18.55)
g = who("bandit_guard")
home = tuple(g.home)
lit_at = {}
near = {}
seen = set()
for k in range(60 * 150):
    step(game)
    seen.add(g.state)
    for h in theirs:
        if h.lit and h.id not in lit_at:
            lit_at[h.id] = k / 60.0
            near[h.id] = (round(math.hypot(g.x - h.x, g.y - h.y), 2), round(abs(g.z - h.z), 2))
    if len(lit_at) == 3 and g.state == "guard":
        break
check("then one of the bandits goes round them and lights them, one after the other",
      len(lit_at) == 3 and "lamps" in seen and all(h.by == "bandits" for h in theirs), str(lit_at))
check("he is at each one when it catches (also up on the floor under the roof)",
      len(near) == 3 and all(dxy <= 1.05 and dz <= 1.2 for dxy, dz in near.values()), str(near))
check("and afterwards he goes back to his place", g.state == "guard" and math.hypot(g.x - home[0], g.y - home[1]) < 1.2,
      "%s, %.1f m from it" % (g.state, math.hypot(g.x - home[0], g.y - home[1])))
step(game, 60 * 12)
check("the flares the bandits lit burn without end", all(h.lit and h.left == FULL for h in theirs),
      str([round(h.left) for h in theirs]))
check("they light up the ranger for the bandits' eyes at night, near them and not far off",
      game.holders.lights_up(door.x + 4.0, door.y, door.z + 1.0)
      and not game.holders.lights_up(door.x + 30.0, door.y, door.z + 1.0))
check("saving", game.save_game("slot5"))
step(game, 2)
check("loading", game.load_game("slot5"))
step(game, 5)
theirs = [holder(h) for h in HOLD["bandits"]]
check("a saved game keeps who lit them", all(h.lit and h.by == "bandits" for h in theirs), str([h.by for h in theirs]))
world.sky.set_hour(5.95)
step(game, 30)
check("before six they still burn", all(h.lit for h in theirs))
world.sky.set_hour(6.02)
step(game, 3)
check("at six o'clock they go out by themselves; the flares stay in the holders",
      all(not h.lit and h.what == "flare" and h.by is None for h in theirs))

world.sky.set_hour(19.5)                    # he slept through nightfall: it happened meanwhile
game.holders.sleep(2 * 3600.0)
check("after a sleep through nightfall they burn, as the bandit lit them meanwhile",
      all(h.lit and h.by == "bandits" for h in theirs))
world.sky.set_hour(7.0)
game.holders.sleep(3600.0)
check("and after a sleep through the morning they are out", not any(h.lit for h in theirs))

taken = holder("tower_left")
taken.set(None)
world.sky.set_hour(18.6)
game.holders.next_round = 0.0
for k in range(60 * 150):
    step(game)
    if holder("tower_door").lit and holder("tower_top").lit and g.state == "guard":
        break
check("a holder whose flare the ranger took stays dark; the others are lit",
      holder("tower_door").lit and holder("tower_top").lit and taken.what is None and not taken.lit)

fresh(12.0)
for cid in ("bandit_guard", "bandit_prowler", "bandit_brute"):
    who(cid).take_damage(9999.0)
step(game, 5)
world.sky.set_hour(19.0)
step(game, 60 * 20)
check("with the bandits dead nobody lights them", not any(holder(h).lit for h in HOLD["bandits"]))
fresh(12.0)
who("bandit_guard").take_damage(9999.0)
for cid in ("bandit_prowler", "bandit_brute", "bandit_archer"):
    who(cid).sight = 0.0
step(game, 5)
world.sky.set_hour(19.0)
for k in range(60 * 200):
    step(game)
    if all(holder(h).lit for h in HOLD["bandits"]):
        break
check("with the guard at the door dead, another of them does it",
      all(holder(h).lit for h in HOLD["bandits"]), str([holder(h).lit for h in HOLD["bandits"]]))

# ====================================================================== after it: flares in a full pack, the stick's picture
fresh(12.0)
inv = p.inventory
h = holder("camp")
fx, fy, fz = h.focus()
place(game, fx + 1.3, fy + 0.2)
ex, ey, ez = p.eye_pos()
p.yaw = math.degrees(math.atan2(-(fx - ex), fy - ey)) % 360.0
p.pitch = math.degrees(math.atan2(fz - ez, math.hypot(fx - ex, fy - ey)))
while inv.free_slots() > 0:
    inv.add("horn", 20)
step(game, 6)
check("flares stack, so a full pack still takes one more flare where it has one",
      stats.ITEMS["flare"]["stack"] == 5 and game.hud.prompt_text == "Take the flare" and inv.fits("flare"), repr(game.hud.prompt_text))
inv.remove("flare", inv.count("flare"))
inv.add("horn", 20)
step(game, 6)
check("and where it has none, the prompt says there is no room before E is pressed",
      game.hud.prompt_text == "Take the flare (no room in your pack)", repr(game.hud.prompt_text))
from game.icons import icon_pose
outer = icon_pose("rabbit_stick", 0.1)
lo, hi = outer.getTightBounds()
check("a rabbit stick's picture lies across its place, no bigger than it (it was shown end on, as big as its thickness made it)",
      (hi[0] - lo[0]) <= 0.1 * 1.02 and (hi[2] - lo[2]) <= 0.1 * 1.02 and (hi[0] - lo[0]) > 0.05,
      "%.3f x %.3f" % (hi[0] - lo[0], hi[2] - lo[2]))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
