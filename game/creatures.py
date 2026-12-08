"""Who lives in the valley, and the things they do to each other."""
import math
import random

from panda3d.core import BitMask32

from . import config as cfg
from . import tower as tw
from .animals import Goat, Animal, Deer, Rabbit, Snake, Squirrel
from .beasts import Bear, Fox, Wolf

LION_HOME = (226.0, -121.0)     # where the mountain lion lives: on the heights by the high trail, among the goats
from .ducks import Duck, Flock
from .mathutil import heading_to
from .npc import Orc, OrcArcher, OrcBrute, Elder, Archer, Bandit, Bjorn, Brute, Cutpurse, Herbalist, Hunter, Nareen, Scout, Stranger
from .stats import ORC


# Far from the ranger nobody watches closely. Beyond LIVE_FAR metres a creature lives in steps of
# LIVE_STEP seconds instead of frame by frame; beyond SEE_FAR it is not drawn (it would be a dot).
# It is drawn into the lake's mirror image within MIRROR_NEAR of the eye and MIRROR_LAKE of the
# middle of the lake, and into the shadow map only as far as shadows are seen at all.
LIVE_FAR = 160.0
FOX_DENS = ((-90.0, -50.0), (86.0, -66.0), (-92.0, 66.0))      # in the woods, away from the paths and from people
DUCKS = 5
LIVE_STEP = 0.1
ASLEEP_FAR = 380.0         # metres: creatures further away from the ranger than this wait where they are
SEE_FAR = 300.0
MIRROR_NEAR = 140.0
MIRROR_LAKE = 95.0


