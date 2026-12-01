"""Offscreen test harness: runs the real game without a window, with a fixed time step and
scripted input. Saves and settings of the tests go to tests/out, never to the player's own files."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
RANGER = os.path.dirname(HERE)
sys.path.insert(0, RANGER)
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)

from game import config as cfg
from game import gfx as gfxmod

from game import stats

for _k in stats.ARROW_KEEP:                 # in the tests no arrow breaks, unless a test asks for it
    stats.ARROW_KEEP[_k] = 1.0
CRIT_AS_SET = {k: dict(v) for k, v in stats.CRIT.items()}
for _k, _v in stats.CRIT.items():           # ... and no blow is a critical one
    for _n in ("chance", "sneak_kill", "near", "far"):
        if _n in _v:
            _v[_n] = 0.0
FOES_AS_SET = {k: dict(v) for k, v in stats.FOES.items()}
for _k, _v in stats.FOES.items():           # ... and no enemy's blow is critical, draws blood or poisons
    for _n in ("crit", "bleed", "poison"):
        if _n in _v:
            _v[_n] = (0.0,) + tuple(_v[_n][1:])
cfg.SAVE_DIR = os.path.join(OUT, "test_saves")
cfg.SETTINGS_FILE = os.path.join(OUT, "test_settings.json")


def start(size=(1280, 720), shadows=3, grass=2, audio=False):
    """audio=True loads the real sound library, but with its volume at zero: nothing is ever heard."""
    settings = cfg.Settings()
    settings.values.update(dict(shadows=shadows, grass=grass, vsync=False, fullscreen=False, show_fps=False,
                                mouse_sensitivity=1.0, fov=75.0, invert_y=False, day_length=0, reflections=True))
    settings.save = lambda: None
    gfxmod.configure(settings, offscreen=True, size=size, audio=audio)
    from game.app import Game
    t0 = time.time()
    game = Game(settings, fixed_step=1.0 / 60.0)
    for mgr in list(game.sfxManagerList) + [game.musicManager]:
        if mgr is not None:
            mgr.setVolume(0.0)
    game._read_input = lambda: None
    frames = 0
    while game.state == "loading":
        game.taskMgr.step()
        frames += 1
    print("loaded in %.1fs (%d steps)" % (time.time() - t0, frames))
    game.sound.set_focus = lambda flag: None    # nothing may turn the volume up again
    return game


def step(game, n=1):
    for _ in range(n):
        game.taskMgr.step()


def shot(game, name):
    path = os.path.join(OUT, name + ".png")
    ok = game.gfx.screenshot(path)
    print("shot", name, ok)
    return path


def place(game, x, y, yaw=None, pitch=None):
    """Teleport the player (feet on the ground)."""
    p = game.player
    phys = game.world.physics
    p.x, p.y = x, y
    p.z = phys.ground(x, y, phys.terrain.height(x, y) + 0.3)
    p.vx = p.vy = p.vz = 0.0
    p.on_ground = True
    p.cam_z = p.z + p.eye
    if yaw is not None:
        p.yaw = yaw
    if pitch is not None:
        p.pitch = pitch


class Devices:
    """A keyboard and a mouse that exist only in the test. Their events run through the same chain of
    engine nodes as those of a real window: the mouse watcher, the buttons under the pointer, and the
    key events. Only the step from Windows into the engine is left out."""

    def __init__(self, game):
        from panda3d.core import ButtonThrower, MouseWatcher, PGMouseWatcherBackground, VirtualMouse
        self.game = game
        self.size = (game.win.getXSize(), game.win.getYSize())
        self.device = VirtualMouse("test_device")
        self.device.setWindowSize(*self.size)
        self.device.setMouseOn(True)
        dev = game.dataRoot.attachNewNode(self.device)
        watcher = dev.attachNewNode(MouseWatcher("test_watcher"))
        thrower = watcher.attachNewNode(ButtonThrower("test_buttons"))
        game.buttonThrowers = [thrower]
        game.mouseWatcher = watcher
        game.mouseWatcherNode = watcher.node()
        game.aspect2d.node().setMouseWatcher(watcher.node())
        game.pixel2d.node().setMouseWatcher(watcher.node())
        watcher.node().addRegion(PGMouseWatcherBackground())
        game._bind_keys()
        if "_read_input" in game.__dict__:
            del game._read_input                # the real one again: it reads the held keys
        self.seen = []                          # every key event that reached the game
        inner = game.key_down

        def logged(key):
            self.seen.append(key)
            inner(key)
        game.key_down = logged
        game.accept("ranger-key-down", logged)

    def handle(self, name):
        from panda3d.core import ButtonRegistry
        return ButtonRegistry.ptr().getButton(name)

    def point(self, target, n=2):
        """Put the pointer on a widget, or on a point (x, z) of the screen in -1 .. 1."""
        if isinstance(target, tuple):
            x, z = target
        else:
            pos = target.getPos(self.game.render2d)
            x, z = pos[0], pos[2]
        w, h = self.size
        self.device.setMousePos(int(round((x + 1.0) * 0.5 * w)), int(round((1.0 - z) * 0.5 * h)))
        step(self.game, n)

    def down(self, name, n=1):
        self.device.pressButton(self.handle(name))
        step(self.game, n)

    def up(self, name, n=1):
        self.device.releaseButton(self.handle(name))
        step(self.game, n)

    def tap(self, name, n=2):
        self.down(name)
        self.up(name, n)

    def click(self, target, button="mouse1", n=2):
        self.point(target)
        self.tap(button, n)
