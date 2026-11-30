"""Hand placed set pieces: fires, and the hunter's camp with its tent."""
import math

import numpy as np
from panda3d.core import BitMask32, ColorBlendAttrib, LVecBase3f, LVecBase4f, TransparencyAttrib

from . import config as cfg
from .mathutil import mat_chain, mat_rot_x, mat_rot_y, mat_rot_z, mat_scale, mat_translate
from .meshgen import Mesh, blob, box, card, cylinder, disc, quad, tube
from .texgen import bark_u
from .stats import FIRE
from .tower import make_barrel
from .vegetation import Collider, make_log, make_stump


def _fur(kind, tm, x, y, turn, wide, long, lift=0.016):
    """A fur spread on the ground of a tent (under a blanket), in the tent's own space."""
    from .items import build_pelt
    m = build_pelt(big=kind is None, kind=kind)
    # (the hair side is up: dark, not the pale colour of a scraped hide)
    mid, rim = ((0.20, 0.20, 0.22), (0.33, 0.33, 0.35)) if kind == "wolf" else ((0.27, 0.18, 0.10), (0.40, 0.28, 0.17))
    r = np.hypot(m.pos[:, 0], m.pos[:, 1])
    t = (r / max(float(r.max()), 1e-6))[:, None]
    m.col[:, :3] = np.array(mid) * (1.0 - t) + np.array(rim) * t
    m.transform(mat_chain(tm, mat_translate(x, y, lift), mat_rot_z(turn), mat_scale(wide, long, 1.0)))
    return m


