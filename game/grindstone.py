"""The grindstone at the camp (the user's wish, 2026-12-07): a wheel of sandstone on an oak frame, with a
crank and a trough of water under it, beside the forge. Press the use key at it and the ranger turns it and
holds his blades to it: the knife and the axe come away razor-sharp (above "keen": they strike harder, see
GRIND in stats.py) and their fine edge wears only half as fast while it lasts; the points of the throwing
spears are set right too. The wheel turns and sparks fly while he grinds. The models are made in Blender by
tools/models/smithy.py."""
import math

from .items import make_item
from .stats import GRIND
from .vegetation import Collider

WHEEL_Z = 0.86
WHEEL_R = 0.32


class Grindstone:
    reach = 2.4

    def __init__(self, game):
        self.game = game
        world = game.world
        forge = game.forge
        # before the forge at its right, beyond the bellows
        x, y, z = forge._at(1.30, -1.25, 0.0)
        self.pos = (x, y, z)
        self.heading = forge.heading + 90.0             # (its axle towards the forge's front)
        self.root = world.root.attachNewNode("grindstone")
        self.root.setPos(x, y, z)
        self.root.setH(self.heading)
        self.frame = make_item(game.gfx, "grindstone", self.root)
        self.wheel = make_item(game.gfx, "grindstone_wheel", self.root)
        self.wheel.setPos(0.0, 0.0, WHEEL_Z)
        self.angle = 0.0
        self.turning = 0.0              # seconds of grinding still to go
        self.ground = False             # (the blades are given their edge halfway through)
        world.physics.add(Collider(x, y, 0.38, z - 0.2, z + WHEEL_Z + WHEEL_R, "prop"))

    def focus(self):
        x, y, z = self.pos
        return x, y, z + WHEEL_Z

    def prompt(self, game):
        if self.turning > 0.0:
            return None
        return "Grind your blades on the grindstone"

    def interact(self, game):
        p = game.player
        if self.turning > 0.0:
            return
        if not any(p.inventory.has(w) for w in p.edge) and not any(p.inventory.has(i) for i in
                                                                   ("javelin_worn", "javelin_dull")):
            game.message("You have no blade to grind.")
            return
        if all(p.edge[w] >= GRIND["edge"] - 0.01 for w in p.edge if p.inventory.has(w)) and \
                not any(p.inventory.has(i) for i in ("javelin_worn", "javelin_dull")):
            game.message("Your blades are razor-sharp already.")
            return
        self.turning = GRIND["seconds"]
        self.ground = False
        game.message("You turn the crank and the wet wheel starts to hum...")

    def update(self, dt):
        if self.turning <= 0.0:
            return
        game = self.game
        self.turning -= dt
        speed = 520.0 * min(1.0, (GRIND["seconds"] - self.turning) / 0.4, max(self.turning, 0.0) / 0.4 + 0.2)
        self.angle = (self.angle + speed * dt) % 360.0
        self.wheel.setP(self.angle)
        rng = game.rng
        # where the blade meets the stone: the top of the wheel, on the side the ranger stands
        h = math.radians(self.heading)
        x, y, z = self.pos
        tip = (x, y, z + WHEEL_Z + WHEEL_R)
        if not self.ground and self.turning < GRIND["seconds"] * 0.5:
            self.ground = True
            game.player.grind()
        if self.turning > 0.3 and rng.random() < dt * 40.0:
            ax, ay = math.cos(h), math.sin(h)               # (sparks fly off along the turn, away from him)
            game.effects.glow.spawn(tip, (rng.gauss(0, 0.4) + ax * rng.uniform(-0.3, 0.3),
                                          rng.gauss(0, 0.4) + ay * rng.uniform(-0.3, 0.3), rng.uniform(0.5, 1.6)),
                                    rng.uniform(0.010, 0.020), (1.0, 0.80, 0.40, 1.0), rng.uniform(0.2, 0.5), -6.0, 0.3)
        if self.turning > 0.3 and rng.random() < dt * 5.0:
            game.sound.play("whet", 0.7, tip, rng.uniform(0.75, 0.95))
