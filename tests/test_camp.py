"""The camp's people (the user's list): Mira goes to bed at 20, Garrick at 22, Oswin at 23, all are up at
6:30, the two men snore; a fourth tent, Lilly's, on Oswin's right; Lilly herself (Mira's and Garrick's
daughter): her looks, her day at the hide frame and the target, a shooting contest with her; the new looks
of Mira and Garrick; the frame with a hide; tanning hides in the pit behind the first tent, learned from
Lilly: hides, five drinks of water, five acorns, two days, leather by the kind of hide."""
import math
import sys

from harness import place, start, step

from game import savegame
from game.humanoid import LOOKS
from game.stats import CONTEST, GARRICK, LILLY, MIRA, OSWIN, TANNING, TARGET
from game.waypoints import _in_lane

game = start(size=(960, 540))
game.new_game()
step(game, 10)
world = game.world
sky = world.sky
camp = world.camp
p = game.player
inv = p.inventory
fx, fy, _fz = world.fires[0].pos
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def messages():
    return [line[2] for line in game.hud.lines]


def snap_all(hour):
    sky.set_hour(hour)
    for c in game.creatures.all:
        if hasattr(c, "snap"):
            c.snap()


def option(node, words):
    for label, fn in node[1]:
        if words in label:
            return fn
    return None


for c in game.creatures.all:
    c.sight = 0.0
    if hasattr(c, "sense_base"):
        c.sense_base = c.sense_speed = 0.0
cr = game.creatures.by_id
L, G, M, O = cr["lilly"], cr["garrick"], cr["mira"], cr["oswin"]

# ---------------------------------------------------------------- the camp: tent 4, the frame, the pit
check("hours as asked", (MIRA["sleep"], GARRICK["sleep"], OSWIN["sleep"]) == (20.0, 22.0, 23.0)
      and MIRA["wake"] == GARRICK["wake"] == OSWIN["wake"] == LILLY["wake"] == 6.5)
t4 = camp.tent4_pos
stump = camp.stump_seat
# (on Oswin's right as he sits at the fire facing it: his right is the clockwise side)
sa = math.atan2(stump[1] - fy, stump[0] - fx)
ta = math.atan2(t4[1] - fy, t4[0] - fx)
check("a fourth tent, at the fire", 4.0 < math.hypot(t4[0] - fx, t4[1] - fy) < 8.0,
      "%.1f m" % math.hypot(t4[0] - fx, t4[1] - fy))
t1x, t1y = camp.bed_pos[0], camp.bed_pos[1]
ux, uy = t1x - fx, t1y - fy
ln = math.hypot(ux, uy)
ux, uy = ux / ln, uy / ln
frx, fry, _ = camp.frame_pos
side = (frx - t1x) * uy - (fry - t1y) * ux          # > 0: on the right, seen from the fire
check("the frame on the first tent's right (seen from the fire)", side > 1.5, "%.2f" % side)
phys = world.physics
crowd = [c for c in phys.nearby(frx, fry, 2.0) if c.kind in ("prop",) and math.hypot(c.x - frx, c.y - fry) > 1.2
         and math.hypot(c.x - frx, c.y - fry) < c.r + 0.3]
check("the frame stands clear of the barrel and the crate", not crowd)
px_, py_, _ = camp.pit_pos
back = (px_ - t1x) * ux + (py_ - t1y) * uy
check("the tanning pit five metres behind the first tent", 4.0 < back < 6.0, "%.2f m" % back)
check("no grass grows in the pit", any(math.hypot(g[0] - px_, g[1] - py_) < 0.1 for g in camp.tent_floors))
b = game.butt
check("the target where it was", abs(b.pos[0] - fx + 11.28) < 0.05 and abs(b.pos[1] - fy + 4.10) < 0.05,
      "(%.2f, %.2f)" % (b.pos[0] - fx, b.pos[1] - fy))
