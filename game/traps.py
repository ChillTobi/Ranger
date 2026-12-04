"""The Paiute trap: a flat stone on a figure of sticks, set up on the ground and baited. What comes to
it depends on the bait (a carrot: a rabbit; bread: a duck, or a pigeon by the farm; meat: a fox, or a
raven by the tower ruin and the orc post) and on the place; nothing comes
while the ranger is near. When something has come the stone has fallen: with luck there is game under
it. A fallen trap is baited again where it stands or taken along; after four falls it breaks."""
import math

from . import config as cfg
from .items import ITEMS, make_item
from .mathutil import mat_chain, mat_rot_z, mat_translate
from .meshgen import Mesh, ellipsoid, tube
from .stats import TRAP

ITEM_BY_USES = {4: "trap", 3: "trap3", 2: "trap2", 1: "trap1"}
BAIT_WORD = {"carrot": "a carrot", "bread": "bread", "meat_bait": "meat"}
GAME_WORD = {"rabbit": "rabbits", "duck": "ducks", "fox": "a fox", "pigeon": "pigeons", "raven": "ravens"}
BIRD_FILE = {"pigeon": "models/pigeon_perched.glb", "raven": "models/raven_perched.glb"}


def _catch_mesh(kind):
    """What lies beside the fallen stone: a small body, enough of it to tell what it was."""
    m = Mesh()
    if kind in BIRD_FILE:                       # the bird from Blender, on its side
        from .mathutil import mat_rot_y, mat_scale
        from .personfile import read_static
        bird = read_static(BIRD_FILE[kind])
        if bird is not None:
            big = 1.4 if kind == "raven" else 1.0
            bird.transform(mat_chain(mat_translate(0.0, -0.36, 0.0), mat_rot_z(12.0), mat_translate(0.0, 0.0, 0.05 * big),
                                     mat_scale(big), mat_rot_y(80.0)))
            bird.translate(0.0, 0.0, -0.01 - float(bird.pos[:, 2].min()))     # (on the ground, not in it)
            return bird
        kind = "duck"
    if kind == "rabbit":
        fur = (0.55, 0.47, 0.38, 1.0)
        m.add_mesh(ellipsoid(0.16, 0.09, 0.075, 8, 6, fur, (0.0, 0.0, 0.07)))
        m.add_mesh(ellipsoid(0.055, 0.05, 0.05, 7, 5, fur, (0.17, 0.0, 0.07)))
        for s in (-1.0, 1.0):
            m.add_mesh(tube([(0.17, s * 0.02, 0.10), (0.11, s * 0.035, 0.125), (0.05, s * 0.04, 0.115)],
                            [0.013, 0.016, 0.006], segs=5, cap_end=True, color=(0.50, 0.42, 0.34, 1.0)))
        m.add_mesh(ellipsoid(0.03, 0.03, 0.03, 6, 4, (0.92, 0.90, 0.86, 1.0), (-0.165, 0.0, 0.08)))
    elif kind == "duck":
        body = (0.52, 0.40, 0.28, 1.0)
        m.add_mesh(ellipsoid(0.15, 0.085, 0.07, 8, 6, body, (0.0, 0.0, 0.065)))
        m.add_mesh(tube([(0.12, 0.0, 0.075), (0.19, 0.02, 0.055), (0.235, 0.04, 0.045)], [0.03, 0.024, 0.026], segs=6,
                        cap_end=True, color=(0.10, 0.36, 0.22, 1.0)))
        m.add_mesh(tube([(0.235, 0.04, 0.045), (0.285, 0.055, 0.04)], [0.014, 0.010], segs=4, cap_end=True,
                        color=(0.86, 0.66, 0.16, 1.0)))
        m.add_mesh(ellipsoid(0.10, 0.012, 0.045, 6, 4, (0.36, 0.30, 0.24, 1.0), (-0.02, -0.085, 0.07)))
        m.add_mesh(tube([(0.118, 0.0, 0.078), (0.128, 0.004, 0.074)], [0.031, 0.031], segs=6,
                        color=(0.92, 0.92, 0.90, 1.0)))
    else:                                       # the fox
        red = (0.76, 0.36, 0.13, 1.0)
        m.add_mesh(ellipsoid(0.23, 0.095, 0.085, 8, 6, red, (0.0, 0.0, 0.08)))
        m.add_mesh(ellipsoid(0.075, 0.06, 0.055, 7, 5, red, (0.26, 0.0, 0.075)))
        m.add_mesh(tube([(0.30, 0.0, 0.07), (0.37, 0.0, 0.06)], [0.032, 0.012], segs=5, cap_end=True,
                        color=(0.92, 0.88, 0.80, 1.0)))
        for s in (-1.0, 1.0):
            m.add_mesh(tube([(0.25, s * 0.035, 0.11), (0.24, s * 0.045, 0.155)], [0.022, 0.004], segs=4, cap_end=True,
                            color=(0.20, 0.14, 0.10, 1.0)))
        m.add_mesh(tube([(-0.21, 0.0, 0.08), (-0.33, 0.05, 0.07), (-0.43, 0.12, 0.06)], [0.045, 0.06, 0.04], segs=6,
                        color=red))
        m.add_mesh(ellipsoid(0.05, 0.04, 0.04, 6, 4, (0.94, 0.92, 0.88, 1.0), (-0.45, 0.135, 0.06)))
    m.transform(mat_chain(mat_translate(0.0, -0.36, 0.0), mat_rot_z(12.0)))
    return m


