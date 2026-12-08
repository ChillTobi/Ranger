"""Sammy, the camp's dog (the user's wish): black, beige from the belly up to the mouth, his ears standing up.

He belongs to the camp: he sniffs his way about it, lies down next to Oswin's stump (more often, and for
longer, in the evening; at night by the door of Oswin's tent), and now and then sits down and pants. When
the ranger comes back to the camp after a while away he runs to meet him, wagging, with a bark. The ranger
can pet him, and throw his stick for him: he barks, races after it and brings it back to the ranger's
feet, and sits there panting, waiting for the next throw.

Nothing harms him (an arrow passes him by), and he does not run from noise or fire."""
import math

from . import config as cfg
from .beasts import DOG_BODY, DOG_SKEL, Beast, Wolf
from .filebody import FileBody
from .items import make_item
from .mathutil import clamp, damp, heading_to, heading_vec, turn_towards
from .stats import DOG, DOG_MODEL, OSWIN

def _ground(game, x, y):
    """The ground (or the low thing on it) at (x, y)."""
    return game.world.physics.ground(x, y, game.world.terrain.height(x, y) + 0.3)


PETTING = (
    "You scratch Sammy behind his ears. His tail thumps on the ground.",
    "You run your hand over Sammy's black back. He leans his whole weight against your leg.",
    "Sammy pushes his nose into your hand until you rub his beige chest. His back leg kicks.",
    "You ruffle Sammy's ears. He gives your wrist a quick lick and grins up at you.",
    "Sammy rolls half over so you can scratch his belly, his tongue hanging out of the side of his mouth.",
)


class DogStick:
    """Sammy's stick: it lies about the camp, the ranger throws it, Sammy carries it back in his mouth."""
    reach = 2.4

    def __init__(self, game, dog, x, y):
        self.game = game
        self.dog = dog
        self.node = make_item(game.gfx, "dog_stick", game.gfx.render)
        self.state = "ground"           # ground, flying, mouth
        self.x, self.y = x, y
        self.z = _ground(game, x, y)
        self.vel = (0.0, 0.0, 0.0)
        self.spin = 0.0
        self.lost = False               # it came down in the water, or somewhere Sammy cannot go
        self.h = 37.0
        self.lay()

    # (for the camera's choice of what is looked at: see app._interaction)
    def focus(self):
        return self.x, self.y, self.z + 0.03

    def prompt(self, game):
        if self.state != "ground" or self.dog.busy():
            return None
        return "Throw the stick for Sammy"

    def interact(self, game):
        if self.state != "ground" or self.dog.busy():
            return
        p = game.player
        ex, ey, ez = p.eye_pos()
        fx, fy, fz = p.forward()
        # thrown with an easy swing: a little up, whatever the ranger looks at
        hx, hy = heading_vec(p.yaw)
        up = clamp(math.degrees(math.asin(clamp(fz, -1.0, 1.0))), DOG["throw_pitch"][0], DOG["throw_pitch"][1])
        c, s = math.cos(math.radians(up)), math.sin(math.radians(up))
        v = DOG["throw_speed"]
        self.state = "flying"
        self.lost = False
        self.x, self.y, self.z = ex + hx * 0.5, ey + hy * 0.5, ez - 0.25
        self.vel = (hx * c * v, hy * c * v, s * v)
        self.h = p.yaw + 90.0
        self.node.reparentTo(game.gfx.render)
        game.sound.play("swing_light", 0.9, pitch=0.9)
        p.view.punch(0.3)
        self.dog.thrown(self)

    def lay(self):
        self.node.reparentTo(self.game.gfx.render)
        self.node.setPos(self.x, self.y, self.z)
        self.node.setHpr(self.h, 0.0, 0.0)

    def update(self, dt):
        if self.state != "flying":
            return
        game = self.game
        vx, vy, vz = self.vel
        vz -= 9.81 * dt
        self.vel = (vx, vy, vz)
        self.x += vx * dt
        self.y += vy * dt
        self.z += vz * dt
        self.spin = (self.spin + dt * 900.0) % 360.0
        g = game.world.physics.ground(self.x, self.y, self.z + 1.0)
        if self.z <= g:
            self.z = g
            self.state = "ground"
            ter = game.world.terrain
            if ter.height(self.x, self.y) < cfg.WATER_LEVEL - 0.05:
                self.z = cfg.WATER_LEVEL + 0.005
                game.effects.burst("splash", (self.x, self.y, self.z), (0.0, 0.0, 1.0), 0.4)
                game.sound.play("splash", 0.4, (self.x, self.y, self.z), 1.4)
                self.lost = True
            else:
                game.sound.play("hit_ground", 0.5, (self.x, self.y, self.z), 1.3)
                self.lost = self.dog.blocked(self.x, self.y)
            self.lay()
            return
        self.node.setPos(self.x, self.y, self.z)
        self.node.setHpr(self.h, 0.0, self.spin)

    def to_mouth(self, dog):
        self.state = "mouth"
        self.node.reparentTo(dog.node)
        self.node.setHpr(0.0, 0.0, 0.0)

    def drop(self, x, y, h):
        self.state = "ground"
        self.x, self.y = x, y
        self.z = _ground(self.game, x, y)
        self.h = h
        self.lost = False
        self.lay()

    def to_save(self):
        return [self.x, self.y, self.h]


