"""The eighth round of wishes: fire arrows that are lit on the drawn bow, burn ten seconds and spoil hide
and meat; the flare lit with the right button; Mira's hours; Oswin's knife on the wood; the quiver and
its key, with small pictures of the things at the bottom of the screen; three names off the map; the
belt pouch; walking and running without sliding feet; Garrick's evening at the pot and on the log; the
flute at Mira's lips; the pipe in the ranger's fingers; honey at the second or third try; honey
without its leaf; flare holders; a flare that can be made; blood."""
import math
import sys

import numpy as np
from harness import place, shot, start, step
from panda3d.core import LineStream, LMatrix4f, LPoint3f, LVector3f, Notify

from game import config as cfg
from game import humanoid as hm
from game import invui, items, stats
from game import viewmodel as vm
from game.inventory import Inventory
from game.mathutil import four_legs, stride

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
MOUTH = (0.0, 0.114, 0.068)             # the lips, from the head joint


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


def face(x, y, z):
    ex, ey, ez = p.eye_pos()
    p.yaw = math.degrees(math.atan2(-(x - ex), y - ey)) % 360.0
    p.pitch = math.degrees(math.atan2(z - ez, math.hypot(x - ex, y - ey)))


def fresh(hour=12.0):
    global p, inv
    game.new_game()
    step(game, 5)
    p = game.player
    inv = p.inventory
    quiet()
    stats.BEAR["notice"] = 0.0
    world.sky.set_hour(hour)


def snap_people():
    for c in game.creatures.all:
        if hasattr(c, "snap"):
            c.snap()


def P(m, v):
    q = m.xformPoint(LPoint3f(*v))
    return np.array([q[0], q[1], q[2]])


def V(m, v):
    q = m.xformVec(LVector3f(*v))
    q = np.array([q[0], q[1], q[2]])
    return q / np.linalg.norm(q)


def held(body, side):
    node, grip = body.held[side]
    return grip * body.world[hm.HAND_R if side == "r" else hm.HAND_L]


def stains():
    return int((game.effects.stains.life > 0.0).sum())


def shoot_at(c, dist=8.0, aim=0.9, power=1.0):
    """Stand near a creature, where nothing is in the way, and loose an arrow at it. True if it was struck."""
    for k in range(12):
        a = k * math.tau / 12.0
        x, y = c.x + math.cos(a) * dist, c.y + math.sin(a) * dist
        z = ter.height(x, y)
        if abs(z - c.z) > 1.5 or ter.in_river(x, y) or z < cfg.WATER_LEVEL + 0.2:
            continue
        if phys.segment_hit((x, y, z + 1.5), (c.x, c.y, c.z + aim)) is None:
            break
    c.state = "idle"
    place(game, x, y)
    face(c.x, c.y, c.z + aim)
    step(game, 3)
    face(c.x, c.y, c.z + aim)
    h0 = c.health
    p._loose(power)
    for _ in range(60):
        step(game)
        if c.health < h0:
            return True
    return False


quiet()
stats.BEAR["notice"] = 0.0
world.sky.set_hour(12.0)

# ====================================================================== the quiver
q = inv.quiver
check("a ranger sets out with his arrows in the quiver, none in the pack", q[0] == ["arrow", 14] and q[1] is None
      and not any(s and s[0] == "arrow" for s in inv.slots) and inv.count("arrow") == 14, str(q))
check("the quiver has three places and holds twenty arrows", stats.QUIVER["places"] == 3 and stats.QUIVER["holds"] == 20
      and len(q) == 3)
left = inv.add("arrow", 20)
in_pack = sum(s[1] for s in inv.slots if s and s[0] == "arrow")
check("more arrows fill it up; what does not fit goes into the pack", left == 0 and inv.quiver[0] == ["arrow", 20]
      and in_pack == 14 and inv.count("arrow") == 34, "%s, %d in the pack" % (inv.quiver, in_pack))
inv.add("fire_arrow", 3)
check("a full quiver takes no other kind either: fire arrows go into the pack", inv.quiver[1] is None
      and sum(s[1] for s in inv.slots if s and s[0] == "fire_arrow") == 3)
p.select("bow")
step(game, 50)
n0 = p.arrows()
p._loose(1.0)
step(game, 5)
check("an arrow shot comes out of the quiver", n0 == 20 and p.arrows() == 19 and inv.quiver[0] == ["arrow", 19] and in_pack == 14)
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
i = [k for k, s in enumerate(inv.slots) if s and s[0] == "fire_arrow"][0]
ui.select(i)
check("arrows in the pack can be put into the quiver", ui.b_use["text"] == "Into the quiver", ui.b_use["text"])
ui.use()
check("only as many as it has room for", inv.quiver[1] == ["fire_arrow", 1] and inv.quiver_total() == 20
      and sum(s[1] for s in inv.slots if s and s[0] == "fire_arrow") == 2, str(inv.quiver))
check("the pack screen shows the quiver and how full it is", ui.entry(invui.QUIVER0) == ["arrow", 19]
      and ui.entry(invui.QUIVER0 + 1) == ["fire_arrow", 1] and "20 of 20" in ui.quiver_title.getText(), ui.quiver_title.getText())
ui.select(invui.QUIVER0)
shot(game, "view_quiver")
check("its arrows cannot be dropped out of it, but they can go back into the pack", str(ui.b_drop["state"]) == "disabled"
      and [b["text"] for b in ui.b_more if not b.isHidden()] == ["Into the pack"])
