"""The map of the valley (key M): drawn from the land itself, with the ranger's place on it and
marks the player can set."""
import math

import numpy as np
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from direct.gui.OnscreenImage import OnscreenImage
from panda3d.core import CardMaker, SamplerState, TransparencyAttrib

from . import config as cfg
from .texgen import make_texture
from .ui import GOLD, PARCH_DIM

X0, X1 = -150.0, 772.0      # the map shows this much of the land from west to east (as far as the farm) ...
Y0, Y1 = -150.0, 204.0      # ... and from south to north (north at the top: the glacier over the north)
HEIGHT = 1.33               # of the map on the screen (as wide as the screen lets it be)
K = HEIGHT / (Y1 - Y0)      # screen units to the metre
WIDTH = (X1 - X0) * K
MID = ((X0 + X1) * 0.5, (Y0 + Y1) * 0.5)
CENTRE = (0.0, -0.03)       # where its middle lies on the screen
MAX_MARKS = 12
NEAR = 7.0                  # a click this close (m) to a mark takes the mark away
INK = (0.20, 0.14, 0.09, 1.0)
GLOW = (1.0, 0.97, 0.80, 0.95)  # the light under a waypoint's name


def _glow_image(w=128, h=40):
    """A soft light, wider than high, fading out at every edge (under a waypoint's name)."""
    u = (np.arange(w) + 0.5) / w * 2.0 - 1.0
    v = (np.arange(h) + 0.5) / h * 2.0 - 1.0
    U, V = np.meshgrid(u, v)
    du = np.clip((np.abs(U) - 0.62) / 0.38, 0.0, 1.0)         # (a long middle, round ends)
    d = np.sqrt(du * du + V * V)
    a = np.clip(1.0 - d, 0.0, 1.0)
    img = np.ones((h, w, 4), dtype=np.float32)
    img[:, :, 3] = a * a * (3.0 - 2.0 * a)
    return img


def to_map(x, y):
    """A place in the world as a point on the screen."""
    return CENTRE[0] + (x - MID[0]) * K, CENTRE[1] + (y - MID[1]) * K


def to_world(sx, sz):
    return MID[0] + (sx - CENTRE[0]) / K, MID[1] + (sz - CENTRE[1]) / K


def pixel(x, y, n):
    """Row and column of a place in the picture paint_map(world, n) makes."""
    m = int(round(n * (X1 - X0) / (Y1 - Y0)))
    return int(round((y - Y0) / (Y1 - Y0) * (n - 1))), int(round((x - X0) / (X1 - X0) * (m - 1)))


