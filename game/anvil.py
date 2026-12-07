"""The anvil at the camp (the user's wish, 2026-12-07): an anvil on an oak stump beside the forge. With a
hammer in the pack, a cast iron bar is forged on it, hot from the lit forge: into bodkin arrowheads or iron
wire (stats.RECIPES, which need "forge", "anvil" and "hammer"). The model is made in
Blender by tools/models/smithy.py."""
import math

from .items import make_item
from .vegetation import Collider

FACE = 0.74             # the height of its face above the ground
REACH = 2.6             # how near the ranger must stand to work at it


class Anvil:
    reach = 2.4

    def __init__(self, game):
        self.game = game
        world = game.world
        # before the forge at its left, where the smith stands (the bellows are on its right)
        x, y, z = game.forge._at(-1.05, -0.95, 0.0)
        self.pos = (x, y, z)
        self.node = make_item(game.gfx, "anvil", world.root)
        self.node.setPos(x, y, z)
        # its horn pointing the way the forge looks
        self.node.setH(game.forge.heading + 90.0)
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
        if not game.forge.lit:
            game.message("Light the forge first: a cast iron bar must be hot to be forged.")
        else:
            game.message("Forge a cast iron bar here, hot from the forge: bodkin arrowheads or iron wire.")
        game.open_tab("craft")
