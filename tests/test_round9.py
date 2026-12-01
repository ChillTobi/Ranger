"""The ninth round of wishes: a herb bag of six places that holds neither resin nor linen; tallow; hide
glue; a backing of hide and a reinforced string for the bow; no grass in the tents and furs under the
blankets; the flares at the camp and at the tower; a blanket under the tower's stair; wolves that bite,
spring back, go round the ranger and come in again."""
import math
import sys

from harness import place, shot, start, step

from game import config as cfg
from game import invui, stats
from game import tower as tw
from game.inventory import Inventory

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


def open_spot(x0, y0):
    """A dry, level, free place near (x0, y0)."""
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


def skin(c):
    """Kill an animal and skin it; returns what the ranger got: {item: how many}."""
    before = {k: inv.count(k) for k in ("raw_meat", "hide", "tallow", "bear_hide")}
    c.take_damage(99999.0, p, None, "melee")
    step(game, 90)
    place(game, c.x - 1.2, c.y)
    face(c.x, c.y, c.z + 0.3)
    step(game, 5)
    p.edge["knife"] = 1.0
    inp.use = True
    step(game, 5)
    return {k: inv.count(k) - v for k, v in before.items()}


quiet()
stats.BEAR["notice"] = 0.0
world.sky.set_hour(12.0)

# ====================================================================== the herb bag
bag = stats.HERB_BAG
check("the herb bag has six places", bag["places"] == 6 and len(inv.bag) == 6 and invui.WORN0 - invui.BAG0 == 6)
check("resin and linen do not belong in it", "resin" not in bag["holds"] and "cloth" not in bag["holds"]
      and {"herb", "yarrow", "mushroom", "berries"} <= set(bag["holds"]))
inv.add("herb_bag", 1)
inv.add("yarrow", 3)
inv.add("resin", 2)
inv.add("cloth", 2)
in_bag = sorted(s[0] for s in inv.bag if s)
in_pack = sorted(s[0] for s in inv.slots if s)
check("with the bag on the belt, herbs go into it; resin and linen go into the pack", in_bag == ["yarrow"]
      and "resin" in in_pack and "cloth" in in_pack, "bag %s" % in_bag)
game.open_inventory()
step(game, 3)
shown = [k for k in range(invui.BAG0, invui.WORN0) if not game.inventory_ui.buttons[k].isHidden()]
check("the pack screen shows its six pockets", len(shown) == 6)
shot(game, "view_herb_bag_six")
game.close_inventory()
step(game, 3)
old = Inventory()
old.from_save(dict(slots=[["axe", 1]], bag_owned=True, belt=["knife"],
                   bag=[["yarrow", 2], ["resin", 5], ["cloth", 3], ["herb", 1], None, ["berries", 4], ["thistle", 2],
                        ["mushroom", 1], ["blowball", 6], ["wild_garlic", 2]]))
kept = sorted(s[0] for s in old.bag if s)
moved = sorted(s[0] for s in old.slots if s)
check("a game saved with the bigger bag keeps six pockets of herbs; resin, linen and what is too much move into the pack",
      len(kept) == 6 and not {"resin", "cloth"} & set(kept) and {"resin", "cloth", "wild_garlic"} <= set(moved)
      and old.count("resin") == 5 and old.count("blowball") == 6 and old.count("wild_garlic") == 2 and old.spill == [],
      "bag %s, pack %s" % (kept, moved))
full = Inventory()
full.from_save(dict(slots=[["axe", 1]] * 30, bag_owned=True, bag=[["resin", 5], ["yarrow", 2]]))
check("with the pack full, what the bag gives up is laid at the ranger's feet when the game is loaded",
      full.spill == [["resin", 5]] and [s[0] for s in full.bag if s] == ["yarrow"], str(full.spill))

# ====================================================================== tallow
a = stats.ANIMALS
check("tallow: a deer has one or two lumps now and then, a bear always four", a["doe"]["tallow"] == (0.5, (1, 2))
      and a["stag"]["tallow"] == (0.5, (1, 2)) and a["bear"]["tallow"] == (1.0, (4, 4)) and "tallow" not in a["rabbit"]
      and "tallow" not in a["wolf"] and stats.ITEMS["tallow"]["kind"] == "stuff")
