"""People of the valley: bandits who hold the tower, and the folk who trade and talk."""
import math
import random


from . import tower as tw
from .creature import Creature
from .humanoid import CHEST, PELVIS, Humanoid, skin_table
from .items import BOW_DRAW_BODY, BowModel, make_item
from panda3d.core import LPoint3f, LVector3f

from .mathutil import angle_diff, clamp, damp, heading_to, heading_vec, turn_towards, wrap_angle
from . import voices
from .stats import BRUTE, CHASE, FIGHT, FIREBOMB, FOOTWORK, GARRICK, HELMETS, MIRA, ORC, ORC_BRUTE, OSWIN, SCOUT, SNAKE_QUEST, SNEAK, SNORE, STRANGER, WEAPONS


class Person(Creature):
    kind = "person"
    radius = 0.33
    height = 1.8
    size = 1.0                      # how tall, against a man
    look = "bandit"
    corpse_time = 900.0

    def __init__(self, game, cid, x, y, yaw=0.0, look=None):
        super().__init__(game, cid, x, y, yaw)
        self.rng = random.Random(self.seed)
        self.helmet = (look or self.look) in HELMETS
        self.body = Humanoid(game.gfx, game.creature_root, look or self.look, scale=self.size, whole=True)
        self.node = self.body.root
        self.weapon = None
        self.bow = None
        self.state = "guard"
        self.timer = 0.0
        self.beat = 0                   # counts the footfalls
        self.draw_z = self.z            # where the body is drawn: it glides over the steps of a stair
        self.place()

    def place(self, dt=None):
        if dt is None or abs(self.draw_z - self.z) > 0.6:
            self.draw_z = self.z
        else:
            self.draw_z += (self.z - self.draw_z) * min(1.0, dt * 18.0)
        self.node.setPos(self.x, self.y, self.draw_z)
        self.node.setH(self.yaw)

    def give_weapon(self, kind):
        self.weapon = kind
        if kind == "bow":
            self.bow = BowModel(self.game.gfx, length=BOW_DRAW_BODY)
            self.body.hold("l", self.bow.node, hpr=(0, -90, 0))
            self.body.stance = "bow"
        elif kind:
            self.body.hold("r", make_item(self.game.gfx, kind), hpr=(0, 0, 0))
            self.body.stance = "armed"

    def hit_shapes(self):
        z = self.z
        if not self.alive or self.body.death > 0.5:         # (lying: dead, or senseless)
            fx, fy = heading_vec(self.yaw)
            return [("body", (self.x, self.y, z + 0.2), (self.x - fx * 1.3, self.y - fy * 1.3, z + 0.2), 0.24)]
        drop = 0.36 * self.body.crouch
        k = self.size
        return [("body", (self.x, self.y, z + 0.30 * k), (self.x, self.y, z + (1.30 - drop) * k), 0.26 * k),
                ("head", (self.x, self.y, z + (1.64 - drop) * k), None, 0.145 * k)]

    def eye(self):
        return self.x, self.y, self.z + 1.62 * self.size

    def joint_world(self):
        return self.body.world

    def skin(self):
        return skin_table(self.body.look), self.body.root, self.body.bones

    def on_death(self, attacker):
        self.state = "dead"
        self.speed = 0.0
        self.body.action = None
        self.body.block = 0.0
        self.body.draw = 0.0
        self.game.sound.play("body_fall", 1.0, (self.x, self.y, self.z + 0.3), delay=0.55)

    def update_body(self, dt):
        b = self.body
        b.speed = self.speed
        # the face: the jaw moves with the line being spoken, by its loudness when it is heard, else by the
        # rhythm of words for as long as they take to say (menu.py sets say_until)
        level = self.game.sound.voice_level(self.id)
        if level is None and getattr(self, "talking", False) and getattr(self, "say_until", 0.0) > self.game.clock:
            t = self.game.clock
            level = abs(math.sin(t * 13.0)) * (0.55 + 0.45 * math.sin(t * 2.9 + 1.0) ** 2)
        b.speech = level or 0.0
        # (the feet go the way he goes, which need not be the way he faces)
        b.move_dir = -angle_diff(self.move_h, self.yaw) if self.speed > 0.05 else 0.0
        ear = self.game.sound.ear
        near = abs(self.x - ear[0]) < 30.0 and abs(self.y - ear[1]) < 30.0
        b.ground_fn = self.game.world.physics.ground if near else None    # feet on the steps of the stair
        b.update(dt)
        if self.bow is not None:
            self.bow.set_draw(b.draw)
        beat = int(b.phase / math.pi + 0.5)
        if beat != self.beat:
            self.beat = beat
            snd = self.game.sound
            if self.speed > 0.6 and abs(self.x - snd.ear[0]) < 46.0 and abs(self.y - snd.ear[1]) < 46.0:
                snd.step(snd.surface(self.x, self.y, self.z), 0.6 + 0.08 * self.speed,
                         (self.x, self.y, self.z + 0.1), 0.92)

    def update(self, dt):
        if not self.alive:
            if self.body.death < 1.0:
                self.body.death = min(1.0, self.body.death + dt / 0.9)
                self.settle(dt)
                self.place(dt)
                self.body.speed = 0.0
                self.body.update(dt)
                self.carry_arrows()
            self.update_dead(dt)
            return
        self.bleed(dt)
        if not self.alive:
            return
        if getattr(self, "panic_t", 0.0) > 0.0 and self.burn_t > 0.0:
            self._panic(dt)
        else:
            if getattr(self, "panic_t", 0.0) > 0.0:
                self._panic_over()
            self.think(dt)
        self.place(dt)
        self.update_body(dt)
        self.carry_arrows()

    # ------------------------------------------------------------------ on fire (an incendiary bomb)
    def panic(self, seconds, origin):
        """Burning, he screams and runs about wildly, this way and that, until the fire is out."""
        if getattr(self, "panic_t", 0.0) <= 0.0:
            self.panic_h = self.yaw + self.game.rng.uniform(-150.0, 150.0)
            self.panic_turn = 0.0
            self.scream_t = 0.0
        self.panic_t = seconds
        self.body.action = None
        self.body.block = 0.0

    def _panic(self, dt):
        rng = self.game.rng
        self.panic_t -= dt
        self.panic_turn -= dt
        if self.panic_turn <= 0.0:
            self.panic_turn = rng.uniform(0.45, 1.2)
            self.panic_h = self.yaw + rng.uniform(-140.0, 140.0)
        self.yaw = turn_towards(self.yaw, self.panic_h, 320.0 * dt)
        if self.walk(dt, self.yaw, getattr(self, "run_speed", 4.5) * 0.9) < 0.3 * dt:
            self.panic_turn = 0.0                       # (run into something: another way)
        b = self.body
        b.action = None
        b.block = 0.0
        b.crouch = 0.0
        self.scream_t -= dt
        if self.scream_t <= 0.0:
            self.scream_t = rng.uniform(*FIREBOMB["scream"])
            pitch = 1.32 if getattr(self, "look", "") in ("scout", "scout2", "farm_woman", "lilly", "selene", "herbalist") else 1.0
            self.game.sound.play("scream", 1.0, (self.x, self.y, self.z + 1.6), pitch * rng.uniform(0.92, 1.08))

    def _panic_over(self):
        self.panic_t = 0.0
        if self.hostile and self.state not in ("dead", "out"):
            self.state = "alert"                        # the fire is out: back to the fight
            self.timer = 0.3
            self.aware = 1.0


    def think(self, dt):
        pass

    def from_save(self, d):
        super().from_save(d)
        self.state = d.get("state", "guard") if self.alive else "dead"
        self.body.death = 0.0 if self.alive else 1.0
        self.place()
        self.body.update(0.0)

    def to_save(self):
        d = super().to_save()
        d["state"] = (self.state if self.state in ("guard", "idle") else "return" if self.state == "lamps"
                      else ("guard" if self.alive else "dead"))
        return d

    def destroy(self):
        self.body.destroy()
        self.node = None


