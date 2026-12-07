"""The seventh round of wishes: the belt (bottle, purse, the belt pouch, nothing of it to be dropped),
a bottle of six drinks, a pipe that brings no stamina and can be seen, the practice target, the stew
with water, people who do not stare, Mira's flute and the pot at the camp in the evening, the river
from a hole in the glacier, the wider map, the tree line, crafting with the knife (rope, the Paiute
trap), fire places that leave charcoal and fall apart, the pot hung over the fire."""
import math
import sys

import numpy as np
from harness import place, shot, start, step

from game import config as cfg
from game import mapui, stats
from game.invui import BELT0, BELT_UI, QUICK0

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
    for i in range(300):
        a = i * 2.39996
        r = 1.5 * math.sqrt(i)
        x, y = x0 + math.cos(a) * r, y0 + math.sin(a) * r
        gx, gy = ter.gradient(x, y)
        if (math.hypot(gx, gy) < 0.15 and ter.height(x, y) > 1.0 and not ter.in_river(x, y)
                and not any(math.hypot(c.x - x, c.y - y) < c.r + 4.0 for c in phys.nearby(x, y, 6.0))):
            return x, y
    return x0, y0


quiet()
stats.BEAR["notice"] = 0.0
world.sky.set_hour(12.0)

# ====================================================================== the belt
check("the water bottle hangs on the belt with knife, flint and pipe", stats.BELT == ("knife", "firestriker", "pipe", "bottle")
      and all(inv.belt[k] for k in stats.BELT) and not any(s and s[0] == "bottle" for s in inv.slots))
check("it holds six drinks", stats.WATER["bottle_drinks"] == 6 and p.bottle == 6)
in_pack = sorted(s[0] for s in inv.slots if s)
check("so only five things of what he sets out with lie in the pack (the arrows are in the quiver)",
      in_pack == ["apple", "axe", "bow", "bread", "flare"] and inv.free_slots() == 25, str(in_pack))
game.give("coin", 31)
check("silver goes into the purse on the belt, not into the pack", inv.coins == 31 and inv.count("coin") == 31
      and inv.free_slots() == 25 and not any(s and s[0] == "coin" for s in inv.slots))
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
check("the pack screen shows the belt: knife, flint, pipe, bottle and purse", [ui.entry(BELT0 + k)[0] for k in range(5)]
      == ["knife", "firestriker", "pipe", "bottle", "coin"] and ui.entry(BELT0 + 4)[1] == 31 and BELT_UI[-1] == "coin")
for k, name in enumerate(BELT_UI):
    ui.select(BELT0 + k)
    game.hud.clear_messages()
    ui.drop()
    ok = (inv.coins == 31 if name == "coin" else inv.belt[name]) and str(ui.b_drop["state"]) == "disabled" \
        and any("belt" in m for m in messages())
    check("what is on the belt cannot be dropped: the %s" % ("purse" if name == "coin" else name), ok)
check("nothing was dropped", not [q for q in game.pickups.items if q.fixed_id is None])
# ---- two things at hand
game.give("bandage", 3)
game.give("roast_meat", 2)
game.give("raw_meat", 1)
ui.refresh()
i = [k for k, s in enumerate(inv.slots) if s and s[0] == "bandage"][0]
ui.select(i)
labels = [b["text"] for b in ui.b_more if not b.isHidden()]
check("something to eat or a remedy can be put into the belt pouch: two places, with a key each",
      labels == ["Belt pouch: 9", "Belt pouch: 0"] and stats.QUICK_SLOTS == 2
      and ("quick1", "Belt pouch: first thing", "9") in cfg.ACTIONS and ("quick2", "Belt pouch: second thing", "0") in cfg.ACTIONS, str(labels))
ui.more(0)
i = [k for k, s in enumerate(inv.slots) if s and s[0] == "roast_meat"][0]
ui.select(i)
ui.more(1)
check("the things move from the pack to the belt", inv.quick == [["bandage", 3], ["roast_meat", 2]]
      and not any(s and s[0] in ("bandage", "roast_meat") for s in inv.slots) and inv.count("bandage") == 3)
i = [k for k, s in enumerate(inv.slots) if s and s[0] == "axe"][0]
ui.select(i)
check("an axe cannot be put there", not [b for b in ui.b_more if not b.isHidden()])
ui.select(QUICK0)
labels = [b["text"] for b in ui.b_more if not b.isHidden()]
ui.more(1)
check("the two can change places", labels == ["Into the pack", "Change places"]
      and inv.quick == [["roast_meat", 2], ["bandage", 3]], str(inv.quick))
ui.select(QUICK0)
ui.drop()
check("what is at hand cannot be dropped either", inv.quick[0] == ["roast_meat", 2])
ui.more(0)
check("but it can go back into the pack", inv.quick[0] is None and inv.count("roast_meat") == 2)
i = [k for k, s in enumerate(inv.slots) if s and s[0] == "roast_meat"][0]
ui.select(i)
ui.more(0)
step(game, 2)
shot(game, "view_belt")
game.close_inventory()
step(game, 3)
p.health = 50.0
p.healing = []
game.key_down("0")
game.key_up("0")
step(game, 5)
check("the key of the second place uses the bandage without opening the pack", inv.quick[1] == ["bandage", 2]
      and p.pending_heal() > 30.0, "%s, %.0f health to come" % (inv.quick[1], p.pending_heal()))
