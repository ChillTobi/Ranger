"""Procedural mesh building: numpy vertex arrays -> Panda3D geometry.

Every mesh uses one vertex layout: position, normal, RGBA colour (8 bit) and one UV set.
Skinned meshes add a "skin" column: (joint 0, joint 1, weight of joint 0, unused).
For vegetation the colour alpha is the wind weight (0 = rigid)."""
import math

import numpy as np
from panda3d.core import (BoundingBox, Geom, GeomNode, GeomTriangles, GeomVertexArrayFormat,
                          GeomVertexData, GeomVertexFormat, InternalName, LPoint3f)

from .mathutil import normalize, normalize_rows

_FORMATS = {}
# the meshes of bodies as they were built, by the name of their node: (positions, skin). A wound is laid
# on the nearest piece of skin, and for that the skin has to be known (see Creature.wound).
SKINS = {}


def _format(skinned):
    if skinned in _FORMATS:
        return _FORMATS[skinned]
    arr = GeomVertexArrayFormat()
    arr.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
    arr.addColumn(InternalName.getNormal(), 3, Geom.NTFloat32, Geom.CNormal)
    arr.addColumn(InternalName.getColor(), 4, Geom.NTUint8, Geom.CColor)
    arr.addColumn(InternalName.getTexcoord(), 2, Geom.NTFloat32, Geom.CTexcoord)
    if skinned:
        arr.addColumn(InternalName.make("skin"), 4, Geom.NTFloat32, Geom.COther)
    fmt = GeomVertexFormat.registerFormat(GeomVertexFormat(arr))
    a0 = fmt.getArray(0)
    offsets = {}
    for i in range(a0.getNumColumns()):
        col = a0.getColumn(i)
        offsets[str(col.getName())] = col.getStart()
    names = ["pos", "nrm", "col", "uv"]
    keys = ["vertex", "normal", "color", "texcoord"]
    formats = [("<f4", 3), ("<f4", 3), ("u1", 4), ("<f4", 2)]
    if skinned:
        names.append("skin")
        keys.append("skin")
        formats.append(("<f4", 4))
    dt = np.dtype({"names": names, "formats": formats,
                   "offsets": [offsets[k] for k in keys], "itemsize": a0.getStride()})
    _FORMATS[skinned] = (fmt, dt)
    return fmt, dt


def _as_colors(color, n):
    c = np.asarray(color, dtype=np.float32)
    if c.ndim == 1:
        if c.shape[0] == 3:
            c = np.append(c, 1.0).astype(np.float32)
        c = np.broadcast_to(c, (n, 4)).copy()
    elif c.shape[1] == 3:
        c = np.concatenate([c, np.ones((len(c), 1), dtype=np.float32)], axis=1)
    return c.astype(np.float32, copy=False)


