"""The swamp in the south-western wood (config.SWAMP; its ground: Terrain.swamp_mask and Terrain.swamp).

Swamp        what stands there: the brown still water with duckweed on it, reed mace at the pools' rims,
             sedge tussocks on the hummocks, dead trees and fallen trunks (Blender, tools/models/swamp.py).
SwampLife    what lives there: frogs that sit at the water's edge and croak (and leap into the water when
             somebody comes), clouds of mosquitoes over the pools that whine about the ranger's ears, and
             at night the fen fire: pale lights that drift low over the water, flicker, go out and kindle
             again elsewhere, and draw back from whoever walks towards them; and a pair of grey herons
             (Heron) that stand in the shallows, wade, spear a frog now and then, and fly off when the
             ranger comes near. With an empty bottle in his pack the ranger can catch a fen fire
             (FenCatch), if he comes near enough: ducked and slowly, or it goes out.
SwampFog     the mist that lies low over the swamp before sunrise, thickest at dawn and gone by half past
             eight, and again (thinner, and grey-blue in the dark) after nightfall: wide pale banks that hug
             the ground and the pools and drift slowly to and fro; deep in it the air is hazier (Sky.mist).
Bog myrtle grows on the hummocks and sundew on the wet moss by the pools (myrtle_spots, sundew_spots):
they are picked like the other plants (pickups.py) and Selene wants them (selene.py).
The adders of the swamp are creatures like those of the far meadow (animals.Snake; Creatures.spawn_all).
Its soft mud slows the ranger (Player._move: MUD_SLOW) and squelches under his feet (Sound.surface)."""
import math
import random

import numpy as np
from panda3d.core import (BitMask32, Geom, GeomNode, GeomTriangles, GeomVertexData, LVecBase4f, NodePath,
                          OmniBoundingVolume, PandaNode, TransparencyAttrib)

from . import config as cfg
from .mathutil import clamp, heading_to, heading_vec, smoothstep, turn_towards
from .meshgen import Mesh, _format
from .personfile import read_static
from .stats import FEN_FIRE, SWAMP_FOG, SWAMP_HERBS
from .skybirds import Flyer
from .vegetation import Collider

FROGS = 16
SWARMS = 9
GNATS = 16                  # mosquitoes in a swarm
WISPS = 9
NEAR = 70.0                 # the life of the swamp is lived only while the ranger is this near to it
HERONS = 2
# the grey heron: its build (as tools/models/heron.py: the feet `stand` below the middle of the body, the
# foot of the neck and the right hip on the body); how near the ranger may come before it flies (ducked,
# `ducked` of that); how fast it wades (m/s); how far it sees a frog it goes after; how high it flies
# over the swamp (m); the shallows it stands in (the ground's height under the water, m)
HERON = dict(stand=0.52, neck=(0.0, 0.15, 0.07), hip=(0.038, -0.01, -0.06), shy=12.0, ducked=0.55, wade=0.22,
             reach=1.5, high=3.5, water=(-0.35, -0.05))


def bbox(pad=1.45):
    cx, cy = cfg.SWAMP["centre"]
    rx, ry = cfg.SWAMP["size"]
    return cx - rx * pad, cx + rx * pad, cy - ry * pad, cy + ry * pad


def _rot(yaw, s=1.0, tilt=(0.0, 0.0)):
    """A 4x4 matrix: scale, a lean (degrees about X and Y), then a turn about Z (degrees)."""
    a = math.radians(yaw)
    ca, sa = math.cos(a), math.sin(a)
    tx, ty = math.radians(tilt[0]), math.radians(tilt[1])
    rz = np.array([[ca, -sa, 0], [sa, ca, 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, math.cos(tx), -math.sin(tx)], [0, math.sin(tx), math.cos(tx)]])
    ry = np.array([[math.cos(ty), 0, math.sin(ty)], [0, 1, 0], [-math.sin(ty), 0, math.cos(ty)]])
    m = np.eye(4)
    m[:3, :3] = rz @ rx @ ry * s
    return m


def cattail_spots(ter, count=22):
    """The reed mace that can be pulled up (its root is food): single plants at the pools' rims,
    in shallow water or on the wet edge, a few metres apart. [(x, y)]"""
    if getattr(ter, "_cattail_spots", None) is not None:
        return ter._cattail_spots
    rng = random.Random(cfg.WORLD_SEED + 811)
    x0, x1, y0, y1 = bbox(1.2)
    out = []
    for _ in range(20000):
        if len(out) >= count:
            break
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if ter.swamp(x, y)[0] < 0.6 or not -0.22 < ter.height(x, y) < 0.06:
            continue
        if any((x - qx) ** 2 + (y - qy) ** 2 < 4.5 ** 2 for qx, qy in out):
            continue
        out.append((x, y))
    ter._cattail_spots = out
    return out


def _herb_spots(ter, key, seed, count, spacing, ok):
    """Single plants in the swamp where ok(height, swamp, mud) holds, `spacing` metres apart at least,
    clear of the reed mace that can be pulled up. [(x, y)], kept on the terrain once found."""
    if getattr(ter, key, None) is not None:
        return getattr(ter, key)
    rng = random.Random(cfg.WORLD_SEED + seed)
    x0, x1, y0, y1 = bbox(1.2)
    out = []
    cattails = cattail_spots(ter)
    for _ in range(30000):
        if len(out) >= count:
            break
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        s, mud = ter.swamp(x, y)
        if not ok(ter.height(x, y), s, mud):
            continue
        if any((x - qx) ** 2 + (y - qy) ** 2 < spacing ** 2 for qx, qy in out):
            continue
        if any((x - qx) ** 2 + (y - qy) ** 2 < 2.0 ** 2 for qx, qy in cattails):
            continue
        out.append((x, y))
    setattr(ter, key, out)
    return out


def myrtle_spots(ter):
    """The bog myrtle that can be picked: low bushes on the drier hummocks of the swamp."""
    return _herb_spots(ter, "_myrtle_spots", 823, SWAMP_HERBS["myrtle"], SWAMP_HERBS["myrtle_spacing"],
                       lambda h, s, mud: s > 0.55 and 0.10 < h < 0.55)


