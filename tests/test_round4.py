"""The fourth round of wishes, part one: what enemies' blows do to the ranger (critical hits, bleeding,
poison), fires of his own that burn down, sleep by the fire, the blanket that stays on the ground,
the pot and the recipes, meals and remedies, plants in patches, things that grow again."""
import math
import sys

import numpy as np

import harness
from harness import place, shot, start, step

from game import config as cfg
from game import stats
from game.pickups import plant_patches

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
inv = p.inventory
world = game.world
ter = world.terrain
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


def foes(**kw):
    """Put what enemies' blows do back to nothing, or to given values for one kind of enemy."""
    for kind, real in harness.FOES_AS_SET.items():
        for k, v in real.items():
            stats.FOES[kind][k] = (0.0,) + tuple(v[1:])
    kind = kw.pop("kind", None)
    for k, v in kw.items():
        stats.FOES[kind][k] = (v,) + tuple(harness.FOES_AS_SET[kind][k][1:])


def clear_spot(x0, y0):
    """A place near (x0, y0) with nothing to pick up and nothing in the way for a few metres around."""
    for k in range(300):
        a = k * 2.4
        r = 1.5 * math.sqrt(k)
        x, y = x0 + math.cos(a) * r, y0 + math.sin(a) * r
        if ter.height(x, y) < 0.8 or abs(ter.height(x + 1.5, y + 1.5) - ter.height(x, y)) > 0.4:
            continue
        if any(math.hypot(q.pos[0] - x, q.pos[1] - y) < 4.5 for q in game.pickups.items):
            continue
        if any(math.hypot(c.x - x, c.y - y) < c.r + 2.5 for c in world.physics.nearby(x, y, 3.0)):
            continue
        if any(math.hypot(b.xy[0] - x, b.xy[1] - y) < 4.5 for b in game.bushes):
            continue
        return x, y
    return x0, y0


def fresh(health=100.0):
    p.health = health
    p.healing = []
    p.bleeding = []
    p.poison = None
    p.buffs = {}
    p.stamina = 100.0
    game.hud.clear_messages()


quiet()
place(game, 62.0, -40.0)
step(game, 5)

# ====================================================================== what an enemy's blow can do
check("the stats file says what each enemy's blows do", set(stats.FOES) >= {"bandit", "brute", "cutthroat", "archer", "bear"}
      and harness.FOES_AS_SET["cutthroat"]["poison"][0] > 0.0 and harness.FOES_AS_SET["bandit"]["bleed"][0] > 0.0)
fresh()
p.take_hit(20.0, None, foe="bandit")
plain = 100.0 - p.health
foes(kind="bandit", crit=1.0)
fresh()
p.take_hit(20.0, None, foe="bandit")
crit = 100.0 - p.health
check("a critical hit of a bandit does more damage, and the game says so",
      abs(plain - 20.0) < 1e-6 and abs(crit - 20.0 * stats.FOES["bandit"]["crit"][1]) < 1e-6
      and any("critical" in m.lower() for m in messages()), "%.1f against %.1f" % (crit, plain))
foes(kind="bandit", bleed=1.0)
fresh()
p.take_hit(10.0, None, foe="bandit")
_c, per_s, secs = stats.FOES["bandit"]["bleed"]
check("an axe can open a wound that bleeds", len(p.bleeding) == 1 and any("bleeding" in m.lower() for m in messages())
      and ("Bleeding", True) in p.effects())
h0 = p.health
step(game, int(secs * 60) + 30)
check("the wound costs health for a while and then closes", abs(h0 - p.health - per_s * secs) < 0.3 and not p.bleeding
      and any("stopped" in m for m in messages()), "lost %.1f in %.0f s" % (h0 - p.health, secs))
fresh()
inv.add("armor", 1)
inv.wear_item("armor")
bled = 0
for k in range(60):
    p.bleeding = []
    p.health = 100.0
    p.take_hit(1.0, None, foe="bandit")
    bled += bool(p.bleeding)
