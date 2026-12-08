"""The game world: terrain, lake, sky, vegetation, the tower and everything static."""

import math

from panda3d.core import LVecBase3f
from panda3d.core import BitMask32, LVecBase4f, TransparencyAttrib

from . import config as cfg
from .meshgen import Mesh
from .sky import Sky
from .collision import Physics
from .props import Camp, Fire
from .reflect import Reflection
from .terrain import Terrain
from .tower import Tower
from .vegetation import Vegetation

BEYOND_SEEN = 240.0         # the land beyond the far meadow is drawn while the eye is east of this x

def _in_target_range(x, y, margin):
    """Whether (x, y) is within margin metres of the practice target's place at the camp or of its lane
    (see target._place: the first spot it tries, 12 m from the camp at 200 degrees, and the lane down
    which it is shot at). The apple and walnut trees keep off it, so the target stays where it always stood."""
    cx, cy = cfg.CAMP_POS
    a = math.radians(200.0)
    sx, sy = cx + math.cos(a) * 12.0, cy + math.sin(a) * 12.0
    f = a + math.pi * 0.5 + math.tau / 12.0
    dx, dy = math.cos(f), math.sin(f)
    t = max(0.0, min(19.0, (x - sx) * dx + (y - sy) * dy))
    return math.hypot(x - sx - dx * t, y - sy - dy * t) < margin