peg = game.contest.peg
check("the peg 18 m in front of the target", abs(math.hypot(peg[0] - b.pos[0], peg[1] - b.pos[1]) - 18.0) < 0.01)
ws = game.waypoints.by_id("camp")
check("the camp's waystone out of the target's lane", not _in_lane(game, ws.x, ws.y),
      "at (%.1f, %.1f)" % (ws.x - fx, ws.y - fy))

# ---------------------------------------------------------------- the looks
lk, mk, gk = LOOKS["lilly"], LOOKS["herbalist"], LOOKS["hunter"]
check("Lilly: red hair in a pigtail, dark red tunic, fox fur vest, knife, pouch, quiver",
      lk.get("ponytail") and lk.get("vest") and lk.get("knife") and lk.get("quiver") and lk["hair"][0] > 0.5
      and lk["tunic"][0] > 2 * lk["tunic"][1])
check("Mira: long loose red hair, skirt, green cloak, black boots, knife, necklace, bag with herbs",
      mk.get("hair_loose") and mk.get("robe") and mk.get("cloak") and mk["cloak"][1] > mk["cloak"][0]
      and max(mk["boots"]) < 0.1 and mk.get("knife") and mk.get("necklace") and mk.get("bag"))
check("Garrick: black beard, green cloak, an axe at his belt, the quiver", max(gk["beard"]) < 0.1
      and gk["cloak"][1] > gk["cloak"][0] and gk.get("belt_axe") and gk.get("quiver"))
check("Lilly is there, a little smaller than a man", L.size < 1.0 and L.body.look == "lilly")

# ---------------------------------------------------------------- bedtime: they walk to their tents
snap_all(19.9)
step(game, 30)
check("19:54: Mira at the fire", M.where == "camp" and not M.away)
sky.set_hour(20.02)
step(game, 6)
check("20:00: Mira gets up for her tent", M.where in ("to_tent", "tent"), M.where)
for _ in range(40):
    step(game, 30)
    if M.away:
        break
check("Mira walked into the tent (2nd)", M.away and math.hypot(M.x - camp.tent2_door[0], M.y - camp.tent2_door[1]) < 0.5)
check("... and is no longer to be spoken to", M.prompt(game) is None and M not in list(game.creatures.interactables()))

snap_all(20.95)
step(game, 30)
check("20:57: Lilly on her stump at the fire", L.doing == "fire" and L.body.sit > 0.9)
sky.set_hour(21.01)
for _ in range(40):
    step(game, 30)
    if L.away:
        break
check("21:00: Lilly into her tent (the fourth)", L.away and math.hypot(L.x - camp.tent4_door[0],
                                                                        L.y - camp.tent4_door[1]) < 0.5)

snap_all(21.9)
step(game, 30)
check("21:54: Garrick resting on the log", G.doing == "rest" and G.body.sit > 0.9)
sky.set_hour(22.01)
for _ in range(40):
    step(game, 30)
    if G.away:
        break
check("22:00: Garrick into his tent", G.away and math.hypot(G.x - camp.tent3_door[0], G.y - camp.tent3_door[1]) < 0.5)

snap_all(22.9)
step(game, 30)
check("22:54: Oswin still on his stump", O.where == "seat" and not O.away and O.body.sit > 0.9)
sky.set_hour(23.01)
for _ in range(60):
    step(game, 30)
    if O.away:
        break
check("23:00: Oswin into the tent he shares with Mira", O.away and math.hypot(O.x - camp.tent2_door[0],
                                                                                O.y - camp.tent2_door[1]) < 0.5)
# snoring
place(game, fx + 1.0, fy - 1.0)
game.flags.pop("snore_heard", None)
plays = []
real_play = game.sound.play


def spy(name, *a, **k):
    plays.append((name, k.get("pos", a[1] if len(a) > 1 else None)))
    return real_play(name, *a, **k)


game.sound.play = spy
step(game, 60 * 40)
game.sound.play = real_play
snores = [q for n, q in plays if n == "snore"]
at3 = sum(1 for q in snores if math.hypot(q[0] - camp.tent3_pos[0], q[1] - camp.tent3_pos[1]) < 0.1)
at2 = sum(1 for q in snores if math.hypot(q[0] - camp.tent2_pos[0], q[1] - camp.tent2_pos[1]) < 0.1)
check("both men snore here and there (40 s)", at3 >= 2 and at2 >= 2 and at3 <= 8 and at2 <= 8,
      "Garrick %d, Oswin %d" % (at3, at2))