class Mesh:
    """A triangle soup with per vertex attributes that can be merged, transformed and
    finally converted to a Panda3D Geom."""

    __slots__ = ("pos", "nrm", "col", "uv", "skin", "tri")

    def __init__(self):
        self.pos = np.zeros((0, 3), dtype=np.float32)
        self.nrm = np.zeros((0, 3), dtype=np.float32)
        self.col = np.zeros((0, 4), dtype=np.float32)
        self.uv = np.zeros((0, 2), dtype=np.float32)
        self.skin = np.zeros((0, 4), dtype=np.float32)
        self.tri = np.zeros((0, 3), dtype=np.uint32)

    # ------------------------------------------------------------ building
    @property
    def count(self):
        return len(self.pos)

    @property
    def tri_count(self):
        return len(self.tri)

    def add(self, pos, nrm, uv=None, tri=None, color=(1.0, 1.0, 1.0, 1.0), skin=None):
        pos = np.asarray(pos, dtype=np.float32).reshape(-1, 3)
        n = len(pos)
        nrm = np.asarray(nrm, dtype=np.float32)
        if nrm.ndim == 1:
            nrm = np.broadcast_to(nrm, (n, 3))
        if uv is None:
            uv = np.zeros((n, 2), dtype=np.float32)
        uv = np.asarray(uv, dtype=np.float32).reshape(-1, 2)
        col = _as_colors(color, n)
        if skin is None:
            sk = np.zeros((n, 4), dtype=np.float32)
            sk[:, 2] = 1.0
        else:
            sk = np.asarray(skin, dtype=np.float32)
            if sk.ndim == 1:
                sk = np.broadcast_to(sk, (n, 4))
        base = len(self.pos)
        self.pos = np.concatenate([self.pos, pos])
        self.nrm = np.concatenate([self.nrm, nrm.astype(np.float32)])
        self.uv = np.concatenate([self.uv, uv])
        self.col = np.concatenate([self.col, col])
        self.skin = np.concatenate([self.skin, sk.astype(np.float32)])
        if tri is not None:
            t = np.asarray(tri, dtype=np.int64).reshape(-1, 3) + base
            self.tri = np.concatenate([self.tri, t.astype(np.uint32)])
        return base

    def add_mesh(self, other, mat=None, tint=None):
        """Append another mesh, optionally transformed by a 4x4 matrix."""
        if other.count == 0:
            return self
        pos = other.pos
        nrm = other.nrm
        if mat is not None:
            m = np.asarray(mat, dtype=np.float64)
            pos = (pos.astype(np.float64) @ m[:3, :3].T + m[:3, 3]).astype(np.float32)
            nm = np.linalg.inv(m[:3, :3]).T
            nrm = normalize_rows(nrm.astype(np.float64) @ nm.T).astype(np.float32)
        col = other.col
        if tint is not None:
            t = np.asarray(tint, dtype=np.float32)
            col = col.copy()
            col[:, :len(t)] *= t
        base = len(self.pos)
        self.pos = np.concatenate([self.pos, pos])
        self.nrm = np.concatenate([self.nrm, nrm])
        self.uv = np.concatenate([self.uv, other.uv])
        self.col = np.concatenate([self.col, col])
        self.skin = np.concatenate([self.skin, other.skin])
        self.tri = np.concatenate([self.tri, other.tri + np.uint32(base)])
        return self

    @staticmethod
    def merged(meshes):
        """Merge many meshes at once (much faster than repeated add_mesh)."""
        meshes = [m for m in meshes if m is not None and m.count]
        out = Mesh()
        if not meshes:
            return out
        out.pos = np.concatenate([m.pos for m in meshes])
        out.nrm = np.concatenate([m.nrm for m in meshes])
        out.uv = np.concatenate([m.uv for m in meshes])
        out.col = np.concatenate([m.col for m in meshes])
        out.skin = np.concatenate([m.skin for m in meshes])
        tris = []
        base = 0
        for m in meshes:
            tris.append(m.tri + np.uint32(base))
            base += m.count
        out.tri = np.concatenate(tris)
        return out

    def copy(self):
        m = Mesh()
        m.pos = self.pos.copy()
        m.nrm = self.nrm.copy()
        m.col = self.col.copy()
        m.uv = self.uv.copy()
        m.skin = self.skin.copy()
        m.tri = self.tri.copy()
        return m

    # ------------------------------------------------------------ editing
    def transform(self, mat):
        m = np.asarray(mat, dtype=np.float64)
        self.pos = (self.pos.astype(np.float64) @ m[:3, :3].T + m[:3, 3]).astype(np.float32)
        nm = np.linalg.inv(m[:3, :3]).T
        self.nrm = normalize_rows(self.nrm.astype(np.float64) @ nm.T).astype(np.float32)
        if np.linalg.det(m[:3, :3]) < 0.0:
            self.tri = self.tri[:, ::-1].copy()
        return self

    def transformed(self, mat):
        return self.copy().transform(mat)

    def translate(self, x, y, z):
        self.pos = self.pos + np.array([x, y, z], dtype=np.float32)
        return self

    def set_color(self, color):
        c = np.asarray(color, dtype=np.float32)
        self.col[:, :len(c)] = c
        return self

    def tint(self, color):
        c = np.asarray(color, dtype=np.float32)
        self.col[:, :len(c)] *= c
        return self

    def set_alpha(self, alpha):
        self.col[:, 3] = alpha
        return self

    def set_skin(self, j0, j1=None, w0=1.0):
        self.skin[:, 0] = j0
        self.skin[:, 1] = j0 if j1 is None else j1
        self.skin[:, 2] = w0
        return self

    def blend_skin(self, j0, j1, axis, a0, a1):
        """Weights that fade from joint j0 (coordinate <= a0) to j1 (>= a1) along an axis."""
        t = np.clip((self.pos[:, axis] - a0) / (a1 - a0), 0.0, 1.0)
        t = t * t * (3.0 - 2.0 * t)
        self.skin[:, 0] = j0
        self.skin[:, 1] = j1
        self.skin[:, 2] = 1.0 - t
        return self

    def scale_uv(self, su, sv=None, ou=0.0, ov=0.0):
        if sv is None:
            sv = su
        self.uv = self.uv * np.array([su, sv], dtype=np.float32) + np.array([ou, ov], dtype=np.float32)
        return self

    def flip(self):
        self.tri = self.tri[:, ::-1].copy()
        self.nrm = -self.nrm
        return self

    def double_sided(self):
        """Add back faces (for shaders that do not render two sided)."""
        back = self.copy()
        back.nrm = -back.nrm
        back.tri = back.tri[:, ::-1]
        self.add_mesh(back)
        return self

    def unweld(self):
        """Give every triangle its own three vertices."""
        idx = self.tri.reshape(-1)
        self.pos = self.pos[idx]
        self.nrm = self.nrm[idx]
        self.col = self.col[idx]
        self.uv = self.uv[idx]
        self.skin = self.skin[idx]
        self.tri = np.arange(len(idx), dtype=np.uint32).reshape(-1, 3)
        return self

    def face_normals(self):
        p = self.pos.astype(np.float64)
        a = p[self.tri[:, 0]]
        b = p[self.tri[:, 1]]
        c = p[self.tri[:, 2]]
        return normalize_rows(np.cross(b - a, c - a))

    def flat_shade(self):
        self.unweld()
        fn = self.face_normals().astype(np.float32)
        self.nrm = np.repeat(fn, 3, axis=0)
        return self

    def smooth_shade(self, weld=True, decimals=4):
        """Recompute smooth normals; with weld, vertices at the same position share one."""
        p = self.pos.astype(np.float64)
        a = p[self.tri[:, 0]]
        b = p[self.tri[:, 1]]
        c = p[self.tri[:, 2]]
        fn = np.cross(b - a, c - a)        # area weighted
        if weld:
            keys = np.round(p, decimals)
            _, inv = np.unique(keys, axis=0, return_inverse=True)
            inv = inv.reshape(-1)
            acc = np.zeros((inv.max() + 1, 3), dtype=np.float64)
            for k in range(3):
                np.add.at(acc, inv[self.tri[:, k]], fn)
            self.nrm = normalize_rows(acc[inv]).astype(np.float32)
        else:
            acc = np.zeros_like(p)
            for k in range(3):
                np.add.at(acc, self.tri[:, k], fn)
            self.nrm = normalize_rows(acc).astype(np.float32)
        return self

    def box_uv(self, scale=1.0):
        """Planar UVs chosen per triangle from its dominant normal axis (unwelds)."""
        self.unweld()
        fn = np.abs(self.face_normals())
        axis = np.argmax(fn, axis=1)
        axis = np.repeat(axis, 3)
        p = self.pos
        uv = np.zeros((len(p), 2), dtype=np.float32)
        m = axis == 0
        uv[m, 0] = p[m, 1]
        uv[m, 1] = p[m, 2]
        m = axis == 1
        uv[m, 0] = p[m, 0]
        uv[m, 1] = p[m, 2]
        m = axis == 2
        uv[m, 0] = p[m, 0]
        uv[m, 1] = p[m, 1]
        self.uv = uv * scale
        return self

    def bounds(self):
        if self.count == 0:
            return np.zeros(3), np.zeros(3)
        return self.pos.min(axis=0), self.pos.max(axis=0)

    # ------------------------------------------------------------ output
    def to_geom(self, skinned=False, name="mesh"):
        fmt, dt = _format(skinned)
        n = self.count
        data = np.zeros(n, dtype=dt)
        data["pos"] = self.pos
        data["nrm"] = self.nrm
        data["col"] = np.clip(self.col * 255.0 + 0.5, 0, 255).astype(np.uint8)
        data["uv"] = self.uv
        if skinned:
            data["skin"] = self.skin
            SKINS[name] = (np.array(self.pos, dtype=np.float32), np.array(self.skin, dtype=np.float32))
        vdata = GeomVertexData(name, fmt, Geom.UHStatic)
        vdata.uncleanSetNumRows(n)
        vdata.modifyArrayHandle(0).copyDataFrom(data.tobytes())
        prim = GeomTriangles(Geom.UHStatic)
        idx = np.ascontiguousarray(self.tri, dtype=np.uint32).reshape(-1)
        if n < 65536:
            prim.setIndexType(Geom.NTUint16)
            idx = idx.astype(np.uint16)
        else:
            prim.setIndexType(Geom.NTUint32)
        arr = prim.modifyVertices()
        arr.uncleanSetNumRows(len(idx))
        arr.modifyHandle().copyDataFrom(idx.tobytes())
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        if n:
            lo, hi = self.bounds()
            geom.setBounds(BoundingBox(LPoint3f(*map(float, lo)), LPoint3f(*map(float, hi))))
        return geom

    def to_node(self, name="mesh", skinned=False):
        node = GeomNode(name)
        if self.count:
            node.addGeom(self.to_geom(skinned, name))
        return node


