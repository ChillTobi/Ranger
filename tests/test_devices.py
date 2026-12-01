"""Keys and mouse buttons sent through the engine's own input nodes, the way a real window sends them:
clicking the menu buttons, playing with the keyboard, and giving actions new keys with the mouse."""
import sys

from harness import Devices, cfg, place, shot, start, step

game = start(size=(960, 540))
dev = Devices(game)
menu = game.menu
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def keys():
    return game.settings["keys"]


# ---------------------------------------------------------------- the main menu by mouse
step(game, 3)
check("the game waits in the main menu", game.state == "menu" and menu.current == "main" and not game.in_game)
dev.click(menu.b_settings)
check("a click opens the settings", menu.current == "settings", str(menu.current))
check("and is heard as a click", [e[0] for e in game.sound.log].count("ui_click") == 1)
dev.click(menu.tabs["Graphics"])
check("a click changes the page", menu.page == "Graphics")
before = game.settings["reflections"]
dev.click(menu.rows["reflections"][1])
check("a click changes a setting", game.settings["reflections"] != before)
dev.click(menu.rows["reflections"][1])
dev.tap("escape")
check("Esc goes back to the main menu", menu.current == "main")
dev.click(menu.b_new)
step(game, 5)
check("a click on New starts the game", game.state == "play" and game.in_game)
p = game.player
inp = game.inp
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0

# ---------------------------------------------------------------- playing with the keyboard
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 20)
y0 = p.y
dev.down("w", 60)
check("W held walks forward", p.y > y0 + 3.0 and inp.move_y == 1.0, "%.2f m" % (p.y - y0))
dev.down("lshift")
dev.down("shift", 30)
check("Shift held sprints", inp.sprint and p.sprinting)
dev.up("shift")
dev.up("lshift")
dev.up("w", 20)
check("released keys stop the ranger", inp.move_y == 0.0 and not inp.sprint and abs(p.vy) < 0.3)
dev.down("lcontrol")
dev.down("control", 30)
check("Ctrl held ducks", inp.duck and p.ducked)
dev.up("control")
dev.up("lcontrol", 30)
check("and lets go again", not inp.duck and not p.ducked)
dev.down("d", 30)
check("D steps to the right", inp.move_x == 1.0)
dev.up("d", 10)
z0 = p.z
dev.down("space", 8)
check("Space jumps", p.z > z0 + 0.2 and not p.on_ground)
dev.up("space", 60)
dev.tap("2", 40)
check("2 takes the knife", p.weapon == "knife")
dev.point((0.0, 0.0))
dev.down("mouse1", 3)
check("the left button slashes", p.wstate == "slash", p.wstate)
dev.up("mouse1", 40)
dev.down("mouse3", 3)
check("the right button stabs", p.wstate == "stab", p.wstate)
dev.up("mouse3", 40)
dev.down("mouse2", 5)
check("the middle button parries", p.wstate == "block", p.wstate)
dev.up("mouse2", 5)
dev.tap("wheel_down", 40)
check("the wheel changes the weapon", p.weapon == "axe", p.weapon)
dev.tap("i")
check("I opens the pack", game.state == "inventory")
dev.tap("i")
check("and closes it", game.state == "play")

# ---------------------------------------------------------------- new keys, chosen with keyboard and mouse
dev.tap("escape")
check("Esc pauses", game.state == "menu" and menu.current == "main")
dev.click(menu.b_settings)
dev.click(menu.tabs["Keys"])
check("the key page is open", menu.current == "settings" and menu.page == "Keys")
dev.click(menu.key_buttons["jump"])
check("a click on a key waits for the new one", menu.binding == "jump" and not menu.shield.isHidden())
shot(game, "view_settings_bind")
dev.tap("j")
check("the next key is taken", keys()["jump"] == "j" and menu.binding is None, keys()["jump"])
step(game, 30)
check("the plate goes away", menu.shield.isHidden())
shot(game, "view_settings_keys")

dev.click(menu.key_buttons["slash"])
check("waiting for the slash key", menu.binding == "slash")
del dev.seen[:]
dev.point((0.3, -0.5))
dev.down("mouse3")
print("   key events that reached the game during the click:", dev.seen)
check("a mouse button pressed on the plate is taken", keys()["slash"] == "mouse3" and keys()["stab"] == "mouse1",
      "slash %s, stab %s" % (keys()["slash"], keys()["stab"]))
dev.up("mouse3", 30)
check("the plate is gone and nothing else was pressed", menu.shield.isHidden() and menu.current == "settings"
      and menu.page == "Keys" and menu.binding is None)

dev.click(menu.key_buttons["parry"])
check("waiting for the parry key", menu.binding == "parry")
dev.point(menu.key_buttons["fist"])
dev.tap("mouse1")
check("the left button can be given as well, even over another key button",
      keys()["parry"] == "mouse1" and keys()["stab"] == "mouse2" and menu.binding is None,
      "parry %s, stab %s" % (keys()["parry"], keys()["stab"]))
step(game, 30)
dev.click(menu.key_buttons["sprint"])
dev.tap("tab")
check("a key with a fixed job is refused", keys()["sprint"] == "shift" and "fixed" in menu.note, menu.note)
step(game, 30)
dev.click(menu.key_buttons["sprint"])
dev.tap("escape")
check("Esc keeps the old key and stays on the page", keys()["sprint"] == "shift" and menu.current == "settings")
step(game, 30)
dev.tap("escape")
dev.tap("escape")
check("back in the game", game.state == "play")

place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 20)
z0 = p.z
dev.tap("space", 8)
check("the old jump key no longer jumps", p.on_ground and abs(p.z - z0) < 0.01)
dev.down("j", 8)
check("the new one does", p.z > z0 + 0.2)
dev.up("j", 60)
p.select("knife")
step(game, 40)
dev.point((0.0, 0.0))
dev.down("mouse3", 3)
check("the right button now slashes", p.wstate == "slash", p.wstate)
dev.up("mouse3", 40)
dev.down("mouse1", 5)
check("the left button now parries", p.wstate == "block", p.wstate)
dev.up("mouse1", 5)

# ---------------------------------------------------------------- back to the first keys, by mouse
dev.tap("escape")
dev.click(menu.b_settings)
dev.click(menu.tabs["Keys"])
dev.click(menu.reset_button)
check("a click puts the first keys back", keys() == cfg.DEFAULT_KEYS and game.keymap.get("space") == ["jump"])
dev.click(menu.b_back)
check("Back leaves the settings", menu.current == "main")
dev.click(menu.b_continue)
check("Continue returns to the game", game.state == "play")
print("FAILS:", fails)
sys.exit(1 if fails else 0)