check("the women do not", len(snores) == at3 + at2)
place(game, fx + 60.0, fy - 10.0)
plays.clear()
game.sound.play = spy
step(game, 60 * 20)
game.sound.play = real_play
check("not heard from 60 m", not any(n == "snore" for n, _ in plays))
place(game, fx + 1.0, fy - 1.0)

# morning
sky.set_hour(6.55)
step(game, 20)
check("6:30: all four out of their tents", not any(c.away for c in (L, G, M, O)))
for _ in range(60):
    step(game, 30)
    if O.where == "seat" and M.where == "camp":
        break
check("Oswin back on his stump, Mira at the fire", O.where == "seat" and M.where == "camp", "%s %s" % (O.where, M.where))
check("Lilly at her frame, scraping", L.doing == "frame")
for _ in range(40):
    step(game, 30)
    if L.body.action == "scrape":
        break
check("... scraping", L.body.action == "scrape" and L.in_hands == "knife")

# a load at night puts them straight into their tents
snap_all(23.5)
check("snap at 23:30: all four in their tents", all(c.away for c in (L, G, M, O)))
snap_all(10.0)

# ---------------------------------------------------------------- Lilly shoots at the target
sky.set_hour(LILLY["practice"][0][0] + 0.1)
place(game, L.peg[0] + 2.5, L.peg[1] + 3.0)           # (off the lane)
stuck0 = sum(1 for q in game.pickups.items if q.stuck)
shot = 0
for _ in range(200):
    step(game, 15)
    if L.shots > shot:
        shot = L.shots
    if shot >= 3:
        break
check("practice: she shoots a volley of three from the peg", shot >= 3)
step(game, 60)
check("her arrows stick in the target", len(L.arrows) >= 1, "%d" % len(L.arrows))
check("... but they are not the ranger's to pull out", sum(1 for q in game.pickups.items if q.stuck) == stuck0)
for _ in range(100):
    step(game, 30)
    if not L.arrows:
        break
check("she fetches them", not L.arrows)
# nobody is shot at: the ranger in the lane
lane_x = (L.peg[0] + b.pos[0]) * 0.5
lane_y = (L.peg[1] + b.pos[1]) * 0.5
place(game, lane_x, lane_y)
for _ in range(40):
    step(game, 30)
    if math.hypot(L.x - L.peg[0], L.y - L.peg[1]) < 0.3:
        break
n0 = L.shots
step(game, 60 * 12)
check("she holds her shot while the ranger stands in the lane", L.shots == n0 and L.lane_clear() is False)
place(game, L.peg[0] + 2.5, L.peg[1] + 3.0)

# ---------------------------------------------------------------- the contest
snap_all(10.0)
f = game.flags
node = L.dialogue(game)
check("first meeting: she says who she is", "Lilly" in node[0] and "Mira" in node[0] and "Garrick" in node[0])
node = node[1][0][1]()
fn = option(node, "who shoots better")
check("she can be challenged", fn is not None)
inv.quiver = [None] * len(inv.quiver)
node = fn()
check("not without arrows in the quiver", "three arrows" in node[0] and not game.contest.on, node[0][:60])
inv.add("arrow", 12, to_quiver=True)
node = option(node, "who shoots better")()
check("challenged: three arrows each, she first, a prize", game.contest.on and "%d silver" % CONTEST["prize"] in node[0])
place(game, L.peg[0] + 1.2, L.peg[1] - 0.8)
for _ in range(300):
    step(game, 15)
    if game.contest.stage == "his":
        break
c = game.contest
check("she shot her three", len(c.hers) == 3 and c.stage == "his", "%s" % c.hers)
print("     her arrows:", c.hers, "sum", sum(c.hers))


