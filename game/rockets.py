"""Fireworks rockets (the user's wish, 2026-12-06). A rocket from the pack is set into the ground before the
ranger (its guide stick in the earth) and lit with the use key. The fuse spits for ROCKET["fuse"] seconds;
then it goes up with a rushing hiss on a tail of sparks, and high over the land it bursts, in red, green,
blue, yellow or violet: a ball of stars that trail, fall and fade, a crackle after the bang, and its light
washes over the land below. Whoever is within ROCKET["radius"] of the burst is hurt (less the further off);
if it strikes something on its way up (a branch, a rock, a man) it bursts there and then. Into water it
goes out. Its numbers are in stats.ROCKET; the model is made in Blender by tools/models/rocket.py."""
import math

import numpy as np
from panda3d.core import LPoint3f, LQuaternionf, LVecBase3f, LVecBase4f, LVector3f

from . import config as cfg
from .items import ROCKET_FUSE, ROCKET_NOZZLE, make_item
from .stats import ROCKET

COLOURS = dict(red=(1.0, 0.16, 0.10), green=(0.20, 1.0, 0.28), blue=(0.24, 0.44, 1.0), yellow=(1.0, 0.84, 0.16),
               violet=(0.80, 0.28, 1.0))
GRAVITY = 9.81
HEAD = 0.80             # (from the foot of the stick to the tip of its head, metres)


def _quat_to(ax, ay, az):
    """The turn that brings the rocket's own up (+Z) onto the direction (ax, ay, az) (of length 1)."""
    q = LQuaternionf()
    s = math.hypot(ax, ay)
    if s > 1e-6:
        q.setFromAxisAngle(math.degrees(math.atan2(s, az)), LVector3f(-ay / s, ax / s, 0.0))
    return q