slots = [(s_["key"], s_["item"], s_["count"]) for s_ in game.hud.slots[-2:]]
check("the HUD shows both places with their keys", slots == [("9", "roast_meat", "2"), ("0", "bandage", "2")], str(slots))
game.give("bandage", 1)
check("more of what is at hand goes to what is at hand", inv.quick[1] == ["bandage", 3])
inv.remove("bandage", 3)
game.key_down("0")
game.key_up("0")
step(game, 3)
check("an empty place says so", any("belt pouch is empty" in m for m in messages()), str(messages()[:1]))
# ---- silver in a trade, and in a saved game
garrick = who("garrick")
game.open_trade("garrick")
step(game, 3)
ex = game.exchange
mine = [i for i, _c in ex.mine]
check("the purse, the bottle and what is at hand are not offered to a trader", not ({"coin", "bottle", "knife", "roast_meat"} & set(mine)),
      str(mine))
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "whetstone"][0])
cost = ex.cost()
ex.accept()
step(game, 3)
check("a trade is paid out of the purse", cost == 12 and inv.coins == 31 - 12 and inv.has("whetstone") and inv.quick[0] == ["roast_meat", 2],
      "paid %d, %d silver left" % (cost, inv.coins))
check("saving", game.save_game("slot3"))
inv.coins = 0
inv.quick = [None, None]
check("loading", game.load_game("slot3"))
p = game.player
inv = p.inventory
check("purse and what is at hand are kept in a saved game", inv.coins == 19 and inv.quick[0] == ["roast_meat", 2] and inv.belt["bottle"])
from game.inventory import Inventory
old = Inventory()
old.from_save(dict(slots=[["knife", 1], ["bottle", 1], ["coin", 40], ["axe", 1]], belt=["pipe"]))
check("in a game saved when bottle and silver still lay in the pack, they move to the belt",
      old.belt["bottle"] and old.belt["knife"] and old.coins == 40 and [s[0] for s in old.slots if s] == ["axe"])

# ====================================================================== the pipe
fresh()
world.sky.set_hour(12.0)
sx, sy = open_spot(64.0, -44.0)
place(game, sx, sy, 0.0, 0.0)
p.select("pipe")
step(game, 60)
from game.viewmodel import PIPE_BOWL
bowl = PIPE_BOWL["low"]
below = -bowl[2] / bowl[1]
check("the pipe is held where the ranger sees it", below < math.tan(math.radians(22.0)) and abs(bowl[0] / bowl[1]) < 0.6,
      "%.0f degrees below the middle of the view" % math.degrees(math.atan(below)))
check("no glow while it only rests in the hand", p.view.ember.isHidden())
shot(game, "view_pipe")
p.stamina = 50.0
p.stamina_delay = 99.0
p.buffs = {}
inp.lmb = True
step(game, 3)
inp.lmb = False
n = int(3.2 * 60)
glow = 0.0
seen = False
for k in range(int(n * 0.5)):
    step(game)
    glow = max(glow, p.view.pipe_glow)
    seen = seen or not p.view.ember.isHidden()
shot(game, "view_pipe_draw")
check("at a draw the tobacco glows", glow > 0.9 and seen, "glow %.2f" % glow)
soft = game.effects.soft
alive0 = int((soft.life > 0.0).sum())
step(game, int(n * 0.35))
alive1 = int((soft.life > 0.0).sum())
shot(game, "view_pipe_smoke")
check("and the smoke he blows out can be seen", alive1 >= alive0 + 5 and p.view.ember.isHidden(), "%d puffs of smoke in the air" % (alive1 - alive0))
step(game, 80)
jump = 0.0
for k in range(stats.PIPE["draws"]):
    p.stamina = 50.0
    inp.lmb = True
    step(game, 3)
    inp.lmb = False
    for _ in range(n + 10):
        s0 = p.stamina
        step(game)
        jump = max(jump, p.stamina - s0)        # (breath comes back as it does when he stands: never at a bound)
check("the pipe brings no stamina back, however long he smokes", jump < 1.0 and not p.buffs
      and "stamina" not in stats.PIPE and "content" not in stats.PIPE, "the most in one moment: %.2f, %s" % (jump, p.buffs))
p.select("fist")
step(game, 30)

# ====================================================================== the camp
cx, cy = cfg.CAMP_POS
oswin = who("oswin")
garrick = who("garrick")
mira = who("mira")
world.sky.set_hour(11.0)
place(game, oswin.x + 1.6, oswin.y + 1.2)
looks = []
for k in range(180):
    step(game)
    looks.append(abs(oswin.body.look_h))
check("Oswin does not look up from his work when the ranger stands by", max(looks) < 1.0 and oswin.body.action == "carve",
      "%.1f degrees, %s" % (max(looks), oswin.body.action))
place(game, garrick.x + 1.5, garrick.y + 1.0)
yaw0 = garrick.yaw
looks = []
moved = 0.0
for k in range(240):
    gx0, gy0 = garrick.x, garrick.y
    step(game)
    looks.append(abs(garrick.body.look_h))
    moved += math.hypot(garrick.x - gx0, garrick.y - gy0)
    if k % 30 == 0:
        place(game, garrick.x + 1.5, garrick.y + 1.0)
