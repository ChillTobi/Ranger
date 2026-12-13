"""The game itself: loading, the main loop, input, and the glue between all the parts."""
import gc
import math
import os
import random
import sys
import time

from direct.gui.DirectGui import DirectFrame
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (ButtonRegistry, ClockObject, KeyboardButton, LVector3f, ModifierButtons,
                          WindowProperties)

from . import config as cfg
from . import savegame
from . import voices
from .gfx import Gfx
from .items import item_name
from .mathutil import clamp, damp, heading_vec
from .stats import CAMP_CHEST, FIRE, FIRE_ARROW, NIGHT, RECIPES, SLEEP, TRADERS, WATER, WET
from .sky import START_HOUR, clock_text, time_name
from .ui import GOLD, PARCH_DIM, Theme


class Input:
    """What the player asks for this frame."""

    def __init__(self):
        self.move_x = 0.0
        self.move_y = 0.0
        self.duck = False
        self.sprint = False
        self.rise = False               # the jump key is held (swimming up)
        self.lmb_held = False
        self.rmb_held = False
        self.mmb_held = False
        self.look_dx = 0.0
        self.look_dy = 0.0
        self.clear_presses()

    def clear_presses(self):
        self.jump = False
        self.use = False
        self.lmb = False
        self.rmb = False

    def release_all(self):
        self.move_x = self.move_y = 0.0
        self.duck = self.sprint = self.rise = False
        self.lmb_held = self.rmb_held = self.mmb_held = False
        self.look_dx = self.look_dy = 0.0
        self.clear_presses()


class CampFire:
    """A fire place. Burning: cook at it, or light the flare at it. Cold: lay wood on it, or light
    the wood with a burning flare (flint and steel light it without a key, see Player._strike)."""
    reach = 3.2

    def __init__(self, fire):
        self.fire = fire

    def focus(self):
        x, y, z = self.fire.pos
        return x, y, z + 0.4

    def _flare(self, game):
        p = game.player
        return p.weapon == "flare" and not p.flare_lit and p.inventory.has("flare") and p.flare_left > 0.0

    def _torch(self, game):
        p = game.player
        return p.weapon == "flare" and p.flare_lit and self.fire.fuel > 0.0

    def prompt(self, game):
        f = self.fire
        if f.lit and self._flare(game):
            return "Light the flare at the fire"
        if f.pot == "own":                      # his pot hangs here: it has to be taken down again
            return "Take the pot down" + ("   (%s: cook)" % game.key_label("craft") if f.lit else "")
        if f.lit:
            return "Cook at the fire"
        if self._torch(game):
            return "Light the wood with the flare"
        if f.fuel <= 0.0:
            n = game.player.inventory.count("wood")
            return "Lay wood on the fire place (%d)" % n if n else None
        return None                             # wood lies ready: it wants a spark

    def interact(self, game):
        f = self.fire
        p = game.player
        if f.lit and self._flare(game):
            p.light_flare("the fire")
        elif f.pot == "own":
            game.take_pot(f)
        elif f.lit:
            game.cook_at(f)
        elif self._torch(game):
            game.light_fire(f, "The wood catches fire from the flare.")
        elif f.fuel <= 0.0 and p.inventory.count("wood"):
            n = f.add_wood(min(p.inventory.count("wood"), FIRE["build_wood"]))
            p.inventory.remove("wood", n)
            game.message("You lay %d piece%s of wood ready. Now it wants a spark." % (n, "" if n == 1 else "s"))
            game.sound.play("hit_wood", 0.5, f.pos, 0.8)


class Shore:
    """The water's edge: drink, and fill the bottle."""
    reach = 3.4

    def __init__(self, game):
        self.game = game

    def focus(self):
        p = self.game.player
        ter = self.game.world.terrain
        # where the ranger's look meets the water (a pool of the swamp lies right at his feet, below the
        # point found straight ahead, so that the look missed it unless he stared down at his boots)
        ex, ey, ez = p.eye_pos()
        vx, vy, vz = p.forward()
        if vz < -0.05:
            wl = ter.water_level(p.x, p.y)
            for _ in range(2):
                t = (wl - ez) / vz
                x, y = ex + vx * t, ey + vy * t
                wl = ter.water_level(x, y)
            if t < self.reach and ter.height(x, y) < wl - 0.03:
                return x, y, wl
        fx, fy = heading_vec(p.yaw)
        for d in (0.0, 0.7, 1.4, 2.1):
            x, y = p.x + fx * d, p.y + fy * d
            wl = ter.water_level(x, y)
            if ter.height(x, y) < wl - 0.03:
                return x, y, wl
        return p.x, p.y, -1000.0                # no water at the ranger's feet

    def _can_fill(self, p):
        return p.inventory.has("bottle") and p.bottle < WATER["bottle_drinks"]

    def prompt(self, game):
        p = game.player
        if p.swimming:
            return None
        if self._can_fill(p):
            return "Drink and fill the bottle"
        return "Drink" if p.water < 99.0 else None

    def interact(self, game):
        p = game.player
        p.water = 100.0
        p.thirst_told = 0
        if self._can_fill(p):
            p.bottle = WATER["bottle_drinks"]
            game.message("You drink your fill and fill the bottle.")
        else:
            game.message("You drink your fill.")
        game.sound.play("drink")


class Bedroll:
    """The ranger's tent: lie down and sleep, at any hour."""
    reach = 2.9

    def __init__(self, camp):
        self.pos = camp.bed_pos

    def focus(self):
        return self.pos

    def prompt(self, game):
        return "Sleep in the tent"

    def interact(self, game):
        game.ask_sleep(False)


class TowerBed:
    """A blanket spread on the tower's stair, where the bandits sleep. The ranger may sleep on it, but
    (the user's wish, 2026-12-06) not take it: it is not a find, only a bed."""
    reach = 2.6

    def __init__(self, game):
        from . import tower as tw
        from .items import make_item
        world = game.world
        tower = world.tower
        a = tw.STAIR_A0 + 117.0
        x, y, z = tower.point(a, (tw.RS + tw.RAIL_W + tw.RI) * 0.5 - 0.05, 0.0)
        z = world.physics.ground(x, y, z + 0.6)
        self.node = make_item(game.gfx, "blanket_flat", game.gfx.render)
        self.node.setPos(x, y, z + 0.012)
        self.node.setHpr(a + tw.ANG0, 0.0, 0.0)
        self.pos = (x, y, z + 0.1)

    def focus(self):
        return self.pos

    def prompt(self, game):
        return "Sleep on the blanket"

    def interact(self, game):
        game.ask_sleep(False)


class StrangerBed:
    """The stranger's bed on the lookout: a blanket on a fur beside his fire. The ranger may sleep on
    it whenever its owner does not lie on it himself, and (the user's wish) roll the blanket up and take
    it; then the fur lies bare (flag "stranger_blanket_taken"), and he may still sleep on that."""
    reach = 2.6
    name = "A bed by the fire"

    def __init__(self, game):
        self.game = game
        x, y, z, _yaw = game.world.landmarks.stranger_bed
        self.pos = (x, y, z + 0.08)
        self.talking = False
        self.talk_t = 0.0

    def focus(self):
        return self.pos

    def taken(self):
        return bool(self.game.flags.get("stranger_blanket_taken"))

    def sync(self):
        """Show the blanket on the fur, or not (after a new game, a loaded one, or when it is taken)."""
        node = self.game.world.stranger_blanket
        if self.taken():
            node.hide()
        else:
            node.show()

    def prompt(self, game):
        s = game.creatures.by_id.get("stranger")
        if s is not None and not s.removed and s.in_bed():
            return None
        if self.taken():
            return "Sleep on the fur"
        return "The blanket on the fur" if s is None or s.removed else "The stranger's blanket"

    def interact(self, game):
        if self.taken():
            game.ask_sleep(False)
            return
        game.start_dialogue(self)

    def dialogue(self, game):
        s = game.creatures.by_id.get("stranger")
        his = s is not None and not s.removed and s.alive
        text = ("A woollen blanket spread on a fur by the fire%s." %
                (": the stranger's bed" if his else ", where somebody slept"))
        return text, [("Lie down and sleep.", self._sleep), ("Roll up the blanket and take it.", self._take),
                      ("Leave it.", None)]

    def _sleep(self):
        game = self.game
        why = game.cannot_sleep()
        if why:
            game.message(why)
            return None
        game.rest.blanket = False
        game.pending_sleep = None
        return game.rest.dialogue(game)

    def _take(self):
        game = self.game
        if game.player.inventory.add("blanket", 1):
            game.message("There is no room in your pack for the blanket.")
            return None
        game.flags["stranger_blanket_taken"] = True
        self.sync()
        game.sound.play("pickup", 0.9, pitch=0.85)
        game.message("You roll up the blanket and take it.")
        game.player.pack_changed()
        return None


class Rest:
    """Not a person: the question until when the ranger wants to sleep, asked in the box in which
    people talk (the numbers 1 to 5 choose)."""
    name = "Sleep"

    def __init__(self, game):
        self.game = game
        self.talking = False
        self.talk_t = 0.0
        self.blanket = False

    def hours_until(self, hour):
        h = (hour - self.game.world.sky.hour) % 24.0
        return h if h >= 0.5 else h + 24.0

    def dialogue(self, game):
        p = game.player
        warm = game.near_fire(p.x, p.y, p.z)
        if warm:
            how = "A fire burns beside you."
        elif p.clothes >= WET["wet"]:
            how = "No fire burns near and your clothes are wet: you will sleep cold and wet, and it will give you even less."
        else:
            how = "No fire burns near: you will sleep cold, and it will give you less."
        text = "It is %s (%s). %s Until when do you want to sleep?" % (
            clock_text(game.world.sky.hour), time_name(game.world.sky.hour).lower(), how)
        opts = []
        for name, hour in SLEEP["until"]:
            n = self.hours_until(hour)
            opts.append(("Until %s   (%s, %d hour%s)" % (name, clock_text(hour), round(n), "" if round(n) == 1 else "s"),
                         lambda hour=hour: self.go(hour)))
        return text, opts + [("Not now.", None)]

    def go(self, hour):
        self.game.pending_sleep = (hour, self.blanket)
        return None


class WoundedEagle:
    """The third eagle, by the spring of the river: it wants its wing bound and something to eat."""
    reach = 3.0

    def __init__(self, game):
        self.game = game

    def focus(self):
        e = self.game.wildlife.eagles[2]
        return e.x, e.y, e.z + 0.35

    def prompt(self, game):
        if game.wildlife.wounded() is None:
            return None
        return "Give the eagle a fish" if game.flags.get("eagle_bound") else "Bind the eagle's wing"

    def interact(self, game):
        e = game.wildlife.wounded()
        if e is None:
            return
        inv = game.player.inventory
        f = game.flags
        pos = (e.x, e.y, e.z + 0.3)
        if not f.get("eagle_bound"):
            if not inv.has("bandage"):
                game.message("It hisses and strikes at your hand. With a healing bandage you could bind its wing.")
                game.sound.play("eagle", 0.6, pos, 0.9)
                return
            inv.remove("bandage", 1)
            f["eagle_bound"] = True
            game.sound.play("pickup", 0.9, pos, 0.9)
            game.message("You bind the broken wing. The eagle lets you: it is too weak to fight. It needs to eat.")
        else:
            item = "fish" if inv.has("fish") else ("roast_fish" if inv.has("roast_fish") else None)
            if item is None:
                game.message("It looks at your empty hands. A fish from the lake would give it strength.")
                return
            inv.remove(item, 1)
            f["eagle_fed"] = True
            f["eagle_freed"] = True
            e.rise()
            game.sound.play("eagle", 1.0, pos)
            game.message("The eagle tears at the fish, shakes itself and spreads its wings.")
            game.hud.banner("The third eagle flies again", 5.0)
        game.player.pack_changed()


