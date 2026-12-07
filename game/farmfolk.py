"""The people of the farm east of the fields (the user's wish), and their two horses.

Amara keeps the kitchen fire in the house; Bram, her husband, and Tiko, their son, are out in the garden
by day, getting the potatoes in: Bram digs them with his spade, Tiko kneels and gathers them. In the
evening the two sit at the table inside while she cooks; at night they sleep. They are dark-skinned,
friendly folk, but they do not know the ranger: the first time they meet him they are wary, and they
tell him their names only when he asks. Bess and Hob, the horses, stand in their stalls in the stable."""
import math

from . import voices
from .animals import Deer
from .items import make_item
from .mathutil import angle_diff, clamp, damp, heading_to, heading_vec
from .npc import Friend
from .stats import HORSE_MODELS

HOURS = dict(wake=6.0, work=7.0, home=19.0, sleep=22.0)


class FarmFolk(Friend):
    free = True                     # (they live far outside the valley's ring)
    walk_speed = 1.15
    label = "the stranger"          # what the ranger calls them before he knows their names
    works_outside = True

    def __init__(self, game, cid, x, y, yaw, look, name):
        super().__init__(game, cid, x, y, yaw, look=look, name=name, roam=0.0)
        self.farm = game.world.farm
        self.doing = None
        self.path = []
        self.away = False
        self.lying = False
        self.work_t = self.rng.uniform(0.0, 5.0)
        self._snap = True
        self.greeted = None

    # ------------------------------------------------------------------ who and where
    @property
    def known(self):
        return bool(self.game.flags.get("met_" + self.id + "_name"))

    def prompt(self, game):
        if self.away or self.lying:
            return None
        return "Talk to " + (self.name if self.known else self.label)

    def due(self):
        h = self.game.world.sky.hour
        if h >= HOURS["sleep"] or h < HOURS["wake"]:
            return "bed"
        if HOURS["work"] <= h < HOURS["home"] and self.works_outside:
            return "work"
        return "home"

    def spot(self, doing):
        """(x, y, z, yaw) of where this one is at an hour of `doing`."""
        raise NotImplementedError

    def route(self, frm, to):
        """The waypoints from one place of the day to the next (round the walls, through the doors)."""
        f = self.farm
        out = []
        inside = (f.door_in[0], f.door_in[1])
        door = (f.door[0], f.door[1])
        gate_out = f.garden_gate
        gate_in = (gate_out[0] + 1.8, gate_out[1])
        h = f.house
        corner = (h.x1 + 1.3, h.y0 - 1.5)                   # (round the house's south-east corner)
        if frm in ("home", "bed", None) and to == "work":
            out = [inside, door, corner, gate_out, gate_in]
        elif frm == "work" and to in ("home", "bed"):
            out = [gate_in, gate_out, corner, door, inside]
        if to == "bed":                                     # (to the bedside, or out to the stable: see _to_bed)
            return out + [self.bed_way()]
        x, y, _z, _yaw = self.spot(to)
        return out + [(x, y)]

    def bed_way(self):
        return self.farm.bedside

    # ------------------------------------------------------------------ putting them where they belong
    def snap(self):
        """Where this one should be right now (a new game, a loaded one, after the ranger has slept)."""
        self._snap = False
        want = self.due()
        self.doing = want
        self.path = []
        b = self.body
        b.action = None
        b.sit = 0.0
        b.lie = 0.0
        b.crouch = 0.0
        self.lying = False
        self.away = False
        self.node.show()
        x, y, z, yaw = self.spot(want)
        self.x, self.y, self.z, self.yaw = x, y, z, yaw
        self.speed = 0.0
        if want == "bed":
            self._to_bed()
        self._hands(want)
        self.place()

    def _to_bed(self):
        """Asleep: lying in the bed (Amara and Bram), or up in the loft (Tiko): not seen there."""
        self.away = True
        self.node.hide()

    def _hands(self, doing):
        pass

    def from_save(self, d):
        super().from_save(d)
        self._snap = True

    # ------------------------------------------------------------------ the day
    def think(self, dt):
        if self._snap:
            self.snap()
        want = self.due()
        b = self.body
        if self.away or self.lying:
            if want != "bed":
                self.snap()
            return
        if want != self.doing:
            self.path = self.route(self.doing, want)
            self.doing = want
            b.action = None
            b.sit = 0.0
            b.crouch = 0.0
            self._hands("walk")
        px, py, _pz = self.game.player.feet()
        if self.talking:
            b.crouch = damp(b.crouch, 0.0, 6.0, dt)        # (he gets up from his knees to talk)
            if b.sit < 0.5:
                self.face(px, py, dt, 220.0)
                self.settle(dt)
            turn = angle_diff(heading_to(px - self.x, py - self.y), self.yaw)
            b.look_h = damp(b.look_h, clamp(turn, -70.0, 70.0), 5.0, dt)
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
            return
        b.look_h = damp(b.look_h, 0.0, 4.0, dt)
        if self.path:
            tx, ty = self.path[0]
            if self.go(dt, tx, ty) < 0.4:
                self.path.pop(0)
            b.action = None
            return
        if want == "bed":
            self._to_bed()
            return
        x, y, z, yaw = self.spot(want)
        self.x, self.y = x, y
        self.settle(dt)
        self.yaw = yaw if abs(angle_diff(yaw, self.yaw)) < 1.0 else self.yaw + clamp(angle_diff(yaw, self.yaw), -200.0 * dt,
                                                                                         200.0 * dt)
        self.work_t += dt
        self._hands(want)
        self.at_work(dt, want)

    def sits(self):
        return False

    def at_work(self, dt, want):
        self.body.action = None

    def go(self, dt, tx, ty, speed=None):
        """(The camp's fire is far away: no need to go round it.)"""
        far = math.hypot(tx - self.x, ty - self.y)
        if far < 0.2:
            self.settle(dt)
            return far
        self.yaw = self.yaw + clamp(angle_diff(heading_to(tx - self.x, ty - self.y), self.yaw), -220.0 * dt, 220.0 * dt)
        sp = speed or self.walk_speed
        x0, y0 = self.x, self.y
        self.walk(dt, self.yaw, sp if far > 0.5 else min(sp, 0.6))
        moved = math.hypot(self.x - x0, self.y - y0)
        st = getattr(self, "stuck_t", 0.0)
        st = st + dt if moved < 0.3 * sp * dt else max(0.0, st - dt * 0.5)
        if st > 4.0:                                # (something stands in the way: he is put there)
            self.x, self.y = tx, ty
            self.z = self.game.world.physics.ground(tx, ty, self.z + 0.5)
            st = 0.0
        self.stuck_t = st
        return far

    # ------------------------------------------------------------------ talk
    def say(self, key):
        return voices.line(self.id, key)

    def back(self):
        self.greeted = voices.pick(self.id, "back", self.greeted)
        return self.say(self.greeted)

    def dialogue(self, game):
        f = game.flags
        if not f.get("met_" + self.id):
            f["met_" + self.id] = True
            return self.menu(game, self.say("met"))
        return self.menu(game, self.back())

    def name_told(self, game):
        game.flags["met_" + self.id + "_name"] = True


