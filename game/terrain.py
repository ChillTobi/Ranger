"""The terrain: a height field with a lake basin, a knoll for the tower, a flat camp clearing and a
ring of mountains; east of it the high country: the trail through a canyon to the top of the pass,
the glacier, the way down to the far meadow. Also the ground material masks and fast height queries.

The grid is one metre wide. Its western part (the "core", WORLD_SIZE square, centred on the middle
of the valley) is the world as it was before the high country came; the land goes on WORLD_EAST
metres further east. `size` and `half` are those of the core: what was built on the core keeps
using them, and stays where it was.

Shaping the land takes a good while, so the finished land is kept in Ranger/cache and read from
there the next time (the file name carries a hash of all it is made from)."""
import hashlib
import math
import os
import pickle
import zlib

import numpy as np

from . import config as cfg
from . import river as rv
from .mathutil import Noise2D, np_smoothstep, spectral_noise
from .meshgen import Mesh
from .texgen import make_texture, to_bytes

# the foot path: start -> camp -> lake shore -> tower, with a branch to the meadow
PATH_MAIN = [(-30.0, -114.0), (-28.0, -98.0), (-26.0, -74.0), (-17.0, -56.0), (-9.0, -40.0),
             (-12.0, -22.0), (-21.0, -6.0), (-27.0, 10.0), (-29.0, 26.0), (-27.0, 37.0), (-31.5, 44.5)]
PATH_MEADOW = [(-9.0, -40.0), (8.0, -45.0), (26.0, -41.0), (46.0, -42.0), (60.0, -40.0)]
PATHS = (PATH_MAIN, PATH_MEADOW)
# added later: the trail to the pass and up to the lookout
PATHS_NEW = (cfg.PASS_TRAIL, cfg.PASS_CLIMB)

_GREAT_LINE = None          # (the great river's course, worked out once)
SNOW_LINE = (64.0, 70.0)    # above this the mountains are white (it begins .. it is complete)


def _cache_file(seed):
    here = os.path.dirname(os.path.abspath(__file__))
    h = hashlib.md5()
    for name in ("terrain.py", "river.py", "mathutil.py", "config.py"):
        with open(os.path.join(here, name), "rb") as f:
            h.update(f.read())
    h.update(("%s numpy %s" % (seed, np.__version__)).encode())
    folder = os.path.join(os.path.dirname(here), "cache")
    return folder, os.path.join(folder, "land_%s.bin" % h.hexdigest()[:12])


def cache_exists(seed=cfg.WORLD_SEED):
    return os.path.isfile(_cache_file(seed)[1])


def _resize2(a, ny, nx, px=None):
    """Bilinear resize of an array to ny x nx (px: the columns of a to sample, if not evenly across)."""
    my, mx = a.shape
    py = np.linspace(0.0, my - 1.0, ny)
    px = np.linspace(0.0, mx - 1.0, nx) if px is None else px
    i0 = np.clip(np.floor(py).astype(int), 0, my - 2)
    j0 = np.clip(np.floor(px).astype(int), 0, mx - 2)
    ty = (py - i0).astype(np.float32)
    tx = (px - j0).astype(np.float32)
    rows = a[i0] * (1.0 - ty)[:, None] + a[i0 + 1] * ty[:, None]
    return rows[:, j0] * (1.0 - tx)[None, :] + rows[:, j0 + 1] * tx[None, :]


def _resize(a, n):
    """Bilinear resize of a square array to n x n."""
    return _resize2(a, n, n)


def _bilinear(hmap, half, inv_step, xs, ys):
    ny, nx = hmap.shape
    fx = np.clip((np.asarray(xs) + half) * inv_step, 0.0, nx - 1.0001)
    fy = np.clip((np.asarray(ys) + half) * inv_step, 0.0, ny - 1.0001)
    ix = fx.astype(int)
    iy = fy.astype(int)
    tx = fx - ix
    ty = fy - iy
    a = hmap[iy, ix] * (1.0 - tx) + hmap[iy, ix + 1] * tx
    b = hmap[iy + 1, ix] * (1.0 - tx) + hmap[iy + 1, ix + 1] * tx
    return a * (1.0 - ty) + b * ty


def _along(pts, step=1.0):
    """Points every `step` metres along a polyline: (x, y, distance from its start)."""
    return rv.polyline(pts, step)


def _segment_distance(X, Y, pts):
    d = np.full(X.shape, 1e9, dtype=np.float32)
    for (ax, ay), (bx, by) in zip(pts[:-1], pts[1:]):
        vx = bx - ax
        vy = by - ay
        ll = vx * vx + vy * vy
        t = np.clip(((X - ax) * vx + (Y - ay) * vy) / ll, 0.0, 1.0)
        dd = np.sqrt((X - (ax + vx * t)) ** 2 + (Y - (ay + vy * t)) ** 2)
        d = np.minimum(d, dd)
    return d


def _fill_hollows(h, j0):
    """Raise every hollow east of column j0 to the height at which it would run over (in place).
    The ridged mountains have pits with steep sides here and there: a walker who slid into one
    could not get out again."""
    import heapq
    sub = h[:, j0:]
    ny, nx = sub.shape
    out = sub.copy()
    done = np.zeros((ny, nx), dtype=bool)
    heap = []
    for i in range(ny):
        for j in (0, nx - 1):
            if not done[i, j]:
                done[i, j] = True
                heap.append((float(sub[i, j]), i, j))
    for j in range(nx):
        for i in (0, ny - 1):
            if not done[i, j]:
                done[i, j] = True
                heap.append((float(sub[i, j]), i, j))
    heapq.heapify(heap)
    rows = sub.tolist()
    while heap:
        z, i, j = heapq.heappop(heap)
        for a, b in ((i + 1, j), (i - 1, j), (i, j + 1), (i, j - 1)):
            if 0 <= a < ny and 0 <= b < nx and not done[a, b]:
                done[a, b] = True
                v = rows[a][b]
                if v < z:
                    v = z
                    out[a, b] = z
                heapq.heappush(heap, (v, a, b))
    h[:, j0:] = out


def _box_blur(a, r):
    """The mean of each cell's (2r + 1) square neighbourhood (at the edges: of what there is)."""
    out = a.astype(np.float64)
    for axis in (0, 1):
        c = np.cumsum(np.pad(out, [(r + 1, r) if k == axis else (0, 0) for k in range(2)], mode="edge"), axis=axis)
        hi = np.take(c, np.arange(2 * r + 1, c.shape[axis]), axis=axis)
        lo = np.take(c, np.arange(0, c.shape[axis] - 2 * r - 1), axis=axis)
        out = (hi - lo) / (2 * r + 1)
    return out


def _unit_normals(hmap, step):
    gy, gx = np.gradient(hmap, step)
    nrm = np.stack([-gx, -gy, np.ones_like(gx)], axis=2)
    nrm /= np.linalg.norm(nrm, axis=2, keepdims=True)
    return nrm.astype(np.float32), np.sqrt(gx * gx + gy * gy).astype(np.float32)


