"""Waypoints and fast travel (the user's wish): a waystone at the camp, known from the start, and one by
the bridge over the great river, known once the ranger has been there; on the map their names stand in
a soft glow, a click asks whether to travel; the way takes three hours and leaves the ranger weary (his
stamina comes back at half its pace for five minutes). And more dry wood, in the forest only."""
import math
import sys

from harness import place, start, step

from game import config as cfg

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
world = game.world
ter = world.terrain
phys = world.physics
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def messages():
    return [line[2] for line in game.hud.lines]


for c in game.creatures.all:
    c.sight = 0.0
    if hasattr(c, "sense_base"):
        c.sense_base = c.sense_speed = 0.0
world.sky.set_hour(10.0)
wp = game.waypoints
camp, bridge = wp.by_id("camp"), wp.by_id("bridge")
m = game.map_ui

# ====================================================================== the waystones
check("a waystone stands at the camp and one by the bridge over the great river",
      math.hypot(camp.x - cfg.CAMP_POS[0], camp.y - cfg.CAMP_POS[1]) < 16.0
      and math.hypot(bridge.x - ter.bridge["x"], bridge.y - ter.bridge["y"]) < 30.0
      and any(c.kind == "rock" and math.hypot(c.x - bridge.x, c.y - bridge.y) < 0.1 for c in phys.nearby(bridge.x, bridge.y, 1.0)))
check("the camp's is known from the start, the bridge's not yet", wp.known(camp) and not wp.known(bridge))
game.open_map()
step(game, 3)
shown = {w.id for w, grp, _b in m.waypoints if not grp.isHidden()}
check("so the map shows the camp's name, glowing, and not the bridge's", shown == {"camp"}, str(shown))
game.close_map()
step(game, 3)

# the bridge's becomes known when the ranger comes to it
place(game, bridge.x + 4.0, bridge.y - 3.0)
step(game, 40)
check("coming to the bridge's waystone makes it known", wp.known(bridge) and game.flags.get("wp_bridge")
      and any("waystone" in t for t in messages()), str(messages()[:2]))

# ====================================================================== travel from the bridge to the camp
place(game, bridge.x + 30.0, bridge.y - 6.0)
step(game, 10)
game.hud.clear_messages()
h0 = world.sky.hour
game.open_map()
step(game, 3)
box = [b for w, grp, b in m.waypoints if w.id == "camp"][0]
m.click((box[0] + box[1]) * 0.5, (box[2] + box[3]) * 0.5)
step(game, 3)
check("a click on a waypoint's name asks whether to travel there (the way takes three hours)", game.state == "dialogue"
      and wp.question.target is camp and "3 hours" in game.dialogue.text.getText(), game.state)
game.dialogue.choose(0)
step(game, 5)
was = game.state
step(game, 200)
ax, ay = camp.arrive
check("then the screen goes dark, and he stands at the camp's waystone", was == "travel" and game.state == "play"
      and math.hypot(p.x - ax, p.y - ay) < 0.6 and math.hypot(p.x - camp.x, p.y - camp.y) < 9.0,
      "%s -> %s, %.1f m from the stone" % (was, game.state, math.hypot(p.x - camp.x, p.y - camp.y)))
check("three hours have passed", abs(((world.sky.hour - h0) % 24.0) - 3.0) < 0.05, "%.2f -> %.2f" % (h0, world.sky.hour))
b = p.buffs.get("weary")
check("he is weary from the road for five minutes", b is not None and b[0] == 0.5 and 290.0 < b[1] <= 300.0
      and any("Weary" in s for s, _bad in p.effects()), str(b))

# his stamina comes back at half its pace
p.stamina = 20.0
step(game, 60 * 2)
slow = p.stamina - 20.0
del p.buffs["weary"]
p.stamina = 20.0
step(game, 60 * 2)
fast = p.stamina - 20.0
check("while weary his stamina comes back at half its pace", 0.4 < slow / fast < 0.6, "%.1f against %.1f points" % (slow, fast))

# ====================================================================== refused
game.open_map()
step(game, 3)
game.hud.clear_messages()
m.click((box[0] + box[1]) * 0.5, (box[2] + box[3]) * 0.5)
step(game, 3)
check("not to where he stands", game.state == "map" and any("already" in t for t in messages()), str(messages()[:1]))
game.close_map()
step(game, 3)
wolf = game.creatures.by_id["wolf_0"]
wolf.state = "chase"
game.open_map()
step(game, 3)
game.hud.clear_messages()
box_b = [b_ for w, grp, b_ in m.waypoints if w.id == "bridge"][0]
m.click((box_b[0] + box_b[1]) * 0.5, (box_b[2] + box_b[3]) * 0.5)
step(game, 2)
check("and not while he is hunted", game.state == "map" and any("hunted" in t for t in messages()), str(messages()[:1]))
wolf.state = "prowl"
game.close_map()
step(game, 3)

# ====================================================================== kept in a saved game
p.buffs["weary"] = [0.5, 200.0]
check("saving", game.save_game("slot5"))
step(game, 2)
game.new_game()
step(game, 3)
check("a new game knows only the camp's", not game.waypoints.known(game.waypoints.by_id("bridge")))
check("loading", game.load_game("slot5"))
step(game, 3)
p = game.player
check("a saved game keeps the waypoints found and the weariness", game.waypoints.known(game.waypoints.by_id("bridge"))
      and "weary" in p.buffs, str(p.buffs))

# ====================================================================== more firewood, in the forest only
spawns = game.pickups.world_spawns()
fw = [e for e in spawns if e[0].startswith("fw")]


def in_forest(x, y):
    return sum(1 for c in phys.nearby(x, y, 6.0) if c.kind == "tree" and math.hypot(c.x - x, c.y - y) < 6.0) >= 3


check("more dry branches lie about: in the valley's forest, the high country's and beyond the far meadow",
      len(fw) >= 50 and sum(math.hypot(e[3][0], e[3][1]) < 130.0 for e in fw) >= 25 and sum(e[3][0] > 400.0 for e in fw) >= 5,
      "%d" % len(fw))
check("all of them in the forest: never on a meadow, a path or in the water",
      all(in_forest(e[3][0], e[3][1]) and ter.mask_at(ter.path_dist, e[3][0], e[3][1]) > 2.0 and not ter.in_river(e[3][0], e[3][1])
          for e in fw))

print("FAILS:", fails)
sys.exit(1 if fails else 0)
