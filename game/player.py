"""The ranger: movement, camera, health and stamina, weapons and what they hit."""
import math
import random

from panda3d.core import BitMask32, LVecBase3f, LVecBase4f

from . import config as cfg
from .collision import MAX_SLOPE, segment_capsule
from .humanoid import HEAD as HEAD_JOINT, Humanoid
from .inventory import Inventory
from .items import BOW_DRAW_BODY, BowModel, HELD_AS, ITEMS, WEAPON_NAMES, WEAPON_ORDER, item_node, make_item
from .stats import (GRIND, LAUNCHER, MONOCULAR, MUSKET, ROCKET, SHIELDS, SHIELD_HANDS, BLUNT, BOMB, CROSSBOW, SLING, SPEAR, SPEARS, STICK, STICKS, STONE, stick_id, stick_left, BLEED, BLOOD, BOW, BOW_UPGRADES, AXE_UPGRADES, BREATH, CRIT, EDGE, FEN_FIRE, FIRE_ARROW, FISHING, FLARE, FOES, PIPE, POISON, SNEAK_HIT, STAMINA,
                    START_PACK, START_WORN, STRIKER, WATER, WEAPONS, WET)
from .mathutil import angle_diff, approach, clamp, damp, heading_to, heading_vec, lerp, smoothstep
from .viewmodel import PUFF_GLOW, ViewModel

# the numbers of the weapons, the bow, the flare and the water live in stats.py
DRAW_TIME = BOW["draw_time"]
QUICK_DRAW = BOW["quick_draw"]  # how far a snap shot is drawn
QUICK_TIME = BOW["quick_time"]
PARRY_WINDOW = 0.28             # seconds after raising the guard in which a blow is turned completely
SWIM_DEPTH = 1.38               # water deeper than this carries the ranger
MUD_SLOW = 0.5                  # how much of his pace the swamp's deepest mud takes (terrain.swamp; Weather.mud)


def arrow_speed(power):
    """Speed of an arrow in m/s for a draw of 0 .. 1. The last part of the draw adds the most:
    a snap shot stays weak, a full draw carries far and flat."""
    a, b, c = BOW["speed"]
    return a + b * power + c * power ** 3


def lob(dx, dy, dz, speed, fall=1.0):
    """Unit direction to send something off at `speed` so that its arc passes through (dx, dy, dz) from
    where it leaves: the lower of the two arcs (if it cannot reach that far, the longest throw there is).
    `fall`: the part of the pace a stone falls at which it falls. Aimed (nearly) straight up or down, it
    goes as it is aimed."""
    flat = math.hypot(dx, dy)
    if flat > 0.5:
        g = 9.81 * fall
        root = speed ** 4 - g * (g * flat * flat + 2.0 * dz * speed * speed)
        ang = math.atan2(speed * speed - math.sqrt(root), g * flat) if root >= 0.0 else math.radians(45.0)
        return dx / flat * math.cos(ang), dy / flat * math.cos(ang), math.sin(ang)
    ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
    return dx / ln, dy / ln, dz / ln


HAT_ON_HEAD = (0.0, 0.004, 0.205)      # where a hat sits, from the head's joint (the neck)


