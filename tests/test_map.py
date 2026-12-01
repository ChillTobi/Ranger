"""The map (key M) with its marks, and the compass."""
import math
import sys

import numpy as np

from harness import Devices, cfg, place, shot, start, step

from game import mapui

game = start(size=(1280, 720))
dev = Devices(game)
game.new_game()
step(game, 10)
p = game.player
m = game.map_ui
fails = 0
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


# ---------------------------------------------------------------- the picture of the valley
img = mapui.paint_map(game.world, 320)


def colour(x, y):
    i, j = mapui.pixel(x, y, img.shape[0])
    return img[i, j]


lake = colour(*cfg.LAKE_CENTER)
wood = colour(-70.0, -20.0)
far = colour(-146.0, 146.0)
check("the lake is blue on the map and the land is not", lake[2] > lake[0] + 0.1 and wood[1] > wood[2] + 0.1,
      "lake %s, land %s" % (np.round(lake, 2), np.round(wood, 2)))
check("beyond the cliffs the map is bare paper", far[0] > far[2] + 0.15 and far[0] > 0.4, str(np.round(far, 2)))
check("north is at the top: the tower lies above the camp", mapui.to_map(*cfg.TOWER_POS)[1] > mapui.to_map(*cfg.CAMP_POS)[1]
      and mapui.to_map(*cfg.MEADOW_POS)[0] > mapui.to_map(*cfg.CAMP_POS)[0])
x, y = mapui.to_world(*mapui.to_map(37.5, -81.25))
check("a point of the screen leads back to the same place in the world", abs(x - 37.5) < 1e-6 and abs(y + 81.25) < 1e-6)

# ---------------------------------------------------------------- opening and closing
place(game, -20.0, -5.0, 300.0, 0.0)
step(game, 5)
clock0 = game.clock
dev.tap("m")
check("M opens the map", game.state == "map" and m.is_open and m.tex is not None)
step(game, 30)
check("the world waits while the map is open", game.clock == clock0)
sx, sz = mapui.to_map(p.x, p.y)
check("the ranger's arrow lies where the ranger is and points the way he faces",
      abs(m.me.getX() - sx) < 1e-4 and abs(m.me.getZ() - sz) < 1e-4 and abs((m.me.getR() + p.yaw) % 360.0) < 0.01,
      "at %.3f %.3f, turned %.0f" % (m.me.getX(), m.me.getZ(), m.me.getR()))
shot(game, "view_map")

# ---------------------------------------------------------------- marks, set with the mouse
aspect = game.getAspectRatio()


def point_at(wx, wy):
    """Put the pointer on a place of the map."""
    sx, sz = mapui.to_map(wx, wy)
    dev.point((sx * m.shrink / aspect, sz * m.shrink))       # (on a narrow screen the wide map is drawn smaller)


point_at(60.0, -35.0)
dev.tap("mouse1")
check("a click sets a mark at that place", len(game.marks) == 1 and math.hypot(game.marks[0][0] - 60.0, game.marks[0][1] + 35.0) < 1.5,
      str(game.marks))
point_at(-38.0, 48.0)
dev.tap("mouse1")
point_at(10.0, 90.0)
dev.tap("mouse1")
check("more clicks set more marks", len(game.marks) == 3 and len(m.flags) == 3, str(game.marks))
point_at(61.5, -36.0)
dev.tap("mouse1")
check("a click on a mark takes it away", len(game.marks) == 2 and len(m.flags) == 2
      and all(math.hypot(a - 60.0, b + 35.0) > 5.0 for a, b in game.marks), str(game.marks))
point_at(-37.0, 49.0)
dev.tap("mouse3")
check("so does a right click", len(game.marks) == 1, str(game.marks))
point_at(100.0, -100.0)
dev.tap("mouse3")
check("a right click on bare map does nothing", len(game.marks) == 1)
point_at(-140.0, 140.0)
dev.tap("mouse1")
check("no mark can be set beyond the cliffs", len(game.marks) == 1)
for k in range(mapui.MAX_MARKS + 3):
    m.click(*mapui.to_map(-80.0 + 12.0 * k, -40.0))
check("the map holds only so many marks", len(game.marks) == mapui.MAX_MARKS, str(len(game.marks)))
shot(game, "view_map_marks")
dev.tap("escape")
check("Esc closes the map", game.state == "play" and not m.is_open)
dev.tap("m")
dev.tap("m")
check("M opens and closes it", game.state == "play")
dev.tap("i")
dev.tap("m")
check("the map does not open over the pack", game.state == "inventory" and not m.is_open)
dev.tap("i")

# ---------------------------------------------------------------- marks are kept with the game
marks = [list(a) for a in game.marks]
check("saving", game.save_game("slot2"))
game.new_game()
step(game, 3)
check("a new game has an empty map", game.marks == [])
check("loading", game.load_game("slot2"))
step(game, 3)
check("the marks come back with the saved game", game.marks == marks, str(len(game.marks)))

# ---------------------------------------------------------------- the compass
hud = game.hud


def on_top():
    """The letter of the compass that stands nearest the mark at the top."""
    best = None
    for holder, name in zip(hud.letters, "NESW"):
        z = holder.getPos(hud.compass)[2]
        if best is None or z > best[0]:
            best = (z, name)
    return best[1]


seen = []
for yaw, want in ((0.0, "N"), (270.0, "E"), (180.0, "S"), (90.0, "W")):
    p.yaw = yaw
    step(game, 3)
    seen.append((want, on_top()))
check("the compass shows the way the ranger faces", all(a == b for a, b in seen), str(seen))
p.yaw = 90.0
step(game, 3)
north = hud.letters[0].getPos(hud.compass)
check("facing west, north is on the right hand", north[0] > 0.04 and abs(north[2]) < 0.01, "%.3f %.3f" % (north[0], north[2]))
check("the letters stay upright", all(abs(h.getR(hud.compass)) < 0.01 for h in hud.letters))
shot(game, "view_compass")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
