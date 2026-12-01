"""Movement checks with the real controller: jump, duck, sprint, swim, tower stair, chest, cliffs, falls."""
import math
import sys

from harness import place, shot, start, step

game = start()
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
tower = game.world.tower
ter = game.world.terrain
from game import config as cfg
from game import tower as tw

fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def quiet():
    for c in game.creatures.all:
        if c.hostile:
            c.alive = False
            c.removed = True
            c.looted = True
            c.node.hide()


def walk_to(x, y, tol=0.35, frames=900, sprint=False):
    inp.sprint = sprint
    for i in range(frames):
        dx, dy = x - p.x, y - p.y
        if math.hypot(dx, dy) < tol:
            break
        p.yaw = math.degrees(math.atan2(-dx, dy)) % 360.0
        inp.move_y = 1.0
        step(game)
    inp.move_y = 0.0
    inp.sprint = False
    return math.hypot(x - p.x, y - p.y)


quiet()
# ---------------------------------------------------------------- walk, sprint, duck
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 10)
y0 = p.y
inp.move_y = 1.0
step(game, 60)
v_walk = (p.y - y0)
inp.sprint = True
st0 = p.stamina
y0 = p.y
step(game, 60)
v_run = p.y - y0
check("walk about 4 m/s, sprint about 7 m/s", 3.6 < v_walk < 4.3 and 6.0 < v_run < 7.2, "%.2f / %.2f" % (v_walk, v_run))
check("sprinting costs stamina", p.stamina < st0 - 8.0, "%.1f -> %.1f" % (st0, p.stamina))
# run laps in the meadow until the breath is gone
low = 100.0
slow = False
for lap in range(8):
    for tx in (48.0, 74.0):
        inp.sprint = True
        for i in range(260):
            dx, dy = tx - p.x, -40.0 - p.y
            if math.hypot(dx, dy) < 1.0:
                break
            p.yaw = math.degrees(math.atan2(-dx, dy)) % 360.0
            inp.move_y = 1.0
            step(game)
            low = min(low, p.stamina)
            if p.stamina < 1.0 or p.exhausted:
                slow = slow or p.speed < 4.6
check("sprint ends when the stamina is gone", low < 2.0 and slow, "lowest stamina %.1f, slowed %s" % (low, slow))
inp.sprint = False
inp.move_y = 0.0
step(game, 500)
check("stamina comes back", p.stamina > 95.0, "%.1f" % p.stamina)
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 5)
check("standing in the meadow, not in the lake", not p.swimming and p.on_ground)
inp.duck = True
step(game, 40)
eye_duck = p.cam_z - p.z
y0 = p.y
inp.move_y = 1.0
step(game, 60)
v_duck = p.y - y0
inp.move_y = 0.0
inp.duck = False
step(game, 40)
eye_up = p.cam_z - p.z
check("ducking lowers the eyes and slows down", eye_duck < 1.3 and eye_up > 1.6 and 1.6 < v_duck < 2.2,
      "eye %.2f / %.2f speed %.2f" % (eye_duck, eye_up, v_duck))

# ---------------------------------------------------------------- jump
z0 = p.z
st0 = p.stamina
inp.jump = True
step(game, 2)
st1 = p.stamina
top = 0.0
for i in range(80):
    step(game)
    top = max(top, p.z - z0)
check("jump is about a metre high and lands again", 0.8 < top < 1.3 and p.on_ground, "top %.2f" % top)
check("jumping costs stamina", st1 < st0 - 5.0, "%.1f -> %.1f" % (st0, st1))

# ---------------------------------------------------------------- trees stop you
t = min(game.world.vegetation.colliders, key=lambda c: (c.x - p.x) ** 2 + (c.y - p.y) ** 2 if c.kind == "tree" else 1e9)
place(game, t.x, t.y - 4.0, 0.0)
inp.move_y = 1.0
step(game, 150)
inp.move_y = 0.0
d = math.hypot(p.x - t.x, p.y - t.y)
check("a tree trunk is solid", d >= t.r + cfg.PLAYER_RADIUS - 0.02, "dist %.2f radius %.2f" % (d, t.r))

