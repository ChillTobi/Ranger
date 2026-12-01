"""Arrows in flight: gravity, hits on creatures and the world, sticking where they land."""
import math

from panda3d.core import LPoint3f

from . import config as cfg
from .items import ARROW_LENGTH, make_item
from .mathutil import heading_vec
from .stats import ARROW_KEEP, BLOOD, BLUNT, CRIT, FIRE_ARROW, KNOCK, NOISE, SNEAK_HIT, STICK, spear_after

GRAVITY = 9.81


class Arrow:
    __slots__ = ("x", "y", "z", "vx", "vy", "vz", "node", "owner", "damage", "age", "origin", "passed", "fire",
                 "kind", "item", "spin", "grav")


class Projectiles:
    def __init__(self, game):
        self.game = game
        self.root = game.gfx.render.attachNewNode("projectiles")
        self.flying = []

    def clear(self):
        for a in self.flying:
            a.node.removeNode()
        self.flying = []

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
        a.grav = BLUNT["fall"] if a.kind == "blunt_arrow" else 1.0
        a.node = make_item(self.game.gfx, a.kind, self.root)
        if fire:
            a.damage += FIRE_ARROW["damage"]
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
            if a.age > 10.0 or a.z < -30.0:
                a.node.removeNode()
                self.flying.remove(a)
                continue
            if a.kind == "stick":
                self._spin(a, dt)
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

    def _hit(self, a, what, pos, d):
        game = self.game
        fx = game.effects
        self.flying.remove(a)
        if a.kind == "stick":
            self._stick_hit(a, what, pos, d)
            return
        if a.kind == "blunt_arrow":
            self._blunt_hit(a, what, pos, d)
            return
        if a.kind == "javelin":
            self._javelin_hit(a, what, pos, d)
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
                if by_player:
                    if note == "head":
                        dmg = max(dmg, c.health + 1.0)          # an arrow to a bare head kills
                        note = "deadly"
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
        game.pickups.add_stuck_arrow(a.node, grab)
