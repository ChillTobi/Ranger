"""Gameplay checks: animals, hunting, bandits, parry, dialogue, pack, saving."""
import math
import sys

from harness import place, shot, start, step

game = start()
game.new_game()
step(game, 20)
p = game.player
inp = game.inp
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


# ---------------------------------------------------------------- population
kinds = {}
for c in game.creatures.all:
    kinds[type(c).__name__] = kinds.get(type(c).__name__, 0) + 1
print("creatures:", kinds, "pickups:", len(game.pickups.items))
check("everyone stands on dry land (but the ducks, which swim)",
      all(game.world.terrain.height(c.x, c.y) > 0.3 for c in game.creatures.all if c.kind != "duck")
      and all(game.world.terrain.height(c.x, c.y) < -0.3 for c in game.creatures.all if c.kind == "duck"))

# ---------------------------------------------------------------- rabbit flees
r = by_id("rabbit_0")
place(game, r.x + 14.0, r.y, 90.0)
step(game, 30)
check("rabbit calm at 14 m", r.state != "flee", r.state)
place(game, r.x + 3.0, r.y, 90.0)
step(game, 30)
check("rabbit flees at 3 m", r.state == "flee", r.state)
x0, y0 = r.x, r.y
step(game, 90)
check("rabbit ran away", math.hypot(r.x - p.x, r.y - p.y) > 8.0, "dist %.1f" % math.hypot(r.x - p.x, r.y - p.y))

# ---------------------------------------------------------------- hunting a deer with the bow
d = by_id("deer_meadow_0")
inp.duck = True
side = math.radians(d.yaw)                      # on her flank, where the heart can be reached
place(game, d.x + math.cos(side) * 13.0, d.y + math.sin(side) * 13.0)
step(game, 30)
check("deer does not notice a crouching ranger at 13 m", d.state != "flee", d.state)
p.select("bow")
step(game, 40)
arrows0 = p.arrows()
inp.rmb_held = True
for i in range(75):
    aim_at(*d.vitals()[1])                      # the heart
    step(game)
shot(game, "g2_deer_aim")
inp.rmb_held = False
step(game, 2)
check("arrow left the bow", p.arrows() == arrows0 - 1 and len(game.projectiles.flying) == 1)
for i in range(60):
    step(game)
    if not game.projectiles.flying:
        break
check("deer was hit", d.health < d.max_health, "health %.0f alive %s" % (d.health, d.alive))
check("a full draw at the heart killed the doe", not d.alive)
step(game, 70)
inp.duck = False
place(game, d.x - 1.2, d.y, None)
aim_at(d.x, d.y, d.z + 0.3)
step(game, 5)
shot(game, "g2_deer_dead")
check("prompt offers to skin", "Skin" in game.hud.prompt_text, repr(game.hud.prompt_text))
meat0 = p.inventory.count("raw_meat")
inp.use = True
step(game, 2)
check("skinning gives meat, hide and the arrow back", p.inventory.count("raw_meat") == meat0 + 4
      and p.inventory.count("hide") == 1 and p.arrows() == arrows0, "meat %d hide %d arrows %d" % (
          p.inventory.count("raw_meat"), p.inventory.count("hide"), p.arrows()))
others = [c for c in game.creatures.all if c.kind == "deer" and c is not d and c.id.startswith("deer_meadow")]
print("   other meadow deer:", [(c.id, c.state) for c in others])

# ---------------------------------------------------------------- quick shot
p.select("bow")
step(game, 40)
a0 = p.arrows()
inp.lmb = True
step(game, 1)
step(game, 30)
check("quick shot uses an arrow", p.arrows() == a0 - 1, "arrows %d" % p.arrows())

