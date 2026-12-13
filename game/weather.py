"""The weather: now and then a shower of rain passes over the valley.

Which showers fall on a day, when and how hard, follows from the world's seed and the day alone (showers()),
so that the rain need not be saved: only how wet the ground is (wet), which rises while it rains and dries
slowly after. While it rains the light is duller and the sky greyer (Sky.set_rain), drops fall round the
eye (Rain), the rain is heard (Sound: the loop "rain"), and the swamp's mud is deeper and wider (mud(), for
Player._move and Sound.surface)."""
import math
import random

import numpy as np

from . import config as cfg
from .effects import _Layer
from .mathutil import clamp, smoothstep
from .stats import WEATHER

FALL = (7.0, 9.5)               # how fast the drops fall (m/s)
TRAIL = 0.09                    # a drop is seen as a streak as long as it falls in this many seconds
COLUMN = 15.0                   # the height of the air round the eye in which drops are drawn (m)
DRIFT = 1.4                     # how fast the wind blows them aslant (m/s)
DROP_ALPHA = 0.60               # how plainly one drop is seen


def showers(day):
    """The showers of a day: [(start, end, strength)], start and end in hours since the game began."""
    w = WEATHER
    rng = random.Random(cfg.WORLD_SEED * 7919 + day * 104729 + 17)
    r = rng.random()
    none, one, _two = w["showers"]
    count = 0 if r < none else (1 if r < none + one else 2)
    out = []
    for _ in range(count):
        start = rng.uniform(0.0, 24.0)
        length = rng.uniform(*w["minutes"]) / 60.0
        strength = rng.uniform(*w["strength"])
        if day == 0 and start < 18.5:
            continue                    # (the first afternoon stays dry: the ranger sets out under a clear sky)
        out.append((day * 24.0 + start, day * 24.0 + start + length, strength))
    return out


class Rain:
    """The drops round the eye: thin pale streaks, one mesh, moved every frame. Each drop keeps its place in a
    square of the land that moves with the eye, so that walking through the rain does not drag it along."""

    def __init__(self, gfx):
        self.n = WEATHER["streaks"]
        self.layer = _Layer(gfx, "sprite", False, self.n)
        self.layer.np.hide()
        rng = np.random.default_rng(cfg.WORLD_SEED + 71)
        reach = WEATHER["reach"]
        self.home = rng.uniform(0.0, 2.0 * reach, (self.n, 2)).astype(np.float32)
        self.phase = rng.uniform(0.0, COLUMN, self.n).astype(np.float32)
        self.speed = rng.uniform(*FALL, self.n).astype(np.float32)
        self.shade = rng.uniform(0.82, 1.0, self.n).astype(np.float32)
        self.order = rng.permutation(self.n)          # (the first drops to fall in light rain lie all about)
        self.shown = False

    def hide(self):
        if self.shown:
            self.shown = False
            self.layer.np.hide()

    def update(self, t, rain, eye, ter):
        k = int(self.n * min(1.0, rain))
        if k < 4:
            self.hide()
            return
        if not self.shown:
            self.shown = True
            self.layer.np.show()
        idx = self.order[:k]
        reach = WEATHER["reach"]
        ex, ey, ez = eye
        x = ex - reach + np.mod(self.home[idx, 0] - (ex - reach), 2.0 * reach)
        y = ey - reach + np.mod(self.home[idx, 1] - (ey - reach), 2.0 * reach)
        speed = self.speed[idx]
        fall = np.mod(self.phase[idx] + t * speed, COLUMN)
        z = ez + COLUMN * 0.55 - fall
        wx, wy = 0.88, 0.47                          # (the way the clouds go: Sky.WIND)
        x = x + wx * DRIFT * fall / speed
        y = y + wy * DRIFT * fall / speed
        p = np.stack([x, y, z], axis=1).astype(np.float32)
        d = np.stack([np.full(k, wx * DRIFT), np.full(k, wy * DRIFT), -speed], axis=1)
        d /= np.linalg.norm(d, axis=1)[:, None]
        half = (speed * TRAIL * 0.5)[:, None]
        u = d * half
        view = p - np.array(eye, dtype=np.float32)
        dist = np.linalg.norm(view, axis=1)
        side = np.cross(d, view)
        side /= np.maximum(np.linalg.norm(side, axis=1), 1e-5)[:, None]
        side *= (0.008 + 0.0040 * dist)[:, None]          # (far ones a little wider, or they would flicker away)
        quad = np.stack([p - side - u, p + side - u, p + side + u, p - side + u], axis=1).reshape(-1, 3)
        data = self.layer.data
        data["pos"][:k * 4] = quad
        data["pos"][k * 4:] = 0.0
        # none below the ground or the water, and none right before the eye
        floor = np.maximum(ter.heights(x, y), ter.waters(x, y))
        a = DROP_ALPHA * self.shade[idx] * (z - half[:, 0] > floor) * np.clip((dist - 0.5) / 1.5, 0.0, 1.0)
        a *= np.clip(1.0 - dist / (reach * 1.1), 0.0, 1.0) ** 0.5
        col = np.empty((k, 4), dtype=np.float32)
        col[:, 0] = 0.86 * self.shade[idx]
        col[:, 1] = 0.89 * self.shade[idx]
        col[:, 2] = 0.94 * self.shade[idx]
        col[:, 3] = a
        c8 = np.clip(col * 255.0 + 0.5, 0, 255).astype(np.uint8)
        data["col"][:k * 4] = np.repeat(c8, 4, axis=0)
        data["col"][k * 4:] = 0
        self.layer.upload()