# ====================================================================== bandits
class Bandit(Person):
    hostile = True
    name = "Bandit"
    band = "tower"                  # whom he belongs to: the bandits of the tower, or the orcs of the pass
    foe = "bandit"                  # the entry of FOES in stats.py: what his blows do besides their damage
    max_health = 70.0
    damage = 15.0
    run_speed = 5.3
    windup = 0.52
    recover = 0.50
    sight = 26.0
    attack_range = 1.75
    strike_range = 2.35

    footwork = True                 # he fights on his feet: round the ranger, in and out (archers do not)
    pause = (0.25, 0.75)            # seconds between two of his blows
    voice = "bandit"                # whose words he shouts (voices.py); "bandit" picks one of two voices

    def __init__(self, game, cid, x, y, yaw=0.0, look="bandit", weapon="axe", patrol=None, post=False):
        super().__init__(game, cid, x, y, yaw, look)
        self.give_weapon(weapon)
        self.circle = 1.0 if self.rng.random() < 0.5 else -1.0     # which way he goes round the ranger
        self.circle_t = 0.0
        self.wait_t = 0.0               # until he steps in to strike
        self.parry_t = 0.0              # his guard is up against the ranger's blow
        self.dodge_t = 0.0              # he springs away
        self.dodge_h = 0.0
        self.blow_seen = -1             # the ranger's last blow he has judged
        self.out_t = 0.0                # knocked senseless: seconds until he comes to
        self.weave = 1.0
        self.weave_t = 0.0
        self.post_yaw = yaw
        self.patrol = patrol or []
        self.patrol_i = 0
        self.post = post
        self.aware = 0.0               # 0 unaware .. 1 has seen the ranger
        self.sense_timer = self.rng.uniform(0.0, 0.12)
        self.visible = False
        self.dist = 999.0
        self.last_seen = None
        self.lost = 0.0
        self.attack_cd = 0.0
        self.attack_kind = "slash"
        self.strike_done = False
        self.swish = True               # the rush of air of the blow under way has been played
        self.stagger_t = 0.0
        self.loot = [("coin", self.rng.randint(4, 12))]
        if self.rng.random() < 0.5:
            self.loot.append(("bread", 1))
        if self.rng.random() < 0.35:
            self.loot.append(("apple", 1))
        if self.rng.random() < 0.6:
            self.loot.append(("cloth", 1))

    def loot_verb(self):
        return "Search the bandit"

    def hunting(self):
        return self.state in ("alert", "chase", "engage", "attack", "stagger")

    # ------------------------------------------------------------------ senses
    BARK_GAP = 5.0                  # seconds between two shouts of one man
    BARK_SAME = 2.5                 # seconds in which nobody repeats what another just shouted

    def bark(self, kind, chance=1.0):
        """Call out (voices.py, "<kind>_<n>"): when he sees the ranger, hears something, loses him, gives
        up, strikes, is hurt, comes round. Not too often, and not all of them the same thing at once."""
        who = self.voice
        if who is None or not self.alive or self.rng.random() > chance:
            return
        if who == "bandit":
            who = "bandit_%d" % (1 + self.seed % 2)
        g = self.game
        now = g.clock
        last = getattr(g, "_barked", None)
        if last is None:
            last = g._barked = {}
        if now - getattr(self, "bark_t", -99.0) < self.BARK_GAP or now - last.get(kind, -99.0) < self.BARK_SAME:
            return
        self.bark_t = now
        last[kind] = now
        self.bark_last = voices.pick(who, kind, getattr(self, "bark_last", None))
        g.sound.bark(who, self.bark_last, (self.x, self.y, self.z + 1.6 * self.size))

    def perceive(self, dt):
        self.sense_timer -= dt
        if self.sense_timer > 0.0:
            return
        step = 0.12
        self.sense_timer = step
        p = self.game.player
        px, py, pz = p.feet()
        dx = px - self.x
        dy = py - self.y
        dist = math.hypot(dx, dy)
        self.dist = dist
        if not p.alive:
            self.visible = False
            self.aware = max(0.0, self.aware - step)
            return
        # a ducking ranger is seen and heard much later (the numbers are in stats.py); a burning flare
        # gives him away at night as if it were day
        light = 1.0 if p.flare_lit else (0.55 + 0.45 * self.game.world.sky.daylight)
        if light < 1.0 and self.game.holders.lights_up(px, py, pz):
            light = 1.0                         # (so does the light of a flare in a holder)
        k = 0 if p.ducked else 1
        inv = p.inventory                       # a cloak hides him, soft boots make him quiet
        sight = self.sight * (SNEAK["sight"] if p.ducked else 1.0) * light * inv.factor("hide")
        hear = (SNEAK["hear_base"][k] + p.speed * SNEAK["hear_speed"][k]) * inv.factor("quiet")
        facing = abs(angle_diff(heading_to(dx, dy), self.yaw)) < 80.0
        vis = False
        if dist < sight and (facing or self.aware >= 1.0) and abs(pz - self.z) < 14.0:
            vis = self.game.world.physics.line_of_sight(self.eye(), p.chest())
        self.visible = vis
        if vis:
            self.aware += step * (0.55 + 2.8 * (1.0 - dist / sight))
        elif dist < hear:
            self.aware += step * 1.1
        elif self.state in ("guard", "return", "lamps"):
            self.aware -= step * 0.22
        self.aware = clamp(self.aware, 0.0, 1.0)
        if vis or dist < 5.0:
            self.last_seen = (px, py, pz)
            self.lost = 0.0
        else:
            self.lost += step

    def spot(self, shout=True):
        """The ranger has been found out."""
        if self.state in ("guard", "return", "search", "lamps"):
            self.state = "alert"
            self.timer = 0.55
            self.aware = 1.0
            p = self.game.player
            self.last_seen = p.feet()
            if shout:
                self.game.creatures.alert_hostiles(self.x, self.y, 24.0, self)
                self.bark("spot")
            self.game.on_spotted(self)

    def on_hurt(self, amount, attacker, origin, kind):
        self.body.flinch = 1.0
        self.aware = 1.0
        if self.state not in ("out", "guard", "return", "search", "lamps") and self.health > 0.0:
            self.bark("hurt", 0.35)
        if self.state == "out":
            self.out_t = min(self.out_t, 0.6)       # a blow brings him round
        if self.state in ("guard", "return", "search", "lamps"):
            self.spot()
        elif self.state == "attack" and not self.strike_done and amount >= 14.0:
            self.stagger(0.45)

    def investigate(self, x, y, z):
        """A noise: go and look what it was (unless busy with the ranger already)."""
        if self.state in ("guard", "return", "search", "lamps") and not self.post:
            self.last_seen = (x, y, z)
            self.lost = 0.0
            if self.state != "search":
                self.bark("noise", 0.8)
            self.state = "search"
            self.timer = 9.0
            self.aware = max(self.aware, 0.45)
        elif self.state == "guard":
            self.aware = max(self.aware, 0.45)      # a man at his post only pricks up his ears

    def stagger(self, seconds):
        self.state = "stagger"
        self.stagger_t = seconds
        self.parry_t = self.dodge_t = 0.0
        self.body.action = None
        self.body.flinch = 1.0

    def knock_out(self, seconds, damage):
        """A blunt blow from behind: he drops and lies senseless for a while. Returns True if it killed him."""
        if not self.alive:
            return False
        self.health -= damage
        if self.health <= 0.0:
            self.health = 0.0
            self.alive = False
            self.dead_time = 0.0
            self.on_death(self.game.player)
            return True
        self.state = "out"
        self.out_t = seconds
        self.aware = 0.0
        self.parry_t = self.dodge_t = 0.0
        b = self.body
        b.action = None
        b.block = 0.0
        b.draw = 0.0
        b.flinch = 1.0
        self.game.sound.play("body_fall", 0.9, (self.x, self.y, self.z + 0.3), delay=0.45)
        return False

    def _out(self, dt):
        """Senseless on the ground; then he comes to, gets up and looks about for whoever did it."""
        b = self.body
        self.settle(dt)
        self.speed = 0.0
        self.out_t -= dt
        if self.out_t > 1.4:
            b.death = min(1.0, b.death + dt / 0.7)
        else:
            b.death = max(0.0, b.death - dt / 1.3)
        if self.out_t <= 0.0:
            b.death = 0.0
            self.state = "search"
            self.bark("wake")
            self.timer = 10.0
            self.aware = max(self.aware, 0.6)
            self.last_seen = (self.x, self.y, self.z)

    def parries(self):
        """Is his guard up against the ranger's blow right now?"""
        return self.alive and self.parry_t > 0.0 and self.state == "engage"

    def warded(self):
        """He has caught the ranger's blow: the guard comes down, and he strikes back at once."""
        self.parry_t = 0.0
        self.wait_t = 0.0
        self.attack_cd = 0.0
        self.body.block = 0.0

    # ------------------------------------------------------------------ thinking
    def think(self, dt):
        b = self.body
        if self.state == "out":
            self._out(dt)
            return
        self.perceive(dt)
        p = self.game.player
        px, py, pz = p.feet()
        st = self.state
        self.attack_cd = max(0.0, self.attack_cd - dt)
        b.look_h = 0.0
        fighting = st in ("alert", "chase", "engage", "attack", "stagger")
        # a fighter's stance: the knees bent; and a spear is held in both hands, its point to him
        b.crouch = damp(b.crouch, 0.2 if (fighting and self.footwork and st != "alert") else 0.0, 6.0, dt)
        if self.weapon == "spear":
            b.stance = "spear" if fighting else "armed"
        if st != "engage":
            self.parry_t = self.dodge_t = 0.0
            b.block = max(0.0, b.block - dt * 6.0)
        if st == "guard":
            if self.aware >= 1.0:
                self.spot()
            elif self.aware > 0.3:
                # something moved ... look that way
                self.face(px, py, dt, 70.0)
                self.settle(dt)
            elif self.patrol:
                self.walk_patrol(dt)
            else:
                self.yaw = turn_towards(self.yaw, self.post_yaw, 60.0 * dt)
                b.look_h = 28.0 * math.sin(self.game.clock * 0.45 + self.seed % 6)
                self.settle(dt)
        elif st == "alert":
            self.face(px, py, dt, 300.0)
            self.settle(dt)
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "chase"
        elif st == "chase":
            self.chase(dt)
        elif st == "engage":
            self.engage(dt)
        elif st == "attack":
            self.attack(dt)
        elif st == "stagger":
            self.settle(dt)
            self.stagger_t -= dt
            if self.stagger_t <= 0.0:
                self.state = "chase"
        elif st == "search":
            tx, ty, tz = self.last_seen or (self.home[0], self.home[1], self.z)
            if self.aware >= 1.0 and self.visible:
                self.state = "chase"
            elif math.hypot(tx - self.x, ty - self.y) > 1.5 and self.timer > 4.0:
                self.go_to(dt, tx, ty, tz, 2.6)
                self.timer -= dt
            else:
                self.settle(dt)
                self.yaw = wrap_angle(self.yaw + 50.0 * dt * math.sin(self.game.clock * 0.9))
                self.timer = min(self.timer, 4.0) - dt
                if self.timer <= 0.0:
                    self.state = "return"
                    self.bark("gave_up", 0.7)
        elif st == "lamps":
            self.lamps(dt)
        elif st == "return":
            hx, hy = self.home
            if self.aware >= 1.0 and (self.visible or self.dist < 5.0):
                self.spot(False)
            elif math.hypot(hx - self.x, hy - self.y) > 0.8:
                self.go_to(dt, hx, hy, self.game.world.terrain.height(hx, hy), 2.6)
            else:
                self.state = "guard"
                self.aware = 0.0
                self.health = min(self.max_health, self.health + 20.0)

    # ------------------------------------------------------------------ the flares at nightfall
    def light_round(self, holders):
        """Go round these flare holders and light the flares in them (see HOLDER in stats.py)."""
        self.lamp_list = list(holders)
        self.lamp_t = 0.0
        self.lamp_wait = 0.0
        self.state = "lamps"

    def lamps(self, dt):
        if self.aware >= 1.0:
            self.spot()
            return
        if self.aware > 0.3:
            self.state = "guard"                    # something moved: the flares can wait
            return
        todo = self.lamp_list
        while todo and not (todo[0].what == "flare" and not todo[0].lit):
            todo.pop(0)                             # (taken away or lit meanwhile)
        if not todo:
            self.state = "return"
            return
        h = todo[0]
        self.lamp_t += dt
        if self.lamp_t > 45.0:                      # he cannot get there: the next one
            todo.pop(0)
            self.lamp_t = self.lamp_wait = 0.0
            return
        if math.hypot(h.x - self.x, h.y - self.y) > 1.0 or abs(h.z - self.z) > 1.2:
            tx, ty = self.round_tower(h.x, h.y, h.z)
            self.go_to(dt, tx, ty, h.z, 1.4)
            self.lamp_wait = 0.0
            return
        self.face(h.x, h.y, dt, 200.0)
        self.settle(dt)
        self.lamp_wait += dt
        if self.lamp_wait > 1.4:
            h.light(by="bandits")
            todo.pop(0)
            self.lamp_t = self.lamp_wait = 0.0

    def round_tower(self, tx, ty, tz):
        """From outside the tower to a place outside it that the straight way would cut through the
        wall: round it instead, a little way off the wall."""
        tower = self.game.world.tower
        if tower.zone(self.x, self.y, self.z) != "out" or tower.zone(tx, ty, tz) != "out":
            return tx, ty
        a0, a1 = tower.angle_of(self.x, self.y), tower.angle_of(tx, ty)
        da = ((a1 - a0 + 180.0) % 360.0) - 180.0
        if abs(da) < 15.0:
            return tx, ty                           # (it is just along the wall)
        cx, cy = tower.cx, tower.cy
        ax, ay = self.x - cx, self.y - cy
        bx, by = tx - ax - cx, ty - ay - cy
        t = clamp(-(ax * bx + ay * by) / max(bx * bx + by * by, 1e-6), 0.0, 1.0)
        if math.hypot(ax + bx * t, ay + by * t) > tw.RO + 0.6:
            return tx, ty                           # the straight way is clear of the wall
        wx, wy, _ = tower.point(a0 + clamp(da, -25.0, 25.0), tw.RO + 2.0)
        return wx, wy

    def go_to(self, dt, tx, ty, tz, speed, weave=0.0):
        wx, wy = self.game.world.tower.route(self.x, self.y, self.z, tx, ty, tz)
        h = heading_to(wx - self.x, wy - self.y)
        if weave and abs(wx - tx) < 1e-6 and abs(wy - ty) < 1e-6:
            h = wrap_angle(h + weave)               # (only on open ground, not on the way round the tower)
        # people do not wade into deep water: they follow the shore instead
        ter = self.game.world.terrain
        fx, fy = heading_vec(h)
        look = 1.4
        if ter.height(self.x + fx * look, self.y + fy * look) < -0.8:
            for off in (35.0, -35.0, 70.0, -70.0, 110.0, -110.0):
                fx, fy = heading_vec(h + off)
                if ter.height(self.x + fx * look, self.y + fy * look) >= -0.8:
                    h = wrap_angle(h + off)
                    break
            else:
                self.settle(dt)
                return
        self.yaw = turn_towards(self.yaw, h, 420.0 * dt)
        self.walk(dt, self.yaw, speed)

    def walk_patrol(self, dt):
        self.timer -= dt
        if self.timer > 0.0:
            self.settle(dt)
            return
        tx, ty = self.patrol[self.patrol_i]
        if math.hypot(tx - self.x, ty - self.y) < 0.8:
            self.patrol_i = (self.patrol_i + 1) % len(self.patrol)
            self.timer = self.rng.uniform(2.0, 6.0)
            self.settle(dt)
            return
        h = heading_to(tx - self.x, ty - self.y)
        self.yaw = turn_towards(self.yaw, h, 160.0 * dt)
        self.walk(dt, self.yaw, 1.25)

    def chase(self, dt):
        p = self.game.player
        px, py, pz = p.feet()
        if not p.alive:
            self.state = "return"
            return
        hx, hy = self.home
        if self.lost > CHASE["lost"] or math.hypot(self.x - hx, self.y - hy) > CHASE["leash"]:
            self.state = "search"
            self.timer = 12.0
            self.bark("lost", 0.8)
            return
        d = self.dist
        dz = abs(pz - self.z)
        if (self.footwork and not self.post and d < self.attack_range + FOOTWORK["engage"] and dz < 1.3
                and self.open_ground()):
            # face to face: now it is footwork (see engage)
            self.state = "engage"
            self.wait_t = self.rng.uniform(*FOOTWORK["attack_wait"]) * 0.3
            self.circle_t = self.rng.uniform(*FOOTWORK["circle"])
            self.engage(dt)
            return
        if d < self.attack_range and dz < 1.3:
            self.face(px, py, dt, 400.0)
            self.settle(dt)
            if self.attack_cd <= 0.0 and abs(angle_diff(heading_to(px - self.x, py - self.y), self.yaw)) < 28.0:
                self.begin_attack()
            return
        if self.post:
            self.face(px, py, dt, 200.0)
            self.settle(dt)
            return
        tx, ty, tz = (px, py, pz) if (self.visible or d < 8.0) else (self.last_seen or (px, py, pz))
        # he does not come straight on while the ranger aims his bow at him
        weave = 0.0
        if self.footwork and p.weapon == "bow" and p.draw > 0.25 and d > 6.0 \
                and abs(angle_diff(heading_to(self.x - p.x, self.y - p.y), p.yaw)) < 14.0:
            self.weave_t -= dt
            if self.weave_t <= 0.0:
                self.weave_t = FOOTWORK["weave_time"] * self.rng.uniform(0.7, 1.3)
                self.weave = -self.weave
            weave = FOOTWORK["weave"] * self.weave
        self.go_to(dt, tx, ty, tz, self.run_speed if (d > 2.6 or not self.footwork) else 2.4, weave)

    def begin_attack(self):
        self.bark("attack", 0.3)
        self.state = "attack"
        self.timer = 0.0
        self.strike_done = False
        self.swish = False
        self.parry_t = self.dodge_t = 0.0
        self.attack_kind = "stab" if (self.weapon == "spear" or (self.weapon == "knife" and self.rng.random() < 0.6)
                                      or (self.weapon == "sword" and self.rng.random() < 0.3)
                                      or (self.weapon == "orc_sword" and self.rng.random() < 0.15)) else "slash"
        self.body.action = "spear" if self.weapon == "spear" else self.attack_kind     # (a spear is thrust in both hands)
        self.body.action_t = 0.0
        self.body.block = 0.0

    def open_ground(self):
        """Room for footwork? Not on the tower's stair or its upper floor, nor with the ranger there."""
        tower = self.game.world.tower
        p = self.game.player
        for x, y, z in ((self.x, self.y, self.z), (p.x, p.y, p.z)):
            if math.hypot(x - tower.cx, y - tower.cy) < tw.RO + 0.5 and z > tower.base + 0.35:
                return False
        return True

    def engage(self, dt):
        """Face to face with the ranger: he keeps just out of his reach and goes round him, steps in to
        strike now and then and back again, and wards off or springs away from the ranger's blows."""
        p = self.game.player
        px, py, pz = p.feet()
        b = self.body
        fw = FOOTWORK
        if not p.alive:
            self.state = "return"
            return
        d = self.dist
        hx, hy = self.home
        if (d > self.attack_range + fw["engage"] + 1.2 or abs(pz - self.z) > 1.3 or self.lost > CHASE["lost"]
                or math.hypot(self.x - hx, self.y - hy) > CHASE["leash"] or not self.open_ground()):
            self.state = "chase"
            return
        to_p = heading_to(px - self.x, py - self.y)
        self.yaw = turn_towards(self.yaw, to_p, 420.0 * dt)
        self._react(d)
        if self.parry_t > 0.0:                      # his guard is up
            self.parry_t -= dt
            b.block = min(1.0, b.block + dt * 9.0)
            self.settle(dt)
            return
        b.block = max(0.0, b.block - dt * 6.0)
        if self.dodge_t > 0.0:                      # he springs away
            self.dodge_t -= dt
            self.walk(dt, self.dodge_h, fw["dodge_speed"])
            return
        self.wait_t -= dt
        if self.attack_cd <= 0.0 and self.wait_t <= 0.0:
            if d < self.attack_range:
                if abs(angle_diff(to_p, self.yaw)) < 28.0:
                    self.begin_attack()
                else:
                    self.settle(dt)
                return
            self.walk(dt, to_p, fw["in_speed"] * 1.6)       # he steps in
            return
        # round him, and in or out to the distance he wants
        self.circle_t -= dt
        if self.circle_t <= 0.0:
            self.circle_t = self.rng.uniform(*fw["circle"])
            if self.rng.random() < 0.6:
                self.circle = -self.circle
        want = self.attack_range + fw["keep"]
        sx, sy = heading_vec(wrap_angle(to_p + 90.0 * self.circle))
        ix, iy = heading_vec(to_p)
        radial = clamp((d - want) * 1.4, -1.0, 1.0)             # > 0: in, < 0: out
        vx = sx * fw["side_speed"] + ix * radial * fw["in_speed"]
        vy = sy * fw["side_speed"] + iy * radial * fw["in_speed"]
        sp = math.hypot(vx, vy)
        if sp > 0.05:
            x0, y0 = self.x, self.y
            self.walk(dt, heading_to(vx, vy), sp)
            if dt > 0.0 and math.hypot(self.x - x0, self.y - y0) < 0.25 * sp * dt:
                self.circle = -self.circle          # something stands in the way: the other way round
        else:
            self.settle(dt)

    def _react(self, d):
        """The ranger strikes: does he ward the blow off, or spring away from it? (Each blow is judged once,
        and only one that comes from in front of him and can reach him.)"""
        p = self.game.player
        if p.wstate not in ("slash", "stab", "heavy") or p.blow_n == self.blow_seen:
            return
        self.blow_seen = p.blow_n
        reach = WEAPONS.get(p.weapon, {}).get("reach", 0.0)
        if reach <= 0.0 or d > reach + 0.35 or self.dodge_t > 0.0 or self.parry_t > 0.0:
            return
        if abs(angle_diff(heading_to(p.x - self.x, p.y - self.y), self.yaw)) > 50.0:
            return
        parry, dodge = FIGHT.get(self.foe, (0.0, 0.0))
        r = self.rng.random()
        if r < parry and p.wstate != "heavy":       # (a heavy blow of the axe cannot be caught)
            self.parry_t = FOOTWORK["parry_time"]
        elif r < parry + dodge:
            self.dodge_t = FOOTWORK["dodge_time"]
            self.dodge_h = wrap_angle(heading_to(self.x - p.x, self.y - p.y) + self.rng.uniform(-50.0, 50.0))

    def attack(self, dt):
        p = self.game.player
        px, py, pz = p.feet()
        self.timer += dt
        t = self.timer
        b = self.body
        total = self.windup + self.recover
        hit_frac = 0.60 if self.attack_kind == "slash" else 0.52
        heavy = self.weapon in ("axe", "orc_sword")
        if not self.swish and t >= self.windup - (0.20 if heavy else 0.12):
            self.swish = True
            self.game.sound.play("swing_heavy" if heavy else "swing_light", 1.0, (self.x, self.y, self.z + 1.3), 0.95)
        if t < self.windup:
            b.action_t = hit_frac * (t / self.windup)
            self.face(px, py, dt, 150.0)
            if self.dist > max(1.3, self.attack_range * 0.75):     # (a spear is not thrust from close up)
                self.walk(dt, self.yaw, 1.2)
            else:
                self.settle(dt)
        else:
            b.action_t = hit_frac + (1.0 - hit_frac) * min(1.0, (t - self.windup) / self.recover)
            self.settle(dt)
            if not self.strike_done:
                self.strike_done = True
                dx = px - self.x
                dy = py - self.y
                d = math.hypot(dx, dy)
                ang = abs(angle_diff(heading_to(dx, dy), self.yaw))
                if p.alive and d < self.strike_range and ang < 55.0 and abs(pz - self.z) < 1.4:
                    result = p.take_hit(self.damage, self, foe=self.foe)
                    if result == "parried":
                        self.stagger(1.25)
                        return
        if t >= total:
            b.action = None
            self.attack_cd = self.rng.uniform(*self.pause)
            if self.footwork and not self.post and self.open_ground():
                # back to footwork; and often a step back after the blow
                self.state = "engage"
                self.wait_t = self.rng.uniform(*FOOTWORK["attack_wait"])
                if self.rng.random() < 0.5:
                    self.dodge_t = 0.22
                    self.dodge_h = wrap_angle(heading_to(self.x - px, self.y - py) + self.rng.uniform(-40.0, 40.0))
            else:
                self.state = "chase"

    def to_save(self):
        d = super().to_save()
        d["aware"] = 0.0
        return d


