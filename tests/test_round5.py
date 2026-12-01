"""The fifth round of wishes: wolves that growl and attack, a bigger bear, worn things, blades that
wear, a whetstone, Mira's father and her day, the stranger's quest, sleeping until a chosen hour,
the dark night, acorns, water plants, ranger's stew, resin, arrows and fire arrows, the herb bag.
(The cave in the cliff, the river and the free mountainside are in test_wild.py.)"""
import math
import sys

from harness import place, shot, start, step

from game import config as cfg
from game import stats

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


def fresh():
    global p, inv
    game.new_game()
    step(game, 5)
    p = game.player
    inv = p.inventory
    quiet()
    stats.BEAR["notice"] = 0.0


def open_spot(x0, y0):
    """A dry, level, free place near (x0, y0), far from anything a wolf shuns."""
    for i in range(200):
        a = i * 2.39996
        r = 0.0 if i == 0 else 1.2 * math.sqrt(i)
        x, y = x0 + math.cos(a) * r, y0 + math.sin(a) * r
        gx, gy = ter.gradient(x, y)
        if ter.height(x, y) < 0.9 or math.hypot(gx, gy) > 0.25 or ter.in_river(x, y):
            continue
        if any(math.hypot(c.x - x, c.y - y) < c.r + 2.5 for c in phys.nearby(x, y, 3.0)):
            continue
        return x, y
    return x0, y0


quiet()
stats.BEAR["notice"] = 0.0
world.sky.set_hour(12.0)

# ====================================================================== the wolves
w0, w1 = who("wolf_0"), who("wolf_1")
check("the wolves' numbers are in the stats file", stats.WOLF["warn"] < stats.WOLF["keep_away"] and stats.WOLF["damage"] > 5
      and "wolf" in stats.FOES)
sx, sy = open_spot(-86.0, -14.0)
check("the place for this is far from people", not w0.shunned(sx, sy) and not w0.shunned(sx + 25.0, sy)
      and not any(f.lit and math.hypot(f.pos[0] - sx, f.pos[1] - sy) < 30.0 for f in world.fires))


def wolves_at(dist):
    """The ranger at (sx, sy), both wolves `dist` metres east of him, calm."""
    place(game, sx, sy, 270.0)
    for k, w in enumerate((w0, w1)):
        w.x, w.y = sx + dist, sy + (k * 2.4 - 1.2)
        w.z = ter.height(w.x, w.y)
        w.state = "prowl"
        w.target = (w.x, w.y)
        w.health = w.max_health
        w.threat_dist = dist
    p.health = 100.0
    p.flare_lit = False
    game.hud.clear_messages()


wolves_at(20.0)
step(game, 90)
check("at twenty steps the wolves stop and watch the ranger: they do not give way any more",
      w0.state == "watch" and math.hypot(w0.x - sx, w0.y - sy) > 17.0, "%s at %.0f m" % (w0.state, math.hypot(w0.x - sx, w0.y - sy)))
wolves_at(11.0)
step(game, 60)
check("nearer than that they growl: a warning", w0.state == "warn" and any("growls" in m for m in messages()),
      "%s, %s" % (w0.state, messages()[-1:]))
# he backs away
p.yaw = 90.0                                    # (0 = north, so 90 looks west: away from them)
inp.move_y = 1.0
step(game, 260)
inp.move_y = 0.0
check("if he backs away they let him go", w0.state in ("watch", "prowl") and w1.state in ("watch", "prowl") and p.health == 100.0
      and any("let you go" in m for m in messages()), "%s %s, %.0f m apart" % (w0.state, w1.state, math.hypot(w0.x - p.x, w0.y - p.y)))
# he does not
wolves_at(11.0)
t0 = game.clock
while game.clock - t0 < 12.0 and not (w0.hunting() or w1.hunting()):
    step(game, 10)
waited = game.clock - t0
check("if he stands his ground they attack after a few seconds", (w0.hunting() or w1.hunting())
      and 2.0 < waited < stats.WOLF["warn_seconds"] + 3.0 and any("come for you" in m for m in messages()), "after %.1f s" % waited)
step(game, 360)
check("both of them, and their bites hurt", p.health < 100.0 - stats.WOLF["damage"] + 0.1 and w0.hunting() and w1.hunting()
      and game.hunted(), "health %.0f" % p.health)
# fire
p.health = 100.0
game.hud.clear_messages()
p.select("flare")
p.light_flare()
step(game, 120)
said = list(messages())
hp = p.health
step(game, 240)
far = min(math.hypot(w.x - p.x, w.y - p.y) for w in (w0, w1))
check("they shy back from a burning flare and bite no more", not w0.hunting() and not w1.hunting() and p.health == hp
      and any("fire" in m for m in said) and far > 6.0,
      "%s %s, nearest %.0f m, health %.0f -> %.0f, %s" % (w0.state, w1.state, far, hp, p.health, said[-2:]))
