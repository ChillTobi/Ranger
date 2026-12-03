"""The hot rocks: a field of steaming vents on the high country south of the glacier trail. Sulfur
grows in yellow crusts round their mouths (pickups.world_spawns lays it there, and it grows again);
the rocks about them are dark and burnt-looking. The steam rises from them all day (app.py)."""
import math

import numpy as np

from . import config as cfg
from .items import item_mesh
from .mathutil import mat_chain, mat_rot_z, mat_scale, mat_translate
from .meshgen import Mesh
from .vegetation import Collider, boulder

# the middle of the field, and its vents: (dx, dy, size, turn) from there
VENTS_POS = (241.0, -122.0)
VENTS = ((0.0, 0.0, 1.25, 0.0), (5.6, 3.4, 0.80, 70.0), (-4.8, 4.2, 0.95, 150.0), (2.4, -5.6, 0.70, 220.0),
         (-6.4, -3.0, 0.60, 300.0))
VENTS_RADIUS = 11.0


def vent_mouths(terrain):
    """(x, y, z) of the mouth of each vent (where the steam comes out), and its size."""
    cx, cy = VENTS_POS
    out = []
    for dx, dy, s, _turn in VENTS:
        x, y = cx + dx, cy + dy
        out.append((x, y, _seat(terrain, x, y, s) + 0.40 * s, s))
    return out


def _seat(terrain, x, y, s):
    """How high a vent stands: on the lowest of the ground round it, so that nothing of it hangs."""
    r = 1.1 * s
    return min(terrain.height(x + math.cos(a) * r, y + math.sin(a) * r) for a in np.linspace(0, math.tau, 9)) - 0.06


class Vents:
    def __init__(self, gfx, terrain, parent):
        self.colliders = []
        self.root = parent.attachNewNode("vents")
        rng = np.random.default_rng(cfg.WORLD_SEED + 97)
        cx, cy = VENTS_POS
        ground = Mesh()
        proto = item_mesh("vent")
        for dx, dy, s, turn in VENTS:
            x, y = cx + dx, cy + dy
            z = _seat(terrain, x, y, s)
            m = proto.copy().transform(mat_chain(mat_translate(x, y, z), mat_rot_z(turn), mat_scale(s, s, s)))
            ground.add_mesh(m)
            self.colliders.append(Collider(x, y, 0.32 * s, z - 0.4, z + 0.42 * s, "rock"))
        vent_np = self.root.attachNewNode(ground.to_node("vents"))
        vent_np.setShader(gfx.shaders.get("object"))
        vent_np.setTexture(gfx.tex.white)
        # dark, burnt-looking rocks between them, a yellow bloom on some
        rocks = Mesh()
        for k in range(14):
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(3.0, VENTS_RADIUS)
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            if any(math.hypot(x - cx - dx, y - cy - dy) < 1.6 * s + 0.6 for dx, dy, s, _t in VENTS):
                continue
            size = rng.uniform(0.25, 0.85)
            m = boulder(size * rng.uniform(0.9, 1.3), size * rng.uniform(0.8, 1.1), size * rng.uniform(0.5, 0.8),
                        seed=int(rng.integers(1 << 20)))
            up = np.clip(m.nrm[:, 2], 0.0, 1.0)
            crust = (np.clip(up - 0.75, 0.0, 1.0) * 4.0) * (0.5 if rng.random() < 0.4 else 0.0)   # a faint crust on top
            m.col[:, 0] *= 0.42 + 0.30 * crust
            m.col[:, 1] *= 0.39 + 0.24 * crust
            m.col[:, 2] *= 0.37 - 0.08 * crust
            z = terrain.height(x, y) - size * 0.25
            m.transform(mat_chain(mat_translate(x, y, z), mat_rot_z(rng.uniform(0.0, 360.0))))
            rocks.add_mesh(m)
            if size > 0.5:
                self.colliders.append(Collider(x, y, size * 0.9, z - 0.3, z + size * 0.6, "rock"))
        rock_np = self.root.attachNewNode(rocks.to_node("vent_rocks"))
        rock_np.setShader(gfx.shaders.get("object"))
        rock_np.setTexture(gfx.tex.rock)