ui.select(invui.QUIVER0 + 1)
check("the other kind can be chosen for the string there", ui.b_use["text"] == "Shoot these")
ui.use()
check("which puts it on the string", p.nocked() == "fire_arrow" and p.arrows() == 1)
game.close_inventory()
step(game, 3)
game.key_down("f")
game.key_up("f")
step(game, 3)
check("the key F changes the arrows that go on the string", ("arrows", "Other arrows from the quiver", "f") in cfg.ACTIONS
      and p.nocked() == "arrow" and any("Plain arrows" in m for m in messages()[:1]), str(messages()[:1]))
game.key_down("f")
game.key_up("f")
step(game, 3)
hud = game.hud
k = len(items.WEAPON_ORDER)
slot = hud.slots[k]
check("the row at the bottom shows the chosen arrows as a small picture, with their number",
      slot["item"] == "fire_arrow" and not hud.row_icons.findAllMatches("**/+GeomNode").isEmpty() and slot["count"] == "1"
      and slot["key"].lower() == "f" and slot["more"] == "+19", "%s %s %s" % (slot["item"], slot["count"], slot["more"]))
drawn = sum(c.node().getNumGeoms() for c in hud.row.findAllMatches("**/+GeomNode") if not c.isHidden())
check("the whole row is drawn in a handful of pieces (thing by thing it cost four frames a second)", drawn <= 7, "%d pieces" % drawn)
heard = LineStream()                        # what the engine says while the row is baked anew
console = Notify.ptr().getOstreamPtr()
Notify.ptr().setOstreamPtr(heard, False)
hud._row_drawn[0] = None
hud.weapon_changed()
step(game, 2)
Notify.ptr().setOstreamPtr(console, False)
said = []
while heard.isTextAvailable():
    said.append(heard.getLine())
shared = items.item_node("knife").getNumParents()
check("baked anew, the row says nothing on the console, though every knife in the game shares one mesh "
      "(no 'has N parents; choosing arbitrary path to root')", shared > 1 and not said, "%d parents; %s" % (shared, said[:2]))
game.key_down("f")
game.key_up("f")
step(game, 3)
check("and follows the key", hud.slots[k]["item"] == "arrow" and hud.slots[k]["count"] == "19")
bow = hud.slots[items.WEAPON_ORDER.index("bow")]
knife = hud.slots[items.WEAPON_ORDER.index("knife")]
check("every thing with a key has its small picture there, the one in the hand marked", bow["item"] == "bow"
      and not bow["mark"].isHidden() and knife["item"] == "knife" and knife["mark"].isHidden()
      and hud.slots[items.WEAPON_ORDER.index("rod")]["item"] is None)
inv.add("bandage", 2)
inv.to_quick(0, [i for i, s in enumerate(inv.slots) if s and s[0] == "bandage"][0])
hud.weapon_changed()
pouch = hud.slots[k + 1]
check("and so has what is in the belt pouch", pouch["item"] == "bandage" and pouch["count"] == "2"
      and pouch["key"] == "9" and hud.slots[k + 2]["item"] is None)
step(game, 2)
shot(game, "view_row_of_things")
# ---- only what is in the quiver can be shot
inv.take_arrow("arrow", 19)
inv.take_arrow("fire_arrow", 1)
step(game, 60)
game.hud.clear_messages()
inp.lmb = True
step(game, 3)
inp.lmb = False
step(game, 20)
check("with an empty quiver the bow cannot be shot, whatever is in the pack", p.arrows() == 0 and inv.count("arrow") == 14
      and len(game.projectiles.flying) == 0 and any("quiver is empty" in m for m in messages()), str(messages()[:1]))
# ---- not in a fight
real_hunted = game.hunted
game.hunted = lambda: True
game.open_inventory()
step(game, 3)
i = [k_ for k_, s in enumerate(inv.slots) if s and s[0] == "arrow"][0]
ui.select(i)
game.hud.clear_messages()
ui.use()
check("the quiver cannot be filled while somebody is after the ranger", inv.quiver_total() == 0
      and any("somebody is after you" in m for m in messages()), str(messages()[:1]))
game.close_inventory()
step(game, 20)                          # (the game notes that he is hunted)
check("arrows he comes by in a fight go into the pack", inv.fighting and inv.add("arrow", 2) == 0 and inv.quiver_total() == 0
      and inv.count("arrow") == 16)
check("but an arrow he pulls out goes back into the quiver", inv.add("arrow", 1, to_quiver=True) == 0 and inv.quiver[0] == ["arrow", 1])
game.hunted = real_hunted
step(game, 30)
game.open_inventory()
step(game, 3)
i = [k_ for k_, s in enumerate(inv.slots) if s and s[0] == "arrow"][0]
ui.select(i)
ui.use()
check("when it is quiet again the quiver is filled from the pack", not inv.fighting and inv.quiver[0] == ["arrow", 17]
      and not any(s and s[0] == "arrow" for s in inv.slots), str(inv.quiver))
game.close_inventory()
step(game, 3)
# ---- trade, saved games
game.give("coin", 60)
game.open_trade("garrick")
step(game, 3)
ex = game.exchange
mine = [i for i, _c in ex.mine]
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "arrow"][0])
ex.accept()
step(game, 3)
check("what is in the quiver is not offered to a trader; arrows bought go into it", "arrow" not in mine
      and inv.quiver_count("arrow") > 17, "%s, offered: %s" % (inv.quiver, mine))
check("saving", game.save_game("slot5"))
kept = [list(s) if s else None for s in inv.quiver]
inv.quiver = [None, None]
check("loading", game.load_game("slot5"))
p = game.player
inv = p.inventory
check("the quiver is kept in a saved game", inv.quiver == kept, str(inv.quiver))
inv.fighting = True
game.new_game()
step(game, 5)
p = game.player
inv = p.inventory
quiet()
check("a new game begun in the middle of a fight still finds the arrows in the quiver", inv.quiver[0] == ["arrow", 14]
      and not inv.fighting, str(inv.quiver))
