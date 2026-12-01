import sys
"""Input checks: the key and mouse events, held keys and mouse look, with a stand-in for the window."""
import os

from harness import cfg, place, shot, start, step

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp


def send(name):
    """A key or mouse button goes down ("mouse1") or comes up ("mouse1-up")."""
    if name.endswith("-up"):
        game.key_up(name[:-3])
    else:
        game.key_down(name)

fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def ev(name, n=2):
    send(name)
    if not name.startswith("mouse"):
        game.key_up(name)
    step(game, n)


# ---------------------------------------------------------------- menu keys
ev("escape")
check("Esc opens the menu", game.state == "menu" and game.menu.is_open and game.menu.current == "main")
ev("escape")
check("Esc closes it again", game.state == "play" and not game.menu.is_open)
ev("i")
check("I opens the pack", game.state == "inventory" and game.inventory_ui.is_open)
ev("arrow_right")
ev("arrow_down")
check("arrow keys move the choice", game.inventory_ui.selected == 7, str(game.inventory_ui.selected))
ev("escape")
check("Esc closes the pack", game.state == "play")
ev("tab")
check("Tab opens the pack too", game.state == "inventory")
ev("i")
check("I closes the pack", game.state == "play")

# ---------------------------------------------------------------- weapons by key and wheel
ev("2", 40)
check("2 takes the knife", p.weapon == "knife" and game.player.view.shown == "knife")
ev("3", 40)
check("3 takes the axe", p.weapon == "axe")
ev("wheel_down", 40)
check("wheel changes the weapon", p.weapon == "bow")
ev("1", 40)
check("1 puts the weapons away", p.weapon == "fist")

# ---------------------------------------------------------------- attack buttons
ev("2", 40)
send("mouse1")
step(game, 3)
check("left button slashes", p.wstate == "slash", p.wstate)
send("mouse1-up")
step(game, 40)
send("mouse3")
step(game, 3)
check("right button stabs", p.wstate == "stab", p.wstate)
send("mouse3-up")
step(game, 40)
send("mouse2")
step(game, 5)
check("middle button raises the guard", p.wstate == "block", p.wstate)
send("mouse2-up")
step(game, 5)
check("and lowers it when released", p.wstate == "idle", p.wstate)
ev("4", 40)
a0 = p.arrows()
send("mouse3")
step(game, 30)
check("right button draws the bow", p.wstate == "draw" and 0.3 < p.draw < 1.0, "%s %.2f" % (p.wstate, p.draw))
step(game, 40)
send("mouse3-up")
step(game, 3)
check("releasing shoots", p.arrows() == a0 - 1 and p.wstate == "idle")
step(game, 60)
send("mouse1")
step(game, 1)
send("mouse1-up")
step(game, 30)
check("left button snaps a quick shot", p.arrows() == a0 - 2)
send("mouse3")
step(game, 30)
send("mouse1")
step(game, 2)
send("mouse1-up")
send("mouse3-up")
step(game, 5)
check("left button while drawing lets the string down", p.arrows() == a0 - 2 and p.wstate == "idle")

# ---------------------------------------------------------------- jump and use
z0 = p.z
send("space")
game.key_up("space")
step(game, 8)
check("Space jumps", p.z > z0 + 0.2 and not p.on_ground)
step(game, 60)
item = game.pickups.items[0]
place(game, item.pos[0] + 0.9, item.pos[1], 90.0, -55.0)
step(game, 3)
n = len(game.pickups.items)
check("looking at an item shows the prompt", "Pick up" in game.hud.prompt_text, repr(game.hud.prompt_text))
ev("e")
check("E picks it up", len(game.pickups.items) == n - 1)

# ---------------------------------------------------------------- quick save / load
quick = os.path.join(cfg.SAVE_DIR, "quick.json")
if os.path.exists(quick):
    os.remove(quick)
ev("f5")
check("F5 writes the quick save", os.path.isfile(quick))
x0 = p.x
place(game, 0.0, -60.0)
ev("f9", 5)
check("F9 loads it", abs(p.x - x0) < 0.01 and game.state == "play")

# ---------------------------------------------------------------- held keys and mouse look
class Pointer:
    def __init__(self, x, y):
        self.x, self.y = x, y

    def getX(self):
        return self.x

    def getY(self):
        return self.y

    def getInWindow(self):
        return True


class Props:
    def getForeground(self):
        return True


class Win:
    def __init__(self):
        self.pointer = Pointer(480, 270)
        self.moved = []

    def getProperties(self):
        return Props()

    def getXSize(self):
        return 960

    def getYSize(self):
        return 540

    def getPointer(self, i):
        return self.pointer

    def movePointer(self, i, x, y):
        self.moved.append((x, y))
        return True

    def requestProperties(self, props):
        pass


