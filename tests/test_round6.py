"""The sixth round of wishes: the high country behind the lookout (a canyon, the top of the pass, the
glacier, three orcs, the way down to a far meadow, goats), the old mine behind the tower, wild roses,
honey and rose tea, stamina that comes back only standing or at a walk, no blow without stamina, a
belt for knife, flint and pipe, the pipe, and the old man's evening smoke."""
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


def walk(way, seconds, reach=1.4):
    """Walk along a way; when something stands in it, step to the side and try again."""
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
            last = (p.x, p.y)
    inp.move_y = 0.0
    inp.move_x = 0.0
    step(game, 10)
    return leg


quiet()
stats.BEAR["notice"] = 0.0
world.sky.set_hour(12.0)

# ====================================================================== stamina
sx, sy = 64.0, -44.0
for i in range(200):
    a = i * 2.39996
    r = 1.5 * math.sqrt(i)
    x, y = 64.0 + math.cos(a) * r, -44.0 + math.sin(a) * r
    gx, gy = ter.gradient(x, y)
    if math.hypot(gx, gy) < 0.15 and not any(math.hypot(c.x - x, c.y - y) < c.r + 9.0 for c in phys.nearby(x, y, 10.0)):
        sx, sy = x, y
        break
place(game, sx, sy, 0.0, 0.0)


def regain(seconds, forward=0.0, sprint=False):
    p.stamina = 30.0
    p.exhausted = False
    p.stamina_delay = 0.0
    place(game, sx, sy, 0.0, 0.0)
    inp.move_y = forward
    inp.sprint = sprint
    step(game, 15)
    s0 = p.stamina
    step(game, int(seconds * 60))
    inp.move_y = 0.0
    inp.sprint = False
    return (p.stamina - s0) / seconds


stand = regain(1.5)
walk_rate = regain(1.5, 1.0)
check("standing, stamina comes back fast", abs(stand - stats.STAMINA["stand"]) < 1.5, "%.1f a second" % stand)
check("at a walk it comes back slowly", abs(walk_rate - stats.STAMINA["walk"]) < 1.0 and walk_rate < stand * 0.5, "%.1f a second" % walk_rate)
run = regain(1.5, 1.0, True)
check("running it does not come back at all (it is spent)", run < -5.0, "%.1f a second" % run)
p.stamina = 30.0
p.stamina_delay = 0.0
p.vz = cfg.JUMP_SPEED
p.on_ground = False
s0 = p.stamina
step(game, 20)
check("nor in the air", p.stamina <= s0 + 0.01, "%.2f" % (p.stamina - s0))
step(game, 60)
p.select("knife")
step(game, 40)
p.stamina = 30.0
p.stamina_delay = 0.0
inp.mmb_held = True
step(game, 30)
s0 = p.stamina
step(game, 60)
inp.mmb_held = False
check("nor with the guard up", p.wstate != "block" or p.stamina <= s0 + 0.01, "%s %.2f" % (p.wstate, p.stamina - s0))
step(game, 30)
bx, by, bz = game.bed.pos
p.stamina = 5.0
place(game, bx + 1.2, by + 0.6)
game.sleep(False, 12.5)
step(game, 220)
check("a sleep brings all of it back", p.stamina == 100.0)
# ---- no blow without stamina
place(game, sx, sy, 0.0, 0.0)
step(game, 30)
p.stamina = 0.0
p.exhausted = True
p.stamina_delay = 5.0
game.hud.clear_messages()
inp.lmb = True
step(game, 3)
inp.lmb = False
step(game, 10)
check("with no stamina left he cannot strike", p.wstate == "idle" and any("too tired" in m for m in messages()), p.wstate)
check("the screen says that he is exhausted", ("Exhausted", True) in p.effects())
p.select("bow")
step(game, 40)
inp.rmb_held = True
inp.rmb = True
step(game, 20)
inp.rmb_held = False
inp.rmb = False
check("nor draw the bow", p.wstate == "idle" and p.draw < 0.05, "%s %.2f" % (p.wstate, p.draw))
p.stamina = stats.STAMINA["recover"] + 1.0
p.stamina_delay = 0.0
step(game, 5)
check("until his breath is back", not p.exhausted)
p.select("knife")
step(game, 40)
inp.lmb = True
step(game, 3)
inp.lmb = False
check("then he strikes again", p.wstate == "slash", p.wstate)
step(game, 60)

