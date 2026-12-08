"""The swamp in the south-western wood (config.SWAMP; its ground: Terrain.swamp_mask and Terrain.swamp).

Swamp        what stands there: the brown still water with duckweed on it, reed mace at the pools' rims,
             sedge tussocks on the hummocks, dead trees and fallen trunks (Blender, tools/models/swamp.py).
SwampLife    what lives there: frogs that sit at the water's edge and croak (and leap into the water when
             somebody comes), clouds of mosquitoes over the pools that whine about the ranger's ears, and
             at night the fen fire: pale lights that drift low over the water, flicker, go out and kindle
             again elsewhere, and draw back from whoever walks towards them.
The adders of the swamp are creatures like those of the far meadow (animals.Snake; Creatures.spawn_all).
Its soft mud slows the ranger (Player._move: MUD_SLOW) and squelches under his feet (Sound.surface)."""
import math
import random

import numpy as np
from panda3d.core import (BitMask32, Geom, GeomNode, GeomTriangles, GeomVertexData, LVecBase4f, NodePath,
                          OmniBoundingVolume, TransparencyAttrib)

from . import config as cfg
from .mathutil import clamp, heading_to, heading_vec, smoothstep
from .meshgen import Mesh, _format
from .personfile import read_static
from .vegetation import Collider

FROGS = 16
SWARMS = 9
GNATS = 16                  # mosquitoes in a swarm
WISPS = 9
NEAR = 70.0                 # the life of the swamp is lived only while the ranger is this near to it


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

    def update(self, dt, px, py, night):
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
        dx, dy = self.x - px, self.y - py
        d = math.hypot(dx, dy) or 1.0
        if d < 9.0:
            k = (9.0 - d) / 9.0 * 1.6
            wx += dx / d * k
            wy += dy / d * k
            if d < 3.5:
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


class SwampLife:
    def __init__(self, game):
        self.game = game
        self.ter = game.world.terrain
        self.root = game.creature_root.attachNewNode("swamp_life")
        self.root.setShader(game.gfx.shaders.get("object"))
        self.root.setTexture(game.gfx.tex.white)
        rng = random.Random(cfg.WORLD_SEED + 533)
        x0, x1, y0, y1 = bbox(1.2)
        self.edges, self.pools = [], []
        for _ in range(9000):
            x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
            s, _m = self.ter.swamp(x, y)
            if s < 0.6:
                continue
            h = self.ter.height(x, y)
            if -0.06 < h < 0.10:
                self.edges.append((x, y))
            elif h < -0.25:
                self.pools.append((x, y))
        self.edges = self.edges or [cfg.SWAMP["centre"]]
        self.pools = self.pools or self.edges
        frog = read_static("models/frog.glb")
        model = NodePath(frog.to_node("frog")) if frog is not None else None
        self.frogs = [Frog(self, i, model) for i in range(FROGS)]
        self.wisps = [Wisp(self, i) for i in range(WISPS)]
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

    def edge_spot(self, rng):
        return self.edges[rng.randrange(len(self.edges))]

    def water_spot(self, rng):
        return self.pools[rng.randrange(len(self.pools))]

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

    def update(self, dt):
        if dt <= 0.0:
            return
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
        for w in self.wisps:
            w.update(dt, p.x, p.y, night)
        self._gnats(dt, p, night)

    def _gnats(self, dt, p, night):
        """Each swarm dances over its place; with the ranger near it drifts to his head and whines."""
        out = []
        head = (p.x, p.y, p.z + 1.6)
        closest = 99.0
        busy = 1.0 if self.dusk else (0.45 if night > 0.5 else 0.75)       # thickest at dusk
        for sw in self.swarms:
            hx, hy = sw["home"]
            d = math.hypot(head[0] - sw["x"], head[1] - sw["y"])
            if d < 7.0 and math.hypot(head[0] - hx, head[1] - hy) < 14.0:
                # (it hangs about him, a little before his face, never in his eyes)
                fx, fy = heading_vec(p.yaw + 35.0 * math.sin(self.t * 0.4 + hx))
                tx, ty, tz = head[0] + fx * 1.3, head[1] + fy * 1.3, head[2] + 0.15
            else:
                tx, ty, tz = hx, hy, max(self.ter.height(hx, hy), cfg.WATER_LEVEL) + 1.0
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
        if closest < 1.6 and self.buzz_t <= 0.0:
            self.game.sound.play("buzz", 0.9 * (1.0 - closest / 2.0) + 0.2)
            self.buzz_t = 1.4 + (math.sin(self.t * 12.9898) * 0.5 + 0.5) * 1.6
