"""Ducks on the lake. A small flock swims about and dips for food. When the ranger comes too near it
gets up with a clatter of wings, flies over the water to a place far from him and comes down there.
A duck that is shot falls, floats, and drifts to the shore, where it can be reached without swimming."""
import math

from . import animals
from . import config as cfg
from .animals import Animal, _c, _set
from .mathutil import angle_diff, clamp, damp, ease_in_out, heading_to, heading_vec, lerp, turn_towards, wrap_angle
from .meshgen import Mesh, ellipsoid, tube
from .skeleton import Skeleton
from .stats import ANIMALS, DUCK

# +Y is forward; the middle of the body is the origin (it floats a little above the water line)
DUCK_JOINTS = [
    ("body", None, (0.0, 0.0, 0.0)),
    ("neck", "body", (0.0, 0.118, 0.032)),
    ("head", "neck", (0.0, 0.156, 0.150)),
    ("tail", "body", (0.0, -0.165, 0.030)),
    ("wl1", "body", (-0.055, 0.045, 0.048)),
    ("wl2", "wl1", (-0.225, 0.045, 0.048)),
    ("wr1", "body", (0.055, 0.045, 0.048)),
    ("wr2", "wr1", (0.225, 0.045, 0.048)),
    ("leg_l", "body", (-0.040, -0.030, -0.048)),
    ("leg_r", "body", (0.040, -0.030, -0.048)),
]
DUCK_SKEL = Skeleton(DUCK_JOINTS)
DJ = DUCK_SKEL.index
FLOAT = 0.030                   # the middle of a swimming duck's body lies this far above the water
STAND = 0.118                   # and this far above the ground it stands on
BLUE = (0.16, 0.26, 0.60)
WHITE = (0.93, 0.92, 0.88)
ORANGE = (0.86, 0.48, 0.12)


