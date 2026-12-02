"""The land beyond the far meadow (the user's wish after 0.12): the far meadow is wider and goes on
eastwards, falling gently, into a forest; the trail goes on through it, over a wooden bridge across a
great river, a little way on through the forest again, and ends in open land: a meadow and a field of
grain. Also: the old land did not move, the walk there and back, the bridge, swimming in the river,
the edges of the world, the map."""
import math
import sys

from harness import place, start, step

from game import config as cfg
from game import savegame
from game.mapui import paint_map, pixel

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
world = game.world
ter = world.terrain
phys = world.physics
veg = world.vegetation
br = world.bridge
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def quiet():
    for c in game.creatures.all:
        c.sight = 0.0
        c.hearing = 0.0
    game.hud.clear_messages()


def messages():
    return [line[2] for line in game.hud.lines]


def walk(way, seconds, reach=1.2):
    """Walk the ranger along a way with the game's own movement: (arrived?, seconds, lowest, highest)."""
    leg = 0
    t0 = game.clock
    low = high = p.z
    while leg < len(way) and game.clock - t0 < seconds:
        tx, ty = way[leg]
        if math.hypot(tx - p.x, ty - p.y) < reach:
            leg += 1
            continue
        p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
        inp.move_y = 1.0
        step(game)
        low, high = min(low, p.z), max(high, p.z)
    inp.move_y = 0.0
    step(game, 5)
    return leg >= len(way), game.clock - t0, low, high


quiet()
world.sky.set_hour(11.0)

# ====================================================================== the land
ex, ey, ez = ter.beyond_samples
check("the old land is where it was: the camp, the tower, the far meadow and the trail down to it",
      ter.camp_base == 1.81 or abs(ter.height(*cfg.CAMP_POS) - ter.camp_base) < 0.05, "%.2f" % ter.camp_base)
check("the world goes on 364 m further east (to the farm and beyond)", ter.x1 == 780.0 and ter.hmap.shape == (417, 989),
      str(ter.hmap.shape))