# ====================================================================== primitives
def quad(p0, p1, p2, p3, color=(1, 1, 1, 1), uv=((0, 0), (1, 0), (1, 1), (0, 1)), normal=None):
    """A quad p0..p3 (counter clockwise seen from the front)."""
    pos = np.array([p0, p1, p2, p3], dtype=np.float64)
    if normal is None:
        normal = normalize(np.cross(pos[1] - pos[0], pos[3] - pos[0]))
    m = Mesh()
    m.add(pos, np.asarray(normal, dtype=np.float32), uv, [(0, 1, 2), (0, 2, 3)], color)
    return m


def box(sx, sy, sz, center=(0.0, 0.0, 0.0), color=(1, 1, 1, 1), uv_scale=1.0):
    """Axis aligned box with flat faces; UVs follow the face size in metres * uv_scale."""
    hx, hy, hz = sx * 0.5, sy * 0.5, sz * 0.5
    faces = [
        # normal, u axis, v axis
        ((1, 0, 0), (0, 1, 0), (0, 0, 1)),
        ((-1, 0, 0), (0, -1, 0), (0, 0, 1)),
        ((0, 1, 0), (-1, 0, 0), (0, 0, 1)),
        ((0, -1, 0), (1, 0, 0), (0, 0, 1)),
        ((0, 0, 1), (1, 0, 0), (0, 1, 0)),
        ((0, 0, -1), (1, 0, 0), (0, -1, 0)),
    ]
    half = np.array([hx, hy, hz])
    m = Mesh()
    c = np.asarray(center, dtype=np.float64)
    for nrm, ua, va in faces:
        nrm = np.array(nrm, dtype=np.float64)
        ua = np.array(ua, dtype=np.float64)
        va = np.array(va, dtype=np.float64)
        o = nrm * half
        du = ua * half
        dv = va * half
        pos = [c + o - du - dv, c + o + du - dv, c + o + du + dv, c + o - du + dv]
        lu = float(np.abs(du).sum() * 2.0 * uv_scale)
        lv = float(np.abs(dv).sum() * 2.0 * uv_scale)
        m.add(pos, nrm, [(0, 0), (lu, 0), (lu, lv), (0, lv)], [(0, 1, 2), (0, 2, 3)], color)
    return m