class Terrain:
    GRID = 417            # height samples per side of the core (1 m apart)
    MASK = 1024           # material mask resolution across the core
    CHUNKS = 8            # chunks per side of the core

    def __init__(self, seed=cfg.WORLD_SEED, use_cache=True):
        self.size = cfg.WORLD_SIZE
        self.half = self.size * 0.5
        self.n = self.ny = self.GRID
        self.nx = self.GRID + int(cfg.WORLD_EAST)
        self.step = self.size / (self.n - 1)
        self.inv_step = 1.0 / self.step
        self.x1 = -self.half + (self.nx - 1) * self.step          # the eastern edge of the land
        self.mask_w = int(round(self.MASK * (self.nx - 1) / (self.n - 1)))
        self.noise = Noise2D(seed)
        folder, path = _cache_file(seed)
        if not (use_cache and self._read(path)):
            self._build_heights()
            self._build_masks()
            if use_cache:
                self._write(folder, path)
        # the same as plain lists, for the height queries of single points (much faster than arrays)
        self.rows = self.hmap.tolist()
        self.roof_rows = self.roof_map.tolist()
        self.ceil_rows = self.ceil_map.tolist()
        self.cover_rows = self.cover_id.tolist()
        self.water_rows = self.water_map.tolist()
        self.ice_rows = self.ice_map.tolist()

    def _read(self, path):
        """The land as it was kept the last time. False if there is none (or none that can be read)."""
        if not os.path.isfile(path):
            return False
        try:
            with open(path, "rb") as f:
                data = pickle.loads(zlib.decompress(f.read()))
        except Exception as exc:                # a damaged cache is simply rebuilt
            print("[land] cache unreadable (%s), shaping it again" % exc)
            return False
        self.__dict__.update(data)
        return True

    def _write(self, folder, path):
        try:
            os.makedirs(folder, exist_ok=True)
            for old in os.listdir(folder):
                if old.startswith("land_") and old.endswith((".bin", ".pkl", ".tmp")):
                    os.remove(os.path.join(folder, old))
            tmp = path[:-4] + "_%d.tmp" % os.getpid()
            data = pickle.dumps({k: v for k, v in self.__dict__.items() if k != "noise"}, protocol=pickle.HIGHEST_PROTOCOL)
            with open(tmp, "wb") as f:
                f.write(zlib.compress(data, 1))
            os.replace(tmp, path)               # (in one piece: another start may be reading meanwhile)
        except OSError as exc:
            print("[land] could not write the cache:", exc)

    # ------------------------------------------------------------------ generation
    def _base_height(self, X, Y):
        nz = self.noise
        base = 2.7 + 3.3 * nz.fbm(X / 95.0, Y / 95.0, 4)
        base += 1.0 * nz.fbm(X / 27.0 + 40.0, Y / 27.0 + 40.0, 3)
        base += 0.16 * nz.fbm(X / 6.0 + 7.0, Y / 6.0 - 3.0, 2)
        return np.maximum(base, 1.1 + 0.2 * nz(X / 9.0, Y / 9.0))

    def _build_heights(self):
        xs = np.linspace(-self.half, self.x1, self.nx)
        ys = np.linspace(-self.half, self.half, self.ny)
        self.xs, self.ys = xs, ys
        X, Y = np.meshgrid(xs, ys)
        nz = self.noise
        h = self._base_height(X, Y)

        # the lake
        lx, ly = cfg.LAKE_CENTER
        d = np.sqrt(((X - lx) / 1.25) ** 2 + (Y - ly) ** 2)
        d = d + 6.5 * nz.fbm(X / 44.0 + 9.0, Y / 44.0 + 3.0, 3)
        s = np_smoothstep(47.0, 13.0, d)
        h = h * (1.0 - s) + (-5.2) * s

        # the tower knoll with a flat top
        tx, ty = cfg.TOWER_POS
        r = np.hypot(X - tx, Y - ty)
        h = h + 4.6 * np_smoothstep(31.0, 9.0, r)
        ci = int(round((ty + self.half) * self.inv_step))
        cj = int(round((tx + self.half) * self.inv_step))
        self.tower_base = round(float(h[ci, cj]), 2)
        flat = np_smoothstep(12.5, 6.8, r)
        h = h * (1.0 - flat) + self.tower_base * flat

        # the camp clearing
        cx, cy = cfg.CAMP_POS
        r = np.hypot(X - cx, Y - cy)
        ci = int(round((cy + self.half) * self.inv_step))
        cj = int(round((cx + self.half) * self.inv_step))
        self.camp_base = round(float(h[ci, cj]), 2)
        flat = np_smoothstep(13.0, 6.0, r)
        h = h * (1.0 - flat) + self.camp_base * flat

        # a rocky cliff rings the valley, wooded mountains rise behind it
        r0 = np.hypot(X, Y)
        wob = 5.0 * nz.fbm(X / 30.0 - 11.0, Y / 30.0 + 5.0, 3)
        cliff = np_smoothstep(123.5, 131.5, r0 + wob)
        cliff_amp = 8.0 + 2.5 * nz.fbm(X / 14.0, Y / 14.0, 2)
        h = h + cliff * cliff_amp
        self._cliff = (np.clip((r0 + wob - 123.5) / 8.0, 0.0, 1.0), cliff, cliff_amp)
        rim = np_smoothstep(126.0, 206.0, r0)
        ridge = nz.fbm(X / 46.0 + 3.0, Y / 46.0 + 8.0, 4, ridged=True)
        h = h + rim ** 1.5 * (24.0 + 34.0 * ridge) + rim * 6.0

        # the land as it was before the cave, the pass and the river came: the forest is grown on this one
        self.hmap0 = h.astype(np.float32)
        gy, gx = np.gradient(self.hmap0, self.step)
        self.slope_map0 = np.sqrt(gx * gx + gy * gy).astype(np.float32)
        h = self._features(X, Y, h)

        self.hmap = h.astype(np.float32)
        nrm, self.slope_map = _unit_normals(self.hmap, self.step)
        # Over the tunnels the mountain's own surface is drawn as a second skin (see build). Where the
        # land was not cut, both share their vertices: they get the same normals, so no seam shows.
        self.roof_nmap, self.roof_slope = _unit_normals(self.roof_map, self.step)
        changed = (self.roof_map - self.hmap) > 0.02
        self.nmap = np.where(changed[:, :, None], nrm, self.roof_nmap).astype(np.float32)
        # snow on the heights, ice where the glacier lies
        white = np_smoothstep(SNOW_LINE[0], SNOW_LINE[1], h + 3.0 * nz.fbm(X / 21.0 + 5.0, Y / 21.0 - 9.0, 3))
        white = white * np_smoothstep(1.25, 0.75, self.slope_map)          # none on the steepest rock
        self.snow_map = np.maximum(white, self.ice_map * 0.55).astype(np.float32)

    def _bench(self, X, Y, h, sample, pts, z0=None, z1=None, steep=0.46, blend=3.6, half=None,
               level_start=0.0, level_end=0.0, fall=False, cut=True):
        """Cut a trail along pts into h (in place): a bench that follows the lie of the land and is
        nowhere steeper than a man walks with ease. z0 and z1 fix the heights of its ends; over its
        first level_start and its last level_end metres it lies level at those heights (where it
        crosses a level place). With fall it never rises on its way (it is cut through what stands
        in it). With cut=False only its line is worked out (see _lay).
        Returns its samples (x, y, z), a metre apart."""
        px, py, ps = _along(pts, 1.0)
        pz = sample(h, px, py).astype(np.float64)
        for _ in range(3):
            pad = np.concatenate([[pz[0]] * 5, pz, [pz[-1]] * 5])
            pz = np.convolve(pad, np.ones(11) / 11.0, mode="valid")
        i_s = int(np.searchsorted(ps, level_start)) if z0 is not None else 0
        i_e = int(np.searchsorted(ps, ps[-1] - level_end)) if z1 is not None else len(pz) - 1
        if z0 is not None:
            pz[:i_s + 1] = z0
        if z0 is not None and z1 is not None:               # (the two ends have to meet)
            steep = max(steep, 1.02 * abs(z1 - z0) / max(ps[i_e] - ps[i_s], 1.0))
        for i in range(i_s + 1, len(pz)):
            lim = steep * (ps[i] - ps[i - 1])
            pz[i] = min(max(pz[i], pz[i - 1] - lim), pz[i - 1] + lim)
        if fall:
            pz = np.minimum.accumulate(pz)
        if z1 is not None:
            pz[i_e:] = z1
            for i in range(i_e - 1, i_s, -1):
                lim = steep * (ps[i + 1] - ps[i])
                pz[i] = min(max(pz[i], pz[i + 1] - lim), pz[i + 1] + lim)
        if cut:
            self._lay(X, Y, h, px, py, pz, blend, half)
        return px, py, pz

    def _lay(self, X, Y, h, px, py, pz, blend=3.6, half=None):
        """Cut the bench of a trail with the line (px, py, pz) into h (in place)."""
        hw = cfg.PASS_HALF_WIDTH if half is None else half
        box = (X > px.min() - 14.0) & (X < px.max() + 14.0) & (Y > py.min() - 14.0) & (Y < py.max() + 14.0)
        gx_, gy_ = X[box], Y[box]
        d2 = (gx_[:, None] - px[None, :]) ** 2 + (gy_[:, None] - py[None, :]) ** 2
        near = np.argmin(d2, axis=1)
        dist = np.sqrt(d2[np.arange(len(near)), near])
        w = 1.0 - np_smoothstep(hw, hw + blend, dist)
        hb = h[box]
        h[box] = hb + (pz[near] - hb) * w

    def _features(self, X, Y, h):
        """The trail up the mountainside, the lookout, the high country behind it, the eagles' crag,
        the river and the tunnels (the bear's cave, the old mine)."""
        nz = self.noise
        h = h.copy()

        def sample(hm, xs, ys):
            return _bilinear(hm, self.half, self.inv_step, xs, ys)

        # ---- the cliff that rings the valley: nothing but the lie of the land keeps the ranger in
        # the valley, so the cliff has to be too steep to climb wherever he tries. Its foot and its
        # top stay where they were; the rise between them is gathered into half the width.
        t, cliff, amp = self._cliff
        t2 = np.clip((t - 0.25) / 0.5, 0.0, 1.0)
        h = h + amp * (t2 * t2 * (3.0 - 2.0 * t2) - cliff)
        del self._cliff

        # ---- the swamp: the hollow south of Selene's glade sinks to the water's level; low hummocks of
        # sedge and moss stand in it, pools of black water lie between them, and soft mud round the pools
        s = self.swamp_mask(X, Y)
        hum = 0.22 + 0.20 * nz.fbm(X / 4.5 + 13.0, Y / 4.5 - 7.0, 3) + 0.10 * nz.fbm(X / 1.7, Y / 1.7 + 3.0, 2)
        pool = np_smoothstep(0.02, 0.30, nz.fbm(X / 8.5 - 21.0, Y / 8.5 + 17.0, 3) + 0.10 * nz.fbm(X / 2.5, Y / 2.5, 2))
        floor = hum - pool * 0.85
        h = h * (1.0 - s) + floor * s
        # the mud: soft where the ground lies a hand above the water, in patches, all through the swamp
        mud = np_smoothstep(0.24, 0.06, floor) * np_smoothstep(-0.16, 0.0, floor)
        mud = np.maximum(mud, np_smoothstep(0.28, 0.48, nz.fbm(X / 5.5 + 40.0, Y / 5.5 - 9.0, 2)) * 0.85)
        self.swamp_map = s.astype(np.float32)
        self.mud_map = (mud * np_smoothstep(0.35, 0.75, s)).astype(np.float32)

        # ---- the high country east of the valley: before anything is cut into it, the mountains
        # fall away in the far east to a high meadow (and to what lies beyond it, for later)
        mx, my = cfg.FAR_MEADOW
        w = np_smoothstep(326.0, 372.0, X) * np_smoothstep(my - 62.0, my - 30.0, Y) * np_smoothstep(my + 62.0, my + 30.0, Y)
        meadow = cfg.FAR_MEADOW_HEIGHT + 1.6 * nz.fbm(X / 31.0 + 2.0, Y / 31.0 + 7.0, 3) + 0.25 * nz.fbm(X / 6.0, Y / 6.0, 2)
        h = h * (1.0 - w) + meadow * w
        self.far_meadow_mask = w.astype(np.float32)

        # ---- the trail up the mountainside: a bench that follows the lie of the land
        px, py, ps = _along(cfg.PASS_CLIMB, 1.0)
        pz = sample(h, px, py).astype(np.float64)
        for _ in range(3):                                  # smooth it along its length
            pad = np.concatenate([[pz[0]] * 5, pz, [pz[-1]] * 5])
            pz = np.convolve(pad, np.ones(11) / 11.0, mode="valid")
        steep = 0.46
        for i in range(1, len(pz)):                         # nowhere steeper than a man walks with ease
            pz[i] = min(pz[i], pz[i - 1] + steep * (ps[i] - ps[i - 1]))
        for i in range(len(pz) - 2, -1, -1):
            pz[i] = max(pz[i], pz[i + 1] - steep * (ps[i + 1] - ps[i]))
        pz[0] = float(sample(h, px[0], py[0]))
        for i in range(1, len(pz)):
            pz[i] = min(pz[i], pz[i - 1] + steep * (ps[i] - ps[i - 1]))
        lx, ly = cfg.LOOKOUT_POS
        lz = float(pz[-12])                                 # the shelf is cut into the slope, not heaped up on it
        # the trail comes up to the lookout's own height before it reaches the shelf
        on_shelf = np.hypot(px - lx, py - ly) < cfg.LOOKOUT_RADIUS + 5.5
        pz[on_shelf] = lz
        for i in range(len(pz) - 2, -1, -1):
            pz[i] = max(pz[i], pz[i + 1] - steep * (ps[i + 1] - ps[i]))
        # where the river crosses it the trail lies level (a landing a few steps long); behind it,
        # it climbs back to its old line as steeply as a man still walks with ease
        (ax, ay), (bx, by) = cfg.PASS_CLIMB[0], cfg.PASS_CLIMB[1]
        fpx, fpy = ax + (bx - ax) * cfg.RIVER_FORD, ay + (by - ay) * cfg.RIVER_FORD
        ford_i = int(np.argmin((px - fpx) ** 2 + (py - fpy) ** 2))
        i0 = int(np.searchsorted(ps, ps[ford_i] - rv.FORD["flat"]))
        i1 = int(np.searchsorted(ps, ps[ford_i] + rv.FORD["flat"]))
        pz[i0:i1 + 1] = pz[i0]
        for i in range(i1 + 1, len(pz)):
            lim = pz[i - 1] + steep * (ps[i] - ps[i - 1])
            if pz[i] <= lim:
                break
            pz[i] = lim
        box = (X > px.min() - 14.0) & (X < px.max() + 14.0) & (Y > py.min() - 14.0) & (Y < py.max() + 14.0)
        gx_, gy_ = X[box], Y[box]
        d2 = (gx_[:, None] - px[None, :]) ** 2 + (gy_[:, None] - py[None, :]) ** 2
        near = np.argmin(d2, axis=1)
        dist = np.sqrt(d2[np.arange(len(near)), near])
        hw = cfg.PASS_HALF_WIDTH
        w = 1.0 - np_smoothstep(hw, hw + 3.6, dist)
        hb = h[box]
        h[box] = hb + (pz[near] - hb) * w
        # ---- the lookout: a level shelf where the trail ends
        d = np.hypot(X - lx, Y - ly)
        w = 1.0 - np_smoothstep(cfg.LOOKOUT_RADIUS, cfg.LOOKOUT_RADIUS + 5.5, d)
        h = h + (lz - h) * w
        self.pass_samples = (px, py, pz)
        self.lookout = (lx, ly, lz)
        # the slope below the lookout is bare rock: no tree stands in the view
        vx, vy = cfg.LAKE_CENTER[0] - lx, cfg.LAKE_CENTER[1] - ly
        vn = math.hypot(vx, vy)
        vx, vy = vx / vn, vy / vn
        self.clearings = [(lx + vx * t, ly + vy * t, r) for t, r in ((0.0, 11.0), (15.0, 14.0), (31.0, 16.0),
                                                                    (48.0, 15.0))]
        self.lookout_view = (vx, vy)

        # ---- the crag of the eagles
        ex, ey = cfg.EYRIE_POS
        d = np.hypot(X - ex, Y - ey)
        near_crag = 1.0 - np_smoothstep(22.0, 30.0, d)
        h = h + (12.0 * np.exp(-(d / 5.2) ** 2) + 5.0 * np.exp(-(d / 13.0) ** 2)) * near_crag
        self.crag_mask = (np.exp(-(d / 12.0) ** 2) * near_crag).astype(np.float32)

        # ---- the glacier: a tongue of ice in a trough of its own, from its head in the heights
        # down to its snout, where the river comes out from under it
        (gx0, gy0), (gx1, gy1) = cfg.GLACIER["head"], cfg.GLACIER["snout"]
        ax_, ay_ = gx1 - gx0, gy1 - gy0
        glen = math.hypot(ax_, ay_)
        ax_, ay_ = ax_ / glen, ay_ / glen
        along = (X - gx0) * ax_ + (Y - gy0) * ay_
        side = -(X - gx0) * ay_ + (Y - gy0) * ax_
        t = np.clip(along / glen, 0.0, 1.0)
        half_w = cfg.GLACIER["width"] * 0.5 * (0.78 + 0.34 * np.sin(t * math.pi) - 0.30 * t ** 3)
        wobble = 3.0 * nz.fbm(X / 19.0 - 4.0, Y / 19.0 + 12.0, 2)
        inside = (1.0 - np_smoothstep(half_w - 5.0, half_w + 1.5, np.abs(side) + wobble))
        inside = inside * np_smoothstep(-9.0, 4.0, along) * np_smoothstep(glen + 2.0, glen - 3.0, along)
        z_head, z_snout = cfg.GLACIER["heights"]
        ice = z_head + (z_snout - z_head) * (t ** 1.25)
        ice = ice + 2.2 * (1.0 - (np.abs(side) / np.maximum(half_w, 1.0)) ** 2).clip(0.0, 1.0)     # it bulges in the middle
        ice = ice + 0.35 * np.sin(along * 0.55 + 1.5 * nz.fbm(X / 9.0, Y / 9.0, 2)) * np_smoothstep(0.15, 0.6, t)   # crevasses
        h = h * (1.0 - inside) + ice * inside
        # (at the snout the ice shows down to the foot of its front, where the river comes out of it)
        front = np_smoothstep(glen - 9.0, glen - 2.0, along)
        self.ice_map = np.clip((inside - (0.35 - 0.31 * front)) / (0.5 - 0.32 * front), 0.0, 1.0).astype(np.float32)
        self.glacier = dict(head=(gx0, gy0), snout=(gx1, gy1), dir=(ax_, ay_), length=glen)

        # ---- the glacier above its icefall. Mountains rise in the north (where there were none), and
        # between them and the trail lies a field of ice, higher than the land around it: a wall of
        # ice all round, too steep to climb. Across the old tongue that wall is an icefall; along the
        # trail it is one side of a canyon, whose other side is the ice south of the trail.
        ic = cfg.ICE

        def soft(d):
            return np_smoothstep(0.0, 2.0, d)

        ridge = nz.fbm(X / 23.0 + 9.0, Y / 23.0 + 2.0, 3, ridged=True)
        back = np_smoothstep(40.0, 58.0, Y) * np_smoothstep(212.0, 228.0, X) * np_smoothstep(298.0, 282.0, X)
        h = h + back * (17.0 + 22.0 * ridge)
        trail_y = np.interp(X, [p[0] for p in cfg.GLACIER_TRAIL], [p[1] for p in cfg.GLACIER_TRAIL])
        wob = 2.0 * nz.fbm(X / 13.0 + 3.0, Y / 13.0 - 7.0, 2)
        # (its sides swing in and out in long lobes)
        lobe_w = 7.0 * np.sin((Y + 10.0) / 17.0) + 3.0 * np.sin(Y / 7.0 + 1.0)
        lobe_e = 6.0 * np.sin((Y - 5.0) / 21.0 + 2.0) + 3.0 * np.sin(Y / 8.0)

        def rounded(d1, d2, r):
            """How far inside two edges that meet in a corner (d1, d2: inside each), the corner rounded."""
            both = np.minimum(d1, d2)
            return np.where((d1 < r) & (d2 < r), r - np.hypot(np.maximum(r - d1, 0.0), np.maximum(r - d2, 0.0)), both)

        free = np_smoothstep(-36.0, -22.0, Y)               # (the lobes begin north of the old tongue)
        west = np.where(Y < -36.0, ic["split"] - 0.06 * (Y + 86.0), ic["west"] + 5.0 * np_smoothstep(-26.0, -36.0, Y))
        west = west + (wob + lobe_w) * free
        east = ic["east"][0] + (ic["east"][1] - ic["east"][0]) * np_smoothstep(-72.0, -44.0, Y)
        east = east + (wob + lobe_e) * np_smoothstep(-74.0, -52.0, Y)
        d_side = np.minimum(X - west, east - X)
        d_end = np.minimum(Y - trail_y - ic["corridor"], ic["north"] - Y)
        d_up = rounded(d_side, d_end, 9.0)
        m_up = soft(d_up)
        g_up = ic["level"] + ic["rise"][0] * (Y + 86.0) + ic["rise"][1] * (X - 230.0)
        g_up = g_up + 0.30 * np.sin(X * 0.45 + 1.7 * nz.fbm(X / 9.0 + 5.0, Y / 9.0, 2)) + 0.22 * nz.fbm(X / 4.0, Y / 4.0, 2)
        tier_y = ic["tier"][0] + 0.8 * wob + 4.5 * np.sin((X - 221.0) / 13.0) * np_smoothstep(222.0, 232.0, X)
        g_up = g_up + ic["tier"][1] * np_smoothstep(tier_y - 1.0, tier_y + 1.0, Y)
        sx0, sx1, sy0, sz = ic["south"]
        # (the southern ice: a rounded cake, cut off straight where the trail runs)
        scx, scy = (sx0 + sx1) * 0.5, (trail_y - ic["corridor"] + sy0) * 0.5 + 2.0
        srx, sry = (sx1 - sx0) * 0.5, np.maximum((trail_y - ic["corridor"] - sy0) * 0.5 + 2.0, 1.0)
        oval = (1.0 - np.hypot((X - scx) / srx, (Y - scy) / sry)) * np.minimum(srx, sry) + 0.6 * wob
        d_so = np.where((X > sx0 - 3.0) & (X < sx1 + 3.0), np.minimum(oval, trail_y - ic["corridor"] - Y), -99.0)
        m_so = soft(d_so)
        g_so = sz + 0.5 * np.sin((X - sx0) / (sx1 - sx0) * math.pi) + 0.2 * nz.fbm(X / 4.0 + 8.0, Y / 4.0, 2)
        # No rock beside the ice (or under it) stands as high as the ice: a knob there would be a
        # stair up on to it. (North of the upper icefall nobody comes: there the mountains may.)
        low = np_smoothstep(ic["tier"][0] + 12.0, ic["tier"][0] + 6.0, Y)
        for d_ in (d_up, d_so):
            h = h - np.maximum(h - (ic["level"] - 5.8), 0.0) * np_smoothstep(-11.0, -7.0, d_) * low
        for m_, g_ in ((m_up, g_up), (m_so, g_so)):
            over = np.maximum(g_ - h, 0.0)
            self.ice_map = np.maximum(self.ice_map, (m_ * np_smoothstep(0.1, 0.6, over)).astype(np.float32))
            h = h + over * m_
        self.ice_field = dict(level=ic["level"], tier=ic["tier"][0])

        # ---- the glacier over the mountains north of the valley, joining the field of ice in the east
        # (the user's wish after 0.12). It lies outside the valley's ring, beyond where anybody walks: an
        # ice sheet rising northwards, with walls of ice where it ends; the highest peaks stand out of it.
        cap = cfg.ICE_CAP
        wob = 7.0 * nz.fbm(X / 37.0 + 51.0, Y / 37.0 - 13.0, 3)
        r_ = np.hypot(X, Y)
        m_cap = (np_smoothstep(cap["radius"], cap["radius"] + 9.0, r_ + wob) * np_smoothstep(cap["west"], cap["west"] + 30.0, X + wob)
                 * np_smoothstep(cap["south"] - 4.0, cap["south"] + 6.0, Y + wob * 0.6)
                 * np_smoothstep(cap["east"], cap["east"] - 14.0, X + wob))
        z_cap = cap["level"] + cap["rise"] * (Y - 60.0) + 1.6 * nz.fbm(X / 29.0 - 7.0, Y / 29.0 + 3.0, 3)
        z_cap = np.maximum(z_cap, _box_blur(h, 8) + 4.0)       # (it lies over the mountains: only sharp peaks stand out)
        z_cap = z_cap + 0.3 * np.sin(Y * 0.37 + 1.4 * nz.fbm(X / 8.0, Y / 8.0, 2))           # (crevasses)
        # (towards its edge it thins out and lies on the mountains: no wall where it ends)
        ramp = (np_smoothstep(cap["radius"], cap["radius"] + 45.0, r_ + wob)
                * np_smoothstep(cap["south"], cap["south"] + 40.0, Y + wob * 0.6)
                * np_smoothstep(cap["west"], cap["west"] + 45.0, X + wob) * np_smoothstep(cap["east"], cap["east"] - 30.0, X + wob))
        over = np.maximum(z_cap - h, 0.0)
        add = np.minimum(over, 1.2 + over * ramp) * m_cap
        self.ice_map = np.maximum(self.ice_map, (m_cap * np_smoothstep(0.1, 0.6, add)).astype(np.float32))
        h = h + add
        self.cap_mask = m_cap.astype(np.float32)

        # ---- the high trail: from the lookout through a small canyon up to the top of the pass,
        # along the glacier to the place the orcs hold, and down, slowly, to the far meadow
        # A level place keeps the height the land has there, and a trail that comes to it is up at
        # that height where the level place begins: its rim would lift the trail's last metres into
        # a ramp too steep to walk. So each line is worked out first, then the place is levelled,
        # and the trail is cut last, through the rim.
        tx_, ty_ = cfg.HIGH_TOP
        zt = float(self._bench(X, Y, h, sample, cfg.HIGH_TRAIL, z0=lz, cut=False)[2][-1])
        a_ = self._bench(X, Y, h, sample, cfg.HIGH_TRAIL, z0=lz, z1=zt, level_end=cfg.HIGH_TOP_RADIUS, cut=False)
        d = np.hypot(X - tx_, Y - ty_)
        w = 1.0 - np_smoothstep(cfg.HIGH_TOP_RADIUS, cfg.HIGH_TOP_RADIUS + 9.0, d)
        h[:] = h + (zt - h) * w                             # the top: a level place between the heights
        self._lay(X, Y, h, *a_)
        ox_, oy_ = cfg.ORC_POST
        zo = float(self._bench(X, Y, h, sample, cfg.GLACIER_TRAIL, z0=zt, cut=False)[2][-1])
        b_ = self._bench(X, Y, h, sample, cfg.GLACIER_TRAIL, z0=zt, z1=zo, level_start=cfg.HIGH_TOP_RADIUS,
                         level_end=cfg.ORC_POST_RADIUS, cut=False)
        d = np.hypot(X - ox_, Y - oy_)
        w = 1.0 - np_smoothstep(cfg.ORC_POST_RADIUS, cfg.ORC_POST_RADIUS + 8.0, d)
        h[:] = h + (zo - h) * w
        self._lay(X, Y, h, *b_, blend=4.5)
        c_ = self._bench(X, Y, h, sample, cfg.DESCENT, z0=zo, steep=0.30, blend=5.0, level_start=cfg.ORC_POST_RADIUS,
                         fall=True)                         # from there the way only goes down
        z_descent = float(c_[2][-1])
        # (east of the core only: the core stays as it is; and the high country as it was before the land
        # beyond the far meadow came is filled on its own, so that it stays as it was too)
        old_nx = self.n + int(cfg.OLD_EAST)
        _fill_hollows(h[:, :old_nx], self.n - 1)
        # ---- the land beyond the far meadow
        self._beyond(X, Y, h)
        _fill_hollows(h, old_nx - 1)
        # the one way up on to the ice: a gully in the canyon's northern wall. (It is cut after the
        # hollows are filled: the trail in the canyon lies in one, and is ten metres deeper before.)
        rp = cfg.ICE_RAMP
        r_ = self._bench(X, Y, h, sample, rp, z0=float(sample(h, rp[0][0], rp[0][1])), z1=float(sample(h, rp[-1][0], rp[-1][1])),
                         steep=0.40, blend=2.0, half=1.8)
        gully = (_segment_distance(X, Y, rp) < 3.4) & (_segment_distance(X, Y, cfg.GLACIER_TRAIL) > 3.4)
        self.ice_map = np.where(gully, 1.0, self.ice_map).astype(np.float32)
        self.ice_ramp = r_
        a_, b_, c_ = ((qx, qy, sample(h, qx, qy)) for qx, qy, _qz in (a_, b_, c_))
        self.high_samples = (a_, b_, c_)
        self.high_top = (tx_, ty_, float(sample(h, tx_, ty_)))
        self.orc_post = (ox_, oy_, float(sample(h, ox_, oy_)))
        self.far_meadow = (mx, my, float(sample(h, mx, my)))
        # the trail goes on beyond it: through the forest, down to the great river and over it, and on
        # to the fields (the river is cut after it: the bridge carries the trail over the gap)
        e_ = self._bench(X, Y, h, sample, cfg.BEYOND_TRAIL, z0=z_descent, steep=0.30, blend=4.5)
        self.beyond_samples = e_
        # the path north from the far meadow into the mountains, to a level high place where it ends
        npts = cfg.NORTH_PATH
        k0 = int(np.argmin((e_[0] - npts[0][0]) ** 2 + (e_[1] - npts[0][1]) ** 2))
        z_n0 = float(e_[2][k0])
        z_n1 = float(self._bench(X, Y, h, sample, npts, z0=z_n0, steep=0.40, cut=False)[2][-1])
        ex_, ey_ = npts[-1]
        d = np.hypot(X - ex_, Y - ey_)
        w = 1.0 - np_smoothstep(cfg.NORTH_END_RADIUS, cfg.NORTH_END_RADIUS + 6.0, d)
        h[:] = h + (z_n1 - h) * w
        self.north_samples = self._bench(X, Y, h, sample, npts, z0=z_n0, z1=z_n1, steep=0.40, blend=3.2,
                                         level_end=cfg.NORTH_END_RADIUS)
        self.north_end = (ex_, ey_, z_n1)
        # ---- the old mining site north of the orcs' place: a mountain rises behind it with a steep face to
        # the south, a path goes there from the orcs' place along the eastern wall of the glacier, and ends
        # in a level yard at the foot of the face (the adit into it is cut with the other tunnels)
        mm = cfg.MINING_MOUNTAIN
        yx, yy = cfg.MINING_YARD
        face = mm["face"] + mm["bend"] * (X - yx) ** 2 + 1.2 * nz.fbm(X / 9.0 + 31.0, Y / 9.0 - 3.0, 2)
        crag = nz.fbm(X / 14.0 - 23.0, Y / 14.0 + 17.0, 3, ridged=True)
        sides = np_smoothstep(mm["x"][0], mm["x"][0] + 14.0, X) * np_smoothstep(mm["x"][1], mm["x"][1] - 14.0, X)
        up = np_smoothstep(0.0, mm["steep"], Y - face) * sides
        h[:] = h + up * (mm["rise"] * (0.75 + 0.5 * crag) + 0.35 * np.maximum(Y - face - mm["steep"], 0.0) * sides)
        mp = cfg.MINING_PATH
        z_m0 = self.orc_post[2]
        z_m1 = float(self._bench(X, Y, h, sample, mp, z0=z_m0, steep=0.30, cut=False)[2][-1])
        d = np.hypot(X - yx, Y - yy)
        w = (1.0 - np_smoothstep(cfg.MINING_YARD_RADIUS, cfg.MINING_YARD_RADIUS + 5.0, d)) * (Y < face - 0.5)
        h[:] = h + (z_m1 - h) * w
        self.mining_samples = self._bench(X, Y, h, sample, mp, z0=z_m0, z1=z_m1, steep=0.30, blend=3.4,
                                          level_start=cfg.ORC_POST_RADIUS, level_end=cfg.MINING_YARD_RADIUS)
        self.mining_yard = (yx, yy, z_m1)
        # ---- the farm east of the fields: a track from the trail's end to its yard, and level ground under
        # the yard, the house and the stable
        fm = cfg.FARM
        zf = float(sample(h, *fm["house"]))
        pad = np.maximum(np.maximum(682.0 - X, X - 721.0), np.maximum(-36.0 - Y, Y + 6.0))
        w = 1.0 - np_smoothstep(0.0, 6.0, pad)
        h[:] = h + (zf - h) * w
        self.farm_level = zf
        # ---- Selene's glade: level ground under her hut and its garden
        wx, wy = cfg.WITCH_POS
        hx, hy = wx + cfg.WITCH_HUT[0], wy + cfg.WITCH_HUT[1]
        zw = float(sample(h, hx, hy - 2.0))
        pad = np.maximum(np.maximum(hx - 3.8 - X, X - hx - 3.8), np.maximum(hy - 5.6 - Y, Y - hy - 2.9))
        w = 1.0 - np_smoothstep(0.0, 5.0, pad)
        h[:] = h + (zw - h) * w
        self.witch_level = zw
        tz0 = float(e_[2][-1])
        self.farm_samples = self._bench(X, Y, h, sample, cfg.FARM_TRACK, z0=tz0, z1=zf, steep=0.30, blend=3.0,
                                        half=1.5, level_end=4.0)

        # ---- the river (see river.py): it comes out from under the glacier's snout
        self.river = rv.carve(X, Y, h, sample, (px, py, pz), ford_i)
        # ---- and the great river beyond the far meadow, with the bridge where the trail crosses it
        g = rv.carve_great(X, Y, h, sample, e_)
        for key in ("water", "bed", "bank"):
            self.river[key] = np.maximum(self.river[key], g[key])
        self.river["sections"].append(g["section"])
        self.great = g
        self.bridge = g["bridge"]
        self.water_map = self.river["water"]

        # ---- the tunnels. They are cut last; the land as it lies without them is the mountain over them.
        self.roof_map = h.astype(np.float32)
        self.ceil_map = (self.roof_map - 0.35).astype(np.float32)
        self.cover_id = np.full(h.shape, -1, dtype=np.int8)         # which tunnel the mountain covers here
        self.cover_map = np.zeros(h.shape, dtype=bool)
        self.caves = []
        # the bear's cave: a narrow way in, a wider room behind it
        m0 = cfg.CAVE_MOUTH_R
        back = cfg.CAVE_BACK_R
        h = self._tunnel(X, Y, h, sample, "cave", cfg.CAVE_ANGLE, m0 - 6.0, back, headroom=3.3,
                         half=lambda al: (2.5 + 2.3 * np_smoothstep(m0 + 2.0, m0 + 5.5, al))
                         * (1.0 - np_smoothstep(back - 3.5, back + 0.5, al) ** 2),
                         wall=1.25, clear=3.55 + 0.45 * nz.fbm(X / 5.0 + 2.0, Y / 5.0 - 6.0, 2))
        self.cave = self.caves[0]
        self.cave["room"] = (self.cave["dir"][0] * (m0 + 7.5), self.cave["dir"][1] * (m0 + 7.5))
        self.cave["mouth"] = (self.cave["dir"][0] * m0, self.cave["dir"][1] * m0)
        # the old mine behind the tower: a low, narrow tunnel that dips under water at its end
        a = math.radians(cfg.MINE_ANGLE)
        ux, uy = math.cos(a), math.sin(a)
        gate = 112.0
        z_floor = float(sample(h, ux * gate, uy * gate))
        while gate < 128.0 and float(sample(h, ux * (gate + 2.0), uy * (gate + 2.0))) < z_floor + 0.5:
            gate += 0.5                                     # up to the foot of the cliff
            z_floor = float(sample(h, ux * gate, uy * gate))
        gate -= 1.0
        mback = gate + cfg.MINE_LENGTH
        dip = cfg.MINE_DIP
        h = self._tunnel(X, Y, h, sample, "mine", cfg.MINE_ANGLE, gate, mback, headroom=2.25,
                         half=lambda al: 1.25 + 0.55 * np_smoothstep(mback - 9.0, mback - 3.0, al)
                         - 1.2 * np_smoothstep(mback - 1.5, mback + 0.5, al),
                         wall=0.9, clear=2.55 + 0.30 * nz.fbm(X / 4.0 - 3.0, Y / 4.0 + 5.0, 2),
                         floor=lambda al, z: z - dip * np_smoothstep(mback - 11.0, mback - 2.0, al))
        self.mine = self.caves[1]
        # the water that stands in its end: level, a little below the floor of the dry part
        ux, uy = self.mine["dir"]
        al = X * ux + Y * uy
        sd = np.abs(-X * uy + Y * ux)
        level = self.mine["floor"] - 0.30
        wet = (self.mine["mask"] > 0.2) & (al > mback - 12.0) & (h < level + 0.02) & (sd < 3.2)
        self.water_map = np.where(wet, np.float32(level), self.water_map).astype(np.float32)
        self.mine["water"] = level
        self.mine["shore_r"] = float(al[wet].min()) if wet.any() else mback
        # the old adit at the mining site north of the orcs' place: a short, low gallery straight into the
        # mountain's face, which ends where its roof came down
        ad = cfg.MINING_ADIT
        yx, yy, _yz = self.mining_yard
        agate, aback = ad["gate"], ad["gate"] + ad["length"]
        h = self._tunnel(X, Y, h, sample, "adit", ad["angle"], agate, aback, headroom=2.3,
                         half=lambda al: 1.35 + 0.25 * np_smoothstep(aback - 6.0, aback - 3.0, al)
                         - 1.0 * np_smoothstep(aback - 1.0, aback + 0.5, al),
                         wall=0.9, clear=2.45 + 0.25 * nz.fbm(X / 4.0 + 13.0, Y / 4.0 - 7.0, 2), origin=(yx, yy))
        self.adit = self.caves[2]
        return h

    def _beyond(self, X, Y, h):
        """The land beyond the far meadow (in place): a valley that falls gently eastwards from the far
        meadow to the great river and rises a little beyond it to the fields, between hills that close
        it in the north and the south; the river comes down out of them in a valley of its own and goes
        away into them. It joins the land as it was west of x = 398."""
        nz = self.noise
        j0 = int(np.searchsorted(self.xs, 380.0))
        Xs, Ys = X[:, j0:], Y[:, j0:]
        fx, fz = zip(*([q for q in cfg.BEYOND_FLOOR if q[0] < cfg.EAST_FLOOR[0][0]] + list(cfg.EAST_FLOOR)))
        hx, hw = zip(*cfg.BEYOND_HALF)
        floor = np.interp(Xs, fx, fz) + 0.9 * nz.fbm(Xs / 37.0 + 21.0, Ys / 37.0 - 6.0, 3)
        floor = floor + 0.22 * nz.fbm(Xs / 7.0 + 3.0, Ys / 7.0 + 9.0, 2)
        half = np.interp(Xs, hx, hw)
        wob = 9.0 * nz.fbm(Xs / 41.0 - 17.0, Ys / 41.0 + 23.0, 3)
        dy = np.abs(Ys - cfg.BEYOND_AXIS) + wob
        ridge = nz.fbm(Xs / 33.0 + 41.0, Ys / 33.0 - 12.0, 4, ridged=True)
        rise = np_smoothstep(half, half + 46.0, dy)
        far = np_smoothstep(half + 30.0, half + 120.0, dy)
        hills = cfg.BEYOND_HILLS * rise * (0.65 + 0.7 * ridge) + 26.0 * far * ridge
        # the great river's own valley: near it the floor comes down to a little over the water
        line = rv.great_line()
        dr = _segment_distance(Xs, Ys, line) + 5.0 * nz.fbm(Xs / 19.0 + 7.0, Ys / 19.0 + 31.0, 2)
        valley = rv.great_level(Ys) + 3.3 + 0.35 * nz.fbm(Xs / 11.0 - 9.0, Ys / 11.0, 2)
        gorge = 1.0 - np_smoothstep(14.0, 52.0, dr)
        floor = floor + (np.minimum(floor, valley) - floor) * gorge
        # The ranges north and south of the trail fall away eastwards and end at the river: a cliff
        # over its western bank (the user's wish). East of the river the land is low and open, but for
        # hills far off in the north and the south that close the view.
        side = Xs - np.interp(Ys, [p[1] for p in line[::-1]], [p[0] for p in line[::-1]])     # east of the river: > 0
        c = cfg.CLIFFS
        fall = np.interp(side, [-200.0, -100.0, -c["foot"]], [1.0, 0.85, c["fall"]])
        cliff = np_smoothstep(-c["foot"], -c["foot"] - c["width"], side + 1.5 * nz.fbm(Xs / 6.0 + 3.0, Ys / 6.0 - 8.0, 2))
        east = 0.18 * np_smoothstep(8.0, 40.0, side) * hills + 16.0 * np_smoothstep(half + 70.0, half + 160.0, dy) * ridge
        land = floor + np.where(side < 0.0, hills * fall * cliff, east)
        w = np_smoothstep(398.0, 420.0, Xs)
        h[:, j0:] = h[:, j0:] * (1.0 - w) + land * w
        self.beyond_mask = np.zeros(h.shape, dtype=np.float32)       # how much of the land here is the new land
        self.beyond_mask[:, j0:] = w
        self.open_map = np.zeros(h.shape, dtype=np.float32)          # the open meadow and the fields
        self.open_map[:, j0:] = self.beyond_open(Xs, Ys)
        self.grain_map = np.zeros(h.shape, dtype=np.float32)         # the field of grain
        self.grain_map[:, j0:] = self.grain_at(Xs, Ys)

    def beyond_open(self, X, Y):
        """How open the land beyond the far meadow is (0 .. 1): the wide meadow round the old far meadow
        and east of it, and the fields where the trail ends. Works on arrays."""
        nz = self.noise
        X = np.asarray(X, dtype=np.float64)
        Y = np.asarray(Y, dtype=np.float64)
        wob = 5.0 * nz.fbm(X / 23.0 + 13.0, Y / 23.0 - 4.0, 2)
        om = cfg.OPEN_MEADOW
        x0, x1 = om["x"]
        mid, hl = (x0 + x1) * 0.5, (x1 - x0) * 0.5
        q = np.hypot(np.maximum(np.abs(X - mid) - (hl - om["half"]), 0.0), Y - cfg.BEYOND_AXIS)     # a long oval
        meadow = np_smoothstep(om["half"] + 3.0, om["half"] - 3.0, q + wob)
        (fx, fy), (rx, ry) = cfg.FIELDS["centre"], cfg.FIELDS["radius"]
        fields = np_smoothstep(1.06, 0.94, np.hypot((X - fx) / rx, (Y - fy) / ry) + wob / 40.0)
        # east of the great river the land lies open: grassland north and south along the river (a strip
        # of its bank keeps a few trees and bushes), the fields, and the farm
        ex0, ex1, ey0, ey1 = cfg.EAST_ROAM
        east = (np_smoothstep(22.0, 30.0, self.east_of_river(X, Y) + wob * 0.4)
                * np_smoothstep(ey0 - 16.0, ey0 + 4.0, Y + wob) * np_smoothstep(ey1 + 16.0, ey1 - 4.0, Y + wob))
        return np.maximum(np.maximum(meadow, fields), east)

    def east_of_river(self, X, Y):
        """How far a place lies east of the middle of the great river (west of it: < 0). Works on arrays."""
        global _GREAT_LINE
        if _GREAT_LINE is None:
            _GREAT_LINE = rv.great_line()
        line = _GREAT_LINE
        return np.asarray(X, dtype=np.float64) - np.interp(Y, [p[1] for p in line[::-1]], [p[0] for p in line[::-1]])

    def grain_at(self, X, Y):
        """How much a place is in one of the fields of grain (0 .. 1). Works on arrays."""
        X = np.asarray(X, dtype=np.float64)
        Y = np.asarray(Y, dtype=np.float64)
        wob = 0.8 * self.noise.fbm(X / 5.0 + 2.0, Y / 5.0 + 6.0, 2)
        out = np.zeros(np.broadcast(X, Y).shape)
        for g in cfg.GRAIN_FIELDS:
            inside = np.minimum(np.minimum(X - g["x"][0], g["x"][1] - X), np.minimum(Y - g["y"][0], g["y"][1] - Y)) + wob
            out = np.maximum(out, np_smoothstep(-0.4, 0.6, inside))
        return out

    def _tunnel(self, X, Y, h, sample, name, angle, gate, back, headroom, half, wall, clear, floor=None, origin=(0.0, 0.0)):
        """Cut a tunnel into the cliff along a ray from the middle of the valley: level from `gate`
        (on the valley floor before the cliff) to `back`. half(along) is its half width, floor(along,
        z) its floor if that is not level. The mountain covers it wherever it lies at least `headroom`
        above the floor; `clear` is how high the ceiling is. Returns the land with the cut."""
        a = math.radians(angle)
        ux, uy = math.cos(a), math.sin(a)
        ox, oy = origin                     # (the ray starts here: the middle of the valley, unless it is elsewhere)
        along = (X - ox) * ux + (Y - oy) * uy
        side = np.abs(-(X - ox) * uy + (Y - oy) * ux)
        z0 = float(sample(h, ox + ux * gate, oy + uy * gate))
        hw = half(along)
        cut = (1.0 - np_smoothstep(hw, hw + wall, side)) * np_smoothstep(gate - 0.5, gate + 1.5, along)
        cut = cut * (along < back + 0.5) * (along > gate - 1.0)
        zf = z0 if floor is None else floor(along, z0)
        new = h * (1.0 - cut) + zf * cut
        k = len(self.caves)
        changed = ((self.roof_map - new) > 0.02) & (cut > 0.0)
        cover = changed & (self.roof_map >= zf + headroom)
        # the mouth: the mountain's skin ends in one straight line across the way in, just behind
        # the place where the cliff has risen high enough for it everywhere across the way
        lip = gate
        near_mouth = (along > gate) & (along < gate + 8.0) & (side < 8.0)
        reach = float(np.max(hw[near_mouth])) + wall + 0.5
        for sd in np.arange(-reach, reach + 0.01, 0.5):
            r = back - 2.0
            while r > gate:
                if float(sample(self.roof_map, ox + ux * r - uy * sd, oy + uy * r + ux * sd)) < z0 + headroom + 0.1:
                    break
                r -= 0.25
            lip = max(lip, r + 0.25)
        lip += 0.2
        cover &= (along >= lip - 0.75)
        self.cover_map |= cover
        self.cover_id[cover] = k
        ceil = np.minimum(zf + clear, self.roof_map - 0.35)
        self.ceil_map = np.where(cut > 0.0, np.minimum(self.ceil_map, ceil), self.ceil_map).astype(np.float32)
        self.caves.append(dict(name=name, index=k, dir=(ux, uy), floor=z0, gate=(ox + ux * gate, oy + uy * gate),
                               gate_r=gate, lip_r=lip, back_r=back, back=(ox + ux * back, oy + uy * back),
                               mask=cut.astype(np.float32), mouth=(ox + ux * (gate + 6.0), oy + uy * (gate + 6.0)),
                               origin=(ox, oy)))
        if name == "cave":
            self.cave_mask = cut.astype(np.float32)
        return new

    def _build_masks(self):
        m = self.MASK
        mw = self.mask_w
        xs = (np.arange(mw) + 0.5) / m * self.size - self.half
        ys = (np.arange(m) + 0.5) / m * self.size - self.half
        X, Y = np.meshgrid(xs.astype(np.float32), ys.astype(np.float32))

        def wide(a):
            """A noise image of the core, carried on eastwards (it tiles without a seam)."""
            return np.tile(a, (1, -(-mw // m)))[:, :mw] if mw > m else a

        # The masks sample the grid's columns as they did before the land beyond the far meadow came,
        # and go on eastwards at the same spacing: so the masks of the old land are what they were (the
        # rocks and the grass are dealt by them: a hair's difference would deal other cards).
        old_w = int(round(m * (self.n - 1 + cfg.OLD_EAST) / (self.n - 1)))
        cols = np.minimum(np.arange(mw) * ((self.n - 1 + cfg.OLD_EAST) / (old_w - 1.0)), self.nx - 1.0)

        def fit(a):
            return _resize2(a, m, mw, cols)

        h = fit(self.hmap)
        slope = fit(self.slope_map)
        n_mid = wide(spectral_noise(m, 2.0, 5, 10).astype(np.float32))
        n_fine = wide(spectral_noise(m, 1.2, 6, 60).astype(np.float32))
        n_low = wide(spectral_noise(m, 2.6, 7, 3).astype(np.float32))

        # paths
        dist = np.full((m, mw), 1e9, dtype=np.float32)
        for pts in PATHS:
            dist = np.minimum(dist, _segment_distance(X, Y, pts))
        self.path_dist0 = dist                              # the paths the forest was grown around
        dist_new = np.full((m, mw), 1e9, dtype=np.float32)
        for pts in PATHS_NEW + (cfg.HIGH_TRAIL, cfg.GLACIER_TRAIL, cfg.DESCENT, self.mine_track(), cfg.BEYOND_TRAIL,
                                cfg.NORTH_PATH, cfg.MINING_PATH, cfg.FARM_TRACK):
            dist_new = np.minimum(dist_new, _segment_distance(X, Y, pts))
        dist = np.minimum(dist, dist_new)
        self.path_dist = dist
        path = np_smoothstep(1.75, 0.55, dist + n_mid * 0.55 + n_fine * 0.25)
        path_new = np_smoothstep(1.75, 0.55, dist_new + n_mid * 0.55 + n_fine * 0.25)

        # forest density 0 .. 1 (also drives the tree placement)
        forest = self.forest_density(X, Y)
        self.forest_map = forest.astype(np.float32)

        tx, ty = cfg.TOWER_POS
        rt = np.hypot(X - tx, Y - ty)
        r0 = np.hypot(X, Y)

        def rocks(height, steepness):
            r = np_smoothstep(0.62, 1.0, steepness + n_mid * 0.12)
            r = np.maximum(r, np_smoothstep(34.0, 52.0, height + n_low * 7.0) * 0.9)
            return np.maximum(r, np_smoothstep(10.5, 6.0, rt + n_mid * 1.2) * 0.75)

        self.mask_rock0 = rocks(fit(self.hmap0), fit(self.slope_map0)).astype(np.float32)
        # bare rock: the eagles' crag, the slope under the lookout, the cliff around the tunnels' mouths
        bare = fit(self.crag_mask) * 0.95
        up = np_smoothstep(129.0, 135.0, r0)
        for cx_, cy_, cr_ in self.clearings:
            bare = np.maximum(bare, np_smoothstep(cr_ + 2.0, cr_ * 0.45, np.hypot(X - cx_, Y - cy_) + n_mid * 2.0)
                              * 0.85 * up)
        for cave in self.caves:
            mx, my = cave["mouth"]
            reach = 12.0 if cave["name"] == "cave" else 7.0
            bare = np.maximum(bare, np_smoothstep(reach, reach * 0.42, np.hypot(X - mx, Y - my) + n_mid * 2.0) * 0.9
                              * np_smoothstep(cave["gate_r"] + 0.5, cave["gate_r"] + 4.0, r0))
        cx, cy = cfg.CAMP_POS
        rc = np.hypot(X - cx, Y - cy)
        lx, ly = cfg.LOOKOUT_POS
        look = np_smoothstep(cfg.LOOKOUT_RADIUS + 1.0, cfg.LOOKOUT_RADIUS - 3.0, np.hypot(X - lx, Y - ly) + n_mid * 1.5) * 0.8
        for (px_, py_, _pz), rad in ((self.high_top, cfg.HIGH_TOP_RADIUS), (self.orc_post, cfg.ORC_POST_RADIUS),
                                     (self.mining_yard, cfg.MINING_YARD_RADIUS)):
            look = np.maximum(look, np_smoothstep(rad + 1.0, rad - 4.0, np.hypot(X - px_, Y - py_) + n_mid * 1.5) * 0.7)
        river_bed = np.clip(fit(self.river["bed"]) + n_fine * 0.10, 0.0, 1.0)
        river_bank = np.clip(fit(self.river["bank"]) + n_mid * 0.10, 0.0, 1.0)
        far_meadow = fit(self.far_meadow_mask)
        beyond = fit(self.beyond_mask)
        grain = fit(self.grain_map)
        # the farm: trodden earth in the yard and before the stable, dug earth in the garden and the hemp field
        fm = cfg.FARM
        yx_, yy_ = fm["yard"]
        farm = np_smoothstep(11.0, 6.0, np.hypot((X - yx_) * 0.8, Y - yy_) + n_mid * 1.5) * 0.85
        for x0_, x1_, y0_, y1_ in (fm["garden"], fm["hemp"]):
            inside = np.minimum(np.minimum(X - x0_, x1_ - X), np.minimum(Y - y0_, y1_ - Y))
            farm = np.maximum(farm, np_smoothstep(-0.6, 0.8, inside + n_fine * 0.3) * 0.95)
        ice = fit(self.ice_map)
        tunnels = np.zeros((m, mw), dtype=np.float32)
        for cave in self.caves:
            tunnels = np.maximum(tunnels, fit(cave["mask"]))

        def materials(height, steepness, tunnels):
            rock = np.maximum(rocks(height, steepness), bare)
            # the far meadow is green although it lies high: grass, and rock only where it is steep; so
            # is the land beyond it, but for the tops of its hills
            steep_rock = np_smoothstep(0.62, 1.0, steepness + n_mid * 0.12)
            rock = np.where(far_meadow > 0.5, steep_rock, rock)
            rock = np.where(beyond > 0.5, np.maximum(steep_rock, np_smoothstep(62.0, 76.0, height + n_low * 6.0) * 0.9), rock)
            sand = np_smoothstep(0.95, 0.15, height + n_mid * 0.22 + n_fine * 0.1)
            dirt = np.maximum(path, np_smoothstep(0.50, 0.78, forest + n_mid * 0.14 + n_fine * 0.08) * 0.85)
            dirt = np.maximum(dirt, np_smoothstep(8.5, 3.0, rc + n_mid * 1.5) * 0.9)
            dirt = np.maximum(dirt, np_smoothstep(16.0, 9.0, rt + n_mid * 2.0) * 0.6)
            # trodden earth on the floors of the tunnels and before their mouths, and on the lookout
            floors = np.clip((tunnels - 0.80) * 6.0, 0.0, 1.0)      # the level floor only: the walls stay rock
            rock = rock * (1.0 - floors) * (1.0 - path_new * 0.85)
            dirt = np.maximum(dirt, floors)
            dirt = np.maximum(dirt, look)
            dirt = np.maximum(dirt, np.clip(grain * 1.2 + n_fine * 0.1, 0.0, 1.0) * 0.95)    # the earth of the field
            dirt = np.maximum(dirt, farm)
            # the river: sand and pebbles in its bed, bare earth on its banks (rock where it is steep)
            sand = np.maximum(sand, river_bed * 0.85)
            dirt = np.maximum(dirt, river_bank * 0.6) * (1.0 - river_bed * 0.9)
            sand = sand * (1.0 - rock * 0.7)
            dirt = dirt * (1.0 - np.clip(rock + sand, 0.0, 1.0))
            wet = np_smoothstep(0.40, -0.15, height) * 0.75
            wet = np.maximum(wet, np.clip(tunnels, 0.0, 1.0) * 0.55 * np_smoothstep(121.0, 126.0, r0))
            wet = np.maximum(wet, river_bank * 0.45)
            wet = np.maximum(wet, river_bed * 0.95)              # the stones under the running water: dark, wet
            # the swamp: dark wet earth and black mud between the hummocks' green
            sw_ = fit(self.swamp_map)
            mud_ = fit(self.mud_map)
            dirt = np.maximum(dirt, sw_ * np.clip(0.35 + mud_ * 0.65 + n_fine * 0.15, 0.0, 1.0))
            wet = np.maximum(wet, sw_ * (0.45 + 0.5 * mud_))
            rock = np.maximum(rock, ice * 0.9)                   # under the ice lies rock, not grass
            return dirt, rock, sand, wet

        dirt, rock, sand, wet = materials(h, slope, tunnels)
        self.mask_path = path.astype(np.float32)
        self.mask_rock = rock.astype(np.float32)
        self.mask_sand = sand.astype(np.float32)
        self.mask_dirt = dirt.astype(np.float32)
        self.mask_grass = np.clip(1.0 - rock - sand - dirt, 0.0, 1.0).astype(np.float32)
        self.splat = to_bytes(np.stack([dirt, rock, sand, wet], axis=2))        # (images for the graphics card: bytes)
        # the same for the mountain's surface over the tunnels
        self.splat_roof = to_bytes(np.stack(materials(fit(self.roof_map), fit(self.roof_slope), np.zeros_like(tunnels)),
                                            axis=2))

        depth = cfg.WATER_LEVEL - _resize(self.hmap[:, :self.n], 512)       # (the lake lies in the core)
        self.depth_img = to_bytes(np.stack([np.clip(depth / 1.5, 0.0, 1.0), np.clip(depth / 8.0, 0.0, 1.0),
                                            np.zeros_like(depth)], axis=2))

    def mine_track(self):
        """The old cart track from behind the tower to the mouth of the mine."""
        gx, gy = self.mine["gate"]
        tx, ty = cfg.TOWER_POS
        dx, dy = gx - tx, gy - ty
        dn = math.hypot(dx, dy)
        dx, dy = dx / dn, dy / dn
        return [(tx + dx * 13.0, ty + dy * 13.0), (tx + dx * dn * 0.55 - dy * 3.0, ty + dy * dn * 0.55 + dx * 3.0), (gx, gy)]

    def swamp_mask(self, X, Y):
        """0 outside the swamp .. 1 inside it, its rim ragged. Works on arrays."""
        cx, cy = cfg.SWAMP["centre"]
        rx, ry = cfg.SWAMP["size"]
        d = np.hypot((np.asarray(X) - cx) / rx, (np.asarray(Y) - cy) / ry)
        d = d + 0.16 * self.noise.fbm(np.asarray(X) / 13.0 + 5.0, np.asarray(Y) / 13.0 - 2.0, 3)
        return np_smoothstep(1.0, 0.72, d)

    def swamp(self, x, y):
        """How far into the swamp a place lies (0 .. 1), and how soft its mud is there (0 .. 1)."""
        ix, iy = self._cell(x, y)
        return float(self.swamp_map[iy, ix]), float(self.mud_map[iy, ix])

    def forest_density(self, X, Y):
        """0 = open ground, 1 = dense forest. Works on arrays."""
        nz = self.noise
        f = 0.56 + 0.95 * nz.fbm(np.asarray(X) / 58.0 + 100.0, np.asarray(Y) / 58.0 + 100.0, 3)
        f = f * (1.0 - 0.92 * self.swamp_mask(X, Y))             # (few trees in the swamp: see swamp.py)
        mx, my = cfg.MEADOW_POS
        f = f * np_smoothstep(15.0, 36.0, np.hypot(X - mx, Y - my))
        cx, cy = cfg.CAMP_POS
        f = f * np_smoothstep(9.0, 15.0, np.hypot(X - cx, Y - cy))
        tx, ty = cfg.TOWER_POS
        f = f * np_smoothstep(12.0, 19.0, np.hypot(X - tx, Y - ty))
        wx, wy = cfg.WITCH_POS                  # Selene's glade, and her hut at its north side
        f = f * np_smoothstep(7.5, 13.0, np.hypot(X - wx, Y - wy))
        f = f * np_smoothstep(6.0, 10.0, np.hypot((X - wx - cfg.WITCH_HUT[0]) * 0.8, Y - wy - cfg.WITCH_HUT[1]))
        # beyond the far meadow: a forest of its own, but for the open meadow and the fields
        wb = np_smoothstep(398.0, 420.0, np.asarray(X, dtype=np.float64))
        if np.any(wb > 0.0):
            fb = (0.66 + 0.5 * nz.fbm(np.asarray(X) / 45.0 + 61.0, np.asarray(Y) / 45.0 - 19.0, 3)) * (1.0 - self.beyond_open(X, Y))
            f = f * (1.0 - wb) + fb * wb
        return np.clip(f, 0.0, 1.0)

    # ------------------------------------------------------------------ queries
    def _lookup(self, rows, x, y):
        fx = (x + self.half) * self.inv_step
        fy = (y + self.half) * self.inv_step
        lx = self.nx - 1.0001
        ly = self.ny - 1.0001
        if fx < 0.0:
            fx = 0.0
        elif fx > lx:
            fx = lx
        if fy < 0.0:
            fy = 0.0
        elif fy > ly:
            fy = ly
        ix = int(fx)
        iy = int(fy)
        tx = fx - ix
        ty = fy - iy
        r0 = rows[iy]
        r1 = rows[iy + 1]
        a = r0[ix] + (r0[ix + 1] - r0[ix]) * tx
        b = r1[ix] + (r1[ix + 1] - r1[ix]) * tx
        return a + (b - a) * ty

    def height(self, x, y):
        fx = (x + self.half) * self.inv_step
        fy = (y + self.half) * self.inv_step
        lx = self.nx - 1.0001
        ly = self.ny - 1.0001
        if fx < 0.0:
            fx = 0.0
        elif fx > lx:
            fx = lx
        if fy < 0.0:
            fy = 0.0
        elif fy > ly:
            fy = ly
        ix = int(fx)
        iy = int(fy)
        tx = fx - ix
        ty = fy - iy
        r0 = self.rows[iy]
        r1 = self.rows[iy + 1]
        a = r0[ix] + (r0[ix + 1] - r0[ix]) * tx
        b = r1[ix] + (r1[ix + 1] - r1[ix]) * tx
        return a + (b - a) * ty

    def _cell(self, x, y):
        ix = int((x + self.half) * self.inv_step + 0.5)
        iy = int((y + self.half) * self.inv_step + 0.5)
        return min(max(ix, 0), self.nx - 1), min(max(iy, 0), self.ny - 1)

    def _cells(self, xs, ys):
        ix = np.clip(((np.asarray(xs) + self.half) * self.inv_step + 0.5).astype(int), 0, self.nx - 1)
        iy = np.clip(((np.asarray(ys) + self.half) * self.inv_step + 0.5).astype(int), 0, self.ny - 1)
        return ix, iy

    def water_level(self, x, y):
        """How high the water stands at a place: the lake's level, or that of the river, its pond or
        the flooded end of the mine where they are (which may be below the ground beside them)."""
        ix, iy = self._cell(x, y)
        w = self.water_rows[iy][ix]
        return w if w > -1.0e8 else cfg.WATER_LEVEL

    def waters(self, xs, ys):
        """The same for arrays."""
        ix, iy = self._cells(xs, ys)
        w = self.water_map[iy, ix]
        return np.where(w > -1.0e8, w, cfg.WATER_LEVEL)

    def river_mask(self, xs, ys):
        """True where the river or its pond runs (arrays)."""
        ix, iy = self._cells(xs, ys)
        return self.river["water"][iy, ix] > -1.0e8

    def in_great_river(self, x, y):
        """Is this the water of the great river beyond the far meadow?"""
        ix, iy = self._cell(x, y)
        return bool(self.great["water"][iy, ix] > -1.0e8)

    def in_river(self, x, y):
        """Does water of the river, its pond or the mine stand over the ground here?"""
        ix, iy = self._cell(x, y)
        w = self.water_rows[iy][ix]
        return w > -1.0e8 and w > self.height(x, y) + 0.02

    def ice_at(self, x, y):
        """How much the ground here is the glacier's ice (0 .. 1)."""
        ix, iy = self._cell(x, y)
        return self.ice_rows[iy][ix]

    # ---- the mountain over the tunnels
    def roof_span(self, x, y):
        """Where the mountain lies over a tunnel: (underside of the rock, its surface); else None."""
        ix, iy = self._cell(x, y)
        k = self.cover_rows[iy][ix]
        if k < 0:
            return None
        cave = self.caves[k]
        ox, oy = cave.get("origin", (0.0, 0.0))
        if (x - ox) * cave["dir"][0] + (y - oy) * cave["dir"][1] < cave["lip_r"]:
            return None
        return self._lookup(self.ceil_rows, x, y), self._lookup(self.roof_rows, x, y)

    def roof_at(self, x, y):
        """The mountain's surface as it lies without the tunnels cut into it."""
        return self._lookup(self.roof_rows, x, y)

    def ceiling_at(self, x, y):
        return self._lookup(self.ceil_rows, x, y)

    def roof_patch(self, cave=None):
        """The piece of the mountain's surface that lies over a tunnel, as triangles on the height
        grid (so that it joins the land around it without a seam), cut off in a straight line
        across the mouth. Returns (polygons, edge): polygons are lists of (x, y) corners, counter-
        clockwise seen from above; edge are the pieces ((x, y), (x, y)) of the cut across the mouth."""
        cave = self.cave if cave is None else cave
        c = self.cover_id == cave["index"]
        ii, jj = np.nonzero(c[:-1, :-1] | c[1:, :-1] | c[:-1, 1:] | c[1:, 1:])
        ux, uy = cave["dir"]
        ox, oy = cave.get("origin", (0.0, 0.0))
        lip = cave["lip_r"]
        xs, ys = self.xs, self.ys
        low = ((self.roof_map - self.hmap) > 0.02) & ~self.cover_map     # cut, but not covered: before the mouth
        polys, edge = [], []
        for i, j in zip(ii.tolist(), jj.tolist()):
            a, b, e, d = (i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j)
            for tri in ((a, b, e), (a, e, d)):
                pts = [(float(xs[q[1]]), float(ys[q[0]])) for q in tri]
                dist = [(p[0] - ox) * ux + (p[1] - oy) * uy - lip for p in pts]
                if max(dist) <= 0.0:
                    continue
                if any(low[q] and dist[k] > 0.0 for k, q in enumerate(tri)):
                    continue
                out, cut = [], []
                for k in range(3):
                    p, q = pts[k], pts[(k + 1) % 3]
                    dp, dq = dist[k], dist[(k + 1) % 3]
                    if dp >= 0.0:
                        out.append(p)
                    if (dp >= 0.0) != (dq >= 0.0):
                        t = dp / (dp - dq)
                        m = (p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t)
                        out.append(m)
                        cut.append(m)
                if len(out) >= 3:
                    polys.append(out)
                if len(cut) == 2:
                    edge.append((cut[0], cut[1]))
        return polys, edge

    # ---- the land before the cave, the pass and the river (what the forest was grown on)
    def heights0(self, xs, ys):
        return _bilinear(self.hmap0, self.half, self.inv_step, xs, ys)

    def height0(self, x, y):
        return float(_bilinear(self.hmap0, self.half, self.inv_step, x, y))

    def slopes0(self, xs, ys):
        ix, iy = self._cells(xs, ys)
        return self.slope_map0[iy, ix]

    def altered(self, xs, ys, room=0.0):
        """True where the tunnels, the trails, the lookout, the crag, the river or the glacier changed
        the land: nothing of the old forest stands there any more. `room` widens the trails by so
        many metres."""
        xs = np.asarray(xs, dtype=np.float64)
        ys = np.asarray(ys, dtype=np.float64)
        out = np.abs(self.heights(xs, ys) - self.heights0(xs, ys)) > 0.12
        new_path = self.mask(self.path_dist, xs, ys) < 2.6 + room
        out |= new_path & (self.mask(self.path_dist0, xs, ys) >= 2.6 + room)
        mountain = np.hypot(xs, ys) > 133.0                 # the valley's own trees stay
        for cx, cy, cr in self.clearings:
            out |= (np.hypot(xs - cx, ys - cy) < cr) & mountain
        # nothing stands in the way into a tunnel
        for cave in self.caves:
            gx, gy = cave["gate"]
            ux, uy = cave["dir"]
            for k in (-2.0, -1.0, 0.0, 1.0):
                out |= np.hypot(xs - (gx + ux * k * 3.5), ys - (gy + uy * k * 3.5)) < (4.3 if cave["name"] == "cave" else 3.0)
        return out

    def altered_at(self, x, y, room=0.0):
        return bool(self.altered(np.array([x]), np.array([y]), room)[0])

    def normal(self, x, y):
        e = 0.6
        dx = self.height(x - e, y) - self.height(x + e, y)
        dy = self.height(x, y - e) - self.height(x, y + e)
        dz = 2.0 * e
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        return dx / ln, dy / ln, dz / ln

    def gradient(self, x, y):
        e = 0.5
        return ((self.height(x + e, y) - self.height(x - e, y)) / (2 * e),
                (self.height(x, y + e) - self.height(x, y - e)) / (2 * e))

    def heights(self, xs, ys):
        """Vectorised bilinear height lookup."""
        return _bilinear(self.hmap, self.half, self.inv_step, xs, ys)

    def normals(self, xs, ys):
        ix, iy = self._cells(xs, ys)
        return self.nmap[iy, ix]

    def slopes(self, xs, ys):
        ix, iy = self._cells(xs, ys)
        return self.slope_map[iy, ix]

    def mask(self, arr, xs, ys):
        """Nearest lookup into one of the material maps."""
        m = self.MASK
        ix = np.clip(((np.asarray(xs) + self.half) / self.size * m).astype(int), 0, arr.shape[1] - 1)
        iy = np.clip(((np.asarray(ys) + self.half) / self.size * m).astype(int), 0, arr.shape[0] - 1)
        return arr[iy, ix]

    def mask_at(self, arr, x, y):
        m = self.MASK
        ix = min(max(int((x + self.half) / self.size * m), 0), arr.shape[1] - 1)
        iy = min(max(int((y + self.half) / self.size * m), 0), arr.shape[0] - 1)
        return float(arr[iy, ix])

    # ------------------------------------------------------------------ rendering
    def build(self, parent, shader, tex):
        """Create the chunked terrain geometry under `parent`."""
        from panda3d.core import LVecBase4f
        root = parent.attachNewNode("terrain")
        # (the pieces beyond the far meadow hang under a node of their own: see World.update)
        self.beyond_node = root.attachNewNode("terrain_beyond")
        old_end = self.n - 1 + int(cfg.OLD_EAST)
        per = (self.n - 1) // self.CHUNKS
        xs = self.xs.astype(np.float32)
        ys = self.ys.astype(np.float32)
        for cy in range((self.ny - 1) // per):
            for cx in range((self.nx - 1) // per):
                i0 = cy * per
                j0 = cx * per
                i1 = i0 + per + 1
                j1 = j0 + per + 1
                hh = self.hmap[i0:i1, j0:j1]
                X, Y = np.meshgrid(xs[j0:j1], ys[i0:i1])
                pos = np.stack([X, Y, hh], axis=2).reshape(-1, 3)
                nrm = self.nmap[i0:i1, j0:j1].reshape(-1, 3)
                # the colour of a vertex carries what lies on the ground there: red 1 - ice, alpha 1 - snow
                col = np.ones((pos.shape[0], 4), dtype=np.float32)
                col[:, 0] = 1.0 - self.ice_map[i0:i1, j0:j1].reshape(-1)
                col[:, 3] = 1.0 - self.snow_map[i0:i1, j0:j1].reshape(-1)
                rows = i1 - i0
                cols = j1 - j0
                r = np.arange(rows - 1)
                c = np.arange(cols - 1)
                rr, cc = np.meshgrid(r, c, indexing="ij")
                a = (rr * cols + cc).reshape(-1)
                b = a + 1
                d = a + cols
                e = d + 1
                tri = np.concatenate([np.stack([a, b, e], axis=1), np.stack([a, e, d], axis=1)])
                mesh = Mesh()
                mesh.add(pos, nrm, None, tri, col)
                (self.beyond_node if j0 >= old_end else root).attachNewNode(mesh.to_node("terrain_%d_%d" % (cx, cy)))
        self.splat_tex = make_texture("splat", self.splat, repeat=False, aniso=4)
        self.depth_tex = make_texture("water_depth", self.depth_img, repeat=False, mipmap=False)
        root.setShader(shader)
        root.setShaderInput("u_splat", self.splat_tex)
        # where a place lies in the splat picture: (x + half) / width, (y + half) / height
        root.setShaderInput("u_splat_map", LVecBase4f(1.0 / (self.x1 + self.half), 1.0 / self.size, self.half, self.half))
        root.setShaderInput("u_tex_grass", tex.grass)
        root.setShaderInput("u_tex_dirt", tex.dirt)
        root.setShaderInput("u_tex_rock", tex.rock)
        root.setShaderInput("u_tex_sand", tex.sand)
        # the mountain's surface over the tunnels: the same grid, at the heights the land has
        # without the cuts, drawn with the same shader, so that it is one with the land around it
        pos, tri = [], []
        for cave in self.caves:
            polys, _edge = self.roof_patch(cave)
            for poly in polys:
                base = len(pos)
                pos.extend((x, y, self.roof_at(x, y)) for x, y in poly)
                for k in range(1, len(poly) - 1):
                    tri.append((base, base + k, base + k + 1))
        pos = np.array(pos, dtype=np.float32)
        ix, iy = self._cells(pos[:, 0], pos[:, 1])
        mesh = Mesh()
        mesh.add(pos, self.roof_nmap[iy, ix], None, np.array(tri, dtype=np.uint32))
        roof = root.attachNewNode(mesh.to_node("cave_roof"))
        self.splat_roof_tex = make_texture("splat_roof", self.splat_roof, repeat=False, aniso=4)
        roof.setShaderInput("u_splat", self.splat_roof_tex)
        self.roof_node = roof
        self.node = root
        return root