class Rocket:
    reach = 2.6

    def __init__(self, game, x, y, z, axis):
        self.game = game
        self.pos = (x, y, z)            # where it stands: the ground at the foot of its stick
        self.axis = axis                # its lean (a little off the upright: no stick is quite straight)
        self.state = "set"              # set, fuse, flying
        self.t = 0.0
        self.owner = None
        self.colour = None
        self.burst_at = 0.0
        self.p = None                   # in flight: the foot of the stick, and its pace
        self.v = None
        self.wobble = ROCKET["wobble"]  # (one shot from the rocket tube wobbles more)
        self.root = game.rockets.root.attachNewNode("rocket")
        s = ROCKET["sink"]
        self.root.setPos(x - axis[0] * s, y - axis[1] * s, z - axis[2] * s)
        self.root.setQuat(_quat_to(*axis))
        self.model = make_item(game.gfx, "rocket", self.root)

    # ------------------------------------------------------------------ what the ranger does
    def focus(self):
        x, y, z = self.pos
        return x, y, z + 0.45

    def prompt(self, game):
        return "Light the rocket" if self.state == "set" else None

    def interact(self, game):
        if self.state != "set":
            return
        self.state = "fuse"
        self.t = 0.0
        self.owner = game.player
        game.sound.play("rocket_fuse", 1.0, self._world(ROCKET_FUSE))
        if not game.flags.get("rocket_lit"):
            game.flags["rocket_lit"] = True
            game.message("The fuse spits and hisses. Stand back!")

    def _world(self, local):
        m = self.root.getMat(self.game.render)
        q = m.xformPoint(LPoint3f(*local))
        return q[0], q[1], q[2]

    def destroy(self):
        self.root.removeNode()

    # ------------------------------------------------------------------ the fuse and the flight
    def update(self, dt):
        """Returns False when it is gone (burst, or drowned)."""
        game = self.game
        fx = game.effects
        if self.state == "set":
            return True
        self.t += dt
        if self.state == "fuse":
            tip = self._world(ROCKET_FUSE)
            k = max(1, int(dt * 90.0))
            pos = np.tile(np.array(tip, dtype=np.float32), (k, 1))
            vel = np.random.normal(0.0, 0.9, (k, 3)).astype(np.float32) + (0.0, 0.0, 0.6)
            fx.sky.spawn_many(pos, vel, 0.010, (1.0, 0.78, 0.38, 1.0), np.random.uniform(0.15, 0.35, k), 3.0, 0.8)
            if self.t >= ROCKET["fuse"]:
                self._launch()
            return True
        return self._fly(dt)

    def _launch(self):
        game = self.game
        rng = game.rng
        self.state = "flying"
        self.t = 0.0
        self.colour = rng.choice(tuple(COLOURS))
        self.burst_at = rng.uniform(*ROCKET["burst"])
        s = ROCKET["sink"]
        x, y, z = self.pos
        a = self.axis
        self.p = [x - a[0] * s, y - a[1] * s, z - a[2] * s]
        self.v = [0.0, 0.0, 0.0]
        game.sound.play("rocket_launch", 1.0, (x, y, z + 1.0))
        game.creatures.hear_noise(x, y, z, ROCKET["noise"] * 0.3)

    def _fly(self, dt):
        game = self.game
        fx = game.effects
        rng = game.rng
        p, v = self.p, self.v
        sp = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
        d = (v[0] / sp, v[1] / sp, v[2] / sp) if sp > 2.0 else self.axis
        burning = self.t < ROCKET["burn"]
        a = [0.0, 0.0, -GRAVITY]
        if burning:
            th = ROCKET["thrust"]
            w = self.wobble
            a = [a[0] + d[0] * th + rng.gauss(0.0, w), a[1] + d[1] * th + rng.gauss(0.0, w), a[2] + d[2] * th]
        drag = 1.0 - ROCKET["drag"] * dt
        for i in range(3):
            v[i] = (v[i] + a[i] * dt) * drag
        x0, y0, z0 = p
        p = [x0 + v[0] * dt, y0 + v[1] * dt, z0 + v[2] * dt]
        sp = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2]) or 1.0
        d = (v[0] / sp, v[1] / sp, v[2] / sp)
        # its head: what it strikes on its way
        h0 = (x0 + d[0] * HEAD, y0 + d[1] * HEAD, z0 + d[2] * HEAD)
        h1 = (p[0] + d[0] * HEAD, p[1] + d[1] * HEAD, p[2] + d[2] * HEAD)
        if self.t > 0.05:
            hit = game.world.physics.segment_hit(h0, h1)
            if hit is not None:
                t, kind = hit
                at = (h0[0] + (h1[0] - h0[0]) * t, h0[1] + (h1[1] - h0[1]) * t, h0[2] + (h1[2] - h0[2]) * t)
                if kind == "water" or at[2] < cfg.WATER_LEVEL:
                    return self._drown(at)
                game.sound.play("hit_wood" if kind == "tree" else "hit_stone", 0.8, at, 1.2)
                game.rockets.burst(at, self.colour, self.owner)
                return False
            struck = self._strikes(h1)
            if struck:
                game.rockets.burst(h1, self.colour, self.owner)
                return False
        self.p = p
        self.root.setPos(p[0], p[1], p[2])
        self.root.setQuat(_quat_to(*d))
        # its tail: a spray of sparks and smoke while it burns, a thin trail of sparks after
        noz = self._world(ROCKET_NOZZLE)
        if burning:
            k = max(2, int(dt * 260.0))
            pos = np.array(noz, dtype=np.float32) + np.random.normal(0.0, 0.03, (k, 3)).astype(np.float32)
            vel = (np.random.normal(0.0, 1.2, (k, 3)) - np.array(d) * np.random.uniform(4.0, 9.0, (k, 1))).astype(np.float32)
            fx.sky.spawn_many(pos, vel, np.random.uniform(0.02, 0.05, k), (1.0, 0.80, 0.42, 1.0),
                              np.random.uniform(0.2, 0.55, k), 4.0, 1.5)
            fx.sky.spawn(noz, (0.0, 0.0, 0.0), 0.16, (1.0, 0.75, 0.35, 0.9), 0.05)
            if rng.random() < dt * 30.0:
                g = 0.62 * (0.34 + 0.66 * fx.daylight)
                fx.soft.spawn(noz, (rng.gauss(0.0, 0.2), rng.gauss(0.0, 0.2), 0.0), 0.10, (g, g, g, 0.35),
                              rng.uniform(1.5, 2.6), -0.05, 0.6, 0.35)
        else:
            k = max(1, int(dt * 60.0))
            pos = np.tile(np.array(noz, dtype=np.float32), (k, 1))
            vel = np.random.normal(0.0, 0.5, (k, 3)).astype(np.float32)
            fx.sky.spawn_many(pos, vel, 0.035, (1.0, 0.72, 0.35, 1.0), np.random.uniform(0.3, 0.6, k), 3.0, 1.0)
        if self.t >= self.burst_at:
            game.rockets.burst(tuple(p), self.colour, self.owner)
            return False
        return True

    def _strikes(self, at):
        """Has it run into somebody? They are hurt (and it bursts there)."""
        game = self.game
        x, y, z = at
        for c in game.creatures.all:
            if c.removed or not c.alive or abs(c.x - x) > 1.5 or abs(c.y - y) > 1.5:
                continue
            if math.hypot(c.x - x, c.y - y) < c.radius + 0.12 and c.z - 0.1 < z < c.z + 1.9 * getattr(c, "size", 1.0):
                killed = c.take_damage(ROCKET["strike"], self.owner, self.pos, "blast", "body")
                if self.owner is game.player and not c.spared:
                    game.on_player_hit(c, killed, None)
                return True
        p = game.player
        if p.alive and self.owner is not p and math.hypot(p.x - x, p.y - y) < 0.45 and p.z - 0.1 < z < p.z + 1.85:
            p.take_hit(ROCKET["strike"], None, kind="blast")
            return True
        return False

    def _drown(self, at):
        game = self.game
        game.effects.burst("splash", at, (0.0, 0.0, 1.0), 0.7)
        game.sound.play("splash", 0.6, at, 1.3)
        game.sound.play("sizzle", 0.6, at, 1.3)
        if self.owner is game.player:
            game.message("The rocket goes into the water and is out.")
        return False


