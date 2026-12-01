"""A shooting contest with Lilly at the practice target (the user's wish). A peg stands CONTEST["distance"]
metres in front of the target. She shoots her three arrows first; then the ranger shoots his three. Only
an arrow loosed within CONTEST["range"] metres of the peg counts; one that misses the face counts
nothing. The higher sum wins; the ranger's first win of a day earns him CONTEST["prize"] silver. The
contest is given up when he walks away from it, or when night comes."""
import math

from . import voices
from .meshgen import Mesh, box, tube
from .stats import CONTEST

GIVE_UP = 30.0              # metres from the peg: he has walked away


class Contest:
    def __init__(self, game):
        self.game = game
        butt = game.butt
        cx, cy, _cz = butt.pos
        fx, fy = butt.face
        d = CONTEST["distance"]
        px, py = cx + fx * d, cy + fy * d
        ter = game.world.terrain
        pz = ter.height(px, py)
        self.peg = (px, py, pz)
        # the peg: a stake knocked into the ground, a strip of red cloth tied round its head
        m = Mesh()
        m.add_mesh(tube([(0.0, 0.0, -0.15), (0.0, 0.0, 0.55)], [0.035, 0.028], segs=6, cap_end=True,
                        color=(0.50, 0.37, 0.23, 1.0)))
        m.add_mesh(box(0.08, 0.08, 0.06, (0.0, 0.0, 0.47), (0.66, 0.12, 0.08, 1.0)))
        m.add_mesh(box(0.025, 0.012, 0.16, (0.045, 0.0, 0.40), (0.66, 0.12, 0.08, 1.0)))
        self.node = game.world.root.attachNewNode(m.to_node("contest_peg"))
        self.node.setShader(game.gfx.shaders.get("object"))
        self.node.setTexture(game.gfx.tex.white)
        self.node.setPos(px, py, pz)
        self.node.setH(math.degrees(math.atan2(-fx, fy)))
        self.reset()

    def reset(self):
        self.on = False
        self.stage = None           # hers, his
        self.lilly = None
        self.hers = []              # points of each arrow
        self.his = []
        self.hers_done = False
        self.tracked = {}           # arrow -> [whose, points or None]

    # ------------------------------------------------------------------ the course of it
    def start(self, lilly):
        self.reset()
        self.on = True
        self.stage = "hers"
        self.lilly = lilly
        self.game.flags["contest_started"] = True

    def call(self, key, score=""):
        """Lilly calls out (voices.py, "call_<key>"): written as a message, the score in front of her
        words, and spoken from where she stands (the score only written)."""
        words = voices.line("lilly", "call_" + key)
        self.game.message("Lilly: \u201c%s%s\u201d" % (score, words))
        if self.lilly is not None:
            self.game.sound.say("lilly", "call_" + key, self.lilly.eye())

    def near_peg(self):
        p = self.game.player
        return math.hypot(p.x - self.peg[0], p.y - self.peg[1]) <= CONTEST["range"]

    def shot(self, a):
        """An arrow has just left a bow (projectiles.shoot)."""
        if not self.on:
            return
        if a.owner is self.lilly and self.stage == "hers":
            self.tracked[a] = ["hers", None]
        elif a.owner is self.game.player:
            if self.stage != "his":
                self.call("wait")
            elif not self.near_peg():
                self.call("peg")
            elif len(self.his) + self._pending("his") < CONTEST["arrows"]:
                self.tracked[a] = ["his", None]

    def _pending(self, whose):
        return sum(1 for w, pts in self.tracked.values() if w == whose and pts is None)

    def scored(self, a, points, name):
        """An arrow has struck the target's face (target.struck). True if the contest has said what it made."""
        t = self.tracked.get(a)
        if t is None:
            return False
        t[1] = points
        return True

    def update(self, dt):
        if not self.on:
            return
        game = self.game
        p = game.player
        lilly = self.lilly
        if (not p.alive or lilly is None or lilly.due() == "bed"
                or math.hypot(p.x - self.peg[0], p.y - self.peg[1]) > GIVE_UP):
            self.give_up()
            return
        flying = game.projectiles.flying
        for a, t in list(self.tracked.items()):
            if a in flying:
                continue
            whose, pts = t
            pts = pts or 0
            del self.tracked[a]
            if whose == "hers":
                self.hers.append(pts)
                game.message("Lilly's arrow %d: %s." % (len(self.hers), self._called(pts)))
            else:
                self.his.append(pts)
                game.message("Your arrow %d: %s.  (%d against her %d)" % (len(self.his), self._called(pts),
                                                                        sum(self.his), sum(self.hers)))
        if self.stage == "hers" and self.hers_done and len(self.hers) >= CONTEST["arrows"]:
            self.stage = "his"
            self.call("turn", "%d. " % sum(self.hers))
        elif self.stage == "his" and len(self.his) >= CONTEST["arrows"]:
            self.finish()

    @staticmethod
    def _called(pts):
        from .target import RING_NAMES
        from .stats import TARGET
        if pts <= 0:
            return "a miss"
        k = TARGET["points"].index(pts) if pts in TARGET["points"] else 3
        return "%s, %d" % (RING_NAMES[k].lower() if k else "the gold", pts)

    def finish(self):
        game = self.game
        f = game.flags
        mine, hers = sum(self.his), sum(self.hers)
        if mine > hers:
            f["contest_won"] = True
            if f.get("contest_day") != game.world.sky.day:
                f["contest_day"] = game.world.sky.day
                game.give("coin", CONTEST["prize"])
                self.call("won", "%d to %d. " % (mine, hers))
            else:
                self.call("again", "%d to %d. " % (mine, hers))
        elif mine == hers:
            self.call("draw", "%d each. " % mine)
        else:
            self.call("lost", "%d to %d. " % (hers, mine))
        f["contest_done"] = True
        self.reset()

    def give_up(self):
        if self.on and self.game.player.alive:
            self.call("give_up")
        self.reset()