def ranger_shoots(dx=0.0, dz=0.0, far=False):
    """An arrow from the ranger's eye at the middle of the target (+ an offset), as the bow would loose it."""
    ex, ey, ez = p.x, p.y, p.z + 1.6
    tx, ty, tz = b.pos
    fxx, fyy = b.face
    tx, ty, tz = tx - fyy * dx, ty + fxx * dx, tz + dz
    v = 50.0
    ddx, ddy, ddz = tx - ex, ty - ey, tz - ez
    flat = math.hypot(ddx, ddy)
    root = v ** 4 - 9.81 * (9.81 * flat * flat + 2.0 * ddz * v * v)
    ang = math.atan2(v * v - math.sqrt(root), 9.81 * flat)
    game.projectiles.shoot((ex, ey, ez), (ddx / flat * math.cos(ang), ddy / flat * math.cos(ang), math.sin(ang)),
                           v, 20.0, p)
    step(game, 60)


coins0 = inv.count("coin")
# from too far: does not count
place(game, L.peg[0] - b.face[0] * 4.0, L.peg[1] - b.face[1] * 4.0)
ranger_shoots()
check("an arrow from 4 m short of the peg does not count", not c.his and any("does not count" in m for m in messages()))
place(game, L.peg[0] + 0.6, L.peg[1] + 0.6)
for k in range(3):
    ranger_shoots()
check("his three counted", not c.on and f.get("contest_done"))
check("he wins with three in the gold: 10 silver", inv.count("coin") == coins0 + CONTEST["prize"]
      and f.get("contest_day") == sky.day, "%d -> %d" % (coins0, inv.count("coin")))
check("the result is told", any("Lilly" in m and "silver" in m for m in messages()), "%s" % messages()[:3])
# again, the same day: no more silver
node = option(L.menu(game, ""), "who shoots better")()
check("the same day again: for the honour", "honour" in node[0])
for _ in range(300):
    step(game, 15)
    if c.stage == "his":
        break
coins1 = inv.count("coin")
for k in range(3):
    ranger_shoots()
check("no second prize the same day", inv.count("coin") == coins1 and not c.on)
# walking away gives it up
node = option(L.menu(game, ""), "who shoots better")()
place(game, L.peg[0] + 40.0, L.peg[1])
step(game, 30)
check("walking away calls it off", not c.on and any("off" in m for m in messages()))
place(game, L.peg[0] + 2.5, L.peg[1] + 3.0)
# her average over many arrows: a good archer (a sum of about 20 of 30)
from game.lilly import Lilly
pts = []
for k in range(60):
    r = math.hypot(L.rng.gauss(0.0, CONTEST["spread"]), L.rng.gauss(0.0, CONTEST["spread"]))
    pts.append(next((TARGET["points"][i] for i, ring in enumerate(TARGET["rings"]) if r <= ring), 0))
check("her spread: about 6-7 points an arrow", 5.0 < sum(pts) / len(pts) < 8.0, "%.1f" % (sum(pts) / len(pts)))
snap_all(10.0)
step(game, 30)

# ---------------------------------------------------------------- tanning
pit = game.pit
check("before Lilly told: only a look", pit.prompt(game) == "Look at the tanning pit")
node = L.menu(game, "")
fn = option(node, "tan hides")
check("Lilly teaches tanning", fn is not None)
node = fn()
check("... and says what it takes", "five cups of water" in node[0] and "two days" in node[0] and f.get("tan_told"))
check("now the pit can be used", pit.prompt(game) == "Lay hides in the tanning pit")
for item in ("pelt", "fox_pelt", "bear_hide", "hide"):
    inv.add(item, 1)
inv.add("acorn", 7)
p.bottle = 3
place(game, camp.pit_pos[0] + 1.6, camp.pit_pos[1])
step(game, 3)
pit.interact(game)
step(game, 3)
ex = game.exchange
check("the pit opens like a trade: the pack beside it", game.state == "trade" and ex.is_open and ex.mode == "pit"
      and not ex.theirs)