old = Inventory()
old.from_save(dict(slots=[["arrow", 40], ["fire_arrow", 5], ["axe", 1]], belt=["knife"]))
check("in a game saved before there was a quiver, the arrows move into it, as many as fit (the pack takes twenty more,"
      " the rest is put down at his feet)",
      old.quiver_total() == 20 and old.quiver[0] == ["arrow", 20] and old.count("arrow") == 40
      and old.count("fire_arrow") + sum(n for i_, n in old.spill if i_ == "fire_arrow") == 5, "%s %s" % (old.quiver, old.spill))

# ====================================================================== the fire arrow
fresh()
fa = stats.FIRE_ARROW
check("a fire arrow burns ten seconds where it lands", fa["light_seconds"] == 10.0)
inv.add("fire_arrow", 6)
check("fire arrows have the quiver's second place", inv.quiver[:2] == [["arrow", 14], ["fire_arrow", 6]])
sx, sy = 64.0, -44.0
place(game, sx, sy, 0.0, 0.0)
p.select("bow")
step(game, 50)
game.key_down("f")
game.key_up("f")
step(game, 10)
view = p.view
check("on the string it is seen for what it is, and it does not burn yet", p.nocked() == "fire_arrow" and view.arrow_kind == "fire_arrow"
      and not view.arrows["fire_arrow"].isHidden() and view.arrows["arrow"].isHidden() and view.arrow_flame.isHidden()
      and not p.arrow_lit)
world.sky.set_hour(23.0)
step(game, 5)
shot(game, "view_fire_arrow_nocked")
game.sound.log.clear()
inp.rmb_held = True
inp.rmb = True
step(game, 3)
inp.rmb = False
lit_at = None
for k in range(90):
    step(game)
    if p.arrow_lit and lit_at is None:
        lit_at = p.draw
check("it catches fire as the bow is drawn", lit_at is not None and lit_at < 0.3 and not view.arrow_flame.isHidden()
      and any(s[0] == "sizzle" for s in game.sound.log), "lit at a draw of %s" % lit_at)
shot(game, "view_fire_arrow_drawn")
inp.lmb = True
step(game, 2)
inp.lmb = False
inp.rmb_held = False
step(game, 20)
check("let down, it is put out, and the arrow is still there", not p.arrow_lit and view.arrow_flame.isHidden() and p.arrows() == 6)
p.pitch = -35.0
step(game, 3)
p._loose(0.7)
t = 0.0
seen = False
while t < 20.0:
    step(game, 6)
    t += 0.1
    if game.torches:
        seen = True
    elif seen:
        break
check("where it lands it burns for ten seconds, then it is out", seen and 9.0 < t < 11.5, "%.1f s" % t)
check("and nothing is left of it to pull out", not any(q_.stuck for q_ in game.pickups.items) and p.arrows() == 5)
world.sky.set_hour(12.0)
doe = who("deer_meadow_1")
doe.sense_base = 0.0
loot0 = dict(doe.loot)
hit = shoot_at(doe)
check("a deer struck by one burns", hit and doe.burn_t > 2.0 and doe.scorched == 1 and len(doe.bleeding) >= 1,
      "struck %s, burning %.1f s" % (hit, doe.burn_t))
soft0 = int((game.effects.glow.life > 0.0).sum())
step(game, 30)
check("which is seen", int((game.effects.glow.life > 0.0).sum()) > 0 or soft0 > 0)
shot(game, "view_deer_burning")
doe.scorched = 2
doe.take_damage(999.0, p, None, "arrow")
step(game, 80)
keep = fa["spoil_hide"]
fa["spoil_hide"] = 1.0
place(game, doe.x - 1.2, doe.y)
face(doe.x, doe.y, doe.z + 0.3)
step(game, 5)
m0 = inv.count("raw_meat")
game.hud.clear_messages()
inp.use = True
step(game, 5)
fa["spoil_hide"] = keep
check("fire spoils the kill: a piece of meat less for every fire arrow, and the hide may be scorched",
      inv.count("raw_meat") - m0 == loot0["raw_meat"] - 2 * fa["spoil_meat"] and inv.count("hide") == 0
      and any("charred" in m for m in messages()) and 0.0 < keep < 1.0,
      "%d meat of %d, %d hides | %s" % (inv.count("raw_meat") - m0, loot0["raw_meat"], inv.count("hide"), messages()[:2]))
stag = [c for c in game.creatures.all if c.kind == "deer" and c.alive and c is not doe][0]
stag.sense_base = 0.0
loot1 = dict(stag.loot)
stag.take_damage(999.0, p, None, "arrow")
step(game, 80)
place(game, stag.x - 1.2, stag.y)
face(stag.x, stag.y, stag.z + 0.3)
step(game, 5)
m0, h0 = inv.count("raw_meat"), inv.count("hide")
inp.use = True
step(game, 5)
check("a deer killed without fire gives all its meat and its hide", inv.count("raw_meat") - m0 == loot1["raw_meat"]
      and inv.count("hide") - h0 == loot1.get("hide", 0), "%d meat, %d hide" % (inv.count("raw_meat") - m0, inv.count("hide") - h0))

# ====================================================================== flint and steel, the flare, the holders
fresh(22.0)
place(game, 64.0, -44.0, 0.0, 0.0)
p.select("striker")
step(game, 50)
game.hud.clear_messages()
for k in range(4):
    inp.lmb = True
    step(game, 2)
    inp.lmb = False
    step(game, 40)