def sundew_spots(ter):
    """The sundew: on the wet moss at the pools' rims, just out of the water, where the mud is soft."""
    return _herb_spots(ter, "_sundew_spots", 829, SWAMP_HERBS["sundew"], SWAMP_HERBS["sundew_spacing"],
                       lambda h, s, mud: s > 0.6 and 0.02 < h < 0.12)


class Swamp:
    def __init__(self, gfx, ter, parent, veg):
        self.ter = ter
        self.root = parent.attachNewNode("swamp")
        self.colliders = []
        self._water(gfx, parent)
        self._plants(gfx, veg)

    def _water(self, gfx, parent):
        x0, x1, y0, y1 = bbox()
        z = cfg.WATER_LEVEL
        mesh = Mesh()
        mesh.add([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, 1),
                 [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)])
        node = parent.attachNewNode(mesh.to_node("swamp_water"))
        node.setShader(gfx.shaders.get("swamp_water"))
        node.setShaderInput("u_water_normal", gfx.tex.water_normal)
        node.setShaderInput("u_depth_tex", self.ter.depth_tex)
        node.setShaderInput("u_refl_tex", gfx.tex.white)
        node.setShaderInput("u_refl", LVecBase4f(0.0, 0.02, 0.0, 0.0))
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setDepthWrite(False)
        node.setTwoSided(True)
        node.setBin("transparent", 10)
        node.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.water = node

    def _plants(self, gfx, veg):
        ter = self.ter
        rng = random.Random(cfg.WORLD_SEED + 377)
        x0, x1, y0, y1 = bbox(1.25)
        models = {n: read_static("models/%s.glb" % n) for n in ("cattails", "tussock", "snag", "swamp_log")}
        parts = []
        taken = [(x, y, 2.4) for x, y in cattail_spots(ter)]      # (room for the plants that can be pulled up)
        taken += [(x, y, 0.8) for x, y in myrtle_spots(ter) + sundew_spots(ter)]       # (and those that are picked)

        def free(x, y, r):
            return all((x - qx) ** 2 + (y - qy) ** 2 > (r + qr) ** 2 for qx, qy, qr in taken)

        def put(name, x, y, z, yaw, s, tilt=(0.0, 0.0)):
            m = models[name]
            if m is None:
                return
            mat = _rot(yaw, s, tilt)
            mat[:3, 3] = (x, y, z)
            parts.append(m.transformed(mat))

        want = {"cattails": 150, "tussock": 110, "snag": 9, "swamp_log": 6, "dead": 7}
        have = dict.fromkeys(want, 0)
        for n in range(80000):
            if all(have[k] >= want[k] for k in want):
                break
            big = n < 8000                      # the dead wood first, then the plants between it
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            s, mud = ter.swamp(x, y)
            if s < 0.45:
                continue
            h = ter.height(x, y)
            k = rng.random() if big else 0.5
            if big and k < 0.4:
                continue
            if not big and have["cattails"] < want["cattails"] and -0.30 < h < 0.10 and free(x, y, 0.55):
                put("cattails", x, y, h, rng.uniform(0, 360), rng.uniform(0.75, 1.15))
                taken.append((x, y, 0.55))
                have["cattails"] += 1
            elif not big and have["tussock"] < want["tussock"] and 0.02 < h < 0.6 and free(x, y, 0.6) and rng.random() < 0.7:
                put("tussock", x, y, h, rng.uniform(0, 360), rng.uniform(0.7, 1.2))
                taken.append((x, y, 0.6))
                have["tussock"] += 1
            elif not big:
                continue
            elif have["snag"] < want["snag"] and -0.25 < h < 0.5 and free(x, y, 5.0) and k < 0.6:
                sc = rng.uniform(0.85, 1.25)
                put("snag", x, y, h - 0.05, rng.uniform(0, 360), sc, (rng.uniform(-6, 6), rng.uniform(-6, 6)))
                self.colliders.append(Collider(x, y, 0.22 * sc, h - 0.3, h + 2.6 * sc, "tree"))
                taken.append((x, y, 2.5))
                have["snag"] += 1
            elif have["swamp_log"] < want["swamp_log"] and -0.2 < h < 0.35 and free(x, y, 4.0) and k < 0.8:
                yaw = rng.uniform(0, 360)
                put("swamp_log", x, y, h - 0.08, yaw, rng.uniform(0.9, 1.15), (0.0, rng.uniform(-3, 3)))
                fx, fy = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
                for t in (-1.1, 0.0, 1.1):
                    cx, cy = x + fx * t, y + fy * t
                    self.colliders.append(Collider(cx, cy, 0.28, h - 0.3, ter.height(cx, cy) + 0.3, "log"))
                taken.append((x, y, 2.4))
                have["swamp_log"] += 1
            elif have["dead"] < want["dead"] and 0.15 < h < 0.6 and free(x, y, 6.0):
                veg.add_tree("dead", x, y, rng.uniform(0.8, 1.1), rng.uniform(0, 360), have["dead"])
                taken.append((x, y, 4.0))
                have["dead"] += 1
        node = self.root.attachNewNode(Mesh.merged(parts).to_node("swamp_plants"))
        node.setShader(gfx.shaders.get("object"))
        node.setTexture(gfx.tex.white)
        self.counts = have


