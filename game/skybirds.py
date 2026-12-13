"""Ravens, pigeons and a peregrine falcon (models/<bird>_perched|flying|wing.glb, made by
tools/models/birds.py).

Ravens keep to the tower ruin and the orc post: they walk and hop about on the ground, croak, get up when
the ranger comes near, wheel over the place and come down again somewhere else.
Pigeons live at the farm: in the yard and on the ridges of the house and the stable roof. They coo, peck,
now and then take a turn round the farm together, and scatter when somebody walks into them.
High over the farm fields a peregrine circles and cries; now and then it stoops on the pigeons, which
burst away, and it climbs back up again (it never gets one)."""

import math
import random

from panda3d.core import BitMask32

from . import config as cfg
from .mathutil import angle_diff, heading_to, heading_vec, turn_towards
from .personfile import read_static

# (stand: from the feet to the middle of the body; shoulder: where the wing root sits on the body, the
# right one; cruise: m/s; turn: degrees a second at speed; glide: how much of the time it sails)
KINDS = dict(
    raven=dict(stand=0.150, shoulder=(0.050, 0.050, 0.030), cruise=9.0, turn=110.0, beat=6.0, lift=40.0, glide=0.6,
               scale=1.4),          # (a big bird: well over a metre across the wings, much more than the falcon)
    pigeon=dict(stand=0.085, shoulder=(0.036, 0.030, 0.022), cruise=12.0, turn=150.0, beat=11.0, lift=55.0, glide=0.15,
                scale=1.0),
    falcon=dict(stand=0.120, shoulder=(0.046, 0.040, 0.028), cruise=13.0, turn=70.0, beat=6.0, lift=38.0, glide=0.8,
                scale=1.0),
    # (the grey heron of the swamp, swamp.Heron: slow, deep beats of its broad bowed wings, seldom a glide)
    heron=dict(stand=0.52, shoulder=(0.06, 0.05, 0.04), cruise=6.5, turn=55.0, beat=2.3, lift=30.0, glide=0.2,
               scale=1.0),
)

RAVEN_SITES = (
    # (middle, ground spots about it)
    (cfg.TOWER_POS, ((-33.0, 42.0), (-44.0, 41.0), (-30.0, 55.0), (-46.0, 56.0), (-38.0, 36.0))),
    (cfg.ORC_POST, ((300.0, -86.0), (287.0, -74.0), (304.0, -70.0), (285.0, -90.0), (296.0, -95.0))),
)
FIELDS = (700.0, -67.0)          # the middle of the farm fields, where the falcon circles
SHOW = 190.0                     # metres within which a group is drawn and moves


def _load(name):
    m = read_static("models/%s.glb" % name)
    return m.to_node(name) if m is not None else None


