"""What lives and lies in the land beyond the far meadow (the user's wishes after 0.12): stones in and
beside the great river, cairns where the path north begins and ends, the animals there (deer, rabbits
and a pack of wolves, which keep to that land), and small birds on the meadows. The land itself is
shaped in terrain.py, the bridge is in bridge.py, the forest in vegetation.py, the things to gather in
pickups.py."""
import math
import random

import numpy as np
from panda3d.core import BitMask32

from . import config as cfg
from .animals import Deer, Rabbit, WildPig
from .beasts import Warg, Wolf
from .mathutil import heading_to, heading_vec, mat_chain, mat_rot_x, mat_rot_z, mat_translate, turn_towards
from .meshgen import Mesh, blob, ellipsoid
from .vegetation import Collider, boulder

BEYOND_X0 = 416.0           # the animals of the land beyond keep east of this


# ====================================================================== stones and cairns
def _rock_colour(m, tone, wet=0.0):
    up = np.clip(m.nrm[:, 2], 0.0, 1.0)
    k = tone * (1.0 - 0.35 * wet)
    m.col[:, 0] *= k * (0.86 - 0.12 * up)
    m.col[:, 1] *= k * (0.86 + 0.02 * up)
    m.col[:, 2] *= k * (0.84 - 0.20 * up)
    return m


class BeyondLand:
    """Stones in the great river and on its banks, and the cairns of the path north."""

    def __init__(self, gfx, terrain, parent):
        self.ter = terrain
        self.colliders = []
        rng = np.random.default_rng(cfg.WORLD_SEED + 191)
        m = Mesh()
        self._river_stones(m, rng)
        self._cairns(m, rng)
        node = parent.attachNewNode(m.to_node("beyond_stones"))
        node.setShader(gfx.shaders.get("object"))
        node.setTexture(gfx.tex.rock)
        node.hide(BitMask32(cfg.MASK_REFLECT))
        self.node = node

    def _river_stones(self, m, rng):
        ter = self.ter
        sec = ter.great["section"]
        b = ter.bridge
        half = 9.0
        self.stones = []
        k = 0
        tries = 0
        while k < 40 and tries < 900:
            tries += 1
            i = int(rng.integers(0, len(sec["x"])))
            cx, cy, level = float(sec["x"][i]), float(sec["y"][i]), float(sec["z"][i])
            if not -140.0 < cy < 70.0:
                continue
            i0, i1 = max(i - 2, 0), min(i + 2, len(sec["x"]) - 1)
            tx, ty = sec["x"][i1] - sec["x"][i0], sec["y"][i1] - sec["y"][i0]
            ln = math.hypot(tx, ty) or 1.0
            nx, ny = -ty / ln, tx / ln
            bank = k % 3 == 2                              # every third one lies on a bank
            off = (rng.uniform(half - 1.0, half + 3.5) * rng.choice((-1.0, 1.0)) if bank
                   else rng.uniform(-half + 1.5, half - 1.5))
            x, y = cx + nx * off, cy + ny * off
            if math.hypot(x - b["x"], y - b["y"]) < 18.0:    # (not under the bridge)
                continue
            if any(math.hypot(x - sx, y - sy) < sr + 1.6 for sx, sy, sr in self.stones):
                continue
            s = rng.uniform(0.45, 1.3) if not bank else rng.uniform(0.35, 0.9)
            ground = ter.height(x, y)
            z = max(ground, level - s * 0.55) if not bank else ground
            st = boulder(s, s * rng.uniform(0.75, 1.1), s * rng.uniform(0.55, 0.8), seed=int(rng.integers(1 << 30)), subdiv=2,
                      rough=0.22, uv_scale=0.4)
            st.transform(mat_chain(mat_translate(x, y, z + s * 0.1), mat_rot_z(rng.random() * 360.0), mat_rot_x(rng.normal(0, 6))))
            _rock_colour(st, rng.uniform(0.70, 0.92), 0.0 if bank else 0.6)
            m.add_mesh(st)
            self.stones.append((x, y, s))
            if s > 0.5:
                self.colliders.append(Collider(x, y, s * 0.85, ground - 0.5, z + s * 0.75, "rock"))
            k += 1

    def _cairns(self, m, rng):
        ter = self.ter
        ex, ey, ez = ter.north_end
        sx, sy = cfg.NORTH_PATH[0]
        nx, ny = cfg.NORTH_PATH[1]
        dx, dy = nx - sx, ny - sy
        dn = math.hypot(dx, dy)
        self.cairns = [(ex + 2.6, ey + 1.8), (sx + dx / dn * 3.0 + 2.4, sy + dy / dn * 3.0)]
        for x, y in self.cairns:
            z = ter.height(x, y)
            for j, s in enumerate((0.42, 0.34, 0.27, 0.20, 0.14)):
                st = blob(s, s * 0.9, s * 0.55, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.18, uv_scale=0.5)
                z += s * 0.55
                st.transform(mat_chain(mat_translate(x + rng.normal(0, 0.03), y + rng.normal(0, 0.03), z),
                                       mat_rot_z(rng.random() * 360.0)))
                z += s * 0.45
                _rock_colour(st, rng.uniform(0.8, 0.95))
                m.add_mesh(st)
            self.colliders.append(Collider(x, y, 0.45, ter.height(x, y) - 0.3, z, "rock"))