# ====================================================================== the belt and the pipe
fresh()
from game.inventory import SLOTS
from game.invui import BELT0
check("knife, flint and steel, a pipe and the water bottle hang on the belt of a ranger who sets out",
      inv.belt == {"knife": True, "firestriker": True, "pipe": True, "bottle": True}
      and stats.BELT == ("knife", "firestriker", "pipe", "bottle"))
in_pack = {s[0] for s in inv.slots if s}
check("they take no place in the pack (nor do the arrows, which are in the quiver)", not (set(stats.BELT) & in_pack)
      and inv.free_slots() == SLOTS - (len(stats.START_PACK) - 5), "%d places free, in the pack: %s" % (inv.free_slots(), sorted(in_pack)))
check("but he has them", inv.has("knife") and inv.has("firestriker") and inv.has("pipe") and p.has_weapon("knife") and p.has_weapon("striker")
      and p.has_weapon("pipe"))
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
check("the pack screen shows the belt", [ui.entry(BELT0 + k)[0] for k in range(4)] == ["knife", "firestriker", "pipe", "bottle"])
ui.select(BELT0 + 2)
shot(game, "view_pack_belt")
check("from there the pipe can be taken in the hand", ui.b_use["text"] == "Take in hand")
ui.use()
game.close_inventory()
step(game, 50)
check("which it then is", p.weapon == "pipe")
game.open_trade("garrick")
step(game, 3)
mine = [i for i, _c in game.exchange.mine]
game.close_exchange()
check("what hangs on the belt is not offered to a trader", not (set(stats.BELT) & set(mine)), str(mine))
from game.inventory import Inventory
old = Inventory()
old.from_save([["knife", 1], ["axe", 1], ["firestriker", 1], ["arrow", 9], None])
check("in a game saved before there was a belt, the small things move on to it", old.belt["knife"] and old.belt["firestriker"]
      and old.belt["pipe"] and [s[0] for s in old.slots if s] == ["axe"] and old.quiver[0] == ["arrow", 9])
inv.add("knife", 1)
check("a second knife goes into the pack", inv.count("knife") == 2 and any(s and s[0] == "knife" for s in inv.slots))
inv.remove("knife", 1)
# ---- smoking
place(game, sx, sy, 0.0, 0.0)
p.select("pipe")
step(game, 50)
check("the pipe has a key of its own", ("pipe", "Pipe", "8") in cfg.ACTIONS and p.weapon == "pipe")
p.stamina = 50.0
p.stamina_delay = 9.0
game.hud.clear_messages()
inp.lmb = True
step(game, 3)
inp.lmb = False
step(game, int(stats.PIPE["puff"] * 60 * 0.6))
shot(game, "view_pipe")
check("a draw at it: the ranger smokes", p.smoke_t > 0.0 and game.flags.get("smoked") and any("light your pipe" in m for m in messages()),
      "smoke for %.0f s" % p.smoke_t)
check("it does not bring his breath back", abs(p.stamina - 50.0) < 0.01 and "stamina" not in stats.PIPE, "stamina %.1f" % p.stamina)
step(game, int(stats.PIPE["puff"] * 60 * 0.5))
for k in range(stats.PIPE["draws"] - 1):
    inp.lmb = True
    step(game, 3)
    inp.lmb = False
    step(game, int(stats.PIPE["puff"] * 60) + 10)
