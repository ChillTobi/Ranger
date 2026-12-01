"""Life that only belongs to the picture: the eagles over the valley, which fly home to their nest on
the crag now and then, and the fish in the lake (which can be caught with a rod, see Player._rod)."""
import math
import random

import numpy as np
from panda3d.core import BoundingSphere, LMatrix4f, LPoint3f, LVecBase3f, NodePath

from . import config as cfg
from .items import item_node
from .mathutil import angle_diff, clamp, damp, heading_to, heading_vec, lerp, wrap_angle
from .meshgen import Mesh, ellipsoid, tube
from .river import UPPER
from .skeleton import Skeleton
from .stats import FISHING

# ====================================================================== the eagle
EAGLE_JOINTS = [
    ("body", None, (0.0, 0.0, 0.0)),
    ("head", "body", (0.0, 0.30, 0.03)),
    ("tail", "body", (0.0, -0.30, 0.0)),
    ("wl1", "body", (-0.10, 0.05, 0.03)),
    ("wl2", "wl1", (-0.58, 0.05, 0.03)),
    ("wr1", "body", (0.10, 0.05, 0.03)),
    ("wr2", "wr1", (0.58, 0.05, 0.03)),
]
EAGLE = Skeleton(EAGLE_JOINTS)
EJ = EAGLE.index
EAGLE_SIZE = 1.35               # the model has a span of 2.4 m; this makes it easier to see high up

BROWN = (0.25, 0.17, 0.10, 1.0)
BROWN_PALE = (0.36, 0.26, 0.16, 1.0)
GOLD = (0.74, 0.62, 0.40, 1.0)


def build_eagle():
    m = Mesh()
    body = tube([(0, -0.34, 0.0), (0, -0.20, 0.0), (0, 0.0, 0.01), (0, 0.18, 0.02), (0, 0.30, 0.03)],
                [(0.030, 0.035), (0.080, 0.070), (0.100, 0.085), (0.078, 0.070), (0.046, 0.046)], segs=8,
                cap_start=True, cap_end=True, color=BROWN, frame_x=(1, 0, 0))
    body.set_skin(EJ["body"])
    m.add_mesh(body)
    head = ellipsoid(0.050, 0.068, 0.050, 8, 6, GOLD, (0.0, 0.365, 0.045))
    head.add_mesh(tube([(0, 0.415, 0.040), (0, 0.455, 0.030), (0, 0.480, 0.005)], [0.018, 0.013, 0.003], segs=5,
                       color=(0.88, 0.68, 0.16, 1.0)))
    for s in (-1.0, 1.0):
        head.add_mesh(ellipsoid(0.008, 0.008, 0.008, 5, 4, (0.05, 0.04, 0.03, 1.0), (s * 0.038, 0.395, 0.058)))
    head.set_skin(EJ["head"])
    m.add_mesh(head)
    tail = Mesh()
    tail.add([(-0.05, -0.28, 0.0), (0.05, -0.28, 0.0), (0.19, -0.62, 0.0), (-0.19, -0.62, 0.0)], (0, 0, 1), None,
             [(0, 1, 2), (0, 2, 3)], BROWN_PALE)
    tail.add([(-0.19, -0.62, 0.001), (0.19, -0.62, 0.001), (0.20, -0.66, 0.001), (-0.20, -0.66, 0.001)], (0, 0, 1), None,
             [(0, 1, 2), (0, 2, 3)], GOLD)
    tail.double_sided()
    tail.set_skin(EJ["tail"])
    m.add_mesh(tail)
    for s, j1, j2 in ((1.0, EJ["wr1"], EJ["wr2"]), (-1.0, EJ["wl1"], EJ["wl2"])):
        w = Mesh()
        z = 0.03
        pts = [(0.06, 0.22), (0.58, 0.21), (0.58, -0.13), (0.06, -0.18),            # the arm
               (1.02, 0.11), (1.12, -0.02), (0.80, -0.12),                           # the hand
               (1.20, 0.10), (1.24, 0.03), (1.20, -0.04)]                            # three long feathers
        tri = [(0, 3, 2), (0, 2, 1), (1, 2, 6), (1, 6, 4), (4, 6, 5), (4, 5, 7), (4, 5, 8), (5, 6, 9)]
        col = [BROWN, BROWN, BROWN_PALE, BROWN_PALE, BROWN, BROWN_PALE, BROWN_PALE, BROWN, BROWN, BROWN]
        pos = [(x * s, y, z) for x, y in pts]
        if s < 0:
            tri = [(a, c, b) for a, b, c in tri]
        w.add(pos, (0, 0, 1), None, tri, col)
        w.double_sided()
        x = np.abs(w.pos[:, 0])
        t = np.clip((x - 0.50) / 0.16, 0.0, 1.0)
        w.skin[:, 0] = j2
        w.skin[:, 1] = j1
        w.skin[:, 2] = t
        m.add_mesh(w)
    return m


