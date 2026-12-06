"""Burning oil (the user's wish, 2026-12-06): where an incendiary bomb shatters, its oil burns for
FIREBOMB["burn"] seconds. On the ground it is a pool of fire; on a wall (a rock, a trunk, the tower's
stones) the burning oil runs down it and burns on at its foot, the wall burning above it as it goes.
Whoever is in the fire is set alight, and tries to get out of it; and everyone walks round a fire rather
than through it (steer, from Creature.walk). A direct hit sets the one it struck alight at once: people
mostly scream and run about wildly while they burn (Creature.panic), beasts bolt. The ranger in the fire is
hurt as long as he stands in it. The light of the fire falls on what is round it."""
import math

import numpy as np
from panda3d.core import LVecBase3f, LVecBase4f

from .stats import FIREBOMB


class _Pool:
    def __init__(self, x, y, z, r, owner, top=None, n=0):
        self.x, self.y, self.z = x, y, z        # its middle on the ground
        self.r = r
        self.owner = owner
        self.top = top                          # on a wall: (x, y, z) where it struck, the oil runs down from there
        self.t = 0.0
        self.lit = True                         # (as a light: see World.update)
        self.pos = (x, y, z + 0.4)
        self.key = "oilfire%d" % n
        self.told = False

    def strength(self):
        """0 .. 1: it flares up, burns, and dies down at the end."""
        life = FIREBOMB["burn"]
        k = min(1.0, self.t / 0.25) * min(1.0, (life - self.t) / 1.5)
        if self.top is not None:
            k *= min(1.0, 0.25 + self.t / FIREBOMB["run"])     # (the oil is still running down)
        return max(0.0, k)

    def shine(self, slot):
        k = FIREBOMB["light"] * self.strength() * (0.85 + 0.15 * math.sin(self.t * 13.0) * math.sin(self.t * 7.3 + 1.0))
        name = "u_plight" if slot == 1 else "u_plight2"
        gfx = self.game.gfx
        gfx.set_input(name + "_pos", LVecBase4f(self.x, self.y, self.z + 0.6, FIREBOMB["light_radius"]))
        gfx.set_input(name + "_color", LVecBase3f(1.0 * k, 0.55 * k, 0.2 * k))