class Brute(Bandit):
    """The big one with the axe. The user's wish (2026-12-06): extremely aggressive. He does no footwork
    (no going round, no waiting): he comes straight at the ranger and strikes again and again; and he
    carries a round shield on his left arm that stops many an arrow from in front (see BRUTE)."""
    name = "Bandit brute"
    voice = "brute"
    foe = "brute"
    max_health = 115.0
    damage = 26.0
    run_speed = 4.9
    windup = 0.70
    recover = 0.50
    footwork = False
    pause = BRUTE["pause"]
    catch_msg = "The brute catches it on his shield!"

    def __init__(self, game, cid, x, y, yaw=0.0, **kw):
        super().__init__(game, cid, x, y, yaw, look="bandit_brute", weapon="axe", **kw)
        self.shield = make_item(game.gfx, "shield_round")
        self.body.hold_shield(self.shield)
        self.loot = [("coin", self.rng.randint(14, 22)), ("roast_meat", 1), ("cloth", 2)]

    def catches(self, a, d):
        """Does an arrow (or a thrown thing) flying along d stop in his shield? Only one from in front of
        him, while he is on his feet, and not every one."""
        if self.state == "out" or self.aware < 1.0:
            return False                    # (only while he fights: a shot from hiding is not seen coming)
        came_from = heading_to(-d[0], -d[1])
        if abs(angle_diff(came_from, self.yaw)) > BRUTE["shield_arc"]:
            return False
        return self.rng.random() < BRUTE["shield_arrow"]

    def on_death(self, attacker):
        super().on_death(attacker)
        self.loot.append(("shield_round", 1))


class Cutpurse(Bandit):
    name = "Bandit cut-throat"
    voice = "cutthroat"
    foe = "cutthroat"
    max_health = 55.0
    damage = 10.0
    run_speed = 5.9
    windup = 0.36
    recover = 0.38

    def __init__(self, game, cid, x, y, yaw=0.0, **kw):
        super().__init__(game, cid, x, y, yaw, look="bandit", weapon="knife", **kw)


class Archer(Bandit):
    name = "Bandit archer"
    voice = "bandit_2"
    foe = "archer"
    footwork = False                # (an archer keeps his distance, see chase)
    max_health = 50.0
    damage = 9.0
    sight = 38.0
    arrow_speed = 44.0
    arrow_damage = 14.0
    draw_time = 1.25

    def __init__(self, game, cid, x, y, yaw=0.0, **kw):
        super().__init__(game, cid, x, y, yaw, look="bandit_archer", weapon="bow", **kw)
        self.loot = [("coin", self.rng.randint(5, 11)), ("arrow", self.rng.randint(5, 9))]
        self.shot_cd = 0.0
        self.hold = 0.0
        self.loose_t = 0.0

    def chase(self, dt):
        p = self.game.player
        px, py, pz = p.feet()
        b = self.body
        if not p.alive:
            b.draw = 0.0
            self.state = "return"
            return
        if self.lost > 10.0:
            b.draw = 0.0
            self.state = "guard" if self.post else "search"
            self.timer = 10.0
            self.aware = 0.4
            return
        d = self.dist
        self.face(px, py, dt, 240.0)
        self.settle(dt)
        self.shot_cd = max(0.0, self.shot_cd - dt)
        if self.loose_t > 0.0:
            self.loose_t -= dt
            b.action = "bow_loose"
            b.action_t = 1.0 - self.loose_t / 0.45
            if self.loose_t <= 0.0:
                b.action = None
                b.draw = 0.0
            return
        if d < 2.2 and abs(pz - self.z) < 1.3:
            # too close for the bow: shove and stab
            b.draw = 0.0
            if self.attack_cd <= 0.0:
                self.state = "attack"
                self.timer = 0.0
                self.strike_done = False
                self.swish = False
                self.attack_kind = "stab"
                b.action = "stab"
                b.action_t = 0.0
            return
        if not self.post and d < 9.0:
            # give ground
            b.draw = max(0.0, b.draw - dt * 3.0)
            away = heading_to(self.x - px, self.y - py)
            self.walk(dt, away, 3.6)
            self.yaw = heading_to(px - self.x, py - self.y)
            return
        if self.visible and self.shot_cd <= 0.0:
            b.draw = min(1.0, b.draw + dt / self.draw_time)
            if b.draw >= 1.0:
                self.hold += dt
                if self.hold > 0.25:
                    self.loose()
        else:
            b.draw = max(0.0, b.draw - dt * 2.0)
            self.hold = 0.0

    def loose(self):
        p = self.game.player
        self.hold = 0.0
        self.shot_cd = self.rng.uniform(1.3, 2.2)
        self.loose_t = 0.45
        self.body.draw = 0.0
        fx, fy = heading_vec(self.yaw)
        ox = self.x + fx * 0.7
        oy = self.y + fy * 0.7
        oz = self.z + 1.56
        tx, ty, tz = p.chest()
        d = math.sqrt((tx - ox) ** 2 + (ty - oy) ** 2 + (tz - oz) ** 2)
        t = d / self.arrow_speed
        # lead a moving target a little and aim above it for the drop
        tx += p.vx * t * 0.75
        ty += p.vy * t * 0.75
        tz += 0.5 * 9.81 * t * t
        dx = tx - ox
        dy = ty - oy
        dz = tz - oz
        ln = math.sqrt(dx * dx + dy * dy + dz * dz)
        spread = math.radians(1.15)
        direction = (dx / ln + self.rng.gauss(0.0, spread), dy / ln + self.rng.gauss(0.0, spread),
                     dz / ln + self.rng.gauss(0.0, spread * 0.7))
        self.game.projectiles.shoot((ox, oy, oz), direction, self.arrow_speed, self.arrow_damage, self)
        self.game.sound.play("bow_shot", 0.9, (ox, oy, oz))


# ====================================================================== Rayna and Nareen, the scouts
# her second throwing spear on her back beside the first (fitted by screenshots)
SPEAR2_HPR = (-4.0, 64.0, -50.0)
SPEAR2_POS = (0.02, -0.25, 0.09)


