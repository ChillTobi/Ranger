"""The forge at the camp (the user's wish, 2026-12-07): a hearth of fieldstones with a chimney and a pair of
bellows, a few steps from the camp fire, the anvil beside it. Lit with charcoal (FORGE["charcoal"], and the
flint and steel or a burning flare) its coals glow for FORGE["burn"] seconds: then iron ore is smelted in it
into cast iron bars, and a bar is forged on the anvil, hot from it (stats.RECIPES that need "forge").
More charcoal on glowing coals keeps them going longer. Lit, it throws a warm light, sparks fly from the
coals and smoke rises from the chimney. The models are made in Blender by tools/models/smithy.py."""
import math

from panda3d.core import LVecBase3f, LVecBase4f

from .items import make_item
from .stats import FORGE
from .vegetation import Collider

TOP = 0.78              # the hearth's rim above the ground
CHIMNEY = 2.10


def free_spot(near, seats, cx, cy, radii, clearance=0.0):
    """The place round (cx, cy), at one of `radii`, farthest from the colliders `near` and the seats."""
    best, score = None, -1e9
    for k in range(72):
        a = math.tau * k / 72
        for r in radii:
            x, y = cx + math.cos(a) * r, cy + math.sin(a) * r
            clear = min([math.hypot(c.x - x, c.y - y) - c.r for c in near] +
                        [math.hypot(sx - x, sy - y) - 0.5 for sx, sy in seats] + [9.0]) - clearance
            if clear > score:
                best, score = (x, y), clear
    return best