inv.take_off("armor")
inv.remove("armor", 1)
check("a leather jerkin that is worn keeps about half of the wounds from bleeding", 18 <= bled <= 42, "%d of 60" % bled)
guard = who("bandit_guard")
fresh()
p.wstate = "block"
p.block_time = 0.0
p.yaw = math.degrees(math.atan2(-(guard.x - p.x), guard.y - p.y)) % 360.0
res = p.take_hit(10.0, guard, foe="bandit")
p.wstate = "idle"
check("a blow that is parried opens no wound", res == "parried" and not p.bleeding and p.health == 100.0, res)
foes(kind="cutthroat", poison=1.0)
fresh()
p.take_hit(10.0, None, foe="cutthroat")
_c, per_s, secs = stats.FOES["cutthroat"]["poison"]
check("the cut-throat's knife can poison", p.poison is not None and any("poisoned" in m.lower() for m in messages())
      and ("Poisoned", True) in p.effects())
h0 = p.health
step(game, 300)
check("poison eats at the health", abs(h0 - p.health - per_s * 5.0) < 0.2, "lost %.1f in 5 s" % (h0 - p.health))
p.stamina = 20.0
p.stamina_delay = 0.0
step(game, 60)
slow = p.stamina - 20.0
p.poison = None
p.stamina = 20.0
p.stamina_delay = 0.0
step(game, 60)
fast = p.stamina - 20.0
check("and stamina comes back only half as fast", abs(slow / fast - stats.POISON["stamina"]) < 0.03,
      "%.1f against %.1f a second" % (slow, fast))
fresh(8.0)
p.poisoned(4.0, 30.0)
step(game, 240)
check("poison alone does not kill: it stops at 5 health", abs(p.health - stats.POISON["floor"]) < 0.01 and p.alive,
      "%.1f" % p.health)
foes(kind="archer", bleed=1.0)
archer = who("bandit_archer")
fresh()
place(game, 62.0, -40.0)
game.projectiles.shoot((62.0, -34.0, p.z + 1.2), (0.0, -1.0, 0.0), 44.0, 14.0, archer)
step(game, 30)
check("an archer's arrow can leave a bleeding wound too", p.health < 100.0 and len(p.bleeding) == 1)
foes(kind="bandit", bleed=1.0)
fresh()
guard.x, guard.y = p.x + 1.4, p.y
guard.z = guard.draw_z = p.z
guard.home = (guard.x, guard.y)
guard.sight = 26.0
guard.state = "chase"
guard.aware = 1.0
guard.last_seen = p.feet()
step(game, 200)
guard.sight = 0.0
guard.state = "guard"
guard.aware = 0.0
check("in a real fight the bandit's axe draws blood", p.health < 100.0 and (p.bleeding or any("bleeding" in m.lower() for m in messages())),
      "health %.0f" % p.health)
foes()
guard.x, guard.y = 40.0, -80.0
guard.home = (40.0, -80.0)
step(game, 5)

# ---- the remedies
fresh(50.0)
p.wound(2.0, 60.0)
inv.add("bandage", 2)
check("a bandage stops the bleeding and heals 40", p.use_item("bandage") and not p.bleeding
      and p.pending_heal() == stats.ITEMS["bandage"]["heal"] == 40 and inv.count("bandage") == 1)
fresh(100.0)
check("a ranger who is whole and does not bleed keeps his bandage", not p.use_item("bandage") and inv.count("bandage") == 1)
inv.add("antidote", 1)
check("anti-poison is no use to a ranger who is not poisoned", not p.use_item("antidote") and inv.count("antidote") == 1
      and any("not poisoned" in m for m in messages()))
p.poisoned(1.0, 60.0)
check("it cures poison", p.use_item("antidote") and p.poison is None and inv.count("antidote") == 0)
inv.remove("bandage", 5)

# ====================================================================== plants that can be seen
game.new_game()
step(game, 5)
quiet()
patches = plant_patches(ter)
kinds = {}
for kind, pts in patches:
    kinds.setdefault(kind, []).append(pts)
