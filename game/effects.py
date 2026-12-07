"""Small camera facing particles: dust, chips, sparks, splashes, smoke and item glints."""

import math
import numpy as np
from panda3d.core import (BitMask32, ColorBlendAttrib, Geom, GeomNode, GeomTriangles, GeomVertexData,
                          OmniBoundingVolume, TransparencyAttrib)

from . import config as cfg
from .meshgen import _format
from .stats import BLOOD


class _Layer:
    def __init__(self, gfx, shader, additive, capacity=320):
        self.n = capacity
        fmt, dt = _format(False)
        self.data = np.zeros(capacity * 4, dtype=dt)
        uv = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], dtype=np.float32)
        self.data["uv"] = np.tile(uv, (capacity, 1))
        self.data["nrm"] = (0.0, 0.0, 1.0)
        self.vdata = GeomVertexData("particles", fmt, Geom.UHDynamic)
        self.vdata.uncleanSetNumRows(capacity * 4)
        prim = GeomTriangles(Geom.UHStatic)
        base = np.arange(capacity, dtype=np.uint16) * 4
        idx = np.stack([base, base + 1, base + 2, base, base + 2, base + 3], axis=1).reshape(-1)
        prim.setIndexType(Geom.NTUint16)
        arr = prim.modifyVertices()
        arr.uncleanSetNumRows(len(idx))
        arr.modifyHandle().copyDataFrom(idx.astype(np.uint16).tobytes())
        geom = Geom(self.vdata)
        geom.addPrimitive(prim)
        node = GeomNode("particles")
        node.addGeom(geom)
        node.setBounds(OmniBoundingVolume())
        node.setFinal(True)
        self.np = gfx.render.attachNewNode(node)
        self.np.setShader(gfx.shaders.get(shader))
        self.np.setTexture(gfx.tex.dot)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        if additive:
            self.np.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                                    ColorBlendAttrib.OOne))
        self.np.setDepthWrite(False)
        self.np.setTwoSided(True)
        self.np.setBin("fixed", 30 if additive else 25)
        self.np.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.pos = np.zeros((capacity, 3), dtype=np.float32)
        self.vel = np.zeros((capacity, 3), dtype=np.float32)
        self.col = np.zeros((capacity, 4), dtype=np.float32)
        self.size = np.zeros(capacity, dtype=np.float32)
        self.grow = np.zeros(capacity, dtype=np.float32)
        self.life = np.zeros(capacity, dtype=np.float32)
        self.span = np.ones(capacity, dtype=np.float32)
        self.grav = np.zeros(capacity, dtype=np.float32)
        self.drag = np.zeros(capacity, dtype=np.float32)
        self.cursor = 0
        self.dirty = True
        self.upload()

    def spawn(self, pos, vel, size, color, life, grav=0.0, drag=0.0, grow=0.0):
        i = self.cursor
        self.cursor = (i + 1) % self.n
        self.pos[i] = pos
        self.vel[i] = vel
        self.col[i] = color
        self.size[i] = size
        self.grow[i] = grow
        self.life[i] = life
        self.span[i] = max(life, 1e-3)
        self.grav[i] = grav
        self.drag[i] = drag

    def spawn_many(self, pos, vel, size, color, life, grav=0.0, drag=0.0, grow=0.0):
        """Many at once (numpy arrays, or one value for all): the stars of a firework."""
        k = min(len(pos), self.n)
        if k <= 0:
            return
        idx = (self.cursor + np.arange(k)) % self.n
        self.cursor = (self.cursor + k) % self.n

        def first(v):
            return v[:k] if np.ndim(v) and len(v) == len(pos) else v
        self.pos[idx] = pos[:k]
        self.vel[idx] = first(vel)
        self.col[idx] = color[:k] if np.ndim(color) == 2 else color
        self.size[idx] = first(size)
        self.grow[idx] = first(grow)
        lf = first(life)
        self.life[idx] = lf
        self.span[idx] = np.maximum(lf, 1e-3)
        self.grav[idx] = first(grav)
        self.drag[idx] = first(drag)

    def update(self, dt, right, up):
        alive = self.life > 0.0
        if not alive.any():
            if self.dirty:
                self.data["pos"] = 0.0
                self.upload()
                self.dirty = False
            return
        self.dirty = True
        self.vel[:, 2] -= self.grav * dt
        self.vel *= (1.0 - np.clip(self.drag * dt, 0.0, 1.0))[:, None]
        self.pos += self.vel * dt
        self.size += self.grow * dt
        t = np.clip(self.life / self.span, 0.0, 1.0)
        size = np.where(alive, self.size, 0.0)
        r = right[None, :] * size[:, None]
        u = up[None, :] * size[:, None]
        p = self.pos
        quad = np.stack([p - r - u, p + r - u, p + r + u, p - r + u], axis=1).reshape(-1, 3)
        self.data["pos"] = quad
        col = self.col.copy()
        col[:, 3] *= np.minimum(t * 2.5, 1.0)             # fade out in the last 40 %
        c8 = np.clip(col * 255.0 + 0.5, 0, 255).astype(np.uint8)
        self.data["col"] = np.repeat(c8, 4, axis=0)
        self.upload()
        self.life -= dt

    def upload(self):
        self.vdata.modifyArrayHandle(0).copyDataFrom(self.data.tobytes())