deer = [c for c in game.creatures.all if c.kind == "deer" and c.alive]
real_random = game.rng.random
game.rng.random = lambda: 0.01
got = skin(deer[0])
check("a deer that has some gives one or two lumps, with its meat and hide", got["tallow"] in (1, 2) and got["raw_meat"] >= 4 and got["hide"] == 1,
      str(got))
game.rng.random = lambda: 0.99
got = skin(deer[1])
check("many a deer has none", got["tallow"] == 0 and got["raw_meat"] >= 4, str(got))
game.rng.random = lambda: 0.01
deer[2].scorched = 1
keep_h = stats.FIRE_ARROW["spoil_hide"]
stats.FIRE_ARROW["spoil_hide"] = 0.0
got = skin(deer[2])
stats.FIRE_ARROW["spoil_hide"] = keep_h
check("none is left in a deer that burnt", got["tallow"] == 0, str(got))
game.rng.random = real_random
bear = who("bear")
got = skin(bear)
check("the bear gives four lumps", got["tallow"] == 4 and got["bear_hide"] == 1 and got["raw_meat"] == 16, str(got))

# ====================================================================== hide glue
fresh()
r = stats.RECIPES["hide_glue"]
check("hide glue: three hides, two lumps of resin and three drinks of water, cooked in the pot",
      r["needs"] == dict(water=3, any_hide=3, resin=2) and r["where"] == "pot" and r["gives"] == ("hide_glue", 1) and r.get("known"))
check("any hide will do for it but a bear's; a fur is a rabbit's, a fox's or a wolf's pelt",
      stats.ANY["any_hide"]["items"] == ("goat_hide", "hide") and stats.ANY["any_fur"]["items"] == ("pelt", "fox_pelt", "wolf_pelt"))
for item, n in (("pot", 1), ("goat_hide", 2), ("hide", 2), ("resin", 2)):
    inv.add(item, n)
camp = world.fires[0]
fx, fy, fz = camp.pos
place(game, fx + 1.8, fy - 0.6)
face(fx, fy, fz + 0.4)
step(game, 4)
inp.use = True
step(game, 4)
craft = game.craft
check("at a fire, with the pot over it, it is on the list", game.state == "craft" and "hide_glue" in craft.shown
      and craft.can("hide_glue") == (True, ""), str(craft.can("hide_glue")))
p.bottle = 2
check("it wants more water than two drinks", craft.can("hide_glue") == (False, "not enough water in the bottle"), str(craft.can("hide_glue")))
p.bottle = 6
craft.make(craft.shown.index("hide_glue"))
check("cooking it takes the water, the resin and the hides: the goat's first, a deer's after them",
      inv.count("hide_glue") == 1 and p.bottle == 3 and inv.count("resin") == 0 and inv.count("goat_hide") == 0 and inv.count("hide") == 1,
      "%d goat hides, %d deer hides left" % (inv.count("goat_hide"), inv.count("hide")))
step(game, 2)
shot(game, "view_hide_glue")
game.close_craft()
step(game, 3)
face(fx, fy, fz + 0.4)
step(game, 4)
inp.use = True                          # (his pot comes down again)
step(game, 4)

# ====================================================================== what is done to the bow
ups = stats.BOW_UPGRADES
rb, rs = stats.RECIPES["bow_backing"], stats.RECIPES["bow_string"]
check("a backing of hide for the bow: one hide glue, two deer hides, two lumps of tallow; a fifth stronger",
      rb["needs"] == dict(hide_glue=1, hide=2, tallow=2) and rb["upgrade"] == "backing" and rb["where"] == "craft"
      and ups["backing"]["damage"] == 1.20)
check("a reinforced string: four hides, one lump of tallow, one fur; quicker", rs["needs"] == dict(any_hide=4, tallow=1, any_fur=1)
      and rs["upgrade"] == "string" and ups["string"]["draw"] < 1.0 and ups["string"]["nock"] < 1.0)