class Flyer:
    """One bird: the perched model on the ground, the flying body and two wings on pivots in the air."""

    def __init__(self, parent, kind, parts, rng):
        k = dict(KINDS[kind])
        k["stand"] *= k["scale"]                    # (the feet stay on the ground at any size)
        self.kind, self.k, self.rng = kind, k, rng
        self.node = parent.attachNewNode(kind)
        self.node.setScale(k["scale"])
        perched, flying, wing = parts
        self.perched = self.node.attachNewNode("perched")
        self.perched.attachNewNode(perched)
        self.flying = self.node.attachNewNode("flying")
        self.flying.attachNewNode(flying)
        sx, sy, sz = k["shoulder"]
        self.pivots = []
        for side in (1.0, -1.0):
            pivot = self.flying.attachNewNode("wing")
            pivot.setPos(side * sx, sy, sz)
            w = pivot.attachNewNode("w")            # (its own node: a transform on the shared wing would mirror all)
            w.attachNewNode(wing)
            if side < 0:
                w.setSx(-1.0)
            self.pivots.append((pivot, side))
        self.flying.hide()
        self.air = False
        self.x = self.y = self.z = 0.0
        self.yaw = rng.uniform(-180.0, 180.0)
        self.pitch = self.roll = 0.0
        self.speed = 0.0
        self.vz = 0.0
        self.phase = rng.random() * math.tau
        self.flap = 0.0              # 0 .. 1: how hard it beats
        self.tuck = 0.0              # 0 .. 1: wings drawn in (the falcon's stoop)
        self.sail = 0.0              # time left of the present glide or burst of beats
        self.gliding = False
        self.hop_t = rng.uniform(0.3, 2.0)
        self.hop = self.peck = 0.0
        self.base = 0.0              # the ground (or ridge) under its feet
        self.spot = None
        self.off = (0.0, 0.0, 0.0)

    # ------------------------------------------------------------------ on the ground
    def land(self, x, y, base):
        self.air = False
        self.x, self.y, self.base = x, y, base
        self.z = base + self.k["stand"]
        self.speed = self.vz = 0.0
        self.pitch = self.roll = 0.0
        self.flying.hide()
        self.perched.show()
        self._place()

    def take_off(self):
        self.air = True
        self.speed = 2.0
        self.vz = 2.5
        self.flap = 1.0
        self.sail = 1.2
        self.gliding = False
        self.perched.hide()
        self.flying.show()

    def potter(self, dt, ground, cx, cy, r, walk=True):
        """Walk and hop about, peck, look round; stay within r of (cx, cy)."""
        rng = self.rng
        self.hop_t -= dt
        if self.hop_t <= 0.0:
            self.hop_t = rng.uniform(0.5, 2.6)
            roll = rng.random()
            if walk and roll < 0.5:
                if math.hypot(self.x - cx, self.y - cy) > r:
                    self.yaw = heading_to(cx - self.x, cy - self.y) + rng.uniform(-30.0, 30.0)
                else:
                    self.yaw += rng.uniform(-80.0, 80.0)
                fx, fy = heading_vec(self.yaw)
                step = 0.35 if self.kind == "raven" else 0.2
                self.x += fx * step
                self.y += fy * step
                self.hop = 1.0
            elif roll < 0.8:
                self.peck = 1.0
            else:
                self.yaw += rng.uniform(-60.0, 60.0)
        self.hop = max(0.0, self.hop - dt * 4.0)
        self.peck = max(0.0, self.peck - dt * 2.5)
        if walk:
            self.base = ground(self.x, self.y)
        self.z = self.base + self.k["stand"] + 0.07 * math.sin(self.hop * math.pi)
        self.pitch = -38.0 * math.sin(self.peck * math.pi)
        self._place()

    # ------------------------------------------------------------------ in the air
    def fly_to(self, dt, tx, ty, tz, cruise=None, land=False, tucked=False):
        """Steer towards (tx, ty, tz). With land, slow down and come in to sit there; returns True once
        it is close enough to sit."""
        k = self.k
        cruise = cruise or k["cruise"]
        dx, dy, dz = tx - self.x, ty - self.y, tz - self.z
        d = math.hypot(dx, dy)
        want = cruise
        if land:
            want = min(cruise, max(1.2, d * 0.9))
        self.speed += (want - self.speed) * min(1.0, dt * (3.0 if want < self.speed else 1.2))
        turn = k["turn"] * (1.0 + 2.5 * max(0.0, 1.0 - self.speed / 4.0))
        old = self.yaw
        if d > 1e-3:
            self.yaw = turn_towards(self.yaw, heading_to(dx, dy), turn * dt)
        rate = angle_diff(self.yaw, old) / max(dt, 1e-4)
        if land and d < 1.6:                    # the last bit: straight in, legs down
            step = min(d, self.speed * dt)
            if d > 1e-4:
                self.x += dx / d * step
                self.y += dy / d * step
            self.z += max(-2.0 * dt, min(2.0 * dt, dz * min(1.0, dt * 4.0)))
            self.vz = 0.0
        else:
            fx, fy = heading_vec(self.yaw)
            self.x += fx * self.speed * dt
            self.y += fy * self.speed * dt
            top = (30.0 if tucked else 5.0)
            want_vz = max(-top, min(4.0, dz * (1.6 if land else 0.8)))
            self.vz += (want_vz - self.vz) * min(1.0, dt * (5.0 if tucked else 2.0))
            self.z += self.vz * dt
        self.roll += (max(-50.0, min(50.0, rate * 0.45)) - self.roll) * min(1.0, dt * 4.0)
        self.pitch = math.degrees(math.atan2(self.vz, max(self.speed, 1.0))) * 0.7
        # beats or glides
        self.tuck += ((1.0 if tucked else 0.0) - self.tuck) * min(1.0, dt * 4.0)
        self.sail -= dt
        if self.sail <= 0.0:
            self.gliding = self.rng.random() < k["glide"]
            self.sail = self.rng.uniform(1.5, 4.0) if self.gliding else self.rng.uniform(0.8, 2.5)
        working = self.vz > 0.6 or self.speed < cruise * 0.7 or (land and d < 6.0)
        beat = 0.0 if (self.gliding and not working) or tucked else 1.0
        self.flap += (beat - self.flap) * min(1.0, dt * 5.0)
        self.phase += dt * k["beat"] * math.tau * (1.0 if not land else 1.25)
        self._wings()
        self._place()
        return land and d < 0.15 and abs(dz) < 0.12

    def _wings(self):
        k = self.k
        # a sailing bird holds its wings a little raised; beating, they sweep down and up
        a = 6.0 * (1.0 - self.flap) + self.flap * (10.0 + k["lift"] * math.sin(self.phase))
        a = a * (1.0 - self.tuck) - 8.0 * self.tuck
        for pivot, side in self.pivots:
            pivot.setR(-side * a)
            pivot.setH(side * 35.0 * self.tuck)         # swept back in the stoop
            pivot.setSx(1.0 - 0.45 * self.tuck)

    def _place(self):
        self.node.setPos(self.x, self.y, self.z)
        self.node.setHpr(self.yaw, self.pitch, self.roll)