class _Stains:
    """Stains on the ground: flat round patches that lie where they fell, dry and fade."""

    def __init__(self, gfx, capacity):
        self.n = capacity
        fmt, dt = _format(False)
        self.data = np.zeros(capacity * 4, dtype=dt)
        uv = np.array([(0, 0), (1, 0), (1, 1), (0, 1)], dtype=np.float32)
        self.data["uv"] = np.tile(uv, (capacity, 1))
        self.data["nrm"] = (0.0, 0.0, 1.0)
        self.vdata = GeomVertexData("stains", fmt, Geom.UHDynamic)
        self.vdata.uncleanSetNumRows(capacity * 4)
        prim = GeomTriangles(Geom.UHStatic)
        base = np.arange(capacity, dtype=np.uint16) * 4
        idx = np.stack([base, base + 1, base + 2, base, base + 2, base + 3], axis=1).reshape(-1)
        prim.setIndexType(Geom.NTUint16)
        arr = prim.modifyVertices()
        arr.uncleanSetNumRows(len(idx))
        arr.modifyHandle().copyDataFrom(idx.astype(np.uint16).tobytes())
        geom = Geom(self.vdata)
        geom.addPrimitive(prim)
        node = GeomNode("stains")
        node.addGeom(geom)
        node.setBounds(OmniBoundingVolume())
        node.setFinal(True)
        self.np = gfx.render.attachNewNode(node)
        self.np.setShader(gfx.shaders.get("sprite"))
        self.np.setTexture(gfx.tex.dot)
        self.np.setTransparency(TransparencyAttrib.MAlpha)
        self.np.setDepthWrite(False)
        self.np.setDepthOffset(2)
        self.np.setTwoSided(True)
        self.np.setBin("fixed", 12)
        self.np.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.quad = np.zeros((capacity, 4, 3), dtype=np.float32)
        self.col = np.zeros((capacity, 4), dtype=np.float32)
        self.life = np.zeros(capacity, dtype=np.float32)
        self.cursor = 0
        self.count = 0                  # how many are to be seen
        self.tick = 0.0
        self.dirty = True
        self.np.hide()

    def add(self, pos, normal, size, color):
        """A stain at a place on the ground, lying in the plane whose normal is given."""
        n = np.asarray(normal, dtype=np.float32)
        n = n / max(float(np.linalg.norm(n)), 1e-6)
        a = np.cross(n, (0.0, 1.0, 0.0) if abs(n[1]) < 0.9 else (1.0, 0.0, 0.0)).astype(np.float32)
        a = a / max(float(np.linalg.norm(a)), 1e-6)
        b = np.cross(n, a).astype(np.float32)
        p = np.asarray(pos, dtype=np.float32) + n * 0.025
        i = self.cursor
        self.cursor = (i + 1) % self.n
        self.quad[i] = (p - a * size - b * size, p + a * size - b * size, p + a * size + b * size, p - a * size + b * size)
        self.col[i] = color
        self.life[i] = BLOOD["seconds"]
        self.dirty = True

    def update(self, dt):
        if not self.dirty and self.count == 0:
            return
        self.life -= dt
        self.tick -= dt
        if not self.dirty and self.tick > 0.0:
            return
        self.tick = 1.0                 # (they fade slowly: once a second is often enough)
        alive = self.life > 0.0
        self.count = int(alive.sum())
        if self.count == 0:
            self.np.hide()
            self.dirty = False
            return
        self.np.show()
        self.data["pos"] = np.where(alive[:, None, None], self.quad, 0.0).reshape(-1, 3)
        col = self.col.copy()
        col[:, 3] *= np.clip(self.life / (BLOOD["seconds"] * 0.35), 0.0, 1.0)      # (fading over the last third)
        col[:, :3] *= (0.55 + 0.45 * np.clip(self.life / BLOOD["seconds"], 0.0, 1.0))[:, None]   # it dries dark
        c8 = np.clip(col * 255.0 + 0.5, 0, 255).astype(np.uint8)
        self.data["col"] = np.repeat(c8, 4, axis=0)
        self.vdata.modifyArrayHandle(0).copyDataFrom(self.data.tobytes())
        self.dirty = False

    def clear(self):
        self.life[:] = 0.0
        self.count = 0
        self.dirty = True
        self.tick = 0.0