sx, sy = open_spot(64.0, -44.0)
place(game, sx, sy, 0.0, 0.0)
p.select("bow")
step(game, 50)


def shot_numbers():
    """Loose a fully drawn arrow: (its damage, its speed, frames the draw took, seconds until the next arrow is on the string)."""
    step(game, 60)
    inp.rmb_held = True
    inp.rmb = True
    step(game)
    inp.rmb = False
    frames = 1
    while p.draw < 1.0 and frames < 200:
        step(game)
        frames += 1
    inp.rmb_held = False
    step(game)
    arrow = game.projectiles.flying[-1]
    out = (arrow.damage, math.sqrt(arrow.vx ** 2 + arrow.vy ** 2 + arrow.vz ** 2), frames, p.nock_t)
    step(game, 30)
    return out


inv.add("arrow", 10)
plain = shot_numbers()
game.open_work()
step(game, 3)
w = game.work
check("both are on the list of what the knife can do", "bow_backing" in w.shown and "bow_string" in w.shown and w.times("bow_backing") == 0)
inv.add("hide", 1)
inv.add("tallow", 3)
check("with glue, two deer hides and tallow the backing can be made, once", w.times("bow_backing") == 1 and inv.count("hide") == 2)
w.choose(w.shown.index("bow_backing"))
step(game, 2)
shot(game, "view_bow_backing")
w.make_one()
check("it uses them up and is done to the bow he carries", p.bow_ups == {"backing"} and inv.count("hide_glue") == 0
      and inv.count("hide") == 0 and inv.count("tallow") == 1 and inv.has("bow") and game.flags.get("made_bow_backing")
      and any("backing of hide" in m for m in messages()), str(p.bow_ups))
inv.add("hide_glue", 1)
inv.add("hide", 2)
inv.add("tallow", 2)
w.refresh()
check("it cannot be done twice", w.times("bow_backing") == 0)
w.make_one()
check("trying to says so", p.bow_ups == {"backing"} and inv.count("hide_glue") == 1 and "done already" in w.info.getText(), w.info.getText())
game.close_work()
step(game, 3)
backed = shot_numbers()
check("the backed bow strikes a fifth harder, and its arrows fly faster", abs(backed[0] / plain[0] - 1.20) < 0.01
      and abs(backed[1] / plain[1] - ups["backing"]["speed"]) < 0.01 and backed[2] == plain[2],
      "damage %.1f against %.1f, %.0f m/s against %.0f" % (backed[0], plain[0], backed[1], plain[1]))
inv.remove("hide", 2)
inv.add("goat_hide", 3)
inv.add("hide", 1)
inv.add("pelt", 1)
game.open_work()
step(game, 3)
check("four hides of any kind, tallow and a fur: the string can be made", w.times("bow_string") == 1)
w.choose(w.shown.index("bow_string"))
w.make_one()
check("which uses them up", p.bow_ups == {"backing", "string"} and inv.count("goat_hide") == 0 and inv.count("hide") == 0
      and inv.count("pelt") == 0 and inv.count("tallow") == 2, "%d tallow left" % inv.count("tallow"))
game.close_work()
step(game, 3)
both = shot_numbers()
check("with the new string the bow is drawn quicker and the next arrow is on it sooner",
      abs(both[2] / plain[2] - ups["string"]["draw"]) < 0.06 and both[3] < plain[3] * 0.8 and abs(both[0] - backed[0]) < 0.01,
      "%d frames to a full draw against %d; the next arrow after %.2f s against %.2f" % (both[2], plain[2], both[3], plain[3]))
check("both show on the bow in his hands", set(p.view.bow.extra) == {"backing", "string"} and set(p.body_bow.extra) == {"backing", "string"})
p.pitch = 10.0
step(game, 20)
shot(game, "view_bow_made_better")
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
ui.select([k for k, s in enumerate(inv.slots) if s and s[0] == "bow"][0])
check("the pack says what was done to it", "backing of hide" in ui.d_stats.getText() and "reinforced string" in ui.d_stats.getText(),
      ui.d_stats.getText())