check("nor does a whole pipe: it is smoked for its own sake", "content" not in p.buffs
      and "Content" not in " ".join(t for t, _bad in p.effects()), str(p.effects()))
p.select("fist")
step(game, 30)

# ====================================================================== the old man's evening pipe
oswin = who("oswin")
cx, cy = cfg.CAMP_POS
world.sky.set_hour(11.0)
place(game, cx + 13.0, cy - 13.0)
step(game, 30)
day = (oswin.body.action, oswin.in_hand)
world.sky.set_hour(19.5)
seen = set()
for k in range(480):
    step(game)
    seen.add(oswin.body.action)
check("by day the old man carves; in the evening he smokes his pipe", day == ("carve", "knife") and seen == {"smoke"}
      and oswin.in_hand == "pipe", "%s, then %s with the %s" % (day, seen, oswin.in_hand))
place(game, oswin.x + 2.2, oswin.y + 1.4)
face(oswin.x, oswin.y, oswin.z + 0.9)
game.hud.show(False)
p.view.set_visible(False)
step(game, 3)
shot(game, "view_oswin_pipe")
game.hud.show(True)
p.view.set_visible(True)
world.sky.set_hour(12.0)

# ====================================================================== wild roses, honey, rose tea
fresh()
roses = [b for b in game.bushes if type(b).__name__ == "RoseBush" and b.xy[0] < 400.0]      # (the valley's)
berries = [b for b in game.bushes if type(b).__name__ == "BerryBush" and b.xy[0] < 400.0]
check("wild rose bushes grow in the valley, beside the berry bushes", len(roses) >= 8 and len(berries) >= 5
      and game.bushes[:len(berries)] == berries, "%d rose bushes, %d berry bushes" % (len(roses), len(berries)))
