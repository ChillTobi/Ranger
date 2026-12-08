"""Hand placed set pieces: fires, and the hunter's camp with its tent."""
import math

import numpy as np
from panda3d.core import BitMask32, ColorBlendAttrib, LVecBase3f, LVecBase4f, TransparencyAttrib

from . import config as cfg
from .mathutil import mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_scale, mat_translate
from .meshgen import Mesh, blob, box, card, cylinder, disc, flame_cards, quad, tube
from .texgen import bark_u
from .stats import FIRE
from .tower import make_barrel, store_model
from .vegetation import Collider, make_log, make_stump


_FUR_MODELS = {}                # model files of the camp, read once: furs, frame, tents, bedding -> Mesh or None


def _model(key, path):
    if key not in _FUR_MODELS:
        from .personfile import read_static
        _FUR_MODELS[key] = read_static(path)
    m = _FUR_MODELS[key]
    return m.copy() if m is not None else None


WOOL = (0.55, 0.30, 0.22)        # the wool of blanket.glb and bedroll.glb, as made (tools/models/tents.py)


def _tinted(m, colour):
    """Dye the wool of a blanket or bedroll (its colours with alpha 1) from WOOL to `colour`; the stripes, straps
    and buckles (alpha 0.8) stay as they are."""
    k = np.array(colour[:3], dtype=np.float32) / np.array(WOOL, dtype=np.float32)
    wool = m.col[:, 3] > 0.95
    m.col[wool, :3] *= k
    m.col[:, 3] = 1.0
    return m


def _blanket(tm, x, y, wide, long, colour):
    """A blanket spread on a bed in a tent, its pillow fold at the head (-Y), lying on the fur."""
    m = _model("blanket", "models/blanket.glb")
    if m is None:
        return box(wide, long, 0.09, (x, y, 0.045), colour, uv_scale=0.0).transform(tm)
    _tinted(m, colour)
    m.transform(mat_chain(tm, mat_translate(x, y, 0.028), mat_rot_z(180.0), mat_scale(wide / 0.86, long / 1.86, 1.0)))
    return m


def _bedroll(tm, x, y, r, colour, turn=0.0):
    """A rolled blanket tied with straps, across the head of a bed for a pillow."""
    m = _model("bedroll", "models/bedroll.glb")
    if m is None:
        m = cylinder(r, r, r * 5.0, 8, cap_bottom=True, color=colour + (1.0,))
        m.transform(mat_chain(tm, mat_translate(x - r * 2.5, y, r), mat_rot_y(90.0)))
        return m
    _tinted(m, colour)
    m.transform(mat_chain(tm, mat_translate(x, y, 0.0), mat_rot_z(turn), mat_scale(r / 0.09)))
    return m


def _fur(kind, tm, x, y, turn, wide, long, lift=0.016):
    """A fur spread on the ground of a tent (under a blanket), in the tent's own space: from its model file
    (made in Blender by tools/models/furs.py, at its own size, its head toward +Y), else a flat one built here
    `wide` and `long`."""
    m = _model(kind or "hide", "models/fur_%s.glb" % (kind or "hide"))
    if m is not None:
        m.transform(mat_chain(tm, mat_translate(x, y, lift - 0.012), mat_rot_z(turn)))
        return m
    from .items import build_pelt
    m = build_pelt(big=kind is None, kind=kind)
    # (the hair side is up: dark, not the pale colour of a scraped hide)
    mid, rim = ((0.20, 0.20, 0.22), (0.33, 0.33, 0.35)) if kind == "wolf" else ((0.27, 0.18, 0.10), (0.40, 0.28, 0.17))
    r = np.hypot(m.pos[:, 0], m.pos[:, 1])
    t = (r / max(float(r.max()), 1e-6))[:, None]
    m.col[:, :3] = np.array(mid) * (1.0 - t) + np.array(rim) * t
    m.transform(mat_chain(tm, mat_translate(x, y, lift), mat_rot_z(turn), mat_scale(wide, long, 1.0)))
    return m


def _code_poles(hl, hh):
    """A tent's two uprights and its ridge, built here (when there is no model file of the tent)."""
    gear = Mesh()
    for py in (-hl, hl):
        gear.add_mesh(cylinder(0.035, 0.035, hh + 0.12, 6, z0=-0.05).translate(0, py, 0))
    ridge = cylinder(0.03, 0.03, hl * 2 + 0.3, 6, cap_bottom=True)
    ridge.transform(mat_chain(mat_translate(0, -hl - 0.15, hh + 0.02), mat_rot_x(-90.0)))
    gear.add_mesh(ridge)
    gear.tint((0.85, 0.75, 0.6))
    return gear


def _stick(p0, p1, r=0.03, kind="dead"):
    m = tube([p0, p1], [r, r * 0.8], segs=5, cap_start=True, cap_end=True, mirror_u=True, v_scale=0.5)
    m.uv[:, 0] = bark_u(kind, m.uv[:, 0])
    return m


_FIRE_MODELS = {}               # the camp fire's model files, read once: "stones", "wood", "coal" -> Mesh or None


