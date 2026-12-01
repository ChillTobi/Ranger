"""The third round of wishes: skinning with the knife, arrows that fall with the body, critical hits
and bleeding, head shots and helmets, the axe, the noise of a missed arrow, trading, the chest, the
quest book, flint and steel, plants and berry bushes."""
import math
import sys

import harness
from harness import place, shot, start, step

from game import config as cfg
from game import stats
from game import tower as tw
from game import viewmodel as vm
from game.player import arrow_speed

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
inv = p.inventory
world = game.world
tower = world.tower
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def who(cid):
    """A creature by its name (looked up afresh: a new game makes new ones)."""
    return game.creatures.by_id[cid]


def out_in_the_open(c, x, y):
    """Take a bandit out of the tower to where arrows can reach him from all sides."""
    c.x, c.y = x, y
    c.z = world.terrain.height(x, y)
    c.home = (x, y)
    c.draw_z = c.z
    step(game, 2)


def messages():
    return [line[2] for line in game.hud.lines]


def quiet():
    for c in game.creatures.all:
        if c.hostile:
            c.sight = 0.0
    game.hud.clear_messages()


def calm(c):
    c.sense_base = c.sense_speed = 0.0
    c.state = "idle"
    c.timer = 9999.0
    if hasattr(c, "graze"):
        c.graze = 0.0
    step(game, 2)


def dummy(c, health=500.0):
    """A bandit who stands still and can take a lot, to measure blows on."""
    c.max_health = c.health = health
    c.bleeding = []
    c.sight = 0.0
    c.state = "chase"
    c.aware = 1.0
    c.attack_cd = 99.0
    c.post = True


def stand_before(c, dist=1.3):
    fx, fy = -math.sin(math.radians(c.yaw)), math.cos(math.radians(c.yaw))
    place(game, c.x + fx * dist, c.y + fy * dist)
    p.z = c.z
    ex, ey, ez = p.eye_pos()
    p.yaw = math.degrees(math.atan2(-(c.x - ex), c.y - ey)) % 360.0
    p.pitch = -10.0
    step(game, 1)
    p.yaw = math.degrees(math.atan2(-(c.x - p.x), c.y - p.y)) % 360.0


def blow(c, button="lmb", frames=70):
    p.edge = {"knife": 1.0, "axe": 1.0}             # (a keen blade for every blow: what wear does is tested elsewhere)
    h0 = c.health
    setattr(inp, button, True)
    step(game, frames)
    return h0 - c.health


def arrow(c, target, power=1.0, dist=9.0, damage=None):
    fx, fy = -math.sin(math.radians(c.yaw)), math.cos(math.radians(c.yaw))
    drop = 0.5 * 9.81 * (dist / arrow_speed(power)) ** 2
    h0 = c.health
    game.projectiles.shoot((target[0] + fy * dist, target[1] - fx * dist, target[2] + drop), (-fy, fx, 0.0),
                           arrow_speed(power), damage if damage is not None else 14.0 + 44.0 * power, p)
    for _ in range(40):
        step(game)
        if not game.projectiles.flying:
            break
    return h0 - c.health


def set_crit(**kw):
    """Put the chances of critical hits back to what the stats file says, or to given values."""
    for weapon, real in harness.CRIT_AS_SET.items():
        for k, v in real.items():
            stats.CRIT[weapon][k] = kw.get(k, 0.0 if k in ("chance", "sneak_kill", "near", "far") else v)


quiet()

# ====================================================================== skinning is knife work
rabbit = who("rabbit_3")
calm(rabbit)
rabbit.take_damage(99.0, p)
step(game, 60)
inv.remove("knife", 1)
rabbit.interact(game)
check("without a knife an animal cannot be skinned", not rabbit.looted and inv.count("raw_meat") == 0
      and any("knife" in m for m in messages()), str(messages()[:1]))
inv.add("knife", 1)
p.select("fist")
rabbit.interact(game)
check("with the knife it can, and the knife is in the hand for it", rabbit.looted and inv.count("raw_meat") == 1
      and inv.count("pelt") == 1 and p.weapon == "knife")