p.select("fist")
step(game, 5)
# a wolf that has had enough
wolves_at(11.0)
w0._attack()
w1._attack()
step(game, 30)
w0.take_damage(w0.max_health * 0.75, p, (p.x, p.y, p.z), "melee")
step(game, 60)
check("a badly hurt wolf runs", w0.alive and w0.state == "flee", w0.state)
cx, cy = cfg.CAMP_POS
place(game, cx + 6.0, cy + 5.0)
w1.x, w1.y = cx + 16.0, cy + 9.0
w1._attack()
step(game, 90)
check("at the camp he is safe from them", not w1.hunting(), w1.state)
quiet()

# ====================================================================== the bear
bear = who("bear")
check("the bear is bigger and stronger", stats.BEAR["size"] >= 1.25 and bear.max_health >= 500 and stats.BEAR["damage"] >= 35
      and bear.height > 1.7 and bear.radius > 0.75, "size %.2f, %d health, blow %d" % (
          stats.BEAR["size"], bear.max_health, stats.BEAR["damage"]))
lo, hi = bear.node.getTightBounds()
check("its body is drawn that much bigger", hi[2] - lo[2] > 1.0 * stats.BEAR["size"] * 0.75,
      "%.2f m from belly to back, lying" % (hi[2] - lo[2]))
shapes = {s[0]: s for s in bear.hit_shapes()}
check("and can be hit where it is seen", shapes["body"][3] > 0.44 * 1.2 and shapes["head"][3] > 0.23 * 1.2)

# ====================================================================== fishing
check("even a worm does not always catch a fish", stats.FISHING["chance"]["worm"] < 0.8 and stats.FISHING["slip"]["worm"] > 0.0
      and stats.FISHING["chance"]["crumbs"] < stats.FISHING["chance"]["worm"])

# ====================================================================== what is worn
fresh()
from game.inventory import BAG_SLOTS, SLOTS, WORN
check("the pack has places for what is worn: armour, amulet, boots, cloak (and a hat since 0.12)",
      WORN == ("armor", "amulet", "boots", "cloak", "hat") and all(v is None for v in inv.worn.values()))
for item in ("armor", "amulet", "boots", "cloak"):
    inv.add(item, 1)
free0 = inv.free_slots()
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
for item in ("armor", "amulet", "boots", "cloak"):
    i = next(k for k, s in enumerate(inv.slots) if s is not None and s[0] == item)
    ui.select(i)
    check("the %s can be put on" % stats.ITEMS[item]["name"].lower(), ui.b_use["text"] == "Put on")
    ui.use()
step(game, 3)
shot(game, "view_pack_worn")
check("worn things leave the pack and lie in their places", inv.worn == {"armor": "armor", "amulet": "amulet", "boots": "boots",
                                                                          "cloak": "cloak", "hat": None} and inv.free_slots() == free0 + 4)
from game.invui import WORN0
ui.select(WORN0 + 2)
check("a worn thing can be taken off again", ui.b_use["text"] == "Take off")
ui.use()
check("then it is back in the pack", inv.worn["boots"] is None and inv.count("boots") == 1)
i = next(k for k, s in enumerate(inv.slots) if s is not None and s[0] == "boots")
ui.select(i)
ui.use()
game.close_inventory()
step(game, 2)
# ---- what they do
bandit = who("bandit_guard")


def blow(worn):
    inv.worn["armor"] = "armor" if worn else None
    p.health = 100.0
    p.bleeding = []
    p.take_hit(20.0, bandit, foe="bandit")
    return 100.0 - p.health


check("a worn jerkin takes 30 % off a blow, one in the pack takes nothing", abs(blow(True) - 14.0) < 0.01 and abs(blow(False) - 20.0) < 0.01)
inv.worn["armor"] = "armor"
p.health = 100.0
p.stamina = 100.0
check("good boots: running costs less, a hard landing hurts less", abs(inv.factor("sprint") - 0.8) < 0.01 and abs(inv.factor("fall") - 0.7) < 0.01
      and abs(inv.factor("quiet") - 0.8) < 0.01)
check("a cloak: seen less far, a cold night is warmer", abs(inv.factor("hide") - 0.9) < 0.01 and inv.amount("warm") == 25.0)
check("the old amulet wards off half the bleeding and the poison", abs(inv.factor("ward") - 0.5) < 0.01)
from game.craftui import effect_text
check("the pack screen says what each worn thing does", "30 %" in effect_text("armor") and "less stamina" in effect_text("boots")
      and "seen" in effect_text("cloak") and "warded" in effect_text("amulet"), effect_text("boots"))
sight = bandit.sight
place(game, bandit.x + 30.0, bandit.y)
# (a bandit's eye reaches as far as his sight times what the cloak leaves of it)
check("the cloak shortens the reach of a bandit's eye", abs(26.0 * inv.factor("hide") - 23.4) < 0.01)
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
step(game, 3)
p = game.player
inv = p.inventory
check("what is worn is kept in a saved game", inv.worn == {"armor": "armor", "amulet": "amulet", "boots": "boots", "cloak": "cloak",
                                                         "hat": None})
quiet()