_EAGLE_NODE = []


def _eagle_node():
    if not _EAGLE_NODE:
        _EAGLE_NODE.append(build_eagle().to_node("eagle", skinned=True))
    return _EAGLE_NODE[0]


class Eagle:
    SPEED = 9.5
    TURN = 32.0                 # degrees a second

    def __init__(self, game, index):
        self.game = game
        self.index = index
        self.rng = random.Random(4000 + index)
        self.node = game.creature_root.attachNewNode("eagle")
        self.node.attachNewNode(_eagle_node())
        self.node.setScale(EAGLE_SIZE)
        self.node.setShader(game.gfx.shaders.get("skinned"))
        self.node.setTexture(game.gfx.tex.detail)
        self.node.setTag("shadow", "skin")
        self.node.node().setBounds(BoundingSphere(LPoint3f(0, 0, 0), 1.6))
        self.node.node().setFinal(True)
        self.pose = EAGLE.new_pose()
        self.world = [LMatrix4f() for _ in range(EAGLE.count)]
        self.bones = EAGLE.new_bones()
        self.reset()
        self._pose(0.0)

    def reset(self):
        rng = self.rng
        self.state = "soar"
        self.turning = 1.0 if self.index % 2 == 0 else -1.0     # the way it circles
        self._new_circle(first=True)
        a = rng.uniform(0.0, math.tau)
        self.x = self.cx + math.cos(a) * self.cr
        self.y = self.cy + math.sin(a) * self.cr
        self.z = self.alt
        self.yaw = heading_to(-math.sin(a) * self.turning, math.cos(a) * self.turning)
        self.speed = self.SPEED
        self.bank = 0.0
        self.pitch = 0.0
        self.flap = 0.0             # 0 gliding .. 1 beating its wings
        self.flap_t = rng.uniform(4.0, 12.0)
        self.flap_len = 0.0
        self.phase = rng.uniform(0.0, 6.0)
        self.fold = 0.0             # 1 = wings folded, sitting
        self.timer = rng.uniform(50.0, 110.0) + 60.0 * self.index      # until it flies home
        self.cry_t = rng.uniform(8.0, 30.0)
        self.time = rng.uniform(0.0, 10.0)

    def lie_hurt(self, x, y, z, yaw):
        """It lies wounded at a place and waits (the stranger's quest)."""
        self.state = "hurt"
        self.x, self.y, self.z = x, y, z
        self.yaw = self.rest_yaw = yaw
        self.speed = 0.0
        self.fold = 1.0
        self.flap = 0.0
        self.bank = self.pitch = 0.0
        self.cry_t = self.rng.uniform(4.0, 10.0)

    def rise(self):
        """Up from where it sits, and back to the sky."""
        self.state = "rise"
        self.timer = 8.0
        self.speed = 3.0
        self._new_circle()

    def _new_circle(self, first=False):
        rng = self.rng
        a = rng.uniform(0.0, math.tau)
        d = rng.uniform(0.0, 70.0)
        self.cx = math.cos(a) * d + 12.0
        self.cy = math.sin(a) * d
        self.cr = rng.uniform(42.0, 78.0)
        self.alt = rng.uniform(58.0, 88.0)
        self.circle_t = rng.uniform(40.0, 90.0)

    # ------------------------------------------------------------------ flying
    def _steer(self, dt, tx, ty, tz, climb=2.2):
        """Turn and climb towards a point; returns the distance over the ground that is left."""
        want = heading_to(tx - self.x, ty - self.y)
        diff = angle_diff(want, self.yaw)
        turn = clamp(diff, -self.TURN * dt, self.TURN * dt)
        self.yaw = wrap_angle(self.yaw + turn)
        rate = turn / dt if dt > 0.0 else 0.0
        self.bank = damp(self.bank, clamp(-rate * 2.2, -40.0, 40.0), 2.5, dt)       # it leans into the turn
        dz = clamp(tz - self.z, -climb * dt, climb * dt)
        self.z += dz
        self.pitch = damp(self.pitch, clamp(dz / max(dt, 1e-4) * 4.0, -25.0, 25.0), 3.0, dt)
        fx, fy = heading_vec(self.yaw)
        self.x += fx * self.speed * dt
        self.y += fy * self.speed * dt
        return math.hypot(tx - self.x, ty - self.y)

    def update(self, dt, wildlife):
        game = self.game
        self.time += dt
        st = self.state
        ex, ey, ez = wildlife.perch(self.index)
        if st == "soar":
            self.speed = damp(self.speed, self.SPEED, 1.0, dt)
            ang = math.atan2(self.y - self.cy, self.x - self.cx) + 0.5 * self.turning
            # never lower than well above the land under it
            floor = game.world.terrain.height(self.x, self.y) + 24.0
            self._steer(dt, self.cx + math.cos(ang) * self.cr, self.cy + math.sin(ang) * self.cr, max(self.alt, floor))
            self.circle_t -= dt
            if self.circle_t <= 0.0:
                self._new_circle()
            self.flap_t -= dt
            if self.flap_t <= 0.0:                               # a few beats now and then
                self.flap_t = self.rng.uniform(9.0, 22.0)
                self.flap_len = self.rng.uniform(1.2, 2.2)
            self.flap_len -= dt
            self.flap = damp(self.flap, 1.0 if (self.flap_len > 0.0 or self.z < floor - 1.0) else 0.0, 4.0, dt)
            self.cry_t -= dt
            if self.cry_t <= 0.0:
                self.cry_t = self.rng.uniform(22.0, 55.0)
                game.sound.play("eagle", self.rng.uniform(0.7, 1.0), (self.x, self.y, self.z), vary=0.04)
            self.timer -= dt
            if self.timer <= 0.0:
                if wildlife.nest_free(self):
                    self.state = "home"
                else:
                    self.timer = 25.0
        elif st == "home":
            # a long glide to a point above the nest
            self.flap = damp(self.flap, 0.0, 2.0, dt)
            left = self._steer(dt, ex, ey, ez + 16.0, 2.6)
            if left < 30.0:
                self.state = "land"
        elif st == "land":
            self.speed = damp(self.speed, 4.2, 1.2, dt)
            self.flap = damp(self.flap, 1.0, 4.0, dt)
            left = math.hypot(ex - self.x, ey - self.y)
            if left > 7.0:
                self._steer(dt, ex, ey, ez + 0.6 + min(left * 0.5, 14.0), 3.2)
            else:
                # the last metres: straight down onto the nest, wings beating
                dx, dy, dz = ex - self.x, ey - self.y, ez - self.z
                d3 = math.sqrt(dx * dx + dy * dy + dz * dz)
                k = min(1.0, 4.0 * dt / max(d3, 1e-3))
                self.x += dx * k
                self.y += dy * k
                self.z += dz * k
                self.bank = damp(self.bank, 0.0, 4.0, dt)
                self.pitch = damp(self.pitch, 18.0, 4.0, dt)
                if d3 < 0.25:
                    self.state = "perch"
                    self.timer = self.rng.uniform(28.0, 70.0)
                    self.x, self.y, self.z = ex, ey, ez
                    self.speed = 0.0
        elif st == "perch":
            self.fold = damp(self.fold, 1.0, 5.0, dt)
            self.flap = damp(self.flap, 0.0, 6.0, dt)
            self.bank = damp(self.bank, 0.0, 6.0, dt)
            self.pitch = damp(self.pitch, 0.0, 6.0, dt)
            lx, ly = cfg.LAKE_CENTER
            want = heading_to(lx - self.x, ly - self.y) + 25.0 * math.sin(self.time * 0.31)
            self.yaw = wrap_angle(self.yaw + clamp(angle_diff(want, self.yaw), -60.0 * dt, 60.0 * dt))
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "rise"
                self.timer = 7.0
                self.speed = 3.0
        elif st == "hurt":
            # the third eagle: it sits on the ground by the river's spring and cannot fly
            self.fold = damp(self.fold, 1.0, 5.0, dt)
            self.flap = damp(self.flap, 0.0, 6.0, dt)
            self.bank = damp(self.bank, 0.0, 6.0, dt)
            self.pitch = damp(self.pitch, 0.0, 6.0, dt)
            self.speed = 0.0
            p = game.player
            d = math.hypot(p.x - self.x, p.y - self.y)
            want = heading_to(p.x - self.x, p.y - self.y) if d < 9.0 else self.rest_yaw + 30.0 * math.sin(self.time * 0.27)
            self.yaw = wrap_angle(self.yaw + clamp(angle_diff(want, self.yaw), -70.0 * dt, 70.0 * dt))
            self.cry_t -= dt
            if self.cry_t <= 0.0:
                self.cry_t = self.rng.uniform(14.0, 30.0)
                if d < 45.0:
                    game.sound.play("eagle", 0.45, (self.x, self.y, self.z + 0.3), 0.82, vary=0.04)
        elif st == "rise":
            self.fold = damp(self.fold, 0.0, 6.0, dt)
            self.flap = damp(self.flap, 1.0, 6.0, dt)
            self.speed = damp(self.speed, self.SPEED, 0.8, dt)
            self._steer(dt, self.cx, self.cy, self.z + 30.0, 3.4)
            self.timer -= dt
            if self.timer <= 0.0:
                self.state = "soar"
                self._new_circle()
                self.timer = self.rng.uniform(80.0, 170.0)
        self._pose(dt)

    def _pose(self, dt):
        pose = self.pose
        self.phase += dt * (16.0 if self.state in ("land", "rise") else 13.0) * (0.25 + 0.75 * self.flap)
        f = self.flap
        s = math.sin(self.phase)
        glide = 7.0 + 2.5 * math.sin(self.time * 0.7)                # the tips a little raised
        a1 = lerp(glide, 30.0 * s, f)
        a2 = lerp(9.0, 22.0 * math.sin(self.phase - 0.9), f)
        k = self.fold
        # folded: the arm hangs down along the body, the hand lies back along it
        r1 = lerp(a1, -76.0, k)
        h1 = lerp(0.0, 24.0, k)
        r2 = lerp(a2, -4.0, k)
        h2 = lerp(0.0, 96.0, k)
        pose[EJ["wr1"]].set(-h1, 0.0, -r1)
        pose[EJ["wr2"]].set(-h2, 0.0, -r2)
        pose[EJ["wl1"]].set(h1, 0.0, r1)
        pose[EJ["wl2"]].set(h2, 0.0, r2)
        pose[EJ["tail"]].set(0.0, lerp(-3.0 * f * s, -18.0, k), 0.0)
        pose[EJ["head"]].set(lerp(0.0, 30.0 * math.sin(self.time * 0.5), k), lerp(-4.0, -38.0, k), 0.0)
        pose[EJ["body"]].set(0.0, lerp(0.0, 52.0, k), 0.0)           # sitting, it stands upright
        EAGLE.solve(pose, self.world, LVecBase3f(0.0, 0.0, 0.035 * f * s + 0.16 * k))
        EAGLE.skin(self.world, self.bones)
        self.node.setShaderInput("bones", self.bones)
        self.node.setPos(self.x, self.y, self.z)
        self.node.setHpr(self.yaw, self.pitch * (1.0 - k), self.bank * (1.0 - k))