game.close_inventory()
step(game, 3)
check("saving", game.save_game("slot5"))
p.bow_ups = set()
p.bow_changed()
check("loading", game.load_game("slot5"))
p = game.player
inv = p.inventory
check("what was done to the bow is kept in a saved game", p.bow_ups == {"backing", "string"} and set(p.view.bow.extra) == {"backing", "string"})
st = {e[0]["id"]: e[1] for e in game.quests.status()}
check("the quest book knows about it", st.get("bow") == "done", str(st.get("bow")))
fresh()
check("a new game begins with a plain bow", p.bow_ups == set() and not p.view.bow.extra and not p.body_bow.extra)
# ---- Oswin tells about it
oswin = who("oswin")
game.flags["fletch_told"] = True
game.flags["trap_told"] = True
place(game, oswin.x + 1.6, oswin.y + 0.4)
face(oswin.x, oswin.y, oswin.z + 0.9)
step(game, 5)
inp.use = True
step(game, 5)
if game.dialogue.options and game.dialogue.options[0][0] != "Can a bow be made better?":
    labels = [o[0] for o in game.dialogue.options]
    if "Can a bow be made better?" not in labels:
        game.dialogue.choose(0)
labels = [o[0] for o in game.dialogue.options]
check("Oswin can be asked whether a bow can be made better", "Can a bow be made better?" in labels, str(labels))
game.dialogue.choose(labels.index("Can a bow be made better?"))
text = game.dialogue.text.getText()
check("he tells of the glue, the backing and the string", game.flags.get("bow_told") and "glue" in text and "tallow" in text and "string" in text)
game.dialogue.close()
step(game, 5)
st = {e[0]["id"]: e[1] for e in game.quests.status()}
check("which the quest book notes", st.get("bow") == "open")

# ====================================================================== the camp's tents
camp_ = world.camp
gaps = world.vegetation.grass_gaps
check("no grass grows in the tents", len(camp_.tent_floors) == 13 and all(g in gaps for g in camp_.tent_floors))  # (four tents, the pit)
inside = 0
for ox, oy, _z in ((camp_.bed_pos[0], camp_.bed_pos[1], 0), (camp_.tent2_pos[0], camp_.tent2_pos[1], 0)):
    inside += sum(1 for gx, gy, gr in camp_.tent_floors if math.hypot(gx - ox, gy - oy) < gr)
check("the gaps lie over the beds of both tents", inside >= 4, "%d" % inside)
furs = camp_.root.find("**/camp_furs")
lo, hi = furs.getTightBounds() if not furs.isEmpty() else ((0, 0, 0), (0, 0, 0))
check("furs lie under the blankets", not furs.isEmpty() and furs.node().getGeom(0).getPrimitive(0).getNumFaces() > 30
      and lo[0] < camp_.tent2_pos[0] + 1.5 and hi[0] > camp_.bed_pos[0] - 1.0 and hi[2] - camp_.pos[2] < 0.06,
      "from (%.1f, %.1f) to (%.1f, %.1f)" % (lo[0], lo[1], hi[0], hi[1]))
bx_, by_, bz_ = camp_.bed_pos
world.sky.set_hour(12.0)
place(game, cfg.CAMP_POS[0] - 1.2, cfg.CAMP_POS[1] + 1.2)
face(bx_, by_, bz_)
game.hud.show(False)
p.view.set_visible(False)
step(game, 4)
shot(game, "view_tent_inside")
t2 = camp_.tent2_door
place(game, t2[0], t2[1])
face(camp_.tent2_pos[0], camp_.tent2_pos[1], camp_.tent2_pos[2] + 0.1)
step(game, 4)
shot(game, "view_tent2_inside")
game.hud.show(True)
p.view.set_visible(True)

# ====================================================================== the flares
hs = {h.id: h for h in game.holders.all}
check("seven flare holders: by the practice target, three at the tower, three at the mine",
      set(hs) == {"camp", "tower_door", "tower_left", "tower_top", "mine_gate", "mine_1", "mine_2"}, str(sorted(hs)))