class Player:
    def __init__(self, game):
        self.game = game
        gfx = game.gfx
        self.inventory = Inventory()
        self.view = ViewModel(gfx)
        self.sex = None                     # "man" or "woman": chosen for a new game (set_sex)
        self.body = None
        self.set_sex("man")
        hide = BitMask32(cfg.MASK_MAIN)
        self.xbow_spanned = False       # the crossbow's string is in the nut, ready to shoot
        self.xbow_aim = 0.0             # 0 .. 1: how far the crossbow is raised to the eye (the right button)
        self.body_items = {"knife": make_item(gfx, "knife"), "axe": make_item(gfx, "axe"), "pick": make_item(gfx, "pick"),
                           "crossbow": make_item(gfx, "crossbow"),
                           "stick": make_item(gfx, "rabbit_stick"), "spear": make_item(gfx, "javelin"),
                           "bomb": make_item(gfx, "bomb"), "firebomb": make_item(gfx, "firebomb"),
                           "stone": make_item(gfx, "stone"), "sling": make_item(gfx, "sling")}
        self.body_bow = BowModel(gfx, length=BOW_DRAW_BODY)
        for n in list(self.body_items.values()) + [self.body_bow.node]:
            n.hide(hide)
        self._body_weapon = None
        self.rng = random.Random(7)
        self.float = make_item(gfx, "float", gfx.render)    # the float of the fishing line, on the water
        self.float.setScale(2.4)                            # larger than life, to be seen from the shore
        self.float.hide()
        self.reset()

    # ------------------------------------------------------------------ who the ranger is
    def set_sex(self, sex):
        """The ranger as a man or as a woman: the body seen in the shadow, in the lake's mirror and when he or
        she looks down (models/ranger.glb or ranger_f.glb)."""
        sex = "woman" if sex == "woman" else "man"
        if sex == self.sex and self.body is not None:
            return
        self.sex = sex
        old = self.body
        gfx = self.game.gfx
        self.body = Humanoid(gfx, gfx.render, "ranger_f" if sex == "woman" else "ranger")
        self.body.set_first_person(True)
        if old is not None:
            for side in list(old.held):                 # (what it held goes into the new hands)
                old.hold(side, None)
            if old.root.isHidden():
                self.body.root.hide()
            old.destroy()
            self._body_weapon = None
            self._sync_body_weapon()

    # ------------------------------------------------------------------ state
    def reset(self, x=None, y=None, yaw=None):
        phys = self.game.world.physics
        self.x = cfg.START_POS[0] if x is None else x
        self.y = cfg.START_POS[1] if y is None else y
        self.z = phys.ground(self.x, self.y, phys.terrain.height(self.x, self.y) + 0.3)
        self.vx = self.vy = self.vz = 0.0
        self.yaw = cfg.START_YAW if yaw is None else yaw
        self.pitch = 0.0
        self.health = cfg.MAX_HEALTH
        self.stamina = cfg.MAX_STAMINA
        self.alive = True
        self.on_ground = True
        self.ducked = False
        self.crouch = 0.0
        self.swimming = False
        self.mud = 0.0                  # how soft the mud is under his feet (0 .. 1)
        self.sprinting = False
        self.exhausted = False
        self.speed = 0.0
        self.eye = cfg.EYE_STAND
        self.cam_z = self.z + self.eye
        self.body_z = self.z            # where the body is drawn: it glides over steps
        self.stamina_delay = 0.0
        self.healing = []               # food at work: [points of health still to come, points per second]
        self.shake = 0.0
        self.dip = 0.0                  # camera dip after landing
        self.roll = 0.0
        self.death_t = 0.0
        self.air_time = 0.0
        self.fall_start = self.z
        self.weapon = "fist"
        self.wstate = "idle"
        self.wt = 0.0
        self.fuse_hiss = 0.0            # (the lit fuse of a bomb in the hand: when it hisses next)
        self.hit_done = False
        self.draw = 0.0
        self.full_time = 0.0
        self.block_time = 0.0
        self.loose_t = 0.0
        self.nock_t = 0.0
        self.queued = None
        self.spread = 0.0
        self.draw_off = False           # a draw was called off with the other button
        self.whirl_turn = 0.0           # how many times the sling has gone round since it was first whirled
        self.cur = None                 # the numbers of the blow under way
        self.back_hand = False          # the slash under way goes from left to right
        self.charge = 0.0               # how far the axe is drawn back for the heavy blow (0 .. 1)
        self.blow_n = 0                 # counts his blows (an enemy judges each one once: ward it off?)
        self.warded_told = -99.0
        self.last_blow = -9.0           # when the last blow ended (game clock)
        self.swish = True               # the rush of air of the blow under way has been played
        self.beat = 0                   # counts the footfalls
        self.stroke_t = 0.0
        self.flare_left = FLARE["burn_seconds"]     # seconds the flare in the pack can still burn
        self.flare_lit = False
        self.water = 100.0              # 100 = not thirsty at all, 0 = parched
        self.bottle = WATER["bottle_drinks"]        # drinks left in the water bottle
        self.thirst_told = 0
        self.wet = 0.0                  # seconds until flint and steel are dry again
        self.clothes = 0.0              # how wet his clothes are: 0 dry .. 1 wet through (WET)
        self.chill = 0.0                # how cold he is in them at night: 0 .. 1
        self.clothes_told = 0           # what he was last told of them: 0 dry, 1 wet, 2 soaked
        self.chill_told = False         # ... and that he is chilled in them
        self.bleeding = []              # open wounds: [health lost per second, seconds left]
        self.poison = None              # poison in the blood: [health lost per second, seconds left]
        self.buffs = {}                 # what a good meal gives: "attack" / "stamina" -> [factor, seconds left]
        self.edge = {"knife": 1.0, "axe": 1.0}      # how keen the blades are: 1 = fresh from the stone, 0 = blunt
        self.arrow_kind = "arrow"       # what goes on the string: "arrow" or "fire_arrow"
        self.musket_loaded = False      # the musket has powder and a ball in it
        self.skip_best = 0              # the most times a stone of his has skipped off the water (SKIP)
        self.musket_aim = 0.0           # 0 at the hip .. 1 at the shoulder, the eye on the sights
        self.launch_fuse = -1.0         # the rocket tube: how long its fuse has burnt (-1: not lit)
        self.launch_aim = 0.0           # 0 carried .. 1 at the shoulder
        self.mono_want = False          # the monocular is wanted at the eye (the left button toggles it)
        self.mono_up = 0.0              # 0 held low .. 1 at the eye
        self.arrow_lit = False          # a fire arrow on the string burns once the bow is drawn
        self.bow_ups = set()            # what was done to his bow: "backing", "string" (see BOW_UPGRADES)
        self.axe_ups = set()            # and to his axe: "shafting" (see AXE_UPGRADES)
        for n in getattr(self, "_axe_extra", ()):
            n.removeNode()
        self._axe_extra = []            # the nodes that show what was done to the axe
        self.view.bow.set_upgrades(self.bow_ups)
        self.body_bow.set_upgrades(self.bow_ups)
        self.strike_flare = False       # flint and steel struck with the other button: for the flare he carries
        self.smoke_t = 0.0              # seconds for which pipe smoke still hangs about him
        self.exhale = 0.0               # seconds until the smoke of a draw is blown out
        self.wisp_t = 0.0               # until the next thread of smoke rises from the bowl
        self.draws = 0                  # draws at the pipe without a break
        self.tired_told = -9.0          # when he was last told that he is too tired to strike
        self.breath = 1.0               # air in the lungs: 1 = full
        self.under = False              # the head is under water
        self.dive_v = 0.0               # how fast he sinks (-) or rises (+) while swimming
        self.drowning = False
        self.fish = None                # what the fishing line is doing, see _rod()
        self.float.hide()
        self.inventory.clear()
        for item, count in START_PACK:
            self.inventory.add(item, count)
        for item in START_WORN:
            self.inventory.add(item, 1)
            self.inventory.wear_item(item)
        self._had_flare = self.inventory.has("flare")
        self.look_dx = 0.0
        self.look_dy = 0.0
        self.tired = False
        self.view._first = True
        self.view.set_visible(True)
        self.body.death = 0.0               # the body stands up again after a death
        self.body.action = None
        self.body.block = 0.0
        self.body.draw = 0.0
        self._body_weapon = None
        self._sync_body_weapon()

    def feet(self):
        return self.x, self.y, self.z

    def chest(self):
        return self.x, self.y, self.z + (1.25 - 0.4 * self.crouch)

    def eye_pos(self):
        return self.x, self.y, self.cam_z

    def body_height(self):
        return lerp(cfg.BODY_HEIGHT_STAND, cfg.BODY_HEIGHT_DUCK, self.crouch)

    def forward(self):
        """Unit view direction."""
        cp = math.cos(math.radians(self.pitch))
        fx, fy = heading_vec(self.yaw)
        return fx * cp, fy * cp, math.sin(math.radians(self.pitch))

    def ray_hit(self, p0, d, length):
        h = self.body_height()
        return segment_capsule(p0, d, length, (self.x, self.y, self.z + 0.3), (self.x, self.y, self.z + h - 0.25), 0.30)

    def bow_factor(self, what):
        """What the things done to the bow make of one of its numbers (damage, speed, draw, nock)."""
        k = 1.0
        for name in self.bow_ups:
            k *= BOW_UPGRADES[name].get(what, 1.0)
        return k

    def upgrades(self, tool):
        """What was done to a tool ("bow" or "axe")."""
        return self.axe_ups if tool == "axe" else self.bow_ups

    def axe_factor(self, what):
        """What the things done to the axe make of one of its numbers (damage, wear)."""
        k = 1.0
        for name in self.axe_ups:
            k *= AXE_UPGRADES[name].get(what, 1.0)
        return k

    def axe_changed(self):
        """Something was done to the axe (or a game was loaded): the binding shows on the axe in his
        hand, seen from his eyes and on his body."""
        for n in self._axe_extra:
            n.removeNode()
        self._axe_extra = []
        if "shafting" in self.axe_ups:
            for holder in (self.view.models["axe"], self.body_items["axe"]):
                self._axe_extra.append(holder.attachNewNode(item_node("axe_shafting")))
        hud = getattr(self.game, "hud", None)
        if hud is not None:
            hud.weapon_changed()

    def bow_changed(self):
        """Something was done to the bow (or a game was loaded): it shows on the bow he holds."""
        self.view.bow.set_upgrades(self.bow_ups)
        self.body_bow.set_upgrades(self.bow_ups)
        hud = getattr(self.game, "hud", None)
        if hud is not None:
            hud.weapon_changed()

    def nocked(self):
        """The kind of arrow that goes on the string next: the chosen kind while the quiver holds
        any of it, else the first other kind in the quiver."""
        kinds = self.inventory.quiver_kinds()
        if self.arrow_kind in kinds or not kinds:
            return self.arrow_kind
        return kinds[0]

    def arrows(self):
        """How many arrows of that kind are in the quiver (what is in the pack cannot be shot)."""
        return self.inventory.quiver_count(self.nocked())

    def set_arrow(self, kind):
        if kind not in self.inventory.quiver_kinds():
            return
        self.arrow_kind = kind
        self.game.message({"fire_arrow": "Fire arrows", "blunt_arrow": "Blunt arrows", "bodkin": "Bodkin arrows"}.get(kind, "Plain arrows")
                          + " go on the string now.")
        self.game.hud.weapon_changed()

    def next_arrows(self):
        """The key for it: the other kind of arrow from the quiver goes on the string."""
        game = self.game
        kinds = self.inventory.quiver_kinds()
        if len(kinds) < 2:
            game.message("There is only one kind of arrow in your quiver." if kinds else "Your quiver is empty.")
            return
        if self.wstate != "idle" or self.draw > 0.05:
            return                              # (not with an arrow on the drawn string)
        self.set_arrow(kinds[(kinds.index(self.nocked()) + 1) % len(kinds)])
        game.sound.play("pickup", 0.6, pitch=1.25)

    def no_arrows(self):
        """Say why the bow cannot be drawn: the quiver is empty (and maybe the pack is not)."""
        game = self.game
        inv = self.inventory
        if inv.count("arrow") + inv.count("fire_arrow") + inv.count("blunt_arrow") + inv.count("bodkin") > 0:
            game.message("Your quiver is empty. There are arrows in your pack: fill it %s." % (
                "when nobody is after you" if game.hunted() else "from there (%s)" % game.key_label("pack")))
        else:
            game.message("No arrows left.")

    # ------------------------------------------------------------------ the edge of the blades
    def edge_factor(self, weapon=None):
        """What the blade in the hand still does of its damage."""
        w = weapon or self.weapon
        if w == "spear":
            item = self.spear_item()
            return SPEAR["edge"][SPEARS.index(item)] if item else 1.0
        if w not in self.edge:
            return 1.0
        return EDGE["dull_damage"] + (1.0 - EDGE["dull_damage"]) * self.edge[w]

    def edge_word(self, weapon):
        e = self.edge.get(weapon, 1.0)
        if e > 1.001:
            return "razor-sharp"
        return "keen" if e >= 0.7 else ("worn" if e >= EDGE["dull"] else "dull")

    def wear_edge(self, how, weapon=None):
        """A blow has landed (how: hit, hard), or an animal was skinned (skin): the blade loses of its edge."""
        w = weapon or self.weapon
        if w == "spear":
            self._wear_spear("thrust" if how == "hit" else "hard")
            return
        if w not in self.edge:
            return
        before = self.edge_word(w)
        wear = EDGE[w].get(how, 0.0) * (self.axe_factor("wear") if w == "axe" else 1.0)
        if self.edge[w] > 1.0:
            wear *= GRIND["wear"]               # (ground on the grindstone: the fine edge holds)
        self.edge[w] = max(0.0, self.edge[w] - wear)
        after = self.edge_word(w)
        if after != before:
            name = WEAPON_NAMES[w].lower()
            self.game.message("Your %s is losing its edge." % name if after == "worn" else
                              "Your %s is dull. A whetstone would make it keen again." % name)
            self.game.hud.weapon_changed()

    def sharpen(self):
        """Draw the whetstone along the knife and the axe, and the points of the throwing spears."""
        game = self.game
        inv = self.inventory
        mine = [w for w in self.edge if inv.has(w)]
        dull_spears = sum(inv.count(item) for item in SPEARS[1:])
        if not mine and not inv.has(SPEARS[0]) and not dull_spears:
            game.message("You have no blade to sharpen.")
            return False
        if all(self.edge[w] >= 0.999 for w in mine) and not dull_spears:
            game.message("Your blades are as keen as a whetstone makes them.")
            return False
        for w in mine:
            self.edge[w] = max(self.edge[w], 1.0)
        for item in SPEARS[1:]:                 # the points of the throwing spears too
            n = inv.count(item)
            if n:
                inv.remove(item, n)
                inv.add(SPEARS[0], n)
        names = ["the " + w for w in mine] + (["the spears"] if dull_spears else [])
        game.sound.play("whet")
        game.message("You draw the stone along the edge: %s %s keen again." % (
            " and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + " and " + names[-1],
            "is" if len(names) == 1 and names[0] != "the spears" else "are"))
        game.hud.weapon_changed()
        return True

    def grind(self):
        """Hold the knife and the axe to the turning grindstone: they come away razor-sharp (GRIND), and the
        points of the throwing spears are set right too. False if there is nothing to grind."""
        game = self.game
        inv = self.inventory
        mine = [w for w in self.edge if inv.has(w)]
        dull_spears = sum(inv.count(item) for item in SPEARS[1:])
        if not mine and not dull_spears:
            game.message("You have no blade to grind.")
            return False
        if all(self.edge[w] >= GRIND["edge"] - 0.01 for w in mine) and not dull_spears:
            game.message("Your blades are razor-sharp already.")
            return False
        for w in mine:
            self.edge[w] = GRIND["edge"]
        for item in SPEARS[1:]:
            n = inv.count(item)
            if n:
                inv.remove(item, n)
                inv.add(SPEARS[0], n)
        names = ["the " + WEAPON_NAMES[w].lower() for w in mine] + (["the spear points"] if dull_spears else [])
        game.message("You hold %s to the wet stone as the wheel turns: razor-sharp now, and the fine edge will "
                     "hold." % (" and ".join(names) if len(names) < 3 else ", ".join(names[:-1]) + " and " + names[-1]))
        game.hud.weapon_changed()
        return True

    def _wear_spear(self, how):
        """A thrust has landed (or met a guard or iron): now and then the point of the spear in the hand
        gets duller (see SPEAR["wear"])."""
        item = self.spear_item()
        if item is None or item == SPEARS[-1] or self.rng.random() >= SPEAR["wear"][how]:
            return
        nxt = SPEARS[SPEARS.index(item) + 1]
        self.inventory.remove(item, 1)
        self.inventory.add(nxt, 1)
        self.game.message("The point of your spear is %s." % ("worn" if nxt == "javelin_worn" else "blunt now. A whetstone "
                                                                                                  "would set it right"))
        self.game.hud.weapon_changed()

    def has_weapon(self, w):
        if w == "flare":
            return self.inventory.has("flare") or self.inventory.has("burnt_stick")
        if w == "striker":
            return self.inventory.has("firestriker")
        if w == "pipe":
            return self.inventory.has("pipe")
        if w == "stick":
            return self.stick_item() is not None
        if w == "spear":
            return self.spear_item() is not None
        return w == "fist" or self.inventory.has(w)

    def spear_item(self):
        """The throwing spear taken in the hand: the keenest he carries (None: he has none)."""
        for item in SPEARS:
            if self.inventory.has(item):
                return item
        return None

    def stick_item(self):
        """The rabbit stick that is taken in the hand: the most worn one he carries (None: he has none)."""
        inv = self.inventory
        for item in STICKS:
            if inv.has(item):
                return item
        return None

    # ------------------------------------------------------------------ wounds, poison and good meals
    def effects(self):
        """What ails or helps the ranger right now: [(text, True if it is bad)]."""
        out = []
        if self.bleeding:
            out.append(("Bleeding", True))
        if self.poison:
            out.append(("Poisoned", True))
        if self.exhausted:
            out.append(("Exhausted", True))
        if self.clothes >= WET["soaked"]:
            out.append(("Soaked", True))
        elif self.clothes >= WET["wet"]:
            out.append(("Wet", True))
        if self.chill > 0.05:
            out.append(("Chilled", True))
        if "dazed" in self.buffs:
            out.append(("Dazed", True))
        for what, label in (("attack", "Strong"), ("stamina", "Hearty"), ("tough", "Hardy"), ("clot", "Staunch"),
                            ("weary", "Weary")):
            b = self.buffs.get(what)
            if b:
                s = int(math.ceil(b[1]))
                out.append(("%s %d:%02d" % (label, s // 60, s % 60), False))
        return out

    def attack_factor(self):
        b = self.buffs.get("attack")
        return b[0] if b else 1.0

    def wound(self, per_second, seconds):
        """A blow has opened a wound that bleeds."""
        if not self.bleeding:
            self.game.message("You are bleeding. A bandage would stop it.")
        self.bleeding.append([per_second, seconds])

    def poisoned(self, per_second, seconds):
        if not self.poison:
            self.game.message("You are poisoned!")
            self.poison = [per_second, seconds]
        else:                                   # more of it: as strong as the stronger, as long as the longer
            self.poison = [max(self.poison[0], per_second), max(self.poison[1], seconds)]

    def night_passed(self):
        """A night's sleep: wounds have closed, poison and the strength of yesterday's meal are gone."""
        self.bleeding = []
        self.poison = None
        self.buffs = {}
        self.breath = 1.0

    def flare_key(self):
        """What the flare in the hand is: still a flare, or only its burnt stick."""
        return "flare" if self.inventory.has("flare") else "burnt_stick"

    def light_flare(self, how="the fire striker"):
        """Set the flare alight (and take it in the hand). Returns True if it burns."""
        game = self.game
        if not self.inventory.has("flare") or self.flare_left <= 0.0:
            game.message("You have no flare that could burn.")
            return False
        if self.swimming:
            game.message("Not in the water.")
            return False
        if self.flare_lit and self.weapon == "flare":
            game.message("The flare is burning already.")
            return False
        self.select("flare")
        self.flare_lit = True
        game.sound.play("sizzle", 0.7, pitch=1.2)
        game.message("You light the flare with %s. It will burn for %s." % (how, self.flare_time()))
        game.hud.weapon_changed()
        return True

    def flare_time(self):
        s = int(math.ceil(self.flare_left))
        return "%d:%02d" % (s // 60, s % 60)

    def drink(self):
        """A drink from the water bottle. Returns True if one was taken."""
        game = self.game
        if self.bottle <= 0:
            game.message("The bottle is empty. Fill it at the lake.")
            return False
        if self.water >= 95.0:
            game.message("You are not thirsty.")
            return False
        self.bottle -= 1
        self.water = min(100.0, self.water + WATER["drink"])
        self.thirst_told = 0
        game.sound.play("drink")
        game.message("You drink. The bottle holds %d more drink%s." % (self.bottle, "" if self.bottle == 1 else "s"))
        return True

    # ------------------------------------------------------------------ weapons: choosing
    def select(self, weapon):
        if weapon == "bow" and self.weapon == "bow" and self.alive and self.wstate == "idle":
            if len(self.inventory.quiver_kinds()) > 1:      # the bow's key again: the other kind of arrow
                self.next_arrows()
            return
        if weapon == self.weapon or not self.alive:
            return
        if not self.has_weapon(weapon):
            self.game.message("You do not carry %s." % {"axe": "an axe", "striker": "flint and steel",
                                                        "rod": "a fishing rod"}.get(weapon, "a " + weapon))
            return
        self._reel_in()
        if self.flare_lit:
            self.flare_lit = False              # put away, the flare goes out; what is left of it keeps
            self.game.message("The flare is out. %s of light are left in it." % self.flare_time())
        self.weapon = weapon
        self.wstate = "idle"
        self.wt = 0.0
        self.draw = 0.0
        self.queued = None
        self._sync_body_weapon()
        self.game.hud.weapon_changed()
        self.game.sound.stop("bow_draw")
        self.game.sound.play("pickup", 0.7, pitch=0.85)

    def cycle(self, step):
        have = [w for w in WEAPON_ORDER if self.has_weapon(w)]
        i = have.index(self.weapon) if self.weapon in have else 0
        self.select(have[(i + step) % len(have)])

    def check_weapon(self):
        """After the pack changed: a weapon that is gone cannot stay in the hand."""
        if not self.has_weapon(self.weapon):
            self._reel_in()
            self.weapon = "fist"
            self.wstate = "idle"
            self.draw = 0.0
            self._sync_body_weapon()
            self.game.hud.weapon_changed()

    def _sync_body_weapon(self):
        """The body seen in shadows and reflections carries the same weapon."""
        w = self.weapon
        if w == self._body_weapon:
            return
        self._body_weapon = w
        b = self.body
        b.hold("r", None)
        b.hold("l", None)
        if w in self.body_items:
            b.hold("r", self.body_items[w], hpr=(0, -90, 0) if w == "crossbow" else (0, 0, 0))
            b.stance = "armed"
        elif w == "bow":
            b.hold("l", self.body_bow.node, hpr=(0, -90, 0))
            b.stance = "bow"
        else:
            b.stance = "idle"

    # ------------------------------------------------------------------ health and stamina
    def use_stamina(self, amount):
        self.stamina = max(0.0, self.stamina - amount)
        self.stamina_delay = 0.8
        if self.stamina <= 0.0:
            self.exhausted = True

    def heal(self, amount):
        self.health = min(cfg.MAX_HEALTH, self.health + amount)

    def use_quick(self, k):
        """Use what is in place k of the belt pouch (the keys for it work without opening the pack)."""
        s = self.inventory.quick[k] if 0 <= k < len(self.inventory.quick) else None
        if s is None:
            self.game.message("That place of your belt pouch is empty. Put something to eat or a remedy in it, from your pack.")
            return False
        ok = self.use_item(s[0], quick=k)
        self.game.hud.weapon_changed()
        return ok

    def use_item(self, item, quick=None):
        """Eat or drink something from the pack (quick: from that place at hand on the belt first).
        Returns True if it was used."""
        d = ITEMS.get(item)
        if not d or not self.inventory.has(item):
            return False
        game = self.game
        if item in HELD_AS and item not in ("flare", "burnt_stick"):
            self.select(HELD_AS[item])          # flint and steel, the fishing rod: taken in the hands
            return self.weapon == HELD_AS[item]
        kind = d["kind"]
        if kind == "bottle":
            return self.drink()
        if kind == "blanket":
            return game.lay_blanket()
        if kind == "wood":
            return game.build_fire()
        if item == "pot":
            game.message("The pot wants a burning fire: look at one and press %s." % game.key_label("use"))
            return False
        if item == "whetstone":
            return self.sharpen()
        if kind == "trap":
            return game.set_trap(item)
        if kind == "rocket":
            return game.set_rocket(item)
        if kind not in ("food", "remedy"):
            return False
        heal = d.get("heal", 0)
        now = d.get("heal_now", 0)
        stam = d.get("stamina", 0)
        seconds = float(d.get("time", 8))
        buff = d.get("buff")
        cures = d.get("cures", ())
        room = cfg.MAX_HEALTH - self.health - self.pending_heal()
        helps = (room >= 0.5 and (heal or now)) or (stam and self.stamina < cfg.MAX_STAMINA)
        helps = helps or (buff and buff[0] not in self.buffs)
        helps = helps or ("bleeding" in cures and self.bleeding) or ("poison" in cures and self.poison)
        helps = helps or (d.get("water") and self.water < 95.0)
        helps = helps or d.get("poisons")                   # (nothing stops him eating what is bad for him)
        if not helps:
            game.message("You are not poisoned." if cures == ("poison",) else "You do not need that right now.")
            return False
        at_hand = self.inventory.quick[quick] if quick is not None else None
        if at_hand is not None and at_hand[0] == item:
            self.inventory.take_quick(quick, 1)
        else:
            self.inventory.remove(item, 1)
        said = []
        if "bleeding" in cures and self.bleeding:
            self.bleeding = []
            said.append("the bleeding stops")
        if "poison" in cures and self.poison:
            self.poison = None
            said.append("the poison is gone")
        if now:
            self.heal(now)
            said.append("+%d health" % now)
        if heal:
            self.healing.append([float(heal), heal / seconds])
            said.append("+%d health over %d seconds" % (heal, seconds))
        if stam:
            self.stamina = min(cfg.MAX_STAMINA, self.stamina + stam)
            self.exhausted = False
        if d.get("water"):
            self.water = min(100.0, self.water + d["water"])
        if d.get("leaves"):
            if self.inventory.add(d["leaves"], 1):
                game.pickups.drop(d["leaves"], 1, self.feet())
            said.append("the bottle is kept")
        if buff:
            what, factor, lasts = buff
            self.buffs[what] = [factor, lasts]
            said.append({"attack": "harder blows", "stamina": "stamina comes back faster",
                         "tough": "blows hurt less", "clot": "no new bleeding wounds",
                         "repel": "the mosquitoes keep away", "glow": "a pale light hangs about you"}.get(what, what) +
                        " for %d minutes" % round(lasts / 60.0))
        if d.get("poisons"):
            game.message("%s: it tastes bitter, and your stomach turns." % d["name"])
            self.poisoned(*d["poisons"])
            game.sound.play("eat")
            return True
        game.message("%s: %s" % (d["name"], ", ".join(said) if said else "done"))
        game.sound.play("drink" if item in ("potion", "antidote", "acorn_brew", "rose_tea", "moon_draught", "moon_ward",
                                            "wine", "ale_bottle", "ale_mug", "fen_draught") else
                        ("pickup" if item == "bandage" else "eat"))
        return True

    def pack_changed(self):
        """Things came into or went out of the pack by trade or from a chest."""
        self.check_weapon()
        self._had_flare = self._had_flare and self.inventory.has("flare")
        self.game.hud.weapon_changed()

    def armored(self):
        return self.inventory.wearing("armor")

    def pending_heal(self):
        """Health that food already eaten will still give."""
        return sum(e[0] for e in self.healing)

    def shield(self):
        """The shield he wears, if he can hold it up now (a weapon of one hand in the right): its id, or None."""
        item = self.inventory.worn.get("shield")
        return item if item in SHIELDS and self.weapon in SHIELD_HANDS else None

    def take_hit(self, damage, attacker=None, kind="melee", foe=None):
        """A blow or an arrow reaches the ranger. Returns parried / blocked / hit / dead.
        foe names the entry of FOES in stats.py that says what else the blow may do: strike
        critically, open a bleeding wound, poison."""
        if not self.alive:
            return "dead"
        game = self.game
        snd = game.sound
        shield = self.shield()
        sh = SHIELDS.get(shield)
        armed = self.weapon != "fist" or sh is not None
        result = "hit"
        if kind == "arrow" and sh and self.wstate == "block" and attacker is not None:
            to = heading_to(attacker.x - self.x, attacker.y - self.y)
            if abs(angle_diff(to, self.yaw)) < sh["arc"] and game.rng.random() < sh["arrow"]:
                ex, ey, ez = self.eye_pos()
                fx, fy, fz = self.forward()
                game.effects.burst("puff", (ex + fx * 0.6, ey + fy * 0.6, ez - 0.2), (fx, fy, 0.3))
                self.view.punch(0.7)
                snd.play("arrow_wood", 1.1)
                game.message("The arrow strikes your shield.")
                return "blocked"
        if kind == "melee" and self.wstate == "block" and attacker is not None:
            to = heading_to(attacker.x - self.x, attacker.y - self.y)
            if abs(angle_diff(to, self.yaw)) < (sh["arc"] if sh else 75.0):
                ex, ey, ez = self.eye_pos()
                fx, fy, fz = self.forward()
                spot = (ex + fx * 0.6, ey + fy * 0.6, ez + fz * 0.6 - 0.15)
                if self.block_time <= PARRY_WINDOW and (not sh or self.stamina >= 4.0):
                    game.effects.burst("spark", spot, (fx, fy, 0.3))
                    self.view.punch(0.8)
                    self.shake = max(self.shake, 0.25)
                    self.use_stamina(4.0)
                    game.message("Parried!")
                    snd.play("clang" if armed else "punch", 1.25, pitch=1.12)
                    return "parried"
                cost = 15.0 * (sh["cost"] if sh else 1.0)
                if self.stamina >= (cost if sh else cost * 0.5):
                    # a shield takes the whole blow, as long as the arm has the strength for it
                    damage = 0.0 if sh else damage * WEAPONS[self.weapon]["block"]
                    self.use_stamina(cost)
                    game.effects.burst("spark" if armed else "puff", spot, (fx, fy, 0.3))
                    self.view.punch(1.0)
                    if sh:
                        snd.play("hit_wood", 1.0, pitch=0.9)
                    snd.play("clang" if armed else "punch", 0.9 if not sh else 0.6, pitch=0.94)
                    result = "blocked"
                else:
                    damage *= 0.7
                    self.wstate = "idle"            # the guard is beaten down
                    game.message("Too tired to hold the guard!")
        spec = FOES.get(foe) if (result == "hit" and kind in ("melee", "arrow")) else None
        if spec:
            chance, factor = spec.get("crit", (0.0, 1.0))
            if game.rng.random() < chance:
                damage *= factor
                game.message("A critical hit strikes you!")
        inv = self.inventory
        if kind in ("melee", "arrow"):
            damage *= 1.0 - min(0.9, inv.amount("protect"))     # what he wears takes the edge off it
            if "tough" in self.buffs:
                damage *= self.buffs["tough"][0]                # and so does a ranger's stew
        self.health -= damage
        if spec and self.health > 0.0:
            chance, per_second, seconds = spec.get("bleed", (0.0, 0.0, 0.0))
            if "clot" in self.buffs:
                chance = 0.0
            if game.rng.random() < chance * inv.factor("bleed") * inv.factor("ward"):
                self.wound(per_second, seconds)
            chance, per_second, seconds = spec.get("poison", (0.0, 0.0, 0.0))
            if game.rng.random() < chance * inv.factor("ward"):
                self.poisoned(per_second, seconds)
        if kind == "arrow":
            snd.play("arrow_flesh")
        elif kind == "melee" and result == "hit":
            snd.play("hit_flesh", 0.85)
        snd.play("hurt", clamp(0.45 + damage / 40.0, 0.5, 1.3) * (0.6 if result == "blocked" else 1.0))
        if kind in ("melee", "arrow") and result == "hit" and damage > 2.0:
            # his own blood: a spray before his eyes, and drops on the ground at his feet
            fx_, fy_ = heading_vec(self.yaw)
            game.effects.burst("blood", (self.x + fx_ * 0.35, self.y + fy_ * 0.35, self.z + 1.15), (fx_, fy_, 0.2), 0.8)
            game.blood(self.x, self.y, self.z, 1 + int(min(damage, 40.0) / 15.0), 0.45, 0.06)
        self.shake = max(self.shake, min(1.0, 0.25 + damage / 30.0))
        game.hud.hurt(damage, attacker)
        if self.health <= 0.0:
            self.health = 0.0
            self.die()
            return "dead"
        return result

    def die(self):
        self.alive = False
        self.death_t = 0.0
        self.wstate = "idle"
        self.draw = 0.0
        self._reel_in()
        self.view.set_visible(False)
        self.game.on_player_death()

    # ------------------------------------------------------------------ frame
    def update(self, dt, inp):
        if not self.alive:
            self._dead(dt)
            return
        self._look(dt, inp)
        self._move(dt, inp)
        self._vitals(dt)
        if not self.alive:
            return                              # bled to death, or drowned
        self._weapons(dt, inp)
        self._camera(dt, inp)
        self._body(dt)
        self._sync_body_hat()

    def _sync_body_hat(self):
        """The body seen in shadows and reflections wears the same hat."""
        hat = self.inventory.worn.get("hat")
        if hat == getattr(self, "_body_hat", None):
            return
        self._body_hat = hat
        node = None
        if hat:
            node = make_item(self.game.gfx, hat)
            node.hide(BitMask32(cfg.MASK_MAIN))         # (like the head: not before his own eyes, but in the shadow)
        self.body.hold("hat", node, hpr=(0.0, -6.0, 0.0), pos=HAT_ON_HEAD, joint=HEAD_JOINT)

    def _look(self, dt, inp):
        sens = 0.085 * self.game.settings["mouse_sensitivity"]
        if self.draw > 0.3:
            sens *= 0.8
        if self.mono_up > 0.0:              # through the glass the view turns as much more slowly as it is nearer
            sens /= 1.0 + (MONOCULAR["zoom"] - 1.0) * self.mono_up
        self.look_dx = inp.look_dx
        self.look_dy = inp.look_dy
        self.yaw = (self.yaw - inp.look_dx * sens) % 360.0
        dy = inp.look_dy * sens
        if self.game.settings["invert_y"]:
            dy = -dy
        self.pitch = clamp(self.pitch - dy, -86.0, 86.0)

    def _move(self, dt, inp):
        game = self.game
        phys = game.world.physics
        ter = phys.terrain
        wl = ter.water_level(self.x, self.y)        # the lake's, or the river's where it runs
        ground_h = ter.height(self.x, self.y)
        depth = wl - ground_h
        self.swimming = depth > SWIM_DEPTH and self.z < wl - SWIM_DEPTH + 0.25

        # ---- diving: forward goes where the eyes look, Ctrl takes him down, Space up
        dive = 0.0
        if self.swimming:
            sp = math.sin(math.radians(self.pitch))
            deep = self.z < wl - SWIM_DEPTH - 0.15              # below the surface already
            if inp.move_y > 0.1 and (sp < -0.25 or deep):
                dive += sp * cfg.SPEED_SWIM * 1.15 * inp.move_y
            if inp.duck:
                dive -= 1.7
            if inp.rise:
                dive += 1.9
            if deep and dive == 0.0:
                dive = 0.3                                      # left alone, the body drifts up
        self.dive_v = damp(self.dive_v, dive, 6.0, dt)

        # ---- ducking (stay down while something is overhead)
        want_duck = inp.duck and not self.swimming
        if not want_duck and self.ducked:
            c = phys.ceiling(self.x, self.y, self.z, cfg.BODY_HEIGHT_STAND)
            if c is not None and c < self.z + cfg.BODY_HEIGHT_STAND:
                want_duck = True
        self.ducked = want_duck
        self.crouch = approach(self.crouch, 1.0 if want_duck else 0.0, dt * 5.5)

        # ---- wish direction
        fx, fy = heading_vec(self.yaw)
        rx, ry = fy, -fx
        mx, my = inp.move_x, inp.move_y
        wx = rx * mx + fx * my
        wy = ry * mx + fy * my
        ln = math.hypot(wx, wy)
        if ln > 1.0:
            wx /= ln
            wy /= ln
        moving = ln > 0.05
        busy = self.wstate in ("block",) or self.draw > 0.05
        if self.exhausted and self.stamina >= STAMINA["recover"]:
            self.exhausted = False
        self.sprinting = (inp.sprint and my > 0.2 and not self.ducked and not self.swimming and not busy
                          and not self.exhausted and self.stamina > 0.5)
        if self.swimming:
            top = cfg.SPEED_SWIM
        elif self.ducked:
            top = cfg.SPEED_DUCK
        elif self.sprinting:
            top = cfg.SPEED_SPRINT
        else:
            top = cfg.SPEED_WALK
        if my < -0.1 and not self.swimming:
            top *= 0.78
        worn_shield = self.inventory.worn.get("shield")
        if worn_shield in SHIELDS and not self.swimming:
            top *= SHIELDS[worn_shield]["speed"]                         # (a shield is heavy on the arm)
        if self.draw > 0.05:
            top *= 0.55
        elif self.wstate == "block":
            top *= 0.6
        elif self.wstate == "load":
            top *= MUSKET["reload_walk"]                                 # (loading a musket on the move)
        elif self.weapon == "musket" and self.musket_aim > 0.05:
            top *= 0.6
        elif self.weapon == "launcher" and self.launch_aim > 0.05:
            top *= 0.7
        if not self.swimming and 0.25 < depth:
            top *= 1.0 - 0.45 * clamp(depth / SWIM_DEPTH, 0.0, 1.0)      # wading
        if "dazed" in self.buffs:
            top *= self.buffs["dazed"][0]                                # (run down by a boar: a moment slow)
        self.mud = 0.0
        if not self.swimming and self.z < ground_h + 0.15:
            self.mud = self.game.weather.mud(self.x, self.y)             # (deeper after rain: weather.py)
            top *= 1.0 - MUD_SLOW * self.mud                             # the swamp's soft mud holds the feet

        # ---- too steep to stand on: slide down
        steep = False
        if self.on_ground and not self.swimming and abs(self.z - ground_h) < 0.05:
            gx, gy = ter.gradient(self.x, self.y)
            g2 = gx * gx + gy * gy
            if g2 > MAX_SLOPE * MAX_SLOPE * 1.15:
                steep = True
                g = math.sqrt(g2)
                self.vx -= gx / g * 14.0 * dt
                self.vy -= gy / g * 14.0 * dt

        # ---- accelerate
        accel = 40.0 if self.on_ground else 9.0
        if self.swimming:
            accel = 9.0
        elif self.on_ground and ter.ice_at(self.x, self.y) > 0.5 and not self.inventory.amount("grip"):
            accel = 7.0                         # the glacier's ice: the feet find little hold (but nailed boots do)
        tx = wx * top
        ty = wy * top
        if steep:
            accel = 4.0
        dvx = tx - self.vx
        dvy = ty - self.vy
        dv = math.hypot(dvx, dvy)
        if dv > 0.0:
            k = min(1.0, accel * dt / dv)
            if not moving and not self.on_ground and not self.swimming:
                k *= 0.15                       # little air drag without input
            self.vx += dvx * k
            self.vy += dvy * k

        # ---- jump
        if inp.jump and self.on_ground and not self.swimming and not steep:
            if self.stamina >= 6.0:
                c = phys.ceiling(self.x, self.y, self.z, self.body_height() + 0.3)
                if c is None:
                    self.vz = cfg.JUMP_SPEED
                    self.on_ground = False
                    self.use_stamina(9.0)
                    self.fall_start = self.z
                    game.sound.play("jump")
            else:
                game.hud.flash_stamina()

        # ---- horizontal move with collisions
        h = self.body_height()
        nx = self.x + self.vx * dt
        ny = self.y + self.vy * dt
        nx, ny = phys.move(self.x, self.y, nx, ny, self.z, cfg.PLAYER_RADIUS, h)
        if self.on_ground and not self.swimming:
            nx, ny = phys.limit_slope(self.x, self.y, nx, ny, self.z)
        if dt > 0.0:
            # what is left of the velocity after sliding along obstacles
            ax = (nx - self.x) / dt
            ay = (ny - self.y) / dt
            if ax * ax + ay * ay < self.vx * self.vx + self.vy * self.vy:
                self.vx, self.vy = ax, ay
        self.x, self.y = nx, ny
        self.speed = math.hypot(self.vx, self.vy)

        # ---- vertical
        support = phys.ground(self.x, self.y, self.z)
        if self.swimming:
            float_z = max(support, wl - SWIM_DEPTH - 0.04)
            if abs(self.dive_v) > 0.02 or self.z < float_z - 0.03:
                # under water he is free between the bed of the lake and the surface
                self.z = clamp(self.z + self.dive_v * dt, min(support, float_z), float_z)
            else:
                self.z = damp(self.z, float_z, 7.0, dt)
            self.vz = 0.0
            self.on_ground = False
            self.air_time = 0.0
            self.fall_start = self.z
            self.stroke_t -= dt * (0.4 + self.speed / cfg.SPEED_SWIM)
            if self.stroke_t <= 0.0:                    # the arms pull through the water
                self.stroke_t = 0.95
                game.sound.step("water", 0.45 + 0.4 * min(1.0, self.speed / cfg.SPEED_SWIM), pitch=0.8)
        elif self.on_ground:
            if support >= self.z - 0.45:
                self.z = support
                self.fall_start = self.z
            else:
                self.on_ground = False
                self.vz = 0.0
                self.fall_start = self.z
        else:
            self.air_time += dt
            self.vz -= cfg.GRAVITY * dt
            self.z += self.vz * dt
            if self.vz > 0.0:
                c = phys.ceiling(self.x, self.y, self.z, h)
                if c is not None and self.z + h > c:
                    self.z = c - h
                    self.vz = 0.0
            if self.z > self.fall_start:
                self.fall_start = self.z
            if self.vz <= 0.0 and self.z <= support:
                impact = -self.vz
                self.z = support
                self.vz = 0.0
                self.on_ground = True
                self.air_time = 0.0
                in_water = support < wl - 0.6
                self.dip = min(0.22, impact * 0.016)
                if in_water:
                    game.sound.play("splash", clamp(impact / 8.0, 0.3, 1.0))
                elif impact > 2.5:
                    game.sound.play("land", clamp(impact / 9.0, 0.3, 1.4))
                if impact > 12.0 and not in_water:
                    dmg = (impact - 12.0) * 6.5 * self.inventory.factor("fall")
                    self.shake = 1.0
                    self.take_hit(dmg, None, kind="fall")
                    if self.alive:
                        game.message("That was a hard landing.")
                if in_water and impact > 4.0:
                    game.effects.burst("splash", (self.x, self.y, wl), scale=1.6)
        if self.z < wl - 0.2 and self.speed > 1.5 and not self.swimming and depth < SWIM_DEPTH:
            if self.rng.random() < dt * 5.0:
                game.effects.burst("splash", (self.x, self.y, wl), scale=0.7)

    def _vitals(self, dt):
        if self.sprinting and self.speed > 4.5:
            self.use_stamina(11.0 * dt * self.inventory.factor("sprint"))
        self._clothes(dt)
        top = self.stamina_top()
        self.stamina_delay = max(0.0, self.stamina_delay - dt)
        self.smoke_t = max(0.0, self.smoke_t - dt)
        self._pipe_smoke(dt)
        if self.exhausted and self.stamina >= STAMINA["recover"]:
            self.exhausted = False
        if self.stamina > top:                          # (chilled: it ebbs away to what is left him)
            self.stamina = max(top, self.stamina - 4.0 * dt)
        elif self.stamina_delay <= 0.0 and self.stamina < top:
            # only standing (fast) or at a walk (slowly), and with the hands at rest
            busy = self.wstate not in ("idle",) or self.draw > 0.05
            if self.swimming:
                rate = 0.0 if self.under else STAMINA["swim"]
            elif busy or not self.on_ground:
                rate = 0.0
            elif self.speed < 0.5:
                rate = STAMINA["stand"]
            elif not self.sprinting and self.speed <= cfg.SPEED_WALK + 0.4:
                rate = STAMINA["walk"]
            else:
                rate = 0.0
            if "stamina" in self.buffs:
                rate *= self.buffs["stamina"][0]
            if "weary" in self.buffs:                   # (after a fast travel)
                rate *= self.buffs["weary"][0]
            if self.poison:
                rate *= POISON["stamina"]
            if self.water <= 0.0:
                rate *= WATER["parched_stamina"]
            elif self.water < WATER["thirsty_below"]:
                rate *= WATER["thirsty_stamina"]
            rate *= 1.0 - WET["stamina"] * self.clothes
            self.stamina = min(top, self.stamina + rate * dt)
        # ---- open wounds, poison, and how long the strength of a meal lasts
        game = self.game
        if self.bleeding:
            loss = 0.0
            for wnd in list(self.bleeding):
                loss += wnd[0] * min(dt, wnd[1])
                wnd[1] -= dt
                if wnd[1] <= 0.0:
                    self.bleeding.remove(wnd)
            self.health -= loss
            if self.rng.random() < dt * 1.5:
                game.hud.hurt(1.5)
                game.blood(self.x, self.y, self.z, 1, 0.3, 0.04)       # he leaves a trail
            if not self.bleeding:
                game.message("The bleeding has stopped.")
        if self.poison:
            p = self.poison
            floor = POISON["floor"]
            if self.health > floor:
                self.health = max(floor, self.health - p[0] * min(dt, p[1]))
            p[1] -= dt
            if p[1] <= 0.0:
                self.poison = None
                game.message("The poison has worn off.")
        for what in list(self.buffs):
            self.buffs[what][1] -= dt
            if self.buffs[what][1] <= 0.0:
                del self.buffs[what]
        # ---- breath
        if self.under:
            self.breath = max(0.0, self.breath - dt / BREATH["seconds"])
            if self.breath <= 0.0:
                if not self.drowning:
                    self.drowning = True
                    game.message("You are out of breath! Up to the surface!")
                self.health -= BREATH["drown"] * dt
                if self.rng.random() < dt * 3.0:
                    game.hud.hurt(3.0)
        else:
            self.breath = min(1.0, self.breath + dt / BREATH["recover"])
            self.drowning = False
        if self.health <= 0.0:
            self.health = 0.0
            self.die()
            return
        # wading and swimming wet the flint
        if self.swimming or self.z < cfg.WATER_LEVEL - 0.3:
            self.wet = STRIKER["wet_seconds"]
        else:
            self.wet = max(0.0, self.wet - dt)
        # thirst
        w = WATER
        rate = 100.0 / (w["minutes"] * 60.0)
        if self.sprinting and self.speed > 4.5:
            rate *= w["sprint_factor"]
        self.water = max(0.0, self.water - rate * dt)
        told = 2 if self.water <= 0.0 else (1 if self.water < w["thirsty_below"] else 0)
        if told > self.thirst_told:
            self.game.message("You are parched. Drink, or your strength will leave you." if told == 2
                              else "You are thirsty.")
        self.thirst_told = told
        if self.water <= 0.0 and self.health > w["parched_floor"]:
            self.health = max(w["parched_floor"], self.health - w["parched_harm"] * dt)
        # the flare burns down
        has = self.inventory.has("flare")
        if has and not self._had_flare:
            self.flare_left = FLARE["burn_seconds"]         # a new flare
        self._had_flare = has
        if self.flare_lit:
            if self.weapon != "flare" or self.swimming or not has:
                self.flare_lit = False
            else:
                self.flare_left -= dt
                if self.flare_left <= 0.0:
                    self.flare_left = 0.0
                    self.flare_lit = False
                    self.inventory.remove("flare", 1)
                    self.inventory.add("burnt_stick", 1)
                    self._had_flare = False
                    self.game.message("The flare has burnt out. A burnt stick is left.")
                    self.game.hud.weapon_changed()
        # health never comes back by itself: only what was eaten gives it, and bit by bit
        if self.healing:
            e = max(self.healing, key=lambda q: q[1])           # the strongest remedy works first
            amount = min(e[0], e[1] * dt)
            e[0] -= amount
            self.health = min(cfg.MAX_HEALTH, self.health + amount)
            if e[0] <= 1e-6:
                self.healing.remove(e)

    # ------------------------------------------------------------------ wet clothes
    def _clothes(self, dt):
        """His clothes get wet in the rain, in the water and in the swamp's mud, and dry out of it: slowly by
        night, faster in the sun, indoors and by a fire. Very wet at night, away from a fire and a roof, he is
        chilled (stamina_top). See WET."""
        game = self.game
        w = WET
        weather = game.weather
        sky = game.world.sky
        deep = game.world.terrain.water_level(self.x, self.y) - self.z
        soak, most = 0.0, 0.0
        if self.swimming:
            soak, most = w["swim"], 1.0
        elif deep > w["knee"]:
            soak, most = w["wade"], w["wade_most"]
        rain = 0.0 if (weather.covered or weather.roofed) else weather.rain
        if rain > 0.02:
            soak, most = soak + w["rain"] * rain, 1.0
        if not soak and self.mud > 0.05 and self.on_ground and self.speed > 0.5:
            soak, most = w["mud"] * self.mud, w["mud_most"]
        warm = None                                         # (by a fire: asked only when it matters)
        if soak > 0.0:
            if self.clothes < most:
                self.clothes = min(most, self.clothes + soak * dt)
        elif self.clothes > 0.0:
            warm = game.near_fire(self.x, self.y, self.z)
            if warm:
                rate = w["dry_fire"]
            elif weather.roofed:
                rate = w["dry_roof"]
            else:
                sun = 0.0 if weather.covered else clamp(sky.daylight, 0.0, 1.0) * (1.0 - weather.rain)
                rate = w["dry_night"] + (w["dry_day"] - w["dry_night"]) * sun
            self.clothes = max(0.0, self.clothes - rate * dt)
        # at night, very wet and out of doors without a fire: chilled
        night = clamp((0.5 - sky.daylight) / 0.3, 0.0, 1.0)
        chill = 0.0
        if night > 0.0 and self.clothes > w["chill_from"] and not weather.roofed:
            if warm is None:
                warm = game.near_fire(self.x, self.y, self.z)
            if not warm:
                chill = night * (self.clothes - w["chill_from"]) / (1.0 - w["chill_from"])
                chill *= 1.0 - min(1.0, self.inventory.amount("warm") / w["warm_full"])
        if chill > 0.05 and not self.chill_told:
            self.chill_told = True
            game.message("You are chilled to the bone in your wet clothes. A fire would warm you.")
        elif chill <= 0.0:
            self.chill_told = False
        self.chill = chill
        self._clothes_told()

    def _clothes_told(self, say=True):
        """Tell him when his clothes are soaked through, and when they are dry again (not more than once)."""
        w = WET
        c = self.clothes
        told = self.clothes_told
        if c >= w["soaked"]:
            if told < 2 and say:
                self.game.message("Your clothes are soaked.")
            told = 2
        elif c <= 0.0:
            if told > 0 and say:
                self.game.message("Your clothes are dry again.")
            told = 0
        elif c >= w["wet"]:
            if told < 2 or c < w["soaked"] - 0.1:        # (soaked stays told until they are a good deal drier)
                told = 1
        elif told == 2:
            told = 1
        self.clothes_told = told

    def stamina_top(self):
        """How far his stamina fills: chilled in wet clothes at night, not all the way."""
        return cfg.MAX_STAMINA * (1.0 - WET["chill_cap"] * self.chill)

    def dry_hours(self, hours, warm, roofed=False):
        """Hours have passed while he slept or travelled: his clothes dry (by a fire at once), without a word,
        but out of doors they get wet again in the showers that fell meanwhile. The hours are reckoned in
        steps, as the ground is (Weather._soak), so that he wakes wet from a shower that is still falling and
        dry again from one that passed early on."""
        w = WET
        c = self.clothes
        end = self.game.world.sky.total_hours()
        steps = max(1, int(math.ceil(hours / 0.1)))
        step = hours / steps
        for i in range(steps):
            rain = 0.0 if roofed else self.game.weather.rain_at(end - hours + (i + 0.5) * step)
            if rain > 0.02:
                c = min(1.0, c + w["sleep_rain"] * rain * step)
            elif warm:
                c = 0.0
            else:
                c = max(0.0, c - w["sleep_dry"] * step)
        self.clothes = c
        self.chill = 0.0
        self._clothes_told(False)

    # ------------------------------------------------------------------ weapons: using
    def _weapons(self, dt, inp):
        w = self.weapon
        st = self.wstate
        self.loose_t = max(0.0, self.loose_t - dt)
        self.nock_t = max(0.0, self.nock_t - dt)
        ready = self.view.shown == w and self.view.raise_t >= 0.95 and not self.swimming
        if self.swimming and st != "idle":
            self.wstate = st = "idle"
            self.draw = 0.0
        if w != "launcher" and self.launch_fuse >= 0.0:
            self._launch_out("You put the rocket tube away and pinch out the fuse.")
        # (whatever is not in the hand is not aimed: a monocular or musket put away no longer slows the view)
        if w != "monocular":
            self.mono_want = False
            self.mono_up = 0.0
        if w != "musket":
            self.musket_aim = 0.0
        if w == "launcher":
            self._launcher(dt, inp, ready)
            return
        self.launch_aim = 0.0
        if w == "bow":
            self._bow(dt, inp, ready)
            return
        if w == "crossbow":
            self._crossbow(dt, inp, ready)
            return
        if w == "musket":
            self._musket(dt, inp, ready)
            return
        if w == "monocular":
            self._monocular(dt, inp, ready)
            return
        if w == "rod":
            self._rod(dt, inp, ready)
            return
        if w == "stick" and self._stick(dt, inp, ready):
            return
        if w == "spear" and self._spear(dt, inp, ready):
            return
        if w == "stone" and self._stone(dt, inp, ready):
            return
        if w == "sling" and self._sling(dt, inp, ready):
            return
        if w in ("bomb", "firebomb"):
            self._bomb(dt, inp, ready)
            return
        spec = WEAPONS[w]
        if st == "charge":
            # the axe is held drawn back for as long as the button is down; that costs nothing
            self.charge = min(1.0, self.charge + dt / spec["heavy"]["charge"])
            if inp.mmb_held or w != "axe":
                self.wstate = "idle"
            elif not inp.rmb_held:
                if self.charge >= 0.2:
                    h = dict(spec["heavy"])
                    h["dmg"] = lerp(h["dmg"], h["dmg_full"], self.charge)
                    self._start_attack("heavy", spec, h)
                else:
                    self.wstate = "idle"
            return
        if st in ("slash", "stab", "heavy"):
            a = self.cur
            self.wt += dt
            frac = self.wt / a["dur"]
            heavy = w in ("axe", "pick")
            if not self.swish and w not in ("striker", "pipe") and self.wt >= a["dur"] * a["hit"] - (0.20 if heavy else 0.12):
                self.swish = True                   # timed so that it is loudest as the blow lands
                self.game.sound.play("swing_heavy" if heavy else "swing_light", 0.65 if w == "fist" else 1.0,
                                     pitch=1.0 if st == "slash" else 1.15)
            if not self.hit_done and frac >= a["hit"]:
                self.hit_done = True
                self._melee_hit(st, a, spec["reach"])
            if inp.lmb:
                self.queued = "stab" if w == "spear" else "slash"
            elif inp.rmb and "stab" in spec and w != "spear":
                self.queued = "stab"
            if frac >= 1.0:
                self.wstate = "idle"
                self.last_blow = self.game.clock
                nxt = self.queued
                self.queued = None
                if nxt and ready and not inp.mmb_held:
                    self._start_attack(nxt, spec)
            return
        if st == "block":
            self.block_time += dt
            if not inp.mmb_held:
                self.wstate = "idle"
            return
        if not ready:
            return
        if inp.mmb_held and w not in ("striker", "pipe"):
            self.wstate = "block"
            self.block_time = 0.0
        elif inp.lmb:
            self.strike_flare = False
            self._start_attack("stab" if w == "spear" else "slash", spec)
        elif w == "striker" and inp.rmb:
            self.strike_flare = True            # the other button: the sparks are for the flare he carries
            self._start_attack("slash", spec)
        elif "stab" in spec and w != "spear":
            if inp.rmb:
                self._start_attack("stab", spec)
        elif inp.rmb_held and "heavy" in spec and self.stamina >= 1.0 and not self.exhausted:
            self.wstate = "charge"
            self.charge = 0.0

    def _stick(self, dt, inp, ready):
        """The rabbit stick's right button: held, the arm stays drawn back and the aim grows steadier; let
        go, the stick is thrown. (The left button is a blow with it, like any club.) Returns True if this
        took care of the frame."""
        st = self.wstate
        game = self.game
        if not inp.rmb_held:
            self.draw_off = False
        if st == "aim":
            if inp.lmb or inp.mmb_held or self.swimming:
                self.wstate = "idle"            # called off
                self.draw_off = True
                return True
            if inp.rmb_held:
                self.aim = min(1.0, self.aim + dt / STICK["aim_time"])
                return True
            self.wstate = "throw"
            self.wt = 0.0
            self.thrown = False
            game.sound.play("swing_light", 0.9, pitch=0.85)
            return True
        if st == "throw":
            self.wt += dt
            if not self.thrown and self.wt >= STICK["throw_time"] * STICK["release"]:
                self.thrown = True
                self._throw_stick(self.aim)
            if self.wt >= STICK["throw_time"]:
                self.wstate = "idle"
                self.view.stick_out = False
                self.body_items["stick"].show()
                if self.has_weapon("stick"):
                    self.view.raise_t = min(self.view.raise_t, 0.3)     # the next one comes to hand
                else:
                    self.check_weapon()
                game.hud.weapon_changed()
            return True
        if st == "idle" and ready and inp.rmb_held and not self.draw_off and not inp.mmb_held:
            if self.spent():
                return True
            self.wstate = "aim"
            self.aim = 0.0
            return True
        return False

    def _spear(self, dt, inp, ready):
        """The throwing spear's right button: held, the arm is drawn back over the shoulder and the aim grows
        steadier; let go, the spear is thrown. A left click while aiming (or the parry) lowers it again.
        (The left button alone is a thrust.) Returns True if this took care of the frame."""
        st = self.wstate
        game = self.game
        if not inp.rmb_held:
            self.draw_off = False
        if st == "aim":
            if inp.lmb or inp.mmb_held or self.swimming:
                self.wstate = "idle"            # called off: the spear comes down again
                self.draw_off = True
                return True
            if inp.rmb_held:
                self.aim = min(1.0, self.aim + dt / SPEAR["aim_time"])
                return True
            self.wstate = "throw"
            self.wt = 0.0
            self.thrown = False
            game.sound.play("swing_heavy", 0.9, pitch=0.9)
            return True
        if st == "throw":
            self.wt += dt
            if not self.thrown and self.wt >= SPEAR["throw_time"] * SPEAR["release"]:
                self.thrown = True
                self._throw_spear(self.aim)
            if self.wt >= SPEAR["throw_time"]:
                self.wstate = "idle"
                self.view.spear_out = False
                self.body_items["spear"].show()
                if self.has_weapon("spear"):
                    self.view.raise_t = min(self.view.raise_t, 0.3)     # the next one comes to hand
                else:
                    self.check_weapon()
                game.hud.weapon_changed()
            return True
        if st == "idle" and ready and inp.rmb_held and not self.draw_off and not inp.mmb_held:
            if self.spent():
                return True
            self.wstate = "aim"
            self.aim = 0.0
            return True
        return False

    def _bomb(self, dt, inp, ready):
        """The bomb's right button: held, the fuse is lit and the arm drawn back (the aim grows steadier);
        let go, it is thrown, and bursts BOMB["fuse"] seconds later. A left click while aiming pinches the
        fuse out again. (There is no blow with it.)"""
        st = self.wstate
        game = self.game
        view = self.view
        w = self.weapon                         # (the powder bomb, or the incendiary bomb)
        if not inp.rmb_held:
            self.draw_off = False
        if st == "aim":
            if inp.lmb or inp.mmb_held or self.swimming:
                self.wstate = "idle"            # the fuse pinched out between finger and thumb
                self.draw_off = True
                view.bomb_lit = False
                return
            if inp.rmb_held:
                self.aim = min(1.0, self.aim + dt / BOMB["aim_time"])
                self.fuse_hiss -= dt
                if self.fuse_hiss <= 0.0:
                    self.fuse_hiss = 1.1
                    game.sound.play("sizzle", 0.55, self.eye_pos(), 1.5)
                return
            self.wstate = "throw"
            self.wt = 0.0
            self.thrown = False
            game.sound.play("swing_light", 0.9, pitch=0.8)
            return
        if st == "throw":
            self.wt += dt
            if not self.thrown and self.wt >= BOMB["throw_time"] * BOMB["release"]:
                self.thrown = True
                self._throw_bomb(self.aim)
            if self.wt >= BOMB["throw_time"]:
                self.wstate = "idle"
                view.bomb_out = False
                self.body_items[w].show()
                if self.has_weapon(w):
                    view.raise_t = min(view.raise_t, 0.3)       # the next one comes to hand
                else:
                    self.check_weapon()
                game.hud.weapon_changed()
            return
        if st == "idle" and ready and inp.rmb_held and not self.draw_off and not inp.mmb_held:
            if self.spent():
                return
            self.wstate = "aim"
            self.aim = 0.0
            self.fuse_hiss = 0.0
            view.bomb_lit = True
            game.sound.play("sizzle", 0.7, self.eye_pos(), 1.8)

    def _throw_bomb(self, aim):
        """The bomb leaves the hand, its fuse burning, on to the point under the crosshair (as the rabbit
        stick is thrown)."""
        game = self.game
        w = self.weapon if self.weapon in ("bomb", "firebomb") else "bomb"
        if not self.inventory.has(w):
            return
        self.inventory.remove(w, 1)
        self.use_stamina(BOMB["stam"])
        spread = math.radians(self.throw_spread(aim, w))
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        far = BOMB["aim_at"]
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        ox, oy, oz = ex + fx * 0.45 + rx * 0.18, ey + fy * 0.45 + ry * 0.18, ez - 0.05
        dx, dy, dz = tx - ox, ty - oy, tz - oz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / ln, dy / ln, dz / ln
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += rx * math.cos(a) * r
        dy += ry * math.cos(a) * r
        dz += math.sin(a) * r
        speed = BOMB["speed"][0] + (BOMB["speed"][1] - BOMB["speed"][0]) * aim
        dz += 0.5 * 9.81 * BOMB["fall"] * far / (speed * speed)      # (what it falls on its way there, made up for)
        game.projectiles.throw_bomb((ox, oy, oz), (dx, dy, dz), speed, self, w)
        self.view.bomb_out = True
        self.view.bomb_lit = False
        self.body_items[w].hide()
        self.view.punch(0.3)
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    def _throw_spear(self, aim):
        """The spear leaves the hand, on to the point under the crosshair."""
        game = self.game
        item = self.spear_item()
        if item is None:
            return
        self.inventory.remove(item, 1)
        self.use_stamina(SPEAR["stam"])
        spread = math.radians(self.throw_spread(aim, "spear"))
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        far = SPEAR["aim_at"]
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        ox, oy, oz = ex + fx * 0.5 + rx * 0.20, ey + fy * 0.5 + ry * 0.20, ez + 0.05
        speed = SPEAR["speed"][0] + (SPEAR["speed"][1] - SPEAR["speed"][0]) * aim
        dx, dy, dz = lob(tx - ox, ty - oy, tz - oz, speed)
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += rx * math.cos(a) * r
        dy += ry * math.cos(a) * r
        dz += math.sin(a) * r
        damage = SPEAR["damage"][0] + (SPEAR["damage"][1] - SPEAR["damage"][0]) * aim
        damage *= SPEAR["edge"][SPEARS.index(item)] * self.attack_factor()
        a = game.projectiles.shoot((ox, oy, oz), (dx, dy, dz), speed, damage, self, kind="javelin")
        a.item = item                           # (it lands as what it was: keen, worn or blunt)
        self.view.spear_out = True
        self.body_items["spear"].hide()
        self.view.punch(0.4)
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    def _stone(self, dt, inp, ready):
        """The stone's right button: held, the arm is drawn back and the aim grows steadier; let go, the
        stone is thrown. (The left button smashes with it, see WEAPONS["stone"].) Returns True if this took
        care of the frame."""
        st = self.wstate
        game = self.game
        if not inp.rmb_held:
            self.draw_off = False
        if st == "aim":
            if inp.lmb or inp.mmb_held or self.swimming:
                self.wstate = "idle"            # called off
                self.draw_off = True
                return True
            if inp.rmb_held:
                self.aim = min(1.0, self.aim + dt / STONE["aim_time"])
                return True
            self.wstate = "throw"
            self.wt = 0.0
            self.thrown = False
            game.sound.play("swing_light", 0.9, pitch=0.9)
            return True
        if st == "throw":
            self.wt += dt
            if not self.thrown and self.wt >= STONE["throw_time"] * STONE["release"]:
                self.thrown = True
                self._throw_stone(self.aim)
            if self.wt >= STONE["throw_time"]:
                self.wstate = "idle"
                self.view.stone_out = False
                self.body_items["stone"].show()
                if self.has_weapon("stone"):
                    self.view.raise_t = min(self.view.raise_t, 0.3)     # the next one comes to hand
                else:
                    self.check_weapon()
                game.hud.weapon_changed()
            return True
        if st == "idle" and ready and inp.rmb_held and not self.draw_off and not inp.mmb_held:
            if self.spent():
                return True
            self.wstate = "aim"
            self.aim = 0.0
            return True
        return False

    def _throw_stone(self, aim):
        """The stone leaves the hand, on to the point under the crosshair."""
        game = self.game
        if not self.inventory.has("stone"):
            return
        self.inventory.remove("stone", 1)
        self.use_stamina(STONE["stam"])
        spread = math.radians(self.throw_spread(aim, "stone"))
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        far = STONE["aim_at"]
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        ox, oy, oz = ex + fx * 0.45 + rx * 0.18, ey + fy * 0.45 + ry * 0.18, ez - 0.05
        dx, dy, dz = tx - ox, ty - oy, tz - oz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / ln, dy / ln, dz / ln
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += rx * math.cos(a) * r
        dy += ry * math.cos(a) * r
        dz += math.sin(a) * r
        speed = STONE["speed"][0] + (STONE["speed"][1] - STONE["speed"][0]) * aim
        dz += 0.5 * 9.81 * STONE["fall"] * far / (speed * speed)      # (what it falls on its way there, made up for)
        game.projectiles.throw_stone((ox, oy, oz), (dx, dy, dz), speed, self)
        self.view.stone_out = True
        self.body_items["stone"].hide()
        self.view.punch(0.3)
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    def _sling(self, dt, inp, ready):
        """The sling's right button: held, the sling is whirled round over the head (a whir each time it
        comes round) and the aim grows steadier; let go, it is loosed and the stone in its pouch flies. It
        needs a stone from the pack. (The left button lashes out with the cords, see WEAPONS["sling"].)
        Returns True if this took care of the frame."""
        st = self.wstate
        game = self.game
        if not inp.rmb_held:
            self.draw_off = False
        if st == "aim":
            if inp.lmb or inp.mmb_held or self.swimming:
                self.wstate = "idle"            # called off
                self.draw_off = True
                return True
            turns = self.whirl_turn + dt * SLING["whirl"] * (0.65 + 0.35 * self.aim)     # (it gathers speed)
            if int(turns) > int(self.whirl_turn):
                game.sound.play("whirl", 0.6 + 0.5 * self.aim, pitch=0.9 + 0.25 * self.aim)
            self.whirl_turn = turns
            if inp.rmb_held:
                self.aim = min(1.0, self.aim + dt / SLING["aim_time"])
                return True
            self.wstate = "throw"
            self.wt = 0.0
            self.thrown = False
            return True
        if st == "throw":
            self.wt += dt
            self.whirl_turn += dt * SLING["whirl"]
            if not self.thrown and self.wt >= SLING["throw_time"] * SLING["release"]:
                self.thrown = True
                self._sling_loose(self.aim)
            if self.wt >= SLING["throw_time"]:
                self.wstate = "idle"
                game.hud.weapon_changed()
            return True
        if st == "idle" and ready and inp.rmb_held and not self.draw_off and not inp.mmb_held:
            if not self.inventory.has("stone"):
                self.draw_off = True            # (said once for each press of the button)
                game.message("You have no stone for the sling. Stones lie by the lake and beside the paths.")
                return True
            if self.spent():
                return True
            self.wstate = "aim"
            self.aim = 0.0
            self.whirl_turn = 0.0
            game.sound.play("whirl", 0.5, pitch=0.85)
            return True
        return False

    def _sling_loose(self, aim):
        """The sling is loosed: the stone in its pouch flies, fast and flat, on to the point under the
        crosshair (SLING)."""
        game = self.game
        if not self.inventory.has("stone"):
            return
        self.inventory.remove("stone", 1)
        self.use_stamina(SLING["stam"])
        spread = math.radians(self.throw_spread(aim, "sling"))
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        far = SLING["aim_at"]
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        ox, oy, oz = ex + fx * 0.5 + rx * 0.22, ey + fy * 0.5 + ry * 0.22, ez + 0.08    # (from over the head)
        dx, dy, dz = tx - ox, ty - oy, tz - oz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / ln, dy / ln, dz / ln
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += rx * math.cos(a) * r
        dy += ry * math.cos(a) * r
        dz += math.sin(a) * r
        speed = SLING["speed"][0] + (SLING["speed"][1] - SLING["speed"][0]) * aim
        dz += 0.5 * 9.81 * STONE["fall"] * far / (speed * speed)      # (what it falls on its way there, made up for)
        game.projectiles.throw_stone((ox, oy, oz), (dx, dy, dz), speed, self, sling=True)
        game.sound.play("swing_light", 1.0, pitch=0.75)
        self.view.punch(0.25)
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    def _stone_cracks(self, chance, pos):
        """After a blow with the stone in the hand: it may break, and that stone is gone."""
        game = self.game
        if self.weapon != "stone" or game.rng.random() >= chance:
            return
        self.inventory.remove("stone", 1)
        game.effects.burst("dust", pos, (0.0, 0.0, 0.6), 0.8)
        game.effects.burst("spark", pos, (0.0, 0.0, 0.6), 0.4)
        game.sound.play("hit_stone", 0.9, pos, 0.75)
        game.message("The stone cracks and falls apart in your hand.")
        if not self.has_weapon("stone"):
            self.check_weapon()
        game.hud.weapon_changed()

    def _throw_stick(self, aim):
        """The stick leaves the hand: one throw less in it (the last one breaks it where it lands)."""
        game = self.game
        item = self.stick_item()
        if item is None:
            return
        self.inventory.remove(item, 1)
        bound, left = stick_left(item)
        self.use_stamina(STICK["stam"])
        spread = math.radians(self.throw_spread(aim, "stick"))
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        # from the right hand, on to the point under the crosshair (its arc passes through it, see aim_at)
        far = STICK["aim_at"]
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        ox, oy, oz = ex + fx * 0.45 + rx * 0.18, ey + fy * 0.45 + ry * 0.18, ez - 0.05
        dx, dy, dz = tx - ox, ty - oy, tz - oz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        dx, dy, dz = dx / ln, dy / ln, dz / ln
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += rx * math.cos(a) * r
        dy += ry * math.cos(a) * r
        dz += math.sin(a) * r
        speed = STICK["speed"][0] + (STICK["speed"][1] - STICK["speed"][0]) * aim
        dz += 0.5 * 9.81 * STICK["fall"] * far / (speed * speed)      # (what it falls on its way there, made up for)
        game.projectiles.throw_stick((ox, oy, oz), (dx, dy, dz), speed, self, stick_id(bound, left - 1) if left > 1 else None,
                                     bound)
        self.view.stick_out = True
        self.body_items["stick"].hide()
        self.view.punch(0.35)
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    def spent(self):
        """Too tired to strike or to draw the bow? (Says so, not more often than every few seconds.)"""
        if not self.exhausted and self.stamina >= 1.0:
            return False
        game = self.game
        game.hud.flash_stamina()
        if game.clock - self.tired_told > 4.0:
            self.tired_told = game.clock
            game.message("You are too tired to strike. Stand still and get your breath back.")
        return True

    def _start_attack(self, kind, spec, a=None):
        a = a or spec[kind]
        if a["stam"] > 0.0 and self.spent():
            self.wstate = "idle"
            return
        # a slash that follows quickly on another comes back the other way
        quick = self.game.clock - self.last_blow < 0.35
        self.back_hand = kind == "slash" and quick and not self.back_hand
        self.cur = a
        self.blow_n += 1
        self.tired = self.stamina < a["stam"]
        self.use_stamina(a["stam"])
        self.wstate = kind
        self.wt = 0.0
        self.hit_done = False
        self.swish = False
        self.queued = None

    def _puff(self):
        """A draw at the pipe: the leaf glows, and smoke drifts off."""
        game = self.game
        if self.swimming:
            return
        self.exhale = 0.75                  # the smoke is held a moment, then blown out
        game.sound.play("sizzle", 0.18, pitch=0.7)
        if self.smoke_t <= 0.0:
            self.draws = 0
        self.smoke_t = PIPE["calm_seconds"]
        self.draws += 1
        if self.draws == 1:
            game.message("You light your pipe.")
        elif self.draws == PIPE["draws"]:
            game.message("A quiet pipe. The world can wait a little.")
        game.flags["smoked"] = True

    def _pipe_smoke(self, dt):
        """What is seen of the ranger's pipe: the smoke he blows out after a draw, and a thread of
        smoke from the bowl while it is alight in his hand."""
        fx_ = self.game.effects
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        rx, ry = fy, -fx                    # to the right of where he looks
        if self.exhale > 0.0:
            self.exhale -= dt
            if self.exhale <= 0.0 and not self.swimming:
                pos = (ex + fx * 0.38, ey + fy * 0.38, ez + fz * 0.38 - 0.07)
                fx_.pipe_smoke(pos, (fx * 0.55, fy * 0.55, fz * 0.55), 7, 0.045)
        if self.weapon == "pipe" and self.smoke_t > 0.0 and self.wstate == "idle":
            self.wisp_t -= dt
            if self.wisp_t <= 0.0:
                self.wisp_t = 0.45
                pos = (ex + fx * 0.50 + rx * 0.17, ey + fy * 0.50 + ry * 0.17, ez + fz * 0.50 - 0.13)
                fx_.pipe_smoke(pos, (0.0, 0.0, 0.0), 1, 0.022)

    def _strike(self):
        """Steel on flint: sparks, and with luck a fire."""
        game = self.game
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        if self.wet > 0.0:
            game.sound.play("punch", 0.4, pitch=1.6)
            game.message("The flint is wet. No spark.")
            return
        game.effects.burst("spark", (ex + fx * 0.6, ey + fy * 0.6, ez + fz * 0.6 - 0.22), (fx, fy, -0.3), 0.8)
        game.sound.play("hit_stone", 0.35, pitch=1.7)
        if self.strike_flare:
            self.strike_flare = False
            self.light_flare("flint and steel")     # (says so itself if there is no flare that could burn)
            return
        hx, hy = heading_vec(self.yaw)
        pile = None
        bare = False
        for fire in game.world.fires:
            dx, dy = fire.pos[0] - self.x, fire.pos[1] - self.y
            d = math.hypot(dx, dy)
            if not fire.lit and d < STRIKER["reach"] and abs(fire.pos[2] - self.z) < 1.5 \
                    and (d < 0.6 or (dx * hx + dy * hy) / d > 0.4):
                if fire.fuel > 0.0:
                    pile = fire
                else:
                    bare = True                 # a fire place with nothing but ash on it
        lucky = game.rng.random() < STRIKER["chance"]
        stand = game.holders.near(ex + fx * 0.8, ey + fy * 0.8, ez + fz * 0.8, STRIKER["reach"])
        if pile is not None:
            if lucky:
                game.light_fire(pile)
        elif stand is not None:
            if lucky:
                stand.light("A spark catches: the flare in the holder burns.")
        elif bare:
            game.message("Sparks fly, but there is no wood on the fire place.")
        elif self.inventory.has("flare") and self.flare_left > 0.0:
            game.message("Sparks fly, but there is no wood here to light. (The other mouse button lights your flare.)")
        else:
            game.message("Sparks fly, but there is nothing here to light.")

    def _melee_hit(self, kind, a, reach):
        game = self.game
        if self.weapon == "striker":
            self._strike()
            return
        if self.weapon == "pipe":
            self._puff()
            return
        ex, ey, ez = self.eye_pos()
        eye = (ex, ey, ez - 0.08)
        base_h = self.yaw
        cp = math.cos(math.radians(self.pitch))
        sp = math.sin(math.radians(self.pitch))
        rays = (0.0,) if kind == "stab" else (0.0, -0.5, 0.5, -1.0, 1.0)
        if kind == "heavy":
            kind = "slash"                      # a slash like any other, only harder
        hits = {}
        for r in rays:
            fx, fy = heading_vec(base_h + a["arc"] * r)
            d = (fx * cp, fy * cp, sp)
            for c in game.creatures.all:
                if c.removed or not c.alive:
                    continue
                if (c.x - ex) ** 2 + (c.y - ey) ** 2 > (reach + 1.5) ** 2:
                    continue
                h = c.ray_hit(eye, d, reach, 0.10)
                if h is not None and (c not in hits or h[0] < hits[c][0]):
                    hits[c] = (h[0], h[1], d)
        dmg = a["dmg"] * (0.6 if self.tired else 1.0) * self.attack_factor() * self.edge_factor()
        if self.weapon == "axe":
            dmg *= self.axe_factor("damage")
        if hits:
            self.wear_edge("hit")
            order = sorted(hits.items(), key=lambda kv: kv[1][0])
            if kind == "stab":
                order = order[:1]
            else:
                order = order[:2]
            for c, (t, zone, d) in order:
                pos = (eye[0] + d[0] * t, eye[1] + d[1] * t, eye[2] + d[2] * t)
                if hasattr(c, "parries") and c.parries():
                    # he catches the blow on his weapon
                    c.warded()
                    game.sound.play("clang", 1.0, pos, 1.08)
                    game.effects.burst("spark", pos, (-d[0], -d[1], 0.4))
                    self.view.punch(0.9)
                    self.shake = max(self.shake, 0.22)
                    self.use_stamina(3.0)
                    self.wear_edge("hard")
                    if game.clock - self.warded_told > 6.0:
                        self.warded_told = game.clock
                        game.message("The %s wards off your blow." % c.name.lower())
                    continue
                factor, note = c.hit_factor(pos, d, zone, "melee")
                amount = dmg * factor
                crit = CRIT[self.weapon]
                if game.unaware(c):
                    amount *= SNEAK_HIT[kind]
                    note = "sneak"
                    if (self.weapon == "knife" and not getattr(c, "tough", False)
                            and game.rng.random() < crit.get("sneak_kill", 0.0)):
                        amount = max(amount, c.health + 1.0)        # the knife finds the heart
                        note = "deadly"
                elif game.rng.random() < crit["chance"]:
                    amount *= crit["factor"]
                    note = "crit"
                if self.weapon in BLEED:
                    c.add_bleed(BLEED[self.weapon]["per_second"], BLEED[self.weapon]["seconds"], self)
                if self.weapon == "flare" and self.flare_lit:
                    amount += FLARE["fire_damage"]
                    game.effects.burst("spark", pos, (-d[0], -d[1], 0.6))
                killed = c.take_damage(amount, self, (self.x, self.y, self.z), "melee", zone)
                if self.weapon not in ("fist", "sling"):        # a blade draws blood; a fist (or a lash of cords) does not
                    game.effects.burst("blood", pos, (-d[0], -d[1], 0.4), 1.2 if self.weapon == "axe" else 1.0)
                    wide = BLOOD["wound"]
                    c.wound(pos, d, wide.get(self.weapon, wide["other"]) * (BLOOD["kill"] if killed else 1.0))
                if c.kind != "person":
                    game.effects.burst("fur", pos, (-d[0], -d[1], 0.4))
                game.sound.play("hit_flesh", {"fist": 0.7, "axe": 1.2}.get(self.weapon, 1.0), pos,
                                {"fist": 1.1, "axe": 0.86}.get(self.weapon, 1.0))
                game.on_player_hit(c, killed, note)
            self.shake = max(self.shake, 0.18 if self.weapon != "axe" else 0.35)
            self.view.punch(0.5)
            if self.weapon == "stone":
                c0, (t0, _z, d0) = order[0]
                self._stone_cracks(STONE["break_smash"], (eye[0] + d0[0] * t0, eye[1] + d0[1] * t0, eye[2] + d0[2] * t0))
            return
        # nothing alive in the way: maybe iron ore on a rock, a tree or a wall
        fx, fy, fz = self.forward()
        if self.weapon == "pick" and game.pickups.strike_ore(eye, (fx, fy, fz), reach):
            self.shake = max(self.shake, 0.22)
            self.view.punch(0.7)
            return
        end = (eye[0] + fx * reach, eye[1] + fy * reach, eye[2] + fz * reach)
        w = game.world.physics.segment_hit(eye, end)
        if w is not None and w[1] != "water":
            t = w[0]
            pos = (eye[0] + (end[0] - eye[0]) * t, eye[1] + (end[1] - eye[1]) * t, eye[2] + (end[2] - eye[2]) * t)
            eff = {"tree": "wood", "stone": "spark", "rock": "spark", "ground": "dust"}[w[1]]
            name = {"tree": "hit_wood", "stone": "hit_stone", "rock": "hit_stone", "ground": "hit_ground"}[w[1]]
            if self.weapon == "fist":
                eff = "puff" if eff == "spark" else eff
                name = "punch"
            game.effects.burst(eff, pos, (-fx, -fy, 0.5))
            game.sound.play(name, 1.15 if self.weapon == "axe" else 0.9, pos)
            self.shake = max(self.shake, 0.2)
            self.view.punch(0.7)
            self.wear_edge("hard")              # wood, stone and earth are hard on an edge
            if self.weapon == "stone":
                self._stone_cracks(STONE["break_rock"] if w[1] in ("stone", "rock") else STONE["break_smash"], pos)

    def _bow(self, dt, inp, ready):
        game = self.game
        st = self.wstate
        have = self.arrows() > 0
        # a fire arrow catches fire as the bow is drawn (he lights it); let down, it is put out again
        burning = (st in ("draw", "quick") and self.draw >= FIRE_ARROW["lit_at"] and have
                   and self.nocked() == "fire_arrow" and not self.swimming)
        if burning and not self.arrow_lit:
            game.sound.play("sizzle", 0.6, pitch=1.3)
        self.arrow_lit = burning
        if not inp.rmb_held:
            self.draw_off = False
        if st == "draw":
            if inp.lmb:
                self.wstate = "idle"            # let the string down without shooting
                self.draw_off = True            # and stay down until the draw button was let go
                game.sound.stop("bow_draw")
                return
            if inp.rmb_held:
                self.draw = min(1.0, self.draw + dt / (DRAW_TIME * self.bow_factor("draw")))
                if self.draw >= 1.0:
                    self.full_time += dt
                    self.use_stamina(6.5 * dt)
                    if self.stamina <= 0.0:
                        self._loose(0.8, extra_spread=3.0)      # the arm gives out
                return
            if self.draw >= 0.22:
                self._loose(self.draw)
            else:
                self.wstate = "idle"
                game.sound.stop("bow_draw")
            return
        if st == "quick":
            self.wt += dt
            quick = QUICK_TIME * self.bow_factor("draw")
            self.draw = min(QUICK_DRAW, self.wt / quick * QUICK_DRAW)
            if self.wt >= quick:
                self._loose(QUICK_DRAW, extra_spread=2.4)
            return
        # idle: the string eases back
        self.draw = max(0.0, self.draw - dt * 4.0)
        if not ready or self.loose_t > 0.0 or self.nock_t > 0.0:
            return
        if (inp.rmb_held and not self.draw_off) or (inp.lmb and not inp.rmb_held):
            if not have:
                if inp.lmb or inp.rmb:
                    self.no_arrows()
                return
            if self.exhausted or self.stamina < 1.0:
                if inp.lmb or inp.rmb:
                    self.spent()
                return
            if inp.rmb_held:
                self.wstate = "draw"
                self.full_time = 0.0
                game.sound.play("bow_draw", vary=0.03)
            else:
                self.wstate = "quick"
                self.wt = 0.0

    # ------------------------------------------------------------------ the musket
    def load_musket(self):
        """Start loading the musket (the key for it, or the left button while it is empty)."""
        game = self.game
        inv = self.inventory
        if self.weapon != "musket" or self.wstate == "load" or not self.alive:
            return
        if self.musket_loaded:
            game.message("The musket is loaded.")
            return
        if self.swimming:
            game.message("Not in the water: the powder would be wet.")
            return
        if not inv.has("black_powder") or not inv.has("bullet"):
            game.message("To load the musket you need black powder and a lead bullet." if not (inv.has("black_powder") or inv.has("bullet"))
                         else ("You have no black powder." if not inv.has("black_powder") else "You have no lead bullets."))
            return
        self.wstate = "load"
        self.wt = 0.0
        self.musket_aim = 0.0
        game.sound.play("pickup", 0.7, pitch=0.7)
        game.message("You load the musket: powder down the barrel, the ball, the ramrod, powder in the pan.")

    # ------------------------------------------------------------------ the rocket tube
    def _launcher(self, dt, inp, ready):
        """The right button lights the fuse of the rocket in the tube and raises it to aim; after LAUNCHER["fuse"]
        seconds the rocket goes, aimed or not. Only the left button puts the fuse out."""
        game = self.game
        L = LAUNCHER
        if self.launch_fuse >= 0.0:
            self.launch_fuse += dt
            if self.swimming:
                self._launch_out("The water puts out the fuse.")
            elif inp.lmb:
                self._launch_out("You pinch out the fuse.")
            elif self.launch_fuse >= L["fuse"]:
                self._fire_rocket()
        want = inp.rmb_held and ready and not self.sprinting
        self.launch_aim = approach(self.launch_aim, 1.0 if want else 0.0, dt / (L["aim"] if want else 0.25))
        if inp.rmb and ready and self.launch_fuse < 0.0 and self.loose_t <= 0.0 and not self.sprinting:
            if not self.inventory.has("rocket"):
                game.message("You have no fireworks rocket for the tube.")
                return
            self.launch_fuse = 0.0
            game.sound.play("rocket_fuse", 1.0)
            if not game.flags.get("launcher_lit"):
                game.flags["launcher_lit"] = True
                game.message("The fuse hisses: in three seconds the rocket goes. The left button pinches it out.")
            game.hud.weapon_changed()

    def _launch_out(self, text):
        self.launch_fuse = -1.0
        self.game.sound.play("sizzle", 0.4)
        self.game.message(text)
        self.game.hud.weapon_changed()

    def _fire_rocket(self):
        game = self.game
        L = LAUNCHER
        self.launch_fuse = -1.0
        if not self.inventory.has("rocket"):
            game.hud.weapon_changed()
            return
        self.inventory.remove("rocket", 1)
        k = self.launch_aim
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        # far from true: a wide cone, wider from the hip and on the move
        spread = math.radians(L["spread"] + (L["hip_spread"] - L["spread"]) * (1.0 - k) + min(self.speed, 7.0) * 0.4)
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx, dy, dz = fx + rx * math.cos(a) * r, fy + ry * math.cos(a) * r, fz + math.sin(a) * r
        n = math.sqrt(dx * dx + dy * dy + dz * dz)
        d = (dx / n, dy / n, dz / n)
        side, drop = 0.10 + 0.12 * (1.0 - k), 0.06 + 0.18 * (1.0 - k)
        mx, my, mz = ex + fx * 0.75 + rx * side, ey + fy * 0.75 + ry * side, ez + fz * 0.75 - drop
        foot = (mx - d[0] * 0.5, my - d[1] * 0.5, mz - d[2] * 0.5)
        game.rockets.fire(foot, d, L["speed"], self, L["wobble"], L["burst"])
        # the blast out of the back of the tube, the hiss, a shove against the shoulder
        bx, by, bz = ex - fx * 0.5 + rx * side, ey - fy * 0.5 + ry * side, ez - fz * 0.5 - drop
        game.effects.burst("spark", (bx, by, bz), (-fx, -fy, -fz), 1.4)
        for i in range(3):
            game.effects.burst("puff", (bx - fx * 0.3 * i, by - fy * 0.3 * i, bz), (-fx, -fy, 0.3), 1.4)
        game.effects.burst("spark", (mx, my, mz), (fx, fy, fz), 0.8)
        game.sound.play("rocket_launch", 1.0)
        self.view.punch(1.0)
        self.shake = max(self.shake, 0.25)
        self.pitch = min(89.0, self.pitch + L["recoil"] * (0.6 + 0.4 * self.rng.random()))
        self.loose_t = 0.6
        game.creatures.hear_noise(self.x, self.y, self.z, L["noise"])
        game.hud.weapon_changed()

    def _monocular(self, dt, inp, ready):
        """The left button brings the monocular to the eye, and takes it down again."""
        if not ready or self.sprinting:
            self.mono_want = False
        elif inp.lmb:
            self.mono_want = not self.mono_want
        step = dt / MONOCULAR["raise_time"]
        self.mono_up = min(1.0, self.mono_up + step) if self.mono_want else max(0.0, self.mono_up - step)

    def _musket(self, dt, inp, ready):
        game = self.game
        M = MUSKET
        if self.swimming and self.musket_loaded:
            self.musket_loaded = False                  # the water is in the pan and the barrel
            game.message("The water got into the musket: the charge is spoilt.")
            game.hud.weapon_changed()
        if self.wstate == "load":
            self.wt += dt
            self.musket_aim = 0.0
            if self.swimming or self.sprinting:
                self.wstate = "idle"
                game.message("You stop loading the musket.")
                return
            if self.wt >= M["reload"] * 0.5 and self.wt - dt < M["reload"] * 0.5:
                game.sound.play("whet", 0.5, pitch=1.6)             # (the ramrod down the barrel)
            if self.wt >= M["reload"]:
                inv = self.inventory
                if inv.has("black_powder") and inv.has("bullet"):
                    inv.remove("black_powder", 1)
                    if inv.take_arrow("bullet", 1) < 1:         # (from the quiver's pouch first)
                        inv.remove("bullet", 1)
                    self.musket_loaded = True
                    game.sound.play("clang", 0.35, pitch=1.8)        # the cock drawn back
                    game.message("The musket is loaded.")
                self.wstate = "idle"
                game.hud.weapon_changed()
            return
        self.wstate = "idle"
        want = inp.rmb_held and ready and not self.sprinting
        if want:
            self.musket_aim = min(1.0, self.musket_aim + dt / M["aim"])
        else:
            self.musket_aim = max(0.0, self.musket_aim - dt / 0.22)
        if not ready or self.loose_t > 0.0 or not inp.lmb:
            return
        if self.musket_loaded:
            self._fire_musket()
        else:
            self.load_musket()

    def _fire_musket(self):
        game = self.game
        M = MUSKET
        self.musket_loaded = False
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        k = self.musket_aim
        spread = M["hip_spread"] + (M["spread"] - M["hip_spread"]) * k
        spread += min(self.speed, 7.0) * 0.25 + (0.0 if self.on_ground else 2.0)
        spread = math.radians(spread * (0.75 if self.ducked else 1.0))
        far = max(2.0, self.sight_range(M["range"]))
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        side = 0.10 * (1.0 - k)
        ox, oy, oz = ex + fx * 0.6 + rx * side, ey + fy * 0.6 + ry * side, ez + fz * 0.6 - 0.04 - 0.10 * (1.0 - k)
        dx, dy, dz = lob(tx - ox, ty - oy, tz - oz, M["speed"], M["fall"])
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += rx * math.cos(a) * r
        dy += ry * math.cos(a) * r
        dz += math.sin(a) * r
        game.projectiles.shoot((ox, oy, oz), (dx, dy, dz), M["speed"], M["damage"] * self.attack_factor(), self,
                               kind="musket_ball")
        # the flash and the smoke at the muzzle, the bang, the kick against the shoulder
        mz = (ex + fx * 1.25 + rx * side, ey + fy * 1.25 + ry * side, ez + fz * 1.25 - 0.03 - 0.10 * (1.0 - k))
        game.effects.glow.spawn(mz, (0.0, 0.0, 0.0), 0.9, (1.0, 0.72, 0.30, 1.0), 0.06)
        game.effects.burst("spark", mz, (fx, fy, fz), 1.2)
        for i in range(4):
            game.effects.burst("puff", (mz[0] + fx * 0.3 * i, mz[1] + fy * 0.3 * i, mz[2] + fz * 0.3 * i), (fx, fy, 0.4), 1.6)
        game.sound.play("blast", 0.9, pitch=1.9)
        game.sound.play("clang", 0.4, pitch=0.6)
        self.view.punch(1.4)
        self.shake = max(self.shake, 0.40)
        self.pitch = min(89.0, self.pitch + M["recoil"] * (0.7 + 0.3 * self.rng.random()) * (0.6 if k > 0.5 else 1.0))
        self.loose_t = 0.45
        game.creatures.hear_noise(self.x, self.y, self.z, M["noise_people"])
        game.creatures.alarm_animals(self.x, self.y, M["noise_animals"], self.x, self.y, None)
        game.hud.weapon_changed()

    # ------------------------------------------------------------------ the crossbow
    def _crossbow(self, dt, inp, ready):
        """The crossbow: while there are bolts in the quiver it is spanned by itself (CROSSBOW["span"] seconds,
        the foot in the stirrup); then the left button shoots, the right one raises it to the eye."""
        game = self.game
        have = self.inventory.quiver_count("bolt") > 0
        st = self.wstate
        up = 1.0 if (inp.rmb_held and st != "span" and ready) else 0.0
        self.xbow_aim = approach(self.xbow_aim, up, dt / 0.22)
        if st == "span":
            self.wt += dt
            self.use_stamina(CROSSBOW["stamina"] * dt / CROSSBOW["span"])     # (the pull on the string)
            if self.wt >= CROSSBOW["span"]:
                self.wstate = "idle"
                self.xbow_spanned = True
                game.sound.play("pickup", 0.9, pitch=0.7)           # the click of the string in the nut
                game.hud.weapon_changed()
            return
        if not ready or self.loose_t > 0.0:
            return
        if not self.xbow_spanned:
            if not have:
                if inp.lmb:
                    self.no_bolts()
                return
            if self.exhausted or self.stamina < CROSSBOW["stamina"] * 0.6:
                if inp.lmb:
                    self.spent()
                return
            self.wstate = "span"
            self.wt = 0.0
            self.xbow_aim = 0.0
            game.sound.play("bow_draw", 0.9, pitch=0.62)
            game.hud.weapon_changed()
            return
        if inp.lmb:
            if not have:
                self.no_bolts()
                return
            self._shoot_bolt()

    def xbow_spread(self):
        """Half angle (degrees) the next bolt may stray: little when aimed, more from the hip, more on the move."""
        lo, hi = CROSSBOW["spread"]
        s = hi + (lo - hi) * self.xbow_aim + min(self.speed, 7.0) * 0.18
        if not self.on_ground:
            s += 2.0
        if self.ducked:
            s *= 0.75
        return s

    def no_bolts(self):
        game = self.game
        if self.inventory.count("bolt") > 0:
            game.message("There are no bolts in your quiver. There are bolts in your pack: fill it %s." % (
                "when nobody is after you" if game.hunted() else "from there (%s)" % game.key_label("pack")))
        else:
            game.message("No crossbow bolts left.")

    def _shoot_bolt(self):
        game = self.game
        if self.inventory.take_arrow("bolt", 1) < 1:
            return
        spread = math.radians(self.xbow_spread())
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        speed = CROSSBOW["speed"]
        reach = BOW["sight"]
        far = self.sight_range(reach)
        drop = 0.07 * (1.0 - self.xbow_aim) + 0.05
        ox, oy, oz = ex + fx * 0.55 + rx * 0.06 * (1.0 - self.xbow_aim), ey + fy * 0.55 + ry * 0.06 * (1.0 - self.xbow_aim), ez + fz * 0.55 - drop
        dx, dy, dz = fx, fy, fz
        # the sight is set for CROSSBOW["zero"] m: the bolt crosses the line of the look there (or strikes
        # what is looked at nearer); beyond, it falls below the mark
        far = max(2.0, min(far, CROSSBOW["zero"]))
        tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
        lx, ly, lz = lob(tx - ox, ty - oy, tz - oz, speed, CROSSBOW["fall"])
        if lx * fx + ly * fy + lz * fz > math.cos(math.radians(15.0)):
            dx, dy, dz = lx, ly, lz
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += (rx * math.cos(a)) * r
        dy += (ry * math.cos(a)) * r
        dz += math.sin(a) * r
        damage = CROSSBOW["damage"] * self.attack_factor()
        game.projectiles.shoot((ox, oy, oz), (dx, dy, dz), speed, damage, self, kind="bolt")
        game.sound.play("bow_shot", 1.0, pitch=0.72)
        game.sound.play("clang", 0.25, pitch=1.6)
        self.view.punch(1.3)
        self.shake = max(self.shake, 0.22)
        self.xbow_spanned = False
        self.loose_t = 0.45
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    # ------------------------------------------------------------------ fishing
    def bait(self):
        """What goes on the hook next: worms before crumbs. None if there is nothing."""
        inv = self.inventory
        return "worm" if inv.has("worm") else ("crumbs" if inv.has("crumbs") else None)

    def _rod(self, dt, inp, ready):
        """The fishing rod: the left button casts; when the float goes under, the left button pulls.
        The right button, or walking away, reels the line in."""
        game = self.game
        f = self.fish
        if f is None:
            if self.wstate == "cast":
                self.wt += dt
                if not self.hit_done and self.wt >= 0.42:
                    self.hit_done = True
                    self._cast()
                if self.wt >= 0.75:
                    self.wstate = "idle"
            elif self.wstate != "idle":
                self.wstate = "idle"
            elif ready and inp.lmb:
                self.wstate = "cast"
                self.wt = 0.0
                self.hit_done = False
                game.sound.play("swing_light", 0.7, pitch=1.3)
            return
        self.wstate = "idle"
        f["t"] += dt
        if inp.rmb or self.swimming or math.hypot(self.x - f["from"][0], self.y - f["from"][1]) > 2.5:
            self._reel_in("You reel the line in.")
            return
        if f["state"] == "wait":
            if inp.lmb:
                self._reel_in("You reel the line in.")
            elif f["t"] >= f["wait"]:
                if f["takes"]:
                    f["state"] = "bite"
                    f["t"] = 0.0
                    game.sound.play("splash", 0.5, f["pos"], 1.5)
                    game.effects.burst("splash", f["pos"], scale=0.6)
                    game.message("A bite! Pull!")
                    self.view.punch(0.4)
                else:
                    self.inventory.remove(f["bait"], 1)
                    self._reel_in("Something has eaten the bait off the hook.")
        elif inp.lmb:
            self.inventory.remove(f["bait"], 1)
            pos = f["pos"]
            if game.rng.random() < FISHING["slip"][f["bait"]]:
                self._reel_in("It slips off the hook as you pull it in.")
                game.effects.burst("splash", pos, scale=0.8)
                game.sound.play("splash", 0.6, pos, 1.3)
                return
            self._reel_in()
            game.effects.burst("splash", pos, scale=1.0)
            game.sound.play("splash", 0.7, pos, 1.2)
            game.flags["fish_caught"] = True
            game.wildlife.fish_caught(pos)
            game.give("fish", 1)
            self.view.punch(0.8)
        elif f["t"] > FISHING["strike"]:
            self.inventory.remove(f["bait"], 1)
            self._reel_in("Too slow. It got away with the bait.")

    def _cast(self):
        """The line flies out. It needs bait, and water to land in."""
        game = self.game
        inv = self.inventory
        bait = self.bait()
        if bait is None and inv.has("bread"):
            inv.remove("bread", 1)
            inv.add("crumbs", FISHING["crumbs_per_bread"])
            game.message("You crumble a loaf of bread for bait.")
            bait = "crumbs"
        if bait is None:
            game.message("You have no bait. Worms are best; bread crumbs will do.")
            return
        # the higher the ranger looks, the further the float flies
        lo, hi = FISHING["cast"]
        far = lerp(lo, hi, clamp((self.pitch + 30.0) / 45.0, 0.0, 1.0))
        hx, hy = heading_vec(self.yaw)
        ter = game.world.terrain
        spot = None
        for k in range(9):
            d = far - (far - lo) * k / 8.0
            x, y = self.x + hx * d, self.y + hy * d
            if ter.height(x, y) < cfg.WATER_LEVEL - 0.35:
                spot = (x, y, cfg.WATER_LEVEL)              # the lake
                break
            if ter.in_great_river(x, y) and ter.height(x, y) < ter.water_level(x, y) - 0.35:
                spot = (x, y, ter.water_level(x, y))        # the great river
                break
        if spot is None or self.swimming:
            game.message("The line has to land in the water.")
            return
        lo, hi = FISHING["wait"][bait]
        self.fish = dict(state="wait", t=0.0, wait=game.rng.uniform(lo, hi), bait=bait, pos=spot,
                         takes=game.rng.random() < FISHING["chance"][bait], **{"from": (self.x, self.y)})
        game.sound.play("splash", 0.25, spot, 1.8)
        game.hud.weapon_changed()

    def _reel_in(self, text=None):
        if self.fish is None:
            return
        self.fish = None
        self.float.hide()
        if text:
            self.game.message(text)
        self.game.hud.weapon_changed()

    def throw_spread(self, aim=None, weapon=None):
        """Half angle (degrees) a thrown spear or rabbit stick may stray: less the longer it was aimed,
        more on the run or in the air."""
        w = weapon or self.weapon
        lo, hi = {"spear": SPEAR, "bomb": BOMB, "firebomb": BOMB, "stone": STONE, "sling": SLING}.get(w, STICK)["spread"]
        a = self.aim if aim is None else aim
        return lo + (hi - lo) * a + min(self.speed, 7.0) * 0.25 + (2.0 if not self.on_ground else 0.0)

    def aim_spread(self, power=None, extra=0.0):
        """Half angle (degrees) the next arrow may stray."""
        p = self.draw if power is None else power
        s = 0.25 + (1.0 - p) * 2.4 + extra
        s += min(self.speed, 7.0) * 0.22
        if not self.on_ground:
            s += 2.0
        if self.ducked:
            s *= 0.75
        if self.full_time > 2.5:
            s += min(2.0, (self.full_time - 2.5) * 0.6)         # a long hold makes the arm tremble
        return s

    def sight_range(self, most):
        """How far off the first thing under the crosshair is (a creature, the archery butt, the ground, a
        wall or a tree), or `most` if there is nothing nearer."""
        game = self.game
        p0 = self.eye_pos()
        d = self.forward()
        best = most
        for c in game.creatures.all:
            if c.removed:
                continue
            ex, ey = c.x - p0[0], c.y - p0[1]
            if ex * ex + ey * ey > (most + 2.5) ** 2:
                continue
            h = c.ray_hit(p0, d, most)
            if h is not None and h[0] < best:
                best = h[0]
        p1 = (p0[0] + d[0] * most, p0[1] + d[1] * most, p0[2] + d[2] * most)
        w = game.world.physics.segment_hit(p0, p1)
        if w is not None:
            best = min(best, w[0] * most)
        tg = game.butt.ray_hit(p0, d, most)
        if tg is not None:
            best = min(best, tg[0])
        return best

    def _loose(self, power, extra_spread=0.0):
        game = self.game
        kind = self.nocked()
        if self.inventory.take_arrow(kind, 1) < 1:
            self.wstate = "idle"
            return
        spread = math.radians(self.aim_spread(power, extra_spread))
        ex, ey, ez = self.eye_pos()
        fx, fy, fz = self.forward()
        hx, hy = heading_vec(self.yaw)
        rx, ry = hy, -hx
        # its arc passes through the point under the crosshair, if there is something there (a beast, a man,
        # a tree, the ground) nearer than BOW["sight"] metres and the shot can reach it on a flat arc. Else (the
        # sky; the user's wish: a snap shot into the sky flew far too high, sent up to reach a point in the air)
        # it leaves along the crosshair, and drops under it as it flies.
        speed = arrow_speed(power) * self.bow_factor("speed") * (BLUNT["speed"] if kind == "blunt_arrow" else 1.0)
        reach = BOW["sight"]
        far = self.sight_range(reach)
        ox = ex + fx * 0.55 + rx * 0.07
        oy = ey + fy * 0.55 + ry * 0.07
        oz = ez + fz * 0.55 - 0.07
        dx, dy, dz = fx, fy, fz
        if far < reach - 0.01:
            far = max(2.0, far)
            tx, ty, tz = ex + fx * far, ey + fy * far, ez + fz * far
            lx, ly, lz = lob(tx - ox, ty - oy, tz - oz, speed, BLUNT["fall"] if kind == "blunt_arrow" else 1.0)
            if lx * fx + ly * fy + lz * fz > math.cos(math.radians(15.0)):     # (not a lob up into the air)
                dx, dy, dz = lx, ly, lz
        a = self.rng.uniform(0.0, math.tau)
        r = spread * math.sqrt(self.rng.random())
        dx += (rx * math.cos(a)) * r
        dy += (ry * math.cos(a)) * r
        dz += math.sin(a) * r
        damage = (BOW["damage"][0] + BOW["damage"][1] * power) * self.attack_factor() * self.bow_factor("damage")
        game.projectiles.shoot((ox, oy, oz), (dx, dy, dz), speed, damage, self, fire=kind == "fire_arrow", kind=kind)
        game.sound.stop("bow_draw")
        game.sound.play("bow_shot", 0.55 + 0.45 * power, pitch=1.12 - 0.14 * power)
        self.view.punch(0.5 + 0.5 * power)
        self.shake = max(self.shake, 0.08 + 0.12 * power)
        self.wstate = "idle"
        self.draw = 0.0
        self.full_time = 0.0
        self.loose_t = 0.32
        self.nock_t = max(0.34, 0.62 * self.bow_factor("nock"))
        self.stamina_delay = max(self.stamina_delay, 0.4)
        game.hud.weapon_changed()

    # ------------------------------------------------------------------ camera and body
    def _camera(self, dt, inp):
        game = self.game
        target_eye = lerp(cfg.EYE_STAND, cfg.EYE_DUCK, self.crouch)
        if self.swimming:
            target_eye = SWIM_DEPTH + 0.22
        self.eye = damp(self.eye, target_eye, 14.0, dt)
        want = self.z + self.eye
        self.under = self.swimming and want < cfg.WATER_LEVEL - 0.03
        if self.on_ground or self.swimming:
            self.cam_z = damp(self.cam_z, want, 22.0, dt)
            if abs(self.cam_z - want) > 0.8:
                self.cam_z = want
        else:
            self.cam_z = want
        self.dip = damp(self.dip, 0.0, 9.0, dt)
        self.shake = max(0.0, self.shake - dt * 2.6)
        move = clamp(self.speed / cfg.SPEED_WALK, 0.0, 1.6) if self.on_ground else 0.0
        ph = self.body.phase
        bob = math.sin(ph * 2.0) * 0.020 * move
        sway = math.cos(ph) * 0.4 * move
        swim_bob = math.sin(game.clock * 2.2) * 0.035 if (self.swimming and not self.under) else 0.0
        sh = self.shake
        jx = (self.rng.random() - 0.5) * sh * 1.6
        jy = (self.rng.random() - 0.5) * sh * 1.6
        self.roll = damp(self.roll, -inp.move_x * 1.3 * min(1.0, self.speed / 3.0), 8.0, dt)
        cam = game.camera
        cam.setPos(self.x, self.y, self.cam_z + bob + swim_bob - self.dip)
        cam.setHpr(self.yaw + jx, self.pitch + jy, self.roll + sway + jx * 0.6)
        fov_off = 0.0
        if self.sprinting and self.speed > 5.0:
            fov_off = 5.0
        if self.weapon == "bow" and self.draw > 0.0:
            fov_off = -11.0 * smoothstep(0.1, 1.0, self.draw)
        if self.weapon == "crossbow" and self.xbow_aim > 0.0:
            fov_off = CROSSBOW["aim_fov"] * smoothstep(0.0, 1.0, self.xbow_aim)
        up = smoothstep(0.55, 1.0, self.mono_up) if self.weapon == "monocular" else 0.0
        if up > 0.0:
            # through the glass: the angle of view `zoom` times narrower (the same on the vertical)
            fov = game.gfx.fov
            near = 2.0 * math.degrees(math.atan(math.tan(math.radians(fov) * 0.5) / MONOCULAR["zoom"]))
            game.gfx.set_fov(offset=(near - fov) * up)
        else:
            game.gfx.set_fov(offset=damp(game.gfx.fov_offset, fov_off, 9.0, dt))
        game.hud.set_scope(up)
        # the arms
        st = self.wstate
        t = 0.0
        vstate = "idle"
        if st in ("slash", "stab", "heavy"):
            vstate = "slash2" if (st == "slash" and self.back_hand) else st
            t = clamp(self.wt / self.cur["dur"], 0.0, 1.0)
        elif st in ("block", "charge", "aim"):
            vstate = st
        elif st == "throw":
            vstate = "throw"
            t = clamp(self.wt / {"spear": SPEAR, "bomb": BOMB, "firebomb": BOMB, "stone": STONE, "sling": SLING}.get(self.weapon, STICK)["throw_time"], 0.0, 1.0)
        elif st == "cast":
            vstate = "slash"
            t = clamp(self.wt / 0.75, 0.0, 1.0)
        line = None
        f = self.fish
        if f is not None:
            # the float rides on the water (and goes under when a fish pulls); the line runs to it
            vstate = "block"
            fx_, fy_, fz_ = f["pos"]
            dip = -0.10 - 0.03 * math.sin(game.clock * 19.0) if f["state"] == "bite" else 0.012 * math.sin(game.clock * 2.4)
            self.float.setPos(fx_, fy_, fz_ + dip)
            self.float.show()
            pc = cam.getRelativePoint(game.render, self.float.getPos())
            if pc[1] > 0.4:
                # the arms are drawn with their own, narrower lens: put the far end of the line
                # where that lens shows the same spot of the screen
                hm, vm_ = game.camLens.getFov()
                hv, vv = game.gfx.vm_lens.getFov()
                kx = math.tan(math.radians(hv) * 0.5) / math.tan(math.radians(hm) * 0.5)
                kz = math.tan(math.radians(vv) * 0.5) / math.tan(math.radians(vm_) * 0.5)
                far = clamp(pc[1], 1.0, 9.0)
                line = (pc[0] / pc[1] * kx * far, far, pc[2] / pc[1] * kz * far)
        self.view.line_to = line
        air = 0.0 if (self.on_ground or self.swimming) else clamp(self.air_time * 3.0, 0.0, 1.0)
        # the flare: which stick is in the hand, and its light on the world around
        self.view.flare_key = self.flare_key()
        self.view.flare_lit = self.flare_lit
        stick = self.stick_item()
        if stick is not None and not self.view.stick_out:
            self.view.stick_key = "hide_stick" if stick_left(stick)[0] else "rabbit_stick"
        self.view.bomb_lit = self.weapon in ("bomb", "firebomb") and self.wstate == "aim"
        # the sling: whirled (or still going round as it is loosed), and a stone in its pouch until then
        self.view.sling_whirl = self.weapon == "sling" and (self.wstate == "aim" or (self.wstate == "throw" and not self.thrown))
        self.view.sling_turn = self.whirl_turn
        self.view.sling_loaded = self.inventory.has("stone") and not (self.wstate == "throw" and self.thrown)
        self.view.arrow_kind = self.nocked()
        self.view.shield = self.shield()
        self.view.musket_aim = self.musket_aim
        self.view.launch_aim = self.launch_aim
        self.view.launch_lit = self.launch_fuse >= 0.0
        self.view.launch_loaded = self.weapon == "launcher" and self.inventory.has("rocket")
        self.view.mono_up = self.mono_up
        self.view.musket_load = clamp(self.wt / MUSKET["reload"], 0.0, 1.0) if (self.weapon == "musket" and self.wstate == "load") else -1.0
        self.view.arrow_lit = self.arrow_lit and self.weapon == "bow"
        if self.weapon == "pipe" and self.wstate == "slash":
            u = self.wt / WEAPONS["pipe"]["slash"]["dur"]     # the pipe is at the mouth: the leaf glows
            g0, g1, g2, g3 = PUFF_GLOW
            self.view.pipe_glow = smoothstep(g0, g1, u) * (1.0 - smoothstep(g2, g3, u))
        else:
            self.view.pipe_glow = 0.0
        if self.flare_lit:
            fx, fy, fz = self.forward()
            hx, hy = heading_vec(self.yaw)
            flick = 0.86 + 0.10 * math.sin(game.clock * 12.0) + 0.06 * math.sin(game.clock * 27.1 + 1.0)
            k = FLARE["brightness"] * flick
            col = FLARE["light"]
            game.gfx.set_input("u_plight3_pos", LVecBase4f(self.x + fx * 0.45 + hy * 0.22, self.y + fy * 0.45 - hx * 0.22,
                                                           self.cam_z + 0.05, FLARE["light_radius"]))
            game.gfx.set_input("u_plight3_color", LVecBase3f(col[0] * k, col[1] * k, col[2] * k))
            self._flare_light = True
        elif self.arrow_lit and self.weapon == "bow":
            # a burning arrow on the string lights what is near, and sparks rise from it
            hx_, hy_, hz_ = self.view.arrow_head_world()
            game.effects.glow.spawn((hx_, hy_, hz_ + 0.05), (0.0, 0.0, 0.0), 0.09, (1.0, 0.52, 0.14, 0.35), max(dt, 0.001) * 1.5)
            if game.rng.random() < dt * 14.0:
                game.effects.ember((hx_, hy_, hz_ + 0.04))
            fx, fy, fz = self.forward()
            flick = 0.84 + 0.12 * math.sin(game.clock * 13.0) + 0.06 * math.sin(game.clock * 29.0)
            col = FLARE["light"]
            game.gfx.set_input("u_plight3_pos", LVecBase4f(self.x + fx * 0.8, self.y + fy * 0.8, self.cam_z + fz * 0.8 - 0.05,
                                                           FIRE_ARROW["light_radius"] * 0.8))
            game.gfx.set_input("u_plight3_color", LVecBase3f(col[0] * 1.5 * flick, col[1] * 1.5 * flick, col[2] * 1.5 * flick))
            self._flare_light = True
        elif "glow" in self.buffs:
            # Selene's fen fire draught: a pale blue-green light hangs about him (fading at the end), and now
            # and then a mote of it drifts up
            left = self.buffs["glow"][1]
            k = FEN_FIRE["brightness"] * min(1.0, left / FEN_FIRE["fade"]) * (0.90 + 0.10 * math.sin(game.clock * 2.3))
            col = FEN_FIRE["light"]
            game.gfx.set_input("u_plight3_pos", LVecBase4f(self.x, self.y, self.cam_z + 0.35, FEN_FIRE["light_radius"]))
            game.gfx.set_input("u_plight3_color", LVecBase3f(col[0] * k, col[1] * k, col[2] * k))
            self._flare_light = True
            if game.rng.random() < dt * 3.0:
                a = game.rng.uniform(0.0, math.tau)
                game.effects.glow.spawn((self.x + math.cos(a) * 0.5, self.y + math.sin(a) * 0.5, self.z + game.rng.uniform(0.3, 1.4)),
                                        (0.0, 0.0, 0.18), 0.03, (col[0], col[1], col[2], 0.6 * k), 1.8)
        elif game.torch_light is not None:
            # no flare in the hand: the third light is the nearest fire arrow that burns on where it landed
            (tx, ty, tz), k = game.torch_light
            col = FLARE["light"]
            game.gfx.set_input("u_plight3_pos", LVecBase4f(tx, ty, tz, FIRE_ARROW["light_radius"]))
            game.gfx.set_input("u_plight3_color", LVecBase3f(col[0] * 1.7 * k, col[1] * 1.7 * k, col[2] * 1.7 * k))
            self._flare_light = True
        elif getattr(self, "_flare_light", False):
            self._flare_light = False
            game.gfx.set_input("u_plight3_color", LVecBase3f(0.0, 0.0, 0.0))
        self.view.set_visible(not self.swimming and self.game.state != "dialogue")
        if self.weapon == "crossbow":
            if st == "span":
                vstate = "span"
                t = clamp(self.wt / CROSSBOW["span"], 0.0, 1.0)
                self.view.xbow_span = smoothstep(0.30, 0.78, t)
            else:
                self.view.xbow_span = 1.0 if self.xbow_spanned else 0.0
            self.view.xbow_bolt = self.xbow_spanned and self.inventory.quiver_count("bolt") > 0 and self.loose_t <= 0.0
        self.view.update(dt, self.weapon, vstate, t, self.draw if self.weapon == "bow" else
                         (self.xbow_aim if self.weapon == "crossbow" else 0.0),
                         self.arrows() > 0 and self.nock_t < 0.25, move, ph, self.sprinting and self.speed > 4.5,
                         self.look_dx, self.look_dy, air, self.loose_t / 0.32 if self.loose_t > 0.0 else 0.0)

    def _body(self, dt):
        b = self.body
        fx, fy = heading_vec(self.yaw)
        # looking down, the head leans forward: the body slides back so the legs and feet show
        down = smoothstep(25.0, 75.0, -self.pitch)
        back = 0.16 + 0.19 * down * (1.0 - 0.6 * self.crouch) + 0.05 * self.crouch
        if (self.on_ground or self.swimming) and abs(self.body_z - self.z) < 0.5:
            self.body_z = damp(self.body_z, self.z, 20.0, dt)      # a step of the stair, not a jump
        else:
            self.body_z = self.z
        b.root.setPos(self.x - fx * back, self.y - fy * back, self.body_z)
        b.root.setH(self.yaw)
        b.speed = self.speed if (self.on_ground or self.swimming) else 0.0
        # (the feet go the way he goes: to the side, or back, while he looks ahead)
        b.move_dir = -angle_diff(heading_to(self.vx, self.vy), self.yaw) if self.speed > 0.3 else 0.0
        b.crouch = self.crouch
        b.airborne = 0.0 if (self.on_ground or self.swimming) else 1.0
        b.look_p = self.pitch * 0.5
        st = self.wstate
        if st in ("slash", "stab", "heavy"):
            b.action = "slash" if st == "heavy" else st
            b.action_t = clamp(self.wt / self.cur["dur"], 0.0, 1.0)
        elif st in ("charge", "aim"):
            b.action = "slash"
            b.action_t = 0.36                   # the arm stays drawn back
        elif st == "throw":
            b.action = "slash"
            b.action_t = 0.36 + 0.64 * clamp(self.wt / {"spear": SPEAR, "bomb": BOMB, "firebomb": BOMB, "stone": STONE, "sling": SLING}.get(self.weapon, STICK)["throw_time"], 0.0, 1.0)
        else:
            b.action = None
        b.block = approach(b.block, 1.0 if st == "block" else 0.0, dt * 8.0)
        b.draw = self.draw if self.weapon == "bow" else 0.0
        self.body_bow.set_draw(b.draw)
        # the feet stand on the step or the slope under them
        b.ground_fn = self.game.world.physics.ground if (self.on_ground and not self.swimming) else None
        b.update(dt)
        # a footfall each time a leg has swung forward
        beat = int(b.phase / math.pi + 0.5)
        if beat != self.beat:
            self.beat = beat
            if self.on_ground and not self.swimming and self.speed > 0.7:
                snd = self.game.sound
                snd.step(snd.surface(self.x, self.y, self.z), 1.0 if (self.ducked or self.sprinting) else 0.7,
                         soft=self.ducked)

    def _dead(self, dt):
        """The view sinks to the ground."""
        self.death_t += dt
        k = smoothstep(0.0, 1.3, self.death_t)
        phys = self.game.world.physics
        ground = phys.ground(self.x, self.y, self.z)
        if self.z > ground:
            self.vz -= cfg.GRAVITY * dt
            self.z = max(ground, self.z + self.vz * dt)
        cam = self.game.camera
        cam.setPos(self.x, self.y, self.z + lerp(self.eye, 0.32, k))
        cam.setHpr(self.yaw, lerp(self.pitch, 18.0, k), 68.0 * k)
        b = self.body
        b.death = min(1.0, self.death_t / 1.0)
        b.speed = 0.0
        b.update(dt)

    # ------------------------------------------------------------------ saving
    def to_save(self):
        return {"x": self.x, "y": self.y, "z": self.z, "yaw": self.yaw, "pitch": self.pitch,
                "health": self.health, "stamina": self.stamina, "weapon": self.weapon,
                "healing": [[round(e[0], 2), round(e[1], 4)] for e in self.healing],
                "water": round(self.water, 2), "bottle": self.bottle, "flare_left": round(self.flare_left, 1),
                "bleeding": [[round(w[0], 2), round(w[1], 1)] for w in self.bleeding],
                "poison": [round(self.poison[0], 2), round(self.poison[1], 1)] if self.poison else None,
                "buffs": {k: [v[0], round(v[1], 1)] for k, v in self.buffs.items()},
                "breath": round(self.breath, 3), "clothes": round(self.clothes, 3),
                "edge": {k: round(v, 3) for k, v in self.edge.items()}, "arrow_kind": self.arrow_kind,
                "bow_ups": sorted(self.bow_ups), "axe_ups": sorted(self.axe_ups), "inventory": self.inventory.to_save(),
                "sex": self.sex, "musket_loaded": self.musket_loaded, "skip_best": self.skip_best}

    def from_save(self, d):
        self.set_sex("man")                             # (always a man now: also a game saved as a woman)
        self.reset(float(d["x"]), float(d["y"]), float(d.get("yaw", 0.0)))
        self.z = float(d.get("z", self.z))
        self.pitch = float(d.get("pitch", 0.0))
        self.health = clamp(float(d.get("health", 100.0)), 1.0, cfg.MAX_HEALTH)
        self.stamina = clamp(float(d.get("stamina", 100.0)), 0.0, cfg.MAX_STAMINA)
        self.healing = [[float(a), float(r)] for a, r in d.get("healing", []) if a > 0 and r > 0]
        self.inventory.from_save(d.get("inventory", []))
        self.water = clamp(float(d.get("water", 100.0)), 0.0, 100.0)
        self.bottle = int(clamp(d.get("bottle", WATER["bottle_drinks"]), 0, WATER["bottle_drinks"]))
        self.flare_left = clamp(float(d.get("flare_left", FLARE["burn_seconds"])), 0.0, FLARE["burn_seconds"])
        self._had_flare = self.inventory.has("flare")
        self.bleeding = [[float(a), float(s)] for a, s in d.get("bleeding", []) if s > 0]
        ps = d.get("poison")
        self.poison = [float(ps[0]), float(ps[1])] if ps else None
        self.buffs = {k: [float(v[0]), float(v[1])] for k, v in d.get("buffs", {}).items()
                      if k in ("attack", "stamina", "tough", "clot", "weary", "repel", "glow")}
        for k, v in d.get("edge", {}).items():
            if k in self.edge:
                self.edge[k] = clamp(float(v), 0.0, GRIND["edge"])
        self.arrow_kind = d["arrow_kind"] if d.get("arrow_kind") in ("arrow", "fire_arrow", "blunt_arrow", "bodkin") else "arrow"
        self.bow_ups = set(k for k in d.get("bow_ups", []) if k in BOW_UPGRADES)
        self.bow_changed()
        self.axe_ups = set(k for k in d.get("axe_ups", []) if k in AXE_UPGRADES)
        self.axe_changed()
        self.breath = clamp(float(d.get("breath", 1.0)), 0.0, 1.0)
        self.clothes = clamp(float(d.get("clothes", 0.0) or 0.0), 0.0, 1.0)      # (older saves: dry)
        self._clothes_told(False)
        self.musket_loaded = bool(d.get("musket_loaded", False))
        self.skip_best = max(0, int(d.get("skip_best", 0)))
        w = d.get("weapon", "fist")
        self.weapon = w if (w in WEAPON_ORDER and self.has_weapon(w)) else "fist"
        self.cam_z = self.z + self.eye
        self.body.death = 0.0
        self._body_weapon = None
        self._sync_body_weapon()