class Dog(FileBody, Beast):
    kind = "dog"
    name = "Sammy"
    model = "wolf"                      # (built from code like a wolf if models/sammy.glb is missing)
    file_spec = DOG_MODEL
    skeleton = DOG_SKEL
    body = DOG_BODY
    friendly = True
    spared = True
    shy = False                         # he does not bolt at a noise
    radius = 0.24
    height = 0.70
    max_health = 100.0
    walk_speed = DOG["walk"]
    flee_speed = DOG["run"]
    turn_rate = 300.0
    reach = 2.4
    corpse_time = 1e9
    walk_ref = 1.1
    run_from, run_full = 3.0, 6.0
    swing_walk, swing_run = 24.0, 46.0
    around = Wolf.around                # (he goes round the tents, the trees and the rocks like a wolf)

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.loot = []
        self.side = 1.0
        self.state = "idle"
        self.timer = 2.0
        self.goal = None                # (x, y) he is going to
        self.pant_t = 0.0
        self.sniff_t = 0.0
        self.panting = 0.0              # seconds he still pants
        self.bark_t = self.rng.uniform(30.0, 90.0)
        self.away_t = 0.0               # how long the ranger has been away from the camp
        self.pet_i = -1
        self.use_file_body()
        camp = game.world.camp
        fx, fy, _fz = camp.fire_pos
        sx, sy = self._near_free(fx + 2.6, fy - 1.6)
        self.stick = DogStick(game, self, sx, sy)

    # ------------------------------------------------------------------ nothing harms him
    def ray_hit(self, p0, d, length, pad=0.0):
        return None

    def take_damage(self, amount, attacker=None, origin=None, kind="melee", zone="body"):
        return 0.0

    def hit_shapes(self):
        return []

    def flee_from(self, x, y, strength=1.0):
        if self.state not in ("fetch", "bring"):
            self.bark()

    def startle(self, x, y):
        self.flee_from(x, y)

    def panic(self, seconds, origin):
        pass

    def sense(self, dt):
        p = self.game.player
        self.threat_dist = math.hypot(p.x - self.x, p.y - self.y)

    # ------------------------------------------------------------------ the ranger and Sammy
    def focus(self):
        fx, fy = heading_vec(self.yaw)
        return self.x + fx * 0.25, self.y + fy * 0.25, self.z + 0.55 - 0.25 * self._lie

    def prompt(self, game):
        return "Pet Sammy" if game.flags.get("sammy_met") else "Pet the dog"

    def interact(self, game):
        f = game.flags
        if not f.get("sammy_met"):
            f["sammy_met"] = True
            game.message("The black dog sniffs your hand, then pushes his head under it. A beige chest, a beige "
                         "chin, ears that stand straight up. \"That's Sammy,\" Oswin calls from his stump. "
                         "\"He'll want you to throw his stick, now. All day, if you let him.\"")
        else:
            n = len(PETTING)
            self.pet_i = (self.pet_i + 1 + self.rng.randrange(n - 1)) % n
            game.message(PETTING[self.pet_i])
        if self.state in ("fetch", "bring"):
            return
        self.state = "petted"
        self.timer = DOG["petted"]
        self.panting = max(self.panting, DOG["petted"])

    def busy(self):
        return self.state in ("fetch", "bring") or self.stick.state != "ground"

    def thrown(self, stick):
        self.state = "fetch"
        self.timer = DOG["react"]           # (a moment to see where it goes)
        self.lie = self.sit = self.head_low = 0.0
        self.wag = 1.0
        self.bark()

    def bark(self):
        fx, fy = heading_vec(self.yaw)
        self.game.sound.play("bark", 1.0, (self.x + fx * 0.5, self.y + fy * 0.5, self.z + 0.6))
        self.bark_t = self.rng.uniform(40.0, 120.0)
        self.bark_open = 0.45                   # (the mouth opens with the bark)

    # ------------------------------------------------------------------ places
    def _near_free(self, x, y):
        """(x, y), or the nearest free place round it."""
        for r in (0.0, 0.6, 1.2, 1.8):
            for k in range(8 if r else 1):
                a = k * math.tau / 8.0
                px, py = x + math.cos(a) * r, y + math.sin(a) * r
                if not self.blocked(px, py) and not self._solid(px, py):
                    return px, py
        return x, y

    def _solid(self, x, y):
        """A tent, a stump, a rock, the fire: something he cannot lie in."""
        fx, fy, _ = self.game.world.camp.fire_pos
        if (x - fx) ** 2 + (y - fy) ** 2 < 1.4 ** 2:
            return True
        for c in self.game.world.physics.nearby(x, y, 0.8):
            if c.top > self.z + 0.25 and (c.x - x) ** 2 + (c.y - y) ** 2 < (c.r + self.radius) ** 2:
                return True
        return False

    def lie_spot(self):
        """Next to Oswin: beside his stump while he sits there, by his tent's door while he sleeps.
        (x, y, yaw)"""
        camp = self.game.world.camp
        oswin = self.game.creatures.by_id.get("oswin")
        if oswin is not None and (oswin.away or getattr(oswin, "where", "seat") in ("bed", "to_bed")):
            dx, dy, _dz = camp.tent2_door
            tx, ty = camp.tent2_pos[0], camp.tent2_pos[1]
            x, y = self._near_free(dx + (dx - tx) * 0.15, dy + (dy - ty) * 0.15)
            return x, y, heading_to(dx - tx, dy - ty) + 70.0
        sx, sy, _sz, yaw = camp.stump_seat
        hx, hy = heading_vec(yaw)
        for side in (1.0, -1.0):
            x, y = sx + hy * 0.85 * side - hx * 0.1, sy - hx * 0.85 * side - hy * 0.1
            if not self.blocked(x, y) and not self._solid(x, y):
                return x, y, yaw + 15.0 * side
        x, y = self._near_free(sx - hx * 1.0, sy - hy * 1.0)
        return x, y, yaw

    def smells(self):
        """The places in the camp that smell of something: round the fire, where the food is cooked, the
        tents' doors, the log and the stump people sit on, the ranger's bed. (x, y)"""
        camp = self.game.world.camp
        fx, fy, _ = camp.fire_pos
        out = [(fx + math.cos(a) * 1.6, fy + math.sin(a) * 1.6) for a in (0.4, 2.5, 4.4)]
        for name in ("cook_spot", "log_seat", "stump_seat", "tent2_door", "tent3_door", "bed_pos"):
            p = getattr(camp, name, None)
            if p is not None:
                out.append((p[0], p[1]))
        return out

    def sniff_spot(self):
        """Most often one of the camp's smells (a step or so beside it), else anywhere about the camp."""
        if self.rng.random() < 0.65:
            spots = self.smells()
            far = [p for p in spots if math.hypot(p[0] - self.x, p[1] - self.y) > 2.0] or spots
            for _ in range(4):
                x, y = far[self.rng.randrange(len(far))]
                a = self.rng.uniform(0.0, math.tau)
                x, y = self._near_free(x + math.cos(a) * 0.7, y + math.sin(a) * 0.7)
                if not self.blocked(x, y) and not self._solid(x, y):
                    return x, y
        cx, cy, _ = self.game.world.camp.fire_pos
        for _ in range(10):
            a = self.rng.uniform(0.0, math.tau)
            r = self.rng.uniform(3.0, DOG["camp"])
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            if not self.blocked(x, y) and not self._solid(x, y):
                return x, y
        return self.lie_spot()[:2]

    # ------------------------------------------------------------------ moving
    def go_to(self, dt, x, y, speed, near=0.4):
        """A step towards (x, y); True when he is there."""
        d = math.hypot(x - self.x, y - self.y)
        if d < near:
            self.settle(dt)
            return True
        self.heading = self.around(heading_to(x - self.x, y - self.y), speed)
        self.yaw = self._turn(self.heading, dt, speed)
        self.walk(dt, self.yaw, min(speed, 0.5 + d * 2.0))
        return False

    def _turn(self, h, dt, speed):
        return turn_towards(self.yaw, h, self.turn_rate * dt * (1.0 + speed * 0.25))

    def evening(self):
        h = self.game.world.sky.hour
        return h >= DOG["evening"] or h < OSWIN["wake"]

    # ------------------------------------------------------------------ the mind
    def think(self, dt):
        game = self.game
        p = game.player
        px, py, _pz = p.feet()
        self.timer -= dt
        self.stick.update(dt)
        self._pant(dt)
        self._carry()
        # the ranger back in the camp after a while away: Sammy runs to meet him
        cx, cy, _ = game.world.camp.fire_pos
        home = math.hypot(px - cx, py - cy) < DOG["camp"] + 6.0
        if not home:
            self.away_t += dt
        else:
            if self.away_t > DOG["greet_after"] and self.state not in ("fetch", "bring"):
                self.state = "greet"
                self.timer = 12.0
                self.lie = self.sit = self.head_low = 0.0
                self.bark()
            self.away_t = 0.0
        st = self.state
        d = self.threat_dist
        if st == "fetch":
            self.wag = 1.0
            if self.timer > 0.0:
                self.face(self.stick.x, self.stick.y, dt, 400.0)
                self.settle(dt)
                return
            s = self.stick
            if s.state == "ground" and s.lost:
                # in the water, or where he cannot go: as near as he can, a bark, and back with another one
                if self.go_to(dt, s.x, s.y, DOG["run"], 2.5) or self.timer < -8.0 or self.blocked_ahead():
                    self.bark()
                    s.state = "mouth"
                    s.to_mouth(self)
                    self.state = "bring"
                    self.timer = 40.0
                    game.message("Sammy cannot get to the stick. He barks at it, then trots off and comes back "
                                 "with another.")
                return
            if self.go_to(dt, s.x, s.y, DOG["run"], 0.45) and s.state == "ground":
                s.to_mouth(self)
                self.state = "bring"
                self.timer = 40.0
            elif self.timer < -25.0 and s.state == "ground":
                s.to_mouth(self)                # (stuck somewhere: he has it all the same)
                self.state = "bring"
                self.timer = 40.0
            return
        if st == "bring":
            self.wag = 1.0
            if d > 40.0 or self.timer <= 0.0:   # the ranger has gone: he drops it by the fire
                x, y = self._near_free(cx + 2.6, cy - 1.6)
                self.stick.drop(x, y, self.yaw + 90.0)
                self.state = "idle"
                self.timer = 2.0
                return
            # right up to the ranger (the user's wish): from the side he comes from to just before his feet,
            # then he turns his face up to him and lays the stick down at his feet
            ux, uy = self.x - px, self.y - py
            n = math.hypot(ux, uy) or 1.0
            ux, uy = ux / n, uy / n
            if getattr(self, "give_t", 0.0) <= 0.0 and d > DOG["give"] * 0.8:
                if not self.go_to(dt, px + ux * DOG["give"], py + uy * DOG["give"], DOG["run"] * 0.75, 0.2):
                    return
            elif d > DOG["give"] + 0.6:                     # (the ranger stepped away: after him again)
                self.give_t = 0.0
                return
            self.settle(dt)
            self.face(px, py, dt, 400.0)
            self.give_t = getattr(self, "give_t", 0.0) + dt
            if self.give_t >= 0.35:
                self.stick.drop(px + ux * 0.38, py + uy * 0.38, self.yaw + 90.0)
                self.give_t = 0.0
                self.state = "wait"
                self.timer = self.rng.uniform(*DOG["wait"])
                self.panting = self.timer
            return
        if st == "greet":
            self.wag = 1.0
            if self.go_to(dt, px, py, DOG["run"] * 0.7, 1.4) or self.timer <= 0.0:
                self.state = "wait"
                self.timer = 4.0
                self.panting = 4.0
            return
        if st in ("wait", "petted"):
            self.sit = 1.0
            self.lie = self.head_low = 0.0
            self.wag = 1.0 if st == "petted" or self.stick.state == "ground" and d < 4.0 else 0.4
            self.face(px, py, dt, 220.0)
            self.settle(dt)
            if self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(1.0, 3.0)
            return
        self.wag = damp(self.wag, 0.15 if d < 5.0 else 0.0, 1.5, dt)
        if st == "to_lie":
            self.sit = self.lie = self.head_low = 0.0
            x, y, yaw = self.lie_spot()
            if self.go_to(dt, x, y, self.walk_speed, 0.3) or self.timer <= 0.0:
                self.state = "lie"
                self.goal = yaw
                lo, hi = DOG["lie_evening"] if self.evening() else DOG["lie"]
                self.timer = self.rng.uniform(lo, hi)
            return
        if st == "lie":
            self.lie = 1.0
            self.sit = self.head_low = 0.0
            self.yaw = self._turn(self.goal if self.goal is not None else self.yaw, dt, 0.0)
            self.settle(dt)
            if d < 3.0:                         # (he lifts his head to look at the ranger)
                self.alert = damp(self.alert, 1.0, 2.0, dt)
            else:
                self.alert = damp(self.alert, 0.0, 1.0, dt)
            if self.timer <= 0.0 and not self._night():
                self.state = "idle"
                self.timer = 1.0
            return
        self.alert = 0.0
        if st == "sniff_go":
            self.lie = self.sit = 0.0
            # trotting on with his nose down now and then, as a smell takes him
            self.head_low = 0.55 if math.sin(self.anim_time * 0.9) > 0.35 else 0.0
            self.wag = damp(self.wag, 0.3, 1.0, dt)
            x, y = self.goal
            if self.go_to(dt, x, y, self.walk_speed, 0.5) or self.timer <= 0.0:
                self.state = "sniff"
                self.timer = self.rng.uniform(*DOG["sniff"])
            return
        if st == "sniff":
            self.head_low = 1.0
            self.lie = self.sit = 0.0
            self.wag = damp(self.wag, 0.45, 1.0, dt)
            self.sniff_t -= dt
            if self.sniff_t <= 0.0:
                self.sniff_t = self.rng.uniform(1.0, 2.2)
                fx, fy = heading_vec(self.yaw)
                self.game.sound.play("sniff", 1.0, (self.x + fx * 0.6, self.y + fy * 0.6, self.z + 0.2))
            # nose on the ground, a slow step now and then
            if int(self.timer * 1.3) % 3 == 0:
                self.walk(dt, self.yaw + 25.0 * math.sin(self.anim_time * 0.7), 0.35)
            else:
                self.settle(dt)
            if self.timer <= 0.0:
                self.head_low = 0.0
                if self.rng.random() < 0.75:    # on to the next smell: close by, or across the camp
                    self.state = "sniff_go"
                    a = self.rng.uniform(0.0, math.tau)
                    r = self.rng.uniform(1.2, 3.5)
                    gx, gy = self.x + math.cos(a) * r, self.y + math.sin(a) * r
                    near = self.rng.random() < 0.5 and not self.blocked(gx, gy) and not self._solid(gx, gy)
                    self.goal = (gx, gy) if near else self.sniff_spot()
                    self.timer = 15.0
                else:
                    self.state = "idle"
                    self.timer = self.rng.uniform(0.5, 2.0)
                if self.rng.random() < 0.12:
                    self.bark()
            return
        if st == "sit":
            self.sit = 1.0
            self.lie = self.head_low = 0.0
            self.settle(dt)
            if self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(0.5, 2.0)
            return
        # idle: stand a moment, look about, then something else
        self.lie = self.sit = self.head_low = 0.0
        self.settle(dt)
        if self.timer > 0.0:
            return
        r = self.rng.random()
        if self._night():
            want = "lie"
        elif self.evening():
            want = "lie" if r < 0.6 else ("sit" if r < 0.78 else "sniff")
        else:
            want = "lie" if r < 0.15 else ("sit" if r < 0.33 else "sniff")
        if want == "lie":
            self.state = "to_lie"
            self.timer = 40.0
        elif want == "sit":
            self.state = "sit"
            self.timer = self.rng.uniform(*DOG["sit"])
            self.panting = self.timer
        else:
            self.state = "sniff_go"
            self.goal = self.sniff_spot()
            self.timer = 30.0
            self.sniff_t = 0.3

    def _night(self):
        oswin = self.game.creatures.by_id.get("oswin")
        return oswin is not None and (oswin.away or getattr(oswin, "where", "seat") in ("bed", "to_bed"))

    def blocked_ahead(self):
        fx, fy = heading_vec(self.yaw)
        return self.blocked(self.x + fx * 0.8, self.y + fy * 0.8)

    def _pant(self, dt):
        """Panting: quick breaths with his mouth open (after a run, sitting in the warmth)."""
        self.panting = max(0.0, self.panting - dt)
        self.bark_t -= dt
        # the mouth: wide for a bark, half open while he pants (and the stick in it: shut on it)
        self.bark_open = max(0.0, getattr(self, "bark_open", 0.0) - dt)
        if self.stick.state == "mouth":
            self.gape = 0.12
        elif self.bark_open > 0.0:
            self.gape = 0.85 * math.sin(math.pi * (0.45 - self.bark_open) / 0.45)
        elif self.panting > 0.0 and self._lie < 0.5:
            self.gape = 0.50 + 0.10 * math.sin(self.anim_time * math.tau * 2.4)
        else:
            self.gape = 0.0
        if self.panting > 0.0 and self._lie < 0.5:
            self.pant_t -= dt
            if self.pant_t <= 0.0:
                self.pant_t = DOG["pant_every"]
                fx, fy = heading_vec(self.yaw)
                self.game.sound.play("pant", 1.0, (self.x + fx * 0.5, self.y + fy * 0.5, self.z + 0.55))
        else:
            self.pant_t = 0.0

    def _carry(self):
        """The stick in his mouth, across it."""
        if self.stick.state != "mouth":
            return
        fm = getattr(self, "fm", None)
        b = self.body
        ny, nz = b["head"][-1][0], b["head"][-1][1]
        mouth = (0.0, ny - 0.035, nz - 0.03)
        if fm is not None and getattr(self, "_mats", None) is not None:
            hj = fm.map["head"][1]              # the head joint itself ([0] is every joint below it)
            m = self._mats[hj]
            x = m[0, 0] * mouth[0] + m[0, 1] * mouth[1] + m[0, 2] * mouth[2] + m[0, 3]
            y = m[1, 0] * mouth[0] + m[1, 1] * mouth[1] + m[1, 2] * mouth[2] + m[1, 3]
            z = m[2, 0] * mouth[0] + m[2, 1] * mouth[1] + m[2, 2] * mouth[2] + m[2, 3]
            mouth = (x, y, z)
        self.stick.node.setPos(mouth[0], mouth[1], mouth[2] - 0.01)

    def destroy(self):
        self.stick.node.removeNode()
        super().destroy()

    # ------------------------------------------------------------------ saving
    def to_save(self):
        d = super().to_save()
        d["stick"] = self.stick.to_save()
        return d

    def from_save(self, d):
        super().from_save(d)
        self.state = "idle"
        self.timer = 1.0
        self.sit = self.wag = self.panting = 0.0
        st = d.get("stick")
        if st and len(st) >= 3:
            self.stick.drop(float(st[0]), float(st[1]), float(st[2]))
        elif self.stick.state != "ground":
            self.stick.drop(self.x + 0.6, self.y, 0.0)


def spawn(creatures):
    """Sammy, beside Oswin's stump (last of all: the older ones keep their ids)."""
    game = creatures.game
    sx, sy, _sz, yaw = game.world.camp.stump_seat
    hx, hy = heading_vec(yaw)
    dog = Dog(game, "sammy", sx + hy * 0.85, sy - hx * 0.85, yaw)
    x, y, yaw = dog.lie_spot()
    dog.x, dog.y, dog.yaw = x, y, yaw
    dog.z = _ground(game, x, y)
    dog.state = "lie"
    dog.goal = yaw
    dog.lie = dog._lie = 1.0
    dog.timer = 20.0
    dog.place()
    creatures.add(dog)
    creatures.dog = dog