def _ring_tris(rows, cols, closed_cols=False):
    """Triangles of a (rows x cols) vertex grid, row major."""
    r = np.arange(rows - 1)
    c = np.arange(cols - 1)
    rr, cc = np.meshgrid(r, c, indexing="ij")
    a = (rr * cols + cc).reshape(-1)
    b = a + 1
    d = a + cols
    e = d + 1
    return np.concatenate([np.stack([a, b, e], axis=1), np.stack([a, e, d], axis=1)])


def tube(points, radii, segs=8, cap_start=False, cap_end=False, color=(1, 1, 1, 1),
         u_scale=1.0, v_scale=1.0, frame_x=(1.0, 0.0, 0.0), ring_colors=None, mirror_u=False,
         squash=None):
    """Loft a circular (or elliptical) cross section along a polyline.

    radii: one radius per point, or (rx, ry) pairs for an ellipse; rx lies along the
    frame's x axis (frame_x projected), ry along the other axis.
    ring_colors: optional RGBA per ring (overrides color).
    mirror_u: u runs 0 -> 1 -> 0 around the ring (seamless with texture atlases)."""
    if mirror_u and segs % 2:
        # (mirrored with an odd count, the two vertices either side of the middle face get the same u,
        # and that face shows one column of the texture smeared across it as stripes)
        segs += 1
    P = np.asarray(points, dtype=np.float64).reshape(-1, 3)
    k = len(P)
    R = np.asarray(radii, dtype=np.float64)
    if R.ndim == 0:
        R = np.full((k,), float(R))
    if R.ndim == 1:
        R = np.stack([R, R], axis=1)
    T = np.zeros_like(P)
    T[1:-1] = P[2:] - P[:-2]
    T[0] = P[1] - P[0]
    T[-1] = P[-1] - P[-2]
    T = normalize_rows(T)
    fx = np.asarray(frame_x, dtype=np.float64)
    N = np.zeros_like(P)
    n0 = fx - T[0] * np.dot(fx, T[0])
    if np.linalg.norm(n0) < 1e-4:
        alt = np.array([0.0, 1.0, 0.0]) if abs(T[0][1]) < 0.9 else np.array([0.0, 0.0, 1.0])
        n0 = alt - T[0] * np.dot(alt, T[0])
    N[0] = normalize(n0)
    for i in range(1, k):
        n = N[i - 1] - T[i] * np.dot(N[i - 1], T[i])
        if np.linalg.norm(n) < 1e-6:
            n = N[i - 1]
        N[i] = normalize(n)
    B = np.cross(T, N)
    seg = np.linalg.norm(P[1:] - P[:-1], axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    ang = np.arange(segs + 1) / segs * math.tau
    ca = np.cos(ang)
    sa = np.sin(ang)
    # positions (k, segs+1, 3)
    pos = (P[:, None, :]
           + N[:, None, :] * (ca[None, :, None] * R[:, 0][:, None, None])
           + B[:, None, :] * (sa[None, :, None] * R[:, 1][:, None, None]))
    # normals with ellipse and taper correction
    rx = np.maximum(R[:, 0], 1e-6)[:, None]
    ry = np.maximum(R[:, 1], 1e-6)[:, None]
    nx = ca[None, :] / rx
    ny = sa[None, :] / ry
    ln = np.sqrt(nx * nx + ny * ny)
    nx /= ln
    ny /= ln
    rmean = R.mean(axis=1)
    slope = np.zeros(k)
    ds = np.maximum(s[1:] - s[:-1], 1e-6)
    sl = (rmean[1:] - rmean[:-1]) / ds
    slope[0] = sl[0]
    slope[-1] = sl[-1]
    if k > 2:
        slope[1:-1] = 0.5 * (sl[1:] + sl[:-1])
    nrm = (N[:, None, :] * nx[:, :, None] + B[:, None, :] * ny[:, :, None]
           - T[:, None, :] * slope[:, None, None])
    nrm = normalize_rows(nrm)
    if mirror_u:
        u = 1.0 - np.abs(2.0 * np.arange(segs + 1) / segs - 1.0)
    else:
        u = np.arange(segs + 1) / segs
    uv = np.zeros((k, segs + 1, 2))
    uv[:, :, 0] = u[None, :] * u_scale
    uv[:, :, 1] = s[:, None] * v_scale
    if ring_colors is not None:
        rc = _as_colors(np.asarray(ring_colors, dtype=np.float32), k)
        col = np.repeat(rc[:, None, :], segs + 1, axis=1).reshape(-1, 4)
    else:
        col = color
    m = Mesh()
    m.add(pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), _ring_tris(k, segs + 1), col)
    for end, flag in ((0, cap_start), (k - 1, cap_end)):
        if not flag:
            continue
        direction = -T[end] if end == 0 else T[end]
        ring = pos[end, :segs]
        cpos = np.concatenate([[P[end]], ring])
        cuv = np.concatenate([[[0.5, 0.5]], np.stack([ca[:segs], sa[:segs]], axis=1) * 0.5 + 0.5])
        idx = np.arange(segs)
        if end == 0:
            tri = np.stack([np.zeros(segs, dtype=int), 1 + (idx + 1) % segs, 1 + idx], axis=1)
        else:
            tri = np.stack([np.zeros(segs, dtype=int), 1 + idx, 1 + (idx + 1) % segs], axis=1)
        if ring_colors is not None:
            ccol = _as_colors(np.asarray(ring_colors, dtype=np.float32), k)[end]
        else:
            ccol = color
        m.add(cpos, direction, cuv, tri, ccol)
    return m


