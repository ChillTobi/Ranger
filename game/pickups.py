"""Things lying in the world that can be picked up with E, and the chests (in the tower, and the ranger's
own at the camp)."""
import math
import random

import numpy as np
from panda3d.core import BitMask32, LODNode

from . import config as cfg
from . import tower as tw
from .items import GROUND_POSE, HELD_AS, ITEMS, item_name, make_item
from .mathutil import heading_vec, mat_chain, mat_rot_x, mat_rot_z, mat_translate
from .meshgen import Mesh, blob, box, ellipsoid, quad
from .stats import APPLE_TREES, BEES, DEPOSITS, GEMS, MOONSHINE, SHOWCASE, WALNUT_TREES, BERRIES, CHEST, REGROW, RESIN, ROSES

# Things that lie in the world from the start are many and small: each is one more thing to draw in
# every frame, so they are drawn only this near (metres from the eye). Dropped things are always drawn.
DRAW_NEAR = 45.0
CELL = 40.0             # metres: the things of the world hang in cells of the map of this size (see Pickups._cell)

# plants are grown larger than their models, so that they stand clear of the grass
PLANT_SIZE = {"yarrow": 1.75, "dandelion": 1.7, "thistle": 1.55, "wild_garlic": 1.9, "herb": 1.25, "carrot": 1.6,
              "porcini": 1.35, "chanterelle": 1.4, "fly_amanita": 1.3, "panther_cap": 1.25, "hemp": 1.0, "duckweed": 1.0,
              "moonshine": 1.7, "walnut": 1.5, "cattail_root": 1.15, "bog_myrtle": 1.0, "sundew": 1.0}
PLANTS = ("yarrow", "dandelion", "thistle", "wild_garlic")
FOREST_WOOD = 60          # more dry branches in the forest (see Pickups._forest_wood)


def plant_patches(ter):
    """Where the plants to gather grow: [(kind, [(x, y), ...])], each a patch of a few plants close
    together. Yarrow and dandelions in the open grass, thistles beside the paths, wild garlic under
    the trees; the first four lie near where the ranger sets out. They stand where they stood in
    version 0.6 (see plants06.py); wild carrots, which came later, have patches of their own in the
    meadow. A plant whose place the land has since been changed under (the river) is left out by
    whoever uses the list, see Pickups.world_spawns."""
    if getattr(ter, "_plant_patches", None) is not None:
        return ter._plant_patches
    from .plants06 import PATCHES
    out = [(kind, list(pts)) for kind, pts in PATCHES]
    # wild carrots: in the open grass of the meadow and near the camp
    rng = np.random.default_rng(cfg.WORLD_SEED + 59)
    mx, my = cfg.MEADOW_POS
    spots = [(-27.5, -93.0)]
    tries = 0
    while len(spots) < 8 and tries < 3000:
        tries += 1
        if len(spots) < 6:
            a = rng.uniform(0.0, math.tau)
            r = 30.0 * math.sqrt(rng.random())
            x, y = mx + math.cos(a) * r, my + math.sin(a) * r
        else:
            x, y = (float(v) for v in rng.uniform(-100.0, 100.0, 2))
        if math.hypot(x, y) > 112.0 or ter.height(x, y) < 0.9 or ter.altered_at(x, y, 2.5):
            continue
        if ter.mask_at(ter.path_dist, x, y) < 3.0 or float(ter.forest_density(np.array([x]), np.array([y]))[0]) > 0.35:
            continue
        if any(math.hypot(x - sx, y - sy) < 9.0 for sx, sy in spots):
            continue
        if any(math.hypot(x - q[0], y - q[1]) < 4.0 for _k, pts in out for q in pts):
            continue
        spots.append((float(x), float(y)))
    for x, y in spots:
        pts = []
        guard = 0
        while len(pts) < 4 and guard < 60:
            guard += 1
            a = rng.uniform(0.0, math.tau)
            r = 1.25 * math.sqrt(rng.random())
            px, py = x + math.cos(a) * r, y + math.sin(a) * r
            if all(math.hypot(px - qx, py - qy) > 0.5 for qx, qy in pts) and ter.height(px, py) > 0.6:
                pts.append((px, py))
        out.append(("carrot", pts))
    ter._plant_patches = out
    return out


# what grows under which trees: (item, how many places, the trees it keeps to, how many to a place)
MUSHROOMS = (("porcini", 14, ("oak", "pine"), 1), ("chanterelle", 14, ("pine", "birch", "oak"), 2),
             ("fly_amanita", 12, ("birch", "pine"), 1))