class Weather:
    def __init__(self, game):
        self.game = game
        self.ter = game.world.terrain
        self.rain = 0.0                 # how hard it rains now (0 .. 1)
        self.heard = 0.0                # ... and how much of it reaches the ears (none under water or rock, less under a roof)
        self.covered = False            # the eye is under water or under the rock: no rain reaches it ...
        self.roofed = False             # ... or under a roof (for the ranger's wet clothes, Player._clothes)
        self.wet = 0.0                  # how wet the ground is (0 .. 1)
        self.soaked = None              # the hour (since the game began) it was last soaked through (for Flush)
        self.last = None                # the hour (since the game began) the ground was last reckoned at
        self.t = 0.0
        self._days = {}
        self.drops = Rain(game.gfx)

    # ------------------------------------------------------------------ the showers
    def _showers(self, day):
        if day not in self._days:
            if len(self._days) > 8:
                self._days.clear()
            self._days[day] = showers(day)
        return self._days[day]

    def rain_at(self, hours):
        """How hard it rains at this hour since the game began (0 .. 1)."""
        day = int(hours // 24.0)
        ramp = WEATHER["ramp"]
        best = 0.0
        for d in (day - 1, day):
            if d < 0:
                continue
            for start, end, strength in self._showers(d):
                if start <= hours <= end:
                    k = smoothstep(start, start + ramp, hours) * (1.0 - smoothstep(end - ramp, end, hours))
                    k *= 0.86 + 0.14 * math.sin(hours * 47.0 + start)      # (it comes in gusts)
                    best = max(best, strength * k)
        return best

    def mud(self, x, y):
        """How soft the mud is at a place (terrain.swamp), deeper and wider while the ground is wet: 0 ..
        WEATHER["mud_most"]."""
        s, m = self.ter.swamp(x, y)
        if self.wet <= 0.0 or s <= 0.0:
            return m
        w = WEATHER
        return min(w["mud_most"], m * (1.0 + w["mud_boost"] * self.wet) + w["mud_spread"] * self.wet * s)

    # ------------------------------------------------------------------ saving
    def reset(self):
        self.wet = 0.0
        self.last = None
        self.soaked = None

    def to_save(self):
        return round(self.wet, 3)

    def from_save(self, wet):
        try:
            self.wet = clamp(float(wet or 0.0), 0.0, 1.0)
        except (TypeError, ValueError):
            self.wet = 0.0
        self.last = None
        self.soaked = None

    # ------------------------------------------------------------------ every frame
    def _soak(self, now):
        """The ground gets wet while it rains and dries after; a sleep is reckoned in steps. When it gets
        soaked through, the hour is kept (soaked): mushrooms come up some hours after (flush.py)."""
        if self.last is None or now < self.last or now - self.last > 72.0:
            self.last = now
            return
        h = now - self.last
        steps = max(1, int(math.ceil(h / 0.1)))
        step = h / steps
        w = WEATHER
        for i in range(steps):
            r = self.rain_at(self.last + (i + 0.5) * step) if steps > 1 else self.rain
            if r > 0.02:
                before = self.wet
                self.wet = min(1.0, self.wet + w["soak"] * r * step)
                if before < w["soaked"] <= self.wet:
                    self.soaked = self.last + (i + 1) * step
            else:
                self.wet = max(0.0, self.wet - w["dry"] * step)
        self.last = now

    def _roofed(self, eye):
        """Whether the eye is under a roof: in the farmhouse, the stable or Selene's hut, or in the tower
        under what is left of its upper floor (or a turn of its stair)."""
        world = self.game.world
        x, y, z = eye
        for b in world.farm.structures + [world.glade.hut]:
            top = b.roof_top(x, y)
            if top is not None and z < top:
                return True
        return any(z0 > z for z0, _z1 in world.tower.solids(x, y))

    def update(self, dt):
        game = self.game
        sky = game.world.sky
        now = sky.total_hours()
        self.rain = self.rain_at(now)
        self._soak(now)
        sky.set_rain(self.rain)
        self.t += dt
        cam = game.camera.getPos(game.render)
        eye = (cam[0], cam[1], cam[2])
        span = self.ter.roof_span(eye[0], eye[1])
        covered = sky.underwater or (span is not None and eye[2] < span[0])
        roofed = not covered and self._roofed(eye)
        self.covered, self.roofed = covered, roofed
        self.heard = 0.0 if covered else self.rain * (WEATHER["roofed"] if roofed else 1.0)
        if covered or roofed or self.rain <= 0.0:
            self.drops.hide()
            return
        self.drops.update(self.t, self.rain, eye, self.ter)