def cylinder(r0, r1, height, segs=10, cap_bottom=False, cap_top=True, color=(1, 1, 1, 1),
             z0=0.0, u_scale=1.0, v_scale=1.0, mirror_u=False):
    """Cylinder / cone frustum along +Z from z0 to z0 + height."""
    return tube([(0, 0, z0), (0, 0, z0 + height)], [r0, r1], segs, cap_bottom, cap_top, color,
                u_scale, v_scale, mirror_u=mirror_u)


def lathe(profile, segs=12, color=(1, 1, 1, 1), u_scale=1.0, v_scale=1.0, ring_colors=None):
    """Surface of revolution around Z. profile: (radius, z) pairs from bottom to top.
    Repeat a point to get a hard edge."""
    prof = np.asarray(profile, dtype=np.float64)
    k = len(prof)
    r = prof[:, 0]
    z = prof[:, 1]
    # split into smooth runs at repeated points
    runs = []
    start = 0
    for i in range(1, k):
        if abs(r[i] - r[i - 1]) < 1e-9 and abs(z[i] - z[i - 1]) < 1e-9:
            runs.append((start, i))
            start = i
    runs.append((start, k))
    ang = np.arange(segs + 1) / segs * math.tau
    ca = np.cos(ang)
    sa = np.sin(ang)
    m = Mesh()
    if ring_colors is not None:
        rc = _as_colors(np.asarray(ring_colors, dtype=np.float32), k)
    s_total = 0.0
    for a, b in runs:
        n = b - a
        if n < 2:
            continue
        rr = r[a:b]
        zz = z[a:b]
        tr = np.gradient(rr)
        tz = np.gradient(zz)
        ln = np.sqrt(tr * tr + tz * tz)
        ln[ln < 1e-9] = 1.0
        nr = tz / ln
        nz = -tr / ln
        seg = np.sqrt(np.diff(rr) ** 2 + np.diff(zz) ** 2)
        s = np.concatenate([[0.0], np.cumsum(seg)]) + s_total
        s_total = s[-1]
        pos = np.zeros((n, segs + 1, 3))
        pos[:, :, 0] = rr[:, None] * ca[None, :]
        pos[:, :, 1] = rr[:, None] * sa[None, :]
        pos[:, :, 2] = zz[:, None]
        nrm = np.zeros((n, segs + 1, 3))
        nrm[:, :, 0] = nr[:, None] * ca[None, :]
        nrm[:, :, 1] = nr[:, None] * sa[None, :]
        nrm[:, :, 2] = nz[:, None]
        uv = np.zeros((n, segs + 1, 2))
        uv[:, :, 0] = (np.arange(segs + 1) / segs)[None, :] * u_scale
        uv[:, :, 1] = s[:, None] * v_scale
        if ring_colors is not None:
            col = np.repeat(rc[a:b][:, None, :], segs + 1, axis=1).reshape(-1, 4)
        else:
            col = color
        m.add(pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), _ring_tris(n, segs + 1), col)
    return m


