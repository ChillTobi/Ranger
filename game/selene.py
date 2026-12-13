"""Selene, the witch in the western wood (the user's wish): a woman in her thirties with long black
curly hair, a dark violet dress, a black cloak, belt and boots, a red stone in gold at her throat
(models/selene.glb, made in Blender by
tools/models/people.py). She lives in a glade west of the lake (cfg.WITCH_POS): a hut of logs under a reed roof at its north
side (models/witch_hut.glb, tools/models/witch_hut.py), her cauldron over the fire in its fireplace, a herb
garden before its door; candles on a stump and a flat stone out in the glade.

Her day (the user's wish): by day she is out in the glade a while, then goes into her hut to stir the pot
with a ladle, or out to gather herbs in her garden and round the glade's edge (down on her knees; she
carries a handful back and it goes into the pot); at night she sleeps in her bed, on her side.

She knows spells: for silver she heals the ranger (all his health, the poison out of his blood, his
wounds closed), or lays a hex on his weapons (harder blows for a while). And she brews potions, which she
sells; what is sold she brews again, one a few hours (SELENE in stats.py).

She asks the ranger for herbs from the swamp: bog myrtle, sundew and a bottle of fen fire (SELENE_HERBS).
When he has brought them she pays, gives him the first of the two potions she brews from them (a bog
myrtle salve that keeps the mosquitoes off, a fen fire draught whose pale light hangs about him), sells
those too from then on, and brews them for him from what he brings."""
import math

from panda3d.core import BitMask32

from . import config as cfg
from . import voices
from .items import item_name, make_item
from .mathutil import damp, heading_to, heading_vec, turn_towards
from .meshgen import Mesh, ellipsoid, tube
from .farm import Building
from .npc import Friend
from .personfile import read_static
from .stats import ITEMS, SELENE, SELENE_HERBS, TRADERS
from .vegetation import Collider

VIOLET = (0.62, 0.30, 0.95)
BARK = (0.30, 0.22, 0.15, 1.0)
WOOD = (0.52, 0.40, 0.27, 1.0)
STONE = (0.46, 0.45, 0.43, 1.0)