h = hs["camp"]
bx, by, bz = game.butt.pos
fx_, fy_ = game.butt.face
off = (h.x - bx) * -fy_ + (h.y - by) * fx_                 # to the side of the lane
check("the camp's flare stands by the practice target, a step to the side of it", math.hypot(h.x - bx, h.y - by) < 2.0
      and abs(off) > 1.0 and h.what == "flare" and not h.lit, "%.1f m from the target, %.1f m beside the lane" % (math.hypot(h.x - bx, h.y - by), off))
tower = world.tower
mid = tw.DOOR_COLS * tw.COL_DEG * 0.5


def beside(hh):
    a = (tower.angle_of(hh.x, hh.y) - mid + 180.0) % 360.0 - 180.0
    return a, math.hypot(hh.x - tower.cx, hh.y - tower.cy)


ar, rr = beside(hs["tower_door"])
al, rl = beside(hs["tower_left"])
door_out, _door_in = tower.door_points()
check("at the tower one flare stands at the entrance on its right, outside", 8.0 < ar < 25.0 and rr > tw.RO and hs["tower_door"].what == "flare",
      "%.0f degrees to the right of the door" % ar)
check("and one on the left, further away from it", -80.0 < al < -35.0 and rl > tw.RO and hs["tower_left"].what == "flare"
      and math.hypot(hs["tower_left"].x - door_out[0], hs["tower_left"].y - door_out[1])
      > math.hypot(hs["tower_door"].x - door_out[0], hs["tower_door"].y - door_out[1]) + 1.0, "%.0f degrees to the left" % -al)
top = hs["tower_top"]
r_post = math.hypot(top.x - tower.cx, top.y - tower.cy)
r_head = math.hypot(top.pos[0] - tower.cx, top.pos[1] - tower.cy)
check("the one on the upper floor leans outwards, its flame over the wall", top.z > tower.base + tw.FLOOR_H - 0.2 and r_head > r_post + 0.15
      and r_head > tw.RI - 0.02 and top.pos[2] > tower.base + max(tw._PARAPET) + 0.3 and top.what == "flare",
      "post %.2f m from the middle, the flare's head %.2f m, %.2f m above the floor" % (r_post, r_head, top.pos[2] - tower.base - tw.FLOOR_H))
world.sky.set_hour(22.0)
for k in ("tower_door", "tower_left", "tower_top"):
    hs[k].light()
place(game, door_out[0] + (door_out[0] - tower.cx) * 2.2, door_out[1] + (door_out[1] - tower.cy) * 2.2)
face(tower.cx, tower.cy, tower.base + 3.4)
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0
game.hud.show(False)
p.view.set_visible(False)
step(game, 6)
shot(game, "view_tower_flares")
game.hud.show(True)
p.view.set_visible(True)
for k in ("tower_door", "tower_left", "tower_top"):
    hs[k].reset()
world.sky.set_hour(12.0)
# ---- the blanket under the stair
blankets = [q for q in game.pickups.items if q.fixed_id == "tower_blanket"]
check("a blanket lies in the tower", len(blankets) == 1 and blankets[0].item == "blanket")
bl = blankets[0]
ang = tower.angle_of(bl.pos[0], bl.pos[1])
rad = math.hypot(bl.pos[0] - tower.cx, bl.pos[1] - tower.cy)
head = tower.stair_height(ang)
check("under the stair, where there is room to lie", head is not None and head > 2.0 and tw.RS < rad < tw.RI
      and abs(bl.pos[2] - phys.ground(bl.pos[0], bl.pos[1], tower.base + 0.6)) < 0.2,
      "the stair is %.1f m up there" % (head or 0.0))
