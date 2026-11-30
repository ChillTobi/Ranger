"""Plants of the lake: water lilies that float in the shallow bays, and long water weeds that grow
from its bed and sway (seen through the water from the shore, and all around him by a diver).
The reeds along the shore are part of the grass (vegetation.py)."""
import math

import numpy as np
from panda3d.core import BitMask32, LODNode, TransparencyAttrib

from . import config as cfg
from .mathutil import normalize_rows
from .meshgen import Mesh
from .texgen import GRASS_CELLS, atlas_rect
from .vegetation import GRASS_ALPHA_HEIGHT

LILY = dict(clusters=12, pads=(9, 22), spread=2.1, depth=(0.30, 1.9), flowers=0.2)
WEED = dict(spacing=0.8, depth=(0.75, 4.8), height=(0.8, 2.3), share=0.8, patch=-0.04)


class WaterPlants:
    def __init__(self, gfx, terrain, parent, vegetation):
        self.gfx = gfx
        self.terrain = terrain
        self.rng = np.random.default_rng(cfg.WORLD_SEED + 91)
        self.pads = []                      # (x, y, radius) of every lily pad
        self.weeds = 0
        self._lilies(parent)
        self._weeds(vegetation)

    # ------------------------------------------------------------------ water lilies
    def _lilies(self, parent):
        ter = self.terrain
        rng = self.rng
        lx, ly = cfg.LAKE_CENTER
        mx, my = ter.river["mouth"]
        wl = cfg.WATER_LEVEL
        mesh = Mesh()
        d0, d1 = LILY["depth"]
        for k in range(LILY["clusters"]):
            a = (k + rng.uniform(-0.3, 0.3)) * math.tau / LILY["clusters"]
            # from the middle of the lake outwards, to where the water is knee deep
            r = 4.0
            while r < 90.0 and wl - ter.height(lx + math.cos(a) * r, ly + math.sin(a) * r) > 0.95:
                r += 0.5
            cx, cy = lx + math.cos(a) * r, ly + math.sin(a) * r
            if math.hypot(cx - mx, cy - my) < 8.0:
                continue                    # not where the river runs in
            for _ in range(int(rng.integers(*LILY["pads"]))):
                x = cx + rng.normal(0, LILY["spread"])
                y = cy + rng.normal(0, LILY["spread"])
                rad = rng.uniform(0.17, 0.34)
                depth = wl - ter.height(x, y)
                if not d0 < depth < d1 or any(math.hypot(x - px, y - py) < rad + pr + 0.03 for px, py, pr in self.pads):
                    continue
                self.pads.append((x, y, rad))
                self._pad(mesh, x, y, rad)
                if rng.random() < LILY["flowers"]:
                    fa = rng.random() * math.tau
                    self._flower(mesh, x + math.cos(fa) * rad * 1.05, y + math.sin(fa) * rad * 1.05)
        node = parent.attachNewNode(mesh.to_node("water_lilies"))
        node.setShader(self.gfx.shaders.get("object"))
        node.setTexture(self.gfx.tex.white)
        node.setTwoSided(True)
        node.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.lily_node = node

    def _pad(self, mesh, x, y, rad):
        rng = self.rng
        z = cfg.WATER_LEVEL + 0.014
        a0 = rng.random() * math.tau
        g = rng.uniform(0.85, 1.15)
        mid = (0.16 * g, 0.36 * g, 0.13 * g, 1.0)
        rim = (0.21 * g, 0.44 * g, 0.15 * g, 1.0)
        n = 11
        pos = [(x, y, z + 0.004)]
        col = [mid]
        for i in range(n):
            a = a0 + 0.26 + (math.tau - 0.52) * i / (n - 1)        # a pad has a notch
            rr = rad * (1.0 + 0.05 * math.sin(a * 3.0 + a0))
            pos.append((x + math.cos(a) * rr, y + math.sin(a) * rr, z))
            col.append(rim)
        tri = [(0, i, i + 1) for i in range(1, n)]
        nrm = np.zeros((len(pos), 3), dtype=np.float32)
        nrm[:, 2] = 1.0
        mesh.add(np.array(pos, dtype=np.float32), nrm, np.zeros((len(pos), 2), dtype=np.float32),
                 np.array(tri, dtype=np.uint32), np.array(col, dtype=np.float32))

    def _flower(self, mesh, x, y):
        rng = self.rng
        z = cfg.WATER_LEVEL + 0.03
        petal = (0.97, 0.96, 0.90, 1.0) if rng.random() < 0.65 else (0.96, 0.72, 0.80, 1.0)
        pos, col, tri = [], [], []
        a0 = rng.random() * math.tau
        for ring, (count, length, lift) in enumerate(((8, 0.105, 0.035), (6, 0.075, 0.075))):
            for i in range(count):
                a = a0 + ring * 0.4 + i * math.tau / count
                ca, sa = math.cos(a), math.sin(a)
                base = len(pos)
                w = length * 0.34
                pos.append((x + ca * 0.012, y + sa * 0.012, z))
                pos.append((x + ca * length * 0.55 - sa * w, y + sa * length * 0.55 + ca * w, z + lift * 0.6))
                pos.append((x + ca * length, y + sa * length, z + lift))
                pos.append((x + ca * length * 0.55 + sa * w, y + sa * length * 0.55 - ca * w, z + lift * 0.6))
                col.extend([petal] * 4)
                tri.append((base, base + 1, base + 2))
                tri.append((base, base + 2, base + 3))
        base = len(pos)
        pos.append((x, y, z + 0.07))
        col.append((0.98, 0.80, 0.18, 1.0))
        for i in range(6):
            a = i * math.tau / 6.0
            pos.append((x + math.cos(a) * 0.026, y + math.sin(a) * 0.026, z + 0.055))
            col.append((0.95, 0.70, 0.12, 1.0))
        for i in range(6):
            tri.append((base, base + 1 + i, base + 1 + (i + 1) % 6))
        nrm = np.zeros((len(pos), 3), dtype=np.float32)
        nrm[:, 2] = 1.0
        mesh.add(np.array(pos, dtype=np.float32), nrm, np.zeros((len(pos), 2), dtype=np.float32),
                 np.array(tri, dtype=np.uint32), np.array(col, dtype=np.float32))

    # ------------------------------------------------------------------ water weeds
    def _weeds(self, veg):
        """Long blades that grow from the bed of the lake in patches. They are drawn like the grass
        (and with it: the grass setting holds for them too)."""
        ter = self.terrain
        rng = self.rng
        lx, ly = cfg.LAKE_CENTER
        wl = cfg.WATER_LEVEL
        sp = WEED["spacing"]
        nx, ny = int(150.0 / sp), int(130.0 / sp)
        gx, gy = np.meshgrid(np.arange(nx), np.arange(ny))
        x = (lx - 75.0 + (gx + rng.random((ny, nx))) * sp).reshape(-1)
        y = (ly - 65.0 + (gy + rng.random((ny, nx))) * sp).reshape(-1)
        h = ter.heights(x, y)
        depth = wl - h
        patch = ter.noise.fbm(x / 7.0 + 51.0, y / 7.0 - 23.0, 2)
        keep = ((depth > WEED["depth"][0]) & (depth < WEED["depth"][1]) & (patch > WEED["patch"])
                & (rng.random(len(x)) < WEED["share"]) & ~ter.river_mask(x, y))
        x, y, h, depth = x[keep], y[keep], h[keep], depth[keep]
        m = len(x)
        self.weeds = m
        if not m or not hasattr(veg, "grass_root"):
            return
        height = np.minimum(rng.uniform(WEED["height"][0], WEED["height"][1], m), depth - 0.28)
        width = rng.uniform(0.45, 0.85, m)
        yaw = rng.random(m) * math.pi
        tone = rng.uniform(0.75, 1.05, m)
        tint = np.stack([tone * 0.62, tone * 0.80, tone * 0.50], axis=1)
        rects = {k: atlas_rect(GRASS_CELLS, k, 0.006) for k in ("grass", "grass2")}
        rect = np.array([rects["grass"], rects["grass2"]])[rng.integers(0, 2, m)]
        nrm = normalize_rows(ter.normals(x, y) * 0.5 + np.array([0.0, 0.0, 0.5]))
        pos = np.zeros((m, 2, 4, 3))
        for q in range(2):
            a = yaw + q * (math.pi * 0.5 + 0.3)
            dx = np.cos(a) * width * 0.5
            dy = np.sin(a) * width * 0.5
            lean_x = rng.normal(0, 0.10, m) * height
            lean_y = rng.normal(0, 0.10, m) * height
            pos[:, q, 0] = np.stack([x - dx, y - dy, h - 0.05], axis=1)
            pos[:, q, 1] = np.stack([x + dx, y + dy, h - 0.05], axis=1)
            pos[:, q, 2] = np.stack([x + dx + lean_x, y + dy + lean_y, h + height], axis=1)
            pos[:, q, 3] = np.stack([x - dx + lean_x, y - dy + lean_y, h + height], axis=1)
        uv = np.zeros((m, 2, 4, 2))
        uv[:, :, 0, 0] = rect[:, None, 0]
        uv[:, :, 0, 1] = rect[:, None, 1]
        uv[:, :, 1, 0] = rect[:, None, 2]
        uv[:, :, 1, 1] = rect[:, None, 1]
        uv[:, :, 2, 0] = rect[:, None, 2]
        uv[:, :, 2, 1] = rect[:, None, 3]
        uv[:, :, 3, 0] = rect[:, None, 0]
        uv[:, :, 3, 1] = rect[:, None, 3]
        col = np.ones((m, 2, 4, 4))
        col[:, :, :, :3] = tint[:, None, None, :]
        col[:, :, 0:2, :3] *= 0.8
        col[:, :, 0:2, 3] = 0.0
        col[:, :, 2:4, 3] = (height / GRASS_ALPHA_HEIGHT)[:, None, None]
        nr = np.broadcast_to(nrm[:, None, None, :], (m, 2, 4, 3))
        # four pieces, so that only the weeds near the ranger are drawn
        part = (x > lx).astype(int) + 2 * (y > ly).astype(int)
        for k in range(4):
            sel = np.nonzero(part == k)[0]
            if not len(sel):
                continue
            base = np.arange(len(sel) * 2) * 4
            tri = np.concatenate([np.stack([base, base + 1, base + 2], axis=1),
                                  np.stack([base, base + 2, base + 3], axis=1)])
            mesh = Mesh()
            mesh.add(pos[sel].reshape(-1, 3), nr[sel].reshape(-1, 3), uv[sel].reshape(-1, 2), tri,
                     col[sel].reshape(-1, 4))
            cx, cy, cz = float(x[sel].mean()), float(y[sel].mean()), float(h[sel].mean())
            lod = LODNode("weeds_%d" % k)
            lod_np = veg.grass_root.attachNewNode(lod)
            lod_np.setPos(cx, cy, cz)
            geom = lod_np.attachNewNode(mesh.to_node("w"))
            geom.setPos(-cx, -cy, -cz)
            geom.setTransparency(TransparencyAttrib.MMultisample)
            lod.addSwitch(110.0, 0.0)
        # (they keep their own switch distance: the pieces are large)