# ====================================================================== the glade
class Hut(Building):
    """Her hut for the collision code: the log walls (a gap for the door), the floor, the hearth and the
    chimney, the furniture inside, under the roof. Sizes as in tools/models/witch_hut.py."""

    def __init__(self, x, y, z):
        hx, hy, e, ridge = 2.8, 2.0, 2.25, 4.0
        # (the reed hangs out over the walls, but only so low as a head at the eaves: it stops no one there)
        super().__init__("witch_hut", x - hx, x + hx, y - hy, y + hy, dict(eave=z + e, ridge=z + ridge, over=0.05, thick=0.32))
        w = 0.22
        ix, iy = hx - w, hy - w

        def put(x0, x1, y0, y1, z0, z1):
            self.add(x + x0, x + x1, y + y0, y + y1, z + z0, z + z1)
        put(-hx, -0.75, -hy, -iy, -0.2, e)                  # the front wall, the door between -0.75 and 0.15
        put(0.15, hx, -hy, -iy, -0.2, e)
        put(-0.75, 0.15, -hy, -iy, 2.02, e)
        put(-hx, hx, iy, hy, -0.2, e)
        for s in (-1.0, 1.0):
            put(min(s * ix, s * hx), max(s * ix, s * hx), -hy, hy, -0.2, ridge)     # the ends with their gables
        put(-ix, ix, -iy, iy, -0.3, 0.12)                    # the floor
        put(-ix, -ix + 1.10, -0.95, 0.95, 0.0, 0.32)         # the hearth, its stone back, the hood
        put(-ix, -ix + 0.26, -0.80, 0.80, 0.32, 1.80)
        put(-ix, -ix + 1.02, -0.92, 0.92, 1.78, 3.30)
        put(-hx - 0.74, -hx, -0.55, 0.55, -0.2, ridge + 0.88)                       # the chimney
        put(0.50, 2.52, iy - 0.96, iy - 0.02, 0.0, 0.62)     # the bed
        put(1.00, 2.25, -iy + 0.08, -iy + 0.78, 0.0, 0.79)   # the table
        put(-1.32, -0.12, iy - 0.34, iy, 0.0, 1.95)          # the bookshelf
        put(ix - 0.28, ix, -0.65, 0.65, 1.0, 1.72)           # the shelves with the skull
        self.fire = (x - ix + 0.58, y, z + 0.32)             # where the fire burns, the pot over it
        self.door = (x - 0.30, y - hy - 0.8, z)
        # the places of Selene's day: through the door and the garden's gate; at the pot (facing the fire);
        # in the bed (her head to the pillow at its east end); on the garden path by the beds
        self.door_in = (x - 0.30, y - 1.30)
        self.door_out = (x - 0.30, y - 2.60)
        self.gate = (x - 0.30, y - 5.45)
        self.stir = (x - 1.12, y + 0.02, z + 0.12, 90.0)
        self.bedside = (x + 0.95, y + 0.52)
        self.bed = (x + 0.90, y + 1.30, z + 0.66, 90.0)
        self.garden_spots = [(x - 0.30, y - 3.15, 90.0), (x - 0.30, y - 3.85, -90.0), (x - 0.30, y - 4.35, 90.0),
                             (x - 0.30, y - 3.40, -90.0)]
        self.floor = z + 0.12

    def zone(self, px, py):
        """'in' the hut, in the 'garden' (inside its fence), or 'out' in the glade."""
        if self.inside(px, py):
            return "in"
        if self.x0 + 0.05 < px < self.x1 - 0.05 and self.y0 - 2.9 < py < self.y0:
            return "garden"
        return "out"

    def route(self, frm, to, tx, ty):
        """The way from one zone to (tx, ty) in another: through the door and the garden's gate."""
        if frm == to:
            return [(tx, ty)]
        out = []
        if frm == "in":
            out += [self.door_in, self.door_out]
            if to == "out":
                out.append(self.gate)
        elif frm == "garden":
            out += [self.door_out, self.door_in] if to == "in" else [self.gate]
        else:
            out.append(self.gate)
            if to == "in":
                out += [self.door_out, self.door_in]
        return out + [(tx, ty)]