class Scout(Bandit):
    """Rayna, a scout from beyond the pass, who stands on the road in the middle of the meadow (and,
    through Nareen below, any scout like her). She is friendly and can be talked to; but strike her (or
    insult her again after she has warned you) and she fights, as a bandit would, only better: a sword
    she knows how to use, and once a short spear, thrown. Her companion fights beside her. If the ranger
    gets away she goes back to her place on the road and is calm again, but she remembers. Their numbers
    are in stats.SCOUT."""
    name = "Rayna"
    voice = None                    # (she does not shout like a bandit)
    look = "scout"
    partner = "nareen"              # the id of the scout she rides with
    band = "scout"                  # (not one of the tower's bandits: she does not count for freeing it)
    foe = "scout"
    max_health = SCOUT["health"]
    damage = SCOUT["damage"]
    windup = SCOUT["windup"]
    recover = SCOUT["recover"]
    run_speed = SCOUT["run_speed"]
    attack_range = SCOUT["attack_range"]
    strike_range = SCOUT["strike_range"]
    armor = SCOUT["armor"]
    sight = 30.0

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look=self.look, weapon=None)
        self.weapon = "sword"
        self.angry = False              # she is fighting the ranger
        self.grudge = False             # she has fought him (and not forgiven him yet)
        self.warned = False             # she has told him to mind his words
        self.spears = SCOUT["spears"]   # her throwing spears still on her back
        self.throw_t = 0.0
        self.thrown = False
        self.talking = False            # (set by the conversation box)
        self.talk_t = 0.0
        gfx = game.gfx
        self.sword = make_item(gfx, "sword")
        self.spear = make_item(gfx, "javelin")
        self.spear2 = make_item(gfx, "javelin")
        self.shield = make_item(gfx, "shield_buckler")
        self.body.hold_shield(self.shield)
        self._sheathe()
        self._spear_on_back()
        self.loot = [("coin", 22), ("roast_meat", 1), ("bandage", 1)]

    # what she is: a friend until she is wronged, then a foe
    @property
    def hostile(self):
        return self.angry

    @property
    def friendly(self):
        return not self.angry

    # ------------------------------------------------------------------ her weapons
    def _sheathe(self):
        """The sword hangs at her left hip in its scabbard, its point down and back. (Her body is drawn
        0.92 as wide as a man's, see LOOKS["scout"]: the place of the scabbard is narrowed alike.)"""
        self.body.hold("r", None)
        self.body.hold("hip", self.sword, hpr=(0.0, -96.4, 0.0), pos=(-0.198, 0.012, 0.10), joint=PELVIS)
        self.body.stance = "idle"

    def _draw_sword(self):
        self.body.hold("hip", None)
        self.body.hold("r", self.sword)
        self.body.stance = "armed"

    def _spear_on_back(self):
        """Her throwing spears across her back, the second beside the first."""
        b = self.body
        if self.spears >= 1:
            b.hold("back", self.spear, hpr=(8.0, 64.0, -42.0), pos=(-0.06, -0.235, 0.12), joint=CHEST)
        else:
            b.hold("back", None)
        if self.spears >= 2:
            b.hold("back2", self.spear2, hpr=SPEAR2_HPR, pos=SPEAR2_POS, joint=CHEST)
        else:
            b.hold("back2", None)

    def catches(self, a, d):
        """Does an arrow (or a thrown thing) flying along d stop in her buckler? Only while she fights, and
        only one from in front of her, and not every one."""
        if not self.angry or self.state in ("out", "stagger"):
            return False
        came_from = heading_to(-d[0], -d[1])
        if abs(angle_diff(came_from, self.yaw)) > SCOUT["shield_arc"]:
            return False
        return self.rng.random() < SCOUT["shield_arrow"]

    def take_damage(self, amount, attacker=None, origin=None, kind="melee", zone="body"):
        # her leather and mail take part of every blow and arrow
        return super().take_damage(amount * (1.0 - self.armor), attacker, origin, kind, zone)

    # ------------------------------------------------------------------ wronged
    def companion(self):
        """The scout she rides with, if that one is alive (and not far off)."""
        c = self.game.creatures.by_id.get(self.partner)
        if c is None or not c.alive or math.hypot(c.x - self.x, c.y - self.y) > 45.0:
            return None
        return c

    def provoke(self, why):
        """The ranger has struck or insulted her (or her companion: why "partner"): she draws and comes for
        him, and so does her companion."""
        if self.angry or not self.alive:
            return
        self.angry = True
        self.grudge = True
        self.talking = False
        self.body.action = None
        self._draw_sword()
        self.state = "alert"
        self.timer = 0.35
        self.aware = 1.0
        self.last_seen = self.game.player.feet()
        self.game.flags[self.id + "_fought"] = True
        n = self.name
        self.game.message({"hit": "%s draws her sword!" % n, "words": "%s draws her sword. \"Then draw yours.\"" % n,
                           "partner": "%s draws beside her!" % n}[why])
        other = self.companion()
        if other is not None:
            other.provoke("partner")

    def calm_down(self):
        """Back at her place after the ranger got away: the sword goes back, the grudge stays."""
        self.angry = False
        self.state = "guard"
        self.aware = 0.0
        self.body.action = None
        self.body.block = 0.0
        self.body.crouch = 0.0
        self._sheathe()
        self.health = min(self.max_health, self.health + 40.0)

    def on_hurt(self, amount, attacker, origin, kind):
        if attacker is self.game.player and not self.angry:
            self.provoke("hit")
        super().on_hurt(amount, attacker, origin, kind)

    def knock_out(self, seconds, damage):
        self.provoke("hit")
        return super().knock_out(seconds, damage)

    def on_death(self, attacker):
        super().on_death(attacker)
        self.game.flags[self.id + "_dead"] = True
        if self.spears > 0:
            self.loot.append(("javelin", self.spears))
            self.spears = 0
            self._spear_on_back()
        self.loot.append(("shield_buckler", 1))

    def loot_verb(self):
        return "Search " + self.name

    # ------------------------------------------------------------------ thinking
    def think(self, dt):
        if not self.angry:
            self._calm(dt)
            return
        if self.state == "throw":
            self._throw(dt)
            return
        super().think(dt)
        if self.state == "guard":                   # she went back to her place: the ranger got away
            self.calm_down()
        elif (self.state == "chase" and self.spears > 0 and self.visible and self.attack_cd <= 0.0
              and SCOUT["throw"][0] < self.dist < SCOUT["throw"][1]):
            self._begin_throw()

    def _calm(self, dt):
        """On the road, watching it. She looks at the ranger when he comes near, and at him while they talk."""
        p = self.game.player
        px, py, pz = p.feet()
        b = self.body
        b.crouch = damp(b.crouch, 0.0, 6.0, dt)
        b.block = 0.0
        if self.talking:
            self.face(px, py, dt, 220.0)
            self.settle(dt)
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
            b.look_h = 0.0
            return
        b.action = None
        hx, hy = self.home
        if math.hypot(hx - self.x, hy - self.y) > 0.8:          # (pushed aside, or after a knock)
            self.go_to(dt, hx, hy, self.game.world.terrain.height(hx, hy), 1.3)
            return
        self.settle(dt)
        d = math.hypot(px - self.x, py - self.y)
        if d < 9.0 and p.alive:
            # she keeps an eye on whoever comes near her: the head first, then she turns to him
            to_p = heading_to(px - self.x, py - self.y)
            off = angle_diff(to_p, self.yaw)
            if abs(off) > 55.0:
                self.yaw = turn_towards(self.yaw, to_p, 70.0 * dt)
            b.look_h = damp(b.look_h, clamp(-off, -55.0, 55.0), 5.0, dt)
        else:
            self.yaw = turn_towards(self.yaw, self.post_yaw, 40.0 * dt)
            b.look_h = damp(b.look_h, 30.0 * math.sin(self.game.clock * 0.35 + 1.3), 2.0, dt)

    def _begin_throw(self):
        """The spear from her back into her hand, the sword to her hip, and the arm back."""
        self.state = "throw"
        self.throw_t = 0.0
        self.thrown = False
        self.body.hold("back2" if self.spears >= 2 else "back", None)
        self.body.hold("r", None)
        self.body.hold("hip", self.sword, hpr=(0.0, -96.4, 0.0), pos=(-0.198, 0.012, 0.10), joint=PELVIS)
        self.body.hold("r", self.spear2 if self.spears >= 2 else self.spear, pos=(0.0, -0.12, 0.0))
        self.body.action = "slash"
        self.body.action_t = 0.0

    def _throw(self, dt):
        p = self.game.player
        px, py, pz = p.feet()
        b = self.body
        self.throw_t += dt
        t = self.throw_t
        self.face(px, py, dt, 260.0)
        self.settle(dt)
        b.action_t = min(1.0, t / 0.75)
        if not self.thrown and t >= 0.42:
            self.thrown = True
            self.spears -= 1
            self.body.hold("r", None)
            fx, fy = heading_vec(self.yaw)
            ox, oy, oz = self.x + fx * 0.6, self.y + fy * 0.6, self.z + 1.62
            tx, ty, tz = p.chest()
            speed = SCOUT["spear_speed"]
            dist = math.sqrt((tx - ox) ** 2 + (ty - oy) ** 2 + (tz - oz) ** 2)
            fly = dist / speed
            tx += p.vx * fly * 0.7                  # she leads a running man a little, and aims above for the drop
            ty += p.vy * fly * 0.7
            tz += 0.5 * 9.81 * fly * fly
            spread = math.radians(1.6)
            dx, dy, dz = tx - ox, ty - oy, tz - oz
            ln = math.sqrt(dx * dx + dy * dy + dz * dz) or 1.0
            direction = (dx / ln + self.rng.gauss(0.0, spread), dy / ln + self.rng.gauss(0.0, spread),
                         dz / ln + self.rng.gauss(0.0, spread * 0.7))
            self.game.projectiles.shoot((ox, oy, oz), direction, speed, SCOUT["spear_damage"], self, kind="javelin")
            self.game.sound.play("swing_heavy", 1.0, (ox, oy, oz), 0.8)
        if t >= 0.75:
            b.action = None
            self._draw_sword()
            self.state = "chase"
            self.attack_cd = SCOUT["rethrow"] if self.spears > 0 else 0.6

    # ------------------------------------------------------------------ talk
    def prompt(self, game):
        if self.alive:
            return None if self.angry else "Talk to " + self.name
        return super().prompt(game)

    def focus(self):
        if self.alive:
            return self.x, self.y, self.z + 1.35
        return super().focus()

    def interact(self, game):
        if self.alive:
            if not self.angry:
                game.start_dialogue(self)
            return
        super().interact(game)

    def dialogue(self, game):
        f = game.flags
        if self.grudge:
            return self.grudge_menu(game, "Her hand is on the hilt before you have said a word. \"Close enough, "
                                          "ranger. Say what you want, from there.\"")
        if not f.get("rayna_met"):
            f["rayna_met"] = True
            other = " That is Nareen; we ride together." if self.companion() is not None else ""
            return self.menu(game, "A woman in scout's leathers stands in the road, one hand resting on the pommel "
                                   "of her sword. Blue eyes take your measure and stop on your bow. \"A ranger. "
                                   "Good: from the hill I took you for one of the tower's lot. I am Rayna. I scout "
                                   "the roads for the free towns beyond the pass.%s\"" % other)
        return self.menu(game, self.greet())

    greetings = (
        "Rayna nods to you. \"Ranger. The road is quiet, for now.\"",
        "Rayna looks up from the road. \"Still breathing, ranger? Good. Few are, out here.\"",
        "\"Ranger.\" Rayna's thumb rests on the pommel of her sword. \"Speak, I am listening.\"",
    )

    def greet(self):
        """A greeting from her list, not the same one as last time."""
        n = len(self.greetings)
        self.greet_i = (getattr(self, "greet_i", -1) + 1 + self.rng.randrange(max(1, n - 1))) % n
        return self.greetings[self.greet_i]

    def menu(self, game, text):
        f = game.flags

        def news():
            more = ""
            if not {"moon_draught", "moon_ward"} <= game.recipes:
                more = (" One more thing. Up by the glacier trail I saw a blue light in the grass one night, "
                        "under the moon. I did not stop to look; I had orcs behind me.")
            return self.menu(game, "\"Orcs hold the trail beyond the glacier: three of them, in iron, and one "
                                   "has a bow. Wolves hunt the high meadows when it gets dark. And the men in the "
                                   "old tower watch the lake path by day and light their flares at night.%s\""
                             % more)

        def scar():
            f["rayna_scar"] = True
            return self.menu(game, "She touches the scar on her left cheek, briefly. \"An orc's blade, two winters "
                                   "ago, beyond the pass. He did not walk away from it.\" Her eyes do not leave "
                                   "yours. \"Next question.\"")

        def sword():
            return self.menu(game, "\"You have an archer's hands. Keep them on your bow. A sword wants years, not "
                                   "an afternoon on a meadow.\" A thin smile. \"But if you ever need one "
                                   "beside you on that pass, ask.\"")

        def insult():
            if not self.warned:
                self.warned = True
                return self.menu(game, "Her hand closes on the hilt. \"Mind your words, ranger. I have buried men "
                                       "who talked like that. I will not say it twice.\"")
            self.provoke("words")
            return None

        def nareen():
            return self.menu(game, "\"Nareen?\" Rayna almost smiles. \"She reads a trail the way a priest reads "
                                   "a book, and throws a spear further than I can. Six years on the roads together. "
                                   "Whatever she tells you about the time with the bear, she is lying.\"")

        opts = [("What news from the roads?", news)]
        if not f.get("rayna_scar"):
            opts.append(("How did you come by that scar?", scar))
        if self.companion() is not None:
            opts.append(("Who is your companion?", nareen))
        opts.append(("Could you teach me the sword?", sword))
        opts.append(("Out of my way, girl. Go home to your mother." if not self.warned else
                     "Or what? You will cry?", insult))
        opts.append(("Farewell.", None))
        return text, opts

    def grudge_menu(self, game, text):
        def sorry():
            self.grudge = False
            self.warned = True
            return self.menu(game, "She looks at you for a long moment. \"Sorry does not close a cut. But you "
                                   "came back and said it, and that is more than most.\" The hand leaves the hilt. "
                                   "\"Mind your words. And your hands.\"")
        return text, [("I am sorry for what happened.", sorry), ("Farewell.", None)]

    # ------------------------------------------------------------------ saving
    def to_save(self):
        d = super().to_save()
        d["scout"] = dict(grudge=self.grudge, warned=self.warned, spears=self.spears)
        d["state"] = "guard" if self.alive else "dead"
        return d

    def from_save(self, d):
        super().from_save(d)
        sc = d.get("scout", {})
        self.angry = False
        self.grudge = bool(sc.get("grudge", False))
        self.warned = bool(sc.get("warned", False))
        self.spears = int(sc.get("spears", SCOUT["spears"])) if self.alive else 0
        if self.alive:
            self._sheathe()
        self._spear_on_back()


class Nareen(Scout):
    """Nareen, Rayna's companion on the scout: dressed and armed like her, black-haired, a tracker who
    says little and misses less. She fights as well as Rayna does, and beside her."""
    name = "Nareen"
    look = "scout2"
    partner = "rayna"
    size = 0.95                     # a little smaller than Rayna

    greetings = (
        "Nareen gives you a short nod and goes on watching the road.",
        "\"Ranger.\" Nareen does not take her eyes off the road.",
        "Nareen glances at you, then back at the hills. \"Quiet today. I do not like quiet.\"",
    )

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw)
        self.loot = [("coin", 18), ("raw_meat", 2), ("cloth", 1)]

    def dialogue(self, game):
        f = game.flags
        if self.grudge:
            return self.grudge_menu(game, "She does not reach for her sword. She does not have to: she has not "
                                          "taken her eyes off your hands since you came over the rise.")
        if not f.get("nareen_met"):
            f["nareen_met"] = True
            return self.menu(game, "The other scout stands a little off the road, watching the way you did not come "
                                   "from. Black hair tied back from a face the colour of light bark; dark eyes that "
                                   "go over you once, boots to bow, and seem to have learned all they need. "
                                   "\"Nareen. Rayna does the talking. I do the watching.\"")
        return self.menu(game, self.greet())

    def menu(self, game, text):
        f = game.flags

        def tracks():
            return self.menu(game, "\"Three sets of iron-shod feet on the trail beyond the glacier, one of them "
                                   "lighter: their archer. Bear sign by the cave in the north-west, fresh. And "
                                   "somebody walks the shore of the lake every morning, alone, in soft shoes. A "
                                   "woman, I think. Not my business.\"")

        def rayna():
            return self.menu(game, "\"Six years.\" A pause. \"She has pulled me out of trouble four times. I "
                                   "have pulled her out five. She will tell you it is the other way round. She "
                                   "will also tell you about the bear. Do not believe a word of it.\"")

        def spear():
            f["nareen_spear"] = True
            return self.menu(game, "She weighs your question like a stone in her hand. \"Hold it at the balance, "
                                   "not at the end. Draw back until your shoulder burns, let your hip throw it, "
                                   "not your arm, and let go as your hand passes your ear. Aim at the chest. A "
                                   "spear forgives nothing.\"")

        def insult():
            if not self.warned:
                self.warned = True
                return self.menu(game, "Nothing about her moves but her eyes. \"Mind your words. Rayna warns "
                                       "people. I usually do not.\"")
            self.provoke("words")
            return None

        opts = [("What have you seen on the trails?", tracks)]
        if self.companion() is not None:
            opts.append(("How long have you ridden with Rayna?", rayna))
        if not f.get("nareen_spear"):
            opts.append(("How do you throw a spear?", spear))
        opts.append(("Stand aside, girl, and let a ranger pass." if not self.warned else
                     "You do not scare me.", insult))
        opts.append(("Farewell.", None))
        return text, opts

    def grudge_menu(self, game, text):
        def sorry():
            self.grudge = False
            self.warned = True
            return self.menu(game, "A long, flat look. \"Rayna forgives. I remember.\" Then, after a while: "
                                   "\"But you came back to say it. Go on, ranger. Mind your words.\"")
        return text, [("I am sorry for what happened.", sorry), ("Farewell.", None)]


