"""Less travelled paths: a full pack, settings changed while playing, animals coming back, bandits
losing the trail, the herb woman, stuck arrows in a save, a long fall, loading after death."""
import math
import sys

from harness import place, start, step

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
tower = game.world.tower
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def aim_at(x, y, z):
    ex, ey, ez = p.eye_pos()
    dx, dy, dz = x - ex, y - ey, z - ez
    p.yaw = math.degrees(math.atan2(-dx, dy)) % 360.0
    p.pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))


def by_id(cid):
    return game.creatures.by_id[cid]


def calm():
    for c in game.creatures.all:
        if c.hostile:
            c.sight = 0.0
            c.aware = 0.0


# ---------------------------------------------------------------- a full pack
calm()
inv = p.inventory
for i in range(len(inv.slots)):
    if inv.slots[i] is None:
        inv.slots[i] = ["amulet", 5]
check("the pack is full", inv.free_slots() == 0)
item = [q for q in game.pickups.items if q.item == "bread"][0]
place(game, item.pos[0] + 0.8, item.pos[1])
aim_at(*item.pos)
step(game, 3)
n = len(game.pickups.items)
inp.use = True
step(game, 2)
check("a full pack takes nothing new, but stacks still fill", len(game.pickups.items) == n - 1 or
      any("full" in ln[2] for ln in game.hud.lines), str([ln[2] for ln in game.hud.lines][:2]))
r = by_id("rabbit_3")
r.take_damage(99.0, p, p.feet(), "melee")
step(game, 60)
place(game, r.x + 0.9, r.y)
aim_at(r.x, r.y, r.z + 0.2)
step(game, 3)
n = len(game.pickups.items)
inp.use = True
step(game, 2)
check("loot that does not fit is put on the ground", r.looted and len(game.pickups.items) > n,
      "%d -> %d" % (n, len(game.pickups.items)))
for i in range(len(inv.slots)):
    if inv.slots[i] is not None and inv.slots[i][0] == "amulet":
        inv.slots[i] = None

# ---------------------------------------------------------------- the animal goes and another comes
r.dead_time = r.corpse_time - 1.0
step(game, 300)
check("a searched body sinks away", r.removed)
r.dead_time = r.corpse_time + r.respawn_time + 1.0
place(game, -100.0, 0.0) if math.hypot(r.home[0] + 100.0, r.home[1]) > 70.0 else place(game, 100.0, 0.0)
step(game, 10)
check("and a new rabbit appears when the ranger is far away", r.alive and not r.removed and r.health == r.max_health)

# ---------------------------------------------------------------- settings while playing
st = game.settings
for sh in (0, 1, 2, 3):
    st["shadows"] = sh
    game.gfx.apply_shadow_setting()
    step(game, 3)
check("shadow quality can be changed while playing", game.gfx.shadow.size == 4096)
for gr in (0, 1, 2):
    st["grass"] = gr
    game.world.vegetation.apply_grass_setting()
    step(game, 3)
check("grass can be changed while playing", not game.world.vegetation.grass_root.isHidden())
game.gfx.set_fov(fov=95.0)
step(game, 3)
game.gfx.set_fov(fov=75.0)
game.pause()
for key in ("invert_y", "show_fps", "shadows", "grass", "antialias", "vsync"):
    v0 = st[key]
    game.menu._toggle(key)
    step(game, 2)
    st[key] = v0
game.gfx.apply_shadow_setting()
game.world.vegetation.apply_grass_setting()
game.menu.show("settings")
step(game, 2)
game.menu.back()
game.menu.back()
check("the settings buttons work", game.state == "play")

# ---------------------------------------------------------------- the herb woman
m = by_id("mira")
place(game, m.x + 1.4, m.y)
aim_at(m.x, m.y, m.z + 1.4)
step(game, 5)
inp.use = True
step(game, 3)
check("Mira can be talked to", game.state == "dialogue" and game.dialogue.npc is m)
h0 = inv.count("herb")
game.dialogue.choose(0)
step(game, 2)
check("she gives herbs", inv.count("herb") == h0 + 2)
inv.add("mushroom", 4)
inv.add("coin", 12)
game.dialogue.choose(len(game.dialogue.options) - 1)
step(game, 2)
inp.use = True
step(game, 3)
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose([i for i, l in enumerate(labels) if "brown caps" in l][0])
step(game, 2)
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose([i for i, l in enumerate(labels) if "trade" in l][0])
step(game, 2)
ex = game.exchange
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "potion"][0])
ex.accept()
step(game, 2)
check("mushrooms and silver both buy a healing draught", inv.count("potion") == 2 and inv.count("mushroom") == 0
      and inv.count("coin") == 0, "potions %d" % inv.count("potion"))
inp.use = True
step(game, 3)
game.key_down("escape")
game.key_up("escape")
step(game, 2)
check("Esc ends the conversation", game.state == "play" and not m.talking)
p.health = 20.0
ok = p.use_item("potion")
step(game, 60 * 11)
check("a healing draught heals", ok and abs(p.health - 95.0) < 1e-6, "health %.0f" % p.health)
p.health = 100.0
p.stamina = 100.0
check("food is not wasted at full health", not p.use_item("bread") and inv.count("bread") >= 1)