check("the left button strikes sparks for wood: the flare stays unlit", p.weapon == "striker" and not p.flare_lit
      and any("other mouse button" in m for m in messages()), str(messages()[:1]))
inp.rmb = True
step(game, 2)
inp.rmb = False
step(game, 50)
check("the right button lights the flare with flint and steel", p.weapon == "flare" and p.flare_lit
      and any("flint and steel" in m for m in messages()), "%s, lit %s | %s" % (p.weapon, p.flare_lit, messages()[:1]))
r = stats.RECIPES["flare"]
check("a flare can be made: two linen, two resin, a wire, a branch", r["needs"] == dict(cloth=2, resin=2, wire=1, wood=1)
      and r["gives"] == ("flare", 1) and r["where"] == "craft" and r.get("known"))
for item, n in (("cloth", 2), ("resin", 2), ("wire", 1), ("wood", 1)):
    inv.add(item, n)
p.select("fist")
step(game, 30)
game.open_work()
step(game, 3)
w = game.work
w.choose(w.shown.index("flare"))
w.make_one()
game.close_work()
check("with the knife, wherever he is", inv.count("flare") == 2 and inv.count("resin") == 0 and inv.count("wire") == 0,
      "%d flares" % inv.count("flare"))
hs = {h.id: h for h in game.holders.all}
check("flare holders stand at the camp, at the tower and in the old mine",
      set(hs) == {"camp", "tower_door", "tower_left", "tower_top", "mine_gate", "mine_1", "mine_2"}
      and hs["camp"].what == "flare" and hs["tower_door"].what == "flare" and hs["mine_1"].what == "flare" and hs["mine_2"].what is None
      and not any(h.lit for h in hs.values()), str({k_: h.what for k_, h in hs.items()}))