def build_duck(drake, flying):
    """A mallard: the drake grey with a green head and a brown breast, the duck brown all over.
    Swimming, the wings lie folded on its flanks; flying, they are spread (two meshes)."""
    if drake:
        back, breast, flank, head_c, bill_c, rump = ((0.45, 0.42, 0.39), (0.37, 0.21, 0.15), (0.76, 0.75, 0.72),
                                                     (0.06, 0.30, 0.18), (0.86, 0.76, 0.20), (0.09, 0.09, 0.10))
    else:
        back, breast, flank, head_c, bill_c, rump = ((0.40, 0.30, 0.20), (0.54, 0.42, 0.28), (0.57, 0.45, 0.31),
                                                     (0.52, 0.41, 0.28), (0.70, 0.45, 0.16), (0.36, 0.27, 0.18))
    m = Mesh()
    fx = (1.0, 0.0, 0.0)
    body = tube([(0, -0.200, 0.040), (0, -0.150, 0.018), (0, -0.060, 0.0), (0, 0.040, 0.0), (0, 0.120, 0.012),
                 (0, 0.165, 0.030)],
                [(0.012, 0.010), (0.050, 0.040), (0.082, 0.068), (0.086, 0.072), (0.066, 0.062), (0.034, 0.038)],
                segs=10, cap_start=True, cap_end=True, color=_c(flank), frame_x=fx)
    body.col[body.nrm[:, 2] > 0.45, :3] = back
    body.col[body.pos[:, 1] > 0.085, :3] = breast
    body.col[body.pos[:, 1] < -0.125, :3] = rump
    body.set_skin(DJ["body"])
    m.add_mesh(body)
    ring = [_c(breast), _c(WHITE), _c(head_c)] if drake else [_c(breast), _c(head_c), _c(head_c)]
    neck = tube([(0, 0.128, 0.030), (0, 0.152, 0.095), (0, 0.160, 0.152)], [0.038, 0.027, 0.025], segs=8,
                ring_colors=ring, frame_x=fx)
    neck.set_skin(DJ["neck"])
    m.add_mesh(neck)
    head = ellipsoid(0.032, 0.041, 0.032, 8, 6, _c(head_c), (0.0, 0.172, 0.170))
    head.add_mesh(tube([(0, 0.200, 0.164), (0, 0.240, 0.158), (0, 0.268, 0.154)], [(0.018, 0.011), (0.017, 0.007), (0.012, 0.004)],
                       segs=6, cap_end=True, color=_c(bill_c), frame_x=fx))
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.006, 0.006, 0.006, 5, 4, (0.03, 0.03, 0.03, 1.0), (s * 0.027, 0.186, 0.180)))
    head.set_skin(DJ["head"])
    m.add_mesh(head)
    tail = tube([(0, -0.160, 0.030), (0, -0.215, 0.048), (0, -0.248, 0.060)], [(0.042, 0.013), (0.030, 0.008), (0.012, 0.004)],
                segs=6, cap_end=True, color=_c(WHITE if drake else back), frame_x=fx)
    tail.set_skin(DJ["tail"])
    m.add_mesh(tail)
    for s, j in ((-1.0, DJ["leg_l"]), (1.0, DJ["leg_r"])):
        leg = tube([(s * 0.040, -0.030, -0.040), (s * 0.040, -0.026, -0.108)], [0.010, 0.008], segs=5, color=_c(ORANGE))
        foot = Mesh()
        foot.add([(s * 0.040, -0.040, -0.114), (s * 0.040 - 0.032, 0.036, -0.116), (s * 0.040 + 0.032, 0.036, -0.116)],
                 (0.0, 0.0, 1.0), None, [(0, 2, 1)], _c(ORANGE))
        foot.double_sided()
        leg.add_mesh(foot)
        leg.set_skin(j)
        m.add_mesh(leg)
    if not flying:
        for s in (-1.0, 1.0):
            wing = ellipsoid(0.024, 0.128, 0.052, 8, 6, _c(back, 0.88), (s * 0.072, -0.040, 0.024))
            y, z = wing.pos[:, 1], wing.pos[:, 2]
            wing.col[(y < -0.060) & (y > -0.115) & (z < 0.030), :3] = BLUE        # the blue patch on the wing
            wing.col[y < -0.125, :3] = np_scale(back, 0.55)
            wing.set_skin(DJ["body"])
            m.add_mesh(wing)
        return m
    for s, j1, j2 in ((1.0, DJ["wr1"], DJ["wr2"]), (-1.0, DJ["wl1"], DJ["wl2"])):
        w = Mesh()
        z = 0.048
        pts = [(0.050, 0.088), (0.225, 0.082), (0.225, -0.058), (0.050, -0.078),       # the arm
               (0.360, 0.046), (0.405, -0.006), (0.300, -0.052)]                        # the hand
        tri = [(0, 3, 2), (0, 2, 1), (1, 2, 6), (1, 6, 4), (4, 6, 5)]
        dark = np_scale(back, 0.62)
        col = [_c(back), _c(back), _c(BLUE), _c(BLUE), _c(dark), _c(dark), _c(WHITE)]
        if s < 0:
            tri = [(a, c, b) for a, b, c in tri]
        w.add([(x * s, y, z) for x, y in pts], (0.0, 0.0, 1.0), None, tri, col)
        w.double_sided()
        x = abs(w.pos[:, 0])
        w.skin[:, 0] = j2
        w.skin[:, 1] = j1
        w.skin[:, 2] = ((x - 0.200) / 0.05).clip(0.0, 1.0)
        m.add_mesh(w)
    return m


def np_scale(rgb, k):
    return (rgb[0] * k, rgb[1] * k, rgb[2] * k)


for _name, _drake in (("drake", True), ("hen", False)):
    animals.MODELS[_name] = lambda d=_drake: build_duck(d, False)
    animals.MODELS[_name + "_fly"] = lambda d=_drake: build_duck(d, True)


