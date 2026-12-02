"""A skinned model from a .glb file (glTF binary), made ready for the game's GPU skinning.

The game's own bodies are built from code and skinned by two joints (shaders.py, "skinned"). A model
from a modelling program has up to four joints per vertex and more joints than the game's shader has
places for, so it is drawn by a second variant of the same shader ("skinned4", "depth_skinned4").

What this module does, with numpy and nothing else:
  * reads the file (the mesh, the texture, the skeleton, the animation clips);
  * turns glTF's axes (Y up, the animal looks along +Z) into the game's (Z up, it looks along +Y), scales
    it to a wanted length, and puts its feet on the ground;
  * bakes every clip into skinning matrices at an even rate, so that posing a creature costs two
    array lookups and a blend, not a walk through the skeleton.

All matrices here are column-vector matrices (v' = M v); `bone_array` turns them into what the shader
wants.
"""
import json
import struct

import numpy as np

_COMPONENT = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT2": 4, "MAT3": 9, "MAT4": 16}
_NORMALISE = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


def read_glb(path):
    """The JSON and the binary chunk of a .glb."""
    with open(path, "rb") as f:
        data = f.read()
    magic, version, _ = struct.unpack("<4sII", data[:12])
    if magic != b"glTF" or version != 2:
        raise ValueError("%s is not a glTF 2 binary" % path)
    off, doc, blob = 12, None, b""
    while off + 8 <= len(data):
        size, kind = struct.unpack("<II", data[off:off + 8])
        body = data[off + 8:off + 8 + size]
        if kind == 0x4E4F534A:
            doc = json.loads(body)
        elif kind == 0x004E4942:
            blob = body
        off += 8 + size
    return doc, blob


def _accessor(doc, blob, index):
    a = doc["accessors"][index]
    view = doc["bufferViews"][a["bufferView"]]
    dtype = np.dtype(_COMPONENT[a["componentType"]]).newbyteorder("<")
    width = _WIDTH[a["type"]]
    start = view.get("byteOffset", 0) + a.get("byteOffset", 0)
    stride = view.get("byteStride", 0)
    item = dtype.itemsize * width
    if stride and stride != item:
        raw = np.frombuffer(blob, dtype=np.uint8, count=stride * a["count"], offset=start).reshape(a["count"], stride)
        out = np.frombuffer(raw[:, :item].tobytes(), dtype=dtype).reshape(a["count"], width)
    else:
        out = np.frombuffer(blob, dtype=dtype, count=a["count"] * width, offset=start).reshape(a["count"], width)
    if a.get("normalized") and a["componentType"] in _NORMALISE:
        out = np.maximum(out.astype(np.float32) / _NORMALISE[a["componentType"]], -1.0)
    return out


def _trs(node):
    """The local matrix of a node (column-vector convention)."""
    if "matrix" in node:
        return np.array(node["matrix"], dtype=np.float64).reshape(4, 4).T
    m = np.eye(4)
    m[:3, :3] = _quat_matrix(node.get("rotation", (0.0, 0.0, 0.0, 1.0))) * np.array(node.get("scale", (1.0, 1.0, 1.0)))
    m[:3, 3] = node.get("translation", (0.0, 0.0, 0.0))
    return m


def _quat_matrix(q):
    x, y, z, w = q
    n = x * x + y * y + z * z + w * w
    s = 2.0 / n if n > 0 else 0.0
    return np.array([[1 - s * (y * y + z * z), s * (x * y - z * w), s * (x * z + y * w)],
                     [s * (x * y + z * w), 1 - s * (x * x + z * z), s * (y * z - x * w)],
                     [s * (x * z - y * w), s * (y * z + x * w), 1 - s * (x * x + y * y)]])


def _slerp(a, b, t):
    a = np.asarray(a, dtype=np.float64)
    b = np.asarray(b, dtype=np.float64)
    d = float(a @ b)
    if d < 0.0:
        b, d = -b, -d
    if d > 0.9995:
        q = a + (b - a) * t
    else:
        th = np.arccos(d)
        q = (np.sin((1 - t) * th) * a + np.sin(t * th) * b) / np.sin(th)
    return q / np.linalg.norm(q)


def _sample(times, values, t, kind, loop):
    """A channel's value at time t (linear; rotations by slerp); times are in seconds."""
    if len(times) == 1:
        return values[0]
    if loop:
        t = t % times[-1] if times[-1] > 0 else 0.0
    t = min(max(t, times[0]), times[-1])
    i = int(np.searchsorted(times, t, side="right")) - 1
    i = min(max(i, 0), len(times) - 2)
    span = times[i + 1] - times[i]
    k = 0.0 if span <= 0 else (t - times[i]) / span
    if kind == "rotation":
        return _slerp(values[i], values[i + 1], k)
    return values[i] * (1.0 - k) + values[i + 1] * k