check("nor does Garrick stare at him: he goes about his day", max(looks) < 1.0, "head turned %.1f degrees at the most, walked %.1f m" % (max(looks), moved))
place(game, garrick.x + 1.4, garrick.y + 0.6)
face(garrick.x, garrick.y, garrick.z + 1.4)
step(game, 5)
inp.use = True
step(game, 40)
turn = abs((math.degrees(math.atan2(-(p.x - garrick.x), p.y - garrick.y)) - garrick.yaw + 180.0) % 360.0 - 180.0)
check("spoken to, he turns to the ranger", game.state == "dialogue" and turn < 25.0, "%.0f degrees off" % turn)
game.dialogue.close()
step(game, 5)
place(game, oswin.x + 1.4, oswin.y + 1.0)
face(oswin.x, oswin.y, oswin.z + 1.0)
step(game, 5)
inp.use = True
step(game, 60)
check("and so does Oswin: he looks at who talks to him", game.state == "dialogue" and abs(oswin.body.look_h) > 10.0,
      "%.0f degrees" % oswin.body.look_h)
labels = [o[0] for o in game.dialogue.options]
if "You were a ranger?" in labels:
    game.dialogue.choose(labels.index("You were a ranger?"))
    labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose(labels.index("Can you show me how arrows are made?"))
labels = [o[0] for o in game.dialogue.options]
check("he tells how arrows are made with the knife, and then knows about traps", game.flags.get("fletch_told")
      and "How do I catch small game?" in labels, str(labels))
game.dialogue.choose(labels.index("How do I catch small game?"))
check("the Paiute trap, he calls it", game.flags.get("trap_told") and "Paiute" in game.dialogue.text.getText())
game.dialogue.close()
step(game, 5)
st = {e[0]["id"]: e[1] for e in game.quests.status()}
check("the quest book has a page for it", st.get("trap") == "open" and st.get("fletch") == "open", str(st))
# ---- his pipe
world.sky.set_hour(19.3)
place(game, oswin.x + 7.0, oswin.y - 7.0)
step(game, 60)
from panda3d.core import LPoint3f
oswin.carve_t = 0.38 * 7.0
step(game, 2)
oswin.carve_t = 0.38 * 7.0
step(game, 1)
bowl = oswin.pipe.getPos(game.render)
mouth = oswin.node.getMat(game.render).xformPoint(LPoint3f(0.0, 0.10, 1.12))
stem = oswin.pipe.getMat(game.render).xformVec(LPoint3f(0.0, -1.0, 0.0) - LPoint3f(0, 0, 0))
to_mouth = mouth - bowl
aim = stem.dot(to_mouth) / (stem.length() * to_mouth.length())
up = oswin.pipe.getMat(game.render).xformVec(LPoint3f(0.0, 0.0, 1.0) - LPoint3f(0, 0, 0))
check("in the evening Oswin holds his pipe by the bowl, the stem to his mouth", oswin.in_hand == "pipe" and to_mouth.length() < 0.30 and aim > 0.75
      and up[2] / up.length() > 0.5, "bowl %.2f m from his mouth, stem pointing at it within %.0f degrees, bowl %.0f degrees from upright" % (
          to_mouth.length(), math.degrees(math.acos(max(-1.0, min(1.0, aim)))), math.degrees(math.acos(max(-1.0, min(1.0, up[2] / up.length()))))))
alive0 = int((soft.life > 0.0).sum())
for k in range(7 * 60):
    step(game)
alive1 = int((soft.life > 0.0).sum())
check("and his smoke can be seen", alive1 - alive0 >= 6 or alive1 >= 10, "%d puffs in the air" % alive1)
fx, fy = -math.sin(math.radians(oswin.yaw)), math.cos(math.radians(oswin.yaw))
place(game, oswin.x + fx * 2.2 + fy * 0.8, oswin.y + fy * 2.2 - fx * 0.8)
face(oswin.x, oswin.y, oswin.z + 1.0)
game.hud.show(False)
p.view.set_visible(False)
step(game, 3)
shot(game, "view_oswin_pipe")
game.hud.show(True)
p.view.set_visible(True)
# ---- Mira's flute, and the pot over the fire
camp_fire = world.fires[0]
world.sky.set_hour(12.0)
step(game, 5)
check("at noon no pot hangs over Garrick's fire", camp_fire.pot is None)
world.sky.set_hour(19.6)
mira.snap()
game.sound.log.clear()
place(game, mira.x + 6.0, mira.y - 6.0)
acts = set()
for k in range(20 * 60):
    step(game)
    acts.add(mira.body.action)
played = [n for n, _s, _p in game.sound.log if n == "flute"]
check("in the evening Mira sits by the fire and plays her flute", mira.where == "camp" and acts == {"flute"} and mira.has_flute
      and len(played) >= 1, "%d times a few bars in 20 s, action %s" % (len(played), acts))
check("and a pot hangs over the fire", camp_fire.pot == "camp" and camp_fire.pot_np is not None and not camp_fire.pot_np.isHidden())
fx, fy = -math.sin(math.radians(mira.yaw)), math.cos(math.radians(mira.yaw))
place(game, mira.x + fx * 2.0 + fy * 1.0, mira.y + fy * 2.0 - fx * 1.0)
face(mira.x, mira.y, mira.z + 0.95)
game.hud.show(False)
p.view.set_visible(False)
step(game, 3)
shot(game, "view_mira_flute")
game.hud.show(True)
p.view.set_visible(True)
tip = mira.flute.getPos(game.render)
lips = mira.node.getMat(game.render).xformPoint(LPoint3f(0.0, 0.10, 1.10 * mira.size if hasattr(mira, "size") else 1.10))
check("the flute is at her lips", (tip - lips).length() < 0.30, "its mouth end %.2f m from her lips" % (tip - lips).length())
place(game, mira.x + 1.5, mira.y + 0.8)
face(mira.x, mira.y, mira.z + 0.9)
step(game, 5)
inp.use = True
step(game, 20)
check("spoken to, she lowers it", game.state == "dialogue" and not mira.has_flute and mira.body.action == "talk")
game.dialogue.close()
step(game, 5)
world.sky.set_hour(23.5)
mira.snap()
step(game, 10)
check("when she sleeps the pot is gone and the flute is silent", camp_fire.pot is None and mira.away)
# ---- the practice target
world.sky.set_hour(13.0)
butt = game.butt
bx, by, bz = butt.pos
fx, fy = butt.face
free_lane = all(not any(math.hypot(c.x - (bx + fx * s), c.y - (by + fy * s)) < c.r + 0.5 for c in phys.nearby(bx + fx * s, by + fy * s, 2.0)
                        if c is not butt.collider) for s in range(2, 19))