class Flock:
    """Ground birds of one kind that keep together: they sit at one of a few places, get up all at
    once, wheel about the middle and come down again at another place."""

    def __init__(self, game, root, kind, parts, middle, spots, count, scare, rng, roofs=()):
        self.game, self.kind, self.rng = game, kind, rng
        self.middle = middle
        self.spots = list(spots)                            # (x, y)
        self.roofs = list(roofs)                            # (x0, x1, y, z): ridge lines
        self.places = [("ground", s) for s in self.spots] + [("roof", r) for r in self.roofs]
        self.scare = scare
        self.birds = [Flyer(root, kind, parts, rng) for _ in range(count)]
        self.state = "ground"
        self.t = rng.uniform(15.0, 40.0)
        self.circle = 0.0
        self.place = None
        self._settle(self.places[0])
        self.call_t = rng.uniform(3.0, 10.0)

    def _ground(self, x, y):
        return self.game.world.terrain.height(x, y)

    def _seat(self, place):
        """Where each bird comes down at a place: (x, y, base)."""
        what, p = place
        out = []
        for i, _b in enumerate(self.birds):
            if what == "ground":
                a = self.rng.uniform(0.0, math.tau)
                r = 2.2 * math.sqrt(self.rng.random())
                x, y = p[0] + math.cos(a) * r, p[1] + math.sin(a) * r
                out.append((x, y, self._ground(x, y)))
            else:
                x0, x1, y, z = p
                x = x0 + (x1 - x0) * (i + 0.5 + self.rng.uniform(-0.3, 0.3)) / len(self.birds)
                out.append((x, y, z))
        return out

    def _settle(self, place):
        self.state = "ground"
        self.place = place
        for b, (x, y, z) in zip(self.birds, self._seat(place)):
            b.land(x, y, z)
            if place[0] == "roof":
                b.yaw = self.rng.choice((0.0, 180.0)) + 90.0 + self.rng.uniform(-25.0, 25.0)

    def get_up(self, away_from=None, laps=None):
        if self.state == "air":
            if away_from is not None:
                self.circle = max(self.circle, 6.0)
            return
        self.state = "air"
        here = self.place
        places = [p for p in self.places if p is not here]
        if away_from is not None:
            def far_from(p):
                q = p[1] if p[0] == "ground" else ((p[1][0] + p[1][1]) * 0.5, p[1][2])
                return -math.hypot(q[0] - away_from[0], q[1] - away_from[1])
            places.sort(key=far_from)
            nxt = places[0] if self.rng.random() < 0.7 else self.rng.choice(places)
        else:
            nxt = self.rng.choice(places)
        self.next = nxt
        self.circle = laps if laps is not None else self.rng.uniform(8.0, 18.0)
        self.seats = self._seat(nxt)
        self.ang = math.atan2(self.birds[0].y - self.middle[1], self.birds[0].x - self.middle[0])
        for i, b in enumerate(self.birds):
            b.off = (self.rng.uniform(-3.0, 3.0), self.rng.uniform(-3.0, 3.0), self.rng.uniform(-1.5, 1.5))
            b.landed = False
            b.delay = self.rng.uniform(0.0, 0.35 if away_from is not None else 1.2)
        x, y = self.birds[0].x, self.birds[0].y
        self.game.sound.play("flutter", 0.5 if self.kind == "raven" else 0.4, (x, y, self.birds[0].z + 0.5),
                             pitch=1.15 if self.kind == "raven" else 1.6)
        if self.kind == "raven":
            self.game.sound.play("croak", 0.9, (x, y, self.birds[0].z + 1.0))

    def alarmed(self, p):
        """Somebody too close: the ranger (ducking, less), or another walker."""
        sc = self.scare * (0.55 if p.ducked else 1.0) * (1.0 + 0.12 * min(p.speed, 6.0))
        return any(math.sqrt((p.x - b.x) ** 2 + (p.y - b.y) ** 2 + ((p.z + 1.5 - b.z) * 2.0) ** 2) < sc
                   for b in self.birds)

    def update(self, dt, p):
        rng = self.rng
        if self.state == "ground":
            self.t -= dt
            if self.alarmed(p):
                self.get_up((p.x, p.y))
                return
            if self.t <= 0.0:
                self.t = rng.uniform(25.0, 60.0)
                self.get_up()
                return
            roof = self.place[0] == "roof"
            cx, cy = (self.place[1] if not roof else (self.birds[0].x, self.birds[0].y))
            for b in self.birds:
                b.potter(dt, self._ground, cx, cy, 2.6, walk=not roof)
            self.call_t -= dt
            if self.call_t <= 0.0:
                self.call_t = rng.uniform(5.0, 16.0) if self.kind == "raven" else rng.uniform(4.0, 11.0)
                b = rng.choice(self.birds)
                self.game.sound.play("croak" if self.kind == "raven" else "coo",
                                     rng.uniform(0.6, 1.0), (b.x, b.y, b.z), pitch=rng.uniform(0.93, 1.07))
            return
        # in the air: round the middle for a while, then down at the next place
        self.circle -= dt
        rad = 14.0 if self.kind == "raven" else 16.0
        high = 11.0 if self.kind == "raven" else 9.0
        cruise = self.birds[0].k["cruise"]
        self.ang += dt * cruise / rad * (0.8 if self.kind == "raven" else 1.0)
        cx, cy = self.middle
        down = 0
        for b, (sx, sy, sz) in zip(self.birds, self.seats):
            if not b.air and not b.landed:
                b.delay -= dt
                if b.delay <= 0.0:
                    b.take_off()
                continue
            if b.landed:
                down += 1
                b.potter(dt, self._ground, sx, sy, 1.0, walk=False)
                continue
            ox, oy, oz = b.off
            if self.circle > 0.0:
                lead = self.ang + 0.6
                tx = cx + math.cos(lead) * rad + ox
                ty = cy + math.sin(lead) * rad + oy
                tz = self._ground(tx, ty) + high + oz
                b.fly_to(dt, tx, ty, tz)
            else:
                if b.fly_to(dt, sx, sy, sz + b.k["stand"], land=True):
                    b.land(sx, sy, sz)
                    if self.next[0] == "roof":
                        b.yaw = 90.0 + rng.choice((0.0, 180.0))
                    b.landed = True
            if b.air and b.z < self._ground(b.x, b.y) + b.k["stand"]:
                b.z = self._ground(b.x, b.y) + b.k["stand"]
        if down == len(self.birds):
            self.state = "ground"
            self.place = self.next
            self.t = rng.uniform(25.0, 60.0)

    def centre(self):
        n = len(self.birds)
        return (sum(b.x for b in self.birds) / n, sum(b.y for b in self.birds) / n,
                sum(b.z for b in self.birds) / n)


