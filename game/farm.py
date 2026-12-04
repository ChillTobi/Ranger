"""The farm east of the fields (the user's wish): a half-timbered house with a thatched roof and a
kitchen fire inside, a stable with two stalls and a storage loft above them (a stair leads up), a
fenced garden twice the house's size and more, where potatoes, cabbage (for sauerkraut), beetroot and
pumpkins grow, and a field of hemp. Where it stands is in config.py (FARM); the level ground under it
and the track to it are shaped in terrain.py. The people and the horses are in farmfolk.py."""
import math

import numpy as np
from panda3d.core import BitMask32

from . import config as cfg
from .mathutil import mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_scale, mat_translate
from .meshgen import Mesh, blob, box, cylinder, ellipsoid, quad, tube
from .vegetation import Collider

WALL = 0.35                 # how thick the walls are
PLASTER = (0.86, 0.82, 0.72, 1.0)
TIMBER = (0.33, 0.23, 0.15, 1.0)
STONE = (0.66, 0.64, 0.60, 1.0)
THATCH = (0.62, 0.50, 0.30, 1.0)
SHINGLE = (0.42, 0.34, 0.26, 1.0)
PLANK = (0.62, 0.50, 0.36, 1.0)
HAY = (0.86, 0.76, 0.42, 1.0)
LOFT = 2.8                  # the stable's loft floor over its ground
STEPS = 11                  # the stair up to it


class Building:
    """A house or a stable for the collision code: solid boxes (walls, floors, the stair, the hearth)
    and a roof, each as height intervals over the ground (like the tower). Axis-aligned boxes in
    world coordinates: (x0, x1, y0, y1, z0, z1)."""
    keeps_animals_out = True

    def __init__(self, name, x0, x1, y0, y1, roof):
        self.name = name
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.cx, self.cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
        self.reach = max(x1 - x0, y1 - y0) * 0.5 + 1.5
        self.boxes = []
        self.roof = roof            # dict(eave, ridge, over, thick): a gable roof, its ridge along x

    def add(self, x0, x1, y0, y1, z0, z1):
        self.boxes.append((min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), z0, z1))

    def roof_top(self, x, y):
        r = self.roof
        o = r["over"]
        if not (self.x0 - o <= x <= self.x1 + o and self.y0 - o <= y <= self.y1 + o):
            return None
        half = (self.y1 - self.y0) * 0.5
        k = (r["ridge"] - r["eave"]) / half
        return r["ridge"] - abs(y - self.cy) * k

    def solids(self, x, y):
        out = [(z0, z1) for x0, x1, y0, y1, z0, z1 in self.boxes if x0 <= x <= x1 and y0 <= y <= y1]
        top = self.roof_top(x, y)               # (the underside of the roof: the slabs lie on this line)
        if top is not None:
            out.append((top, top + self.roof["thick"] + 0.1))
        return out

    def support(self, x, y, feet, step):
        best = None
        for z0, z1 in self.solids(x, y):
            if z1 <= feet + step and (best is None or z1 > best):
                best = z1
        return best

    def ceiling(self, x, y, feet, height):
        best = None
        for z0, z1 in self.solids(x, y):
            if feet + 0.5 < z0 < feet + height + 0.05 and (best is None or z0 < best):
                best = z0
        return best

    def resolve(self, ox, oy, nx, ny, feet, radius, height, step):
        for z0, z1 in self.solids(nx, ny):
            if z1 > feet + step and z0 < feet + height:
                return ox, oy                           # into a wall: no further
        # (the body is a cylinder: keep its edge out of the walls too)
        for dx, dy in ((radius, 0.0), (-radius, 0.0), (0.0, radius), (0.0, -radius)):
            for z0, z1 in self.solids(nx + dx * 0.8, ny + dy * 0.8):
                if z1 > feet + step and z0 < feet + height and z1 - z0 > 0.3:
                    if not any(z1_ > feet + step and z0_ < feet + height for z0_, z1_ in self.solids(ox + dx * 0.8, oy + dy * 0.8)):
                        return ox, oy
        return nx, ny

    def inside(self, x, y):
        return self.x0 < x < self.x1 and self.y0 < y < self.y1


def _gable_roof(m, x0, x1, y0, y1, eave, ridge, over, thick, color, uv=0.5):
    """Two slabs meeting at a ridge along x, overhanging the walls by `over`."""
    cy = (y0 + y1) * 0.5
    half = (y1 - y0) * 0.5 + over
    rise = (ridge - eave) * half / ((y1 - y0) * 0.5)
    ang = math.degrees(math.atan2(rise, half))
    slope = math.hypot(half, rise)
    for sgn in (-1.0, 1.0):
        slab = box(x1 - x0 + over * 2.0, slope + 0.1, thick, color=color, uv_scale=uv)
        slab.transform(mat_chain(mat_translate((x0 + x1) * 0.5, cy + sgn * half * 0.5, ridge - rise * 0.5),
                                 mat_rot_x(-sgn * ang), mat_translate(0.0, 0.0, thick * 0.5)))
        m.add_mesh(slab)
    # the ridge: a roll along the top
    m.add_mesh(tube([(x0 - over, cy, ridge + thick * 0.6), (x1 + over, cy, ridge + thick * 0.6)], [thick * 0.8, thick * 0.8],
                    segs=8, cap_start=True, cap_end=True, color=(color[0] * 0.85, color[1] * 0.85, color[2] * 0.85, 1.0)))


def _gable(m, x, y0, y1, eave, ridge, color, outward):
    """The triangle of wall under a gable end, at x (its face turned to `outward`: -1 west, +1 east)."""
    cy = (y0 + y1) * 0.5
    for dx in (0.0, -outward * WALL):
        tri = Mesh()
        p = [(x + dx, y0, eave), (x + dx, y1, eave), (x + dx, cy, ridge)]
        if (outward > 0) == (dx == 0.0):
            p = p[::-1]
        n = (outward if dx == 0.0 else -outward, 0.0, 0.0)
        tri.add(np.array(p), np.array([n] * 3), np.array([(p[0][1] * 0.5, p[0][2] * 0.5), (p[1][1] * 0.5, p[1][2] * 0.5),
                                                          (p[2][1] * 0.5, p[2][2] * 0.5)]), [(0, 1, 2)], color)
        m.add_mesh(tri)


