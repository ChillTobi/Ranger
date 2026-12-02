"""The old diggings north of the orcs' place, and the land east of the great river with the farm (the
user's wishes after the land beyond the far meadow): the path along the glacier, the yard and the short
gallery; the open grassland, the fields of grain, the track, the house, the stable and its loft, the
garden and the hemp, walls and fences; Amara, Bram and Tiko at their work, in the evening and at night,
talking to them; the horses; the map."""
import math
import sys

from harness import place, shot, start, step

from game import config as cfg
from game.mapui import paint_map, pixel

game = start(size=(480, 270), shadows=0, grass=0)
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
world = game.world
ter = world.terrain
phys = world.physics
farm = world.farm
cr = game.creatures.by_id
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


def walk(tx, ty, seconds, reach=0.6):
    """Walk the ranger straight at a place with the game's own movement. True if he got there."""
    t0 = game.clock
    while game.clock - t0 < seconds and math.hypot(tx - p.x, ty - p.y) > reach:
        p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
        inp.move_y = 1.0
        step(game)
    inp.move_y = 0.0
    step(game, 5)
    return math.hypot(tx - p.x, ty - p.y) <= reach


quiet()
world.sky.set_hour(11.0)

# ====================================================================== the old diggings
mx, my, mz = ter.mining_samples
steep = max(abs(float(mz[i + 1] - mz[i])) for i in range(len(mz) - 1))
check("a path leaves the orcs' place northwards, nowhere steeper than a man walks with ease",
      abs(mz[0] - ter.orc_post[2]) < 0.3 and steep < 0.32, "%.2f m per metre" % steep)
check("... along the glacier: ice lies west of it all the way, none on it",
      all(ter.ice_at(float(x), float(y)) < 0.3 for x, y in zip(mx[12::6], my[12::6]))
      and sum(1 for x, y in zip(mx[20::8], my[20::8]) if max(ter.ice_at(float(x) - d, float(y)) for d in range(8, 30, 2)) > 0.5)
      >= len(mx[20::8]) * 0.6)
yx, yy, yz = ter.mining_yard
check("it ends in a level yard at the foot of a steep face of rock",
      all(abs(ter.height(yx + dx, yy + dy) - yz) < 0.15 for dx, dy in ((-4, 0), (4, 0), (0, -4), (0, 3)))
      and ter.roof_at(yx, yy + 16.0) > yz + 12.0, "yard %.1f m, the face rises to %.1f m" % (yz, ter.roof_at(yx, yy + 16.0)))
ad = ter.adit
length = ad["back_r"] - ad["gate_r"]
check("an adit goes into the mountain, but not far: 11 m", abs(length - 11.0) < 0.5 and ad["back_r"] - ad["lip_r"] < 8.0,
      "%.1f m, %.1f m of it under rock" % (length, ad["back_r"] - ad["lip_r"]))
gx, gy = ad["gate"]
bx, by = ad["back"]
ux, uy = ad["dir"]
inside = (gx + ux * 8.0, gy + uy * 8.0)
check("rock over it: a roof, with room to stand under it", ter.roof_span(*inside) is not None
      and ter.roof_span(*inside)[0] - ter.height(*inside) > 2.1, str(ter.roof_span(*inside)))
place(game, yx, yy - 3.0, 0.0, 0.0)
quiet()
ok = walk(inside[0], inside[1], 20.0)
check("the ranger walks from the yard into the gallery", ok, "%.1f %.1f" % (p.x, p.y))
walk(bx, by, 6.0)
check("... and no further than the fallen rock at its end", math.hypot(p.x - bx, p.y - by) > 1.2
      and (p.x - gx) * ux + (p.y - gy) * uy < length - 1.0, "%.1f m from its back" % math.hypot(p.x - bx, p.y - by))
shot(game, "farm_adit")
check("the place has a name for the save list", __import__("game.savegame", fromlist=["x"]).place_name(yx, yy)
      == "at the old diggings")
# the orcs' patrol does not go up there
orcs = [c for c in game.creatures.all if c.id.startswith("orc_")]
check("the orcs' patrol stays on the old trail", orcs and all(all(py < -50.0 for _px, py in getattr(o, "patrol", []) or [])
                                                           for o in orcs))

# ====================================================================== the land east of the river
check("the world goes on further east, to the farm and beyond it", ter.x1 == 780.0, str(ter.x1))
xs = [575.0 + 15.0 * k for k in range(12)]
check("east of the river the land lies open: grassland north and south along it",
      all(ter.beyond_open(600.0, y) > 0.9 for y in (-140.0, -100.0, -60.0, 0.0, 40.0, 80.0))
      and all(ter.beyond_open(x, -36.0) > 0.9 for x in xs))