# ---------------------------------------------------------------- arrows stay where they hit, also in a save
place(game, 64.0, -52.0, 180.0, -20.0)      # (back along the road from Rayna, shooting away from her)
p.select("bow")
step(game, 40)
for k in range(2):
    inp.rmb_held = True
    step(game, 60)
    inp.rmb_held = False
    step(game, 90)
stuck = [q for q in game.pickups.items if q.stuck]
check("missed arrows stick in the ground", len(stuck) == 2, str(len(stuck)))
game.pickups.drop("apple", 1, p.feet())
loose = len([q for q in game.pickups.items if q.fixed_id is None])
check("saving", game.save_game("slot2"))
check("loading", game.load_game("slot2"))
step(game, 5)
stuck2 = [q for q in game.pickups.items if q.stuck]
loose2 = len([q for q in game.pickups.items if q.fixed_id is None])
check("stuck arrows and dropped things are back after loading", len(stuck2) == 2 and loose2 == loose,
      "%d stuck, %d loose (was %d)" % (len(stuck2), loose2, loose))
q = stuck2[0]
place(game, q.pos[0] - 0.8, q.pos[1] - 0.2)
aim_at(*q.pos)
step(game, 3)
a0 = p.arrows()
inp.use = True
step(game, 2)
check("a stuck arrow can be pulled out", p.arrows() == a0 + 1, repr(game.hud.prompt_text))

# ---------------------------------------------------------------- a bandit loses the trail
calm()
g = by_id("bandit_guard")
g.sight = 26.0
g.aware = 1.0
g.spot(False)
step(game, 60)
check("an alarmed bandit gives chase", g.state == "chase", g.state)
place(game, 80.0, -80.0)
states = set()
wet = 0.0
for i in range(6000):
    step(game)
    states.add(g.state)
    wet = min(wet, game.world.terrain.height(g.x, g.y))
    if g.state == "guard":
        break
check("he does not walk through the lake", wet > -1.0, "deepest ground under him %.2f" % wet)
check("he searches, gives up and goes back to his post", {"search", "return", "guard"} <= states
      and math.hypot(g.x - g.home[0], g.y - g.home[1]) < 1.5, "%s, %.1f m from his post" % (
          sorted(states), math.hypot(g.x - g.home[0], g.y - g.home[1])))

# ---------------------------------------------------------------- the archer up close
calm()
a = by_id("bandit_archer")
a.sight = 38.0
place(game, a.x + 1.2, a.y + 0.6)
p.z = a.z
p.cam_z = p.z + p.eye
a.aware = 1.0
a.spot(False)
p.health = 100.0
kinds = set()
for i in range(400):
    step(game)
    aim_at(a.x, a.y, a.z + 1.3)
    kinds.add(a.body.action)
    if p.health < 100.0:
        break
check("the archer stabs when the ranger stands next to him", p.health < 100.0 and "stab" in kinds, str(kinds))

# ---------------------------------------------------------------- a long fall, death, loading from the death menu
calm()
p.health = 100.0
i_top = max(range(len(tower.col_top)), key=lambda i: tower.col_top[i])
from game import tower as tw
x, y, z = tower.point((i_top + 0.5) * tw.COL_DEG, tw.RO + 0.9, tower.col_top[i_top] + 0.2)
p.x, p.y, p.z = x, y, z
p.on_ground = False
p.vz = 0.0
p.fall_start = z
for i in range(200):
    step(game)
    if p.on_ground or not p.alive:
        break
check("a fall from the top of the tower hurts badly", p.health < 45.0, "health %.0f from %.1f m" % (
    p.health, tower.col_top[i_top]))
p.health = min(p.health, 1.0)
p.take_hit(5.0, None, "fall")
step(game, 200)
check("death opens its menu", game.state == "dead" and game.menu.current == "dead")
game.menu._load_newest()
step(game, 5)
check("the last save can be loaded from there", game.state == "play" and p.alive and p.health > 50.0)
game.key_down("f9")
game.key_up("f9")
step(game, 5)
check("F9 without trouble", game.state == "play")

# ---------------------------------------------------------------- the reward for a quiet tower
for c in game.creatures.all:
    if c.hostile and c.alive:
        c.take_damage(999.0, p, p.feet(), "melee")
check("no bandit is left", game.creatures.hostiles_left() == 0)
ga = by_id("garrick")
game.flags["hunter_met"] = True
place(game, ga.x + 1.4, ga.y)
aim_at(ga.x, ga.y, ga.z + 1.4)
step(game, 5)
inp.use = True
step(game, 3)
c0 = inv.count("coin")
game.dialogue.choose(0)
step(game, 2)
check("Garrick rewards a cleared tower, once", inv.count("coin") == c0 + 40 and game.flags.get("tower_reward"))
game.dialogue.close()

# ---------------------------------------------------------------- two fresh starts in a row
n_nodes = game.creature_root.getNumChildren()
game.new_game()
step(game, 5)
game.new_game()
step(game, 5)
check("starting over does not pile things up", game.creature_root.getNumChildren() == n_nodes
      and len([c for c in game.creatures.all if not c.id.startswith(("beyond_", "pack_"))]) == 65     # (Lilly)
      and len(game.creatures.all) == 80, "%d nodes (%d before), %d creatures" % (
          game.creature_root.getNumChildren(), n_nodes, len(game.creatures.all)))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