class _Shell:
    """The stars of one burst: each flies out, slows, sinks and fades, leaving a short trail."""

    def __init__(self, pos, colour, rng):
        n = ROCKET["stars"]
        u = rng.normal(0.0, 1.0, (n, 3))
        u /= np.linalg.norm(u, axis=1, keepdims=True)
        speed = ROCKET["star_speed"] * rng.uniform(0.85, 1.08, (n, 1))
        self.pos = np.tile(np.array(pos, dtype=np.float32), (n, 1))
        self.vel = (u * speed).astype(np.float32)
        lo, hi = ROCKET["star_life"]
        self.life = rng.uniform(lo, hi, n).astype(np.float32)
        self.span = self.life.copy()
        col = np.array(colour, dtype=np.float32)
        self.col = np.clip(col[None, :] * rng.uniform(0.85, 1.1, (n, 1)), 0.0, 1.0).astype(np.float32)
        self.t = 0.0
        self.trail_t = 0.0
        self.crackled = False


class _Flash:
    """The light of a burst on the land below: one of the two fire lights of the shaders, while it lasts."""

    def __init__(self, game, pos, colour):
        self.game = game
        self.pos = pos
        self.colour = colour
        self.t = 0.0
        self.lit = True

    def shine(self, slot):
        k = ROCKET["light"] * math.exp(-self.t / ROCKET["light_fade"]) * (1.0 if self.t > 0.12 else 1.8)
        c = self.colour
        name = "u_plight" if slot == 1 else "u_plight2"
        gfx = self.game.gfx
        gfx.set_input(name + "_pos", LVecBase4f(self.pos[0], self.pos[1], self.pos[2], ROCKET["light_radius"]))
        gfx.set_input(name + "_color", LVecBase3f(c[0] * k, c[1] * k, c[2] * k))


