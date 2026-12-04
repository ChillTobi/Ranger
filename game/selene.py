"""Selene, the witch in the western wood (the user's wish): a woman in her thirties with long black
curly hair, a dark violet dress, a black cloak, belt and boots, a red stone in gold at her throat
(models/selene.glb, made in Blender by
tools/models/people.py). She lives in a glade west of the lake (cfg.WITCH_POS), by a fire with a cauldron
over it, among candles on a stump and a flat stone.

She knows spells: for silver she heals the ranger (all his health, the poison out of his blood, his
wounds closed), or lays a hex on his weapons (harder blows for a while). And she brews potions, which she
sells; what is sold she brews again, one a few hours (SELENE in stats.py)."""
import math

from panda3d.core import BitMask32

from . import config as cfg
from .items import make_item
from .meshgen import Mesh, ellipsoid, tube
from .npc import Friend
from .personfile import read_static
from .stats import SELENE, TRADERS

VIOLET = (0.62, 0.30, 0.95)
BARK = (0.30, 0.22, 0.15, 1.0)
WOOD = (0.52, 0.40, 0.27, 1.0)
STONE = (0.46, 0.45, 0.43, 1.0)


# ====================================================================== the glade
class Glade:
    """What stands in her glade besides the fire: a stump with candles and her potions on it, a flat stone
    with candles, a log to sit on, bundles of herbs hanging from a pole."""

    def __init__(self, gfx, ter, parent):
        x0, y0 = cfg.WITCH_POS
        self.root = parent.attachNewNode("glade")
        self.root.setShader(gfx.shaders.get("object"))
        self.root.setTexture(gfx.tex.white)
        self.colliders = []
        from .vegetation import Collider
        m = Mesh()

        def ground(dx, dy):
            return ter.height(x0 + dx, y0 + dy)

        # the stump: candles and three bottles on it
        sx, sy = 2.3, 1.1
        sz = ground(sx, sy)
        top = sz + 0.52
        m.add_mesh(tube([(sx, sy, sz - 0.15), (sx, sy, top)], [0.30, 0.26], segs=12, cap_end=True, color=BARK))
        m.add_mesh(tube([(sx, sy, top - 0.005), (sx, sy, top + 0.002)], [0.245, 0.245], segs=12, cap_end=True, color=WOOD))
        self.colliders.append(Collider(x0 + sx, y0 + sy, 0.32, sz - 0.2, top, "prop"))
        # the flat stone
        fx, fy = -2.0, 1.7
        fz = ground(fx, fy)
        m.add_mesh(ellipsoid(0.42, 0.34, 0.16, 10, 6, STONE, (fx, fy, fz + 0.04)))
        self.colliders.append(Collider(x0 + fx, y0 + fy, 0.40, fz - 0.1, fz + 0.18, "prop"))
        # the log to sit on
        lx, ly = 0.2, -2.5
        lz = ground(lx, ly)
        m.add_mesh(tube([(lx - 0.9, ly, lz + 0.17), (lx + 0.9, ly + 0.15, lz + 0.17)], [0.17, 0.16], segs=10, cap_end=True,
                        color=BARK))
        # a pole on two forked sticks, with bundles of herbs hanging from it
        px, py = -1.4, -1.7
        pz = ground(px, py)
        for d in (-0.75, 0.75):
            m.add_mesh(tube([(px + d, py, pz - 0.1), (px + d, py, pz + 1.55)], [0.025, 0.02], segs=5, cap_end=True, color=WOOD))
        m.add_mesh(tube([(px - 0.85, py, pz + 1.52), (px + 0.85, py, pz + 1.52)], [0.022, 0.022], segs=5, cap_end=True,
                        color=WOOD))
        for i in range(5):
            hx = px - 0.55 + i * 0.275
            green = (0.30 + 0.05 * (i % 2), 0.38 - 0.04 * (i % 3), 0.20, 1.0)
            m.add_mesh(tube([(hx, py, pz + 1.50), (hx, py, pz + 1.40), (hx, py, pz + 1.18)], [0.012, 0.045, 0.06],
                            segs=6, cap_end=True, color=green))
        node = self.root.attachNewNode(m.to_node("glade"))
        node.setPos(x0, y0, 0.0)
        # the candles (Blender, tools/models/candles.py)
        for name, (dx, dy, dz) in (("candle_tall_lit", (sx - 0.10, sy + 0.08, top)), ("candle_medium_lit", (sx + 0.09, sy + 0.10, top)),
                                   ("candle_small_lit", (sx + 0.02, sy - 0.12, top)),
                                   ("candle_medium_lit", (fx - 0.12, fy + 0.05, fz + 0.19)),
                                   ("candle_small_lit", (fx + 0.15, fy - 0.06, fz + 0.18))):
            c = read_static("models/%s.glb" % name)
            if c is not None:
                cn = self.root.attachNewNode(c.to_node(name))
                cn.setPos(x0 + dx, y0 + dy, dz)
        # her potions on the stump
        for item, (dx, dy), h in (("potion", (sx - 0.13, sy - 0.10), 20.0), ("antidote", (sx + 0.14, sy - 0.04), 70.0),
                                  ("moon_draught", (sx - 0.02, sy + 0.16), 130.0)):
            b = make_item(gfx, item, self.root)
            b.setPos(x0 + dx, y0 + dy, top)
            b.setH(h)
        self.root.hide(BitMask32(cfg.MASK_REFLECT))
        self.seat = (x0 + lx, y0 + ly - 0.5)