# ====================================================================== friends
class Orc(Bandit):
    """One of the three that hold the trail beyond the glacier: bigger than a man, strong, in iron.
    His spear reaches far."""
    name = "Orc"
    voice = None                    # (orcs have no words for the ranger)
    band = "orcs"
    foe = "orc"
    free = True                     # he lives in the heights, outside the valley's ring
    size = ORC["size"]
    max_health = ORC["health"]
    damage = ORC["damage"]
    run_speed = ORC["run"]
    windup = ORC["windup"]
    recover = ORC["recover"]
    sight = ORC["sight"]
    attack_range = ORC["reach"] - 0.65
    strike_range = ORC["reach"]
    armor = ORC["armor"]
    orc_look, orc_weapon = "orc", "spear"

    def __init__(self, game, cid, x, y, yaw=0.0, leader=None, stops=None, **kw):
        super().__init__(game, cid, x, y, yaw, look=self.orc_look, weapon=self.orc_weapon, **kw)
        self.loot = [("coin", self.rng.randint(16, 28)), ("roast_meat", 1), ("wire", 1)]
        self.leader = leader                # the one he walks behind on patrol
        self.stops = stops or {}            # where on the round he stops: "fire" (a rest) or "turn"
        if self.patrol:
            self.timer = self.rng.uniform(*ORC["rest"]) * 0.5       # (a new game finds them at their fire)

    def loot_verb(self):
        return "Search the orc"

    def walk_patrol(self, dt):
        """The round they keep on the trail (see Creatures.spawn_all for the way)."""
        b = self.body
        lead = self.leader
        if lead is not None and lead.alive and not lead.removed and lead.state == "guard":
            # the second man keeps a few steps behind the first
            d = math.hypot(lead.x - self.x, lead.y - self.y)
            if d > ORC["file"]:
                self.yaw = turn_towards(self.yaw, heading_to(lead.x - self.x, lead.y - self.y), 160.0 * dt)
                self.walk(dt, self.yaw, min(ORC["patrol_speed"] * 1.3, 0.5 + (d - ORC["file"]) * 0.9))
            else:
                self.settle(dt)
                if lead.speed < 0.1:
                    self.yaw = turn_towards(self.yaw, wrap_angle(lead.yaw + 55.0), 50.0 * dt)
                    b.look_h = 24.0 * math.sin(self.game.clock * 0.38 + self.seed % 6)
            return
        self.timer -= dt
        if self.timer > 0.0:
            self.settle(dt)
            b.look_h = 26.0 * math.sin(self.game.clock * 0.42 + self.seed % 6)
            return
        tx, ty = self.patrol[self.patrol_i]
        if math.hypot(tx - self.x, ty - self.y) < 0.9:
            stop = self.stops.get(self.patrol_i)
            if stop == "fire":
                h = self.game.world.sky.hour
                if h >= ORC["night"][0] or h < ORC["night"][1]:
                    self.timer = 10.0                   # by night they stay at their fire
                    self.settle(dt)
                    return
                self.timer = self.rng.uniform(*ORC["rest"])
            elif stop:
                self.timer = self.rng.uniform(3.0, 6.0)
            self.patrol_i = (self.patrol_i + 1) % len(self.patrol)
            self.settle(dt)
            return
        self.yaw = turn_towards(self.yaw, heading_to(tx - self.x, ty - self.y), 160.0 * dt)
        self.walk(dt, self.yaw, ORC["patrol_speed"])

    def take_damage(self, amount, attacker=None, origin=None, kind="melee", zone="body"):
        # his iron takes part of every blow and arrow
        return super().take_damage(amount * (1.0 - self.armor), attacker, origin, kind, zone)


class OrcBrute(Orc):
    """The orc brute (the user's wish, 2026-12-06): the biggest of the orcs, who keeps their fire on the pass.
    Heavy iron armour, a kite shield on his left arm that stops many an arrow from in front, and a heavy sword
    with a jagged edge whose wounds bleed. Like the tower's brute he does no footwork: he comes straight on
    and strikes again and again. His numbers are in stats.ORC_BRUTE."""
    name = "Orc brute"
    foe = "orc_brute"
    size = ORC_BRUTE["size"]
    max_health = ORC_BRUTE["health"]
    damage = ORC_BRUTE["damage"]
    run_speed = ORC_BRUTE["run"]
    windup = ORC_BRUTE["windup"]
    recover = ORC_BRUTE["recover"]
    sight = ORC_BRUTE["sight"]
    attack_range = ORC_BRUTE["reach"] - 0.55
    strike_range = ORC_BRUTE["reach"]
    armor = ORC_BRUTE["armor"]
    footwork = False
    pause = ORC_BRUTE["pause"]
    orc_look, orc_weapon = "orc_brute", "orc_sword"
    catch_msg = "The orc brute catches it on his shield!"

    def __init__(self, game, cid, x, y, yaw=0.0, **kw):
        super().__init__(game, cid, x, y, yaw, **kw)
        self.shield = make_item(game.gfx, "shield_kite")
        self.body.hold_shield(self.shield, ahead=0.05)            # (his big fist would come through it)
        self.loot = [("coin", self.rng.randint(30, 45)), ("roast_meat", 1), ("wire", 2)]

    def catches(self, a, d):
        """Does an arrow (or a thrown thing) flying along d stop in his shield? Only one from in front of
        him, while he fights, and not every one."""
        if self.state == "out" or self.aware < 1.0:
            return False
        came_from = heading_to(-d[0], -d[1])
        if abs(angle_diff(came_from, self.yaw)) > ORC_BRUTE["shield_arc"]:
            return False
        return self.rng.random() < ORC_BRUTE["shield_arrow"]

    def on_death(self, attacker):
        super().on_death(attacker)
        self.loot.append(("shield_kite", 1))


class OrcArcher(Archer):
    name = "Orc archer"
    voice = None
    band = "orcs"
    foe = "orc_archer"
    free = True
    size = ORC["size"] * 0.96
    max_health = ORC["archer_health"]
    sight = ORC["archer_sight"]
    arrow_speed = ORC["arrow_speed"]
    arrow_damage = ORC["arrow_damage"]
    armor = ORC["armor"]

    def __init__(self, game, cid, x, y, yaw=0.0, **kw):
        Bandit.__init__(self, game, cid, x, y, yaw, look="orc_archer", weapon="bow", **kw)
        self.loot = [("coin", self.rng.randint(12, 22)), ("arrow", self.rng.randint(8, 14)), ("feather", 2)]
        self.shot_cd = 0.0
        self.hold = 0.0
        self.loose_t = 0.0

    def loot_verb(self):
        return "Search the orc"

    def take_damage(self, amount, attacker=None, origin=None, kind="melee", zone="body"):
        return super().take_damage(amount * (1.0 - self.armor), attacker, origin, kind, zone)


class Friend(Person):
    friendly = True
    spared = True
    walk_speed = 1.15

    def __init__(self, game, cid, x, y, yaw=0.0, look="hunter", name="Stranger", roam=3.5):
        super().__init__(game, cid, x, y, yaw, look)
        self.name = name
        self.roam = roam
        self.state = "idle"
        self.timer = self.rng.uniform(3.0, 8.0)
        self.target = None
        self.talking = False
        self.talk_t = 0.0

    def ray_hit(self, p0, d, length, pad=0.0):
        return None                    # friends are never struck

    def prompt(self, game):
        return None if getattr(self, "away", False) else "Talk to " + self.name

    # ------------------------------------------------------------------ about the camp
    def go(self, dt, tx, ty, speed=None):
        """A step towards (tx, ty): round the camp fire rather than through it, and a step to the side when
        something stands in the way. Returns the distance that was left before the step."""
        far = math.hypot(tx - self.x, ty - self.y)
        if far < 0.2:
            self.settle(dt)
            return far
        gx, gy = tx, ty
        fx, fy, _fz = self.game.world.fires[0].pos
        ax, ay = tx - self.x, ty - self.y
        if math.hypot(fx - self.x, fy - self.y) < 14.0:
            u = clamp(((fx - self.x) * ax + (fy - self.y) * ay) / max(ax * ax + ay * ay, 1e-6), 0.0, 1.0)
            cx, cy = self.x + ax * u, self.y + ay * u
            off = math.hypot(cx - fx, cy - fy)
            if off < 1.25 and 0.02 < u < 0.98:
                if off < 0.05:                      # (straight through the middle: either side will do)
                    cx, cy, off = fx - ay / far * 0.05, fy + ax / far * 0.05, 0.05
                k = 1.45 / off
                gx, gy = fx + (cx - fx) * k, fy + (cy - fy) * k
        self.yaw = turn_towards(self.yaw, heading_to(gx - self.x, gy - self.y), 220.0 * dt)
        sp = speed or self.walk_speed
        x0, y0 = self.x, self.y
        self.walk(dt, self.yaw, sp if far > 0.5 else min(sp, 0.6))
        moved = math.hypot(self.x - x0, self.y - y0)
        st = getattr(self, "stuck_t", 0.0)
        st = st + dt if moved < 0.3 * sp * dt else max(0.0, st - dt * 0.5)
        if st > 1.5:
            side = 1.0 if int(self.game.clock * 0.5) % 2 else -1.0
            self.walk(dt, wrap_angle(self.yaw + 80.0 * side), sp)
            if st > 6.0:                            # (nothing helps: he is put there)
                self.x, self.y = tx, ty
                st = 0.0
        self.stuck_t = st
        return far

    def to_tent(self, dt, door):
        """On the way into the tent for the night: up from the seat, to its door, and in. True once inside."""
        b = self.body
        b.action = None
        b.look_h = 0.0
        if b.sit > 0.05:
            b.sit = damp(b.sit, 0.0, 6.0, dt)
            if b.sit > 0.3:
                self.settle(dt)
                return False
        if self.talking:
            px, py, _pz = self.game.player.feet()
            self.face(px, py, dt, 220.0)
            self.settle(dt)
            return False
        if self.go(dt, door[0], door[1]) > 0.35:
            return False
        self.into_tent(door)
        return True

    def into_tent(self, door):
        """Gone in: neither seen nor spoken to until the morning."""
        self.away = True
        self.node.hide()
        self.x, self.y = door[0], door[1]
        self.speed = 0.0
        self.body.sit = 0.0
        self.body.action = None
        self.snore_t = self.rng.uniform(2.0, SNORE["every"][1])

    def out_of_tent(self, door):
        """Up again in the morning: out of the tent's door."""
        self.away = False
        self.node.show()
        self.x, self.y = door[0], door[1]
        self.z = self.game.world.physics.ground(self.x, self.y, door[2] + 0.3)
        self.yaw = heading_to(self.game.world.fires[0].pos[0] - self.x, self.game.world.fires[0].pos[1] - self.y)
        self.stuck_t = 0.0
        self.place()

    def snore(self, dt, tent):
        """Asleep in the tent: now and then a snore comes out of it."""
        self.snore_t = getattr(self, "snore_t", 5.0) - dt
        if self.snore_t > 0.0:
            return
        self.snore_t = self.rng.uniform(*SNORE["every"])
        ear = self.game.sound.ear
        if math.hypot(tent[0] - ear[0], tent[1] - ear[1]) < SNORE["reach"]:
            self.game.sound.play("snore", 1.0, (tent[0], tent[1], tent[2] + 0.5), pitch=self.rng.uniform(0.92, 1.06))
            self.game.flags["snore_heard"] = True

    def focus(self):
        return self.x, self.y, self.z + 1.35

    def interact(self, game):
        game.start_dialogue(self)

    def think(self, dt):
        p = self.game.player
        px, py, pz = p.feet()
        b = self.body
        if self.talking:
            self.face(px, py, dt, 220.0)
            self.settle(dt)
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
            return
        b.action = None
        b.look_h = 0.0                          # (people look at the ranger when he talks to them, not before)
        self.timer -= dt
        if self.state == "wander":
            tx, ty = self.target
            if math.hypot(tx - self.x, ty - self.y) < 0.5 or self.timer <= 0.0:
                self.state = "idle"
                self.timer = self.rng.uniform(4.0, 11.0)
                self.settle(dt)
            else:
                h = heading_to(tx - self.x, ty - self.y)
                self.yaw = turn_towards(self.yaw, h, 140.0 * dt)
                self.walk(dt, self.yaw, self.walk_speed)
        else:
            self.settle(dt)
            if self.timer <= 0.0 and self.roam > 0.0:
                a = self.rng.uniform(0.0, math.tau)
                r = self.rng.uniform(1.0, self.roam)
                tx = self.home[0] + math.cos(a) * r
                ty = self.home[1] + math.sin(a) * r
                if self.game.world.terrain.height(tx, ty) > 0.4:
                    self.target = (tx, ty)
                    self.state = "wander"
                    self.timer = 9.0
                else:
                    self.timer = 2.0

    # ------------------------------------------------------------------ talk
    def dialogue(self, game):
        """Returns (text, [(label, action)]); action() returns the next (text, options) or None."""
        return "...", [("Farewell.", None)]