# ====================================================================== what lives in it
class Frog:
    def __init__(self, life, i, model):
        self.life = life
        self.rng = random.Random(9100 + i)
        self.node = life.root.attachNewNode("frog")
        if model is not None:
            model.instanceTo(self.node)
        self.size = self.rng.uniform(1.7, 2.2)
        self.node.setScale(self.size)
        self.x, self.y = life.edge_spot(self.rng)
        self.z = life.ter.height(self.x, self.y)
        self.yaw = self.rng.uniform(0, 360)
        self.state = "sit"
        self.timer = self.rng.uniform(2.0, 12.0)
        self.croak_t = self.rng.uniform(2.0, 20.0)
        self.hop = None                 # (x0, y0, z0, x1, y1, z1, t, length, into the water)
        self.puff = 0.0
        self.place()

    def place(self):
        self.node.setPos(self.x, self.y, self.z)
        self.node.setH(self.yaw)
        self.node.setScale(self.size, self.size * (1.0 + 0.10 * self.puff), self.size * (1.0 + 0.25 * self.puff))

    def _leap(self, ang, far, dive):
        ter = self.life.ter
        x1, y1 = self.x + math.cos(ang) * far, self.y + math.sin(ang) * far
        z1 = max(ter.height(x1, y1), cfg.WATER_LEVEL - (0.12 if dive else 0.0))
        self.yaw = heading_to(x1 - self.x, y1 - self.y)
        self.hop = [self.x, self.y, self.z, x1, y1, z1, 0.0, 0.32 + 0.05 * far, dive]
        self.state = "hop"

    def update(self, dt, px, py, night):
        life = self.life
        if self.state == "under":                      # in the water: comes up at another rim after a while
            self.timer -= dt
            if self.timer <= 0.0 and (self.x - px) ** 2 + (self.y - py) ** 2 > 12.0 ** 2:
                self.x, self.y = life.edge_spot(self.rng)
                self.z = life.ter.height(self.x, self.y)
                self.state = "sit"
                self.timer = self.rng.uniform(3.0, 10.0)
                self.node.show()
                self.place()
            return
        if self.state == "hop":
            h = self.hop
            h[6] += dt
            t = min(h[6] / h[7], 1.0)
            self.x = h[0] + (h[3] - h[0]) * t
            self.y = h[1] + (h[4] - h[1]) * t
            self.z = h[2] + (h[5] - h[2]) * t + 4.0 * t * (1.0 - t) * (0.12 + 0.08 * h[7])
            self.node.setP(25.0 * (1.0 - 2.0 * t))
            if t >= 1.0:
                self.node.setP(0.0)
                if h[8]:
                    life.splash(self.x, self.y)
                    life.game.sound.play("splash", 0.12, (self.x, self.y, self.z), pitch=1.9)
                    self.state = "under"
                    self.timer = self.rng.uniform(18.0, 40.0)
                    self.node.hide()
                else:
                    self.state = "sit"
                    self.timer = self.rng.uniform(4.0, 14.0)
            self.place()
            return
        d2 = (self.x - px) ** 2 + (self.y - py) ** 2
        if d2 < 3.2 ** 2:                              # somebody comes: away into the water
            away = math.atan2(self.y - py, self.x - px)
            best = None
            for k in range(9):
                a = away + (k - 4) * 0.35
                for far in (0.9, 1.4, 2.0):
                    x, y = self.x + math.cos(a) * far, self.y + math.sin(a) * far
                    if life.ter.height(x, y) < cfg.WATER_LEVEL - 0.15:
                        best = (a, far)
                        break
                if best:
                    break
            self._leap(*(best or (away, 1.2)), dive=True)
            life.game.sound.play("croak", 0.5, (self.x, self.y, self.z + 0.1), pitch=1.4)
            return
        # sit, croak, now and then a little hop along the rim
        self.croak_t -= dt
        if self.croak_t <= 0.0:
            self.croak_t = self.rng.uniform(3.0, 9.0) if night or life.dusk else self.rng.uniform(10.0, 35.0)
            if d2 < 45.0 ** 2:
                life.game.sound.play("croak", 0.9, (self.x, self.y, self.z + 0.1), pitch=1.25 - (self.size - 1.7) * 0.4)
                self.puff = 1.0
        self.puff = max(0.0, self.puff - dt * 1.4)
        self.timer -= dt
        if self.timer <= 0.0:
            for _ in range(6):
                a = self.rng.uniform(0, math.tau)
                far = self.rng.uniform(0.4, 0.9)
                h = life.ter.height(self.x + math.cos(a) * far, self.y + math.sin(a) * far)
                if -0.12 < h < 0.25:
                    self._leap(a, far, False)
                    break
            else:
                self.timer = self.rng.uniform(4.0, 12.0)
        self.place()