class Game(ShowBase):
    def __init__(self, settings, fixed_step=None):
        ShowBase.__init__(self)
        self.settings = settings
        self.fixed_step = fixed_step
        if fixed_step:
            clock = ClockObject.getGlobalClock()
            clock.setMode(ClockObject.MNonRealTime)
            clock.setDt(fixed_step)
        self.gfx = Gfx(self, settings)
        self.theme = Theme(self)
        self.cam2d.node().getLens().setNearFar(-10.0, 10.0)
        self.state = "loading"
        self.in_game = False
        self.clock = 0.0
        self.fps = 60.0
        self.rng = random.Random(1407 if fixed_step else None)
        self.flags = {}
        self.marks = []                 # places the player marked on the map: [x, y]
        self.stock = {}                 # what each trader has to offer: name -> [[item, count], ...]
        self.recipes = set()            # what the ranger has learned to cook and to make
        self.own_fires = []             # the fires the ranger laid himself, the oldest first
        self.torches = []               # fire arrows that burn on where they landed: [seconds left, (x, y, z)]
        self.torch_light = None         # the nearest of them: ((x, y, z), brightness)
        self._fire_no = 0
        self.pending_trade = None       # a trader to deal with as soon as the talk is over
        self.last_trade_line = {}       # who -> the line he said last time the wares were laid out
        self.pending_sleep = None       # (hour to wake at, on the blanket?) chosen in the sleep question
        self.pending_travel = None      # the waypoint chosen in the travel question
        self.inp = Input()
        self.frozen = Input()
        self.world = None
        self.sound = None
        self.player = None
        self.hud = None
        self.menu = None
        self.captured = False
        self._mouse_skip = True
        self.dead_timer = 0.0
        self.title_angle = 200.0
        self.smoke_t = 0.0
        self.target = None
        self.scripted = False
        self.exitFunc = self._on_exit
        # nothing of the half built world is drawn while loading
        self.cam.node().setActive(False)
        self.gfx.vm_cam.node().setActive(False)
        self._loading_ui()
        self._bind_keys()
        self._loader = self._load()
        self.taskMgr.add(self._tick, "ranger_tick")

    # ================================================================== loading
    def _loading_ui(self):
        th = self.theme
        self.load_root = self.aspect2d.attachNewNode("loading")
        self.load_bg = DirectFrame(parent=self.render2d, frameColor=(0.035, 0.045, 0.035, 1.0), frameSize=(-1, 1, -1, 1))
        th.label(self.load_root, "Ranger", (0.0, 0.22), 0.26, GOLD, "center", title=True)
        self.load_text = th.label(self.load_root, "Loading", (0.0, -0.20), 0.05, PARCH_DIM, "center")
        DirectFrame(parent=self.load_root, frameColor=(0.50, 0.39, 0.20, 1.0), frameSize=(-0.505, 0.505, -0.305, -0.285))
        DirectFrame(parent=self.load_root, frameColor=(0.05, 0.04, 0.03, 1.0), frameSize=(-0.5, 0.5, -0.30, -0.29))
        self.load_bar = DirectFrame(parent=self.load_root, frameColor=GOLD, frameSize=(0.0, 1.0, -0.30, -0.29))
        self.load_bar.setX(-0.5)
        self.load_bar.setScale(0.001, 1, 1)

    def _load(self):
        from .texgen import Textures, cache_exists
        first = not cache_exists()
        yield ("Painting the textures (first start only)" if first else "Unpacking the textures"), 0.03
        self.gfx.load_textures(Textures())
        from .world import World
        self.world = World(self.gfx)
        for label, frac in self.world.build_steps():
            yield label, 0.08 + 0.78 * frac
        from . import soundgen
        from .sound import Sound
        self.sound = Sound(self)
        label = "Tuning the sounds" + ("" if soundgen.cache_ready() else " (first start only)")
        yield label, 0.87
        for frac in self.sound.load_steps():
            yield label, 0.87 + 0.05 * frac
        yield "Waking the valley", 0.93
        self._create_game_objects()
        yield "Ready", 1.0
        # send every mesh and texture to the graphics card now, so walking around does not stutter
        gsg = self.win.getGsg()
        self.render.prepareScene(gsg)
        self.gfx.vm_root.prepareScene(gsg)
        gc.collect()
        gc.freeze()

    def _create_game_objects(self):
        from .creatures import Creatures
        from .effects import Effects
        from .hud import Hud
        from .invui import InventoryScreen
        from .menu import DialogueBox, Menu
        from .pickups import Chest, Pickups
        from .player import Player
        from .projectiles import Projectiles
        from .vegetation import Collider
        gfx = self.gfx
        world = self.world
        gfx.apply_shadow_setting()
        self.effects = Effects(gfx)
        self.creature_root = gfx.render.attachNewNode("creatures")
        self.pickups = Pickups(self)
        self.projectiles = Projectiles(self)
        self.chest = Chest.in_tower(gfx, world.root, world.tower)
        # the ranger's own chest at the camp, by the crate and the barrel, its front to the fire: a few bombs
        # and bodkin arrows in it at the start (CAMP_CHEST), and room for whatever he wants to leave there
        cx, cy = cfg.CAMP_POS
        bx, by = cx - 5.6, cy - 1.1
        self.camp_chest = Chest(gfx, world.root, bx, by, world.camp.pos[2],
                                math.degrees(math.atan2(cy - by, cx - bx)) - 90.0, CAMP_CHEST, "Your chest at the camp",
                                places=30)
        self.chests = [self.chest, self.camp_chest]
        for c in self.chests:
            world.physics.add(Collider(c.collider_xy[0], c.collider_xy[1], 0.46, c.bottom, c.top, "prop"))
        self.fires = [CampFire(f) for f in world.fires]
        from .anvil import Anvil
        from .forge import Forge
        self.forge = Forge(self)
        self.anvil = Anvil(self)
        from .grindstone import Grindstone
        self.grindstone = Grindstone(self)
        self.bed = Bedroll(world.camp)
        self.stranger_bed = StrangerBed(self)
        self.tower_bed = TowerBed(self)
        self.rest = Rest(self)
        from .traps import Traps, TrapTalk
        self.traps = Traps(self)
        self.trap_talk = TrapTalk(self)
        from .rockets import Rockets
        self.rockets = Rockets(self)
        from .firepools import FirePools
        self.fires_oil = FirePools(self)
        self.eagle = WoundedEagle(self)
        self.shore = Shore(self)
        from .target import Target
        self.butt = Target(self)             # the practice target at the camp
        from .contest import Contest
        self.contest = Contest(self)         # Lilly's shooting contest, from the peg in front of it
        from .tanning import TanningPit
        self.pit = TanningPit(self)          # the tanning pit behind the first tent
        from .holders import Holders
        self.holders = Holders(self)         # flare holders: at the camp, the tower, the old mine
        from .pickups import BUSH_SPOTS, BerryBush, RoseBush, rose_places
        self.bushes = []
        for i, (bx, by) in enumerate(BUSH_SPOTS):
            bz = world.terrain.height(bx, by)
            if bz > 0.6 and not world.physics.blocked_for_animals(bx, by):
                self.bushes.append(BerryBush(gfx, world.root, bx, by, bz, i))
                world.physics.add(Collider(bx, by, 0.42, bz - 0.2, bz + 0.75, "prop"))
        # wild roses (after the berry bushes, so that those keep their numbers in saved games)
        for i, (bx, by) in enumerate(rose_places(world.terrain, world.physics)):
            bz = world.terrain.height(bx, by)
            self.bushes.append(RoseBush(gfx, world.root, bx, by, bz, i))
            world.physics.add(Collider(bx, by, 0.5, bz - 0.2, bz + 0.9, "prop"))
        # the waystones for fast travel
        from .waypoints import Waypoints
        self.waypoints = Waypoints(self)
        # and the bushes beyond the far meadow (after all the others, for the same reason)
        from .beyond import bush_places
        for i, (kind, bx, by) in enumerate(bush_places(world.terrain, world.physics)):
            bz = world.terrain.height(bx, by)
            self.bushes.append((RoseBush if kind == "rose" else BerryBush)(gfx, world.beyond_holder, bx, by, bz, 40 + i))
            world.physics.add(Collider(bx, by, 0.5, bz - 0.2, bz + 0.9, "prop"))
        self.hud = Hud(self)
        self.player = Player(self)
        self.creatures = Creatures(self)
        self.creatures.spawn_all()
        self.pickups.spawn_world()
        self.menu = Menu(self)
        self.inventory_ui = InventoryScreen(self)
        from .mapui import MapScreen
        self.map_ui = MapScreen(self)
        from .tradeui import Exchange
        self.exchange = Exchange(self)
        from .quests import QuestBook
        self.quests = QuestBook(self)
        from .craftui import CraftScreen
        from .workui import WorkScreen
        self.craft = CraftScreen(self)
        self.work = WorkScreen(self)
        from .tabs import TabBar
        self.tabs = TabBar(self)
        from .wildlife import Wildlife
        self.wildlife = Wildlife(self)
        from .swamp import SwampLife
        self.swamp_life = SwampLife(self)       # frogs, mosquitoes and the fen fire of the swamp
        from .weather import Weather
        self.weather = Weather(self)            # showers of rain, and how wet the ground is
        from .flush import Flush
        self.flush = Flush(self)                # mushrooms that come up in the wood after rain
        from .beyond import Birds
        self.birds = Birds(self)                # small birds on the meadows beyond the far meadow
        from .skybirds import SkyBirds
        self.skybirds = SkyBirds(self)          # ravens at the ruin and the orc post, pigeons and a falcon at the farm
        self.dialogue = DialogueBox(self)
        self.hud.weapon_changed()

    # ================================================================== input
    def _bind_keys(self):
        # no "shift-w" style events: every key reports under its own name, and every press and
        # release also arrives as one general event that carries the name of the key
        if self.mouseWatcherNode is not None:
            self.mouseWatcherNode.setModifierButtons(ModifierButtons())
        if self.buttonThrowers:
            thrower = self.buttonThrowers[0].node()
            thrower.setModifierButtons(ModifierButtons())
            thrower.setButtonDownEvent("ranger-key-down")
            thrower.setButtonUpEvent("ranger-key-up")
        self.accept("ranger-key-down", self.key_down)
        self.accept("ranger-key-up", self.key_up)
        self.accept("window-event", self._window_event)
        self.capture_key = None             # set by the key settings while they wait for a key
        self._keys_down = set()
        self.rebuild_keymap()

    def rebuild_keymap(self):
        """Read the key settings: which key starts which action, and which keys are held."""
        keys = self.settings["keys"]
        self.keymap = {}
        for action, key in keys.items():
            self.keymap.setdefault(key, []).append(action)
        reg = ButtonRegistry.ptr()
        sides = {"control": ("control", "lcontrol", "rcontrol"), "shift": ("shift", "lshift", "rshift"),
                 "alt": ("alt", "lalt", "ralt")}
        self.held_buttons = {}
        for action in ("forward", "back", "left", "right", "duck", "sprint", "jump"):
            names = sides.get(keys[action], (keys[action],))
            self.held_buttons[action] = [reg.getButton(n) for n in names]
        if self.hud is not None:
            self.hud.keys_changed()

    def key_label(self, action):
        return cfg.key_label(self.settings["keys"][action])

    def key_down(self, key):
        key = cfg.normal_key(key)
        if key in self._keys_down:
            return                          # left Ctrl arrives as "lcontrol" and as "control"
        self._keys_down.add(key)
        if self.capture_key is not None:
            fn = self.capture_key
            self.capture_key = None
            fn(key)
            return
        st = self.state
        if key == "escape":
            self._key_escape()
        elif key == "f3":
            self.settings["show_fps"] = not self.settings["show_fps"]
            self.settings.save()
        elif key == "f11":
            self.toggle_fullscreen()
        elif key == "f12":
            self._screenshot_key()
        elif key == "tab":
            self._toggle_pack()
        elif key in ("wheel_up", "wheel_down"):
            if st == "play" and self.player.wstate == "idle":
                self.player.cycle(-1 if key == "wheel_up" else 1)
            elif st == "work":
                self.work.scroll(-3 if key == "wheel_up" else 3)
            elif st == "dialogue":
                self.dialogue.scroll_text(-0.15 if key == "wheel_up" else 0.15)
        elif st == "inventory" and key in ("arrow_left", "arrow_right", "arrow_up", "arrow_down", "enter", "r"):
            self.inventory_ui.key(key.replace("arrow_", ""))
        elif st == "work" and key in ("arrow_up", "arrow_down", "enter"):
            self.work.key(key.replace("arrow_", ""))
        elif st == "dialogue" and key in ("1", "2", "3", "4", "5", "6", "7", "8"):
            self.dialogue.choose(int(key) - 1, True)
        elif st == "dialogue" and key in ("enter", "space"):
            self.dialogue.choose(0, True)
        else:
            for action in self.keymap.get(key, ()):
                self._action(action, True)

    def key_up(self, key):
        key = cfg.normal_key(key)
        if key not in self._keys_down:
            return
        self._keys_down.discard(key)
        for action in self.keymap.get(key, ()):
            self._action(action, False)

    def _action(self, action, down):
        st = self.state
        inp = self.inp
        if action in ("slash", "stab", "parry"):
            if st != "play":
                if not down:
                    inp.lmb_held = inp.rmb_held = inp.mmb_held = False
                return
            if action == "slash":
                inp.lmb_held = down
                inp.lmb = inp.lmb or down
            elif action == "stab":
                inp.rmb_held = down
                inp.rmb = inp.rmb or down
            else:
                inp.mmb_held = down
        elif not down:
            return
        elif action == "jump":
            if st == "play":
                inp.jump = True
        elif action == "use":
            if st == "play":
                inp.use = True
            elif st == "inventory":
                self.inventory_ui.key("use")
            elif st == "work":
                self.work.key("use")
            elif st == "dialogue":
                self.dialogue.choose(0, True)
        elif action == "pack":
            self._toggle_pack()
        elif action == "quests":
            if st == "play":
                self.open_quests()
            elif st == "quests":
                self.close_quests()
            elif st in ("inventory", "work", "craft", "map"):
                self.open_tab("quests")
        elif action == "craft":
            if st == "play":
                self.cook_or_work()
            elif st == "craft":
                self.close_craft()
            elif st == "work":
                self.close_work()
            elif st in ("inventory", "quests", "map"):
                self.open_tab("craft" if self.fire_at_hand() is not None else "work")
        elif action in ("quick1", "quick2"):
            if st == "play":
                self.player.use_quick(int(action[-1]) - 1)
        elif action == "arrows":
            if st == "play":
                self.player.next_arrows()
        elif action == "map":
            if st == "play":
                self.open_map()
            elif st == "map":
                self.close_map()
            elif st in ("inventory", "work", "craft", "quests"):
                self.open_tab("map")
        elif action in ("fist", "knife", "axe", "pick", "bow", "crossbow", "flare", "striker", "rod", "pipe", "stick", "spear",
                        "stone", "sling", "bomb", "firebomb", "musket", "monocular", "launcher"):
            if st == "play":
                self.player.select(action)
        elif action == "reload":
            if st == "play":
                self.player.load_musket()
        elif action == "quicksave":
            self.quick_save()
        elif action == "quickload":
            self.quick_load()

    def _toggle_pack(self):
        if self.state == "play":
            self.open_inventory()
        elif self.state == "inventory":
            self.close_inventory()
        elif self.state in ("work", "craft", "quests", "map"):
            self.open_tab("inventory")

    def _key_escape(self):
        st = self.state
        if st == "play":
            self.pause()
        elif st == "inventory":
            self.close_inventory()
        elif st == "map":
            self.close_map()
        elif st == "trade":
            self.exchange.cancel()
        elif st == "quests":
            self.close_quests()
        elif st == "craft":
            self.close_craft()
        elif st == "work":
            self.close_work()
        elif st == "dialogue":
            self.dialogue.close()
        elif st == "menu":
            self.menu.back()

    def _screenshot_key(self):
        folder = os.path.join(cfg.BASE_DIR, "screenshots")
        os.makedirs(folder, exist_ok=True)
        path = os.path.join(folder, time.strftime("ranger_%Y%m%d_%H%M%S.png"))
        if self.gfx.screenshot(path) and self.hud:
            self.message("Screenshot saved.")

    def _window_event(self, win):
        if win is not self.win:
            return
        if win.isClosed():
            return
        props = win.getProperties()
        if self.sound is not None and props.hasForeground():
            self.sound.set_focus(props.getForeground() and not props.getMinimized())
        if self.state == "play" and not props.getForeground() and not self.fixed_step and not self.scripted:
            self.pause()

    def capture_mouse(self, flag):
        """Hide and hold the pointer for mouse look, or give it back for the menus."""
        self.captured = flag
        self._mouse_skip = True
        self._keys_down.clear()
        if self.win is None or not hasattr(self.win, "requestProperties") or self.scripted:
            return                                  # offscreen or scripted: leave the pointer alone
        props = WindowProperties()
        props.setCursorHidden(flag)
        props.setMouseMode(WindowProperties.MConfined if flag else WindowProperties.MAbsolute)
        self.win.requestProperties(props)

    def _read_input(self):
        inp = self.inp
        mw = self.mouseWatcherNode
        if mw is None or self.scripted:
            return
        down = mw.isButtonDown
        hb = self.held_buttons

        def held(action):
            for handle in hb[action]:
                if down(handle):
                    return True
            return False

        right = held("right") or down(KeyboardButton.right())
        left = held("left") or down(KeyboardButton.left())
        fwd = held("forward") or down(KeyboardButton.up())
        back = held("back") or down(KeyboardButton.down())
        inp.move_x = (1.0 if right else 0.0) - (1.0 if left else 0.0)
        inp.move_y = (1.0 if fwd else 0.0) - (1.0 if back else 0.0)
        inp.duck = held("duck")
        inp.sprint = held("sprint")
        inp.rise = held("jump")
        inp.look_dx = 0.0
        inp.look_dy = 0.0
        win = self.win
        if self.captured and win is not None and hasattr(win, "movePointer") and win.getProperties().getForeground():
            cx = win.getXSize() // 2
            cy = win.getYSize() // 2
            ptr = win.getPointer(0)
            x = ptr.getX()
            y = ptr.getY()
            if win.movePointer(0, cx, cy):
                if self._mouse_skip:
                    self._mouse_skip = False
                else:
                    inp.look_dx = float(x - cx)
                    inp.look_dy = float(y - cy)

    # ================================================================== game flow
    def message(self, text):
        if self.hud is not None:
            self.hud.message(text)

    def give(self, item, count):
        left = self.player.inventory.add(item, count)
        got = count - left
        if got:
            self.message("+%d %s" % (got, item_name(item, got)))
            self.sound.play("coins" if item == "coin" else "pickup")
        if left:
            self.pickups.drop(item, left, self.player.feet())
            self.message("Your pack is full.")
        self.hud.weapon_changed()

    def unaware(self, c):
        """True if a creature has no idea the ranger is there (for sneak attacks)."""
        if not c.alive:
            return False
        if c.hostile:
            return c.state == "out" or (c.state in ("guard", "return", "search", "lamps") and c.aware < 1.0)
        return getattr(c, "state", "") not in getattr(c, "wary", ("flee", "watch")) and not c.friendly

    def blood(self, x, y, z, n=1, spread=0.3, size=0.07):
        """Blood falls to the ground about a place: `n` stains within `spread` metres of it."""
        phys = self.world.physics
        ter = self.world.terrain
        for _ in range(n):
            a = self.rng.uniform(0.0, math.tau)
            r = spread * math.sqrt(self.rng.random())
            px, py = x + math.cos(a) * r, y + math.sin(a) * r
            g = phys.ground(px, py, z + 0.6)
            if g < z - 2.5 or ter.water_level(px, py) > g:
                continue                        # (nothing to fall on, or into the water with it)
            if abs(g - ter.height(px, py)) < 0.06:
                gx, gy = ter.gradient(px, py)
                normal = (-gx, -gy, 1.0)
            else:
                normal = (0.0, 0.0, 1.0)        # (the floor of the tower, a stair)
            self.effects.stain((px, py, g), normal, size)

    def hunted(self):
        """Is somebody, or something, after the ranger right now?"""
        return any(c.alive and c.hunting() for c in self.creatures.all)

    def on_player_hit(self, c, killed, note):
        self.hud.hit_marker(killed)
        self.hud.set_target(c)
        if note == "sneak":
            self.message("Sneak attack!")
        elif note == "head":
            self.message("A hit to the head!")
        elif note == "heart":
            self.message("A hit to the heart!")
        elif note == "crit":
            self.message("A critical hit!")
        elif note == "headshot":
            self.message("Headshot! The bodkin went through the helmet.")
        elif note == "deadly":
            self.message("A deadly hit!")
        elif note == "helmet":
            self.message("The arrow glances off the helmet.")
        elif note == "bled":
            self.message("%s bleeds to death." % (c.name if c.kind == "person" else "The " + c.name.lower()))
        elif note == "out" and not killed:
            self.message("Knocked senseless: he will lie there for half a minute.")
        elif note == "helmet_blunt" and not killed:
            self.message("His helmet takes the blow: it only checks him for a moment.")
        elif note == "slowed" and not killed:
            self.message("It checks him for a moment.")
        elif note == "stunned" and not killed:
            self.message("The %s is stunned and staggers off." % c.name.lower())
        if not killed and c.alive and c.kind != "person" and getattr(c, "shy", True):
            self.message("The %s is wounded and runs." % c.name.lower())
        if killed:
            if c.kind == "person":
                self.message("%s falls." % c.name)
                left = self.creatures.hostiles_left()
                if c.hostile and getattr(c, "band", "tower") == "tower" and left == 0:
                    self.hud.banner("The watchtower is free", 5.0)
                    self.sound.play("lute_win", delay=0.9)
                    self.message("No bandit is left alive. Garrick will want to hear of it.")
            else:
                self.message("You brought down the %s." % c.name.lower())

    def on_spotted(self, c):
        self.hud.spotted()
        self.sound.spotted()

    def on_player_death(self):
        if self.state == "dialogue":
            self.dialogue.hide()
        self.state = "dead"
        self.dead_timer = 0.0
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.sound.play("body_fall", delay=0.5)

    def new_game(self, sex=None):
        """sex: "man" (the menu starts every game with a man); None keeps who the ranger was."""
        if sex is not None:
            self.player.set_sex(sex)
        self._reset_world()
        self.player.reset()
        self.creatures.spawn_all()
        self.pickups.spawn_world()
        self.flags = {}
        self.stranger_bed.sync()
        self.marks = []
        self.stock = {who: [[i, c] for i, c, _price in t["stock"]] for who, t in TRADERS.items()}
        for c in self.chests:
            c.items = [[i, n] for i, n in c.start]
        for b in self.bushes:
            b.set_wait(0.0)
        self.quests.reset()
        self.clock = 0.0
        self.world.sky.set_hour(START_HOUR)
        self.world.sky.day = 0
        self.recipes = set()
        for fire in self.world.fires:
            fire.set_lit(fire.kept)             # the camp's, the tower's and the stranger's burn, the piles do not
        music = not self.in_game and self.sound.music_heard()       # the title's music is still sounding ...
        self._enter_play(fresh=True)
        self.hud.banner("Ranger", 4.0)
        if not music:                                               # ... and dies away now: no lute over it
            self.sound.play("lute_intro", delay=0.7)
        keys = [self.key_label(a) for a in ("forward", "left", "back", "right")]
        self.message("%s move, mouse look. %s opens your pack, Esc the menu." % (
            "".join(keys) if all(len(k) == 1 for k in keys) else ", ".join(keys), self.key_label("pack")))

    def set_trap(self, item):
        """Set a trap from the pack on the ground before the ranger."""
        return self.traps.set_up(item)

    def set_rocket(self, item):
        """Set a fireworks rocket from the pack into the ground before the ranger."""
        return self.rockets.set_up(item)

    def _reset_world(self):
        self.traps.clear()
        self.rockets.clear()
        self.fires_oil.clear()
        self.holders.reset()
        self.contest.reset()
        for fire in list(self.own_fires):
            self.remove_fire(fire)
        for fire in self.world.fires:           # the wood at the old fire places lies ready again
            if fire.pot is not None:
                fire.take_pot()
            if not fire.kept:
                fire.fuel = FIRE["pile_seconds"]
                fire.wood_np.show()
                fire.coal_np.hide()
                fire.cold_t = 0.0
        self.sound.reset()
        self.wildlife.reset()
        self.swamp_life.reset()
        self.weather.reset()
        self.flush.reset()
        self.torches = []
        self.torch_light = None
        self.projectiles.clear()
        self.effects.clear()
        self.pickups.clear()
        self.creatures.clear()
        for c in self.chests:
            c.set_open(False, instant=True)
        self.hud.clear_messages()
        self.hud.set_target(None)
        self.hud.target_t = 0.0

    def _enter_play(self, fresh=False):
        self.in_game = True
        self.state = "play"
        self.menu.close()
        self.inventory_ui.close()
        self.map_ui.close()
        self.exchange.close()
        self.quests.close()
        self.craft.close()
        self.work.close()
        self.tabs.hide()
        self.pending_trade = None
        self.pending_travel = None
        self.dialogue.hide()
        self.hud.show(True)
        self.hud.set_fade(0.0, instant=not fresh)
        if fresh:
            self.hud.set_fade(1.0, instant=True)
            self.hud.set_fade(0.0)
        self.hud.weapon_changed()
        self.player.body.root.show()
        self.player.view.set_visible(True)
        self.player.view._first = True
        self.inp.release_all()
        self.capture_mouse(True)

    def pause(self):
        if self.state != "play":
            return
        self.state = "menu"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.show(False)
        self.menu.open("main")
        self.sound.play("ui_click")

    def resume(self):
        if not self.in_game or not self.player.alive:
            return
        self.state = "play"
        self.menu.close()
        self.hud.show(True)
        self.inp.release_all()
        self.capture_mouse(True)

    def open_inventory(self):
        if self.state != "play" or not self.player.alive:
            return
        self.state = "inventory"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.inventory_ui.open()
        self.tabs.show("inventory")
        self.sound.play("ui_open")

    def close_inventory(self):
        if self.state != "inventory":
            return
        self._close_tab_screen("inventory")
        self.tabs.hide()
        self.sound.play("ui_open", 0.8, pitch=0.88)
        self.state = "play"
        self.inp.release_all()
        self.capture_mouse(True)

    def open_quests(self):
        if self.state != "play" or not self.player.alive:
            return
        self.state = "quests"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.quests.open()
        self.tabs.show("quests")
        self.sound.play("ui_open", pitch=1.05)

    def close_quests(self):
        if self.state != "quests":
            return
        self._close_tab_screen("quests")
        self.tabs.hide()
        self.sound.play("ui_open", 0.8, pitch=0.9)
        self.state = "play"
        self.inp.release_all()
        self.capture_mouse(True)

    # ---- cooking
    def fire_at_hand(self):
        """The burning fire the ranger stands by, if there is one."""
        p = self.player
        best = None
        for f in self.world.fires:
            d = math.hypot(f.pos[0] - p.x, f.pos[1] - p.y)
            if f.lit and d < CampFire.reach + 0.6 and abs(f.pos[2] - p.z) < 2.0 and (best is None or d < best[0]):
                best = (d, f)
        return best[1] if best is not None else None

    def cook_or_work(self):
        """The key for it: next to a burning fire the ranger cooks, anywhere else he crafts."""
        fire = self.fire_at_hand()
        if fire is not None:
            self.cook_at(fire)
        else:
            self.open_work()

    # ---- the tabs over the pack, crafting, cooking, the quest book and the map
    def _close_tab_screen(self, st):
        """Put away the screen of a tab (the state of the game is left to the caller)."""
        if st == "inventory":
            self.inventory_ui.close()
            self.player.check_weapon()
            self.hud.weapon_changed()
        elif st == "work":
            self.work.close()
            self.hud.weapon_changed()
        elif st == "craft":
            self.craft.close()
            self.hud.weapon_changed()
        elif st == "quests":
            self.quests.close()
        elif st == "map":
            self.map_ui.close()

    def open_tab(self, name):
        """Go from one of the tabbed screens (or from the game) straight to another."""
        st = self.state
        if st == name or not self.player.alive or st not in ("play", "inventory", "work", "craft", "quests", "map"):
            return
        if name == "work" and not self.player.inventory.has("knife"):
            self.message("Crafting is knife work, and you have no knife.")
            return
        if st != "play":
            self._close_tab_screen(st)
            self.state = "play"             # (for a moment: the openers want it so)
        if name == "inventory":
            self.open_inventory()
        elif name == "work":
            self.open_work()
        elif name == "craft":
            fire = self.fire_at_hand()
            if fire is not None:
                self.cook_at(fire)
            else:
                self.open_craft(None)
        elif name == "quests":
            self.open_quests()
        elif name == "map":
            self.open_map()

    def cook_at(self, fire):
        """The ranger sets about cooking at a burning fire: his pot is hung over it first, if he
        carries one and none hangs there; then he is shown what he can cook."""
        if self.state != "play" or not self.player.alive or not fire.lit:
            return
        inv = self.player.inventory
        if not fire.pot_hangs() and inv.has("pot"):
            inv.remove("pot", 1)
            fire.hang_pot("own")
            self.message("You hang the pot over the fire.")
            self.sound.play("hit_wood", 0.4, fire.pos, 1.3)
            self.flags["pot_hung"] = True
        self.open_craft(fire)

    def take_pot(self, fire):
        """Down from the fire with the ranger's pot, and back into the pack."""
        if fire.pot != "own":
            return
        if self.player.inventory.add("pot", 1):
            self.message("There is no room in your pack for the pot.")
            return
        fire.take_pot()
        self.message("You take the pot down.")
        self.sound.play("pickup", 0.9, pitch=0.85)
        self.player.pack_changed()

    def douse_fire(self, fire):
        """Pour water on a fire. False if the ranger has none in his bottle."""
        p = self.player
        need = FIRE["douse_water"]
        if fire.kept or not fire.lit:
            return True
        if not p.inventory.has("bottle") or p.bottle < need:
            return False
        p.bottle -= need
        left = fire.fuel
        fire.put_out()
        self._fire_went_out(fire, left)
        self.message("You pour water on the fire. It hisses and dies.")
        self.sound.play("sizzle", 1.0, fire.pos, 0.8)
        self.flags["doused"] = True
        self.hud.weapon_changed()
        return True

    def _fire_went_out(self, fire, fuel_left=0.0):
        """A fire has burnt down or was put out: one or two lumps of charcoal are left in the ashes, and now
        and then a piece of wood that can still be used (always, if it was put out with wood enough still on
        it)."""
        for k in range(self.rng.randint(1, 2)):
            a = self.rng.uniform(0.0, math.tau)
            x, y = fire.pos[0] + math.cos(a) * 0.18, fire.pos[1] + math.sin(a) * 0.18
            self.pickups.add("charcoal", 1, (x, y, fire.pos[2] + 0.01), hpr=(self.rng.uniform(0.0, 360.0), 0, 0))
        if fuel_left >= FIRE["left_wood_from"] or self.rng.random() < FIRE["left_wood"]:
            a = self.rng.uniform(0.0, math.tau)
            x, y = fire.pos[0] + math.cos(a) * 0.26, fire.pos[1] + math.sin(a) * 0.26
            self.pickups.add("wood", 1, (x, y, fire.pos[2] - 0.04), hpr=(self.rng.uniform(0.0, 360.0), 0, 0))

    def fire_place_near(self, x, y):
        """Is there a fire place of the ranger's at this spot? (No grass and no plant stands in one.)"""
        r = FIRE["bare"]
        return any(math.hypot(f.pos[0] - x, f.pos[1] - y) < r for f in self.own_fires)

    def _bare_spots(self):
        self.gfx.bare_spots([(f.pos[0], f.pos[1], FIRE["bare"]) for f in self.own_fires])

    def _cold_fires(self, dt):
        """A cold fire place of the ranger's falls apart after a while; the camp's pot hangs over
        Garrick's fire in the evening."""
        for fire in list(self.own_fires):
            if fire.lit or fire.fuel > 0.0 or fire.pot is not None:
                continue
            fire.cold_t += dt
            if fire.cold_t > FIRE["remains_seconds"]:
                p = self.player
                if math.hypot(fire.pos[0] - p.x, fire.pos[1] - p.y) > 14.0:      # (not under his eyes)
                    self.remove_fire(fire)
        # (the camp's own pot is Garrick's business: see Hunter in npc.py)

    # ---- crafting
    def open_work(self):
        """Show what the ranger can make with knife and hands."""
        if self.state != "play" or not self.player.alive:
            return
        if not self.player.inventory.has("knife"):
            self.message("Crafting is knife work, and you have no knife.")
            return
        self.state = "work"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.work.open()
        self.tabs.show("work")
        self.sound.play("ui_open", pitch=1.05)

    def close_work(self):
        if self.state != "work":
            return
        self._close_tab_screen("work")
        self.tabs.hide()
        self.sound.play("ui_open", 0.8, pitch=0.88)
        self.state = "play"
        self.inp.release_all()
        self.capture_mouse(True)

    def open_craft(self, fire=None):
        """Show what the ranger can cook at this fire (with no fire, what he knows how to cook: the
        Cooking tab, away from a fire)."""
        if self.state != "play" or not self.player.alive:
            return
        self.state = "craft"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.craft.open(fire)
        self.tabs.show("craft")
        self.sound.play("ui_open", pitch=1.0)

    def close_craft(self):
        if self.state != "craft":
            return
        self._close_tab_screen("craft")
        self.tabs.hide()
        self.sound.play("ui_open", 0.8, pitch=0.88)
        self.state = "play"
        self.inp.release_all()
        self.capture_mouse(True)

    def learn(self, *keys):
        """Somebody taught the ranger how to cook or make something."""
        new = [k for k in keys if k not in self.recipes]
        for k in new:
            self.recipes.add(k)
            self.message("Learned: %s." % RECIPES[k]["name"])
        if new:
            self.sound.play("ui_open", pitch=1.15)

    # ---- fires
    def fire_arrow_landed(self, pos):
        """A fire arrow struck the ground, a tree or a wall. It lights wood that lies ready on a fire
        place near by; else it burns on where it stuck and gives light for a while."""
        for f in self.world.fires:
            if not f.lit and f.fuel > 0.0 and math.dist(f.pos, pos) < FIRE_ARROW["reach"]:
                self.light_fire(f, "The wood catches fire from the arrow.")
                return
        self.torches.append([FIRE_ARROW["light_seconds"], tuple(pos)])
        self.sound.play("sizzle", 0.7, pos, 1.1)

    def _torches(self, dt):
        """Fire arrows that burn on where they landed: flame, sparks and a light of their own."""
        if not self.torches:
            self.torch_light = None
            return
        ex, ey, ez = self.player.eye_pos()
        best = None
        for t in list(self.torches):
            t[0] -= dt
            if t[0] <= 0.0:
                self.torches.remove(t)
                continue
            x, y, z = t[1]
            k = min(1.0, t[0] / 6.0)                # it dies down at the end
            life = max(dt, 0.001) * 1.5
            flick = 0.85 + 0.15 * math.sin(self.clock * 23.0 + x)
            self.effects.glow.spawn((x, y, z + 0.10), (0.0, 0.0, 0.0), 0.22 * k * flick, (1.0, 0.50, 0.12, 0.95), life)
            self.effects.glow.spawn((x, y, z + 0.22), (0.0, 0.0, 0.0), 0.12 * k * flick, (1.0, 0.80, 0.35, 0.9), life)
            if random.random() < dt * 6.0:
                self.effects.ember((x, y, z + 0.1))
            d = (x - ex) ** 2 + (y - ey) ** 2 + (z - ez) ** 2
            if best is None or d < best[0]:
                best = (d, (x, y, z + 0.25), k * flick)
        self.torch_light = None if best is None else (best[1], best[2])

    def light_fire(self, fire, text="The wood catches fire."):
        fire.set_lit(True)
        self.flags["lit_fire"] = True
        self.sound.play("sizzle", 0.8, fire.pos)
        self.message(text)

    def build_fire(self):
        """Lay a fire of the ranger's own on the ground in front of him. Returns True if it lies."""
        p = self.player
        inv = p.inventory
        need = FIRE["build_wood"]
        if inv.count("wood") < need:
            self.message("A fire takes %d pieces of firewood. You have %d." % (need, inv.count("wood")))
            return False
        if self.state == "inventory":
            self.close_inventory()                  # so that the ranger sees what he has laid
        fx, fy = heading_vec(p.yaw)
        x, y = p.x + fx * 1.5, p.y + fy * 1.5
        ter = self.world.terrain
        phys = self.world.physics
        z = ter.height(x, y)
        gx, gy = ter.gradient(x, y)
        ok = (not p.swimming and p.on_ground and z > cfg.WATER_LEVEL + 0.25 and abs(z - p.z) < 0.7
              and abs(phys.ground(x, y, p.z) - z) < 0.05 and math.hypot(gx, gy) < 0.45)
        for c in phys.nearby(x, y, 1.3):
            if math.hypot(c.x - x, c.y - y) < c.r + 0.8:
                ok = False
        if ter.in_river(x, y):
            ok = False
        if not ok:
            self.message("There is no room for a fire here.")
            return False
        if len(self.own_fires) >= FIRE["max_fires"]:
            self.remove_fire(self.own_fires[0])
            self.message("Your oldest fire place is given up.")
        inv.remove("wood", need)
        fire = self.add_fire(x, y, z, need * FIRE["seconds_per_wood"], False)
        for q in list(self.pickups.items):          # what grew on the spot is gone
            if q.fixed_id is not None and math.hypot(q.pos[0] - x, q.pos[1] - y) < FIRE["bare"]:
                self.pickups.remove(q)
        self.message("You lay a fire. Now it wants a spark: flint and steel, or a burning flare.")
        self.sound.play("hit_wood", 0.6, fire.pos, 0.8)
        self.flags["laid_fire"] = True
        p.pack_changed()
        return True

    def add_fire(self, x, y, z, fuel, lit):
        from .props import Fire
        self._fire_no += 1
        fire = Fire(self.gfx, self.world.root, x, y, z, light=0, radius=9.0, seed=10 + self._fire_no % 9, size=0.9,
                    kept=False)
        fire.own = True
        fire.fuel = fuel
        fire.set_lit(lit)
        if fuel <= 0.0:
            fire.wood_np.hide()
            fire.coal_np.show()
        self.world.fires.append(fire)
        self.world.physics.add(fire.collider)
        self.own_fires.append(fire)
        self.fires.append(CampFire(fire))
        self._bare_spots()
        return fire

    def remove_fire(self, fire):
        if fire.pot == "own":                       # his pot is not lost with the fire place
            self.pickups.add("pot", 1, (fire.pos[0], fire.pos[1], fire.pos[2] - 0.05))
        self.own_fires.remove(fire)
        self.world.fires.remove(fire)
        self.world.physics.remove(fire.collider)
        self.fires = [f for f in self.fires if f.fire is not fire]
        fire.destroy()
        self._bare_spots()

    def near_fire(self, x, y, z):
        """Does a burning fire warm someone who lies at this place?"""
        reach = FIRE["sleep_reach"]
        return any(f.lit and math.hypot(f.pos[0] - x, f.pos[1] - y) < reach and abs(f.pos[2] - z) < 3.0
                   for f in self.world.fires)

    # ---- trading and chests
    def open_trade(self, who):
        """Lay out the ranger's pack next to a trader's wares."""
        if self.state != "play":
            return
        t = TRADERS[who]
        prices = {i: price for i, _c, price in t["stock"] + t.get("later", ())}

        def done(theirs):
            self.stock[who] = theirs
        self._open_exchange("trade", t["title"], self.stock.setdefault(who, []), done, prices)
        trader = self.creatures.by_id.get(who)
        if who in voices.LINES and trader is not None:      # he says a word as he lays out his wares
            key = voices.pick(who, "trade", self.last_trade_line.get(who))
            self.last_trade_line[who] = key
            self.exchange.set_words(voices.line(who, key))
            self.sound.say(who, key, trader.eye())

    def open_chest(self, chest):
        if self.state != "play":
            return
        self._open_exchange("take", chest.title, chest.items, chest.closed, places=chest.places)

    def _open_exchange(self, mode, title, theirs, done, prices=None, places=20):
        self.state = "trade"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self._exchange_done = done
        self.exchange.open(mode, title, theirs, done, prices, places)

    def close_exchange(self):
        """The window goes away. (A cancelled trade changes nothing; a chest keeps what was left in it.)"""
        if self.state != "trade":
            return
        self.exchange.close()
        for c in self.chests:
            if c.opened:
                c.set_open(False)
        self.state = "play"
        self.inp.release_all()
        self.capture_mouse(True)

    def cannot_sleep(self):
        """Why the ranger cannot lie down to sleep right now (None if he can)."""
        p = self.player
        ter = self.world.terrain
        if p.swimming or not p.on_ground or p.z < cfg.WATER_LEVEL + 0.05 or ter.in_river(p.x, p.y):
            return "Not here."
        if self.hunted():
            return "You cannot sleep while you are hunted."
        return None

    def ask_sleep(self, blanket=False):
        """The ranger wants to lie down: ask him until when. Returns True if the question was put."""
        why = self.cannot_sleep()
        if why:
            self.message(why)
            return False
        if self.state == "inventory":
            self.close_inventory()
        if self.state != "play":
            return False
        self.rest.blanket = blanket
        self.pending_sleep = None
        self.start_dialogue(self.rest)
        return True

    def lay_blanket(self):
        """Roll the blanket out where the ranger stands and sleep on it (he is asked until when).
        When he wakes it still lies there and has to be rolled up again."""
        return self.ask_sleep(True)

    def open_map(self):
        if self.state != "play" or not self.player.alive:
            return
        self.state = "map"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.map_ui.open()
        self.tabs.show("map")
        self.sound.play("ui_open", pitch=1.1)

    def close_map(self):
        if self.state != "map":
            return
        self._close_tab_screen("map")
        self.tabs.hide()
        self.sound.play("ui_open", 0.8, pitch=0.95)
        self.state = "play"
        self.inp.release_all()
        self.capture_mouse(True)

    def start_dialogue(self, npc):
        if self.state != "play":
            return
        self.state = "dialogue"
        self.inp.release_all()
        self.capture_mouse(False)
        self.hud.set_prompt("")
        self.player.view.set_visible(False)
        self.dialogue.start(npc)

    def end_dialogue(self):
        if self.state != "dialogue":
            return
        self.state = "play"
        self.player.view.set_visible(True)
        self.hud.weapon_changed()
        self.inp.release_all()
        self.capture_mouse(True)
        if self.pending_trade:
            who, self.pending_trade = self.pending_trade, None
            self.open_trade(who)
        elif self.pending_sleep is not None:
            (hour, blanket), self.pending_sleep = self.pending_sleep, None
            if blanket:
                p = self.player
                if not p.inventory.has("blanket"):
                    return
                p.inventory.remove("blanket", 1)
                self.pickups.lay_blanket(p.x, p.y, p.z, p.yaw)
                p.pack_changed()
            self.sleep(blanket, hour)
        elif self.pending_travel is not None:
            wid, self.pending_travel = self.pending_travel, None
            self.fast_travel(wid)

    def fast_travel(self, wid):
        """Go to a waypoint: the screen goes dark, three hours pass on the way (as in a sleep: fires burn
        down, traps fall), and the ranger stands beside the waystone, weary (see TRAVEL in config.py)."""
        if self.state != "play":
            return
        why = self.waypoints.cannot()
        if why:
            self.message(why)
            return
        self.travel_to = self.waypoints.by_id(wid)
        self.state = "travel"
        self.travel_t = 0.0
        self.travelled = False
        self.inp.release_all()
        self.hud.set_prompt("")
        self.hud.set_fade(1.0)

    def _update_travel(self, dt):
        self.travel_t += dt
        if not self.travelled and self.travel_t > 1.3:
            self.travelled = True
            p = self.player
            w = self.travel_to
            t = cfg.TRAVEL
            ax, ay = w.arrive
            p.x, p.y = ax, ay
            p.z = self.world.physics.ground(ax, ay, self.world.terrain.height(ax, ay) + 0.5)
            p.vx = p.vy = p.vz = 0.0
            p.yaw = math.degrees(math.atan2(-(w.x - ax), w.y - ay)) % 360.0     # (looking at the stone)
            p.cam_z = p.z + p.eye
            self.world.sky.pass_hours(t["hours"])
            p.dry_hours(t["hours"], False)                  # (on the road out of doors: a shower wets him)
            burnt = self._time_passes(t["hours"], False)
            p.buffs["weary"] = [t["weary_factor"], t["weary"]]
            self.hud.set_fade(0.0)
            self.message("After %d hours on the road you come to %s. Your legs are heavy: for a while your strength "
                         "comes back slowly." % (round(t["hours"]), w.name.lower()))
            if burnt:
                self.message("The fire you left has burnt down meanwhile.")
        self.world.update(dt)
        self._update_air(dt)
        self.hud.update(dt)
        if self.travel_t > 2.6:
            self.state = "play"
            self.inp.release_all()

    def _update_air(self, dt):
        """While he sleeps or travels: the rain and the swamp's mist follow the hour (else he would wake
        to the sky, the drops and the sound of the weather he lay down in)."""
        self.swamp_life.fog.update(dt)
        self.weather.update(dt)

    def _time_passes(self, hours, long):
        """While the ranger sleeps or travels: the fires burn down (no fire lasts a long night unless
        somebody keeps it), traps fall, flares burn, people are where they are at the new hour. True if
        a fire of his went out meanwhile."""
        burnt = False
        minutes = self.settings["day_length"] or 24
        seconds = hours / 24.0 * minutes * 60.0     # how long the fires burnt meanwhile
        for f in self.world.fires:
            if f.kept:
                continue
            if not f.lit and f.fuel <= 0.0:
                f.cold_t += seconds                 # (a cold fire place grows older meanwhile)
            elif long and (f.lit or f.fuel > 0.0):
                if f.lit:
                    burnt = True
                    self._fire_went_out(f)
                f.put_out()
            elif f.lit and f.burn(seconds):
                burnt = True
                self._fire_went_out(f)
        self.traps.sleep(seconds)
        self.holders.sleep(seconds)
        self.contest.reset()                    # (nobody shoots on in the meantime)
        for c in self.creatures.all:
            if hasattr(c, "snap"):
                c.snap()
        return burnt

    def sleep(self, blanket=False, until=None):
        """Lie down, in the tent or on the blanket: the screen goes dark and it is the hour he chose
        (the morning, if none is given). A full night next to a burning fire gives back all health,
        without one only half (a warm cloak helps); a shorter sleep gives the same part of it."""
        if self.state != "play":
            return
        p = self.player
        until = SLEEP["until"][0][1] if until is None else until
        hours = (until - self.world.sky.hour) % 24.0
        if hours < 0.5:
            hours += 24.0
        self.sleep_until = until
        self.sleep_hours = hours
        self.sleep_warm = self.near_fire(p.x, p.y, p.z)
        self.sleep_wet = not self.sleep_warm and p.clothes >= WET["wet"]
        bed = self.bed.pos                      # (under a roof, under the rock or in the tent no rain reaches him)
        self.sleep_roofed = (self.weather.covered or self.weather.roofed or
                             (not blanket and math.hypot(p.x - bed[0], p.y - bed[1]) < self.bed.reach + 1.0))
        self.sleep_blanket = blanket
        if self.sleep_warm:
            full = SLEEP["fire"]
        elif self.sleep_wet:                    # (wet wool keeps nobody warm)
            full = SLEEP["no_fire"] * WET["sleep"]
        else:
            full = min(SLEEP["fire"], SLEEP["no_fire"] + p.inventory.amount("warm"))
        self.sleep_heal = full * min(1.0, hours / SLEEP["hours"])
        self.state = "sleep"
        self.sleep_t = 0.0
        self.slept = False
        self.inp.release_all()
        self.hud.set_prompt("")
        self.hud.set_fade(1.0)

    def _update_sleep(self, dt):
        self.sleep_t += dt
        if not self.slept and self.sleep_t > 1.3:
            self.slept = True
            p = self.player
            hours = self.sleep_hours
            self.world.sky.pass_hours(hours)            # (it is the hour he chose, and the day goes on)
            p.dry_hours(hours, self.sleep_warm, self.sleep_roofed)     # (his clothes have dried meanwhile, or partly)
            p.health = min(cfg.MAX_HEALTH, p.health + self.sleep_heal)
            p.stamina = cfg.MAX_STAMINA
            p.exhausted = False
            long = hours >= 5.0
            if long:
                p.night_passed()                    # wounds have closed, poison and yesterday's meal are gone
            burnt = self._time_passes(hours, long)
            self.hud.set_fade(0.0)
            when = {6.5: "at first light", 12.0: "with the sun high in the sky", 18.5: "as the sun gets low",
                    0.0: "in the middle of the night"}.get(self.sleep_until, "")
            if self.sleep_warm:
                self.message("You wake %s, warm and rested." % when)
            elif self.sleep_wet:
                self.message("You slept cold and wet. You wake %s, stiff and shivering: in dry clothes, or by a "
                             "fire, you would have slept better." % when)
            else:
                self.message("You wake %s, stiff with cold. By a fire you would have slept better." % when)
            if burnt:
                self.message("The fire has burnt down meanwhile.")
            if self.sleep_blanket:
                self.message("Your blanket lies on the ground: roll it up before you go.")
            self.sound.bird_t = 0.5                 # the first bird of the morning
        self.world.update(dt)
        self._update_air(dt)
        self.hud.update(dt)
        if self.sleep_t > 2.6:
            self.state = "play"
            self.inp.release_all()

    # ---- saving
    def save_game(self, slot):
        if not self.in_game or not self.player.alive:
            return False
        ok = savegame.save(self, slot)
        self.message("Game saved." if ok else "Saving failed.")
        return ok

    def load_game(self, slot):
        data = savegame.read(slot)
        if data is None:
            self.message("There is no saved game in that slot.")
            return False
        self._reset_world()
        self.creatures.spawn_all()
        try:
            savegame.apply(self, data)
        except Exception as exc:                    # a broken file must not take the game down
            print("[load] failed:", repr(exc))
            self.new_game()
            self.message("That save could not be read. A new game was started.")
            return False
        self.quests.reset()
        self._enter_play()
        self.message("Game loaded.")
        return True

    def quick_save(self):
        if self.state == "play":
            self.save_game("quick")

    def quick_load(self):
        if self.state in ("play", "dead") or (self.state == "menu" and self.in_game):
            if savegame.read("quick") is None:
                self.message("No quick save yet (F5 saves).")
                return
            self.load_game("quick")

    def toggle_fullscreen(self):
        self.settings["fullscreen"] = not self.settings["fullscreen"]
        self.apply_fullscreen()
        self.settings.save()
        if self.menu is not None:
            self.menu.refresh()

    def apply_fullscreen(self):
        if self.win is None or self.fixed_step:
            return
        props = WindowProperties()
        if self.settings["fullscreen"]:
            w = self.pipe.getDisplayWidth()
            h = self.pipe.getDisplayHeight()
            props.setFullscreen(True)
            props.setSize(w, h)
        else:
            w, h = self.settings["window_size"]
            props.setFullscreen(False)
            props.setSize(int(w), int(h))
        self.win.requestProperties(props)
        self._mouse_skip = True

    def quit(self):
        self.userExit()

    def _on_exit(self):
        try:
            self.settings.save()
        except Exception:
            pass

    # ================================================================== the loop
    def _tick(self, task):
        clock = ClockObject.getGlobalClock()
        raw = clock.getDt()
        dt = min(raw, 0.05)
        if raw > 0.0:
            self.fps = damp(self.fps, 1.0 / raw, 4.0, min(raw, 0.25))
        st = self.state
        if st == "loading":
            self._tick_loading()
            return task.cont
        self.gfx.begin_frame()
        if st == "play":
            self._read_input()
            self._update_world(dt, self.inp)
        elif st == "dialogue":
            self._update_world(dt, self.frozen)
        elif st == "dead":
            self._update_world(dt, self.frozen)
            self.dead_timer += dt
            if self.dead_timer > 2.4 and not self.menu.is_open:
                self.hud.set_fade(0.55)
                self.hud.show(False)
                self.menu.open("dead")
        elif st == "sleep":
            self._update_sleep(dt)
        elif st == "travel":
            self._update_travel(dt)
        elif st == "menu":
            self._update_idle(dt)
        elif st == "inventory":
            self.inventory_ui.update(dt)
            self.hud.update(0.0)
        elif st == "map":
            self.map_ui.update(dt)
            self.hud.update(0.0)
        elif st == "trade":
            for c in self.chests:
                c.update(dt)
            self.hud.update(0.0)
        elif st in ("quests", "craft"):
            self.hud.update(0.0)
        elif st == "work":
            self.work.update(dt)
            self.hud.update(0.0)
        self.inp.clear_presses()
        focus = self.camera.getPos(self.render) if (self.player is None or not self.in_game) else LVector3f(*self.player.feet())
        self.gfx.update(dt if st not in ("inventory", "map", "trade", "quests", "craft", "work") else 0.0, focus)
        self.world.reflection.update()
        self.sound.update(dt)
        return task.cont

    def _tick_loading(self):
        try:
            label, frac = next(self._loader)
        except StopIteration:
            self.load_root.removeNode()
            self.load_bg.destroy()
            self.cam.node().setActive(True)
            self.gfx.vm_cam.node().setActive(True)
            self.state = "menu"
            self.hud.show(False)
            self.player.body.root.hide()
            self.player.view.set_visible(False)
            self.menu.open("main")
            self._update_idle(0.0)
            return
        self.load_text.setText(label)
        self.load_bar.setScale(max(frac, 0.001), 1, 1)

    def _update_idle(self, dt):
        """Menus: the world keeps breathing but nothing happens."""
        self.world.update(dt)
        self.wildlife.update(dt)
        self.swamp_life.update(dt)
        self.weather.update(dt)
        self.effects.update(dt, self.camera)
        self.hud.update(dt)
        if not self.in_game:
            # a slow flight around the lake behind the title
            self.title_angle += dt * 2.2
            a = math.radians(self.title_angle)
            lx, ly = cfg.LAKE_CENTER
            x = lx + math.cos(a) * 78.0
            y = ly + math.sin(a) * 66.0
            ground = max(self.world.terrain.height(x, y), 0.0)
            self.camera.setPos(x, y, ground + 24.0 + 4.0 * math.sin(a * 2.0))
            tx, ty = cfg.TOWER_POS
            self.camera.lookAt((lx * 0.6 + tx * 0.4), (ly * 0.6 + ty * 0.4), 4.0)

    def _update_world(self, dt, inp):
        self.clock += dt
        player = self.player
        self._fight_t = getattr(self, "_fight_t", 0.0) - dt
        if self._fight_t <= 0.0:                # (somebody after him: then the quiver cannot be filled)
            self._fight_t = 0.3
            player.inventory.fighting = self.hunted()
        player.update(dt, inp)
        self.creatures.update(dt)
        self.wildlife.update(dt)
        self.swamp_life.update(dt)
        self.birds.update(dt)
        self.skybirds.update(dt)
        self.projectiles.update(dt)
        self.world.update(dt)
        self.world.river.update(dt, self.effects, (player.x, player.y, player.z))
        self._torches(dt)
        self._places(dt)
        for c in self.chests:
            c.update(dt)
        self.contest.update(dt)
        self.pit.update(dt)
        for b in self.bushes:
            b.update(dt)
        self.quests.update(dt)
        self.world.sky.advance(dt)
        for fire in self.world.fires:
            if fire.burn(dt):
                self._fire_went_out(fire)
                if math.hypot(fire.pos[0] - player.x, fire.pos[1] - player.y) < 40.0:
                    self.message("The fire has burnt down." if fire.own else "The fire at the old fire place has burnt down.")
        self._cold_fires(dt)
        self.traps.update(dt)
        self.rockets.update(dt)
        self.fires_oil.update(dt)
        self.holders.update(dt)
        self.forge.update(dt)
        self.grindstone.update(dt)
        self.smoke_t -= dt
        if self.smoke_t <= 0.0:
            self.smoke_t = 0.22
            px, py, _ = player.feet()
            for fire in self.world.fires:
                fx, fy, fz = fire.pos
                if fire.lit and (px - fx) ** 2 + (py - fy) ** 2 < 90.0 ** 2:
                    steam = fire.steam_at()
                    self.effects.smoke((fx, fy, fz + (0.9 if steam is None else 1.15)))
                    if steam is not None and (px - fx) ** 2 + (py - fy) ** 2 < 40.0 ** 2:
                        self.effects.steam(steam)
                    if self.rng.random() < 0.6:
                        self.effects.ember((fx, fy, fz + 0.4))
            for vx, vy, vz, s in self.world.vent_mouths:      # the hot rocks steam
                if (px - vx) ** 2 + (py - vy) ** 2 < 120.0 ** 2:
                    self.effects.vent_steam((vx, vy, vz), s)
        eye = player.eye_pos()
        self._far_fires(dt, eye)
        self.pickups.update(dt, eye)
        self.flush.update(dt, eye)
        if self.state == "play":
            self._interaction(inp, eye)
        self.effects.daylight = self.world.sky.daylight
        self.effects.update(dt, self.camera)
        cam_z = self.camera.getZ()
        under = cam_z < cfg.WATER_LEVEL and self.world.terrain.height(self.camera.getX(), self.camera.getY()) < cfg.WATER_LEVEL
        self.world.sky.set_underwater(under)
        self.weather.update(dt)
        self.hud.update(dt)

    def _far_fires(self, dt, eye):
        """At night a fire far off is a spot of light in the dark (its flames alone would be a pixel)."""
        night = 1.0 - self.world.sky.daylight
        if night < 0.2:
            return
        ex, ey, ez = eye
        life = max(dt, 0.001) * 0.9
        for fire in self.world.fires:
            if not fire.lit:
                continue
            fx, fy, fz = fire.pos
            d = math.sqrt((fx - ex) ** 2 + (fy - ey) ** 2 + (fz - ez) ** 2)
            if d > NIGHT["glow_from"]:
                # (centred on the tips of the flames, where a fire on a ledge is seen first from below)
                k = min(1.0, (d - NIGHT["glow_from"]) / (NIGHT["glow_full"] - NIGHT["glow_from"])) * night
                self.effects.glow.spawn((fx, fy, fz + 0.9 * fire.size), (0.0, 0.0, 0.0), max(0.75, d * 0.010),
                                        (1.0, 0.26, 0.06, 0.80 * k), life)

    def _places(self, dt):
        """Has the ranger come to a place worth a mark on his map?"""
        self._place_t = getattr(self, "_place_t", 0.0) - dt
        if self._place_t > 0.0:
            return
        self._place_t = 0.5
        p = self.player
        lm = self.world.landmarks
        f = self.flags
        if not f.get("seen_cave") and math.hypot(p.x - lm.cave_mouth[0], p.y - lm.cave_mouth[1]) < 26.0:
            f["seen_cave"] = True
        lx, ly, _lz = self.world.terrain.lookout
        if not f.get("seen_lookout") and math.hypot(p.x - lx, p.y - ly) < cfg.LOOKOUT_RADIUS + 3.0:
            f["seen_lookout"] = True
            self.hud.banner("The lookout", 4.0)
        if not f.get("purse_found") and "purse" in self.pickups.taken:
            f["purse_found"] = True
        # ---- the high country and the mine
        ter = self.world.terrain
        if not f.get("seen_mine") and math.hypot(p.x - lm.mine_mouth[0], p.y - lm.mine_mouth[1]) < 13.0:
            f["seen_mine"] = True
            self.hud.banner("The old mine", 4.0)
        if not f.get("mine_found") and "n0" in self.pickups.taken:
            f["mine_found"] = True
        if not f.get("seen_top") and math.hypot(p.x - ter.high_top[0], p.y - ter.high_top[1]) < cfg.HIGH_TOP_RADIUS:
            f["seen_top"] = True
            self.hud.banner("The top of the pass", 4.0)
        if not f.get("seen_orcs") and math.hypot(p.x - ter.orc_post[0], p.y - ter.orc_post[1]) < 42.0 \
                and self.creatures.orcs_left():
            f["seen_orcs"] = True
            self.message("Smoke ahead, and the glint of iron: orcs hold the trail.")
        if not f.get("orcs_dead") and f.get("seen_orcs") and self.creatures.orcs_left() == 0:
            f["orcs_dead"] = True
            self.hud.banner("The pass is free", 5.0)
        if not f.get("seen_ice") and p.z > cfg.ICE["level"] - 2.0 and ter.ice_at(p.x, p.y) > 0.5:
            f["seen_ice"] = True
            self.hud.banner("On the glacier", 4.0)
        taken = self.pickups.taken
        if not f.get("ice_found") and ("ice_purse" in taken or "ice_boots" in taken or "ice_rope" in taken):
            f["ice_found"] = True
        if not f.get("ice_letter") and "ice_letter" in taken:
            f["ice_letter"] = f["ice_found"] = True
            self.message("A letter, stiff with frost. Your quest book has what it says.")
        if not f.get("seen_far") and math.hypot(p.x - ter.far_meadow[0], p.y - ter.far_meadow[1]) < 24.0:
            f["seen_far"] = True
            self.hud.banner("The far meadow", 4.0)
        b = ter.bridge
        if not f.get("seen_river") and math.hypot(p.x - b["x"], p.y - b["y"]) < 26.0:
            f["seen_river"] = True
            self.hud.banner("The great river", 4.0)
        if not f.get("seen_fields") and math.hypot(p.x - cfg.FIELDS["centre"][0], p.y - cfg.FIELDS["centre"][1]) < 30.0:
            f["seen_fields"] = True
            self.hud.banner("The fields", 4.0)
        if not f.get("seen_farm") and math.hypot(p.x - cfg.FARM["yard"][0], p.y - cfg.FARM["yard"][1]) < 34.0:
            f["seen_farm"] = True
            self.hud.banner("The farm", 4.0)
        if not f.get("seen_mining") and math.hypot(p.x - cfg.MINING_YARD[0], p.y - cfg.MINING_YARD[1]) < 16.0:
            f["seen_mining"] = True
            self.hud.banner("The old diggings", 4.0)
        bx0, bx1, by0, by1 = cfg.BEYOND_EAST
        edge = None
        nx0, nx1, ny0, ny1 = cfg.NORTH_ROAM
        ex_, ey_, _ez = ter.north_end
        ex0, ex1, ey0, ey1 = cfg.EAST_ROAM
        if p.x > ex1 - 2.0:
            edge = "The land goes on eastwards, into other country. That is a way for another day."
        elif math.hypot(p.x - ex_, p.y - ey_) < cfg.NORTH_END_RADIUS or (nx0 < p.x < nx1 and p.y > ny1 - 2.0):
            edge = "The path climbs on into the mountains. That is a way for another day."
        elif p.x > ex0 + 6.0 and (p.y < ey0 + 2.0 or p.y > ey1 - 2.0):
            edge = "The grassland goes on along the river into wild hills. That is a way for another day."
        elif bx0 + 20.0 < p.x < ex0 and (p.y < by0 + 2.0 or (p.y > by1 - 2.0 and not nx0 < p.x < nx1)):
            edge = "The valley goes on into wild hills. That is a way for another day."
        if edge and self.clock - getattr(self, "_edge_told", -99.0) > 20.0:
            self._edge_told = self.clock
            self.message(edge)
        # ---- the third eagle, and what becomes of the stranger
        e = self.wildlife.wounded()
        if e is not None and not f.get("eagle_seen") and math.hypot(p.x - e.x, p.y - e.y) < 12.0:
            f["eagle_seen"] = True
            self.message("A great eagle sits on the ground by the spring, one wing hanging.")
        away = math.hypot(p.x - lx, p.y - ly)
        if f.get("eagle_freed") and not f.get("stranger_gone") and away > 70.0:
            man = self.creatures.by_id.get("stranger")
            if man is not None:
                man.leave()                         # while nobody looks: he goes, and leaves two things behind
                f["stranger_gone"] = True
                sx, sy, sz = lm.seat
                vx, vy = self.world.terrain.lookout_view
                for item, side in (("watcher_cloak", -0.55), ("eagle_feather", 0.55)):
                    x, y = sx + vx * 1.0 - vy * side, sy + vy * 1.0 + vx * side
                    self.pickups.add(item, 1, (x, y, self.world.physics.ground(x, y, sz + 0.5)))
        if f.get("stranger_gone") and not f.get("lookout_empty") and away < cfg.LOOKOUT_RADIUS + 2.0:
            f["lookout_empty"] = True
            self.message("The lookout is empty. The fire still burns; something lies by the log.")
        if p.inventory.has("rod"):
            f["has_rod"] = True
        self.waypoints.update()

    def _interaction(self, inp, eye):
        """What is the ranger looking at, and did they press E?"""
        player = self.player
        if not player.alive:
            return
        fx, fy, fz = player.forward()
        ex, ey, ez = eye
        best = None
        best_score = 1e9

        def consider(obj):
            nonlocal best, best_score
            px, py, pz = obj.focus()
            dx, dy, dz = px - ex, py - ey, pz - ez
            d = math.sqrt(dx * dx + dy * dy + dz * dz)
            if d > obj.reach or d < 1e-4:
                return
            cos = (dx * fx + dy * fy + dz * fz) / d
            need = 0.86 if d > 1.2 else 0.55
            if cos < need:
                return
            score = (1.0 - cos) * 6.0 + d * 0.12
            if score < best_score:
                if obj.prompt(self) is None:
                    return
                best_score = score
                best = obj

        for p in self.pickups.near(eye):
            if abs(p.pos[0] - ex) < 3.0 and abs(p.pos[1] - ey) < 3.0:
                consider(p)
        for c in self.creatures.interactables():
            if abs(c.x - ex) < 4.0 and abs(c.y - ey) < 4.0:
                consider(c)
        for c in self.chests:
            consider(c)
        consider(self.pit)
        consider(self.anvil)
        consider(self.forge)
        consider(self.grindstone)
        consider(self.bed)
        consider(self.stranger_bed)
        consider(self.tower_bed)
        for t in self.traps.all:
            if abs(t.pos[0] - ex) < 4.0 and abs(t.pos[1] - ey) < 4.0:
                consider(t)
        for r in self.rockets.all:
            if r.state == "set" and abs(r.pos[0] - ex) < 4.0 and abs(r.pos[1] - ey) < 4.0:
                consider(r)
        for h in self.holders.all:
            if abs(h.pos[0] - ex) < 4.0 and abs(h.pos[1] - ey) < 4.0:
                consider(h)
        if abs(self.wildlife.eagles[2].x - ex) < 5.0 and abs(self.wildlife.eagles[2].y - ey) < 5.0:
            consider(self.eagle)
        consider(self.shore)
        if self.swamp_life.shown:
            consider(self.swamp_life.catch)             # (a fen fire, to catch in a bottle)
        for b in self.bushes:
            if abs(b.xy[0] - ex) < 4.0 and abs(b.xy[1] - ey) < 4.0:
                consider(b)
        for fire in self.fires:
            consider(fire)
        self.target = best
        self.hud.set_prompt(best.prompt(self) if best is not None else "")
        if inp.use and best is not None and player.wstate == "idle":
            best.interact(self)
            self.hud.weapon_changed()