grown = {k: sum(1 for q in game.pickups.items if q.item == k) for k in ("yarrow", "blowball", "thistle", "wild_garlic")}
check("yarrow, blowballs, thistles and wild garlic grow in patches of three to five",
      all(len(v) >= 8 for v in kinds.values()) and all(3 <= len(pts) <= 5 for _k, pts in patches)
      and all(n >= 30 for n in grown.values()), str(grown))
sx, sy = cfg.START_POS
near = {k: min(math.hypot(q[0] - sx, q[1] - sy) for pts in v for q in pts) for k, v in kinds.items()}
check("a patch of each grows within a short walk of where the ranger sets out", all(d < 16.0 for d in near.values()),
      str({k: round(v) for k, v in near.items()}))
gaps = world.vegetation.grass_gaps
centres = [(sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts)) for _k, pts in patches]
check("the grass leaves a gap around every patch, so the plants stand free",
      all(any(math.hypot(cx - gx, cy - gy) < 0.01 and gr >= 1.5 for gx, gy, gr in gaps) for cx, cy in centres))
y = [q for q in game.pickups.items if q.item == "yarrow"][0]
check("the plants are grown larger than life", y.node.getScale()[0] > 1.4, "%.2f" % y.node.getScale()[0])
check("things lying in the world from the start are drawn only near the eye (45 m)",
      y.holder is not None and y.holder.node().getNumSwitches() == 1 and y.holder.node().getIn(0) == 45.0)
