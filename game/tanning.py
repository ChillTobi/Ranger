"""The tanning pit behind the first tent (the user's wish). Lilly teaches how it is done; then the ranger
may lay up to TANNING["hides"] hides into it, with TANNING["water"] drinks of water from his bottle and
TANNING["acorns"] acorns: the pit opens like a trade, the pack beside it (tradeui.py, mode "pit"). After TANNING["hours"] hours of the game's day the leather can be taken out:
so many pieces from each kind of hide, summed up. What lies in the pit is kept in game.flags["tanning"]
({"hides": {item: count}, "ready": the hour of the game when it is done}), so it is saved with the game."""
import math

from .mathutil import mat_chain, mat_rot_z, mat_translate
from .meshgen import Mesh, box
from .stats import ITEMS, TANNING


def leather_for(hides):
    return sum(TANNING["leather"].get(k, 0) * n for k, n in hides.items())


class TanningPit:
    reach = 2.9

    def __init__(self, game):
        self.game = game
        camp = game.world.camp
        x, y, z = camp.pit_pos
        self.pos = (x, y, z + 0.30)
        self.check_t = 0.0
        # the hides in the brown water while they soak: a dark, wrinkled heap
        m = Mesh()
        for k, (dx, dy, w, l, turn) in enumerate(((-0.25, 0.05, 0.75, 0.55, 12.0), (0.28, -0.08, 0.62, 0.50, -20.0),
                                                   (0.02, 0.22, 0.55, 0.42, 40.0))):
            piece = box(w, l, 0.03, (0.0, 0.0, 0.0), (0.30 + 0.03 * k, 0.20, 0.12, 1.0))
            piece.transform(mat_chain(mat_translate(dx, dy, 0.205 + 0.008 * k), mat_rot_z(turn)))
            m.add_mesh(piece)
        self.soak = game.world.root.attachNewNode(m.to_node("tanning_hides"))
        self.soak.setShader(game.gfx.shaders.get("object"))
        self.soak.setTexture(game.gfx.tex.white)
        self.soak.setPos(x, y, z)
        self.refresh()

    # ------------------------------------------------------------------ state
    def held(self):
        """What lies in the pit, or None."""
        t = self.game.flags.get("tanning")
        return t if isinstance(t, dict) and t.get("hides") else None

    def hours_left(self):
        t = self.held()
        return 0.0 if t is None else max(0.0, float(t["ready"]) - self.game.world.sky.total_hours())

    def refresh(self):
        if self.held() is None:
            self.soak.hide()
        else:
            self.soak.show()

    def update(self, dt):
        self.check_t -= dt
        if self.check_t <= 0.0:
            self.check_t = 1.0
            self.refresh()

    # ------------------------------------------------------------------ the ranger at the pit
    def focus(self):
        return self.pos

    def prompt(self, game):
        t = self.held()
        if t is None:
            return "Lay hides in the tanning pit" if game.flags.get("tan_told") else "Look at the tanning pit"
        left = self.hours_left()
        if left > 0.0:
            h = int(math.ceil(left))
            return "Hides in the tanning pit (ready in %d hour%s)" % (h, "" if h == 1 else "s")
        n = leather_for(t["hides"])
        return "Take the leather out of the pit (%d piece%s)" % (n, "" if n == 1 else "s")

    def interact(self, game):
        t = self.held()
        if t is None:
            if not game.flags.get("tan_told"):
                game.message("A pit of brown, bitter water, a paddle against its rim. Lilly tans her hides in it: "
                             "ask her how it is done.")
                return
            game._open_exchange("pit", "Tanning pit", [], self.laid)
            return
        left = self.hours_left()
        if left > 0.0:
            h = int(math.ceil(left))
            game.message("The hides need another %d hour%s in the pit." % (h, "" if h == 1 else "s"))
            return
        n = leather_for(t["hides"])
        game.flags["tanning"] = None
        game.flags["leather_made"] = True
        game.give("leather", n)
        game.sound.play("pickup", 1.0)
        self.refresh()

    def laid(self, theirs):
        """The window's Accept: what went across lies in the pit now; the water comes from the bottle."""
        game = self.game
        hides = {i: c for i, c in theirs if i in TANNING["leather"]}
        game.player.bottle -= TANNING["water"]
        game.flags["tanning"] = {"hides": hides, "ready": round(game.world.sky.total_hours() + TANNING["hours"], 2)}
        self.refresh()
        game.sound.play("splash", 0.6, self.pos)
        n = leather_for(hides)
        game.message("You pour the water in, crumble the acorns into it and push the hides under. In two days "
                      "they are leather: %d piece%s." % (n, "" if n == 1 else "s"))


assert all(k in ITEMS for k in TANNING["leather"]), "a hide in TANNING that is not an item"