check("a practice target stands at the camp, with a free lane to shoot along", 8.0 < math.hypot(bx - cx, by - cy) < 18.0 and free_lane
      and abs(bz - ter.height(bx, by) - 1.2) < 0.05, "%.0f m from the fire" % math.hypot(bx - cx, by - cy))
from game.player import arrow_speed


def shoot(side, up):
    aim = (bx - fy * side, by + fx * side, bz + up)
    sp = arrow_speed(1.0)
    drop = 0.5 * 9.81 * (12.0 / sp) ** 2
    game.hud.clear_messages()
    game.projectiles.shoot((aim[0] + fx * 12.0, aim[1] + fy * 12.0, aim[2] + drop), (-fx, -fy, 0.0), sp, 30.0, p)
    for _ in range(40):
        step(game)
        if not game.projectiles.flying:
            break
    return messages()[:1]


place(game, bx + fx * 13.0, by + fy * 13.0)
said = [shoot(0.0, 0.0), shoot(0.0, 0.12), shoot(0.22, 0.0), shoot(0.1, 0.30)]
check("the game calls every hit: the ring, the points and the distance",
      [s[0].split("  ")[0] if s else "" for s in said] == ["The gold!", "Red:", "Blue:", "Black:"]
      and "10 points, from 12 m" in said[0][0] and game.flags.get("target_gold") and butt.best == 10, str(said))
stuck = [q for q in game.pickups.items if q.stuck]
check("straw breaks no arrow: all four stick in it", len(stuck) == 4)
check("an arrow that goes wide flies on", shoot(0.7, 0.0) == [] and len([q for q in game.pickups.items if q.stuck]) <= 5)
place(game, bx + fx * 1.6, by + fy * 1.6)
face(bx, by, bz)
step(game, 5)
shot(game, "view_target")
n0 = inv.count("arrow")
t0 = len([q for q in game.pickups.items if q.stuck and math.hypot(q.pos[0] - bx, q.pos[1] - by) < 1.0])
for k in range(8):
    if "arrow" in game.hud.prompt_text.lower():
        inp.use = True
    step(game, 6)
check("and can be pulled out again", inv.count("arrow") >= n0 + 3 and t0 == 4, "%d arrows back, prompt %r" % (inv.count("arrow") - n0, game.hud.prompt_text))
h = [c.health for c in (garrick, oswin)]
check("nobody at the camp stands in the lane", all(abs((c.x - bx) * (-fy) + (c.y - by) * fx) > 1.5 or (c.x - bx) * fx + (c.y - by) * fy < 0.0
                                                    or (c.x - bx) * fx + (c.y - by) * fy > 18.0 for c in (garrick, oswin, mira)) and h == [garrick.health, oswin.health])

# ====================================================================== crafting
fresh()
world.sky.set_hour(12.0)
sx, sy = open_spot(-86.0, -14.0)
place(game, sx, sy, 0.0, -20.0)
for item, n in (("pelt", 1), ("hide", 20), ("bear_hide", 1), ("wolf_pelt", 1), ("wood", 9), ("feather", 2), ("resin", 2),
                ("raw_meat", 2), ("carrot", 3), ("bread", 1)):
    game.give(item, n)
game.open_inventory()
step(game, 3)
ui = game.inventory_ui
ui.select(BELT0)
labels = [b["text"] for b in ui.b_more if not b.isHidden()]
check("the knife in the pack has an extra button: Craft", ui.entry(BELT0)[0] == "knife" and labels == ["Craft"], str(labels))
ui.more(0)
step(game, 3)
w = game.work
check("it opens the crafting, which is not the cooking list", game.state == "work" and w.is_open and not game.craft.is_open
      and not game.inventory_ui.is_open)
shown = w.shown
check("arrows, ropes, the trap and its bait are crafted there", {"arrows", "fire_arrow", "rope_pelt", "rope_hide", "rope_bear", "trap", "meat_bait"} <= set(shown)
      and all(stats.RECIPES[k]["where"] == "craft" for k in shown) and not ({"roast_meat", "stew"} & set(shown)), str(shown))
check("what is cooked is not: that list holds fire and pot only",
      set(game.craft.known()) == {"roast_meat", "roast_fish", "roast_acorn", "hide_glue"})
check("a remedy the ranger has not learned is shown, but cannot be made", "bandage" in shown and not w.knows("bandage") and w.times("bandage") == 0)
w.choose(shown.index("arrows"))
step(game, 2)
shot(game, "view_crafting")
n0 = inv.count("arrow")
w.make_one()
check("arrows on the way: a branch, a feather and resin make three", inv.count("arrow") == n0 + 3 and inv.count("wood") == 8
      and game.flags.get("made_arrows"))