class Hunter(Friend):
    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="hunter", name="Garrick", roam=3.0)
        self.tips = voices.lines("garrick", "tip")
        self.tip_i = 0
        # his evening: the pot, then the log beside Mira (the hours are in stats.py, GARRICK)
        camp = game.world.camp
        self.cook_spot = camp.cook_spot
        self.seat = camp.log_seat2
        self.ladle = make_item(game.gfx, "ladle")
        self.bowl = make_item(game.gfx, "bowl")
        self.spoon = make_item(game.gfx, "spoon")
        self.in_hands = None
        self.doing = "day"                  # day, cook, eat, rest, bed: what he is doing now (or walking to)
        self.work_t = 0.0
        self.door = camp.tent3_door         # his own tent, beyond the path
        self.tent = camp.tent3_pos
        self.away = False                   # asleep in the tent
        self._snap = True

    def due(self):
        """What he should be doing at this hour."""
        h = self.game.world.sky.hour
        if h >= GARRICK["sleep"] or h < GARRICK["wake"]:
            return "bed"
        if GARRICK["cook"] <= h < GARRICK["eat"]:
            return "cook"
        if GARRICK["eat"] <= h < GARRICK["rest"]:
            return "eat"
        if GARRICK["rest"] <= h < GARRICK["sleep"]:
            return "rest"
        return "day"

    def _things(self, what):
        """What he has in his hands: the long spoon (cook), a bowl and a spoon (eat), or nothing."""
        if what == self.in_hands:
            return
        self.in_hands = what
        b = self.body
        b.hold("r", None)
        b.hold("l", None)
        if what == "cook":
            b.hold("r", self.ladle, hpr=(0, 0, 0))
        elif what == "eat":
            b.hold("l", self.bowl, hpr=(0.0, 0.0, 90.0), pos=(0.022, 0.0, 0.0))
            b.hold("r", self.spoon, hpr=(0, 0, 0))

    def _pot(self, flag):
        """The camp's own pot over the fire (the ranger cannot take it down, but he may cook in it)."""
        fire = self.game.world.fires[0]
        if flag and fire.pot is None and fire.lit:
            fire.hang_pot("camp")
        elif not flag and fire.pot == "camp":
            fire.take_pot()

    def snap(self):
        """Put him where he should be right now (a new game, a loaded one, after the ranger has slept)."""
        self._snap = False
        want = self.due()
        self.doing = want
        b = self.body
        if want == "bed":
            self._things(None)
            self._pot(False)
            self.into_tent(self.door)
            self.state = "idle"
            self.place()
            return
        if self.away:
            self.out_of_tent(self.door)
        if want == "day":
            self.x, self.y = self.home
            self.z = self.game.world.physics.ground(self.x, self.y, self.cook_spot[2] + 0.3)
        if want == "cook":
            self.x, self.y, self.z, self.yaw = self.cook_spot
        elif want in ("eat", "rest"):
            self.x, self.y, self.z, self.yaw = self.seat
        b.sit = 1.0 if want in ("eat", "rest") else 0.0
        self._things(want if want in ("cook", "eat") else None)
        self._pot(want != "day")
        self.speed = 0.0
        self.state = "idle"
        self.place()

    def think(self, dt):
        if self._snap:
            self.snap()
        want = self.due()
        b = self.body
        if self.away:
            if want == "bed":
                self.snore(dt, self.tent)
                return
            self.out_of_tent(self.door)                 # morning (the day's own start takes the pot down)
        if want == "bed":
            if self.doing != "bed":
                self.doing = "bed"
                self._things(None)
                self._pot(False)                        # (he takes the camp's pot down for the night)
            self.to_tent(dt, self.door)
            return
        if want == "day":
            if self.doing != "day":
                self.doing = "day"
                self._things(None)
                self._pot(False)
                self.state = "idle"
                self.timer = 2.0
            b.sit = damp(b.sit, 0.0, 6.0, dt)
            super().think(dt)
            return
        self.doing = want
        spot = self.cook_spot if want == "cook" else self.seat
        seated = want in ("eat", "rest")
        p = self.game.player
        px, py, _pz = p.feet()
        far = math.hypot(spot[0] - self.x, spot[1] - self.y)
        if far > 0.22 and not (seated and b.sit > 0.5 and far < 0.6):
            # on his way there, round the fire
            b.sit = damp(b.sit, 0.0, 8.0, dt)
            b.action = None
            b.look_h = 0.0
            self._things(None)
            if self.talking:
                self.face(px, py, dt, 220.0)
                self.settle(dt)
                return
            fx, fy, _fz = self.game.world.fires[0].pos
            tx, ty = spot[0], spot[1]
            # (a straight line that would lead through the fire goes round it instead)
            ax, ay = tx - self.x, ty - self.y
            u = clamp(((fx - self.x) * ax + (fy - self.y) * ay) / max(ax * ax + ay * ay, 1e-6), 0.0, 1.0)
            cx, cy = self.x + ax * u, self.y + ay * u
            off = math.hypot(cx - fx, cy - fy)
            if off < 1.25 and 0.02 < u < 0.98:
                k = 1.45 / max(off, 0.05)
                tx, ty = fx + (cx - fx) * k, fy + (cy - fy) * k
            self.yaw = turn_towards(self.yaw, heading_to(tx - self.x, ty - self.y), 200.0 * dt)
            self.walk(dt, self.yaw, self.walk_speed if far > 0.5 else 0.6)
            return
        # there
        self.x, self.y = spot[0], spot[1]
        self.settle(dt)
        self.z = spot[2]
        self.yaw = turn_towards(self.yaw, spot[3], 200.0 * dt)
        b.sit = damp(b.sit, 1.0 if seated else 0.0, 6.0, dt)
        self._pot(True)
        turn = angle_diff(heading_to(px - self.x, py - self.y), self.yaw)
        b.look_h = damp(b.look_h, clamp(turn, -70.0, 70.0) if self.talking else 0.0, 5.0, dt)
        if self.talking:
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
            return
        self.work_t += dt
        if want == "cook":
            self._things("cook")
            b.action = "cook"
            b.action_t = (self.work_t * 0.42) % 1.0
        elif want == "eat":
            self._things("eat")
            b.action = "eat"
            b.action_t = (self.work_t / 5.5) % 1.0
        else:
            self._things(None)
            b.action = None

    def from_save(self, d):
        super().from_save(d)
        self._snap = True

    def dialogue(self, game):
        f = game.flags
        if not f.get("hunter_met"):
            f["hunter_met"] = True

            def gift():
                game.give("arrow", 12)
                return self.menu(game, voices.line("garrick", "after_gift"))
            return (voices.line("garrick", "met"),
                    [("Go on.", lambda: (voices.line("garrick", "gift"), [("My thanks.", gift)]))])
        if game.creatures.hostiles_left() == 0 and not f.get("tower_reward"):
            f["tower_reward"] = True

            def reward():
                game.give("coin", 40)
                game.give("arrow", 15)
                return self.menu(game, voices.line("garrick", "after_tower"))
            return voices.line("garrick", "tower"), [("It was nothing.", reward)]
        self.greeted = voices.pick("garrick", "back", getattr(self, "greeted", None))
        return self.menu(game, voices.line("garrick", self.greeted))

    def menu(self, game, text):
        def trade():
            game.pending_trade = "garrick"
            return None

        def tip():
            t = self.tips[self.tip_i % len(self.tips)]
            self.tip_i += 1
            return self.menu(game, t)

        def cook():
            game.learn("stew", "porridge")
            return self.menu(game, voices.line("garrick", "cook"))

        def way_up():
            game.flags["pass_told"] = True
            return self.menu(game, voices.line("garrick", "way_up"))
        opts = [("Show me what you have to trade.", trade)]
        if not {"stew", "porridge"} <= game.recipes:
            opts.append(("Can you teach me to cook?", cook))
        if not game.flags.get("pass_told"):
            opts.append(("Is there a way up into the mountains?", way_up))
        return text, opts + [("Any advice?", tip), ("Farewell.", None)]


class Herbalist(Friend):
    """Mira. By day she gathers what grows at the lake. When the sun starts to set she walks to the
    camp, sits by the fire with her father and sleeps in their tent; in the morning she goes back
    to the lake (the hours are in stats.py, MIRA)."""

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="herbalist", name="Mira", roam=5.0)
        camp = game.world.camp
        self.lake = (x, y, yaw)
        self.seat = camp.log_seat           # (x, y, z, the way she faces)
        self.tent = camp.tent2_pos
        self.door = camp.tent2_door
        # the way along the foot paths, from the lake to the fire
        self.route = [(22.5, -39.5), (8.0, -44.6), (-8.5, -40.6), (-13.0, -49.0), (-17.0, -56.0),
                      (self.seat[0] + 1.0, self.seat[1] + 2.2)]
        self.where = "lake"                 # lake, to_camp, camp, to_tent, tent, to_seat, to_lake
        self.leg = 0
        self.stuck_t = 0.0
        self.away = False                   # asleep in the tent: neither seen nor spoken to
        self.flute = make_item(game.gfx, "flute")
        self.has_flute = False
        self.flute_t = 4.0                  # seconds until she plays the next few bars
        self.flute_on = 0.0                 # seconds of the bars she is playing
        self.sway = 0.0
        pts = [(x, y)] + self.route
        self.way = sum(math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts[:-1], pts[1:]))
        self._snap = True                   # at the first step she is put where the hour says

    def lead(self):
        """The hours her way between the lake and the camp takes (so that she is back when she should be)."""
        per_hour = self.game.gfx.settings["day_length"] * 60.0 / 24.0       # seconds an hour of the day lasts
        if per_hour <= 0.0:
            return 0.0                          # (the clock stands still)
        return min(2.0, self.way / MIRA["walk"] / per_hour * 1.08)

    def due(self):
        """Where she should be at this hour."""
        h = self.game.world.sky.hour
        back = MIRA["to_camp"] - self.lead()
        if MIRA["to_lake"] <= h < back:
            return "lake"
        if MIRA["wake"] <= h < MIRA["to_lake"] or back <= h < MIRA["sleep"]:
            return "camp"
        return "tent"

    def snap(self):
        """Put her where she should be right now (a new game, a loaded one, after the ranger has slept)."""
        self._snap = False
        want = self.due()
        b = self.body
        if want == "tent":
            self.into_tent(self.door)
        elif self.away:
            self.out_of_tent(self.door)
        self.where = want
        self.leg = 0
        self.stuck_t = 0.0
        if want == "lake":
            self.x, self.y, self.yaw = self.lake
            self.z = self.game.world.physics.ground(self.x, self.y, self.game.world.terrain.height(self.x, self.y) + 0.3)
            self.home = (self.x, self.y)
            self.state = "idle"
            b.sit = 0.0
        elif want == "camp":
            self._sit_down()
            b.sit = 1.0
        self.speed = 0.0
        self.place()

    def _sit_down(self):
        self.x, self.y, self.z = self.seat[0], self.seat[1], self.seat[2]
        self.speed = 0.0

    def _flute(self, flag):
        """Take the flute in the hands, or put it away."""
        if flag == self.has_flute:
            return
        self.has_flute = flag
        if flag:
            self.body.hold("r", self.flute, hpr=(180.0, 0.0, 0.0), pos=(0.000, 0.235, 0.000))
        else:
            self.body.hold("r", None)

    def _travel(self, dt, pts):
        """A step along the way. True when its end is reached."""
        if self.leg >= len(pts):
            return True
        tx, ty = pts[self.leg]
        if math.hypot(tx - self.x, ty - self.y) < 1.1:
            self.leg += 1
            return self.leg >= len(pts)
        b = self.body
        b.look_h = 0.0
        b.action = None
        self.yaw = turn_towards(self.yaw, heading_to(tx - self.x, ty - self.y), 200.0 * dt)
        x0, y0 = self.x, self.y
        self.walk(dt, self.yaw, MIRA["walk"])
        moved = math.hypot(self.x - x0, self.y - y0)
        self.stuck_t = self.stuck_t + dt if moved < 0.3 * MIRA["walk"] * dt else max(0.0, self.stuck_t - dt * 0.5)
        if self.stuck_t > 2.0:
            # something stands in the way: a step to the side; and if that does not help, on to the next mark
            side = 1.0 if int(self.game.clock * 0.5) % 2 else -1.0
            self.walk(dt, wrap_angle(self.yaw + 80.0 * side), MIRA["walk"])
            if self.stuck_t > 5.0:
                self.leg += 1
                self.stuck_t = 0.0
        return False

    def think(self, dt):
        if self._snap:
            self.snap()
        game = self.game
        p = game.player
        b = self.body
        want = self.due()
        w = self.where
        px, py, _pz = p.feet()
        if w == "tent":
            if want != "tent":                          # morning: out of the tent, and to the fire
                self.out_of_tent(self.door)
                self.where = "to_seat"
            return
        if w == "to_tent":
            if want != "tent":
                self.where = "to_seat"
            elif self.to_tent(dt, self.door):
                self.where = "tent"
            return
        if w == "to_seat":
            if want == "lake":
                self.where = "to_lake"
                self.leg = 0
                self.stuck_t = 0.0
            elif self.talking:
                self.face(px, py, dt, 220.0)
                self.settle(dt)
            elif self.go(dt, self.seat[0], self.seat[1], MIRA["walk"] * 0.7) < 0.35:
                self.where = "camp"
                self._sit_down()
            return
        if w == "camp":
            b.sit = damp(b.sit, 1.0, 6.0, dt)
            self._sit_down()
            self.yaw = turn_towards(self.yaw, self.seat[3], 160.0 * dt)
            turn = angle_diff(heading_to(px - self.x, py - self.y), self.yaw)
            b.look_h = damp(b.look_h, clamp(turn, -70.0, 70.0) if self.talking else 0.0, 5.0, dt)
            if self.talking:
                self._flute(False)
                self.talk_t += dt
                b.action = "talk"
                b.action_t = (self.talk_t * 0.45) % 1.0
                return
            b.action = None
            if want == "camp" and game.world.sky.hour >= 12.0:
                # the evening by the fire: she plays her flute, a few bars at a time
                self._flute(True)
                self.flute_t -= dt
                if self.flute_t <= 0.0:
                    self.flute_t = self.rng.uniform(11.0, 16.0)
                    self.flute_on = 7.5
                    self.game.sound.play("flute", 1.0, (self.x, self.y, self.z + 1.0), vary=0.0)
                    self.game.flags["flute_heard"] = True
                self.flute_on -= dt
                b.action = "flute"
                self.sway += dt * (0.5 if self.flute_on > 0.0 else 0.12)
                b.action_t = self.sway % 1.0
            else:
                self._flute(False)
            if want == "tent":
                self._flute(False)
                self.where = "to_tent"
            elif want == "lake":
                self.where = "to_lake"
                self.leg = 0
                self.stuck_t = 0.0
            return
        b.sit = damp(b.sit, 0.0, 6.0, dt)
        if self.talking:
            super().think(dt)
            return
        if w == "lake":
            if want == "lake":
                super().think(dt)
                return
            self.where = w = "to_camp"
            self.leg = 0
            self.stuck_t = 0.0
            self.state = "idle"
        if w == "to_camp":
            if want == "lake":                          # (the hour was turned back)
                self.where = "to_lake"
                self.leg = 0
            elif self._travel(dt, self.route):
                self.where = "camp"
                self._sit_down()
            return
        if w == "to_lake":
            back = self.route[-2::-1] + [(self.lake[0], self.lake[1])]
            if self._travel(dt, back):
                self.where = "lake"
                self.home = (self.lake[0], self.lake[1])
                self.state = "idle"
                self.timer = 3.0

    def from_save(self, d):
        super().from_save(d)
        self._snap = True

    def dialogue(self, game):
        f = game.flags
        if not f.get("mira_met"):
            f["mira_met"] = True

            def gift():
                game.give("herb", 2)
                return self.menu(game, voices.line("mira", "after_gift"))
            return voices.line("mira", "met"), [("Thank you.", gift)]
        place = "camp" if self.where == "camp" else "lake"
        self.greeted = voices.pick("mira", place, getattr(self, "greeted", None))
        return self.menu(game, voices.line("mira", self.greeted))

    def menu(self, game, text):
        inv = game.player.inventory
        f = game.flags
        opts = []
        if not f.get("mira_caps") and inv.count("mushroom") >= 4:
            def brew():
                inv.remove("mushroom", 4)
                f["mira_caps"] = True
                game.give("potion", 1)
                game.learn("potion")
                return self.menu(game, voices.line("mira", "brew"))
            opts.append(("Here are four brown caps for you.", brew))

        def trade():
            game.pending_trade = "mira"
            return None

        def lore():
            f["purse_told"] = True
            f["snake_told"] = True
            return self.menu(game, voices.line("mira", "lore"))

        def remedies():
            game.learn("bandage", "antidote", "acorn_brew")
            return self.menu(game, voices.line("mira", "remedies"))
        if not {"bandage", "antidote", "acorn_brew"} <= game.recipes:
            opts.append(("Can you teach me a remedy?", remedies))
        elif "rose_tea" not in game.recipes:
            def tea():
                game.learn("rose_tea")
                return self.menu(game, voices.line("mira", "tea"))
            opts.append(("Is there something for a tired man?", tea))
        want = SNAKE_QUEST["hides"]
        if inv.count("snake_hide") and not f.get("mira_snakes"):
            def hides():
                n = inv.count("snake_hide")
                if n < want:
                    f["snake_told"] = True
                    return self.menu(game, "One adder skin. Good; bring me %s and I pay for them."
                                     % ("another" if want - n == 1 else "%d more" % (want - n)))
                inv.remove("snake_hide", want)
                f["mira_snakes"] = True
                game.give("antidote", SNAKE_QUEST["antidotes"])
                game.give("coin", SNAKE_QUEST["coins"])
                return self.menu(game, "She turns the skins over in her hands, pleased. \"Fine skins. The venom "
                                       "glands I boil down for my anti-poison; the skins dry nicely for a belt. "
                                       "Here: two flasks of anti-poison for you, you will want them, and %d "
                                       "silver.\"" % SNAKE_QUEST["coins"])
            opts.append(("I have adder skins for you.", hides))
        if inv.count("moonshine") and not {"moon_draught", "moon_ward"} <= game.recipes:
            def moon():
                game.learn("moon_draught", "moon_ward")
                return self.menu(game, "Blue moonshine! I have held it in my hands twice in my life. It grows only "
                                       "high up by the mountain paths, and you find it at night, when the moon is "
                                       "up and it shines like a star fallen into the grass. Two things I know to "
                                       "make with it. A moonlight draught: steep the flower in a healing draught "
                                       "with a drop of water over the fire; it heals at once, closes every wound "
                                       "and drives out poison. And a starlight ward: the flower with two "
                                       "chanterelles, a piece of honeycomb and water. For a while after it, blows "
                                       "hardly hurt you. Keep the flowers dry, and do not waste them.")
            opts.append(("I found a blue flower that shines in the night.", moon))
        if f.get("mira_caps") and "potion" not in game.recipes:
            # (for a game saved before she showed how the draught is brewed)
            def draught():
                game.learn("potion")
                return self.menu(game, voices.line("mira", "draught"))
            opts.append(("How do you brew the healing draught?", draught))
        opts += [("Show me what you have to trade.", trade), ("What grows here?", lore), ("Farewell.", None)]
        return text, opts