class Heron:
    """A grey heron (models/heron_*.glb, made by tools/models/heron.py). It stands still as a post in the
    shallows, now and then wades a few slow steps, and when a frog sits near it stalks up to it, strikes
    down and spears it, and swallows it with a toss of the head. When the ranger comes within
    HERON["shy"] (less if he goes ducked) it gets up with a harsh croak, flies off low over the swamp with
    slow beats of its wings and comes down in the shallows far from him. In the air it is a Flyer
    (skybirds.py); standing, its body, neck and legs are parts of their own, bent about their joints."""

    def __init__(self, life, i, parts, frog):
        self.life = life
        self.rng = random.Random(9500 + i)
        body, neck, leg, flying, wing = parts
        self.bird = b = Flyer(life.heron_root, "heron", (PandaNode("heron_standing"), flying, wing), self.rng)
        self.body = b.perched.attachNewNode("heron_body")       # (turns about the middle of the body)
        self.body.attachNewNode(body)
        self.neck = self.body.attachNewNode("heron_neck")
        self.neck.setPos(*HERON["neck"])
        self.neck.attachNewNode(neck)
        self.prey = self.neck.attachNewNode("prey")             # a frog crosswise in its bill
        if frog is not None:
            frog.instanceTo(self.prey)
        self.prey.setPos(0.0, 0.215, 0.285)
        self.prey.setHpr(90.0, 0.0, 15.0)
        self.prey.setScale(1.9)
        self.prey.hide()
        hx, hy, hz = HERON["hip"]
        self.legs = []
        for side in (1.0, -1.0):
            pivot = b.perched.attachNewNode("heron_leg")
            pivot.setPos(side * hx, hy, hz)
            pivot.attachNewNode(leg)
            self.legs.append(pivot)
        self.state = "stand"
        self.timer = 0.0
        self.t = 0.0                    # time in the present strike, or in the air
        self.goal = None                # (x, y) it wades to; or the frog it stalks
        self.frog = None
        self.caught = False
        self.stride = 0.0
        self.look = self.look_to = 0.0  # the head turned to one side (degrees), and where it turns it to
        self.look_t = self.rng.uniform(2.0, 6.0)
        self.dest = None                # (x, y, ground) where it comes down
        self.called = False             # (it croaks once more in the air, now and then)
        self.settle()

    def settle(self, px=None, py=None):
        """Stand at once in some shallows (far from the ranger, if he is given)."""
        x, y = self.life.shallow_spot(self.rng, px, py)
        self.bird.yaw = self.rng.uniform(-180.0, 180.0)
        self.bird.land(x, y, self.life.ter.height(x, y))
        self._stand(self.rng.uniform(3.0, 15.0))

    def _stand(self, secs):
        self.state = "stand"
        self.timer = secs
        self.frog = None
        self.prey.hide()
        self.body.setP(0.0)
        self.neck.setP(0.0)
        for leg in self.legs:
            leg.setP(0.0)

    def _ok(self, x, y):
        lo, hi = HERON["water"]
        return lo < self.life.ter.height(x, y) < hi and self.life.ter.swamp(x, y)[0] > 0.6

    # ------------------------------------------------------------------ standing and wading
    def _walk(self, dt, tx, ty, speed):
        """A few slow, high steps towards (tx, ty); True once it is there."""
        b = self.bird
        dx, dy = tx - b.x, ty - b.y
        d = math.hypot(dx, dy)
        b.yaw = turn_towards(b.yaw, heading_to(dx, dy), 90.0 * dt)
        step = min(d, speed * dt * (0.4 + 0.6 * abs(math.sin(self.stride))))
        if d > 1e-4:
            b.x += dx / d * step
            b.y += dy / d * step
        self.stride += dt * 2.6
        swing = 20.0 * math.sin(self.stride)
        self.legs[0].setP(swing)
        self.legs[1].setP(-swing)
        b.base = self.life.ter.height(b.x, b.y)
        b.z = b.base + b.k["stand"] + 0.012 * abs(math.sin(self.stride))
        self.neck.setP(-12.0)
        b._place()
        return d < 0.05

    def _sitting_frog(self, far):
        b = self.bird
        best, bd = None, far
        for f in self.life.frogs:
            if f.state != "sit":
                continue
            d = math.hypot(f.x - b.x, f.y - b.y)
            if d < bd:
                best, bd = f, d
        return best

    def _head(self, dt):
        """Now and then it turns its head to look about, then holds still again."""
        self.look_t -= dt
        if self.look_t <= 0.0:
            self.look_t = self.rng.uniform(2.0, 7.0)
            self.look_to = self.rng.uniform(-40.0, 40.0) if self.rng.random() < 0.6 else 0.0
        self.look += (self.look_to - self.look) * min(1.0, dt * 3.0)
        self.neck.setH(self.look)

    def _strike(self, dt):
        """Down at the frog, spear it, up again, and two gulps with the head tossed up."""
        self.t += dt
        t = self.t
        b = self.bird
        if t < 0.22:
            s = smoothstep(0.0, 0.22, t)
        elif t < 0.40:
            s = 1.0
        else:
            s = 1.0 - smoothstep(0.40, 0.80, t)
        self.body.setP(-42.0 * s)
        self.neck.setP(-80.0 * s)
        self.neck.setH(0.0)
        if t >= 0.22 and not self.caught and self.frog is not None:
            self.caught = True
            f = self.frog
            fx, fy = heading_vec(b.yaw)
            bx, by = b.x + fx * 0.30, b.y + fy * 0.30
            self.life.splash(bx, by)
            self.life.game.sound.play("splash", 0.15, (bx, by, b.base + 0.1), pitch=1.6)
            if f.state == "sit" and math.hypot(f.x - bx, f.y - by) < 0.8:
                f.state = "under"                   # (taken: it comes back as another frog after a long while)
                f.timer = self.rng.uniform(150.0, 300.0)
                f.node.hide()
                self.prey.show()
            else:
                self.frog = None                    # missed
        if t > 0.80 and self.frog is not None:
            u = clamp((t - 0.80) / 0.8, 0.0, 1.0)
            self.neck.setP(32.0 * abs(math.sin(u * math.tau)))      # the gulps
            if u > 0.55:
                self.prey.hide()
        if t > 1.7:
            self._stand(self.rng.uniform(6.0, 18.0))

    # ------------------------------------------------------------------ in the air
    def take_off(self, px, py):
        b = self.bird
        self.life.game.sound.play("heron", 1.0, (b.x, b.y, b.z + 0.4), pitch=self.rng.uniform(0.94, 1.05))
        self.life.game.sound.play("flutter", 0.5, (b.x, b.y, b.z), pitch=0.7)
        self._stand(0.0)
        self.state = "fly"
        self.t = 0.0
        self.called = False
        self._choose_dest(px, py)
        b.take_off()
        b.yaw = heading_to(b.x - px, b.y - py)          # (up and away from him)

    def _choose_dest(self, px, py):
        x, y = self.life.shallow_spot(self.rng, px, py)
        self.dest = (x, y, self.life.ter.height(x, y))

    def _fly(self, dt, p, shy):
        b = self.bird
        ter = self.life.ter
        self.t += dt
        sx, sy, sh = self.dest
        d = math.hypot(sx - b.x, sy - b.y)
        if d > 10.0 and math.hypot(sx - p.x, sy - p.y) < shy * 1.5:
            self._choose_dest(p.x, p.y)                 # he is there now: somewhere else
        if not self.called and self.t > 2.0:
            self.called = True
            if self.rng.random() < 0.4:
                self.life.game.sound.play("heron", 0.8, (b.x, b.y, b.z), pitch=self.rng.uniform(0.95, 1.05))
        if d > 9.0:
            b.fly_to(dt, sx, sy, max(sh, cfg.WATER_LEVEL) + HERON["high"])
        elif b.fly_to(dt, sx, sy, sh + b.k["stand"], land=True) or self.t > 45.0:
            b.land(sx, sy, sh)
            self._stand(self.rng.uniform(15.0, 40.0))
            return
        # (kept above the water, but never higher than it will stand at its spot: else, over the deepest
        # shallows, this floor would lie above where it comes down and it would hang there flapping)
        lo = max(ter.height(b.x, b.y), min(cfg.WATER_LEVEL - 0.2, sh)) + b.k["stand"]
        if b.z < lo:
            b.z = lo
            b.vz = max(b.vz, 0.0)
            b._place()

    # ------------------------------------------------------------------ each frame
    def update(self, dt, p, night):
        b = self.bird
        shy = HERON["shy"] * (HERON["ducked"] if p.ducked else 1.0)
        if self.state == "fly":
            self._fly(dt, p, shy)
            return
        if math.hypot(p.x - b.x, p.y - b.y) < shy and abs(p.z - b.base) < 8.0:
            self.take_off(p.x, p.y)
            return
        if self.state == "strike":
            self._strike(dt)
            return
        if self.state == "stalk":
            f = self.frog
            if f is None or f.state != "sit":
                self._stand(self.rng.uniform(4.0, 10.0))
                return
            dx, dy = f.x - b.x, f.y - b.y
            d = math.hypot(dx, dy) or 1.0
            if self._walk(dt, f.x - dx / d * 0.32, f.y - dy / d * 0.32, HERON["wade"] * 0.7) or d < 0.4:
                b.yaw = heading_to(dx, dy)
                b._place()
                for leg in self.legs:
                    leg.setP(0.0)
                self.state = "strike"
                self.t = 0.0
                self.caught = False
            return
        if self.state == "wade":
            if self._walk(dt, self.goal[0], self.goal[1], HERON["wade"]):
                self._stand(self.rng.uniform(8.0, 25.0) * (2.0 if night else 1.0))
            return
        # standing still as a post; the head turns now and then
        self._head(dt)
        self.timer -= dt
        if self.timer > 0.0:
            return
        f = None if night else self._sitting_frog(HERON["reach"])
        if f is not None and self.rng.random() < 0.7:
            self.state = "stalk"
            self.frog = f
            self.neck.setH(0.0)
            return
        for _ in range(12):
            a = self.rng.uniform(0.0, math.tau)
            r = self.rng.uniform(1.2, 3.5)
            x, y = b.x + math.cos(a) * r, b.y + math.sin(a) * r
            if self._ok(x, y):
                self.state = "wade"
                self.goal = (x, y)
                self.neck.setH(0.0)
                return
        self.timer = self.rng.uniform(5.0, 12.0)