# ====================================================================== the animals of the land beyond
class BeyondAnimal:
    """They live beyond the far meadow and stay there: east of BEYOND_X0, where the ranger may roam,
    out of deep water and off the cliffs."""
    free = True

    def blocked(self, x, y):
        world = self.game.world
        ter = world.terrain
        if x < BEYOND_X0 or world.physics.roam(x, y) != (x, y):
            return True
        if ter.in_river(x, y) and ter.water_level(x, y) - ter.height(x, y) > 0.5:
            return True
        gx, gy = ter.gradient(x, y)
        return gx * gx + gy * gy > 0.8


class BeyondDeer(BeyondAnimal, Deer):
    pass


class BeyondRabbit(BeyondAnimal, Rabbit):
    pass


class BeyondPig(BeyondAnimal, WildPig):
    pass


class PackWolf(BeyondAnimal, Wolf):
    """A wolf of the pack beyond the far meadow: it prowls the forest west of the great river."""
    pack = "beyond"
    SHUN = ()
    GROUND = (424.0, 528.0, -100.0, 30.0)       # where it prowls: x from, to, y from, to

    def _pick(self):
        if self.leader is not None and self.leader.alive and self.leader.target is not None:
            lx, ly = self.leader.target                 # the others keep to the first
            for _ in range(6):
                a = self.rng.uniform(0.0, math.tau)
                r = self.rng.uniform(4.0, 9.0)
                x, y = lx + math.cos(a) * r, ly + math.sin(a) * r
                if not self.blocked(x, y):
                    return x, y
        x0, x1, y0, y1 = self.GROUND
        for _ in range(40):
            x, y = self.rng.uniform(x0, x1), self.rng.uniform(y0, y1)
            far = math.hypot(x - self.x, y - self.y)
            if 25.0 < far < 100.0 and not self.blocked(x, y) and self.clear_way(x, y):
                return x, y
        return self.home


def spawn_pigs(creatures):
    """A sounder of wild pigs in the forest south of the trail, west of the great river: a boar, a sow and
    two piglets (called after all the others, so that their ids are new)."""
    game = creatures.game
    ter = game.world.terrain
    for i, (x, y, kind) in enumerate(((478.0, -78.0, "boar"), (482.0, -74.0, "sow"), (480.0, -71.0, "piglet"),
                                      (485.0, -76.0, "piglet"))):
        for r in (0.0, 2.0, 4.0, 6.0):
            px, py = x + r, y + r * 0.5
            if not ter.in_river(px, py) and math.hypot(*ter.gradient(px, py)) < 0.6:
                x, y = px, py
                break
        creatures.add(BeyondPig(game, "beyond_pig_%d" % i, x, y, 70.0 * i, kind=kind))


