"""Mushrooms after rain: some hours after a shower has soaked the ground (Weather.soaked), a flush of them comes
up in the wood (stats.FLUSH). Forest mushrooms, chanterelles, porcini and fly amanitas stand in clusters a metre
or two from the foot of the trees each kind keeps to, and now and then forest mushrooms stand in a fairy ring;
among them come up panther caps, which are taken for forest mushrooms and poison whoever eats them (they grow
nowhere else). Each cap stands a day or two, and withers if nobody picks it.

The caps are pickups with fixed ids of their own ("mf<flush>_<cap>"). Where they stand follows from the world's
seed and the number of the flush, when each comes up and withers from the hour the flush began, so that only
these are saved: how many flushes there have been, the hour the last began and the hour the next is due. Which
caps were picked is kept in Pickups.taken like everything else gathered, and forgotten when the flush is over.
They come up and wither out of the ranger's sight (but for a sleep or a loaded game); this is looked to every
two seconds, and the places of a flush are worked out once."""
import math
import random

import numpy as np

from . import config as cfg
from .pickups import hash_of
from .stats import FLUSH

PREFIX = "mf"           # the fixed ids of the caps: PREFIX + "<flush>_<cap>"
LOOK = 2.0              # seconds between two looks at the caps
SMELL = 9.0             # metres: so near the first flush the ranger notices it (once in a game)


def _hosts(ter, veg):
    """The trees of the valley's wood that mushrooms may come up by: [(x, y, kind)] (not at the edge of a wood)."""
    hosts = getattr(veg, "_flush_hosts", None)
    if hosts is not None:
        return hosts
    trees = [(x, y, kind) for x, y, kind in veg.tree_positions if math.hypot(x, y) < 112.0]
    if trees:
        xs = np.array([t[0] for t in trees])
        ys = np.array([t[1] for t in trees])
        dense = ter.forest_density(xs, ys)
        trees = [t for t, d in zip(trees, dense) if d >= 0.35]
    veg._flush_hosts = trees
    return trees


