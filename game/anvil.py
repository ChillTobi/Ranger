"""The anvil at the camp (the user's wish, 2026-12-07): an anvil on an oak stump a few steps from the camp
fire, within reach of it. With a hammer in the pack, a cast iron bar is forged on it, hot from the fire:
into bodkin arrowheads or iron wire (stats.RECIPES, which need "anvil" and "hammer"). The model is made in
Blender by tools/models/smithy.py."""
import math

from . import config as cfg
from .items import make_item
from .vegetation import Collider

FACE = 0.74             # the height of its face above the ground
REACH = 2.6             # how near the ranger must stand to work at it


class Anvil:
    reach = 2.4

    def __init__(self, game):
        self.game = game
        world = game.world
        camp = world.camp
        fx, fy, z = camp.fire_pos
        # a free place a little more than two steps from the fire, clear of the log, the stump, the tents,
        # the barrel, the crate, the chest and the seats round the fire
        near = [c for cell in world.physics.grid.values() for c in cell
                if abs(c.x - fx) < 8.0 and abs(c.y - fy) < 8.0]
        seats = [s[:2] for s in (getattr(camp, "log_seat", None), getattr(camp, "log_seat2", None)) if s]
        best, score = None, -1e9
        for k in range(48):
            a = math.tau * k / 48
            for r in (2.3, 2.6):
                x, y = fx + math.cos(a) * r, fy + math.sin(a) * r
                clear = min([math.hypot(c.x - x, c.y - y) - c.r for c in near] +
                            [math.hypot(sx - x, sy - y) - 0.5 for sx, sy in seats] + [9.0])
                if clear > score:
                    best, score = (x, y), clear
        x, y = best
        self.pos = (x, y, z)
        self.node = make_item(game.gfx, "anvil", world.root)
        self.node.setPos(x, y, z)
        # the horn along the fire's side, the heel towards it
        self.node.setH(math.degrees(math.atan2(fy - y, fx - x)) + 90.0)
        world.physics.add(Collider(x, y, 0.36, z - 0.2, z + FACE, "prop"))

    def near(self, x, y):
        return math.hypot(self.pos[0] - x, self.pos[1] - y) < REACH

    def focus(self):
        x, y, z = self.pos
        return x, y, z + FACE

    def prompt(self, game):
        return "Forge at the anvil" if game.player.inventory.has("hammer") else "Anvil (you need a hammer to forge)"

    def interact(self, game):
        if not game.player.inventory.has("hammer"):
            game.message("Without a hammer the anvil is of no use. Garrick sells one, and there is one in your chest.")
            return
        game.message("Forge a cast iron bar here, hot from the fire: bodkin arrowheads or iron wire.")
        game.open_tab("craft")
