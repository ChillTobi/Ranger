"""Flare holders: a post with an iron ring: by the camp's practice target, at the tower (two outside,
one on the upper floor) and in the old mine. A flare can
be stuck into an empty one, burning or not; a flare that stands in one can be lit with a burning flare
(or with flint and steel), and taken out again. A burning flare gives its light where it stands, until
it has burnt down; in the camp's and the mine's holders it burns without end. The tower's flares are
the bandits': at nightfall one of them goes round and lights them, and in the morning they go out
(see HOLDER in stats.py)."""
import math

from panda3d.core import BitMask32, ColorBlendAttrib, LVecBase3f, LVecBase4f, TransparencyAttrib

from . import config as cfg
from . import tower as tw
from .items import make_item
from .mathutil import mat_chain, mat_rot_x, mat_rot_z, mat_translate
from .meshgen import Mesh, flame_cards, tube
from .stats import FLARE, HOLDER
from .texgen import bark_u
from .vegetation import Collider

RING_Z = 1.34               # the ring above the ground
LEAN = 62.0                 # how steeply the flare stands in it (degrees above the level)
HEAD = 0.37                 # from the ring to the head of the flare, along the flare


_MODEL = []


def _holder_model():
    """The holder's model file, read once (None if there is none)."""
    if not _MODEL:
        from .personfile import read_static
        _MODEL.append(read_static("models/flare_holder.glb"))
    return _MODEL[0]