def ropes(recipe, times=1):
    n0 = inv.count("rope")
    w.choose(w.shown.index(recipe))
    for _ in range(times):
        w.make_one()
    return inv.count("rope") - n0


check("a rabbit pelt gives one rope", ropes("rope_pelt") == 1 and inv.count("pelt") == 0)
got = [ropes("rope_hide") for _ in range(20)]
check("a deer hide two or three", set(got) == {2, 3} and inv.count("hide") == 0, str(sorted(set(got))))
check("a bear hide eight", ropes("rope_bear") == 8 and inv.count("bear_hide") == 0)
check("the bigger the hide, the more rope", stats.RECIPES["rope_pelt"]["gives"][1] < stats.RECIPES["rope_hide"]["gives"][1][0]
      <= stats.RECIPES["rope_wolf"]["gives"][1] < stats.RECIPES["rope_bear"]["gives"][1])
inv.remove("rope", inv.count("rope") - 2)
w.choose(w.shown.index("trap"))
w.make_one()
check("rope and wood make a Paiute trap", inv.count("trap") == 1 and inv.count("rope") == 0 and inv.count("wood") == 5
      and stats.RECIPES["trap"]["needs"] == dict(rope=2, wood=3) and stats.ITEMS["trap"]["name"] == "Paiute trap")
w.choose(w.shown.index("meat_bait"))
w.make_one()
check("half a piece of raw meat baits it for a fox: one piece makes two baits", inv.count("meat_bait") == 2 and inv.count("raw_meat") == 1)
game.key_down("c")
game.key_up("c")
step(game, 3)
check("the key closes it again", game.state == "play")
game.key_down("c")
game.key_up("c")
step(game, 3)
check("away from a fire that key opens the crafting too", game.state == "work")
game.close_work()
step(game, 3)

# ====================================================================== the trap
check("the trap is set up from the pack", p.use_item("trap") and len(game.traps.all) == 1 and not inv.has("trap")
      and game.flags.get("trap_set"))
