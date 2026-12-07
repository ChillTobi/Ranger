"""The old ruined watch tower: a hollow stone shell with a doorway, a stair that winds up
the inner wall to what is left of the upper floor, and a broken, climbable wall top. Round its back, five
metres out, what is left of the curtain wall that once ringed it: five metres high, half way round, its
ends crumbled down to the ground, broken stones lying along both its sides.

The mesh and the collision are built from the same description (annular sector blocks),
so what the player sees is what stops them."""
import math

import numpy as np

from . import config as cfg
from .mathutil import mat_chain, mat_rot_x, mat_rot_z, mat_scale, mat_translate
from .meshgen import Mesh, blob, box, lathe

RI = 3.4                    # inner radius
RO = 4.6                    # outer radius
COLS = 48
COL_DEG = 360.0 / COLS
DOOR_ANGLE = -26.0          # the doorway faces the lake path (degrees, counter clockwise from east)
DOOR_COLS = 3
DOOR_H = 2.5
ANG0 = DOOR_ANGLE - DOOR_COLS * COL_DEG * 0.5       # angle where column 0 starts
ROW = 0.4                   # height of one course of stones
FLOOR_H = 10.0              # the upper floor (the user's wish: five metres higher, so that the archer on it
                            # sees well over the curtain wall)
SLAB = 0.28                 # thickness of stair treads and of the floor
STAIR_W = 1.45              # (wider since it has a wall on its inner side: there is still room to walk)
RS = RI - STAIR_W           # inner edge of the stair
STAIR_COL0 = 5
STAIR_COLS = 30
STAIR_A0 = STAIR_COL0 * COL_DEG                 # relative to ANG0
# the user's wish (2026-12-06): one turn more round the tower, so that it climbs more gently to the upper
# floor, ten metres up. Its angles run on past 360 ("unwrapped"): at one place of the wall there are now two
# treads, one turn (some six metres) apart; stair_u() says which of them a body is on.
STAIR_TURNS = 1
STAIR_A1 = (STAIR_COL0 + STAIR_COLS) * COL_DEG + 360.0 * STAIR_TURNS
STEPS = 50                  # (as many as before per metre: each still 0.2 m high, but deeper)
# a low wall along the stair's inner edge (the user's wish), so that nobody falls into the middle
RAIL_W = 0.24
RAIL_H = 1.0
LEDGE_COLS = 11
LEDGE_A0 = STAIR_A1 - 360.0 * STAIR_TURNS      # (the floor starts where the stair ends: as an angle of the wall)
LEDGE_A1 = LEDGE_A0 + LEDGE_COLS * COL_DEG
LEDGE_RIN = 1.0

# wall height above the doorway centre, going counter clockwise (the parapet round the upper floor stays low)
TALLER = 5.0                # the user's wish: the tower five metres higher than it was
_PROFILE = [(a, h + TALLER) for a, h in ((0.0, 6.4), (30.0, 8.0), (70.0, 11.2), (120.0, 12.8), (170.0, 12.4),
                                          (215.0, 10.0), (245.0, 7.2), (251.0, 6.0), (360.0, 6.4))]
_PARAPET = [6.0, 5.6, 5.6, 5.2, 5.2, 5.6, 6.0, 5.6, 5.2, 5.6, 6.0]

STONE = (0.92, 0.90, 0.86, 1.0)

# the fallen curtain wall: from where to where round the back (angles relative to column 0, between the
# mine track behind the tower and the lake path to its door), how far out, how thick, how high
CURTAIN_A0, CURTAIN_A1 = 177.0, 351.0
CURTAIN_R0 = RO + 5.0
CURTAIN_R1 = CURTAIN_R0 + 1.0
CURTAIN_H = 5.0
CURTAIN_FALL = 32.0         # degrees over which each end crumbles down to the ground


def _profile(phi):
    for (a0, h0), (a1, h1) in zip(_PROFILE[:-1], _PROFILE[1:]):
        if a0 <= phi <= a1:
            return h0 + (h1 - h0) * (phi - a0) / (a1 - a0)
    return _PROFILE[-1][1]