def ellipsoid(rx, ry, rz, segs=10, rings=7, color=(1, 1, 1, 1), center=(0.0, 0.0, 0.0)):
    lat = (np.arange(rings + 1) / rings - 0.5) * math.pi
    lon = np.arange(segs + 1) / segs * math.tau
    cl = np.cos(lat)[:, None]
    sl = np.sin(lat)[:, None]
    x = cl * np.cos(lon)[None, :]
    y = cl * np.sin(lon)[None, :]
    z = np.broadcast_to(sl, x.shape)
    unit = np.stack([x, y, z], axis=2)
    pos = unit * np.array([rx, ry, rz]) + np.asarray(center, dtype=np.float64)
    nrm = normalize_rows(unit / np.array([rx, ry, rz]))
    uv = np.zeros((rings + 1, segs + 1, 2))
    uv[:, :, 0] = (np.arange(segs + 1) / segs)[None, :]
    uv[:, :, 1] = (np.arange(rings + 1) / rings)[:, None]
    m = Mesh()
    m.add(pos.reshape(-1, 3), nrm.reshape(-1, 3), uv.reshape(-1, 2), _ring_tris(rings + 1, segs + 1), color)
    return m


def disc(radius, segs=12, z=0.0, color=(1, 1, 1, 1), up=True, uv_scale=1.0):
    ang = np.arange(segs) / segs * math.tau
    ring = np.stack([np.cos(ang) * radius, np.sin(ang) * radius, np.full(segs, z)], axis=1)
    pos = np.concatenate([[[0.0, 0.0, z]], ring])
    uv = pos[:, :2] * uv_scale
    idx = np.arange(segs)
    if up:
        tri = np.stack([np.zeros(segs, dtype=int), 1 + idx, 1 + (idx + 1) % segs], axis=1)
        nrm = (0.0, 0.0, 1.0)
    else:
        tri = np.stack([np.zeros(segs, dtype=int), 1 + (idx + 1) % segs, 1 + idx], axis=1)
        nrm = (0.0, 0.0, -1.0)
    m = Mesh()
    m.add(pos, nrm, uv, tri, color)
    return m