def _stick(p0, p1, r=0.03, kind="dead"):
    m = tube([p0, p1], [r, r * 0.8], segs=5, cap_start=True, cap_end=True, mirror_u=True, v_scale=0.5)
    m.uv[:, 0] = bark_u(kind, m.uv[:, 0])
    return m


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

        wood = Mesh()
        for i in range(5):
            a = i / 5 * math.tau + 0.3
            p0 = (x + math.cos(a) * 0.42, y + math.sin(a) * 0.42, z + 0.05)
            p1 = (x - math.cos(a) * 0.10, y - math.sin(a) * 0.10, z + 0.42)
            m = _stick(p0, p1, 0.06)
            m.tint((0.45, 0.40, 0.36))
            wood.add_mesh(m)
        if spit:
            for sx in (-0.82, 0.82):
                wood.add_mesh(_stick((x + sx, y, z - 0.1), (x + sx, y, z + 0.92), 0.028))
                wood.add_mesh(_stick((x + sx, y, z + 0.86), (x + sx * 1.08, y + 0.1, z + 1.02), 0.02))
            wood.add_mesh(_stick((x - 0.95, y + 0.02, z + 0.9), (x + 0.95, y + 0.02, z + 0.9), 0.02))
        wood.set_alpha(0.0)
        wood_np = self.root.attachNewNode(wood.to_node("fire_wood"))
        wood_np.setShader(gfx.shaders.get("object"))
        wood_np.setTexture(gfx.tex.bark)
        self.wood_np = wood_np
        # what is left when it has burnt down: charcoal, and the black ends of two branches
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
        self.coal_np = self.root.attachNewNode(coal.to_node("fire_coal"))
        self.coal_np.setShader(gfx.shaders.get("object"))
        self.coal_np.setTexture(gfx.tex.bark)
        self.coal_np.hide()

        flames = Mesh()
        for i in range(3):
            c = card(0.95 * size, 1.25 * size, (i / 3.0 + 0.1 + 0.07 * seed, 0.0, 0.0, 1.0))
            c.transform(mat_chain(mat_translate(x, y, z + 0.06), mat_rot_z(i * 60.0 + 15.0)))
            flames.add_mesh(c)
        fl = self.root.attachNewNode(flames.to_node("flames"))
        fl.setShader(gfx.shaders.get("flame"))
        fl.setTwoSided(True)
        fl.setTransparency(TransparencyAttrib.MAlpha)
        fl.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                           ColorBlendAttrib.OOne))
        fl.setDepthWrite(False)
        fl.setBin("fixed", 20)
        fl.hide(BitMask32(cfg.MASK_SHADOW))
        self.flames = fl
        self.collider = Collider(x, y, 0.62, z - 0.2, z + 0.55, "prop")
        self.update(0.0)

    def set_lit(self, flag):
        self.lit = flag
        if flag:
            self.flames.show()
            self.flames.hide(BitMask32(cfg.MASK_SHADOW))
            self.coal_np.hide()
            self.cold_t = 0.0
        else:
            self.flames.hide()

    def set_cold(self):
        """Burnt down or put out: nothing but ash and charcoal in the ring of stones."""
        self.fuel = 0.0
        self.set_lit(False)
        self.wood_np.hide()
        self.coal_np.show()
        self.cold_t = 0.0

    def update(self, dt):
        self.time += dt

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

    def show_pot(self, flag):
        """Show the pot over the fire on three poles (or not)."""
        if flag and self.pot_np is None:
            from .items import make_item
            x, y, z = self.pos
            self.pot_np = self.root.attachNewNode("pot")
            poles = Mesh()
            top = (x, y, z + 1.42)
            for k in range(3):
                a = k * math.tau / 3.0 + 0.5
                poles.add_mesh(_stick((x + math.cos(a) * 0.80, y + math.sin(a) * 0.80, z - 0.12),
                                      (top[0] - math.cos(a) * 0.05, top[1] - math.sin(a) * 0.05, top[2] + 0.12), 0.024))
            poles.add_mesh(tube([(x, y, z + 0.86), top], [0.006, 0.006], segs=4, color=(0.5, 0.5, 0.52, 1.0)))
            poles.set_alpha(0.0)
            pn = self.pot_np.attachNewNode(poles.to_node("pot_poles"))
            pn.setShader(self.gfx.shaders.get("object"))
            pn.setTexture(self.gfx.tex.bark)
            pot = make_item(self.gfx, "pot", self.pot_np)
            pot.setPos(x, y, z + 0.60)
            pot.setScale(1.5)
        if self.pot_np is not None:
            if flag:
                self.pot_np.show()
            else:
                self.pot_np.hide()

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
        canvas.double_sided()
        canvas.transform(tm)
        canvas_np = self.root.attachNewNode(canvas.to_node("tent"))
        canvas_np.setShader(gfx.shaders.get("object"))
        canvas_np.setTexture(gfx.tex.detail)

        gear = Mesh()
        for py in (-hl, hl):
            gear.add_mesh(cylinder(0.035, 0.035, hh + 0.12, 6, z0=-0.05).translate(0, py, 0))
        ridge = cylinder(0.03, 0.03, hl * 2 + 0.3, 6, cap_bottom=True)
        ridge.transform(mat_chain(mat_translate(0, -hl - 0.15, hh + 0.02), mat_rot_x(-90.0)))
        gear.add_mesh(ridge)
        gear.tint((0.85, 0.75, 0.6))
        bed = box(0.75, 1.9, 0.10, (0.1, -0.2, 0.05), (0.58, 0.44, 0.30, 1.0), uv_scale=0.8)
        gear.add_mesh(bed)
        roll = cylinder(0.14, 0.14, 0.7, 8, cap_bottom=True, color=(0.50, 0.24, 0.18, 1.0))
        roll.transform(mat_chain(mat_translate(-0.25, -1.1, 0.14), mat_rot_y(90.0)))
        gear.add_mesh(roll)
        gear.transform(tm)
        bp = tm @ np.array([0.1, 0.45, 0.12, 1.0])
        self.bed_pos = (float(bp[0]), float(bp[1]), float(bp[2]))
        barrel = make_barrel()
        bx, by = x - 5.3, y + 1.4
        barrel.transform(mat_translate(bx, by, z))
        gear.add_mesh(barrel)
        self.colliders.append(Collider(bx, by, 0.42, z, z + 0.95, "prop"))
        crate = box(0.8, 0.8, 0.7, (0, 0, 0.35), (0.9, 0.84, 0.72, 1.0), uv_scale=1.2)
        cx2, cy2 = x - 5.0, y + 0.3
        crate.transform(mat_chain(mat_translate(cx2, cy2, z), mat_rot_z(18.0)))
        gear.add_mesh(crate)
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
        canvas.double_sided()
        canvas.transform(tm2)
        canvas_np = self.root.attachNewNode(canvas.to_node("tent2"))
        canvas_np.setShader(gfx.shaders.get("object"))
        canvas_np.setTexture(gfx.tex.detail)
        gear = Mesh()
        for py in (-hl, hl):
            gear.add_mesh(cylinder(0.035, 0.035, hh + 0.12, 6, z0=-0.05).translate(0, py, 0))
        ridge = cylinder(0.03, 0.03, hl * 2 + 0.3, 6, cap_bottom=True)
        ridge.transform(mat_chain(mat_translate(0, -hl - 0.15, hh + 0.02), mat_rot_x(-90.0)))
        gear.add_mesh(ridge)
        gear.tint((0.85, 0.75, 0.6))
        for bx_, col in ((-0.42, (0.52, 0.42, 0.30, 1.0)), (0.42, (0.46, 0.40, 0.34, 1.0))):
            gear.add_mesh(box(0.66, 1.8, 0.09, (bx_, -0.2, 0.045), col, uv_scale=0.8))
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
        canvas.double_sided()
        canvas.transform(tm3)
        canvas_np = self.root.attachNewNode(canvas.to_node("tent3"))
        canvas_np.setShader(gfx.shaders.get("object"))
        canvas_np.setTexture(gfx.tex.detail)
        gear = Mesh()
        for py in (-hl, hl):
            gear.add_mesh(cylinder(0.035, 0.035, hh + 0.12, 6, z0=-0.05).translate(0, py, 0))
        ridge = cylinder(0.03, 0.03, hl * 2 + 0.3, 6, cap_bottom=True)
        ridge.transform(mat_chain(mat_translate(0, -hl - 0.15, hh + 0.02), mat_rot_x(-90.0)))
        gear.add_mesh(ridge)
        gear.tint((0.85, 0.75, 0.6))
        gear.add_mesh(box(0.72, 1.85, 0.09, (0.05, -0.2, 0.045), (0.46, 0.33, 0.26, 1.0), uv_scale=0.8))     # his blanket
        roll = cylinder(0.13, 0.13, 0.62, 8, cap_bottom=True, color=(0.42, 0.30, 0.22, 1.0))
        roll.transform(mat_chain(mat_translate(-0.26, -1.08, 0.13), mat_rot_y(90.0)))
        gear.add_mesh(roll)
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
        # ---------------- furs under the blankets: their edges show round the beds
        furs = Mesh()
        furs.add_mesh(_fur(None, tm3, 0.05, -0.20, 3.0, 3.1, 3.4))
        furs.add_mesh(_fur(None, tm, 0.10, -0.20, 4.0, 3.3, 3.5))
        furs.add_mesh(_fur("wolf", tm2, -0.46, -0.20, -3.0, 3.6, 4.3, 0.022))
        furs.add_mesh(_fur(None, tm2, 0.46, -0.20, 5.0, 2.9, 3.3))
        fur_np = self.root.attachNewNode(furs.to_node("camp_furs"))
        fur_np.setShader(gfx.shaders.get("object"))
        fur_np.setTexture(gfx.tex.white)
        fur_np.setTwoSided(True)
        # ---------------- the ground inside the tents: no grass grows there  (x, y, radius)
        self.tent_floors = []
        for (ox, oy), turn in (((tx, ty), yaw), ((t2x, t2y), yaw2), ((t3x, t3y), yaw3)):
            a = math.radians(turn)
            for along in (-0.80, 0.0, 0.80):
                self.tent_floors.append((ox - math.sin(a) * along, oy + math.cos(a) * along, 1.55))

    def update(self, dt):
        self.fire.update(dt)