class Tower:
    def __init__(self, terrain):
        self.cx, self.cy = cfg.TOWER_POS
        self.base = terrain.tower_base
        self._terrain = terrain
        rng = np.random.default_rng(cfg.WORLD_SEED + 3)
        tops = []
        for i in range(COLS):
            phi = (i + 0.5) * COL_DEG - DOOR_COLS * COL_DEG * 0.5
            if phi < 0.0:
                phi += 360.0
            k = i - (STAIR_COL0 + STAIR_COLS)
            if 0 <= k < LEDGE_COLS:
                h = _PARAPET[k] + FLOOR_H - 5.0     # (the parapet stands on the floor)
            else:
                h = _profile(phi)
                if i >= DOOR_COLS + 1:
                    h += rng.choice([-0.8, -0.4, 0.0, 0.0, 0.4, 0.8])
                h = round(h / ROW) * ROW
            tops.append(max(h, DOOR_H + 1.6))
        self.col_top = tops
        self.reach = RO + 1.0

    # ================================================================== geometry helpers
    def angle_of(self, x, y):
        """Angle (degrees, 0 .. 360) of a point around the tower, measured from column 0."""
        a = math.degrees(math.atan2(y - self.cy, x - self.cx)) - ANG0
        return a % 360.0

    def point(self, rel_deg, r, z=0.0):
        """World position for an angle relative to column 0, a radius and a height above the base."""
        a = math.radians(rel_deg + ANG0)
        return self.cx + math.cos(a) * r, self.cy + math.sin(a) * r, self.base + z

    def door_points(self):
        """(outside point, inside point) of the doorway, on the ground."""
        mid = DOOR_COLS * COL_DEG * 0.5
        return self.point(mid, RO + 1.4), self.point(mid, RI - 1.0)

    def stair_height(self, rel_deg):
        """Height above the base of the stair tread at an (unwrapped) angle (None outside the stair). This
        is the top of the tread as it is drawn, step by step, so that feet stand on the stone and neither
        sink into it nor hover over it."""
        if rel_deg < STAIR_A0 or rel_deg > STAIR_A1:
            return None
        k = min(int((rel_deg - STAIR_A0) / (STAIR_A1 - STAIR_A0) * STEPS), STEPS - 1)
        return (k + 1) * FLOOR_H / STEPS

    def stair_heights(self, rel_deg):
        """The tops of all treads at an angle of the wall (0 .. 360): one on each turn of the stair there."""
        out = []
        for t in range(STAIR_TURNS + 1):
            h = self.stair_height(rel_deg + 360.0 * t)
            if h is not None:
                out.append(h)
        return out

    def stair_u(self, rel_deg, z):
        """The unwrapped stair angle of a body at an angle of the wall (0 .. 360) and height z (absolute):
        the turn whose tread is nearest its feet."""
        best, best_d = rel_deg, 1e9
        for t in range(STAIR_TURNS + 1):
            u = rel_deg + 360.0 * t
            if STAIR_A0 - 6.0 <= u <= STAIR_A1 + 6.0:
                h = (u - STAIR_A0) / (STAIR_A1 - STAIR_A0) * FLOOR_H
                d = abs(h - (z - self.base))
                if d < best_d:
                    best, best_d = u, d
        return best

    def _wall(self, rel_deg):
        """Solid interval (bottom, top) of the wall at an angle, above the base."""
        i = int(rel_deg / COL_DEG) % COLS
        return (DOOR_H if i < DOOR_COLS else -2.0), self.col_top[i]

    # ================================================================== collision
    def solids(self, x, y):
        """Absolute (z0, z1) solid intervals of the tower at a point."""
        dx = x - self.cx
        dy = y - self.cy
        r = math.hypot(dx, dy)
        if r > RO:
            return ()
        a = self.angle_of(x, y)
        b = self.base
        if r >= RI:
            lo, hi = self._wall(a)
            return ((b + lo, b + hi),)
        out = [(b - 2.0, b + 0.04)]
        if r >= RS:
            for hs in self.stair_heights(a):
                if r < RS + RAIL_W:
                    out.append((b + hs - SLAB, b + hs + RAIL_H))        # the low wall along its inner edge
                else:
                    out.append((b + hs - SLAB, b + hs))
        if r >= LEDGE_RIN and LEDGE_A0 <= a <= LEDGE_A1:
            out.append((b + FLOOR_H - SLAB, b + FLOOR_H))
        return out

    def support(self, x, y, feet, step):
        """Highest tower surface at (x, y) that a body with its feet at `feet` can stand on,
        or None."""
        best = None
        for z0, z1 in self.solids(x, y):
            if z1 <= feet + step and (best is None or z1 > best):
                best = z1
        return best

    def ceiling(self, x, y, feet, height):
        """Lowest underside above the feet that the head would hit, or None."""
        best = None
        for z0, z1 in self.solids(x, y):
            if z0 > feet + 0.5 and z0 < feet + height + 0.05 and (best is None or z0 < best):
                best = z0
        return best

    def resolve(self, ox, oy, nx, ny, feet, radius, height, step):
        """Keep a standing body (a cylinder) out of the masonry. (ox, oy) is where it was,
        (nx, ny) where it wants to be; returns the corrected position."""
        dx = nx - self.cx
        dy = ny - self.cy
        r = math.hypot(dx, dy)
        if r > RO + radius:
            return nx, ny
        z = feet - self.base
        a = self.angle_of(nx, ny)
        odx = ox - self.cx
        ody = oy - self.cy
        r_old = math.hypot(odx, ody)
        a_old = self.angle_of(ox, oy)
        changed = False

        def hits(lo, hi):
            return hi > z + step and lo < z + height

        # ---- the wall ring
        if RI - radius < r < RO + radius:
            lo, hi = self._wall(a)
            if hits(lo, hi):
                old_in = RI - radius < r_old < RO + radius
                if old_in and not hits(*self._wall(a_old)):
                    a = a_old                           # in the doorway / on the wall top: no sideways
                else:
                    r = RI - radius if r_old < (RI + RO) * 0.5 else RO + radius
                changed = True
            elif lo > 0.0:
                # inside the doorway: keep clear of the jambs
                margin = math.degrees(radius / max(r, 0.5)) + 0.5
                a_min = margin
                a_max = DOOR_COLS * COL_DEG - margin
                if a > 180.0:
                    a -= 360.0
                if a < a_min:
                    a = a_min
                    changed = True
                elif a > a_max:
                    a = a_max
                    changed = True
        # ---- the stair along the inner wall, and the low wall along its inner edge
        if RS - radius < r <= RI - radius + 1e-6 or (RS - radius < r < RI):
            for hs in self.stair_heights(a % 360.0):
                if RS - radius < r < RS + RAIL_W + radius and hits(hs - SLAB, hs + RAIL_H):
                    # the low wall: who is on the stair stays on it, who is below or in the middle stays there
                    r = RS + RAIL_W + radius if r_old >= RS + RAIL_W + radius - 0.05 else RS - radius
                    changed = True
                elif r >= RS + RAIL_W + radius and hits(hs - SLAB, hs):
                    a = a_old
                    r = min(r, max(r_old, RS + RAIL_W + radius))
                    changed = True
        # ---- the remaining upper floor
        if LEDGE_RIN - radius < r < RI and LEDGE_A0 - 3.0 <= (a % 360.0) <= LEDGE_A1 + 3.0:
            if hits(FLOOR_H - SLAB, FLOOR_H):
                return ox, oy
        if not changed:
            return nx, ny
        ar = math.radians(a + ANG0)
        return self.cx + math.cos(ar) * r, self.cy + math.sin(ar) * r

    def inside(self, x, y):
        return math.hypot(x - self.cx, y - self.cy) < RI

    # ================================================================== finding the way
    def zone(self, x, y, z):
        """'out', 'in' (ground floor) or 'up' (stair, upper floor, wall top)."""
        r = math.hypot(x - self.cx, y - self.cy)
        if r > RO + 0.2:
            return "out"
        if z - self.base > 0.9:
            return "up"
        return "in" if r < RI else "out"

    def route(self, x, y, z, tx, ty, tz):
        """Next point to walk to on the way from (x, y, z) to (tx, ty, tz), taking the
        doorway and the stair into account. Returns (wx, wy)."""
        a = self.zone(x, y, z)
        b = self.zone(tx, ty, tz)
        if a == b and a != "up":
            return tx, ty
        d_out, d_in = self.door_points()
        r = math.hypot(x - self.cx, y - self.cy)
        ang = self.angle_of(x, y)
        mid = DOOR_COLS * COL_DEG * 0.5
        door_ang = ang if ang < 180.0 else ang - 360.0
        in_door = abs(door_ang - mid) < mid and RI - 1.3 < r < RO + 1.7
        rm = (RS + RAIL_W + RI) * 0.5
        if a == "out":
            if math.hypot(tx - self.cx, ty - self.cy) > RO + 0.2 and b == "out":
                return tx, ty
            if in_door or math.hypot(x - d_out[0], y - d_out[1]) < 0.9:
                return d_in[0], d_in[1]
            # walk around the tower to the doorway without hugging the wall
            if r < RO + 2.2:
                da = ((mid - door_ang + 180.0) % 360.0) - 180.0
                step = max(-40.0, min(40.0, da))
                if abs(da) > 28.0:
                    px, py, _ = self.point(ang + step, RO + 2.6)
                    return px, py
            return d_out[0], d_out[1]
        if a == "in":
            if b == "out":
                if in_door:
                    return d_out[0], d_out[1]
                return d_in[0], d_in[1]
            # up the stair (on its first steps), or to its foot
            if r > RS + RAIL_W - 0.1 and STAIR_A0 - 4.0 <= ang <= STAIR_A0 + 60.0:
                px, py, _ = self.point(ang + 14.0, rm)
                return px, py
            px, py, _ = self.point(STAIR_A0 + 3.0, rm)
            return px, py
        # a == "up": where on the stair (unwrapped: past STAIR_A1 is the upper floor)
        u = self._way_u(ang, z)
        if b == "up":
            ta = self.angle_of(tx, ty)
            tu = self._way_u(ta, tz)
            if u >= STAIR_A1 - 2.0 and tu >= STAIR_A1 - 2.0:
                return tx, ty                               # both on the floor / parapet
            if abs(tu - u) > 10.0:
                step = 14.0 if tu > u else -14.0
                px, py, _ = self.point(min(u + step, STAIR_A1 + 4.0), rm)
                return px, py
            return tx, ty
        # going down
        if u > STAIR_A1:
            px, py, _ = self.point(STAIR_A1 - 4.0, rm)
            return px, py
        if u > STAIR_A0 + 6.0:
            px, py, _ = self.point(u - 14.0, rm)
            return px, py
        return d_in[0], d_in[1]

    def _way_u(self, ang, z):
        """For finding the way: the unwrapped stair angle, the upper floor counted on past the stair's end."""
        if z - self.base > FLOOR_H - 0.6 and LEDGE_A0 - 2.0 <= ang <= LEDGE_A1 + 3.0:
            return STAIR_A1 + (ang - LEDGE_A0)
        return self.stair_u(ang, z)

    # ================================================================== mesh
    def _block(self, mesh, a0, a1, z0, z1, r0=RI, r1=RO, shade=1.0, faces="oitbse", sub=1):
        """An annular sector block. faces: o outer, i inner, t top, b bottom, s start side, e end side."""
        cx, cy, base = self.cx, self.cy, self.base
        tile = 2.0
        for k in range(sub):
            b0 = a0 + (a1 - a0) * k / sub
            b1 = a0 + (a1 - a0) * (k + 1) / sub
            ra0 = math.radians(b0 + ANG0)
            ra1 = math.radians(b1 + ANG0)
            c0, s0 = math.cos(ra0), math.sin(ra0)
            c1, s1 = math.cos(ra1), math.sin(ra1)
            za = base + z0
            zb = base + z1

            def P(c, s, r, z):
                return (cx + c * r, cy + s * r, z)

            col = (STONE[0] * shade, STONE[1] * shade, STONE[2] * shade, 1.0)
            if "o" in faces:
                u0 = math.radians(b0) * r1 / tile
                u1 = math.radians(b1) * r1 / tile
                mesh.add([P(c0, s0, r1, za), P(c1, s1, r1, za), P(c1, s1, r1, zb), P(c0, s0, r1, zb)],
                         [(c0, s0, 0), (c1, s1, 0), (c1, s1, 0), (c0, s0, 0)],
                         [(u0, z0 / tile), (u1, z0 / tile), (u1, z1 / tile), (u0, z1 / tile)],
                         [(0, 1, 2), (0, 2, 3)], col)
            if "i" in faces:
                u0 = math.radians(b0) * r1 / tile + 0.37
                u1 = math.radians(b1) * r1 / tile + 0.37
                ci = (col[0] * 0.80, col[1] * 0.80, col[2] * 0.80, 1.0)
                mesh.add([P(c1, s1, r0, za), P(c0, s0, r0, za), P(c0, s0, r0, zb), P(c1, s1, r0, zb)],
                         [(-c1, -s1, 0), (-c0, -s0, 0), (-c0, -s0, 0), (-c1, -s1, 0)],
                         [(u1, z0 / tile), (u0, z0 / tile), (u0, z1 / tile), (u1, z1 / tile)],
                         [(0, 1, 2), (0, 2, 3)], ci)
            if "t" in faces:
                pts = [P(c0, s0, r0, zb), P(c0, s0, r1, zb), P(c1, s1, r1, zb), P(c1, s1, r0, zb)]
                ct = (col[0] * 0.88, col[1] * 0.93, col[2] * 0.82, 1.0)
                mesh.add(pts, (0, 0, 1), [(p[0] / tile, p[1] / tile) for p in pts], [(0, 1, 2), (0, 2, 3)], ct)
            if "b" in faces:
                pts = [P(c0, s0, r1, za), P(c0, s0, r0, za), P(c1, s1, r0, za), P(c1, s1, r1, za)]
                cb = (col[0] * 0.6, col[1] * 0.6, col[2] * 0.6, 1.0)
                mesh.add(pts, (0, 0, -1), [(p[0] / tile, p[1] / tile) for p in pts], [(0, 1, 2), (0, 2, 3)], cb)
            cs = (col[0] * 0.9, col[1] * 0.9, col[2] * 0.9, 1.0)
            if "s" in faces and k == 0:
                mesh.add([P(c0, s0, r1, za), P(c0, s0, r0, za), P(c0, s0, r0, zb), P(c0, s0, r1, zb)],
                         (s0, -c0, 0), [(r1 / tile, z0 / tile), (r0 / tile, z0 / tile),
                                        (r0 / tile, z1 / tile), (r1 / tile, z1 / tile)],
                         [(0, 2, 1), (0, 3, 2)], cs)       # wound so that it faces outward, like its normal
            if "e" in faces and k == sub - 1:
                mesh.add([P(c1, s1, r0, za), P(c1, s1, r1, za), P(c1, s1, r1, zb), P(c1, s1, r0, zb)],
                         (-s1, c1, 0), [(r0 / tile, z0 / tile), (r1 / tile, z0 / tile),
                                        (r1 / tile, z1 / tile), (r0 / tile, z1 / tile)],
                         [(0, 2, 1), (0, 3, 2)], cs)

    def build(self, gfx, parent, vegetation=None):
        """Create the visible tower. Returns the list of extra circle colliders (rubble)."""
        from .vegetation import Collider, _leaf_cards
        from .texgen import LEAF_CELLS, atlas_rect
        rng = np.random.default_rng(cfg.WORLD_SEED + 4)
        stone = Mesh()
        tops = self.col_top
        # ---- the wall, one column at a time
        for i in range(COLS):
            a0 = i * COL_DEG
            a1 = a0 + COL_DEG
            top = tops[i]
            prev_top = tops[(i - 1) % COLS]
            next_top = tops[(i + 1) % COLS]
            shade = rng.uniform(0.90, 1.04)
            if i < DOOR_COLS:
                # above the doorway: a shallow arch made of narrow voussoirs
                sub = 3
                for k in range(sub):
                    u0 = (i * sub + k) / (DOOR_COLS * sub) * 2.0 - 1.0
                    u1 = (i * sub + k + 1) / (DOOR_COLS * sub) * 2.0 - 1.0
                    um = (u0 + u1) * 0.5
                    zb = DOOR_H - 0.55 * (1.0 - math.sqrt(max(1.0 - um * um, 0.0)))
                    b0 = a0 + COL_DEG * k / sub
                    b1 = a0 + COL_DEG * (k + 1) / sub
                    self._block(stone, b0, b1, zb, top, shade=shade, faces="oitbse")
                continue
            faces = "oit"
            if prev_top < top or i == DOOR_COLS:
                faces += "s"
            if next_top < top or i == COLS - 1:
                faces += "e"
            # split tall columns so that the lighting is not one flat quad
            z = -1.2
            while z < top - 1e-6:
                z2 = min(z + 3.2, top)
                f = faces.replace("t", "") if z2 < top - 1e-6 else faces
                self._block(stone, a0, a1, z, z2, shade=shade * (0.86 + 0.14 * min(max(z, 0.0) / 3.0, 1.0)),
                            faces=f)
                z = z2
            # a few stones stand proud of the wall
            if rng.random() < 0.5:
                zc = rng.uniform(0.6, max(top - 0.8, 0.8))
                zc = round(zc / ROW) * ROW
                self._block(stone, a0 + 1.0, a1 - 1.0, zc, zc + ROW, r0=RO - 0.05, r1=RO + rng.uniform(0.04, 0.09),
                            shade=shade * 1.06, faces="otbse")
        # ---- arrow slits (painted dark, set into a shallow frame)
        for i, zc in ((9, 3.4), (17, 7.6), (25, 3.8), (31, 8.4), (41, 2.6), (13, 9.6), (21, 12.6), (15, 14.4),
                      (27, 13.8), (7, 12.0)):
            if tops[i] < zc + 1.4:
                continue
            am = (i + 0.5) * COL_DEG
            slit = Mesh()
            self._block(slit, am - 0.9, am + 0.9, zc, zc + 1.15, r0=RO - 0.02, r1=RO + 0.012, faces="o")
            slit.set_color((0.04, 0.04, 0.045, 1.0))
            slit.uv[:] = 0.0
            stone.add_mesh(slit)
            self._block(stone, am - 2.3, am + 2.3, zc - 0.16, zc, r0=RO - 0.05, r1=RO + 0.07, shade=1.08,
                        faces="otbse")
        # ---- ground floor
        seg = 24
        ang = np.arange(seg) / seg * math.tau
        ring = np.stack([self.cx + np.cos(ang) * (RI + 0.1), self.cy + np.sin(ang) * (RI + 0.1),
                         np.full(seg, self.base + 0.04)], axis=1)
        pos = np.concatenate([[[self.cx, self.cy, self.base + 0.04]], ring])
        idx = np.arange(seg)
        tri = np.stack([np.zeros(seg, dtype=int), 1 + idx, 1 + (idx + 1) % seg], axis=1)
        stone.add(pos, (0, 0, 1), pos[:, :2] * 0.33, tri, (0.62, 0.61, 0.58, 1.0))
        # threshold slab in the doorway
        self._block(stone, 0.0, DOOR_COLS * COL_DEG, -0.4, 0.05, r0=RI - 0.1, r1=RO + 0.35, shade=0.8, faces="otse")
        # ---- stair treads
        da = (STAIR_A1 - STAIR_A0) / STEPS
        rise = FLOOR_H / STEPS
        for k in range(STEPS):
            a0 = STAIR_A0 + k * da
            top = (k + 1) * rise
            self._block(stone, a0, a0 + da + 0.4, top - SLAB, top, r0=RS, r1=RI + 0.05,
                        shade=rng.uniform(0.86, 1.0), faces="itbse", sub=2)
            self._block(stone, a0, a0 + da + 0.4, top, top + RAIL_H, r0=RS, r1=RS + RAIL_W,
                        shade=rng.uniform(0.82, 0.95), faces="oitse", sub=2)
        # ---- the remaining floor, with a ragged inner edge
        for k in range(LEDGE_COLS):
            a0 = LEDGE_A0 + k * COL_DEG
            rin = LEDGE_RIN + rng.uniform(0.0, 0.55)
            if k == 0 or k == LEDGE_COLS - 1:
                rin += 0.5
            self._block(stone, a0, a0 + COL_DEG, FLOOR_H - SLAB, FLOOR_H, r0=rin, r1=RI + 0.05,
                        shade=rng.uniform(0.84, 0.98), faces="itbse")
        stone_np = parent.attachNewNode(stone.to_node("tower_stone"))
        stone_np.setShader(gfx.shaders.get("object"))
        stone_np.setTexture(gfx.tex.stone)

        # ---- timber: the beams under the floor, crates and barrels
        wood = Mesh()
        for k in (1, 4, 7, 10):
            am = LEDGE_A0 + (k + 0.5) * COL_DEG
            x, y, z = self.point(am, (RI + LEDGE_RIN) * 0.5 + 0.2, FLOOR_H - SLAB - 0.11)
            b = box(RI - LEDGE_RIN, 0.2, 0.22, uv_scale=0.5)
            b.transform(mat_chain(mat_translate(x, y, z), mat_rot_z(am + ANG0)))
            wood.add_mesh(b)
        colliders = []
        stores = Mesh()                             # the barrels and crates from their model files
        # (spread out so that none stands in another; the crate at 277 has the bread on it, see pickups.py)
        for am, r, kind in ((250.0, 2.55, "barrel"), (277.0, 2.6, "crate"), (303.0, 2.5, "barrel"),
                            (329.0, 2.55, "crate")):
            x, y, z = self.point(am, r, 0.04)
            f = store_model(kind)
            if kind == "barrel":
                m = f if f is not None else make_barrel()
                m.transform(mat_chain(mat_translate(x, y, z), mat_rot_z(rng.random() * 360.0)))
                colliders.append(Collider(x, y, 0.40, z, z + 0.95, "prop"))
            else:
                s = rng.uniform(0.7, 0.9)
                if f is not None:
                    m = f.transform(mat_scale(s / 0.8, s / 0.8, s / 0.7))
                else:
                    m = box(s, s, s, (0, 0, s * 0.5), uv_scale=1.2)
                    m.tint((0.92, 0.86, 0.74))
                m.transform(mat_chain(mat_translate(x, y, z), mat_rot_z(rng.random() * 90.0)))
                colliders.append(Collider(x, y, s * 0.62, z, z + s, "prop"))
            (stores if f is not None else wood).add_mesh(m)
        if len(stores.pos):
            st_np = parent.attachNewNode(stores.to_node("tower_stores"))
            st_np.setShader(gfx.shaders.get("object"))
            st_np.setTexture(gfx.tex.white)
        wood_np = parent.attachNewNode(wood.to_node("tower_wood"))
        wood_np.setShader(gfx.shaders.get("object"))
        wood_np.setTexture(gfx.tex.wood)

        # ---- rubble: fallen blocks and boulders around the foot of the wall
        rubble = Mesh()
        rocks = Mesh()
        for _ in range(26):
            am = rng.uniform(60.0, 330.0)
            r = RO + rng.uniform(0.5, 4.2)               # (inside the curtain wall)
            x, y, _z = self.point(am, r)
            z = self._ground(x, y)
            if rng.random() < 0.6:
                sx, sy, sz = rng.uniform(0.35, 0.8), rng.uniform(0.3, 0.55), rng.uniform(0.25, 0.42)
                m = box(sx, sy, sz, uv_scale=0.5)
                m.tint((0.86, 0.85, 0.80))
                m.transform(mat_chain(mat_translate(x, y, z + sz * 0.3), mat_rot_z(rng.random() * 360.0),
                                      mat_rot_x(rng.normal(0, 14))))
                rubble.add_mesh(m)
                rr = max(sx, sy) * 0.55
                top = z + sz * 0.8
            else:
                s = rng.uniform(0.3, 0.75)
                m = blob(s, s * rng.uniform(0.7, 1.0), s * 0.62, seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.3,
                         uv_scale=0.5)
                m.tint((0.82, 0.82, 0.78))
                m.transform(mat_chain(mat_translate(x, y, z + s * 0.15), mat_rot_z(rng.random() * 360.0)))
                rocks.add_mesh(m)
                rr = s * 0.8
                top = z + s * 0.6
            if rr > 0.28:
                colliders.append(Collider(x, y, rr, z - 0.3, top, "rock"))
        # a heap of fallen masonry inside, at the foot of the stair's far end
        for _ in range(7):
            am = rng.uniform(215.0, 250.0)
            r = rng.uniform(0.8, 2.0)
            x, y, z = self.point(am, r, 0.04)
            sx, sy, sz = rng.uniform(0.35, 0.7), rng.uniform(0.3, 0.5), rng.uniform(0.25, 0.4)
            m = box(sx, sy, sz, uv_scale=0.5)
            m.tint((0.80, 0.79, 0.75))
            m.transform(mat_chain(mat_translate(x, y, z + sz * 0.35), mat_rot_z(rng.random() * 360.0),
                                  mat_rot_x(rng.normal(0, 16))))
            rubble.add_mesh(m)
        rub_np = parent.attachNewNode(rubble.to_node("tower_rubble"))
        rub_np.setShader(gfx.shaders.get("object"))
        rub_np.setTexture(gfx.tex.stone)
        rock_np = parent.attachNewNode(rocks.to_node("tower_rocks"))
        rock_np.setShader(gfx.shaders.get("object"))
        rock_np.setTexture(gfx.tex.rock)

        colliders += self._curtain(gfx, parent, rng)

        # ---- ivy climbing the outside
        if vegetation is not None:
            rect = atlas_rect(LEAF_CELLS, "bush")
            for am, hmax in ((75.0, 9.5), (140.0, 12.0), (200.0, 7.0), (318.0, 4.2), (20.0, 5.0)):
                z = 0.2
                a = am
                while z < hmax:
                    x, y, zz = self.point(a, RO + 0.22, z)
                    cxp, cyp, _ = self.point(a, RO - 1.5, z)
                    m = _leaf_cards(rng, (x, y, zz), 0.62, 3, rect, (1.3, 1.9), (cxp, cyp, zz - 0.5), 2.2,
                                    rng.uniform(0.72, 0.95), (0.03, 0.1), 0.0)
                    vegetation.add_mesh("leaves", m, x, y)
                    z += rng.uniform(0.45, 0.8)
                    a += rng.normal(0.0, 2.2)
        self.stone_np = stone_np
        return colliders

    def _ground(self, x, y):
        return self._terrain.height(x, y)

    def curtain_top(self, rel_deg):
        """How high the curtain wall stands (above the tower's base) at an angle; 0 where there is none."""
        if not CURTAIN_A0 <= rel_deg <= CURTAIN_A1:
            return 0.0
        d = min(rel_deg - CURTAIN_A0, CURTAIN_A1 - rel_deg)
        t = min(1.0, d / CURTAIN_FALL)
        # (crumbled: down to the ground at the ends, steeply at first, then in a long slope of fallen courses)
        return CURTAIN_H * (t ** 1.4) * (0.75 + 0.25 * t)

    def _curtain(self, gfx, parent, rng):
        """The fallen curtain wall round the back of the tower: courses of stone five metres high, half way
        round, its top broken and ragged; at each end it crumbles down, column after column lower, to a stub
        on the ground. Broken stones lie along both sides of it, the most where it has come down."""
        from .vegetation import Collider
        wall = Mesh()
        colliders = []
        step = 2.4                                      # degrees a column (about 0.42 m at the wall)
        n = int(round((CURTAIN_A1 - CURTAIN_A0) / step))
        rm = (CURTAIN_R0 + CURTAIN_R1) * 0.5
        tops, foots = [], []
        # the broken top: not battlements but a wandering line, the courses gone a few at a time, with a
        # notch here and there where more has fallen out
        drift = 0.0
        for i in range(n):
            a0 = CURTAIN_A0 + i * step
            am = a0 + step * 0.5
            ground = [self._ground(*self.point(a, r)[:2]) - self.base for a in (a0, a0 + step)
                      for r in (CURTAIN_R0, CURTAIN_R1)]
            if rng.random() < 0.35:
                drift = min(0.4, max(-1.6, drift + rng.choice([-0.4, 0.4])))
            h = self.curtain_top(am)
            if h > 0.6:
                h += drift * min(1.0, h / 2.5)
                if rng.random() < 0.06:
                    h -= rng.uniform(0.8, 1.6)
            top = max(sum(ground) / 4.0 + round(h / ROW) * ROW, max(ground) + 0.25)
            tops.append(top)
            foots.append(min(ground) - 0.6)
        for i in range(n):
            a0 = CURTAIN_A0 + i * step
            a1 = a0 + step
            top, foot = tops[i], foots[i]
            faces = "oit"
            if i == 0 or tops[i - 1] < top:
                faces += "s"
            if i == n - 1 or tops[i + 1] < top:
                faces += "e"
            shade = rng.uniform(0.84, 1.0)
            z = foot
            while z < top - 1e-6:                       # (in lifts, so that the light falls on it course by course)
                z2 = min(z + 1.6, top)
                f = faces.replace("t", "") if z2 < top - 1e-6 else faces
                self._block(wall, a0, a1, z, z2, r0=CURTAIN_R0, r1=CURTAIN_R1,
                            shade=shade * (0.88 + 0.12 * min(max(z, 0.0) / 2.0, 1.0)), faces=f)
                z = z2
            # a stone or two standing proud of the faces, a loose one sitting on the broken top
            if rng.random() < 0.35 and top > 1.2:
                zc = round(rng.uniform(0.4, top - 0.6) / ROW) * ROW
                side = rng.random() < 0.5
                self._block(wall, a0 + 0.3, a1 - 0.3, zc, zc + ROW,
                            r0=(CURTAIN_R1 - 0.05) if side else (CURTAIN_R0 - rng.uniform(0.04, 0.08)),
                            r1=(CURTAIN_R1 + rng.uniform(0.04, 0.08)) if side else (CURTAIN_R0 + 0.05),
                            shade=shade * 1.06, faces="oitbse")
            if rng.random() < 0.25 and top > 1.0:
                ra = rng.uniform(CURTAIN_R0 + 0.15, CURTAIN_R1 - 0.45)
                self._block(wall, a0 + 0.2, a1 - 0.6, top, top + ROW * rng.uniform(0.6, 1.0), r0=ra, r1=ra + 0.35,
                            shade=shade * 0.95, faces="oitbse")
        # the colliders: a row of posts along the wall, as high as it stands (the low stubs at its ends can
        # be stepped over)
        a = CURTAIN_A0
        while a <= CURTAIN_A1:
            i = min(int((a - CURTAIN_A0) / step), n - 1)
            x, y, _z = self.point(a, rm)
            if tops[i] > 0.45:
                colliders.append(Collider(x, y, 0.56, self.base + foots[i], self.base + tops[i], "rock"))
            a += 2.4
        wall_np = parent.attachNewNode(wall.to_node("curtain_wall"))
        wall_np.setShader(gfx.shaders.get("object"))
        wall_np.setTexture(gfx.tex.stone)

        # ---- broken stones: squared blocks fallen from it, lying along both sides, thickest where it came down
        rubble = Mesh()
        for _ in range(70):
            am = rng.uniform(CURTAIN_A0 - 6.0, CURTAIN_A1 + 6.0)
            missing = CURTAIN_H - self.curtain_top(min(max(am, CURTAIN_A0), CURTAIN_A1))
            if rng.random() > 0.35 + 0.65 * missing / CURTAIN_H:
                am = rng.uniform(CURTAIN_A0 + CURTAIN_FALL * 0.4, CURTAIN_A1 - CURTAIN_FALL * 0.4)
            out = rng.random() < 0.6
            r = (CURTAIN_R1 + rng.uniform(0.2, 3.2)) if out else (CURTAIN_R0 - rng.uniform(0.2, 2.2))
            x, y, _z = self.point(am, r)
            z = self._ground(x, y)
            big = rng.random() < 0.15
            if big:                                     # a slab of several courses come down whole
                sx, sy, sz = rng.uniform(1.0, 1.8), rng.uniform(0.7, 1.0), rng.uniform(0.6, 0.9)
            else:
                sx, sy, sz = rng.uniform(0.3, 0.7), rng.uniform(0.25, 0.5), rng.uniform(0.2, 0.4)
            m = box(sx, sy, sz, uv_scale=0.5)
            m.tint((0.86, 0.84, 0.79) if rng.random() < 0.7 else (0.74, 0.73, 0.69))
            m.transform(mat_chain(mat_translate(x, y, z + sz * 0.22), mat_rot_z(rng.random() * 360.0),
                                  mat_rot_x(rng.normal(0, 18 if not big else 10))))
            rubble.add_mesh(m)
            if max(sx, sy) > 0.6:
                colliders.append(Collider(x, y, max(sx, sy) * 0.5, z - 0.3, z + sz * 0.75, "rock"))
        rub_np = parent.attachNewNode(rubble.to_node("curtain_rubble"))
        rub_np.setShader(gfx.shaders.get("object"))
        rub_np.setTexture(gfx.tex.stone)
        return colliders