t = game.traps.all[0]
step(game, 5)
face(*t.focus())
step(game, 5)
check("it stands before the ranger and wants bait", game.hud.prompt_text == "Bait the trap" and t.state == "empty" and t.uses == 4
      and math.hypot(t.pos[0] - p.x, t.pos[1] - p.y) < 1.6, repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
labels = [o[0] for o in game.dialogue.options]
check("a carrot for rabbits, bread for ducks, meat for a fox", game.state == "dialogue"
      and labels == ["Bait it with a carrot  (rabbits)", "Bait it with bread  (ducks)", "Bait it with meat  (a fox)",
                     "Take the trap up.", "Leave it."] and stats.TRAP["baits"] == dict(carrot="rabbit", bread="duck", meat_bait="fox"),
      str(labels))
game.dialogue.choose(0)
step(game, 5)
shot(game, "view_trap")
check("baited with a carrot", t.state == "baited" and t.bait == "carrot" and inv.count("carrot") == 2 and t.wait > 60.0)
w0 = t.wait
step(game, 180)
check("nothing comes while the ranger stands by", t.wait == w0 and t.state == "baited")
x0, y0 = p.x, p.y
stats.TRAP["chance"] = 1.0
stats.TRAP["wary"] = {}
place(game, x0 - 45.0, y0)
n = 0
while t.state == "baited" and n < 260:
    step(game, 60)
    n += 1
check("when he is well away, a rabbit comes and the stone falls", t.state == "caught" and t.catch == "rabbit" and t.uses == 3
      and stats.TRAP["wait"][0] - 2 <= n <= stats.TRAP["wait"][1] + 2, "after %d s: %s" % (n, t.state))
game.hud.clear_messages()
place(game, x0, y0)
face(*t.focus())
step(game, 10)
shot(game, "view_trap_caught")
check("back at it, he is told, and finds the rabbit", game.hud.prompt_text == "Take the rabbit from the trap"
      and any("trap has fallen" in m for m in messages()), repr(game.hud.prompt_text))
m0, p0 = inv.count("raw_meat"), inv.count("pelt")
inp.use = True
step(game, 5)
check("which gives meat and a pelt", inv.count("raw_meat") == m0 + 1 and inv.count("pelt") == p0 + 1 and t.state == "fallen"
      and game.flags.get("trap_caught"))
inp.use = True
step(game, 5)
labels = [o[0] for o in game.dialogue.options]
check("the fallen trap can be set up again where it stands", any(l.startswith("Set it up again and bait it with a carrot") for l in labels)
      and "Take the trap up." in labels, str(labels))
game.dialogue.choose(labels.index("Take the trap up."))
step(game, 5)
check("or be taken along: it has three falls left", inv.count("trap3") == 1 and not game.traps.all
      and stats.ITEMS["trap3"]["uses"] == 3)
# ---- a fox, a miss, and the fourth fall
p.use_item("trap3")
t = game.traps.all[0]
t.set_bait("meat_bait")
stats.TRAP["chance"] = 0.0
game.traps.sleep(400.0)
check("not every time is something caught: the bait is gone and the stone has fallen for nothing", t.state == "fallen" and t.catch is None
      and t.uses == 2 and t.bait is None)
stats.TRAP["chance"] = 1.0
stats.TRAP["wary"] = {}
t.set_bait("meat_bait")
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
p = game.player
inv = p.inventory
t = game.traps.all[0]
check("a trap that stands baited is kept in a saved game", t.state == "baited" and t.bait == "meat_bait" and t.uses == 2)
game.traps.sleep(400.0)
check("meat catches a fox, while the ranger sleeps", t.state == "caught" and t.catch == "fox" and t.uses == 1)
place(game, t.pos[0] - 1.2, t.pos[1])
face(*t.focus())
step(game, 5)
inp.use = True
step(game, 5)
check("a fox gives a pelt, which the hunter pays for", inv.count("fox_pelt") == 1 and stats.ITEMS["fox_pelt"]["kind"] == "loot")
game.give("carrot", 1)
t.set_bait("carrot")
game.traps.sleep(400.0)
t.interact(game)
check("after the fourth fall the trap is worn out", t.uses == 0 and t.state == "fallen" and t.prompt(game) == "Take what is left of the trap")
w0 = inv.count("wood")
t.interact(game)
check("what is left of it is a stick for the fire", not game.traps.all and inv.count("wood") == w0 + 1 and not any(
    s and s[0].startswith("trap") for s in inv.slots))
# ---- ducks keep to the water; nothing comes near the camp
game.give("trap", 1)
game.give("bread", 2)
lx, ly = cfg.LAKE_CENTER
r = 30.0
while r < 90.0 and ter.height(lx - r, ly) < 0.6:
    r += 0.5
place(game, lx - r - 2.5, ly, 270.0, -20.0)
ok = p.use_item("trap")
t = game.traps.all[-1] if ok else None
if t is not None:
    t.set_bait("bread")
check("bread by the lake brings a duck", ok and t.near_water() and t.will_come(), "set %s" % ok)
if t is not None:
    game.traps.sleep(400.0)
    check("which it catches", t.state == "caught" and t.catch == "duck" and dict(stats.TRAP["catch"]["duck"]).get("feather") == 3)
    game.traps.take_up(t)
game.give("trap", 1)
sx2, sy2 = open_spot(-70.0, -30.0)
place(game, sx2, sy2, 0.0, -20.0)
p.use_item("trap")
t = game.traps.all[-1]
t.set_bait("bread")
check("far from the water no duck finds it", not t.near_water() and not t.will_come() and "ducks keep to the water" in t.place_word())
game.traps.take_up(t)
place(game, cx + 11.0, cy + 1.0, 0.0, -20.0)
ok = p.use_item([s[0] for s in inv.slots if s and s[0].startswith("trap")][0])
t = game.traps.all[-1] if ok else None
check("and near the camp nothing comes at all", ok and t.near_people() and any("too many people" in m.lower() for m in messages()))
if t is not None:
    game.traps.take_up(t)

# ====================================================================== fires and the pot
fresh()
world.sky.set_hour(12.0)
check("the ranger's stew takes a drink of water now", stats.RECIPES["ranger_stew"]["needs"] == dict(water=1, raw_meat=2, carrot=2, wild_garlic=1))
patch = [q for q in game.pickups.items if q.item == "yarrow" and q.fixed_id]
q0 = patch[0]
place(game, q0.pos[0], q0.pos[1] - 1.5, 0.0, -20.0)
game.give("wood", 8)
game.give("pot", 1)
game.give("raw_meat", 4)
game.give("carrot", 4)
game.give("wild_garlic", 2)
game.learn("ranger_stew")
near0 = [q for q in game.pickups.items if q.fixed_id and math.hypot(q.pos[0] - p.x, q.pos[1] - (p.y + 1.5)) < stats.FIRE["bare"]]
ok = p.use_item("wood")
step(game, 3)
fire = game.own_fires[0] if game.own_fires else None
near1 = [q for q in game.pickups.items if q.fixed_id and math.hypot(q.pos[0] - fire.pos[0], q.pos[1] - fire.pos[1]) < stats.FIRE["bare"]]
check("where a fire is laid the plants are gone", ok and len(near0) >= 1 and not near1, "%d plants stood there" % len(near0))
spots = [(f.pos[0], f.pos[1]) for f in game.own_fires]
check("and so is the grass: the place is bare", game.fire_place_near(fire.pos[0], fire.pos[1]) and len(spots) == 1)
game.light_fire(fire)
step(game, 30)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.3)
step(game, 5)
shot(game, "view_fire_bare")
check("the fire offers cooking", game.hud.prompt_text == "Cook at the fire", repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
check("at a click on cook the pot is hung over the fire and the list opens", game.state == "craft" and fire.pot == "own" and not inv.has("pot")
      and fire.pot_np is not None and not fire.pot_np.isHidden() and any("hang the pot" in m for m in messages()))
keys = game.craft.shown
ok_, why = game.craft.can("ranger_stew")
b0 = p.bottle
game.craft.make(keys.index("ranger_stew"))
check("the stew is cooked in it, and takes water from the bottle", ok_ and inv.count("ranger_stew") == 1 and p.bottle == b0 - 1, why)
game.close_craft()
step(game, 10)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 5)
shot(game, "view_fire_pot")
check("afterwards the pot still hangs there and has to be taken down", fire.pot == "own" and not inv.has("pot")
      and game.hud.prompt_text.startswith("Take the pot down") and "C: cook" in game.hud.prompt_text, repr(game.hud.prompt_text))