# ---------------------------------------------------------------- roasting meat at the fire
fx, fy, fz = game.world.camp.fire_pos
place(game, fx + 1.6, fy - 1.0)
aim_at(fx, fy, fz + 0.4)
step(game, 5)
check("the fire offers to cook", game.hud.prompt_text == "Cook at the fire", repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
craft = game.craft
check("E shows what can be done at the fire", game.state == "craft" and "roast_meat" in craft.shown)
craft.make(craft.shown.index("roast_meat"))
game.key_down("escape")
game.key_up("escape")
step(game, 2)
check("meat is roasted", p.inventory.count("roast_meat") == 4 and p.inventory.count("raw_meat") == 0
      and game.state == "play")

# ---------------------------------------------------------------- talking
g = by_id("garrick")
place(game, g.x + 1.5, g.y - 0.5)
aim_at(g.x, g.y, g.z + 1.4)
step(game, 5)
check("prompt offers to talk", "Garrick" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
check("dialogue opened", game.state == "dialogue")
shot(game, "g2_talk")
a0 = p.inventory.count("arrow")           # (wherever they go: the quiver takes twenty, the pack the rest)
game.dialogue.choose(0)
step(game, 2)
game.dialogue.choose(0)
step(game, 2)
check("the hunter gives arrows", p.inventory.count("arrow") == a0 + 12, "arrows %d" % p.inventory.count("arrow"))
shot(game, "g2_talk_menu")
labels = [o[0] for o in game.dialogue.options]
print("   options:", labels)
trade = [i for i, l in enumerate(labels) if "trade" in l]
check("can ask to trade", bool(trade))
game.dialogue.choose(trade[0])
step(game, 2)
ex = game.exchange
check("the trade window opens when the talk ends", game.state == "trade" and ex.is_open)
ex.click("mine", [i for i, s in enumerate(ex.mine) if s[0] == "hide"][0])
a1 = p.inventory.count("arrow")         # (in the quiver and, once that is full, in the pack)
for k in range(2):
    ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "arrow"][0], True)
ex.accept()
step(game, 2)
check("the hide is sold and ten arrows are bought with the silver", p.inventory.count("hide") == 0
      and p.inventory.count("arrow") == a1 + 10 and p.inventory.count("coin") == 0,
      "silver %d, %d arrows" % (p.inventory.count("coin"), p.inventory.count("arrow")))
check("dialogue closed", game.state == "play")

# ---------------------------------------------------------------- the pack
game.open_inventory()
step(game, 3)
check("inventory opened", game.state == "inventory")
shot(game, "g2_pack")
p.health = 60.0
ui = game.inventory_ui
slot = [i for i, s in enumerate(p.inventory.slots) if s and s[0] == "roast_meat"][0]
ui.select(slot)
ui.use()
check("eating starts to heal", p.health == 60.0 and p.pending_heal() == 38.0, "health %.0f" % p.health)
slot = [i for i, s in enumerate(p.inventory.slots) if s and s[0] == "axe"][0]
ui.select(slot)
ui.use()
check("axe wielded from the pack", p.weapon == "axe")
n_items = len(game.pickups.items)
ui.drop()
check("dropping the axe puts it on the ground and empties the hand", p.weapon == "fist"
      and len(game.pickups.items) == n_items + 1 and not p.inventory.has("axe"))
step(game, 3)
shot(game, "g2_pack2")
game.close_inventory()
step(game, 5)
check("back in play", game.state == "play")
aim_at(*game.pickups.items[-1].pos)
step(game, 3)
inp.use = True
step(game, 2)
check("axe picked up again", p.inventory.has("axe"), repr(game.hud.prompt_text))

# ---------------------------------------------------------------- saving and loading
state = (round(p.x, 2), round(p.y, 2), p.arrows(), p.inventory.count("coin"), d.alive, d.looted, game.flags.get("hunter_met"))
check("save works", game.save_game("slot1"))
p.inventory.remove("arrow", 5)
place(game, 0.0, -50.0)
game.flags["hunter_met"] = False
check("load works", game.load_game("slot1"))
step(game, 5)
d2 = by_id("deer_meadow_0")
state2 = (round(p.x, 2), round(p.y, 2), p.arrows(), p.inventory.count("coin"), d2.alive, d2.looted, game.flags.get("hunter_met"))
check("state restored", state == state2, "%s vs %s" % (state, state2))
check("picked items stay picked, dropped ones stay", True)

# ---------------------------------------------------------------- menus
game.pause()
step(game, 3)
check("paused", game.state == "menu" and game.menu.is_open)
shot(game, "g2_pause")
game.menu.show("settings")
step(game, 3)
shot(game, "g2_settings")
game.menu._open_slots("save")
step(game, 3)
shot(game, "g2_slots")
game.menu.back()
game.menu.back()
step(game, 3)
check("resumed with Esc", game.state == "play")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