# ====================================================================== Amara
class Farmwife(FarmFolk):
    label = "the woman at the fire"
    works_outside = False
    size = 0.97

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="farmwife", name="Amara")
        self.ladle = make_item(game.gfx, "ladle")
        self.in_hands = None

    def spot(self, doing):
        f = self.farm
        if doing == "bed":
            return f.bed_spots[0]
        return f.cook_spot

    def _to_bed(self):
        self._lie_down()

    def _lie_down(self):
        x, y, z, yaw = self.farm.bed_spots[0]
        self.x, self.y, self.z, self.yaw = x, y, z, yaw
        self.lying = True
        self.body.lie = 1.0
        self.body.action = None
        self._hands("bed")
        self.place()

    def _hands(self, doing):
        what = "ladle" if doing in ("work", "home") else None
        if what == self.in_hands:
            return
        self.in_hands = what
        self.body.hold("r", self.ladle if what else None)

    def at_work(self, dt, want):
        b = self.body
        b.action = "cook"
        b.action_t = (self.work_t * 0.42) % 1.0
        fire = self.game.world.farm_fire                # (her pot hangs over it whenever she is at it)
        if fire.pot is None and fire.lit:
            fire.hang_pot("camp")

    def menu(self, game, text):
        f = game.flags

        def who():
            self.name_told(game)
            return self.menu(game, self.say("who"))

        def pot():
            return self.menu(game, self.say("pot"))

        def food():
            f["amara_food"] = True
            game.give("potato", 3)
            game.give("bread", 1)
            return self.menu(game, self.say("food"))

        def hair():
            f["amara_hair"] = True
            return self.menu(game, self.say("hair"))
        opts = []
        if not self.known:
            opts.append(("Who are you?", who))
        opts.append(("What are you cooking?", pot))
        if self.known and not f.get("amara_food"):
            opts.append(("Could you spare a little food?", food))
        if self.known and not f.get("amara_hair"):
            opts.append(("Your hair reaches nearly to the floor.", hair))
        return text, opts + [("Farewell.", None)]


