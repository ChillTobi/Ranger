"""Lilly, Mira's and Garrick's daughter (the user's wish): a good archer. By day she scrapes hides at the
frame beside the first tent and, now and then, shoots at the practice target from the peg; the ranger
may challenge her to a contest there (contest.py). She teaches him to tan hides in the pit behind the
first tent (tanning.py). In the evening she sits on her stump at the fire; at nine she goes to her tent
(the hours are in stats.py, LILLY)."""
import math

from .items import make_item
from .mathutil import angle_diff, clamp, damp, heading_to, heading_vec, turn_towards
from .npc import Friend
from .stats import CONTEST, LILLY, TANNING

GRAVITY = 9.81


class Lilly(Friend):
    size = 0.95
    walk_speed = 1.3

    def __init__(self, game, cid, x, y, yaw=0.0):
        super().__init__(game, cid, x, y, yaw, look="lilly", name="Lilly", roam=0.0)
        camp = game.world.camp
        self.door = camp.tent4_door
        self.tent = camp.tent4_pos
        self.seat = camp.lilly_seat
        self.work = camp.frame_work
        butt = game.butt
        cx, cy, _cz = butt.pos
        fx, fy = butt.face
        d = CONTEST["distance"]
        self.peg = (cx + fx * d, cy + fy * d)
        # where she watches the ranger shoot: a step behind the peg and to its side
        self.aside = (self.peg[0] + fx * 1.2 - fy * 1.9, self.peg[1] + fy * 1.2 + fx * 1.9)
        self.fetch_at = (cx + fx * 0.95, cy + fy * 0.95)
        self.knife = make_item(game.gfx, "knife")
        self.give_weapon("bow")
        self.bow_node = self.bow.node
        self.in_hands = "bow"
        self._hands(None)
        self.away = False
        self.doing = "frame"                # bed, fire, frame, practice, contest, fetch
        self.arrows = []                    # her arrows that stick where they struck (she fetches them)
        self.shots = 0                      # arrows loosed in this volley
        self.pause = 0.0
        self.hold = 0.0
        self.loose_t = 0.0
        self.fetch_t = 0.0
        self.work_t = 0.0
        self.stuck_t = 0.0
        self._snap = True
        self.tips = [
            "Do not snatch at the string. Draw, find the gold, breathe out, and let the string go by itself.",
            "From eighteen paces an arrow drops a hand's breadth. Aim a little high, or you hit the blue.",
            "Hold the draw a moment longer than you want to. A hurried arrow flies wide.",
            "A crouching deer-hunter shoots badly. Stand up for the shot if the beast lets you.",
            "Fetch your arrows. Mine took me a winter to make, and yours did not grow on a tree either.",
            "A fox pelt is worth more as leather than raw. So is everything else, if you have two days.",
        ]
        self.tip_i = 0

    # ------------------------------------------------------------------ what she does when
    def due(self):
        h = self.game.world.sky.hour
        if h >= LILLY["sleep"] or h < LILLY["wake"]:
            return "bed"
        if h >= LILLY["fire"]:
            return "fire"
        for a, b in LILLY["practice"]:
            if a <= h < b:
                return "practice"
        return "frame"

    def contest_ok(self):
        """Is it the hour for a contest (by day, before the evening)?"""
        return self.due() in ("frame", "practice")

    def _hands(self, what):
        """The bow in her left hand (shooting), the knife in her right (at the frame), or nothing."""
        if what == self.in_hands:
            return
        self.in_hands = what
        b = self.body
        b.hold("l", None)
        b.hold("r", None)
        self.bow_node.detachNode()
        self.knife.detachNode()
        b.draw = 0.0
        if what == "bow":
            b.hold("l", self.bow_node, hpr=(0, -90, 0))
            b.stance = "bow"
        else:
            b.stance = "idle"
            if what == "knife":
                b.hold("r", self.knife, hpr=(0, 0, 0))

    def keep_arrow(self, node):
        """One of her arrows has struck (the target, or the ground): it stays hers, she fetches it."""
        self.arrows.append(node)

    def destroy(self):
        self._drop_arrows()
        super().destroy()

    def _drop_arrows(self):
        for n in self.arrows:
            if not n.isEmpty():
                n.removeNode()
        self.arrows = []

    # ------------------------------------------------------------------ placing
    def snap(self):
        """Put her where she should be right now (a new game, a loaded one, after the ranger has slept)."""
        self._snap = False
        self._drop_arrows()
        want = self.due()
        self.doing = want
        b = self.body
        b.sit = 0.0
        b.action = None
        self.shots = 0
        self.loose_t = 0.0
        if want == "bed":
            self._hands(None)
            self.into_tent(self.door)
            return
        if self.away:
            self.out_of_tent(self.door)
        ter = self.game.world.terrain
        if want == "fire":
            self._hands(None)
            self.x, self.y, self.z, self.yaw = self.seat
            b.sit = 1.0
        elif want == "practice":
            self._hands("bow")
            self.x, self.y = self.peg
            self.z = ter.height(self.x, self.y)
            self.yaw = heading_to(self.game.butt.pos[0] - self.x, self.game.butt.pos[1] - self.y)
        else:
            self._hands("knife")
            self.x, self.y, self.z, self.yaw = self.work
        self.speed = 0.0
        self.place()

    def from_save(self, d):
        super().from_save(d)
        self._snap = True

    # ------------------------------------------------------------------ the day
    def think(self, dt):
        if self._snap:
            self.snap()
        game = self.game
        b = self.body
        p = game.player
        px, py, _pz = p.feet()
        contest = game.contest
        want = "contest" if contest.on else self.due()
        if self.away:
            if want == "bed":
                return
            self.out_of_tent(self.door)
            self.doing = want
        if self.talking:
            b.draw = max(0.0, b.draw - dt * 3.0)
            self.hold = 0.0
            if b.sit > 0.5:
                turn = angle_diff(heading_to(px - self.x, py - self.y), self.yaw)
                b.look_h = damp(b.look_h, clamp(turn, -70.0, 70.0), 5.0, dt)
            else:
                self.face(px, py, dt, 220.0)
                self.settle(dt)
            self.talk_t += dt
            b.action = "talk"
            b.action_t = (self.talk_t * 0.45) % 1.0
            return
        b.look_h = damp(b.look_h, 0.0, 5.0, dt)
        if want == "bed":
            self._drop_arrows()                     # (she has taken them in on her way)
            self._hands(None)
            self.doing = "bed"
            self.to_tent(dt, self.door)
            return
        if self.arrows and want not in ("contest", "practice"):
            want = "fetch"                          # her arrows are not left in the target
        if want != self.doing:
            self.doing = want
            self.shots = 0
            self.pause = 0.0
            self.loose_t = 0.0
            self.hold = 0.0
        if want != "fire" and b.sit > 0.02:
            b.sit = damp(b.sit, 0.0, 6.0, dt)       # up from the stump first
            if b.sit > 0.3:
                self.settle(dt)
                return
        if want == "fire":
            self._fire(dt)
        elif want == "frame":
            self._frame(dt)
        elif want == "fetch":
            self._hands("bow")
            if self._fetch(dt):
                self.doing = None
        elif want == "practice":
            self._practice(dt)
        else:
            self._contest(dt, contest)

    def _fire(self, dt):
        b = self.body
        self._hands(None)
        b.action = None
        sx, sy, sz, syaw = self.seat
        if b.sit < 0.5 and self.go(dt, sx, sy) > 0.3:
            return
        self.x, self.y, self.z = sx, sy, sz
        self.speed = 0.0
        self.yaw = turn_towards(self.yaw, syaw, 200.0 * dt)
        b.sit = damp(b.sit, 1.0, 6.0, dt)

    def _frame(self, dt):
        b = self.body
        wx, wy, wz, wyaw = self.work
        if self.go(dt, wx, wy) > 0.3:
            b.action = None
            self._hands(None)
            return
        self.x, self.y = wx, wy
        self.settle(dt)
        self.yaw = turn_towards(self.yaw, wyaw, 200.0 * dt)
        self._hands("knife")
        self.work_t += dt
        b.action = "scrape"
        b.action_t = (self.work_t / 2.4) % 1.0

    # ------------------------------------------------------------------ the bow
    def _practice(self, dt):
        """Volleys of three from the peg; then she fetches them, and goes back."""
        self._hands("bow")
        if self.shots >= LILLY["volley"] and not self._flying():
            if self._fetch(dt):
                self.shots = 0
                self.pause = 2.0
            return
        if self.go(dt, self.peg[0], self.peg[1]) > 0.3:
            self.body.action = None
            self.body.draw = max(0.0, self.body.draw - dt * 3.0)
            return
        self._volley(dt, LILLY["volley"], LILLY["pause"])

    def _contest(self, dt, contest):
        self._hands("bow")
        if contest.stage == "hers":
            if self.go(dt, self.peg[0], self.peg[1]) > 0.3:
                self.body.action = None
                return
            if self._volley(dt, CONTEST["arrows"], (2.5, 3.5)):
                contest.hers_done = True
            return
        # the ranger's turn: she stands aside and watches the target
        b = self.body
        b.draw = max(0.0, b.draw - dt * 3.0)
        if self.go(dt, self.aside[0], self.aside[1]) > 0.3:
            b.action = None
            return
        tx, ty, _tz = self.game.butt.pos
        self.face(tx, ty, dt, 160.0)
        self.settle(dt)
        b.action = None

    def _flying(self):
        return any(a.owner is self for a in self.game.projectiles.flying)

    def _volley(self, dt, n, pause):
        """At the peg, facing the target: she draws, holds, looses, n arrows with a pause between.
        True when all n have been loosed and have struck."""
        b = self.body
        tx, ty, _tz = self.game.butt.pos
        self.face(tx, ty, dt, 200.0)
        self.settle(dt)
        if self.loose_t > 0.0:
            self.loose_t -= dt
            b.action = "bow_loose"
            b.action_t = clamp(1.0 - self.loose_t / 0.45, 0.0, 1.0)
            if self.loose_t <= 0.0:
                b.action = None
                b.draw = 0.0
            return False
        b.action = None
        if self.shots >= n:
            return not self._flying()
        if self.pause > 0.0:
            self.pause -= dt
            b.draw = max(0.0, b.draw - dt * 2.0)
            return False
        aim = abs(angle_diff(heading_to(tx - self.x, ty - self.y), self.yaw))
        if aim > 4.0 or not self.lane_clear():
            b.draw = max(0.0, b.draw - dt * 2.0)    # (nobody is shot at: she waits till the lane is clear)
            self.hold = 0.0
            return False
        b.draw = min(1.0, b.draw + dt / LILLY["draw"])
        if b.draw >= 1.0:
            self.hold += dt
            if self.hold > 0.5:
                self.loose()
                self.pause = self.rng.uniform(*pause)
        return False

    def lane_clear(self):
        """Nobody (the ranger, a beast) stands between her and the target."""
        cx, cy, _cz = self.game.butt.pos
        ax, ay = cx - self.x, cy - self.y
        ln = math.hypot(ax, ay) or 1.0
        ux, uy = ax / ln, ay / ln

        def in_lane(x, y):
            t = (x - self.x) * ux + (y - self.y) * uy
            return 0.4 < t < ln + 1.5 and abs((x - self.x) * uy - (y - self.y) * ux) < 1.3

        p = self.game.player
        if p.alive and in_lane(p.x, p.y):
            return False
        for c in self.game.creatures.all:
            if c is self or c.removed or not c.alive or getattr(c, "away", False):
                continue
            if abs(c.x - self.x) < ln + 3.0 and abs(c.y - self.y) < ln + 3.0 and in_lane(c.x, c.y):
                return False
        return True

    def loose(self):
        """An arrow at the target: she aims at the gold and misses it by a little (CONTEST spread)."""
        b = self.body
        self.hold = 0.0
        self.loose_t = 0.45
        self.shots += 1
        b.draw = 0.0
        butt = self.game.butt
        cx, cy, cz = butt.pos
        fx, fy = butt.face
        s = CONTEST["spread"]
        side, up = self.rng.gauss(0.0, s), self.rng.gauss(0.0, s)
        tx, ty, tz = cx - fy * side, cy + fx * side, cz + up
        hx, hy = heading_vec(self.yaw)
        ox, oy, oz = self.x + hx * 0.7, self.y + hy * 0.7, self.z + 1.50 * self.size
        dx, dy, dz = tx - ox, ty - oy, tz - oz
        flat = math.hypot(dx, dy)
        v = LILLY["speed"]
        # the angle that drops the arrow onto the aimed point (the lower of the two)
        root = v ** 4 - GRAVITY * (GRAVITY * flat * flat + 2.0 * dz * v * v)
        ang = math.atan2(v * v - math.sqrt(max(root, 0.0)), GRAVITY * flat)
        direction = (dx / flat * math.cos(ang), dy / flat * math.cos(ang), math.sin(ang))
        self.game.projectiles.shoot((ox, oy, oz), direction, v, 12.0, self)
        self.game.sound.play("bow_shot", 0.8, (ox, oy, oz))

    def _fetch(self, dt):
        """To the target, the arrows out of it. True when they are back in her quiver."""
        b = self.body
        b.draw = max(0.0, b.draw - dt * 3.0)
        if self.fetch_t <= 0.0:
            if self.go(dt, self.fetch_at[0], self.fetch_at[1]) > 0.3:
                b.action = None
                return False
            self.fetch_t = 2.2
        tx, ty, _tz = self.game.butt.pos
        self.face(tx, ty, dt, 200.0)
        self.settle(dt)
        self.fetch_t -= dt
        if self.fetch_t <= 0.0:
            if self.arrows:
                self.game.sound.play("pickup", 0.7, (self.x, self.y, self.z + 1.2), pitch=1.2)
            self._drop_arrows()
            self.fetch_t = 0.0
            return True
        return False

    # ------------------------------------------------------------------ talk
    def dialogue(self, game):
        f = game.flags
        if not f.get("lilly_met"):
            f["lilly_met"] = True
            return ("You are the ranger my father talks about. I am Lilly. Mira is my mother, Garrick my father, "
                    "and the old man on the stump is my grandfather. I scrape their hides, and I shoot better than "
                    "all three of them.",
                    [("Is that so?", lambda: self.menu(game, "Try me. Out there stands a peg, eighteen paces from the "
                                                             "target. Three arrows each."))])
        if self.doing == "fire":
            return self.menu(game, "The fire is warm tonight. Sit, if you like.")
        if self.doing == "frame":
            return self.menu(game, "Mind the hide, it is wet. What is it?")
        return self.menu(game, "Come to watch? What is it?")

    def menu(self, game, text):
        f = game.flags
        inv = game.player.inventory
        contest = game.contest

        def challenge():
            if not self.contest_ok():
                return self.menu(game, "Not in this light. Tomorrow, while the sun is up.")
            if not inv.owns("bow"):
                return self.menu(game, "With what? You have no bow.")
            if inv.quiver_count("arrow") + inv.quiver_count("blunt_arrow") < CONTEST["arrows"]:
                return self.menu(game, "You need three arrows in your quiver for that. Fill it first.")
            contest.start(self)
            won = f.get("contest_day") == game.world.sky.day
            return ("Three arrows each, from the peg. I shoot first, then you. %s" % (
                "You had my silver today already: this one is for the honour." if won else
                "Beat me and %d silver is yours. Once a day, mind. I am not made of silver." % CONTEST["prize"]),
                [("Go on, then.", None)])

        def tanning():
            f["tan_told"] = True
            t = TANNING["leather"]
            return self.menu(game, "Easy, if you have patience. The pit is behind the first tent, five paces back. "
                                   "Lay up to three hides in it, with five cups of water from your bottle and five "
                                   "handfuls of acorns: they turn the water brown and bitter, and that is what "
                                   "tans. Then leave it alone for two days. A rabbit pelt gives %d piece of "
                                   "leather, a fox %d, a goat or a wolf %d, a deer %d, a bear %d." % (
                                       t["pelt"], t["fox_pelt"], t["goat_hide"], t["hide"], t["bear_hide"]))

        def tip():
            t = self.tips[self.tip_i % len(self.tips)]
            self.tip_i += 1
            return self.menu(game, t)

        def work():
            return self.menu(game, "A deer hide. The flesh side has to come clean, every scrap, or it rots in the "
                                   "pit. My arms know this better than I want them to.")
        opts = []
        if not contest.on:
            opts.append(("Shall we see who shoots better?", challenge))
        if not f.get("tan_told"):
            opts.append(("Can you teach me to tan hides?", tanning))
        opts.append(("Any advice with the bow?", tip))
        if self.doing == "frame" and len(opts) < 4:
            opts.append(("What are you working on?", work))
        return text, opts + [("Farewell.", None)]