# ====================================================================== an arrow stays in the body that falls
guard = who("bandit_guard")
dummy(guard, 70.0)
place(game, 62.0, -40.0)
chest_pt = (guard.x, guard.y, guard.z + 1.25)
arrow(guard, chest_pt, damage=5.0)
node = guard.arrow_nodes[0] if guard.arrow_nodes else None
z_standing = node.getPos(game.render)[2] - guard.z if node else -1.0
guard.take_damage(999.0, p)
step(game, 120)
z_fallen = node.getPos(game.render)[2] - guard.z if node else -1.0
check("an arrow in a man's chest goes down with him when he falls", node is not None and z_standing > 1.0 and z_fallen < 0.6,
      "%.2f m above the ground, then %.2f m" % (z_standing, z_fallen))
shot(game, "view_arrow_in_body")

# ====================================================================== critical hits
brute = who("bandit_brute")
prowler = who("bandit_prowler")
dummy(prowler)
prowler.patrol = []
p.select("knife")
step(game, 40)
stand_before(prowler)
plain = blow(prowler)
set_crit(chance=1.0)
stand_before(prowler)
crit = blow(prowler)
set_crit()
check("a critical knife slash does twice the damage", plain > 5.0 and abs(crit - plain * stats.CRIT["knife"]["factor"]) < 0.01
      and any("critical" in m.lower() for m in messages()), "%.1f against %.1f" % (crit, plain))
check("the knife has the best chance of one, the axe a low one",
      harness.CRIT_AS_SET["knife"]["chance"] > 2 * harness.CRIT_AS_SET["axe"]["chance"] > 0.0)
prowler.max_health = prowler.health = 70.0
prowler.state = "guard"
prowler.aware = 0.0
set_crit(sneak_kill=1.0)
stand_before(prowler)
prowler.state = "guard"
prowler.aware = 0.0
lost = blow(prowler, "rmb")
set_crit()
check("a knife in the back of a man who noticed nothing can kill outright", not prowler.alive
      and any("deadly" in m.lower() for m in messages()), "lost %.0f" % lost)

# ---- the axe: bleeding
dummy(brute)
p.select("axe")
step(game, 50)
stand_before(brute, 1.5)
hit = blow(brute, "lmb", 60)
after_blow = brute.health
step(game, 60 * 7)
bled = after_blow - brute.health
want = stats.BLEED["axe"]["per_second"] * stats.BLEED["axe"]["seconds"]
check("a wound from the axe goes on bleeding for a while", abs(hit + bled - 40.0 - want) < 1.0 and bled > 10.0
      and not brute.bleeding,
      "blow %.0f, then %.1f more (%.0f a second for %.0f s)" % (hit, bled, stats.BLEED["axe"]["per_second"],
                                                               stats.BLEED["axe"]["seconds"]))

# ---- the axe: no stab, a blow that is drawn back, slashes that alternate
dummy(brute)
stand_before(brute, 1.5)
s0 = p.stamina = 100.0
inp.rmb_held = True
inp.rmb = True
step(game, 90)
check("the right button does not stab with the axe: it draws it back, for nothing", p.wstate == "charge"
      and p.charge == 1.0 and p.stamina == s0 and brute.health == 500.0, "%s, charged %.2f" % (p.wstate, p.charge))
shot(game, "view_axe_charged")
inp.rmb_held = False
step(game, 2)
t0 = game.clock
check("letting go lets it fly", p.wstate == "heavy")
while p.wstate == "heavy":
    step(game)
heavy_time = game.clock - t0
heavy = 500.0 - brute.health
brute.bleeding = []
check("the charged blow hits much harder than a slash", 0.0 <= heavy - stats.WEAPONS["axe"]["heavy"]["dmg_full"] < 4.5
      and heavy > 1.5 * stats.WEAPONS["axe"]["slash"]["dmg"], "%.0f against %.0f" % (heavy, stats.WEAPONS["axe"]["slash"]["dmg"]))