class FlareHolder:
    reach = 2.9

    def __init__(self, game, hid, x, y, z, yaw, flare=False):
        self.game = game
        self.id = hid
        self.x, self.y, self.z = x, y, z
        self.yaw = yaw
        self.start = flare              # does a flare stand in it when a new game begins?
        self.what = None                # None (empty), "flare" or "burnt_stick"
        self.left = 0.0                 # seconds of light left in the flare
        self.lit = False
        self.by = None                  # "bandits": they lit it, and it burns without end until morning
        self.endless = hid in HOLDER["endless"]     # a flare burns in it without end
        self.time = hash(hid) % 97 * 0.37
        gfx = game.gfx
        self.root = game.world.root.attachNewNode("flare_holder")
        self.root.setPos(x, y, z)
        self.root.setH(yaw)
        self.root.hide(BitMask32(cfg.MASK_REFLECT))             # (too small a thing for the lake's mirror image)
        # the post with its iron band, arm and ring: from its model file (made in Blender by
        # tools/models/holder.py) when it is there; else built here
        model = _holder_model()
        if model is not None:
            hn = self.root.attachNewNode(model.to_node("holder"))
            hn.setShader(gfx.shaders.get("object"))
            hn.setTexture(gfx.tex.white)
        else:
            post = tube([(0.0, 0.0, -0.25), (0.0, 0.0, RING_Z - 0.06)], [0.045, 0.036], segs=7, cap_end=True, mirror_u=True,
                        v_scale=0.5)
            post.uv[:, 0] = bark_u("dead", post.uv[:, 0])
            pn = self.root.attachNewNode(post.to_node("holder_post"))
            pn.setShader(gfx.shaders.get("object"))
            pn.setTexture(gfx.tex.bark)
            iron = Mesh()
            dark = (0.16, 0.16, 0.18, 1.0)
            ring = [(math.cos(a) * 0.026, math.sin(a) * 0.026, 0.0) for a in [k * math.tau / 10.0 for k in range(11)]]
            r = tube(ring, [0.006] * len(ring), segs=5, color=dark)
            r.transform(mat_chain(mat_translate(0.0, 0.065, RING_Z), mat_rot_x(90.0 - LEAN)))
            iron.add_mesh(r)
            iron.add_mesh(tube([(0.0, 0.0, RING_Z - 0.03), (0.0, 0.045, RING_Z - 0.005)], [0.007, 0.006], segs=5, color=dark))
            iron.add_mesh(tube([(0.0, 0.0, RING_Z - 0.16), (0.0, 0.0, RING_Z - 0.02)], [0.040, 0.040], segs=7, color=dark))
            inode = self.root.attachNewNode(iron.to_node("holder_iron"))
            inode.setShader(gfx.shaders.get("object"))
            inode.setTexture(gfx.tex.white)
        # the flare (or what is left of it) standing in the ring
        self.sticks = {}
        for key in ("flare", "burnt_stick"):
            n = make_item(gfx, key, self.root)
            n.setPos(0.0, 0.065, RING_Z)
            n.setHpr(0.0, LEAN, 0.0)
            n.hide()
            self.sticks[key] = n
        a = math.radians(LEAN)
        self.head = (0.0, 0.065 + math.cos(a) * HEAD, RING_Z + math.sin(a) * HEAD)      # in the holder's own space
        # the flame: layered cards that turn about the upright to face the eye (no cross of cards to be seen)
        self.flame = self.root.attachNewNode(flame_cards(0.19, 0.30, seed=(hash(hid) % 13) * 0.07, depth=0.018)
                                             .to_node("holder_flame"))
        self.flame.setPos(self.head[0], self.head[1], self.head[2] - 0.04)
        self.flame.setBillboardAxis()
        self.flame.setShader(gfx.shaders.get("flame"))
        self.flame.setTwoSided(True)
        self.flame.setTransparency(TransparencyAttrib.MAlpha)
        self.flame.setAttrib(ColorBlendAttrib.make(ColorBlendAttrib.MAdd, ColorBlendAttrib.OIncomingAlpha,
                                                   ColorBlendAttrib.OOne))
        self.flame.setDepthWrite(False)
        self.flame.setBin("fixed", 20)
        self.flame.hide(BitMask32(cfg.MASK_SHADOW))
        self.flame.hide()
        h = math.radians(yaw)
        hx, hy = self.head[1] * -math.sin(h), self.head[1] * math.cos(h)
        self.pos = (x + hx, y + hy, z + self.head[2])          # the head of the flare, in the world: the light
        self.collider = Collider(x, y, 0.10, z - 0.3, z + RING_Z, "prop")
        self.reset()

    # ------------------------------------------------------------------ what stands in it
    def _show(self):
        for key, n in self.sticks.items():
            if key == self.what:
                n.show()
            else:
                n.hide()
        if self.lit:
            self.flame.show()
            self.flame.hide(BitMask32(cfg.MASK_SHADOW))
        else:
            self.flame.hide()

    def set(self, what, left=0.0, lit=False, by=None):
        self.what = what
        self.left = left if what == "flare" else 0.0
        self.lit = bool(lit) and what == "flare" and self.left > 0.0
        self.by = by if self.lit else None
        self._show()

    def put_out(self):
        """The flare goes out; what is left of it stays in the holder."""
        self.lit = False
        self.by = None
        self._show()

    def reset(self):
        """As a new game finds it."""
        self.set("flare" if self.start else None, FLARE["burn_seconds"], False)

    # ------------------------------------------------------------------ the ranger
    def focus(self):
        return self.pos[0], self.pos[1], self.pos[2] - 0.22

    def prompt(self, game):
        p = game.player
        if self.what is None:
            if p.inventory.has("flare") and p.flare_left > 0.0:
                return "Put your flare in the holder"
            return "A flare holder (you carry no flare)"
        full = "" if p.inventory.fits(self.what) else " (no room in your pack)"
        if self.what == "burnt_stick":
            return "Take the burnt stick" + full
        if not self.lit and p.weapon == "flare" and p.flare_lit:
            return "Light the flare with yours"
        return "Take the flare" + full

    def interact(self, game):
        p = game.player
        inv = p.inventory
        if self.what is None:
            if not (inv.has("flare") and p.flare_left > 0.0):
                game.message("You have no flare to put in it.")
                return
            burning = p.flare_lit and p.weapon == "flare"
            left = p.flare_left
            inv.remove("flare", 1)
            p.flare_lit = False
            p._had_flare = False                    # (the next flare he takes up is a new one)
            self.set("flare", left, burning)
            game.message("You put the flare in the holder." + (" It burns on there." if burning else ""))
            game.sound.play("hit_wood", 0.4, self.pos, 1.4)
            game.flags["holder_used"] = True
            p.check_weapon()
            p.pack_changed()
        elif self.what == "burnt_stick":
            if inv.add("burnt_stick", 1):
                game.message("There is no room in your pack for it.")
                return
            self.set(None)
            game.sound.play("pickup", 0.8, pitch=0.9)
            p.pack_changed()
        elif not self.lit and p.weapon == "flare" and p.flare_lit:
            self.light("You light the flare in the holder with yours.")
        else:
            if inv.add("flare", 1):
                game.message("There is no room in your pack for it.")
                return
            burning, left = self.lit, self.left
            self.set(None)
            # the flare he takes is the one he has in hand from now on, with the light that is left in it
            p.flare_left = left
            p._had_flare = True
            p.flare_lit = False
            if burning:
                p.select("flare")
                p.flare_lit = True
            game.message("You take the flare%s." % (", still burning" if burning else ""))
            game.sound.play("pickup", 0.8, pitch=0.9)
            p.pack_changed()

    def light(self, text=None, by=None):
        """Set the flare in the holder alight (`by`: "bandits" when they do it). True if it burns now."""
        if self.what != "flare" or self.lit or self.left <= 0.0:
            return False
        self.lit = True
        self.by = by
        self._show()
        game = self.game
        game.sound.play("sizzle", 0.7, self.pos, 1.2)
        if text:
            game.message(text)
        game.flags["holder_lit"] = True
        return True

    # ------------------------------------------------------------------ time
    def burn(self, seconds):
        """The flare burns down. (Also while the ranger sleeps.) Not in an endless holder, nor one the
        bandits lit."""
        if not self.lit or self.endless or self.by:
            return
        self.left -= seconds
        if self.left <= 0.0:
            self.set("burnt_stick")

    def update(self, dt):
        if not self.lit:
            return
        self.time += dt
        self.burn(dt)
        if self.lit and self.game.rng.random() < dt * 1.5:
            self.game.effects.ember((self.pos[0], self.pos[1], self.pos[2] + 0.05))

    def shine(self, slot):
        """Throw this flare's light through one of the two fire lights of the shaders (1 or 2)."""
        t = self.time
        flick = 0.86 + 0.10 * math.sin(t * 12.0) + 0.06 * math.sin(t * 27.1 + 1.0)
        k = FLARE["brightness"] * flick * HOLDER["light"]
        col = FLARE["light"]
        name = "u_plight" if slot == 1 else "u_plight2"
        gfx = self.game.gfx
        gfx.set_input(name + "_pos", LVecBase4f(self.pos[0], self.pos[1], self.pos[2] + 0.1, FLARE["light_radius"]))
        gfx.set_input(name + "_color", LVecBase3f(col[0] * k, col[1] * k, col[2] * k))

    def to_save(self):
        return [self.what, round(self.left, 1), self.lit, self.by]

    def destroy(self):
        self.root.removeNode()