class Elder(Friend):
    """Oswin, Mira's father: an old ranger, still tough. He sits on the stump by the camp fire and carves."""

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="elder", name="Oswin", roam=0.0)
        self.seat = game.world.camp.stump_seat
        self.x, self.y, self.z = self.seat[0], self.seat[1], self.seat[2]
        self.yaw = self.seat[3]
        self.body.sit = 1.0
        self.knife = make_item(game.gfx, "knife")
        self.pipe = make_item(game.gfx, "pipe")
        self.in_hand = "knife"
        self.body.hold("r", self.knife, hpr=(0, 0, 0))
        self.body.hold("l", make_item(game.gfx, "carving"), hpr=(0, -90, 0), pos=(0.0, 0.03, 0.0))
        self.carve_t = 0.0
        self.wisp_t = 0.0
        self.door = game.world.camp.tent2_door      # (the tent he shares with Mira)
        self.tent = game.world.camp.tent2_pos
        self.away = False
        self.where = "seat"                         # seat, to_bed, bed, to_seat
        self._snap = True
        self.tales = voices.lines("oswin", "tale")
        self.tale_i = 0
        self.place()

    def due(self):
        h = self.game.world.sky.hour
        return "bed" if h >= OSWIN["sleep"] or h < OSWIN["wake"] else "seat"

    def snap(self):
        """Put him where he should be right now (a new game, a loaded one, after the ranger has slept)."""
        self._snap = False
        if self.due() == "bed":
            self.into_tent(self.door)
            self.where = "bed"
            return
        if self.away:
            self.out_of_tent(self.door)
        self.where = "seat"
        self.x, self.y, self.z = self.seat[0], self.seat[1], self.seat[2]
        self.yaw = self.seat[3]
        self.body.sit = 1.0
        self.place()

    def think(self, dt):
        if self._snap:
            self.snap()
        p = self.game.player
        px, py, _pz = p.feet()
        b = self.body
        want = self.due()
        if self.where == "bed":
            if want == "bed":
                self.snore(dt, self.tent)
                return
            self.out_of_tent(self.door)                 # morning: out, and back to his stump
            self.where = "to_seat"
        if self.where in ("seat", "to_bed") and want == "bed":
            self.where = "to_bed"
            if self.to_tent(dt, self.door):
                self.where = "bed"
            return
        if self.where == "to_seat":
            b.action = None
            b.look_h = 0.0
            if self.talking:
                self.face(px, py, dt, 220.0)
                self.settle(dt)
                return
            if self.go(dt, self.seat[0], self.seat[1], 0.8) > 0.3:
                return
            self.where = "seat"
        self.x, self.y, self.z = self.seat[0], self.seat[1], self.seat[2]
        self.speed = 0.0
        self.yaw = turn_towards(self.yaw, self.seat[3], 200.0 * dt)
        b.sit = damp(b.sit, 1.0, 6.0, dt)
        turn = angle_diff(heading_to(px - self.x, py - self.y), self.yaw)
        b.look_h = damp(b.look_h, clamp(turn, -70.0, 70.0) if self.talking else 0.0, 5.0, dt)
        if self.talking:
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
        elif self.smoking():
            # the evening pipe: the work rests on his knee, the pipe goes to his mouth now and then
            self._hold("pipe")
            self.carve_t += dt
            cycle = (self.carve_t % 7.0) / 7.0
            b.action = "smoke"
            b.action_t = cycle
            fx_ = self.game.effects
            m = b.hand_world("r")
            to_world = self.node.getMat(self.game.gfx.render)
            if cycle < 0.56 <= cycle + dt / 7.0:    # the draw is done: he blows the smoke out
                head = to_world.xformPoint(LPoint3f(0.0, 0.16, 1.10))
                fwd = to_world.xformVec(LVector3f(0.0, 1.0, 0.0))
                fx_.pipe_smoke((head[0], head[1], head[2]), (fwd[0] * 0.4, fwd[1] * 0.4, 0.0), 6, 0.06)
            self.wisp_t -= dt
            if self.wisp_t <= 0.0:                  # and a thread of it rises from the bowl all the while
                self.wisp_t = 0.5
                bowl = to_world.xformPoint(LPoint3f(m.getCell(3, 0), m.getCell(3, 1), m.getCell(3, 2) + 0.03))
                fx_.pipe_smoke((bowl[0], bowl[1], bowl[2]), (0.0, 0.0, 0.0), 1, 0.035)
        else:
            self._hold("knife")
            self.carve_t += dt
            b.action = "carve"
            b.action_t = (self.carve_t * 0.75) % 1.0

    def smoking(self):
        """From the evening on he smokes his pipe, until the night is old."""
        h = self.game.world.sky.hour
        return h >= MIRA["to_camp"] or h < 1.0

    def _hold(self, what):
        if self.in_hand == what:
            return
        self.in_hand = what
        if what == "pipe":                  # by the bowl, the stem to the mouth, the bowl upright
            self.body.hold("r", self.pipe, hpr=(0.0, 180.0, 0.0), pos=(0.0, 0.015, 0.02))
        else:
            self.body.hold("r", self.knife, hpr=(0, 0, 0))
        (self.knife if what == "pipe" else self.pipe).detachNode()

    def from_save(self, d):
        super().from_save(d)
        self.x, self.y, self.z = self.seat[0], self.seat[1], self.seat[2]
        self.yaw = self.seat[3]
        self.place()
        self._snap = True

    def dialogue(self, game):
        f = game.flags
        if not f.get("oswin_met"):
            f["oswin_met"] = True
            return (voices.line("oswin", "met"),
                    [("You were a ranger?", lambda: self.menu(game, voices.line("oswin", "met_2")))])
        self.greeted = voices.pick("oswin", "back", getattr(self, "greeted", None))
        return self.menu(game, voices.line("oswin", self.greeted))

    def menu(self, game, text):
        def stew():
            game.learn("ranger_stew")
            return self.menu(game, voices.line("oswin", "stew"))

        def fletch():
            game.flags["fletch_told"] = True
            # (the last sentence names the player's own key: it is written, not spoken)
            return self.menu(game, voices.line("oswin", "fletch") + " The key %s puts the other kind on the string."
                             % game.key_label("arrows"))

        def trap():
            game.flags["trap_told"] = True
            return self.menu(game, voices.line("oswin", "trap"))

        def bow():
            game.flags["bow_told"] = True
            return self.menu(game, voices.line("oswin", "bow"))

        def tale():
            t = self.tales[self.tale_i % len(self.tales)]
            self.tale_i += 1
            if "silver mine" in t:
                game.flags["mine_told"] = True
            if "orcs" in t:
                game.flags["orcs_told"] = True
            return self.menu(game, t)

        def carving():
            return self.menu(game, voices.line("oswin", "carving"))
        opts = []
        if "ranger_stew" not in game.recipes:
            opts.append(("What did rangers eat?", stew))
        if not game.flags.get("fletch_told"):
            opts.append(("Can you show me how arrows are made?", fletch))
        elif not game.flags.get("trap_told"):
            opts.append(("How do I catch small game?", trap))
        elif not game.flags.get("bow_told"):
            opts.append(("Can a bow be made better?", bow))
        return text, opts + [("Tell me something I should know.", tale), ("What are you carving?", carving),
                             ("Farewell.", None)]


# ====================================================================== Bjorn, the barbarian
# (fitted by screenshots) his round shield on his back, its face outward, and his battle axe across his back
# behind it, its head over his right shoulder; in a fight the axe in his right hand, the shield on his left arm
BJORN_SHIELD_HPR = (180.0, 0.0, 0.0)
BJORN_SHIELD_POS = (0.0, -0.21, 0.02)
BJORN_AXE_BACK_HPR = (-90.0, 55.0, 90.0)
BJORN_AXE_BACK_POS = (-0.14, -0.29, -0.20)
BJORN_FIGHT = dict(look=18.0, leash=30.0, reach=2.0, damage=32.0, swing=1.15, hit=0.62, pause=(0.3, 0.8),
                   run=4.6)


