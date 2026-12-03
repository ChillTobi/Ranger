"""Rock work on top of the land: the ceiling and the boulders of the bear's cave, the stones along
the trail to the pass and in the river, the wall of the lookout and the eagles' nest. The land itself
(the cave's floor, the trail, the shelf, the crag, the river's bed) is shaped in terrain.py."""
import math

import numpy as np

from . import config as cfg
from .mathutil import heading_to, mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_translate
from .meshgen import Mesh, blob, box, cylinder, ellipsoid, quad, tube
from .texgen import bark_u
from .vegetation import Collider, boulder, make_log


def _rock(mesh, tone=1.0, moss=1.0, dark_below=0.55):
    """Colour a boulder: a little moss on top, darker underneath."""
    up = mesh.nrm[:, 2]
    top = np.clip(up, 0.0, 1.0) * moss
    low = 1.0 - (1.0 - dark_below) * np.clip(-up * 1.4 + 0.2, 0.0, 1.0)
    mesh.col[:, 0] *= tone * (0.90 - 0.16 * top) * low     # (multiplied: a rock made in Blender keeps
    mesh.col[:, 1] *= tone * (0.90 + 0.03 * top) * low     # its own crevices and lichen)
    mesh.col[:, 2] *= tone * (0.88 - 0.26 * top) * low
    return mesh


class CaveRoof:
    """The mountain over the bear's cave as something solid, for the collision code (it answers the
    same questions as the tower): it stops arrows and sight, and whoever walks on the mountain above
    walks over the cave instead of falling into it. Its shape is the land's own: the surface the
    mountain has without the cut, and the cave's ceiling under it (see terrain.py)."""
    keeps_animals_out = False

    def __init__(self, terrain, cave=None):
        self.ter = terrain
        cave = terrain.cave if cave is None else cave
        self.cave = cave
        gx, gy = cave["gate"]
        bx, by = cave["back"]
        self.cx, self.cy = (gx + bx) * 0.5, (gy + by) * 0.5
        self.reach = math.hypot(bx - gx, by - gy) * 0.5 + 9.0

    def solids(self, x, y):
        span = self.ter.roof_span(x, y)
        return (span,) if span is not None else ()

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
                return ox, oy                           # into the rock from the side: no further
        return nx, ny


class IceBridge:
    """The bridge of ice over the canyon: an arch from the ice north of the trail to the ice south of
    it, thin in the middle. For the collision code it is something solid like the tower: it carries
    whoever walks over it, and stops an arrow; whoever walks under it has room over his head."""
    keeps_animals_out = False

    def __init__(self, terrain):
        b = cfg.ICE_BRIDGE
        pts = cfg.GLACIER_TRAIL
        for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
            if x0 <= b["x"] <= x1:
                break
        t = (b["x"] - x0) / (x1 - x0)
        self.cx, self.cy = b["x"], y0 + (y1 - y0) * t
        ln = math.hypot(x1 - x0, y1 - y0)
        self.ax, self.ay = -(y1 - y0) / ln, (x1 - x0) / ln     # along the bridge, northwards: square to the trail
        self.half = b["half"]
        self.half_w = b["width"] * 0.5
        self.reach = self.half + 2.0
        self.z_south = terrain.height(self.cx - self.ax * self.half, self.cy - self.ay * self.half)
        self.z_north = terrain.height(self.cx + self.ax * self.half, self.cy + self.ay * self.half)

    def local(self, x, y):
        """(along the bridge from its middle, northwards; across it)."""
        dx, dy = x - self.cx, y - self.cy
        return dx * self.ax + dy * self.ay, dx * self.ay - dy * self.ax

    def world(self, s, t):
        return self.cx + self.ax * s + self.ay * t, self.cy + self.ay * s - self.ax * t

    def profile(self, s):
        """Its underside and its top at s metres from the middle."""
        u = max(-1.0, min(1.0, s / self.half))
        top = self.z_south + (self.z_north - self.z_south) * (u + 1.0) * 0.5 + 0.6 * (1.0 - u * u)
        return top - (1.7 + 2.6 * u * u), top

    def solids(self, x, y):
        s, t = self.local(x, y)
        if abs(s) > self.half or abs(t) > self.half_w:
            return ()
        return (self.profile(s),)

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
                return ox, oy                           # into the ice from the side: no further
        return nx, ny