class Effects:
    def __init__(self, gfx):
        self.gfx = gfx
        self.soft = _Layer(gfx, "sprite", False)
        self.glow = _Layer(gfx, "sprite_glow", True, 256)
        self.sky = _Layer(gfx, "sprite_glow", True, 3200)     # fireworks: their own, so they take no sparks away
        self.stains = _Stains(gfx, BLOOD["stains"])
        self.rng = np.random.default_rng(99)
        self.daylight = 1.0             # 0 night .. 1 day (pale smoke would shine in the dark otherwise)

    def update(self, dt, camera):
        q = camera.getQuat(self.gfx.render)
        r = q.getRight()
        u = q.getUp()
        right = np.array([r[0], r[1], r[2]], dtype=np.float32)
        up = np.array([u[0], u[1], u[2]], dtype=np.float32)
        self.soft.update(dt, right, up)
        self.glow.update(dt, right, up)
        self.sky.update(dt, right, up)
        self.stains.update(dt)

    def clear(self):
        self.soft.life[:] = 0.0
        self.glow.life[:] = 0.0
        self.sky.life[:] = 0.0
        self.stains.clear()

    def stain(self, pos, normal=(0.0, 0.0, 1.0), size=0.08):
        """Blood on the ground."""
        rng = self.rng
        r = rng.uniform(0.50, 0.64)
        self.stains.add(pos, normal, size * rng.uniform(0.75, 1.3), (r, 0.02, 0.02, rng.uniform(0.88, 1.0)))

    # ------------------------------------------------------------------ presets
    def burst(self, kind, pos, direction=(0.0, 0.0, 1.0), scale=1.0):
        rng = self.rng
        p = np.array(pos, dtype=np.float32)
        d = np.array(direction, dtype=np.float32)
        if kind == "dust":
            for _ in range(7):
                v = rng.normal(0, 0.5, 3) + d * 0.6 + (0, 0, 0.7)
                g = rng.uniform(0.5, 0.65)
                self.soft.spawn(p, v, 0.07 * scale, (g, g * 0.9, g * 0.72, 0.55), rng.uniform(0.5, 0.9), 0.6, 2.0, 0.35)
        elif kind == "wood":
            for _ in range(9):
                v = rng.normal(0, 1.2, 3) + d * 1.6 + (0, 0, 1.2)
                self.soft.spawn(p, v, rng.uniform(0.012, 0.028) * scale, (0.62, 0.46, 0.28, 1.0),
                                rng.uniform(0.35, 0.7), 9.0, 0.5)
        elif kind == "spark":
            for _ in range(12):
                v = rng.normal(0, 1.8, 3) + d * 2.2 + (0, 0, 1.0)
                self.glow.spawn(p, v, rng.uniform(0.012, 0.024) * scale, (1.0, 0.85, 0.45, 1.0),
                                rng.uniform(0.15, 0.4), 8.0, 1.0)
            self.soft.spawn(p, d * 0.3, 0.05 * scale, (0.7, 0.7, 0.7, 0.4), 0.4, 0.0, 2.0, 0.3)
        elif kind == "blood":
            # a spray of drops, a few heavy ones among them, and a thin red haze where it struck
            for _ in range(int(12 * min(scale, 1.5)) + 2):
                v = rng.normal(0, 0.9, 3) + d * 1.4 + (0, 0, 0.9)
                self.soft.spawn(p, v, rng.uniform(0.012, 0.03) * scale, (0.47, 0.03, 0.03, 0.95),
                                rng.uniform(0.35, 0.7), 9.0, 0.5)
            for _ in range(3):
                v = rng.normal(0, 0.5, 3) + d * 0.8 + (0, 0, 1.3)
                self.soft.spawn(p, v, rng.uniform(0.03, 0.045) * scale, (0.40, 0.02, 0.02, 0.95),
                                rng.uniform(0.5, 0.8), 9.0, 0.3)
            self.soft.spawn(p, d * 0.4, 0.07 * scale, (0.50, 0.04, 0.04, 0.35), 0.35, 0.0, 2.0, 0.35)
        elif kind == "drip":
            # a wound that bleeds: a drop or two falling
            for _ in range(2):
                v = rng.normal(0, 0.15, 3) + (0, 0, -0.2)
                self.soft.spawn(p, v, rng.uniform(0.012, 0.022) * scale, (0.45, 0.03, 0.03, 0.95),
                                rng.uniform(0.35, 0.6), 9.0, 0.2)
        elif kind == "splash":
            for _ in range(12):
                v = rng.normal(0, 0.7, 3) + (0, 0, rng.uniform(1.5, 3.2))
                self.soft.spawn(p, v, rng.uniform(0.02, 0.045) * scale, (0.85, 0.92, 0.95, 0.8),
                                rng.uniform(0.4, 0.8), 9.0, 0.3)
            self.soft.spawn(p, (0, 0, 0.2), 0.12 * scale, (0.9, 0.95, 0.97, 0.5), 0.6, 0.0, 0.0, 0.8)
        elif kind == "spray":
            # where falling water strikes: drops that leap up, and a thin white haze that drifts off
            for _ in range(3):
                v = rng.normal(0, 0.55, 3) + (0, 0, rng.uniform(0.9, 2.3))
                self.soft.spawn(p, v, rng.uniform(0.03, 0.07) * scale, (0.92, 0.96, 0.98, 0.55),
                                rng.uniform(0.4, 0.8), 6.0, 0.6, 0.25)
            self.soft.spawn(p, (rng.normal(0, 0.2), rng.normal(0, 0.2), 0.45), 0.24 * scale,
                            (0.90, 0.94, 0.96, 0.15), rng.uniform(1.2, 2.0), -0.05, 0.3, 0.5)
        elif kind == "puff":
            for _ in range(5):
                v = rng.normal(0, 0.35, 3) + (0, 0, 0.3)
                self.soft.spawn(p, v, 0.10 * scale, (0.8, 0.8, 0.78, 0.4), rng.uniform(0.5, 0.9), 0.0, 1.5, 0.3)
        elif kind == "fur":
            for _ in range(6):
                v = rng.normal(0, 0.7, 3) + d * 0.8 + (0, 0, 0.8)
                self.soft.spawn(p, v, rng.uniform(0.012, 0.022) * scale, (0.6, 0.5, 0.4, 0.9),
                                rng.uniform(0.4, 0.8), 3.0, 2.0)

    def explosion(self, pos):
        """A bomb bursts: a flash, a ball of fire, sparks and clods flying, and a cloud of dark smoke that
        rises and spreads slowly."""
        rng = self.rng
        p = np.array(pos, dtype=np.float32)
        self.glow.spawn(p, (0, 0, 0), 2.4, (1.0, 0.85, 0.55, 1.0), 0.12, 0.0, 0.0, 6.0)        # the flash
        for _ in range(14):                                                                     # the fireball
            v = rng.normal(0, 2.2, 3) + (0, 0, 1.6)
            self.glow.spawn(p + rng.normal(0, 0.2, 3), v, rng.uniform(0.35, 0.6), (1.0, rng.uniform(0.45, 0.7), 0.15, 0.9),
                            rng.uniform(0.18, 0.40), -0.5, 3.0, 1.6)
        for _ in range(40):                                                                     # sparks
            v = rng.normal(0, 5.0, 3) + (0, 0, 3.0)
            self.glow.spawn(p, v, rng.uniform(0.012, 0.03), (1.0, 0.8, 0.4, 1.0), rng.uniform(0.4, 1.1), 7.0, 0.8)
        for _ in range(26):                                                                     # earth and stones
            v = rng.normal(0, 3.2, 3) + (0, 0, rng.uniform(3.0, 7.0))
            g = rng.uniform(0.18, 0.32)
            self.soft.spawn(p, v, rng.uniform(0.02, 0.06), (g, g * 0.88, g * 0.72, 1.0), rng.uniform(0.8, 1.6), 9.0, 0.3)
        dark = 0.34 + 0.66 * self.daylight
        for _ in range(22):                                                                     # the smoke
            v = rng.normal(0, 1.1, 3) + (0, 0, rng.uniform(0.6, 1.8))
            g = rng.uniform(0.16, 0.30) * dark
            self.soft.spawn(p + rng.normal(0, 0.4, 3), v, rng.uniform(0.35, 0.7), (g, g, g * 0.95, 0.55),
                            rng.uniform(3.0, 6.0), -0.08, 0.9, 0.45)
        for _ in range(10):                                                                     # dust round the foot
            a = rng.uniform(0.0, math.tau)
            v = (math.cos(a) * rng.uniform(2.0, 4.0), math.sin(a) * rng.uniform(2.0, 4.0), rng.uniform(0.2, 0.6))
            g = rng.uniform(0.45, 0.58) * dark
            self.soft.spawn(p, v, rng.uniform(0.25, 0.45), (g, g * 0.92, g * 0.78, 0.40), rng.uniform(1.5, 2.8), 0.0, 1.6, 0.5)

    def smoke(self, pos):
        rng = self.rng
        v = (rng.normal(0, 0.08) + 0.12, rng.normal(0, 0.08) + 0.06, rng.uniform(0.7, 1.0))
        g = rng.uniform(0.32, 0.42)
        self.soft.spawn(pos, v, 0.10, (g, g, g, 0.30), rng.uniform(2.4, 3.4), -0.05, 0.25, 0.20)

    def steam(self, pos):
        """A little steam off a simmering pot: white, thin, quick to rise and gone soon."""
        rng = self.rng
        for _ in range(2):
            a, r = rng.uniform(0.0, math.tau), rng.uniform(0.0, 0.10)
            p = (pos[0] + math.cos(a) * r, pos[1] + math.sin(a) * r, pos[2])
            v = (rng.normal(0, 0.04) + 0.03, rng.normal(0, 0.04) + 0.02, rng.uniform(0.30, 0.50))
            g = rng.uniform(0.86, 0.96) * (0.34 + 0.66 * self.daylight)
            self.soft.spawn(p, v, rng.uniform(0.05, 0.08), (g, g, g, 0.26), rng.uniform(1.0, 1.7), -0.03, 0.5, 0.25)

    def vent_steam(self, pos, size=1.0):
        """Steam out of a vent in hot rock: a thick white plume that rises, spreads and drifts off."""
        rng = self.rng
        g0 = 0.34 + 0.66 * self.daylight
        for _ in range(1):
            a, r = rng.uniform(0.0, math.tau), rng.uniform(0.0, 0.12 * size)
            p = (pos[0] + math.cos(a) * r, pos[1] + math.sin(a) * r, pos[2])
            v = (rng.normal(0, 0.10) + 0.10, rng.normal(0, 0.10) + 0.05, rng.uniform(0.9, 1.5) * size)
            g = rng.uniform(0.84, 0.95) * g0
            self.soft.spawn(p, v, rng.uniform(0.18, 0.28) * size, (g, g, g * 0.98, 0.34), rng.uniform(2.6, 3.8),
                            -0.05, 0.35, 0.40 * size)

    def pipe_smoke(self, pos, push=(0.0, 0.0, 0.0), n=3, size=0.05):
        """Tobacco smoke: pale, slow, and it hangs in the air for a while."""
        rng = self.rng
        for _ in range(n):
            v = (push[0] + rng.normal(0, 0.05), push[1] + rng.normal(0, 0.05), push[2] + rng.uniform(0.14, 0.30))
            g = rng.uniform(0.74, 0.86) * (0.34 + 0.66 * self.daylight)
            self.soft.spawn(pos, v, size * rng.uniform(0.8, 1.3), (g, g, g, 0.40), rng.uniform(2.8, 4.2), -0.02, 0.6, 0.16)

    def ember(self, pos):
        rng = self.rng
        p = (pos[0] + rng.normal(0, 0.12), pos[1] + rng.normal(0, 0.12), pos[2])
        v = (rng.normal(0, 0.25), rng.normal(0, 0.25), rng.uniform(0.8, 1.8))
        self.glow.spawn(p, v, rng.uniform(0.008, 0.016), (1.0, 0.55, 0.15, 1.0), rng.uniform(0.6, 1.3), -0.4, 0.6)

    def glint(self, pos, strength=1.0):
        """A one-frame soft glow that marks something worth picking up."""
        self.glow.spawn(pos, (0, 0, 0), 0.11, (1.0, 0.86, 0.5, 0.20 * strength), 0.034)
