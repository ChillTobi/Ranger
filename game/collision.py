"""Collision without a physics engine.

The static world is: the terrain height field, vertical cylinders (trees, rocks, props)
in a uniform grid, and structures (the tower) that describe themselves as solid
height intervals. Characters are upright cylinders that walk on whatever supports them."""
import math

from . import config as cfg

CELL = 6.0
MAX_SLOPE = 1.15            # terrain steeper than this (rise / run) cannot be climbed


class Physics:
    def __init__(self, terrain, colliders=(), structures=()):
        self.terrain = terrain
        self.structures = list(structures)
        self.grid = {}
        self.count = 0
        # places near the valley's ring and beyond it where animals may go (the bear's cave): (x, y, radius)
        self.dens = []
        for c in colliders:
            self.add(c)

    # ------------------------------------------------------------------ static cylinders
    def add(self, c):
        x0 = int(math.floor((c.x - c.r) / CELL))
        x1 = int(math.floor((c.x + c.r) / CELL))
        y0 = int(math.floor((c.y - c.r) / CELL))
        y1 = int(math.floor((c.y + c.r) / CELL))
        for iy in range(y0, y1 + 1):
            for ix in range(x0, x1 + 1):
                self.grid.setdefault((ix, iy), []).append(c)
        self.count += 1

    def remove(self, c):
        x0 = int(math.floor((c.x - c.r) / CELL))
        x1 = int(math.floor((c.x + c.r) / CELL))
        y0 = int(math.floor((c.y - c.r) / CELL))
        y1 = int(math.floor((c.y + c.r) / CELL))
        for iy in range(y0, y1 + 1):
            for ix in range(x0, x1 + 1):
                lst = self.grid.get((ix, iy))
                if lst and c in lst:
                    lst.remove(c)

    def nearby(self, x, y, r):
        """Colliders whose grid cells overlap the square around (x, y). May repeat."""
        x0 = int(math.floor((x - r) / CELL))
        x1 = int(math.floor((x + r) / CELL))
        y0 = int(math.floor((y - r) / CELL))
        y1 = int(math.floor((y + r) / CELL))
        grid = self.grid
        if x0 == x1 and y0 == y1:
            return grid.get((x0, y0), ())
        out = []
        for iy in range(y0, y1 + 1):
            for ix in range(x0, x1 + 1):
                lst = grid.get((ix, iy))
                if lst:
                    out.extend(lst)
        return out

    # ------------------------------------------------------------------ standing
    def ground(self, x, y, feet, step=cfg.STEP_HEIGHT):
        """Height of the surface that carries a body at (x, y) with its feet at `feet`."""
        h = self.terrain.height(x, y)
        for s in self.structures:
            if abs(x - s.cx) < s.reach and abs(y - s.cy) < s.reach:
                t = s.support(x, y, feet, step)
                if t is not None and t > h:
                    h = t
        lim = feet + step
        for c in self.nearby(x, y, 0.0):
            if h < c.top <= lim:
                dx = x - c.x
                dy = y - c.y
                rr = c.r * 0.92
                if dx * dx + dy * dy < rr * rr:
                    h = c.top
        return h

    def ceiling(self, x, y, feet, height):
        best = None
        for s in self.structures:
            if abs(x - s.cx) < s.reach and abs(y - s.cy) < s.reach:
                c = s.ceiling(x, y, feet, height)
                if c is not None and (best is None or c < best):
                    best = c
        return best

    # ------------------------------------------------------------------ moving
    def roam(self, x, y):
        """The place nearest to (x, y) that lies in the land a body can roam: the valley with its
        ring of mountains, and the high country east of it."""
        r2 = x * x + y * y
        R = cfg.ROAM_RADIUS
        if r2 <= R * R:
            return x, y
        best = None
        for x0, x1, y0, y1 in (cfg.HIGH_EAST, cfg.BEYOND_EAST, cfg.NORTH_ROAM):     # (the high country, the land beyond it)
            if x0 <= x <= x1 and y0 <= y <= y1:
                return x, y
            bx, by = min(max(x, x0), x1), min(max(y, y0), y1)
            d = (bx - x) ** 2 + (by - y) ** 2
            if best is None or d < best[0]:
                best = (d, bx, by)
        k = R / math.sqrt(r2)
        ax, ay = x * k, y * k
        if (ax - x) ** 2 + (ay - y) ** 2 <= best[0]:
            return ax, ay
        return best[1], best[2]

    def move(self, ox, oy, nx, ny, feet, radius, height, step=cfg.STEP_HEIGHT, bound=None):
        """Resolve a horizontal move of an upright cylinder; returns the allowed (x, y). Nothing but
        the lie of the land keeps a body in the valley (the cliff is too steep to climb, see
        limit_slope); `bound` is only the far end of the world, or the range a creature keeps to."""
        top = feet + height
        lim = feet + step
        for _ in range(2):
            pushed = False
            for c in self.nearby(nx, ny, radius):
                if c.top <= lim or c.bottom >= top:
                    continue
                dx = nx - c.x
                dy = ny - c.y
                rr = c.r + radius
                d2 = dx * dx + dy * dy
                if d2 < rr * rr:
                    d = math.sqrt(d2)
                    if d < 1e-6:
                        dx, dy, d = 1.0, 0.0, 1.0
                    k = rr / d
                    nx = c.x + dx * k
                    ny = c.y + dy * k
                    pushed = True
            if not pushed:
                break
        for s in self.structures:
            if abs(nx - s.cx) < s.reach + radius and abs(ny - s.cy) < s.reach + radius:
                nx, ny = s.resolve(ox, oy, nx, ny, feet, radius, height, step)
        if bound:
            r = math.hypot(nx, ny)
            if r > bound:
                k = bound / r
                nx *= k
                ny *= k
        else:
            nx, ny = self.roam(nx, ny)
        return nx, ny

    def limit_slope(self, ox, oy, nx, ny, feet):
        """Stop walking up terrain that is too steep; slide along the contour instead."""
        ter = self.terrain
        h_new = ter.height(nx, ny)
        if h_new <= feet + 0.02:
            return nx, ny
        ex, ey = self.roam(nx + (nx - ox) * 0.0 + 3.5 * (1.0 if nx > 0 else -1.0), ny)
        if abs(ex - nx) < 3.49 and nx > cfg.BEYOND_EAST[1] - 3.5:
            return nx, ny                           # at the far edge of the world nothing may hold him fast
        gx, gy = ter.gradient(nx, ny)
        g2 = gx * gx + gy * gy
        if g2 < MAX_SLOPE * MAX_SLOPE:
            return nx, ny
        dx = nx - ox
        dy = ny - oy
        up = dx * gx + dy * gy
        if up <= 0.0:
            return nx, ny
        k = up / g2
        return nx - gx * k, ny - gy * k

    def blocked_for_animals(self, x, y):
        """True where animals should not walk: water, cliffs, the tower."""
        ter = self.terrain
        if ter.height(x, y) < cfg.WATER_LEVEL + 0.12:
            return True
        if ter.in_river(x, y) and ter.water_level(x, y) - ter.height(x, y) > 0.5:
            return True                             # the pond is too deep for them; the stream they wade
        if math.hypot(x, y) > cfg.PLAY_RADIUS - 6.0:
            for dx, dy, dr in self.dens:
                if math.hypot(x - dx, y - dy) < dr:
                    return False
            return True
        for s in self.structures:
            if getattr(s, "keeps_animals_out", True) and math.hypot(x - s.cx, y - s.cy) < s.reach + 2.0:
                return True
        return False

    # ------------------------------------------------------------------ rays
    def point_solid(self, x, y, z):
        for s in self.structures:
            if abs(x - s.cx) < s.reach and abs(y - s.cy) < s.reach:
                for z0, z1 in s.solids(x, y):
                    if z0 <= z <= z1:
                        return True
        return False

    def segment_hit(self, p0, p1):
        """First hit of the segment p0 -> p1 with the static world.
        Returns (t, kind) with t in 0..1, or None. kind: ground, tree, rock, stone, water."""
        x0, y0, z0 = p0
        x1, y1, z1 = p1
        dx = x1 - x0
        dy = y1 - y0
        dz = z1 - z0
        best_t = 2.0
        best_kind = None
        ter = self.terrain

        # cylinders
        a = dx * dx + dy * dy
        r = math.sqrt(a)
        mx = (x0 + x1) * 0.5
        my = (y0 + y1) * 0.5
        seen = None
        for c in self.nearby(mx, my, r * 0.5 + 0.1):
            if seen is c:
                continue
            seen = c
            fx = x0 - c.x
            fy = y0 - c.y
            cc = fx * fx + fy * fy - c.r * c.r
            if cc <= 0.0:
                t = 0.0
            else:
                if a < 1e-12:
                    continue
                b = 2.0 * (fx * dx + fy * dy)
                disc = b * b - 4.0 * a * cc
                if disc < 0.0:
                    continue
                t = (-b - math.sqrt(disc)) / (2.0 * a)
                if t < 0.0 or t > 1.0:
                    continue
            z = z0 + dz * t
            if c.bottom <= z <= c.top and t < best_t:
                best_t = t
                best_kind = "rock" if c.kind == "rock" else "tree"

        # structures: march in small steps, then bisect
        length = math.sqrt(a + dz * dz)
        near = False
        for s in self.structures:
            if (min(x0, x1) - s.reach < s.cx < max(x0, x1) + s.reach and
                    min(y0, y1) - s.reach < s.cy < max(y0, y1) + s.reach):
                near = True
        if near and length > 1e-6:
            n = max(2, int(length / 0.15) + 1)
            prev = 0.0
            for i in range(1, n + 1):
                t = i / n
                if t >= best_t:
                    break
                if self.point_solid(x0 + dx * t, y0 + dy * t, z0 + dz * t):
                    lo, hi = prev, t
                    for _ in range(6):
                        mid = (lo + hi) * 0.5
                        if self.point_solid(x0 + dx * mid, y0 + dy * mid, z0 + dz * mid):
                            hi = mid
                        else:
                            lo = mid
                    best_t = hi
                    best_kind = "stone"
                    break
                prev = t

        # terrain
        n = max(1, int(length / 0.5))
        prev = 0.0
        for i in range(1, n + 1):
            t = i / n
            if t >= best_t and prev >= best_t:
                break
            if z0 + dz * t < ter.height(x0 + dx * t, y0 + dy * t):
                lo, hi = prev, t
                for _ in range(7):
                    mid = (lo + hi) * 0.5
                    if z0 + dz * mid < ter.height(x0 + dx * mid, y0 + dy * mid):
                        hi = mid
                    else:
                        lo = mid
                if hi < best_t:
                    best_t = hi
                    best_kind = "ground"
                break
            prev = t

        # the lake surface
        wl = cfg.WATER_LEVEL
        if z0 > wl >= z1 and dz != 0.0:
            t = (wl - z0) / dz
            if t < best_t and ter.height(x0 + dx * t, y0 + dy * t) < wl - 0.05:
                best_t = t
                best_kind = "water"
        if best_kind is None:
            return None
        return best_t, best_kind

    def line_of_sight(self, p0, p1):
        """True when nothing solid (terrain, tower, big trunks) blocks the line."""
        hit = self.segment_hit(p0, p1)
        return hit is None or hit[1] == "water"