def mushroom_spots(ter, veg):
    """Where the porcini, the chanterelles and the fly amanitas grow: [(item, count, x, y)], each a
    metre or two from the foot of a tree of the kind it keeps to, in the play area."""
    if getattr(ter, "_mushroom_spots", None) is not None:
        return ter._mushroom_spots
    rng = np.random.default_rng(cfg.WORLD_SEED + 217)
    trees = veg.tree_positions
    solid = {}
    for c in veg.colliders:                         # (a coarse grid of what stands in the way)
        solid.setdefault((int(c.x // 4.0), int(c.y // 4.0)), []).append(c)

    def free(x, y):
        for i in range(int(x // 4.0) - 1, int(x // 4.0) + 2):
            for j in range(int(y // 4.0) - 1, int(y // 4.0) + 2):
                if any(math.hypot(c.x - x, c.y - y) < c.r + 0.35 for c in solid.get((i, j), ())):
                    return False
        return True

    cx, cy = cfg.CAMP_POS
    tx, ty = cfg.TOWER_POS
    out = []
    for item, want, kinds, count in MUSHROOMS:
        hosts = [(x, y) for x, y, kind in trees if kind in kinds and math.hypot(x, y) < 112.0]
        got = 0
        for i in rng.permutation(len(hosts)):
            if got >= want:
                break
            hx, hy = hosts[int(i)]
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(1.0, 2.2)
            x, y = hx + math.cos(a) * r, hy + math.sin(a) * r
            if ter.height(x, y) < 0.8 or ter.altered_at(x, y, 1.0) or ter.in_river(x, y):
                continue
            if ter.mask_at(ter.path_dist, x, y) < 2.0 or math.hypot(x - tx, y - ty) < 16.0:
                continue
            if math.hypot(x - cx, y - cy) < 12.0 or not free(x, y):
                continue
            if any(math.hypot(x - q[2], y - q[3]) < 10.0 for q in out):
                continue
            out.append((item, count, float(x), float(y)))
            got += 1
    ter._mushroom_spots = out
    return out


def hemp_spots(ter):
    """Stands of hemp in the open grass, by the meadow and along the edges of the wood: [[(x, y), ...]]."""
    if getattr(ter, "_hemp_spots", None) is not None:
        return ter._hemp_spots
    rng = np.random.default_rng(cfg.WORLD_SEED + 219)
    mx, my = cfg.MEADOW_POS
    others = [q for _k, pts in plant_patches(ter) for q in pts]
    centres = []
    tries = 0
    while len(centres) < 7 and tries < 4000:
        tries += 1
        if len(centres) < 4:
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(18.0, 38.0)
            x, y = mx + math.cos(a) * r, my + math.sin(a) * r
        else:
            x, y = (float(v) for v in rng.uniform(-100.0, 100.0, 2))
        if math.hypot(x, y) > 110.0 or ter.height(x, y) < 0.9 or ter.altered_at(x, y, 2.5) or ter.in_river(x, y):
            continue
        dens = float(ter.forest_density(np.array([x]), np.array([y]))[0])
        if ter.mask_at(ter.path_dist, x, y) < 3.0 or not 0.05 < dens < 0.40:
            continue
        if any(math.hypot(x - sx, y - sy) < 14.0 for sx, sy in centres):
            continue
        if any(math.hypot(x - q[0], y - q[1]) < 5.0 for q in others):
            continue
        centres.append((float(x), float(y)))
    out = []
    for x, y in centres:
        pts = []
        guard = 0
        while len(pts) < 3 and guard < 60:
            guard += 1
            a = rng.uniform(0.0, math.tau)
            r = 1.1 * math.sqrt(rng.random())
            px, py = x + math.cos(a) * r, y + math.sin(a) * r
            if all(math.hypot(px - qx, py - qy) > 0.55 for qx, qy in pts) and ter.height(px, py) > 0.8:
                pts.append((float(px), float(py)))
        out.append(pts)
    ter._hemp_spots = out
    return out


def duckweed_spots(ter):
    """Mats of duckweed on still, shallow water at the edge of the lake: [(x, y)], in a few bays
    (never where the river runs in)."""
    if getattr(ter, "_duckweed_spots", None) is not None:
        return ter._duckweed_spots
    rng = np.random.default_rng(cfg.WORLD_SEED + 223)
    lx, ly = cfg.LAKE_CENTER
    rx, ry = ter.river["mouth"]
    wl = cfg.WATER_LEVEL
    out = []
    for k in range(6):
        a = (k + rng.uniform(-0.25, 0.25)) * math.tau / 6 + 0.3
        ca, sa = math.cos(a), math.sin(a)
        d = 6.0
        while d < 90.0 and wl - ter.height(lx + ca * d * 1.25, ly + sa * d) > 0.35:
            d += 0.5                                # out to where the water is shallow
        cx, cy = lx + ca * d * 1.25, ly + sa * d
        if d >= 90.0 or math.hypot(cx - rx, cy - ry) < 12.0:
            continue
        n = 0
        for _ in range(40):
            if n >= 3:
                break
            x = cx + rng.normal(0.0, 1.4)
            y = cy + rng.normal(0.0, 1.4)
            depth = wl - ter.height(x, y)
            if not 0.06 < depth < 0.5 or ter.in_river(x, y) or ter.altered_at(x, y):
                continue
            if any(math.hypot(x - qx, y - qy) < 0.75 for qx, qy in out):
                continue
            out.append((float(x), float(y)))
            n += 1
    ter._duckweed_spots = out
    return out


SHOWCASE_ITEMS = ("dandelion", "dandelion", "hemp", "hemp", "porcini", "porcini", "chanterelle", "chanterelle",
                  "fly_amanita", "fly_amanita", "duckweed", "moonshine")


def showcase_spots(ter, veg):
    """stats.SHOWCASE: [(item, x, y, z or None)]: a few of every new plant on free ground a few metres
    from the camp (blue moonshine too, though it really grows only in the mountains), and a mat of
    duckweed on the shallow water nearest to it."""
    if not SHOWCASE:
        return []
    if getattr(ter, "_showcase", None) is not None:
        return ter._showcase
    cx, cy = cfg.CAMP_POS
    out = []
    a = math.radians(250.0)                         # on the side towards where the ranger sets out
    k = 0
    for step in range(600):
        if k >= len(SHOWCASE_ITEMS):
            break
        r = 11.5 + 1.2 * (step // 60)               # round the camp, from this side outwards both ways
        j = step % 60
        b = a + 0.06 * ((j + 1) // 2) * (1 if j % 2 else -1)
        x, y = cx + math.cos(b) * r, cy + math.sin(b) * r
        if ter.height(x, y) < 0.8 or ter.altered_at(x, y, 0.5) or ter.in_river(x, y):
            continue
        if any(math.hypot(c.x - x, c.y - y) < c.r + 0.8 for c in veg.colliders):
            continue
        if any(math.hypot(x - q[1], y - q[2]) < 1.1 for q in out):
            continue
        out.append((SHOWCASE_ITEMS[k], float(x), float(y), None))
        k += 1
    best = None                                     # the nearest shallow water
    for r in range(5, 90):
        for j in range(72):
            b = j * math.tau / 72
            x, y = cx + math.cos(b) * r, cy + math.sin(b) * r
            if 0.08 < ter.waters(x, y) - ter.height(x, y) < 0.5 and not ter.in_river(x, y):
                best = (x, y)
                break
        if best:
            break
    if best:
        out.append(("duckweed", float(best[0]), float(best[1]), cfg.WATER_LEVEL + 0.012))
    ter._showcase = out
    return out


def moonshine_spots(ter):
    """Where blue moonshine grows: [(x, y)], single flowers a few metres off the mountain trails (the climb
    to the lookout, the high trail to the pass, the trail along the glacier short of the orcs), high up,
    on ground about as high as the trail beside it, so that it can be reached."""
    if getattr(ter, "_moonshine", None) is not None:
        return ter._moonshine
    rng = np.random.default_rng(cfg.WORLD_SEED + 229)
    legs = []
    for trail in (cfg.PASS_CLIMB, cfg.HIGH_TRAIL, cfg.GLACIER_TRAIL[:-1]):
        legs.extend(zip(trail[:-1], trail[1:]))
    ox, oy = cfg.ORC_POST
    out = []
    tries = 0
    while len(out) < MOONSHINE["count"] and tries < 4000:
        tries += 1
        (ax, ay), (bx, by) = legs[int(rng.integers(len(legs)))]
        t = rng.random()
        px, py = ax + (bx - ax) * t, ay + (by - ay) * t
        ln = math.hypot(bx - ax, by - ay) or 1.0
        nx, ny = -(by - ay) / ln, (bx - ax) / ln
        off = rng.uniform(2.6, 6.0) * rng.choice((-1.0, 1.0))
        x, y = px + nx * off, py + ny * off
        h = ter.height(x, y)
        if h < MOONSHINE["above"] or abs(h - ter.height(px, py)) > 1.6 or ter.in_river(x, y):
            continue
        if ter.ice_at(x, y) > 0.1:
            continue
        if math.hypot(x - ox, y - oy) < cfg.ORC_POST_RADIUS + 12.0:
            continue
        if any(math.hypot(x - qx, y - qy) < MOONSHINE["spacing"] for qx, qy in out):
            continue
        out.append((float(x), float(y)))
    ter._moonshine = out
    return out


def walnut_spots(veg):
    """The walnuts in the grass under the walnut trees: [(x, y, how many)], a few handfuls under each,
    within its crown. (The same every time: the grass leaves room for them before they are laid out.)"""
    if getattr(veg, "_walnut_spots", None) is not None:
        return veg._walnut_spots
    rng = np.random.default_rng(cfg.WORLD_SEED + 237)
    solid = [c for c in veg.colliders]
    out = []
    lo, hi = WALNUT_TREES["piles"]
    nlo, nhi = WALNUT_TREES["nuts"]
    for t in veg.walnut_trees:
        want = int(rng.integers(lo, hi + 1))
        got = 0
        for _ in range(60):
            if got >= want:
                break
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(1.4, 4.2) * t["scale"]
            x, y = t["x"] + math.cos(a) * r, t["y"] + math.sin(a) * r
            if any(math.hypot(x - qx, y - qy) < 1.2 for qx, qy, _n in out):
                continue
            if any(abs(c.x - x) < 2.0 and abs(c.y - y) < 2.0 and math.hypot(c.x - x, c.y - y) < c.r + 0.25
                   for c in solid):
                continue
            out.append((float(x), float(y), int(rng.integers(nlo, nhi + 1))))
            got += 1
    veg._walnut_spots = out
    return out


def apple_spots(veg):
    """The apples of the apple trees: [(x, y, z, hanging)], those that hang within reach under the
    crown and those that have fallen into the grass below."""
    rng = np.random.default_rng(cfg.WORLD_SEED + 227)
    out = []
    for t in veg.apple_trees:
        x0, y0, z0 = t["x"], t["y"], t["z"]
        limbs = sorted(t["limbs"], key=lambda q: q[2])
        lo, hi = APPLE_TREES["hang"]
        n = int(rng.integers(lo, hi + 1))
        for k in range(n):
            ex, ey, _ez = limbs[k % len(limbs)]
            dx, dy = ex - x0, ey - y0
            dn = math.hypot(dx, dy) or 1.0
            r = min(dn * 0.85, 2.0) + rng.uniform(-0.2, 0.2)
            a = math.atan2(dy, dx) + rng.uniform(-0.3, 0.3)
            out.append((x0 + math.cos(a) * r, y0 + math.sin(a) * r, z0 + rng.uniform(1.95, 2.25), True))
        lo, hi = APPLE_TREES["fallen"]
        for k in range(int(rng.integers(lo, hi + 1))):
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(0.8, 2.2) * t["scale"]
            out.append((x0 + math.cos(a) * r, y0 + math.sin(a) * r, None, False))
    return out


def worm_spots(ter):
    """Damp earth by the lake where worms can be dug out: [(x, y)]."""
    if getattr(ter, "_worm_spots", None) is not None:
        return ter._worm_spots
    rng = np.random.default_rng(cfg.WORLD_SEED + 63)
    lx, ly = cfg.LAKE_CENTER
    out = []
    for k in range(14):
        a = k / 14.0 * math.tau + rng.uniform(-0.12, 0.12)
        ca, sa = math.cos(a), math.sin(a)
        d = 10.0
        while d < 90.0 and ter.height(lx + ca * d * 1.25, ly + sa * d) < 0.42 + 0.3 * rng.random():
            d += 0.5
        x, y = lx + ca * d * 1.25, ly + sa * d
        if d < 90.0 and not ter.altered_at(x, y):
            out.append((x, y))
    ter._worm_spots = out
    return out


def beyond_patches(ter):
    """Plants to gather beyond the far meadow, in patches like those of the valley: yarrow and dandelions
    in the open meadow, thistles beside the trail, wild garlic under the trees, wild carrots in the
    meadow by the fields. [(kind, [(x, y), ...])]"""
    if getattr(ter, "_beyond_patches", None) is not None:
        return ter._beyond_patches
    rng = np.random.default_rng(cfg.WORLD_SEED + 173)
    bx0, bx1, by0, by1 = cfg.BEYOND_EAST
    want = (("yarrow", 3), ("dandelion", 3), ("thistle", 2), ("wild_garlic", 3), ("carrot", 2))
    out = []
    centres = []
    for kind, n in want:
        tries = 0
        made = 0
        while made < n and tries < 3000:
            tries += 1
            x, y = float(rng.uniform(bx0 + 22.0, bx1 - 14.0)), float(rng.uniform(by0 + 16.0, by1 - 10.0))
            if ter.in_great_river(x, y) or ter.river["bank"][ter._cell(x, y)[1]][ter._cell(x, y)[0]] > 0.02:
                continue
            gx, gy = ter.gradient(x, y)
            if gx * gx + gy * gy > 0.25 or ter.grain_at(x, y) > 0.05:
                continue
            pd = ter.mask_at(ter.path_dist, x, y)
            opn = float(ter.beyond_open(x, y))
            forest = float(ter.forest_density(np.array([x]), np.array([y]))[0])
            if kind in ("yarrow", "dandelion") and not (opn > 0.7 and pd > 4.0 and x < 500.0):
                continue
            if kind == "thistle" and not 2.4 < pd < 4.5:
                continue
            if kind == "wild_garlic" and not (forest > 0.5 and opn < 0.1 and pd > 4.0):
                continue
            if kind == "carrot" and not (x > 580.0 and opn > 0.8 and pd > 4.0):
                continue
            if any(math.hypot(x - cx, y - cy) < 12.0 for cx, cy in centres):
                continue
            pts = []
            guard = 0
            while len(pts) < 4 and guard < 60:
                guard += 1
                a = rng.uniform(0.0, math.tau)
                r = 1.25 * math.sqrt(rng.random())
                px, py = x + math.cos(a) * r, y + math.sin(a) * r
                if all(math.hypot(px - qx, py - qy) > 0.5 for qx, qy in pts):
                    pts.append((float(px), float(py)))
            out.append((kind, pts))
            centres.append((x, y))
            made += 1
    ter._beyond_patches = out
    return out


def beyond_worms(ter):
    """Damp earth on the banks of the great river, near the bridge, where worms can be dug out."""
    if getattr(ter, "_beyond_worms", None) is not None:
        return ter._beyond_worms
    sec = ter.great["section"]
    out = []
    for y0 in (-78.0, -56.0, -16.0, 6.0, 24.0):
        i = int(np.argmin(np.abs(sec["y"] - y0)))
        cx, cy = float(sec["x"][i]), float(sec["y"][i])
        for side in ((1.0, -1.0) if len(out) % 2 else (-1.0, 1.0)):
            d = 9.0
            while d < 16.0 and ter.height(cx + side * d, cy) < float(sec["z"][i]) + 0.25:
                d += 0.25
            x = cx + side * (d + 0.4)
            gx, gy = ter.gradient(x, cy)
            if gx * gx + gy * gy < 0.5:
                out.append((x, cy))
                break
    ter._beyond_worms = out
    return out


def stone_spots(ter, count=None):
    """Stones that fit the hand, to pick up and throw: on the lake's shore, beside the paths and a few at
    the camp. [(x, y)], the same in every game."""
    if getattr(ter, "_stone_spots", None) is not None:
        return ter._stone_spots
    from .stats import STONE
    count = count or STONE["world"]
    rng = random.Random(cfg.WORLD_SEED + 977)
    lx, ly = cfg.LAKE_CENTER
    cx, cy = cfg.CAMP_POS
    out = [(cx - 3.0, cy - 2.6), (cx - 2.4, cy - 3.1), (cx + 3.6, cy + 2.2)]          # by the camp
    tries = 0
    while len(out) < count and tries < 40000:
        tries += 1
        if rng.random() < 0.5:                      # the lake shore, where the water has worn them round
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(30.0, 75.0)
            x, y = lx + math.cos(a) * r * 1.25, ly + math.sin(a) * r
            h = ter.height(x, y)
            if not 0.08 < h < 0.7:
                continue
        else:                                       # along the paths
            x, y = rng.uniform(-150.0, 150.0), rng.uniform(-150.0, 150.0)
            pd = ter.mask_at(ter.path_dist, x, y)
            if not 1.2 < pd < 3.5 or ter.height(x, y) < 0.3:
                continue
        if any((x - qx) ** 2 + (y - qy) ** 2 < 6.0 ** 2 for qx, qy in out):
            continue
        out.append((x, y))
    ter._stone_spots = out
    return out


class Pickup:
    reach = 2.5

    def __init__(self, item, count, pos, node, fixed_id=None, stuck=False, model=None, verb=None):
        self.item = item
        self.count = count
        self.pos = pos                    # (x, y, z)
        self.node = node
        self.holder = None                # for things drawn only when near: the node that decides that
        self.fixed_id = fixed_id          # world spawns have one, dropped things do not
        self.stuck = stuck                # an arrow sticking in something
        self.model = model                # what it looks like, where that is not the item's own model
        self.verb = verb                  # what the prompt says instead of "Pick up ..."
        self.hpr = (0.0, 0.0, 0.0)
        self.tries = 0                    # how often the ranger has reached into this nest of wild bees (or
                                          # struck this ore with the pick)
        self.vein = None                  # in the rock (DEPOSITS): only the pick breaks it out

    def focus(self):
        return self.pos

    def prompt(self, game):
        return self._prompt() + self._full(game)

    def _full(self, game):
        """A word when the pack has no room for it (arrows go to the quiver: they are left out)."""
        if self.item in ITEMS and ITEMS[self.item]["kind"] != "ammo" and not game.player.inventory.fits(self.item):
            return " (no room in your pack)"
        return ""

    def _prompt(self):
        if self.verb:
            return self.verb
        if self.stuck:
            return "Pull out the arrow" if self.item in ("arrow", "blunt_arrow", "bodkin") else \
                "Pull out the bolt" if self.item == "bolt" else \
                "Pull out the %s" % item_name(self.item).lower()
        if self.count > 1:
            return "Pick up %s (%d)" % (item_name(self.item, self.count), self.count)
        return "Pick up %s" % item_name(self.item)

    def interact(self, game):
        if self.vein:
            p = game.player
            if not p.inventory.has("pick"):
                game.message("It sits fast in the rock. You need a pick to break it out.")
            else:
                if p.weapon != "pick":
                    p.select("pick")
                game.message("Strike the ore with the pick (left button).")
            return
        if self.item == "honey" and self.fixed_id is not None:
            p = game.player                     # wild bees: calm in pipe smoke, angry without it
            if p.smoke_t > 0.0:
                game.message("The smoke of your pipe keeps the bees calm.")
            else:
                # without smoke they drive him off at first: the second or the third try gets the honey
                self.tries += 1
                lo, hi = BEES["tries"]
                need = lo + (sum(ord(ch) for ch in str(self.fixed_id)) % (hi - lo + 1))
                p.take_hit(BEES["sting"], None, kind="sting")
                if not p.alive:
                    return
                if self.tries < need:
                    game.message("The bees drive you off! Try again, or calm them with pipe smoke."
                                 if self.tries == 1 else "Stung again. They will not give it up easily.")
                    game.sound.play("pickup", 0.5, pitch=0.7)
                    return
                game.message("Stung once more, but you have it.")
        left = game.player.inventory.add(self.item, self.count, to_quiver=self.stuck)
        taken = self.count - left
        if taken <= 0:
            game.message("You cannot carry more arrows." if ITEMS[self.item]["kind"] == "ammo" else "Your pack is full.")
            return
        game.message("+%d %s" % (taken, item_name(self.item, taken)) if taken > 1 or ITEMS[self.item]["stack"] > 1
                     else "Taken: %s" % item_name(self.item))
        game.sound.play("coins" if self.item == "coin" else "pickup", pitch=1.2 if self.stuck else 1.0)
        p = game.player
        if HELD_AS.get(self.item) == "stick" and p.weapon == "fist" and p.wstate == "idle":
            p.select("stick")                   # (with empty hands, the rabbit stick he picks up goes into his hand)
        if left > 0:
            self.count = left
            return
        game.pickups.remove(self)


def _arch(width, depth, rise, color, segs=8, lift=0.0, x0=None, x1=None):
    """A vaulted lid: the roof of a chest from y = 0 to y = depth, `rise` high in the middle."""
    m = Mesh()
    xa = -width * 0.5 if x0 is None else x0
    xb = width * 0.5 if x1 is None else x1
    pts = []
    for k in range(segs + 1):
        t = k / segs
        pts.append((depth * 0.5 - math.cos(t * math.pi) * (depth * 0.5 + lift), math.sin(t * math.pi) * (rise + lift)))
    for k in range(segs):
        (ya, za), (yb, zb) = pts[k], pts[k + 1]
        m.add_mesh(quad((xa, ya, za), (xb, ya, za), (xb, yb, zb), (xa, yb, zb), color))
    for x in (xa, xb):                                   # the two gable ends
        m.add([(x, depth * 0.5, 0.0)] + [(x, y, z) for y, z in pts], (1.0 if x > 0 else -1.0, 0, 0), None,
              [(0, k + 1, k + 2) for k in range(segs)], color)
    m.double_sided()
    return m


class Chest:
    """A chest of planks with iron bands. What is in it is taken out and put in through the window of
    the exchange: it holds `places` kinds of things (20 or 30, see tradeui.THEIR_GRIDS), as many of each as
    are put in."""
    reach = 2.4

    @classmethod
    def in_tower(cls, gfx, parent, tower):
        """The bandits' chest on the tower's upper floor, with what they keep in it."""
        ang = tw.LEDGE_A0 + 6.5 * tw.COL_DEG
        x, y, z = tower.point(ang, tw.RI - 0.62, tw.FLOOR_H)
        face = math.degrees(math.atan2(tower.cy - y, tower.cx - x)) - 90.0
        return cls(gfx, parent, x, y, z, face, CHEST, "In the chest")

    def __init__(self, gfx, parent, x, y, z, face, items=(), title="In the chest", places=20):
        self.opened = False
        self.places = places
        self.start = [[i, c] for i, c in items]        # what is in it at the start of a game
        self.items = [[i, c] for i, c in items]
        self.title = title
        self.pos = (x, y, z + 0.35)
        self.root = parent.attachNewNode("chest")
        self.root.setPos(x, y, z)
        self.root.setH(face)
        iron = (0.20, 0.20, 0.21, 1.0)
        brass = (0.66, 0.56, 0.28, 1.0)
        # the body: four walls of planks on low feet, iron bands and corner irons, a lock plate
        base = Mesh()
        for k in range(4):                                  # planks, each a little different in tone
            tone = 0.70 + 0.10 * ((k * 7) % 3) / 2.0
            base.add_mesh(box(0.80, 0.50, 0.082, (0, 0, 0.065 + 0.086 * k + 0.041), (tone, tone * 0.86, tone * 0.68, 1.0),
                              uv_scale=1.4))
        base.add_mesh(box(0.76, 0.46, 0.02, (0, 0, 0.06), (0.30, 0.24, 0.18, 1.0), uv_scale=1.4))
        for sx in (-0.37, 0.37):
            for sy in (-0.22, 0.22):
                base.add_mesh(box(0.07, 0.07, 0.06, (sx, sy, 0.03), (0.36, 0.28, 0.20, 1.0), uv_scale=1.4))
                base.add_mesh(box(0.075, 0.075, 0.34, (sx * 1.005, sy * 1.01, 0.235), iron, uv_scale=0.01))
        for sx in (-0.20, 0.20):
            base.add_mesh(box(0.045, 0.515, 0.345, (sx, 0, 0.235), iron, uv_scale=0.01))
        base.add_mesh(box(0.10, 0.02, 0.12, (0, 0.262, 0.33), brass, uv_scale=0.01))
        base.add_mesh(box(0.03, 0.03, 0.035, (0, 0.270, 0.32), (0.10, 0.09, 0.08, 1.0), uv_scale=0.01))
        for sx in (-0.41, 0.41):                            # a ring handle on either side
            base.add_mesh(box(0.02, 0.14, 0.02, (sx, 0, 0.27), iron, uv_scale=0.01))
        b = self.root.attachNewNode(base.to_node("chest_base"))
        # the lid: a vault of planks with the same iron bands, hinged at the back
        lid = _arch(0.82, 0.52, 0.17, (0.76, 0.65, 0.50, 1.0))
        lid.box_uv(1.4)
        for sx in (-0.20, 0.20):
            lid.add_mesh(_arch(0.0, 0.52, 0.17, iron, lift=0.008, x0=sx - 0.023, x1=sx + 0.023))
        for sx in (-0.398, 0.398):
            lid.add_mesh(_arch(0.0, 0.52, 0.17, iron, lift=0.006, x0=sx - 0.02, x1=sx + 0.02))
        lid.add_mesh(box(0.80, 0.50, 0.03, (0, 0.26, 0.012), (0.42, 0.33, 0.24, 1.0), uv_scale=1.4))
        lid.add_mesh(box(0.08, 0.02, 0.07, (0, 0.525, 0.02), brass, uv_scale=0.01))
        self.lid = self.root.attachNewNode(lid.to_node("chest_lid"))
        self.lid.setPos(0, -0.26, 0.36)
        for n in (b, self.lid):
            n.setShader(gfx.shaders.get("object"))
            n.setTexture(gfx.tex.wood)
        self.collider_xy = (x, y)
        self.top = z + 0.50
        self.bottom = z
        self._angle = 0.0

    def set_open(self, flag, instant=False):
        self.opened = flag
        if instant:
            self._angle = 105.0 if flag else 0.0
            self.lid.setP(self._angle)

    def update(self, dt):
        target = 105.0 if self.opened else 0.0
        if abs(self._angle - target) > 0.1:
            step = 240.0 * dt
            self._angle = min(target, self._angle + step) if target > self._angle else max(target, self._angle - step)
            self.lid.setP(self._angle)

    def focus(self):
        return self.pos

    def prompt(self, game):
        return None if self.opened else "Open the chest"

    def interact(self, game):
        """Lift the lid and look inside: the ranger chooses what to take, and may leave things in it."""
        if self.opened:
            return
        self.set_open(True)
        game.sound.play("chest", 1.0, self.pos)
        game.open_chest(self)

    def closed(self, items):
        """The window was closed: this is what stays in the chest."""
        self.items = [[i, c] for i, c in items]
        self.set_open(False)


BUSH_SPOTS = ((-33.0, -66.0), (-9.0, -44.0), (-26.0, -18.0), (-34.0, 22.0), (12.0, -30.0), (48.0, -30.0),
              (78.0, -46.0), (70.0, 30.0), (20.0, 72.0), (-60.0, 8.0))


class BerryBush:
    """A bush that bears berries, and bears again some time after it was picked."""
    reach = 2.6

    def __init__(self, gfx, parent, x, y, z, seed):
        rng = np.random.default_rng(900 + seed)
        self.pos = (x, y, z + 0.55)
        self.xy = (x, y)
        self.wait = 0.0                     # seconds until there are berries again (0 = ripe)
        self.rng = rng
        self.root = parent.attachNewNode("berry_bush")
        self.root.setPos(x, y, z)
        # a dark, leafy bush like the others of the forest: a core of shadow, leaves around it
        from panda3d.core import TransparencyAttrib
        from .vegetation import make_bush
        core = Mesh()
        for k in range(3):
            a = k * 2.1 + rng.random()
            r = 0.16 * (k > 0)
            part = blob(0.21, 0.20, 0.19, seed=seed * 7 + k, subdiv=1, rough=0.30, uv_scale=1.5)
            part.tint((0.20, 0.33, 0.16))
            part.translate(math.cos(a) * r * 0.7, math.sin(a) * r * 0.7, 0.30 + 0.06 * (k == 0))
            core.add_mesh(part)
        cn = self.root.attachNewNode(core.to_node("bush_core"))
        cn.setShader(gfx.shaders.get("object"))
        cn.setTexture(gfx.tex.detail)
        leaves = make_bush(rng, 0.66)
        leaves.add_mesh(make_bush(rng, 0.52))               # a second, smaller layer fills the gaps
        leaves.col[:, :3] *= 1.12                           # the leaves' own dark green, a shade lighter in the shadow
        ln = self.root.attachNewNode(leaves.to_node("bush_leaves"))
        ln.setShader(gfx.shaders.get("foliage"))
        ln.setTexture(gfx.tex.leaves)
        ln.setTwoSided(True)
        ln.setTransparency(TransparencyAttrib.MMultisample)
        ln.setTag("shadow", "foliage")
        fruit = Mesh()
        for k in range(30):
            a = rng.uniform(0.0, math.tau)
            el = rng.uniform(0.05, 1.25)
            r = 0.36 + 0.08 * rng.random()
            fruit.add_mesh(ellipsoid(0.026, 0.026, 0.026, 6, 4, (0.70, 0.05, 0.09, 1.0),
                                     (math.cos(a) * math.cos(el) * r, math.sin(a) * math.cos(el) * r,
                                      0.34 + math.sin(el) * 0.40)))
        self.fruit = self.root.attachNewNode(fruit.to_node("bush_berries"))
        self.fruit.setShader(gfx.shaders.get("object"))
        self.fruit.setTexture(gfx.tex.white)

    def set_wait(self, seconds):
        self.wait = max(0.0, seconds)
        if self.wait > 0.0:
            self.fruit.hide()
        else:
            self.fruit.show()

    def update(self, dt):
        if self.wait > 0.0:
            self.set_wait(self.wait - dt)

    def focus(self):
        return self.pos

    def prompt(self, game):
        return "Pick the berries" if self.wait <= 0.0 else None

    def interact(self, game):
        if self.wait > 0.0:
            return
        lo, hi = BERRIES["handful"]
        game.give("berries", int(self.rng.integers(lo, hi + 1)))
        self.set_wait(BERRIES["regrow_seconds"])


class RoseBush(BerryBush):
    """A wild rose: pale pink flowers all summer long, and red hips to pick."""

    def __init__(self, gfx, parent, x, y, z, seed):
        super().__init__(gfx, parent, x, y, z, 500 + seed)
        rng = self.rng
        self.root.setScale(1.25)
        self.pos = (x, y, z + 0.70)
        self.fruit.removeNode()
        fruit = Mesh()
        for k in range(22):
            a = rng.uniform(0.0, math.tau)
            el = rng.uniform(0.05, 1.25)
            r = 0.37 + 0.07 * rng.random()
            fruit.add_mesh(ellipsoid(0.020, 0.020, 0.028, 6, 4, (0.82, 0.13, 0.07, 1.0),
                                     (math.cos(a) * math.cos(el) * r, math.sin(a) * math.cos(el) * r,
                                      0.34 + math.sin(el) * 0.40)))
        self.fruit = self.root.attachNewNode(fruit.to_node("rose_hips"))
        self.fruit.setShader(gfx.shaders.get("object"))
        self.fruit.setTexture(gfx.tex.white)
        flowers = Mesh()
        for k in range(16):
            a = rng.uniform(0.0, math.tau)
            el = rng.uniform(0.15, 1.3)
            r = 0.43 + 0.05 * rng.random()
            cx, cy, cz = math.cos(a) * math.cos(el) * r, math.sin(a) * math.cos(el) * r, 0.34 + math.sin(el) * 0.42
            pink = (0.97, 0.72 + 0.12 * rng.random(), 0.80, 1.0)
            f = Mesh()
            for i in range(5):
                pa = i * math.tau / 5.0
                f.add_mesh(ellipsoid(0.020, 0.014, 0.004, 5, 2, pink, (math.cos(pa) * 0.020, math.sin(pa) * 0.020, 0.0)))
            f.add_mesh(ellipsoid(0.009, 0.009, 0.006, 5, 3, (0.96, 0.82, 0.22, 1.0), (0.0, 0.0, 0.003)))
            # each flower looks outwards from the bush
            f.transform(mat_chain(mat_translate(cx, cy, cz), mat_rot_z(math.degrees(a) - 90.0),
                                  mat_rot_x(-(90.0 - math.degrees(el)))))
            flowers.add_mesh(f)
        fn = self.root.attachNewNode(flowers.to_node("rose_flowers"))
        fn.setShader(gfx.shaders.get("object"))
        fn.setTexture(gfx.tex.white)
        fn.setTwoSided(True)

    def prompt(self, game):
        return "Pick the rose hips" if self.wait <= 0.0 else None

    def interact(self, game):
        if self.wait > 0.0:
            return
        lo, hi = ROSES["handful"]
        game.give("rose_hip", int(self.rng.integers(lo, hi + 1)))
        self.set_wait(ROSES["regrow_seconds"])


# where wild roses are looked for a free spot (near the paths, the water and the edges of the open ground)
ROSE_SPOTS = ((-13.5, -70.5), (9.5, -22.5), (48.0, -27.5), (79.0, -51.0), (101.5, -33.5), (-24.5, 30.0), (-9.0, 86.0),
              (-71.0, -10.0), (36.0, 64.0), (-48.0, -96.0))


def rose_places(ter, phys):
    """A free spot near each of ROSE_SPOTS: dry, not in the river, not at a trunk or a rock."""
    out = []
    for x0, y0 in ROSE_SPOTS:
        for i in range(40):
            a = i * 2.39996
            r = 0.0 if i == 0 else 0.8 * math.sqrt(i)
            x, y = x0 + math.cos(a) * r, y0 + math.sin(a) * r
            if ter.height(x, y) < 0.8 or ter.in_river(x, y) or ter.altered_at(x, y, 1.0):
                continue
            if any(math.hypot(c.x - x, c.y - y) < c.r + 0.9 for c in phys.nearby(x, y, 1.5)):
                continue
            out.append((x, y))
            break
    return out


def hash_of(text):
    """A number that is the same for the same text in every run of the game."""
    import zlib
    return zlib.crc32(str(text).encode("utf-8"))


class Pickups:
    def __init__(self, game):
        self.game = game
        self.gfx = game.gfx
        self.root = game.gfx.render.attachNewNode("pickups")
        # small things cast no shadow worth the cost and are not seen in the lake's mirror image: they
        # are drawn in the main view only
        self.root.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.items = []
        self._near = None
        self.taken = {}                   # fixed ids that are gone -> the time (game clock) they were taken
        self._spawns = None
        self._by_id = {}
        self._extra = {}                  # fixed id -> what is special about it: model, verb, hpr
        self.regrow_t = 0.0
        self._cells = {}                  # (i, j) -> the node of a cell of the map: what grows there hangs on it
        self._near_t = 0.0
        self._near_at = (0.0, 0.0)

    # ------------------------------------------------------------------ creation
    def _place(self, item, pos, hpr=None, model=None):
        key = model or item
        node = make_item(self.gfx, key, self.root)
        pose, lift = GROUND_POSE.get(key, ((0, 0, 0), 0.0))
        node.setPos(pos[0], pos[1], pos[2] + lift)
        node.setHpr(*(hpr or pose))
        return node

    def add(self, item, count, pos, fixed_id=None, hpr=None):
        model = "arrows" if item == "arrow" and count > 1 else ("pouch" if item == "coin" and count > 4 else None)
        extra = self._extra.get(fixed_id, {})
        model = extra.get("model", model)
        hpr = extra.get("hpr", hpr)
        node = self._place(item, pos, hpr, model)
        if "scale" in extra:
            node.setScale(extra["scale"])
        size = PLANT_SIZE.get(item)
        if size and fixed_id is not None:
            # something that grows here: its own size and turn, the same every time
            k = (hash_of(fixed_id) % 1000) / 1000.0
            node.setScale(size * (0.85 + 0.3 * k))
            node.setH(360.0 * ((k * 7.0) % 1.0))
        holder = None
        if fixed_id is not None:
            lod = LODNode("near")
            lod.addSwitch(DRAW_NEAR, 0.0)
            holder = self._cell(pos).attachNewNode(lod)
            holder.setPos(self.root, pos[0], pos[1], pos[2])
            node.wrtReparentTo(holder)
        p = Pickup(item, count, (pos[0], pos[1], pos[2] + (0.22 if size else (0.0 if "hpr" in extra else 0.08))),
                   node, fixed_id, verb=extra.get("verb"))
        p.vein = extra.get("vein")
        p.holder = holder
        self.items.append(p)
        self._near = None
        return p

    def _cell(self, pos):
        """The node of the cell of the map a place lies in. A cell further away than anything in it
        could be seen from is passed over as a whole."""
        key = (int(math.floor(pos[0] / CELL)), int(math.floor(pos[1] / CELL)))
        cell = self._cells.get(key)
        if cell is None:
            lod = LODNode("cell")
            lod.addSwitch(DRAW_NEAR + CELL * 0.75 + 12.0, 0.0)
            far = self.root.attachNewNode(lod)
            cx, cy = (key[0] + 0.5) * CELL, (key[1] + 0.5) * CELL
            far.setPos(cx, cy, pos[2])
            # (a node that switches by distance shows one of its children: all things hang on that one)
            cell = far.attachNewNode("things")
            self._cells[key] = cell
        return cell

    def near(self, eye):
        """The things that lie within 25 m of the eye. (There are hundreds of things in the world;
        this list is made anew four times a second, and at once when a thing comes or goes or the
        eye is suddenly somewhere else, as after loading a game.)"""
        t = self.game.clock
        ex, ey = eye[0], eye[1]
        if (self._near is None or not 0.0 <= t - self._near_t < 0.25
                or abs(ex - self._near_at[0]) > 5.0 or abs(ey - self._near_at[1]) > 5.0):
            self._near = [p for p in self.items if abs(p.pos[0] - ex) < 25.0 and abs(p.pos[1] - ey) < 25.0]
            self._near_t = t
            self._near_at = (ex, ey)
        return self._near

    def lay_blanket(self, x, y, z, yaw):
        """The blanket rolled out on the ground, lying the way the ground lies."""
        ter = self.game.world.terrain
        node = make_item(self.gfx, "blanket_flat", self.root)
        fx, fy = heading_vec(yaw)
        gx, gy = ter.gradient(x, y)
        on_land = abs(ter.height(x, y) - z) < 0.3
        pitch = math.degrees(math.atan(gx * fx + gy * fy)) if on_land else 0.0
        roll = -math.degrees(math.atan(gx * fy - gy * fx)) if on_land else 0.0
        node.setPos(x, y, z + 0.012)
        node.setHpr(yaw, pitch, roll)
        p = Pickup("blanket", 1, (x, y, z + 0.12), node, None, model="blanket_flat", verb="Roll up the blanket")
        p.reach = 3.0
        self.items.append(p)
        self._near = None
        return p

    def add_stuck_arrow(self, node, pos, item="arrow"):
        """An arrow that hit the world stays where it is and can be pulled out (a blunt arrow sticks only
        in the straw of the practice target)."""
        node.wrtReparentTo(self.root)
        p = Pickup(item, 1, pos, node, None, stuck=True)
        self.items.append(p)
        self._near = None
        # do not let them pile up without end
        stuck = [q for q in self.items if q.stuck]
        if len(stuck) > 60:
            self.remove(stuck[0])
        return p

    def drop(self, item, count, pos):
        """Put something on the ground near a position."""
        phys = self.game.world.physics
        a = np.random.random() * math.tau
        x = pos[0] + math.cos(a) * 0.5
        y = pos[1] + math.sin(a) * 0.5
        z = phys.ground(x, y, pos[2] + 0.3)
        return self.add(item, count, (x, y, z), hpr=(np.random.random() * 360.0, 0, 0)
                        if item not in ("knife", "axe", "bow") else None)

    def remove(self, p):
        if p in self.items:
            self.items.remove(p)
            self._near = None
        if p.fixed_id is not None:
            self.taken[p.fixed_id] = self.game.clock
        if p.node is not None:
            (p.holder or p.node).removeNode()
            p.node = p.holder = None

    def clear(self):
        for p in list(self.items):
            if p.node is not None:
                (p.holder or p.node).removeNode()
        for cell in self._cells.values():
            cell.getParent().removeNode()
        self._cells = {}
        self.items = []
        self._near = None
        self.taken = {}

    # ------------------------------------------------------------------ the world's own items
    def world_spawns(self):
        """(fixed id, item, count, (x, y, z)) of everything that lies around in a new game."""
        if self._spawns is not None:
            return self._spawns
        game = self.game
        world = game.world
        phys = world.physics
        ter = world.terrain
        cx, cy = cfg.CAMP_POS
        cz = ter.camp_base
        tower = world.tower
        out = []

        def at(item, count, x, y, z=None, fid=None):
            if z is None:
                z = phys.ground(x, y, ter.height(x, y) + 0.2)
            out.append((fid or "w%d" % len(out), item, count, (x, y, z)))

        # the camp
        at("arrow", 8, cx - 4.2, cy + 1.9)
        at("apple", 2, cx - 5.0, cy + 0.3, cz + 0.70)
        at("bread", 1, cx + 2.6, cy + 0.9)
        at("mushroom", 1, cx + 5.5, cy - 4.5)
        # along the path and by the lake
        for item, count, x, y in (("herb", 1, -22.0, -47.0), ("mushroom", 1, -6.0, -36.5), ("mushroom", 2, -14.5, -27.0),
                                  ("herb", 1, -17.0, -12.0), ("herb", 1, -12.0, 2.0), ("apple", 1, -30.5, 13.0),
                                  ("herb", 1, -22.0, 24.0), ("mushroom", 1, -33.0, 31.0), ("arrow", 3, -20.0, 33.0),
                                  ("herb", 1, 14.0, -24.0), ("herb", 1, 52.0, -8.0), ("mushroom", 2, 30.0, -47.0),
                                  ("arrow", 4, 58.0, -47.0), ("apple", 2, 70.0, -34.0), ("herb", 1, 66.0, -52.0),
                                  ("herb", 1, 76.0, 12.0), ("mushroom", 1, 62.0, 48.0), ("herb", 1, 20.0, 66.0),
                                  ("mushroom", 2, -4.0, 70.0), ("arrow", 2, 44.0, 62.0)):
            if ter.height0(x, y) > 0.35:
                at(item, count, x, y)
        # more mushrooms and herbs deep in the wood
        rng = np.random.default_rng(cfg.WORLD_SEED + 31)
        n = 0
        tries = 0
        while n < 16 and tries < 400:
            tries += 1
            x, y = rng.uniform(-112.0, 112.0, 2)
            if math.hypot(x, y) > 116.0 or ter.height0(x, y) < 0.8:
                continue
            if ter.mask_at(ter.path_dist0, x, y) < 4.0 or float(ter.forest_density(np.array([x]), np.array([y]))[0]) < 0.45:
                continue
            if math.hypot(x - tower.cx, y - tower.cy) < 18.0:
                continue
            at("mushroom" if n % 3 else "herb", 1 + (n % 4 == 0), float(x), float(y))
            n += 1
        # the bandits' store in the tower
        x, y, z = tower.point(308.0, 1.9, 0.04)
        at("arrow", 6, x, y, z)
        x, y, z = tower.point(277.0, 2.6, 0.04)
        at("bread", 2, x, y, z + 0.82)
        x, y, z = tower.point(40.0, 1.6, 0.04)
        at("coin", 7, x, y, z)
        # (the older things keep their numbers; where the land has changed since, they are gone)
        out = [e if not ter.altered_at(e[3][0], e[3][1]) else (e[0], None, 0, e[3]) for e in out]
        # ---- plants to gather, in patches (see plant_patches)
        n = 0
        for kind, pts in plant_patches(ter):
            for x, y in pts:
                if ter.altered_at(x, y) or ter.in_river(x, y):
                    out.append(("p%d" % n, None, 0, (x, y, 0.0)))       # the land was changed under it: gone
                else:
                    at(kind, 1, x, y, fid="p%d" % n)
                    if kind == "carrot":
                        self._extra["p%d" % n] = dict(model="carrot_plant", verb="Dig up a wild carrot")
                n += 1
        # ---- dry branches on the forest floor
        rng = np.random.default_rng(cfg.WORLD_SEED + 61)
        spots = [(-33.0, -84.5), (-18.5, -80.0), (-36.5, -66.0)]
        tries = 0
        while len(spots) < 46 and tries < 4000:
            tries += 1
            x, y = (float(v) for v in rng.uniform(-112.0, 112.0, 2))
            if math.hypot(x, y) > 117.0 or ter.height(x, y) < 0.8 or ter.altered_at(x, y, 1.0):
                continue
            if ter.mask_at(ter.path_dist, x, y) < 2.2 or float(ter.forest_density(np.array([x]), np.array([y]))[0]) < 0.38:
                continue
            if math.hypot(x - tower.cx, y - tower.cy) < 15.0 or any(math.hypot(x - sx, y - sy) < 7.0 for sx, sy in spots):
                continue
            if any(math.hypot(c.x - x, c.y - y) < c.r + 0.4 for c in phys.nearby(x, y, 0.6)):
                continue
            spots.append((x, y))
        for k, (x, y) in enumerate(spots):
            at("wood", 1 + (k % 3 == 0), x, y, fid="f%d" % k)
        # ---- worms in the damp earth by the lake
        for k, (x, y) in enumerate(worm_spots(ter)):
            at("worm", 2 + k % 2, x, y, fid="m%d" % k)
        # ---- supplies: potatoes at the camp, oats and linen in the bandits' store
        at("potato", 3, cx + 3.4, cy - 2.2, fid="x0")
        x, y, z = tower.point(296.0, 1.9, 0.04)
        at("oat", 2, x, y, z, fid="x1")
        x, y, z = tower.point(250.0, 2.7, 0.04)
        at("cloth", 2, x, y, z, fid="x2")
        # ---- the drowned pedlar's purse, where the lake is deepest
        lx, ly = cfg.LAKE_CENTER
        best = (lx, ly)
        for ix in range(-24, 25, 2):
            for iy in range(-24, 25, 2):
                if ter.height(lx + ix, ly + iy) < ter.height(*best):
                    best = (lx + ix, ly + iy)
        at("coin", 28, best[0], best[1], ter.height(*best) + 0.02, fid="purse")
        # ---- the old mine: what the dead miner had with him, and what he dropped where the water is deep now
        (ax, ay, az), (bx, by, bz), (cx_, cy_, cz_) = world.landmarks.mine_finds
        out.append(("n0", "silver_ore", 3, (ax, ay, az)))
        out.append(("n1", "coin", 24, (bx, by, bz)))
        out.append(("n2", "gold_nugget", 1, (cx_, cy_, cz_ + 0.02)))
        # ---- round five: acorns under the oaks, feathers by the water and on the lookout, resin on the pines
        trees = world.vegetation.tree_positions
        trunks = {(round(c.x, 2), round(c.y, 2)): c for cell in phys.grid.values() for c in cell if c.kind == "tree"}
        rng = np.random.default_rng(cfg.WORLD_SEED + 67)
        oaks = [(x, y) for x, y, kind in trees if kind == "oak" and math.hypot(x, y) < 112.0 and ter.height(x, y) > 0.9]
        order = rng.permutation(len(oaks))
        spots = []
        for i in order:
            if len(spots) >= 24:
                break
            ox, oy = oaks[int(i)]
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(1.3, 2.3)
            x, y = ox + math.cos(a) * r, oy + math.sin(a) * r
            if ter.altered_at(x, y, 1.0) or ter.height(x, y) < 0.7 or any(math.hypot(x - sx, y - sy) < 14.0 for sx, sy in spots):
                continue
            if any(math.hypot(c.x - x, c.y - y) < c.r + 0.3 for c in phys.nearby(x, y, 0.5)):
                continue
            spots.append((x, y))
        for k, (x, y) in enumerate(spots):
            at("acorn", 3 + k % 3, x, y, fid="a%d" % k)
            self._extra["a%d" % k] = dict(verb="Gather acorns")
        k = 0
        for wx, wy in worm_spots(ter)[::2]:             # geese have been at the water's edge
            dx, dy = wx - lx, wy - ly
            dn = math.hypot(dx, dy) or 1.0
            x, y = wx + dx / dn * 2.2 + rng.uniform(-1.0, 1.0), wy + dy / dn * 2.2 + rng.uniform(-1.0, 1.0)
            if ter.height(x, y) > 0.5 and not ter.altered_at(x, y):
                at("feather", 1 + k % 2, float(x), float(y), fid="q%d" % k)
                k += 1
        llx, lly, _llz = ter.lookout
        for dx, dy in ((-2.6, 3.4), (1.8, -4.1)):       # and eagles on the lookout
            at("feather", 1, llx + dx, lly + dy, fid="q%d" % k)
            k += 1
        # ---- wild bees in a few old oaks, far from each other
        got = []
        for i in rng.permutation(len(oaks)):
            if len(got) >= BEES["nests"]:
                break
            ox, oy = oaks[int(i)]
            c = trunks.get((round(ox, 2), round(oy, 2)))
            if c is None or c.r < 0.30 or any(math.hypot(ox - qx, oy - qy) < 55.0 for qx, qy in got):
                continue
            if math.hypot(ox - cx, oy - cy) < 30.0 or math.hypot(ox - tower.cx, oy - tower.cy) < 30.0:
                continue
            got.append((ox, oy))
            a = rng.uniform(0.0, math.tau)
            rr = c.r * 0.86
            z = ter.height(ox, oy) + rng.uniform(1.45, 1.75)
            fid = "h%d" % (len(got) - 1)
            lo, hi = BEES["honey"]
            out.append((fid, "honey", int(rng.integers(lo, hi + 1)), (ox + math.cos(a) * rr, oy + math.sin(a) * rr, z)))
            self._extra[fid] = dict(model="honey_nest", verb="Take honey from the wild bees",
                                    hpr=(math.degrees(a) - 90.0, 0.0, 0.0))
        self.bee_nests = [e[3] for e in out if e[0].startswith("h")]
        pines = [(x, y) for x, y, kind in trees if kind == "pine" and math.hypot(x, y) < 118.0 and ter.height(x, y) > 0.9]
        order = rng.permutation(len(pines))
        got = []
        for i in order:
            if len(got) >= RESIN["trees"]:
                break
            px, py = pines[int(i)]
            c = trunks.get((round(px, 2), round(py, 2)))
            if c is None or any(math.hypot(px - qx, py - qy) < 9.0 for qx, qy in got):
                continue
            got.append((px, py))
            a = rng.uniform(0.0, math.tau)
            rr = c.r * 0.80 + 0.012                     # (the collider is a little wider than the trunk at this height)
            z = ter.height(px, py) + rng.uniform(1.05, 1.45)
            fid = "r%d" % (len(got) - 1)
            out.append((fid, "resin", 1 + (len(got) % 4 == 0), (px + math.cos(a) * rr, py + math.sin(a) * rr, z)))
            self._extra[fid] = dict(model="resin_bark", verb="Scrape off the resin", hpr=(math.degrees(a) - 90.0, 0.0, 0.0))
        # (the blanket on the tower's stair is a bed now, only to sleep on: app.TowerBed)
        # ---- on the glacier: what the dead man had with him, and the pack he left beyond the bridge of ice
        finds = world.landmarks.ice_finds
        for fid, item, count, where in (("ice_letter", "letter", 1, "letter"), ("ice_purse", "coin", 46, "purse"),
                                        ("ice_boots", "nail_boots", 1, "boots"), ("ice_rope", "rope", 3, "rope"),
                                        ("ice_flares", "flare", 2, "flares"), ("ice_arrows", "arrow", 10, "arrows"),
                                        ("ice_cloth", "cloth", 2, "cloth")):
            out.append((fid, item, count, finds[where]))
        # ---- the mushrooms under the trees, hemp in the open grass, duckweed on the shallow water
        for k, (item, count, x, y) in enumerate(mushroom_spots(ter, world.vegetation)):
            at(item, count, x, y, fid="u%d" % k)
        k = 0
        for pts in hemp_spots(ter):
            for x, y in pts:
                at("hemp", 1, x, y, fid="e%d" % k)
                self._extra["e%d" % k] = dict(verb="Cut hemp")
                k += 1
        for k, (x, y) in enumerate(duckweed_spots(ter)):
            at("duckweed", 1, x, y, cfg.WATER_LEVEL + 0.012, fid="k%d" % k)
            self._extra["k%d" % k] = dict(verb="Skim off duckweed")
        # ---- stones to throw: by the lake, beside the paths, at the camp
        for k, (x, y) in enumerate(stone_spots(ter)):
            at("stone", 1 if k % 3 else 2, x, y, fid="sn%d" % k)
            self._extra["sn%d" % k] = dict(hpr=(float(hash_of("sn%d" % k) % 360), 0.0, 0.0), scale=1.35)
        # ---- in the swamp: reed mace whose root can be pulled up and eaten
        from .swamp import cattail_spots
        for k, (x, y) in enumerate(cattail_spots(ter)):
            at("cattail_root", 1, x, y, ter.height(x, y), fid="ct%d" % k)
            self._extra["ct%d" % k] = dict(model="cattail_plant", verb="Pull up the cattail root")
        # ---- and the herbs Selene asks for: bog myrtle on the hummocks, sundew on the moss by the pools
        from .swamp import myrtle_spots, sundew_spots
        for k, (x, y) in enumerate(myrtle_spots(ter)):
            at("bog_myrtle", 2, x, y, ter.height(x, y), fid="myr%d" % k)
            self._extra["myr%d" % k] = dict(model="bog_myrtle_plant", verb="Pick bog myrtle")
        for k, (x, y) in enumerate(sundew_spots(ter)):
            at("sundew", 1, x, y, ter.height(x, y), fid="sdw%d" % k)
            self._extra["sdw%d" % k] = dict(model="sundew_plant", verb="Pick sundew")
        # ---- blue moonshine, by the mountain trails
        for k, (x, y) in enumerate(moonshine_spots(ter)):
            at("moonshine", 1, x, y, fid="z%d" % k)
        # ---- the walnut trees: handfuls of walnuts in the grass beneath them
        for k, (x, y, n) in enumerate(walnut_spots(world.vegetation)):
            at("walnut", n, x, y, fid="j%d" % k)
            self._extra["j%d" % k] = dict(verb="Gather walnuts")
        # ---- the apple trees: apples within reach under the crown, and some fallen into the grass
        for k, (x, y, z, hanging) in enumerate(apple_spots(world.vegetation)):
            fid = "t%d" % k
            if hanging:
                out.append((fid, "apple", 1, (x, y, z)))
                self._extra[fid] = dict(verb="Pick an apple", hpr=(float(hash_of(fid) % 360), 0.0, 0.0))
            else:
                at("apple", 1, x, y, fid=fid)
        # ---- two throwing spears at the camp, lying beside the arrows
        for k, (dx, dy, turn) in enumerate(((-4.5, 1.2, 72.0), (-4.0, 0.75, 258.0))):
            fid = "s%d" % k
            at("javelin", 1, cx + dx, cy + dy, fid=fid)
            self._extra[fid] = dict(hpr=(turn, 0.0, 0.0))
        # ---- stats.SHOWCASE: the new plants close to the camp, to look at them
        verbs = {"hemp": "Cut hemp", "duckweed": "Skim off duckweed"}
        for k, (item, x, y, z) in enumerate(showcase_spots(ter, world.vegetation)):
            at(item, 1 if item != "chanterelle" else 2, x, y, z, fid="y%d" % k)
            if item in verbs:
                self._extra["y%d" % k] = dict(verb=verbs[item])
        self._beyond_spawns(out, at, trunks)
        self._powder_spawns(out, at)
        self._ore_spawns(out, at)
        self._spawns = out
        self._by_id = {e[0]: e for e in out}
        return out

    def _ore_spawns(self, out, at):
        """What the pick breaks out of the rocks (DEPOSITS): iron and copper ore on the rocks round the old
        mine, tin on the rocks of the hills, salt on the low rocks, silver and gold in quartz and gems in
        crystals high up, and some of it in the old mine itself. It sits fast: only the pick breaks it out
        (strike_ore). It shows again after a while (each kind after its own `wait`)."""
        world = self.game.world
        ter = world.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 1499)
        mine = ter.mine
        gx, gy = mine["gate"]
        ux, uy = mine["dir"]
        allrocks = sorted({(round(c.x, 2), round(c.y, 2)): c for cell in world.physics.grid.values() for c in cell
                           if c.kind == "rock" and c.r > 0.55}.values(), key=lambda c: (c.x, c.y))
        by_height = sorted(allrocks, key=lambda c: c.top)
        n = len(by_height)
        rank = {id(c): i / max(n - 1, 1) for i, c in enumerate(by_height)}
        used = set()
        bx, by = mine["back"]
        spots = [(3.0, 2.4), (5.5, -2.5), (8.0, 2.3), (10.5, -2.4), (4.2, -2.6), (7.0, 2.5), (9.5, 2.2), (2.0, -2.3)]
        spot = 0

        def pick_rocks(kind, d):
            if d["where"] == "near_mine":
                pool = sorted((c for c in allrocks if math.hypot(c.x - gx, c.y - gy) < 140.0),
                              key=lambda c: math.hypot(c.x - gx, c.y - gy))
            else:
                lo, hi = dict(low=(0.0, 0.30), mid=(0.35, 0.70), high=(0.72, 1.0), top=(0.88, 1.0))[d["where"]]
                pool = [c for c in allrocks if lo <= rank[id(c)] <= hi]
                pool = [pool[i] for i in rng.permutation(len(pool))]
            chosen = []
            for c in pool:
                if id(c) in used or not all(math.hypot(c.x - o.x, c.y - o.y) > 8.0 for o in chosen):
                    continue
                chosen.append(c)
                used.add(id(c))
                if len(chosen) >= d["rocks"]:
                    break
            return chosen

        for kind, d in DEPOSITS.items():
            pre = "fe" if kind == "iron" else "d" + kind[:3]
            extra = dict(verb="%s in the rock: strike it with the pick" % d["name"],
                         vein=dict(kind=kind, strikes=d["strikes"], wait=d["wait"]))
            if d["model"]:
                extra["model"] = d["model"]
            # (bigger on the rock than in the pack: to be seen from a few steps off)
            extra["scale"] = 2.2 if kind in GEMS else (1.4 if d["model"] else 1.3)
            lo, hi = d["count"]
            for k, c in enumerate(pick_rocks(kind, d)):
                a = rng.uniform(0.0, math.tau)
                f = 0.64 if d["model"] is None else 0.50
                x, y = c.x + math.cos(a) * c.r * f, c.y + math.sin(a) * c.r * f
                at(d["item"], int(rng.integers(lo, hi + 1)), x, y, c.top - 0.03, fid="%s%d" % (pre, k))
                self._extra["%s%d" % (pre, k)] = dict(extra, hpr=(math.degrees(a) - 90.0, -25.0 * f / 0.64,
                                                                  float(rng.uniform(0, 60))))
            # in the old mine, low on the walls of the tunnel near its back
            mpre = "fm" if kind == "iron" else "m" + kind[:3]
            for k in range(d["mine"]):
                back, side = spots[spot % len(spots)]
                spot += 1
                x, y = bx - ux * back - uy * side, by - uy * back + ux * side
                at(d["item"], hi, x, y, ter.height(x, y) + 0.02, fid="%s%d" % (mpre, k))
                self._extra["%s%d" % (mpre, k)] = dict(extra, hpr=(float(rng.uniform(0, 360)), 0.0, 0.0))

    def strike_ore(self, eye, d, reach):
        """A blow of the pick: if it lands on a lump of iron ore that sits in the rock, it chips at it, and
        after a few blows the lump comes free and goes into the pack. True when it struck ore."""
        game = self.game
        best, bt = None, reach + 0.4
        for p in self.near(eye):
            if not p.vein:
                continue
            q = (p.pos[0] - eye[0], p.pos[1] - eye[1], p.pos[2] + 0.03 - eye[2])
            t = q[0] * d[0] + q[1] * d[1] + q[2] * d[2]
            if not 0.0 < t < bt:
                continue
            m = (q[0] - d[0] * t, q[1] - d[1] * t, q[2] - d[2] * t)
            if m[0] * m[0] + m[1] * m[1] + m[2] * m[2] < 0.30 ** 2:
                best, bt = p, t
        if best is None:
            return False
        p = best
        at = (p.pos[0], p.pos[1], p.pos[2] + 0.05)
        game.effects.burst("spark", at, (-d[0], -d[1], 0.6), 1.0)
        game.effects.burst("dust", at, (-d[0], -d[1], 0.4), 0.8)
        game.sound.play("hit_stone", 1.1, at, 0.8)
        p.tries += 1
        lo, hi = p.vein["strikes"]
        if p.tries < lo + hash_of(p.fixed_id) % (hi - lo + 1):
            if p.tries == 1:
                game.message("The rock cracks round it. Strike it again.")
            return True
        inv = game.player.inventory
        left = inv.add(p.item, p.count)
        if left:
            self.drop(p.item, left, game.player.eye_pos())
        game.message("+%d %s" % (p.count, item_name(p.item, p.count)) +
                     ("  (your pack is full: it falls to the ground)" if left else ""))
        game.sound.play("pickup", 0.8, pitch=0.8)
        self.remove(p)
        return True

    def _powder_spawns(self, out, at):
        """What black powder is made of (with ids of its own, after everything else): charcoal in the ashes
        of the old fire places, sulfur round the steaming vents on the hot rocks, saltpetre at the foot of
        the farm's dung heap. All of it comes again after a while (REGROW)."""
        world = self.game.world
        ter = world.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 977)
        old = [f for f in world.fires if not getattr(f, "kept", True)]           # the two old fire places
        for k, f in enumerate(old):
            a = rng.uniform(0.0, math.tau)
            x, y = f.pos[0] + math.cos(a) * 0.80, f.pos[1] + math.sin(a) * 0.80
            at("charcoal", 1 + k % 2, x, y, fid="cc%d" % k)
            self._extra["cc%d" % k] = dict(verb="Pick charcoal out of the ashes",
                                           hpr=(float(rng.uniform(0.0, 360.0)), 0.0, 0.0))
        from .vents import VENTS, VENTS_POS, _seat
        cx, cy = VENTS_POS
        k = 0
        for dx, dy, s, _turn in VENTS:
            for j in range(2 if s > 0.75 else 1):
                a = rng.uniform(0.0, math.tau)
                x, y = cx + dx + math.cos(a) * 0.55 * s, cy + dy + math.sin(a) * 0.55 * s
                z = _seat(ter, cx + dx, cy + dy, s) + 0.15 * s + 0.01
                at("sulfur", 1 + (j == 0 and s > 1.0), x, y, z, fid="sf%d" % k)
                self._extra["sf%d" % k] = dict(verb="Break off sulfur", hpr=(float(rng.uniform(0.0, 360.0)), 0.0, 0.0))
                k += 1
        farm = getattr(world, "farm", None)
        if farm is not None and hasattr(farm, "dung"):
            dx, dy, L = farm.dung
            for k, (ox, oy) in enumerate(((-1.0, 0.55), (0.4, 0.95), (-0.3, -0.95))):
                at("potassium", 1 + (k == 0), dx + ox, dy + oy, L + 0.01, fid="kp%d" % k)
                self._extra["kp%d" % k] = dict(verb="Scrape off saltpetre", hpr=(float(rng.uniform(0.0, 360.0)), 0.0, 0.0))

    def _beyond_spawns(self, out, at, trunks):
        """What lies about beyond the far meadow (after everything else, with ids of its own): plants in
        patches, worms on the river's banks, dry branches, mushrooms and herbs in the forest, acorns
        under the oaks, resin on the pines, feathers by the water."""
        world = self.game.world
        ter = world.terrain
        phys = world.physics
        rng = np.random.default_rng(cfg.WORLD_SEED + 179)
        bx0, bx1, by0, by1 = cfg.BEYOND_EAST
        n = 0
        for kind, pts in beyond_patches(ter):
            for x, y in pts:
                at(kind, 1, x, y, fid="bp%d" % n)
                if kind == "carrot":
                    self._extra["bp%d" % n] = dict(model="carrot_plant", verb="Dig up a wild carrot")
                n += 1
        for k, (x, y) in enumerate(beyond_worms(ter)):
            at("worm", 2 + k % 2, x, y, fid="bk%d" % k)

        def free(x, y, r=0.4):
            return not any(math.hypot(c.x - x, c.y - y) < c.r + r for c in phys.nearby(x, y, r + 1.0))

        def forest_floor(x, y):
            gx, gy = ter.gradient(x, y)
            return (gx * gx + gy * gy < 0.3 and not ter.in_river(x, y) and ter.mask_at(ter.path_dist, x, y) > 2.2
                    and ter.beyond_open(x, y) < 0.2 and float(ter.forest_density(np.array([x]), np.array([y]))[0]) > 0.4)

        spots = []
        tries = 0
        while len(spots) < 34 and tries < 6000:
            tries += 1
            x, y = float(rng.uniform(bx0 + 24.0, bx1 - 10.0)), float(rng.uniform(by0 + 12.0, by1 - 6.0))
            if not forest_floor(x, y) or not free(x, y) or any(math.hypot(x - sx, y - sy) < 7.0 for sx, sy in spots):
                continue
            spots.append((x, y))
        for k, (x, y) in enumerate(spots):
            if k < 22:
                at("wood", 1 + (k % 3 == 0), x, y, fid="bw%d" % k)
            else:
                at("mushroom" if k % 3 else "herb", 1 + (k % 4 == 0), x, y, fid="bm%d" % k)
        trees = [(x, y, kind) for x, y, kind in world.vegetation.tree_positions
                 if bx0 + 20.0 < x < bx1 - 6.0 and by0 + 8.0 < y < by1 - 4.0]
        oaks = [(x, y) for x, y, kind in trees if kind == "oak"]
        got = []
        for i in rng.permutation(len(oaks)):
            if len(got) >= 7:
                break
            ox, oy = oaks[int(i)]
            a = rng.uniform(0.0, math.tau)
            x, y = ox + math.cos(a) * 1.8, oy + math.sin(a) * 1.8
            if any(math.hypot(x - qx, y - qy) < 14.0 for qx, qy in got) or not free(x, y, 0.3) or ter.in_river(x, y):
                continue
            got.append((x, y))
            at("acorn", 3 + len(got) % 3, x, y, fid="ba%d" % (len(got) - 1))
            self._extra["ba%d" % (len(got) - 1)] = dict(verb="Gather acorns")
        pines = [(x, y) for x, y, kind in trees if kind == "pine"]
        got = []
        for i in rng.permutation(len(pines)):
            if len(got) >= 10:
                break
            px, py = pines[int(i)]
            c = trunks.get((round(px, 2), round(py, 2)))
            if c is None or any(math.hypot(px - qx, py - qy) < 9.0 for qx, qy in got):
                continue
            got.append((px, py))
            a = rng.uniform(0.0, math.tau)
            rr = c.r * 0.80 + 0.012
            z = ter.height(px, py) + rng.uniform(1.05, 1.45)
            fid = "br%d" % (len(got) - 1)
            out.append((fid, "resin", 1 + (len(got) % 4 == 0), (px + math.cos(a) * rr, py + math.sin(a) * rr, z)))
            self._extra[fid] = dict(model="resin_bark", verb="Scrape off the resin", hpr=(math.degrees(a) - 90.0, 0.0, 0.0))
        for k, (x, y) in enumerate(beyond_worms(ter)[::2]):     # (ducks and geese pass along the river)
            at("feather", 1 + k % 2, x + 1.5, y + 2.0, fid="bq%d" % k)
        self._forest_wood(out, at)

    def _forest_wood(self, out, at):
        """More dry branches (the user's wish): only in the forest, wherever the ranger can go (a place
        counts as forest where three trees or more stand within 6 m, inside a wood, not at its edge). After everything else, with ids of
        their own."""
        world = self.game.world
        ter = world.terrain
        phys = world.physics
        rng = np.random.default_rng(cfg.WORLD_SEED + 223)
        have = [(e[3][0], e[3][1]) for e in out if e[1] == "wood"]
        spots = []
        tries = 0
        while len(spots) < FOREST_WOOD and tries < 20000:
            tries += 1
            x, y = float(rng.uniform(-117.0, 660.0)), float(rng.uniform(-117.0, 117.0))
            if math.hypot(x, y) > 117.0 and phys.roam(x, y) != (x, y):
                continue
            if math.hypot(x, y) < 117.0 and ter.altered_at(x, y, 1.0):
                continue
            gx, gy = ter.gradient(x, y)
            if gx * gx + gy * gy > 0.12 or ter.in_river(x, y) or ter.height(x, y) < 0.8 or ter.mask_at(ter.path_dist, x, y) < 2.2:
                continue
            if any(math.hypot(x - sx, y - sy) < 6.0 for sx, sy in spots + have):
                continue
            near = phys.nearby(x, y, 6.0)
            if any(math.hypot(c.x - x, c.y - y) < c.r + 0.4 for c in near):
                continue
            if sum(1 for c in near if c.kind == "tree" and math.hypot(c.x - x, c.y - y) < 6.0) < 3:
                continue
            if float(ter.forest_density(np.array([x]), np.array([y]))[0]) < 0.35:
                continue                                # (not at the edge of a wood: inside it)
            spots.append((x, y))
        for k, (x, y) in enumerate(spots):
            at("wood", 1 + (k % 3 == 0), x, y, fid="fw%d" % k)

    def spawn_world(self, taken=()):
        """Put out everything that lies around in the world, but for what was taken (a list of ids,
        or ids with the time they were taken at)."""
        self.taken = dict(taken) if isinstance(taken, dict) else {fid: -1e9 for fid in taken}
        spawns = self.world_spawns()
        if not taken:
            # a new game: not every pine bears resin at once; the others get theirs in the minutes to come
            for fid, item, _count, _pos in spawns:
                if item == "resin" and (hash_of(fid) % 100) >= RESIN["start"] * 100.0:
                    self.taken[fid] = self.game.clock - RESIN["wait"][1] * ((hash_of(fid + "t") % 1000) / 1000.0)
        for fid, item, count, pos in spawns:
            if fid in self.taken or item is None:
                continue
            self.add(item, count, pos, fixed_id=fid)

    def regrow(self, eye):
        """Plants, branches and worms that were gathered come back after a while, out of sight."""
        clock = self.game.clock
        wait = REGROW["seconds"]
        far2 = REGROW["far"] ** 2
        for fid, when in list(self.taken.items()):
            e = self._by_id.get(fid)
            if e is None:
                continue
            if e[1] == "resin":
                # resin comes when it comes: each lump after a time of its own
                lo, hi = RESIN["wait"]
                due = lo + (hi - lo) * ((hash_of("%s/%d" % (fid, int(when))) % 1000) / 1000.0)
                if clock - when < due or (e[3][0] - eye[0]) ** 2 + (e[3][1] - eye[1]) ** 2 < RESIN["far"] ** 2:
                    continue
            elif self._extra.get(fid, {}).get("vein"):
                if clock - when < self._extra[fid]["vein"]["wait"] or \
                        (e[3][0] - eye[0]) ** 2 + (e[3][1] - eye[1]) ** 2 < far2:
                    continue
            elif not (e[1] in REGROW["items"] or (REGROW["apples"] and fid.startswith("t"))) or clock - when < wait:
                continue
            elif (e[3][0] - eye[0]) ** 2 + (e[3][1] - eye[1]) ** 2 < far2:
                continue
            if self.game.fire_place_near(e[3][0], e[3][1]):
                continue                        # (nothing grows in a fire place)
            del self.taken[fid]
            self.add(e[1], e[2], e[3], fixed_id=fid)

    # ------------------------------------------------------------------ per frame
    def update(self, dt, eye):
        """A faint glint marks items close to the player."""
        self.regrow_t -= dt
        if self.regrow_t <= 0.0:
            self.regrow_t = 3.0
            self.regrow(eye)
        fx = self.game.effects
        ex, ey, ez = eye
        # blue moonshine glows in the moonlight
        moon = getattr(getattr(self.game.gfx, "sky", None), "moonlight", 0.0)
        if moon > 0.02:
            far2 = MOONSHINE["glow_far"] ** 2
            t = self.game.clock
            life = max(dt, 0.001) * 0.9
            for p in self.items:
                if p.item != "moonshine" or (p.pos[0] - ex) ** 2 + (p.pos[1] - ey) ** 2 > far2:
                    continue
                k = (hash_of(str(p.fixed_id)) % 100) / 100.0
                pulse = 0.82 + 0.18 * math.sin(t * 1.3 + k * 6.0)
                head = (p.pos[0], p.pos[1], p.pos[2] - 0.22 + 0.13)   # (p.pos stands 0.22 above a plant)
                fx.glow.spawn(head, (0, 0, 0), 0.30, (0.35, 0.58, 1.0, 0.55 * moon * pulse), life)
                fx.glow.spawn(head, (0, 0, 0), 0.06, (0.75, 0.88, 1.0, 0.9 * moon * pulse), life)
                rng = self.game.rng
                if rng.random() < dt * 1.5:             # now and then a mote of light rises from it
                    mote = (head[0] + rng.uniform(-0.06, 0.06), head[1] + rng.uniform(-0.06, 0.06), head[2])
                    fx.glow.spawn(mote, (0, 0, 0.12), 0.018, (0.6, 0.8, 1.0, 0.8 * moon), 1.6)
        # the fen fire glows in its bottle, wherever it lies (brightest in the dark)
        dark = 1.0 - 0.6 * self.game.world.sky.daylight
        life = max(dt, 0.001) * 0.9
        for p in self.near(eye):
            if p.item == "fen_fire":
                k = 0.85 + 0.15 * math.sin(self.game.clock * 2.1 + (hash_of(str(id(p))) % 100) * 0.06)
                mid = (p.pos[0], p.pos[1], p.pos[2] - 0.03)
                fx.glow.spawn(mid, (0, 0, 0), 0.32, (0.30, 0.95, 0.75, 0.40 * dark * k), life)
                fx.glow.spawn(mid, (0, 0, 0), 0.07, (0.75, 1.0, 0.92, 0.85 * dark * k), life)
        # bees about their nests (while there is honey in them and somebody is near enough to see them)
        near = self.near(eye)
        for p in near:
            if p.item == "honey" and p.fixed_id is not None and (p.pos[0] - ex) ** 2 + (p.pos[1] - ey) ** 2 < 16.0 * 16.0:
                t = self.game.clock
                for k in range(5):
                    a = t * (1.7 + 0.31 * k) + k * 1.3
                    b = t * (2.3 - 0.27 * k) + k * 2.1
                    fx.glow.spawn((p.pos[0] + math.cos(a) * 0.28, p.pos[1] + math.sin(b) * 0.28,
                                   p.pos[2] + 0.05 + math.sin(a + b) * 0.18), (0, 0, 0), 0.012,
                                  (1.0, 0.86, 0.30, 0.9), max(dt, 0.001) * 0.9)
        life = max(dt, 0.001) * 0.9
        pulse = 0.75 + 0.25 * math.sin(self.game.clock * 3.0)
        for p in near:
            if p.stuck:
                continue
            dx = p.pos[0] - ex
            dy = p.pos[1] - ey
            d2 = dx * dx + dy * dy
            if d2 < 14.0 * 14.0:
                k = 1.0 - math.sqrt(d2) / 14.0
                fx.glow.spawn((p.pos[0], p.pos[1], p.pos[2] + 0.05), (0, 0, 0), 0.10 + 0.05 * k,
                              (1.0, 0.86, 0.5, 0.26 * pulse * min(1.0, k * 2.0)), life)

    # ------------------------------------------------------------------ saving
    def to_save(self):
        loose = []
        for p in self.items:
            if p.fixed_id is None:
                h = p.node.getHpr()
                q = p.node.getPos()
                loose.append({"item": p.item, "count": p.count, "pos": [q[0], q[1], q[2]],
                              "hpr": [h[0], h[1], h[2]], "stuck": p.stuck, "model": p.model, "verb": p.verb})
        return {"taken": {fid: round(t, 1) for fid, t in self.taken.items()}, "loose": loose}

    def from_save(self, data):
        self.clear()
        self.spawn_world(data.get("taken", ()))
        for d in data.get("loose", ()):
            pos = d["pos"]
            if d.get("stuck"):
                item = d.get("item") if d.get("item") in ("blunt_arrow", "bodkin", "bolt", "javelin", "javelin_worn", "javelin_dull") \
                    else "arrow"
                node = make_item(self.gfx, item, self.root)
                node.setPos(*pos)
                node.setHpr(*d.get("hpr", (0, 0, 0)))
                p = Pickup(item, 1, tuple(pos), node, None, stuck=True)
                self.items.append(p)
                self._near = None
            else:
                model = d.get("model") or ("arrows" if d["item"] == "arrow" and d["count"] > 1 else (
                    "pouch" if d["item"] == "coin" and d["count"] > 4 else d["item"]))
                node = make_item(self.gfx, model, self.root)
                node.setPos(*pos)
                node.setHpr(*d.get("hpr", (0, 0, 0)))
                self.items.append(Pickup(d["item"], d["count"], (pos[0], pos[1], pos[2] + 0.08), node, None,
                                         model=d.get("model"), verb=d.get("verb")))
                self._near = None
