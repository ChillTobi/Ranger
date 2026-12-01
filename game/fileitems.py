"""Tools from model files (models/*.glb) in place of the ones built from code (items.py).

A tool from a file comes in whatever way its maker laid it. Here it is turned into the frame the game's
own tool of that kind uses, found from its shape, so that everything that holds, wears, drops or shows
it (the hands, a belt, the ground, the pack's pictures) needs no change:
  * the haft is the long axis (measured on the lower part, where the head does not pull it aside);
  * the head is at the end that is wider; the haft runs from there along +Y;
  * the blade is the side of the head that reaches furthest from the haft: it points to -Z;
  * it is scaled to the game's length and its foot put where the game's own foot is.

ITEM_MODELS in stats.py says which items come from files. A missing or broken file: the old tool.
"""
import os

import numpy as np

from .glbmodel import StaticModel
from .meshgen import Mesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_CACHE = {}


class FileTool:
    def __init__(self, spec):
        m = StaticModel(os.path.join(ROOT, spec["file"]))
        p = m.pos
        # By its shape, not by where its points are: a head has many points, a long round haft has only
        # rings at its ends, so averages of points lean to the head (the tomahawk's did: it was held by its
        # head). The tool is cut in slices along its longest axis, and each slice is measured by its box.
        c = 0.5 * (p.min(axis=0) + p.max(axis=0))
        axes = np.linalg.svd(p - p.mean(axis=0))[2]
        a = max(axes, key=lambda v: float(np.ptp(p @ v)))
        for _ in range(3):
            t = (p - c) @ a
            lo, hi = float(t.min()), float(t.max())
            u = np.cross(a, axes[0] if abs(axes[0] @ a) < 0.9 else axes[1])
            u /= np.linalg.norm(u)
            w = np.cross(a, u)
            n = 32
            cuts = np.linspace(lo, hi, n + 1)
            sizes, centres, mids = [], [], []
            for t0, t1 in zip(cuts[:-1], cuts[1:]):
                sel = (t >= t0) & (t <= t1)
                if not sel.any():
                    continue
                pu, pw = p[sel] @ u, p[sel] @ w
                sizes.append(max(np.ptp(pu), np.ptp(pw)))
                centres.append((0.5 * (pu.max() + pu.min()), 0.5 * (pw.max() + pw.min())))
                mids.append(0.5 * (t0 + t1))
            sizes, centres, mids = np.array(sizes), np.array(centres), np.array(mids)
            # the head is at the end whose slices are widest: it goes to +t
            span = hi - lo
            near_lo = sizes[mids < lo + 0.25 * span].max(initial=0.0)
            near_hi = sizes[mids > hi - 0.25 * span].max(initial=0.0)
            if near_lo > near_hi:
                a, u = -a, -u
                continue                                    # (measure again the right way round)
            # the haft: the thin slices below the head; its line runs through their middles
            thin = (sizes < 1.8 * np.percentile(sizes, 30)) & (mids < hi - 0.3 * span)
            if thin.sum() >= 2:
                pts =np.array([a * tm + u * cu + w * cw for tm, (cu, cw) in zip(mids[thin], centres[thin])])
                pc = pts.mean(axis=0)
                d = np.linalg.svd(pts - pc)[2][0] if len(pts) > 2 and np.ptp(mids[thin]) > 0.2 * span else a
                a = d if d @ a > 0 else -d
                c = pc - a * (pc @ a)                      # a point on the haft's line
            self.haft_radius_file = 0.5 * float(np.median(sizes[thin])) if thin.any() else 0.05 * span
        t = (p - c) @ a
        off = (p - c) - np.outer(t, a)
        r = np.linalg.norm(off, axis=1)
        lo, hi = float(t.min()), float(t.max())
        head = t > lo + 0.7 * (hi - lo)
        i = int(np.argmax(np.where(head, r, 0.0)))
        blade = off[i] / r[i]
        blade -= a * (blade @ a)
        blade /= np.linalg.norm(blade)
        # the game's frame: +Y along the haft to the head, -Z towards the edge, X completes it
        y = a
        z = -blade
        x = np.cross(y, z)
        rot = np.stack([x, y, z])                       # rows: the file's vectors that become X, Y, Z
        k = spec["length"] / (hi - lo)
        self.scale = k
        q = ((p - c) @ rot.T) * k
        q[:, 1] += spec["foot"] - q[:, 1].min()
        # the haft: its thickness, and where it goes into the head (the radius jumps there)
        self.haft_radius = self.haft_radius_file * k
        ys = q[:, 1]
        rr = r * k
        steps = np.linspace(ys.min(), ys.max(), 60)
        self.eye = float(ys.max())
        for y0, y1 in zip(steps[:-1], steps[1:]):
            sel = (ys >= y0) & (ys < y1)
            if sel.any() and y0 > ys.min() + 0.5 * (ys.max() - ys.min()) and rr[sel].max() > self.haft_radius * 2.2:
                self.eye = float(y0)
                break
        mesh = Mesh()
        mesh.add(q, m.nrm @ rot.T, m.uv, m.tri, (1.0, 1.0, 1.0, 1.0))
        self.mesh = mesh
        self.image = m.image
        self.credit = m.credit
        self.texture = None

    def make_texture(self):
        if self.texture is None and self.image:
            from panda3d.core import PNMImage, SamplerState, StringStream, Texture
            img = PNMImage()
            img.read(StringStream(self.image))
            tex = Texture("tool_tex")
            tex.load(img)
            tex.setMinfilter(SamplerState.FTLinearMipmapLinear)
            tex.setMagfilter(SamplerState.FTLinear)
            tex.setAnisotropicDegree(4)
            self.texture = tex
        return self.texture


def file_tool(key):
    """The tool from a file for an item key, or None (then the game builds its own)."""
    from .stats import ITEM_MODELS
    spec = ITEM_MODELS.get(key)
    if not spec or not spec.get("file"):
        return None
    if key not in _CACHE:
        try:
            _CACHE[key] = FileTool(spec)
        except Exception as e:
            print("Model %s not used: %s" % (spec["file"], e))
            _CACHE[key] = None
    return _CACHE[key]
