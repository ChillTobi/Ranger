"""Combat checks: bandit senses, melee, parry, block, sneak attack, archer, tower chase, death."""
import math
import sys

from harness import place, shot, start, step

game = start()
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
fails = 0
tower = game.world.tower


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


def only(*ids):
    """Take everybody else out of the scene."""
    for c in game.creatures.all:
        if c.hostile and c.id not in ids:
            c.alive = False
            c.removed = True
            c.looted = True
            c.node.hide()


def fresh():
    game.new_game()
    step(game, 5)
    inp.release_all()


guard = by_id("bandit_guard")
print("guard at", round(guard.x, 1), round(guard.y, 1), "yaw", round(guard.yaw), "tower", tower.cx, tower.cy)

# ---------------------------------------------------------------- A: being found and struck
only("bandit_guard")
fx, fy = -math.sin(math.radians(guard.yaw)), math.cos(math.radians(guard.yaw))
place(game, guard.x + fx * 14.0, guard.y + fy * 14.0)
aim_at(guard.x, guard.y, guard.z + 1.4)
t_spot = t_hit = None
for i in range(900):
    step(game)
    aim_at(guard.x, guard.y, guard.z + 1.4)
    if t_spot is None and guard.state in ("alert", "chase"):
        t_spot = i / 60.0
    if p.health < 100.0:
        t_hit = i / 60.0
        break
check("guard notices a ranger standing in front of him", t_spot is not None, "after %s s" % t_spot)
check("guard reaches and hits the ranger", t_hit is not None, "after %s s, health %.0f" % (t_hit, p.health))
shot(game, "g3_fight")

# ---------------------------------------------------------------- B: parry at the last moment
p.health = 100.0
p.select("knife")
parried = False
for i in range(900):
    if guard.state == "attack" and guard.timer >= guard.windup - 0.12 and not guard.strike_done:
        inp.mmb_held = True
    step(game)
    aim_at(guard.x, guard.y, guard.z + 1.4)
    if guard.state == "stagger":
        parried = True
        break
    if guard.state != "attack":
        inp.mmb_held = False
inp.mmb_held = False
check("a late guard parries the blow and staggers the bandit", parried and p.health == 100.0,
      "state %s health %.0f" % (guard.state, p.health))

# ---------------------------------------------------------------- C: holding the guard only softens it
step(game, 100)
p.health = 100.0
inp.mmb_held = True
got = None
for i in range(900):
    step(game)
    aim_at(guard.x, guard.y, guard.z + 1.4)
    if p.health < 100.0:
        got = 100.0 - p.health
        break
inp.mmb_held = False
check("a held guard blocks most of the damage", got is not None and got < guard.damage * 0.5, "took %s" % got)

# ---------------------------------------------------------------- D: cutting him down with the axe
p.health = 100.0
p.select("axe")
step(game, 40)
hits = 0
for i in range(1500):
    aim_at(guard.x, guard.y, guard.z + 1.2)
    d = math.hypot(guard.x - p.x, guard.y - p.y)
    inp.lmb = d < 2.4 and p.wstate == "idle"
    step(game)
    if not guard.alive:
        break
check("the axe kills the bandit", not guard.alive, "bandit health %.0f, ranger health %.0f" % (guard.health, p.health))
step(game, 80)
shot(game, "g3_dead_bandit")
place(game, guard.x + 1.0, guard.y + 0.3)
aim_at(guard.x, guard.y, guard.z + 0.3)
step(game, 3)
coins0 = p.inventory.count("coin")
check("the body can be searched", "Search" in game.hud.prompt_text, repr(game.hud.prompt_text))
inp.use = True
step(game, 2)
check("searching gives coins", p.inventory.count("coin") > coins0)