_ICO_CACHE = {}


def icosphere(subdiv=1):
    """Unit icosphere: (vertices, triangles)."""
    if subdiv in _ICO_CACHE:
        return _ICO_CACHE[subdiv]
    t = (1.0 + math.sqrt(5.0)) / 2.0
    verts = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t),
             (0, -1, -t), (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    verts = [tuple(normalize(v)) for v in verts]
    faces = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
             (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
             (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    for _ in range(subdiv):
        cache = {}
        new_faces = []

        def mid(a, b):
            key = (a, b) if a < b else (b, a)
            if key not in cache:
                va = verts[a]
                vb = verts[b]
                verts.append(tuple(normalize([(va[0] + vb[0]) / 2, (va[1] + vb[1]) / 2, (va[2] + vb[2]) / 2])))
                cache[key] = len(verts) - 1
            return cache[key]

        for a, b, c in faces:
            ab = mid(a, b)
            bc = mid(b, c)
            ca = mid(c, a)
            new_faces += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        faces = new_faces
    out = (np.array(verts, dtype=np.float64), np.array(faces, dtype=np.int64))
    _ICO_CACHE[subdiv] = out
    return out


def blob(rx, ry, rz, seed=0, subdiv=2, rough=0.22, color=(1, 1, 1, 1), uv_scale=0.6,
         flat=False, freq=1.6):
    """A noisy ellipsoid: rocks, boulders, rubble."""
    v, f = icosphere(subdiv)
    rng = np.random.default_rng(seed)
    d = np.zeros(len(v))
    amp = 1.0
    fr = freq
    for _ in range(4):
        for _ in range(3):
            k = rng.normal(size=3)
            k = k / np.linalg.norm(k) * fr
            d += amp * np.sin(v @ k + rng.random() * math.tau)
        amp *= 0.5
        fr *= 2.1
    d /= 3.0
    p = v * (1.0 + rough * d)[:, None] * np.array([rx, ry, rz])
    m = Mesh()
    m.add(p, (0, 0, 1), None, f, color)
    m.smooth_shade(weld=False)
    if flat:
        m.flat_shade()
    m.box_uv(uv_scale)      # unwelds; the vertex normals are kept
    return m


def flame_cards(width, height, seed=0.0, depth=None):
    """A flame of layered cards, all parallel (facing -Y), to be turned to face the eye (a billboard about Z,
    or turned each frame): never seen edge on, so that it shows no cross. A little apart side to side and in
    depth, each with its own seed for the noise of the flame shader (red), and a lower, brighter core in
    front. Its foot at the origin; width and height those of the tallest tongue."""
    depth = width * 0.10 if depth is None else depth
    m = Mesh()
    for i, (w, h, dx, dy, z0, a) in enumerate(((1.00, 1.00, 0.00, 1.0, -0.16, 0.70),
                                               (0.79, 0.88, -0.12, 0.33, -0.14, 0.75),
                                               (0.79, 0.80, 0.13, -0.33, -0.14, 0.75),
                                               (0.58, 0.60, 0.03, -0.8, -0.11, 0.95),
                                               (0.42, 0.40, -0.02, -1.3, -0.09, 1.0))):
        c = card(width * w, height * h, ((seed + 0.11 + i * 0.19) % 1.0, 0.0, 0.0, a))
        c.translate(width * dx, depth * dy, height * z0)
        m.add_mesh(c)
    return m


def card(width, height, color=(1, 1, 1, 1), uv_rect=(0.0, 0.0, 1.0, 1.0), pivot_bottom=True):
    """A vertical quad in the XZ plane facing -Y; uv_rect = (u0, v0, u1, v1)."""
    hw = width * 0.5
    z0 = 0.0 if pivot_bottom else -height * 0.5
    z1 = z0 + height
    u0, v0, u1, v1 = uv_rect
    m = Mesh()
    m.add([(-hw, 0, z0), (hw, 0, z0), (hw, 0, z1), (-hw, 0, z1)], (0, -1, 0),
          [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], [(0, 1, 2), (0, 2, 3)], color)
    return m