check("and takes longer to recover from", heavy_time > stats.WEAPONS["axe"]["slash"]["dur"] + 0.3, "%.2f s" % heavy_time)
step(game, 40)
hands = []
inp.lmb = True
step(game, 2)
hands.append(p.back_hand)
for k in range(2):
    while p.wstate == "slash" and p.wt < 0.5:
        step(game)
    inp.lmb = True                          # clicked again while the first slash is still under way
    while p.wstate == "slash" and not (p.wt < 0.1):
        step(game)
    step(game, 2)
    hands.append(p.back_hand)
check("slashes clicked in quick succession go right to left, then left to right, and so on",
      hands == [False, True, False], str(hands))
step(game, 90)
inp.lmb = True
step(game, 2)
check("a slash after a pause starts from the right again", p.wstate == "slash" and not p.back_hand)
step(game, 80)
check("in the guard the free hand stays down", vm.POSES["axe"]["block"]["l"] is vm.REST_L)
brute.bleeding = []

# ---- the bow: the nearer the better, the head kills, a helmet saves
archer = who("bandit_archer")
dummy(archer)
place(game, 100.0, -20.0)
out_in_the_open(archer, 64.0, -36.0)
body = (archer.x, archer.y, archer.z + 1.0)
base = arrow(archer, body, dist=6.0)
set_crit(near=1.0, far=0.0)
near = arrow(archer, body, dist=6.0)
far = arrow(archer, body, dist=50.0, power=1.0)
set_crit()
check("an arrow from near is a critical hit far more easily than one from afar",
      base > 20.0 and abs(near - base * stats.CRIT["bow"]["factor"]) < 0.01 and abs(far - base) < 0.01
      and harness.CRIT_AS_SET["bow"]["near"] > 3 * harness.CRIT_AS_SET["bow"]["far"],
      "near %.0f, far %.0f, plain %.0f" % (near, far, base))
archer.health = archer.max_health = 500.0
lost = arrow(archer, (archer.x, archer.y, archer.z + 1.64), dist=6.0, damage=5.0)
check("an arrow to a bare head kills, however weak", not archer.alive and any("deadly" in m.lower() for m in messages()),
      "lost %.0f" % lost)
dummy(brute)
out_in_the_open(brute, 60.0, -44.0)
check("the brute wears a helmet, the others do not", brute.helmet and not guard.helmet and not archer.helmet)
lost = arrow(brute, (brute.x, brute.y, brute.z + 1.64), dist=5.0, damage=20.0)
check("an arrow to a helmet is only a hit like any other", brute.alive and abs(lost - 20.0) < 0.01, "lost %.0f" % lost)

# ====================================================================== the noise of a miss
game.new_game()
step(game, 5)
quiet()
prowler = who("bandit_prowler")
prowler.patrol = []
prowler.state = "guard"
place(game, 62.0, -40.0)
fx, fy = -math.sin(math.radians(prowler.yaw)), math.cos(math.radians(prowler.yaw))
far_pt = (prowler.x - fx * 40.0, prowler.y - fy * 40.0)
game.projectiles.shoot((far_pt[0], far_pt[1], world.terrain.height(*far_pt) + 2.0), (0.0, 0.0, -1.0), 60.0, 10.0, p)
step(game, 15)
state_far = prowler.state
near_pt = (prowler.x - fx * 8.0, prowler.y - fy * 8.0)
game.projectiles.shoot((near_pt[0], near_pt[1], world.terrain.height(*near_pt) + 2.0), (0.0, 0.0, -1.0), 60.0, 10.0, p)
step(game, 15)
check("an arrow that strikes the ground 8 m behind a bandit makes him go and look; one 40 m away does not",
      state_far == "guard" and prowler.state == "search" and prowler.last_seen is not None
      and math.hypot(prowler.last_seen[0] - near_pt[0], prowler.last_seen[1] - near_pt[1]) < 1.0,
      "%s, then %s" % (state_far, prowler.state))
d0 = math.hypot(prowler.x - near_pt[0], prowler.y - near_pt[1])
step(game, 120)
check("he walks towards the noise", math.hypot(prowler.x - near_pt[0], prowler.y - near_pt[1]) < d0 - 2.0)