def spawn(creatures):
    """The animals of the land beyond (called after all the others, so that their ids are new)."""
    game = creatures.game
    ter = game.world.terrain

    def on_land(x, y):
        for r in (0.0, 2.0, 4.0, 6.0, 8.0):
            for k in range(8 if r else 1):
                px, py = x + math.cos(k * 0.785) * r, y + math.sin(k * 0.785) * r
                if not ter.in_river(px, py) and math.hypot(*ter.gradient(px, py)) < 0.6:
                    return px, py
        return x, y

    for i, (x, y, buck) in enumerate(((444.0, -46.0, False), (452.0, -40.0, False), (440.0, -36.0, True),
                                      (586.0, -62.0, False), (592.0, -10.0, True))):
        x, y = on_land(x, y)
        creatures.add(BeyondDeer(game, "beyond_deer_%d" % i, x, y, 50.0 * i, buck=buck))
    for i, (x, y) in enumerate(((606.0, -16.0), (636.0, -8.0), (652.0, -30.0), (604.0, -40.0), (478.0, -58.0),
                                (466.0, -14.0))):
        x, y = on_land(x, y)
        creatures.add(BeyondRabbit(game, "beyond_rabbit_%d" % i, x, y, 60.0 * i))
    lead = None
    for i, (x, y) in enumerate(((496.0, 14.0), (500.0, 10.0), (492.0, 8.0), (503.0, 17.0))):
        x, y = on_land(x, y)
        w = creatures.add(PackWolf(game, "pack_wolf_%d" % i, x, y, 120.0 + 30.0 * i, leader=lead))
        lead = lead or w


class NorthWarg(BeyondAnimal, Warg):
    """A warg of the pack up the north path (the user's wish): it keeps to the heights where the path ends."""
    pack = "north"
    SHUN = ()
    GROUND = (436.0, 494.0, 24.0, 80.0)         # where it prowls: x from, to, y from, to
    _pick = PackWolf._pick


def spawn_wargs(creatures):
    """Three wargs up the north path (called after all the others, so that their ids are new)."""
    game = creatures.game
    ter = game.world.terrain
    lead = None
    for i, (x, y) in enumerate(((470.0, 62.0), (476.0, 58.0), (466.0, 68.0))):
        for r in (0.0, 2.0, 4.0, 6.0, 8.0):
            px, py = x + r, y - r
            if math.hypot(*ter.gradient(px, py)) < 0.6:
                x, y = px, py
                break
        w = creatures.add(NorthWarg(game, "warg_%d" % i, x, y, 200.0 + 25.0 * i, leader=lead))
        lead = lead or w


# ====================================================================== small birds
def _bird_parts():
    """A small brown bird: its body (with the head and the beak), and one wing (the right one)."""
    brown = (0.42, 0.30, 0.18, 1.0)
    pale = (0.78, 0.66, 0.50, 1.0)
    body = ellipsoid(0.040, 0.070, 0.038, 7, 5, brown, (0.0, 0.0, 0.0))
    body.add_mesh(ellipsoid(0.034, 0.050, 0.026, 6, 4, pale, (0.0, 0.006, -0.014)))           # the breast
    body.add_mesh(ellipsoid(0.030, 0.030, 0.028, 6, 5, brown, (0.0, 0.066, 0.022)))           # the head
    body.add_mesh(ellipsoid(0.008, 0.014, 0.007, 4, 3, (0.24, 0.20, 0.12, 1.0), (0.0, 0.098, 0.018)))
    tail = Mesh()
    tail.add([(-0.022, -0.05, 0.0), (0.022, -0.05, 0.0), (0.026, -0.12, 0.004), (-0.026, -0.12, 0.004)], (0, 0, 1), None,
             [(0, 1, 2), (0, 2, 3)], brown)
    tail.double_sided()
    body.add_mesh(tail)
    wing = Mesh()
    wing.add([(0.0, 0.035, 0.0), (0.11, 0.02, 0.0), (0.12, -0.03, 0.0), (0.0, -0.04, 0.0)], (0, 0, 1), None,
             [(0, 1, 2), (0, 2, 3)], brown)
    wing.double_sided()
    return body, wing