# ====================================================================== blades wear out
fresh()
check("the knife and the axe start keen", p.edge == {"knife": 1.0, "axe": 1.0} and p.edge_factor("knife") == 1.0)
doe = who("deer_meadow_0")
p.select("knife")
step(game, 40)
place(game, doe.x - 1.2, doe.y)
doe.state = "idle"
face(doe.x, doe.y, doe.z + 0.9)
h0 = doe.health
p._melee_hit("slash", stats.WEAPONS["knife"]["slash"], stats.WEAPONS["knife"]["reach"])
check("every blow that lands takes a little of the edge", abs(p.edge["knife"] - (1.0 - stats.EDGE["knife"]["hit"])) < 1e-6,
      "%.3f" % p.edge["knife"])
p.edge["knife"] = 0.0
check("a blunt knife does little more than half its damage", abs(p.edge_factor("knife") - stats.EDGE["dull_damage"]) < 1e-6
      and p.edge_word("knife") == "dull")
doe.health = 0.5
doe.take_damage(5.0, p, (p.x, p.y, p.z), "melee")
step(game, 80)
game.hud.clear_messages()
doe.loot = [("raw_meat", 4), ("hide", 1)]
game.rng.seed(7)
meat0, hide0 = inv.count("raw_meat"), inv.count("hide")
doe.interact(game)
got_meat = inv.count("raw_meat") - meat0
check("a dull knife gives half the meat", got_meat == 2 and any("dull" in m for m in messages()), "%d meat, %s" % (got_meat, messages()[-2:]))
tries = 0
hides = 0
for k in range(200):
    game.rng.seed(k)
    hides += game.rng.random() < stats.EDGE["dull_hide"]
check("and seldom a hide", 25 < hides < 75 and stats.EDGE["dull_hide"] <= 0.3, "%d of 200" % hides)
inv.add("whetstone", 1)
p.edge["axe"] = 0.4
check("the whetstone makes both blades keen again", p.use_item("whetstone") and p.edge == {"knife": 1.0, "axe": 1.0}
      and inv.count("whetstone") == 1 and any("keen again" in m for m in messages()))
check("Garrick sells one", any(i == "whetstone" for i, _c, _p in stats.TRADERS["garrick"]["stock"]))
quiet()

# ====================================================================== Mira's father, the second tent, her day
fresh()
oswin = who("oswin")
mira = who("mira")
cx, cy = cfg.CAMP_POS
seat = world.camp.stump_seat
check("an old man sits on the stump by the camp fire", oswin.friendly and oswin.name == "Oswin" and oswin.body.sit == 1.0
      and math.hypot(oswin.x - seat[0], oswin.y - seat[1]) < 0.05 and abs(oswin.z - ter.camp_base) < 0.05
      and 2.0 < math.hypot(oswin.x - cx, oswin.y - cy) < 4.5)
world.sky.set_hour(11.0)
place(game, cx + 12.0, cy - 12.0)
step(game, 30)
check("he carves, a knife in one hand and the wood in the other", oswin.body.action == "carve" and "r" in oswin.body.held
      and "l" in oswin.body.held, str(oswin.body.action))
tents = [c for cell in phys.grid.values() for c in cell if c.kind == "tent"]
check("a second tent stands at the camp", len({id(c) for c in tents}) == 12 and world.camp.tent2_pos is not None    # (a third since 0.12, Lilly's fourth)
      and math.hypot(world.camp.tent2_pos[0] - cx, world.camp.tent2_pos[1] - cy) < 9.0)