class Flock:
    """What the ducks of the lake have in common: the places on the water where they come down, and
    the one they are all making for when they are in the air."""

    def __init__(self, game):
        self.game = game
        ter = game.world.terrain
        cx, cy = cfg.LAKE_CENTER
        wl = cfg.WATER_LEVEL
        self.spots = []
        for r in (0.0, 9.0, 18.0, 27.0, 36.0, 45.0):
            for k in range(1 if r == 0.0 else 10):
                a = k * math.tau / 10.0 + r * 0.07
                x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
                if all(ter.height(x + dx, y + dy) < wl - 0.3
                       for dx, dy in ((0.0, 0.0), (5.0, 0.0), (-5.0, 0.0), (0.0, 5.0), (0.0, -5.0))):
                    self.spots.append((x, y))
        if not self.spots:
            self.spots.append((cx, cy))
        # they are at home at the far end of the lake, away from the herb woman's shore and the paths
        self.home = max(self.spots, key=lambda s: math.hypot(s[0] - 21.0, s[1] + 27.0) - 0.4 * math.hypot(s[0] - cx, s[1] - cy))
        self.goal = None
        self.goal_until = -1.0

    def landing(self, px, py, least):
        """The place on the water that is furthest from the ranger (who is at px, py), if it is at
        least `least` metres from him. The whole flock makes for the same one."""
        game = self.game
        if self.goal is not None and game.clock < self.goal_until and math.hypot(self.goal[0] - px, self.goal[1] - py) >= least:
            return self.goal
        best = max(self.spots, key=lambda s: math.hypot(s[0] - px, s[1] - py))
        self.goal = best if math.hypot(best[0] - px, best[1] - py) >= least else None
        self.goal_until = game.clock + 4.0
        return self.goal