class Wisp:
    """A fen fire: a pale light that drifts low over the bog, flickers, and draws back from the ranger."""

    def __init__(self, life, i):
        self.life = life
        self.rng = random.Random(9300 + i)
        self.lit = 0.0                  # 0 .. 1: how bright
        self.out = self.rng.uniform(0.0, 20.0)      # seconds it stays dark before it kindles
        self.x, self.y = life.water_spot(self.rng)
        self.z = 0.0
        self.vx = self.vy = 0.0
        self.age = 0.0
        self.span = 0.0
        self.phase = self.rng.uniform(0, 100)
        self.hue = self.rng.random()

    def kindle(self, px, py):
        for _ in range(20):
            x, y = self.life.water_spot(self.rng)
            if (x - px) ** 2 + (y - py) ** 2 > 14.0 ** 2:
                break
        self.x, self.y = x, y
        self.age = 0.0
        self.span = self.rng.uniform(14.0, 40.0)
        self.hue = self.rng.random()

    def update(self, dt, px, py, night, careful=False, calm=False):
        if self.span <= 0.0:
            self.out -= dt
            if self.out <= 0.0 and night > 0.5:
                self.kindle(px, py)
            return
        self.age += dt
        self.phase += dt
        ph = self.phase
        # drift: a slow wander, and away from the ranger when he comes near
        wx = math.sin(ph * 0.21 + self.hue * 9.0) * 0.35 + math.sin(ph * 0.63) * 0.15
        wy = math.cos(ph * 0.17 + self.hue * 5.0) * 0.35 + math.cos(ph * 0.51) * 0.15
        # (a ranger who comes ducked and slowly it fears less; one who glows with the fen fire himself,
        # calm, not at all: it neither draws back from him nor goes out)
        dx, dy = self.x - px, self.y - py
        d = math.hypot(dx, dy) or 1.0
        shy = FEN_FIRE["shy_ducked"] if careful else FEN_FIRE["shy"]
        if d < shy and not calm:
            k = (shy - d) / shy * (FEN_FIRE["flee_ducked"] if careful else FEN_FIRE["flee"])
            wx += dx / d * k
            wy += dy / d * k
            if d < (FEN_FIRE["out_ducked"] if careful else FEN_FIRE["out"]):
                self.age = max(self.age, self.span - 1.2)          # too near: it goes out
        self.vx += (wx - self.vx) * min(1.0, dt * 1.5)
        self.vy += (wy - self.vy) * min(1.0, dt * 1.5)
        nx, ny = self.x + self.vx * dt, self.y + self.vy * dt
        s, _m = self.life.ter.swamp(nx, ny)
        if s > 0.5:
            self.x, self.y = nx, ny
        else:
            self.vx, self.vy = -self.vx, -self.vy
        ground = max(self.life.ter.height(self.x, self.y), cfg.WATER_LEVEL)
        self.z = ground + 0.55 + 0.25 * math.sin(ph * 0.7 + self.hue * 4.0)
        fade = min(self.age / 2.5, 1.0, max(0.0, (self.span - self.age) / 1.2))
        flick = 0.75 + 0.20 * math.sin(ph * 7.3) * math.sin(ph * 3.1 + 1.0) + 0.10 * math.sin(ph * 17.0)
        self.lit = fade * flick * night
        if self.age >= self.span or night <= 0.0:
            self.span = 0.0
            self.out = self.rng.uniform(4.0, 25.0)
            self.lit = 0.0
            return
        if self.lit > 0.02:
            glow = self.life.game.effects.glow
            g = 0.85 + 0.15 * self.hue
            life = max(dt * 1.6, 0.03)
            glow.spawn((self.x, self.y, self.z), (0.0, 0.0, 0.0), 1.3 * self.lit + 0.3,
                       (0.30, g, 0.75 + 0.2 * self.hue, 0.45 * self.lit), life)
            glow.spawn((self.x, self.y, self.z), (0.0, 0.0, 0.0), 0.30 + 0.12 * self.lit,
                       (0.75, 1.0, 0.95, min(1.0, 1.3 * self.lit)), life)


