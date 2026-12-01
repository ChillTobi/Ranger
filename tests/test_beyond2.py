"""The second list about the land beyond the far meadow: fish in the great river and fishing there,
stones in its water, animals (a wolf pack, deer, rabbits), things to gather, small birds, the ranges
that end in cliffs at the river, the glacier over the north of the valley, the path north from the
far meadow; and the stream into the lake, whose ripples now always run downstream."""
import math
import sys

import numpy as np
from harness import place, start, step

from game import config as cfg
from game import river as rv
from game.beyond import BEYOND_X0

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
world = game.world
ter = world.terrain
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def messages():
    return [line[2] for line in game.hud.lines]


def walk(way, seconds, reach=1.2):
    leg = 0
    t0 = game.clock
    while leg < len(way) and game.clock - t0 < seconds:
        tx, ty = way[leg]
        if math.hypot(tx - p.x, ty - p.y) < reach:
            leg += 1
            continue
        p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
        inp.move_y = 1.0
        step(game)
    inp.move_y = 0.0
    step(game, 5)
    return leg >= len(way), game.clock - t0


for c in game.creatures.all:
    if c.kind == "wolf":
        c.sense_base = c.sense_speed = 0.0          # (the wolves are tested on their own, below)
game.hud.clear_messages()
world.sky.set_hour(11.0)
b = ter.bridge

# ====================================================================== fishing in the great river
river_fish = [f for f in game.wildlife.fish if f.river]
check("fish swim in the great river", len(river_fish) >= 8 and all(ter.in_great_river(f.x, f.y) for f in river_fish),
      "%d fish" % len(river_fish))
place(game, b["x"] - 4.0, b["y"] + 20.0, 270.0)
step(game, 60 * 20)
check("and keep to it", all(ter.in_great_river(f.x, f.y) and f.z < ter.water_level(f.x, f.y) for f in river_fish if f.shown))
place(game, b["x"] - 14.0, b["y"] + 12.0, 270.0, -10.0)
step(game, 10)
p.inventory.add("rod", 1)
p.inventory.add("worm", 5)
p.select("rod")
step(game, 40)
game.hud.clear_messages()
p._cast()
step(game, 3)
check("a line cast from its bank lands in its water (not 'the line has to land in the water')",
      p.fish is not None and ter.in_great_river(p.fish["pos"][0], p.fish["pos"][1])
      and not any("land in the water" in m for m in messages()), str(messages()[:1]))
p._reel_in()
p.select("fist")
step(game, 10)

# ====================================================================== stones in the water
stones = world.beyond_land.stones
wet = [s for s in stones if ter.in_great_river(s[0], s[1])]
check("stones lie in the great river and on its banks", len(stones) >= 30 and len(wet) >= 15
      and all(math.hypot(x - b["x"], y - b["y"]) > 17.0 for x, y, _s in stones), "%d, %d in the water" % (len(stones), len(wet)))

# ====================================================================== animals
beyond = [c for c in game.creatures.all if c.id.startswith(("beyond_", "pack_"))]
pack = [c for c in beyond if c.kind == "wolf"]
check("animals live beyond the far meadow: deer, rabbits and a pack of wolves",
      sum(c.kind == "deer" for c in beyond) >= 4 and sum(c.kind == "rabbit" for c in beyond) >= 4 and len(pack) == 4)
check("the pack keeps together, apart from the valley's two wolves",
      all(len(w._others()) == 3 and all(c.pack == "beyond" for c in w._others()) for w in pack)
      and all(c.pack == "valley" for c in game.creatures.by_id["wolf_0"]._others()))
place(game, 640.0, -60.0)                           # (far from all of them)
step(game, 60 * 60)
check("after a minute they are all still in their land, out of the deep water",
      all(c.x > BEYOND_X0 - 1.0 and world.physics.roam(c.x, c.y) == (c.x, c.y)
          and not (ter.in_river(c.x, c.y) and ter.water_level(c.x, c.y) - ter.height(c.x, c.y) > 0.6) for c in beyond if c.alive),
      str([(c.id, round(c.x), round(c.y)) for c in beyond if c.x < BEYOND_X0 + 2.0]))
w0 = pack[0]
w0.sense_base, w0.sense_speed = type(w0).sense_base, type(w0).sense_speed
for w in pack:
    w.sense_base, w.sense_speed = type(w).sense_base, type(w).sense_speed
place(game, w0.x + 12.0, w0.y)
said = set()
for _ in range(60 * 4):
    step(game)
    said.update(messages())
check("the pack growls at a ranger who comes too near", any(w.state in ("warn",) + w.FIGHT for w in pack)
      or any("growls" in m for m in said), str([w.state for w in pack]))
place(game, 640.0, -60.0)
step(game, 60 * 3)

