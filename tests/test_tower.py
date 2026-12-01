"""Headless check of the tower collision: door, walls, stair, upper floor."""
import math
import sys

import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from game import config as cfg
from game import tower as tw
from game.collision import Physics
from game.terrain import Terrain

ter = Terrain()
tower = tw.Tower(ter)
phys = Physics(ter, [], [tower])
R, H = cfg.PLAYER_RADIUS, cfg.BODY_HEIGHT_STAND
base = tower.base
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


class Walker:
    def __init__(self, x, y, feet=None):
        self.x, self.y = x, y
        self.feet = phys.ground(x, y, 1e9 if feet is None else feet) if feet is None else feet
        if feet is None:
            self.feet = ter.height(x, y)

    def step(self, dx, dy):
        nx, ny = phys.move(self.x, self.y, self.x + dx, self.y + dy, self.feet, R, H)
        g = phys.ground(nx, ny, self.feet)
        self.x, self.y = nx, ny
        if g >= self.feet - 0.4:
            self.feet = g
        else:
            self.feet = max(g, self.feet - 0.35)

    def walk_to(self, tx, ty, speed=0.07, steps=400):
        for _ in range(steps):
            dx, dy = tx - self.x, ty - self.y
            d = math.hypot(dx, dy)
            if d < speed:
                break
            self.step(dx / d * speed, dy / d * speed)

    @property
    def r(self):
        return math.hypot(self.x - tower.cx, self.y - tower.cy)

    @property
    def ang(self):
        return tower.angle_of(self.x, self.y)

    @property
    def z(self):
        return self.feet - base


out_pt, in_pt = tower.door_points()
print("base", base, "door out", out_pt, "in", in_pt)

# 1 through the door
w = Walker(out_pt[0], out_pt[1])
w.walk_to(in_pt[0], in_pt[1])
check("walk in through the door", w.r < tw.RI - R + 0.05, "r=%.2f z=%.2f" % (w.r, w.z))

# 2 blocked by the wall from outside
x, y, _ = tower.point(120.0, tw.RO + 3.0)
w = Walker(x, y)
w.walk_to(tower.cx, tower.cy)
check("wall stops from outside", abs(w.r - (tw.RO + R)) < 0.08, "r=%.2f" % w.r)

# 3 blocked by the wall from inside (below the stair's high part: the stair slab is overhead there)
x, y, _ = tower.point(200.0, 0.5)
w = Walker(x, y, base + 0.04)
tx, ty, _ = tower.point(200.0, 6.0)
w.walk_to(tx, ty)
hs = tower.stair_height(200.0)
check("walk under the high stair to the wall", abs(w.r - (tw.RI - R)) < 0.08 and w.z < 0.2, "r=%.2f z=%.2f stair=%.2f" % (w.r, w.z, hs))

# 4 stair side blocks where it is waist high
a = tw.STAIR_A0 + (tw.STAIR_A1 - tw.STAIR_A0) * 0.25
x, y, _ = tower.point(a, 0.3)
w = Walker(x, y, base + 0.04)
tx, ty, _ = tower.point(a, 6.0)
w.walk_to(tx, ty)
check("stair side blocks", abs(w.r - (tw.RS - R)) < 0.08, "r=%.2f z=%.2f stair=%.2f" % (w.r, w.z, tower.stair_height(a)))

# 5 climb the stair
x, y, _ = tower.point(tw.STAIR_A0 - 6.0, (tw.RS + tw.RI) * 0.5)
w = Walker(x, y, base + 0.04)
rm = (tw.RS + tw.RI) * 0.5
ok = True
for deg in range(int(tw.STAIR_A0), int(tw.STAIR_A1) + 14, 3):
    tx, ty, _ = tower.point(deg, rm)
    w.walk_to(tx, ty)
print("   top of stair: ang=%.1f r=%.2f z=%.2f" % (w.ang, w.r, w.z))
check("stair leads to the upper floor", abs(w.z - tw.FLOOR_H) < 0.05, "z=%.2f" % w.z)

# 6 walk across the floor
tx, ty, _ = tower.point(tw.LEDGE_A0 + 40.0, 2.0)
w.walk_to(tx, ty)
check("stand on the upper floor", abs(w.z - tw.FLOOR_H) < 0.05, "ang=%.1f r=%.2f z=%.2f" % (w.ang, w.r, w.z))

# 7 step onto the low part of the parapet
k = tw._PARAPET.index(5.2)
a = tw.LEDGE_A0 + (k + 0.5) * tw.COL_DEG
tx, ty, _ = tower.point(a, tw.RI - 0.6)
w.walk_to(tx, ty)
tx, ty, _ = tower.point(a, (tw.RI + tw.RO) * 0.5)
w.walk_to(tx, ty)
check("step onto the low parapet", abs(w.z - 5.2) < 0.05 and w.r > tw.RI, "ang=%.1f r=%.2f z=%.2f" % (w.ang, w.r, w.z))

# 8 walk off the floor edge and fall to the ground
w = Walker(*tower.point(tw.LEDGE_A0 + 40.0, 2.0)[:2], base + tw.FLOOR_H)
w.walk_to(tower.cx, tower.cy, steps=600)
for _ in range(40):
    w.step(0.0, 0.0)
check("fall from the floor edge", w.z < 0.2, "r=%.2f z=%.2f" % (w.r, w.z))

# 9 the door jambs
x, y, _ = tower.point(-6.0, tw.RO + 2.5)
w = Walker(x, y)
tx, ty, _ = tower.point(-6.0, 1.0)
w.walk_to(tx, ty)
check("jamb blocks beside the door", w.r >= tw.RO + R - 0.08, "r=%.2f ang=%.1f" % (w.r, w.ang))

# 10 arrows
hit = phys.segment_hit(tower.point(120.0, 12.0, 2.0), tower.point(120.0, 1.0, 2.0))
check("arrow hits the wall", hit is not None and hit[1] == "stone", str(hit))
hit = phys.segment_hit(tower.point(tw.DOOR_COLS * tw.COL_DEG * 0.5, 9.0, 1.4),
                       tower.point(tw.DOOR_COLS * tw.COL_DEG * 0.5, 1.0, 1.4))
check("arrow flies through the door", hit is None, str(hit))
hit = phys.segment_hit((60.0, 60.0, ter.height(60, 60) + 1.5), (60.0, 75.0, ter.height(60, 75) - 1.0))
check("arrow hits the ground", hit is not None and hit[1] == "ground", str(hit))
hit = phys.segment_hit((28.0, 10.0, 3.0), (28.0, 20.0, -1.0))
check("arrow hits the water", hit is not None and hit[1] == "water", str(hit))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