def _wall_side(ter, ux, uy, along, floor):
    """How far from the middle of a tunnel its wall begins, at a place along it."""
    for k in range(4, 60):
        s = k * 0.1
        if ter.height(ux * along - uy * s, uy * along + ux * s) > floor + 0.30:
            return s
    return 2.0


def places(game):
    """Where the holders stand: (id, x, y, z, the way the flare leans, with a flare?)."""
    world = game.world
    ter = world.terrain
    phys = world.physics
    out = []

    def free(x, y, r=0.5):
        return not any(math.hypot(c.x - x, c.y - y) < c.r + r for c in phys.nearby(x, y, r + 1.5))

    # ---- the camp: beside the practice target, a step to the side of it, so that the target can be
    # shot at when it is dark
    bx, by, _bz = game.butt.pos
    fx, fy = game.butt.face
    for side in (1.0, -1.0):
        sx, sy = -fy * side, fx * side
        x, y = bx + sx * 1.35 + fx * 0.45, by + sy * 1.35 + fy * 0.45
        if free(x, y):
            break
    lx, ly = -sx * 0.8 + fx * 0.6, -sy * 0.8 + fy * 0.6             # the flare leans towards the target's face
    out.append(("camp", x, y, ter.height(x, y), math.degrees(math.atan2(-lx, ly)), True))
    # ---- the tower: one at the entrance on its right, one further off on its left, and one up on
    # the floor under the roof that leans out over the wall
    tower = world.tower
    mid = tw.DOOR_COLS * tw.COL_DEG * 0.5
    x, y, z = tower.point(mid + 17.0, tw.RO + 0.45)
    out.append(("tower_door", x, y, phys.ground(x, y, z + 0.5), math.degrees(math.atan2(-(x - tower.cx), y - tower.cy)), True))
    for off in (52.0, 46.0, 58.0, 64.0, 40.0, 70.0):
        x, y, z = tower.point(mid - off, tw.RO + 0.45)
        if free(x, y, 0.4):
            break
    out.append(("tower_left", x, y, phys.ground(x, y, z + 0.5), math.degrees(math.atan2(-(x - tower.cx), y - tower.cy)), True))
    x, y, z = tower.point(tw.LEDGE_A0 + 10.4 * tw.COL_DEG, tw.RI - 0.16, tw.FLOOR_H)      # (clear of the archer's post)
    out.append(("tower_top", x, y, phys.ground(x, y, z + 0.5), math.degrees(math.atan2(-(x - tower.cx), y - tower.cy)), True))
    # ---- the old mine: one before the gate, two along the gallery (the first with a flare)
    mine = ter.mine
    ux, uy = mine["dir"]
    for hid, along, side_sign, flare in (("mine_gate", mine["gate_r"] - 1.5, 1.0, True),
                                         ("mine_1", mine["lip_r"] + 4.5, -1.0, True),
                                         ("mine_2", mine["lip_r"] + 12.0, 1.0, False)):
        zf = phys.ground(ux * along, uy * along, mine["floor"] + 0.8)
        s = max(0.5, _wall_side(ter, ux, uy, along, zf) - 0.30) * side_sign
        x, y = ux * along - uy * s, uy * along + ux * s
        # the flare leans away from the wall, into the way
        yaw = math.degrees(math.atan2(-side_sign * uy, -side_sign * ux))
        out.append((hid, x, y, phys.ground(x, y, zf + 0.6), yaw, flare))
    return out