h = hs["camp"]
h.set(None)                             # (an empty one to begin with)
place(game, h.x + 1.6, h.y + 0.6)
p.select("striker")
step(game, 50)
inp.rmb = True
step(game, 2)
inp.rmb = False
step(game, 50)
left0 = p.flare_left
face(*h.focus())
step(game, 5)
check("a flare can be put in an empty one", game.hud.prompt_text == "Put your flare in the holder", repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
check("burning, it burns on there", h.what == "flare" and h.lit and abs(h.left - left0) < 2.0 and inv.count("flare") == 1
      and not p.flare_lit and not h.flame.isHidden(), "%s lit %s, %.0f s" % (h.what, h.lit, h.left))
check("and gives its light", h in world.lights and h.lit)
step(game, 20)
shot(game, "view_holder_camp")
check("it can be taken out again", game.hud.prompt_text == "Take the flare", repr(game.hud.prompt_text))
left1 = h.left
h.burn(40.0)
check("in the camp's holder it burns without end (since the user's wish after 0.12)", h.left == left1)
inp.use = True
step(game, 5)
check("taken, it is in his hand, still burning, with the light that is left in it", h.what is None and p.weapon == "flare"
      and p.flare_lit and abs(p.flare_left - left1) < 2.0 and inv.count("flare") == 2, "%.0f s" % p.flare_left)
h2 = hs["tower_door"]
place(game, h2.x + 1.3, h2.y - 0.9)
face(*h2.focus())
step(game, 6)
check("a flare that stands in a holder can be lit with a burning one", game.hud.prompt_text == "Light the flare with yours",
      repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
check("which sets it alight", h2.lit and h2.what == "flare")
shot(game, "view_holder_tower")
h3 = hs["mine_gate"]
place(game, h3.x - 1.4, h3.y - 0.6)
face(*h3.focus())
p.select("striker")
step(game, 50)
for k in range(14):
    if h3.lit:
        break
    inp.lmb = True
    step(game, 2)
    inp.lmb = False
    step(game, 40)
    face(*h3.focus())
check("flint and steel light one too", h3.lit, "after %d strikes" % k)
left2 = h2.left
h2.burn(40.0)
check("one the ranger lit at the tower burns down where it stands", abs(h2.left - (left2 - 40.0)) < 0.01)
h2.burn(stats.FLARE["burn_seconds"] + 1.0)
check("burnt down, a burnt stick is left in the holder", h2.what == "burnt_stick" and not h2.lit and h2.prompt(game) == "Take the burnt stick")
check("saving", game.save_game("slot5"))
state = {k_: v.to_save() for k_, v in hs.items()}
h3.set(None)
check("loading", game.load_game("slot5"))
p = game.player
inv = p.inventory
check("the holders are kept in a saved game", {k_: v.to_save() for k_, v in hs.items()} == state, str(state))
fresh(12.0)
check("a new game finds them as they were", hs["tower_door"].what == "flare" and not hs["tower_door"].lit and hs["mine_gate"].what == "flare"
      and hs["camp"].what == "flare" and not hs["camp"].lit and hs["mine_2"].what is None)

# ====================================================================== the camp's people
mira, oswin, garrick = who("mira"), who("oswin"), who("garrick")
check("Mira leaves the camp at eight and is back at six", stats.MIRA["to_lake"] == 8.0 and stats.MIRA["to_camp"] == 18.0)
due = {}
for hour in (7.8, 8.2, 12.0, 17.8, 18.2, 23.0):
    world.sky.set_hour(hour)
    due[hour] = mira.due()
check("which is where the hour puts her", due == {7.8: "camp", 8.2: "lake", 12.0: "lake", 17.8: "lake", 18.2: "camp", 23.0: "tent"}, str(due))
game.gfx.settings["day_length"] = 48.0
lead = mira.lead()
world.sky.set_hour(18.0 - lead - 0.02)
snap_people()
place(game, cfg.CAMP_POS[0] + 14.0, cfg.CAMP_POS[1] + 14.0)
step(game, 10)
world.sky.set_hour(18.0 - lead + 0.01)
t = 0
while t < 9000 and mira.where != "camp":
    step(game, 30)
    t += 30
arrived = world.sky.hour
game.gfx.settings["day_length"] = 0.0
check("with the clock running she sets out early enough to be back at six", 0.1 < lead < 1.0 and mira.where == "camp"
      and 17.75 < arrived < 18.2, "she needs %.2f hours; back at %.2f" % (lead, arrived))
# ---- Oswin carves: the knife is on the wood
world.sky.set_hour(11.0)
snap_people()
place(game, oswin.x + 9.0, oswin.y - 9.0)
step(game, 30)
gap = []
for k in range(90):
    step(game)
    b = oswin.body
    a = b.action_t
    if b.action == "carve" and 0.02 < a < 0.60:
        wood = held(b, "l")
        knife = held(b, "r")
        edge = [P(knife, (0.0, y_, -0.019)) for y_ in np.linspace(0.07, 0.30, 12)]
        top = [P(wood, (0.0, y_, 0.026)) for y_ in np.linspace(-0.03, 0.06, 6)]
        gap.append(min(float(np.linalg.norm(e - t_)) for e in edge for t_ in top))
check("Oswin carves with the edge of his knife on the wood", oswin.body.action == "carve" and len(gap) > 20 and max(gap) < 0.03,
      "the edge within %.3f m of the wood all through the stroke" % (max(gap) if gap else -1.0))
place(game, oswin.x + 1.2, oswin.y - 0.7)
face(oswin.x, oswin.y, oswin.z + 0.8)
game.hud.show(False)
p.view.set_visible(False)
step(game, 3)
shot(game, "view_oswin_carving")
game.hud.show(True)
p.view.set_visible(True)
# ---- his pipe at his mouth
world.sky.set_hour(19.3)
snap_people()
place(game, oswin.x + 7.0, oswin.y - 7.0)
step(game, 60)
oswin.carve_t = 0.38 * 7.0
step(game, 2)
oswin.carve_t = 0.38 * 7.0
step(game, 1)
pm = held(oswin.body, "r")
mouth = P(oswin.body.world[hm.HEAD], MOUTH)
bit = P(pm, (0.0, -0.152, 0.020))
check("in the evening his pipe is at his lips, the bowl upright", oswin.in_hand == "pipe" and float(np.linalg.norm(bit - mouth)) < 0.03
      and V(pm, (0.0, 0.0, 1.0))[2] > 0.75, "the bit %.3f m from his lips, the bowl %.2f upright" % (
          float(np.linalg.norm(bit - mouth)), V(pm, (0.0, 0.0, 1.0))[2]))
# ---- Mira's flute
check("Mira plays in the evening", mira.where == "camp" and mira.body.action == "flute" and mira.has_flute)
fm = held(mira.body, "r")
mouth = P(mira.body.world[hm.HEAD], MOUTH)
end = P(fm, (0.0, 0.0, 0.0))
palm = P(mira.body.world[hm.HAND_L], (hm.GRIP_OFFSET[0], hm.GRIP_OFFSET[1], hm.GRIP_OFFSET[2]))
on = min(float(np.linalg.norm(palm - P(fm, (0.0, y_, 0.0)))) for y_ in np.linspace(0.05, 0.30, 26))
check("with the flute at her lips and both hands on it", float(np.linalg.norm(end - mouth)) < 0.03 and on < 0.04
      and V(fm, (0.0, 1.0, 0.0))[2] < -0.3, "its end %.3f m from her lips, her left hand %.3f m from it" % (
          float(np.linalg.norm(end - mouth)), on))
world.sky.set_hour(7.0)
snap_people()
step(game, 30)
check("not in the morning", mira.where == "camp" and mira.body.action != "flute" and not mira.has_flute)
# ---- Garrick's evening
camp = world.fires[0]
lo, hi = camp.wood_np.getTightBounds()
check("no spit stands over the camp fire any more", hi[2] - camp.pos[2] < 0.6 and hi[0] - lo[0] < 1.2,
      "the wood reaches %.2f m up and is %.2f m wide" % (hi[2] - camp.pos[2], hi[0] - lo[0]))
check("Garrick's evening has its hours", stats.GARRICK == dict(cook=18.5, eat=19.25, rest=20.5, sleep=22.0, wake=6.5))
world.sky.set_hour(18.2)
snap_people()
place(game, cfg.CAMP_POS[0] + 12.0, cfg.CAMP_POS[1] + 12.0)
step(game, 60)
check("at six no pot hangs there yet", camp.pot is None and garrick.doing == "day")
world.sky.set_hour(18.55)
t = 0
while t < 1500 and not (garrick.body.action == "cook" and camp.pot == "camp"):
    step(game, 10)
    t += 10
cs = garrick.cook_spot
check("at half past six he walks to the fire and hangs the camp's pot over it", camp.pot == "camp" and not camp.pot_np.isHidden()
      and math.hypot(garrick.x - cs[0], garrick.y - cs[1]) < 0.1, "after %.1f s" % (t / 60.0))
step(game, 90)                          # (he turns to the fire first)
tip = []
for k in range(160):
    step(game)
    lm = held(garrick.body, "r")
    q_ = P(lm, (0.0, 0.335, 0.0))
    wq = garrick.node.getMat(game.render).xformPoint(LPoint3f(float(q_[0]), float(q_[1]), float(q_[2])))
    tip.append((math.hypot(wq[0] - camp.pos[0], wq[1] - camp.pos[1]), wq[2] - camp.pos[2]))
rim = 0.60 + 0.150 * 1.5
check("and stirs it with the long spoon", garrick.in_hands == "cook" and garrick.body.action == "cook"
      and max(d for d, _z in tip) < 0.17 and all(0.60 < z < rim + 0.05 for _d, z in tip) and max(d for d, _z in tip) - min(d for d, _z in tip) > 0.02,
      "the spoon's end %.2f .. %.2f m from the pot's middle, %.2f .. %.2f m above the fire" % (
          min(d for d, _z in tip), max(d for d, _z in tip), min(z for _d, z in tip), max(z for _d, z in tip)))
place(game, garrick.x - 0.4, garrick.y + 2.3)
face(camp.pos[0], camp.pos[1], camp.pos[2] + 0.8)
game.hud.show(False)
p.view.set_visible(False)
step(game, 3)
shot(game, "view_garrick_cooks")
game.hud.show(True)
p.view.set_visible(True)
place(game, camp.pos[0] - 1.6, camp.pos[1] - 1.2)
face(camp.pos[0], camp.pos[1], camp.pos[2] + 0.4)
step(game, 5)
check("the ranger cannot take that pot down", game.hud.prompt_text == "Cook at the fire", repr(game.hud.prompt_text))
game.learn("stew")
inp.use = True
step(game, 5)
check("but he may cook in it", game.state == "craft" and game.craft.fire is camp and camp.pot == "camp" and not inv.has("pot")
      and game.craft.can("stew")[1] != "needs a pot and spoon", str(game.craft.can("stew")))
game.close_craft()
step(game, 3)
world.sky.set_hour(19.3)
t = 0
while t < 1500 and not (garrick.body.action == "eat" and garrick.body.sit > 0.9):
    step(game, 10)
    t += 10
check("then he sits down on the log beside Mira", garrick.doing == "eat" and garrick.body.sit > 0.9
      and 0.8 < math.hypot(garrick.x - mira.x, garrick.y - mira.y) < 1.6 and mira.where == "camp",
      "after %.1f s, %.2f m from her" % (t / 60.0, math.hypot(garrick.x - mira.x, garrick.y - mira.y)))
near_mouth, near_bowl, level = 9.0, 9.0, 1.0
for k in range(400):
    step(game)
    b = garrick.body
    sm, bm = held(b, "r"), held(b, "l")
    tip_ = P(sm, (0.0, 0.125, 0.0))
    near_mouth = min(near_mouth, float(np.linalg.norm(tip_ - P(b.world[hm.HEAD], MOUTH))))
    near_bowl = min(near_bowl, float(np.linalg.norm(tip_ - P(bm, (0.0, 0.0, 0.055)))))
    level = min(level, V(bm, (0.0, 0.0, 1.0))[2])
check("and eats from a bowl: the spoon goes into it and up to his mouth", garrick.in_hands == "eat" and near_mouth < 0.03
      and near_bowl < 0.03 and level > 0.93, "spoon to mouth %.3f m, to bowl %.3f m, the bowl level %.2f" % (near_mouth, near_bowl, level))
place(game, camp.pos[0] - 1.9, camp.pos[1] + 0.6)
face(garrick.x, garrick.y, garrick.z + 0.9)
game.hud.show(False)
p.view.set_visible(False)
step(game, 3)
shot(game, "view_garrick_eats")
game.hud.show(True)
p.view.set_visible(True)
place(game, garrick.x - 1.3, garrick.y + 0.9)
face(garrick.x, garrick.y, garrick.z + 1.0)
step(game, 5)
inp.use = True
step(game, 5)
check("he can be spoken to and traded with while he sits there", game.state == "dialogue" and garrick.body.sit > 0.9)
game.dialogue.close()
step(game, 5)
world.sky.set_hour(21.0)
step(game, 60)
check("later he rests on the log, his hands empty", garrick.doing == "rest" and garrick.in_hands is None and garrick.body.sit > 0.9
      and camp.pot == "camp")
world.sky.set_hour(23.0)
step(game, 200)
check("at night he gets up, takes the pot down and goes to bed", garrick.doing == "bed" and garrick.body.sit < 0.1
      and camp.pot is None)

# ====================================================================== words and the map
check("what was 'at hand' is the belt pouch", ("quick1", "Belt pouch: first thing", "9") in cfg.ACTIONS
      and ("quick2", "Belt pouch: second thing", "0") in cfg.ACTIONS)
fresh()
game.give("bandage", 2)
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
ui.select([k_ for k_, s in enumerate(inv.slots) if s and s[0] == "bandage"][0])
labels = [b_["text"] for b_ in ui.b_more if not b_.isHidden()]
check("in the pack screen too", ui.quick_title.getText().startswith("Belt pouch") and labels == ["Belt pouch: 9", "Belt pouch: 0"],
      "%s %s" % (ui.quick_title.getText(), labels))
ui.more(0)
ui.select(invui.QUICK0)
check("and for what lies in it", "belt pouch" in ui.d_kind.getText(), ui.d_kind.getText())
game.close_inventory()
step(game, 3)
for f in ("seen_cave", "bear_seen", "seen_lookout", "seen_mine", "mine_told", "seen_top", "seen_orcs", "orcs_told", "seen_far"):
    game.flags[f] = True
game.open_map()
step(game, 3)
names = [label.getText() for label, _flags in game.map_ui.found if not label.isHidden()]
check("the map names neither the orcs nor the cave nor the mine", names == ["Lookout", "Top of the pass", "Glacier", "Far meadow"], str(names))
shot(game, "view_map_names")
game.close_map()
step(game, 3)

# ====================================================================== honey
nests = [q_ for q_ in game.pickups.items if q_.item == "honey" and q_.fixed_id is not None]
check("the bees give up their honey at the second or third try", stats.BEES["tries"] == (2, 3) and len(nests) == stats.BEES["nests"])
needs = []
for nest in nests[:3]:
    p.health = 100.0
    p.smoke_t = 0.0
    h0 = inv.count("honey")
    tries = 0
    while tries < 5 and inv.count("honey") == h0:
        nest.interact(game)
        tries += 1
    needs.append((tries, round(100.0 - p.health)))
check("without smoke: stung every time, the honey at the second or third", all(t_ in (2, 3) and lost == t_ * stats.BEES["sting"] for t_, lost in needs),
      str(needs))
nest = nests[3]
p.health = 100.0
p.smoke_t = 10.0
nest.interact(game)
check("with pipe smoke: at once, and unstung", inv.count("honey") > 0 and p.health == 100.0 and nest not in game.pickups.items)
honey = items.build_honey()
col = np.asarray(honey.col)
check("the honey is a piece of comb, with no green leaf under it", float((col[:, 1] - col[:, 0]).max()) < 0.0
      and float(honey.bounds()[1][1] - honey.bounds()[0][1]) < 0.09, "greenest: %.2f" % float((col[:, 1] - col[:, 0]).max()))

# ====================================================================== the pipe in the ranger's hand
place(game, 64.0, -44.0, 0.0, 0.0)
p.select("pipe")
step(game, 60)
arm = p.view.right
inv_hand = LMatrix4f(arm.world[2])
inv_hand.invertInPlace()
bowl = P(p.view.models["pipe"].getMat() * inv_hand, (0.0, 0.0, 0.009))
finger = [P(arm.world[arm.J[n]] * inv_hand, (0.0, 0.0, 0.0)) for n in ("index1", "index2", "index3")]
tip = P(arm.world[arm.J["index3"]] * inv_hand, (0.0, 0.022, 0.0))
thumb = P(arm.world[arm.J["thumb2"]] * inv_hand, tuple(v_ * vm.THUMB_LEN[1] for v_ in vm._norm(vm.THUMB_DIR)))
around = [math.hypot(float(f_[1] - bowl[1]), float(f_[2] - bowl[2])) for f_ in finger + [tip]]
check("the pipe's bowl sits in the crook of his fingers, the forefinger bent round it", max(around) < 0.050 and min(around) > 0.018
      and finger[1][1] > bowl[1] and tip[2] < bowl[2] and vm.PIPE_CURL < 0.8,
      "the joints of the forefinger %s m from the bowl's middle line" % ", ".join("%.3f" % a for a in around))
check("and the thumb lies against it", math.hypot(float(thumb[1] - bowl[1]), float(thumb[2] - bowl[2])) < 0.035,
      "%.3f m from its middle line" % math.hypot(float(thumb[1] - bowl[1]), float(thumb[2] - bowl[2])))
low = vm.PIPE_BOWL["low"]
check("it is held where the ranger sees it", -low[2] / low[1] < math.tan(math.radians(22.0)) and abs(low[0] / low[1]) < 0.5)
pm = p.view.models["pipe"].getMat()
to_eye = -P(pm, (0.0, 0.0, 0.02))
to_eye = to_eye / np.linalg.norm(to_eye)
rest = float(V(pm, (0.0, 0.0, 1.0)) @ to_eye)
inp.lmb = True
step(game, 3)
inp.lmb = False
best, glow, seen = -1.0, 0.0, False
n = int(stats.WEAPONS["pipe"]["slash"]["dur"] * 60)
for k in range(int(n * 0.6)):
    step(game)
    if p.view.pipe_glow > 0.9:
        pm = p.view.models["pipe"].getMat()
        e = -P(pm, (0.0, 0.0, 0.02))
        best = max(best, float(V(pm, (0.0, 0.0, 1.0)) @ (e / np.linalg.norm(e))))
        seen = seen or not p.view.ember.isHidden()
        if abs(p.view.pipe_glow - 1.0) < 0.01 and glow == 0.0:
            shot(game, "view_pipe_tipped")
            glow = 1.0
check("at a draw the bowl is tipped towards his eye, so that the glow of the leaf is seen", best > 0.85 and rest < 0.6 and seen and glow == 1.0,
      "the bowl opens %.2f towards the eye at the draw, %.2f at rest" % (best, rest))
step(game, n)
p.select("fist")
step(game, 30)

# ====================================================================== walking and running
DT = 1.0 / 120.0
body = hm.Humanoid(game.gfx, game.render, "bandit", whole=True)
body.root.setPos(0.0, 0.0, -400.0)
rows = []
for v in (0.6, 1.15, 1.7, 3.0, 5.0, 7.0):
    body.speed = v
    body.phase = 0.0
    length, duty, _front, _back, _g = hm.gait(v)
    y = 0.0
    worst = 0.0
    track = {}
    for i in range(int(4.0 / DT)):
        body.update(DT)
        y += v * DT
        for name, joint, psi in (("l", hm.FOOT_L, body.phase), ("r", hm.FOOT_R, body.phase + math.pi)):
            ay = body.world[joint].getCell(3, 1) + y
            if stride(psi, duty)[0]:
                t_ = track.setdefault(name, [ay, ay, y])
                t_[0], t_[1] = min(t_[0], ay), max(t_[1], ay)
            elif name in track:
                t_ = track.pop(name)
                if i > 60:
                    worst = max(worst, (t_[1] - t_[0]) / max(y - t_[2], 1e-6))
    rows.append((v, worst, 120.0 * v / length, duty))
body.destroy()
check("a walker's or a runner's foot stays where it stands: people do not glide over the ground", all(w_ < 0.06 for _v, w_, _s, _d in rows),
      ", ".join("%.1f m/s: %.0f %%" % (v, w_ * 100.0) for v, w_, _s, _d in rows))
check("their pace is a man's pace: about a hundred steps a minute walking, more running, with both feet in the air between steps",
      90.0 < rows[1][2] < 125.0 and 150.0 < rows[4][2] < 190.0 and rows[1][3] == 0.5 and rows[4][3] < 0.35,
      ", ".join("%.1f m/s: %.0f steps" % (v, s_) for v, _w, s_, _d in rows))
rows = []
for cid in ("deer", "wolf", "bear"):
    c = [c_ for c_ in game.creatures.all if c_.id.startswith(cid)][0]
    J = c.skeleton.index
    knee = c.skeleton.bind[J["fl_l"]][2]
    for name in ("lie", "_lie", "rear", "_rear", "head_low", "_low"):
        if hasattr(c, name):
            setattr(c, name, 0.0)
    if cid == "deer":
        leg, swing_max, v_full = 0.9, 21.0, 1.2
    else:
        leg, swing_max, v_full = (c.body["front"]["top"] + c.body["hind"]["top"]) * 0.5, c.swing_walk, c.walk_ref
    for v in (c.walk_speed * 0.5, c.walk_speed, c.walk_speed * 2.0):
        c.speed = v
        c.phase = 0.0
        duty = four_legs(v, leg, swing_max, v_full)[2]
        y = 0.0
        slip = []
        track = None
        for i in range(int(4.0 / DT)):
            c.animate(DT)
            y += v * DT
            fy = c.world[J["fl_l"]].xformPoint(LPoint3f(0.0, 0.0, -knee))[1] + y
            if stride(c.phase, duty)[0]:
                if track is None:
                    track = [fy, fy, y]
                track[0], track[1] = min(track[0], fy), max(track[1], fy)
            elif track is not None:
                if i > 100:
                    slip.append((track[1] - track[0]) / max(y - track[2], 1e-6))
                track = None
        rows.append((cid, v, max(slip) if slip else 9.0))
    c.speed = 0.0
    c.animate(0.0)
check("nor do deer, wolves and the bear at a walk or a trot", all(s_ < 0.08 for _c, _v, s_ in rows),
      ", ".join("%s %.1f m/s: %.0f %%" % (c_, v, s_ * 100.0) for c_, v, s_ in rows))

# ====================================================================== blood
fresh()
st0 = stains()
doe = who("deer_meadow_1")
doe.sense_base = 0.0
red0 = int(((game.effects.soft.life > 0.0) & (game.effects.soft.col[:, 0] > 0.3) & (game.effects.soft.col[:, 1] < 0.1)).sum())
hit = shoot_at(doe)
red1 = int(((game.effects.soft.life > 0.0) & (game.effects.soft.col[:, 0] > 0.3) & (game.effects.soft.col[:, 1] < 0.1)).sum())
check("an arrow that strikes a deer draws blood: a spray of it, and stains on the ground", hit and st0 == 0 and stains() >= 1
      and red1 > red0 + 5, "%d stains, %d drops in the air" % (stains(), red1 - red0))
step(game, 3)
shot(game, "view_blood")
if not doe.alive:                       # (the arrow found the heart: another deer shows the trail)
    doe = [c for c in game.creatures.all if c.kind == "deer" and c.alive][0]
    place(game, doe.x - 6.0, doe.y)
doe.add_bleed(1.0, 10.0, p)
doe.flee_from(p.x, p.y)
x0, y0, s0 = doe.x, doe.y, stains()
step(game, 240)
far = math.hypot(doe.x - x0, doe.y - y0)
quads = game.effects.stains.quad[game.effects.stains.life > 0.0][:, 0, :2]
spread = float(np.hypot(quads[:, 0] - x0, quads[:, 1] - y0).max())
check("a wounded animal that runs leaves a trail of it", stains() > s0 + 4 and far > 10.0 and spread > 8.0,
      "%d more stains, the last %.0f m from the first, the deer %.0f m off" % (stains() - s0, spread, far))
game.effects.clear()
bandit = who("bandit_guard")
place(game, 64.0, -44.0, 0.0, 0.0)
step(game, 3)
p.take_hit(20.0, bandit, foe="bandit")
step(game, 2)
mine_ = game.effects.stains.quad[game.effects.stains.life > 0.0][:, 0, :2]
check("the ranger bleeds too when he is struck", len(mine_) >= 1 and float(np.hypot(mine_[:, 0] - p.x, mine_[:, 1] - p.y).max()) < 1.2,
      "%d stains at his feet" % len(mine_))
game.effects.clear()
place(game, bandit.x + 1.2, bandit.y)
face(bandit.x, bandit.y, bandit.z + 1.2)
bandit.state = "guard"
p.select("knife")
step(game, 50)
h0 = bandit.health
inp.lmb = True
step(game, 3)
inp.lmb = False
step(game, 50)
check("and so does a man under the knife", bandit.health < h0 and stains() >= 1, "%d stains" % stains())
n0 = stains()
game.effects.stains.update(stats.BLOOD["seconds"] + 5.0)
check("blood on the ground dries and is gone after a while", n0 >= 1 and stains() == 0 and stats.BLOOD["seconds"] >= 60.0)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