# ====================================================================== things to gather
spawns = [e for e in game.pickups.world_spawns() if e[0].startswith("b")]
kinds = {e[1] for e in spawns}
check("wood, plants, mushrooms, acorns, resin, worms and feathers to gather there",
      {"wood", "yarrow", "blowball", "thistle", "wild_garlic", "carrot", "mushroom", "acorn", "resin", "worm", "feather"} <= kinds
      and all(e[3][0] > BEYOND_X0 for e in spawns), str(sorted(kinds)))
wood = [q for q in game.pickups.items if q.fixed_id and q.fixed_id.startswith("bw")]
q = wood[0]
place(game, q.pos[0] + 1.0, q.pos[1])
step(game, 5)
n0 = p.inventory.count("wood")
q.interact(game)
step(game, 2)
check("a branch can be picked up", p.inventory.count("wood") > n0 or q.fixed_id in game.pickups.taken, "%d -> %d" % (n0, p.inventory.count("wood")))
bushes = [bb for bb in game.bushes if bb.xy[0] > BEYOND_X0]
check("berry bushes and wild roses grow there", len(bushes) >= 6, "%d" % len(bushes))

# ====================================================================== birds
f = game.birds.flocks[0]
ax, ay = f["at"]
place(game, ax + 30.0, ay + 20.0)
step(game, 30)
was = f["state"]
place(game, ax + 3.0, ay + 1.0)
step(game, 20)
check("small birds peck on the meadow and fly up when the ranger comes near", was == "ground" and f["state"] == "fly", was + " -> " + f["state"])
place(game, ax + 60.0, ay + 30.0)
step(game, 60 * 12)
check("and come down again somewhere else", f["state"] == "ground" and f["at"] != (ax, ay), str(f["at"]))

# ====================================================================== the land: cliffs, glacier, path north
for y in (34.0, -100.0):
    xs = np.arange(495.0, 535.0, 0.5)
    hs = [ter.height(x, y) for x in xs]
    drop = max(hs[i] - hs[i + 8] for i in range(len(hs) - 8))          # over 4 m
    check("the range %s of the trail ends at the river in a cliff" % ("north" if y > 0 else "south"), drop > 7.0,
          "%.1f m down over 4 m" % drop)
west = ter.height(500.0, 50.0)
east = ter.height(580.0, 50.0)
check("and falls away eastwards; east of the river the land is low", ter.height(450.0, 60.0) > west - 6.0 and east < west - 8.0,
      "%.0f, %.0f, %.0f m" % (ter.height(450.0, 60.0), west, east))
check("the glacier covers the mountains north of the valley and east of it, and not its west",
      ter.ice_at(0.0, 195.0) > 0.5 and ter.ice_at(100.0, 170.0) > 0.5 and ter.ice_at(200.0, 120.0) > 0.5
      and ter.ice_at(-170.0, 60.0) < 0.1 and ter.ice_at(-150.0, -100.0) < 0.1)
check("but not inside the valley's ring", all(ter.ice_at(r * math.cos(a), r * math.sin(a)) < 0.05
                                              for r in (60.0, 120.0, 135.0) for a in np.linspace(0.0, math.tau, 24)))
ns = ter.north_samples
steep = max(abs(float(ns[2][i + 1] - ns[2][i])) for i in range(len(ns[2]) - 1))
check("a path leaves the trail on the far meadow and climbs north into the mountains", ter.north_end[2] > ns[2][0] + 12.0
      and steep < 0.45, "%.0f m up, steepest %.2f" % (ter.north_end[2] - ns[2][0], steep))
place(game, cfg.NORTH_PATH[0][0], cfg.NORTH_PATH[0][1])
step(game, 5)
game.hud.clear_messages()
said = set()
leg = 0
t0 = game.clock
way = list(cfg.NORTH_PATH)
while leg < len(way) and game.clock - t0 < 80.0:
    tx, ty = way[leg]
    if math.hypot(tx - p.x, ty - p.y) < 1.2:
        leg += 1
        continue
    p.yaw = math.degrees(math.atan2(-(tx - p.x), ty - p.y)) % 360.0
    inp.move_y = 1.0
    step(game)
    said.update(messages())
inp.move_y = 0.0
step(game, 30)
said.update(messages())
check("the ranger walks it up to its end, where it goes on 'another day'", leg == len(way)
      and any("climbs on into the mountains" in m for m in said), "leg %d of %d" % (leg, len(way)))
ok, secs = walk(way[::-1], 80.0)
check("and back down to the trail", ok, "%.0f s" % secs)

# ====================================================================== the stream into the lake
low = [s for s in ter.river["sections"] if s["kind"] == "lower"][0]
grad = np.abs(np.gradient(low["z"], low["s"]))
speed = np.clip(0.22 + grad * 1.6, 0.0, 1.0)
flow = rv._flow_coord(low["s"], speed)
from game import shaders
check("the ripples of the stream run downstream all the way into the lake (the time the water takes, not a speed "
      "times the clock)", bool(np.all(np.diff(flow) > 0.0)) and "float run = 0.8 * u_time;" in shaders.STREAM_FS)

print("FAILS:", fails)
sys.exit(1 if fails else 0)