# ====================================================================== the fish
FISH_NEAR = 40.0                # metres: fish further from the ranger are neither drawn nor moved
FISH_JOINTS = [("body", None, (0.0, 0.03, 0.0)), ("hind", "body", (0.0, -0.04, 0.0)), ("tail", "hind", (0.0, -0.10, 0.0))]
FISH = Skeleton(FISH_JOINTS)
RIVER_FISH_Y = (-90.0, 20.0)    # the stretch of the great river the river's fish keep to (near the bridge)


class Fish:
    def __init__(self, game, index, river=False):
        self.game = game
        self.river = river              # a fish of the great river beyond the far meadow (else of the lake)
        self.rng = random.Random((7400 if river else 7000) + index)
        self.node = NodePath("fish")
        self.node.attachNewNode(item_node("fish_swim", skinned=True))
        self.node.reparentTo(game.creature_root)
        self.size = self.rng.uniform(1.3, 2.1)
        self.node.setScale(self.size)
        self.node.setShader(game.gfx.shaders.get("skinned"))
        self.node.setTexture(game.gfx.tex.white)
        self.node.node().setBounds(BoundingSphere(LPoint3f(0, 0, 0), 0.4))
        self.node.node().setFinal(True)
        self.pose = FISH.new_pose()
        self.world = [LMatrix4f() for _ in range(FISH.count)]
        self.bones = FISH.new_bones()
        self.away = 0.0             # seconds until a caught fish is replaced by another
        self.shown = True
        self.reset()
        FISH.solve(self.pose, self.world)
        FISH.skin(self.world, self.bones)
        self.node.setShaderInput("bones", self.bones)
        self.node.setPos(self.x, self.y, self.z)

    def level(self, x, y):
        """The water's surface where the fish is."""
        return self.game.world.terrain.water_level(x, y) if self.river else cfg.WATER_LEVEL

    def _spot(self, deep=-1.0):
        """A place in the lake (or in its stretch of the great river) where the water is deep enough:
        (x, y, bed)."""
        ter = self.game.world.terrain
        if self.river:
            sec = ter.great["section"]
            y0, y1 = RIVER_FISH_Y
            k = [i for i in range(len(sec["y"])) if y0 < sec["y"][i] < y1]
            for _ in range(30):
                i = k[self.rng.randrange(len(k))]
                x = float(sec["x"][i]) + self.rng.uniform(-6.0, 6.0)
                y = float(sec["y"][i]) + self.rng.uniform(-2.0, 2.0)
                bed = ter.height(x, y)
                if ter.in_great_river(x, y) and bed < self.level(x, y) + deep:
                    return x, y, bed
            i = k[len(k) // 2]
            return float(sec["x"][i]), float(sec["y"][i]), ter.height(float(sec["x"][i]), float(sec["y"][i]))
        lx, ly = cfg.LAKE_CENTER
        for _ in range(30):
            a = self.rng.uniform(0.0, math.tau)
            d = 44.0 * math.sqrt(self.rng.random())
            x, y = lx + math.cos(a) * d * 1.25, ly + math.sin(a) * d
            bed = ter.height(x, y)
            if bed < deep:
                return x, y, bed
        return lx, ly, ter.height(lx, ly)

    def reset(self):
        self.x, self.y, bed = self._spot()
        top = self.level(self.x, self.y)
        self.z = self.rng.uniform(bed + 0.25, top - 0.35) if bed < top - 0.7 else top - 0.35
        self.yaw = self.rng.uniform(-180.0, 180.0)
        self.speed = 0.5
        self.fright = 0.0
        self.phase = self.rng.uniform(0.0, 6.0)
        self.away = 0.0
        self._target()
        self.node.show()
        self.shown = True

    def _target(self):
        x, y, bed = self._spot()
        self.tx, self.ty = x, y
        self.tz = self.rng.uniform(bed + 0.25, self.level(x, y) - 0.35)
        self.timer = self.rng.uniform(5.0, 14.0)

    def update(self, dt, px, py, pz, wet):
        if self.away > 0.0:
            self.away -= dt
            if self.away <= 0.0:
                self.reset()
            return
        ter = self.game.world.terrain
        self.timer -= dt
        d = math.hypot(self.tx - self.x, self.ty - self.y)
        if self.timer <= 0.0 or d < 0.8:
            self._target()
        # a swimmer close by frightens it
        if wet and self.fright <= 0.0 and (px - self.x) ** 2 + (py - self.y) ** 2 < 3.6 ** 2 and abs(pz - self.z) < 3.0:
            away = math.atan2(self.y - py, self.x - px) + self.rng.uniform(-0.5, 0.5)
            self.tx = self.x + math.cos(away) * 9.0
            self.ty = self.y + math.sin(away) * 9.0
            self.fright = 1.8
            self.timer = 3.0
        self.fright = max(0.0, self.fright - dt)
        self.speed = damp(self.speed, 2.9 if self.fright > 0.0 else 0.55, 5.0, dt)
        want = heading_to(self.tx - self.x, self.ty - self.y)
        self.yaw = wrap_angle(self.yaw + clamp(angle_diff(want, self.yaw), -150.0 * dt, 150.0 * dt))
        fx, fy = heading_vec(self.yaw)
        nx, ny = self.x + fx * self.speed * dt, self.y + fy * self.speed * dt
        bed = ter.height(nx, ny)
        top = self.level(nx, ny)
        if bed > top - 0.55 or (self.river and not ter.in_great_river(nx, ny)):
            self._target()                              # too shallow ahead: turn back into deep water
        else:
            self.x, self.y = nx, ny
        self.z = clamp(self.z + clamp(self.tz - self.z, -0.4 * dt, 0.4 * dt), bed + 0.16, top - 0.22)
        self.phase += dt * (3.0 + self.speed * 7.0)
        s = math.sin(self.phase)
        self.pose[0].set(-5.0 * s, 0.0, 0.0)
        self.pose[1].set(17.0 * s, 0.0, 0.0)
        self.pose[2].set(28.0 * math.sin(self.phase - 1.0), 0.0, 0.0)
        FISH.solve(self.pose, self.world)
        FISH.skin(self.world, self.bones)
        self.node.setShaderInput("bones", self.bones)
        self.node.setPos(self.x, self.y, self.z)
        self.node.setH(self.yaw)


def eagle_place(ter):
    """Where the wounded eagle lies: by the stream below the spring, on its low dry margin: ground
    that is not steep, a hand above the water, and as near the spring as such ground is found. (The
    banks higher up are too steep to be climbed from the stream.) Returns x, y, z and the way it
    faces (down the stream)."""
    up = ter.river["sections"][0]
    best = None
    for k in range(10, min(34, len(up["x"]) - 1)):
        dx, dy = up["x"][k + 1] - up["x"][k - 1], up["y"][k + 1] - up["y"][k - 1]
        dn = math.hypot(dx, dy) or 1.0
        for side in (1.0, -1.0):
            for o in (UPPER["bed"] + 0.35, UPPER["bed"] + 0.65, UPPER["bed"] + 0.95):
                x, y = float(up["x"][k] - dy / dn * o * side), float(up["y"][k] + dx / dn * o * side)
                above = ter.height(x, y) - float(up["z"][k])
                steep = max(math.hypot(*ter.gradient(x + ax, y + ay))
                            for ax, ay in ((0.0, 0.0), (0.7, 0.0), (-0.7, 0.0), (0.0, 0.7), (0.0, -0.7)))
                bad = max(steep - 0.75, 0.0) * 4.0 + (0.0 if 0.03 <= above <= 0.7 else 1.0 + abs(above))
                score = bad + 0.02 * k
                if best is None or score < best[0]:
                    best = (score, x, y, heading_to(dx, dy))
    _s, x, y, yaw = best
    return x, y, ter.height(x, y), yaw


# ====================================================================== all of it
class Wildlife:
    def __init__(self, game):
        self.game = game
        ex, ey, ez = game.world.landmarks.eyrie
        self.eyrie = (ex, ey, ez)
        self.eagles = [Eagle(game, i) for i in range(3)]
        # the third one has been shot down: it lies by the spring of the river until somebody helps it
        self.spring = eagle_place(game.world.terrain)
        lx, ly, lz = game.world.terrain.lookout
        vx, vy = game.world.terrain.lookout_view
        self.lookout_perch = (lx + vx * (cfg.LOOKOUT_RADIUS - 0.35) + vy * 3.0, ly + vy * (cfg.LOOKOUT_RADIUS - 0.35) - vx * 3.0,
                              lz + 0.60)
        self.eagles[2].lie_hurt(*self.spring)
        self.fish = [Fish(game, i) for i in range(FISHING["fish"])]
        self.fish += [Fish(game, i, river=True) for i in range(FISHING["river_fish"])]

    def perch(self, index):
        """Where an eagle sits: the nest for one, the rim of it for the other."""
        ex, ey, ez = self.eyrie
        if index == 2:
            return self.lookout_perch           # the third one comes down on the lookout's wall
        return (ex, ey, ez) if index == 0 else (ex + 0.9, ey - 0.5, ez + 0.05)

    def nest_free(self, who):
        if who.index == 2:
            # its place is the lookout: it goes there only when nobody is on it
            p = self.game.player
            lx, ly, _lz = self.game.world.terrain.lookout
            return self.game.flags.get("stranger_gone") and math.hypot(p.x - lx, p.y - ly) > 60.0
        return all(e is who or e.index == 2 or e.state == "soar" for e in self.eagles)

    def wounded(self):
        """The eagle that lies at the spring, or None when it flies again."""
        e = self.eagles[2]
        return e if e.state == "hurt" else None

    def reset(self):
        for e in self.eagles:
            e.reset()
        self.eagles[2].lie_hurt(*self.spring)
        for f in self.fish:
            f.reset()

    def update(self, dt):
        if dt <= 0.0:
            return
        if self.eagles[2].state == "hurt" and self.game.flags.get("eagle_freed"):
            e = self.eagles[2]                  # (a loaded game in which it flies already)
            e.reset()
        for e in self.eagles:
            e.update(dt, self)
        # fish are seen only from close by (under water, or through it from the shore): only those
        # near the ranger swim and are drawn; the others wait where they are
        p = self.game.player
        wet = p.swimming or p.z < cfg.WATER_LEVEL - 0.3 or (p.x > 500.0 and p.z < self.game.world.terrain.water_level(p.x, p.y) - 0.3)
        for f in self.fish:
            if f.away > 0.0:
                f.update(dt, p.x, p.y, p.z + 0.8, wet)          # (only counts down until it is back)
                continue
            near = (f.x - p.x) ** 2 + (f.y - p.y) ** 2 < FISH_NEAR * FISH_NEAR
            if near != f.shown:
                f.shown = near
                if near:
                    f.node.show()
                else:
                    f.node.hide()
            if near:
                f.update(dt, p.x, p.y, p.z + 0.8, wet)

    def fish_caught(self, pos):
        """A fish was pulled out: the one nearest to the float is gone for a while."""
        there = [f for f in self.fish if f.away <= 0.0]
        if not there:
            return
        f = min(there, key=lambda q: (q.x - pos[0]) ** 2 + (q.y - pos[1]) ** 2)
        f.away = 150.0
        f.node.hide()