kind, pts = patches[0]
cx, cy = centres[0]
place(game, cx + 2.4, cy - 2.0)
face(cx, cy, ter.height(cx, cy) + 0.3)
world.sky.set_hour(13.0)
step(game, 5)
shot(game, "view_plant_patch")
# white umbels against the green: there must be clearly bright, colourless pixels in the middle of the picture
from PIL import Image
im = Image.open(harness.OUT + "/view_plant_patch.png").convert("RGB")
w, h = im.size
white = sum(1 for r, g, b in im.crop((w // 4, h // 5, 3 * w // 4, 3 * h // 5)).getdata()
            if min(r, g, b) > 95 and max(r, g, b) - min(r, g, b) < 36)        # (they stand in the shade)
check("a patch of yarrow shows as white flower heads from three metres away", kind == "yarrow" and white > 150, "%d white pixels" % white)
fid = y.fixed_id
place(game, y.pos[0] + 0.7, y.pos[1])
face(*y.pos)
step(game, 3)
inp.use = True
step(game, 3)
check("picking one puts it in the pack", inv.count("yarrow") == 1 and fid in game.pickups.taken)
place(game, y.pos[0] + 60.0, y.pos[1] + 5.0)
game.clock += stats.REGROW["seconds"] - 20.0
step(game, 240)
back_early = any(q.fixed_id == fid for q in game.pickups.items)
game.clock += 30.0
step(game, 240)
check("it grows again after a while, when the ranger is away", not back_early and any(q.fixed_id == fid for q in game.pickups.items)
      and fid not in game.pickups.taken)

# ---- the berry bushes are dark leafy bushes now
b = game.bushes[0]
place(game, b.xy[0] + 2.3, b.xy[1] - 1.5)
face(b.pos[0], b.pos[1], b.pos[2] - 0.1)
world.sky.set_hour(13.0)
step(game, 5)
shot(game, "view_berry_bush_noon")
im = Image.open(harness.OUT + "/view_berry_bush_noon.png").convert("RGB")
w, h = im.size
px = list(im.crop((w // 2 - 70, h // 2 - 60, w // 2 + 70, h // 2 + 60)).getdata())
leaf = [q for q in px if not (q[0] > 110 and q[0] > 1.6 * q[1])]           # all but the red berries
mean = [sum(q[k] for q in leaf) / len(leaf) for k in range(3)]
check("a berry bush is a dark green, not a bright one", mean[1] < 95 and mean[1] > mean[0] and mean[1] > 12,
      "mean colour %d %d %d" % tuple(mean))
leaves = b.root.find("**/bush_leaves")
check("it is made of leaves like the bushes of the forest", not leaves.isEmpty() and leaves.getTexture() == game.gfx.tex.leaves)

# ====================================================================== a fire of the ranger's own
game.new_game()
step(game, 5)
quiet()
wood = [q for q in game.pickups.items if q.item == "wood"]
dens = ter.forest_density(np.array([q.pos[0] for q in wood[3:]]), np.array([q.pos[1] for q in wood[3:]]))
check("dry branches lie on the forest floor", len(wood) >= 40 and bool((dens > 0.3).all()), str(len(wood)))
w0 = wood[0]
place(game, w0.pos[0] + 0.8, w0.pos[1])
face(*w0.pos)
step(game, 3)
check("they can be picked up", "Firewood" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
n = inv.count("wood")
check("and are firewood in the pack", n >= 1)
place(game, 66.0, -44.0, 30.0, -30.0)
step(game, 3)
inv.remove("wood", 99)
inv.add("wood", 2)
check("two pieces are not enough for a fire", not p.use_item("wood") and not game.own_fires and inv.count("wood") == 2
      and any("takes 3" in m for m in messages()))
inv.add("wood", 6)
fires0 = len(world.fires)
ok = p.use_item("wood")
step(game, 3)
fire = game.own_fires[0] if game.own_fires else None
check("three pieces make a fire place in front of the ranger", ok and fire is not None and len(world.fires) == fires0 + 1
      and inv.count("wood") == 5 and 1.0 < math.hypot(fire.pos[0] - p.x, fire.pos[1] - p.y) < 2.0)
check("it is not burning yet, and has wood for six minutes", not fire.lit and fire.fuel == 3 * stats.FIRE["seconds_per_wood"]
      and not fire.kept)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 3)
check("cold wood offers nothing to a ranger without a flame", game.hud.prompt_text == "", repr(game.hud.prompt_text))
p.select("striker")
step(game, 50)
stats.STRIKER["chance"] = 1.0
inp.lmb = True
step(game, 40)
check("flint and steel light it", fire.lit and game.flags.get("lit_fire"))
p.select("fist")
step(game, 30)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 3)
check("a burning fire offers to cook", game.hud.prompt_text == "Cook at the fire", repr(game.hud.prompt_text))
f0 = fire.fuel
step(game, 600)
check("the wood burns down", abs(f0 - fire.fuel - 10.0) < 0.1, "%.1f s in ten seconds" % (f0 - fire.fuel))
inp.use = True
step(game, 3)
craft = game.craft
check("E at the fire shows what can be done there", game.state == "craft" and craft.is_open and craft.fire is fire)
shot(game, "view_fire_window")
f0 = fire.fuel
craft.add_wood()
check("more wood can be put on, and it burns that much longer", fire.fuel == f0 + stats.FIRE["seconds_per_wood"]
      and inv.count("wood") == 4)
clock0 = game.clock
step(game, 30)
check("the world waits while the ranger sits at the fire", game.clock == clock0 and fire.fuel == f0 + stats.FIRE["seconds_per_wood"])
game.key_down("escape")
game.key_up("escape")
step(game, 2)
check("Esc leaves the fire", game.state == "play" and not craft.is_open)
fire.fuel = 2.0
step(game, 180)
check("with no more wood the fire goes out", not fire.lit and fire.fuel == 0.0 and any("burnt down" in m for m in messages()))
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 3)
check("the cold fire place asks for new wood", "Lay wood" in game.hud.prompt_text, repr(game.hud.prompt_text))
p.select("striker")
step(game, 50)
inp.lmb = True
step(game, 40)
check("flint and steel light nothing where no wood lies", not fire.lit and any("no wood" in m for m in messages()))
p.select("fist")
step(game, 30)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 3)
inp.use = True
step(game, 3)
check("three pieces are laid ready", fire.fuel == 3 * stats.FIRE["seconds_per_wood"] and inv.count("wood") == 1 and not fire.lit)
inv.add("flare", 1) if not inv.has("flare") else None
p.flare_left = 100.0
p.light_flare()
step(game, 50)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 3)
check("a burning flare can light them", "flare" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("and does", fire.lit)
p.select("fist")
step(game, 30)
camp = world.fires[0]
check("the hunter's fire is kept burning: it never burns down", camp.kept and not camp.burn(5000.0) and camp.lit)
# ---- no room, and not more than three
lx, ly = cfg.LAKE_CENTER
wade = None
for r in range(5, 90):
    if -0.5 < ter.height(lx - r, ly) < -0.2:
        wade = (lx - r - 1.4, ly)
        break
inv.add("wood", 12)
place(game, wade[0] + 2.2, wade[1], 270.0)
step(game, 2)
n = len(game.own_fires)
check("a fire cannot be laid in the water", not p.use_item("wood") and len(game.own_fires) == n
      and any("no room" in m for m in messages()))
first = game.own_fires[0]
for k, (x, y) in enumerate(((60.0, -36.0), (56.0, -44.0), (70.0, -38.0))):
    place(game, x, y, 0.0)
    step(game, 2)
    p.use_item("wood")
    step(game, 2)
check("a fourth fire gives up the oldest", len(game.own_fires) == stats.FIRE["max_fires"] and first not in game.own_fires
      and first not in world.fires, str(len(game.own_fires)))
kept_fuel = [round(f.fuel) for f in game.own_fires]
game.own_fires[1].set_lit(True)
check("saving", game.save_game("slot4"))
game.new_game()
step(game, 3)
check("a new game has no fires of the ranger's own", not game.own_fires and len(world.fires) == fires0)
check("loading", game.load_game("slot4"))
step(game, 3)
check("the ranger's fires are there again in a loaded game, burning or not",
      [round(f.fuel) for f in game.own_fires] == kept_fuel and [f.lit for f in game.own_fires] == [False, True, False]
      and len(world.fires) == fires0 + 3, str([(round(f.fuel), f.lit) for f in game.own_fires]))
quiet()

# ====================================================================== sleep, the fire and the blanket
game.new_game()
step(game, 5)
quiet()
inv.add("blanket", 1)
inv.add("wood", 6)
sx, sy = clear_spot(64.0, -44.0)
place(game, sx, sy, 30.0, -30.0)
world.sky.set_hour(14.0)
step(game, 2)
ok = p.use_item("blanket")
asked = game.state == "dialogue"
game.dialogue.choose(len(game.dialogue.options) - 1)
step(game, 3)
check("by day he can lie down as well; if he says no, the blanket stays rolled", ok and asked and inv.count("blanket") == 1
      and game.state == "play" and not any(q.item == "blanket" and q.fixed_id is None for q in game.pickups.items))
world.sky.set_hour(23.0)
p.health = 20.0
ok = p.use_item("blanket")
game.dialogue.choose(0)
step(game, 220)
on_ground = [q for q in game.pickups.items if q.item == "blanket" and q.fixed_id is None]     # (not the one in the tower)
check("without a fire a night's sleep gives back only half", ok and game.state == "play" and abs(world.sky.hour - 6.5) < 0.2
      and abs(p.health - 20.0 - stats.SLEEP["no_fire"]) < 0.01 and stats.SLEEP["no_fire"] == 50.0, "health %.0f" % p.health)
check("the blanket was rolled out and lies on the ground", len(on_ground) == 1 and not inv.has("blanket")
      and math.hypot(on_ground[0].pos[0] - p.x, on_ground[0].pos[1] - p.y) < 0.5
      and any("blanket" in m for m in messages()))
p.pitch = -70.0
step(game, 4)
shot(game, "view_blanket")
check("it has to be rolled up again", game.hud.prompt_text == "Roll up the blanket", repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("which puts it back in the pack", inv.count("blanket") == 1
      and not any(q.item == "blanket" and q.fixed_id is None for q in game.pickups.items))
# ---- by a fire
p.pitch = -30.0
p.use_item("wood")
step(game, 2)
fire = game.own_fires[0]
game.light_fire(fire)
world.sky.set_hour(23.0)
p.health = 20.0
game.hud.clear_messages()
ok = p.use_item("blanket")
game.dialogue.choose(0)
step(game, 220)
check("next to a burning fire the night gives back everything", ok and p.health == 100.0 and stats.SLEEP["fire"] == 100.0
      and any("warm" in m for m in messages()), "health %.0f" % p.health)
check("and in the morning the fire is out, whatever wood it had", not fire.lit and fire.fuel == 0.0
      and any("burnt down" in m for m in messages()))
check("saving", game.save_game("slot4"))
check("loading", game.load_game("slot4"))
step(game, 3)
check("a blanket left lying is still there in a loaded game, to be rolled up",
      [q.verb for q in game.pickups.items if q.item == "blanket" and q.fixed_id is None] == ["Roll up the blanket"])
quiet()
# ---- the tent stands next to the hunter's fire
world.sky.set_hour(23.0)
p.health = 30.0
bx, by, bz = game.bed.pos
place(game, bx + 1.2, by + 0.6)
game.sleep() if not game.cannot_sleep() else None
step(game, 220)
check("the tent at the camp is next to a fire: a full night's rest", p.health == 100.0, "health %.0f" % p.health)

# ====================================================================== the pot, and what is known
game.new_game()
step(game, 5)
quiet()
garrick = who("garrick")
mira = who("mira")
wares = {i for i, _c, _p in stats.TRADERS["garrick"]["stock"]}
check("Garrick sells a pot and spoon, a rod, potatoes and oats; Mira linen",
      {"pot", "rod", "potato", "oat"} <= wares and "cloth" in {i for i, _c, _p in stats.TRADERS["mira"]["stock"]})
check("a ranger sets out knowing no recipe but roasting (and how hide glue is boiled)",
      game.craft.known() == ["roast_meat", "roast_fish", "roast_acorn", "hide_glue"],
      str(game.craft.known()))
game.flags["hunter_met"] = True
place(game, garrick.x + 1.5, garrick.y)
game.start_dialogue(garrick)
labels = [o[0] for o in game.dialogue.options]
teach = [i for i, l in enumerate(labels) if "cook" in l]
check("Garrick can be asked to teach cooking", len(teach) == 1, str(labels))
game.dialogue.choose(teach[0])
step(game, 2)
labels = [o[0] for o in game.dialogue.options]
check("he teaches the stew and the porridge, once", {"stew", "porridge"} <= game.recipes and not any("cook" in l for l in labels)
      and any("Learned" in m for m in messages()))
game.dialogue.choose(len(labels) - 1)
step(game, 2)
game.flags["mira_met"] = True
place(game, mira.x + 1.5, mira.y)
game.start_dialogue(mira)
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose([i for i, l in enumerate(labels) if "remedy" in l][0])
step(game, 2)
game.dialogue.choose(len(game.dialogue.options) - 1)
step(game, 2)
check("Mira teaches the bandage, the anti-poison and the oak brew", {"bandage", "antidote", "acorn_brew"} <= game.recipes and game.state == "play")
r = stats.RECIPES
game.flags["mira_caps"] = False
inv.add("mushroom", 4)
place(game, mira.x + 1.5, mira.y)
game.start_dialogue(mira)
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose([i for i, l in enumerate(labels) if "brown caps" in l][0])
step(game, 2)
game.dialogue.choose(len(game.dialogue.options) - 1)
step(game, 2)
check("for four brown caps she also shows how the healing draught is brewed", "potion" in game.recipes
      and inv.count("potion") == 1 and stats.RECIPES["potion"]["needs"] == dict(mushroom=4, water=1))
inv.remove("potion", 1)
check("the recipes are as they were asked for",
      r["stew"]["needs"] == dict(water=1, raw_meat=2, wild_garlic=1, potato=2)
      and r["porridge"]["needs"] == dict(berries=2, oat=1, water=1)
      and r["bandage"]["needs"] == dict(cloth=1, yarrow=1, blowball=1)
      and r["antidote"]["needs"] == dict(cloth=1, water=1, thistle=1, yarrow=1, blowball=1))
# ---- with knife and hands: the crafting window
for item, n in (("cloth", 2), ("yarrow", 2), ("blowball", 2), ("thistle", 1), ("raw_meat", 5), ("wild_garlic", 1),
                ("potato", 2), ("berries", 2), ("oat", 1), ("fish", 1)):
    inv.add(item, n)
place(game, 62.0, -40.0)
game.key_down("c")
game.key_up("c")
step(game, 3)
craft = game.craft
work = game.work
check("away from a fire the key for it opens the crafting window", game.state == "work" and work.is_open and not craft.is_open)
check("a bandage is made there: it needs no fire", "bandage" in work.shown and work.times("bandage") == 2,
      "%s, %d times" % (work.shown, work.times("bandage")))
check("a stew does", craft.can("stew")[0] is False and "fire" in craft.can("stew")[1] and "stew" not in work.shown,
      craft.can("stew")[1])
work.choose(work.shown.index("bandage"))
work.make_one()
check("making it uses up linen, yarrow and a blowball", inv.count("bandage") == 1 and inv.count("cloth") == 1
      and inv.count("yarrow") == 1 and inv.count("blowball") == 1)
game.key_down("c")
game.key_up("c")
step(game, 2)
check("the same key closes the window", game.state == "play" and not work.is_open)
# ---- at the fire
camp = world.fires[0]
fx, fy, fz = camp.pos
place(game, fx + 1.8, fy - 0.6)
face(fx, fy, fz + 0.4)
step(game, 3)
inp.use = True
step(game, 3)
check("at Garrick's fire", game.state == "craft" and craft.fire is camp)
check("without a pot the stew cannot be cooked", craft.can("stew") == (False, "needs a pot and spoon"), str(craft.can("stew")))
check("no pot hangs over the fire", not camp.pot_hangs() and (camp.pot_np is None or camp.pot_np.isHidden()))
craft.make(craft.shown.index("roast_fish"))
check("a fish can be roasted without one", inv.count("roast_fish") == 1 and inv.count("fish") == 0)
game.close_craft()
inv.add("pot", 1)
step(game, 2)
inp.use = True
step(game, 3)
check("with a pot in the pack, it is hung over the fire when the ranger sets about cooking", game.state == "craft"
      and camp.pot == "own" and not camp.pot_np.isHidden() and inv.count("pot") == 0)
step(game, 2)
shot(game, "view_cooking")
bottle0 = p.bottle
check("everything for the stew is there", craft.can("stew") == (True, ""), str(craft.can("stew")))
craft.make(craft.shown.index("stew"))
check("cooking it takes a drop of water, two pieces of meat, wild garlic and two potatoes",
      inv.count("stew") == 1 and p.bottle == bottle0 - 1 and inv.count("raw_meat") == 3 and inv.count("wild_garlic") == 0
      and inv.count("potato") == 0 and game.flags.get("cooked"))
craft.make(craft.shown.index("porridge"))
check("porridge takes two berries, oats and a drop of water", inv.count("porridge") == 1 and p.bottle == bottle0 - 2
      and inv.count("berries") == 0 and inv.count("oat") == 0)
craft.make(craft.shown.index("antidote"))
check("anti-poison is boiled from linen, water, a thistle, yarrow and a blowball", inv.count("antidote") == 1
      and p.bottle == bottle0 - 3 and inv.count("cloth") == 0 and inv.count("thistle") == 0 and inv.count("yarrow") == 0
      and inv.count("blowball") == 0)
check("with nothing left for it, the stew cannot be cooked again", craft.can("stew")[0] is False)
craft.make(craft.shown.index("roast_meat"))
check("all the meat is roasted at once", inv.count("roast_meat") == 3 and inv.count("raw_meat") == 0)
p.bottle = 0
inv.add("berries", 2)
inv.add("oat", 1)
check("an empty bottle cooks nothing", craft.can("porridge") == (False, "the bottle is empty"), str(craft.can("porridge")))
game.key_down("escape")
game.key_up("escape")
step(game, 2)
check("when he is done the pot stays over the fire", game.state == "play" and camp.pot == "own"
      and not camp.pot_np.isHidden() and inv.count("pot") == 0)
face(fx, fy, fz + 0.4)
step(game, 4)
check("the fire offers to take it down", (game.hud.prompt_text or "").startswith("Take the pot down"), repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("which puts it back in the pack", game.state == "play" and inv.count("pot") == 1 and camp.pot is None
      and camp.pot_np.isHidden())

# ---- what the meals do
prowler = who("bandit_prowler")
prowler.patrol = []
prowler.max_health = prowler.health = 900.0
prowler.sight = 0.0
prowler.state = "chase"
prowler.aware = 1.0
prowler.attack_cd = 9e9
prowler.post = True
prowler.x, prowler.y = 62.0, -38.0
prowler.z = prowler.draw_z = ter.height(62.0, -38.0)
prowler.home = (62.0, -38.0)
step(game, 3)


def slash():
    fx, fy = -math.sin(math.radians(prowler.yaw)), math.cos(math.radians(prowler.yaw))
    place(game, prowler.x + fx * 1.3, prowler.y + fy * 1.3)
    p.z = prowler.z
    p.yaw = math.degrees(math.atan2(-(prowler.x - p.x), prowler.y - p.y)) % 360.0
    p.pitch = -10.0
    p.stamina = 100.0
    p.edge = {"knife": 1.0, "axe": 1.0}             # (a keen blade for every blow)
    step(game, 2)
    h0 = prowler.health
    inp.lmb = True
    step(game, 70)
    return h0 - prowler.health


p.select("knife")
step(game, 40)
plain = slash()
fresh(40.0)
check("the stew is eaten", p.use_item("stew"))
d = stats.ITEMS["stew"]
check("it gives 40 health in 5 seconds", d["heal"] == 40 and d["time"] == 5 and p.pending_heal() == 40.0)
step(game, 5 * 60 + 5)
check("... which have come after five seconds", abs(p.health - 80.0) < 0.01, "%.1f" % p.health)
strong = slash()
check("and makes blows harder", plain > 5.0 and abs(strong / plain - d["buff"][1]) < 0.01 and d["buff"][0] == "attack",
      "%.1f against %.1f" % (strong, plain))
left = p.buffs["attack"][1]
check("for two minutes", d["buff"][2] == 120.0 and 110.0 < left < 120.0 and any(t.startswith("Strong") for t, _b in p.effects()),
      "%.0f s left" % left)
p.buffs["attack"][1] = 0.5
step(game, 40)
check("then the strength is gone", "attack" not in p.buffs and abs(slash() - plain) < 0.01)
p.stamina = 10.0
p.stamina_delay = 0.0
p.speed = 0.0
step(game, 60)
slow = p.stamina - 10.0
fresh(50.0)
check("the porridge is eaten", p.use_item("porridge"))
d = stats.ITEMS["porridge"]
check("it gives 30 health", d["heal"] == 30 and p.pending_heal() == 30.0)
p.stamina = 10.0
p.stamina_delay = 0.0
step(game, 60)
fast = p.stamina - 10.0
check("and stamina comes back faster for ten minutes", abs(fast / slow - d["buff"][1]) < 0.03 and d["buff"][2] == 600.0
      and any(t.startswith("Hearty") for t, _b in p.effects()), "%.1f against %.1f a second" % (fast, slow))
p.wound(1.0, 100.0)
p.poisoned(1.0, 100.0)
check("the pack has thirty places", len(inv.slots) == 30)
check("saving", game.save_game("slot4"))
fresh()
game.recipes = set()
check("loading", game.load_game("slot4"))
check("wounds, poison, the strength of a meal and what was learned are kept in a saved game",
      len(p.bleeding) == 1 and p.poison is not None and "stamina" in p.buffs
      and game.recipes == {"stew", "porridge", "bandage", "antidote", "acorn_brew", "potion"}, str(sorted(game.recipes)))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