class Glade:
    """What stands in her glade besides the hut: a stump with candles and her potions on it, a flat stone
    with candles, a log to sit on, bundles of herbs hanging from a pole; the herb garden's fence."""

    def __init__(self, gfx, ter, parent):
        x0, y0 = cfg.WITCH_POS
        self.root = parent.attachNewNode("glade")
        self.root.setShader(gfx.shaders.get("object"))
        self.root.setTexture(gfx.tex.white)
        self.colliders = []
        m = Mesh()

        def ground(dx, dy):
            return ter.height(x0 + dx, y0 + dy)

        # her hut, its garden before it (the land is level under them: terrain.witch_level)
        hx, hy = x0 + cfg.WITCH_HUT[0], y0 + cfg.WITCH_HUT[1]
        L = ter.witch_level
        hut = read_static("models/witch_hut.glb")
        if hut is not None:
            hn = self.root.attachNewNode(hut.to_node("witch_hut"))
            hn.setPos(hx, hy, L)
        self.hut = Hut(hx, hy, L)
        self.hearth = self.hut.fire
        # the garden's wattle fence (a gap in its front for the path), and the beds one can step up on
        px = hx - 0.30
        for (ax, ay), (bx, by) in (((-2.75, -4.85), (-0.78, -4.85)), ((0.18, -4.85), (2.75, -4.85)), ((-2.75, -4.85), (-2.75, -2.25)),
                                   ((2.75, -4.85), (2.75, -2.25))):
            n = int(math.hypot(bx - ax, by - ay) / 0.3) + 1
            for i in range(n + 1):
                t = i / n
                self.colliders.append(Collider(hx + ax + (bx - ax) * t, hy + ay + (by - ay) * t, 0.12, L - 0.2, L + 0.62, "rail"))
        for bx0, bx1 in ((-2.55, -0.75), (0.15, 2.55)):
            for gx in (bx0 + 0.45, (bx0 + bx1) * 0.5, bx1 - 0.45):
                for gy in (-4.0, -3.1):
                    self.colliders.append(Collider(hx + gx, hy + gy, 0.5, L - 0.2, L + 0.22, "prop"))
        self.garden = (hx - 2.75, hx + 2.75, hy - 4.85, hy - 2.25)
        # the stump: candles and three bottles on it
        sx, sy = 3.6, -0.6
        sz = ground(sx, sy)
        top = sz + 0.52
        m.add_mesh(tube([(sx, sy, sz - 0.15), (sx, sy, top)], [0.30, 0.26], segs=12, cap_end=True, color=BARK))
        m.add_mesh(tube([(sx, sy, top - 0.005), (sx, sy, top + 0.002)], [0.245, 0.245], segs=12, cap_end=True, color=WOOD))
        self.colliders.append(Collider(x0 + sx, y0 + sy, 0.32, sz - 0.2, top, "prop"))
        # the flat stone
        fx, fy = -3.4, -0.9
        fz = ground(fx, fy)
        m.add_mesh(ellipsoid(0.42, 0.34, 0.16, 10, 6, STONE, (fx, fy, fz + 0.04)))
        self.colliders.append(Collider(x0 + fx, y0 + fy, 0.40, fz - 0.1, fz + 0.18, "prop"))
        # the log to sit on
        lx, ly = 0.2, -2.5
        lz = ground(lx, ly)
        m.add_mesh(tube([(lx - 0.9, ly, lz + 0.17), (lx + 0.9, ly + 0.15, lz + 0.17)], [0.17, 0.16], segs=10, cap_end=True,
                        color=BARK))
        # a pole on two forked sticks, with bundles of herbs hanging from it
        px, py = -1.4, -1.7
        pz = ground(px, py)
        for d in (-0.75, 0.75):
            m.add_mesh(tube([(px + d, py, pz - 0.1), (px + d, py, pz + 1.55)], [0.025, 0.02], segs=5, cap_end=True, color=WOOD))
        m.add_mesh(tube([(px - 0.85, py, pz + 1.52), (px + 0.85, py, pz + 1.52)], [0.022, 0.022], segs=5, cap_end=True,
                        color=WOOD))
        for i in range(5):
            hx = px - 0.55 + i * 0.275
            green = (0.30 + 0.05 * (i % 2), 0.38 - 0.04 * (i % 3), 0.20, 1.0)
            m.add_mesh(tube([(hx, py, pz + 1.50), (hx, py, pz + 1.40), (hx, py, pz + 1.18)], [0.012, 0.045, 0.06],
                            segs=6, cap_end=True, color=green))
        node = self.root.attachNewNode(m.to_node("glade"))
        node.setPos(x0, y0, 0.0)
        # the candles (Blender, tools/models/candles.py)
        for name, (dx, dy, dz) in (("candle_tall_lit", (sx - 0.10, sy + 0.08, top)), ("candle_medium_lit", (sx + 0.09, sy + 0.10, top)),
                                   ("candle_small_lit", (sx + 0.02, sy - 0.12, top)),
                                   ("candle_medium_lit", (fx - 0.12, fy + 0.05, fz + 0.19)),
                                   ("candle_small_lit", (fx + 0.15, fy - 0.06, fz + 0.18))):
            c = read_static("models/%s.glb" % name)
            if c is not None:
                cn = self.root.attachNewNode(c.to_node(name))
                cn.setPos(x0 + dx, y0 + dy, dz)
        # her potions on the stump
        for item, (dx, dy), h in (("potion", (sx - 0.13, sy - 0.10), 20.0), ("antidote", (sx + 0.14, sy - 0.04), 70.0),
                                  ("moon_draught", (sx - 0.02, sy + 0.16), 130.0)):
            b = make_item(gfx, item, self.root)
            b.setPos(x0 + dx, y0 + dy, top)
            b.setH(h)
        self.root.hide(BitMask32(cfg.MASK_REFLECT))
        self.seat = (x0 + lx, y0 + ly - 0.5)