def paint_map(world, n=560):
    """The land from above as an old map: (n, m, 3) colours, row 0 is the south edge."""
    ter = world.terrain
    m = int(round(n * (X1 - X0) / (Y1 - Y0)))
    xs = np.linspace(X0, X1, m)
    ys = np.linspace(Y0, Y1, n)
    X, Y = np.meshgrid(xs, ys)                              # row 0: the south
    H = ter.heights(X.ravel(), Y.ravel()).reshape(n, m)
    ix, iy = ter._cells(X, Y)
    # the forest of the valley, and the one beyond the far meadow
    forest = np.clip(ter.forest_density(X, Y), 0.0, 1.0) * np.maximum(np.hypot(X, Y) < 200.0, ter.beyond_mask[iy, ix] > 0.5)
    path = ter.mask(ter.mask_path, X, Y)
    rock = ter.mask(ter.mask_rock, X, Y)
    sand = ter.mask(ter.mask_sand, X, Y)
    dist = np.hypot(X, Y)
    rng = np.random.default_rng(cfg.WORLD_SEED + 77)

    paper = np.array([0.80, 0.72, 0.54])
    meadow = np.array([0.66, 0.68, 0.42])
    wood = np.array([0.44, 0.53, 0.32])
    stone = np.array([0.58, 0.54, 0.47])
    shore = np.array([0.82, 0.74, 0.52])
    track = np.array([0.74, 0.60, 0.40])
    water = np.array([0.42, 0.56, 0.62])
    deep = np.array([0.28, 0.42, 0.52])

    img = meadow + (wood - meadow) * forest[:, :, None]
    img = img + (shore - img) * np.clip(sand, 0.0, 1.0)[:, :, None]
    img = img + (stone - img) * np.clip(rock, 0.0, 1.0)[:, :, None]
    # light from the north west gives the hills their shape
    gy, gx = np.gradient(H, ys[1] - ys[0], xs[1] - xs[0])
    shade = np.clip(1.0 + 0.40 * (gx - gy), 0.62, 1.30)
    img = img * shade[:, :, None]
    # snow on the heights, and the glacier
    snow = np.clip(ter.snow_map[iy, ix], 0.0, 1.0)[:, :, None]
    ice = np.clip(ter.ice_map[iy, ix], 0.0, 1.0)[:, :, None]
    img = img + (np.array([0.90, 0.90, 0.88]) * shade[:, :, None] ** 0.6 - img) * snow * 0.85
    img = img + (np.array([0.70, 0.84, 0.90]) * shade[:, :, None] ** 0.4 - img) * ice
    img = img + (np.array([0.80, 0.68, 0.38]) * shade[:, :, None] - img) * ter.grain_at(X, Y)[:, :, None] * 0.9    # the grain
    img = img + (track - img) * np.clip(path * 1.4, 0.0, 1.0)[:, :, None]
    # the lake, darker where it is deep, with a dark line along its shore
    wet = H < cfg.WATER_LEVEL
    depth = np.clip((cfg.WATER_LEVEL - H) / 3.0, 0.0, 1.0)
    lake = water + (deep - water) * depth[:, :, None]
    img = np.where(wet[:, :, None], lake, img)
    edge = np.zeros_like(wet)
    edge[1:, :] |= wet[1:, :] != wet[:-1, :]
    edge[:, 1:] |= wet[:, 1:] != wet[:, :-1]
    img[edge] *= 0.55
    # the river, from its spring in the mountains to the lake
    river = world.terrain.river_mask(X, Y) & ~wet
    img[river] = water * 0.92 + 0.05
    # the bridge over the great river
    br = world.bridge
    s, t = br.local(X, Y)
    img[(s > br.s0) & (s < br.s1) & (np.abs(t) < br.half_w + 1.2)] = (0.42, 0.30, 0.18)
    # every tree of the forest as a small dark dot
    seen = set()
    for cell in world.physics.grid.values():
        for c in cell:
            if c.kind == "tree" and id(c) not in seen:
                seen.add(id(c))
                i, j = pixel(c.x, c.y, n)
                if 1 <= i < n - 2 and 1 <= j < m - 2 and not wet[i, j]:
                    img[i:i + 2, j:j + 2] *= 0.66
    # outside the ring of cliffs the land is not the ranger's: it fades into the paper (but for the
    # trail up the mountainside and the lookout it leads to)
    lx, ly = cfg.LOOKOUT_POS
    known = np.clip(path * 1.6, 0.0, 1.0) + (np.hypot(X - lx, Y - ly) < cfg.LOOKOUT_RADIUS) + river
    # ... and for the high country east of the valley, as far as the ranger can walk there
    known = known + np.clip(ice[:, :, 0] * 1.5, 0.0, 1.0)              # (the glacier is seen from afar: it is on the map)
    for hx0, hx1, hy0, hy1 in cfg.ROAMS:
        inside = np.minimum(np.minimum(X - (hx0 - 4.0), (hx1 + 8.0) - X), np.minimum(Y - (hy0 - 4.0), (hy1 + 8.0) - Y))
        known = known + np.clip(inside / 30.0, 0.0, 1.0)
    out = (np.clip((dist - cfg.PLAY_RADIUS) / 14.0, 0.0, 1.0) * (1.0 - np.clip(known, 0.0, 1.0)))[:, :, None]
    img = img + (paper * shade[:, :, None] ** 0.5 - img) * out
    # the tower and the camp
    for (px, py), r_in, r_out in ((cfg.TOWER_POS, 2.2, 5.0),):
        d = np.hypot(X - px, Y - py)
        img[(d > r_in) & (d < r_out)] = (0.22, 0.18, 0.15)
    cx, cy = cfg.CAMP_POS
    tent = (np.abs(X - cx) * 1.3 + (Y - cy) < 3.5) & (Y - cy > -2.5) & (np.abs(X - cx) < 4.5)
    img[tent] = (0.90, 0.86, 0.74)
    img[tent & ((np.abs(X - cx) * 1.3 + (Y - cy) > 2.6) | (Y - cy < -1.9))] = (0.25, 0.19, 0.14)
    # the farm's house and stable: dark roofs, and its garden in rows
    fm = cfg.FARM
    for (bx, by), (bw, bd) in ((fm["house"], fm["house_size"]), (fm["stable"], fm["stable_size"])):
        img[(np.abs(X - bx) < bw * 0.5 + 0.5) & (np.abs(Y - by) < bd * 0.5 + 0.5)] = (0.36, 0.24, 0.16)
    gx0, gx1, gy0, gy1 = fm["garden"]
    rows = (X > gx0) & (X < gx1) & (Y > gy0) & (Y < gy1)
    img[rows] = img[rows] * 0.55 + np.array([0.32, 0.38, 0.18]) * 0.45
    # old paper: a little grain, darker towards the edges
    grain = rng.normal(0.0, 0.018, (n, m, 1))
    rim = np.clip(np.maximum(np.abs(X - MID[0]) / ((X1 - X0) * 0.5), np.abs(Y - MID[1]) / ((Y1 - Y0) * 0.5)), 0.0, 1.0) ** 8
    img = (img + grain) * (1.0 - 0.30 * rim[:, :, None])
    return np.clip(img, 0.0, 1.0).astype(np.float32)