class TrapTalk:
    """Not a person: what the ranger does with a trap he stands before, asked in the box in which
    people talk (the numbers choose)."""
    name = "Trap"

    def __init__(self, game):
        self.game = game
        self.talking = False
        self.talk_t = 0.0
        self.trap = None

    def dialogue(self, game):
        t = self.trap
        inv = game.player.inventory
        opts = []
        if t.state in ("empty", "fallen") and t.uses > 0:
            for bait in TRAP["baits"]:
                kind = t.game_for(bait)
                if inv.has(bait):
                    opts.append(("%s it with %s  (%s)" % ("Bait" if t.state == "empty" else "Set it up again and bait",
                                                         BAIT_WORD[bait], GAME_WORD[kind]),
                                 lambda bait=bait: self._bait(bait)))
        if t.state == "baited":
            opts.append(("Take the bait off.", self._unbait))
        opts.append(("Take the trap up.", self._take))
        left = "It can fall %d more time%s." % (t.uses, "" if t.uses == 1 else "s")
        if t.state == "baited":
            text = "The trap is set and baited with %s. %s %s" % (BAIT_WORD[t.bait], t.place_word(), left)
        elif t.state == "fallen":
            text = "The stone has fallen. " + left
        else:
            text = "The trap is set, and wants bait: %s. %s" % (t.wants(), left)
        if not any(o[0].startswith(("Bait", "Set")) for o in opts) and t.state != "baited":
            text += " You have nothing to bait it with."
        return text, opts + [("Leave it.", None)]

    def _bait(self, bait):
        self.trap.set_bait(bait)
        return None

    def _unbait(self):
        self.trap.take_bait()
        return None

    def _take(self):
        self.game.traps.take_up(self.trap)
        return None