class World:
    def __init__(self, gfx, progress=None):
        self.gfx = gfx
        self.root = gfx.render.attachNewNode("world")
        self.progress = progress or (lambda text, frac: None)

    # ------------------------------------------------------------------ construction steps
    def build_steps(self):
        """Generator: each step builds one part and yields (label, fraction)."""
        gfx = self.gfx
        from .terrain import cache_exists
        yield "Shaping the land" + ("" if cache_exists() else " (first start only)"), 0.02
        self.sky = Sky(gfx)
        gfx.sky = self.sky
        self.terrain = Terrain()
        self.terrain.build(self.root, gfx.shaders.get("terrain"), gfx.tex)
        yield "Filling the lake", 0.30
        self._build_water()
        from .river import River
        self.river = River(gfx, self.terrain, self.root)
        self.reflection = Reflection(gfx, self.water)
        yield "Growing the forest", 0.50
        veg = Vegetation(gfx, self.terrain, self.root)
        self.vegetation = veg
        veg.keep_clear(cfg.CAMP_POS[0], cfg.CAMP_POS[1], 10.5)
        veg.keep_clear(cfg.TOWER_POS[0], cfg.TOWER_POS[1], 15.0)
        hx_, hy_ = cfg.WITCH_POS[0] + cfg.WITCH_HUT[0], cfg.WITCH_POS[1] + cfg.WITCH_HUT[1]
        veg.keep_clear(hx_, hy_ + 0.5, 6.0)                 # Selene's hut and its herb garden
        veg.keep_clear(hx_, hy_ - 3.6, 4.5)
        veg.build_trees()
        # Two old fire places with wood laid ready, waiting for a spark: on the beach west of the lake
        # and at the edge of the meadow. They take the nearest spot that no tree stands on, and
        # nothing is cleared for them, so the forest is the same as it was before they came.
        lx, ly = cfg.LAKE_CENTER
        wx = lx
        while self.terrain.height(wx, ly - 6.0) < 0.55 and wx > lx - 120.0:
            wx -= 0.5
        trees = [c for c in veg.colliders if c.kind == "tree"]

        def free_spot(x, y):
            for r in (0.0, 1.5, 3.0, 4.5, 6.0, 8.0):
                for k in range(8 if r else 1):
                    a = k * math.pi / 4.0
                    px, py = x + math.cos(a) * r, y + math.sin(a) * r
                    if self.terrain.height(px, py) > 0.45 and all(math.hypot(c.x - px, c.y - py) > c.r + 2.0
                                                                  for c in trees):
                        return px, py
            return x, y
        self.wood_piles = [free_spot(wx, ly - 6.0), free_spot(cfg.MEADOW_POS[0] - 11.0, cfg.MEADOW_POS[1] - 9.0)]
        yield "Raising the ruin", 0.60
        self.tower = Tower(self.terrain)
        veg.colliders.extend(self.tower.build(gfx, self.root, veg))
        tx, ty = cfg.TOWER_POS
        for i, (dx, dy, s) in enumerate(((11.5, 9.0, 1.0), (-13.0, -6.5, 1.15), (4.0, -14.0, 0.9))):
            veg.add_tree("dead", tx + dx, ty + dy, s, 40.0 * i, i)
        self.camp = Camp(gfx, self.terrain, self.root)
        veg.colliders.extend(self.camp.colliders)
        veg.grass_gaps.extend(self.camp.tent_floors)
        # the bandits keep a fire burning inside the tower
        fx, fy, fz = self.tower.point(100.0, 0.5, 0.04)
        self.tower_fire = Fire(gfx, self.root, fx, fy, fz, light=2, radius=8.5, seed=1, size=0.9)
        self.fires = [self.camp.fire, self.tower_fire]
        self.lights = []                # what else gives light like a fire: burning flares in their holders
        for i, (px, py) in enumerate(self.wood_piles):
            pile = Fire(gfx, self.root, px, py, self.terrain.height(px, py), light=0, radius=9.0, seed=2 + i, size=0.95,
                        kept=False)
            pile.set_lit(False)
            self.fires.append(pile)
        # the bear's cave, the trail to the pass, the lookout and the eagles' nest
        from .landmarks import Landmarks
        ter = self.terrain
        self.landmarks = lm = Landmarks(gfx, ter, self.root)
        veg.colliders.extend(lm.colliders)
        fx, fy, fz = lm.lookout_fire
        self.lookout_fire = Fire(gfx, self.root, fx, fy, fz, light=0, radius=8.0, seed=5, size=0.8)
        self.fires.append(self.lookout_fire)        # the stranger keeps it burning
        # his bed beside it: a blanket on a fur (the pillow end away from the edge)
        from .items import make_item
        from .mathutil import mat_chain, mat_rot_z, mat_translate
        from .props import _fur
        bx, by, bz, byaw = lm.stranger_bed
        fur = _fur(None, mat_chain(mat_translate(bx, by, bz), mat_rot_z(byaw + 180.0)), 0.0, 0.0, 6.0, 3.5, 3.9, 0.02)
        fur_np = self.root.attachNewNode(fur.to_node("stranger_fur"))
        fur_np.setShader(gfx.shaders.get("object"))
        fur_np.setTexture(gfx.tex.white)
        fur_np.setTwoSided(True)
        blanket = make_item(gfx, "blanket_flat", self.root)
        blanket.setPos(bx, by, bz + 0.035)
        blanket.setH(byaw + 180.0)
        self.stranger_blanket = blanket             # (the ranger may take it: then the fur lies bare)
        veg.colliders.extend(f.collider for f in self.fires)
        (ax, ay, az), (bx, by, bz) = lm.cave_dark
        gfx.set_input("u_cave_a", LVecBase4f(ax, ay, az, 6.6))
        gfx.set_input("u_cave_b", LVecBase4f(bx, by, bz, 0.40))
        (ax, ay, az), (bx, by, bz) = lm.mine_dark
        gfx.set_input("u_mine_a", LVecBase4f(ax, ay, az, 4.2))
        gfx.set_input("u_mine_b", LVecBase4f(bx, by, bz, 0.22))
        # the orcs keep a fire at their place on the pass
        ofx, ofy, ofz = lm.orc_fire
        self.orc_fire = Fire(gfx, self.root, ofx, ofy, ofz, light=0, radius=8.5, seed=7, size=0.9)
        # the hot rocks south of the glacier trail, where sulfur grows round steaming vents
        from .vents import Vents, vent_mouths
        self.vents = Vents(gfx, ter, self.root)
        veg.colliders.extend(self.vents.colliders)
        self.vent_mouths = vent_mouths(ter)
        self.fires.append(self.orc_fire)
        veg.colliders.append(self.orc_fire.collider)
        ux, uy = ter.cave["dir"]
        veg.grass_gaps.extend((ux * r, uy * r, 5.6) for r in range(int(ter.cave["gate_r"]) - 1, int(cfg.CAVE_BACK_R) + 3, 3))
        veg.grass_gaps.append((ter.lookout[0], ter.lookout[1], cfg.LOOKOUT_RADIUS - 1.0))
        mux, muy = ter.mine["dir"]
        veg.grass_gaps.extend((mux * r, muy * r, 2.6) for r in range(int(ter.mine["gate_r"]) - 3, int(ter.mine["back_r"]) + 2, 2))
        self._plant_apple_trees(veg)
        self._plant_walnut_trees(veg)
        # the plants to gather stand in small gaps of the grass, where they can be seen
        from .pickups import plant_patches, worm_spots
        for _kind, pts in plant_patches(ter):
            cx = sum(q[0] for q in pts) / len(pts)
            cy = sum(q[1] for q in pts) / len(pts)
            veg.grass_gaps.append((cx, cy, 1.9))
        veg.grass_gaps.extend((x, y, 1.1) for x, y in worm_spots(ter))
        from .pickups import beyond_patches, beyond_worms
        for _kind, pts in beyond_patches(ter):
            veg.grass_gaps.append((sum(q[0] for q in pts) / len(pts), sum(q[1] for q in pts) / len(pts), 1.9))
        veg.grass_gaps.extend((x, y, 1.1) for x, y in beyond_worms(ter))
        # the swamp in the south-western wood: its brown water, reeds, tussocks and dead wood (swamp.py)
        from .swamp import Swamp
        self.swamp = Swamp(gfx, self.terrain, self.root, veg)
        veg.colliders.extend(self.swamp.colliders)
        veg.build_highland()
        veg.build_beyond()
        veg.build_undergrowth()
        veg.build_rocks(self.root, gfx.tex)
        veg.finish_trees(gfx.tex)
        # (the mushrooms are small: they too stand in gaps of the grass)
        from .pickups import mushroom_spots
        veg.grass_gaps.extend((x, y, 0.7) for _item, _n, x, y in mushroom_spots(ter, veg))
        from .pickups import showcase_spots, walnut_spots
        veg.grass_gaps.extend((x, y, 0.55) for x, y, _n in walnut_spots(veg))
        veg.grass_gaps.extend((x, y, 0.6) for _item, x, y, z in showcase_spots(ter, veg) if z is None)
        # no grass in the farm's house and stable, in its garden and its field of hemp
        fm = cfg.FARM
        rects = [fm["garden"], fm["hemp"]]
        for (cx_, cy_), (w_, d_) in ((fm["house"], fm["house_size"]), (fm["stable"], fm["stable_size"])):
            rects.append((cx_ - w_ * 0.5 - 0.6, cx_ + w_ * 0.5 + 0.6, cy_ - d_ * 0.5 - 0.6, cy_ + d_ * 0.5 + 0.6))
        wx_, wy_ = cfg.WITCH_POS                # and none in Selene's hut and her herb garden
        hx_, hy_ = wx_ + cfg.WITCH_HUT[0], wy_ + cfg.WITCH_HUT[1]
        rects.append((hx_ - 3.7, hx_ + 3.1, hy_ - 5.0, hy_ + 2.6))
        for x0_, x1_, y0_, y1_ in rects:
            gx_ = x0_ + 0.8
            while gx_ < x1_:
                gy_ = y0_ + 0.8
                while gy_ < y1_:
                    veg.grass_gaps.append((gx_, gy_, 1.2))
                    gy_ += 1.4
                gx_ += 1.4
        yield "Sowing the grass", 0.72
        veg.build_grass(gfx.tex)
        veg.build_grain(gfx.tex)
        # the bridge over the great river beyond the far meadow
        from .bridge import Bridge
        self.bridge = Bridge(gfx, ter, self.root)
        veg.colliders.extend(self.bridge.colliders)
        from .beyond import BeyondLand
        self.beyond_land = BeyondLand(gfx, ter, self.root)
        veg.colliders.extend(self.beyond_land.colliders)
        # the farm east of the fields, with the fire in its kitchen (the farmwife keeps it burning)
        from .farm import Farm
        self.farm = Farm(gfx, ter, self.root)
        veg.colliders.extend(self.farm.colliders)
        hx, hy, hz = self.farm.hearth
        self.farm_fire = Fire(gfx, self.farm.root, hx, hy, hz, light=0, radius=7.5, seed=11, size=0.7)
        self.farm_fire.hang_pot("camp")
        self.fires.append(self.farm_fire)
        veg.colliders.append(self.farm_fire.collider)
        # Selene's glade in the western wood: her hut, the fire in its fireplace with her cauldron hanging over
        # it from a pole, candles, her potions
        from .selene import Glade
        self.glade = Glade(gfx, ter, self.root)
        veg.colliders.extend(self.glade.colliders)
        wx, wy, wz = self.glade.hearth
        self.witch_fire = Fire(gfx, self.root, wx, wy, wz, light=0, radius=6.0, seed=13, size=0.6)
        self.witch_fire.hook = True
        self.witch_fire.hang_pot("camp")
        self.fires.append(self.witch_fire)
        veg.colliders.append(self.witch_fire.collider)
        # what lies beyond the far meadow is drawn only while the eye is not far away in the west
        holder = self.beyond_holder = self.root.attachNewNode("beyond")
        veg.grain_root.reparentTo(holder)
        self.bridge.node.reparentTo(holder)
        self.beyond_land.node.reparentTo(holder)
        self.farm.node.reparentTo(holder)
        self.beyond_nodes = veg.beyond_nodes + [ter.beyond_node, holder]
        self.beyond_shown = True
        from .waterplants import WaterPlants
        self.water_plants = WaterPlants(gfx, self.terrain, self.root, veg)
        yield "Waking the forest", 0.85
        from .landmarks import CaveRoof
        self.cave_roofs = [CaveRoof(ter, c) for c in ter.caves]
        self.cave_roof = self.cave_roofs[0]
        self.physics = Physics(self.terrain, veg.colliders, [self.tower] + self.cave_roofs + [lm.ice_bridge, self.bridge]
                               + self.farm.structures + [self.glade.hut])
        # the bear's cave lies beyond the valley's ring: animals may go there all the same
        self.physics.dens = [(ux * r, uy * r, 6.0) for r in range(int(ter.cave["gate_r"]) - 4, int(cfg.CAVE_BACK_R) + 4, 4)]

    def update(self, dt):
        for fire in self.fires:
            fire.update(dt)
        # the shaders know two fire lights: they go to the two burning fires nearest to the eye
        cam = self.gfx.base.camera.getPos(self.gfx.render)
        show = cam[0] > BEYOND_SEEN
        if show != self.beyond_shown:
            self.beyond_shown = show
            for node in self.beyond_nodes:
                if show:
                    node.show()
                else:
                    node.hide()
        lit = sorted((f for f in self.fires + self.lights if f.lit),
                     key=lambda f: (f.pos[0] - cam[0]) ** 2 + (f.pos[1] - cam[1]) ** 2)
        for slot in (1, 2):
            if len(lit) >= slot:
                lit[slot - 1].shine(slot)
            else:
                self.gfx.set_input("u_plight%s_color" % ("" if slot == 1 else "2"), LVecBase3f(0.0, 0.0, 0.0))

    def build_all(self):
        for _ in self.build_steps():
            pass

    def _plant_apple_trees(self, veg):
        """A few old apple trees: an orchard gone wild just outside the camp, and some in the meadow.
        Each takes a free place (no tree, rock, path or plant patch near), and nothing is cleared for
        them, so the rest of the world stays as it was."""
        import numpy as np
        from .pickups import plant_patches
        from .stats import APPLE_TREES
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 213)
        plants = [q for _k, pts in plant_patches(ter) for q in pts]
        taken = [(c.x, c.y, c.r) for c in veg.colliders]
        piles = list(self.wood_piles)
        cx, cy = cfg.CAMP_POS
        mx, my = cfg.MEADOW_POS
        want = APPLE_TREES["count"]
        spots = []
        tries = 0
        while len(spots) < want and tries < 6000:
            tries += 1
            if len(spots) < 3:                          # the orchard by the camp
                a = rng.uniform(0.0, math.tau)
                r = rng.uniform(12.5, 22.0)
                x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            else:                                       # the meadow
                a = rng.uniform(0.0, math.tau)
                r = 32.0 * math.sqrt(rng.random())
                x, y = mx + math.cos(a) * r, my + math.sin(a) * r
            if ter.height(x, y) < 0.9 or ter.altered_at(x, y, 4.0) or ter.in_river(x, y):
                continue
            if ter.mask_at(ter.path_dist, x, y) < 4.0 or _in_target_range(x, y, 3.5):
                continue
            if any(math.hypot(x - qx, y - qy) < qr + 4.5 for qx, qy, qr in taken):
                continue
            if any(math.hypot(x - qx, y - qy) < 5.0 for qx, qy in plants + piles):
                continue
            if any(math.hypot(x - sx, y - sy) < 9.0 for sx, sy, *_ in spots):
                continue
            spots.append((float(x), float(y), float(rng.uniform(0.9, 1.1)), float(rng.uniform(0.0, 360.0)),
                          len(spots)))
        for x, y, scale, yaw, variant in spots:
            proto, mat = veg.add_tree("apple", x, y, scale, yaw, variant)
            limbs = [tuple((mat @ np.array([*q, 1.0]))[:3]) for q in proto.limbs]
            veg.apple_trees.append(dict(x=x, y=y, z=ter.height(x, y), scale=scale, limbs=limbs))

    def _plant_walnut_trees(self, veg):
        """A few tall walnut trees: two not far from the camp, the others in the meadow and round its
        edge, each on free ground (nothing is cleared for them)."""
        import numpy as np
        from .pickups import plant_patches
        from .stats import WALNUT_TREES
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 233)
        plants = [q for _k, pts in plant_patches(ter) for q in pts]
        taken = [(c.x, c.y, c.r) for c in veg.colliders]
        piles = list(self.wood_piles)
        cx, cy = cfg.CAMP_POS
        mx, my = cfg.MEADOW_POS
        spots = []
        tries = 0
        while len(spots) < WALNUT_TREES["count"] and tries < 8000:
            tries += 1
            a = rng.uniform(0.0, math.tau)
            if len(spots) < 2:                          # near the camp
                r = rng.uniform(16.0, 30.0)
                x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            else:                                       # in the meadow and round its edge
                r = rng.uniform(10.0, 40.0)
                x, y = mx + math.cos(a) * r, my + math.sin(a) * r
            if math.hypot(x, y) > 112.0 or ter.height(x, y) < 0.9 or ter.altered_at(x, y, 5.0) or ter.in_river(x, y):
                continue
            if ter.mask_at(ter.path_dist, x, y) < 4.0 or _in_target_range(x, y, 4.0):
                continue
            if any(math.hypot(x - qx, y - qy) < qr + 4.0 for qx, qy, qr in taken):     # (crowns may touch)
                continue
            if any(math.hypot(x - qx, y - qy) < 6.0 for qx, qy in plants + piles):
                continue
            if any(math.hypot(x - t["x"], y - t["y"]) < 11.0 for t in veg.apple_trees):
                continue
            if any(math.hypot(x - sx, y - sy) < 12.0 for sx, sy, *_ in spots):
                continue
            spots.append((float(x), float(y), float(rng.uniform(0.92, 1.08)), float(rng.uniform(0.0, 360.0)),
                          len(spots)))
        for x, y, scale, yaw, variant in spots:
            veg.add_tree("walnut", x, y, scale, yaw, variant)
            veg.walnut_trees.append(dict(x=x, y=y, z=ter.height(x, y), scale=scale))

    def _build_water(self):
        gfx = self.gfx
        lx, ly = cfg.LAKE_CENTER
        x0, x1, y0, y1 = lx - 70.0, lx + 70.0, ly - 62.0, ly + 62.0
        z = cfg.WATER_LEVEL
        mesh = Mesh()
        mesh.add([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], (0, 0, 1),
                 [(0, 0), (1, 0), (1, 1), (0, 1)], [(0, 1, 2), (0, 2, 3)])
        node = self.root.attachNewNode(mesh.to_node("water"))
        node.setShader(gfx.shaders.get("water"))
        node.setShaderInput("u_water_normal", gfx.tex.water_normal)
        node.setShaderInput("u_depth_tex", self.terrain.depth_tex)
        node.setShaderInput("u_refl_tex", gfx.tex.white)
        node.setShaderInput("u_refl", LVecBase4f(0.0, 0.02, 0.0, 0.0))
        node.setTransparency(TransparencyAttrib.MAlpha)
        node.setDepthWrite(False)
        node.setTwoSided(True)
        node.setBin("transparent", 10)
        node.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        self.water = node