def spell_motes(game, pos, colour=VIOLET, n=36, spread=0.45, rise=1.2):
    """A swirl of glowing motes about pos: the look of a spell."""
    fx = game.effects
    rng = fx.rng
    x, y, z = pos
    for i in range(n):
        a = rng.uniform(0.0, math.tau)
        r = spread * rng.uniform(0.3, 1.0)
        p = (x + math.cos(a) * r, y + math.sin(a) * r, z + rng.uniform(-0.2, 1.4))
        v = (-math.sin(a) * 0.9, math.cos(a) * 0.9, rng.uniform(0.3, rise))
        k = rng.uniform(0.7, 1.0)
        fx.glow.spawn(p, v, rng.uniform(0.04, 0.08), (colour[0] * k, colour[1] * k, colour[2], 0.55), rng.uniform(0.7, 1.4),
                      0.0, 1.2, -0.02)


# ====================================================================== Selene
class Selene(Friend):
    walk_speed = 1.05

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="witch", name="Selene", roam=3.2)
        self.cast_t = 0.0                   # seconds of the spell she is casting (her hands up, the motes)
        self.cast_on = None
        self.brew_at = None                 # the game hour at which she has brewed the next potion
        self.stir_t = self.rng.uniform(4.0, 9.0)

    # ------------------------------------------------------------------ her day
    def think(self, dt):
        game = self.game
        self._brew()
        fire = game.world.witch_fire                    # (her cauldron hangs over it: a new game takes pots down)
        if fire.pot is None and fire.lit:
            fire.hang_pot("camp")
        if self.cast_t > 0.0:
            self.cast_t -= dt
            b = self.body
            px, py, _pz = game.player.feet()
            self.face(px, py, dt, 260.0)
            self.settle(dt)
            b.action = "talk"
            b.action_t = (1.0 - self.cast_t / SELENE["cast"]) % 1.0
            if self.cast_t > SELENE["cast"] * 0.35:
                hx, hy, hz = self.x, self.y, self.z + 1.2
                fxs = game.effects
                for _ in range(2):
                    fxs.glow.spawn((hx + fxs.rng.uniform(-0.25, 0.25), hy + fxs.rng.uniform(-0.25, 0.25), hz + fxs.rng.uniform(0.0, 0.5)),
                                   (0.0, 0.0, 0.6), 0.05, (VIOLET[0], VIOLET[1], VIOLET[2], 0.5), 0.6, 0.0, 1.0)
            return
        super().think(dt)
        # (a wisp of violet over the cauldron now and then)
        self.stir_t -= dt
        if self.stir_t <= 0.0:
            self.stir_t = self.rng.uniform(1.5, 4.0)
            f = game.world.witch_fire
            if f.lit:
                x, y, z = f.pos
                spell_motes(game, (x, y, z + 0.55), n=4, spread=0.12, rise=0.7)

    def _brew(self):
        """What has been sold she brews again: one potion every so many hours."""
        game = self.game
        now = game.world.sky.total_hours()
        stock = game.stock.setdefault("selene", [])
        want = {i: c for i, c, _p in TRADERS["selene"]["stock"]}
        have = {}
        for i, c in stock:
            have[i] = have.get(i, 0) + c
        short = [i for i, c in want.items() if have.get(i, 0) < c]
        if not short:
            self.brew_at = None
            return
        if self.brew_at is None:
            self.brew_at = now + SELENE["brew_hours"]
            return
        if now >= self.brew_at:
            item = short[0]
            for row in stock:
                if row[0] == item:
                    row[1] += 1
                    break
            else:
                stock.append([item, 1])
            self.brew_at = now + SELENE["brew_hours"] if len(short) > 1 or have.get(item, 0) + 1 < want[item] else None

    # ------------------------------------------------------------------ spells
    def _cast(self, what):
        game = self.game
        p = game.player
        self.cast_t = SELENE["cast"]
        px, py, pz = p.feet()
        spell_motes(game, (px, py, pz), (0.55, 0.95, 0.60) if what == "heal" else (0.95, 0.30, 0.55))
        game.sound.play("spell", 1.0, (self.x, self.y, self.z + 1.4), pitch=1.0 if what == "heal" else 0.8)

    def _pay(self, price):
        inv = self.game.player.inventory
        if inv.count("coin") < price:
            return False
        inv.remove("coin", price)
        self.game.player.pack_changed()
        return True

    # ------------------------------------------------------------------ talk
    def dialogue(self, game):
        f = game.flags
        if not f.get("selene_met"):
            f["selene_met"] = True
            return ("A woman stands at the cauldron, stirring, and does not look up at once. Black curls fall over "
                    "her black cloak; a red stone set in gold glints at her throat, and her dress is the violet of dusk. \"A ranger, this deep in the wood. Few find "
                    "their way to my fire, and fewer come back.\" She smiles a little. \"I am Selene. I mend what is "
                    "torn, I put a little fire into the arms of those who fight, and I brew. Sit, if you like. The "
                    "wolves keep away from here.\"", self._options(game))
        return self.menu(game, self._greeting())

    def _greeting(self):
        lines = ("\"Back again, ranger? The cauldron has not cooled since you left.\"",
                 "\"The candles told me someone was coming.\" She wipes her hands on a cloth.",
                 "\"Mind the smoke: it is not all wood smoke.\"",
                 "\"What is it you need: mending, a hex, or something in a bottle?\"")
        self.greeted = (getattr(self, "greeted", -1) + 1) % len(lines)
        return lines[self.greeted]

    def menu(self, game, text):
        return text, self._options(game)

    def _options(self, game):
        p = game.player
        heal, hex_ = SELENE["heal_price"], SELENE["hex_price"]
        opts = []

        def mend():
            if p.health >= cfg.MAX_HEALTH - 0.5 and not p.poison and not p.bleeding:
                return self.menu(game, "She looks you over, from the boots up. \"There is nothing to mend. Come back "
                                       "when something has bitten you.\"")
            if not self._pay(heal):
                return self.menu(game, "\"Mending costs %d silver, ranger. Even a witch has to eat.\"" % heal)
            p.health = cfg.MAX_HEALTH
            p.poison = None
            p.bleeding = []
            p.healing = []
            self._cast("heal")
            game.flags["selene_healed"] = True
            game.message("Selene heals you: your wounds close and the poison leaves your blood.")
            return self.menu(game, "She lays two cold fingers on your brow and speaks a word you do not catch. Warmth "
                                   "runs down through you like water, and the ache goes out of every wound. \"There. "
                                   "Whole again.\"")
        opts.append(("Heal me.  (%d silver)" % heal, mend))

        def curse():
            if not self._pay(hex_):
                return self.menu(game, "\"A hex costs %d silver. Blood magic is not cheap.\"" % hex_)
            factor, lasts = SELENE["hex"]
            p.buffs["attack"] = [factor, lasts]
            self._cast("hex")
            game.message("Selene lays a hex on your weapons: harder blows for %d minutes." % round(lasts / 60.0))
            return self.menu(game, "She draws a sign in the air over your weapons with a sooty finger; for a moment it "
                                   "hangs there, burning violet, then sinks into the wood and the steel. \"Whatever you "
                                   "strike now will feel it the more. It wears off by and by.\"")
        opts.append(("Lay a hex on my weapons.  (%d silver)" % hex_, curse))

        def trade():
            game.pending_trade = "selene"
            return None
        opts.append(("Show me your potions.", trade))

        def who():
            return self.menu(game, "\"Who am I? A woman who did not want to live in a village where they count your "
                                   "candles and ask whom you burn them for.\" She laughs, low. \"I learned the herbs "
                                   "from my mother and the rest from the dark. The draughts are honest: the red one "
                                   "heals, the green one draws poison, the blue ones are moonshine work and dear. What "
                                   "you buy, I brew again.\"")
        opts.append(("Who are you?", who))
        opts.append(("Farewell.", None))
        return opts


def spawn(creatures):
    """Selene, by her fire (after the others: they keep their ids)."""
    game = creatures.game
    x0, y0 = cfg.WITCH_POS
    x, y = x0 + 1.5, y0 - 1.0
    creatures.add(Selene(game, "selene", x, y, 200.0))