class FirePools:
    def __init__(self, game):
        self.game = game
        self.pools = []
        self.quiet = []                         # (the crackle of fires that are out, fading)
        self.tick = 0.0
        self.n = 0

    def clear(self):
        lights = self.game.world.lights
        for p in self.pools:
            if p in lights:
                lights.remove(p)
            self.game.sound._loop(p.key, "fire", 0.0, 1.0, p.pos)
        self.pools = []

    # ------------------------------------------------------------------ where it shatters
    def ground(self, pos, owner, r=None):
        """A pool of burning oil on the ground."""
        x, y, _ = pos
        z = self.game.world.physics.ground(x, y, pos[2] + 0.3)
        self._add(_Pool(x, y, z, r or FIREBOMB["radius"], owner, n=self._n()))

    def wall(self, pos, d, owner):
        """On a wall: it burns where it struck, and runs down it to the foot and burns there."""
        hl = math.hypot(d[0], d[1]) or 1.0
        bx, by = -d[0] / hl, -d[1] / hl                 # (back from the wall, the way it came)
        x, y = pos[0] + bx * 0.35, pos[1] + by * 0.35
        z = self.game.world.physics.ground(x, y, pos[2] + 0.3)
        if pos[2] - z < 0.6:
            self._add(_Pool(x, y, z, FIREBOMB["radius"], owner, n=self._n()))
            return
        self._add(_Pool(x, y, z, FIREBOMB["radius"] * 0.75, owner, top=(pos[0] + bx * 0.08, pos[1] + by * 0.08, pos[2]),
                        n=self._n()))

    def _n(self):
        self.n += 1
        return self.n

    def _add(self, pool):
        pool.game = self.game
        self.pools.append(pool)
        self.game.world.lights.append(pool)
        game = self.game
        game.creatures.alarm_animals(pool.x, pool.y, FIREBOMB["fear"], pool.x, pool.y, None, fire=True)

    # ------------------------------------------------------------------ set alight
    def ignite(self, c, owner, origin, direct=False):
        """A creature is set alight: it burns (as from a fire arrow, longer for a direct hit). Struck
        straight by the bottle it mostly panics: a person screams and runs about wildly, a beast bolts. Caught
        in the fire it only gets out of it (see steer)."""
        game = self.game
        if c.spared or not c.alive:
            return
        per_second, seconds = FIREBOMB["direct"] if direct else FIREBOMB["catch"]
        c.take_damage(FIREBOMB["impact"] if direct else 1.0, owner, origin, "fire", "body")   # (they know who)
        if not c.alive:
            return
        c.set_alight(per_second, seconds, owner)
        if direct and game.rng.random() < FIREBOMB["panic"]:
            c.panic(seconds * 0.85, origin)

    # ------------------------------------------------------------------ keeping out of it
    def steer(self, c, heading, look=1.0):
        """The heading a creature takes instead, so as not to walk into a burning pool: in one, straight out
        of it; heading into one, round its edge (on the side nearer the way it wanted to go)."""
        for p in self.pools:
            if p.strength() < 0.15:
                continue
            dx, dy = c.x - p.x, c.y - p.y
            d = math.hypot(dx, dy)
            R = p.r + c.radius + 0.35
            if d > R + look + 1.0:
                continue
            away = math.degrees(math.atan2(-dx, dy))      # (headings as heading_to gives them)
            if d < R - 0.1:
                return away                                 # out of it, the shortest way
            fx, fy = -math.sin(math.radians(heading)), math.cos(math.radians(heading))
            nx, ny = c.x + fx * look - p.x, c.y + fy * look - p.y
            if math.hypot(nx, ny) < R:
                left, right = away + 90.0, away - 90.0
                off = lambda h: abs((h - heading + 180.0) % 360.0 - 180.0)  # noqa: E731
                return left if off(left) < off(right) else right
        return heading

    # ------------------------------------------------------------------ each frame
    def update(self, dt):
        game = self.game
        self.tick -= dt
        hurt = self.tick <= 0.0
        if hurt:
            self.tick += 0.25
        for p in list(self.pools):
            p.t += dt
            if p.t >= FIREBOMB["burn"]:
                self.pools.remove(p)
                if p in game.world.lights:
                    game.world.lights.remove(p)
                self.quiet.append([p.key, p.pos, 2.5])
                continue
            k = p.strength()
            game.sound._loop(p.key, "fire", 2.2 * k, dt, p.pos)
            self._flames(p, k, dt)
            if hurt and k > 0.2:
                self._harm(p, k)
        for q in list(self.quiet):
            q[2] -= dt
            game.sound._loop(q[0], "fire", 0.0, dt, q[1])
            if q[2] <= 0.0:
                self.quiet.remove(q)

    def _flames(self, p, k, dt):
        fx = self.game.effects
        rng = np.random
        # on the ground: flames over the pool (fewer as it dies down), dark smoke over them
        n = int(rng.poisson(p.r * p.r * 38.0 * k * dt))
        if n > 0:
            a = rng.uniform(0.0, math.tau, n)
            r = p.r * np.sqrt(rng.random(n)) * (0.5 + 0.5 * min(1.0, p.t / 0.6))
            pos = np.stack([p.x + np.cos(a) * r, p.y + np.sin(a) * r, np.full(n, p.z + 0.05)], axis=1).astype(np.float32)
            vel = np.stack([rng.normal(0.0, 0.15, n), rng.normal(0.0, 0.15, n), rng.uniform(1.0, 2.2, n)], axis=1).astype(np.float32)
            col = np.stack([np.ones(n), rng.uniform(0.10, 0.26, n), rng.uniform(0.0, 0.03, n), np.full(n, 0.5)], axis=1)
            fx.sky.spawn_many(pos, vel, rng.uniform(0.16, 0.32, n) * (0.6 + 0.4 * k), col.astype(np.float32),
                              rng.uniform(0.35, 0.75, n), -1.0, 0.8, -0.18)
        if rng.random() < dt * 9.0 * k:
            g = 0.16 * (0.34 + 0.66 * fx.daylight)
            fx.soft.spawn((p.x + rng.normal(0.0, p.r * 0.4), p.y + rng.normal(0.0, p.r * 0.4), p.z + 1.0),
                          (rng.normal(0.0, 0.15), rng.normal(0.0, 0.15), rng.uniform(0.8, 1.4)), rng.uniform(0.3, 0.5),
                          (g, g, g, 0.45), rng.uniform(2.5, 4.0), -0.08, 0.5, 0.35)
        if rng.random() < dt * 6.0 * k:
            fx.ember((p.x + rng.normal(0.0, p.r * 0.4), p.y + rng.normal(0.0, p.r * 0.4), p.z + 0.3))
        if p.top is None:
            return
        # on the wall: flames from where it struck down to the foot, and burning drops running down
        tx, ty, tz = p.top
        run = min(1.0, p.t / FIREBOMB["run"])
        low = tz + (p.z - tz) * run                     # how far down the oil has run
        n = max(1, int(rng.poisson(dt * 120.0 * k)))
        u = rng.random(n)
        z = tz + (low - tz) * u
        pos = np.stack([tx + (p.x - tx) * u * 0.6 + rng.normal(0.0, 0.2, n), ty + (p.y - ty) * u * 0.6 + rng.normal(0.0, 0.2, n),
                        z], axis=1).astype(np.float32)
        vel = np.stack([rng.normal(0.0, 0.1, n), rng.normal(0.0, 0.1, n), rng.uniform(0.6, 1.4, n)], axis=1).astype(np.float32)
        fx.sky.spawn_many(pos, vel, rng.uniform(0.14, 0.26, n), (1.0, 0.22, 0.02, 0.5), rng.uniform(0.3, 0.6, n), -0.8, 0.8, -0.15)
        if rng.random() < dt * 14.0 * k:
            fx.sky.spawn((tx + rng.normal(0.0, 0.1), ty + rng.normal(0.0, 0.1), tz), (0.0, 0.0, -0.6), 0.05,
                         (1.0, 0.62, 0.2, 1.0), max(0.2, (tz - p.z) / 2.2), 4.0, 0.0)

    def _harm(self, p, k):
        """Every quarter of a second: who is in the fire is set alight; the ranger is burnt."""
        game = self.game
        for c in game.creatures.all:
            if c.removed or not c.alive or c.spared or abs(c.x - p.x) > p.r + 2.0 or abs(c.y - p.y) > p.r + 2.0:
                continue
            if math.hypot(c.x - p.x, c.y - p.y) < p.r * 0.9 + c.radius and abs(c.z - p.z) < 1.0 and c.burn_t < 1.0:
                self.ignite(c, p.owner, (p.x, p.y, p.z))
        pl = game.player
        if pl.alive and math.hypot(pl.x - p.x, pl.y - p.y) < p.r * 0.9 + 0.3 and abs(pl.z - p.z) < 1.0:
            pl.take_hit(FIREBOMB["player"] * 0.25 * k, None, kind="fire")
            pl.shake = max(pl.shake, 0.15)
            if not p.told:
                p.told = True
                game.message("You are standing in burning oil!")