class Duck(Animal):
    kind = "duck"
    name = "Duck"
    skeleton = DUCK_SKEL
    radius = 0.16
    height = 0.30
    max_health = ANIMALS["duck"]["health"]
    sense_base = DUCK["sense"]
    sense_speed = DUCK["sense_speed"]
    turn_rate = 120.0
    reach = 2.6
    respawn_time = 240.0
    corpse_time = 420.0

    def __init__(self, game, cid, x, y, yaw=0.0, drake=False, flock=None, slot=0):
        self.model = "drake" if drake else "hen"
        self.drake = drake
        self.flock = flock
        self.slot = slot
        super().__init__(game, cid, x, y, yaw)
        self.geom_fly = self.node.attachNewNode(animals._node(self.model + "_fly"))
        self.geom_fly.hide()
        self.wings_out = False
        self.name = "Drake" if drake else "Duck"
        self.loot = list(ANIMALS["duck"]["loot"])
        self.state = "swim"
        self.z = cfg.WATER_LEVEL if self.water(x, y) else self.z
        self.goal = None                # where it means to come down
        self.goal_t = 0.0
        self.fly_t = 0.0
        self.alt = 0.0
        self.flight = 0.0               # its speed through the air
        self.vz = 0.0
        self.pitch = 0.0
        self.bank = 0.0
        self.dab = 0.0                  # 0 .. 1: head under water, tail in the air
        self._dab = 0.0
        self.quack_t = self.rng.uniform(20.0, 90.0)
        self.drift = None               # the way a dead duck drifts on the water
        self.wet = False                # a dead duck has struck the water
        self.death_side = 1.0
        self.place()
        self.animate(0.0)

    def loot_verb(self):
        return "Pluck the duck"

    # ------------------------------------------------------------------ where it is
    def water(self, x, y):
        """Can a duck swim here?"""
        return self.game.world.terrain.height(x, y) < cfg.WATER_LEVEL - DUCK["draught"]

    def floor(self):
        """What a duck that is not in the air rests on here: the water, or the ground."""
        ground = self.game.world.terrain.height(self.x, self.y)
        return cfg.WATER_LEVEL if ground < cfg.WATER_LEVEL else ground

    def hit_shapes(self):
        return [("body", (self.x, self.y, self.z + 0.03), None, 0.14)]

    def hit_factor(self, pos, direction, zone, kind):
        return 1.0, None

    def focus(self):
        return self.x, self.y, self.z + 0.12

    def skin(self):
        return None                     # (two meshes, and too small a body for a wound to be seen)

    def place(self):
        on_water = self.game.world.terrain.height(self.x, self.y) < cfg.WATER_LEVEL
        lift = FLOAT if (on_water or self.state in ("fly", "land")) else STAND
        if not self.alive:
            lift = (0.02 if on_water else 0.07) * self.death_anim + lift * (1.0 - self.death_anim)
        self.node.setPos(self.x, self.y, self.z + lift)
        self.node.setHpr(self.yaw, self.pitch, self.bank)

    # ------------------------------------------------------------------ fright
    def flee_from(self, x, y, strength=1.0):
        """Up and away."""
        if not self.alive or self.state in ("fly", "land"):
            return
        game = self.game
        away = heading_to(self.x - x, self.y - y)
        self.heading = wrap_angle(away + self.rng.uniform(-30.0, 30.0))
        self.yaw = turn_towards(self.yaw, self.heading, 60.0)
        self.state = "fly"
        self.fly_t = -self.rng.uniform(0.0, 0.35)       # (not all in the same instant)
        self.alt = cfg.WATER_LEVEL + self.rng.uniform(*DUCK["height"])
        self.goal = None
        self.goal_t = 0.0
        self.flight = 2.0
        self.alarm = 1.0
        self.dab = 0.0
        pos = (self.x, self.y, self.z + 0.2)
        game.sound.play("flutter", 0.9, pos, vary=0.1, delay=max(0.0, -self.fly_t))
        if self.rng.random() < 0.7:
            game.sound.play("quack", 0.9, pos, self.rng.uniform(0.94, 1.08), delay=self.rng.uniform(0.1, 0.9))
        if self.water(self.x, self.y):
            game.effects.burst("splash", (self.x, self.y, cfg.WATER_LEVEL + 0.02), (0.0, 0.0, 1.0), 0.5)
        game.creatures.alarm_animals(self.x, self.y, DUCK["flock"], x, y, self)      # and the others go up with it

    def on_hurt(self, amount, attacker, origin, kind):
        ox, oy = (origin[0], origin[1]) if origin is not None else (self.x + 1.0, self.y)
        self.flee_from(ox, oy)
        self.game.creatures.alarm_animals(self.x, self.y, 30.0, ox, oy, self)

    def on_death(self, attacker):
        self.state = "dead"
        self.death_side = self.rng.choice((-1.0, 1.0))
        self.drift = None
        self.wet = self.z <= self.floor() + 0.05
        fx, fy = heading_vec(self.yaw)
        self.fall = (fx * self.flight, fy * self.flight)        # it falls on along its way
        self.vz = min(self.vz, 0.0)
        self.speed = 0.0

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        if not self.alive:
            self.death_anim = min(1.0, self.death_anim + dt / 0.5)
            self.update_dead(dt)
            if not self.removed and self.dead_time <= self.corpse_time:
                self._dead(dt)
                self.place()
                if self.death_anim < 1.0 or self.dead_time < 4.0 or self.z > self.floor() + 0.01:
                    self.animate(dt)
            return
        self.bleed(dt)
        if not self.alive:
            return
        self.sense(dt)
        self.think(dt)
        self.place()
        if self.threat_dist < 90.0 or (int(self.anim_time * 10.0) & 3) == 0:
            self.animate(dt)
        else:
            self.anim_time += dt

    def _dead(self, dt):
        """A dead duck falls, lies on the water, and drifts to where the ranger can wade."""
        game = self.game
        ter = game.world.terrain
        floor = self.floor()
        if self.z > floor + 0.005:
            self.vz -= 9.8 * dt
            self.z += self.vz * dt
            self.x += self.fall[0] * dt
            self.y += self.fall[1] * dt
            k = math.exp(-1.2 * dt)
            self.fall = (self.fall[0] * k, self.fall[1] * k)
            self.pitch = damp(self.pitch, -50.0, 3.0, dt)
            floor = self.floor()
            if self.z <= floor:
                self.z = floor
                self.vz = 0.0
                if floor <= cfg.WATER_LEVEL + 0.001 and not self.wet:
                    game.effects.burst("splash", (self.x, self.y, cfg.WATER_LEVEL + 0.02))
                    game.sound.play("splash", 0.5, (self.x, self.y, self.z), 1.35)
                else:
                    game.sound.play("body_fall", 0.25, (self.x, self.y, self.z), 1.6)
                self.wet = True
            return
        self.z = floor
        self.pitch = damp(self.pitch, 0.0, 4.0, dt)
        self.bank = damp(self.bank, 100.0 * self.death_side, 3.0, dt)
        wl = cfg.WATER_LEVEL
        if ter.height(self.x, self.y) >= wl - DUCK["wade"]:
            return                          # in the shallows, or on land: there it stays
        if self.drift is None:
            best = None
            for k in range(16):
                a = k * math.tau / 16.0
                ux, uy = math.cos(a), math.sin(a)
                r = 1.5
                while r < 80.0 and ter.height(self.x + ux * r, self.y + uy * r) < wl - DUCK["wade"]:
                    r += 1.5
                if best is None or r < best[0]:
                    best = (r, ux, uy)
            self.drift = (best[1], best[2])
        self.x += self.drift[0] * DUCK["drift"] * dt
        self.y += self.drift[1] * DUCK["drift"] * dt
        self.yaw = wrap_angle(self.yaw + 6.0 * dt)

    def think(self, dt):
        game = self.game
        st = self.state
        p = game.player
        px, py, _pz = p.feet()
        d = self.threat_dist
        self.timer -= dt
        if st in ("fly", "land"):
            self._fly(dt, px, py)
            return
        if d < self.notice_radius():
            self.flee_from(px, py)
            return
        self.pitch = damp(self.pitch, 0.0, 5.0, dt)
        self.bank = damp(self.bank, 0.0, 5.0, dt)
        self.z = self.floor()
        self.quack_t -= dt
        if self.quack_t <= 0.0:
            self.quack_t = self.rng.uniform(40.0, 140.0)
            if d < 70.0:
                game.sound.play("quack", 0.55, (self.x, self.y, self.z + 0.1), self.rng.uniform(0.94, 1.08))
        if st == "dab":
            self.speed = 0.0
            if self.timer <= 0.0:
                self.dab = 0.0
                self.state = "swim"
                self.timer = self.rng.uniform(1.5, 5.0)
                self.target = None
            return
        # swimming: to a place near home, a rest, a dip, on to the next place
        if self.target is None:
            self.speed = 0.0
            if self.timer <= 0.0:
                if self.rng.random() < 0.35 and self.water(self.x, self.y):
                    self.state = "dab"
                    self.dab = 1.0
                    self.timer = self.rng.uniform(2.2, 4.0)
                    return
                hx, hy = self.home
                for _ in range(8):
                    a = self.rng.uniform(0.0, math.tau)
                    r = DUCK["roam"] * math.sqrt(self.rng.random())
                    x, y = hx + math.cos(a) * r, hy + math.sin(a) * r
                    if self.water(x, y):
                        self.target = (x, y)
                        self.timer = 40.0
                        break
                else:
                    self.timer = 2.0
            return
        tx, ty = self.target
        far = math.hypot(tx - self.x, ty - self.y)
        if far < 0.6 or self.timer <= 0.0:
            self.target = None
            self.timer = self.rng.uniform(2.0, 9.0)
            return
        self.heading = heading_to(tx - self.x, ty - self.y)
        self.yaw = turn_towards(self.yaw, self.heading, self.turn_rate * dt)
        fx, fy = heading_vec(self.yaw)
        v = DUCK["swim"] * clamp(1.0 - abs(angle_diff(self.heading, self.yaw)) / 120.0, 0.25, 1.0)
        nx, ny = self.x + fx * v * dt, self.y + fy * v * dt
        if self.water(nx + fx * 0.4, ny + fy * 0.4):
            self.x, self.y = nx, ny
            self.speed = v
        else:
            self.target = None              # the shore: somewhere else, then
            self.timer = 0.5
            self.speed = 0.0

    def _fly(self, dt, px, py):
        game = self.game
        wl = cfg.WATER_LEVEL
        self.fly_t += dt
        if self.fly_t < 0.0:
            return
        landing = self.state == "land"
        self.flight = damp(self.flight, 4.6 if landing else DUCK["fly"], 1.3 if landing else 1.6, dt)
        self.speed = self.flight
        want = self.heading
        self.goal_t -= dt
        if self.fly_t > 2.0 and not landing and self.goal_t <= 0.0:
            self.goal_t = 1.0
            far = DUCK["far"] if self.fly_t < DUCK["longest"] else 0.0       # (it cannot stay up for ever)
            spot = self.flock.landing(px, py, far) if self.flock is not None else self.home
            if spot is None:
                self.goal = None
            else:
                a = self.slot * 2.4
                gx, gy = spot[0] + math.cos(a) * 2.6, spot[1] + math.sin(a) * 2.6
                self.goal = (gx, gy) if self.water(gx, gy) else spot
        if self.goal is not None:
            gx, gy = self.goal
            left = math.hypot(gx - self.x, gy - self.y)
            want = heading_to(gx - self.x, gy - self.y)
            if not landing and self.fly_t > 3.0 and left < max(10.0, (self.z - wl) * 2.7):
                self.state = "land"
                landing = True
            if landing:
                if math.hypot(gx - px, gy - py) < DUCK["far"] * 0.5 and self.fly_t < DUCK["longest"]:
                    self.state = "fly"          # he is there too: up again
                    self.goal = None
                    self.goal_t = 0.0
                    landing = False
                else:
                    slope = wl + max(0.0, left - 0.8) * 0.37
                    self.z = max(wl, min(self.z, max(slope, self.z - 5.0 * dt)))
                    if left < 1.0 or (self.z <= wl + 0.02 and left < 4.0):
                        self.z = wl
                        self.state = "swim"
                        self.target = None
                        self.timer = self.rng.uniform(2.0, 6.0)
                        self.home = (self.x, self.y)
                        self.flight = 0.0
                        self.speed = 0.0
                        game.effects.burst("splash", (self.x, self.y, wl + 0.02), (0.0, 0.0, 1.0), 0.6)
                        game.sound.play("splash", 0.35, (self.x, self.y, wl), 1.45)
                        return
        elif self.fly_t > 2.0:
            # no place to come down yet: round the lake
            cx, cy = cfg.LAKE_CENTER
            a = math.atan2(self.y - cy, self.x - cx) + 0.7
            want = heading_to(cx + math.cos(a) * 34.0 - self.x, cy + math.sin(a) * 34.0 - self.y)
        if not landing:
            self.z += clamp(self.alt - self.z, -DUCK["climb"] * dt, DUCK["climb"] * dt)
        turn = clamp(angle_diff(want, self.yaw), -80.0 * dt, 80.0 * dt)
        self.yaw = wrap_angle(self.yaw + turn)
        self.heading = want
        rate = turn / dt if dt > 0.0 else 0.0
        self.bank = damp(self.bank, clamp(-rate * 0.5, -35.0, 35.0), 4.0, dt)
        self.pitch = damp(self.pitch, 14.0 if (landing or self.z < self.alt - 1.0) else 4.0, 3.0, dt)
        fx, fy = heading_vec(self.yaw)
        self.x += fx * self.flight * dt
        self.y += fy * self.flight * dt

    def respawn(self):
        super().respawn()
        self.state = "swim"
        self.target = None
        self.z = self.floor()
        self.pitch = self.bank = 0.0
        self.dab = 0.0
        self.flight = 0.0
        self.place()

    def from_save(self, d):
        super().from_save(d)
        if self.alive:
            self.state = "swim"
            self.target = None
            if not self.water(self.x, self.y) or self.z > cfg.WATER_LEVEL + 0.3:
                self.x, self.y = self.home          # (it was in the air: it has come down again)
            self.z = self.floor()
            self.pitch = self.bank = 0.0
        else:
            self.z = max(self.z, self.floor()) if self.z > self.floor() + 0.3 else self.floor()
            self.wet = True
            self.fall = (0.0, 0.0)
            self.bank = 100.0
        self.place()
        self.animate(0.0)

    def animate(self, dt):
        self.anim_time += dt
        t = self.anim_time
        pose = self.pose
        flying = self.alive and self.state in ("fly", "land") and self.fly_t >= 0.0
        falling = (not self.alive) and self.z > self.floor() + 0.01
        out = flying or falling
        if out != self.wings_out:
            self.wings_out = out
            if out:
                self.geom.hide()
                self.geom_fly.show()
            else:
                self.geom_fly.hide()
                self.geom.show()
        self._dab = damp(self._dab, self.dab, 5.0, dt) if dt > 0.0 else self.dab
        dab = ease_in_out(self._dab)
        if flying:
            self.phase += dt * 52.0
            s = math.sin(self.phase)
            a1 = 50.0 * s
            a2 = 32.0 * math.sin(self.phase - 0.9)
            _set(pose, DJ["wr1"], 0.0, 0.0, -a1)
            _set(pose, DJ["wr2"], 0.0, 0.0, -a2)
            _set(pose, DJ["wl1"], 0.0, 0.0, a1)
            _set(pose, DJ["wl2"], 0.0, 0.0, a2)
            _set(pose, DJ["body"], 0.0, 0.0, 0.0)
            _set(pose, DJ["neck"], 0.0, -62.0, 0.0)             # the neck stretched out before it
            _set(pose, DJ["head"], 0.0, 54.0, 0.0)
            _set(pose, DJ["leg_l"], 0.0, -78.0, 0.0)            # the feet tucked back
            _set(pose, DJ["leg_r"], 0.0, -78.0, 0.0)
            _set(pose, DJ["tail"], 0.0, -8.0, 0.0)
            self.root_shift.set(0.0, 0.0, 0.012 * s)
        elif falling:
            for j, a in (("wr1", 58.0), ("wr2", 30.0)):
                _set(pose, DJ[j], 0.0, 0.0, -a)
            for j, a in (("wl1", 34.0), ("wl2", 62.0)):
                _set(pose, DJ[j], 0.0, 0.0, a)
            _set(pose, DJ["neck"], 0.0, -30.0, 20.0)
            _set(pose, DJ["head"], 0.0, -20.0, 0.0)
            self.root_shift.set(0.0, 0.0, 0.0)
        else:
            paddle = clamp(self.speed / 0.3, 0.0, 1.0) if self.alive else 0.0
            self.phase += dt * 7.5 * paddle
            s = math.sin(self.phase)
            wag = max(0.0, math.sin(t * 0.9 + self.seed % 7) - 0.93) * 260.0 * math.sin(t * 22.0)
            _set(pose, DJ["body"], 0.0, -74.0 * dab, 0.0)
            self.root_shift.set(0.0, 0.0, -0.045 * dab + 0.004 * math.sin(t * 1.7 + self.seed % 5))
            nod = 5.0 * s * paddle
            look = 22.0 * math.sin(t * 0.37 + self.seed % 9) * (1.0 - dab) if self.alive else 0.0
            _set(pose, DJ["neck"], 0.0, -6.0 + nod - 34.0 * dab, 0.0)
            _set(pose, DJ["head"], look, 4.0 - nod * 0.7 - 16.0 * dab, 0.0)
            _set(pose, DJ["tail"], wag, 6.0 * dab, 0.0)
            _set(pose, DJ["leg_l"], 0.0, 26.0 * s * paddle - 55.0 * dab, 0.0)
            _set(pose, DJ["leg_r"], 0.0, -26.0 * s * paddle - 55.0 * dab, 0.0)
            if not self.alive:
                k = ease_in_out(self.death_anim)
                _set(pose, DJ["neck"], 0.0, lerp(-6.0, -70.0, k), 0.0)
                _set(pose, DJ["head"], 0.0, lerp(4.0, -25.0, k), 0.0)
                _set(pose, DJ["leg_l"], 0.0, -40.0 * k, 0.0)
                _set(pose, DJ["leg_r"], 0.0, -25.0 * k, 0.0)
        self.apply_pose()
