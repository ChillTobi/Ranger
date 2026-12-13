"""Arrows in flight: gravity, hits on creatures and the world, sticking where they land."""
import math

from panda3d.core import LPoint3f, LQuaternionf, LVector3f

from . import config as cfg
from .items import ARROW_LENGTH, BOMB_FUSE, FIREBOMB_RAG, make_item
from .mathutil import heading_vec
from .stats import ARROW_KEEP, BLOOD, BLUNT, BODKIN, BOMB, CRIT, CROSSBOW, FIRE_ARROW, MUSKET, KNOCK, NOISE, SKIP, SLING, SNEAK_HIT, STICK, STONE, spear_after

GRAVITY = 9.81


class Arrow:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "node", "owner", "damage", "age", "origin", "passed", "fire",
                 "kind", "item", "spin", "grav", "sling", "skips")


class Bomb:
    """A thrown bomb: it flies, bounces, rolls, and bursts when its fuse has burnt down."""
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "node", "owner", "origin", "fuse", "rolling", "turn", "spark",
                 "kind")


BOMB_R = 0.055          # (the pot's radius: it rests on the ground this high)


class Projectiles:
    def __init__(self, game):
        self.game = game
        self.root = game.gfx.render.attachNewNode("projectiles")
        self.flying = []
        self.bombs = []

    def clear(self):
        for a in self.flying:
            a.node.removeNode()
        self.flying = []
        for b in self.bombs:
            b.node.removeNode()
        self.bombs = []

    # ------------------------------------------------------------------ the bomb
    def throw_bomb(self, origin, direction, speed, owner, kind="bomb"):
        """A bomb leaves the hand, its fuse burning: it bursts BOMB["fuse"] seconds from now. An incendiary
        bomb (kind "firebomb") has no fuse: it shatters where it strikes (see _shatter)."""
        dx, dy, dz = direction
        ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        b = Bomb()
        b.x, b.y, b.z = origin
        b.vx, b.vy, b.vz = dx / ln * speed, dy / ln * speed, dz / ln * speed
        b.owner = owner
        b.origin = tuple(origin)
        b.fuse = BOMB["fuse"] if kind == "bomb" else 20.0
        b.kind = kind
        b.rolling = False
        b.turn = LQuaternionf()
        b.spark = 0.0
        b.node = make_item(self.game.gfx, kind, self.root)
        b.node.setPos(b.x, b.y, b.z)
        self.bombs.append(b)
        return b

    def _bomb_turn(self, b, dist, spin=1.0):
        """It turns as it rolls (or tumbles as it flies) about the axis across its way."""
        hx, hy = b.vx, b.vy
        hl = math.hypot(hx, hy)
        if hl < 1e-4 or dist <= 0.0:
            return
        q = LQuaternionf()
        q.setFromAxisAngle(math.degrees(dist / BOMB_R) * spin, LVector3f(hy / hl, -hx / hl, 0.0))
        b.turn = b.turn * q
        b.turn.normalize()

    def _ground_normal(self, x, y, z):
        phys = self.game.world.physics
        e = 0.25
        h0 = phys.ground(x, y, z + 0.4)
        hx = phys.ground(x + e, y, z + 0.4) - h0
        hy = phys.ground(x, y + e, z + 0.4) - h0
        nx, ny, nz = -hx / e, -hy / e, 1.0
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        return h0, (nx / ln, ny / ln, nz / ln)

    def _update_bombs(self, dt):
        game = self.game
        phys = game.world.physics
        water = cfg.WATER_LEVEL
        for b in list(self.bombs):
            b.fuse -= dt
            if b.rolling:
                self._roll(b, dt)
            else:
                speed = math.sqrt(b.vx * b.vx + b.vy * b.vy + b.vz * b.vz)
                steps = max(1, int(speed * dt / 0.3) + 1)
                sdt = dt / steps
                for _ in range(steps):
                    b.vz -= GRAVITY * BOMB["fall"] * sdt
                    x1, y1, z1 = b.x + b.vx * sdt, b.y + b.vy * sdt, b.z + b.vz * sdt
                    hit = phys.segment_hit((b.x, b.y, b.z), (x1, y1, z1 - BOMB_R))
                    gz, n = self._ground_normal(x1, y1, z1)
                    if hit is not None and hit[1] == "water" or (z1 < water and game.world.terrain.height(x1, y1) < water - 0.05):
                        self._bomb_drowns(b, (x1, y1, water))
                        break
                    if b.kind == "firebomb":
                        # it shatters on whatever it strikes first: someone, a wall, the ground
                        c = self._pot_strikes(b, (x1, y1, z1))
                        if c is not None:
                            self._shatter(b, (c.x, c.y, min(max(z1, c.z + 0.3), c.z + 1.6)), "creature", c)
                            break
                        if hit is not None and hit[1] != "ground":
                            t = hit[0]
                            at = (b.x + (x1 - b.x) * t, b.y + (y1 - b.y) * t, b.z + (z1 - b.z) * t)
                            self._shatter(b, at, "wall", None)
                            break
                        if z1 - BOMB_R <= gz or hit is not None:
                            self._shatter(b, (x1, y1, gz), "ground", None)
                            break
                    if z1 - BOMB_R <= gz:
                        # the ground: it bounces, less each time, and then rolls
                        vn = b.vx * n[0] + b.vy * n[1] + b.vz * n[2]
                        if vn < 0.0:
                            tx, ty, tz = b.vx - vn * n[0], b.vy - vn * n[1], b.vz - vn * n[2]
                            keep, up = BOMB["bounce"]
                            b.vx = tx * keep - vn * up * n[0]
                            b.vy = ty * keep - vn * up * n[1]
                            b.vz = tz * keep - vn * up * n[2]
                            if -vn > 2.0:
                                game.sound.play("hit_ground", min(1.0, -vn / 8.0), (x1, y1, gz), 0.8)
                                game.effects.burst("dust", (x1, y1, gz + 0.02), n, 0.8)
                            if -vn * up < 1.2:
                                b.rolling = True
                        b.x, b.y, b.z = x1, y1, gz + BOMB_R
                        if b.rolling:
                            break
                        continue
                    if hit is not None and hit[1] != "ground":
                        # a trunk, a rock or a wall: it bounces back off it
                        t = hit[0]
                        b.x, b.y, b.z = b.x + (x1 - b.x) * t * 0.9, b.y + (y1 - b.y) * t * 0.9, b.z + (z1 - b.z) * t * 0.9
                        b.vx, b.vy, b.vz = -b.vx * 0.35, -b.vy * 0.35, b.vz * 0.5
                        game.sound.play("hit_stone" if hit[1] in ("rock", "stone") else "hit_wood", 0.6, (b.x, b.y, b.z), 1.3)
                        continue
                    self._bomb_turn(b, math.sqrt((x1 - b.x) ** 2 + (y1 - b.y) ** 2) * 0.5, 0.6)
                    b.x, b.y, b.z = x1, y1, z1
            if b not in self.bombs:
                continue
            b.node.setPos(b.x, b.y, b.z)
            b.node.setQuat(b.turn)
            # the burning fuse spits sparks (the rag of an incendiary bomb burns with a flame)
            tip = b.node.getMat(game.render).xformPoint(LPoint3f(*(BOMB_FUSE if b.kind == "bomb" else FIREBOMB_RAG)))
            if b.kind == "firebomb":
                for _ in range(2):
                    fx_ = game.effects
                    fx_.glow.spawn((tip[0], tip[1], tip[2]), (game.rng.gauss(0.0, 0.3), game.rng.gauss(0.0, 0.3), 0.8),
                                   game.rng.uniform(0.05, 0.09), (1.0, 0.55, 0.15, 0.9), 0.18, -0.5, 0.5, -0.1)
            fx = game.effects
            fx.glow.spawn((tip[0], tip[1], tip[2]), (0.0, 0.0, 0.0), 0.06, (1.0, 0.6, 0.2, 0.8), max(dt, 0.001) * 1.5)
            b.spark -= dt
            while b.spark <= 0.0:
                b.spark += 0.03
                fx.glow.spawn((tip[0], tip[1], tip[2]),
                              (game.rng.gauss(0.0, 0.8), game.rng.gauss(0.0, 0.8), game.rng.uniform(0.3, 1.6)),
                              game.rng.uniform(0.006, 0.012), (1.0, 0.82, 0.40, 1.0), game.rng.uniform(0.15, 0.35), 3.0, 0.8)
            if game.rng.random() < dt * 3.0:
                fx.soft.spawn((tip[0], tip[1], tip[2] + 0.02), (0.0, 0.0, 0.25), 0.03, (0.6, 0.6, 0.6, 0.3), 0.8, -0.05, 0.5, 0.1)
            if b.fuse <= 0.0:
                self.bombs.remove(b)
                b.node.removeNode()
                self.explode(b, (b.x, b.y, b.z))

    def _roll(self, b, dt):
        """On the ground: it rolls down the slope, slows and stops; a trunk or a rock turns it back."""
        game = self.game
        phys = game.world.physics
        gz, n = self._ground_normal(b.x, b.y, b.z)
        # down the slope it goes faster, the ground slows it
        b.vx += GRAVITY * n[0] * dt
        b.vy += GRAVITY * n[1] * dt
        sp = math.hypot(b.vx, b.vy)
        if sp > 1e-4:
            k = max(0.0, sp - BOMB["roll"] * dt) / sp
            b.vx *= k
            b.vy *= k
            if sp < 0.12 and n[2] > 0.97:
                b.vx = b.vy = 0.0
        x1, y1 = b.x + b.vx * dt, b.y + b.vy * dt
        hit = phys.segment_hit((b.x, b.y, b.z + 0.02), (x1, y1, b.z + 0.02))
        if hit is not None and hit[1] not in ("ground", "water"):
            b.vx, b.vy = -b.vx * 0.4, -b.vy * 0.4
            return
        if game.world.terrain.height(x1, y1) < cfg.WATER_LEVEL - 0.05:
            self._bomb_drowns(b, (x1, y1, cfg.WATER_LEVEL))
            return
        self._bomb_turn(b, math.hypot(x1 - b.x, y1 - b.y))
        b.x, b.y = x1, y1
        b.z = phys.ground(x1, y1, b.z + 0.4) + BOMB_R
        b.vz = 0.0

    def _pot_strikes(self, b, to):
        """Does the incendiary bomb on its way from where it is to `to` strike a creature? (Not its thrower.)"""
        game = self.game
        dx, dy, dz = to[0] - b.x, to[1] - b.y, to[2] - b.z
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        if ln < 1e-6:
            return None
        d = (dx / ln, dy / ln, dz / ln)
        best, best_t = None, 1e9
        for c in game.creatures.all:
            if c.removed or not c.alive or c is b.owner:
                continue
            if abs(c.x - b.x) > ln + 3.0 or abs(c.y - b.y) > ln + 3.0:
                continue
            h = c.ray_hit((b.x, b.y, b.z), d, ln + BOMB_R, BOMB_R)
            if h is not None and h[0] < best_t:
                best, best_t = c, h[0]
        return best

    def _shatter(self, b, pos, where, target):
        """The incendiary bomb shatters: glass, a whoosh, and the oil burns (firepools.py)."""
        game = self.game
        if b in self.bombs:
            self.bombs.remove(b)
        b.node.removeNode()
        game.sound.play("glass_break", 1.0, pos)
        game.sound.play("ignite", 1.0, pos)
        fx = game.effects
        fx.burst("spark", pos, (0.0, 0.0, 1.0), 1.4)
        for _ in range(8):
            fx.glow.spawn(pos, (game.rng.gauss(0.0, 2.0), game.rng.gauss(0.0, 2.0), game.rng.uniform(0.5, 2.5)),
                          game.rng.uniform(0.15, 0.3), (1.0, 0.6, 0.2, 0.9), game.rng.uniform(0.2, 0.4), -0.5, 2.0, 0.4)
        oil = game.fires_oil
        if where == "creature":
            oil.ignite(target, b.owner, b.origin, direct=True)
            if b.owner is game.player and not target.spared:
                game.on_player_hit(target, not target.alive, None)
            oil.ground((target.x, target.y, target.z), b.owner, r=1.0)        # (what runs off it burns at its feet)
        elif where == "wall":
            oil.wall(pos, (b.vx, b.vy, b.vz), b.owner)
        else:
            oil.ground(pos, b.owner)
        game.creatures.hear_noise(pos[0], pos[1], pos[2], 30.0)

    def _bomb_drowns(self, b, pos):
        """Into the water: the fuse goes out with a hiss, and it sinks."""
        game = self.game
        if b in self.bombs:
            self.bombs.remove(b)
        b.node.removeNode()
        game.effects.burst("splash", pos, (0.0, 0.0, 1.0), 0.8)
        game.sound.play("splash", 0.6, pos, 1.2)
        game.sound.play("sizzle", 0.6, pos, 1.4)
        if b.owner is game.player:
            game.message("The bomb falls into the water and the fuse goes out." if b.kind == "bomb" else
                         "The bottle falls into the water and the rag goes out.")

    def explode(self, b, pos):
        """The bomb bursts: it wounds all within BOMB["radius"] (less the further off, and less behind a
        trunk or a rock), the ranger too; the beasts far around flee, people hear it."""
        game = self.game
        x, y, z = pos
        game.effects.explosion(pos)
        game.sound.play("blast", 1.0, pos)
        gz, n = self._ground_normal(x, y, z)
        if z - gz < 0.6:
            game.effects.stains.add((x, y, gz), n, 0.9, (0.07, 0.06, 0.05, 0.85))      # the ground scorched
        phys = game.world.physics
        R = BOMB["radius"]
        by_player = b.owner is game.player

        def harm(d, at):
            if d >= R:
                return 0.0
            f = 1.0 - (1.0 - BOMB["edge"]) * (d / R)
            if not phys.line_of_sight((x, y, z + 0.3), at):
                f *= 0.4                                    # behind cover
            return BOMB["damage"] * f

        for c in list(game.creatures.all):
            if c.removed or not c.alive or c.spared:
                continue
            cz = c.z + 0.6
            d = max(0.0, math.sqrt((c.x - x) ** 2 + (c.y - y) ** 2 + (cz - z) ** 2) - c.radius)
            dmg = harm(d, (c.x, c.y, cz))
            if dmg <= 0.0:
                continue
            killed = c.take_damage(dmg, b.owner, b.origin, "blast", "body")
            game.effects.burst("blood", (c.x, c.y, cz), (c.x - x, c.y - y, 0.5), 1.0)
            if by_player:
                game.on_player_hit(c, killed, "deadly" if killed else None)
        p = game.player
        if p.alive:
            pz = p.z + 0.9
            d = math.sqrt((p.x - x) ** 2 + (p.y - y) ** 2 + (pz - z) ** 2)
            dmg = harm(max(0.0, d - 0.3), (p.x, p.y, pz))
            if dmg > 0.0:
                p.take_hit(dmg, b.owner if b.owner is not p else None, kind="blast")
                if not p.alive and by_player:
                    game.message("You were too close to your own bomb.")
            far = max(0.0, 1.0 - d / 40.0)
            p.shake = max(p.shake, min(1.0, far * 1.2))     # the blast is felt
        game.creatures.alarm_animals(x, y, BOMB["fear"], x, y, None, fire=True)
        game.creatures.hear_noise(x, y, z, BOMB["noise"])

    def shoot(self, origin, direction, speed, damage, owner, fire=False, kind=None):
        """origin: where the arrow head starts; direction need not be normalised. A fire arrow burns; a blunt
        arrow (kind) drops sooner and does what something blunt does (see blunt)."""
        dx, dy, dz = direction
        ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        a = Arrow()
        a.x, a.y, a.z = origin
        a.vx = dx / ln * speed
        a.vy = dy / ln * speed
        a.vz = dz / ln * speed
        a.owner = owner
        a.damage = damage
        a.age = 0.0
        a.origin = tuple(origin)
        a.passed = owner is self.game.player       # only arrows shot at the ranger whistle past
        a.fire = fire
        a.kind = "fire_arrow" if fire else (kind or "arrow")
        a.item = None
        a.spin = 0.0
        a.grav = BLUNT["fall"] if a.kind == "blunt_arrow" else (CROSSBOW["fall"] if a.kind == "bolt" else
                                                                (MUSKET["fall"] if a.kind == "musket_ball" else 1.0))
        a.node = make_item(self.game.gfx, a.kind, self.root)
        if fire:
            a.damage += FIRE_ARROW["damage"]
        if a.kind == "bodkin":
            a.damage *= BODKIN["damage"]
        self._orient(a)
        self.flying.append(a)
        contest = getattr(self.game, "contest", None)
        if contest is not None and contest.on:
            contest.shot(a)
        return a

    def throw_stick(self, origin, direction, speed, owner, item, bound):
        """A rabbit stick, thrown: it spins flat as it flies. `item`: what it is when it has landed (one
        throw less in it); None if this throw breaks it."""
        dx, dy, dz = direction
        ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        a = Arrow()
        a.x, a.y, a.z = origin
        a.vx, a.vy, a.vz = dx / ln * speed, dy / ln * speed, dz / ln * speed
        a.owner = owner
        a.damage = STICK["dmg_people"]
        a.age = 0.0
        a.origin = tuple(origin)
        a.passed = True
        a.fire = False
        a.kind = "stick"
        a.item = item
        a.spin = 0.0
        a.grav = STICK["fall"]
        a.node = self.root.attachNewNode("thrown_stick")
        model = make_item(self.game.gfx, "hide_stick" if bound else "rabbit_stick", a.node)
        model.setPos(-0.018, -0.20, 0.0)           # (it turns about its middle)
        self._spin(a, 0.0)
        self.flying.append(a)
        return a

    def throw_stone(self, origin, direction, speed, owner, sling=False):
        """A stone, thrown: it tumbles as it flies and falls as a stone falls. sling: loosed from a sling,
        it strikes harder (SLING)."""
        dx, dy, dz = direction
        ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
        a = Arrow()
        a.x, a.y, a.z = origin
        a.vx, a.vy, a.vz = dx / ln * speed, dy / ln * speed, dz / ln * speed
        a.owner = owner
        a.sling = sling
        a.damage = (SLING if sling else STONE)["dmg_people"]
        a.age = 0.0
        a.origin = tuple(origin)
        a.passed = True
        a.fire = False
        a.kind = "stone"
        a.item = "stone"
        a.spin = 0.0
        a.grav = STONE["fall"]
        a.skips = 0                     # how many times it has skipped off the water (SKIP)
        a.node = self.root.attachNewNode("thrown_stone")
        make_item(self.game.gfx, "stone", a.node)
        a.node.setPos(a.x, a.y, a.z)
        self.flying.append(a)
        return a

    def _stone_hit(self, a, what, pos, d):
        """A thrown stone has struck. It hurts whom it strikes; then it falls there, or breaks (STONE).
        On open water it may skip off and fly on (SKIP)."""
        game = self.game
        fx = game.effects
        kind, target, zone = what
        if kind == "world" and target == "water" and self._skip(a, pos):
            return
        by_player = a.owner is game.player
        skipped = getattr(a, "skips", 0)
        back = (-d[0], -d[1], -d[2])
        a.node.removeNode()
        hl = math.hypot(d[0], d[1]) or 1.0
        ux, uy = d[0] / hl, d[1] / hl
        x, y = pos[0] - ux * 0.25, pos[1] - uy * 0.25
        chance = STONE["break_throw"]
        if kind == "creature":
            c = target
            if c.alive:
                k = c.kind
                if k in ("rabbit", "squirrel", "duck"):
                    killed, note = c.take_damage(c.health + 1.0, a.owner, a.origin, "blunt", zone), "deadly"
                elif k == "person":
                    killed, note = c.take_damage(a.damage, a.owner, a.origin, "blunt", zone), None
                    if not killed and c.alive and hasattr(c, "stagger"):
                        c.stagger(KNOCK["slow"])            # it holds him up a moment
                else:
                    lo, hi = (SLING if getattr(a, "sling", False) else STONE)["dmg_animal"]
                    killed, note = c.take_damage(float(game.rng.randint(lo, hi)), a.owner, a.origin, "blunt", zone), None
                if by_player:
                    game.on_player_hit(c, killed, note)
            game.sound.play("punch", 1.25 if getattr(a, "sling", False) else 1.0, pos, 0.75)
            x, y = c.x - ux * (c.radius + 0.3), c.y - uy * (c.radius + 0.3)
        elif kind == "player":
            game.player.take_hit(a.damage, a.owner, kind="arrow", foe=getattr(a.owner, "foe", None))
        elif target == "water":
            fx.burst("splash", pos, (0.0, 0.0, 1.0), 0.5)
            game.sound.play("splash", 0.45, pos, 1.5)
            x, y = pos[0], pos[1]
            chance = 0.0
            if game.world.terrain.height(x, y) < pos[2] - 1.2:
                if by_player:
                    self._skips_told(a, True)
                return                                  # sunk in deep water: gone
        else:
            hard = target in ("stone", "rock")
            if hard:
                chance = STONE["break_rock"]
            elif skipped:
                chance = 0.0                            # (it comes skimming up the bank, spent)
            game.sound.play({"stone": "hit_stone", "rock": "hit_stone", "tree": "hit_wood"}.get(target, "hit_ground"),
                            0.9, pos, 1.0)
            fx.burst({"stone": "spark", "rock": "spark", "tree": "wood"}.get(target, "dust"), pos, back, 0.6)
            game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
            if by_player:
                game.creatures.hear_noise(pos[0], pos[1], pos[2], NOISE["arrow_people"])
        if game.rng.random() < chance:                  # it cracks apart
            fx.burst("dust", pos, back, 0.9)
            fx.burst("spark", pos, back, 0.4)
            game.sound.play("hit_stone", 0.8, pos, 0.7)
            if by_player:
                game.message("The stone breaks apart.")
                if skipped:
                    self._skips_told(a)
            return
        z = game.world.physics.ground(x, y, pos[2] + 0.4)
        game.pickups.add("stone", 1, (x, y, z), hpr=(game.rng.uniform(0.0, 360.0), 0.0, 0.0))
        if by_player and skipped:
            self._skips_told(a)

    def _skip(self, a, pos):
        """A stone has come down on open water: flat and fast enough it skips off it, a little slower and a
        little aside each time, and flies on (SKIP). Returns True if it skipped, False if it goes in."""
        across = math.hypot(a.vx, a.vy)
        if a.vz >= 0.0 or across < SKIP["speed"] or math.degrees(math.atan2(-a.vz, across)) > SKIP["angle"]:
            return False
        game = self.game
        rng = game.rng
        keep = rng.uniform(*SKIP["keep"])
        turn = math.radians(rng.uniform(-SKIP["wobble"], SKIP["wobble"]))
        c, s = math.cos(turn), math.sin(turn)
        a.vx, a.vy = (a.vx * c - a.vy * s) * keep, (a.vx * s + a.vy * c) * keep
        a.vz = max(-a.vz * SKIP["lift"], SKIP["hop"])
        a.x, a.y, a.z = pos[0], pos[1], pos[2] + 0.02
        a.skips = getattr(a, "skips", 0) + 1
        game.effects.burst("splash", pos, (0.0, 0.0, 1.0), 0.22)
        game.sound.play("skip", 0.8, pos, rng.uniform(0.92, 1.1) * (1.0 + 0.05 * min(a.skips, 6)))
        self.flying.append(a)
        return True

    def _skips_told(self, a, sunk=False):
        """The ranger's stone has come to rest, or gone down: how many times it skipped, and whether that
        beats his best (player.skip_best)."""
        game = self.game
        n = getattr(a, "skips", 0)
        if not n:
            if sunk:
                game.message("The stone sinks.")
            return
        p = game.player
        text = "%d skip%s!" % (n, "" if n == 1 else "s")
        if n > p.skip_best:
            if p.skip_best:
                text = "A new best: " + text
            p.skip_best = n
        game.message(text)

    def _river_water(self, p0, p1):
        """Where a stone's way goes down through the water of the river, its pond or the flooded mine
        (segment_hit only knows the lake's level): the part of the way there (0 .. 1), or None."""
        ter = self.game.world.terrain
        x1, y1, z1 = p1
        if not ter.in_river(x1, y1):
            return None
        wl = ter.water_level(x1, y1)
        z0 = p0[2]
        if z0 > wl >= z1:
            return (z0 - wl) / (z0 - z1)
        return None

    def _spin(self, a, dt):
        a.spin = (a.spin - dt * 1500.0) % 360.0
        a.node.setPos(a.x, a.y, a.z)
        a.node.setH(a.spin)

    def _orient(self, a, extra=0.0):
        sp = math.sqrt(a.vx * a.vx + a.vy * a.vy + a.vz * a.vz) or 1.0
        ux, uy, uz = a.vx / sp, a.vy / sp, a.vz / sp
        back = ARROW_LENGTH - extra
        a.node.setPos(a.x - ux * back, a.y - uy * back, a.z - uz * back)
        a.node.lookAt(LPoint3f(a.x, a.y, a.z))

    def update(self, dt):
        if self.bombs:
            self._update_bombs(dt)
        if not self.flying:
            return
        game = self.game
        phys = game.world.physics
        player = game.player
        creatures = game.creatures.all
        for a in list(self.flying):
            a.age += dt
            pad = 0.18 if a.kind == "stick" else 0.0          # (a spinning stick sweeps a disc)
            speed = math.sqrt(a.vx * a.vx + a.vy * a.vy + a.vz * a.vz)
            steps = max(1, int(speed * dt / 0.7) + 1)
            sdt = dt / steps
            done = False
            for _ in range(steps):
                a.vz -= GRAVITY * a.grav * sdt
                x0, y0, z0 = a.x, a.y, a.z
                x1 = x0 + a.vx * sdt
                y1 = y0 + a.vy * sdt
                z1 = z0 + a.vz * sdt
                dx, dy, dz = x1 - x0, y1 - y0, z1 - z0
                length = math.sqrt(dx * dx + dy * dy + dz * dz)
                if length < 1e-6:
                    continue
                d = (dx / length, dy / length, dz / length)
                p0 = (x0, y0, z0)
                best_t = None
                best = None
                for c in creatures:
                    if c is a.owner or c.removed:
                        continue
                    ex = c.x - x0
                    ey = c.y - y0
                    if ex * ex + ey * ey > (length + 2.5) ** 2:
                        continue
                    h = c.ray_hit(p0, d, length, pad) if pad else c.ray_hit(p0, d, length)
                    if h is not None and (best_t is None or h[0] < best_t):
                        best_t = h[0]
                        best = ("creature", c, h[1])
                if a.owner is not player and player.alive:
                    h = player.ray_hit(p0, d, length)
                    if h is not None and (best_t is None or h < best_t):
                        best_t = h
                        best = ("player", None, "body")
                w = phys.segment_hit(p0, (x1, y1, z1))
                if w is not None and (best_t is None or w[0] * length < best_t):
                    best_t = w[0] * length
                    best = ("world", w[1], None)
                tg = game.butt.ray_hit(p0, d, length)
                if tg is not None and (best_t is None or tg[0] < best_t):
                    best_t = tg[0]
                    best = ("target", tg[1], None)
                if a.kind == "stone":                   # (a stone may skip off the river, see _skip)
                    rw = self._river_water(p0, (x1, y1, z1))
                    if rw is not None and (best_t is None or rw * length < best_t):
                        best_t = rw * length
                        best = ("world", "water", None)
                if best is None:
                    a.x, a.y, a.z = x1, y1, z1
                    continue
                hx = x0 + d[0] * best_t
                hy = y0 + d[1] * best_t
                hz = z0 + d[2] * best_t
                self._hit(a, best, (hx, hy, hz), d)
                done = True
                break
            if done:
                continue
            if a.kind == "musket_ball":
                gone = math.sqrt((a.x - a.origin[0]) ** 2 + (a.y - a.origin[1]) ** 2 + (a.z - a.origin[2]) ** 2)
                if gone > MUSKET["range"]:              # spent: it falls somewhere far off, unseen
                    a.node.removeNode()
                    self.flying.remove(a)
                    continue
            if a.age > 10.0 or a.z < -30.0:
                a.node.removeNode()
                self.flying.remove(a)
                continue
            if a.kind == "stick":
                self._spin(a, dt)
                continue
            if a.kind == "stone":
                a.spin = (a.spin + dt * 700.0) % 360.0
                a.node.setPos(a.x, a.y, a.z)
                a.node.setHpr(a.spin * 0.4, a.spin, 0.0)
                continue
            if a.fire:                                  # it burns as it flies: a spot of light with a tail of sparks
                game.effects.glow.spawn((a.x, a.y, a.z), (0.0, 0.0, 0.0), 0.16, (1.0, 0.55, 0.15, 0.9), max(dt, 0.001) * 1.5)
                if game.rng.random() < dt * 40.0:
                    game.effects.ember((a.x, a.y, a.z))
            if not a.passed:
                ex, ey, ez = game.sound.ear
                dx, dy, dz = ex - a.x, ey - a.y, ez - a.z
                if dx * a.vx + dy * a.vy + dz * a.vz < 0.0:        # it is behind the ears now: a miss
                    a.passed = True
                    if dx * dx + dy * dy + dz * dz < 4.0 * 4.0:
                        game.sound.play("arrow_pass", 1.0, (a.x, a.y, a.z))
            self._orient(a)

    def _fire_hit(self, a, what, pos, back):
        """A fire arrow has struck: it sets alight what it strikes and burns on where it lands."""
        game = self.game
        fx = game.effects
        kind, target, zone = what
        a.node.removeNode()                     # nothing is left of it to pull out
        if kind == "creature":
            c = target
            if c.alive:
                factor, note = c.hit_factor(pos, (-back[0], -back[1], -back[2]), zone, "arrow")
                per_second, seconds = FIRE_ARROW["burn"]
                c.set_alight(per_second, seconds, a.owner)      # it burns
                killed = c.take_damage(a.damage * factor, a.owner, a.origin, "arrow", zone)
                c.wound(pos, (-back[0], -back[1], -back[2]), BLOOD["wound"]["arrow"])
                game.on_player_hit(c, killed, "fire")
            fx.burst("spark", pos, back, 1.4)
            game.sound.play("arrow_flesh", 1.0, pos)
            game.sound.play("sizzle", 0.8, pos, 1.2)
            game.creatures.alarm_animals(pos[0], pos[1], FIRE_ARROW["fear"], a.origin[0], a.origin[1], c, fire=True)
            return
        if target == "water":
            fx.burst("splash", pos)
            game.sound.play("sizzle", 0.6, pos, 1.4)
            return
        fx.burst("spark", pos, back, 1.4)
        game.sound.play({"stone": "arrow_stone", "rock": "arrow_stone", "tree": "arrow_wood"}.get(target, "arrow_ground"),
                        1.0, pos)
        game.creatures.alarm_animals(pos[0], pos[1], FIRE_ARROW["fear"], a.origin[0], a.origin[1], None, fire=True)
        game.creatures.hear_noise(pos[0], pos[1], pos[2], NOISE["arrow_people"])
        game.fire_arrow_landed(pos)

    def blunt(self, a, c, d, zone, weapon):
        """Something blunt has struck a creature (a thrown rabbit stick): what it does depends on whom it
        strikes. Returns (killed, note)."""
        game = self.game
        k = c.kind
        arrow = weapon == "blunt"
        if k in ("rabbit", "squirrel") or (arrow and k == "duck"):
            return c.take_damage(c.health + 1.0, a.owner, a.origin, "blunt", zone), "deadly"
        if arrow and k == "fox":
            if game.rng.random() < BLUNT["fox_kill"]:           # (wherever it strikes)
                return c.take_damage(c.health + 1.0, a.owner, a.origin, "blunt", zone), "deadly"
            killed = c.take_damage(BLUNT["dmg_people"], a.owner, a.origin, "blunt", zone)
            if not killed:
                c.daze(BLUNT["stun"])
            return killed, "stunned"
        dmg_people = BLUNT["dmg_people"] if arrow else STICK["dmg_people"]
        if k == "person" and c.hostile:
            fx, fy = heading_vec(c.yaw)
            hl = math.hypot(d[0], d[1]) or 1.0
            behind = (d[0] * fx + d[1] * fy) / hl > 0.3        # it flew the way he faces: it struck his back
            if c.hunting():
                killed = c.take_damage(dmg_people, a.owner, a.origin, "blunt", zone)
                if not killed and c.alive:
                    c.stagger(KNOCK["slow"])                    # it holds him up a moment
                return killed, "slowed"
            if behind or game.unaware(c):
                if c.helmet:                                    # a helmet always saves him from that
                    killed = c.take_damage(dmg_people, a.owner, a.origin, "blunt", zone)
                    if not killed and c.alive:
                        c.stagger(KNOCK["slow"])                # it only holds him up a moment
                    return killed, "helmet_blunt"
                return c.knock_out(KNOCK["out"], dmg_people), "out"
            return c.take_damage(dmg_people, a.owner, a.origin, "blunt", zone), None
        lo, hi = BLUNT["dmg_animal"] if arrow else STICK["dmg_animal"]
        return c.take_damage(float(game.rng.randint(lo, hi)), a.owner, a.origin, "blunt", zone), None

    def _stick_hit(self, a, what, pos, d):
        """A thrown rabbit stick has struck something: it falls where it struck (or floats where it fell
        into the water), unless this was its last throw: then it breaks."""
        game = self.game
        fx = game.effects
        kind, target, zone = what
        by_player = a.owner is game.player
        back = (-d[0], -d[1], -d[2])
        a.node.removeNode()
        hl = math.hypot(d[0], d[1]) or 1.0
        ux, uy = d[0] / hl, d[1] / hl
        x, y = pos[0] - ux * 0.45, pos[1] - uy * 0.45      # (it drops back a little from where it struck)
        water = False
        if kind == "creature":
            c = target
            if c.alive:
                killed, note = self.blunt(a, c, d, zone, "stick")
                if by_player:
                    game.on_player_hit(c, killed, note)
            game.sound.play("punch", 1.0, pos, 0.8)
            x, y = c.x - ux * (c.radius + 0.35), c.y - uy * (c.radius + 0.35)
        elif kind == "target":
            game.sound.play("arrow_wood", 0.9, pos, 0.8)
            fx.burst("dust", pos, back, 0.5)
        elif target == "water":
            fx.burst("splash", pos, (0.0, 0.0, 1.0), 0.6)
            game.sound.play("splash", 0.5, pos, 1.3)
            x, y = pos[0], pos[1]
            water = True
        else:
            game.sound.play({"stone": "hit_stone", "rock": "hit_stone", "tree": "hit_wood"}.get(target, "hit_ground"),
                            0.8, pos, 1.15)
            fx.burst({"stone": "spark", "rock": "spark", "tree": "wood"}.get(target, "dust"), pos, back, 0.6)
            game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
            if by_player:
                game.creatures.hear_noise(pos[0], pos[1], pos[2], NOISE["arrow_people"])
        if a.item is None:                          # its last throw: it breaks
            fx.burst("wood", pos, back, 0.9)
            game.sound.play("hit_wood", 0.7, pos, 1.35)
            if by_player:
                game.message("Your rabbit stick breaks.")
            return
        ter = game.world.terrain
        if water or ter.height(x, y) < cfg.WATER_LEVEL - 0.05:
            z = cfg.WATER_LEVEL + 0.005             # (wood floats)
        else:
            z = game.world.physics.ground(x, y, pos[2] + 0.4)
        game.pickups.add(a.item, 1, (x, y, z), hpr=(game.rng.uniform(0.0, 360.0), 0.0, 0.0))

    def _caught(self, a, c, pos, d):
        """It has stopped in a shield (a scout's buckler): no harm done; a thrown spear or stick falls by her."""
        game = self.game
        back = (-d[0], -d[1], -d[2])
        a.node.removeNode()
        game.effects.burst("wood", pos, back, 0.7)
        game.sound.play("arrow_wood", 1.1, pos, 0.85)
        game.sound.play("clang", 0.35, pos, 1.4)
        if a.kind in ("javelin", "stick", "stone") and getattr(a, "item", None):
            hl = math.hypot(d[0], d[1]) or 1.0
            r = c.radius + 0.5
            game.pickups.drop(a.item, 1, (c.x - d[0] / hl * r, c.y - d[1] / hl * r, c.z))
        told = "shield_caught" + ("" if c.id in ("rayna", "nareen") else "_" + c.id)
        if a.owner is game.player and not game.flags.get(told):
            game.flags[told] = True
            game.message(getattr(c, "catch_msg", None) or "%s catches it on her buckler!" % c.name)

    def _javelin_hit(self, a, what, pos, d):
        """A throwing spear (Rayna's or the ranger's) has struck. It wounds whom it strikes and falls by them;
        in the ground or a tree it sticks, in the straw of the practice target too; from stone it glances
        off and falls, its point blunted more often than not (and now and then the spear breaks there); in
        shallow water it lies on the bottom, in deep water it is gone. See SPEAR and spear_after."""
        game = self.game
        fx = game.effects
        kind, target, zone = what
        back = (-d[0], -d[1], -d[2])
        by_player = a.owner is game.player
        item = getattr(a, "item", None) or "javelin"
        if kind == "player":
            a.node.removeNode()
            game.player.take_hit(a.damage, a.owner, kind="arrow", foe=getattr(a.owner, "foe", None))
            game.pickups.drop(item, 1, game.player.feet())
            return
        if kind == "target":
            a.item = item
            game.butt.struck(a, target, pos, d, by_player)
            return
        if kind == "creature":
            c = target
            if c.alive:
                factor, note = c.hit_factor(pos, d, zone, "arrow")
                dmg = a.damage * factor
                if by_player and c.kind == "person" and game.unaware(c):
                    dmg *= SNEAK_HIT["arrow"]
                    note = "sneak" if note is None else note
                killed = c.take_damage(dmg, a.owner, a.origin, "arrow", zone)
                fx.burst("blood", pos, back, 1.0 if c.kind == "person" else 0.8)
                c.wound(pos, d, BLOOD["wound"]["arrow"] * (BLOOD["kill"] if killed else 1.0))
                if c.kind != "person":
                    fx.burst("fur", pos, back)
                game.sound.play("arrow_flesh", 1.0, pos)
                if by_player:
                    game.on_player_hit(c, killed, note)
            a.node.removeNode()
            game.pickups.drop(spear_after(item, "creature", game.rng), 1, (c.x, c.y, c.z))
            return
        if target == "water":
            fx.burst("splash", pos)
            game.sound.play("splash", 0.8, pos, 1.1)
            a.node.removeNode()
            ter = game.world.terrain
            if ter.height(pos[0], pos[1]) > cfg.WATER_LEVEL - 0.6:
                game.pickups.add(item, 1, (pos[0], pos[1], ter.height(pos[0], pos[1]) + 0.02),
                                 hpr=(game.rng.uniform(0.0, 360.0), 0.0, 0.0))
            return
        stone = target in ("stone", "rock")
        game.sound.play({"stone": "arrow_stone", "rock": "arrow_stone", "tree": "arrow_wood"}.get(target, "arrow_ground"),
                        1.1, pos, 0.8)
        game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
        if by_player:
            game.creatures.hear_noise(pos[0], pos[1], pos[2], NOISE["arrow_people"])
        fx.burst("spark" if stone else ("wood" if target == "tree" else "dust"), pos, back)
        after = spear_after(item, "stone" if stone else ("tree" if target == "tree" else "ground"), game.rng)
        if by_player and after != item:
            game.message("The spear breaks on the stone." if after is None else
                         "The point of the spear is %s on the %s." % ("worn" if after == "javelin_worn" else "blunted",
                                                                     "stone" if stone else "wood" if target == "tree"
                                                                     else "ground"))
        if after is None:
            fx.burst("wood", pos, back, 0.9)    # splinters, and nothing left worth picking up
            a.node.removeNode()
            return
        if stone:
            # it glances off and falls a little way back
            a.node.removeNode()
            game.pickups.drop(after, 1, (pos[0] + back[0] * 0.6, pos[1] + back[1] * 0.6, pos[2]))
            return
        depth = 0.22
        a.x, a.y, a.z = pos[0] + d[0] * depth, pos[1] + d[1] * depth, pos[2] + d[2] * depth
        self._orient(a)
        grab = (pos[0] + back[0] * 0.4, pos[1] + back[1] * 0.4, pos[2] + back[2] * 0.4)
        game.pickups.add_stuck_arrow(a.node, grab, item=after)

    def _blunt_hit(self, a, what, pos, d):
        """A blunt arrow has struck: it does not stick; it falls where it struck (it may break, but on stone
        less often than an arrow)."""
        game = self.game
        fx = game.effects
        kind, target, zone = what
        by_player = a.owner is game.player
        back = (-d[0], -d[1], -d[2])
        if kind == "target":
            game.butt.struck(a, target, pos, d, by_player)      # (the straw holds it like any arrow)
            return
        hl = math.hypot(d[0], d[1]) or 1.0
        ux, uy = d[0] / hl, d[1] / hl
        x, y = pos[0] - ux * 0.3, pos[1] - uy * 0.3
        if kind == "creature":
            c = target
            if c.alive:
                killed, note = self.blunt(a, c, d, zone, "blunt")
                if by_player:
                    game.on_player_hit(c, killed, note)
            game.sound.play("punch", 0.9, pos, 0.95)
            fx.burst("fur" if c.kind != "person" else "dust", pos, back, 0.6)
            x, y = c.x - ux * (c.radius + 0.3), c.y - uy * (c.radius + 0.3)
            keep = ARROW_KEEP["creature"]
        elif target == "water":
            fx.burst("splash", pos)
            game.sound.play("splash", 0.6, pos, 1.3)
            a.node.removeNode()
            game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
            return
        else:
            game.sound.play({"stone": "arrow_stone", "rock": "arrow_stone", "tree": "arrow_wood"}.get(target, "arrow_ground"),
                            1.0, pos)
            game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
            if by_player:
                game.creatures.hear_noise(pos[0], pos[1], pos[2], NOISE["arrow_people"])
            if target in ("stone", "rock"):
                fx.burst("spark", pos, back, 0.6)
                keep = BLUNT["keep_stone"]
            else:
                fx.burst("wood" if target == "tree" else "dust", pos, back, 0.6)
                keep = ARROW_KEEP["wood" if target == "tree" else "ground"]
        a.node.removeNode()
        if game.rng.random() >= keep:
            fx.burst("wood", pos, back, 0.7)        # it broke
            return
        z = game.world.physics.ground(x, y, pos[2] + 0.4)
        game.pickups.add("blunt_arrow", 1, (x, y, z), hpr=(game.rng.uniform(0.0, 360.0), 0.0, 0.0))

    def _ball_hit(self, a, what, pos, d):
        """A musket ball: through armour and helmet alike; it does not stay where it struck."""
        game = self.game
        fx = game.effects
        a.node.removeNode()
        kind, target, zone = what
        by_player = a.owner is game.player
        back = (-d[0], -d[1], -d[2])
        if kind == "player":
            game.player.take_hit(a.damage, a.owner, kind="arrow", foe=getattr(a.owner, "foe", None))
            return
        if kind == "target":
            fx.burst("wood", pos, back)
            game.sound.play("arrow_wood", 1.0, pos, 0.8)
            return
        if kind == "creature":
            c = target
            if not c.alive:
                fx.burst("blood", pos, back, 0.6)
                return
            far = math.sqrt((pos[0] - a.origin[0]) ** 2 + (pos[1] - a.origin[1]) ** 2 + (pos[2] - a.origin[2]) ** 2)
            M = MUSKET
            k = min(1.0, max(0.0, (far - M["full"]) / (M["range"] - M["full"])))
            dmg = a.damage * (1.0 - (1.0 - M["far_factor"]) * k)
            factor, note = c.hit_factor(pos, d, zone, "arrow")
            dmg *= factor
            if note == "helmet":
                note = "pierced"                        # no helmet stops a ball
            ar = getattr(c, "armor", 0.0)
            if ar > 0.0:
                dmg /= (1.0 - ar)                       # nor armour: what it would take off is given back
            if by_player and c.kind == "person" and game.unaware(c):
                dmg *= SNEAK_HIT["arrow"]
                note = "sneak" if note is None else note
            if by_player and note in ("head", "pierced"):
                dmg = max(dmg, (c.health + 1.0) / (1.0 - ar) if ar < 1.0 else c.health + 1.0)
                note = "deadly" if note == "head" else "headshot"
            killed = c.take_damage(dmg, a.owner, a.origin, "arrow", zone)
            fx.burst("blood", pos, back, 1.3 if c.kind == "person" else 1.0)
            c.wound(pos, d, BLOOD["wound"]["arrow"] * 1.5 * (BLOOD["kill"] if killed else 1.0))
            if c.kind != "person":
                fx.burst("fur", pos, back)
            game.sound.play("arrow_flesh", 1.1, pos, 0.8)
            if by_player:
                game.on_player_hit(c, killed, note)
            return
        surface = target
        if surface == "water":
            fx.burst("splash", pos)
            game.sound.play("splash", 0.5, pos, 1.6)
        elif surface in ("stone", "rock"):
            fx.burst("spark", pos, back)
            fx.burst("dust", pos, back, 0.6)
            game.sound.play("arrow_stone", 1.0, pos, 1.3)
        elif surface == "tree":
            fx.burst("wood", pos, back)
            game.sound.play("arrow_wood", 1.0, pos, 0.8)
        else:
            fx.burst("dust", pos, back)
            game.sound.play("arrow_ground", 0.9, pos, 0.8)

    def _hit(self, a, what, pos, d):
        game = self.game
        fx = game.effects
        self.flying.remove(a)
        kind, target, zone = what
        if kind == "creature" and target.alive and getattr(target, "catches", None) and target.catches(a, d):
            self._caught(a, target, pos, d)
            return
        if a.kind == "stick":
            self._stick_hit(a, what, pos, d)
            return
        if a.kind == "stone":
            self._stone_hit(a, what, pos, d)
            return
        if a.kind == "blunt_arrow":
            self._blunt_hit(a, what, pos, d)
            return
        if a.kind == "javelin":
            self._javelin_hit(a, what, pos, d)
            return
        if a.kind == "musket_ball":
            self._ball_hit(a, what, pos, d)
            return
        kind, target, zone = what
        by_player = a.owner is game.player
        back = (-d[0], -d[1], -d[2])
        if kind == "player":
            a.node.removeNode()
            game.player.take_hit(a.damage, a.owner, kind="arrow", foe=getattr(a.owner, "foe", None))
            return
        if kind == "target" and not a.fire:
            game.butt.struck(a, target, pos, d, by_player)
            return
        if a.fire:
            self._fire_hit(a, what, pos, back)
            return
        if kind == "creature":
            c = target
            dmg = a.damage
            was_alive = c.alive
            note = None
            if was_alive:
                factor, note = c.hit_factor(pos, d, zone, "arrow")
                dmg *= factor
                # an arrow out of nowhere is worse for a man than for a deer: with animals only
                # the place of the hit counts
                if by_player and c.kind == "person" and game.unaware(c):
                    dmg *= SNEAK_HIT["arrow"]
                    note = "sneak" if note is None else note
                bodkin = a.kind in ("bodkin", "bolt")
                pierce = CROSSBOW if a.kind == "bolt" else BODKIN
                if bodkin and note == "helmet" and game.rng.random() < pierce["pierce"]:
                    note = "pierced"                            # the bodkin (or the bolt) goes through the helmet
                if bodkin and getattr(c, "armor", 0.0) > 0.0:
                    # the narrow point goes through the mail: armour takes only part of what it would
                    ar = c.armor
                    dmg *= (1.0 - ar * pierce["armor"]) / (1.0 - ar)
                if by_player:
                    if note in ("head", "pierced"):
                        dmg = max(dmg, c.health + 1.0 if note == "head" else (c.health + 1.0) / (1.0 - getattr(c, "armor", 0.0)))
                        note = "deadly" if note == "head" else "headshot"   # an arrow to a bare head kills
                    else:
                        if note == "helmet":
                            game.sound.play("clang", 0.6, pos, 1.3)
                        # the nearer the shot, the more likely it is a critical one
                        cr = CRIT["bow"]
                        far = math.sqrt((pos[0] - a.origin[0]) ** 2 + (pos[1] - a.origin[1]) ** 2
                                        + (pos[2] - a.origin[2]) ** 2)
                        k = min(1.0, max(0.0, (far - cr["near_dist"]) / (cr["far_dist"] - cr["near_dist"])))
                        keen = game.player.inventory.factor("keen")     # an eagle's feather on a thong
                        if game.rng.random() < (cr["near"] + (cr["far"] - cr["near"]) * k) * keen:
                            dmg *= cr["factor"]
                            note = "crit"
                killed = c.take_damage(dmg, a.owner, a.origin, "arrow", zone)
                fx.burst("blood", pos, back, 1.0 if c.kind == "person" else 0.8)
                c.wound(pos, d, BLOOD["wound"]["arrow"] * (BLOOD["kill"] if killed else 1.0))
                if c.kind != "person":
                    fx.burst("fur", pos, back)
                game.sound.play("arrow_flesh", 1.0, pos)
                if by_player:
                    game.on_player_hit(c, killed, note)
            if game.rng.random() >= ARROW_KEEP["creature"]:
                a.node.removeNode()             # the shaft broke in the body
                return
            a.x, a.y, a.z = pos[0] + d[0] * 0.24, pos[1] + d[1] * 0.24, pos[2] + d[2] * 0.24
            self._orient(a)
            c.attach_arrow(a.node)
            if a.kind == "bodkin":
                c.stuck_bodkins += 1
            elif a.kind == "bolt":
                c.stuck_bolts += 1
            return
        # the world
        surface = target
        if surface == "water":
            fx.burst("splash", pos)
            game.sound.play("splash", 0.6, pos, 1.3)
            a.node.removeNode()
            game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
            return
        thud = {"stone": "arrow_stone", "rock": "arrow_stone", "tree": "arrow_wood"}.get(surface, "arrow_ground")
        game.sound.play(thud, 1.0, pos)
        # a miss is heard: animals bolt, and enemies come to see what it was
        game.creatures.alarm_animals(pos[0], pos[1], NOISE["arrow_animals"], a.origin[0], a.origin[1], None)
        if by_player:
            game.creatures.hear_noise(pos[0], pos[1], pos[2], NOISE["arrow_people"])
        if surface in ("stone", "rock"):
            fx.burst("spark", pos, back)
            keep = ARROW_KEEP["stone"]
            depth = 0.05
        elif surface == "tree":
            fx.burst("wood", pos, back)
            keep = ARROW_KEEP["wood"]
            depth = 0.12
        else:
            fx.burst("dust", pos, back)
            keep = ARROW_KEEP["ground"]
            depth = 0.17
        if game.rng.random() >= keep:
            fx.burst("wood", pos, back, 0.7)    # it broke: splinters, and nothing to pull out
            a.node.removeNode()
            return
        a.x, a.y, a.z = pos[0] + d[0] * depth, pos[1] + d[1] * depth, pos[2] + d[2] * depth
        self._orient(a)
        grab = (pos[0] + back[0] * 0.3, pos[1] + back[1] * 0.3, pos[2] + back[2] * 0.3)
        keep = getattr(a.owner, "keep_arrow", None)
        if keep is not None:
            keep(a.node)                        # (Lilly fetches her own)
            return
        game.pickups.add_stuck_arrow(a.node, grab, a.kind if a.kind in ("bodkin", "bolt") else "arrow")