def _arrow_image(size=64):
    """The ranger on the map: an arrow head pointing up."""
    c = (size - 1) * 0.5
    yy, xx = np.mgrid[0:size, 0:size]
    x = (xx - c) / c
    y = (yy - c) / c                                        # row 0 is the bottom of the picture
    inside = (np.abs(x) < (0.85 - y) * 0.42) & (y > -0.75) & ~((np.abs(x) < (-0.25 - y) * 0.9) & (y < -0.25))
    edge = (np.abs(x) < (0.95 - y) * 0.47) & (y > -0.85)
    img = np.zeros((size, size, 4), dtype=np.float32)
    img[edge] = (0.10, 0.06, 0.04, 1.0)
    img[inside] = (0.86, 0.20, 0.14, 1.0)
    return img


def _flag_image(size=64):
    """A mark on the map: a small flag on a pin, the pin's foot at the bottom middle."""
    yy, xx = np.mgrid[0:size, 0:size]
    x = xx / (size - 1.0)
    y = yy / (size - 1.0)                                   # 0 at the bottom
    img = np.zeros((size, size, 4), dtype=np.float32)
    pole = (np.abs(x - 0.5) < 0.045) & (y < 0.98)
    cloth = (x >= 0.5) & (x < 0.5 + (0.98 - y) * 1.15) & (y > 0.52) & (y < 0.98) & (x < 0.5 + (y - 0.50) * 2.6)
    dark = (np.abs(x - 0.5) < 0.085) & (y < 1.0)
    img[dark] = (0.10, 0.06, 0.04, 1.0)
    img[(x >= 0.46) & (x < 0.5 + (1.0 - y) * 1.25 + 0.04) & (y > 0.48) & (x < 0.54 + (y - 0.46) * 2.6)] = (0.10, 0.06, 0.04, 1.0)
    img[cloth] = (0.90, 0.72, 0.22, 1.0)
    img[pole] = (0.30, 0.20, 0.12, 1.0)
    return img