class Bjorn(Friend):
    """Bjorn, Halvar's son, a barbarian from the north (the user's wish, 2026-12-06): a big, strong, bald
    man with a short black beard, a tattoo over the left side of his face and his scalp and on his arms. He
    stands by the pass trail where it starts to climb, his big battle axe in his hand and his round shield on
    his back, and talks with the ranger in a deep voice (voices.py, "bjorn")."""
    size = 1.07                     # (big: a head over most men)
    free = True                     # (out on the trail, beyond the valley's ring)

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="barbarian", name="Bjorn", roam=0.0)
        self.post_yaw = yaw
        self.axe = make_item(game.gfx, "battleaxe")
        self.shield = make_item(game.gfx, "shield_round")
        self.armed = None
        self.foe = None                     # whom he is fighting
        self.swing_t = -1.0                 # seconds into his blow (-1: none under way)
        self.struck = False
        self.cool = 0.0
        self.scan_t = 0.0
        self._arm(False)

    def _arm(self, flag):
        """The axe and the shield in his hands for a fight, or on his back again."""
        if flag == self.armed:
            return
        self.armed = flag
        b = self.body
        if flag:
            b.hold("back", None)
            b.hold("back2", None)
            b.hold("r", self.axe, hpr=(0.0, 0.0, 0.0))
            b.hold_shield(self.shield)
            b.stance = "armed"
            self.game.sound.play("swing_heavy", 0.5, (self.x, self.y, self.z + 1.3), 0.7)
        else:
            b.hold("r", None)
            b.hold("l", None)
            b.hold("back", self.shield, hpr=BJORN_SHIELD_HPR, pos=BJORN_SHIELD_POS, joint=CHEST)
            b.hold("back2", self.axe, hpr=BJORN_AXE_BACK_HPR, pos=BJORN_AXE_BACK_POS, joint=CHEST)
            b.stance = "idle"
        b.action = None

    def _find_foe(self):
        """The nearest enemy who is after somebody (or close by), not far from his place."""
        best, best_d = None, BJORN_FIGHT["look"]
        hx, hy = self.home
        for c in self.game.creatures.all:
            if c is self or c.removed or not c.alive or not getattr(c, "hostile", False) or c.spared:
                continue
            d = math.hypot(c.x - self.x, c.y - self.y)
            hunting = getattr(c, "hunting", None)
            busy = hunting() if callable(hunting) else d < 8.0
            if busy and d < best_d and math.hypot(c.x - hx, c.y - hy) < BJORN_FIGHT["leash"]:
                best, best_d = c, d
        return best

    def think(self, dt):
        self.scan_t -= dt
        if self.scan_t <= 0.0 and not self.talking:
            self.scan_t = 0.3
            if self.foe is None or not self.foe.alive or self.foe.removed:
                self.foe = self._find_foe()
        if self.foe is not None and not self.talking:
            self._fight(dt)
            return
        if self.swing_t >= 0.0 or self.armed:
            self.swing_t = -1.0
            self._arm(False)
        hx, hy = self.home
        if not self.talking and math.hypot(hx - self.x, hy - self.y) > 0.6:
            self.yaw = turn_towards(self.yaw, heading_to(hx - self.x, hy - self.y), 200.0 * dt)
            self.walk(dt, self.yaw, self.walk_speed)                            # back to his place
            return
        super().think(dt)
        if not self.talking and math.hypot(self.game.player.x - self.x, self.game.player.y - self.y) > 6.0:
            self.yaw = turn_towards(self.yaw, self.post_yaw, 40.0 * dt)     # he watches the trail

    def _fight(self, dt):
        fb = BJORN_FIGHT
        c = self.foe
        hx, hy = self.home
        if not c.alive or c.removed or math.hypot(c.x - hx, c.y - hy) > fb["leash"] + 5.0:
            self.foe = None
            return
        self._arm(True)
        b = self.body
        self.cool = max(0.0, self.cool - dt)
        d = math.hypot(c.x - self.x, c.y - self.y)
        to = heading_to(c.x - self.x, c.y - self.y)
        if self.swing_t >= 0.0:                             # a blow under way
            self.swing_t += dt
            t = self.swing_t / fb["swing"]
            b.action, b.action_t = "slash", min(1.0, t)
            self.yaw = turn_towards(self.yaw, to, 200.0 * dt)
            self.settle(dt)
            if not self.struck and t >= fb["hit"]:
                self.struck = True
                if d < fb["reach"] + 0.4 and abs(angle_diff(to, self.yaw)) < 60.0:
                    c.take_damage(fb["damage"], self, (self.x, self.y, self.z + 1.3), "melee", "body")
                    self.game.sound.play("hit_flesh", 1.0, (c.x, c.y, c.z + 1.1), 0.9)
            if t >= 1.0:
                self.swing_t = -1.0
                b.action = None
                self.cool = self.rng.uniform(*fb["pause"])
            return
        self.yaw = turn_towards(self.yaw, to, 360.0 * dt)
        if d > fb["reach"]:
            self.walk(dt, self.yaw, fb["run"] if d > 3.0 else 2.0)
            return
        self.settle(dt)
        if self.cool <= 0.0 and abs(angle_diff(to, self.yaw)) < 30.0:
            self.swing_t = 0.0
            self.struck = False
            self.game.sound.play("swing_heavy", 1.0, (self.x, self.y, self.z + 1.3), 0.85)

    def _say(self, game, key, before="", after=""):
        return '%s"%s"%s' % (before, voices.line("bjorn", key), after)

    def prompt(self, game):
        return None if self.foe is not None else super().prompt(game)

    def dialogue(self, game):
        f = game.flags
        if not f.get("bjorn_met"):
            f["bjorn_met"] = True
            text = self._say(game, "met", "A huge bald man looks you over from under a heavy brow, the haft of a "
                                          "battle axe standing over his shoulder. Dark marks run over half his face "
                                          "and up over his scalp. He grins through a short black beard. ")
        else:
            self.greet_k = voices.pick("bjorn", "back", getattr(self, "greet_k", None))
            text = self._say(game, self.greet_k, "Bjorn looks down at you. ")
        return self.menu(game, text)

    def menu(self, game, text):

        def say(key, before=""):
            return lambda: self.menu(game, self._say(game, key, before))

        tower = "tower_done" if game.creatures.hostiles_left() == 0 else "tower"
        return text, [("Who are you?", say("who")),
                      ("What are the marks on your face?", say("marks", "He touches the dark lines on his cheek. ")),
                      ("What do you know of the tower?", say(tower)),
                      ("What lies beyond the pass?", say("pass")),
                      ("Farewell.", lambda: (self._say(game, "bye"), [("Leave.", None)]))]


class Stranger(Friend):
    """The one who waits on the lookout. He watches the eagles; what he asks of the ranger, and what
    becomes of him, is the quest of the third eagle (see also wildlife.py and Game._places)."""

    free = True                     # (the lookout lies outside the valley's ring)

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="stranger", name="Stranger", roam=0.0)
        self.view_yaw = yaw
        # his day: at the wall, looking out; the evening on the log by his fire, with his pipe and a
        # song now and then; the night on his bed beside the fire (the hours are in stats.py, STRANGER)
        lm = game.world.landmarks
        self.stand = (self.x, self.y, self.z, yaw)
        self.seat = lm.stranger_seat
        self.bed = lm.stranger_bed
        fx, fy = heading_vec(self.bed[3])
        self.bed_spot = (self.bed[0] + fx * 0.45, self.bed[1] + fy * 0.45, self.bed[2], self.bed[3])
        self.pipe = make_item(game.gfx, "pipe")
        self.has_pipe = False
        self.doing = "day"                  # day, fire, doze, sleep: what he is doing now (or walking to)
        self.asleep = False                 # on his bed, or nodding on the log: he is not spoken to
        self.song_t = 6.0                   # seconds until he sings the next few bars
        self.sing = 0.0                     # seconds of the bars he is singing
        self.smoke_t = 0.0
        self.wisp_t = 0.0
        self.sway = 0.0
        self._snap = True

    def due(self):
        """What he should be doing at this hour."""
        h = self.game.world.sky.hour
        if h >= STRANGER["sleep"] or h < STRANGER["wake"]:
            return "sleep"
        return "fire" if h >= STRANGER["fire"] else "day"

    def _due_now(self):
        """The same, but he does not lie down on a bed the ranger is lying on, nor in the middle of a talk."""
        want = self.due()
        if want == "sleep" and self.doing != "sleep":
            p = self.game.player
            if self.talking:
                return "fire"
            if math.hypot(p.x - self.bed[0], p.y - self.bed[1]) < 1.4:
                return "doze"
        return want

    def in_bed(self):
        return self.doing == "sleep" and self.body.lie > 0.2 and not self.removed

    def prompt(self, game):
        return None if self.asleep else super().prompt(game)

    def _pipe(self, flag):
        """Take the pipe in the hand, or put it away."""
        if flag == self.has_pipe:
            return
        self.has_pipe = flag
        if flag:
            self.body.hold("r", self.pipe, hpr=(0.0, 180.0, 0.0), pos=(0.0, 0.015, 0.02))
        else:
            self.body.hold("r", None)
            self.pipe.detachNode()

    def snap(self):
        """Put him where he should be right now (a new game, a loaded one, after the ranger has slept)."""
        self._snap = False
        if self.removed:
            return
        want = self._due_now()
        self.doing = want
        b = self.body
        spot = self.stand if want == "day" else (self.bed_spot if want == "sleep" else self.seat)
        self.x, self.y, self.z, self.yaw = spot
        b.sit = 1.0 if want in ("fire", "doze") else 0.0
        b.lie = 1.0 if want == "sleep" else 0.0
        b.action = None
        b.look_p = 0.0
        self._pipe(want == "fire")
        self.asleep = want in ("sleep", "doze")
        self.sing = 0.0
        self.speed = 0.0
        self.state = "idle"
        self.place()

    def think(self, dt):
        if self._snap:
            self.snap()
        game = self.game
        b = self.body
        p = game.player
        px, py, _pz = p.feet()
        want = self._due_now()
        if want == "day":
            if self.doing != "day":
                self.doing = "day"
                self._pipe(False)
                self.asleep = False
                self.state = "idle"
            b.lie = damp(b.lie, 0.0, 3.0, dt)
            b.sit = damp(b.sit, 0.0, 6.0, dt)
            b.look_p = damp(b.look_p, 0.0, 4.0, dt)
            if b.lie > 0.05:
                self.settle(dt)                         # he gets up
                return
            sx, sy = self.stand[0], self.stand[1]
            far = math.hypot(sx - self.x, sy - self.y)
            if far > 0.3 and not self.talking:
                b.action = None
                self.yaw = turn_towards(self.yaw, heading_to(sx - self.x, sy - self.y), 200.0 * dt)
                self.walk(dt, self.yaw, self.walk_speed if far > 0.6 else 0.6)
                return
            super().think(dt)
            if not self.talking and math.hypot(p.x - self.x, p.y - self.y) >= 5.5:
                self.yaw = turn_towards(self.yaw, self.view_yaw, 40.0 * dt)       # he looks out over the valley
            return
        self.doing = want
        lying = want == "sleep"
        spot = self.bed_spot if lying else self.seat
        far = math.hypot(spot[0] - self.x, spot[1] - self.y)
        there = far <= 0.22 or (lying and b.lie > 0.5) or (not lying and b.sit > 0.5 and far < 0.6)
        if not there:
            # on his way: up from the log or the bed first
            b.sit = damp(b.sit, 0.0, 8.0, dt)
            b.lie = damp(b.lie, 0.0, 4.0, dt)
            b.action = None
            b.look_h = 0.0
            b.look_p = damp(b.look_p, 0.0, 4.0, dt)
            self._pipe(False)
            self.asleep = False
            if self.talking:
                self.face(px, py, dt, 220.0)
                self.settle(dt)
                return
            if b.lie > 0.05:
                self.settle(dt)
                return
            self.yaw = turn_towards(self.yaw, heading_to(spot[0] - self.x, spot[1] - self.y), 200.0 * dt)
            self.walk(dt, self.yaw, self.walk_speed if far > 0.5 else 0.6)
            return
        self.x, self.y = spot[0], spot[1]
        self.settle(dt)
        self.z = spot[2]
        self.yaw = turn_towards(self.yaw, spot[3], 200.0 * dt)
        if lying:
            self._pipe(False)
            b.action = None
            b.look_h = 0.0
            b.sit = damp(b.sit, 0.0, 6.0, dt)
            if abs(angle_diff(spot[3], self.yaw)) < 8.0:
                b.lie = damp(b.lie, 1.0, 2.2, dt)
            self.asleep = b.lie > 0.5
            return
        b.lie = damp(b.lie, 0.0, 4.0, dt)
        b.sit = damp(b.sit, 1.0, 6.0, dt)
        turn = angle_diff(heading_to(px - self.x, py - self.y), self.yaw)
        b.look_h = damp(b.look_h, clamp(turn, -70.0, 70.0) if self.talking else 0.0, 5.0, dt)
        if want == "doze":                              # the ranger has his bed: he nods off where he sits
            self._pipe(False)
            b.action = None
            b.look_p = damp(b.look_p, -34.0, 1.5, dt)
            self.asleep = True
            return
        self.asleep = False
        b.look_p = damp(b.look_p, 0.0, 4.0, dt)
        if self.talking:
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
            return
        # the evening by the fire: his pipe, and now and then a few bars of a song without words
        self._pipe(True)
        b.action = "smoke"
        self.song_t -= dt
        if self.song_t <= 0.0:
            self.song_t = self.rng.uniform(*STRANGER["song"]) + 9.5
            self.sing = 9.5
            game.sound.play("song", 1.0, (self.x, self.y, self.z + 1.0), vary=0.0)
            game.flags["song_heard"] = True
        fx_ = game.effects
        m = b.hand_world("r")
        to_world = self.node.getMat(game.gfx.render)
        if self.sing > 0.0:
            self.sing -= dt
            b.action_t = 0.9                            # (the pipe rests on his knee while he sings)
            self.sway += dt * 0.4
            b.look_h = 7.0 * math.sin(self.sway * math.tau)
            self.smoke_t = 0.6
        else:
            cycle = (self.smoke_t % 7.0) / 7.0
            b.action_t = cycle
            if cycle < 0.56 <= cycle + dt / 7.0:        # the draw is done: he blows the smoke out
                head = to_world.xformPoint(LPoint3f(0.0, 0.16, 1.10))
                fwd = to_world.xformVec(LVector3f(0.0, 1.0, 0.0))
                fx_.pipe_smoke((head[0], head[1], head[2]), (fwd[0] * 0.4, fwd[1] * 0.4, 0.0), 6, 0.06)
            self.smoke_t += dt
        self.wisp_t -= dt
        if self.wisp_t <= 0.0:                          # a thread of smoke rises from the bowl all the while
            self.wisp_t = 0.5
            bowl = to_world.xformPoint(LPoint3f(m.getCell(3, 0), m.getCell(3, 1), m.getCell(3, 2) + 0.03))
            fx_.pipe_smoke((bowl[0], bowl[1], bowl[2]), (0.0, 0.0, 0.0), 1, 0.035)

    def from_save(self, d):
        super().from_save(d)
        self._snap = True
        if self.game.flags.get("stranger_gone"):
            self.leave()

    def leave(self):
        """He is gone from the lookout, for good."""
        self.removed = True
        self.away = True
        self.asleep = False
        self._pipe(False)
        self.node.hide()

    def dialogue(self, game):
        f = game.flags
        if f.get("eagle_freed"):
            return (voices.line("stranger", "freed"), [("Farewell.", None)])
        if not f.get("stranger_met"):
            f["stranger_met"] = True
            return (voices.line("stranger", "met"), self.answers(game))
        if game.creatures.hostiles_left() == 0 and not f.get("stranger_tower"):
            f["stranger_tower"] = True
            return (voices.line("stranger", "tower"),
                    self.answers(game))
        if f.get("bear_dead") and not f.get("stranger_bear"):
            f["stranger_bear"] = True
            return (voices.line("stranger", "bear"), self.answers(game))
        if f.get("eagle_bound") and not f.get("eagle_fed"):
            return (voices.line("stranger", "eagle_fed"), self.answers(game))
        return voices.line("stranger", self._greeting()), self.answers(game)

    def _greeting(self):
        self.greeted = voices.pick("stranger", "back", getattr(self, "greeted", None))
        return self.greeted

    def answers(self, game):
        f = game.flags

        def who():
            return (voices.line("stranger", "who"), self.answers(game))

        def what():
            return (voices.line("stranger", "what"), self.answers(game))

        def why():
            return (voices.line("stranger", "why"), self.answers(game))

        def task():
            f["eagle_asked"] = True
            return (voices.line("stranger", "task"), self.answers(game))
        opts = [("Who are you?", who), ("What are you watching?", what), ("What are you waiting for?", why)]
        if not f.get("eagle_asked"):
            opts.append(("Is there something I can do for you?", task))
        return opts + [("Farewell.", None)]