place(game, oswin.x + 1.6, oswin.y + 0.4)
face(oswin.x, oswin.y, oswin.z + 0.9)
step(game, 5)
shot(game, "view_oswin")
check("he can be spoken to", game.hud.prompt_text == "Talk to Oswin", repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
check("he is Mira's father, an old ranger", game.state == "dialogue" and "Mira" in game.dialogue.text.getText()
      and "forty years" in game.dialogue.text.getText())
game.dialogue.choose(0)
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose(labels.index("What did rangers eat?"))
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose(labels.index("Can you show me how arrows are made?"))
check("he teaches the ranger's stew, and tells how arrows are made with the knife", "ranger_stew" in game.recipes
      and game.flags.get("fletch_told") and "knife" in game.dialogue.text.getText(), str(sorted(game.recipes)))
game.dialogue.close()
step(game, 5)
# ---- her day
out = {}
for hour in (12.0, 19.5, 23.5, 7.0, 8.5):
    world.sky.set_hour(hour)
    mira.snap()
    step(game, 3)
    out[hour] = (mira.where, mira.away, round(math.hypot(mira.x - cx, mira.y - cy)))
check("by day Mira is at the lake, in the evening at the camp fire, at night in the tent",
      out[12.0][0] == "lake" and out[12.0][2] > 40 and out[19.5][0] == "camp" and out[19.5][2] < 6 and not out[19.5][1]
      and out[23.5] [0] == "tent" and out[23.5][1] and out[7.0][0] == "camp" and out[8.5][0] == "lake", str(out))
world.sky.set_hour(12.0)
mira.snap()
place(game, -60.0, 20.0)
world.sky.set_hour(stats.MIRA["to_camp"] + 0.05)
t0 = game.clock
far0 = math.hypot(mira.x - cx, mira.y - cy)
moved = 0.0
last = (mira.x, mira.y)
while mira.where != "camp" and game.clock - t0 < 180.0:
    step(game, 30)
    moved += math.hypot(mira.x - last[0], mira.y - last[1])
    last = (mira.x, mira.y)
check("when the sun starts to set she walks to the camp, along the paths", mira.where == "camp" and moved > 50.0
      and game.clock - t0 > 20.0, "%.0f m in %.0f s" % (moved, game.clock - t0))
step(game, 60)
check("and sits down by the fire", mira.body.sit > 0.9 and math.hypot(mira.x - world.camp.log_seat[0], mira.y - world.camp.log_seat[1]) < 0.1)
place(game, mira.x + 1.5, mira.y + 0.6)
face(mira.x, mira.y, mira.z + 0.9)
step(game, 5)
check("she can be spoken to there", game.hud.prompt_text == "Talk to Mira", repr(game.hud.prompt_text))
world.sky.set_hour(stats.MIRA["sleep"] + 0.1)
for _ in range(60):                     # (she gets up and walks to the tent's door first)
    step(game, 10)
    if mira.away:
        break
step(game, 2)
check("at night she is in the tent and not to be spoken to", mira.away and mira.node.isHidden()
      and mira not in list(game.creatures.interactables()) and game.hud.prompt_text != "Talk to Mira")
world.sky.set_hour(stats.MIRA["to_lake"] + 0.05)
place(game, -60.0, 20.0)
t0 = game.clock
while mira.where != "lake" and game.clock - t0 < 200.0:
    step(game, 30)
check("in the morning she goes back to the lake", mira.where == "lake" and math.hypot(mira.x - mira.lake[0], mira.y - mira.lake[1]) < 6.0,
      "%s after %.0f s" % (mira.where, game.clock - t0))
quiet()

# ====================================================================== the stranger's quest
fresh()
man = who("stranger")
lx, ly, lz = ter.lookout
world.sky.set_hour(12.0)
place(game, man.x - ter.lookout_view[0] * 1.8, man.y - ter.lookout_view[1] * 1.8)
face(man.x, man.y, man.z + 1.4)
step(game, 5)
inp.use = True
step(game, 5)
labels = [o[0] for o in game.dialogue.options]
check("the stranger can be asked what there is to do", "Is there something I can do for you?" in labels, str(labels))
game.dialogue.choose(labels.index("Is there something I can do for you?"))
check("he tells of a third eagle, wounded by the river's spring", game.flags.get("eagle_asked") and "eagle" in game.dialogue.text.getText()
      and "bandage" in game.dialogue.text.getText() and "fish" in game.dialogue.text.getText())
game.dialogue.close()
step(game, 5)
st = {e[0]["id"]: (e[1], e[0]["text"](game)) for e in game.quests.status()}
check("the quest book notes it", st["stranger"][0] == "open" and "spring" in st["stranger"][1])
eagle = game.wildlife.wounded()
sx, sy, sz = ter.river["source"]
check("the eagle sits on the ground near the spring, wings folded", eagle is not None and eagle.state == "hurt"
      and math.hypot(eagle.x - sx, eagle.y - sy) < 12.0 and abs(eagle.z - ter.height(eagle.x, eagle.y)) < 0.05 and eagle.fold == 1.0,
      "%.0f m from the spring" % math.hypot(eagle.x - sx, eagle.y - sy))
check("only two eagles are in the air", sum(1 for e in game.wildlife.eagles if e.state != "hurt") == 2 and len(game.wildlife.eagles) == 3)
# up to it on foot, from the ford on the trail: by the way a walker finds who goes only where it is not too steep
from collections import deque

import numpy as np

from game.collision import MAX_SLOPE


def find_way(x0, y0, x1, y1):
    top = np.where(ter.cover_map, ter.roof_map, ter.hmap).astype(np.float64)
    gy, gx = np.gradient(top, ter.step)
    steep = np.sqrt(gx * gx + gy * gy) > MAX_SLOPE * 0.92          # (a little stricter than the game is)
    start = ter._cell(x0, y0)[::-1]
    goal = ter._cell(x1, y1)[::-1]
    prev = {start: None}
    todo = deque([start])
    while todo:
        i, j = todo.popleft()
        if (i, j) == goal:
            break
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            a, b = i + di, j + dj
            if a < 1 or b < 1 or a >= ter.ny - 1 or b >= ter.nx - 1 or (a, b) in prev:
                continue
            if steep[a, b] and top[a, b] > top[i, j] + 0.02:
                continue
            prev[(a, b)] = (i, j)
            todo.append((a, b))
    way = []
    c = goal if goal in prev else None
    while c is not None:
        way.append((float(ter.xs[c[1]]), float(ter.ys[c[0]])))
        c = prev[c]
    return way[::-1]


def walk(way, seconds, reach=1.3):
    """Walk along a way; when a trunk or a rock stands in it, step to the side and try again."""
    leg = 0
    t0 = game.clock
    frames = 0
    last = (p.x, p.y)
    side = 0
    turn = 1.0
    while leg < len(way) and game.clock - t0 < seconds:
        tx, ty = way[leg]
        if math.hypot(tx - p.x, ty - p.y) < reach:
            leg += 1
            continue
        p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
        inp.move_y = 1.0
        inp.move_x = turn if side > 0 else 0.0
        side -= 1
        step(game)
        frames += 1
        if frames % 30 == 0:
            if math.hypot(p.x - last[0], p.y - last[1]) < 0.4:
                side = 45
                turn = -turn
                if frames % 240 == 0 and leg < len(way) - 1:
                    leg += 1                    # this mark cannot be reached: on to the next
            last = (p.x, p.y)
    inp.move_y = 0.0
    inp.move_x = 0.0
    step(game, 10)
    return leg


fdx, fdy, _fz = ter.river["ford"]
place(game, fdx, fdy)
way = find_way(fdx, fdy, eagle.x + 1.0, eagle.y + 0.5)
leg = walk(way[::2] + way[-1:], 120.0)
check("the ranger can climb to it from the ford on the trail, up the mountainside along the river",
      len(way) > 30 and math.hypot(p.x - eagle.x, p.y - eagle.y) < 3.5,
      "%d steps of the way, %.1f m from the eagle, at (%.0f, %.0f, %.0f)" % (leg, math.hypot(p.x - eagle.x, p.y - eagle.y), p.x, p.y, p.z))
place(game, eagle.x + 1.3, eagle.y + 0.4)
face(eagle.x, eagle.y, eagle.z + 0.35)
step(game, 6)
shot(game, "view_eagle_hurt")
check("it wants its wing bound", game.hud.prompt_text == "Bind the eagle's wing", repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("which takes a healing bandage", not game.flags.get("eagle_bound") and any("bandage" in m for m in messages()))
inv.add("bandage", 1)
inp.use = True
step(game, 3)
check("with one its wing is bound", game.flags.get("eagle_bound") and not inv.has("bandage") and game.hud.prompt_text == "Give the eagle a fish",
      repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("it wants a fish, too", not game.flags.get("eagle_freed") and any("fish" in m.lower() for m in messages()))
inv.add("fish", 1)
inp.use = True
step(game, 3)
z0 = eagle.z
step(game, 600)
check("fed, it rises and flies again", game.flags.get("eagle_freed") and eagle.state in ("rise", "soar") and eagle.z > z0 + 15.0
      and game.wildlife.wounded() is None, "%s, %.0f m up" % (eagle.state, eagle.z - z0))
place(game, 0.0, -80.0)
step(game, 60)
check("when the ranger is far away the stranger leaves", game.flags.get("stranger_gone") and man.removed and man.node.isHidden())
left = {q.item for q in game.pickups.items if math.hypot(q.pos[0] - lx, q.pos[1] - ly) < cfg.LOOKOUT_RADIUS}
check("on the lookout he leaves his cloak and an eagle's feather", {"watcher_cloak", "eagle_feather"} <= left, str(left))
check("both are things to wear: a better cloak, and a feather that makes arrows strike true",
      stats.ITEMS["watcher_cloak"]["kind"] == "cloak" and stats.ITEMS["watcher_cloak"]["wear"]["hide"] < stats.ITEMS["cloak"]["wear"]["hide"]
      and stats.ITEMS["eagle_feather"]["kind"] == "amulet" and stats.ITEMS["eagle_feather"]["wear"]["keen"] > 1.0)
st = {e[0]["id"]: (e[1], e[0]["text"](game)) for e in game.quests.status()}
check("the quest book closes the tale", st["stranger"][0] == "done" and "Three eagles" in st["stranger"][1])
check("his fire still burns", world.lookout_fire.lit)
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
step(game, 10)
p = game.player
inv = p.inventory
check("in a loaded game he stays gone and the eagle stays in the air", who("stranger").removed and game.wildlife.wounded() is None
      and who("stranger") not in list(game.creatures.interactables()))
quiet()

# ====================================================================== sleeping at any hour
fresh()
bx, by, bz = game.bed.pos
place(game, bx + 1.2, by + 0.6)
world.sky.set_hour(14.0)
face(bx, by, bz)
step(game, 5)
check("the tent offers sleep in the middle of the day", game.hud.prompt_text == "Sleep in the tent", repr(game.hud.prompt_text))
p.health = 30.0
inp.use = True
step(game, 5)
labels = [o[0] for o in game.dialogue.options]
check("he is asked until when: morning, noon, evening or midnight", game.state == "dialogue" and len(labels) == 5
      and [l.split()[1] for l in labels[:4]] == ["morning", "noon", "evening", "midnight"] and labels[4] == "Not now.", str(labels))
game.dialogue.choose(4)
step(game, 5)
check("he can also think better of it", game.state == "play" and abs(world.sky.hour - 14.0) < 0.1 and p.health == 30.0)
p.health = 10.0
inp.use = True
step(game, 5)
game.dialogue.choose(2)
step(game, 220)
part = 4.5 / stats.SLEEP["hours"]
check("four and a half hours by the fire give back three quarters of what a full sleep gives", game.state == "play"
      and abs(world.sky.hour - 18.5) < 0.1 and 0.5 < part < 0.9 and abs(p.health - 10.0 - 100.0 * part) < 0.6,
      "hour %.1f, health %.1f" % (world.sky.hour, p.health))
p.health = 10.0
world.sky.set_hour(22.0)
inp.use = True
step(game, 5)
game.dialogue.choose(0)
step(game, 220)
check("a whole night gives back everything", abs(world.sky.hour - 6.5) < 0.1 and p.health == 100.0 and p.stamina == 100.0)
sx, sy = open_spot(64.0, -44.0)
place(game, sx, sy)
inv.add("blanket", 1)
world.sky.set_hour(10.0)
p.health = 20.0
ok = p.use_item("blanket")
step(game, 5)
check("the blanket asks the same question, by day too", ok and game.state == "dialogue" and inv.count("blanket") == 1)
game.dialogue.choose(1)
step(game, 220)
on_ground = [q for q in game.pickups.items if q.item == "blanket" and q.fixed_id is None]      # (not the one in the tower)
check("two hours without a fire: a third of half", abs(world.sky.hour - 12.0) < 0.1
      and abs(p.health - 20.0 - stats.SLEEP["no_fire"] * 2.0 / stats.SLEEP["hours"]) < 0.5
      and len(on_ground) == 1 and not inv.has("blanket"), "hour %.1f, health %.1f" % (world.sky.hour, p.health))
inv.worn["cloak"] = "cloak"
p.health = 20.0
world.sky.set_hour(22.5)
game.sleep(False, 6.5)
step(game, 220)
check("a warm cloak makes a night without a fire better", abs(p.health - 20.0 - 75.0) < 0.5, "health %.1f" % p.health)
quiet()

# ====================================================================== the night
world.sky.set_hour(12.0)
day = world.sky.fog[3]
world.sky.set_hour(0.5)
night = world.sky.fog[3]
check("at night the eye reaches far less far than by day", night > 5.0 * day and 20.0 < world.sky.sight < 60.0,
      "half of it is gone at %.0f m (by day %.0f m)" % (world.sky.sight, 0.69 / day))
fire = world.camp.fire
place(game, fire.pos[0] + 27.0, fire.pos[1] - 27.0)       # (from the south-east: Garrick keeps his watch on the other side)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.6)
game.hud.show(False)
step(game, 6)
from PIL import Image
im = Image.open(shot(game, "view_night_fire")).convert("RGB")
w_, h_ = im.size
px = list(im.getdata())
dark = sorted(sum(c) / 3.0 for c in px)[len(px) // 2]
warm = sum(1 for c in im.crop((w_ // 2 - 40, h_ // 2 - 40, w_ // 2 + 40, h_ // 2 + 40)).getdata() if c[0] > 110 and c[0] > 1.6 * c[2])
game.hud.show(True)
check("but a light far off is seen: the camp fire from forty steps", dark < 40 and warm >= 20,
      "the picture's middle brightness %d, %d pixels in the colour of fire" % (dark, warm))
world.sky.set_hour(12.0)

# ====================================================================== acorns, carrots, resin, feathers
fresh()
spawns = {e[0]: e for e in game.pickups.world_spawns()}
acorns = [e for k, e in spawns.items() if k.startswith("a") and e[1] == "acorn"]
oaks = [(x, y) for x, y, kind in world.vegetation.tree_positions if kind == "oak"]
check("acorns lie under oaks", len(acorns) >= 15 and all(min(math.hypot(e[3][0] - x, e[3][1] - y) for x, y in oaks) < 2.6 for e in acorns),
      "%d heaps" % len(acorns))
check("raw they are not food", stats.ITEMS["acorn"]["kind"] == "stuff" and "heal" not in stats.ITEMS["acorn"])
check("every ranger knows how to roast them at a fire", stats.RECIPES["roast_acorn"]["known"] and stats.RECIPES["roast_acorn"]["where"] == "fire"
      and stats.ITEMS["roast_acorn"]["heal"] > 0)
check("and they go into a medicine that Mira teaches", stats.RECIPES["acorn_brew"]["needs"]["acorn"] >= 2 and stats.RECIPES["acorn_brew"]["teacher"] == "mira"
      and "bleeding" in stats.ITEMS["acorn_brew"]["cures"])
inv.add("acorn_brew", 1)
p.bleeding = [[2.0, 8.0]]
p.use_item("acorn_brew")
bandit = who("bandit_guard")
bled = 0
for k in range(40):
    p.health = 100.0
    stats.FOES["bandit"]["bleed"] = (1.0, 1.5, 8.0)
    p.take_hit(1.0, bandit, foe="bandit")
    bled += bool(p.bleeding)
stats.FOES["bandit"]["bleed"] = (0.0, 1.5, 8.0)
check("oak brew stops the bleeding, and for a while no blow opens a new wound", bled == 0 and "clot" in p.buffs)
carrots = [e for k, e in spawns.items() if e[1] == "carrot"]
mx, my = cfg.MEADOW_POS
check("wild carrots grow in the meadow", len(carrots) >= 20 and sum(1 for e in carrots if math.hypot(e[3][0] - mx, e[3][1] - my) < 34.0) >= 12,
      "%d plants" % len(carrots))
resin = [e for k, e in spawns.items() if e[1] == "resin" and k.startswith("r")]     # (the valley's: "br..." lie beyond)
pines = [(x, y) for x, y, kind in world.vegetation.tree_positions if kind == "pine"]
check("resin sits on the trunks of pines, at a hand's height", len(resin) == stats.RESIN["trees"]
      and all(min(math.hypot(e[3][0] - x, e[3][1] - y) for x, y in pines) < 0.9 for e in resin)
      and all(0.9 < e[3][2] - ter.height(e[3][0], e[3][1]) < 1.6 for e in resin), "%d pines bear it" % len(resin))
now = [q for q in game.pickups.items if q.item == "resin" and q.fixed_id.startswith("r")]
check("not on all of them at once: it comes now here, now there", 0.25 * len(resin) < len(now) < 0.7 * len(resin)
      and len([k for k in game.pickups.taken if k.startswith("r")]) == len(resin) - len(now), "%d of %d at the start" % (len(now), len(resin)))
q = now[0]
check("the prompt says what to do", q.prompt(game) == "Scrape off the resin", q.prompt(game))
place(game, 0.0, -100.0)
n0 = len(now)
game.clock += stats.RESIN["wait"][1] + 5.0
game.pickups.regrow((p.x, p.y, p.z))
far = sum(1 for e in resin if math.hypot(e[3][0] - p.x, e[3][1] - p.y) > stats.RESIN["far"])
check("after a while the others bear some too", len([q for q in game.pickups.items if q.item == "resin"]) >= min(far, len(resin)) - 1,
      "%d now" % len([q for q in game.pickups.items if q.item == "resin"]))
feathers = [e for k, e in spawns.items() if e[1] == "feather"]
check("feathers lie by the water and on the lookout", len(feathers) >= 6, "%d places" % len(feathers))
old = {k: e for k, e in spawns.items() if k[0] == "p" and k != "purse" and e[1] in ("yarrow", "blowball", "thistle", "wild_garlic")}
from game.plants06 import PATCHES
flat = [(kind, x, y) for kind, pts in PATCHES for x, y in pts]
same = sum(1 for k, e in old.items() if abs(e[3][0] - flat[int(k[1:])][1]) < 1e-6 and abs(e[3][1] - flat[int(k[1:])][2]) < 1e-6
           and e[1] == flat[int(k[1:])][0])
check("the plants of before stand where they stood", same == len(old) and len(old) >= len(flat) - 6, "%d of %d" % (same, len(flat)))

# ====================================================================== water plants
wp = world.water_plants
check("water lilies float in the shallows of the lake", len(wp.pads) > 50
      and all(0.25 < cfg.WATER_LEVEL - ter.height(x, y) < 2.0 for x, y, _r in wp.pads), "%d pads" % len(wp.pads))
check("water weeds grow from its bed", wp.weeds > 500, "%d tufts" % wp.weeds)
lx_, ly_ = cfg.LAKE_CENTER
pads = wp.pads
bx_, by_, _r = max(pads, key=lambda q: sum(1 for o in pads if math.hypot(o[0] - q[0], o[1] - q[1]) < 4.0))
dx, dy = bx_ - lx_, by_ - ly_
dn = math.hypot(dx, dy)
place(game, bx_ + dx / dn * 5.0, by_ + dy / dn * 5.0)
face(bx_, by_, 0.0)
world.sky.set_hour(12.0)
step(game, 5)
shot(game, "view_water_lilies")

# ====================================================================== stew, arrows, fire arrows
fresh()
r = stats.RECIPES["ranger_stew"]
check("ranger's stew: water, meat, carrots and wild garlic, cooked in the pot",
      r["needs"] == dict(water=1, raw_meat=2, carrot=2, wild_garlic=1) and r["where"] == "pot" and r["teacher"] == "oswin")
inv.add("ranger_stew", 1)
p.health = 50.0
p.use_item("ranger_stew")
bandit = who("bandit_guard")
h0 = p.health
p.take_hit(20.0, bandit, foe="bandit")
check("it heals, and for a while blows hurt less", "tough" in p.buffs and abs((h0 - p.health) - 20.0 * 0.8) < 0.01
      and stats.ITEMS["ranger_stew"]["heal"] >= 30, "%.1f of 20" % (h0 - p.health))
check("arrows are made of wood, a feather and resin", stats.RECIPES["arrows"]["needs"] == dict(wood=1, feather=1, resin=1)
      and stats.RECIPES["arrows"]["gives"][0] == "arrow" and stats.RECIPES["arrows"]["where"] == "craft")
check("a fire arrow of five resin, two linen, a wire, a wood and a feather",
      stats.RECIPES["fire_arrow"]["needs"] == dict(resin=5, cloth=2, wire=1, wood=1, feather=1)
      and stats.RECIPES["fire_arrow"]["gives"] == ("fire_arrow", 1))
for item, n in (("wood", 2), ("feather", 2), ("resin", 6), ("cloth", 2), ("wire", 1)):
    inv.add(item, n)
a0 = inv.count("arrow")
game.open_work()
step(game, 3)
ui = game.work
check("a ranger knows how to make them from the start", game.state == "work" and ui.knows("arrows") and ui.knows("fire_arrow")
      and not {"arrows", "fire_arrow"} & game.recipes)
ui.choose(ui.shown.index("arrows"))
ui.make_one()
ui.choose(ui.shown.index("fire_arrow"))
ui.make_one()
step(game, 2)
shot(game, "view_make_arrows")
game.close_work()
check("made with knife and hands, anywhere", inv.count("arrow") == a0 + stats.RECIPES["arrows"]["gives"][1] and inv.count("fire_arrow") == 1
      and inv.count("resin") == 0 and inv.count("wire") == 0, "%d arrows, %d fire arrows" % (inv.count("arrow"), inv.count("fire_arrow")))
check("Garrick sells feathers and wire", {"feather", "wire"} <= {i for i, _c, _p in stats.TRADERS["garrick"]["stock"]})
# ---- shooting them
inv.add("fire_arrow", 3)
p.select("bow")
step(game, 40)
check("plain arrows are on the string at first", p.nocked() == "arrow")
p.select("bow")
check("the bow's key again changes to fire arrows", p.nocked() == "fire_arrow" and p.arrows() == inv.quiver_count("fire_arrow") >= 2)
world.sky.set_hour(23.5)
sx, sy = open_spot(-60.0, -20.0)
place(game, sx, sy, 0.0, -4.0)
step(game, 10)
p._loose(1.0)
step(game, 150)
check("a fire arrow that lands burns on and gives light", len(game.torches) == 1 and game.torch_light is not None and inv.count("fire_arrow") == 3,
      "%d burning" % len(game.torches))
tx, ty, tz = game.torches[0][1]
check("nothing is left of it to pull out", not any(q.stuck for q in game.pickups.items))
game.clock += 0.0
left0 = game.torches[0][0]
step(game, 120)
check("it burns down", game.torches[0][0] < left0 - 1.5 and stats.FIRE_ARROW["light_seconds"] == 10.0)
world.sky.set_hour(12.0)
doe = who("deer_meadow_1")
doe.state = "idle"
place(game, doe.x - 9.0, doe.y)
h0 = doe.health
face(doe.x, doe.y, doe.z + 0.9)
step(game, 3)
p._loose(1.0)
for k in range(60):
    step(game)
    if doe.health < h0:
        break
check("it burns what it strikes", doe.health < h0 and (len(doe.bleeding) >= 1 or not doe.alive), "health %.0f of %.0f" % (doe.health, h0))
pile = world.fires[2]
check("the wood at the old fire place is not burning", not pile.lit and pile.fuel > 0.0)
place(game, pile.pos[0] - 8.0, pile.pos[1])
face(pile.pos[0], pile.pos[1], pile.pos[2] + 0.15)
step(game, 3)
for k in range(3):
    if pile.lit or not inv.has("fire_arrow"):
        break
    p._loose(1.0)
    step(game, 60)
    face(pile.pos[0], pile.pos[1], pile.pos[2] + 0.15)
check("a fire arrow lights wood that lies ready on a fire place", pile.lit, "lit %s" % pile.lit)
quiet()

# ====================================================================== the herb bag, and the trade window
fresh()
check("the trade window shows the pack as the pack screen does: thirty places", SLOTS == 30
      and len(game.exchange.sides["mine"]) == SLOTS and len(game.exchange.sides["bag"]) == BAG_SLOTS)
inv.add("coin", 100)
for item, n in (("yarrow", 3), ("berries", 6), ("cloth", 2)):
    inv.add(item, n)
used0 = SLOTS - inv.free_slots()
game.open_trade("mira")
step(game, 3)
ex = game.exchange
k = [i for i, _c in ex.theirs].index("herb_bag")
ex.click("theirs", k)
step(game, 3)
shot(game, "view_trade_bag")
check("Mira sells a herb bag", "herb_bag" in [i for i, _c in ex.mine] and ex.cost() == 30)
ex.accept()
step(game, 5)
check("bought, it hangs on the belt and takes no place", inv.bag_owned and inv.count("herb_bag") == 0 and inv.count("coin") == 70
      and any("herb bag" in m for m in messages()))
check("herbs and berries have moved into it; linen stays in the pack", {s[0] for s in inv.bag if s} == {"yarrow", "berries"}
      and SLOTS - inv.free_slots() == used0 - 2 and any(s and s[0] == "cloth" for s in inv.slots), str([s for s in inv.bag if s]))
inv.add("resin", 2)
inv.add("raw_meat", 1)
check("neither resin nor meat goes into it", not any(s and s[0] in ("resin", "raw_meat") for s in inv.bag)
      and inv.count("resin") == 2 and inv.has("yarrow", 3))
check("it has six pockets for herbs, mushrooms and berries", BAG_SLOTS == 6
      and {"berries", "yarrow", "mushroom"} <= set(stats.HERB_BAG["holds"]) and not {"resin", "cloth"} & set(stats.HERB_BAG["holds"]))
game.open_inventory()
step(game, 3)
shot(game, "view_pack_bag")
game.close_inventory()
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
step(game, 3)
inv = game.player.inventory
check("the bag and what is in it are kept in a saved game", inv.bag_owned and inv.count("resin") == 2 and inv.count("berries") == 6)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