class Trap:
    reach = 2.6

    def __init__(self, game, x, y, z, yaw, uses):
        self.game = game
        self.pos = (x, y, z)
        self.yaw = yaw
        self.uses = uses                # how many more times it can fall
        self.state = "empty"            # empty (set, no bait), baited, caught (game under the stone), fallen
        self.bait = None
        self.catch = None
        self.wait = 0.0                 # seconds until something comes
        self.told = True                # the ranger has been told that it has fallen
        self.root = game.traps.root.attachNewNode("trap")
        self.root.setPos(x, y, z)
        self.root.setH(yaw)
        self.set_np = make_item(game.gfx, "trap", self.root)
        self.fallen_np = make_item(game.gfx, "trap_fallen", self.root)
        self.bait_np = None
        self.catch_np = None
        self._show()

    # ------------------------------------------------------------------ looks
    def _show(self):
        up = self.state in ("empty", "baited")
        if up:
            self.set_np.show()
            self.fallen_np.hide()
        else:
            self.set_np.hide()
            self.fallen_np.show()
        if self.bait_np is not None:
            self.bait_np.removeNode()
            self.bait_np = None
        if self.catch_np is not None:
            self.catch_np.removeNode()
            self.catch_np = None
        gfx = self.game.gfx
        if self.state == "baited":
            self.bait_np = make_item(gfx, self.bait, self.root)
            self.bait_np.setPos(0.0, -0.03, 0.035)
            self.bait_np.setScale(0.6)
        elif self.state == "caught":
            self.catch_np = self.root.attachNewNode(_catch_mesh(self.catch).to_node("catch_" + self.catch))
            self.catch_np.setShader(gfx.shaders.get("object"))
            self.catch_np.setTexture(gfx.tex.white)

    def destroy(self):
        self.root.removeNode()

    # ------------------------------------------------------------------ the place
    def near_people(self):
        from .beasts import Wolf
        r = TRAP["people"]
        return any(math.hypot(self.pos[0] - sx, self.pos[1] - sy) < r for sx, sy in Wolf.SHUN)

    def near_water(self):
        ter = self.game.world.terrain
        x, y, _z = self.pos
        for r in (3.0, 6.0, 10.0, TRAP["water"]):
            for k in range(12):
                a = k * math.tau / 12.0
                px, py = x + math.cos(a) * r, y + math.sin(a) * r
                if ter.water_level(px, py) - ter.height(px, py) > 0.25:
                    return True
        return False

    def near_pigeons(self):
        x, y = cfg.FARM["yard"]
        return math.hypot(self.pos[0] - x, self.pos[1] - y) < TRAP["pigeons"]

    def near_ravens(self):
        return any(math.hypot(self.pos[0] - x, self.pos[1] - y) < TRAP["ravens"] for x, y in (cfg.TOWER_POS, cfg.ORC_POST))

    def game_for(self, bait):
        """What this bait brings to the trap where it stands: the farm's pigeons come to bread, and the
        ravens of the tower ruin and the orc post to meat before any fox does."""
        if bait == "bread" and self.near_pigeons():
            return "pigeon"
        if bait == "meat_bait" and self.near_ravens():
            return "raven"
        return TRAP["baits"][bait]

    def wants(self):
        return ", ".join("%s for %s" % (BAIT_WORD[b], GAME_WORD[self.game_for(b)]) for b in TRAP["baits"])

    def will_come(self):
        """Can the game this bait is meant for come to the trap where it stands?"""
        if self.bait is None or self.near_people():
            return False
        return self.game_for(self.bait) != "duck" or self.near_water()

    def place_word(self):
        if self.near_people():
            return "But there are too many people about here: no game will come."
        if self.bait == "bread" and self.game_for("bread") == "duck" and not self.near_water():
            return "But ducks keep to the water, and pigeons to the farm: none will find it here."
        return "Nothing will come while you stand by."

    # ------------------------------------------------------------------ what the ranger does
    def focus(self):
        x, y, z = self.pos
        return x, y, z + 0.14

    def prompt(self, game):
        if self.state == "caught":
            return "Take the %s from the trap" % self.catch
        if self.uses <= 0:
            return "Take what is left of the trap"
        return {"empty": "Bait the trap", "baited": "See to the trap", "fallen": "See to the fallen trap"}[self.state]

    def interact(self, game):
        if self.state == "caught":
            for item, count in TRAP["catch"][self.catch]:
                game.give(item, count)
            game.message("A %s. The knife makes short work of it." % self.catch)
            game.flags["trap_caught"] = True
            self.catch = None
            self.state = "fallen"
            self._show()
            if self.uses <= 0:
                game.message("The trap has had its day: the cord is frayed and the sticks are split.")
            return
        if self.uses <= 0:
            game.traps.take_up(self)
            return
        game.trap_talk.trap = self
        game.start_dialogue(game.trap_talk)

    def set_bait(self, bait):
        game = self.game
        if not game.player.inventory.has(bait) or self.uses <= 0:
            return
        game.player.inventory.remove(bait, 1)
        self.bait = bait
        self.state = "baited"
        lo, hi = TRAP["wait"]
        self.wait = game.rng.uniform(lo, hi)
        self.told = True
        self._show()
        game.sound.play("pickup", 0.8, self.pos, 1.2)
        game.message("The trap is baited with %s. %s" % (BAIT_WORD[bait], self.place_word()))
        game.flags["trap_baited"] = True
        game.player.pack_changed()

    def take_bait(self):
        if self.state != "baited":
            return
        self.game.give(self.bait, 1)
        self.bait = None
        self.state = "empty"
        self._show()

    # ------------------------------------------------------------------ what comes to it
    def passes(self, seconds, near):
        """Time goes by. near: the ranger is too close for anything to come."""
        if self.state != "baited" or near or not self.will_come():
            return
        self.wait -= seconds
        if self.wait > 0.0:
            return
        game = self.game
        kind = self.game_for(self.bait)
        self.bait = None
        self.uses -= 1
        self.told = False
        if game.rng.random() < min(TRAP["chance"], TRAP["wary"].get(kind, 1.0)):
            self.catch = kind
            self.state = "caught"
        else:
            self.state = "fallen"               # the bait is gone and the stone lies flat: it was quicker
        self._show()

    def to_save(self):
        return dict(pos=[round(v, 2) for v in self.pos], yaw=round(self.yaw, 1), uses=self.uses, state=self.state,
                    bait=self.bait, catch=self.catch, wait=round(self.wait, 1), told=self.told)