class Benchmark:
    """--benchmark: start a game, walk a fixed route for a few seconds, report the frame rate.
    With --hidden the same run is drawn without a window (and without sound)."""
    ROUTE = [(-27.0, -78.0), (-24.0, -66.0), (-12.0, -44.0), (-12.0, -22.0), (-22.0, -4.0), (-28.0, 14.0),
             (-28.0, 30.0), (-31.0, 43.0)]

    def __init__(self, game, seconds=24.0, shot=None):
        self.game = game
        self.seconds = seconds
        self.shot = shot
        self.started = False
        self.times = []
        self.t = 0.0
        self.leg = 1
        self.logic = 0.0
        self.logic_n = 0
        game.scripted = True
        inner = game._update_world

        def timed(dt, inp):
            t0 = time.perf_counter()
            inner(dt, inp)
            self.logic += time.perf_counter() - t0
            self.logic_n += 1
        game._update_world = timed
        game.taskMgr.add(self.tick, "benchmark", sort=-5)

    def tick(self, task):
        g = self.game
        if g.state == "loading":
            return task.cont
        if not self.started:
            self.started = True
            g.new_game()
            for c in g.creatures.all:           # nobody interrupts the walk
                if c.hostile:
                    c.sight = 0.0
            return task.cont
        dt = ClockObject.getGlobalClock().getDt()
        self.t += dt
        if self.t > 1.0:
            self.times.append(dt)
        p = g.player
        inp = g.inp
        tx, ty = self.ROUTE[min(self.leg, len(self.ROUTE) - 1)]
        dx, dy = tx - p.x, ty - p.y
        if math.hypot(dx, dy) < 1.2 and self.leg < len(self.ROUTE) - 1:
            self.leg += 1
        want = math.degrees(math.atan2(-dx, dy))
        diff = (want - p.yaw + 180.0) % 360.0 - 180.0
        p.yaw = (p.yaw + clamp(diff, -120.0 * dt, 120.0 * dt)) % 360.0
        p.pitch = -4.0 + 6.0 * math.sin(self.t * 0.5)
        inp.move_y = 1.0
        inp.sprint = True
        if self.t >= self.seconds or not p.alive:
            self.report()
            return task.done
        return task.cont

    def report(self):
        g = self.game
        ts = sorted(self.times)
        if ts:
            n = len(ts)
            avg = sum(ts) / n
            worst = ts[int(n * 0.99)] if n > 100 else ts[-1]
            print("benchmark: %d frames, average %.1f fps, 1%% low %.1f fps, slowest frame %.1f ms" % (
                n, 1.0 / avg, 1.0 / worst, ts[-1] * 1000.0))
            if self.logic_n:
                print("benchmark: game logic %.2f ms per frame" % (self.logic / self.logic_n * 1000.0))
            print("benchmark: %s %dx%d, anti-aliasing %dx, shadows %s, grass %s, reflections %s" % (
                "window" if hasattr(g.win, "requestProperties") else "hidden picture",
                g.win.getXSize(), g.win.getYSize(), g.gfx.samples if g.gfx.scene_tex is not None else 0,
                cfg.SHADOW_NAMES[g.settings["shadows"]], cfg.GRASS_NAMES[g.settings["grass"]],
                "on" if g.settings["reflections"] else "off"))
        if self.shot:
            g.graphicsEngine.renderFrame()
            print("benchmark: screenshot", g.gfx.screenshot(self.shot))
        sys.stdout.flush()
        g.settings.save = lambda: None
        g.userExit()