class Rockets:
    """The rockets the ranger has set up, those in the air, and the bursts in the sky."""

    def __init__(self, game):
        self.game = game
        self.root = game.world.root.attachNewNode("rockets")
        self.all = []
        self.shells = []
        self.flashes = []
        self.rng = np.random.default_rng(77)

    def clear(self):
        for r in self.all:
            r.destroy()
        self.all = []
        self.shells = []
        for f in self.flashes:
            if f in self.game.world.lights:
                self.game.world.lights.remove(f)
        self.flashes = []

    def set_up(self, item):
        """Set a rocket from the pack into the ground before the ranger. True if it stands."""
        game = self.game
        p = game.player
        ter = game.world.terrain
        phys = game.world.physics
        fx, fy = -math.sin(math.radians(p.yaw)), math.cos(math.radians(p.yaw))
        x, y = p.x + fx * 1.1, p.y + fy * 1.1
        z = ter.height(x, y)
        ok = (not p.swimming and p.on_ground and abs(z - p.z) < 0.6 and abs(phys.ground(x, y, p.z) - z) < 0.05
              and ter.water_level(x, y) < z - 0.02 and not ter.in_river(x, y))
        for c in phys.nearby(x, y, 1.0):
            if math.hypot(c.x - x, c.y - y) < c.r + 0.15:
                ok = False
        if any(math.hypot(r.pos[0] - x, r.pos[1] - y) < 0.25 for r in self.all if r.state == "set"):
            ok = False
        if not ok:
            game.message("The rocket will not stand here.")
            return False
        if game.state == "inventory":
            game.close_inventory()
        p.inventory.remove(item, 1)
        lean = math.radians(game.rng.uniform(0.0, ROCKET["tilt"]))
        b = game.rng.uniform(0.0, math.tau)
        axis = (math.sin(lean) * math.cos(b), math.sin(lean) * math.sin(b), math.cos(lean))
        r = Rocket(game, x, y, z, axis)
        self.all.append(r)
        game.sound.play("hit_ground", 0.4, r.pos, 1.4)
        if not game.flags.get("rocket_set"):
            game.flags["rocket_set"] = True
            game.message("You push the rocket's stick into the ground. Look at it and press %s to light it."
                         % game.key_label("use"))
        p.pack_changed()
        return True

    def fire(self, foot, axis, speed, owner, wobble, burst):
        """A rocket shot from the rocket tube: already flying from `foot` (the foot of its stick) along `axis`."""
        game = self.game
        r = Rocket(game, foot[0], foot[1], foot[2], axis)
        r.state = "flying"
        r.t = 0.0
        r.owner = owner
        r.colour = game.rng.choice(tuple(COLOURS))
        r.burst_at = game.rng.uniform(*burst)
        r.wobble = wobble
        r.p = list(foot)
        r.v = [axis[0] * speed, axis[1] * speed, axis[2] * speed]
        r.root.setPos(*foot)
        self.all.append(r)
        return r

    # ------------------------------------------------------------------ the burst
    def burst(self, pos, colour, owner):
        """It bursts: a flash, a ball of stars in its colour, the bang and a crackle after it; it hurts those
        near it, frightens the beasts far round, and people hear it."""
        game = self.game
        fx = game.effects
        col = COLOURS[colour]
        x, y, z = pos
        game.sound.play("firework", 1.0, pos)
        fx.sky.spawn(pos, (0.0, 0.0, 0.0), 5.0, (1.0, 0.95, 0.85, 1.0), 0.12)
        fx.sky.spawn(pos, (0.0, 0.0, 0.0), 9.0, (col[0], col[1], col[2], 0.55), 0.35)
        self.shells.append(_Shell(pos, col, self.rng))
        dark = 0.34 + 0.66 * fx.daylight
        for _ in range(8):
            g = game.rng.uniform(0.5, 0.65) * dark
            fx.soft.spawn((x + game.rng.gauss(0.0, 1.0), y + game.rng.gauss(0.0, 1.0), z + game.rng.gauss(0.0, 1.0)),
                          (game.rng.gauss(0.0, 0.4), game.rng.gauss(0.0, 0.4), 0.2), game.rng.uniform(1.2, 2.2),
                          (g, g, g, 0.30), game.rng.uniform(4.0, 7.0), -0.02, 0.4, 0.5)
        flash = _Flash(game, pos, col)
        self.flashes.append(flash)
        game.world.lights.append(flash)
        self._harm(pos, owner)
        gz = game.world.terrain.height(x, y)
        if z - gz < 1.5:
            fx.stains.add((x, y, gz), (0.0, 0.0, 1.0), 0.7, (0.07, 0.06, 0.05, 0.85))      # the ground scorched
        game.creatures.alarm_animals(x, y, ROCKET["fear"], x, y, None, fire=True)
        game.creatures.hear_noise(x, y, gz, ROCKET["noise"])

    def _harm(self, pos, owner):
        game = self.game
        x, y, z = pos
        R = ROCKET["radius"]
        phys = game.world.physics
        by_player = owner is game.player

        def harm(d, at):
            if d >= R:
                return 0.0
            f = 1.0 - (1.0 - ROCKET["edge"]) * (d / R)
            if not phys.line_of_sight((x, y, z + 0.1), at):
                f *= 0.4                                    # behind cover
            return ROCKET["damage"] * f

        for c in list(game.creatures.all):
            if c.removed or not c.alive or c.spared or abs(c.x - x) > R + 2.0 or abs(c.y - y) > R + 2.0:
                continue
            cz = c.z + 0.6
            d = max(0.0, math.sqrt((c.x - x) ** 2 + (c.y - y) ** 2 + (cz - z) ** 2) - c.radius)
            dmg = harm(d, (c.x, c.y, cz))
            if dmg <= 0.0:
                continue
            killed = c.take_damage(dmg, owner, (x, y, z), "blast", "body")
            game.effects.burst("blood", (c.x, c.y, cz), (c.x - x, c.y - y, 0.5), 0.8)
            if by_player:
                game.on_player_hit(c, killed, "deadly" if killed else None)
        p = game.player
        if p.alive:
            pz = p.z + 0.9
            d = math.sqrt((p.x - x) ** 2 + (p.y - y) ** 2 + (pz - z) ** 2)
            dmg = harm(max(0.0, d - 0.3), (p.x, p.y, pz))
            if dmg > 0.0:
                p.take_hit(dmg, owner if owner is not p else None, kind="blast")
                if not p.alive and by_player:
                    game.message("You were too close to your own rocket.")
            p.shake = max(p.shake, min(0.6, max(0.0, 1.0 - d / 60.0) * 0.7))

    # ------------------------------------------------------------------ each frame
    def update(self, dt):
        for r in list(self.all):
            if not r.update(dt):
                self.all.remove(r)
                r.destroy()
        sky = self.game.effects.sky
        for s in list(self.shells):
            s.t += dt
            s.vel[:, 2] -= ROCKET["star_grav"] * dt
            s.vel *= 1.0 - min(1.0, ROCKET["star_drag"] * dt)
            s.pos += s.vel * dt
            s.life -= dt
            alive = s.life > 0.0
            if not alive.any():
                self.shells.remove(s)
                continue
            s.trail_t -= dt
            if s.trail_t <= 0.0:
                s.trail_t += 1.0 / 30.0
                f = np.clip(s.life[alive] / s.span[alive], 0.0, 1.0)
                k = len(f)
                white = max(0.0, 1.0 - s.t / 0.25) * 0.5               # white hot at first
                col = s.col[alive] + (1.0 - s.col[alive]) * white
                a = np.sqrt(f)
                if s.t > 1.0:                                           # they twinkle as they die
                    a = a * (np.random.random(k) < 0.75)
                c4 = np.concatenate([col, a[:, None]], axis=1).astype(np.float32)
                sky.spawn_many(s.pos[alive], s.vel[alive] * 0.05, 0.20 + 0.30 * f, c4, np.full(k, 0.42, np.float32),
                               0.5, 0.0, -0.25)
            if not s.crackled and s.t > ROCKET["crackle"]:
                s.crackled = True
                idx = np.nonzero(alive)[0]
                idx = idx[np.random.random(len(idx)) < 0.4]
                k = len(idx)
                jitter = np.random.normal(0.0, 0.8, (k, 3)).astype(np.float32)
                sky.spawn_many(s.pos[idx] + jitter, np.zeros((k, 3), np.float32), 0.35, (1.0, 0.97, 0.85, 1.0),
                               np.random.uniform(0.04, 0.12, k))
        lights = self.game.world.lights
        for f in list(self.flashes):
            f.t += dt
            if f.t > ROCKET["light_fade"] * 4.0:
                f.lit = False
                self.flashes.remove(f)
                if f in lights:
                    lights.remove(f)

    # ------------------------------------------------------------------ saving (those that stand, unlit)
    def to_save(self):
        return [[round(v, 2) for v in r.pos] + [round(v, 4) for v in r.axis] for r in self.all if r.state == "set"]

    def from_save(self, data):
        self.clear()
        for d in data or ():
            try:
                x, y, z, ax, ay, az = (float(v) for v in d)
            except (TypeError, ValueError):
                continue
            self.all.append(Rocket(self.game, x, y, z, (ax, ay, az)))