class Farm:
    def __init__(self, gfx, terrain, parent):
        self.gfx = gfx
        self.ter = terrain
        self.colliders = []
        self.rng = np.random.default_rng(cfg.WORLD_SEED + 307)
        self.root = parent.attachNewNode("farm")
        self.wood = Mesh()          # drawn with the wood texture
        self.stone = Mesh()         # ... with the rock texture
        self.plain = Mesh()         # ... in plain colours: plaster, thatch, plants
        fm = cfg.FARM
        self.level = terrain.farm_level
        self.house = self._house(fm["house"], fm["house_size"])
        self.stable = self._stable(fm["stable"], fm["stable_size"])
        self.structures = [self.house, self.stable]
        self._garden(fm["garden"])
        self._hemp(fm["hemp"])
        self._yard()
        for mesh, tex, name in ((self.wood, gfx.tex.wood, "farm_wood"), (self.stone, gfx.tex.rock, "farm_stone"),
                                (self.plain, gfx.tex.white, "farm_plain")):
            node = self.root.attachNewNode(mesh.to_node(name))
            node.setShader(gfx.shaders.get("object"))
            node.setTexture(tex)
            node.setTwoSided(name == "farm_plain")
            node.hide(BitMask32(cfg.MASK_REFLECT))
        self.node = self.root

    # ------------------------------------------------------------------ helpers
    def _post(self, mesh, x, y, z, tall, r=0.09, color=TIMBER, solid=True):
        p = cylinder(r, r * 0.9, tall, 6, cap_top=True, color=color)
        p.translate(x, y, z - 0.1)
        mesh.add_mesh(p)
        if solid:
            self.colliders.append(Collider(x, y, r + 0.03, z - 0.2, z + tall, "post"))

    def _block(self, mesh, x0, x1, y0, y1, z0, z1, color, uv=0.5):
        mesh.add_mesh(box(x1 - x0, y1 - y0, z1 - z0, ((x0 + x1) * 0.5, (y0 + y1) * 0.5, (z0 + z1) * 0.5), color, uv))

    def _wall(self, b, x0, x1, y0, y1, z0, z1, holes=()):
        """A straight wall (along x when it is longer in x), with holes (a, b, bottom, top) along it: doors.
        Drawn in plaster over a stone plinth, and given to the building's solids."""
        along_x = (x1 - x0) >= (y1 - y0)
        lo, hi = (x0, x1) if along_x else (y0, y1)
        cuts = sorted(holes)
        pieces = []
        a = lo
        for h0, h1, hb, ht in cuts:
            pieces.append((a, h0, z0, z1))
            pieces.append((h0, h1, z0 + ht, z1))          # over the door
            if hb > 0.0:
                pieces.append((h0, h1, z0, z0 + hb))
            a = h1
        pieces.append((a, hi, z0, z1))
        for s0, s1, za, zb in pieces:
            if s1 - s0 < 0.01 or zb - za < 0.01:
                continue
            if along_x:
                bx = (s0, s1, y0, y1)
            else:
                bx = (x0, x1, s0, s1)
            b.add(bx[0], bx[1], bx[2], bx[3], za, zb)
            plinth = min(zb, z0 + 0.55)
            if za < plinth:
                self._block(self.stone, bx[0] - 0.03, bx[1] + 0.03, bx[2] - 0.03, bx[3] + 0.03, za - 0.3, plinth, STONE)
            if zb > max(za, plinth):
                self._block(self.plain, bx[0], bx[1], bx[2], bx[3], max(za, plinth), zb, PLASTER)

    def _frame(self, along_x, fixed, lo, hi, z0, z1, outward, braces=True, holes=()):
        """Timbers on the face of a wall: posts, a sill and a top plate, and braces; none of them across the
        doors (`holes`: (a, b) along the wall), which get a post on each side instead."""
        off = outward * 0.035
        n = max(2, int(round((hi - lo) / 1.6)))
        xs = np.linspace(lo + 0.1, hi - 0.1, n + 1)
        gaps = [(h0 - 0.12, h1 + 0.12) for h0, h1 in holes]

        def free(a):
            return all(not (g0 < a < g1) for g0, g1 in gaps)

        def bar(a0, z_0, a1, z_1, w=0.16):
            p0 = (a0, fixed + off, z_0) if along_x else (fixed + off, a0, z_0)
            p1 = (a1, fixed + off, z_1) if along_x else (fixed + off, a1, z_1)
            self.wood.add_mesh(tube([p0, p1], [w * 0.55, w * 0.55], segs=4, color=TIMBER))
        for a in xs:
            if free(a):
                bar(a, z0 + 0.5, a, z1)
        for h0, h1 in holes:                                # the door posts
            bar(h0 - 0.08, z0 + 0.02, h0 - 0.08, z1)
            bar(h1 + 0.08, z0 + 0.02, h1 + 0.08, z1)
        bar(lo, z1 - 0.08, hi, z1 - 0.08)
        a = lo                                              # the sill, broken at the doors
        for h0, h1 in sorted(holes):
            if h0 - 0.08 > a:
                bar(a, z0 + 0.55, h0 - 0.08, z0 + 0.55)
            a = h1 + 0.08
        if hi > a:
            bar(a, z0 + 0.55, hi, z0 + 0.55)
        if braces:
            for k in (0, n - 1):
                a0, a1 = xs[k], xs[k + 1]
                if not all(free(t) for t in np.linspace(a0, a1, 9)):
                    continue
                if k == 0:
                    bar(a0, z0 + 0.6, a1, z1 - 0.1, 0.13)
                else:
                    bar(a1, z0 + 0.6, a0, z1 - 0.1, 0.13)

    def _window(self, along_x, fixed, a, zc, outward, w=0.8, h=0.75, inside=True):
        """A small window with a dark pane, a frame and open shutters, on both faces of a wall."""
        for side in ((outward, -outward) if inside else (outward,)):
            f = fixed + side * (WALL * 0.5 + 0.03) if not along_x else fixed + side * (WALL * 0.5 + 0.03)

            def put(mesh, sx, sz, da, dz, color, depth=0.03, d_out=0.0):
                if along_x:
                    mesh.add_mesh(box(sx, depth, sz, (a + da, f + side * d_out, zc + dz), color))
                else:
                    mesh.add_mesh(box(depth, sx, sz, (f + side * d_out, a + da, zc + dz), color))
            put(self.plain, w, h, 0.0, 0.0, (0.10, 0.10, 0.12, 1.0), 0.02)
            put(self.wood, w + 0.14, 0.08, 0.0, h * 0.5 + 0.04, TIMBER, 0.06)
            put(self.wood, w + 0.14, 0.08, 0.0, -h * 0.5 - 0.04, TIMBER, 0.06)
            put(self.wood, 0.07, h, 0.0, 0.0, TIMBER, 0.05)
            if side == outward:
                for s in (-1.0, 1.0):
                    put(self.wood, w * 0.5, h + 0.06, s * (w * 0.75 + 0.12), 0.0, (0.30, 0.38, 0.30, 1.0), 0.04, 0.04)

    # ------------------------------------------------------------------ the house
    def _house(self, centre, size):
        hx, hy = centre
        w, d = size
        x0, x1, y0, y1 = hx - w * 0.5, hx + w * 0.5, hy - d * 0.5, hy + d * 0.5
        L = self.level
        eave, ridge = L + 2.6, L + 5.3
        b = Building("house", x0, x1, y0, y1, dict(eave=eave, ridge=ridge, over=0.55, thick=0.32))
        door = (hx - 1.0, hx + 0.2)                       # in the south wall, facing the yard
        self.door = ((door[0] + door[1]) * 0.5, y0 - 0.9, L)
        self.door_in = ((door[0] + door[1]) * 0.5, y0 + 0.9, L + 0.1)
        self._wall(b, x0, x1, y0, y0 + WALL, L, eave, holes=[(door[0], door[1], 0.0, 2.1)])
        self._wall(b, x0, x1, y1 - WALL, y1, L, eave)
        self._wall(b, x0, x0 + WALL, y0, y1, L, eave)
        self._wall(b, x1 - WALL, x1, y0, y1, L, eave)
        # the gable ends, filled up to the roof
        for x, out in ((x0, -1.0), (x1, 1.0)):
            _gable(self.plain, x, y0, y1, eave, ridge, PLASTER, out)
            b.add(x - (WALL if out > 0 else 0.0), x + (WALL if out < 0 else 0.0), y0, y1, eave, ridge)
        self._frame(True, y0, x0, x1, L, eave, -1.0, holes=[door])
        self._frame(True, y1, x0, x1, L, eave, 1.0)
        for fixed, out in ((x0, -1.0), (x1, 1.0)):
            self._frame(False, fixed, y0, y1, L, eave, out)
        _gable_roof(self.plain, x0, x1, y0, y1, eave, ridge, 0.55, 0.32, THATCH)
        # the door: a plank door standing open against the wall inside
        dw = door[1] - door[0]
        self.wood.add_mesh(box(0.06, dw - 0.05, 2.05, (door[0] + 0.05, y0 + WALL + dw * 0.5, L + 1.05), PLANK, 0.6))
        self.wood.add_mesh(box(dw + 0.2, 0.42, 0.12, ((door[0] + door[1]) * 0.5, y0 + WALL * 0.5, L + 2.14), TIMBER))
        self.stone.add_mesh(box(dw + 0.3, 0.7, 0.12, ((door[0] + door[1]) * 0.5, y0 - 0.25, L + 0.02), STONE))
        # windows: two to the yard, one east, one north, one west of the door
        self._window(True, y0 + WALL * 0.5, x0 + 2.0, L + 1.5, -1.0)
        self._window(True, y0 + WALL * 0.5, x1 - 2.2, L + 1.5, -1.0)
        self._window(True, y1 - WALL * 0.5, hx + 1.5, L + 1.5, 1.0)
        self._window(False, x1 - WALL * 0.5, hy, L + 1.5, 1.0)
        # the floor: boards on the earth
        self._block(self.wood, x0 + WALL, x1 - WALL, y0 + WALL, y1 - WALL, L - 0.1, L + 0.08, PLANK, 0.8)
        b.add(x0 + WALL, x1 - WALL, y0 + WALL, y1 - WALL, L - 0.3, L + 0.08)
        # the hearth against the west wall: a raised bed of stone, a hood over it and a chimney through the roof
        hz = L + 0.5
        hx0, hx1, hy0, hy1 = x0 + WALL, x0 + WALL + 1.7, hy - 1.15, hy + 1.15
        self._block(self.stone, hx0, hx1, hy0, hy1, L, hz, STONE, 0.6)
        b.add(hx0, hx1, hy0, hy1, L, hz)
        self._block(self.stone, hx0, hx0 + 1.2, hy0 - 0.1, hy1 + 0.1, L + 2.0, L + 2.6, STONE, 0.6)     # the hood
        self._block(self.stone, hx0 - WALL - 0.05, hx0 + 0.75, hy - 0.55, hy + 0.55, L + 2.6, ridge + 1.0, STONE, 0.6)
        b.add(hx0, hx0 + 1.2, hy0 - 0.1, hy1 + 0.1, L + 2.0, L + 2.6)
        self.hearth = ((hx0 + hx1) * 0.5 + 0.05, hy, hz)
        self.cook_spot = (hx1 + 0.75, hy + 0.1, L + 0.08, 90.0)     # where she stands at the fire (facing west)
        # inside: a table with two benches, a bed, a chest, a barrel, a shelf with pots and jars, strings of
        # onions and herbs from the beams
        tx, ty = hx + 0.6, y1 - WALL - 1.45
        self._block(self.wood, tx - 0.9, tx + 0.9, ty - 0.42, ty + 0.42, L + 0.72, L + 0.78, PLANK)
        for sx in (-0.75, 0.75):
            for sy in (-0.32, 0.32):
                self._block(self.wood, tx + sx - 0.04, tx + sx + 0.04, ty + sy - 0.04, ty + sy + 0.04, L, L + 0.72, TIMBER)
        self.colliders.append(Collider(tx - 0.45, ty, 0.5, L, L + 0.78, "prop"))
        self.colliders.append(Collider(tx + 0.45, ty, 0.5, L, L + 0.78, "prop"))
        self.seats = []
        for sy, yaw in ((-0.75, 0.0), (0.72, 180.0)):
            by = ty + sy
            self._block(self.wood, tx - 0.85, tx + 0.85, by - 0.14, by + 0.14, L + 0.42, L + 0.47, PLANK)
            for sx in (-0.7, 0.7):
                self._block(self.wood, tx + sx - 0.04, tx + sx + 0.04, by - 0.1, by + 0.1, L, L + 0.42, TIMBER)
            self.seats.append((tx - 0.4, by, L + 0.08, yaw))
            self.seats.append((tx + 0.4, by, L + 0.08, yaw))
        # (bowls and a loaf on the table)
        for k, (dx, dy) in enumerate(((-0.5, -0.15), (0.0, 0.18), (0.5, -0.1))):
            self.plain.add_mesh(ellipsoid(0.08, 0.08, 0.035, 8, 4, (0.46, 0.32, 0.20, 1.0), (tx + dx, ty + dy, L + 0.81)))
        self.plain.add_mesh(ellipsoid(0.14, 0.09, 0.06, 8, 5, (0.70, 0.50, 0.26, 1.0), (tx + 0.25, ty - 0.02, L + 0.83)))
        bx0, bx1, by0, by1 = x1 - WALL - 1.3, x1 - WALL, y1 - WALL - 2.1, y1 - WALL
        self._block(self.wood, bx0, bx1, by0, by1, L + 0.08, L + 0.48, PLANK)
        self._block(self.plain, bx0 + 0.05, bx1 - 0.05, by0 + 0.05, by1 - 0.05, L + 0.48, L + 0.62, (0.72, 0.66, 0.52, 1.0))
        self._block(self.plain, bx0 + 0.15, bx1 - 0.15, by1 - 0.55, by1 - 0.12, L + 0.62, L + 0.72, (0.86, 0.84, 0.78, 1.0))
        self._block(self.plain, bx0 + 0.05, bx1 - 0.05, by0 + 0.1, by0 + 1.1, L + 0.62, L + 0.67, (0.55, 0.22, 0.16, 1.0))
        b.add(bx0, bx1, by0, by1, L, L + 0.48)
        # where the two of them lie at night (their heads on the pillow at the north end)
        self.bedside = (bx0 - 0.55, by0 + 0.9)
        self.bed_spots = [(bx0 + 0.36, by0 + 0.45, L + 0.60, 180.0), (bx1 - 0.36, by0 + 0.45, L + 0.60, 180.0)]
        self._block(self.wood, x1 - WALL - 1.0, x1 - WALL - 0.1, y0 + WALL + 0.1, y0 + WALL + 0.6, L + 0.08, L + 0.58, TIMBER)
        b.add(x1 - WALL - 1.0, x1 - WALL - 0.1, y0 + WALL + 0.1, y0 + WALL + 0.6, L, L + 0.58)
        bar = cylinder(0.3, 0.3, 0.85, 12, cap_top=True, color=(0.50, 0.36, 0.22, 1.0))
        bar.translate(x1 - WALL - 0.45, y0 + WALL + 1.2, L + 0.08)
        self.wood.add_mesh(bar)
        self.colliders.append(Collider(x1 - WALL - 0.45, y0 + WALL + 1.2, 0.32, L, L + 0.93, "prop"))
        sy = y1 - WALL - 0.18
        for z in (L + 1.2, L + 1.7):
            self._block(self.wood, x0 + 2.3, x0 + 4.3, sy - 0.16, sy + 0.16, z - 0.03, z, PLANK)
            for k in range(5):
                c = ((0.62, 0.36, 0.22, 1.0), (0.78, 0.72, 0.60, 1.0), (0.40, 0.30, 0.22, 1.0))[k % 3]
                jar = cylinder(0.07 + 0.02 * (k % 2), 0.06, 0.18 + 0.05 * (k % 3), 8, cap_top=True, color=c)
                jar.translate(x0 + 2.5 + k * 0.38, sy, z)
                self.plain.add_mesh(jar)
        for k in range(4):                                  # the beams over the room, with things hung from them
            bxk = x0 + 1.6 + k * 2.2
            self.wood.add_mesh(box(0.16, y1 - y0 - WALL * 2.0, 0.18, (bxk, hy, eave - 0.09), TIMBER))
            if k in (1, 2):
                for j in range(3):
                    yy = hy - 1.4 + j * 1.0
                    c = (0.80, 0.66, 0.40, 1.0) if (k + j) % 2 else (0.38, 0.50, 0.26, 1.0)
                    self.plain.add_mesh(tube([(bxk, yy, eave - 0.18), (bxk, yy, eave - 0.75)], [0.05, 0.04], segs=5,
                                             cap_end=True, color=c))
        # a bench outside beside the door, and a broom
        self._block(self.wood, door[1] + 0.5, door[1] + 2.0, y0 - 0.55, y0 - 0.2, L + 0.42, L + 0.47, PLANK)
        for sx in (0.6, 1.9):
            self._block(self.wood, door[1] + sx - 0.04, door[1] + sx + 0.04, y0 - 0.5, y0 - 0.25, L, L + 0.42, TIMBER)
        self.colliders.append(Collider(door[1] + 1.25, y0 - 0.38, 0.35, L, L + 0.47, "prop"))
        return b

    # ------------------------------------------------------------------ the stable
    def _stable(self, centre, size):
        sx_, sy_ = centre
        w, d = size
        x0, x1, y0, y1 = sx_ - w * 0.5, sx_ + w * 0.5, sy_ - d * 0.5, sy_ + d * 0.5
        L = self.level
        eave, ridge = L + LOFT + 1.6, L + LOFT + 4.0
        b = Building("stable", x0, x1, y0, y1, dict(eave=eave, ridge=ridge, over=0.5, thick=0.2))
        big = (x0 + 0.7, x0 + 6.3)                        # the wide way in to the stalls
        small = (x1 - 1.85, x1 - 0.65)                    # the door to the stair
        self._wall(b, x0, x1, y0, y0 + WALL, L, eave, holes=[(big[0], big[1], 0.0, 2.4), (small[0], small[1], 0.0, 2.2)])
        self.stable_door = ((small[0] + small[1]) * 0.5, y0 - 0.8)
        self._wall(b, x0, x1, y1 - WALL, y1, L, eave)
        self._wall(b, x0, x0 + WALL, y0, y1, L, eave)
        self._wall(b, x1 - WALL, x1, y0, y1, L, eave)
        for x, out in ((x0, -1.0), (x1, 1.0)):
            _gable(self.wood, x, y0, y1, eave, ridge, PLANK, out)
            b.add(x - (WALL if out > 0 else 0.0), x + (WALL if out < 0 else 0.0), y0, y1, eave, ridge)
        self._frame(True, y0, x0, x1, L, eave, -1.0, braces=False, holes=[big, small])
        self._frame(True, y1, x0, x1, L, eave, 1.0, braces=False)
        for fixed, out in ((x0, -1.0), (x1, 1.0)):
            self._frame(False, fixed, y0, y1, L, eave, out)
        _gable_roof(self.wood, x0, x1, y0, y1, eave, ridge, 0.5, 0.2, SHINGLE, 0.8)
        # a hatch in the eastern gable, for the hay
        self.wood.add_mesh(box(0.06, 1.1, 1.0, (x1 + 0.03, sy_, L + LOFT + 1.4), (0.36, 0.28, 0.20, 1.0)))
        # half doors for the stalls, swung open, and the lintel
        self.wood.add_mesh(box(1.4, 0.06, 1.2, (big[0] - 0.05, y0 - 0.7, L + 0.75), PLANK))
        self.wood.add_mesh(box(big[1] - big[0] + 0.2, 0.42, 0.14, ((big[0] + big[1]) * 0.5, y0 + WALL * 0.5, L + 2.47), TIMBER))
        self.wood.add_mesh(box(small[1] - small[0] + 0.2, 0.42, 0.14, ((small[0] + small[1]) * 0.5, y0 + WALL * 0.5, L + 2.27),
                               TIMBER))
        # inside: the stalls along the north wall, a partition between them, mangers with hay
        ix0, ix1, iy0, iy1 = x0 + WALL, x1 - WALL, y0 + WALL, y1 - WALL
        self._block(self.plain, ix0, ix1, iy0, iy1, L - 0.2, L + 0.015, (0.40, 0.32, 0.23, 1.0))      # beaten earth
        part_x = x0 + 3.55
        self._block(self.wood, part_x - 0.06, part_x + 0.06, iy1 - 2.8, iy1, L, L + 1.5, PLANK)
        b.add(part_x - 0.06, part_x + 0.06, iy1 - 2.8, iy1, L, L + 1.5)
        self._post(self.wood, part_x, iy1 - 2.8, L, LOFT, 0.1)
        stair_x0 = x1 - WALL - 1.75
        self._block(self.wood, stair_x0 - 0.1, stair_x0, iy1 - 4.2, iy1, L, L + 1.5, PLANK)       # (the stalls' end wall)
        b.add(stair_x0 - 0.1, stair_x0, iy1 - 4.2, iy1, L, L + 1.5)
        self._block(self.wood, ix0, stair_x0 - 0.1, iy1 - 0.6, iy1, L + 0.6, L + 1.05, (0.46, 0.36, 0.26, 1.0))
        b.add(ix0, stair_x0 - 0.1, iy1 - 0.6, iy1, L, L + 1.05)
        for k in range(10):
            hx = ix0 + 0.3 + k * 0.52
            self.plain.add_mesh(blob(0.28, 0.24, 0.13, seed=int(self.rng.integers(1 << 30)), subdiv=1, rough=0.35,
                                     color=HAY).transformed(mat_translate(hx, iy1 - 0.3, L + 1.05)))
        # straw on the floor of the stalls
        for k in range(26):
            px = self.rng.uniform(ix0 + 0.3, stair_x0 - 0.4)
            py = self.rng.uniform(iy1 - 3.2, iy1 - 0.8)
            self.plain.add_mesh(blob(0.45, 0.35, 0.05, seed=int(self.rng.integers(1 << 30)), subdiv=1, rough=0.3,
                                     color=(0.80, 0.70, 0.40, 1.0)).transformed(mat_translate(px, py, L + 0.01)))
        self.stalls = [((ix0 + part_x) * 0.5, iy1 - 1.95), ((part_x + stair_x0) * 0.5 - 0.05, iy1 - 1.95)]
        # the loft: a floor of boards over all of it, but for the stair's opening
        lz = L + LOFT
        hole = (stair_x0, ix1, iy0 + 0.25, iy0 + 0.25 + STEPS * 0.40)
        self._block(self.wood, ix0, stair_x0, iy0, iy1, lz - 0.15, lz, PLANK, 0.8)
        self._block(self.wood, stair_x0, ix1, hole[3], iy1, lz - 0.15, lz, PLANK, 0.8)
        self._block(self.wood, stair_x0, ix1, iy0, hole[2], lz - 0.15, lz, PLANK, 0.8)
        b.add(ix0, stair_x0, iy0, iy1, lz - 0.15, lz)
        b.add(stair_x0, ix1, hole[3], iy1, lz - 0.15, lz)
        b.add(stair_x0, ix1, iy0, hole[2], lz - 0.15, lz)
        for k in range(4):                                  # the beams that carry it
            bxk = ix0 + 0.4 + k * 2.6
            self.wood.add_mesh(box(0.18, iy1 - iy0, 0.2, (min(bxk, stair_x0 - 0.2), sy_, lz - 0.25), TIMBER))
        # the stair: steps up along the east wall, from the small door to the loft
        rise = LOFT / STEPS
        for k in range(STEPS):
            s0 = hole[2] + k * 0.40
            top = L + rise * (k + 1)
            self._block(self.wood, stair_x0 + 0.05, ix1, s0, s0 + 0.42, top - 0.08, top, PLANK)
            b.add(stair_x0 + 0.05, ix1, s0, s0 + 0.40, L, top)
        self.wood.add_mesh(tube([(stair_x0 + 0.05, hole[2], L + 1.0), (stair_x0 + 0.05, hole[3], lz + 1.0)], [0.04, 0.04],
                                segs=5, color=TIMBER))
        self.colliders.append(Collider(stair_x0 + 0.05, hole[2] + 0.1, 0.05, L, L + 1.0, "post"))
        self.stair = ((stair_x0 + ix1) * 0.5, hole[2] - 0.6, L, (stair_x0 + ix1) * 0.5, hole[3] + 0.6, lz)
        # what is kept up there: bales of hay, sacks of grain, crates, a barrel, rope, a scythe and a rake
        for k, (cx, cy, nz) in enumerate(((ix0 + 0.8, iy1 - 0.7, 3), (ix0 + 2.2, iy1 - 0.7, 3), (ix0 + 3.6, iy1 - 0.7, 2),
                                          (ix0 + 0.8, iy1 - 2.0, 2), (ix0 + 2.2, iy1 - 2.0, 1), (ix0 + 0.8, iy0 + 0.8, 2))):
            for j in range(nz):
                tone = self.rng.uniform(0.92, 1.05)
                self._block(self.plain, cx - 0.6, cx + 0.6, cy - 0.4, cy + 0.4, lz + j * 0.5, lz + j * 0.5 + 0.48,
                            (HAY[0] * tone, HAY[1] * tone, HAY[2] * tone, 1.0))
                for sx in (-0.3, 0.3):
                    self._block(self.plain, cx + sx - 0.02, cx + sx + 0.02, cy - 0.41, cy + 0.41, lz + j * 0.5 + 0.02,
                                lz + j * 0.5 + 0.5, (0.45, 0.35, 0.22, 1.0))
            b.add(cx - 0.6, cx + 0.6, cy - 0.4, cy + 0.4, lz, lz + nz * 0.5)
        for k in range(5):
            px, py = ix0 + 3.0 + (k % 3) * 0.55, iy0 + 0.6 + (k // 3) * 0.6
            sack = ellipsoid(0.26, 0.22, 0.36, 8, 6, (0.78, 0.70, 0.54, 1.0), (px, py, lz + 0.34))
            sack.add_mesh(tube([(px, py, lz + 0.66), (px, py, lz + 0.78)], [0.05, 0.02], segs=5, color=(0.70, 0.62, 0.46, 1.0)))
            self.plain.add_mesh(sack)
            self.colliders.append(Collider(px, py, 0.26, lz, lz + 0.7, "prop"))
        for k, (cx, cy) in enumerate(((ix0 + 4.8, iy0 + 0.6), (ix0 + 4.8, iy1 - 0.6))):
            self._block(self.wood, cx - 0.4, cx + 0.4, cy - 0.35, cy + 0.35, lz, lz + 0.6, (0.50, 0.38, 0.26, 1.0))
            b.add(cx - 0.4, cx + 0.4, cy - 0.35, cy + 0.35, lz, lz + 0.6)
        self.wood.add_mesh(tube([(ix0 + 0.15, iy0 + 2.0, lz + 1.8), (ix0 + 0.15, iy0 + 2.4, lz + 0.1)], [0.03, 0.03], segs=4,
                                color=TIMBER))
        self.plain.add_mesh(tube([(ix0 + 0.12, iy0 + 2.4, lz + 0.1), (ix0 + 0.12, iy0 + 2.9, lz + 0.05)], [0.012, 0.003],
                                 segs=4, color=(0.60, 0.60, 0.62, 1.0)))
        coil = Mesh()
        for k in range(5):
            coil.add_mesh(tube([(math.cos(a) * (0.25 - k * 0.02), math.sin(a) * (0.25 - k * 0.02), 0.03 + k * 0.03)
                                for a in np.linspace(0.0, math.tau, 13)], [0.025] * 13, segs=4, color=(0.66, 0.56, 0.38, 1.0)))
        self.plain.add_mesh(coil.transformed(mat_translate(ix0 + 4.0, iy1 - 1.6, lz)))
        self.loft = (ix0 + 2.8, sy_, lz)
        # before it: a water trough, a pile of firewood against the west wall
        tx, ty = x0 + 3.0, y0 - 1.6
        self._block(self.wood, tx - 1.0, tx + 1.0, ty - 0.3, ty + 0.3, L, L + 0.6, (0.44, 0.34, 0.24, 1.0))
        self.plain.add_mesh(box(1.86, 0.46, 0.02, (tx, ty, L + 0.5), (0.20, 0.28, 0.30, 1.0)))
        self.colliders.append(Collider(tx - 0.55, ty, 0.36, L, L + 0.6, "prop"))
        self.colliders.append(Collider(tx + 0.55, ty, 0.36, L, L + 0.6, "prop"))
        for k in range(30):
            row, col = divmod(k, 10)
            log = cylinder(0.11, 0.11, 0.8, 7, cap_bottom=True, cap_top=True, color=(0.52, 0.40, 0.28, 1.0))
            log.transform(mat_chain(mat_translate(x0 - 0.5, y0 + 1.0 + col * 0.22 + (row % 2) * 0.11, L + 0.12 + row * 0.2),
                                    mat_rot_x(90.0), mat_rot_y(90.0), mat_translate(0.0, 0.0, -0.4)))
            self.wood.add_mesh(log)
        for k in range(4):
            self.colliders.append(Collider(x0 - 0.5, y0 + 1.3 + k * 0.6, 0.42, L, L + 0.75, "prop"))
        return b

    # ------------------------------------------------------------------ the garden
    def _fence(self, x0, x1, y0, y1, gate):
        """Posts and two rails round a rectangle, with a gap (a, b) in its western side for a gate."""
        ter = self.ter
        sides = (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0)))
        for (ax, ay), (bx, by) in sides:
            ln = math.hypot(bx - ax, by - ay)
            n = max(1, int(round(ln / 2.0)))
            pts = [(ax + (bx - ax) * k / n, ay + (by - ay) * k / n) for k in range(n + 1)]
            for (px, py), (qx, qy) in zip(pts[:-1], pts[1:]):
                if ax == bx == x0 and gate[0] < (py + qy) * 0.5 < gate[1]:
                    continue
                zp, zq = ter.height(px, py), ter.height(qx, qy)
                for h in (0.45, 0.95):
                    self.wood.add_mesh(tube([(px, py, zp + h), (qx, qy, zq + h)], [0.035, 0.035], segs=4, color=TIMBER))
                k = 0.0
                while k < 1.0:
                    cx, cy = px + (qx - px) * k, py + (qy - py) * k
                    self.colliders.append(Collider(cx, cy, 0.08, zp - 0.3, zp + 1.05, "rail"))
                    k += 0.2
            for px, py in pts:
                if ax == bx == x0 and gate[0] - 0.1 < py < gate[1] + 0.1 and not (abs(py - gate[0]) < 0.6 or abs(py - gate[1]) < 0.6):
                    continue
                self._post(self.wood, px, py, ter.height(px, py), 1.1, 0.06)

    def _garden(self, rect):
        x0, x1, y0, y1 = rect
        ter = self.ter
        rng = self.rng
        gate = ((y0 + y1) * 0.5 + 1.5, (y0 + y1) * 0.5 + 3.5)   # (the fence's segment there is left out)
        self.garden_gate = (x0 - 0.8, (y0 + y1) * 0.5 + 3.0)
        self._fence(x0, x1, y0, y1, gate)
        self.rows = {}                                      # crop: [(x, y0, y1)] the rows it grows in
        # rows run north to south; each crop has a strip of them, with a path down the middle of the garden
        strips = (("potato", x0 + 1.0, x0 + 7.4), ("cabbage", x0 + 8.0, x0 + 12.6), ("beetroot", x0 + 13.2, x0 + 17.0),
                  ("pumpkin", x0 + 17.8, x1 - 0.8))
        for crop, a, b_ in strips:
            gap = 1.6 if crop == "pumpkin" else 0.75
            xs = np.arange(a, b_ + 0.01, gap)
            self.rows[crop] = [(float(x), y0 + 1.0, y1 - 1.0) for x in xs]
        plant = {"potato": self._potato_plant, "cabbage": self._cabbage, "beetroot": self._beetroot,
                 "pumpkin": self._pumpkin}
        dug = self.rows["potato"][:3]                       # the rows they have dug already
        self.dug = dug
        self.work_rows = self.rows["potato"][3:5]           # the rows they are digging now
        for crop, rows in self.rows.items():
            for x, ya, yb in rows:
                step = {"potato": 0.55, "cabbage": 0.6, "beetroot": 0.3, "pumpkin": 1.8}[crop]
                y = ya + rng.uniform(0.0, step * 0.5)
                # (a ridge of earth along the row)
                zr = ter.height(x, (ya + yb) * 0.5)
                ridge = blob(0.22, (yb - ya) * 0.5, 0.07, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.08,
                             color=(0.42, 0.32, 0.22, 1.0))
                ridge.translate(x, (ya + yb) * 0.5, zr)
                self.plain.add_mesh(ridge)
                is_dug = (x, ya, yb) in dug
                working = (x, ya, yb) in self.work_rows
                while y < yb:
                    z = ter.height(x, y) + 0.06
                    jx, jy = x + rng.normal(0.0, 0.04), y + rng.normal(0.0, 0.04)
                    if is_dug or (working and y < (ya + yb) * 0.5):
                        if rng.random() < 0.55:             # potatoes left lying on the earth to dry
                            for _ in range(int(rng.integers(1, 4))):
                                self.plain.add_mesh(self._potato(jx + rng.normal(0, 0.12), jy + rng.normal(0, 0.12), z, rng))
                        if rng.random() < 0.4:              # the withered tops pulled out
                            self.plain.add_mesh(self._withered(jx + 0.2, jy, z, rng))
                    else:
                        self.plain.add_mesh(plant[crop](jx, jy, z, rng))
                    y += step * rng.uniform(0.85, 1.15)
        # baskets: one full of potatoes by the dug rows, one with beetroot, and a sack
        self.baskets = []
        for bx, by, fill in ((dug[-1][0] + 0.37, y0 + 3.0, "potato"), (x0 + 13.0, y0 + 2.0, "beetroot"),
                             (self.work_rows[0][0] + 0.4, (y0 + y1) * 0.5 - 0.6, "potato")):
            bz = ter.height(bx, by)
            bk = cylinder(0.26, 0.30, 0.34, 12, cap_bottom=True, cap_top=False, color=(0.62, 0.48, 0.28, 1.0))
            bk.translate(bx, by, bz)
            bk.double_sided()
            self.plain.add_mesh(bk)
            for k in range(9):
                a = k * 2.4
                r = 0.18 * math.sqrt((k + 0.5) / 9.0)
                if fill == "potato":
                    self.plain.add_mesh(self._potato(bx + math.cos(a) * r, by + math.sin(a) * r, bz + 0.28, rng))
                else:
                    self.plain.add_mesh(ellipsoid(0.055, 0.055, 0.05, 7, 5, (0.45, 0.06, 0.14, 1.0),
                                                  (bx + math.cos(a) * r, by + math.sin(a) * r, bz + 0.3)))
            self.colliders.append(Collider(bx, by, 0.3, bz, bz + 0.36, "prop"))
            self.baskets.append((bx, by, bz))
        # the work places: where the man digs and where the boy gathers (x, y, z, yaw)
        wx = self.work_rows[0][0]
        my = (y0 + y1) * 0.5
        self.dig_spot = (wx + 0.05, my - 0.3, ter.height(wx, my), 0.0)
        bx_ = self.work_rows[1][0] if len(self.work_rows) > 1 else wx + 0.75
        self.gather_spot = (bx_ - 0.35, my - 2.2, ter.height(bx_, my - 2.2), 0.0)

    def _potato(self, x, y, z, rng):
        s = rng.uniform(0.75, 1.2)
        return ellipsoid(0.045 * s, 0.035 * s, 0.03 * s, 6, 4, (0.72, 0.58, 0.38, 1.0), (x, y, z + 0.01))

    def _withered(self, x, y, z, rng):
        m = Mesh()
        for k in range(4):
            a = rng.uniform(0.0, math.tau)
            m.add_mesh(tube([(x, y, z), (x + math.cos(a) * 0.3, y + math.sin(a) * 0.3, z + 0.04)], [0.012, 0.006], segs=3,
                            color=(0.46, 0.42, 0.24, 1.0)))
        return m

    def _leaf(self, x, y, z, a, lean, length, width, color):
        """A flat leaf from (x, y, z), pointing at angle a, leaning up by `lean` degrees."""
        ca, sa = math.cos(a), math.sin(a)
        up = math.sin(math.radians(lean))
        out = math.cos(math.radians(lean))
        tip = (x + ca * out * length, y + sa * out * length, z + up * length)
        mid = (x + ca * out * length * 0.5, y + sa * out * length * 0.5, z + up * length * 0.55)
        px, py = -sa * width * 0.5, ca * width * 0.5
        m = Mesh()
        p = [(x, y, z), (mid[0] + px, mid[1] + py, mid[2]), tip, (mid[0] - px, mid[1] - py, mid[2])]
        m.add(np.array(p), np.array([(0.0, 0.0, 1.0)] * 4), np.array([(0, 0), (1, 0), (1, 1), (0, 1)], dtype=float),
              [(0, 1, 2), (0, 2, 3)], color)
        return m

    def _potato_plant(self, x, y, z, rng):
        m = Mesh()
        g = rng.uniform(0.85, 1.05)
        for k in range(9):
            a = rng.uniform(0.0, math.tau)
            h = rng.uniform(0.15, 0.4)
            m.add_mesh(self._leaf(x + rng.normal(0, 0.05), y + rng.normal(0, 0.05), z + h, a, rng.uniform(-10.0, 35.0),
                                  rng.uniform(0.18, 0.28), 0.14, (0.26 * g, 0.48 * g, 0.18 * g, 1.0)))
            m.add_mesh(tube([(x, y, z), (x + math.cos(a) * 0.05, y + math.sin(a) * 0.05, z + h)], [0.01, 0.008], segs=3,
                            color=(0.30, 0.44, 0.20, 1.0)))
        for k in range(int(rng.integers(0, 4))):            # a few white flowers
            m.add_mesh(ellipsoid(0.022, 0.022, 0.012, 5, 3, (0.94, 0.92, 0.86, 1.0),
                                 (x + rng.normal(0, 0.1), y + rng.normal(0, 0.1), z + rng.uniform(0.42, 0.5))))
        return m

    def _cabbage(self, x, y, z, rng):
        m = Mesh()
        s = rng.uniform(0.85, 1.15)
        for k in range(7):
            a = k * 0.9 + rng.uniform(-0.2, 0.2)
            m.add_mesh(self._leaf(x, y, z + 0.06, a, rng.uniform(15.0, 35.0), 0.32 * s, 0.26 * s, (0.40, 0.58, 0.40, 1.0)))
        m.add_mesh(ellipsoid(0.15 * s, 0.15 * s, 0.13 * s, 10, 7, (0.74, 0.84, 0.62, 1.0), (x, y, z + 0.14 * s)))
        return m

    def _beetroot(self, x, y, z, rng):
        m = Mesh()
        m.add_mesh(ellipsoid(0.05, 0.05, 0.045, 7, 5, (0.42, 0.05, 0.14, 1.0), (x, y, z + 0.01)))
        for k in range(6):
            a = rng.uniform(0.0, math.tau)
            m.add_mesh(self._leaf(x, y, z + 0.03, a, rng.uniform(50.0, 75.0), rng.uniform(0.26, 0.36), 0.11,
                                  (0.18, 0.34, 0.14, 1.0)))
            m.add_mesh(tube([(x, y, z + 0.03), (x + math.cos(a) * 0.04, y + math.sin(a) * 0.04, z + 0.16)], [0.008, 0.006],
                            segs=3, color=(0.62, 0.08, 0.16, 1.0)))
        return m

    def _pumpkin(self, x, y, z, rng):
        m = Mesh()
        for k in range(6):                                  # the big leaves of the vine round it
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(0.3, 0.8)
            lx, ly = x + math.cos(a) * r, y + math.sin(a) * r
            m.add_mesh(self._leaf(lx, ly, z + 0.12, a + rng.uniform(-1.0, 1.0), rng.uniform(5.0, 20.0), 0.42, 0.38,
                                  (0.24, 0.44, 0.18, 1.0)))
            m.add_mesh(tube([(x, y, z + 0.03), (lx, ly, z + 0.04)], [0.015, 0.012], segs=3, color=(0.32, 0.46, 0.20, 1.0)))
        s = rng.uniform(0.75, 1.25)
        if rng.random() < 0.85:
            px, py = x + rng.normal(0.0, 0.15), y + rng.normal(0.0, 0.15)
            pk = ellipsoid(0.22 * s, 0.22 * s, 0.17 * s, 14, 8, (0.90, 0.48, 0.10, 1.0), (0.0, 0.0, 0.0))
            ang = np.arctan2(pk.pos[:, 1], pk.pos[:, 0])
            k_ = 1.0 - 0.07 * np.abs(np.sin(ang * 4.0))     # its ribs
            pk.pos[:, 0] *= k_
            pk.pos[:, 1] *= k_
            pk.col[:, :3] *= (0.85 + 0.15 * k_)[:, None]
            pk.translate(px, py, z + 0.12 * s)
            m.add_mesh(pk)
            m.add_mesh(tube([(px, py, z + 0.27 * s), (px + 0.02, py, z + 0.34 * s)], [0.02, 0.014], segs=4,
                            color=(0.40, 0.42, 0.22, 1.0)))
            self.colliders.append(Collider(px, py, 0.22 * s, z - 0.2, z + 0.3 * s, "prop"))
        return m

    def _hemp(self, rect):
        """A field of hemp: tall stalks with hand-shaped leaves, in rows."""
        x0, x1, y0, y1 = rect
        ter = self.ter
        rng = self.rng
        protos = [self._hemp_plant(np.random.default_rng(cfg.WORLD_SEED + 311 + k)) for k in range(5)]
        n = 0
        x = x0 + 0.5
        while x < x1 - 0.3:
            y = y0 + 0.4 + rng.uniform(0.0, 0.3)
            while y < y1 - 0.3:
                px, py = x + rng.normal(0.0, 0.08), y + rng.normal(0.0, 0.08)
                s = rng.uniform(0.8, 1.15)
                self.plain.add_mesh(protos[int(rng.integers(len(protos)))].transformed(
                    mat_chain(mat_translate(px, py, ter.height(px, py) - 0.03), mat_rot_z(rng.uniform(0.0, 360.0)), mat_scale(s))))
                y += rng.uniform(0.55, 0.75)
                n += 1
            x += 0.8
        self.hemp_count = n
        # (it stands too thick to walk through quickly, but one can push through: no colliders)
        self.hemp_rect = rect

    def _hemp_plant(self, rng):
        m = Mesh()
        tall = rng.uniform(1.8, 2.4)
        m.add_mesh(tube([(0.0, 0.0, 0.0), (rng.normal(0, 0.04), rng.normal(0, 0.04), tall)], [0.018, 0.008], segs=4,
                        color=(0.40, 0.50, 0.24, 1.0)))
        green = (0.22, 0.42, 0.16, 1.0)
        for tier in range(6):
            z = tall * (0.30 + 0.13 * tier)
            spread = 0.34 * (1.0 - tier * 0.12)
            for side in range(2):
                base = rng.uniform(0.0, math.tau) if side == 0 else base + math.pi
                for k in range(7):                          # one hand: seven narrow leaflets
                    a = base + (k - 3) * 0.32
                    ln = spread * (1.0 - abs(k - 3) * 0.18)
                    m.add_mesh(self._leaf(0.0, 0.0, z, a, rng.uniform(-5.0, 25.0), ln, 0.045, green))
        for k in range(3):                                  # the flowering top
            m.add_mesh(ellipsoid(0.05, 0.05, 0.14, 6, 4, (0.36, 0.50, 0.22, 1.0), (rng.normal(0, 0.03), rng.normal(0, 0.03),
                                                                                    tall - 0.05 + k * 0.06)))
        return m

    # ------------------------------------------------------------------ the yard
    def _yard(self):
        """A chopping block with an axe in it, a cart, a well."""
        ter = self.ter
        L = self.level
        yx, yy = cfg.FARM["yard"]
        # the well
        wx, wy = yx + 3.5, yy + 3.0
        ring = Mesh()
        for k in range(14):
            a = k / 14.0 * math.tau
            for j in range(3):
                st = blob(0.22, 0.16, 0.13, seed=int(self.rng.integers(1 << 30)), subdiv=1, rough=0.2, uv_scale=0.8)
                st.transform(mat_chain(mat_translate(wx + math.cos(a + j * 0.2) * 0.85, wy + math.sin(a + j * 0.2) * 0.85,
                                                     L + 0.12 + j * 0.24), mat_rot_z(math.degrees(a))))
                ring.add_mesh(st)
        ring.tint((0.72, 0.70, 0.66))
        self.stone.add_mesh(ring)
        self.stone.add_mesh(box(1.4, 1.4, 0.02, (wx, wy, L + 0.5), (0.05, 0.06, 0.07, 1.0)))
        for s in (-1.0, 1.0):
            self._post(self.wood, wx + s * 0.95, wy, L, 2.0, 0.07, solid=False)
        self.wood.add_mesh(tube([(wx - 1.05, wy, L + 1.75), (wx + 1.05, wy, L + 1.75)], [0.06, 0.06], segs=6, cap_start=True,
                                cap_end=True, color=TIMBER))
        self.wood.add_mesh(tube([(wx + 0.2, wy, L + 1.7), (wx + 0.2, wy, L + 1.0)], [0.008, 0.008], segs=3, color=TIMBER))
        bucket = cylinder(0.14, 0.12, 0.24, 10, cap_bottom=True, cap_top=False, color=(0.45, 0.34, 0.22, 1.0))
        bucket.translate(wx + 0.2, wy, L + 0.76)
        bucket.double_sided()
        self.wood.add_mesh(bucket)
        self.colliders.append(Collider(wx, wy, 1.1, L - 0.3, L + 0.85, "rock"))
        self.well = (wx, wy, L)
        # a chopping block with an axe stuck in it, and split wood round it
        cx, cy = yx - 4.0, yy + 4.5
        blk = cylinder(0.32, 0.30, 0.55, 10, cap_top=True, color=(0.55, 0.42, 0.28, 1.0))
        blk.translate(cx, cy, L)
        self.wood.add_mesh(blk)
        self.wood.add_mesh(tube([(cx + 0.05, cy, L + 0.58), (cx + 0.35, cy + 0.1, L + 1.1)], [0.025, 0.022], segs=5,
                                color=(0.42, 0.30, 0.18, 1.0)))
        self.colliders.append(Collider(cx, cy, 0.34, L, L + 0.55, "prop"))
        for k in range(7):
            a = self.rng.uniform(0.0, math.tau)
            pc = box(0.1, 0.4, 0.1, color=(0.66, 0.52, 0.36, 1.0))
            pc.transform(mat_chain(mat_translate(cx + math.cos(a) * 0.7, cy + math.sin(a) * 0.7, L + 0.05),
                                   mat_rot_z(math.degrees(a) + self.rng.normal(0, 30))))
            self.wood.add_mesh(pc)
        # a hand cart by the stable
        hx, hy = cfg.FARM["stable"][0] + 6.2, cfg.FARM["stable"][1] - 6.0
        cart = Mesh()
        cart.add_mesh(box(1.5, 1.0, 0.06, (0.0, 0.0, 0.55), PLANK))
        for s in (-1.0, 1.0):
            cart.add_mesh(box(1.5, 0.05, 0.35, (0.0, s * 0.5, 0.75), PLANK))
            wh = cylinder(0.42, 0.42, 0.06, 14, cap_bottom=True, cap_top=True, color=(0.40, 0.30, 0.20, 1.0))
            wh.transform(mat_chain(mat_translate(0.1, s * 0.58, 0.42), mat_rot_x(90.0), mat_translate(0.0, 0.0, -0.03)))
            cart.add_mesh(wh)
        cart.add_mesh(tube([(-0.75, -0.35, 0.58), (-1.9, -0.3, 0.1)], [0.035, 0.03], segs=4, color=TIMBER))
        cart.add_mesh(tube([(-0.75, 0.35, 0.58), (-1.9, 0.3, 0.1)], [0.035, 0.03], segs=4, color=TIMBER))
        for k in range(6):                                  # a load of sacks
            cart.add_mesh(ellipsoid(0.22, 0.32, 0.16, 8, 5, (0.78, 0.70, 0.54, 1.0), (-0.4 + (k % 3) * 0.4, -0.2 + (k // 3) * 0.4,
                                                                                    0.74)))
        cart.transform(mat_chain(mat_translate(hx, hy, L), mat_rot_z(20.0)))
        self.wood.add_mesh(cart)
        self.colliders.append(Collider(hx, hy, 0.9, L, L + 1.0, "prop"))
        self._dung_heap()

    def _dung_heap(self):
        """The dung heap west of the stable, in a frame of planks: where the saltpetre grows, white crusts
        along the foot of the boards (pickups.world_spawns lays it there)."""
        L = self.level
        sx_, sy_ = cfg.FARM["stable"]
        dx, dy = sx_ - cfg.FARM["stable_size"][0] * 0.5 - 3.2, sy_ + 0.8
        self.colliders.append(Collider(dx, dy, 1.2, L - 0.3, L + 0.6, "prop"))
        self.dung = (dx, dy, L)
        from .personfile import read_static
        model = read_static("models/dung_heap.glb")         # (made in Blender: tools/models/powder.py)
        if model is not None:
            self.plain.add_mesh(model.transformed(mat_translate(dx, dy, L)))
            return
        rng = np.random.default_rng(cfg.WORLD_SEED + 715)
        dung = (0.30, 0.22, 0.14, 1.0)
        for k in range(5):
            self.plain.add_mesh(blob(rng.uniform(0.6, 0.9), rng.uniform(0.5, 0.7), rng.uniform(0.25, 0.42),
                                     seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.35, color=dung)
                                .transformed(mat_translate(dx + rng.uniform(-0.5, 0.5), dy + rng.uniform(-0.5, 0.5), L)))
        for k in range(12):                                 # old straw in it
            self.plain.add_mesh(blob(0.25, 0.18, 0.04, seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.3,
                                     color=(0.62, 0.52, 0.30, 1.0))
                                .transformed(mat_translate(dx + rng.uniform(-0.9, 0.9), dy + rng.uniform(-0.8, 0.8),
                                                           L + rng.uniform(0.15, 0.40))))
        # the frame on three sides (open to the east, where the barrow comes in)
        for x0, x1, y0, y1 in ((dx - 1.3, dx - 1.22, dy - 1.2, dy + 1.2), (dx - 1.3, dx + 1.3, dy + 1.12, dy + 1.2),
                               (dx - 1.3, dx + 1.3, dy - 1.2, dy - 1.12)):
            self._block(self.wood, x0, x1, y0, y1, L - 0.1, L + 0.7, PLANK)
        # the white crust at the foot of the boards
        for k in range(14):
            side = k % 3
            t = rng.uniform(-1.0, 1.0)
            px, py = ((dx - 1.17, dy + t * 1.0), (dx + t * 1.1, dy + 1.07), (dx + t * 1.1, dy - 1.07))[side]
            self.plain.add_mesh(blob(rng.uniform(0.08, 0.16), rng.uniform(0.06, 0.12), rng.uniform(0.02, 0.04),
                                     seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.4, color=(0.88, 0.87, 0.82, 1.0))
                                .transformed(mat_translate(px, py, L + 0.01)))

    def destroy(self):
        self.root.removeNode()