class FenCatch:
    """The fen fire, for the ranger's E: with an empty bottle in his pack he can catch the nearest one
    that burns (if he comes near enough without frightening it out)."""

    def __init__(self, life):
        self.life = life
        self.reach = FEN_FIRE["reach"]

    def nearest(self):
        p = self.life.game.player
        best, far = None, 1e9
        for w in self.life.wisps:
            if w.span <= 0.0 or w.lit < 0.15 or w.age >= w.span - 1.2:
                continue
            d = (w.x - p.x) ** 2 + (w.y - p.y) ** 2
            if d < far:
                best, far = w, d
        return best

    def focus(self):
        w = self.nearest()
        return (w.x, w.y, w.z) if w is not None else (0.0, 0.0, -1000.0)

    def prompt(self, game):
        if not self.life.shown or self.nearest() is None or not game.player.inventory.has("bottle_empty"):
            return None
        return "Catch the fen fire in a bottle"

    def interact(self, game):
        w = self.nearest()
        p = game.player
        if w is None or not p.inventory.has("bottle_empty"):
            return
        p.inventory.remove("bottle_empty", 1)
        if p.inventory.add("fen_fire", 1):
            game.pickups.drop("fen_fire", 1, p.feet())
            game.message("You catch the fen fire in the bottle, but your pack is full: it lies at your feet.")
        else:
            game.message("You sweep the bottle through the light and stop it with the cork: the fen fire is caught. "
                         "It glows pale in the glass.")
        game.flags["fen_fire_caught"] = True
        fx = game.effects
        for k in range(14):                     # the light is drawn into the bottle in a swirl
            a = k * math.tau / 14
            fx.glow.spawn((w.x + math.cos(a) * 0.4, w.y + math.sin(a) * 0.4, w.z), (-math.cos(a) * 0.8, -math.sin(a) * 0.8, 0.0),
                          0.05, (0.45, 1.0, 0.85, 0.8), 0.5)
        game.sound.play("spell", 0.6, (w.x, w.y, w.z), pitch=1.5)
        w.span = 0.0
        w.lit = 0.0
        w.out = w.rng.uniform(20.0, 40.0)
        p.pack_changed()


class Gnats:
    """The mosquitoes of all the swarms: tiny dark crosses, one mesh, moved every frame."""

    def __init__(self, life, count):
        self.n = count
        fmt, dt = _format(False)
        self.data = np.zeros(count * 4, dtype=dt)
        self.data["nrm"] = (0.0, 0.0, 1.0)
        self.data["col"] = (24, 21, 18, 255)
        self.vdata = GeomVertexData("gnats", fmt, Geom.UHDynamic)
        self.vdata.uncleanSetNumRows(count * 4)
        prim = GeomTriangles(Geom.UHStatic)
        base = np.arange(count, dtype=np.uint16) * 4
        idx = np.stack([base, base + 1, base + 2, base + 1, base + 3, base + 2], axis=1).reshape(-1)
        prim.setIndexType(Geom.NTUint16)
        arr = prim.modifyVertices()
        arr.uncleanSetNumRows(len(idx))
        arr.modifyHandle().copyDataFrom(idx.astype(np.uint16).tobytes())
        geom = Geom(self.vdata)
        geom.addPrimitive(prim)
        gn = GeomNode("gnats")
        gn.addGeom(geom)
        gn.setBounds(OmniBoundingVolume())
        gn.setFinal(True)
        self.node = life.root.attachNewNode(gn)
        self.node.setTwoSided(True)
        self.node.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))

    def draw(self, pos):
        """pos: (n, 3) where each one is; each is a little cross of two thin wings and a body."""
        k = len(pos)
        p = np.repeat(pos.astype(np.float32), 4, axis=0).reshape(k, 4, 3)
        p[:, 0] += (-0.010, 0.0, 0.0)
        p[:, 1] += (0.010, 0.0, 0.0)
        p[:, 2] += (0.0, -0.002, 0.005)
        p[:, 3] += (0.0, 0.002, -0.002)
        self.data["pos"][:k * 4] = p.reshape(-1, 3)
        self.data["pos"][k * 4:] = 0.0
        self.vdata.modifyArrayHandle(0).copyDataFrom(self.data.tobytes())


def mist_at(hour):
    """How much mist lies over the swamp at this hour (0 .. 1): it gathers after nightfall, is thickest at
    dawn and is gone when the sun has climbed."""
    h = hour % 24.0
    night = SWAMP_FOG["night"]
    if h < 4.5:
        return night
    if h < 6.75:
        return night + (1.0 - night) * smoothstep(4.5, 6.0, h)
    if h < 12.0:
        return 1.0 - smoothstep(6.75, 8.5, h)
    return night * smoothstep(20.0, 21.5, h)