def spell_motes(game, pos, colour=VIOLET, n=36, spread=0.45, rise=1.2):
    """A swirl of glowing motes about pos: the look of a spell."""
    fx = game.effects
    rng = fx.rng
    x, y, z = pos
    for i in range(n):
        a = rng.uniform(0.0, math.tau)
        r = spread * rng.uniform(0.3, 1.0)
        p = (x + math.cos(a) * r, y + math.sin(a) * r, z + rng.uniform(-0.2, 1.4))
        v = (-math.sin(a) * 0.9, math.cos(a) * 0.9, rng.uniform(0.3, rise))
        k = rng.uniform(0.7, 1.0)
        fx.glow.spawn(p, v, rng.uniform(0.04, 0.08), (colour[0] * k, colour[1] * k, colour[2], 0.55), rng.uniform(0.7, 1.4),
                      0.0, 1.2, -0.02)


# ====================================================================== Selene
# her day: asleep from `sleep` to `wake`; by day out in the glade, at the pot in her hut, or gathering herbs
# (in her garden and round the glade), each for so many seconds (and so many places to gather at)
DAY = dict(wake=6.5, sleep=22.0, glade=(50.0, 110.0), stir=(35.0, 70.0), gather=(7.0, 13.0), places=(2, 4),
           choose=(("glade", 0.40), ("stir", 0.35), ("gather", 0.25)))
SIDE = dict(roll=-88.0, lift=0.20, off=0.0)       # asleep on her side: turned about her length, lifted, moved