def bone_array(mats):
    """A (J, 4, 4) column-vector array as the PTA_LMatrix4f the shader reads (Panda's matrices are
    row-vector: the transpose)."""
    from panda3d.core import LMatrix4f, PTA_LMatrix4f
    pta = PTA_LMatrix4f()
    for m in mats:
        t = m.T
        pta.pushBack(LMatrix4f(*[float(v) for v in t.reshape(16)]))
    return pta


class GlbModel:
    """One skinned model: mesh arrays in the game's axes, and its clips baked into skinning matrices."""

    def __init__(self, path, length=None, height=None, fps=30.0, forward="auto", centre=True):
        doc, blob = read_glb(path)
        self.path = path
        self.credit = doc.get("asset", {}).get("extras", {})
        nodes = doc["nodes"]
        self.nodes = nodes
        self.parent = [-1] * len(nodes)
        for i, n in enumerate(nodes):
            for c in n.get("children", []):
                self.parent[c] = i
        # ---- the one skinned mesh
        mesh_node = next(i for i, n in enumerate(nodes) if "mesh" in n and "skin" in n)
        skin = doc["skins"][nodes[mesh_node]["skin"]]
        self.joint_nodes = list(skin["joints"])
        self.joint_names = [nodes[j].get("name", str(j)) for j in self.joint_nodes]
        self.count = len(self.joint_nodes)
        ibm = _accessor(doc, blob, skin["inverseBindMatrices"]).astype(np.float64).reshape(-1, 4, 4)
        self.ibm = np.transpose(ibm, (0, 2, 1))                       # column-major in the file
        prim = doc["meshes"][nodes[mesh_node]["mesh"]]["primitives"][0]
        at = prim["attributes"]
        pos = _accessor(doc, blob, at["POSITION"]).astype(np.float64)
        nrm = _accessor(doc, blob, at["NORMAL"]).astype(np.float64) if "NORMAL" in at else np.zeros_like(pos)
        uv = _accessor(doc, blob, at["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in at else np.zeros((len(pos), 2), np.float32)
        joints = _accessor(doc, blob, at["JOINTS_0"]).astype(np.int32)
        weights = _accessor(doc, blob, at["WEIGHTS_0"]).astype(np.float32)
        tri = _accessor(doc, blob, prim["indices"]).reshape(-1).astype(np.int32)
        wsum = weights.sum(axis=1, keepdims=True)
        self.weights = weights / np.where(wsum > 0, wsum, 1.0)
        self.joints = joints
        self.tri = tri.reshape(-1, 3)
        self.uv = uv.copy()
        self.uv[:, 1] = 1.0 - self.uv[:, 1]                             # glTF's v runs down, Panda's up
        # ---- the picture
        self.image = None
        mat = doc.get("materials", [{}])[prim.get("material", 0)] if doc.get("materials") else {}
        tex = mat.get("pbrMetallicRoughness", {}).get("baseColorTexture")
        if tex is not None and doc.get("images"):
            src = doc["textures"][tex["index"]]["source"]
            view = doc["bufferViews"][doc["images"][src]["bufferView"]]
            off = view.get("byteOffset", 0)
            self.image = bytes(blob[off:off + view["byteLength"]])
        # ---- the bind pose in glTF's own space
        world0 = self._worlds({})
        skin0 = np.stack([world0[j] @ self.ibm[k] for k, j in enumerate(self.joint_nodes)])
        # ---- turn it into the game's axes
        pos_g = self._skin_vertices(pos, skin0)
        self.axes = self._find_axes(pos_g, world0, forward)
        pos_m = pos_g @ self.axes.T
        size = pos_m.max(axis=0) - pos_m.min(axis=0)
        k = 1.0
        if length:
            k = length / size[1]
        elif height:
            k = height / size[2]
        self.scale = k
        shift = np.array([-0.5 * (pos_m[:, 0].max() + pos_m[:, 0].min()) * k,
                          -0.5 * (pos_m[:, 1].max() + pos_m[:, 1].min()) * k,
                          -pos_m[:, 2].min() * k])
        if not centre:                  # (a model made on the game's own joints keeps its place)
            shift[:] = 0.0
        c = np.eye(4)
        c[:3, :3] = self.axes * k
        c[:3, 3] = shift
        self.to_game = c
        self.to_game_inv = np.linalg.inv(c)
        self.size = size * k
        # ---- the mesh as it is stored. The joints' skin matrices in the bind pose differ a little from
        # one another (the file's bind pose is not quite its skeleton's rest pose), so the stored mesh is
        # the file's mesh moved by ONE of them, G (the joint that carries most of it), and every pose is
        # handed to the shader as  C S G^-1 C^-1 : exact, whatever the joints' bind matrices are.
        load = np.bincount(self.joints.ravel(), self.weights.ravel(), minlength=self.count)
        g = skin0[int(np.argmax(load))]
        cg = c @ g
        self.base_inv = np.linalg.inv(g) @ self.to_game_inv
        self.pos = (np.concatenate([pos, np.ones((len(pos), 1))], axis=1) @ cg.T)[:, :3].astype(np.float32)
        self.nrm = (nrm @ np.linalg.inv(cg[:3, :3])).astype(np.float32)           # (inverse transpose)
        n = np.linalg.norm(self.nrm, axis=1, keepdims=True)
        self.nrm /= np.where(n > 0, n, 1.0)
        # the pose the file was bound in (the animal standing), as matrices for the shader
        self.bind_mats = np.stack([c @ skin0[k] @ self.base_inv for k in range(self.count)])
        # a joint's frame is (pose matrix) @ rest_frame; in the bind pose that is where the file has it
        self.rest_frame = np.stack([cg @ np.linalg.inv(self.ibm[k]) for k in range(self.count)])
        self.bind_world = np.stack([c @ world0[j] for j in self.joint_nodes])           # joint -> game space
        self.bind_pos = self.bind_world[:, :3, 3]
        # ---- the clips
        self.fps = fps
        self.clips = {}
        for a in doc.get("animations", []):
            self._bake(doc, blob, a)

    # ------------------------------------------------------------------ the skeleton
    def _worlds(self, local_override):
        """World matrices of every node; local_override maps node -> local matrix."""
        out = [None] * len(self.nodes)

        def world(i):
            if out[i] is None:
                local = local_override[i] if i in local_override else _trs(self.nodes[i])
                p = self.parent[i]
                out[i] = local if p < 0 else world(p) @ local
            return out[i]

        for i in range(len(self.nodes)):
            world(i)
        return out

    def _skin_vertices(self, pos, skin_mats):
        out = np.zeros_like(pos)
        h = np.concatenate([pos, np.ones((len(pos), 1))], axis=1)
        for s in range(4):
            m = skin_mats[self.joints[:, s]]
            out += (np.einsum("nij,nj->ni", m, h)[:, :3]) * self.weights[:, s:s + 1]
        return out

    def _find_axes(self, pos_g, world0, forward):
        """The rotation from glTF's axes to the game's: up stays up (glTF Y), and the animal looks along
        the longer horizontal axis, towards the end where the head bone is (found from the joint names
        when there is one, else the end that is higher)."""
        names = [n.lower() for n in self.joint_names]
        head = next((i for i, n in enumerate(names) if n.endswith("head_030") or "head" in n and "bone" not in n.replace("head", "")), None)
        ext = pos_g.max(axis=0) - pos_g.min(axis=0)
        horiz = 2 if ext[2] >= ext[0] else 0                            # the long horizontal axis in glTF
        if forward == "auto":
            centre = pos_g.mean(axis=0)
            if head is not None:
                hp = world0[self.joint_nodes[head]][:3, 3]
                sign = 1.0 if hp[horiz] > centre[horiz] else -1.0
            else:
                sign = 1.0
        else:
            sign = 1.0 if forward > 0 else -1.0
        # game (x, y, z) from glTF (a, b, c):  z = b ;  y = sign * horizontal ;  x = right-handed completion
        m = np.zeros((3, 3))
        m[2, 1] = 1.0
        m[1, horiz] = sign
        other = 0 if horiz == 2 else 2
        # x = y cross z
        y = m[1]
        z = m[2]
        x = np.cross(y, z)
        m[0] = x
        return m

    # ------------------------------------------------------------------ clips
    def _bake(self, doc, blob, anim):
        chan = {}
        length = 0.0
        for ch in anim["channels"]:
            tgt = ch["target"]
            if "node" not in tgt:
                continue
            s = anim["samplers"][ch["sampler"]]
            times = _accessor(doc, blob, s["input"]).reshape(-1).astype(np.float64)
            vals = _accessor(doc, blob, s["output"]).astype(np.float64)
            length = max(length, float(times[-1]))
            chan.setdefault(tgt["node"], {})[tgt["path"]] = (times, vals)
        n = max(2, int(round(length * self.fps)))
        frames = np.zeros((n, self.count, 4, 4))
        for f in range(n):
            t = length * f / n
            local = {}
            for node, paths in chan.items():
                base = self.nodes[node]
                tr = base.get("translation", (0.0, 0.0, 0.0))
                ro = base.get("rotation", (0.0, 0.0, 0.0, 1.0))
                sc = base.get("scale", (1.0, 1.0, 1.0))
                if "translation" in paths:
                    tr = _sample(*paths["translation"], t, "translation", True)
                if "rotation" in paths:
                    ro = _sample(*paths["rotation"], t, "rotation", True)
                if "scale" in paths:
                    sc = _sample(*paths["scale"], t, "scale", True)
                m = np.eye(4)
                m[:3, :3] = _quat_matrix(ro) * np.asarray(sc)
                m[:3, 3] = tr
                local[node] = m
            world = self._worlds(local)
            for k, j in enumerate(self.joint_nodes):
                frames[f, k] = world[j] @ self.ibm[k]
        # into the game's space, relative to the stored mesh: C S G^-1 C^-1
        frames = np.einsum("ij,fkjl,lm->fkim", self.to_game, frames, self.base_inv)
        self.clips[anim.get("name", "clip%d" % len(self.clips))] = Clip(frames, length)


class Clip:
    """A cycle baked into skinning matrices: frames[f, joint] takes a vertex of the bind pose to where
    it is at time f * length / len(frames)."""

    def __init__(self, frames, length):
        self.frames = frames.astype(np.float32)
        self.length = length
        self.count = len(frames)

    def at(self, phase):
        """The matrices at a phase in cycles (0..1 is one cycle), blended between two frames."""
        x = (phase % 1.0) * self.count
        i = int(x)
        k = x - i
        a = self.frames[i % self.count]
        b = self.frames[(i + 1) % self.count]
        return a * (1.0 - k) + b * k


# ====================================================================== for the engine
_FORMAT = None


def _format4():
    """The vertex layout of a model from a file: the game's (position, normal, colour, uv), and the four
    joints and four weights the "skinned4" shaders read."""
    global _FORMAT
    if _FORMAT is None:
        from panda3d.core import Geom, GeomVertexArrayFormat, GeomVertexFormat, InternalName
        arr = GeomVertexArrayFormat()
        arr.addColumn(InternalName.getVertex(), 3, Geom.NTFloat32, Geom.CPoint)
        arr.addColumn(InternalName.getNormal(), 3, Geom.NTFloat32, Geom.CNormal)
        arr.addColumn(InternalName.getColor(), 4, Geom.NTUint8, Geom.CColor)
        arr.addColumn(InternalName.getTexcoord(), 2, Geom.NTFloat32, Geom.CTexcoord)
        arr.addColumn(InternalName.make("joints"), 4, Geom.NTFloat32, Geom.COther)
        arr.addColumn(InternalName.make("weights"), 4, Geom.NTFloat32, Geom.COther)
        fmt = GeomVertexFormat.registerFormat(GeomVertexFormat(arr))
        a0 = fmt.getArray(0)
        offsets = {str(a0.getColumn(i).getName()): a0.getColumn(i).getStart() for i in range(a0.getNumColumns())}
        keys = ["vertex", "normal", "color", "texcoord", "joints", "weights"]
        dt = np.dtype({"names": ["pos", "nrm", "col", "uv", "joints", "weights"],
                       "formats": [("<f4", 3), ("<f4", 3), ("u1", 4), ("<f4", 2), ("<f4", 4), ("<f4", 4)],
                       "offsets": [offsets[k] for k in keys], "itemsize": a0.getStride()})
        _FORMAT = (fmt, dt)
    return _FORMAT


def make_node(model, name="glb"):
    """The model's mesh as a GeomNode. (The pieces of skin a wound is laid on are `model.skin_table`.)"""
    from panda3d.core import (BoundingBox, Geom, GeomNode, GeomTriangles, GeomVertexData, LPoint3f)
    fmt, dt = _format4()
    n = len(model.pos)
    data = np.zeros(n, dtype=dt)
    data["pos"] = model.pos
    data["nrm"] = model.nrm
    data["col"] = 255
    data["uv"] = model.uv
    data["joints"] = model.joints.astype(np.float32)
    data["weights"] = model.weights
    vdata = GeomVertexData(name, fmt, Geom.UHStatic)
    vdata.uncleanSetNumRows(n)
    vdata.modifyArrayHandle(0).copyDataFrom(data.tobytes())
    prim = GeomTriangles(Geom.UHStatic)
    idx = np.ascontiguousarray(model.tri, dtype=np.uint32).reshape(-1)
    prim.setIndexType(Geom.NTUint16 if n < 65536 else Geom.NTUint32)
    if n < 65536:
        idx = idx.astype(np.uint16)
    arr = prim.modifyVertices()
    arr.uncleanSetNumRows(len(idx))
    arr.modifyHandle().copyDataFrom(idx.tobytes())
    geom = Geom(vdata)
    geom.addPrimitive(prim)
    lo, hi = model.pos.min(axis=0), model.pos.max(axis=0)
    pad = 0.5                                           # (a pose moves it; the creature sets its own bounds)
    geom.setBounds(BoundingBox(LPoint3f(*map(float, lo - pad)), LPoint3f(*map(float, hi + pad))))
    node = GeomNode(name)
    node.addGeom(geom)
    return node


def make_texture(model, name="glb_tex"):
    """The model's picture as a Panda texture (None when it has none)."""
    if not model.image:
        return None
    from panda3d.core import PNMImage, SamplerState, StringStream, Texture
    img = PNMImage()
    img.read(StringStream(model.image))
    tex = Texture(name)
    tex.load(img)
    tex.setMinfilter(SamplerState.FTLinearMipmapLinear)
    tex.setMagfilter(SamplerState.FTLinear)
    tex.setAnisotropicDegree(4)
    tex.setWrapU(SamplerState.WMRepeat)
    tex.setWrapV(SamplerState.WMRepeat)
    return tex


def skin_table(model):
    """(positions, joints + weights as eight columns) for Creature.wound."""
    return (np.array(model.pos, dtype=np.float32),
            np.concatenate([model.joints.astype(np.float32), model.weights], axis=1))


class StaticModel:
    """A model without joints (a tool, a prop): every mesh of the file in one set of arrays, in the file's
    own space (glTF: Y up), with the node transforms applied. `image` is the first base colour picture."""

    def __init__(self, path):
        doc, blob = read_glb(path)
        self.path = path
        self.credit = doc.get("asset", {}).get("extras", {})
        nodes = doc["nodes"]
        parent = [-1] * len(nodes)
        for i, n in enumerate(nodes):
            for c in n.get("children", []):
                parent[c] = i
        world = [None] * len(nodes)

        def w(i):
            if world[i] is None:
                world[i] = _trs(nodes[i]) if parent[i] < 0 else w(parent[i]) @ _trs(nodes[i])
            return world[i]

        pos, nrm, uv, tri = [], [], [], []
        base = 0
        self.image = None
        for i, n in enumerate(nodes):
            if "mesh" not in n:
                continue
            m = w(i)
            for prim in doc["meshes"][n["mesh"]]["primitives"]:
                at = prim["attributes"]
                p = _accessor(doc, blob, at["POSITION"]).astype(np.float64)
                q = _accessor(doc, blob, at["NORMAL"]).astype(np.float64) if "NORMAL" in at else np.zeros_like(p)
                t = (_accessor(doc, blob, at["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in at
                     else np.zeros((len(p), 2), np.float32))
                idx = (_accessor(doc, blob, prim["indices"]).reshape(-1) if "indices" in prim
                       else np.arange(len(p))).astype(np.int64)
                pos.append(p @ m[:3, :3].T + m[:3, 3])
                nn = q @ np.linalg.inv(m[:3, :3])
                nrm.append(nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9))
                uv.append(t)
                tri.append(idx.reshape(-1, 3) + base)
                base += len(p)
                if self.image is None and doc.get("materials") and "material" in prim:
                    tex = doc["materials"][prim["material"]].get("pbrMetallicRoughness", {}).get("baseColorTexture")
                    if tex is not None:
                        src = doc["textures"][tex["index"]]["source"]
                        view = doc["bufferViews"][doc["images"][src]["bufferView"]]
                        off = view.get("byteOffset", 0)
                        self.image = bytes(blob[off:off + view["byteLength"]])
        self.pos = np.concatenate(pos)
        self.nrm = np.concatenate(nrm)
        self.uv = np.concatenate(uv).copy()
        self.uv[:, 1] = 1.0 - self.uv[:, 1]
        self.tri = np.concatenate(tri)