class SwampFog:
    """The banks of mist: wide soft sheets turned to the eye, flattened and laid low over the swamp's ground
    and water, one mesh moved every frame (and none at all while there is no mist)."""
    FAR = 260.0                 # seen from no further than this (m)

    def __init__(self, game, ter):
        from .effects import _Layer
        self.game = game
        self.ter = ter
        f = SWAMP_FOG
        self.n = f["banks"]
        self.layer = _Layer(game.gfx, "sprite", False, self.n)
        self.layer.np.hide()
        self.shown = False
        rng = random.Random(cfg.WORLD_SEED + 977)
        x0, x1, y0, y1 = bbox(1.1)
        banks = []
        for _ in range(6000):
            if len(banks) >= self.n:
                break
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            if ter.swamp(x, y)[0] < 0.45:
                continue
            w = rng.uniform(*f["width"])
            banks.append((x, y, max(ter.height(x, y), ter.water_level(x, y)), w, w * rng.uniform(0.24, 0.34),
                          rng.uniform(0.0, math.tau), rng.uniform(0.04, 0.10), rng.uniform(0.6, 1.0)))
        while len(banks) < self.n:              # (never: the swamp is wide enough)
            banks.append(banks[-1] if banks else (cfg.SWAMP["centre"][0], cfg.SWAMP["centre"][1], 0.0, 6.0, 2.0, 0.0, 0.05, 0.0))
        b = np.array(banks, dtype=np.float32)
        self.x, self.y, self.z, self.w, self.h, self.ph, self.sp, self.thick = b.T
        self.t = 0.0

    def hide(self):
        if self.shown:
            self.shown = False
            self.layer.np.hide()

    def update(self, dt):
        game = self.game
        sky = game.world.sky
        self.t += dt
        amount = mist_at(sky.hour)
        cam = game.camera.getPos(game.render)
        cx, cy = cfg.SWAMP["centre"]
        if amount < 0.01 or sky.underwater or math.hypot(cam[0] - cx, cam[1] - cy) > self.FAR:
            sky.set_mist(0.0)
            self.hide()
            return
        # deep in the swamp the whole air is misty
        inside = self.ter.swamp(cam[0], cam[1])[0]
        low = 1.0 - clamp((cam[2] - max(self.ter.height(cam[0], cam[1]), cfg.WATER_LEVEL) - 2.0) / 10.0, 0.0, 1.0)
        sky.set_mist(amount * inside * low)
        if not self.shown:
            self.shown = True
            self.layer.np.show()
        f = SWAMP_FOG
        t = self.t
        q = game.camera.getQuat(game.render)
        r, u = q.getRight(), q.getUp()
        right = np.array([r[0], r[1], r[2]], dtype=np.float32)
        up = np.array([u[0], u[1], u[2]], dtype=np.float32)
        wander = f["drift"]
        x = self.x + np.sin(self.ph + t * self.sp) * wander
        y = self.y + np.cos(self.ph * 1.7 + t * self.sp * 0.8) * wander
        z = self.z + self.h * 0.62 + 0.12 * np.sin(self.ph * 2.3 + t * 0.21)
        p = np.stack([x, y, z], axis=1)
        a = right[None, :] * self.w[:, None] * 0.5
        b = up[None, :] * self.h[:, None] * 0.5
        quad = np.stack([p - a - b, p + a - b, p + a + b, p - a + b], axis=1).reshape(-1, 3)
        d = np.sqrt((x - cam[0]) ** 2 + (y - cam[1]) ** 2 + (z - cam[2]) ** 2)
        lo, hi = f["near"]
        near = np.clip((d - lo) / (hi - lo), 0.0, 1.0)
        breathe = 0.75 + 0.25 * np.sin(self.ph * 3.1 + t * self.sp * 2.0)
        day = sky.daylight
        alpha = f["alpha"] * amount * (0.72 + 0.28 * day) * self.thick * breathe * near * near
        # pale white by day, a dim grey-blue by night (the light the sprites are lit by darkens them further)
        col = np.empty((self.n, 4), dtype=np.float32)
        col[:, 0] = 0.70 + 0.24 * day
        col[:, 1] = 0.75 + 0.19 * day
        col[:, 2] = 0.86 + 0.06 * day
        col[:, 3] = alpha
        data = self.layer.data
        data["pos"] = quad
        c8 = np.clip(col * 255.0 + 0.5, 0, 255).astype(np.uint8)
        data["col"] = np.repeat(c8, 4, axis=0)
        self.layer.upload()