def _solid(veg):
    """A coarse grid of what stands in the way (trunks, rocks, props)."""
    solid = getattr(veg, "_flush_solid", None)
    if solid is None:
        solid = {}
        for c in veg.colliders:
            solid.setdefault((int(c.x // 4.0), int(c.y // 4.0)), []).append(c)
        veg._flush_solid = solid
    return solid


def flush_spots(ter, veg, n):
    """Where the caps of the n-th flush come up: [(item, count, x, y)], in groups at least FLUSH["spacing"] apart,
    on the forest floor and not on a path, in water, at the camp, the tower, Selene's glade or in the swamp."""
    f = FLUSH
    rng = np.random.default_rng(cfg.WORLD_SEED + 331 + 7919 * n)
    hosts = _hosts(ter, veg)
    solid = _solid(veg)
    keep_off = ((cfg.CAMP_POS, 14.0), (cfg.TOWER_POS, 16.0), (cfg.WITCH_POS, 20.0))

    def ok(x, y):
        if math.hypot(x, y) > 114.0 or ter.height(x, y) < 0.8 or ter.mask_at(ter.path_dist, x, y) < 2.0:
            return False
        if any(math.hypot(x - px, y - py) < r for (px, py), r in keep_off):
            return False
        if ter.swamp(x, y)[0] > 0.02 or ter.in_river(x, y) or ter.altered_at(x, y, 1.0):
            return False
        for i in range(int(x // 4.0) - 1, int(x // 4.0) + 2):
            for j in range(int(y // 4.0) - 1, int(y // 4.0) + 2):
                if any(math.hypot(c.x - x, c.y - y) < c.r + 0.35 for c in solid.get((i, j), ())):
                    return False
        return True

    groups = f["groups"]
    weights = np.array([g[1] for g in groups], dtype=np.float64)
    weights /= weights.sum()
    by_kind = [[h for h in hosts if h[2] in g[2]] for g in groups]
    want = int(rng.integers(f["caps"][0], f["caps"][1] + 1))
    out = []
    centres = []
    tries = 0
    while len(out) < want and tries < 300:
        tries += 1
        g = int(rng.choice(len(groups), p=weights))
        item, _w, _trees, (lo, hi) = groups[g]
        if not by_kind[g]:
            continue
        hx, hy, _kind = by_kind[g][int(rng.integers(len(by_kind[g])))]
        a = rng.uniform(0.0, math.tau)
        ring = item == "mushroom" and rng.random() < f["ring"]
        if ring:
            # a fairy ring, out in the open between the trees
            d = rng.uniform(3.0, 5.0)
            cx, cy = hx + math.cos(a) * d, hy + math.sin(a) * d
            r = rng.uniform(1.3, 2.2)
            m = int(rng.integers(7, 11))
            turn = rng.uniform(0.0, math.tau)
            pts = []
            for k in range(m):
                b = turn + k * math.tau / m + rng.uniform(-0.12, 0.12)
                rr = r * rng.uniform(0.92, 1.08)
                pts.append((cx + math.cos(b) * rr, cy + math.sin(b) * rr))
        else:
            # a cluster a metre or two from the foot of the tree
            d = rng.uniform(1.0, 2.2)
            cx, cy = hx + math.cos(a) * d, hy + math.sin(a) * d
            m = int(rng.integers(lo, hi + 1))
            pts = [(cx, cy)]
            for k in range(m - 1):
                b = rng.uniform(0.0, math.tau)
                rr = rng.uniform(0.4, 1.2)
                pts.append((cx + math.cos(b) * rr, cy + math.sin(b) * rr))
        looks = rng.random(len(pts))                # (which of the forest mushrooms are panther caps)
        if any(math.hypot(cx - qx, cy - qy) < f["spacing"] for qx, qy in centres):
            continue
        got = []
        for x, y in pts:
            if all(math.hypot(x - qx, y - qy) > 0.45 for qx, qy, _l in got) and ok(x, y):
                got.append((x, y, looks[len(got)]))
        if len(got) < (5 if ring else 2):
            continue
        centres.append((cx, cy))
        for x, y, look in got[:want - len(out)]:
            it = "panther_cap" if item == "mushroom" and look < f["lookalike"] else item
            out.append((it, 2 if it == "chanterelle" else 1, float(x), float(y)))
    return out


class Flush:
    def __init__(self, game):
        self.game = game
        self.n = 0                  # how many flushes have come up in this game
        self.start = None           # the hour (since the game began) the last of them began to come up
        self.due = None             # the hour the next comes up (the ground has been soaked)
        self.standing = {}          # fixed id -> the Pickup of a cap that stands now
        self._caps = None           # ((n, start), [(fixed id, item, count, (x, y, z), up, gone)]) of the last flush
        self._at = None             # the hour the caps were last looked to (None: at once, wherever he is)
        self._t = 0.0

    def reset(self):
        """A new game (the pickups are cleared and put out anew by the caller)."""
        self.n = 0
        self.start = None
        self.due = None
        self.standing = {}
        self._caps = None
        self._at = None
        self._t = 0.0

    # ------------------------------------------------------------------ the caps
    def _soaked(self, hour):
        """The ground was soaked through at this hour: a flush may come up some hours after."""
        if self.due is not None:
            return                              # (one is coming already)
        if self.start is not None and hour < self.start + FLUSH["rest"]:
            return                              # (the last is not long past)
        rnd = random.Random(cfg.WORLD_SEED * 31 + int(hour * 60.0))
        if rnd.random() >= FLUSH["chance"]:
            return
        self.due = hour + rnd.uniform(*FLUSH["after"])

    def caps(self):
        """The caps of the last flush: [(fixed id, item, count, (x, y, z), the hour it comes up, the hour it withers)]."""
        if self.n <= 0 or self.start is None:
            return []
        key = (self.n, self.start)
        if self._caps is None or self._caps[0] != key:
            world = self.game.world
            ter, phys = world.terrain, world.physics
            spread, (lo, hi) = FLUSH["spread"], FLUSH["life"]
            out = []
            for k, (item, count, x, y) in enumerate(flush_spots(ter, world.vegetation, self.n)):
                fid = "%s%d_%d" % (PREFIX, self.n, k)
                up = self.start + spread * ((hash_of(fid + "/up") % 1000) / 1000.0)
                gone = up + lo + (hi - lo) * ((hash_of(fid + "/gone") % 1000) / 1000.0)
                z = phys.ground(x, y, ter.height(x, y) + 0.2)
                out.append((fid, item, count, (x, y, z), up, gone))
            self._caps = (key, out)
        return self._caps[1]

    def _forget(self):
        """The flush is over: what was picked of it need not be remembered any more."""
        taken = self.game.pickups.taken
        for fid in [fid for fid in taken if fid.startswith(PREFIX)]:
            del taken[fid]

    def _tend(self, now, eye):
        """Caps come up when their hour has come and wither when it is past, out of the ranger's sight."""
        game = self.game
        pk = game.pickups
        caps = self.caps()
        if not caps:
            return
        jump = self._at is None or abs(now - self._at) > 1.0       # (a sleep, a journey, a loaded game)
        self._at = now
        far2 = FLUSH["far"] ** 2
        nearest = 1e9
        for fid, item, count, pos, up, gone in caps:
            p = self.standing.get(fid)
            if p is not None and p.node is None:                    # picked (or gone under a fire place)
                del self.standing[fid]
                p = None
            stands = up <= now < gone and fid not in pk.taken
            d2 = (pos[0] - eye[0]) ** 2 + (pos[1] - eye[1]) ** 2
            if p is not None:
                nearest = min(nearest, d2)
            if stands == (p is not None):
                continue
            away = jump or d2 > far2
            if stands:
                if away and not game.fire_place_near(pos[0], pos[1]):
                    self.standing[fid] = pk.add(item, count, pos, fixed_id=fid)
            elif away or now > gone + FLUSH["overdue"]:
                pk.remove(p)
                pk.taken.pop(fid, None)                             # (withered, not picked)
                del self.standing[fid]
        if not self.standing and now >= max(c[5] for c in caps):
            self._forget()                                          # (all withered or picked)
            self._caps = ((self.n, self.start), [])
        elif nearest < SMELL * SMELL and not game.flags.get("flush_smell"):
            game.flags["flush_smell"] = True
            game.message("After the rain the wood smells of wet earth and mushrooms.")

    # ------------------------------------------------------------------ per frame
    def update(self, dt, eye):
        weather = self.game.weather
        if weather.soaked is not None:
            hour, weather.soaked = weather.soaked, None
            self._soaked(hour)
        self._t -= dt
        if self._t > 0.0:
            return
        self._t = LOOK
        now = self.game.world.sky.total_hours()
        if self.due is not None and now >= self.due:
            for p in self.standing.values():        # (what is left of the last, should it still stand)
                if p.node is not None:
                    self.game.pickups.remove(p)
            self.standing = {}
            self._forget()
            self.n += 1
            self.start, self.due = self.due, None
        self._tend(now, eye)

    # ------------------------------------------------------------------ saving
    def to_save(self):
        return {"n": self.n, "start": None if self.start is None else round(self.start, 3),
                "due": None if self.due is None else round(self.due, 3)}

    def from_save(self, data):
        """After Pickups.from_save (which cleared the caps away and knows which were picked)."""
        self.reset()
        if not isinstance(data, dict):
            return                                  # (a game saved before mushrooms came up after rain)
        try:
            self.n = max(0, int(data.get("n", 0)))
            self.start = None if data.get("start") is None else float(data["start"])
            self.due = None if data.get("due") is None else float(data["due"])
        except (TypeError, ValueError):
            self.reset()
