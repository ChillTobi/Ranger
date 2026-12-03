"""Waypoints for fast travel (the user's wish): a waystone at the camp, known from the start, and one by
the bridge over the great river, known once the ranger has been there. On the map a known waypoint's name
stands in a red frame; a click on it asks whether to travel there. The way takes three hours, which pass
as they do in a sleep, and afterwards the ranger is weary: for five minutes his stamina comes back at half
its pace (TRAVEL in config.py)."""
import math

import numpy as np
from panda3d.core import BitMask32

from . import config as cfg
from .mathutil import mat_chain, mat_rot_z, mat_translate
from .meshgen import Mesh, blob, box
from .personfile import read_static
from .sky import clock_text
from .vegetation import Collider


def _in_lane(game, x, y):
    """Within 2.5 m of the lane between the practice target and the shooting peg (and a little beyond)."""
    butt = getattr(game, "butt", None)
    if butt is None:
        return False
    from .stats import CONTEST
    cx, cy, _cz = butt.pos
    fx, fy = butt.face
    t = (x - cx) * fx + (y - cy) * fy
    side = abs((x - cx) * fy - (y - cy) * fx)
    return -1.0 < t < CONTEST["distance"] + 3.0 and side < 2.5


def _free_spot(ter, phys, x0, y0, game=None):
    """The nearest place to (x0, y0) that is dry, flat enough and clear of trunks, rocks and paths (and of
    the target's lane)."""
    for i in range(120):
        a = i * 2.39996
        r = 0.0 if i == 0 else 0.7 * math.sqrt(i)
        x, y = x0 + math.cos(a) * r, y0 + math.sin(a) * r
        gx, gy = ter.gradient(x, y)
        if ter.in_river(x, y) or gx * gx + gy * gy > 0.12 or ter.mask_at(ter.path_dist, x, y) < 1.6:
            continue
        if any(math.hypot(c.x - x, c.y - y) < c.r + 1.4 for c in phys.nearby(x, y, 2.0)):
            continue
        if game is not None and _in_lane(game, x, y):
            continue
        return x, y
    return x0, y0


class Waypoint:
    def __init__(self, wid, name, x, y, z, arrive):
        self.id = wid
        self.name = name
        self.x, self.y, self.z = x, y, z
        self.arrive = arrive                # where the ranger stands when he comes here: beside the stone


class Waypoints:
    def __init__(self, game):
        self.game = game
        world = game.world
        ter, phys = world.terrain, world.physics
        rng = np.random.default_rng(cfg.WORLD_SEED + 211)
        self.all = []
        mesh = Mesh()
        proto = read_static("models/waystone.glb")
        for wid, name, (wx, wy) in cfg.WAYPOINTS:
            x, y = _free_spot(ter, phys, wx, wy, game)
            z = ter.height(x, y)
            # the ranger arrives on the way beside it (the nearest point of a path, a step off the stone)
            ax, ay = x, y
            for r in np.arange(1.5, 8.0, 0.5):
                best = None
                for k in range(16):
                    a = k * math.tau / 16.0
                    px, py = x + math.cos(a) * r, y + math.sin(a) * r
                    d = ter.mask_at(ter.path_dist, px, py)
                    if d < 1.2 and not ter.in_river(px, py) and (best is None or d < best[0]):
                        best = (d, px, py)
                if best is not None:
                    ax, ay = best[1], best[2]
                    break
            self.all.append(Waypoint(wid, name, x, y, z, (ax, ay)))
            # the waystone: a slender standing stone with a red band, made in Blender (tools/models/waystone.py)
            turn = float(rng.random() * 360.0)
            if proto is not None:
                mesh.add_mesh(proto.copy().transform(mat_chain(mat_translate(x, y, z), mat_rot_z(turn))))
                phys.add(Collider(x, y, 0.22, z - 0.3, z + 1.08, "rock"))
                continue
            st = blob(0.32, 0.26, 0.75, seed=int(rng.integers(1 << 30)), subdiv=2, rough=0.12, uv_scale=0.5)
            up = np.clip(st.nrm[:, 2], 0.0, 1.0)
            st.col[:, 0] = 0.80 - 0.10 * up
            st.col[:, 1] = 0.80 - 0.04 * up
            st.col[:, 2] = 0.78 - 0.12 * up
            band = (st.pos[:, 2] > 0.30) & (st.pos[:, 2] < 0.44)
            st.col[band, :3] = (0.66, 0.10, 0.07)
            st.transform(mat_chain(mat_translate(x, y, z + 0.62), mat_rot_z(turn)))
            mesh.add_mesh(st)
            cap = box(0.5, 0.42, 0.08, color=(0.70, 0.69, 0.66, 1.0), uv_scale=0.6)
            cap.transform(mat_chain(mat_translate(x, y, z + 1.38), mat_rot_z(float(rng.random() * 360.0))))
            mesh.add_mesh(cap)
            phys.add(Collider(x, y, 0.36, z - 0.3, z + 1.42, "rock"))
        node = world.root.attachNewNode(mesh.to_node("waystones"))
        node.setShader(game.gfx.shaders.get("object"))
        node.setTexture(game.gfx.tex.white if proto is not None else game.gfx.tex.rock)
        node.hide(BitMask32(cfg.MASK_REFLECT))
        self.node = node
        self.question = TravelQuestion(game)

    def by_id(self, wid):
        for w in self.all:
            if w.id == wid:
                return w
        return None

    def known(self, w):
        return w.id == "camp" or bool(self.game.flags.get("wp_" + w.id))

    def update(self):
        """Has the ranger come to a waystone he did not know?"""
        g = self.game
        p = g.player
        for w in self.all:
            if not self.known(w) and math.hypot(p.x - w.x, p.y - w.y) < cfg.TRAVEL["found"]:
                g.flags["wp_" + w.id] = True
                g.hud.banner("Waypoint: " + w.name, 4.0)
                g.message("A waystone with a red band. From now on you can travel here from your map (%s)." % g.key_label("map"))

    def ask(self, wid):
        """The ranger clicked a waypoint on his map: ask him whether to go there."""
        g = self.game
        w = self.by_id(wid)
        p = g.player
        if math.hypot(p.x - w.x, p.y - w.y) < cfg.TRAVEL["here"]:
            g.message("You are at %s already." % w.name.lower())
            return False
        why = self.cannot()
        if why:
            g.message(why)
            return False
        self.question.target = w
        g.close_map()
        g.start_dialogue(self.question)
        return True

    def cannot(self):
        g = self.game
        p = g.player
        if p.swimming or not p.on_ground:
            return "Not from here."
        if g.hunted():
            return "You cannot travel while you are hunted."
        return None


class TravelQuestion:
    """Not a person: the question whether to travel, asked in the box in which people talk."""
    name = "Travel"

    def __init__(self, game):
        self.game = game
        self.talking = False
        self.talk_t = 0.0
        self.target = None

    def dialogue(self, game):
        w = self.target
        h = game.world.sky.hour
        t = cfg.TRAVEL
        text = ("Travel to %s? The way takes %d hours: it is %s now, it will be %s when you get there. You will be "
                "weary from the road, and your strength will come back slowly for %d minutes." % (
                    w.name.lower(), round(t["hours"]), clock_text(h), clock_text((h + t["hours"]) % 24.0), round(t["weary"] / 60.0)))
        return text, [("Go there.", self.go), ("Not now.", None)]

    def go(self):
        self.game.pending_travel = self.target.id
        return None