# ---------------------------------------------------------------- swimming
lx, ly = cfg.LAKE_CENTER
place(game, lx - 46.0, ly, 270.0, 0.0)
left = walk_to(lx, ly, tol=1.0, frames=1500)
depth = cfg.WATER_LEVEL - ter.height(p.x, p.y)
check("the ranger swims across deep water", p.swimming and depth > 3.0 and abs((p.z + 1.38) - cfg.WATER_LEVEL) < 0.2,
      "left %.1f depth %.2f feet %.2f swimming %s" % (left, depth, p.z, p.swimming))
shot(game, "g4_swim")
p.pitch = -50.0
step(game, 5)
left = walk_to(lx - 48.0, ly, tol=1.0, frames=1500)
p.pitch = 0.0
check("and walks out again", not p.swimming and p.z > 0.0, "z %.2f left %.1f" % (p.z, left))

# ---------------------------------------------------------------- the tower: door, stair, floor, chest
d_out, d_in = tower.door_points()
place(game, d_out[0] + (d_out[0] - tower.cx) * 0.5, d_out[1] + (d_out[1] - tower.cy) * 0.5)
step(game, 5)
walk_to(d_out[0], d_out[1])
walk_to(d_in[0], d_in[1])
check("through the doorway", tower.inside(p.x, p.y), "r %.2f" % math.hypot(p.x - tower.cx, p.y - tower.cy))
shot(game, "g4_inside")
rm = (tw.RS + tw.RI) * 0.5
x, y, _ = tower.point(tw.STAIR_A0 - 5.0, rm)
walk_to(x, y)
for deg in range(int(tw.STAIR_A0) + 4, int(tw.STAIR_A1) + 16, 8):
    x, y, _ = tower.point(deg, rm)
    walk_to(x, y, tol=0.3, frames=200)
check("up the stair to the upper floor", abs(p.z - (tower.base + tw.FLOOR_H)) < 0.06, "height %.2f" % (p.z - tower.base))
p.pitch = -12.0
step(game, 10)
shot(game, "g4_floor")
cx, cy, cz = game.chest.pos
walk_to(cx + (tower.cx - cx) * 0.35, cy + (tower.cy - cy) * 0.35, tol=0.4, frames=300)
ex, ey, ez = p.eye_pos()
dx, dy, dz = cx - ex, cy - ey, cz - ez
p.yaw = math.degrees(math.atan2(-dx, dy)) % 360.0
p.pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
step(game, 5)
check("the chest can be opened", "chest" in game.hud.prompt_text, repr(game.hud.prompt_text))
a0 = p.inventory.count("arrow")           # (wherever they go: the quiver takes twenty, the pack the rest)
inp.use = True
step(game, 40)
opened = game.chest.opened and game.state == "trade"
shot(game, "g4_chest")
game.exchange.accept()                      # "Take all"
step(game, 40)
check("the chest holds arrows, silver and an amulet", opened and p.inventory.count("arrow") == a0 + 16 and p.inventory.has("amulet")
      and game.state == "play" and not game.chest.opened)

# ---------------------------------------------------------------- falling hurts
k = tw._PARAPET.index(5.2)
a = tw.LEDGE_A0 + (k + 0.5) * tw.COL_DEG
x, y, _ = tower.point(a, tw.RI - 0.7)
walk_to(x, y, tol=0.3, frames=300)
x, y, _ = tower.point(a, tw.RO + 2.5)
h0 = p.health
walk_to(x, y, tol=0.4, frames=300)
step(game, 60)
check("stepping over the parapet and dropping down hurts a little", p.on_ground and 3.0 < h0 - p.health < 40.0
      and p.z < tower.base + 0.5, "damage %.1f z %.2f" % (h0 - p.health, p.z - tower.base))

# ---------------------------------------------------------------- the edge of the world
place(game, 0.0, 105.0, 0.0, 0.0)
walk_to(0.0, 190.0, tol=1.0, frames=1200, sprint=True)
r = math.hypot(p.x, p.y)
check("the cliffs keep the ranger in the valley", r <= cfg.PLAY_RADIUS + 0.5, "radius %.1f height %.1f" % (r, p.z))
shot(game, "g4_cliff")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
