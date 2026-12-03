"""The practice target at the camp: a butt of straw on three legs, with rings painted on it. Arrows
stick in it and can be pulled out again; the game says which ring was hit, and from how far."""
import math

from .mathutil import mat_chain, mat_rot_x, mat_translate
from .meshgen import Mesh, cylinder, disc, tube
from .stats import TARGET
from .vegetation import Collider

HEIGHT = 1.20               # of its middle above the ground
RING_COLORS = ((0.93, 0.76, 0.20, 1.0), (0.74, 0.16, 0.12, 1.0), (0.20, 0.36, 0.62, 1.0), (0.12, 0.12, 0.13, 1.0))
RING_NAMES = ("The gold", "Red", "Blue", "Black")


def _place(game):
    """A spot at the edge of the camp with a free lane to shoot along: (x, y, face x, face y), the face
    looking down the lane. Found by search, so that it takes room nobody else stands in."""
    from . import config as cfg
    phys = game.world.physics
    ter = game.world.terrain
    cx, cy = cfg.CAMP_POS
    base = ter.height(cx, cy)

    def free(x, y, r):
        return not any(math.hypot(c.x - x, c.y - y) < c.r + r for c in phys.nearby(x, y, r + 1.5))

    for radius in (12.0, 14.0, 10.5, 16.0):
        for k in range(18):
            a = math.radians(200.0 + k * 20.0)
            x, y = cx + math.cos(a) * radius, cy + math.sin(a) * radius
            if abs(ter.height(x, y) - base) > 0.7 or not free(x, y, 1.3) or ter.mask_at(ter.mask_path, x, y) > 0.3:
                continue
            for j in range(12):
                f = a + math.pi * 0.5 + j * math.tau / 12.0         # along the edge of the clearing first
                fx, fy = math.cos(f), math.sin(f)
                ok = True
                for step in range(2, 20):
                    px, py = x + fx * step, y + fy * step
                    if (not free(px, py, 0.8) or abs(ter.height(px, py) - base) > 1.2
                            or math.hypot(px - cx, py - cy) < 7.5):   # (not across the fire, where people sit)
                        ok = False
                        break
                if ok:
                    return x, y, fx, fy
    return cx + 12.0, cy + 2.0, 1.0, 0.0


class Target:
    def __init__(self, game):
        self.game = game
        gfx = game.gfx
        x, y, fx, fy = _place(game)
        z = game.world.terrain.height(x, y)
        self.pos = (x, y, z + HEIGHT)
        self.face = (fx, fy)
        self.radius = TARGET["radius"]
        self.best = 0                       # the most points one arrow has made
        m = Mesh()
        straw = (0.80, 0.68, 0.38, 1.0)
        butt = cylinder(self.radius, self.radius, 0.16, 20, cap_bottom=True, cap_top=True, color=straw)
        m.add_mesh(butt)
        m.add_mesh(disc(self.radius - 0.012, 20, 0.1605, (0.93, 0.92, 0.88, 1.0)))
        for k in range(len(TARGET["rings"]) - 1, -1, -1):
            m.add_mesh(disc(TARGET["rings"][k], 20, 0.1612 + 0.0006 * (len(TARGET["rings"]) - k), RING_COLORS[k]))
        m.transform(mat_chain(mat_translate(0.0, -0.08, HEIGHT), mat_rot_x(-90.0)))        # the face looks along +Y
        wood = (0.42, 0.30, 0.18, 1.0)
        for sx, sy in ((-0.34, -0.10), (0.34, -0.10), (0.0, -0.62)):
            m.add_mesh(tube([(sx, sy, -0.05), (sx * 0.25, -0.10 + (sy + 0.10) * 0.2, HEIGHT + 0.30)], [0.028, 0.022],
                            segs=6, cap_end=True, color=wood))
        m.add_mesh(tube([(-0.36, -0.105, HEIGHT - 0.36), (0.36, -0.105, HEIGHT - 0.36)], [0.02, 0.02], segs=5,
                        cap_start=True, cap_end=True, color=wood))
        self.node = game.world.root.attachNewNode(m.to_node("practice_target"))
        self.node.setShader(gfx.shaders.get("object"))
        self.node.setTexture(gfx.tex.white)
        self.node.setPos(x, y, z)
        self.node.setH(math.degrees(math.atan2(-fx, fy)))
        self.collider = Collider(x - fx * 0.2, y - fy * 0.2, 0.42, z - 0.2, z + 0.5, "prop")
        game.world.physics.add(self.collider)

    def ray_hit(self, p0, d, length):
        """Where an arrow on its way p0 + d * t (t up to length) strikes the face: (t, metres from the middle)."""
        fx, fy = self.face
        denom = d[0] * fx + d[1] * fy
        if denom > -1e-6:                   # (it does not come towards the face)
            return None
        cx, cy, cz = self.pos
        t = ((cx - p0[0]) * fx + (cy - p0[1]) * fy) / denom
        if t < 0.0 or t > length:
            return None
        hx, hy, hz = p0[0] + d[0] * t, p0[1] + d[1] * t, p0[2] + d[2] * t
        r = math.sqrt((hx - cx) ** 2 + (hy - cy) ** 2 + (hz - cz) ** 2)
        return (t, r) if r <= self.radius else None

    def struck(self, a, r, pos, d, by_player):
        """An arrow has struck the face: it sticks (straw breaks no arrow), and the hit is called."""
        game = self.game
        game.sound.play("arrow_wood", 0.9, pos, 0.85)
        game.effects.burst("dust", pos, (-d[0], -d[1], -d[2]), 0.6)
        a.x, a.y, a.z = pos[0] + d[0] * 0.10, pos[1] + d[1] * 0.10, pos[2] + d[2] * 0.10
        game.projectiles._orient(a)
        keep = getattr(a.owner, "keep_arrow", None)         # (Lilly's arrows stay hers: she fetches them)
        if keep is not None:
            keep(a.node)
        else:
            if a.kind == "javelin":             # a throwing spear goes deeper into the straw, and stays as it was
                item = getattr(a, "item", None) or "javelin"
                a.x, a.y, a.z = pos[0] + d[0] * 0.18, pos[1] + d[1] * 0.18, pos[2] + d[2] * 0.18
                game.projectiles._orient(a)
            else:
                item = a.kind if a.kind in ("blunt_arrow", "bodkin") else "arrow"
            game.pickups.add_stuck_arrow(a.node, (pos[0] - d[0] * 0.3, pos[1] - d[1] * 0.3, pos[2] - d[2] * 0.3), item)
        points, name = 0, "The white"
        for k, ring in enumerate(TARGET["rings"]):
            if r <= ring:
                points, name = TARGET["points"][k], RING_NAMES[k]
                break
        contest = getattr(game, "contest", None)
        if contest is not None and contest.scored(a, points, name):
            if by_player:
                game.flags["target_hit"] = True
            return                                          # (the contest calls it)
        if not by_player:
            return
        far = math.sqrt((pos[0] - a.origin[0]) ** 2 + (pos[1] - a.origin[1]) ** 2 + (pos[2] - a.origin[2]) ** 2)
        self.best = max(self.best, points)
        game.message("%s%s  %d point%s, from %d m." % (name, "!" if points == TARGET["points"][0] else ":", points,
                                                       "" if points == 1 else "s", round(far)))
        game.flags["target_hit"] = True
        if points == TARGET["points"][0]:
            game.flags["target_gold"] = True