# ====================================================================== trading
game.new_game()
step(game, 5)
quiet()
garrick = who("garrick")
game.flags["hunter_met"] = True
game.give("coin", 20)
game.give("hide", 1)
place(game, garrick.x + 1.5, garrick.y)
game.start_dialogue(garrick)
labels = [o[0] for o in game.dialogue.options]
game.dialogue.choose([i for i, l in enumerate(labels) if "trade" in l][0])
step(game, 3)
ex = game.exchange
check("asking Garrick to trade opens the trade window", game.state == "trade" and ex.is_open and ex.mode == "trade")
wares = {i: c for i, c in ex.theirs}
check("he offers arrows, flares, meat, an armour and a blanket",
      set(wares) >= {"arrow", "flare", "roast_meat", "armor", "blanket"}, str(wares))
shot(game, "view_trade")
arrows0 = inv.count("arrow")
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "arrow"][0], True)
check("a click moves the thing across and the price is shown, but nothing is paid yet",
      ex.cost() == 5 and dict(ex.mine)["arrow"] == 5 and inv.count("arrow") == arrows0 and inv.count("coin") == 20)
ex.click("mine", [i for i, s in enumerate(ex.mine) if s[0] == "hide"][0])
check("selling works the other way round and is set against the price", ex.cost() == 5 - 10, str(ex.cost()))
game.key_down("escape")
game.key_up("escape")
step(game, 2)
check("a cancelled trade changes nothing", game.state == "play" and inv.count("arrow") == arrows0
      and inv.count("coin") == 20 and inv.count("hide") == 1 and dict(game.stock["garrick"])["arrow"] == wares["arrow"])
game.open_trade("garrick")
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "armor"][0])
ex.accept()
check("a trade the ranger cannot pay for is not accepted", game.state == "trade" and not inv.has("armor"))
ex.click("mine", [i for i, s in enumerate(ex.mine) if s[0] == "armor"][0])
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "arrow"][0], True)
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "blanket"][0])
ex.click("mine", [i for i, s in enumerate(ex.mine) if s[0] == "hide"][0])
cost = ex.cost()
ex.accept()
step(game, 2)
stock = dict(game.stock["garrick"])
check("an accepted trade moves goods and silver", game.state == "play" and cost == 5 + 20 - 10 and inv.count("coin") == 20 - cost
      and inv.count("arrow") == arrows0 + 5 and inv.has("blanket") and not inv.has("hide")
      and stock["arrow"] == wares["arrow"] - 5 and stock.get("hide") == 1 and "blanket" not in stock,
      "paid %d, silver %d" % (cost, inv.count("coin")))
game.give("armor", 1)
dmg = {}
for worn in ("in the pack", True, False):
    if worn is True:
        inv.wear_item("armor")
    elif worn is False:
        inv.take_off("armor")
        inv.remove("armor", 1)
    p.health = 100.0
    p.take_hit(20.0, None, kind="arrow")
    dmg[worn] = 100.0 - p.health
check("a leather jerkin takes 30 % off a hit, once it is put on", abs(dmg[False] - 20.0) < 1e-6 and abs(dmg[True] - 14.0) < 1e-6
      and abs(dmg["in the pack"] - 20.0) < 1e-6, str(dmg))
place(game, 62.0, -40.0)
world.sky.set_hour(14.0)
ok = p.use_item("blanket")
labels = [o[0] for o in game.dialogue.options] if game.state == "dialogue" else []
check("the blanket can be rolled out at any hour; the ranger is asked until when he wants to sleep",
      ok and len(labels) == 5 and labels[-1] == "Not now.", str(labels))
game.dialogue.choose(4)
step(game, 3)
check("he can still say no, and the blanket stays rolled", game.state == "play" and inv.count("blanket") == 1
      and abs(world.sky.hour - 14.0) < 0.1)
world.sky.set_hour(23.0)
p.health = 40.0
ok = p.use_item("blanket")
game.dialogue.choose(0)
step(game, 200)
check("at night the ranger can sleep on it anywhere; without a fire that gives half",
      ok and game.state == "play" and abs(world.sky.hour - 6.5) < 0.2 and abs(p.health - 40.0 - stats.SLEEP["no_fire"]) < 0.01,
      "hour %.1f, health %.0f" % (world.sky.hour, p.health))