check("from the far meadow the trail falls gently, down to the great river, and rises a little to the fields",
      abs(ez[0] - ter.high_samples[2][2][-1]) < 0.3 and 44.0 < ez[0] < 47.0 and 32.0 < float(ez[len(ez) // 2]) < 35.0
      and 35.0 < ez[-1] < 39.0, "%.1f .. %.1f .. %.1f" % (ez[0], ez[len(ez) // 2], ez[-1]))
steep = max(abs(float(ez[i + 1] - ez[i])) for i in range(len(ez) - 1))
check("nowhere steeper than a man walks with ease", steep < 0.32, "%.2f m per metre" % steep)
xs = [430.0 + 4.0 * k for k in range(12)]
check("the far meadow is wider and goes on eastwards: open grass along the trail, no tree on it",
      all(ter.beyond_open(x, cfg.BEYOND_AXIS) > 0.9 for x in xs)
      and not any(370.0 < x < 475.0 and abs(y - cfg.BEYOND_AXIS) < 18.0 for x, y, _k in veg.tree_positions))
forest = [(x, y) for x, y, _k in veg.tree_positions if 480.0 < x < 524.0 and -80.0 < y < 10.0]
forest2 = [(x, y) for x, y, _k in veg.tree_positions if 556.0 < x < 590.0 and -80.0 < y < 10.0]
check("then it ends in a forest; beyond the river the land lies open, but for a few trees along the bank",
      len(forest) > 60 and len(forest2) < 12, "%d and %d trees" % (len(forest), len(forest2)))
fx, fy = cfg.FIELDS["centre"]
check("and ends in open land: a meadow and a field of grain, no trees on them",
      ter.beyond_open(fx, fy) > 0.9 and ter.grain_at(622.0, -58.0) > 0.9
      and not any(math.hypot((x - fx) / 30.0, (y - fy) / 36.0) < 1.0 for x, y, _k in veg.tree_positions))
check("the grain stands in the field: ripe stalks, and no grass among them", veg.grain_count > 6000
      and ter.mask_at(ter.mask_dirt, 622.0, -58.0) > 0.6, "%d stalks" % veg.grain_count)
check("hills close the valley in the north and the south",
      ter.height(470.0, 60.0) > ter.height(470.0, -36.0) + 14.0 and ter.height(470.0, -130.0) > ter.height(470.0, -36.0) + 14.0)

# ====================================================================== the great river
g = ter.great
lvl_n, lvl_s = cfg.GREAT_RIVER_LEVEL
check("a great river runs across the valley from the north down to the south",
      ter.water_level(540.0, -36.0) > ter.height(540.0, -36.0) + 2.0 and ter.water_level(548.0, 62.0) > ter.water_level(545.0, -84.0)
      and ter.in_river(540.0, -36.0), "%.1f m deep" % (ter.water_level(540.0, -36.0) - ter.height(540.0, -36.0)))
check("about eighteen metres wide", ter.in_river(532.5, -36.0) and ter.in_river(548.5, -36.0)
      and not ter.in_river(527.0, -36.0) and not ter.in_river(554.0, -36.0))
b = ter.bridge
check("a wooden bridge carries the trail over it, from land to land",
      b["s1"] - b["s0"] > 26.0 and abs(b["z0"] - ter.height(*br.world(b["s0"] + 0.4, 0.0))) < 0.25
      and abs(b["z1"] - ter.height(*br.world(b["s1"] - 0.4, 0.0))) < 0.25 and br.top(0.0) > b["water"] + 3.0,
      "%.1f m long, %.1f m over the water" % (b["s1"] - b["s0"], br.top(0.0) - b["water"]))

# ====================================================================== the walk there and back
ox, oy, oz = ter.orc_post
place(game, cfg.DESCENT[-2][0], cfg.DESCENT[-2][1])
step(game, 10)
way = list(cfg.BEYOND_TRAIL)
on_deck = []
real_step = step


def walk_watch(way, seconds):
    """walk(), noting the ranger's feet over the middle of the river."""
    leg = 0
    t0 = game.clock
    while leg < len(way) and game.clock - t0 < seconds:
        tx, ty = way[leg]
        if math.hypot(tx - p.x, ty - p.y) < 1.2:
            leg += 1
            continue
        p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
        inp.move_y = 1.0
        step(game)
        if abs(p.x - b["x"]) < 6.0 and abs(p.y - b["y"]) < 2.0:
            on_deck.append(p.z - b["water"])
    inp.move_y = 0.0
    step(game, 5)
    return leg >= len(way), game.clock - t0


ok, secs = walk_watch(way, 150.0)
check("the ranger walks the whole trail from the far meadow to the fields", ok and math.hypot(p.x - way[-1][0], p.y - way[-1][1]) < 2.0,
      "%.0f s, at (%.0f, %.0f)" % (secs, p.x, p.y))
check("over the bridge, dry-shod: high over the water all the way across", on_deck and min(on_deck) > 3.0 and not p.swimming,
      "%.1f .. %.1f m over the water" % (min(on_deck), max(on_deck)) if on_deck else "never over the river")
check("the fields' name comes up as he arrives", game.flags.get("seen_fields") and game.flags.get("seen_river"))
on_deck.clear()
ok, secs = walk_watch(way[::-1], 150.0)
check("and back again to the far meadow", ok and math.hypot(p.x - way[0][0], p.y - way[0][1]) < 2.0 and min(on_deck) > 3.0,
      "%.0f s" % secs)

# ====================================================================== the bridge and the river
bx, by = br.world(0.0, 0.0)
p.x, p.y, p.z = bx, by, br.top(0.0) + 0.05
p.vx = p.vy = p.vz = 0.0
step(game, 20)
check("on the middle of the bridge he stands on its planks", abs(p.z - br.top(0.0)) < 0.08 and p.on_ground, "%.2f" % (p.z - br.top(0.0)))
left = br.world(0.0, 10.0)
for _ in range(120):
    p.yaw = math.degrees(math.atan2(-(left[0] - p.x), left[1] - p.y)) % 360.0
    inp.move_y = 1.0
    step(game)
inp.move_y = 0.0
step(game, 5)
s_, t_ = br.local(p.x, p.y)
check("its rail keeps him on it", abs(t_) < br.half_w and p.z > b["water"] + 2.5, "%.2f m from its middle" % t_)
# a swim under it, from the south side to the north side
sx, sy = br.world(-3.0, -8.0)
p.x, p.y = sx, sy
p.z = b["water"] - 0.4
p.vx = p.vy = p.vz = 0.0
step(game, 30)
check("in the river he swims", p.swimming, "z %.2f, water %.2f" % (p.z, b["water"]))
nx_, ny_ = br.world(-3.0, 8.0)
for _ in range(60 * 10):
    p.yaw = math.degrees(math.atan2(-(nx_ - p.x), ny_ - p.y)) % 360.0
    inp.move_y = 1.0
    step(game)
    if math.hypot(nx_ - p.x, ny_ - p.y) < 1.0:
        break
inp.move_y = 0.0
step(game, 5)
s_, t_ = br.local(p.x, p.y)
check("and can swim under the bridge, between its posts", t_ > 4.0, "%.1f m past it" % t_)
# out of the water on the far bank
for _ in range(60 * 12):
    p.yaw = 270.0                                       # east
    inp.move_y = 1.0
    step(game)
inp.move_y = 0.0
step(game, 5)
check("and climb out on its bank", not p.swimming and p.x > b["x"] + 12.0 and p.z > b["water"] + 1.0,
      "at x %.0f, %.1f m over the water" % (p.x, p.z - b["water"]))
check("he hears the river", world.river.nearest_brook(p.x, p.y)[0] > 520.0)

# ====================================================================== the edges of the world
quiet()
place(game, 730.0, -100.0)
step(game, 5)
heard = set()
for _ in range(60 * 12):
    p.yaw = 270.0
    inp.move_y = 1.0
    step(game)
    heard.update(messages())
inp.move_y = 0.0
step(game, 5)
check("eastwards the world ends beyond the farm", cfg.EAST_ROAM[1] - 1.0 < p.x <= cfg.EAST_ROAM[1] + 0.01
      and any("another day" in m for m in heard), "x %.1f, %s" % (p.x, sorted(heard)[:1]))
quiet()
place(game, 541.0, 20.0)
step(game, 5)
heard = set()
game._edge_told = -99.0
for _ in range(60 * 10):
    p.yaw = 0.0
    inp.move_y = 1.0
    step(game)
    heard.update(messages())
inp.move_y = 0.0
step(game, 5)
check("and along the river the valley goes on into wild hills, where he does not go",
      p.y <= cfg.BEYOND_EAST[3] + 0.01 and any("wild hills" in m for m in heard), "y %.1f" % p.y)
check("the high country and the land beyond it join: he can roam from one to the other",
      phys.roam(400.0, -36.0) == (400.0, -36.0) and phys.roam(500.0, -36.0) == (500.0, -36.0)
      and phys.roam(500.0, 80.0) != (500.0, 80.0))

# ====================================================================== the map, saving, drawing
img = paint_map(world, 300)
i, j = pixel(541.0, 30.0, 300)
i2, j2 = pixel(622.0, -58.0, 300)
check("the map shows the land beyond: the great river and the field of grain",
      img[i, j, 2] > img[i, j, 0] and img[i2, j2, 0] > img[i2, j2, 2] + 0.15, "%s %s" % (img[i, j], img[i2, j2]))
check("a saved game says where he is", savegame.place_name(541.0, -36.0) == "by the great river"
      and savegame.place_name(622.0, -40.0) == "at the fields" and savegame.place_name(480.0, -36.0) == "beyond the far meadow")
place(game, cfg.CAMP_POS[0], cfg.CAMP_POS[1])
step(game, 5)
hidden = all(n.isHidden() for n in world.beyond_nodes)
place(game, 470.0, -36.0)
step(game, 5)
shown = not any(n.isHidden() for n in world.beyond_nodes)
check("what grows beyond the far meadow is drawn only while the eye is not far away in the west", hidden and shown)
check("saving there", game.save_game("slot5"))
step(game, 2)
check("loading", game.load_game("slot5"))
step(game, 5)
p = game.player
check("he is where he was", abs(p.x - 470.0) < 0.5 and abs(p.y + 36.0) < 0.5)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