class Falcon:
    """The peregrine: circles high over the fields, cries, and now and then stoops on the pigeons."""
    HIGH = 55.0

    def __init__(self, game, root, parts, rng, prey):
        self.game, self.rng, self.prey = game, rng, prey
        self.bird = Flyer(root, "falcon", parts, rng)
        b = self.bird
        b.air = True
        b.perched.hide()
        b.flying.show()
        b.x, b.y = FIELDS[0] + 30.0, FIELDS[1]
        b.z = game.world.terrain.height(*FIELDS) + self.HIGH
        b.speed = b.k["cruise"]
        self.ang = 0.0
        self.state = "soar"
        self.t = rng.uniform(40.0, 80.0)
        self.cry_t = rng.uniform(6.0, 20.0)
        self.drift = 0.0

    def update(self, dt):
        rng, b = self.rng, self.bird
        ground = self.game.world.terrain.height
        self.cry_t -= dt
        if self.cry_t <= 0.0:
            self.cry_t = rng.uniform(18.0, 45.0)
            self.game.sound.play("kak", rng.uniform(0.8, 1.0), (b.x, b.y, b.z), pitch=rng.uniform(0.95, 1.05))
        if self.state == "soar":
            self.drift += dt * 0.013
            cx = FIELDS[0] + 25.0 * math.sin(self.drift)
            cy = FIELDS[1] + 15.0 * math.cos(self.drift * 0.7)
            rad = 32.0
            self.ang += dt * b.k["cruise"] * 0.8 / rad
            tx, ty = cx + math.cos(self.ang + 0.5) * rad, cy + math.sin(self.ang + 0.5) * rad
            b.fly_to(dt, tx, ty, ground(cx, cy) + self.HIGH, cruise=b.k["cruise"] * 0.8)
            self.t -= dt
            if self.t <= 0.0 and self.prey is not None:
                px, py, pz = self.prey.centre()
                if math.hypot(px - b.x, py - b.y) < 110.0:
                    self.state = "stoop"
                    self.game.sound.play("kak", 1.0, (b.x, b.y, b.z), pitch=1.1)
                else:
                    self.t = rng.uniform(10.0, 20.0)
        elif self.state == "stoop":
            px, py, pz = self.prey.centre()
            b.fly_to(dt, px, py, pz, cruise=38.0, tucked=True)
            d = math.sqrt((px - b.x) ** 2 + (py - b.y) ** 2 + (pz - b.z) ** 2)
            if d < 20.0:
                self.prey.get_up((b.x, b.y), laps=rng.uniform(10.0, 16.0))
            if d < 3.0 or b.z < ground(b.x, b.y) + 4.0:
                self.state = "climb"
        else:                                   # back up into the sky
            fx, fy = heading_vec(b.yaw)
            b.fly_to(dt, b.x + fx * 30.0, b.y + fy * 30.0, ground(*FIELDS) + self.HIGH + 10.0, cruise=b.k["cruise"])
            if b.z > ground(*FIELDS) + self.HIGH - 5.0:
                self.state = "soar"
                self.t = rng.uniform(60.0, 130.0)
                self.ang = math.atan2(b.y - FIELDS[1], b.x - FIELDS[0])
        lo = ground(b.x, b.y) + 3.0
        if b.z < lo:
            b.z = lo
            b.vz = max(b.vz, 0.0)


