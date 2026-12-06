"""Common ground for everything alive in the world: position, health, hits, loot."""
import math
import zlib

import numpy as np

from . import config as cfg
from .collision import segment_capsule, segment_sphere
from .items import item_name
from .mathutil import heading_to, heading_vec, turn_towards
from .stats import HEAD_HIT
from panda3d.core import LMatrix4f, LPoint3f, LVecBase4f, LVector3f, PTA_LVecBase4f


class Creature:
    kind = "creature"
    name = "Creature"
    radius = 0.35
    height = 1.8
    hostile = False
    friendly = False
    spared = False                  # (the ranger's friends, and the farm's horses: nothing he does can harm them,
                                    # not a bomb, a rocket or fire either)
    max_health = 50.0
    reach = 2.6                    # how close the player must be to search the body
    corpse_time = 360.0            # seconds a body stays if nobody touches it
    helmet = False                 # a helmet turns an arrow to the head into a plain hit
    respawn_time = 0.0             # 0 = never comes back
    free = False                   # True: it lives in the heights and is not kept inside the valley's ring

    def __init__(self, game, cid, x, y, yaw=0.0):
        self.game = game
        self.id = cid
        self.seed = zlib.crc32(str(cid).encode("utf-8"))
        self.home = (x, y)
        self.x = x
        self.y = y
        self.z = game.world.physics.ground(x, y, game.world.terrain.height(x, y) + 0.3)
        self.yaw = yaw
        self.health = self.max_health
        self.alive = True
        self.dead_time = 0.0
        self.death_anim = 0.0
        self.looted = False
        self.loot = []
        self.stuck_arrows = 0
        self.stuck_bodkins = 0          # (of those, how many are bodkins)
        self.stuck_bolts = 0            # (and how many crossbow bolts)
        self.arrow_nodes = []
        self.arrow_pins = []           # (node, joint, where it sits on that joint): arrows move with the body
        self.bleeding = []             # wounds: [health lost per second, seconds left, who dealt it]
        self.wounds = []               # blood on the body: [x, y, z, how wide], in the body as it was built
        self.burn_t = 0.0              # seconds it still burns (a fire arrow)
        self.scorched = 0              # how many fire arrows struck it: they spoil meat and hide
        self.removed = False
        self.speed = 0.0
        self.move_h = yaw              # the way it last went (which need not be the way it faces)
        self.node = None
        self.lag = 0.0                 # time not lived yet: far from the ranger a creature lives in longer steps
        self.unseen = 0                # the cameras it is not drawn for (see Creatures._cull)

    # ------------------------------------------------------------------ geometry
    def feet(self):
        return self.x, self.y, self.z

    def center(self):
        return self.x, self.y, self.z + self.height * 0.55

    def eye(self):
        return self.x, self.y, self.z + self.height * 0.9

    def distance_to(self, x, y):
        return math.hypot(self.x - x, self.y - y)

    def hit_shapes(self):
        """[(zone, a, b, radius)]: capsules (a != b) or spheres (b is None)."""
        z = self.z
        return [("body", (self.x, self.y, z + self.radius), (self.x, self.y, z + self.height - self.radius), self.radius)]

    def ray_hit(self, p0, d, length, pad=0.0):
        """Nearest hit of a ray with this creature: (distance, zone) or None."""
        best = None
        for zone, a, b, r in self.hit_shapes():
            if b is None:
                t = segment_sphere(p0, d, length, a, r + pad)
            else:
                t = segment_capsule(p0, d, length, a, b, r + pad)
            if t is not None and (best is None or t < best[0]):
                best = (t, zone)
        return best

    def hit_factor(self, pos, direction, zone, kind):
        """How much a hit counts that struck at `pos`, coming from `direction`, and a word for the
        place: (factor, note). For people a hit to the head counts double."""
        if zone == "head":
            if self.helmet:
                return 1.0, "helmet"
            return HEAD_HIT[kind], "head"
        return 1.0, None

    # ------------------------------------------------------------------ bleeding
    def add_bleed(self, per_second, seconds, attacker=None):
        if self.alive and not self.spared:
            self.bleeding.append([per_second, seconds, attacker])

    def set_alight(self, per_second, seconds, attacker=None):
        """A fire arrow has struck: it burns (which costs health like a wound, and is seen)."""
        if self.spared:
            return
        self.add_bleed(per_second, seconds, attacker)
        self.burn_t = max(self.burn_t, seconds)
        self.scorched += 1

    def bleed(self, dt):
        """Open wounds cost health for a while. Call once per frame while alive."""
        game = self.game
        if self.burn_t > 0.0:
            self.burn_t -= dt
            fx = game.effects
            h = self.height
            if game.rng.random() < dt * 22.0:
                r = self.radius * 0.7
                pos = (self.x + game.rng.uniform(-r, r), self.y + game.rng.uniform(-r, r), self.z + h * game.rng.uniform(0.35, 0.8))
                fx.glow.spawn(pos, (0.0, 0.0, 0.9), game.rng.uniform(0.07, 0.13), (1.0, 0.50, 0.12, 0.9), 0.28, -0.6, 0.5, -0.12)
            if game.rng.random() < dt * 9.0:
                fx.ember((self.x, self.y, self.z + h * 0.6))
            if game.rng.random() < dt * 3.0:
                fx.smoke((self.x, self.y, self.z + h * 0.8))
        if not self.bleeding:
            return
        for w in list(self.bleeding):
            w[1] -= dt
            if w[1] <= 0.0:
                self.bleeding.remove(w)
            self.health -= w[0] * dt
        if game.rng.random() < dt * 3.0:
            # it bleeds: drops fall, and leave a trail on the ground
            game.effects.burst("drip", (self.x, self.y, self.z + self.height * 0.5), (0.0, 0.0, -0.4), 0.9)
            game.blood(self.x, self.y, self.z, 1, self.radius * 0.8, 0.045)
        if self.health <= 0.0 and self.alive:
            attacker = self.bleeding[0][2] if self.bleeding else None
            self.bleeding = []
            self.health = 0.0
            self.alive = False
            self.dead_time = 0.0
            self.on_death(attacker)
            if attacker is game.player:
                game.on_player_hit(self, True, "bled")

    # ------------------------------------------------------------------ blood on the body
    def skin(self):
        """What a wound is laid on: ((positions, skin) of the body's mesh as it was built, the node
        that draws it, its bones), or None for a body that shows no wounds."""
        return None

    def wound(self, pos, direction, size=0.05):
        """Blood on the body itself, where a blade or an arrow went in. `pos` is where it struck (on
        the shape that stands for the body in the hit test), `direction` the way it came. The wound
        is laid on the piece of the body's real skin that lies nearest on that line, and stays on
        it: the shader paints it in the body's own space, so it moves with the limb (shaders.py)."""
        body = self.skin()
        if body is None or body[0] is None or self.node is None:
            return
        (bind, skin), node, bones = body
        render = self.game.gfx.render
        p = node.getRelativePoint(render, LPoint3f(pos[0], pos[1], pos[2]))
        d = node.getRelativeVector(render, LVector3f(direction[0], direction[1], direction[2]))
        k = d.length()                          # the body's own units per metre (a goat is drawn smaller)
        if k < 1e-6:
            return
        d /= k
        # the skin as it lies right now: every piece moved by its two bones, as the shader does it
        four = skin.shape[1] == 8                   # a model from a file: four joints and four weights (glbmodel.py)
        count = int(skin[:, :4 if four else 2].max() + 0.5) + 1
        mats = [LMatrix4f(bones.getElement(i)) for i in range(count)]
        m = np.array([[[q.getCell(r, c) for c in range(4)] for r in range(4)] for q in mats], dtype=np.float32)
        vh = np.concatenate([bind, np.ones((len(bind), 1), dtype=np.float32)], axis=1)
        if four:
            now = sum(np.einsum("ni,nij->nj", vh, m[(skin[:, s] + 0.5).astype(np.intp)]) * skin[:, 4 + s:5 + s]
                      for s in range(4))[:, :3]
        else:
            j0 = (skin[:, 0] + 0.5).astype(np.intp)
            j1 = (skin[:, 1] + 0.5).astype(np.intp)
            w = skin[:, 2:3]
            now = (np.einsum("ni,nij->nj", vh, m[j0]) * w + np.einsum("ni,nij->nj", vh, m[j1]) * (1.0 - w))[:, :3]
        rel = now - np.array([p[0], p[1], p[2]], dtype=np.float32)
        dv = np.array([d[0], d[1], d[2]], dtype=np.float32)
        t = rel @ dv
        off = np.linalg.norm(rel - t[:, None] * dv[None, :], axis=1)
        # the first skin on the line counts: what lies just before the point, or up to an arm's depth behind it
        score = off + 0.35 * np.clip(t, 0.0, None) + np.where((t < -0.15 * k) | (t > 0.45 * k), 1e3, 0.0)
        i = int(np.argmin(score))
        if score[i] > 0.30 * k:
            i = int(np.argmin((rel * rel).sum(axis=1)))
        r = min(size, self.radius * 0.42) * k
        self.wounds.append([float(bind[i, 0]), float(bind[i, 1]), float(bind[i, 2]), float(r)])
        del self.wounds[:-4]
        self.show_wounds()

    def show_wounds(self):
        """Hand the wounds to the shader that draws the body."""
        body = self.skin()
        if body is None or body[1] is None:
            return
        if not self.wounds:
            body[1].clearShaderInput("u_wound")
            return
        pta = PTA_LVecBase4f()
        for k in range(4):                      # (the newest first: the shader stops at the first empty place)
            w = self.wounds[-1 - k] if k < len(self.wounds) else (0.0, 0.0, 0.0, 0.0)
            pta.pushBack(LVecBase4f(w[0], w[1], w[2], w[3]))
        body[1].setShaderInput("u_wound", pta)

    # ------------------------------------------------------------------ movement
    def walk(self, dt, heading, speed, bound=None):
        """Step forward along a heading, sliding around obstacles and following the ground (and round
        burning oil, unless it is itself on fire and has lost its head)."""
        oil = getattr(self.game, "fires_oil", None)
        if oil is not None and oil.pools and getattr(self, "panic_t", 0.0) <= 0.0:
            heading = oil.steer(self, heading)
        self.move_h = heading
        phys = self.game.world.physics
        fx, fy = heading_vec(heading)
        nx = self.x + fx * speed * dt
        ny = self.y + fy * speed * dt
        # creatures of the valley stay inside its ring; those of the heights (free = True) roam like the ranger
        nx, ny = phys.move(self.x, self.y, nx, ny, self.z, self.radius, self.height,
                           bound=None if self.free else (bound or (cfg.PLAY_RADIUS - 1.0)))
        nx, ny = phys.limit_slope(self.x, self.y, nx, ny, self.z)
        moved = math.hypot(nx - self.x, ny - self.y)
        g = phys.ground(nx, ny, self.z)
        self.x = nx
        self.y = ny
        if g >= self.z - 0.5:
            self.z = g
        else:
            self.z = max(g, self.z - 12.0 * dt)
        self.speed = moved / dt if dt > 0 else 0.0
        return moved

    def settle(self, dt):
        """Stand still but keep following the ground (and fall if it is gone)."""
        g = self.game.world.physics.ground(self.x, self.y, self.z)
        if g >= self.z - 0.5:
            self.z = g
        else:
            self.z = max(g, self.z - 12.0 * dt)
        self.speed = 0.0

    def face(self, x, y, dt, rate=360.0):
        self.yaw = turn_towards(self.yaw, heading_to(x - self.x, y - self.y), rate * dt)

    # ------------------------------------------------------------------ damage
    def take_damage(self, amount, attacker=None, origin=None, kind="melee", zone="body"):
        """Returns True if this killed the creature."""
        if not self.alive or self.spared:
            return False
        self.health -= amount
        self.on_hurt(amount, attacker, origin, kind)
        if kind in ("melee", "arrow") and amount > 1.0 and not self.friendly:
            # blood on the ground where it stands: more for a hard blow, a pool for one that kills
            n = 1 + int(min(amount, 60.0) / 20.0) + (2 if self.health <= 0.0 else 0)
            self.game.blood(self.x, self.y, self.z, n, self.radius + 0.25, 0.07 if self.health > 0.0 else 0.11)
        if self.health <= 0.0:
            self.health = 0.0
            self.alive = False
            self.dead_time = 0.0
            self.on_death(attacker)
            return True
        return False

    def on_hurt(self, amount, attacker, origin, kind):
        pass

    def panic(self, seconds, origin):
        """Set alight, it loses its head (people and beasts say how)."""
        pass

    def on_death(self, attacker):
        pass

    def hunting(self):
        """Is it after the ranger right now? (Then he cannot lie down to sleep.)"""
        return False

    def attach_arrow(self, node):
        """An arrow that hit stays in the body."""
        if self.node is None:
            node.removeNode()
            return
        node.wrtReparentTo(self.node)
        self.arrow_nodes.append(node)
        self.stuck_arrows += 1
        # pin it to the nearest joint, so that it falls with the body instead of hanging in the air
        world = self.joint_world()
        if world:
            m = LMatrix4f(node.getMat())
            px, py, pz = m.getCell(3, 0), m.getCell(3, 1), m.getCell(3, 2)
            best = min(range(len(world)), key=lambda j: (world[j].getCell(3, 0) - px) ** 2
                       + (world[j].getCell(3, 1) - py) ** 2 + (world[j].getCell(3, 2) - pz) ** 2)
            inv = LMatrix4f(world[best])
            inv.invertInPlace()
            self.arrow_pins.append((node, best, m * inv))

    def joint_world(self):
        """The joints of the body as matrices in the space of its node, if it has a skeleton."""
        return None

    def carry_arrows(self):
        """Move the arrows that stick in the body along with its joints."""
        if self.arrow_pins:
            world = self.joint_world()
            for node, j, local in self.arrow_pins:
                node.setMat(local * world[j])

    def clear_arrows(self):
        for n in self.arrow_nodes:
            n.removeNode()
        self.arrow_nodes = []
        self.arrow_pins = []
        self.stuck_arrows = 0
        self.stuck_bodkins = 0          # (of those, how many are bodkins)
        self.stuck_bolts = 0            # (and how many crossbow bolts)

    # ------------------------------------------------------------------ searching the body
    def focus(self):
        return self.x, self.y, self.z + 0.35

    def loot_verb(self):
        return "Search the body"

    def prompt(self, game):
        if self.alive or self.looted or self.removed:
            return None
        return self.loot_verb()

    def interact(self, game):
        if self.alive or self.looted:
            return
        self.looted = True
        got = []
        items = [(item, count, False) for item, count in self.loot]
        if self.stuck_arrows:
            bolts = min(self.stuck_bolts, self.stuck_arrows)
            bodkins = min(self.stuck_bodkins, self.stuck_arrows - bolts)
            plain = self.stuck_arrows - bolts - bodkins
            if plain:
                items.append(("arrow", plain, True))            # his own arrows: back into the quiver
            if bodkins:
                items.append(("bodkin", bodkins, True))
            if bolts:
                items.append(("bolt", bolts, True))
        for item, count, own in items:
            left = game.player.inventory.add(item, count, to_quiver=own)
            if count - left > 0:
                got.append("%d %s" % (count - left, item_name(item, count - left)))
            if left > 0:
                game.pickups.drop(item, left, (self.x, self.y, self.z))
        self.clear_arrows()
        self.dead_time = max(self.dead_time, self.corpse_time - 25.0)
        game.message("You take: " + ", ".join(got) if got else "Nothing of use.")
        game.sound.play("pickup", 0.9, pitch=0.88)

    # ------------------------------------------------------------------ life cycle
    def update(self, dt):
        pass

    def update_dead(self, dt):
        """Bodies lie for a while, then sink away; some creatures come back later."""
        self.dead_time += dt
        if self.removed:
            if self.respawn_time and self.dead_time > self.corpse_time + self.respawn_time:
                px, py, _ = self.game.player.feet()
                if math.hypot(self.home[0] - px, self.home[1] - py) > 60.0:
                    self.respawn()
            return
        if self.dead_time > self.corpse_time:
            sink = (self.dead_time - self.corpse_time) / 3.0
            if self.node is not None:
                self.node.setZ(self.z - sink * 0.6)
            if sink >= 1.0:
                self.removed = True
                if self.node is not None:
                    self.node.hide()

    def respawn(self):
        self.alive = True
        self.removed = False
        self.looted = False
        self.health = self.max_health
        self.dead_time = 0.0
        self.death_anim = 0.0
        self.clear_arrows()
        self.bleeding = []
        self.wounds = []
        self.show_wounds()
        self.burn_t = 0.0
        self.scorched = 0
        self.x, self.y = self.home
        self.z = self.game.world.physics.ground(self.x, self.y, self.game.world.terrain.height(self.x, self.y) + 0.3)
        if self.node is not None:
            self.node.show()

    def destroy(self):
        if self.node is not None:
            self.node.removeNode()
            self.node = None

    # ------------------------------------------------------------------ saving
    def to_save(self):
        return {"x": self.x, "y": self.y, "z": self.z, "yaw": self.yaw, "health": self.health, "alive": self.alive,
                "looted": self.looted, "removed": self.removed, "dead_time": self.dead_time,
                "arrows": self.stuck_arrows, "bodkins": self.stuck_bodkins, "bolts": self.stuck_bolts, "wounds": [list(w) for w in self.wounds]}

    def from_save(self, d):
        self.x = float(d.get("x", self.x))
        self.y = float(d.get("y", self.y))
        self.z = float(d.get("z", self.z))
        self.yaw = float(d.get("yaw", self.yaw))
        self.health = float(d.get("health", self.max_health))
        self.alive = bool(d.get("alive", True))
        self.looted = bool(d.get("looted", False))
        self.removed = bool(d.get("removed", False))
        self.dead_time = float(d.get("dead_time", 0.0))
        self.stuck_arrows = int(d.get("arrows", 0))
        self.stuck_bodkins = int(d.get("bodkins", 0))
        self.stuck_bolts = int(d.get("bolts", 0))
        self.wounds = [[float(v) for v in w[:4]] for w in d.get("wounds", []) if len(w) >= 4][-4:]
        self.show_wounds()
        self.death_anim = 0.0 if self.alive else 1.0
        if self.node is not None:
            if self.removed:
                self.node.hide()
            else:
                self.node.show()