# ====================================================================== shape tests
def segment_sphere(p0, d, length, c, r):
    """Distance along the unit direction d (from p0, at most length) to a sphere, or None."""
    fx = p0[0] - c[0]
    fy = p0[1] - c[1]
    fz = p0[2] - c[2]
    b = fx * d[0] + fy * d[1] + fz * d[2]
    cc = fx * fx + fy * fy + fz * fz - r * r
    if cc <= 0.0:
        return 0.0
    disc = b * b - cc
    if disc < 0.0:
        return None
    t = -b - math.sqrt(disc)
    if t < 0.0 or t > length:
        return None
    return t


def segment_capsule(p0, d, length, a, b, r):
    """Distance along the ray to a capsule with axis a -> b and radius r, or None.
    Solved by sampling the closest approach; exact enough for arrows and blades."""
    ax, ay, az = a
    bx, by, bz = b
    ux = bx - ax
    uy = by - ay
    uz = bz - az
    ul2 = ux * ux + uy * uy + uz * uz
    if ul2 < 1e-9:
        return segment_sphere(p0, d, length, a, r)
    # closest points between the ray segment and the axis segment
    wx = p0[0] - ax
    wy = p0[1] - ay
    wz = p0[2] - az
    dd = 1.0
    du = d[0] * ux + d[1] * uy + d[2] * uz
    dw = d[0] * wx + d[1] * wy + d[2] * wz
    uw = ux * wx + uy * wy + uz * wz
    den = dd * ul2 - du * du
    if den > 1e-9:
        s = (du * uw - ul2 * dw) / den
    else:
        s = 0.0
    s = 0.0 if s < 0.0 else length if s > length else s
    t = (du * s + uw) / ul2
    t = 0.0 if t < 0.0 else 1.0 if t > 1.0 else t
    # the nearest sphere on the axis; intersect the ray with it
    c = (ax + ux * t, ay + uy * t, az + uz * t)
    hit = segment_sphere(p0, d, length, c, r)
    if hit is not None:
        return hit
    # try the end caps as well (grazing cases)
    best = None
    for end in (a, b):
        h = segment_sphere(p0, d, length, end, r)
        if h is not None and (best is None or h < best):
            best = h
    return best