class Bird:
    def __init__(self, gfx, parent, body, wing):
        self.node = parent.attachNewNode("bird")
        self.node.setScale(1.5)                     # (a thrush's size: smaller ones are not seen at all)
        self.node.attachNewNode(body)
        self.wings = []
        for side in (1.0, -1.0):
            pivot = self.node.attachNewNode("wing")
            pivot.setPos(side * 0.03, 0.0, 0.012)
            w = pivot.attachNewNode("w")            # (its own node: a transform on the shared wing would mirror all)
            w.attachNewNode(wing)
            if side < 0:
                w.setSx(-1.0)
            self.wings.append((pivot, side))
        self.x = self.y = self.z = 0.0
        self.yaw = 0.0
        self.off = (0.0, 0.0)
        self.hop_t = 0.0
        self.hop = 0.0
        self.peck = 0.0
        self.flap = random.random() * 6.0


class Birds:
    """Two small flocks of brown birds: one on the meadow beyond the far meadow, one on the fields.
    They peck about on the ground, now and then fly together to another place, and fly up and away
    when the ranger comes near."""
    # (they settle where the ground is bare, on the trail and the field's edge: in the tall grass of the
    # meadows nobody would see them)
    FLOCKS = (((432.0, -33.8), (450.0, -34.7), (466.0, -37.1), (458.0, -36.0), (440.0, -34.0)),
              ((606.0, -37.6), (614.0, -36.2), (620.0, -44.5), (634.0, -44.8), (600.0, -38.2)))
    NEAR = 9.0              # metres at which they fly up (a ducking ranger: SNEAK["animals"] of it, more or less)
    SPEED = 7.5

    def __init__(self, game, count=7):
        self.game = game
        self.rng = random.Random(9100)
        gfx = game.gfx
        body, wing = _bird_parts()
        bnode = body.to_node("bird_body")
        wnode = wing.to_node("bird_wing")
        self.root = game.creature_root.attachNewNode("birds")
        self.root.setShader(gfx.shaders.get("object"))
        self.root.setTexture(gfx.tex.white)
        self.root.setTwoSided(True)
        self.root.hide(BitMask32(cfg.MASK_REFLECT | cfg.MASK_SHADOW))
        self.flocks = []
        for spots in self.FLOCKS:
            birds = [Bird(gfx, self.root, bnode, wnode) for _ in range(count)]
            f = dict(spots=spots, birds=birds, state="ground", spot=0, t=self.rng.uniform(8.0, 20.0), a=None, b=None)
            self._settle(f, spots[0])
            self.flocks.append(f)
        self.shown = True

    def _ground(self, x, y):
        return self.game.world.terrain.height(x, y)

    def _settle(self, f, spot):
        f["state"] = "ground"
        f["at"] = spot
        for bird in f["birds"]:
            a = self.rng.uniform(0.0, math.tau)
            r = 1.4 * math.sqrt(self.rng.random())
            bird.x, bird.y = spot[0] + math.cos(a) * r, spot[1] + math.sin(a) * r
            bird.z = self._ground(bird.x, bird.y)
            bird.yaw = self.rng.uniform(-180.0, 180.0)

    def _fly(self, f, away_from=None):
        """Up and away to another of the flock's places: the one furthest from the ranger, if he scared it."""
        here = f["at"]
        spots = [s for s in f["spots"] if s != here]
        if away_from is not None:
            spots.sort(key=lambda s: -math.hypot(s[0] - away_from[0], s[1] - away_from[1]))
            spot = spots[0]
        else:
            spot = spots[self.rng.randrange(len(spots))]
        f["state"] = "fly"
        f["a"] = (here[0], here[1])
        f["b"] = spot
        f["u"] = 0.0
        f["len"] = max(8.0, math.hypot(spot[0] - here[0], spot[1] - here[1]))
        for bird in f["birds"]:
            bird.off = (self.rng.uniform(-2.5, 2.5), self.rng.uniform(-2.5, 2.5), self.rng.uniform(-0.8, 1.4))
            bird.start = (bird.x, bird.y, bird.z)
        if away_from is not None:
            self.game.sound.play("flutter", 0.35, (here[0], here[1], self._ground(*here) + 1.0), pitch=1.9)

    def update(self, dt):
        game = self.game
        p = game.player
        near = p.x > BEYOND_X0 - 60.0
        if near != self.shown:
            self.shown = near
            if near:
                self.root.show()
            else:
                self.root.hide()
        if not near or dt <= 0.0:
            return
        scare = self.NEAR * (0.55 if p.ducked else 1.0) * (1.0 + 0.15 * min(p.speed, 6.0))
        for f in self.flocks:
            if f["state"] == "ground":
                f["t"] -= dt
                ax, ay = f["at"]
                if math.hypot(p.x - ax, p.y - ay) < scare + 3.2:
                    if any(math.hypot(p.x - b.x, p.y - b.y) < scare for b in f["birds"]):
                        self._fly(f, (p.x, p.y))
                        continue
                if f["t"] <= 0.0:
                    f["t"] = self.rng.uniform(12.0, 30.0)
                    self._fly(f)
                    continue
                for b in f["birds"]:
                    self._peck_about(b, dt)
            else:
                f["u"] = min(1.0, f["u"] + dt * self.SPEED / f["len"])
                u = f["u"]
                (ax, ay), (bx, by) = f["a"], f["b"]
                for b in f["birds"]:
                    ox, oy, oz = b.off
                    k = math.sin(u * math.pi)
                    x = ax + (bx - ax) * u + ox * k
                    y = ay + (by - ay) * u + oy * k
                    sx, sy, sz = b.start
                    if u < 0.15:                            # (from where it sat up into the flock)
                        w = u / 0.15
                        x, y = sx + (x - sx) * w, sy + (y - sy) * w
                    z = self._ground(x, y) + (3.0 + 4.0 * k + oz) * min(1.0, u * 6.0, (1.0 - u) * 6.0)
                    b.yaw = turn_towards(b.yaw, heading_to(x - b.x, y - b.y), 600.0 * dt) if math.hypot(x - b.x, y - b.y) > 1e-4 else b.yaw
                    b.x, b.y, b.z = x, y, z
                    b.flap += dt * 15.0
                    for pivot, side in b.wings:
                        pivot.setR(side * 55.0 * math.sin(b.flap))
                    b.node.setPos(b.x, b.y, b.z)
                    b.node.setHpr(b.yaw, 0.0, 0.0)
                if u >= 1.0:
                    self._settle(f, f["b"])
                    for b in f["birds"]:
                        for pivot, _side in b.wings:
                            pivot.setR(0.0)

    def _peck_about(self, b, dt):
        rng = self.rng
        b.hop_t -= dt
        if b.hop_t <= 0.0:
            b.hop_t = rng.uniform(0.4, 2.2)
            if rng.random() < 0.6:                          # a little hop
                b.yaw += rng.uniform(-70.0, 70.0)
                fx, fy = heading_vec(b.yaw)
                b.hop = 1.0
                b.x += fx * 0.18
                b.y += fy * 0.18
            else:
                b.peck = 1.0
        b.hop = max(0.0, b.hop - dt * 5.0)
        b.peck = max(0.0, b.peck - dt * 3.0)
        z = self._ground(b.x, b.y) + 0.05 + 0.08 * math.sin(b.hop * math.pi)
        b.node.setPos(b.x, b.y, z)
        b.node.setHpr(b.yaw, -35.0 * math.sin(b.peck * math.pi), 0.0)

    def destroy(self):
        self.root.removeNode()


def bush_places(ter, phys):
    """Where berry bushes and wild roses stand beyond the far meadow: (kind, x, y), on dry ground away
    from trunks, rocks, the trail and the river."""
    wanted = (("berry", 458.0, -12.0), ("berry", 476.0, -60.0), ("rose", 432.0, -64.0), ("rose", 468.0, -8.0),
              ("berry", 604.0, 4.0), ("berry", 650.0, -46.0), ("rose", 590.0, -24.0), ("rose", 640.0, -4.0))
    out = []
    for kind, x0, y0 in wanted:
        for i in range(60):
            a = i * 2.39996
            r = 0.0 if i == 0 else 0.9 * math.sqrt(i)
            x, y = x0 + math.cos(a) * r, y0 + math.sin(a) * r
            if ter.in_river(x, y) or ter.mask_at(ter.path_dist, x, y) < 3.0 or ter.grain_at(x, y) > 0.1:
                continue
            if any(math.hypot(c.x - x, c.y - y) < c.r + 1.0 for c in phys.nearby(x, y, 1.6)):
                continue
            out.append((kind, x, y))
            break
    return out