# ====================================================================== Bram
class Farmer(FarmFolk):
    label = "the farmer"
    size = 1.03

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="farmer", name="Bram")
        self.spade = make_item(game.gfx, "spade")
        self.in_hands = None

    def spot(self, doing):
        f = self.farm
        if doing == "work":
            return f.dig_spot
        if doing == "bed":
            return f.bed_spots[1]
        return f.seats[1]

    def sits(self):
        return self.doing == "home" and not self.path

    def _to_bed(self):
        x, y, z, yaw = self.farm.bed_spots[1]
        self.x, self.y, self.z, self.yaw = x, y, z, yaw
        self.lying = True
        self.body.lie = 1.0
        self.body.action = None
        self._hands("bed")
        self.place()

    def _hands(self, doing):
        what = "spade" if doing in ("work", "walk") and (doing == "work" or self.doing == "work") else None
        if what == self.in_hands:
            return
        self.in_hands = what
        self.body.hold("r", self.spade if what else None, hpr=(0.0, -100.0, 0.0), pos=(0.0, 0.0, 0.0))

    def at_work(self, dt, want):
        b = self.body
        if want == "work":
            b.sit = 0.0
            b.action = "dig"
            b.action_t = (self.work_t / 3.2) % 1.0
        else:
            b.sit = damp(b.sit, 1.0, 6.0, dt)
            b.action = None

    def menu(self, game, text):
        def farm():
            self.name_told(game)
            return self.menu(game, self.say("farm"))

        def topic(key, flag=None):
            def f():
                if flag:
                    game.flags[flag] = True
                return self.menu(game, self.say(key))
            return f
        opts = []
        if not self.known:
            opts.append(("Is this your farm?", farm))
        opts.append(("What do you grow the hemp for?", topic("hemp")))
        opts.append(("Have you seen orcs out here?", topic("orcs")))
        if self.known:
            opts.append(("What lies in the mountains north of the pass?", topic("diggings", "diggings_told")))
            opts.append(("Whose are the horses in the stable?", topic("horses")))
        return text, opts + [("Farewell.", None)]


# ====================================================================== Tiko
class Farmboy(FarmFolk):
    label = "the boy"
    size = 0.92
    walk_speed = 1.3

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="farmboy", name="Tiko")

    def spot(self, doing):
        f = self.farm
        if doing == "work":
            return f.gather_spot
        if doing == "bed":
            x, y, z = f.loft
            return x, y, z, 0.0
        return f.seats[0]

    def sits(self):
        return self.doing == "home" and not self.path

    def route(self, frm, to):
        if to == "bed" and frm != "work":                   # out of the house and over to the stable, up to the loft
            f = self.farm
            return [(f.door_in[0], f.door_in[1]), (f.door[0], f.door[1]), f.stable_door]
        return super().route(frm, to)

    def at_work(self, dt, want):
        b = self.body
        if want == "work":
            b.sit = 0.0
            b.crouch = damp(b.crouch, 1.0, 4.0, dt)
            b.action = "gather"
            b.action_t = (self.work_t / 2.6) % 1.0
        else:
            b.crouch = 0.0
            b.sit = damp(b.sit, 1.0, 6.0, dt)
            b.action = None

    def menu(self, game, text):
        def who():
            self.name_told(game)
            return self.menu(game, self.say("who"))

        def topic(key):
            return lambda: self.menu(game, self.say(key))
        opts = []
        if not self.known:
            opts.append(("What is your name?", who))
        opts.append(("What are you doing?", topic("work")))
        opts.append(("Are there wolves around here?", topic("wolves")))
        if self.known:
            opts.append(("Where did you get that hat?", topic("hat")))
        return text, opts + [("Farewell.", None)]