class SkyBirds:
    def __init__(self, game):
        self.game = game
        gfx = game.gfx
        rng = random.Random(4471)
        self.root = game.creature_root.attachNewNode("skybirds")
        self.root.setShader(gfx.shaders.get("object"))
        self.root.setTexture(gfx.tex.white)
        self.root.setTwoSided(True)
        self.root.hide(BitMask32(cfg.MASK_REFLECT | cfg.MASK_SHADOW))
        parts = {}
        for kind in KINDS:
            got = [_load("%s_%s" % (kind, part)) for part in ("perched", "flying", "wing")]
            parts[kind] = got if all(g is not None for g in got) else None
        self.groups = []            # (middle, holder node, things to update)
        if parts["raven"]:
            for i, (middle, spots) in enumerate(RAVEN_SITES):
                holder = self.root.attachNewNode("ravens")
                f = Flock(game, holder, "raven", parts["raven"], middle, spots, 4 if i == 0 else 3, 14.0,
                          random.Random(rng.random()))
                self.groups.append([middle, holder, f, True])
        self.pigeons = None
        if parts["pigeon"]:
            fm = cfg.FARM
            holder = self.root.attachNewNode("pigeons")
            farm = game.world.farm
            roofs = []
            for bld in (farm.house, farm.stable):
                r = bld.roof
                roofs.append((bld.x0 + 1.2, bld.x1 - 1.2, bld.cy, r["ridge"] + r["thick"] * 1.4))
            yx, yy = fm["yard"]
            spots = ((yx, yy), (yx - 8.0, yy + 3.0), (yx + 9.0, yy - 4.0))
            self.pigeons = Flock(game, holder, "pigeon", parts["pigeon"], (yx, yy + 2.0), spots, 9, 7.0,
                                 random.Random(rng.random()), roofs=roofs)
            self.groups.append([(yx, yy), holder, self.pigeons, True])
        if parts["falcon"]:
            holder = self.root.attachNewNode("falcon")
            self.falcon = Falcon(game, holder, parts["falcon"], random.Random(rng.random()), self.pigeons)
            self.groups.append([FIELDS, holder, self.falcon, True])

    def update(self, dt):
        p = self.game.player
        for g in self.groups:
            (mx, my), holder, thing, shown = g
            near = math.hypot(p.x - mx, p.y - my) < SHOW + (80.0 if isinstance(thing, Falcon) else 0.0)
            if near != shown:
                g[3] = near
                holder.show() if near else holder.hide()
            if not near or dt <= 0.0:
                continue
            if isinstance(thing, Falcon):
                thing.update(dt)
            else:
                thing.update(dt, p)

    def destroy(self):
        self.root.removeNode()