_STORES = {}


def store_model(kind):
    """The barrel or the crate from its model file (made in Blender: tools/models/stores.py, standing on the
    ground at the origin, coloured in its vertices: draw it with the white texture), or None."""
    if kind not in _STORES:
        from .personfile import read_static
        _STORES[kind] = read_static("models/%s.glb" % kind)
    m = _STORES[kind]
    return m.copy() if m is not None else None


def make_barrel():
    prof = [(0.0, 0.0), (0.30, 0.0), (0.30, 0.0), (0.36, 0.25), (0.385, 0.47), (0.36, 0.70), (0.30, 0.95),
            (0.30, 0.95), (0.27, 0.95), (0.27, 0.95), (0.27, 0.90), (0.27, 0.90), (0.0, 0.90)]
    m = lathe(prof, 12, u_scale=3.0, v_scale=1.0)
    m.tint((0.80, 0.70, 0.56))
    for z in (0.2, 0.75):
        r = 0.355 if z == 0.2 else 0.352
        hoop = lathe([(r + 0.008, z - 0.03), (r + 0.016, z), (r + 0.008, z + 0.03)], 12)
        hoop.set_color((0.22, 0.21, 0.20, 1.0))
        hoop.uv[:] = 0.0
        m.add_mesh(hoop)
    return m