class Holders:
    def __init__(self, game):
        self.game = game
        self.all = [FlareHolder(game, *spec) for spec in places(game)]
        self.theirs = [h for h in self.all if h.id in HOLDER["bandits"]]
        self.next_round = 0.0           # (a round that came to nothing is not tried again at once)
        for h in self.all:
            game.world.physics.add(h.collider)
        game.world.lights.extend(self.all)

    def reset(self):
        for h in self.all:
            h.reset()

    def update(self, dt):
        for h in self.all:
            if h.lit:
                h.update(dt)
        self.evening()

    def sleep(self, seconds):
        for h in self.all:
            h.burn(seconds)
        self.evening(slept=True)

    # ------------------------------------------------------------------ the bandits' flares
    def night(self):
        h = self.game.world.sky.hour
        return h >= HOLDER["lit_at"] or h < HOLDER["out_at"]

    def lighter(self):
        """The bandit who goes round the holders: the first of HOLDER["lighters"] who is alive and calm."""
        by_id = self.game.creatures.by_id
        for cid in HOLDER["lighters"]:
            c = by_id.get(cid)
            if c is not None and c.alive and not getattr(c, "removed", False) and c.state == "guard" and c.aware < 0.3:
                return c
        return None

    def evening(self, slept=False):
        """At nightfall a bandit lights the flares in their holders; in the morning they go out. After a
        sleep it is done at once, as it would have happened meanwhile."""
        if not self.night():
            for h in self.theirs:
                if h.by == "bandits":
                    h.put_out()
            return
        want = [h for h in self.theirs if h.what == "flare" and not h.lit]
        if not want:
            return
        game = self.game
        if any(c.alive and c.state == "lamps" for c in game.creatures.all if getattr(c, "band", None) == "tower"):
            return
        if game.clock < self.next_round and not slept:
            return
        c = self.lighter()
        if c is None:
            return
        if slept:
            for h in want:
                h.set("flare", h.left, True, "bandits")
            return
        c.light_round(want)
        self.next_round = game.clock + 30.0

    def lights_up(self, x, y, z):
        """Is (x, y, z) in the light of a flare that burns in a holder?"""
        r = HOLDER["seen"]
        for h in self.all:
            if h.lit and abs(h.x - x) < r and abs(h.y - y) < r and math.dist(h.pos, (x, y, z)) < r:
                return True
        return False

    def near(self, x, y, z, reach):
        """The nearest holder with a flare that could be lit, within reach (for flint and steel)."""
        best = None
        for h in self.all:
            if h.what == "flare" and not h.lit:
                d = math.dist(h.pos, (x, y, z))
                if d < reach and (best is None or d < best[0]):
                    best = (d, h)
        return best[1] if best else None

    def to_save(self):
        return {h.id: h.to_save() for h in self.all}

    def from_save(self, data):
        for h in self.all:
            s = (data or {}).get(h.id)
            if s is None:
                h.reset()
            else:
                h.set(s[0] if s[0] in ("flare", "burnt_stick") else None, float(s[1]), bool(s[2]),
                      s[3] if len(s) > 3 and s[3] == "bandits" else None)