game.key_down("c")
game.key_up("c")
step(game, 5)
check("or the ranger cooks again with the cooking key", game.state == "craft" and fire.pot == "own")
game.close_craft()
step(game, 5)
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
p = game.player
inv = p.inventory
fire = game.own_fires[0]
check("the pot over the fire is kept in a saved game", fire.pot == "own" and fire.lit and not inv.has("pot"))
place(game, fire.pos[0], fire.pos[1] - 1.5)
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.4)
step(game, 5)
inp.use = True
step(game, 5)
check("taken down, it is back in the pack", fire.pot is None and inv.has("pot") and game.hud.prompt_text == "Cook at the fire")
# ---- putting it out
inp.use = True
step(game, 5)
check("(cooking again hangs it up again)", fire.pot == "own" and game.state == "craft")
b0 = p.bottle
fuel = fire.fuel
game.craft.douse()
step(game, 10)
left = [q for q in game.pickups.items if q.item == "wood" and q.fixed_id is None and math.hypot(q.pos[0] - fire.pos[0], q.pos[1] - fire.pos[1]) < 0.6]
check("the fire can be put out with a drink of water", game.state == "play" and not fire.lit and p.bottle == b0 - 1 and game.flags.get("doused"),
      "bottle %d -> %d" % (b0, p.bottle))
check("it leaves charcoal behind", not fire.coal_np.isHidden() and fire.wood_np.isHidden() and fire.fuel == 0.0)
check("and, put out with wood enough still on it, one piece that can be picked up again", len(left) == 1 and fuel >= stats.FIRE["left_wood_from"],
      "%d piece(s), there was wood for %.0f s" % (len(left), fuel))
face(fire.pos[0], fire.pos[1], fire.pos[2] + 0.2)
step(game, 5)
shot(game, "view_fire_cold")
check("his pot still hangs over the cold ashes, to be taken down", game.hud.prompt_text == "Take the pot down", repr(game.hud.prompt_text))
inp.use = True
step(game, 5)
p.bottle = 0
game.light_fire(fire) if fire.fuel > 0 else None
game.give("wood", 3)
fire.add_wood(3)
game.light_fire(fire)
step(game, 5)
check("without water it cannot be put out", fire.lit and not game.douse_fire(fire) and fire.lit)
# ---- burnt down by itself: sometimes a piece is left, never more than one
counts = []
for k in range(40):
    for q in [q for q in game.pickups.items if q.item == "wood" and q.fixed_id is None]:
        game.pickups.remove(q)
    game._fire_went_out(fire, 0.0)
    counts.append(len([q for q in game.pickups.items if q.item == "wood" and q.fixed_id is None]))
check("a fire that burns down by itself leaves a piece of wood here and there, never more than one",
      set(counts) == {0, 1} and 6 <= sum(counts) <= 24, "%d times in 40" % sum(counts))
fire.fuel = 0.4
step(game, 40)
check("burnt down, it is a cold fire place with charcoal", not fire.lit and not fire.coal_np.isHidden())
n_fires = len(world.fires)
step(game, 60)
fire.cold_t = stats.FIRE["remains_seconds"] - 0.5
step(game, 60)
check("after some time it falls apart, but not under the ranger's eyes", fire in game.own_fires)
place(game, fire.pos[0] + 30.0, fire.pos[1])
step(game, 10)
check("when he is away it is gone, and the grass grows there again", fire not in game.own_fires and len(world.fires) == n_fires - 1
      and not game.fire_place_near(fire.pos[0], fire.pos[1]))
# a laid fire that was never lit stays; a kept fire cannot be put out
game.give("wood", 3)
sx3, sy3 = open_spot(-70.0, -30.0)
place(game, sx3, sy3, 0.0, -20.0)
p.use_item("wood")
step(game, 3)
f2 = game.own_fires[-1]
f2.cold_t = 9999.0
place(game, sx3 + 30.0, sy3)
step(game, 30)
check("wood laid ready and never lit stays where it is", f2 in game.own_fires)
check("Garrick's fire cannot be put out", world.fires[0].kept and game.douse_fire(world.fires[0]) and world.fires[0].lit)

# ====================================================================== the land
fresh()
world.sky.set_hour(12.0)
up = ter.river["sections"][0]
nx_ = -(np.gradient(up["y"]))
ny_ = np.gradient(up["x"])
nn = np.hypot(nx_, ny_)
nx_, ny_ = nx_ / nn, ny_ / nn
worst = -9.0
for k in range(2, len(up["x"]) - 2):
    for off in (-0.7, -0.35, 0.0, 0.35, 0.7):
        x, y = float(up["x"][k] + nx_[k] * off), float(up["y"][k] + ny_[k] * off)
        worst = max(worst, ter.height(x, y) - float(up["z"][k]))
check("the river's upper course runs in a bed deeper than its water all the way: no land shows through it", worst < -0.05,
      "the land comes within %.2f m of the water's surface at the most" % -worst)
steps_ = np.diff(up["z"])
check("it is one stream from the glacier to the ford, always downhill", float(steps_.max()) <= 1e-6 and up["half"] >= 0.8
      and len(up["x"]) > 100, "falls %.0f m" % (up["z"][0] - up["z"][-1]))
lm = world.landmarks
sxr, syr, szr = ter.river["source"]
g = ter.glacier
check("the water comes out of a hole in the glacier's foot", math.hypot(lm.ice_mouth[0] - sxr, lm.ice_mouth[1] - syr) < 0.1
      and math.hypot(sxr - g["snout"][0], syr - g["snout"][1]) < 8.0 and ter.ice_at(sxr + (up["x"][0] - up["x"][4]) * 1.2, syr + (up["y"][0] - up["y"][4]) * 1.2) > 0.2)