# ====================================================================== the horses
class Horse(Deer):
    """One of the two farm horses: it stands in its stall, eats, swishes its tail and shifts its weight. It
    is the farmer's: no arrow is shot at it (it is not hit), and the ranger may stroke its neck."""
    kind = "horse"
    friendly = True
    spared = True
    free = True
    scale = 1.5
    radius = 0.6
    height = 2.3
    reach = 2.8
    corpse_time = 1e9

    def __init__(self, game, cid, x, y, yaw=0.0, model="horse_bay", name="Bess", about=""):
        self.model_key = model
        self.file_model = HORSE_MODELS.get(model)      # (drawn from models/horse_*.glb when it is there)
        super().__init__(game, cid, x, y, yaw, buck=False)
        self.name = name
        self.about = about
        self.node.setScale(self.scale)
        self.stand = (x, y, yaw)
        self.shift_t = self.rng.uniform(3.0, 9.0)

    def ray_hit(self, p0, d, length, pad=0.0):
        return None

    def take_damage(self, amount, attacker=None, origin=None, kind="melee", zone="body"):
        return 0.0

    def sense(self, dt):
        p = self.game.player
        self.threat_dist = math.hypot(p.x - self.x, p.y - self.y)

    def focus(self):
        fx, fy = heading_vec(self.yaw)
        return self.x + fx * 1.0, self.y + fy * 1.0, self.z + 1.9

    def prompt(self, game):
        return "Stroke the horse" if not game.flags.get("horse_" + self.id) else "Stroke " + self.name

    def interact(self, game):
        game.flags["horse_" + self.id] = True
        game.message(self.about)
        self.watch = 1.0

    def think(self, dt):
        self.state = "idle"
        x, y, yaw = self.stand
        self.x, self.y = x, y
        self.settle(dt)
        self.shift_t -= dt
        if self.shift_t <= 0.0:                     # (now and then it shifts a little, and settles again)
            self.shift_t = self.rng.uniform(5.0, 14.0)
            self.yaw = yaw + self.rng.uniform(-6.0, 6.0)
        self.heading = self.yaw

    def hit_shapes(self):
        return []

    def from_save(self, d):
        super().from_save(d)
        x, y, yaw = self.stand
        self.x, self.y, self.yaw = x, y, yaw
        self.alive = True
        self.place()


def spawn(creatures):
    """The farm's people and horses (called last of all: the older ones keep their ids)."""
    game = creatures.game
    farm = game.world.farm
    x, y, z, yaw = farm.cook_spot
    creatures.add(Farmwife(game, "amara", x, y, yaw))
    x, y, z, yaw = farm.dig_spot
    creatures.add(Farmer(game, "bram", x, y, yaw))
    x, y, z, yaw = farm.gather_spot
    creatures.add(Farmboy(game, "tiko", x, y, yaw))
    (ax, ay), (bx, by) = farm.stalls
    creatures.add(Horse(game, "horse_bess", ax, ay, 0.0, "horse_bay", "Bess",
                        "You stroke Bess's neck. The brown mare turns her head and blows warm air on your hand."))
    creatures.add(Horse(game, "horse_hob", bx, by, 0.0, "horse_grey", "Hob",
                        "You stroke Hob's neck. The old grey shifts his weight and goes on chewing, unimpressed."))