class MapScreen:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.55), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("map")
        half = HEIGHT * 0.5
        wide = WIDTH * 0.5
        cx, cz = CENTRE
        th.panel(self.root, (cx - wide - 0.035, cx + wide + 0.035, cz - half - 0.105, cz + half + 0.13))
        th.label(self.root, "The valley and the trail east", (cx - wide, cz + half + 0.035), 0.070, GOLD, title=True)
        self.count = th.label(self.root, "", (cx + wide, cz + half + 0.045), 0.038, PARCH_DIM, "right")
        self.hint = th.label(self.root, "", (cx, cz - half - 0.072), 0.036, PARCH_DIM, "center")
        cm = CardMaker("map_card")
        cm.setFrame(cx - wide, cx + wide, cz - half, cz + half)
        self.card = self.root.attachNewNode(cm.generate())
        self.tex = None
        # names of the places, in ink
        for text, (wx, wy), dz in (("Watchtower", cfg.TOWER_POS, 0.050), ("Camp", cfg.CAMP_POS, 0.040),
                                   ("Lake", cfg.LAKE_CENTER, -0.01), ("Meadow", cfg.MEADOW_POS, -0.01),
                                   ("Swamp", cfg.SWAMP["centre"], -0.01)):
            sx, sz = to_map(wx, wy)
            th.label(self.root, text, (sx, sz + dz), 0.036, INK, "center", shadow=False)
        # places the ranger has to find, or hear of, before they are written on his map
        self.found = []
        gl = ((cfg.ICE["west"] + cfg.ICE["east"][1]) * 0.5, -30.0)          # the middle of the field of ice
        # (the bear's cave, the old mine and the orcs' place are not written on the map: the ranger
        # sets a mark of his own where he wants one)
        for text, (wx, wy), dz, flags in (("Lookout", cfg.LOOKOUT_POS, 0.040, ("seen_lookout", "pass_told")),
                                          ("Top of the pass", cfg.HIGH_TOP, -0.060, ("seen_top",)),
                                          ("Glacier", gl, -0.010, ("seen_top",)),
                                          ("Far meadow", cfg.FAR_MEADOW, 0.040, ("seen_far",)),
                                          ("Great river", (548.0, 6.0), 0.0, ("seen_river",)),
                                          ("Fields", cfg.FIELDS["centre"], 0.040, ("seen_fields",)),
                                          ("Farm", cfg.FARM["house"], 0.030, ("seen_farm",)),
                                          ("Witch's glade", cfg.WITCH_POS, 0.030, ("selene_met",))):
            sx, sz = to_map(wx, wy)
            label = th.label(self.root, text, (sx, sz + dz), 0.034, INK, "center", shadow=False)
            label.hide()
            self.found.append((label, flags))
        # the waypoints for fast travel: the name at the waystone with a light glow under it (once it is known)
        self.waypoints = []
        glow_tex = make_texture("waypoint_glow", _glow_image(), repeat=False, mipmap=False)
        for w in game.waypoints.all:
            sx, sz = to_map(w.x, w.y)
            grp = self.root.attachNewNode("waypoint_" + w.id)
            lab = th.label(grp, w.name, (sx, sz - 0.011), 0.032, INK, "center", shadow=False, mayChange=False)
            lo, hi = lab.getTightBounds(self.root)
            x0, x1, z0, z1 = lo[0] - 0.012, hi[0] + 0.012, lo[2] - 0.010, hi[2] + 0.010     # (where a click counts)
            cm = CardMaker("waypoint_glow")
            cm.setFrame(x0 - 0.035, x1 + 0.035, z0 - 0.022, z1 + 0.022)
            glow = grp.attachNewNode(cm.generate())
            glow.setTexture(glow_tex)
            glow.setColor(*GLOW)
            glow.setTransparency(TransparencyAttrib.MAlpha)
            lab.reparentTo(grp)                 # (the name over its glow)
            grp.hide()
            self.waypoints.append((w, grp, (x0, x1, z0, z1)))
        th.label(self.root, "N", (cx + wide - 0.055, cz + half - 0.075), 0.050, INK, "center", shadow=False)
        DirectFrame(parent=self.root, frameColor=INK, frameSize=(-0.003, 0.003, 0.0, 0.07),
                    pos=(cx + wide - 0.055, 0, cz + half - 0.165))
        # the whole map takes clicks: left sets or removes a mark, right removes
        self.button = DirectButton(parent=self.root, frameColor=(0, 0, 0, 0), relief=DGG.FLAT, pressEffect=0,
                                   frameSize=(cx - wide, cx + wide, cz - half, cz + half), command=self._clicked,
                                   rolloverSound=None, clickSound=None)
        self.button.setTransparency(TransparencyAttrib.MAlpha)
        self.button.bind(DGG.B3PRESS, self._right_clicked)
        self.flag_tex = make_texture("map_flag", _flag_image(), repeat=False)
        self.flags = []
        self.me = OnscreenImage(image=make_texture("map_me", _arrow_image(), repeat=False), parent=self.root,
                                scale=0.030)
        self.me.setTransparency(TransparencyAttrib.MAlpha)
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    # ------------------------------------------------------------------ open / close
    def open(self):
        g = self.game
        if self.tex is None:                    # painted when the map is first looked at
            self.tex = make_texture("map", paint_map(g.world), repeat=False, mipmap=False)
            self.tex.setWrapU(SamplerState.WMClamp)
            self.tex.setWrapV(SamplerState.WMClamp)
            self.card.setTexture(self.tex)
        self.is_open = True
        self.dim.show()
        self.root.show()
        # (the map is wide: on a narrow screen it is drawn smaller, so that all of it can be seen)
        self.shrink = min(1.0, (2.0 * g.getAspectRatio() - 0.06) / (WIDTH + 0.07))
        self.root.setScale(self.shrink)
        self.hint.setText("Click: set a mark, or take one away      Click a glowing name: travel there      %s or Esc: close"
                          % g.key_label("map"))
        self.refresh()

    def close(self):
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    def refresh(self):
        g = self.game
        for f in self.flags:
            f.removeNode()
        self.flags = []
        for mx, my in g.marks:
            sx, sz = to_map(mx, my)
            f = OnscreenImage(image=self.flag_tex, parent=self.root, scale=0.034, pos=(sx, 0, sz + 0.034))
            f.setTransparency(TransparencyAttrib.MAlpha)
            self.flags.append(f)
        for label, flags in self.found:
            if any(g.flags.get(f) for f in flags):
                label.show()
            else:
                label.hide()
        for w, grp, _box in self.waypoints:
            if g.waypoints.known(w):
                grp.show()
                grp.reparentTo(self.root)       # (over the marks)
            else:
                grp.hide()
        self.me.reparentTo(self.root)           # the ranger is drawn over the marks
        n = len(g.marks)
        self.count.setText("%d mark%s" % (n, "" if n == 1 else "s") if n else "no marks yet")
        self.update(0.0)

    def update(self, dt):
        p = self.game.player
        sx, sz = to_map(p.x, p.y)
        self.me.setPos(sx, 0, sz)
        self.me.setR(-p.yaw)                    # yaw counts to the left, the picture turns to the right

    # ------------------------------------------------------------------ marks
    def _pointer(self):
        g = self.game
        mw = g.mouseWatcherNode
        if mw is None or not mw.hasMouse():
            return None
        m = mw.getMouse()
        k = getattr(self, "shrink", 1.0)
        return m.getX() * g.getAspectRatio() / k, m.getY() / k

    def _clicked(self):
        at = self._pointer()
        if at is not None:
            self.click(at[0], at[1])

    def _right_clicked(self, _event=None):
        at = self._pointer()
        if at is not None:
            self.click(at[0], at[1], remove_only=True)

    def mark_near(self, x, y):
        """The mark closest to a place in the world, if one is close enough to be meant."""
        best = None
        best_d = NEAR
        for m in self.game.marks:
            d = math.hypot(m[0] - x, m[1] - y)
            if d < best_d:
                best, best_d = m, d
        return best

    def click(self, sx, sz, remove_only=False):
        """A click at a point of the screen: take away the mark that is there, or set a new one."""
        g = self.game
        if not remove_only:
            for w, grp, (x0, x1, z0, z1) in self.waypoints:
                if not grp.isHidden() and x0 <= sx <= x1 and z0 <= sz <= z1:
                    g.waypoints.ask(w.id)       # a waypoint: travel there?
                    return
        x, y = to_world(sx, sz)
        old = self.mark_near(x, y)
        if old is not None:
            g.marks.remove(old)
            g.sound.play("ui_click", pitch=0.85)
        elif remove_only:
            return
        elif math.hypot(x, y) > cfg.PLAY_RADIUS + 4.0 and not any(
                bx0 <= x <= bx1 and by0 <= y <= by1 for bx0, bx1, by0, by1 in cfg.ROAMS):
            g.message("That lies beyond the cliffs.")
            return
        elif len(g.marks) >= MAX_MARKS:
            g.message("The map holds no more than %d marks. Take one away first." % MAX_MARKS)
            return
        else:
            g.marks.append([round(x, 1), round(y, 1)])
            g.sound.play("ui_click", pitch=1.15)
        self.refresh()