from PIL import Image
vx, vy = float(up["x"][6] - up["x"][0]), float(up["y"][6] - up["y"][0])
vn = math.hypot(vx, vy)
vx, vy = vx / vn, vy / vn
px_, py_ = sxr + vx * 5.5, syr + vy * 5.5
place(game, px_, py_)
p.z = ter.height(px_, py_)
face(sxr - vx * 1.0, syr - vy * 1.0, szr + 0.75)
game.hud.show(False)
p.view.set_visible(False)
step(game, 6)
im = Image.open(shot(game, "view_glacier_mouth")).convert("L")
game.hud.show(True)
p.view.set_visible(True)
wd, ht = im.size
hole = list(im.crop((wd // 2 - 30, ht // 2 - 40, wd // 2 + 30, ht // 2)).getdata())
rim = list(im.crop((0, 0, wd, ht // 6)).getdata())
check("a dark vault in the ice", sum(hole) / len(hole) < 30 and sum(rim) / len(rim) > sum(hole) / len(hole) + 25,
      "%d in the hole, %d above it" % (sum(hole) / len(hole), sum(rim) / len(rim)))
# ---- the tree line
trees = [(x, y) for x, y, _kind in world.vegetation.tree_positions]
heights = [ter.height(x, y) for x, y in trees]
tz = ter.high_top[2]
check("no tree stands above the top of the pass", max(heights) < tz and max(heights) <= 60.5,
      "the highest tree at %.0f m, the top at %.0f m, %d trees" % (max(heights), tz, len(trees)))
iy, ix = np.nonzero(ter.ice_map > 0.3)
icx, icy = ter.xs[ix][::7], ter.ys[iy][::7]
near = min(float(np.min(np.hypot(icx - x, icy - y))) for x, y in trees if x > 130.0)
check("nor round the glacier", near > 24.0, "the nearest tree %.0f m from the ice" % near)
low = sum(1 for h in heights if h < 40.0)
check("the valley and the far meadow keep their woods", low > 1000 and any(x > 340.0 for x, y in trees), "%d trees below 40 m" % low)
# ---- the map
check("the map reaches east to the far meadow", mapui.X1 >= 404.0 and mapui.X0 <= -150.0 and mapui.WIDTH > mapui.HEIGHT * 1.6)
half_w, half_h = mapui.WIDTH * 0.5, mapui.HEIGHT * 0.5
inside = []
for wx, wy in (cfg.FAR_MEADOW, cfg.ORC_POST, cfg.HIGH_TOP, cfg.GLACIER["head"], cfg.TOWER_POS, cfg.CAMP_POS):
    sx_, sz_ = mapui.to_map(wx, wy)
    inside.append(abs(sx_ - mapui.CENTRE[0]) < half_w and abs(sz_ - mapui.CENTRE[1]) < half_h)
x, y = mapui.to_world(*mapui.to_map(301.5, -81.25))
check("the valley, the top of the pass, the glacier, the orcs' place and the far meadow lie on it", all(inside)
      and abs(x - 301.5) < 1e-6 and abs(y + 81.25) < 1e-6, str(inside))
img = mapui.paint_map(world, 280)
n = img.shape[0]


def at(x, y):
    i, j = mapui.pixel(x, y, n)
    return img[i, j]


gm = ((g["head"][0] + g["snout"][0]) * 0.5, (g["head"][1] + g["snout"][1]) * 0.5)
ice = at(*gm)
a_, b_, c_ = ter.high_samples
trail = at(float(b_[0][40]), float(b_[1][40]))
beside = at(float(b_[0][40]) + 14.0, float(b_[1][40]) + 22.0)
check("the glacier is drawn on it, pale blue", ice[2] > ice[0] + 0.08 and ice[2] > 0.7, str(np.round(ice, 2)))
check("and the trail over the pass", trail[0] > trail[2] + 0.12 and abs(float(trail[0]) - float(beside[0])) + abs(float(trail[2]) - float(beside[2])) > 0.08,
      "%s on the trail, %s beside it" % (np.round(trail, 2), np.round(beside, 2)))
lake = at(*cfg.LAKE_CENTER)
check("the valley is where it was on it", lake[2] > lake[0] and img.shape[1] == int(round(n * (mapui.X1 - mapui.X0) / (mapui.Y1 - mapui.Y0))))
for f in ("seen_top", "seen_orcs", "seen_far", "seen_mine"):
    game.flags[f] = True
place(game, ter.high_top[0], ter.high_top[1])
game.open_map()
step(game, 3)
m = game.map_ui
shown = [lab["text"] for lab, _fl in m.found if not lab.isHidden()]
check("places the ranger has found are written on it (but not the orcs, the mine or the cave)",
      {"Top of the pass", "Glacier", "Far meadow"} <= set(shown) and not {"Orcs", "Old mine", "Bear's cave"} & set(shown), str(shown))
sx_, sz_ = mapui.to_map(p.x, p.y)
check("the ranger's arrow is on the top of the pass", abs(m.me.getX() - sx_) < 1e-4 and abs(m.me.getZ() - sz_) < 1e-4
      and sx_ > mapui.to_map(0.0, 0.0)[0] + 0.1)
m.click(*mapui.to_map(300.0, -70.0))
m.click(*mapui.to_map(300.0, 120.0))
check("a mark can be set in the high country, but not in the mountains beyond", game.marks == [[300.0, -70.0]]
      and any("beyond the cliffs" in t for t in messages()), str(game.marks))
shot(game, "view_map_wide")
game.close_map()
step(game, 3)
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