# ====================================================================== the chest
ch = game.chest
sx, sy, sz = tower.point(tw.LEDGE_A0 + 6.5 * tw.COL_DEG, tw.RI - 1.9, tw.FLOOR_H)
p.x, p.y, p.z = sx, sy, sz
p.on_ground = True
p.vx = p.vy = p.vz = 0.0
p.cam_z = p.z + p.eye
ex_, ey_, ez_ = p.eye_pos()
p.yaw = math.degrees(math.atan2(-(ch.pos[0] - ex_), ch.pos[1] - ey_)) % 360.0
p.pitch = math.degrees(math.atan2(ch.pos[2] - ez_, math.hypot(ch.pos[0] - ex_, ch.pos[1] - ey_)))
world.sky.set_hour(14.0)
step(game, 5)
shot(game, "view_chest")
check("the chest offers to be opened", "Open the chest" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 30)
check("opening it lifts the lid and shows what is inside", game.state == "trade" and ex.mode == "take" and ch.opened
      and dict(ex.theirs) == dict(stats.CHEST), str(ex.theirs))
shot(game, "view_chest_open")
coins0 = inv.count("coin")
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "coin"][0])
ex.click("theirs", [i for i, s in enumerate(ex.theirs) if s[0] == "potion"][0])
ex.click("mine", [i for i, s in enumerate(ex.mine) if s[0] == "bread"][0])
game.key_down("escape")
game.key_up("escape")
step(game, 40)
left = dict(ch.items)
check("the ranger takes what he wants for nothing, and can leave things in it",
      game.state == "play" and inv.count("coin") == coins0 + 34 and inv.count("potion") == 1 and not inv.has("bread")
      and "coin" not in left and left.get("bread") == 3 and left.get("amulet") == 1 and not ch.opened, str(left))
check("saving", game.save_game("slot3"))
ch.items = []
check("loading", game.load_game("slot3"))
check("what was left in the chest is still there in a loaded game, and so are the trader's wares",
      dict(ch.items) == left and "blanket" not in dict(game.stock["garrick"]))

# ====================================================================== the quest book
game.new_game()
step(game, 5)
quiet()
q = game.quests
place(game, 62.0, -40.0)
game.key_down("q")
game.key_up("q")
step(game, 3)
titles = [e[0]["title"] for e in q.status()]
check("Q opens the quest book", game.state == "quests" and q.is_open and "Smoke over the trees" in titles, str(titles))
shot(game, "view_quests")
clock0 = game.clock
step(game, 20)
game.key_down("q")
game.key_up("q")
step(game, 2)
check("Q closes it; the world waited meanwhile", game.state == "play" and game.clock - clock0 < 0.1)
game.flags["hunter_met"] = True
step(game, 60)
st = {e[0]["id"]: e[1] for e in q.status()}
check("meeting Garrick finishes one task and brings two new ones, and the game says so",
      st.get("camp") == "done" and st.get("tower") == "open" and st.get("roast") == "open"
      and any("New in the quest book" in m for m in messages()) and any(m.startswith("Done:") for m in messages()),
      str(messages()[:3]))
text = [e[0]["text"](game) for e in q.status() if e[0]["id"] == "tower"][0]
check("the book tells how many bandits are left", "4 of them" in text, text[-40:])

# ====================================================================== flint and steel
pile = world.fires[3]
check("two piles of wood lie ready, unlit", len(world.fires) == 6 and not world.fires[2].lit and not pile.lit
      and world.fires[0].lit and world.fires[1].lit)