class Keys:
    def __init__(self):
        self.down = set()

    def isButtonDown(self, button):
        return button.getName() in self.down


real_win, real_mw = game.win, game.mouseWatcherNode
fake_win, keys = Win(), Keys()
read = type(game)._read_input


def poll():
    game.win, game.mouseWatcherNode = fake_win, keys
    try:
        read(game)
    finally:
        game.win, game.mouseWatcherNode = real_win, real_mw


game.captured = True
game._mouse_skip = True
keys.down = {"w", "d"}
poll()
check("W and D give forward and right", inp.move_y == 1.0 and inp.move_x == 1.0)
check("the first pointer reading after capture is ignored", inp.look_dx == 0.0 and fake_win.moved[-1] == (480, 270))
fake_win.pointer = Pointer(480 + 40, 270 - 10)
keys.down = {"s", "a", "lshift", "lcontrol"}
poll()
check("S and A give back and left", inp.move_y == -1.0 and inp.move_x == -1.0)
check("Shift and Ctrl are read as sprint and duck", inp.sprint and inp.duck)
check("mouse movement becomes a look delta", inp.look_dx == 40.0 and inp.look_dy == -10.0, "%s %s" % (inp.look_dx, inp.look_dy))
yaw0, pitch0 = p.yaw, p.pitch
inp.move_x = inp.move_y = 0.0
inp.sprint = inp.duck = False
step(game, 1)
turn = (yaw0 - p.yaw + 180.0) % 360.0 - 180.0
check("mouse right turns right, mouse up looks up", turn > 0.5 and p.pitch > pitch0 + 0.1,
      "turn %.2f pitch %.2f -> %.2f" % (turn, pitch0, p.pitch))
keys.down = {"arrow_up", "shift", "control"}
fake_win.pointer = Pointer(480, 270)
poll()
check("arrow keys and the generic Shift / Ctrl work too", inp.move_y == 1.0 and inp.sprint and inp.duck)
inp.release_all()

# ---------------------------------------------------------------- changing the keys
from game import config as cfg2
menu = game.menu
keys = game.settings["keys"]
game.pause()
menu.show("settings")
menu._show_page("Keys")
step(game, 3)
shot(game, "view_keys")
menu._bind("jump")
check("the key page waits for a key", game.capture_key is not None and not menu.shield.isHidden())
ev("j")
check("the next key becomes the new binding", keys["jump"] == "j" and game.capture_key is None, keys["jump"])
step(game, 30)
check("the plate goes away again", menu.shield.isHidden())
menu._bind("duck")
ev("e")
check("a key that is in use trades places", keys["duck"] == "e" and keys["use"] == "control",
      "duck %s, use %s" % (keys["duck"], keys["use"]))
menu._bind("sprint")
ev("tab")
check("a key with a fixed job is refused", keys["sprint"] == "shift" and "fixed" in menu.note, menu.note)
menu._bind("sprint")
ev("escape")
check("Esc keeps the old key and stays in the menu", keys["sprint"] == "shift" and game.state == "menu"
      and menu.current == "settings")
menu._bind("slash")
send("mouse3")
send("mouse3-up")
step(game, 30)
check("mouse buttons can be bound and trade as well", keys["slash"] == "mouse3" and keys["stab"] == "mouse1")
menu.back()
menu.back()
step(game, 5)
check("back in the game", game.state == "play")
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 20)
z0 = p.z
ev("space", 8)
check("the old jump key no longer jumps", p.on_ground and abs(p.z - z0) < 0.01)
ev("j", 8)
check("the new one does", p.z > z0 + 0.2)
step(game, 60)
item = [q for q in game.pickups.items if not q.stuck][0]
place(game, item.pos[0] + 0.9, item.pos[1], 90.0, -55.0)
step(game, 3)
check("the prompt names the new key", game.hud.prompt.getText().startswith("[Ctrl]"), game.hud.prompt.getText())
n = len(game.pickups.items)
ev("control")
check("and that key picks up", len(game.pickups.items) == n - 1)
p.select("knife")
step(game, 40)
send("mouse3")
step(game, 3)
check("the right button now slashes", p.wstate == "slash", p.wstate)
send("mouse3-up")
step(game, 40)
keys_before = dict(keys)
fake_keys = Keys()
fake_keys.down = {"e"}
game.win, game.mouseWatcherNode = fake_win, fake_keys
game.captured = True
try:
    read(game)
finally:
    game.win, game.mouseWatcherNode = real_win, real_mw
check("the new duck key is read while held", inp.duck)
inp.release_all()
game.pause()
menu.show("settings")
menu._reset_keys()
check("the keys can be reset", game.settings["keys"] == cfg2.DEFAULT_KEYS and game.keymap.get("space") == ["jump"])
menu.back()
menu.back()
print("FAILS:", fails)
sys.exit(1 if fails else 0)