b = roses[0]
place(game, b.xy[0] - 1.5, b.xy[1] - 0.5)
face(b.pos[0], b.pos[1], b.pos[2])
step(game, 5)
shot(game, "view_rose_bush")
check("their fruit can be picked", game.hud.prompt_text == "Pick the rose hips", repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
lo, hi = stats.ROSES["handful"]
check("which gives a handful of rose hips, and takes a while to grow again", lo <= inv.count("rose_hip") <= hi and b.wait > 100.0
      and game.hud.prompt_text != "Pick the rose hips", "%d hips" % inv.count("rose_hip"))
nests = [q for q in game.pickups.items if q.item == "honey"]
oaks = [(x, y) for x, y, kind in world.vegetation.tree_positions if kind == "oak"]
check("wild bees have their nests in a few old oaks", len(nests) == stats.BEES["nests"]
      and all(min(math.hypot(q.pos[0] - x, q.pos[1] - y) for x, y in oaks) < 1.0 for q in nests)
      and all(q.prompt(game) == "Take honey from the wild bees" for q in nests), "%d nests" % len(nests))
q = nests[0]
p.health = 100.0
p.smoke_t = 0.0
game.hud.clear_messages()
q.interact(game)
check("reaching for their honey with bare hands gets him stung, and at first nothing else",
      abs(100.0 - p.health - stats.BEES["sting"]) < 0.01 and inv.count("honey") == 0 and any("bees" in m for m in messages()),
      "health %.0f" % p.health)
q.interact(game)
q.interact(game)
check("the second or third try gets the honey", inv.count("honey") >= 1, "%d honey, health %.0f" % (inv.count("honey"), p.health))
q = nests[1]
p.health = 100.0
p.smoke_t = 10.0
q.interact(game)
check("in the smoke of his pipe they are calm", p.health == 100.0 and any("calm" in m for m in messages()))
r = stats.RECIPES["rose_tea"]
check("wild rose tea: water, rose hips and honey", set(r["needs"]) == {"water", "rose_hip", "honey"} and r["where"] == "pot"
      and r["teacher"] == "mira")
check("Mira sells honey", any(i == "honey" for i, _c, _p in stats.TRADERS["mira"]["stock"]))
mira = who("mira")
game.learn("bandage", "antidote", "acorn_brew")
world.sky.set_hour(12.0)
mira.snap()
place(game, mira.x + 1.4, mira.y + 0.5)
face(mira.x, mira.y, mira.z + 1.3)
step(game, 5)
inp.use = True
step(game, 5)
if not game.flags.get("mira_tea_first"):
    labels = [o[0] for o in game.dialogue.options]
    if "Thank you." in labels:
        game.dialogue.choose(labels.index("Thank you."))
labels = [o[0] for o in game.dialogue.options]
check("she knows something for a tired man", "Is there something for a tired man?" in labels, str(labels))
game.dialogue.choose(labels.index("Is there something for a tired man?"))
check("she teaches the tea", "rose_tea" in game.recipes and "honey" in game.dialogue.text.getText())
game.dialogue.close()
step(game, 5)
inv.add("rose_tea", 1)
p.health = 50.0
p.healing = []
p.buffs = {}
p.use_item("rose_tea")
check("the tea heals ten points at once", abs(p.health - 60.0) < 0.01, "%.1f" % p.health)
check("ten more over ten seconds", len(p.healing) == 1 and abs(p.healing[0][0] - 10.0) < 0.01 and abs(p.healing[0][1] - 1.0) < 0.01)
check("and for two minutes stamina comes back faster", "stamina" in p.buffs and p.buffs["stamina"][0] > 1.2
      and abs(p.buffs["stamina"][1] - 120.0) < 0.01)

# ====================================================================== the high country
fresh()
world.sky.set_hour(12.0)
for c in game.creatures.all:
    if getattr(c, "band", "") == "orcs":
        c.sight = 0.0
lx, ly, lz = ter.lookout
a_, b_, c_ = ter.high_samples
tx, ty, tz = ter.high_top
check("the land goes on east of the old world's edge", ter.x1 == cfg.WORLD_SIZE * 0.5 + cfg.WORLD_EAST and ter.nx == ter.n + int(cfg.WORLD_EAST)
      and ter.height(300.0, -80.0) > 40.0)
place(game, lx, ly)
way = [(float(a_[0][k]), float(a_[1][k])) for k in range(2, len(a_[0]), 4)] + [(tx, ty)]
leg = walk(way, 90.0)
check("from the lookout the way goes on, higher, to the top of the pass", leg == len(way) and math.hypot(p.x - tx, p.y - ty) < 2.5
      and p.z > lz + 20.0, "leg %d of %d, at (%.0f, %.0f, %.0f)" % (leg, len(way), p.x, p.y, p.z))
k = 22
nx_, ny_ = -(a_[1][k + 1] - a_[1][k - 1]), a_[0][k + 1] - a_[0][k - 1]
nn = math.hypot(nx_, ny_)
walls = [ter.height(float(a_[0][k] + nx_ / nn * s), float(a_[1][k] + ny_ / nn * s)) - float(a_[2][k]) for s in (-7.0, 7.0)]
check("on the way it runs through a small canyon", min(walls) > 6.0, "its walls rise %.0f and %.0f m" % tuple(walls))
gxy = [math.hypot(*ter.gradient(tx + math.cos(math.radians(a)) * r, ty + math.sin(math.radians(a)) * r))
       for r in (0.0, 4.0, 8.0, cfg.HIGH_TOP_RADIUS - 1.0) for a in range(0, 360, 20)]
check("there the way flattens: the top is level ground", max(gxy) < 0.12 and game.flags.get("seen_top"), "steepest %.2f" % max(gxy))
grades = [abs(float(a_[2][k + 1] - a_[2][k])) / math.hypot(a_[0][k + 1] - a_[0][k], a_[1][k + 1] - a_[1][k]) for k in range(len(a_[0]) - 1)]
check("no part of the way up is too steep to walk", max(grades) < 0.6 and float(a_[2][-11]) > tz - 0.15,
      "steepest %.2f; %.2f m below the top ten metres before its middle (the level place is %d m wide)" % (
          max(grades), tz - float(a_[2][-11]), 2 * cfg.HIGH_TOP_RADIUS))
place(game, float(a_[0][24]), float(a_[1][24]))
face(float(a_[0][44]), float(a_[1][44]), float(a_[2][44]) + 1.5)
step(game, 5)
shot(game, "view_canyon")
# ---- the glacier
g = ter.glacier
ice = int((ter.ice_map > 0.5).sum())
sxr, syr, szr = ter.river["source"]
mid = ((g["head"][0] + g["snout"][0]) * 0.5, (g["head"][1] + g["snout"][1]) * 0.5)
check("a big glacier lies behind the top", ice > 2500 and ter.ice_at(*mid) > 0.9 and g["length"] > 70.0,
      "%d square metres of ice, %.0f m long" % (ice, g["length"]))
check("the river is born at its foot", math.hypot(sxr - g["snout"][0], syr - g["snout"][1]) < 8.0
      and szr < ter.height(g["snout"][0] + g["dir"][0] * -8.0, g["snout"][1] + g["dir"][1] * -8.0),
      "its spring %.1f m from the snout, at %.0f m" % (math.hypot(sxr - g["snout"][0], syr - g["snout"][1]), szr))
import numpy as np
iy, ix = np.nonzero(ter.ice_map > 0.5)
icx, icy = ter.xs[ix], ter.ys[iy]
off = [float(np.min(np.hypot(icx - b_[0][k], icy - b_[1][k]))) for k in range(len(b_[0]))]
beside = sum(1 for d in off if d < 25.0)
check("the path goes along it", min(off) < 12.0 and beside > 40 and min(off) > 1.0,
      "%.0f m from the ice at the nearest, within 25 m of it for %d m of its way" % (min(off), beside))
place(game, tx + 5.0, ty + 5.0)
face(mid[0], mid[1], ter.height(*mid))
step(game, 5)
shot(game, "view_glacier")


def run_up(x, y):
    place(game, x, y, 0.0, 0.0)
    p.vx = p.vy = 0.0
    inp.move_y = 1.0
    step(game, 12)
    inp.move_y = 0.0
    v = p.speed
    step(game, 30)
    return v


on_ice = run_up(mid[0], mid[1])
on_rock = run_up(tx, ty)
check("its ice is slippery: the feet find little hold", on_ice < on_rock * 0.6, "%.1f m/s on ice after a fifth of a second, %.1f on rock" % (on_ice, on_rock))
check("snow lies on the heights", int((ter.snow_map > 0.5).sum()) > 3000)
# ---- the orcs
orcs = [c for c in game.creatures.all if getattr(c, "band", "") == "orcs"]
ox, oy, oz = ter.orc_post
check("three orcs hold the trail beyond the glacier: two with spears, one with a bow", len(orcs) == 3
      and sorted(c.weapon for c in orcs) == ["bow", "spear", "spear"] and all(math.hypot(c.x - ox, c.y - oy) < 12.0 for c in orcs)
      and all(c.x > max(g["head"][0], g["snout"][0]) for c in orcs), str([(c.name, c.weapon) for c in orcs]))
spear = who("orc_0")
bandit = who("bandit_guard")
check("they are strong and in iron", spear.max_health > 2 * bandit.max_health and spear.damage > 1.5 * bandit.damage
      and stats.ORC["armor"] >= 0.3 and spear.helmet and spear.size > 1.05,
      "%d health, blow %d, armour %.0f %%" % (spear.max_health, spear.damage, stats.ORC["armor"] * 100))
h0 = spear.health
spear.take_damage(40.0, p, (p.x, p.y, p.z), "melee")
check("their armour takes its part of every blow", abs((h0 - spear.health) - 40.0 * (1.0 - stats.ORC["armor"])) < 0.01, "%.1f of 40" % (h0 - spear.health))
spear.health = spear.max_health
check("the bandits of the tower are counted without them", game.creatures.hostiles_left() == 4 and game.creatures.orcs_left() == 3,
      "%d bandits, %d orcs" % (game.creatures.hostiles_left(), game.creatures.orcs_left()))
way = [(float(b_[0][k]), float(b_[1][k])) for k in range(4, len(b_[0]) - 24, 5)]
place(game, tx, ty)
leg = walk(way, 90.0)
check("the ranger can walk the path along the glacier towards them", leg == len(way), "leg %d of %d, at (%.0f, %.0f)" % (leg, len(way), p.x, p.y))
check("he sees their smoke in time", game.flags.get("seen_orcs") and any("orcs" in m for m in messages()))
for c in orcs:
    c.sight = stats.ORC["sight"] if c.weapon == "spear" else stats.ORC["archer_sight"]
place(game, spear.x - 9.0, spear.y - 2.0)
p.health = 100.0
t0 = game.clock
hunted = False
while game.clock - t0 < 14.0 and p.health >= 100.0:
    step(game, 10)
    hunted = hunted or game.hunted()
d_hit = math.hypot(spear.x - p.x, spear.y - p.y)
check("they come for him, and a spear reaches far", hunted and p.health < 100.0, "health %.0f after %.1f s, the spear orc %.1f m off" % (
    p.health, game.clock - t0, d_hit))
face(spear.x, spear.y, spear.z + 1.4)
game.hud.show(False)
step(game, 2)
shot(game, "view_orcs")
game.hud.show(True)
for c in orcs:
    c.sight = 0.0
    c.state = "guard"
    c.aware = 0.0
p.health = 100.0
p.bleeding = []
step(game, 5)
for c in orcs:
    c.take_damage(9999.0, p, (p.x, p.y, p.z), "melee")
step(game, 60)
check("when they are dead the pass is free", game.creatures.orcs_left() == 0 and game.flags.get("orcs_dead"))
st = {e[0]["id"]: e[1] for e in game.quests.status()}
check("the quest book knows of them", st.get("orcs") == "done", str(st.get("orcs")))
# ---- down to the far meadow
fmx, fmy, fmz = ter.far_meadow
way = [(float(c_[0][k]), float(c_[1][k])) for k in range(4, len(c_[0]) - 22, 6)] + [(fmx, fmy)]
place(game, ox, oy)
leg = walk(way, 120.0)
steepest = float(max(abs(c_[2][k + 1] - c_[2][k]) for k in range(len(c_[2]) - 1)))
rises = float(max(c_[2][k + 1] - c_[2][k] for k in range(len(c_[2]) - 1)))
far_k = int(np.argmin(np.hypot(c_[0] - fmx, c_[1] - fmy)))
mean = (oz - float(c_[2][far_k])) / far_k
check("behind them the path goes down slowly to a meadow", leg == len(way) and fmz < oz - 10.0 and steepest < 0.45 and mean < 0.25
      and game.flags.get("seen_far"), "leg %d of %d, %.0f m lower over %d m, steepest %.2f" % (leg, len(way), oz - fmz, far_k, steepest))
check("and nowhere up again", rises < 0.06, "%.2f m at the most" % rises)
grass = [float(ter.mask_at(ter.mask_grass, fmx + math.cos(math.radians(a)) * r, fmy + math.sin(math.radians(a)) * r))
         for r in (7.0, 14.0, 21.0) for a in range(0, 360, 30)]
grass = sum(grass) / len(grass)
check("a green one", grass > 0.55 and world.vegetation.highland_trees + world.vegetation.beyond_trees > 100,
      "grass %.2f, %d trees in the high country" % (grass, world.vegetation.highland_trees))
face(fmx + 20.0, fmy + 4.0, fmz + 1.0)
step(game, 5)
shot(game, "view_far_meadow")
game.hud.clear_messages()
p.yaw = 270.0                                   # east
inp.move_y = 1.0
inp.sprint = True
p.stamina = 100.0
said = set()
for k in range(42):
    step(game, 10)
    said.update(messages())
inp.move_y = 0.0
inp.sprint = False
check("since the land beyond it came, the way goes on eastwards from there (see test_beyond)",
      p.x > cfg.HIGH_EAST[1] + 20.0 and not any("another day" in m for m in said), "x %.1f" % p.x)
from game import savegame
check("the new places have names", savegame.place_name(fmx, fmy) == "on the far meadow" and savegame.place_name(tx, ty) == "on the top of the pass"
      and savegame.place_name(*mid) == "at the glacier" and savegame.place_name(ox, oy) == "at the orcs' fire")
# ---- goats
goats = [c for c in game.creatures.all if c.kind == "goat"]
deer = who("deer_meadow_0")
check("wild goats live on the mountains", len(goats) >= 6 and all(math.hypot(c.x, c.y) > cfg.PLAY_RADIUS for c in goats)
      and all(c.name == "Mountain goat" for c in goats), "%d goats" % len(goats))
check("they see better than deer", goats[0].notice_radius() > 1.5 * deer.notice_radius(), "%.0f m against %.0f m" % (
    goats[0].notice_radius(), deer.notice_radius()))
goat = goats[1]
goat.state = "idle"
step(game, 40)                                  # (he comes to a stop: sight is measured against a man who stands)
d = deer.notice_radius() * 1.3
place(game, goat.x - d, goat.y)
goat.threat_dist = d
step(game, 30)
check("a goat bolts where a deer would still graze", goat.state == "flee", goat.state)
check("looting one brings meat, a hide and horn", dict(goat.loot) == {"raw_meat": 3, "goat_hide": 1, "horn": 2}, str(goat.loot))
goat.take_damage(999.0, p, (p.x, p.y, p.z), "arrow")
step(game, 80)
place(game, goat.x - 1.0, goat.y)
h0 = inv.count("horn")
goat.interact(game)
check("with the knife", inv.count("horn") == h0 + 2 and inv.count("goat_hide") == 1, "%d horn" % inv.count("horn"))
g2 = goats[2]
place(game, g2.x - 6.0, g2.y - 2.0)
g2.state = "idle"
g2.sense_timer = 9.0
face(g2.x, g2.y, g2.z + 0.6)
game.hud.show(False)
step(game, 2)
shot(game, "view_goat")
game.hud.show(True)
quiet()

# ====================================================================== the old mine
fresh()
world.sky.set_hour(13.0)
mine = ter.mine
ux, uy = mine["dir"]
floor = mine["floor"]


def at(al, sd=0.0):
    return ux * al - uy * sd, uy * al + ux * sd


twx, twy = cfg.TOWER_POS
gx, gy = mine["gate"]
lcx, lcy = cfg.LAKE_CENTER
behind = ((gx - twx) * (twx - lcx) + (gy - twy) * (twy - lcy)) / (math.hypot(gx - twx, gy - twy) * math.hypot(twx - lcx, twy - lcy))
check("behind the tower, seen from the lake, a tunnel goes into the cliff", behind > 0.6 and 40.0 < math.hypot(gx - twx, gy - twy) < 80.0
      and len(ter.caves) == 2 and mine["name"] == "mine", "%.0f m from the tower" % math.hypot(gx - twx, gy - twy))
track = ter.mine_track()
on_track = [ter.mask_at(ter.mask_path, x0 + (x1 - x0) * t, y0 + (y1 - y0) * t) for (x0, y0), (x1, y1) in zip(track[:-1], track[1:])
            for t in (0.2, 0.5, 0.8)]
check("an old track leads to it", min(on_track) > 0.3, "%.2f" % min(on_track))
length = mine["back_r"] - mine["gate_r"]
mid = at(mine["lip_r"] + 6.0)
span = ter.roof_span(*mid)
check("it is not big: a low, narrow tunnel", 20.0 < length < 35.0 and span is not None and 2.0 < span[0] - floor < 3.0
      and span[1] > floor + 5.0 and ter.height(*at(mine["lip_r"] + 6.0, 3.0)) > floor + 3.0,
      "%.0f m long, %.1f m high" % (length, span[0] - floor))
place(game, gx - ux * 7.0, gy - uy * 7.0)
face(mid[0], mid[1], floor + 1.3)
step(game, 6)
from PIL import Image


def brightness(name):
    im = Image.open(shot(game, name)).convert("L")
    w, h = im.size
    px = list(im.crop((w // 3, h // 3, 2 * w // 3, 2 * h // 3)).getdata())
    return sum(px) / len(px)


shot(game, "view_mine_mouth")
face(gx - ux * 60.0, gy - uy * 60.0, floor + 4.0)
step(game, 6)
outside = brightness("view_mine_outside")
place(game, *at(mine["lip_r"] + 9.0))
p.z = ter.height(p.x, p.y)
face(*at(mine["back_r"] - 3.0), floor + 0.8)
step(game, 6)
inside = brightness("view_mine_inside")
check("it is dark in there", inside < 0.4 * outside and inside < 30, "%d inside, %d in the daylight before its mouth" % (inside, outside))
way = [at(a) for a in (mine["gate_r"] + 1.0, mine["lip_r"] + 2.0, mine["lip_r"] + 7.0, mine["shore_r"] - 2.5)]
place(game, gx - ux * 5.0, gy - uy * 5.0)
leg = walk(way, 40.0)
check("the ranger can walk into it", leg == len(way) and abs(p.z - floor) < 0.3, "leg %d of %d" % (leg, len(way)))
check("the game marks the place", game.flags.get("seen_mine"))
end = at(mine["back_r"] - 3.0)
depth = ter.water_level(*end) - ter.height(*end)
check("the way ends because there is water", abs(ter.water_level(*end) - mine["water"]) < 0.01 and depth > 1.0
      and mine["back_r"] - mine["shore_r"] > 5.0 and ter.water_level(*at(mine["lip_r"] + 3.0)) == cfg.WATER_LEVEL,
      "%.1f m deep at its end, under water for %.0f m" % (depth, mine["back_r"] - mine["shore_r"]))
skx, sky, skz = lm.skeleton
check("what is left of a miner sits where the water begins", math.hypot(skx - p.x, sky - p.y) < 5.0
      and abs(skx * ux + sky * uy - mine["shore_r"]) < 3.0)
finds = {q.fixed_id: q for q in game.pickups.items if q.fixed_id in ("n0", "n1", "n2")}
check("beside him lies what he found: silver, and his purse", "n0" in finds and finds["n0"].item == "silver_ore" and finds["n0"].count == 3
      and finds["n1"].item == "coin" and math.hypot(finds["n0"].pos[0] - skx, finds["n0"].pos[1] - sky) < 2.5)
check("and under the water, at the very end, a lump of gold", finds["n2"].item == "gold_nugget" and finds["n2"].pos[2] < mine["water"] - 0.8)
finds["n0"].interact(game)
step(game, 40)
check("taking the silver closes the tale in the quest book", inv.count("silver_ore") == 3 and game.flags.get("mine_found")
      and {e[0]["id"]: e[1] for e in game.quests.status()}.get("mine") == "done")
way = [at(mine["shore_r"] + 2.0), at(mine["back_r"] - 3.0)]
walk(way, 20.0)
check("in the flooded end he swims", p.swimming or p.z < mine["water"] - 0.9, "swimming %s, feet at %.1f" % (p.swimming, p.z - mine["water"]))
check("saving", game.save_game("slot3"))
check("the save knows the place", savegame.place_name(p.x, p.y) == "at the old mine", savegame.place_name(p.x, p.y))
check("loading", game.load_game("slot3"))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