ex0, ex1, ey0, ey1 = cfg.EAST_ROAM
trees_east = [(x, y) for x, y, _k in world.vegetation.tree_positions
              if ex0 < x < ex1 - 10.0 and ey0 + 10.0 < y < ey1 - 10.0 and ter.east_of_river(x, y) > 0.0]
bank = [q for q in trees_east if ter.east_of_river(*q) < 30.0]
check("a few trees along its bank, none out on the grassland", 0 < len(bank) < 60 and len(trees_east) - len(bank) < 4,
      "%d by the bank, %d elsewhere" % (len(bank), len(trees_east) - len(bank)))
check("five fields of grain now", len(cfg.GRAIN_FIELDS) == 5 and all(
    ter.grain_at((g["x"][0] + g["x"][1]) * 0.5, (g["y"][0] + g["y"][1]) * 0.5) > 0.9 for g in cfg.GRAIN_FIELDS)
      and world.vegetation.grain_count > 40000, "%d stalks" % world.vegetation.grain_count)
fx, fy, fz = ter.farm_samples
steep = max(abs(float(fz[i + 1] - fz[i])) for i in range(len(fz) - 1))
check("a track goes on from the trail's end to the farm's yard", steep < 0.32 and math.hypot(fx[-1] - cfg.FARM["yard"][0],
                                                                                         fy[-1] - cfg.FARM["yard"][1]) < 1.0)
check("the ranger may roam the grassland", phys.roam(700.0, 80.0) == (700.0, 80.0) and phys.roam(600.0, -140.0) == (600.0, -140.0)
      and phys.roam(790.0, 0.0) != (790.0, 0.0))

# ====================================================================== the farm's buildings
h = farm.house
L = farm.level
hw, hd = cfg.FARM["house_size"]
gx0, gx1, gy0, gy1 = cfg.FARM["garden"]
check("the garden is at least twice the size of the house", (gx1 - gx0) * (gy1 - gy0) >= 2.0 * hw * hd,
      "%.0f m2 against %.0f m2" % ((gx1 - gx0) * (gy1 - gy0), hw * hd))
place(game, farm.door[0], farm.door[1] - 1.5, 0.0, 0.0)
quiet()
check("the ranger goes into the house by its door", walk(farm.door_in[0], farm.door_in[1], 10.0) and p.z > L + 0.05,
      "%.2f" % p.z)
walk(h.x0 - 3.0, farm.door_in[1], 5.0)
check("... but not through its walls", h.inside(p.x, p.y), "%.1f %.1f" % (p.x, p.y))
check("... and the roof over him", phys.ceiling(p.x, p.y, p.z, 1.8) is None and h.roof_top(p.x, p.y) > p.z + 2.4)
shot(game, "farm_house_in")
s = farm.stable
sx0, sy0, sz0, sx1, sy1, sz1 = farm.stair
place(game, sx0, sy0 - 2.5, 0.0, 0.0)
quiet()
walk(sx0, sy0, 8.0)
ok = walk(sx1, sy1, 12.0)
check("a stair in the stable goes up to the loft", ok and abs(p.z - sz1) < 0.1, "%.2f (loft %.2f)" % (p.z, sz1))
lx, ly, lz = farm.loft
walk(lx, ly, 10.0, reach=1.5)
check("... where hay, sacks and crates are kept", abs(p.z - lz) < 0.1 and math.hypot(p.x - lx, p.y - ly) < 1.6,
      "%.2f" % p.z)
shot(game, "farm_loft")
place(game, 733.0, gy0 - 4.0, 0.0, 0.0)
quiet()
walk(733.0, gy0 + 3.0, 5.0)
check("a fence round the garden", p.y < gy0, "%.1f" % p.y)
place(game, farm.garden_gate[0] - 2.0, farm.garden_gate[1], 0.0, 0.0)
quiet()
check("... with a gate towards the house", walk(farm.garden_gate[0] + 3.0, farm.garden_gate[1], 8.0))
check("potatoes, cabbage, beetroot and pumpkins grow in it", set(farm.rows) == {"potato", "cabbage", "beetroot", "pumpkin"})
check("hemp grows north of the house", farm.hemp_count > 300, str(farm.hemp_count))

# ====================================================================== the farm folk
amara, bram, tiko = cr["amara"], cr["bram"], cr["tiko"]
step(game, 30)
check("Amara stands at the kitchen fire and stirs the pot", math.hypot(amara.x - farm.cook_spot[0], amara.y - farm.cook_spot[1]) < 0.3
      and amara.body.action == "cook" and world.farm_fire.lit and world.farm_fire.pot is not None)