# ---------------------------------------------------------------- E: sneak attack from behind
fresh()
only("bandit_guard")
guard = by_id("bandit_guard")
fx, fy = -math.sin(math.radians(guard.yaw)), math.cos(math.radians(guard.yaw))
inp.duck = True
place(game, guard.x - fx * 6.0, guard.y - fy * 6.0)
p.select("knife")
step(game, 40)
for i in range(400):
    aim_at(guard.x, guard.y, guard.z + 1.2)
    d = math.hypot(guard.x - p.x, guard.y - p.y)
    inp.move_y = 1.0 if d > 1.25 else 0.0
    step(game)
    if d <= 1.25:
        break
check("a crouching ranger reaches his back unseen", guard.state == "guard" and guard.aware < 1.0,
      "state %s aware %.2f dist %.2f" % (guard.state, guard.aware, d))
inp.move_y = 0.0
h0 = guard.health
inp.rmb = True
step(game, 1)
step(game, 40)
check("a stab in the back does heavy damage", h0 - guard.health >= 60.0, "damage %.0f" % (h0 - guard.health))
inp.duck = False

# ---------------------------------------------------------------- F: the archer on the tower
fresh()
only("bandit_archer")
archer = by_id("bandit_archer")
print("archer at", round(archer.x, 1), round(archer.y, 1), "z above base", round(archer.z - tower.base, 2))
fx, fy = math.cos(math.radians(262.0)), math.sin(math.radians(262.0))
place(game, archer.x + fx * 17.0, archer.y + fy * 17.0)
aim_at(archer.x, archer.y, archer.z + 1.4)
shots = 0
seen = set()
for i in range(2400):
    step(game)
    for a in game.projectiles.flying:
        if a.owner is archer and id(a) not in seen:
            seen.add(id(a))
    if p.health < 100.0:
        break
check("the archer sees the ranger and shoots", len(seen) >= 1, "%d arrows, state %s aware %.2f visible %s" % (
    len(seen), archer.state, archer.aware, archer.visible))
check("an arrow finds a ranger who stands still", p.health < 100.0, "health %.0f" % p.health)
shot(game, "g3_archer")
# shoot back
p.select("bow")
step(game, 40)
for n in range(6):
    if not archer.alive:
        break
    inp.rmb_held = True
    for i in range(70):
        d = math.hypot(archer.x - p.x, archer.y - p.y)
        aim_at(archer.x, archer.y, archer.z + 1.62 + 0.5 * 9.81 * (d / 95.0) ** 2)
        step(game)
    inp.rmb_held = False
    step(game, 50)
check("the ranger can shoot the archer down", not archer.alive, "archer health %.0f" % archer.health)

# ---------------------------------------------------------------- G: chased up the stair
fresh()
only("bandit_brute")
brute = by_id("bandit_brute")
from game import tower as tw
x, y, z = tower.point(tw.LEDGE_A0 + 50.0, 1.9, tw.FLOOR_H)
place(game, x, y)
p.z = z
p.cam_z = p.z + p.eye
brute.aware = 1.0
brute.spot(False)
top = 0.0
reached = False
for i in range(1500):
    step(game)
    top = max(top, brute.z - tower.base)
    aim_at(brute.x, brute.y, brute.z + 1.3)
    if p.health < 100.0:
        reached = True
        break
check("the brute climbs the stair after the ranger", top > 4.5, "highest %.2f, ranger z %.2f" % (top, p.z - tower.base))
check("and strikes on the upper floor", reached, "ranger health %.0f, brute state %s" % (p.health, brute.state))
shot(game, "g3_ledge")

# ---------------------------------------------------------------- H: death
p.health = 3.0
for i in range(900):
    step(game)
    if game.state == "dead":
        break
check("the ranger can die", game.state == "dead" and not p.alive)
step(game, 200)
check("the death menu opens", game.menu.is_open and game.menu.current == "dead")
shot(game, "g3_death")
game.new_game()
step(game, 10)
check("a new game starts after death", game.state == "play" and p.alive and p.health == 100.0
      and p.body.death == 0.0 and abs(game.camera.getR()) < 5.0, "body %.2f, camera roll %.1f" % (
          p.body.death, game.camera.getR()))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
