"""The wooden bridge that carries the trail beyond the far meadow over the great river: planks on three
beams, pairs of posts in the water under them, and a rail on either side. Where it stands is worked out
with the land (terrain.py: `Terrain.bridge`)."""
import math

import numpy as np
from panda3d.core import BitMask32

from . import config as cfg
from .mathutil import mat_chain, mat_rot_y, mat_rot_z, mat_translate
from .meshgen import Mesh, box, cylinder
from .vegetation import Collider

DECK = 0.32         # how thick the deck is (planks and beams)
ARCH = 0.30         # how much higher its middle lies than a straight line between its ends
PIERS = 6.0         # metres between two pairs of posts


class Bridge:
    """For the collision code it is something solid like the ice bridge: it carries whoever walks on
    it, and whoever swims under it has room over his head. The rails are colliders of their own."""
    keeps_animals_out = False

    def __init__(self, gfx, terrain, parent):
        b = terrain.bridge
        self.ter = terrain
        self.cx, self.cy = b["x"], b["y"]
        self.ax, self.ay = b["dir"]
        self.s0, self.s1 = b["s0"], b["s1"]
        self.z0, self.z1 = b["z0"], b["z1"]
        self.water, self.bed = b["water"], b["bed"]
        self.half_w = cfg.BRIDGE["width"] * 0.5
        self.reach = max(-self.s0, self.s1) + 3.0
        self.colliders = []
        mesh = self._build()
        node = parent.attachNewNode(mesh.to_node("bridge"))
        node.setShader(gfx.shaders.get("object"))
        node.setTexture(gfx.tex.wood)
        node.hide(BitMask32(cfg.MASK_REFLECT))
        self.node = node

    # ------------------------------------------------------------------ shape
    def local(self, x, y):
        """(along the bridge from the crossing, in the trail's direction; across it, to the left)."""
        dx, dy = x - self.cx, y - self.cy
        return dx * self.ax + dy * self.ay, -dx * self.ay + dy * self.ax

    def world(self, s, t):
        return self.cx + self.ax * s - self.ay * t, self.cy + self.ay * s + self.ax * t

    def top(self, s):
        """The height of the deck at s metres along it."""
        u = (2.0 * s - self.s0 - self.s1) / (self.s1 - self.s0)
        return self.z0 + (self.z1 - self.z0) * (s - self.s0) / (self.s1 - self.s0) + ARCH * (1.0 - u * u)

    # ------------------------------------------------------------------ collision
    def solids(self, x, y):
        s, t = self.local(x, y)
        if s < self.s0 or s > self.s1 or abs(t) > self.half_w:
            return ()
        z = self.top(s)
        return ((z - DECK, z),)

    def support(self, x, y, feet, step):
        for z0, z1 in self.solids(x, y):
            if z1 <= feet + step:
                return z1
        return None

    def ceiling(self, x, y, feet, height):
        for z0, z1 in self.solids(x, y):
            if feet + 0.5 < z0 < feet + height + 0.05:
                return z0
        return None

    def resolve(self, ox, oy, nx, ny, feet, radius, height, step):
        for z0, z1 in self.solids(nx, ny):
            if z1 > feet + step and z0 < feet + height:
                return ox, oy                           # into the deck from the side: no further
        return nx, ny

    # ------------------------------------------------------------------ the wood
    def _build(self):
        rng = np.random.default_rng(cfg.WORLD_SEED + 181)
        turn = math.degrees(math.atan2(self.ay, self.ax))
        frame = mat_chain(mat_translate(self.cx, self.cy, 0.0), mat_rot_z(turn))
        m = Mesh()
        hw = self.half_w

        def piece(mesh, s, t, z, pitch=0.0):
            m.add_mesh(mesh.transform(mat_chain(frame, mat_translate(s, t, z), mat_rot_y(pitch))))

        # planks across the deck, each a little different
        s = self.s0
        while s < self.s1 - 0.05:
            w = rng.uniform(0.24, 0.30)
            mid = min(s + w * 0.5, self.s1 - w * 0.5)
            tone = rng.uniform(0.78, 1.0)
            col = (0.98 * tone, 0.88 * tone, 0.74 * tone, 1.0)
            pk = box(w - 0.025, hw * 2.0 + rng.uniform(0.0, 0.16), 0.07, color=col, uv_scale=0.6)
            pitch = -math.degrees(math.atan((self.top(mid + 0.1) - self.top(mid - 0.1)) / 0.2))
            piece(pk, mid, rng.uniform(-0.05, 0.05), self.top(mid) - 0.035, pitch)
            s += w
        # three beams along it, in pieces that follow the arch
        n = int((self.s1 - self.s0) / 1.5) + 1
        edges = np.linspace(self.s0, self.s1, n + 1)
        for t in (-hw + 0.25, 0.0, hw - 0.25):
            for a, b in zip(edges[:-1], edges[1:]):
                mid = (a + b) * 0.5
                pitch = -math.degrees(math.atan((self.top(b) - self.top(a)) / (b - a)))
                piece(box(b - a + 0.04, 0.20, DECK - 0.07, color=(0.72, 0.62, 0.50, 1.0), uv_scale=0.5),
                      mid, t, self.top(mid) - 0.07 - (DECK - 0.07) * 0.5, pitch)
        # pairs of posts in the water and on the banks, with a cross beam under the deck
        spots = [0.0]
        k = 1
        while PIERS * k < min(-self.s0, self.s1) - 1.0:
            spots += [PIERS * k, -PIERS * k]
            k += 1
        dark = (0.62, 0.53, 0.43, 1.0)
        for sp in spots:
            under = self.top(sp) - DECK
            for t in (-hw + 0.12, hw - 0.12):
                x, y = self.world(sp, t)
                foot = min(self.ter.height(x, y), self.water) - 0.6
                post = cylinder(0.15, 0.14, under - foot, segs=8, cap_bottom=False, cap_top=True, color=dark)
                piece(post, sp, t, foot)
                self.colliders.append(Collider(x, y, 0.17, foot, under, "post"))
            piece(box(0.18, hw * 2.0 + 0.3, 0.22, color=dark, uv_scale=0.5), sp, 0.0, under - 0.11)
        # the rails: a post every two metres or so, a rail on top, and colliders along them
        n = max(2, int(round((self.s1 - self.s0 - 0.6) / 2.0)))
        rail_at = np.linspace(self.s0 + 0.3, self.s1 - 0.3, n + 1)
        rail = cfg.BRIDGE["rail"]
        for side in (-1.0, 1.0):
            t = side * (hw - 0.07)
            for sp in rail_at:
                piece(box(0.11, 0.11, rail + 0.04, color=dark, uv_scale=0.5), sp, t, self.top(sp) + rail * 0.5)
            for a, b in zip(rail_at[:-1], rail_at[1:]):
                mid = (a + b) * 0.5
                pitch = -math.degrees(math.atan((self.top(b) - self.top(a)) / (b - a)))
                piece(box(b - a + 0.06, 0.09, 0.09, color=(0.86, 0.76, 0.62, 1.0), uv_scale=0.5), mid, t + side * 0.01,
                      self.top(mid) + rail, pitch)
                piece(box(b - a + 0.02, 0.05, 0.07, color=(0.80, 0.70, 0.57, 1.0), uv_scale=0.5), mid, t,
                      self.top(mid) + rail * 0.5, pitch)
            sp = self.s0 + 0.3
            while sp <= self.s1 - 0.3:
                x, y = self.world(sp, t)
                z = self.top(sp)
                self.colliders.append(Collider(x, y, 0.09, z, z + rail, "rail"))
                sp += 0.45
        return m

    def destroy(self):
        self.node.removeNode()