class Forge:
    reach = 2.6

    def __init__(self, game):
        self.game = game
        world = game.world
        camp = world.camp
        fx, fy, z = camp.fire_pos
        self.near_colliders = [c for cell in world.physics.grid.values() for c in cell
                               if abs(c.x - fx) < 10.0 and abs(c.y - fy) < 10.0]
        self.seats = [s[:2] for s in (getattr(camp, "log_seat", None), getattr(camp, "log_seat2", None)) if s]
        x, y = free_spot(self.near_colliders, self.seats, fx, fy, (4.6, 5.2, 5.8), clearance=0.8)
        self.pos = (x, y, z)
        self.root = world.root.attachNewNode("forge")
        self.root.setPos(x, y, z)
        # its front (-Y of the model) towards the camp fire
        self.heading = math.degrees(math.atan2(y - fy, x - fx)) - 90.0
        self.root.setH(self.heading)
        self.model = make_item(game.gfx, "forge", self.root)
        self.coals = make_item(game.gfx, "forge_coals", self.root)
        self.hot = make_item(game.gfx, "forge_coals_hot", self.root)
        self.hot.hide()
        c = Collider(x, y, 0.70, z - 0.2, z + TOP + 0.05, "prop")
        world.physics.add(c)
        self.near_colliders.append(c)
        bx, by, _ = self._at(0.95, 0.0, 0.0)
        self.bellows = Collider(bx, by, 0.36, z - 0.2, z + 0.85, "prop")
        world.physics.add(self.bellows)
        self.fuel = 0.0                 # seconds the coals still glow
        self.lit = False
        self.time = 0.0
        world.lights.append(self)

    # ------------------------------------------------------------------ where things are
    def _at(self, lx, ly, lz):
        x, y, z = self.pos
        h = math.radians(self.heading)
        return (x + lx * math.cos(h) - ly * math.sin(h), y + lx * math.sin(h) + ly * math.cos(h), z + lz)

    def coal_pos(self):
        return self._at(0.0, -0.06, TOP + 0.08)

    def near(self, x, y):
        return math.hypot(self.pos[0] - x, self.pos[1] - y) < FORGE["reach"]

    # ------------------------------------------------------------------ what the ranger does
    def focus(self):
        return self.coal_pos()

    def prompt(self, game):
        inv = game.player.inventory
        if self.lit:
            return "Smelt and forge (the coals glow %d min more)" % max(1, int(self.fuel / 60.0 + 0.5))
        return "Light the forge (%d charcoal)" % FORGE["charcoal"]

    def interact(self, game):
        p = game.player
        inv = p.inventory
        if self.lit:
            if inv.has("charcoal") and self.fuel < FORGE["burn"] * 0.5:
                inv.remove("charcoal", 1)
                self.fuel += FORGE["burn"] * 0.5
                game.message("You heap a lump of charcoal on the coals and work the bellows.")
                game.sound.play("ignite", 0.5, self.coal_pos())
            game.open_tab("craft")
            return
        if inv.count("charcoal") < FORGE["charcoal"]:
            game.message("The forge burns charcoal: you need %d. It is left in the ashes of a fire, and lies at the "
                         "old fire places." % FORGE["charcoal"])
            return
        if not (inv.has("firestriker") or (p.weapon == "flare" and p.flare_lit)):
            game.message("You need flint and steel (or a burning flare) to light the forge.")
            return
        inv.remove("charcoal", FORGE["charcoal"])
        self.light_up()
        game.message("The charcoal catches; you work the bellows and the coals glow white-hot.")

    def _show_hot(self, flag):
        if flag:
            self.hot.show()
            self.coals.hide()
        else:
            self.hot.hide()
            self.coals.show()

    def light_up(self):
        self.lit = True
        self._show_hot(True)
        self.fuel = FORGE["burn"]
        self.game.sound.play("ignite", 0.9, self.coal_pos())

    # ------------------------------------------------------------------ per frame
    def update(self, dt):
        self.time += dt
        if not self.lit:
            return
        self.fuel -= dt
        if self.fuel <= 0.0:
            self.lit = False
            self._show_hot(False)
            self.game.sound.play("sizzle", 0.3, self.coal_pos())
            if math.hypot(self.game.player.x - self.pos[0], self.game.player.y - self.pos[1]) < 15.0:
                self.game.message("The coals in the forge have gone grey.")
            return
        t = self.time
        fade = min(1.0, self.fuel / 30.0)               # (the last half minute the glow dies down)
        k = (0.85 + 0.15 * math.sin(t * 2.3) * math.sin(t * 3.7 + 1.0)) * fade
        self._show_hot(fade > 0.15)
        fx = self.game.effects
        rng = self.game.rng
        cx, cy, cz = self.coal_pos()
        fx.glow.spawn((cx, cy, cz + 0.02), (0.0, 0.0, 0.0), 0.30 * k, (1.0, 0.45, 0.10, 0.6), 0.06)
        if rng.random() < dt * 6.0 * fade:              # sparks from the coals
            fx.glow.spawn((cx + rng.gauss(0, 0.08), cy + rng.gauss(0, 0.06), cz),
                          (rng.gauss(0, 0.3), rng.gauss(0, 0.3), rng.uniform(0.8, 1.8)), rng.uniform(0.015, 0.03),
                          (1.0, 0.75, 0.30, 1.0), rng.uniform(0.4, 0.9), -1.5, 0.5)
        if rng.random() < dt * 3.0 * fade:              # smoke out of the chimney
            sx, sy, sz = self._at(0.0, 0.33, CHIMNEY + 0.05)
            g = 0.45 * (0.34 + 0.66 * fx.daylight)
            fx.soft.spawn((sx, sy, sz), (rng.gauss(0.0, 0.1), rng.gauss(0.0, 0.1), 0.6), 0.18, (g, g, g, 0.35),
                          rng.uniform(2.5, 4.0), -0.05, 0.4, 0.45)

    def shine(self, slot):
        k = FORGE["light"] * min(1.0, self.fuel / 30.0) * (0.9 + 0.1 * math.sin(self.time * 9.0))
        name = "u_plight" if slot == 1 else "u_plight2"
        x, y, z = self.coal_pos()
        gfx = self.game.gfx
        gfx.set_input(name + "_pos", LVecBase4f(x, y, z + 0.3, FORGE["light_radius"]))
        gfx.set_input(name + "_color", LVecBase3f(1.0 * k, 0.48 * k, 0.16 * k))

    # ------------------------------------------------------------------ saving
    def to_save(self):
        return round(self.fuel, 1) if self.lit else 0.0

    def from_save(self, fuel):
        self.fuel = float(fuel or 0.0)
        self.lit = self.fuel > 0.0
        self._show_hot(self.lit)