class WindowCheck:
    """--wintest: a short scripted check of the things only a real window has:
    resizing, full screen, and taking / releasing the mouse pointer."""

    def __init__(self, game, shot=None):
        self.game = game
        self.shot = shot
        self.t = 0.0
        self.stage = 0
        self.log = []
        game.scripted = True
        game.taskMgr.add(self.tick, "wintest", sort=-5)

    def note(self, text):
        self.log.append(text)
        print("wintest:", text)
        sys.stdout.flush()

    def tick(self, task):
        g = self.game
        if g.state == "loading":
            return task.cont
        self.t += ClockObject.getGlobalClock().getDt()
        win = g.win
        st = self.stage
        if st == 0:
            g.new_game()
            for c in g.creatures.all:
                if c.hostile:
                    c.sight = 0.0
            self.stage, self.t = 1, 0.0
        elif st == 1 and self.t > 1.0:
            self.note("start size %dx%d, aspect %.3f" % (win.getXSize(), win.getYSize(), g.getAspectRatio()))
            if win.getProperties().getFullscreen():
                # started in full screen (fullscreen=1 on the command line): only that is looked at
                tex = g.gfx.scene_tex
                self.note("started in full screen: the screen has %dx%d, the picture %dx%d, scene target %s, "
                          "lens aspect %.3f" % (g.pipe.getDisplayWidth(), g.pipe.getDisplayHeight(), win.getXSize(),
                                                win.getYSize(), "%dx%d" % (tex.getXSize(), tex.getYSize())
                                                if tex is not None else "none", g.camLens.getAspectRatio()))
                if self.shot:
                    self.note("screenshot %s" % g.gfx.screenshot(self.shot))
                self.note("done")
                g.userExit()
                return task.done
            props = WindowProperties()
            props.setSize(1100, 700)
            win.requestProperties(props)
            self.stage, self.t = 2, 0.0
        elif st == 2 and self.t > 1.5:
            tex = g.gfx.scene_tex
            self.note("after resize %dx%d, aspect %.3f, scene target %s" % (
                win.getXSize(), win.getYSize(), g.getAspectRatio(),
                "%dx%d" % (tex.getXSize(), tex.getYSize()) if tex is not None else "none"))
            if self.shot:
                self.note("screenshot %s" % g.gfx.screenshot(self.shot))
            g.settings["fullscreen"] = True
            g.apply_fullscreen()
            self.stage, self.t = 3, 0.0
        elif st == 3 and self.t > 2.5:
            p = win.getProperties()
            tex = g.gfx.scene_tex
            self.note("full screen %s, %dx%d, scene target %s" % (
                p.getFullscreen(), win.getXSize(), win.getYSize(),
                "%dx%d" % (tex.getXSize(), tex.getYSize()) if tex is not None else "none"))
            g.settings["fullscreen"] = False
            g.apply_fullscreen()
            self.stage, self.t = 4, 0.0
        elif st == 4 and self.t > 2.0:
            p = win.getProperties()
            self.note("back in a window: full screen %s, %dx%d" % (p.getFullscreen(), win.getXSize(), win.getYSize()))
            # take the pointer the way the game does, read it for a moment, give it back
            g.scripted = False
            g.capture_mouse(True)
            self.stage, self.t = 5, 0.0
        elif st == 5:
            g._read_input()
            if self.t > 1.0:
                p = win.getProperties()
                self.note("pointer taken: hidden %s, confined %s, window in front %s" % (
                    p.getCursorHidden(), p.getMouseMode() == WindowProperties.MConfined, p.getForeground()))
                g.capture_mouse(False)
                g.scripted = True
                self.stage, self.t = 6, 0.0
        elif st == 6 and self.t > 0.7:
            p = win.getProperties()
            self.note("pointer released: hidden %s" % p.getCursorHidden())
            self.note("done")
            g.userExit()
            return task.done
        return task.cont


def main(argv=None):
    from . import gfx as gfxmod
    argv = list(sys.argv[1:] if argv is None else argv)
    settings = cfg.Settings()
    bench = "--benchmark" in argv
    wintest = "--wintest" in argv
    if bench or wintest:
        settings["vsync"] = False              # measure the real speed, do not keep the change
        settings["fullscreen"] = False
        settings["volume"] = settings["ambience"] = settings["voices"] = settings["music"] = 0.0     # these two runs are silent
        settings.save = lambda: None
        for a in argv:                         # e.g. shadows=0 grass=1
            if "=" in a and not a.startswith("-"):
                k, v = a.split("=", 1)
                if k in settings.values:
                    settings[k] = type(cfg.DEFAULT_SETTINGS[k])(int(v)) if not isinstance(
                        cfg.DEFAULT_SETTINGS[k], float) else float(v)
    gfxmod.configure(settings, offscreen=bench and "--hidden" in argv)
    game = Game(settings)
    shot = None
    if "--shot" in argv and argv.index("--shot") + 1 < len(argv):
        shot = argv[argv.index("--shot") + 1]
    if bench:
        Benchmark(game, shot=shot)
    elif wintest:
        WindowCheck(game, shot=shot)
    game.run()