place(game, pile.pos[0] + 1.5, pile.pos[1], 90.0, -25.0)
game.key_down("6")
game.key_up("6")
step(game, 50)
check("key 6 takes flint and steel in the hands", p.weapon == "striker" and p.view.shown == "striker")
shot(game, "view_striker")
stats.STRIKER["chance"] = 0.0
inp.lmb = True
step(game, 40)
check("a strike does not always catch", not pile.lit)
stats.STRIKER["chance"] = 1.0
p.wet = 10.0
inp.lmb = True
step(game, 40)
check("wet flint gives no spark at all", not pile.lit and any("wet" in m for m in messages()))
p.wet = 0.0
inp.lmb = True
step(game, 40)
check("dry, a lucky strike sets the wood alight", pile.lit and game.flags.get("lit_fire"))
step(game, 30)
shot(game, "view_pile_lit")
inv.add("raw_meat", 1)
p.select("fist")
p.pitch = -30.0
step(game, 10)
check("the fire the ranger lit is one to cook at", game.hud.prompt_text == "Cook at the fire", repr(game.hud.prompt_text))
place(game, 62.0, -40.0)
p.select("striker")
step(game, 50)
inp.lmb = True
step(game, 60)
check("with no wood near, the left button's sparks light nothing", p.weapon == "striker" and not p.flare_lit)
inp.rmb = True
step(game, 60)
check("the right button lights the flare he carries", p.weapon == "flare" and p.flare_lit)
p.select("striker")
step(game, 50)
lx, ly = cfg.LAKE_CENTER
wade = None
for r in range(5, 90):
    if -0.9 < world.terrain.height(lx - r, ly) < -0.45:
        wade = (lx - r, ly)
        break
place(game, wade[0], wade[1])
step(game, 20)
check("wading wets the flint for a while", p.wet > 30.0, "%.0f s" % p.wet)
check("saving", game.save_game("slot3"))
pile.set_lit(False)
check("loading", game.load_game("slot3"))
check("a fire that was lit still burns in a loaded game", world.fires[3].lit and not world.fires[2].lit)

# ====================================================================== plants and berries
game.new_game()
step(game, 5)
quiet()
plants = {}
for item in game.pickups.items:
    if item.item in ("yarrow", "blowball", "thistle", "wild_garlic"):
        plants.setdefault(item.item, []).append(item)
check("yarrow, blowballs, thistles and wild garlic grow in the valley",
      all(len(plants.get(k, ())) >= 6 for k in ("yarrow", "blowball", "thistle", "wild_garlic")),
      str({k: len(v) for k, v in plants.items()}))
y = plants["yarrow"][0]
place(game, y.pos[0] + 0.9, y.pos[1], 90.0, -55.0)
step(game, 3)
check("a plant can be picked like anything else", "Yarrow" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
p.health = 50.0
check("yarrow goes into the pack and heals when eaten", inv.count("yarrow") >= 1 and p.use_item("yarrow")
      and p.pending_heal() == stats.ITEMS["yarrow"]["heal"])
check("the valley has berry bushes", len(game.bushes) >= 6, str(len(game.bushes)))
b = game.bushes[0]
place(game, b.xy[0] + 1.3, b.xy[1])
ex_, ey_, ez_ = p.eye_pos()
p.yaw = math.degrees(math.atan2(-(b.pos[0] - ex_), b.pos[1] - ey_)) % 360.0
p.pitch = math.degrees(math.atan2(b.pos[2] - ez_, math.hypot(b.pos[0] - ex_, b.pos[1] - ey_)))
step(game, 5)
shot(game, "view_berry_bush")
check("a bush with berries offers them", "berries" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 3)
n = inv.count("berries")
lo, hi = stats.BERRIES["handful"]
check("picking gives a handful and leaves the bush bare", lo <= n <= hi and b.wait > 0.0 and b.fruit.isHidden()
      and "berries" not in game.hud.prompt_text, "%d berries" % n)
p.water = 50.0
p.health = 50.0
p.healing = []
p.use_item("berries")
check("berries heal a little and quench a little", p.pending_heal() == stats.ITEMS["berries"]["heal"]
      and abs(p.water - 50.0 - stats.ITEMS["berries"]["water"]) < 0.01)
check("saving", game.save_game("slot3"))
check("loading", game.load_game("slot3"))
check("a picked bush is still bare in a loaded game", game.bushes[0].wait > 0.0 and game.bushes[0].fruit.isHidden())
game.bushes[0].set_wait(0.5)
step(game, 60)
check("after a while the bush bears again", game.bushes[0].wait == 0.0 and not game.bushes[0].fruit.isHidden())
print("FAILS:", fails)
sys.exit(1 if fails else 0)