class Selene(Friend):
    walk_speed = 1.05

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="witch", name="Selene", roam=3.2)
        self.cast_t = 0.0                   # seconds of the spell she is casting (her hands up, the motes)
        self.cast_on = None
        self.brew_at = None                 # the game hour at which she has brewed the next potion
        self.stir_t = self.rng.uniform(4.0, 9.0)
        self.doing = None                   # glade, stir, gather, bed
        self.path = []
        self.left = 0.0                     # seconds left of what she is doing
        self.spots = []                     # the places still to gather at: (x, y, yaw)
        self.asleep = False
        self.work_t = 0.0
        self.in_hand = {"r": None, "l": None}
        self._snap = True
        x0, y0 = cfg.WITCH_POS
        self.wild = []                      # herbs round the glade's edge
        for dx, dy in ((5.6, -2.4), (-5.4, -2.8), (4.0, -5.6), (-3.2, -5.9), (6.2, 1.2), (-6.1, 0.8), (1.2, -6.6)):
            if game.world.terrain.height(x0 + dx, y0 + dy) > 0.5:
                self.wild.append((x0 + dx, y0 + dy, heading_to(-dx, -dy) + 180.0))

    # ------------------------------------------------------------------ what she holds
    def _hold(self, side, what):
        if self.in_hand[side] == what:
            return
        self.in_hand[side] = what
        self.body.hold(side, make_item(self.game.gfx, what) if what else None)

    def prompt(self, game):
        return None if self.asleep else super().prompt(game)

    def place(self, dt=None):
        super().place(dt)
        if self.node is None:
            return
        if getattr(self, "asleep", False):
            fx, fy = heading_vec(self.yaw)
            self.node.setPos(self.x + fy * SIDE["off"], self.y - fx * SIDE["off"], self.draw_z + SIDE["lift"])
            self.node.setR(SIDE["roll"])
        else:
            self.node.setR(0.0)

    def from_save(self, d):
        super().from_save(d)
        self._snap = True

    # ------------------------------------------------------------------ her day
    def due(self):
        h = self.game.world.sky.hour
        return "bed" if (h >= DAY["sleep"] or h < DAY["wake"]) else None

    def snap(self):
        """Where she should be now (a new game, a loaded one): in her bed at night, else in the glade."""
        self._snap = False
        self.path = []
        self.spots = []
        self._wake()
        if self.due() == "bed":
            self._lie_down()
        else:
            self.doing = "glade"
            self.left = self.rng.uniform(*DAY["glade"])

    def _wake(self):
        b = self.body
        self.asleep = False
        b.lie = b.curl = b.crouch = 0.0
        b.action = None
        self.state = "idle"

    def _lie_down(self):
        hut = self.game.world.glade.hut
        self.x, self.y, self.z, self.yaw = hut.bed
        self.draw_z = self.z
        self.doing = "bed"
        self.asleep = True
        b = self.body
        b.lie = b.curl = 1.0
        b.crouch = 0.0
        b.action = None
        self._hold("r", None)
        self._hold("l", None)
        self.place()

    def _next(self):
        """What she does next by day, and the way there."""
        hut = self.game.world.glade.hut
        r = self.rng.random()
        what = "glade"
        for name, w in DAY["choose"]:
            if r < w:
                what = name
                break
            r -= w
        self.doing = what
        if what == "stir":
            tx, ty, _z, _yaw = hut.stir
        elif what == "gather":
            pool = list(hut.garden_spots) + list(self.wild)
            self.rng.shuffle(pool)
            self.spots = pool[:self.rng.randint(*DAY["places"])]
            tx, ty, _yaw = self.spots[0]
        else:
            tx, ty = self.home
        self.path = hut.route(hut.zone(self.x, self.y), hut.zone(tx, ty), tx, ty)
        self.left = self.rng.uniform(*DAY[what])

    def _go(self, dt, tx, ty):
        """A step towards (tx, ty); the distance that was left. (Stuck a good while: she is put there.)"""
        far = math.hypot(tx - self.x, ty - self.y)
        if far < 0.2:
            self.settle(dt)
            return far
        self.yaw = turn_towards(self.yaw, heading_to(tx - self.x, ty - self.y), 220.0 * dt)
        x0, y0 = self.x, self.y
        self.walk(dt, self.yaw, self.walk_speed if far > 0.5 else min(self.walk_speed, 0.6))
        moved = math.hypot(self.x - x0, self.y - y0)
        st = getattr(self, "stuck_t", 0.0)
        st = st + dt if moved < 0.3 * self.walk_speed * dt else max(0.0, st - dt * 0.5)
        if st > 4.0:
            self.x, self.y = tx, ty
            self.z = self.game.world.physics.ground(tx, ty, self.z + 0.5)
            st = 0.0
        self.stuck_t = st
        return far

    def _day(self, dt):
        b = self.body
        hut = self.game.world.glade.hut
        if self.asleep:
            if self.due() != "bed":                         # morning: up, out of bed, to the bedside
                self._wake()
                self.x, self.y = hut.bedside
                self.z = hut.floor
                self.place()
                self._next()
            return
        if self.due() == "bed" and self.doing != "bed":
            self.doing = "bed"
            self.spots = []
            tx, ty = hut.bedside
            self.path = hut.route(hut.zone(self.x, self.y), "in", tx, ty)
            b.action = None
            b.crouch = 0.0
        if self.path:
            b.action = None
            b.crouch = damp(b.crouch, 0.0, 6.0, dt)
            self._hold("r", None)
            tx, ty = self.path[0]
            if self._go(dt, tx, ty) < 0.35:
                self.path.pop(0)
            return
        if self.doing == "bed":
            self._lie_down()
            return
        if self.doing is None:
            self._next()
            return
        self.left -= dt
        self.work_t += dt
        if self.doing == "stir":
            x, y, _z, yaw = hut.stir
            self.x, self.y = x, y
            self.settle(dt)
            self.yaw = turn_towards(self.yaw, yaw, 200.0 * dt)
            self._hold("r", "ladle")
            self._hold("l", None)                           # (the herbs she brought go into the pot)
            b.action = "cook"
            b.action_t = (self.work_t * 0.42) % 1.0
        elif self.doing == "gather":
            x, y, yaw = self.spots[0]
            self.settle(dt)
            self.yaw = turn_towards(self.yaw, yaw, 200.0 * dt)
            b.crouch = damp(b.crouch, 1.0, 4.0, dt)
            b.action = "gather"
            b.action_t = (self.work_t / 2.6) % 1.0
            if self.left <= 0.0:
                self._hold("l", "herb")                     # a handful of herbs
                self.spots.pop(0)
                b.action = None
                if self.spots:
                    tx, ty, _yaw = self.spots[0]
                    self.path = hut.route(hut.zone(self.x, self.y), hut.zone(tx, ty), tx, ty)
                    self.left = self.rng.uniform(*DAY["gather"])
                    return
        else:                                               # out in the glade: about her fire's old place
            b.action = None
            b.crouch = damp(b.crouch, 0.0, 6.0, dt)
            self._hold("r", None)
            Friend.think(self, dt)
        if self.left <= 0.0:
            b.action = None
            b.crouch = 0.0
            self._next()

    # ------------------------------------------------------------------ her day
    def think(self, dt):
        game = self.game
        self._brew()
        fire = game.world.witch_fire                    # (her cauldron hangs over it: a new game takes pots down)
        if fire.pot is None and fire.lit:
            fire.hang_pot("camp")
        if self.cast_t > 0.0:
            self.cast_t -= dt
            b = self.body
            px, py, _pz = game.player.feet()
            self.face(px, py, dt, 260.0)
            self.settle(dt)
            b.action = "talk"
            b.action_t = (1.0 - self.cast_t / SELENE["cast"]) % 1.0
            if self.cast_t > SELENE["cast"] * 0.35:
                hx, hy, hz = self.x, self.y, self.z + 1.2
                fxs = game.effects
                for _ in range(2):
                    fxs.glow.spawn((hx + fxs.rng.uniform(-0.25, 0.25), hy + fxs.rng.uniform(-0.25, 0.25), hz + fxs.rng.uniform(0.0, 0.5)),
                                   (0.0, 0.0, 0.6), 0.05, (VIOLET[0], VIOLET[1], VIOLET[2], 0.5), 0.6, 0.0, 1.0)
            return
        if self._snap:
            self.snap()
        if self.talking:
            self.body.crouch = damp(self.body.crouch, 0.0, 6.0, dt)
            Friend.think(self, dt)
        else:
            self._day(dt)
        # (a wisp of violet over the cauldron now and then, more while she stirs it)
        self.stir_t -= dt * (3.0 if self.doing == "stir" and not self.path else 1.0)
        if self.stir_t <= 0.0:
            self.stir_t = self.rng.uniform(1.5, 4.0)
            f = game.world.witch_fire
            if f.lit:
                x, y, z = f.pos
                spell_motes(game, (x, y, z + 0.55), n=4, spread=0.12, rise=0.7)

    def _brew(self):
        """What has been sold she brews again: one potion every so many hours."""
        game = self.game
        now = game.world.sky.total_hours()
        stock = game.stock.setdefault("selene", [])
        rows = TRADERS["selene"]["stock"] + (TRADERS["selene"]["later"] if game.flags.get("selene_herbs") else ())
        want = {i: c for i, c, _p in rows}
        have = {}
        for i, c in stock:
            have[i] = have.get(i, 0) + c
        short = [i for i, c in want.items() if have.get(i, 0) < c]
        if not short:
            self.brew_at = None
            return
        if self.brew_at is None:
            self.brew_at = now + SELENE["brew_hours"]
            return
        if now >= self.brew_at:
            item = short[0]
            for row in stock:
                if row[0] == item:
                    row[1] += 1
                    break
            else:
                stock.append([item, 1])
            self.brew_at = now + SELENE["brew_hours"] if len(short) > 1 or have.get(item, 0) + 1 < want[item] else None

    # ------------------------------------------------------------------ spells
    def _cast(self, what):
        game = self.game
        p = game.player
        self.cast_t = SELENE["cast"]
        px, py, pz = p.feet()
        spell_motes(game, (px, py, pz), (0.55, 0.95, 0.60) if what == "heal" else (0.95, 0.30, 0.55))
        game.sound.play("spell", 1.0, (self.x, self.y, self.z + 1.4), pitch=1.0 if what == "heal" else 0.8)

    def _pay(self, price):
        inv = self.game.player.inventory
        if inv.count("coin") < price:
            return False
        inv.remove("coin", price)
        self.game.player.pack_changed()
        return True

    # ------------------------------------------------------------------ talk
    def dialogue(self, game):
        f = game.flags
        if not f.get("selene_met"):
            f["selene_met"] = True
            return ("A woman stands at the cauldron, stirring, and does not look up at once. Black curls fall over "
                    "her black cloak; a red stone set in gold glints at her throat, and her dress is the violet of "
                    "dusk. " + _q("met"), self._options(game))
        return self.menu(game, self._greeting())

    def _greeting(self):
        self.greeted = voices.pick("selene", "back", getattr(self, "greeted", None))
        return _q(self.greeted) + (" She wipes her hands on a cloth." if self.greeted == "back_2" else "")

    def menu(self, game, text):
        return text, self._options(game)

    def _options(self, game):
        p = game.player
        heal, hex_ = SELENE["heal_price"], SELENE["hex_price"]
        opts = []

        def mend():
            if p.health >= cfg.MAX_HEALTH - 0.5 and not p.poison and not p.bleeding:
                return self.menu(game, "She looks you over, from the boots up. " + _q("whole"))
            if not self._pay(heal):
                return self.menu(game, _q("heal_cost"))
            p.health = cfg.MAX_HEALTH
            p.poison = None
            p.bleeding = []
            p.healing = []
            self._cast("heal")
            game.flags["selene_healed"] = True
            game.message("Selene heals you: your wounds close and the poison leaves your blood.")
            return self.menu(game, "She lays two cold fingers on your brow and speaks a word you do not catch. Warmth "
                                   "runs down through you like water, and the ache goes out of every wound. "
                                   + _q("healed"))
        opts.append(("Heal me.  (%d silver)" % heal, mend))

        def curse():
            if not self._pay(hex_):
                return self.menu(game, _q("hex_cost"))
            factor, lasts = SELENE["hex"]
            p.buffs["attack"] = [factor, lasts]
            self._cast("hex")
            game.message("Selene lays a hex on your weapons: harder blows for %d minutes." % round(lasts / 60.0))
            return self.menu(game, "She draws a sign in the air over your weapons with a sooty finger; for a moment it "
                                   "hangs there, burning violet, then sinks into the wood and the steel. " + _q("hexed"))
        opts.append(("Lay a hex on my weapons.  (%d silver)" % hex_, curse))

        def trade():
            game.pending_trade = "selene"
            return None
        opts.append(("Show me your potions.", trade))
        self._herb_options(game, opts)

        def who():
            return self.menu(game, "She laughs, low. " + _q("who"))
        opts.append(("Who are you?", who))
        opts.append(("Farewell.", None))
        return opts


    # ------------------------------------------------------------------ the swamp's herbs
    def _herb_options(self, game, opts):
        """What she asks for from the swamp, what is said when it is brought, and her brewing from it."""
        f = game.flags
        inv = game.player.inventory
        if not f.get("selene_herbs_asked"):
            def ask():
                f["selene_herbs_asked"] = True
                return self.menu(game, "She stops stirring and looks at you, considering. " + _q("herbs_ask"))
            opts.append(("Is there anything you need?", ask))
        elif not f.get("selene_herbs"):
            def bring():
                short = [(i, n - inv.count(i)) for i, n in SELENE_HERBS["want"] if inv.count(i) < n]
                if short:
                    return self.menu(game, _q("herbs_short") + " You still lack %s."
                                     % _listed([(n, item_name(i, n).lower()) for i, n in short]))
                for i, n in SELENE_HERBS["want"]:
                    inv.remove(i, n)
                f["selene_herbs"] = True
                game.give("coin", SELENE_HERBS["coins"])
                for i, n in SELENE_HERBS["gifts"]:
                    game.give(i, n)
                stock = game.stock.setdefault("selene", [])            # (and from now on she sells them too)
                for i, n, _p in TRADERS["selene"]["later"]:
                    if not any(row[0] == i for row in stock):
                        stock.append([i, n])
                self._cast("heal")
                game.hud.banner("Herbs for Selene", 4.0)
                return self.menu(game, "She holds the bottle up to the candlelight; the pale fire turns in it, "
                                       "and she smiles. She crushes a leaf of the myrtle under her nose. "
                                       + _q("herbs_done"))
            opts.append(("I have brought the herbs from the swamp.", bring))
        else:
            opts.append(("Brew me something from the swamp's herbs.", lambda: self._brew_menu(game)))

    def _brew_menu(self, game, text=None):
        opts = []
        for item, needs, price in SELENE_HERBS["brew"]:
            what = ", ".join("%d %s" % (n, item_name(i, n).lower()) for i, n in needs)
            opts.append(("%s  (%s; %d silver)" % (ITEMS[item]["name"], what, price),
                         lambda item=item, needs=needs, price=price: self._brew_for(game, item, needs, price)))
        opts.append(("Not now.", lambda: self.menu(game, self._greeting())))
        return (text or _q("brew")), opts

    def _brew_for(self, game, item, needs, price):
        """She brews one of the swamp's potions from what the ranger brought, for a little silver."""
        inv = game.player.inventory
        if any(inv.count(i) < n for i, n in needs):
            return self._brew_menu(game, _q("brew_short"))
        if not self._pay(price):
            return self._brew_menu(game, "She holds out her hand, palm up, and waits. You have not the silver.")
        for i, n in needs:
            inv.remove(i, n)
        game.give(item, 1)
        f = game.world.witch_fire
        if f.lit:
            x, y, z = f.pos
            spell_motes(game, (x, y, z + 0.55), (0.45, 1.0, 0.80) if item == "fen_draught" else VIOLET, n=18,
                        spread=0.2, rise=0.9)
        game.sound.play("spell", 0.8, (self.x, self.y, self.z + 1.4), pitch=1.2)
        return self._brew_menu(game, "She drops the herbs into a little pot at the edge of the fire, speaks over "
                                     "it, and gives you what comes of it, stoppered. " + _q("brewed"))


def _listed(parts):
    """'3 sundews, 1 bog myrtle and 1 fen fire in a bottle' from [(count, name)]."""
    words = ["%d %s" % (n, name) for n, name in parts]
    return words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]


def _q(key):
    """One of her spoken lines (voices.py), in quotes: what is in quotes is what is heard."""
    return '"%s"' % voices.line("selene", key)


def spawn(creatures):
    """Selene, by her fire (after the others: they keep their ids)."""
    game = creatures.game
    x0, y0 = cfg.WITCH_POS
    x, y = x0 + 1.5, y0 - 1.0
    creatures.add(Selene(game, "selene", x, y, 200.0))