check("Bram digs in the garden with his spade", math.hypot(bram.x - farm.dig_spot[0], bram.y - farm.dig_spot[1]) < 0.3
      and bram.body.action == "dig" and bram.in_hands == "spade")
check("Tiko kneels beside him and gathers the potatoes", math.hypot(tiko.x - farm.gather_spot[0], tiko.y - farm.gather_spot[1]) < 0.3
      and tiko.body.action == "gather" and tiko.body.crouch > 0.5)
from game.humanoid import LOOKS
check("dark-skinned, all three", all(sum(LOOKS[k]["skin"]) < 0.9 for k in ("farmwife", "farmer", "farmboy")))
check("she has long hair to her hips, he is bald under his hat, the boy has short black hair and a straw hat",
      LOOKS["farmwife"].get("hair_hips") and LOOKS["farmer"].get("bald") and LOOKS["farmer"].get("hat")
      and LOOKS["farmboy"].get("hat_style") == "straw" and sum(LOOKS["farmboy"]["hair"]) < 0.2
      and not LOOKS["farmboy"].get("long_hair"))
place(game, 727.5, -17.0, 0.0, 0.0)
quiet()
step(game, 10)
shot(game, "farm_garden")
check("they do not know him: no names", bram.prompt(game) == "Talk to the farmer" and tiko.prompt(game) == "Talk to the boy")
text, opts = bram.dialogue(game)
check("Bram greets a stranger, friendly but wary", "not from around here" in text, text[:50])
labels = [o[0] for o in opts]
nxt = dict(opts)["Is this your farm?"]()
check("he tells his name when asked about the farm", bram.prompt(game) == "Talk to Bram" and nxt is not None)
text, opts = bram.dialogue(game)
d = dict(opts)
check("he knows of the old diggings", "What lies in the mountains north of the pass?" in d
      and "silver" in d["What lies in the mountains north of the pass?"]()[0])
text, opts = tiko.dialogue(game)
check("Tiko asks about the bow and wolves", "wolf" in text)
dict(opts)["What is your name?"]()
check("... and tells his name", tiko.known)
text, opts = amara.dialogue(game)
check("Amara is startled by a stranger at her fire", "start" in text)
dict(opts)["Who are you?"]()
inv = p.inventory
before = inv.count("potato")
text, opts = amara.dialogue(game)
d = dict(opts)
check("... once she knows him, she spares some food", "Could you spare a little food?" in d)
d["Could you spare a little food?"]()
check("... three potatoes and a loaf", inv.count("potato") == before + 3, "%d -> %d" % (before, inv.count("potato")))
text, opts = amara.dialogue(game)
check("... once", "Could you spare a little food?" not in dict(opts))

# the horses
bess, hob = cr["horse_bess"], cr["horse_hob"]
check("two horses stand in the stalls", all(s.inside(hz.x, hz.y) for hz in (bess, hob)) and bess.model != hob.model)
check("nobody shoots them", bess.ray_hit((bess.x - 5.0, bess.y, bess.z + 1.4), (1.0, 0.0, 0.0), 10.0) is None)
game.messages_seen = []
bess.interact(game)
check("the ranger may stroke them", game.flags.get("horse_horse_bess") and bess.prompt(game) == "Stroke Bess")

# their evening and night
world.sky.set_hour(19.2)
quiet()
step(game, 10)
t0 = game.clock
while game.clock - t0 < 50.0 and (bram.path or tiko.path):
    step(game)
step(game, 60)
check("in the evening the two come in and sit at the table", h.inside(bram.x, bram.y) and h.inside(tiko.x, tiko.y)
      and bram.body.sit > 0.8 and tiko.body.sit > 0.8, "%.1f %.1f / %.1f %.1f" % (bram.x, bram.y, tiko.x, tiko.y))
world.sky.set_hour(22.2)
t0 = game.clock
while game.clock - t0 < 60.0 and not (amara.lying and bram.lying and tiko.away):
    step(game)
check("at night Amara and Bram lie in the bed, Tiko sleeps in the loft", amara.lying and bram.lying and tiko.away
      and amara.prompt(game) is None)
world.sky.set_hour(7.3)
step(game, 10)
t0 = game.clock
while game.clock - t0 < 60.0 and (bram.path or tiko.path):
    step(game)
step(game, 30)
check("in the morning they are back at work", bram.body.action == "dig" and tiko.body.action == "gather"
      and amara.body.action == "cook")

# ====================================================================== the map
img = paint_map(world, 300)
r, c = pixel(cfg.FARM["house"][0], cfg.FARM["house"][1], 300)
check("the farm is on the map", img.shape[1] > c and sum(img[r, c]) < 1.2, str(img[r, c]))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