class SwampLife:
    def __init__(self, game):
        self.game = game
        self.ter = game.world.terrain
        self.root = game.creature_root.attachNewNode("swamp_life")
        self.root.setShader(game.gfx.shaders.get("object"))
        self.root.setTexture(game.gfx.tex.white)
        rng = random.Random(cfg.WORLD_SEED + 533)
        x0, x1, y0, y1 = bbox(1.2)
        self.edges, self.pools, self.shallows = [], [], []
        lo, hi = HERON["water"]
        for _ in range(9000):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            s, _m = self.ter.swamp(x, y)
            if s < 0.6:
                continue
            h = self.ter.height(x, y)
            if lo < h < hi:                 # (where the herons stand)
                self.shallows.append((x, y))
            if -0.06 < h < 0.10:
                self.edges.append((x, y))
            elif h < -0.25:
                self.pools.append((x, y))
        self.edges = self.edges or [cfg.SWAMP["centre"]]
        self.pools = self.pools or self.edges
        self.shallows = self.shallows or self.pools
        frog = read_static("models/frog.glb")
        model = NodePath(frog.to_node("frog")) if frog is not None else None
        self.frogs = [Frog(self, i, model) for i in range(FROGS)]
        self.heron_root = self.root.attachNewNode("herons")
        self.heron_root.setTwoSided(True)               # (the left wing is the right one mirrored)
        parts = [read_static("models/heron_%s.glb" % n) for n in ("body", "neck", "leg", "flying", "wing")]
        self.herons = []
        if all(m is not None for m in parts):
            parts = [m.to_node("heron_%s" % n) for m, n in zip(parts, ("body", "neck", "leg", "flying", "wing"))]
            self.herons = [Heron(self, i, parts, model) for i in range(HERONS)]
        self.wisps = [Wisp(self, i) for i in range(WISPS)]
        self.catch = FenCatch(self)
        self.swarms = []
        for i in range(SWARMS):
            x, y = self.pools[rng.randrange(len(self.pools))] if rng.random() < 0.7 else self.edges[rng.randrange(len(self.edges))]
            self.swarms.append(dict(home=(x, y), x=x, y=y, z=0.9, ph=np.array([rng.uniform(0, 50) for _ in range(GNATS * 3)]),
                                    sp=np.array([rng.uniform(1.5, 4.0) for _ in range(GNATS * 3)])))
        self.gnats = Gnats(self, SWARMS * GNATS)
        self.buzz_t = 0.0
        self.dusk = False
        self.shown = True
        self.t = 0.0
        self.fog = SwampFog(game, self.ter)

    def edge_spot(self, rng):
        return self.edges[rng.randrange(len(self.edges))]

    def water_spot(self, rng):
        return self.pools[rng.randrange(len(self.pools))]

    def shallow_spot(self, rng, px=None, py=None):
        """Some shallows for a heron to stand in; with (px, py), the farthest of a few from there."""
        if px is None:
            return self.shallows[rng.randrange(len(self.shallows))]
        spots = [self.shallows[rng.randrange(len(self.shallows))] for _ in range(10)]
        return max(spots, key=lambda q: (q[0] - px) ** 2 + (q[1] - py) ** 2)

    def splash(self, x, y):
        fx = self.game.effects.soft
        for k in range(5):
            a = k * 1.256
            fx.spawn((x, y, cfg.WATER_LEVEL + 0.02), (math.cos(a) * 0.4, math.sin(a) * 0.4, 0.9), 0.025,
                     (0.55, 0.60, 0.50, 0.7), 0.45, grav=4.0)

    def reset(self):
        for w in self.wisps:
            w.span = 0.0
            w.out = w.rng.uniform(0.0, 10.0)
        for h in self.herons:
            h.settle()

    def update(self, dt):
        if dt <= 0.0:
            return
        self.fog.update(dt)             # (the mist is seen from afar)
        p = self.game.player
        cx, cy = cfg.SWAMP["centre"]
        rx, ry = cfg.SWAMP["size"]
        near = math.hypot((p.x - cx) / rx, (p.y - cy) / ry) * min(rx, ry) < NEAR
        if near != self.shown:
            self.shown = near
            (self.root.show if near else self.root.hide)()
        if not near:
            return
        self.t += dt
        hour = self.game.world.sky.hour
        night = clamp(smoothstep(19.5, 21.0, hour) + 1.0 - smoothstep(4.0, 5.5, hour), 0.0, 1.0)
        self.dusk = 18.0 < hour < 22.5 or 4.5 < hour < 7.0
        for f in self.frogs:
            f.update(dt, p.x, p.y, night > 0.5)
        careful = (p.crouch > 0.6 or p.swimming) and p.speed < FEN_FIRE["slow"]
        calm = "glow" in p.buffs
        for w in self.wisps:
            w.update(dt, p.x, p.y, night, careful, calm)
        for h in self.herons:
            h.update(dt, p, night > 0.5)
        self._gnats(dt, p, night)

    def _gnats(self, dt, p, night):
        """Each swarm dances over its place; with the ranger near it drifts to his head and whines."""
        out = []
        head = (p.x, p.y, p.z + 1.6)
        closest = 99.0
        busy = 1.0 if self.dusk else (0.45 if night > 0.5 else 0.75)       # thickest at dusk
        repel = "repel" in p.buffs              # (Selene's bog myrtle salve: they keep away from him)
        for sw in self.swarms:
            hx, hy = sw["home"]
            d = math.hypot(head[0] - sw["x"], head[1] - sw["y"])
            if d < 7.0 and math.hypot(head[0] - hx, head[1] - hy) < 14.0 and not repel:
                # (it hangs about him, a little before his face, never in his eyes)
                fx, fy = heading_vec(p.yaw + 35.0 * math.sin(self.t * 0.4 + hx))
                tx, ty, tz = head[0] + fx * 1.3, head[1] + fy * 1.3, head[2] + 0.15
            else:
                tx, ty, tz = hx, hy, max(self.ter.height(hx, hy), cfg.WATER_LEVEL) + 1.0
                h = math.hypot(tx - head[0], ty - head[1])
                if repel and h < 3.5:               # (its place is where he stands: it dances off a little way)
                    ux, uy = ((tx - head[0]) / h, (ty - head[1]) / h) if h > 0.01 else (1.0, 0.0)
                    tx, ty = head[0] + ux * 3.5, head[1] + uy * 3.5
            k = min(1.0, dt * 0.9)
            sw["x"] += (tx - sw["x"]) * k
            sw["y"] += (ty - sw["y"]) * k
            sw["z"] += (tz - sw["z"]) * k
            closest = min(closest, math.hypot(head[0] - sw["x"], head[1] - sw["y"]) + abs(head[2] - sw["z"]) * 0.5)
            ph, sp = sw["ph"], sw["sp"]
            t = self.t
            n = int(GNATS * busy)
            a = np.sin(ph[:GNATS] + t * sp[:GNATS]) * 0.30 + np.sin(ph[:GNATS] * 3.1 + t * sp[:GNATS] * 2.3) * 0.12
            b = np.cos(ph[GNATS:2 * GNATS] + t * sp[GNATS:2 * GNATS]) * 0.35 + np.sin(t * sp[:GNATS] * 1.9) * 0.10
            c = np.sin(ph[2 * GNATS:] + t * sp[2 * GNATS:] * 0.8) * 0.28
            pts = np.stack([sw["x"] + a, sw["y"] + b, sw["z"] + c], axis=1)
            pts[n:] = (0.0, 0.0, -500.0)
            out.append(pts)
        self.gnats.draw(np.concatenate(out))
        self.buzz_t -= dt
        if closest < 1.6 and self.buzz_t <= 0.0 and not repel:
            self.game.sound.play("buzz", 0.9 * (1.0 - closest / 2.0) + 0.2)
            self.buzz_t = 1.4 + (math.sin(self.t * 12.9898) * 0.5 + 0.5) * 1.6