class Traps:
    """The traps the ranger has set up."""

    def __init__(self, game):
        self.game = game
        self.root = game.world.root.attachNewNode("traps")
        self.all = []

    def clear(self):
        for t in self.all:
            t.destroy()
        self.all = []

    def set_up(self, item):
        """Set the trap from the pack on the ground before the ranger. True if it stands."""
        game = self.game
        p = game.player
        ter = game.world.terrain
        phys = game.world.physics
        fx, fy = -math.sin(math.radians(p.yaw)), math.cos(math.radians(p.yaw))
        x, y = p.x + fx * 1.2, p.y + fy * 1.2
        z = ter.height(x, y)
        gx, gy = ter.gradient(x, y)
        ok = (not p.swimming and p.on_ground and abs(z - p.z) < 0.6 and abs(phys.ground(x, y, p.z) - z) < 0.05
              and math.hypot(gx, gy) < 0.5 and ter.water_level(x, y) < z - 0.02 and not ter.in_river(x, y))
        for c in phys.nearby(x, y, 1.0):
            if math.hypot(c.x - x, c.y - y) < c.r + 0.45:
                ok = False
        if any(math.hypot(t.pos[0] - x, t.pos[1] - y) < 1.0 for t in self.all) or game.fire_place_near(x, y):
            ok = False
        if not ok:
            game.message("There is no room for the trap here.")
            return False
        if game.state == "inventory":
            game.close_inventory()
        p.inventory.remove(item, 1)
        t = Trap(game, x, y, z, p.yaw + 180.0, ITEMS[item]["uses"])
        self.all.append(t)
        game.sound.play("hit_wood", 0.5, t.pos, 1.1)
        game.message("You set the trap up. Now it wants bait: %s." % t.wants()
                     + (" (Too many people about here: no game will come.)" if t.near_people() else ""))
        game.flags["trap_set"] = True
        p.pack_changed()
        return True

    def take_up(self, trap):
        game = self.game
        if trap.state == "baited":
            trap.take_bait()
        if trap.uses > 0:
            if game.player.inventory.add(ITEM_BY_USES[trap.uses], 1):
                game.message("There is no room in your pack for the trap.")
                return
            game.message("You take the trap up.")
        else:
            game.give("wood", 1)
            game.message("One stick of it is still good for the fire.")
        game.sound.play("pickup", 0.9, pitch=0.85)
        self.all.remove(trap)
        trap.destroy()
        game.player.pack_changed()

    def update(self, dt):
        p = self.game.player
        for t in self.all:
            d = math.hypot(t.pos[0] - p.x, t.pos[1] - p.y)
            t.passes(dt, d < TRAP["away"])
            if not t.told and d < 14.0:
                t.told = True
                self.game.message("Your trap has fallen." + (" Something lies under the stone." if t.state == "caught" else ""))

    def sleep(self, seconds):
        """While the ranger sleeps the night goes on about his traps."""
        for t in self.all:
            t.passes(seconds, False)

    def to_save(self):
        return [t.to_save() for t in self.all]

    def from_save(self, data):
        self.clear()
        for d in data or ():
            try:
                x, y, z = (float(v) for v in d["pos"])
                t = Trap(self.game, x, y, z, float(d.get("yaw", 0.0)), int(d.get("uses", TRAP["uses"])))
                t.state = d.get("state", "empty") if d.get("state") in ("empty", "baited", "caught", "fallen") else "empty"
                t.bait = d.get("bait") if d.get("bait") in TRAP["baits"] else None
                t.catch = d.get("catch") if d.get("catch") in TRAP["catch"] else None
                if t.state == "baited" and t.bait is None or t.state == "caught" and t.catch is None:
                    t.state = "empty"
                t.wait = float(d.get("wait", 0.0))
                t.told = bool(d.get("told", True))
                t._show()
                self.all.append(t)
            except (KeyError, TypeError, ValueError):
                continue