class Fire:
    """A ring of stones, burning logs, flames and the light they throw."""

    def __init__(self, gfx, parent, x, y, z, light, radius=9.5, spit=False, seed=0, size=1.0, kept=True):
        self.gfx = gfx
        self.pos = (x, y, z + 0.1)
        self.light = light
        self.kept = kept                        # somebody keeps it burning; else it burns down, see FIRE in stats.py
        self.fuel = 0.0 if kept else FIRE["pile_seconds"]      # seconds the wood on it will burn
        self.own = False                        # laid by the ranger himself
        self.pot = None                         # whose pot hangs over it: "own" (the ranger's), "camp", or None
        self.pot_np = None                      # the pot on its tripod, once one was hung up here
        self.cold_t = 0.0                       # seconds since it went out (see FIRE["remains_seconds"])
        self.lit = True                         # out, it is a pile of wood waiting for a spark
        self.radius = radius
        self.size = size
        self.time = seed * 3.7
        self.root = parent.attachNewNode("fire")
        rng = np.random.default_rng(cfg.WORLD_SEED + 5 + seed)
        # the stones, the wood and the charcoal: from their model files (made in Blender by
        # tools/models/campfire.py), each fire turned by its seed; else built here
        from .personfile import read_static
        turn = mat_chain(mat_translate(x, y, z), mat_rot_z(seed * 47.0))
        parts = {}
        for key in ("stones", "wood", "coal"):
            if key not in _FIRE_MODELS:
                _FIRE_MODELS[key] = read_static("models/campfire_%s.glb" % key)
            m = _FIRE_MODELS[key].copy() if _FIRE_MODELS[key] is not None else None
            if m is not None:
                m.transform(turn)
            parts[key] = m
        if parts["stones"] is not None:
            rock_np = self.root.attachNewNode(parts["stones"].to_node("fire_stones"))
            rock_np.setShader(gfx.shaders.get("object"))
            rock_np.setTexture(gfx.tex.white)
        else:
            self._code_stones(gfx, rng, x, y, z)
        wood = parts["wood"] if parts["wood"] is not None else self._code_wood(x, y, z)
        if spit:
            sp = Mesh()
            for sx in (-0.82, 0.82):
                sp.add_mesh(_stick((x + sx, y, z - 0.1), (x + sx, y, z + 0.92), 0.028))
                sp.add_mesh(_stick((x + sx, y, z + 0.86), (x + sx * 1.08, y + 0.1, z + 1.02), 0.02))
            sp.add_mesh(_stick((x - 0.95, y + 0.02, z + 0.9), (x + 0.95, y + 0.02, z + 0.9), 0.02))
            sp.set_alpha(0.0)
            spn = self.root.attachNewNode(sp.to_node("fire_spit"))
            spn.setShader(gfx.shaders.get("object"))
            spn.setTexture(gfx.tex.bark)
        wood_np = self.root.attachNewNode(wood.to_node("fire_wood"))
        wood_np.setShader(gfx.shaders.get("object"))
        wood_np.setTexture(gfx.tex.white if parts["wood"] is not None else gfx.tex.bark)
        self.wood_np = wood_np
        coal = parts["coal"] if parts["coal"] is not None else self._code_coal(rng, x, y, z)
        self.coal_np = self.root.attachNewNode(coal.to_node("fire_coal"))
        self.coal_np.setShader(gfx.shaders.get("object"))
        self.coal_np.setTexture(gfx.tex.white if parts["coal"] is not None else gfx.tex.bark)
        self.coal_np.hide()

        # the flames: layered cards that turn about the upright to face the eye (no cross of cards to be seen)
        fl = self.root.attachNewNode(flame_cards(1.0 * size, 1.30 * size, seed=0.07 * seed, depth=0.10 * size)
                                     .to_node("flames"))
        fl.setPos(x, y, z + 0.08)
        fl.setBillboardAxis()
        fl.setShader(gfx.shaders.get("flame"))
        fl.setTwoSided(True)
        fl.setTransparency(TransparencyAttrib.MAlpha)
        fl.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                           ColorBlendAttrib.OOne))
        fl.setDepthWrite(False)
        fl.setBin("fixed", 20)
        fl.hide(BitMask32(cfg.MASK_SHADOW))
        self.flames = fl
        self.flames_pot = None                  # the flames under a pot: they go round it, not through it
        self.water_np = None                    # the water in the pot, and its bubbles
        self.bubbles = []
        self.collider = Collider(x, y, 0.62, z - 0.2, z + 0.55, "prop")
        self.hook = False           # the pot hangs from a chain of the fireplace's own (no tripod)
        self.update(0.0)

    def _code_stones(self, gfx, rng, x, y, z):
        rocks = Mesh()
        for i in range(9):
            a = i / 9 * math.tau + rng.normal(0, 0.08)
            s = rng.uniform(0.13, 0.19)
            m = blob(s, s * rng.uniform(0.8, 1.1), s * 0.8, seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.25,
                     uv_scale=1.2)
            m.tint((0.62, 0.60, 0.57))
            m.transform(mat_translate(x + math.cos(a) * 0.58, y + math.sin(a) * 0.58, z + s * 0.35))
            rocks.add_mesh(m)
        ash = disc(0.5, 12, z + 0.025, (0.16, 0.15, 0.14, 1.0), uv_scale=0.6)
        ash.translate(x, y, 0.0)
        rocks.add_mesh(ash)
        rock_np = self.root.attachNewNode(rocks.to_node("fire_stones"))
        rock_np.setShader(gfx.shaders.get("object"))
        rock_np.setTexture(gfx.tex.rock)

    @staticmethod
    def _code_wood(x, y, z):
        wood = Mesh()
        for i in range(5):
            a = i / 5 * math.tau + 0.3
            p0 = (x + math.cos(a) * 0.42, y + math.sin(a) * 0.42, z + 0.05)
            p1 = (x - math.cos(a) * 0.10, y - math.sin(a) * 0.10, z + 0.42)
            m = _stick(p0, p1, 0.06)
            m.tint((0.45, 0.40, 0.36))
            wood.add_mesh(m)
        wood.set_alpha(0.0)
        return wood

    @staticmethod
    def _code_coal(rng, x, y, z):
        """What is left when it has burnt down: charcoal, and the black ends of two branches."""
        coal = Mesh()
        for i in range(8):
            a = rng.uniform(0.0, math.tau)
            r = rng.uniform(0.04, 0.36)
            s = rng.uniform(0.035, 0.075)
            m = blob(s, s * rng.uniform(0.7, 1.2), s * 0.6, seed=int(rng.integers(1 << 30)), subdiv=1, rough=0.35,
                     uv_scale=1.0)
            m.tint((0.09, 0.09, 0.10))
            m.transform(mat_translate(x + math.cos(a) * r, y + math.sin(a) * r, z + 0.03 + s * 0.3))
            coal.add_mesh(m)
        for a in (0.9, 3.6):
            m = _stick((x + math.cos(a) * 0.40, y + math.sin(a) * 0.40, z + 0.05),
                       (x + math.cos(a) * 0.08, y + math.sin(a) * 0.08, z + 0.10), 0.036)
            m.tint((0.13, 0.12, 0.12))
            coal.add_mesh(m)
        coal.set_alpha(0.0)
        return coal

    def set_lit(self, flag):
        self.lit = flag
        if flag:
            self.coal_np.hide()
            self.cold_t = 0.0
        self._show_flames()

    def _show_flames(self):
        """The fire's own flames, or with a pot over it the ones that go round the pot; none when it is out."""
        under_pot = self.pot is not None and self.flames_pot is not None
        for node, want in ((self.flames, self.lit and not under_pot), (self.flames_pot, self.lit and under_pot)):
            if node is None:
                continue
            if want:
                node.show()
                node.hide(BitMask32(cfg.MASK_SHADOW))
            else:
                node.hide()

    def _make_flames_pot(self):
        """Flames for under a pot: a low fire that stops short of its bottom, and tongues that come up past its
        sides and lick round it. (Turned to the eye like the others, so the tongues are always at its sides.)"""
        x, y, z = self.pos
        m = flame_cards(0.80, 0.80, seed=0.31, depth=0.08)
        for s, seed in ((-1.0, 0.53), (1.0, 0.77)):
            t = flame_cards(0.26, 0.82, seed=seed, depth=0.03)
            t.translate(s * 0.22, 0.0, 0.30)
            m.add_mesh(t)
            t = flame_cards(0.16, 0.55, seed=seed + 0.2, depth=0.02)
            t.translate(s * 0.16, -0.02, 0.26)
            m.add_mesh(t)
        fl = self.root.attachNewNode(m.to_node("flames_pot"))
        fl.setPos(x, y, z - 0.02)
        fl.setBillboardAxis()
        fl.setShader(self.flames.getShader())
        fl.setTwoSided(True)
        fl.setTransparency(TransparencyAttrib.MAlpha)
        fl.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                           ColorBlendAttrib.OOne))
        fl.setDepthWrite(False)
        fl.setBin("fixed", 20)
        fl.hide(BitMask32(cfg.MASK_SHADOW))
        self.flames_pot = fl

    def _make_water(self):
        """Water in the pot, a little below its rim, and bubbles that rise in it when it is on the fire."""
        x, y, z = self.pos
        top = z + 0.60 + 0.122 * 1.5
        w = Mesh()
        rings = [(0.0, (0.30, 0.35, 0.37)), (0.10, (0.31, 0.36, 0.38)), (0.152, (0.36, 0.40, 0.41)),
                 (0.158, (0.38, 0.39, 0.38))]
        segs = 24
        pos, col, tri = [], [], []
        for i, (r, c) in enumerate(rings):
            for k in range(segs):
                a = k / segs * math.tau
                pos.append((x + math.cos(a) * r, y + math.sin(a) * r, top))
                col.append(c + (1.0,))
        for i in range(len(rings) - 1):
            for k in range(segs):
                a, b = i * segs + k, i * segs + (k + 1) % segs
                tri += [(a, b, b + segs), (a, b + segs, a + segs)]
        w.add(pos, (0, 0, 1), None, tri, col)
        self.water_np = self.pot_np.attachNewNode(w.to_node("pot_water"))
        self.water_np.setShader(self.gfx.shaders.get("object"))
        self.water_np.setTexture(self.gfx.tex.white)
        rng = np.random.default_rng(int(x * 7.0 + y * 3.0) & 0xFFFF)
        for k in range(7):
            a, r = rng.uniform(0.0, math.tau), rng.uniform(0.0, 0.12)
            bub = blob(0.010, 0.010, 0.005, seed=k + 3, subdiv=1, rough=0.0, color=(0.44, 0.49, 0.50, 1.0))
            node = self.water_np.attachNewNode(bub.to_node("bubble"))
            node.setPos(x + math.cos(a) * r, y + math.sin(a) * r, top)
            self.bubbles.append((node, rng.uniform(0.0, 1.0), rng.uniform(0.7, 1.4)))

    def update(self, dt):
        self.time += dt
        if self.bubbles and self.pot_np is not None and self.pot is not None:
            hot = self.lit
            for node, ph, speed in self.bubbles:
                if not hot:
                    node.hide()
                    continue
                t = (self.time * speed + ph) % 1.0             # each grows, then bursts and comes again
                node.show()
                node.setScale(max(0.05, math.sin(t * math.pi) * (0.6 + 0.8 * t)))

    def set_cold(self):
        """Burnt down or put out: nothing but ash and charcoal in the ring of stones."""
        self.fuel = 0.0
        self.set_lit(False)
        self.wood_np.hide()
        self.coal_np.show()
        self.cold_t = 0.0

    # ------------------------------------------------------------------ wood
    def add_wood(self, pieces=1):
        """Lay wood on. Returns how many pieces found room."""
        room = int((FIRE["max_seconds"] - self.fuel) // FIRE["seconds_per_wood"])
        n = max(0, min(pieces, room))
        self.fuel += n * FIRE["seconds_per_wood"]
        if n:
            self.wood_np.show()
            self.cold_t = 0.0
        return n

    def burn(self, dt):
        """A fire nobody keeps eats its wood. Returns True at the moment it goes out."""
        if self.kept or not self.lit:
            return False
        self.fuel -= dt
        if self.fuel > 0.0:
            return False
        self.set_cold()
        return True

    def put_out(self):
        """Burnt down over night, or put out."""
        if not self.kept:
            self.set_cold()

    def time_left(self):
        s = int(math.ceil(self.fuel))
        return "%d:%02d" % (s // 60, s % 60)

    # ------------------------------------------------------------------ the pot
    def pot_hangs(self):
        return self.pot is not None

    def hang_pot(self, whose):
        """Hang a pot over the fire: whose = "own" (the ranger's, which he has to take down again) or "camp"."""
        self.pot = whose
        self.show_pot(True)

    def take_pot(self):
        self.pot = None
        self.show_pot(False)

    def steam_at(self):
        """Where the steam leaves the pot (when it hangs over the burning fire), else None."""
        if self.pot is None or not self.lit:
            return None
        x, y, z = self.pos
        return (x, y, z + 0.60 + 0.15 * 1.5)

    def show_pot(self, flag):
        """Show the pot over the fire on three poles (or not)."""
        if flag and self.pot_np is None:
            from .items import make_item
            x, y, z = self.pos
            self.pot_np = self.root.attachNewNode("pot")
            # the tripod and its chain: from the model file (tools/models/pot.py), else built here (a fire in
            # a fireplace with a pole and chain of its own, `hook`, has none)
            tri = None if self.hook else _model("tripod", "models/pot_tripod.glb")
            if tri is not None:
                tri.transform(mat_translate(x, y, z))
                tn = self.pot_np.attachNewNode(tri.to_node("pot_tripod"))
                tn.setShader(self.gfx.shaders.get("object"))
                tn.setTexture(self.gfx.tex.white)
            poles = Mesh()
            top = (x, y, z + 1.42)
            for k in range(3):
                a = k * math.tau / 3.0 + 0.5
                poles.add_mesh(_stick((x + math.cos(a) * 0.80, y + math.sin(a) * 0.80, z - 0.12),
                                      (top[0] - math.cos(a) * 0.05, top[1] - math.sin(a) * 0.05, top[2] + 0.12), 0.024))
            poles.add_mesh(tube([(x, y, z + 0.86), top], [0.006, 0.006], segs=4, color=(0.5, 0.5, 0.52, 1.0)))
            poles.set_alpha(0.0)
            if tri is None and not self.hook:
                pn = self.pot_np.attachNewNode(poles.to_node("pot_poles"))
                pn.setShader(self.gfx.shaders.get("object"))
                pn.setTexture(self.gfx.tex.bark)
            pot = make_item(self.gfx, "pot", self.pot_np)
            pot.setPos(x, y, z + 0.60)
            pot.setScale(1.5)
            self._make_water()
            self._make_flames_pot()
        if self.pot_np is not None:
            if flag:
                self.pot_np.show()
            else:
                self.pot_np.hide()
        self._show_flames()

    def destroy(self):
        self.root.removeNode()

    def shine(self, slot):
        """Throw this fire's light through one of the two fire lights of the shaders (1 or 2)."""
        t = self.time
        flick = 0.82 + 0.12 * math.sin(t * 11.0) + 0.08 * math.sin(t * 23.7 + 1.3) + 0.05 * math.sin(t * 5.1)
        flick *= self.size
        x, y, z = self.pos
        name = "u_plight" if slot == 1 else "u_plight2"
        self.gfx.set_input(name + "_pos", LVecBase4f(x + 0.05 * math.sin(t * 7.0), y, z + 0.65, self.radius))
        self.gfx.set_input(name + "_color", LVecBase3f(3.4 * flick, 1.55 * flick, 0.55 * flick))


class Camp:
    def __init__(self, gfx, terrain, parent):
        self.gfx = gfx
        x, y = cfg.CAMP_POS
        z = terrain.camp_base
        self.pos = (x, y, z)
        self.colliders = []
        self.root = parent.attachNewNode("camp")
        rng = np.random.default_rng(cfg.WORLD_SEED + 5)
        self.fire = Fire(gfx, self.root, x, y, z, light=1)      # (no spit over it: the pot hangs from three poles)
        self.fire_pos = self.fire.pos

        # ---------------- a log to sit on and the chopping block
        wood = Mesh()
        log = make_log(rng, 2.6, 0.25)
        lx, ly = x + 2.25, y - 0.5
        log.transform(mat_chain(mat_translate(lx, ly, z + 0.19), mat_rot_z(82.0)))
        wood.add_mesh(log)
        for t in (-0.8, 0.0, 0.8):
            a = math.radians(82.0)
            self.colliders.append(Collider(lx + math.cos(a) * t, ly + math.sin(a) * t, 0.33, z - 0.2, z + 0.44, "log"))
        stump = make_stump(rng, 0.3, 0.46)
        sx, sy = x - 2.1, y - 2.3
        stump.transform(mat_translate(sx, sy, z))
        wood.add_mesh(stump)
        self.colliders.append(Collider(sx, sy, 0.34, z - 0.2, z + 0.46, "stump"))
        wood.set_alpha(0.0)
        wood_np = self.root.attachNewNode(wood.to_node("camp_wood"))
        wood_np.setShader(gfx.shaders.get("object"))
        wood_np.setTexture(gfx.tex.bark)

        # ---------------- the tent
        yaw = 205.0                                  # the opening looks at the fire
        tx, ty = x - 2.9, y + 3.3
        tm = mat_chain(mat_translate(tx, ty, z), mat_rot_z(yaw))
        hw, hl, hh = 1.2, 1.45, 1.6
        canvas = Mesh()
        ca = (0.80, 0.74, 0.60, 1.0)
        cb = (0.70, 0.64, 0.52, 1.0)
        canvas.add_mesh(quad((-hw, hl, 0), (-hw, -hl, 0), (0, -hl, hh), (0, hl, hh), ca,
                             uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        canvas.add_mesh(quad((hw, -hl, 0), (hw, hl, 0), (0, hl, hh), (0, -hl, hh), cb,
                             uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        back = Mesh()
        back.add([(hw, -hl, 0), (-hw, -hl, 0), (0, -hl, hh)], (0, -1, 0), [(0, 0), (2.4, 0), (1.2, 1.6)], [(0, 1, 2)], cb)
        canvas.add_mesh(back)
        for s in (-1.0, 1.0):
            flap = Mesh()
            pts = [(s * hw, hl, 0), (s * 0.42, hl + 0.05, 0), (0, hl, hh)]
            if s > 0:
                pts = [pts[1], pts[0], pts[2]]
            flap.add(pts, (0, 1, 0), [(0, 0), (0.8, 0), (0.4, 1.6)], [(0, 1, 2)], ca)
            canvas.add_mesh(flap)
        made = self._tent(gfx, canvas, tm, 1, "tent", gfx.tex.detail)

        gear = Mesh() if made else _code_poles(hl, hh)
        self.bedding = Mesh()                       # the blankets and bedrolls in the tents
        self.bedding.add_mesh(_blanket(tm, 0.1, -0.2, 0.75, 1.9, (0.58, 0.44, 0.30, 1.0)))
        self.bedding.add_mesh(_bedroll(tm, 0.1, -1.1, 0.14, (0.50, 0.24, 0.18), 4.0))
        gear.transform(tm)
        bp = tm @ np.array([0.1, 0.45, 0.12, 1.0])
        self.bed_pos = (float(bp[0]), float(bp[1]), float(bp[2]))
        # the barrel and the crate: from their model files (tools/models/stores.py), else built here
        barrel = store_model("barrel")
        bx, by = x - 5.3, y + 1.4
        (self.bedding if barrel is not None else gear).add_mesh(
            (barrel if barrel is not None else make_barrel()).transform(mat_chain(mat_translate(bx, by, z), mat_rot_z(40.0))))
        self.colliders.append(Collider(bx, by, 0.42, z, z + 0.95, "prop"))
        crate = store_model("crate")
        cx2, cy2 = x - 5.0, y + 0.3
        if crate is None:
            crate = box(0.8, 0.8, 0.7, (0, 0, 0.35), (0.9, 0.84, 0.72, 1.0), uv_scale=1.2)
            gear.add_mesh(crate.transform(mat_chain(mat_translate(cx2, cy2, z), mat_rot_z(18.0))))
        else:
            self.bedding.add_mesh(crate.transform(mat_chain(mat_translate(cx2, cy2, z), mat_rot_z(18.0))))
        self.colliders.append(Collider(cx2, cy2, 0.52, z, z + 0.7, "prop"))
        gear_np = self.root.attachNewNode(gear.to_node("camp_gear"))
        gear_np.setShader(gfx.shaders.get("object"))
        gear_np.setTexture(gfx.tex.wood)
        ar = math.radians(yaw)
        for t in (-0.85, 0.0, 0.85):
            self.colliders.append(Collider(tx - math.sin(ar) * t, ty + math.cos(ar) * t, 0.8, z - 0.2, z + 1.6, "tent"))
        # ---------------- where people sit at the fire: on the stump and on the log, their faces to it
        self.stump_seat = (sx, sy, z, math.degrees(math.atan2(-(x - sx), y - sy)))
        a = math.radians(82.0)
        qx, qy = lx - math.cos(a) * 0.55, ly - math.sin(a) * 0.55
        self.log_seat = (qx, qy, z, math.degrees(math.atan2(-(x - qx), y - qy)))
        qx, qy = lx + math.cos(a) * 0.62, ly + math.sin(a) * 0.62
        self.log_seat2 = (qx, qy, z, math.degrees(math.atan2(-(x - qx), y - qy)))        # beside her: Garrick, in the evening
        # where a cook stands at the fire: between two of the poles the pot hangs from, his face to it
        ca = 0.5 + math.tau / 6.0
        qx, qy = x + math.cos(ca) * 0.86, y + math.sin(ca) * 0.86
        self.cook_spot = (qx, qy, z, math.degrees(math.atan2(-(x - qx), y - qy)))
        # ---------------- a second tent, for the herb woman and her father
        yaw2 = 312.0
        t2x, t2y = x - 5.0, y - 4.3
        tm2 = mat_chain(mat_translate(t2x, t2y, z), mat_rot_z(yaw2))
        canvas = Mesh()
        ca = (0.66, 0.70, 0.58, 1.0)
        cb = (0.58, 0.62, 0.50, 1.0)
        canvas.add_mesh(quad((-hw, hl, 0), (-hw, -hl, 0), (0, -hl, hh), (0, hl, hh), ca,
                             uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        canvas.add_mesh(quad((hw, -hl, 0), (hw, hl, 0), (0, hl, hh), (0, -hl, hh), cb,
                             uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        back = Mesh()
        back.add([(hw, -hl, 0), (-hw, -hl, 0), (0, -hl, hh)], (0, -1, 0), [(0, 0), (2.4, 0), (1.2, 1.6)], [(0, 1, 2)], cb)
        canvas.add_mesh(back)
        for s in (-1.0, 1.0):
            flap = Mesh()
            pts = [(s * hw, hl, 0), (s * 0.42, hl + 0.05, 0), (0, hl, hh)]
            if s > 0:
                pts = [pts[1], pts[0], pts[2]]
            flap.add(pts, (0, 1, 0), [(0, 0), (0.8, 0), (0.4, 1.6)], [(0, 1, 2)], ca)
            canvas.add_mesh(flap)
        made = self._tent(gfx, canvas, tm2, 2, "tent2", gfx.tex.detail)
        gear = Mesh() if made else _code_poles(hl, hh)
        for bx_, col, roll in ((-0.42, (0.52, 0.42, 0.30, 1.0), (0.40, 0.44, 0.34)),
                               (0.42, (0.46, 0.40, 0.34, 1.0), (0.50, 0.36, 0.28))):
            self.bedding.add_mesh(_blanket(tm2, bx_, -0.2, 0.66, 1.8, col))
            self.bedding.add_mesh(_bedroll(tm2, bx_, -1.08, 0.11, roll, -3.0 if bx_ < 0 else 5.0))
        basket = cylinder(0.20, 0.24, 0.26, 9, cap_bottom=True, color=(0.62, 0.50, 0.30, 1.0))
        basket.translate(0.95, 1.75, 0.0)
        gear.add_mesh(basket)
        gear.transform(tm2)
        gear_np = self.root.attachNewNode(gear.to_node("camp_gear2"))
        gear_np.setShader(gfx.shaders.get("object"))
        gear_np.setTexture(gfx.tex.wood)
        ar = math.radians(yaw2)
        for t in (-0.85, 0.0, 0.85):
            self.colliders.append(Collider(t2x - math.sin(ar) * t, t2y + math.cos(ar) * t, 0.8, z - 0.2, z + 1.6, "tent"))
        self.tent2_pos = (t2x, t2y, z)
        self.tent2_door = (t2x - math.sin(ar) * 2.3, t2y + math.cos(ar) * 2.3, z)
        # ---------------- a third tent, Garrick's: to Oswin's right, beyond the path, its opening to the fire
        t3x, t3y = x + 3.2, y - 5.6
        yaw3 = math.degrees(math.atan2(-(x - t3x), y - t3y))
        tm3 = mat_chain(mat_translate(t3x, t3y, z), mat_rot_z(yaw3))
        canvas = Mesh()
        ca = (0.64, 0.56, 0.45, 1.0)
        cb = (0.56, 0.49, 0.39, 1.0)
        canvas.add_mesh(quad((-hw, hl, 0), (-hw, -hl, 0), (0, -hl, hh), (0, hl, hh), ca,
                             uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        canvas.add_mesh(quad((hw, -hl, 0), (hw, hl, 0), (0, hl, hh), (0, -hl, hh), cb,
                             uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        back = Mesh()
        back.add([(hw, -hl, 0), (-hw, -hl, 0), (0, -hl, hh)], (0, -1, 0), [(0, 0), (2.4, 0), (1.2, 1.6)], [(0, 1, 2)], cb)
        canvas.add_mesh(back)
        for s in (-1.0, 1.0):
            flap = Mesh()
            pts = [(s * hw, hl, 0), (s * 0.42, hl + 0.05, 0), (0, hl, hh)]
            if s > 0:
                pts = [pts[1], pts[0], pts[2]]
            flap.add(pts, (0, 1, 0), [(0, 0), (0.8, 0), (0.4, 1.6)], [(0, 1, 2)], ca)
            canvas.add_mesh(flap)
        made = self._tent(gfx, canvas, tm3, 3, "tent3", gfx.tex.detail)
        gear = Mesh() if made else _code_poles(hl, hh)
        self.bedding.add_mesh(_blanket(tm3, 0.05, -0.2, 0.72, 1.85, (0.46, 0.33, 0.26, 1.0)))     # his blanket
        self.bedding.add_mesh(_bedroll(tm3, 0.05, -1.08, 0.13, (0.42, 0.30, 0.22), -6.0))
        sack = cylinder(0.17, 0.14, 0.46, 8, cap_bottom=True, color=(0.62, 0.55, 0.40, 1.0))
        sack.translate(0.86, 0.95, 0.0)
        gear.add_mesh(sack)
        gear.transform(tm3)
        gear_np = self.root.attachNewNode(gear.to_node("camp_gear3"))
        gear_np.setShader(gfx.shaders.get("object"))
        gear_np.setTexture(gfx.tex.wood)
        ar = math.radians(yaw3)
        for t in (-0.85, 0.0, 0.85):
            self.colliders.append(Collider(t3x - math.sin(ar) * t, t3y + math.cos(ar) * t, 0.8, z - 0.2, z + 1.6, "tent"))
        self.tent3_pos = (t3x, t3y, z)
        a3 = math.radians(yaw3)
        self.tent3_door = (t3x - math.sin(a3) * 2.3, t3y + math.cos(a3) * 2.3, z)
        # ---------------- a fourth tent, Lilly's: beyond Garrick's, on Oswin's right, its opening to the fire
        t4x, t4y = x + 6.1, y - 2.2
        yaw4 = math.degrees(math.atan2(-(x - t4x), y - t4y))
        tm4 = mat_chain(mat_translate(t4x, t4y, z), mat_rot_z(yaw4))
        canvas = Mesh()
        ca = (0.60, 0.48, 0.40, 1.0)
        cb = (0.52, 0.41, 0.34, 1.0)
        canvas.add_mesh(quad((-hw, hl, 0), (-hw, -hl, 0), (0, -hl, hh), (0, hl, hh), ca, uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        canvas.add_mesh(quad((hw, -hl, 0), (hw, hl, 0), (0, hl, hh), (0, -hl, hh), cb, uv=((0, 0), (3, 0), (3, 2), (0, 2))))
        back = Mesh()
        back.add([(hw, -hl, 0), (-hw, -hl, 0), (0, -hl, hh)], (0, -1, 0), [(0, 0), (2.4, 0), (1.2, 1.6)], [(0, 1, 2)], cb)
        canvas.add_mesh(back)
        for s in (-1.0, 1.0):
            flap = Mesh()
            pts = [(s * hw, hl, 0), (s * 0.42, hl + 0.05, 0), (0, hl, hh)]
            if s > 0:
                pts = [pts[1], pts[0], pts[2]]
            flap.add(pts, (0, 1, 0), [(0, 0), (0.8, 0), (0.4, 1.6)], [(0, 1, 2)], ca)
            canvas.add_mesh(flap)
        made = self._tent(gfx, canvas, tm4, 4, "tent4", gfx.tex.white)
        poles = Mesh()
        for py_ in (-hl, hl):
            poles.add_mesh(tube([(0, py_, 0.0), (0, py_, hh + 0.12)], [0.035, 0.03], segs=6, cap_end=True,
                                color=(0.42, 0.30, 0.18, 1.0)))
        poles.transform(tm4)
        if not made:
            pn = self.root.attachNewNode(poles.to_node("tent4_poles"))
            pn.setShader(gfx.shaders.get("object"))
            pn.setTexture(gfx.tex.bark)
        a4 = math.radians(yaw4)
        for t in (-0.85, 0.0, 0.85):
            self.colliders.append(Collider(t4x - math.sin(a4) * t, t4y + math.cos(a4) * t, 0.8, z - 0.2, z + 1.6, "tent"))
        self.tent4_pos = (t4x, t4y, z)
        self.tent4_door = (t4x - math.sin(a4) * 2.3, t4y + math.cos(a4) * 2.3, z)
        self.bedding.add_mesh(_bedroll(tm4, 0.05, -1.12, 0.12, (0.30, 0.38, 0.44), 3.0))     # Lilly's, on her fox
        bn = self.root.attachNewNode(self.bedding.to_node("camp_bedding"))
        bn.setShader(gfx.shaders.get("object"))
        bn.setTexture(gfx.tex.white)
        self._frame_and_pit(gfx, terrain, x, y, z, tx, ty)
        # ---------------- furs under the blankets: their edges show round the beds
        furs = Mesh()
        furs.add_mesh(_fur(None, tm3, 0.05, -0.20, 3.0, 3.1, 3.4))
        furs.add_mesh(_fur(None, tm, 0.10, -0.20, 4.0, 3.3, 3.5))
        furs.add_mesh(_fur("wolf", tm2, -0.46, -0.20, -3.0, 3.6, 4.3, 0.022))
        furs.add_mesh(_fur(None, tm2, 0.46, -0.20, 5.0, 2.9, 3.3))
        furs.add_mesh(_fur("fox", tm4, 0.05, -0.20, 2.0, 2.9, 3.2))
        fur_np = self.root.attachNewNode(furs.to_node("camp_furs"))
        fur_np.setShader(gfx.shaders.get("object"))
        fur_np.setTexture(gfx.tex.white)
        fur_np.setTwoSided(True)
        # ---------------- the ground inside the tents: no grass grows there  (x, y, radius)
        self.tent_floors = []
        for (ox, oy), turn in (((tx, ty), yaw), ((t2x, t2y), yaw2), ((t3x, t3y), yaw3), ((t4x, t4y), yaw4)):
            a = math.radians(turn)
            for along in (-0.80, 0.0, 0.80):
                self.tent_floors.append((ox - math.sin(a) * along, oy + math.cos(a) * along, 1.55))
        self.tent_floors.append((self.pit_pos[0], self.pit_pos[1], 1.2))     # (and no grass in the tanning pit)

    def _tent(self, gfx, canvas, tm, n, name, tex):
        """The tent: from its model file (tools/models/tents.py: canvas, poles, pegs and lines), else the canvas
        built here (and the caller adds its poles). True if it came from the file."""
        m = _model("tent%d" % n, "models/tent_%d.glb" % n)
        if m is None:
            canvas.double_sided()
            canvas.transform(tm)
            node = self.root.attachNewNode(canvas.to_node(name))
            node.setShader(gfx.shaders.get("object"))
            node.setTexture(tex)
            return False
        m.double_sided()                            # (the canvas is seen from inside too)
        m.transform(tm)
        node = self.root.attachNewNode(m.to_node(name))
        node.setShader(gfx.shaders.get("object"))
        node.setTexture(gfx.tex.white)
        return True

    def _frame_and_pit(self, gfx, terrain, x, y, z, tx, ty):
        """A frame with a hide stretched on it, on the right of the first tent (seen from the fire), where
        Lilly scrapes hides; and a tanning pit five metres behind that tent."""
        dx, dy = tx - x, ty - y
        dn = math.hypot(dx, dy)
        ux, uy = dx / dn, dy / dn                   # from the fire to the first tent
        rx, ry = uy, -ux                            # (seen from the fire, its right)
        fx_, fy_ = tx + rx * 2.7, ty + ry * 2.7
        fz = terrain.height(fx_, fy_)
        face = math.degrees(math.atan2(-(x - fx_), y - fy_))         # the hide faces the fire
        fm = mat_chain(mat_translate(fx_, fy_, fz), mat_rot_z(face))
        # from its model file (tools/models/furs.py), else built here
        m = _model("frame", "models/hide_frame.glb")
        if m is None:
            m = self._code_frame()
        m.transform(fm)
        node = self.root.attachNewNode(m.to_node("hide_frame"))
        node.setShader(gfx.shaders.get("object"))
        node.setTexture(gfx.tex.white)
        node.setTwoSided(True)
        self._frame_rest(gfx, terrain, x, y, z, tx, ty, ux, uy, fx_, fy_, fz, face)

    def _code_frame(self):
        wood = (0.44, 0.31, 0.19, 1.0)
        m = Mesh()
        for sx in (-0.95, 0.95):
            m.add_mesh(tube([(sx, 0.0, -0.1), (sx * 0.97, 0.0, 2.05)], [0.055, 0.045], segs=7, cap_end=True, color=wood))
        for bz in (0.32, 1.88):
            m.add_mesh(tube([(-1.05, 0.0, bz), (1.05, 0.0, bz)], [0.035, 0.035], segs=6, cap_start=True, cap_end=True,
                            color=wood))
        # the hide: a ragged sheet, laced to the frame
        rng = np.random.default_rng(cfg.WORLD_SEED + 17)
        ring = []
        for k in range(16):
            a = k / 16.0 * math.tau
            rr = 1.0 + 0.10 * rng.standard_normal()
            ring.append((math.cos(a) * 0.70 * rr, 0.0, 1.10 + math.sin(a) * 0.62 * rr))
        hide = Mesh()
        pos = [(0.0, 0.0, 1.10)] + ring
        col = [(0.74, 0.58, 0.40, 1.0)] + [(0.58, 0.44, 0.30, 1.0)] * len(ring)
        tri = [(0, 1 + (k + 1) % 16, 1 + k) for k in range(16)]
        hide.add(pos, (0, 1, 0), None, tri, col)
        hide.double_sided()
        m.add_mesh(hide)
        for k in range(0, 16, 2):                   # cords from its edge to the poles and the bars
            px_, _py, pz_ = ring[k]
            tx_ = -0.95 if px_ < -0.35 else (0.95 if px_ > 0.35 else px_)
            tz_ = 1.88 if pz_ > 1.55 else (0.32 if pz_ < 0.65 else pz_)
            if abs(px_) <= 0.35 or 0.65 <= pz_ <= 1.55:
                m.add_mesh(tube([(px_, 0.0, pz_), (tx_, 0.0, tz_)], [0.007, 0.007], segs=3, color=(0.76, 0.68, 0.52, 1.0)))
        return m

    def _frame_rest(self, gfx, terrain, x, y, z, tx, ty, ux, uy, fx_, fy_, fz, face):
        a = math.radians(face)
        cx_, cy_ = math.cos(a), math.sin(a)          # (the frame's width runs along its own x)
        for sx in (-0.95, 0.0, 0.95):
            self.colliders.append(Collider(fx_ + cx_ * sx, fy_ + cy_ * sx, 0.12 if sx else 0.22, fz - 0.2, fz + 2.0, "prop"))
        self.frame_pos = (fx_, fy_, fz)
        # where one stands to work at it: in front of it, on the fire's side
        wx, wy = fx_ - math.sin(a) * 0.75, fy_ + math.cos(a) * 0.75
        self.frame_work = (wx, wy, terrain.height(wx, wy), (face + 180.0) % 360.0)
        # ---------------- the tanning pit: a sunken vat of bark water, five metres behind the first tent
        px, py = tx + ux * 5.0, ty + uy * 5.0
        pz = terrain.height(px, py)
        pit_face = math.degrees(math.atan2(-ux, uy))
        pm = mat_chain(mat_translate(px, py, pz), mat_rot_z(pit_face))
        v = Mesh()
        for (ax, ay), (bx, by) in (((-0.85, -0.6), (0.85, -0.6)), ((0.85, -0.6), (0.85, 0.6)), ((0.85, 0.6), (-0.85, 0.6)),
                                   ((-0.85, 0.6), (-0.85, -0.6))):
            v.add_mesh(tube([(ax, ay, 0.16), (bx, by, 0.16)], [0.12, 0.12], segs=7, cap_start=True, cap_end=True,
                            color=(0.40, 0.29, 0.18, 1.0)))
        v.add_mesh(box(1.62, 1.12, 0.02, (0.0, 0.0, 0.20), (0.24, 0.15, 0.08, 1.0)))        # the brown bark water
        v.add_mesh(tube([(1.0, 0.75, 0.05), (0.35, 0.45, 0.85)], [0.025, 0.02], segs=5, cap_end=True,
                        color=(0.52, 0.38, 0.24, 1.0)))                                         # a paddle leaning on it
        v.transform(pm)
        vn = self.root.attachNewNode(v.to_node("tanning_pit"))
        vn.setShader(gfx.shaders.get("object"))
        vn.setTexture(gfx.tex.bark)
        self.colliders.append(Collider(px, py, 0.85, pz - 0.2, pz + 0.32, "prop"))
        self.pit_pos = (px, py, pz)
        # ---------------- a stump for Lilly at the fire, between Oswin's and the first tent
        srng = np.random.default_rng(cfg.WORLD_SEED + 19)
        qx, qy = x - 2.4, y - 0.4
        stool = make_stump(srng, 0.27, 0.44)
        stool.transform(mat_translate(qx, qy, z))
        stool.set_alpha(0.0)
        sn = self.root.attachNewNode(stool.to_node("lilly_stump"))
        sn.setShader(gfx.shaders.get("object"))
        sn.setTexture(gfx.tex.bark)
        self.colliders.append(Collider(qx, qy, 0.31, z - 0.2, z + 0.44, "stump"))
        self.lilly_seat = (qx, qy, z, math.degrees(math.atan2(-(x - qx), y - qy)))

    def update(self, dt):
        self.fire.update(dt)