place(game, bl.pos[0] + (tower.cx - bl.pos[0]) * 0.45, bl.pos[1] + (tower.cy - bl.pos[1]) * 0.45)
face(*bl.pos)
step(game, 5)
game.hud.show(False)
p.view.set_visible(False)
step(game, 2)
shot(game, "view_tower_blanket")
game.hud.show(True)
p.view.set_visible(True)
step(game, 2)
check("it can be rolled up", game.hud.prompt_text == "Roll up the blanket", repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
check("and taken", inv.count("blanket") == 1 and not [q for q in game.pickups.items if q.fixed_id == "tower_blanket"]
      and "blanket" not in stats.REGROW["items"])

# ====================================================================== the wolves
fresh()
w0, w1 = who("wolf_0"), who("wolf_1")
sx, sy = open_spot(-86.0, -14.0)
place(game, sx, sy, 270.0)
for k, wolf in enumerate((w0, w1)):
    wolf.x, wolf.y = sx + 7.0, sy + (k * 2.4 - 1.2)
    wolf.z = ter.height(wolf.x, wolf.y)
    wolf.state = "prowl"
    wolf.target = (wolf.x, wolf.y)
    wolf.health = wolf.max_health
    wolf.threat_dist = 7.0
    wolf._attack()
seen = {w0: set(), w1: set()}
bites = {w0: 0, w1: 0}
after = {w0: [], w1: []}                 # how far each wolf is from him a second and a half after a bite
since = {w0: None, w1: None}
last = {w0: w0.state, w1: w1.state}
near_t = {w0: 0.0, w1: 0.0}
hunted = True
hits = 0
for i in range(22 * 60):
    h0 = p.health
    step(game)
    if p.health < h0:
        hits += 1
    p.health = 100.0
    p.bleeding = []
    hunted = hunted and game.hunted()
    for wolf in (w0, w1):
        d = math.hypot(wolf.x - p.x, wolf.y - p.y)
        seen[wolf].add(wolf.state)
        if d < 2.6:
            near_t[wolf] += 1.0 / 60.0
        if wolf.state == "back" and last[wolf] == "bite":
            bites[wolf] += 1
            since[wolf] = 0.0
        elif since[wolf] is not None:
            since[wolf] += 1.0 / 60.0
            if since[wolf] >= 1.5:
                after[wolf].append(d)
                since[wolf] = None
        last[wolf] = wolf.state
    if w0.chase_t > 19.0:
        break
elapsed = (i + 1) / 60.0
check("a wolf that has bitten springs back, goes round the ranger and comes in again",
      all({"chase", "bite", "back", "circle"} <= seen[w_] for w_ in (w0, w1)) and all(bites[w_] >= 2 for w_ in (w0, w1)),
      "%s, bites %s in %.0f s" % ([sorted(seen[w_]) for w_ in (w0, w1)], [bites[w_] for w_ in (w0, w1)], elapsed))
check("after a bite it is out of his reach again", all(after[w_] and min(after[w_]) > 3.0 for w_ in (w0, w1)),
      "a second and a half after a bite: %s m" % [round(min(after[w_]), 1) if after[w_] else None for w_ in (w0, w1)])
check("it does not stay on him: most of the fight it is at a distance", all(near_t[w_] < elapsed * 0.45 for w_ in (w0, w1))
      and all(bites[w_] <= elapsed / 2.5 for w_ in (w0, w1)),
      "within reach for %s of %.0f s" % (["%.1f s" % near_t[w_] for w_ in (w0, w1)], elapsed))
check("their bites still find him, and he is hunted all the while", hits >= 3 and hunted, "%d bites that hurt" % hits)
shot(game, "view_wolves_circle")
# his back turned: it comes sooner
place(game, sx, sy, 270.0)
w0.x, w0.y = sx - 5.5, sy                               # (behind him: he looks east)
w0.z = ter.height(w0.x, w0.y)
w0.state = "circle"
w0.round_t = 0.0
w0.circle_t = 30.0
w0.chase_t = 0.0
w1.state = "flee"
w1.timer = 30.0
w1.x, w1.y = sx + 60.0, sy
p.yaw = 270.0
t = 0
while t < 300 and w0.state == "circle":
    step(game)
    p.yaw = math.degrees(math.atan2(-(p.x - w0.x), (p.y - w0.y))) % 360.0     # he keeps his back to it
    p.health = 100.0
    t += 1
check("with his back turned to it, it comes in at once", w0.state in ("chase", "bite") and t < 90, "after %.1f s" % (t / 60.0))
for wolf in (w0, w1):
    wolf.state = "flee"
    wolf.timer = 20.0
print("FAILS:", fails)
sys.exit(1 if fails else 0)