class Landmarks:
    def __init__(self, gfx, terrain, parent):
        self.gfx = gfx
        self.terrain = terrain
        self.colliders = []
        self.root = parent.attachNewNode("landmarks")
        self.rng = np.random.default_rng(cfg.WORLD_SEED + 41)
        rocks = Mesh()
        self._cave(rocks)
        self._trail(rocks)
        self._lookout(rocks)
        self._river(rocks)
        self._high(rocks)
        self._mine(rocks)
        self._diggings(rocks)
        rock_np = self.root.attachNewNode(rocks.to_node("landmark_rocks"))
        rock_np.setShader(gfx.shaders.get("object"))
        rock_np.setTexture(gfx.tex.rock)
        self._wood()
        self._ice()

    # ------------------------------------------------------------------ the bear's cave
    def _ceiling(self, rocks, cave=None):
        """The underside of the mountain over a tunnel, and the face of rock over its mouth."""
        ter = self.terrain
        polys, edge = ter.roof_patch(cave)
        e = 0.4
        pos, nrm, uv, tri = [], [], [], []
        for poly in polys:
            base = len(pos)
            for x, y in poly:
                z = ter.ceiling_at(x, y)
                pos.append((x, y, z))
                g = np.array([(ter.ceiling_at(x + e, y) - ter.ceiling_at(x - e, y)) / (2 * e),
                              (ter.ceiling_at(x, y + e) - ter.ceiling_at(x, y - e)) / (2 * e), -1.0])
                nrm.append(g / np.linalg.norm(g))
                uv.append((x * 0.22, y * 0.22))
            for k in range(1, len(poly) - 1):
                tri.append((base, base + k + 1, base + k))      # seen from below
        m = Mesh()
        m.add(np.array(pos, dtype=np.float32), np.array(nrm, dtype=np.float32), np.array(uv, dtype=np.float32),
              np.array(tri, dtype=np.uint32), (0.62, 0.61, 0.58, 1.0))
        rocks.add_mesh(m)
        # over the mouth, where the skin of the mountain is cut off, a face of rock closes the gap
        # between it and the ceiling
        face = Mesh()
        for (x0, y0), (x1, y1) in edge:
            p0 = (x0, y0, ter.ceiling_at(x0, y0))
            p1 = (x1, y1, ter.ceiling_at(x1, y1))
            p2 = (x1, y1, ter.roof_at(x1, y1) + 0.01)
            p3 = (x0, y0, ter.roof_at(x0, y0) + 0.01)
            if p2[2] - p1[2] < 0.02 and p3[2] - p0[2] < 0.02:
                continue
            q = quad(p0, p1, p2, p3, (0.88, 0.87, 0.84, 1.0))
            q.uv[:, 0] = [(x0 + y0) * 0.3, (x1 + y1) * 0.3, (x1 + y1) * 0.3, (x0 + y0) * 0.3]
            q.uv[:, 1] = [p0[2] * 0.3, p1[2] * 0.3, p2[2] * 0.3, p3[2] * 0.3]
            face.add_mesh(q)
        if face.count:
            face.double_sided()
            rocks.add_mesh(face)

    def _cave(self, rocks):
        ter = self.terrain
        rng = self.rng
        cave = ter.cave
        ux, uy = cave["dir"]
        floor = cave["floor"]
        m0 = cfg.CAVE_MOUTH_R
        lip = cave["lip_r"]
        gate = cave["gate_r"]
        turn = cfg.CAVE_ANGLE - 90.0                # a boulder's own x axis lies across the cave

        def at(along, side):
            return ux * along - uy * side, uy * along + ux * side

        self._ceiling(rocks)
        # a slab of rock lies over the way in, sunk into the cliff; nobody bumps his head on it
        m = boulder(3.7, 1.15, 0.85, seed=12, subdiv=3, rough=0.16, uv_scale=0.22, freq=1.7)
        x, y = at(lip + 0.45, 0.0)
        m.transform(mat_chain(mat_translate(x, y, floor + 3.35 + 0.85), mat_rot_z(turn)))
        _rock(m, 1.0, 0.25, 0.45)
        rocks.add_mesh(m)
        # boulders at the feet of the cliff on both sides of the way in, and on the flat before it
        for along, side, s, solid in ((lip - 0.9, 4.6, 1.5, True), (lip - 1.3, -4.5, 1.3, True),
                                      (gate + 0.6, 6.4, 1.1, True), (gate - 1.6, -6.3, 0.9, True),
                                      (gate - 3.4, 4.6, 0.6, True)):
            m = boulder(s, s * rng.uniform(0.8, 1.1), s * rng.uniform(0.62, 0.85), seed=int(rng.integers(1 << 30)),
                     subdiv=2, rough=0.26, uv_scale=0.4)
            x, y = at(along, side)
            while ter.height(x, y) > floor + 0.7 and along > gate - 6.0:     # down to the foot of the cliff
                along -= 0.25
                x, y = at(along, side)
            z = ter.height(x, y)
            m.transform(mat_chain(mat_translate(x, y, z + s * 0.25), mat_rot_z(rng.random() * 360.0)))
            _rock(m, rng.uniform(0.78, 0.95))
            rocks.add_mesh(m)
            if solid:
                self.colliders.append(Collider(x, y, s * 0.82, z - 0.5, z + s * 0.85, "rock"))
        # what a bear leaves lying about
        bones = Mesh()
        white = (0.86, 0.83, 0.74, 1.0)
        for along, side, ln, yaw in ((m0 + 9.6, -2.6, 0.42, 30.0), (m0 + 9.9, -1.9, 0.30, 100.0),
                                     (m0 + 10.3, 2.4, 0.46, -40.0), (m0 + 6.4, 3.6, 0.34, 70.0),
                                     (m0 + 8.9, 3.0, 0.26, 10.0), (m0 + 5.8, -3.3, 0.38, -15.0)):
            x, y = at(along, side)
            b = tube([(-ln * 0.5, 0, 0), (ln * 0.5, 0, 0)], [0.022, 0.018], segs=5, color=white)
            for e in (-1.0, 1.0):
                b.add_mesh(ellipsoid(0.034, 0.03, 0.028, 6, 4, white, (e * ln * 0.5, 0.0, 0.0)))
            b.transform(mat_chain(mat_translate(x, y, floor + 0.035), mat_rot_z(yaw)))
            bones.add_mesh(b)
        x, y = at(m0 + 10.6, -0.6)
        skull = ellipsoid(0.11, 0.16, 0.10, 8, 6, white, (0.0, 0.0, 0.09))
        skull.add_mesh(ellipsoid(0.05, 0.11, 0.045, 6, 4, white, (0.0, 0.2, 0.06)))
        skull.transform(mat_chain(mat_translate(x, y, floor), mat_rot_z(200.0)))
        bones.add_mesh(skull)
        bone_np = self.root.attachNewNode(bones.to_node("cave_bones"))
        bone_np.setShader(self.gfx.shaders.get("object"))
        bone_np.setTexture(self.gfx.tex.white)
        # where the bear lies, where it comes out, and the dark that fills the cave (see shaders.py)
        self.den = at(m0 + 8.0, 0.6) + (floor,)
        self.cave_mouth = at(gate, 0.0) + (floor,)
        self.cave_dark = (at(lip + 6.2, 0.0) + (floor + 1.6,), at(cfg.CAVE_BACK_R - 2.0, 0.0) + (floor + 1.6,))

    # ------------------------------------------------------------------ the high country
    def _high(self, rocks):
        """Cairns where the high trail leaves the lookout and on the top of the pass, boulders in the
        canyon and along the glacier, and the stones round the orcs' fire."""
        ter = self.terrain
        rng = self.rng
        a_, b_, c_ = ter.high_samples

        def stone(x, y, s, flat=0.8, solid=False, moss=0.2):
            z = ter.height(x, y)
            m = boulder(s, s * rng.uniform(0.75, 1.1), s * flat, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.25,
                     uv_scale=0.45)
            m.transform(mat_chain(mat_translate(x, y, z + s * 0.2), mat_rot_z(rng.random() * 360.0)))
            _rock(m, rng.uniform(0.82, 1.0), moss)
            rocks.add_mesh(m)
            if solid:
                self.colliders.append(Collider(x, y, s * 0.82, z - 0.5, z + s * flat * 0.9, "rock"))

        def cairn(x, y, seed):
            z0 = ter.height(x, y)
            z = z0
            for k, s in enumerate((0.60, 0.46, 0.36, 0.26, 0.18)):
                m = blob(s, s * 0.9, s * 0.55, seed=seed + k, subdiv=1, rough=0.2, uv_scale=0.5)
                m.transform(mat_chain(mat_translate(x + rng.normal(0, 0.03), y + rng.normal(0, 0.03), z + s * 0.4),
                                      mat_rot_z(rng.random() * 360.0)))
                _rock(m, 0.95, 0.15)
                rocks.add_mesh(m)
                z += s * 0.78
            self.colliders.append(Collider(x, y, 0.6, z0 - 0.3, z, "rock"))

        px, py, _pz = a_
        cairn(float(px[2]) + 2.4, float(py[2]) - 1.6, 700)
        tx, ty, _tz = ter.high_top
        cairn(tx + 3.0, ty + 6.5, 720)
        self.high_cairn = (tx + 3.0, ty + 6.5)
        # loose rock along the trails, on the side where the land falls away or at the foot of a wall
        for (qx, qy, _qz), every in ((a_, 9), (b_, 11), (c_, 13)):
            k = 5
            while k < len(qx) - 4:
                dx, dy = qx[k + 1] - qx[k - 1], qy[k + 1] - qy[k - 1]
                ln = math.hypot(dx, dy) or 1.0
                side = 1.0 if rng.random() < 0.5 else -1.0
                off = cfg.PASS_HALF_WIDTH + rng.uniform(0.5, 1.6)
                x, y = float(qx[k] - dy / ln * side * off), float(qy[k] + dx / ln * side * off)
                s = rng.uniform(0.3, 1.0)
                stone(x, y, s, 0.8, s > 0.6)
                k += int(rng.integers(every - 4, every + 5))
        # the orcs' place: a ring of stones for their fire, and rocks to sit on
        ox, oy, oz = ter.orc_post
        self.orc_fire = (ox + 1.5, oy - 1.0, ter.height(ox + 1.5, oy - 1.0))
        for da, r, s in ((0.6, 3.4, 0.7), (2.3, 3.6, 0.8), (4.1, 3.2, 0.6), (5.3, 6.5, 1.3), (1.4, 7.4, 1.6)):
            stone(self.orc_fire[0] + math.cos(da) * r, self.orc_fire[1] + math.sin(da) * r, s, 0.75, True)

    # ------------------------------------------------------------------ the old diggings north of the orcs
    def _diggings(self, rocks):
        """The old mining site at the end of the path along the glacier: a yard at the foot of a face of
        rock, an adit with a timbered mouth that goes a little way into the mountain and ends in a fall
        of rock, a heap of spoil, a cart on its side, rails, and a shed that has fallen in."""
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 283)
        adit = ter.adit
        ux, uy = adit["dir"]
        ox, oy = adit["origin"]
        floor = adit["floor"]
        lip, back = adit["lip_r"], adit["back_r"]
        turn = cfg.MINING_ADIT["angle"] - 90.0
        yx, yy, yz = ter.mining_yard

        def at(along, side):
            return ox + ux * along - uy * side, oy + uy * along + ux * side

        self._ceiling(rocks, adit)
        # the end of the gallery: the roof came down, and the rock lies heaped to the ceiling
        for k in range(9):
            along = back - rng.uniform(0.4, 2.6)
            side = rng.uniform(-1.1, 1.1)
            s_ = rng.uniform(0.45, 0.9)
            x, y = at(along, side)
            z = floor + rng.uniform(0.0, 1.4) * (1.0 - abs(side) / 1.6)
            m = boulder(s_, s_ * 1.1, s_ * 0.75, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.3, uv_scale=0.4)
            m.transform(mat_chain(mat_translate(x, y, z), mat_rot_z(rng.random() * 360.0)))
            _rock(m, rng.uniform(0.62, 0.78), 0.05)
            rocks.add_mesh(m)
        x, y = at(back - 1.3, 0.0)
        self.colliders.append(Collider(x, y, 1.6, floor - 0.5, floor + 2.6, "rock"))
        self.adit_fall = (x, y, floor)
        # spoil heaps beside the yard: the rock they brought out
        for along, side, s_ in ((-1.0, 7.6, 1.9), (-4.5, 8.4, 1.3), (1.2, -7.4, 1.5)):
            x, y = at(along, side)
            z = ter.height(x, y)
            m = boulder(s_ * 1.3, s_ * 1.6, s_ * 0.6, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.3, uv_scale=0.4)
            m.transform(mat_chain(mat_translate(x, y, z + s_ * 0.05), mat_rot_z(rng.random() * 360.0)))
            _rock(m, rng.uniform(0.66, 0.80), 0.0)
            rocks.add_mesh(m)
            self.colliders.append(Collider(x, y, s_ * 1.2, z - 0.5, z + s_ * 0.55, "rock"))
        for k in range(14):                                 # loose stones about the yard
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(2.5, cfg.MINING_YARD_RADIUS - 0.5)
            x, y = yx + math.cos(a) * r, yy + math.sin(a) * r
            s_ = rng.uniform(0.10, 0.28)
            m = blob(s_, s_, s_ * 0.6, seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.25, uv_scale=0.5)
            m.transform(mat_translate(x, y, ter.height(x, y) + s_ * 0.2))
            _rock(m, rng.uniform(0.7, 0.85), 0.0)
            rocks.add_mesh(m)
        # timber: the frame of the mouth (with a board over it), two frames inside, rails, a cart, the shed
        timber = Mesh()
        brown = (0.40, 0.30, 0.21, 1.0)
        grey = (0.52, 0.47, 0.42, 1.0)

        def frame(along, half, tall=2.3, lean=0.0):
            for sgn in (-1.0, 1.0):
                x, y = at(along, sgn * half)
                post = cylinder(0.13, 0.12, tall, 7, cap_top=True, color=brown)
                post.transform(mat_chain(mat_translate(x, y, floor - 0.05), mat_rot_z(turn), mat_rot_y(sgn * (3.0 + lean))))
                timber.add_mesh(post)
                self.colliders.append(Collider(x, y, 0.15, floor - 0.3, floor + tall, "tree"))
            x, y = at(along, 0.0)
            beam = cylinder(0.14, 0.14, half * 2.0 + 0.6, 7, cap_bottom=True, cap_top=True, color=brown)
            beam.transform(mat_chain(mat_translate(x, y, floor + tall), mat_rot_z(turn), mat_rot_y(90.0),
                                     mat_translate(0.0, 0.0, -(half + 0.3))))
            timber.add_mesh(beam)

        frame(lip - 0.3, 1.25)
        frame(lip + 2.8, 1.25, lean=rng.uniform(-3.0, 3.0))
        frame(lip + 5.6, 1.25, lean=rng.uniform(-4.0, 4.0))
        # a weathered board nailed over the mouth: whoever dug here gave the place a name, long ago
        x, y = at(lip - 0.42, 0.0)
        bd = box(1.3, 0.05, 0.34, color=(0.62, 0.52, 0.40, 1.0), uv_scale=0.6)
        bd.transform(mat_chain(mat_translate(x, y, floor + 2.0), mat_rot_z(turn), mat_rot_x(-6.0)))
        timber.add_mesh(bd)
        # rails from the yard into the gallery, as far as the fall
        for sgn in (-1.0, 1.0):
            pts = []
            for k in range(11):
                al = -3.0 + (back - 2.4 + 3.0) * k / 10.0
                x, y = at(al, sgn * 0.45)
                pts.append((x, y, ter.height(x, y) + 0.05))
            timber.add_mesh(tube(pts, [0.035] * len(pts), segs=4, color=(0.30, 0.25, 0.21, 1.0)))
        for k in range(9):
            al = -2.6 + k * 1.4
            x, y = at(al, 0.0)
            sl = box(0.18, 1.25, 0.08, color=brown, uv_scale=0.5)
            sl.transform(mat_chain(mat_translate(x, y, ter.height(x, y) + 0.01), mat_rot_z(turn + rng.normal(0.0, 4.0))))
            timber.add_mesh(sl)
        # the cart, tipped on its side at the end of the rails
        cx_, cy_ = at(-4.2, 1.8)
        cz_ = ter.height(cx_, cy_)
        cart = Mesh()
        for part in (box(1.2, 0.8, 0.06, (0.0, 0.0, 0.03)), box(1.2, 0.05, 0.6, (0.0, 0.40, 0.33)),
                     box(1.2, 0.05, 0.6, (0.0, -0.40, 0.33)), box(0.05, 0.8, 0.6, (0.60, 0.0, 0.33)),
                     box(0.05, 0.8, 0.6, (-0.60, 0.0, 0.33))):
            part.col[:, :] = brown
            cart.add_mesh(part)
        for wx in (-0.38, 0.38):
            for wy in (-0.46, 0.46):
                w = cylinder(0.17, 0.17, 0.06, 10, cap_bottom=True, cap_top=True, color=grey)
                w.transform(mat_chain(mat_translate(wx, wy, -0.08), mat_rot_x(90.0), mat_translate(0.0, 0.0, -0.03)))
                cart.add_mesh(w)
        cart.transform(mat_chain(mat_translate(cx_, cy_, cz_ + 0.42), mat_rot_z(turn + 70.0), mat_rot_x(88.0)))
        timber.add_mesh(cart)
        self.colliders.append(Collider(cx_, cy_, 0.75, cz_ - 0.3, cz_ + 1.0, "rock"))
        # the shed: four posts, two still standing, its roof of planks slid down to the ground
        sx_, sy_ = at(1.0, -5.0)
        sz_ = ter.height(sx_, sy_)
        shed = Mesh()
        for px_, py_, tall, lean in ((-1.4, -1.0, 2.1, 0.0), (1.4, -1.0, 2.1, 4.0), (-1.4, 1.0, 1.2, 0.0), (1.4, 1.0, 0.6, 0.0)):
            post = cylinder(0.09, 0.08, tall, 6, cap_top=True, color=brown)
            post.transform(mat_chain(mat_translate(px_, py_, -0.1), mat_rot_y(lean)))
            shed.add_mesh(post)
        for k in range(7):
            pl = box(0.26, 2.6, 0.04, color=(0.55 + 0.05 * rng.random(), 0.45, 0.34, 1.0), uv_scale=0.6)
            pl.transform(mat_chain(mat_translate(-1.2 + k * 0.36 + rng.normal(0.0, 0.04), 0.0, 1.05),
                                   mat_rot_z(rng.normal(0.0, 5.0)), mat_rot_x(-32.0)))
            shed.add_mesh(pl)
        shed.add_mesh(box(3.0, 0.12, 0.12, (0.0, -1.0, 2.05), brown))
        shed.transform(mat_chain(mat_translate(sx_, sy_, sz_), mat_rot_z(turn + 180.0)))
        timber.add_mesh(shed)
        for px_, py_ in ((-1.4, -1.0), (1.4, -1.0)):
            a = math.radians(turn + 180.0)
            wx_, wy_ = sx_ + px_ * math.cos(a) - py_ * math.sin(a), sy_ + px_ * math.sin(a) + py_ * math.cos(a)
            self.colliders.append(Collider(wx_, wy_, 0.12, sz_ - 0.2, sz_ + 2.1, "tree"))
        # an old pick and a broken barrow by the mouth
        px_, py_ = at(lip - 1.6, -1.9)
        pick = tube([(-0.45, 0.0, 0.0), (0.45, 0.0, 0.0)], [0.022, 0.020], segs=5, color=(0.36, 0.27, 0.19, 1.0))
        pick.add_mesh(tube([(0.40, -0.26, 0.0), (0.46, -0.10, 0.0), (0.47, 0.0, 0.0), (0.46, 0.10, 0.0), (0.40, 0.26, 0.0)],
                           [0.006, 0.020, 0.026, 0.020, 0.006], segs=5, color=(0.25, 0.23, 0.22, 1.0)))
        pick.transform(mat_chain(mat_translate(px_, py_, ter.height(px_, py_) + 0.04), mat_rot_z(turn + 35.0)))
        timber.add_mesh(pick)
        timber_np = self.root.attachNewNode(timber.to_node("diggings_timber"))
        timber_np.setShader(self.gfx.shaders.get("object"))
        timber_np.setTexture(self.gfx.tex.wood)
        self.adit_mouth = at(lip, 0.0)

    # ------------------------------------------------------------------ the old mine
    def _mine(self, rocks):
        """The tunnel behind the tower: its rock, its timbers, what is left of a miner, and the water
        that stands in its end."""
        ter = self.terrain
        rng = self.rng
        mine = ter.mine
        ux, uy = mine["dir"]
        floor = mine["floor"]
        gate, lip, back = mine["gate_r"], mine["lip_r"], mine["back_r"]
        turn = cfg.MINE_ANGLE - 90.0

        def at(along, side):
            return ux * along - uy * side, uy * along + ux * side

        self._ceiling(rocks, mine)
        # spoil heaps before the mouth
        for along, side, s in ((gate - 1.5, 3.6, 1.2), (gate - 3.0, -3.9, 1.0), (gate - 5.2, 3.0, 0.7)):
            x, y = at(along, side)
            z = ter.height(x, y)
            m = boulder(s, s * 1.2, s * 0.55, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.28, uv_scale=0.4)
            m.transform(mat_chain(mat_translate(x, y, z + s * 0.12), mat_rot_z(rng.random() * 360.0)))
            _rock(m, rng.uniform(0.70, 0.85), 0.1)
            rocks.add_mesh(m)
            self.colliders.append(Collider(x, y, s * 0.8, z - 0.5, z + s * 0.5, "rock"))
        # timbers: a frame at the mouth, props and beams along the tunnel
        timber = Mesh()
        brown = (0.42, 0.31, 0.21, 1.0)

        def frame(along, half, lean=0.0):
            for sgn in (-1.0, 1.0):
                x, y = at(along, sgn * half)
                post = cylinder(0.11, 0.10, 2.30, 7, cap_top=True, color=brown)
                post.transform(mat_chain(mat_translate(x, y, floor - 0.05), mat_rot_z(turn), mat_rot_y(sgn * (3.0 + lean))))
                timber.add_mesh(post)
                self.colliders.append(Collider(x, y, 0.14, floor - 0.3, floor + 2.3, "tree"))
            x, y = at(along, 0.0)
            beam = cylinder(0.12, 0.12, half * 2.0 + 0.5, 7, cap_bottom=True, cap_top=True, color=brown)
            beam.transform(mat_chain(mat_translate(x, y, floor + 2.30), mat_rot_z(turn), mat_rot_y(90.0),
                                     mat_translate(0.0, 0.0, -(half + 0.25))))
            timber.add_mesh(beam)

        frame(lip + 0.15, 1.12)
        a = lip + 4.5
        while a < back - 12.0:
            frame(a, 1.12, rng.uniform(-2.0, 2.0))
            a += 4.6
        # a fallen prop and two rails that run down into the water
        x, y = at(back - 14.0, -0.7)
        log = cylinder(0.10, 0.09, 2.0, 7, cap_bottom=True, cap_top=True, color=brown)
        log.transform(mat_chain(mat_translate(x, y, floor + 0.10), mat_rot_z(turn + 24.0), mat_rot_y(90.0)))
        timber.add_mesh(log)
        for sgn in (-1.0, 1.0):
            pts = []
            for k in range(9):
                al = lip + 2.0 + (back - 3.0 - lip - 2.0) * k / 8.0
                x, y = at(al, sgn * 0.42)
                pts.append((x, y, ter.height(x, y) + 0.05))
            timber.add_mesh(tube(pts, [0.035] * len(pts), segs=4, color=(0.30, 0.24, 0.19, 1.0)))
        timber_np = self.root.attachNewNode(timber.to_node("mine_timber"))
        timber_np.setShader(self.gfx.shaders.get("object"))
        timber_np.setTexture(self.gfx.tex.wood)
        # what is left of a miner: he sits against the wall where the water begins
        shore = mine["shore_r"]
        sx, sy = at(shore - 1.8, 0.95)
        bones = Mesh()
        white = (0.84, 0.81, 0.72, 1.0)
        skull = ellipsoid(0.095, 0.115, 0.105, 8, 6, white, (0.0, 0.0, 0.0))
        skull.add_mesh(ellipsoid(0.060, 0.050, 0.045, 6, 4, white, (0.0, 0.085, -0.07)))
        for ex_ in (-0.035, 0.035):
            skull.add_mesh(ellipsoid(0.022, 0.012, 0.024, 5, 4, (0.10, 0.09, 0.08, 1.0), (ex_, 0.105, 0.012)))
        skull.transform(mat_chain(mat_translate(0.0, 0.02, 0.62), mat_rot_x(-22.0)))
        bones.add_mesh(skull)
        for k in range(5):                                  # ribs
            rib = tube([(-0.13, 0.0, 0.0), (-0.10, 0.09, 0.01), (0.0, 0.13, 0.015), (0.10, 0.09, 0.01), (0.13, 0.0, 0.0)],
                       [0.011] * 5, segs=4, color=white)
            rib.translate(0.0, 0.0, 0.26 + 0.055 * k)
            bones.add_mesh(rib)
        bones.add_mesh(tube([(0.0, -0.02, 0.18), (0.0, -0.03, 0.52)], [0.02, 0.018], segs=5, color=white))    # the spine
        for sgn in (-1.0, 1.0):                             # arms and legs
            bones.add_mesh(tube([(sgn * 0.15, 0.0, 0.50), (sgn * 0.22, 0.10, 0.26), (sgn * 0.17, 0.30, 0.06)],
                                [0.016, 0.014, 0.012], segs=5, color=white))
            bones.add_mesh(tube([(sgn * 0.08, 0.02, 0.14), (sgn * 0.13, 0.42, 0.20), (sgn * 0.14, 0.78, 0.04)],
                                [0.022, 0.018, 0.015], segs=5, color=white))
        bones.add_mesh(ellipsoid(0.15, 0.10, 0.07, 7, 4, white, (0.0, 0.0, 0.13)))                             # the pelvis
        bones.transform(mat_chain(mat_translate(sx, sy, floor), mat_rot_z(cfg.MINE_ANGLE + 180.0)))    # his back to the wall
        # his pick
        px_, py_ = at(shore - 2.6, 0.55)
        pick = tube([(-0.45, 0.0, 0.0), (0.45, 0.0, 0.0)], [0.020, 0.020], segs=5, color=(0.36, 0.26, 0.18, 1.0))
        pick.add_mesh(tube([(0.40, -0.26, 0.0), (0.46, -0.10, 0.0), (0.47, 0.0, 0.0), (0.46, 0.10, 0.0), (0.40, 0.26, 0.0)],
                           [0.006, 0.020, 0.026, 0.020, 0.006], segs=5, color=(0.22, 0.20, 0.19, 1.0)))
        pick.transform(mat_chain(mat_translate(px_, py_, floor + 0.035), mat_rot_z(turn + 110.0)))
        bones.add_mesh(pick)
        bone_np = self.root.attachNewNode(bones.to_node("mine_bones"))
        bone_np.setShader(self.gfx.shaders.get("object"))
        bone_np.setTexture(self.gfx.tex.white)
        self.skeleton = (sx, sy, floor)
        # the water in the end of the tunnel: a still, dark sheet from wall to wall
        level = mine["water"]
        water = Mesh()
        pos, uv, tri, col = [], [], [], []
        n = 10
        for k in range(n + 1):
            al = shore - 0.6 + (back + 0.6 - shore + 0.6) * k / n
            for j, sgn in enumerate((-1.0, 1.0)):
                x, y = at(al, sgn * 3.4)
                pos.append((x, y, level))
                uv.append((0.5 + 0.2 * sgn, al))
                col.append((0.0, 0.0, 0.0, 1.0 if 0 < k else 0.0))
        for k in range(n):
            a0 = k * 2
            tri.append((a0, a0 + 1, a0 + 3))
            tri.append((a0, a0 + 3, a0 + 2))
        nrm = np.zeros((len(pos), 3), dtype=np.float32)
        nrm[:, 2] = 1.0
        water.add(np.array(pos, dtype=np.float32), nrm, np.array(uv, dtype=np.float32), np.array(tri, dtype=np.uint32),
                  np.array(col, dtype=np.float32))
        from panda3d.core import BitMask32, TransparencyAttrib
        wn = self.root.attachNewNode(water.to_node("mine_water"))
        wn.setShader(self.gfx.shaders.get("stream"))
        wn.setShaderInput("u_water_normal", self.gfx.tex.water_normal)
        wn.setTransparency(TransparencyAttrib.MAlpha)
        wn.setDepthWrite(False)
        wn.setTwoSided(True)
        wn.setBin("transparent", 12)
        wn.hide(BitMask32(cfg.MASK_SHADOW | cfg.MASK_REFLECT))
        # where things lie for the finder (see pickups.py), and the dark that fills the tunnel
        self.mine_finds = (at(shore - 1.5, 0.35) + (floor,), at(shore - 2.3, 1.0) + (floor,),
                           at(back - 2.2, 0.2) + (ter.height(*at(back - 2.2, 0.2)),))
        self.mine_mouth = at(gate, 0.0) + (floor,)
        self.mine_dark = (at(lip + 4.0, 0.0) + (floor + 1.2,), at(back - 1.0, 0.0) + (floor + 0.6,))

    # ------------------------------------------------------------------ the river
    def _river(self, rocks):
        """Stepping stones where the trails cross the water, and boulders at the fall, the pond and the spring."""
        ter = self.terrain
        rng = self.rng
        info = ter.river

        def stone(x, y, z, s, flat=0.8, tone=None, moss=0.5, solid=False, top=None, sub=2):
            m = boulder(s, s * rng.uniform(0.75, 1.1), s * flat, seed=int(rng.integers(1 << 30)), subdiv=sub, rough=0.24,
                     uv_scale=0.45)
            m.transform(mat_chain(mat_translate(x, y, z), mat_rot_z(rng.random() * 360.0)))
            _rock(m, tone or rng.uniform(0.80, 1.0), moss)
            rocks.add_mesh(m)
            if solid:
                self.colliders.append(Collider(x, y, s * 0.85, z - 0.8, top if top is not None else z + s * flat * 0.9, "rock"))

        # the trail from the meadow: flat stones from bank to bank
        cx, cy, cz, tdx, tdy = info["crossing"]
        self.stepping = []
        for k, o in enumerate((-2.25, -1.3, -0.4, 0.5, 1.4, 2.3)):
            x = cx + tdx * o + rng.normal(0, 0.06)
            y = cy + tdy * o + rng.normal(0, 0.06)
            top = cz + 0.17
            stone(x, y, top - 0.20, 0.50, 0.44, 1.12, 0.1, True, top, 2)
            self.stepping.append((x, y, top))
        # the ford on the climb: the trail itself is the bed; a few stones mark its lower edge
        fx, fy, zb = info["ford"]
        nx, ny = info["normal"]
        tx, ty = info["trail_dir"]
        lx, ly, lz = info["lip"]
        for o, s in ((-2.3, 0.75), (2.2, 0.9), (-3.4, 0.5), (3.3, 0.55)):
            x, y = lx + tx * o - nx * 0.35, ly + ty * o - ny * 0.35
            stone(x, y, ter.height(x, y) + s * 0.2, s, 0.8, None, 0.5, abs(o) < 3.0)
        # the cascade above the trail
        ux_, uy_, _uz = info["top"]
        for o, back, s in ((-1.7, 1.2, 0.8), (1.6, 1.6, 0.9), (-1.3, 3.0, 0.6), (1.5, 3.4, 0.7)):
            x, y = ux_ + tx * o - nx * back, uy_ + ty * o - ny * back
            stone(x, y, ter.height(x, y) + s * 0.2, s, 0.8)
        # the pond: boulders on its rim, most of them under the wall of the fall
        pcx, pcy, R, zp = info["pond"]
        base = math.atan2(-ny, -nx)                 # from the pond towards the fall
        for da, s in ((0.55, 1.0), (-0.6, 1.15), (1.15, 0.7), (-1.25, 0.8), (2.2, 0.5), (-2.4, 0.45), (3.0, 0.4)):
            a = base + da
            x, y = pcx + math.cos(a) * (R + 0.2), pcy + math.sin(a) * (R + 0.2)
            stone(x, y, max(ter.height(x, y), zp - 0.1) + s * 0.15, s, 0.75, None, 0.6, s > 0.6)
        # the spring: the water comes out of a hole in the foot of the glacier: a low dark vault in
        # the ice, with blocks of ice round its mouth
        sx, sy, sz = info["source"]
        up = info["sections"][0]
        vx, vy = up["x"][0] - up["x"][4], up["y"][0] - up["y"][4]         # up the stream, into the ice
        vn = math.hypot(vx, vy) or 1.0
        vx, vy = vx / vn, vy / vn
        icy = Mesh()                                # (ice is drawn white and blue, not with the grain of rock)
        # the hole: a dark tunnel, open towards the stream, that runs back under the ice
        dark = (0.015, 0.03, 0.05, 1.0)
        zc = sz - 0.05
        vault = tube([(sx - vx * 0.15, sy - vy * 0.15, zc), (sx + vx * 2.6, sy + vy * 2.6, zc),
                      (sx + vx * 5.0, sy + vy * 5.0, zc + 0.3)], [1.45, 1.40, 0.7], segs=14, cap_end=True, color=dark)
        vault.double_sided()
        icy.add_mesh(vault)
        plug = ellipsoid(1.43, 0.06, 1.43, 14, 6, dark)     # (the dark a little way in: nothing shows behind it)
        plug.transform(mat_chain(mat_translate(sx + vx * 0.45, sy + vy * 0.45, zc),
                                 mat_rot_z(math.degrees(math.atan2(-vx, vy)))))
        icy.add_mesh(plug)
        ice = (0.80, 0.93, 1.0)
        # ice round its mouth, and piled over the part of it that stands in front of the glacier's face
        for along, wide, high, blocks in (
                (-0.15, 2.15, 2.05, ((8.0, 0.80), (38.0, 0.72), (66.0, 0.78), (92.0, 0.86), (118.0, 0.74), (146.0, 0.76),
                                     (172.0, 0.84))),
                (0.95, 2.25, 2.20, ((14.0, 0.95), (47.0, 0.90), (78.0, 0.98), (106.0, 0.92), (137.0, 0.96), (167.0, 0.90))),
                (2.05, 2.30, 2.30, ((24.0, 1.0), (62.0, 1.05), (96.0, 1.0), (128.0, 1.05), (158.0, 1.0)))):
            for ang, s in blocks:
                a = math.radians(ang)
                side, rise = math.cos(a) * wide, math.sin(a) * high
                x, y = sx + vy * side + vx * along, sy - vx * side + vy * along
                m = boulder(s, s * 0.85, s * 0.8, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.30, uv_scale=0.5)
                m.transform(mat_chain(mat_translate(x, y, sz + rise), mat_rot_z(rng.random() * 360.0)))
                m.tint(ice)
                icy.add_mesh(m)
                if rise < 0.6:
                    self.colliders.append(Collider(x, y, s * 0.8, sz - 0.6, sz + rise + s * 0.6, "rock"))
        for side, along, s in ((2.9, -1.6, 0.55), (-3.1, -2.4, 0.5), (2.4, -3.6, 0.38), (-2.2, -0.9, 0.42)):
            x, y = sx + vy * side + vx * along, sy - vx * side + vy * along
            m = boulder(s, s * 0.9, s * 0.7, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.32, uv_scale=0.5)
            m.transform(mat_chain(mat_translate(x, y, ter.height(x, y) + s * 0.25), mat_rot_z(rng.random() * 360.0)))
            m.tint(ice)
            icy.add_mesh(m)
        ice_np = self.root.attachNewNode(icy.to_node("glacier_mouth"))
        ice_np.setShader(self.gfx.shaders.get("object"))
        ice_np.setTexture(self.gfx.tex.white)
        self.ice_mouth = (sx, sy, sz)
        # stones along the lower course, at the water's edge
        low = [s for s in info["sections"] if s["kind"] == "lower"][0]
        k = 14
        while k < len(low["x"]) - 6:
            dx, dy = low["x"][k + 1] - low["x"][k - 1], low["y"][k + 1] - low["y"][k - 1]
            ln = math.hypot(dx, dy) or 1.0
            side = 1.0 if rng.random() < 0.5 else -1.0
            off = low["half"] + rng.uniform(-0.25, 0.35)
            x, y = low["x"][k] - dy / ln * side * off, low["y"][k] + dx / ln * side * off
            if math.hypot(x - cx, y - cy) > 3.5:
                s = rng.uniform(0.16, 0.42)
                stone(x, y, ter.height(x, y) + s * 0.2, s, 0.7, None, 0.4, False, None, 1)
            k += int(rng.integers(5, 13))

    # ------------------------------------------------------------------ on the glacier
    def _ice(self):
        """The bridge of ice over the canyon, and the dead man far up the ice with what he left behind.
        (It has dice of its own: the rocks of the older places stay as they are.)"""
        ter = self.terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 57)
        icy = Mesh()
        br = self.ice_bridge = IceBridge(ter)
        # ---- the arch: rings from wall to wall, its ends sunk in the ice on both sides
        n = 20
        ring = 10
        pos, col = [], []
        long = br.half + 1.6
        for k in range(n + 1):
            s = -long + 2.0 * long * k / n
            under, top = br.profile(s)
            w = br.half_w * (1.0 + 0.09 * math.sin(k * 1.7) + 0.05 * math.sin(k * 0.6 + 1.0))
            mid = (top + under) * 0.5
            sag = 0.10 * math.sin(k * 2.3)
            for t, z, tone in ((-w, top - 0.30, 0.92), (-w + 0.35, top, 1.0), (0.0, top + 0.03, 1.0), (w - 0.35, top, 1.0),
                               (w, top - 0.30, 0.92), (w * 0.96, mid, 0.80), (w * 0.62, under + 0.05, 0.66),
                               (0.0, under - 0.10 + sag, 0.60), (-w * 0.62, under + 0.05, 0.66), (-w * 0.96, mid, 0.80)):
                x, y = br.world(s, t)
                pos.append((x, y, z))
                col.append((0.20 + 0.72 * tone, 0.50 + 0.46 * tone, 0.95 + 0.05 * tone, 1.0))     # (bluer below)
        tri = []
        for k in range(n):
            for j in range(ring):
                a, b = k * ring + j, k * ring + (j + 1) % ring
                c, d = a + ring, b + ring
                tri += [(a, b, d), (a, d, c)]
        arch = Mesh()
        nrm = np.zeros((len(pos), 3), dtype=np.float32)
        nrm[:, 2] = 1.0
        arch.add(np.array(pos, dtype=np.float32), nrm, None, np.array(tri, dtype=np.uint32), np.array(col, dtype=np.float32))
        # (every face looks away from the middle line of the arch)
        fn = arch.face_normals()
        p = arch.pos.astype(np.float64)
        cen = p[arch.tri].mean(axis=1)
        s_c = (cen[:, 0] - br.cx) * br.ax + (cen[:, 1] - br.cy) * br.ay
        axis = np.stack([br.cx + br.ax * s_c, br.cy + br.ay * s_c,
                         np.array([sum(br.profile(float(v))) * 0.5 for v in s_c])], axis=1)
        wrong = np.einsum("ij,ij->i", fn, cen - axis) < 0.0
        arch.tri[wrong] = arch.tri[wrong][:, ::-1]
        arch.smooth_shade()
        icy.add_mesh(arch)
        # icicles under it, and blocks that have fallen from it beside the trail
        for _ in range(11):
            s = rng.uniform(-br.half * 0.75, br.half * 0.75)
            t = rng.uniform(-br.half_w * 0.8, br.half_w * 0.8)
            x, y = br.world(s, t)
            z = br.profile(s)[0] + 0.05
            ln = rng.uniform(0.35, 1.05)
            icy.add_mesh(tube([(x, y, z), (x + rng.normal(0, 0.02), y + rng.normal(0, 0.02), z - ln)], [0.075 * ln + 0.03, 0.004],
                              segs=5, color=(0.80, 0.92, 1.0, 1.0)))
        for s, t, size in ((-3.6, 2.6, 0.55), (3.4, -2.9, 0.48), (-3.9, -3.3, 0.36), (3.8, 3.1, 0.30)):
            x, y = br.world(s, t)
            m = boulder(size, size * 0.85, size * 0.7, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.30, uv_scale=0.5)
            m.transform(mat_chain(mat_translate(x, y, ter.height(x, y) + size * 0.22), mat_rot_z(rng.random() * 360.0)))
            m.tint((0.80, 0.93, 1.0))
            icy.add_mesh(m)
            if size > 0.4:
                self.colliders.append(Collider(x, y, size * 0.8, ter.height(x, y) - 0.4, ter.height(x, y) + size * 0.7, "rock"))
        # ---- the dead man: he lies on his side, half in the ice, an arm stretched out before him
        mx, my = cfg.ICE_MAN
        mz = ter.height(mx, my)
        cloth = (0.30, 0.35, 0.42, 1.0)
        frost = (0.82, 0.88, 0.94, 1.0)
        skin = (0.70, 0.74, 0.80, 1.0)
        man = Mesh()
        man.add_mesh(ellipsoid(0.21, 0.40, 0.15, 9, 6, cloth, (0.0, 0.0, 0.07)))                 # the trunk
        man.add_mesh(ellipsoid(0.125, 0.14, 0.12, 8, 6, (0.24, 0.27, 0.33, 1.0), (0.02, 0.50, 0.10)))   # the hood
        man.add_mesh(ellipsoid(0.075, 0.060, 0.085, 7, 5, skin, (-0.065, 0.535, 0.105)))         # what shows of the face
        man.add_mesh(tube([(-0.10, 0.28, 0.13), (-0.26, 0.60, 0.09), (-0.30, 0.92, 0.035)], [0.062, 0.050, 0.040], segs=6,
                          color=cloth))                                                          # the arm
        man.add_mesh(ellipsoid(0.045, 0.060, 0.030, 6, 4, skin, (-0.30, 0.98, 0.03)))            # the hand
        for sx_, dz_ in ((-0.09, 0.0), (0.08, -0.05)):                                           # the legs go down into the ice
            man.add_mesh(tube([(sx_, -0.34, 0.05 + dz_), (sx_ - 0.04, -0.74, -0.04 + dz_), (sx_ + 0.03, -1.10, -0.20 + dz_)],
                              [0.085, 0.070, 0.060], segs=6, color=cloth))
        top = man.nrm[:, 2] > 0.55
        man.col[top, :3] = np.array(frost[:3]) * 0.95                                            # rime on all that looks up
        man.add_mesh(tube([(0.38, -0.55, 0.035), (0.44, 1.15, 0.035)], [0.018, 0.016], segs=5, color=(0.34, 0.26, 0.19, 1.0)))  # his staff
        man.add_mesh(tube([(0.44, 1.15, 0.035), (0.445, 1.27, 0.035)], [0.014, 0.003], segs=5, color=(0.42, 0.43, 0.45, 1.0)))
        yaw = 205.0
        man.transform(mat_chain(mat_translate(mx, my, mz - 0.035), mat_rot_z(yaw)))
        icy.add_mesh(man)
        # the ice has grown over his legs
        for dx, dy, size in ((0.25, 0.95, 0.50), (-0.15, 1.20, 0.42), (0.55, 0.70, 0.30)):
            m = blob(size, size * 0.9, size * 0.33, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.22, uv_scale=0.5)
            m.transform(mat_chain(mat_translate(mx + dx, my + dy, mz + 0.01), mat_rot_z(rng.random() * 360.0)))
            m.tint((0.90, 0.95, 1.0))
            icy.add_mesh(m)
        ice_np = self.root.attachNewNode(icy.to_node("glacier_things"))
        ice_np.setShader(self.gfx.shaders.get("object"))
        ice_np.setTexture(self.gfx.tex.white)
        self.ice_man = (mx, my, mz)
        # where his things lie (see pickups.py): by him, and his pack on the far side of the bridge
        ar = math.radians(yaw)

        def by(dx, dy):
            x, y = mx + math.cos(ar) * dx - math.sin(ar) * dy, my + math.sin(ar) * dx + math.cos(ar) * dy
            return x, y, ter.height(x, y) + 0.015

        px, py = br.world(-br.half - 4.5, -3.0)
        pz = ter.height(px, py) + 0.015
        self.ice_finds = dict(letter=by(-0.52, 0.86), purse=by(0.30, 0.30), boots=by(0.75, -0.55), rope=by(-0.75, -0.10),
                              flares=(px, py, pz), arrows=(px + 0.5, py + 0.25, pz), cloth=(px - 0.4, py + 0.35, pz))

    # ------------------------------------------------------------------ the trail to the pass
    def _trail(self, rocks):
        ter = self.terrain
        rng = self.rng
        px, py, pz = ter.pass_samples
        n = len(px)
        hw = cfg.PASS_HALF_WIDTH
        # a cairn where the climb begins
        x0, y0 = px[0] - 2.6, py[0] + 1.4
        z0 = ter.height(x0, y0)
        z = z0
        for k, s in enumerate((0.55, 0.42, 0.33, 0.24, 0.16)):
            m = blob(s, s * 0.9, s * 0.55, seed=300 + k, subdiv=1, rough=0.2, uv_scale=0.5)
            m.transform(mat_chain(mat_translate(x0 + rng.normal(0, 0.03), y0 + rng.normal(0, 0.03), z + s * 0.4),
                                  mat_rot_z(rng.random() * 360.0)))
            _rock(m, 0.95, 0.3)
            rocks.add_mesh(m)
            z += s * 0.78
        self.colliders.append(Collider(x0, y0, 0.55, z0 - 0.3, z, "rock"))
        self.cairn = (x0, y0, z0)
        # stones along the side where the ground falls away
        i = 6
        while i < n - 14:
            j = min(i + 1, n - 1)
            dx, dy = px[j] - px[i - 1], py[j] - py[i - 1]
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            a = ter.height0(px[i] + nx * (hw + 3.0), py[i] + ny * (hw + 3.0))
            b = ter.height0(px[i] - nx * (hw + 3.0), py[i] - ny * (hw + 3.0))
            sgn = 1.0 if a < b else -1.0                    # the lower side
            s = rng.uniform(0.38, 0.75)
            x = px[i] + nx * sgn * (hw + 0.55 + 0.3 * rng.random())
            y = py[i] + ny * sgn * (hw + 0.55 + 0.3 * rng.random())
            z = ter.height(x, y)
            m = boulder(s, s * rng.uniform(0.75, 1.1), s * rng.uniform(0.6, 0.9), seed=int(rng.integers(1 << 30)),
                     subdiv=1, rough=0.26, uv_scale=0.5)
            m.transform(mat_chain(mat_translate(x, y, z + s * 0.22), mat_rot_z(rng.random() * 360.0)))
            _rock(m, rng.uniform(0.82, 1.0), 0.5)
            rocks.add_mesh(m)
            if s > 0.45:
                self.colliders.append(Collider(x, y, s * 0.8, z - 0.4, z + s * 0.8, "rock"))
            i += int(rng.integers(4, 9))

    # ------------------------------------------------------------------ the lookout
    def _lookout(self, rocks):
        ter = self.terrain
        rng = self.rng
        lx, ly, lz = ter.lookout
        vx, vy = ter.lookout_view
        R = cfg.LOOKOUT_RADIUS
        view = math.atan2(vy, vx)
        # where the trail comes on to the shelf: the wall leaves the way open there
        px, py, _pz = ter.pass_samples
        entry = None
        for i in range(len(px) - 1, -1, -1):
            if math.hypot(px[i] - lx, py[i] - ly) > R + 0.5:
                entry = math.atan2(py[i] - ly, px[i] - lx)
                break
        gap = (cfg.PASS_HALF_WIDTH + 0.8) / R
        self.wall_gap = (entry, gap)
        # a low wall of piled stones along the edge that looks over the valley
        k = 0
        a = -1.75
        while a < 1.75:
            s = rng.uniform(0.24, 0.40)
            r = R - 0.35 + rng.normal(0, 0.08)
            turn = rng.normal(0, 12)
            tone = rng.uniform(0.85, 1.02)
            x = lx + math.cos(view + a) * r
            y = ly + math.sin(view + a) * r
            d = view + a - entry if entry is not None else math.pi
            if abs(math.atan2(math.sin(d), math.cos(d))) > gap:
                m = blob(s * 1.25, s, s * 0.8, seed=500 + k, subdiv=1, rough=0.22, uv_scale=0.5)
                m.transform(mat_chain(mat_translate(x, y, lz + s * 0.42), mat_rot_z(math.degrees(view + a) + 90.0 + turn)))
                _rock(m, tone, 0.35)
                rocks.add_mesh(m)
                if k % 2 == 0:
                    self.colliders.append(Collider(x, y, 0.5, lz - 0.3, lz + 0.62, "rock"))
            a += (s * 2.1 + 0.1) / r
            k += 1
        # two boulders at the back, against the cut rock
        for da, s in ((2.5, 1.3), (-2.7, 1.0)):
            x = lx + math.cos(view + da) * (R - 0.6)
            y = ly + math.sin(view + da) * (R - 0.6)
            m = boulder(s, s * 0.9, s * 0.8, seed=560 + int(s * 10), subdiv=2, rough=0.25, uv_scale=0.4)
            m.transform(mat_translate(x, y, lz + s * 0.3))
            _rock(m, 0.9)
            rocks.add_mesh(m)
            self.colliders.append(Collider(x, y, s * 0.8, lz - 0.3, lz + s * 0.9, "rock"))
        # where the stranger keeps his fire (near the edge, where it is seen from the shores of the lake
        # at night), where he stands beside it, and the log he sits on
        self.lookout_fire = (lx + vx * (R - 1.9), ly + vy * (R - 1.9), lz)
        self.lookout_stand = (lx + vx * (R - 2.7) - vy * 2.4, ly + vy * (R - 2.7) + vx * 2.4, lz)
        self.seat = (lx + vx * 2.6, ly + vy * 2.6, lz)
        # where he sits on that log in the evening (x, y, z, the way he faces: the fire and the valley),
        # and his bed on the other side of the fire: its middle, and the way a sleeper lies on it
        # (his feet towards the edge)
        out = heading_to(vx, vy)
        self.stranger_seat = (self.seat[0] - vy * 0.55, self.seat[1] + vx * 0.55, lz, out)
        self.stranger_bed = (lx + vx * (R - 2.95) + vy * 2.5, ly + vy * (R - 2.95) - vx * 2.5, lz, out)

    # ------------------------------------------------------------------ timber: the seat, the nest
    def _wood(self):
        ter = self.terrain
        rng = self.rng
        wood = Mesh()
        sx, sy, sz = self.seat
        vx, vy = ter.lookout_view
        log = make_log(rng, 2.2, 0.22)
        yaw = math.degrees(math.atan2(vy, vx)) + 90.0
        log.transform(mat_chain(mat_translate(sx, sy, sz + 0.17), mat_rot_z(yaw)))
        wood.add_mesh(log)
        ar = math.radians(yaw)
        for t in (-0.7, 0.0, 0.7):
            self.colliders.append(Collider(sx + math.cos(ar) * t, sy + math.sin(ar) * t, 0.3, sz - 0.2, sz + 0.4, "log"))
        # the eagles' nest: a ring of sticks on the top of the crag
        ex, ey = cfg.EYRIE_POS
        ez = ter.height(ex, ey)
        for k in range(26):
            a = rng.random() * math.tau
            r = rng.uniform(0.35, 0.85)
            ln = rng.uniform(0.5, 1.0)
            tilt = rng.uniform(-18.0, 18.0)
            st = tube([(-ln * 0.5, 0, 0), (ln * 0.5, 0, 0)], [0.028, 0.02], segs=5, cap_start=True, cap_end=True,
                      mirror_u=True, v_scale=0.5)
            st.uv[:, 0] = bark_u("dead", st.uv[:, 0])
            st.transform(mat_chain(mat_translate(ex + math.cos(a) * r, ey + math.sin(a) * r,
                                                 ez + 0.08 + 0.26 * rng.random() * (r / 0.85)),
                                   mat_rot_z(math.degrees(a) + 90.0 + rng.normal(0, 25)), mat_rot_y(tilt)))
            wood.add_mesh(st)
        wood.set_alpha(0.0)
        wood_np = self.root.attachNewNode(wood.to_node("landmark_wood"))
        wood_np.setShader(self.gfx.shaders.get("object"))
        wood_np.setTexture(self.gfx.tex.bark)
        self.eyrie = (ex, ey, ez + 0.32)