class Creatures:
    def __init__(self, game):
        self.game = game
        self.all = []
        self.by_id = {}
        self.frame = 0
        self._cull_at = (0.0, 0.0)

    # ------------------------------------------------------------------ population
    def _land(self, x, y, need=0.7):
        """Nearest dry, free spot to (x, y)."""
        world = self.game.world
        ter = world.terrain
        phys = world.physics
        for i in range(60):
            a = i * 2.39996
            r = 0.0 if i == 0 else 0.9 * math.sqrt(i)
            px = x + math.cos(a) * r
            py = y + math.sin(a) * r
            if ter.height(px, py) < need or math.hypot(px, py) > cfg.PLAY_RADIUS - 8.0:
                continue
            free = True
            for c in phys.nearby(px, py, 0.6):
                if math.hypot(px - c.x, py - c.y) < c.r + 0.5:
                    free = False
                    break
            if free:
                return px, py
        return x, y

    def add(self, c):
        self.all.append(c)
        self.by_id[c.id] = c
        # (put it where it stands at once: until its first update its node stood at the world's middle, in the
        # lake, and the start screen showed the far animals, never updated, lying there)
        if hasattr(c, "place"):
            c.place()
        return c

    def _adder_places(self):
        """Where the adders live: on the great meadow beyond the pass (the far meadow), in its warm grass,
        and nowhere before it: it is there the ranger first meets them. Spread over the meadow, off the path,
        clear of trees and rocks, and away from each other. [(x, y, yaw)]"""
        from .stats import ADDER
        world = self.game.world
        ter = world.terrain
        phys = world.physics
        rng = random.Random(cfg.WORLD_SEED + 241)
        mx, my = cfg.FAR_MEADOW
        out = []
        for _ in range(4000):
            if len(out) >= ADDER["count"]:
                break
            a = rng.uniform(0.0, math.tau)
            r = 50.0 * math.sqrt(rng.random())
            x, y = mx + math.cos(a) * r, my + math.sin(a) * r
            ix, iy = ter._cells(x, y)
            if ter.far_meadow_mask[iy, ix] < 0.7 or ter.mask_at(ter.path_dist, x, y) < 3.0:
                continue
            if any(math.hypot(c.x - x, c.y - y) < c.r + 1.0 for c in phys.nearby(x, y, 2.5)):
                continue
            if any(math.hypot(x - qx, y - qy) < 14.0 for qx, qy, _a in out):
                continue
            out.append((x, y, rng.uniform(0.0, 360.0)))
        return out

    def _swamp_snake_places(self, count=5):
        """Where the swamp's adders lie: dry hummocks in the swamp, away from each other. [(x, y, yaw)]"""
        ter = self.game.world.terrain
        rng = random.Random(cfg.WORLD_SEED + 619)
        cx, cy = cfg.SWAMP["centre"]
        rx, ry = cfg.SWAMP["size"]
        out = []
        for _ in range(4000):
            if len(out) >= count:
                break
            x, y = cx + rng.uniform(-rx, rx) * 1.2, cy + rng.uniform(-ry, ry) * 1.2
            s, mud = ter.swamp(x, y)
            if s < 0.6 or mud > 0.3 or not 0.12 < ter.height(x, y) < 0.7:
                continue
            if any(math.hypot(x - qx, y - qy) < 12.0 for qx, qy, _a in out):
                continue
            out.append((x, y, rng.uniform(0.0, 360.0)))
        return out

    def _squirrel_trees(self):
        """The trees the squirrels live at: (x, y, radius of the trunk). Every walnut tree, and three oaks far
        from each other (and from the camp and the tower)."""
        world = self.game.world
        veg = world.vegetation
        trunks = {(round(c.x, 2), round(c.y, 2)): c.r for c in veg.colliders if c.kind == "tree"}
        out = []
        for t in veg.walnut_trees:
            r = trunks.get((round(t["x"], 2), round(t["y"], 2)), 0.4)
            out.append((t["x"], t["y"], r))
        cx, cy = cfg.CAMP_POS
        tx, ty = cfg.TOWER_POS
        oaks = sorted(((x, y) for x, y, k in veg.tree_positions if k == "oak" and math.hypot(x, y) < 105.0),
                      key=lambda q: (round(q[0] * 7.3 + q[1] * 3.1) % 97))
        for x, y in oaks:
            if len(out) >= len(veg.walnut_trees) + 3:
                break
            if math.hypot(x - cx, y - cy) < 25.0 or math.hypot(x - tx, y - ty) < 25.0:
                continue
            if any(math.hypot(x - qx, y - qy) < 40.0 for qx, qy, _r in out):
                continue
            r = trunks.get((round(x, 2), round(y, 2)))
            if r is not None:
                out.append((x, y, r))
        return out

    def spawn_all(self):
        game = self.game
        world = game.world
        tower = world.tower
        cx, cy = cfg.CAMP_POS
        fx, fy = cx, cy

        # ---- friends
        x, y = self._land(cx + 1.9, cy + 2.2)
        self.add(Hunter(game, "garrick", x, y, heading_to(fx - x, fy - y)))
        x, y = self._land(21.0, -27.0, 0.9)
        self.add(Herbalist(game, "mira", x, y, 20.0))
        seat = world.camp.stump_seat                    # her father sits on the stump by the fire
        self.add(Elder(game, "oswin", seat[0], seat[1], seat[3]))
        # Rayna the scout: on the road where it runs through the middle of the meadow, looking back along
        # it towards the camp (the way the ranger comes)
        (ax, ay), (bx, by) = cfg.PASS_TRAIL[0], cfg.PASS_TRAIL[1]
        mx, my = cfg.MEADOW_POS
        t = ((mx - ax) * (bx - ax) + (my - ay) * (by - ay)) / ((bx - ax) ** 2 + (by - ay) ** 2)
        x, y = self._land(ax + (bx - ax) * t, ay + (by - ay) * t)
        self.add(Scout(game, "rayna", x, y, heading_to(ax - bx, ay - by)))
        # Nareen, her companion: a step off the road beside her, watching the other way along it
        ln = math.hypot(bx - ax, by - ay)
        nx, ny = self._land(x - (by - ay) / ln * 1.7, y + (bx - ax) / ln * 1.7)
        self.add(Nareen(game, "nareen", nx, ny, heading_to(bx - ax, by - ay)))
        # Bjorn the barbarian: beside the pass trail, on the open ground beyond the meadow, facing back down it
        (ax, ay), (bx, by) = cfg.PASS_TRAIL[1], cfg.PASS_TRAIL[2]
        ln = math.hypot(bx - ax, by - ay)
        x, y = self._land(ax + (bx - ax) * 0.75 + (by - ay) / ln * 2.2, ay + (by - ay) * 0.75 - (bx - ax) / ln * 2.2)
        self.add(Bjorn(game, "bjorn", x, y, heading_to(ax - bx, ay - by)))

        # ---- the bandits at the tower
        d_out, d_in = tower.door_points()
        ox = d_out[0] + (d_out[0] - tower.cx) * 0.45
        oy = d_out[1] + (d_out[1] - tower.cy) * 0.45
        x, y = self._land(ox + 1.0, oy - 1.5)
        self.add(Bandit(game, "bandit_guard", x, y, heading_to(x - tower.cx, y - tower.cy)))
        pts = []
        for ang in (40.0, 120.0, 200.0, 280.0):
            px, py, _ = tower.point(ang, tw.RO + 6.5)
            pts.append(self._land(px, py))
        self.add(Cutpurse(game, "bandit_prowler", pts[0][0], pts[0][1], 0.0, patrol=pts))
        x, y, z = tower.point(150.0, 1.3, 0.04)
        self.add(Brute(game, "bandit_brute", x, y, heading_to(d_in[0] - x, d_in[1] - y)))
        ang = tw.LEDGE_A0 + 3.5 * tw.COL_DEG
        x, y, z = tower.point(ang, tw.RI - 0.75, tw.FLOOR_H)
        a = self.add(Archer(game, "bandit_archer", x, y, heading_to(x - tower.cx, y - tower.cy), post=True))
        a.z = z
        a.place()

        # ---- deer
        mx, my = cfg.MEADOW_POS
        for i, (dx, dy, buck) in enumerate(((-6.0, 5.0, False), (7.0, -5.0, False), (2.0, 11.0, True))):
            x, y = self._land(mx + dx, my + dy, 1.0)
            self.add(Deer(game, "deer_meadow_%d" % i, x, y, 40.0 * i, buck=buck))
        for i, (px, py, buck) in enumerate(((66.0, 58.0, False), (38.0, 80.0, True), (-82.0, 6.0, False),
                                            (-70.0, -30.0, False))):
            x, y = self._land(px, py, 1.0)
            self.add(Deer(game, "deer_wood_%d" % i, x, y, 70.0 * i, buck=buck))
        # ---- rabbits
        for i, (px, py) in enumerate(((-11.0, -72.0), (-42.0, -48.0), (50.0, -54.0), (74.0, -28.0), (-33.0, 4.0),
                                      (-62.0, 38.0), (8.0, 78.0), (86.0, 22.0), (-6.0, -52.0), (30.0, -30.0))):
            x, y = self._land(px, py, 0.8)
            self.add(Rabbit(game, "rabbit_%d" % i, x, y, 36.0 * i))
        # ---- adders: in the warm grass by the rocks
        for i, (x, y, yaw) in enumerate(self._adder_places()):
            self.add(Snake(game, "adder_%d" % i, x, y, yaw))
        # ---- and in the swamp: on its hummocks, between the pools
        for i, (x, y, yaw) in enumerate(self._swamp_snake_places()):
            self.add(Snake(game, "swamp_adder_%d" % i, x, y, yaw))
        # ---- squirrels: one at each walnut tree, and a few at oaks across the valley, each keeping to its tree
        for i, (tx, ty, tr) in enumerate(self._squirrel_trees()):
            a = 1.3 + i * 2.1
            x, y = self._land(tx + math.cos(a) * (tr + 1.4), ty + math.sin(a) * (tr + 1.4), 0.8)
            self.add(Squirrel(game, "squirrel_%d" % i, x, y, 50.0 * i, tree=(tx, ty, tr)))
        # ---- two wolves in the north of the valley, far from the camp and the tower
        x, y = self._land(16.0, 100.0, 1.0)
        lead = self.add(Wolf(game, "wolf_0", x, y, 200.0))
        x, y = self._land(23.0, 96.0, 1.0)
        self.add(Wolf(game, "wolf_1", x, y, 170.0, leader=lead))
        # ---- the bear in its cave
        lm = world.landmarks
        dx, dy, _dz = lm.den
        self.add(Bear(game, "bear", dx, dy, heading_to(lm.cave_mouth[0] - dx, lm.cave_mouth[1] - dy)))
        # ---- the orcs on the pass: two with spears by their fire, one with a bow on the rocks above
        ter = world.terrain
        ox, oy, _oz = ter.orc_post
        fx_, fy_, _fz = lm.orc_fire
        # the two keep a patrol on the trail: a little way back towards the glacier (not as far as the
        # ice), then down towards the far meadow, with a rest at the fire in between
        _a, b_, c_ = ter.high_samples
        west = [(float(b_[0][-1 - k]), float(b_[1][-1 - k])) for k in (12, int(ORC["west"]))]
        east = [(float(c_[0][k]), float(c_[1][k])) for k in range(12, int(ORC["east"]) + 1, 11)]
        lead = None
        for k, (dx_, dy_) in enumerate(((-2.6, 2.2), (2.4, -2.8))):
            x, y = fx_ + dx_, fy_ + dy_
            way = [(x, y)] + west + west[-2::-1] + [(x, y)] + east + east[-2::-1]
            stops = {0: "fire", len(west): "turn", 2 * len(west): "fire", 2 * len(west) + len(east): "turn"}
            orc = self.add(Orc(game, "orc_%d" % k, x, y, heading_to(-1.0, -0.3), patrol=way, leader=lead, stops=stops))
            lead = lead or orc
        x, y = ox + 6.5, oy + 4.5
        self.add(OrcArcher(game, "orc_archer", x, y, heading_to(-1.0, -0.4), post=True))
        # the orc brute keeps their fire (the user's wish, 2026-12-06), facing down the trail
        x, y = self._land(fx_ + 0.6, fy_ - 3.3)
        self.add(OrcBrute(game, "orc_brute", x, y, heading_to(-1.0, -0.3)))
        # ---- goats on the mountains
        # (the third one's old place lies under the ice south of the trail now)
        for k, (x, y) in enumerate(((213.0, -124.0), (228.0, -106.0), (256.0, -122.0), (272.0, -100.0), (322.0, -52.0),
                                    (146.0, -100.0), (152.0, -22.0), (236.0, -128.0))):
            self.add(Goat(game, "goat_%d" % k, x, y, 47.0 * k))
        # ---- the stranger on the lookout, looking out over the valley
        sx, sy, _sz = lm.lookout_stand
        vx, vy = world.terrain.lookout_view
        self.add(Stranger(game, "stranger", sx, sy, heading_to(vx, vy)))
        # ---- three foxes in the woods, each about its own den
        for k, (px, py) in enumerate(FOX_DENS):
            x, y = self._land(px, py, 1.0)
            self.add(Fox(game, "fox_%d" % k, x, y, 110.0 * k))
        # ---- a flock of ducks on the lake
        self.flock = Flock(game)
        hx, hy = self.flock.home
        for k in range(DUCKS):
            a = k * 2.4
            r = 0.0 if k == 0 else 1.6 + 0.7 * k
            x, y = hx + math.cos(a) * r, hy + math.sin(a) * r
            if world.terrain.height(x, y) > cfg.WATER_LEVEL - 0.3:
                x, y = hx, hy
            self.add(Duck(game, "duck_%d" % k, x, y, 70.0 * k, drake=k % 2 == 0, flock=self.flock, slot=k))
        # ---- the animals beyond the far meadow (last: the older ones keep their ids)
        from .beyond import spawn as spawn_beyond
        spawn_beyond(self)
        # ---- Lilly, Mira's and Garrick's daughter: at her frame by day, in the fourth tent at night
        from .lilly import Lilly
        wx, wy, _wz, wyaw = world.camp.frame_work
        self.add(Lilly(game, "lilly", wx, wy, wyaw))
        # ---- the farm east of the fields: Amara, Bram and Tiko, and their horses (last: the older ones keep their ids)
        from .farmfolk import spawn as spawn_farm
        spawn_farm(self)
        # ---- Selene, the witch, in her glade in the western wood (last: the older ones keep their ids)
        from .selene import spawn as spawn_selene
        spawn_selene(self)
        # ---- wild pigs: a sow with two piglets in the woods west of the lake, and a sounder beyond the far meadow
        from .animals import WildPig
        for i, (px, py, kind) in enumerate(((-78.0, 22.0, "sow"), (-75.0, 25.0, "piglet"), (-81.0, 25.0, "piglet"))):
            x, y = self._land(px, py, 1.0)
            self.add(WildPig(game, "pig_%d" % i, x, y, 60.0 * i, kind=kind))
        from .beyond import spawn_pigs
        spawn_pigs(self)
        # ---- a mountain lion in the heights along the high trail, and wargs up the north path (the user's wish;
        # last: the older ones keep their ids)
        from .beasts import Lion
        self.add(Lion(game, "lion_0", *LION_HOME, 200.0))
        from .beyond import spawn_wargs
        spawn_wargs(self)
        # ---- Sammy, the camp's dog, by Oswin's stump (the user's wish; last: the older ones keep their ids)
        from .dog import spawn as spawn_dog
        spawn_dog(self)

    def clear(self):
        for c in self.all:
            c.destroy()
        self.all = []
        self.by_id = {}

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        p = self.game.player
        px, py = p.x, p.y
        far2 = LIVE_FAR * LIVE_FAR
        asleep2 = ASLEEP_FAR * ASLEEP_FAR
        for c in self.all:
            dx = c.x - px
            dy = c.y - py
            d2 = dx * dx + dy * dy
            if d2 > asleep2:
                continue                    # (so far away that nobody can know what it does: it waits)
            if d2 > far2:
                c.lag += dt
                if c.lag < LIVE_STEP:
                    continue
            elif not c.lag:
                c.update(dt)
                continue
            lag, c.lag = c.lag, 0.0
            c.update(lag if lag >= LIVE_STEP else lag + dt)
        self._separate()
        self.frame += 1
        if self.frame % 5 == 0 or abs(px - self._cull_at[0]) > 4.0 or abs(py - self._cull_at[1]) > 4.0:
            self._cull()                    # (at once when the ranger is suddenly somewhere else: a loaded game)

    def _cull(self):
        """Which cameras draw whom. Every creature drawn costs time in each of the three pictures
        a frame is made of (the view, the shadow map, the lake's mirror image)."""
        game = self.game
        ex, ey = game.player.x, game.player.y
        self._cull_at = (ex, ey)
        shadow = game.gfx.shadow
        reach = (shadow.extent * 0.5 + 6.0) if shadow.size else 0.0
        lx, ly = cfg.LAKE_CENTER
        for c in self.all:
            node = c.node
            if node is None:
                continue
            dx = c.x - ex
            dy = c.y - ey
            d2 = dx * dx + dy * dy
            off = 0
            if d2 > SEE_FAR * SEE_FAR:
                off = cfg.MASK_MAIN | cfg.MASK_SHADOW | cfg.MASK_REFLECT
            else:
                if d2 > reach * reach:
                    off |= cfg.MASK_SHADOW
                if d2 > MIRROR_NEAR * MIRROR_NEAR or (c.x - lx) ** 2 + (c.y - ly) ** 2 > MIRROR_LAKE * MIRROR_LAKE:
                    off |= cfg.MASK_REFLECT
            if off != c.unseen:
                changed = off ^ c.unseen
                if changed & ~off:
                    node.show(BitMask32(changed & ~off))
                if changed & off:
                    node.hide(BitMask32(changed & off))
                c.unseen = off

    def _separate(self):
        """Nobody stands inside anybody else."""
        alive = [c for c in self.all if c.alive]
        p = self.game.player
        px, py, pz = p.feet()
        pr = cfg.PLAYER_RADIUS
        for i, a in enumerate(alive):
            dx = a.x - px
            dy = a.y - py
            rr = a.radius + pr
            d2 = dx * dx + dy * dy
            if d2 < rr * rr and abs(a.z - pz) < 1.6 and p.alive:
                d = math.sqrt(d2) or 0.001
                k = (rr - d) / d
                a.x += dx * k
                a.y += dy * k
            for b in alive[i + 1:]:
                dx = b.x - a.x
                if dx > 1.2 or dx < -1.2:
                    continue
                dy = b.y - a.y
                rr = a.radius + b.radius
                d2 = dx * dx + dy * dy
                if d2 < rr * rr and abs(a.z - b.z) < 1.6:
                    d = math.sqrt(d2) or 0.001
                    k = (rr - d) / d * 0.5
                    a.x -= dx * k
                    a.y -= dy * k
                    b.x += dx * k
                    b.y += dy * k

    # ------------------------------------------------------------------ signals
    def alarm_animals(self, x, y, radius, from_x, from_y, source, fire=False):
        """Something frightening happened at (x, y): the shy animals near by run from (from_x, from_y).
        Wolves and the bear do not bolt at a noise; fire, however, drives wolves off."""
        for c in self.all:
            if c is source or not c.alive or not isinstance(c, Animal):
                continue
            if c.state != "flee" and math.hypot(c.x - x, c.y - y) < radius:
                if getattr(c, "shy", True):
                    c.flee_from(from_x, from_y)
                elif fire and isinstance(c, Wolf):         # (wargs and the mountain lion too)
                    c._break_off()

    def hear_noise(self, x, y, z, radius):
        """Something made a noise: enemies within earshot go and look."""
        for c in self.all:
            if c.alive and c.hostile and math.hypot(c.x - x, c.y - y) < radius:
                c.investigate(x, y, z)

    def alert_hostiles(self, x, y, radius, source):
        for c in self.all:
            if c is source or not c.alive or not c.hostile:
                continue
            if math.hypot(c.x - x, c.y - y) < radius:
                c.spot(False)

    def hostiles_left(self):
        """How many of the bandits of the tower are still alive (the orcs of the pass are another matter)."""
        return sum(1 for c in self.all if c.hostile and c.alive and getattr(c, "band", "tower") == "tower")

    def orcs_left(self):
        return sum(1 for c in self.all if c.alive and getattr(c, "band", "") == "orcs")

    def interactables(self):
        for c in self.all:
            if c.removed or getattr(c, "away", False):
                continue
            if c.alive:
                if c.friendly:
                    yield c
                    if c.kind == "dog":
                        yield c.stick            # (his stick, wherever it lies)
            elif not c.looted:
                yield c

    # ------------------------------------------------------------------ saving
    def to_save(self):
        return {c.id: c.to_save() for c in self.all}

    def from_save(self, data):
        for c in self.all:
            d = data.get(c.id)
            if d is not None:
                c.from_save(d)