check("... with a hint what it needs", "3 hides" in ex.words.getText() and "5 acorns" in ex.words.getText()
      and "5 drinks" in ex.words.getText(), ex.words.getText())


def across(item, many=False):
    shown = {ex.mine[k][0]: i for i, k in enumerate(ex.view["mine"])}
    ex.click("mine", shown[item], many)


across("arrow" if any(m[0] == "arrow" for m in ex.mine) else ex.mine[0][0])
check("only hides and acorns go in", not ex.theirs and "Only hides and acorns" in ex.info.getText(),
      ex.info.getText())
for item in ("bear_hide", "fox_pelt", "pelt", "hide"):
    across(item)
check("three hides at most", sorted(i for i, _c in ex.theirs) == ["bear_hide", "fox_pelt", "pelt"]
      and "13 pieces" in ex.money.getText(), "%s / %s" % (ex.theirs, ex.money.getText()))
across("acorn")
ex.accept()
check("too few acorns: not yet", ex.is_open and pit.held() is None and "acorns" in ex.info.getText())
across("acorn", True)
check("no more than five acorns", ex._in_pit("acorn") == 5)
ex.accept()
check("too little water in the bottle: not yet", ex.is_open and pit.held() is None and "bottle" in ex.info.getText(),
      ex.info.getText())
ex.cancel()
step(game, 2)
check("cancelled: nothing changed", game.state == "play" and inv.count("bear_hide") == 1 and inv.count("acorn") == 7)
p.bottle = 6
pit.interact(game)
step(game, 2)
for item in ("bear_hide", "fox_pelt", "pelt"):
    across(item)
across("acorn", True)
ex.accept()
step(game, 2)
held = pit.held()
check("laid in: three hides, five drinks, five acorns gone", held is not None and p.bottle == 1
      and inv.count("acorn") == 2 and inv.count("bear_hide") == 0 and inv.count("fox_pelt") == 0
      and inv.count("pelt") == 0 and inv.count("hide") == 1)
check("ready in 48 hours", "48 hours" in pit.prompt(game), pit.prompt(game))
pit.update(2.0)
check("the hides are seen in the pit", not pit.soak.isHidden())
# saved and loaded on the way
day0 = sky.day
sky.pass_hours(30.0)
check("the day is counted on", sky.day == day0 + 1 + (1 if sky.hour < 30.0 % 24.0 else 0) or sky.day > day0,
      "day %d" % sky.day)
check("savegame", savegame.save(game, "slot5"))
game.load_game("slot5")
step(game, 5)
pit = game.pit
check("loaded: the hides are still in the pit", pit.held() is not None and 17.0 < pit.hours_left() < 19.0,
      "%.1f h left" % pit.hours_left())
leather0 = inv.count("leather") if inv is game.player.inventory else 0
inv = game.player.inventory
pit.interact(game)
check("too early: nothing comes out", inv.count("leather") == 0 and pit.held() is not None)
sky.pass_hours(18.5)
check("after two days: the leather can be taken", "Take the leather out" in pit.prompt(game), pit.prompt(game))
pit.interact(game)
want = TANNING["leather"]["bear_hide"] + TANNING["leather"]["fox_pelt"] + TANNING["leather"]["pelt"]
check("13 pieces of leather (bear 10, fox 2, rabbit 1)", inv.count("leather") == want == 13, "%d" % inv.count("leather"))
check("the pit is empty again", pit.held() is None)
pit.update(2.0)
check("... and looks it", pit.soak.isHidden())
amounts = TANNING["leather"]
check("leather by the kind of hide as asked", (amounts["pelt"], amounts["fox_pelt"], amounts["goat_hide"],
                                                amounts["wolf_pelt"], amounts["hide"], amounts["bear_hide"])
      == (1, 2, 3, 3, 5, 10))

# ---------------------------------------------------------------- a new game
game.new_game()
step(game, 5)
check("a new game: day 0, nothing in the pit, no contest", game.world.sky.day == 0 and game.pit.held() is None
      and not game.contest.on)
check("... and Lilly is there again", "lilly" in game.creatures.by_id)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
