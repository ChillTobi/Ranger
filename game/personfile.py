"""A person from a model file (models/<name>.glb, made in Blender by tools/models/people.py), read into the
game's own kind of mesh: so that the person is drawn, posed, wounded, shadowed and holds things exactly as
the people built from code are (humanoid.py).

The file is built on the game's people's joints (humanoid.JOINTS, the face's among them), at their places,
standing as they stand at rest. Its vertices carry their colour, and in the colour's alpha what they are made
of (figure.MAT), as the game's people have them; and at most two joints each, as the game skins its people.
A look names its file with `file` (LOOKS in humanoid.py); without the file it is built from code as before."""
import os

import numpy as np

from .glbmodel import _accessor, read_glb
from .meshgen import Mesh

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HEAD_JOINTS = ("head", "jaw", "lid_l", "lid_r", "brow_l", "brow_r")
ARM_JOINTS = ("uarm_l", "farm_l", "hand_l", "uarm_r", "farm_r", "hand_r")


def read(path, joint_index):
    """The whole skinned mesh of a model file made for the game (Blender's scene in the game's axes, colours
    in the vertices, at most two joints a vertex; joint_index: the game's joint names -> their numbers), as
    the game's own Mesh; None if there is no such file."""
    path = os.path.join(ROOT, path)
    if not os.path.isfile(path):
        return None
    pos, nrm, col, sk, tri = _arrays(path, joint_index)
    m = Mesh()
    m.add(pos, nrm, None, tri, col, sk)
    return m


def read_static(path):
    """A model file of one thing that does not move (a knife, made in Blender in the game's own axes and at
    its own size, its colours in the vertices), as the game's own Mesh; None if there is no such file."""
    path = os.path.join(ROOT, path)
    if not os.path.isfile(path):
        return None
    doc, blob = read_glb(path)
    out = Mesh()
    for node in doc["nodes"]:
        if "mesh" not in node:
            continue
        t = np.array(node.get("translation", (0.0, 0.0, 0.0)))
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            at = prim["attributes"]
            pos = _accessor(doc, blob, at["POSITION"]).astype(np.float64) + t
            nrm = _accessor(doc, blob, at["NORMAL"]).astype(np.float64)
            col = _accessor(doc, blob, at["COLOR_0"]).astype(np.float32) if "COLOR_0" in at else np.ones((len(pos), 4), np.float32)
            tri = _accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
            uv = None
            if "TEXCOORD_0" in at:      # (glTF counts v from the top of the picture, the game from the foot)
                uv = _accessor(doc, blob, at["TEXCOORD_0"]).astype(np.float64)
                uv[:, 1] = 1.0 - uv[:, 1]
            pos = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], axis=1)
            nrm = np.stack([nrm[:, 0], -nrm[:, 2], nrm[:, 1]], axis=1)
            if col.shape[1] == 3:
                col = np.concatenate([col, np.ones((len(col), 1), np.float32)], axis=1)
            out.add(pos, nrm, uv, tri, col)
    return out


def _arrays(path, joint_index):
    doc, blob = read_glb(path)
    nodes = doc["nodes"]
    skin = doc["skins"][0]
    names = [nodes[j].get("name") for j in skin["joints"]]
    to_game = np.array([joint_index[n] for n in names], dtype=np.float32)
    mesh_node = next(n for n in nodes if "mesh" in n and "skin" in n)
    prim = doc["meshes"][mesh_node["mesh"]]["primitives"][0]
    at = prim["attributes"]
    pos = _accessor(doc, blob, at["POSITION"]).astype(np.float64)
    nrm = _accessor(doc, blob, at["NORMAL"]).astype(np.float64)
    col = _accessor(doc, blob, at["COLOR_0"]).astype(np.float32)
    joints = _accessor(doc, blob, at["JOINTS_0"]).astype(np.int64)
    weights = _accessor(doc, blob, at["WEIGHTS_0"]).astype(np.float32)
    tri = _accessor(doc, blob, prim["indices"]).reshape(-1, 3).astype(np.int64)
    # glTF's axes (Y up, -Z forward of the Blender scene's +Y) back to the game's (Z up, +Y forward)
    pos = np.stack([pos[:, 0], -pos[:, 2], pos[:, 1]], axis=1).astype(np.float32)
    nrm = np.stack([nrm[:, 0], -nrm[:, 2], nrm[:, 1]], axis=1).astype(np.float32)
    if col.shape[1] == 3:
        col = np.concatenate([col, np.ones((len(col), 1), np.float32)], axis=1)
    # the two joints that carry most of each vertex, and the first one's share
    order = np.argsort(-weights, axis=1)
    rows = np.arange(len(weights))[:, None]
    w2 = weights[rows, order[:, :2]]
    j2 = joints[rows, order[:, :2]]
    total = w2.sum(axis=1)
    share = np.where(total > 0, w2[:, 0] / np.where(total > 0, total, 1.0), 1.0)
    second = np.where(w2[:, 1] > 1e-4, j2[:, 1], j2[:, 0])
    sk = np.zeros((len(pos), 4), dtype=np.float32)
    sk[:, 0] = to_game[j2[:, 0]]
    sk[:, 1] = to_game[second]
    sk[:, 2] = share
    return pos, nrm, col, sk, tri


def load(path, joint_index):
    """{"body", "head", "arms": Mesh} from the file, split as build_humanoid splits a person (the head and the
    arms apart: the ranger's own are hidden in his first person view); None if there is no such file.
    joint_index: the game's joint names -> their numbers."""
    path = os.path.join(ROOT, path)
    if not os.path.isfile(path):
        return None
    pos, nrm, col, sk, tri = _arrays(path, joint_index)
    # split by the joint that carries most of each triangle's first corner
    first = sk[tri[:, 0], 0].astype(np.int64)
    head = np.isin(first, [joint_index[n] for n in HEAD_JOINTS])
    arms = np.isin(first, [joint_index[n] for n in ARM_JOINTS])
    out = {}
    for key, keep in (("head", head), ("arms", arms), ("body", ~(head | arms))):
        t = tri[keep]
        used = np.unique(t)
        remap = np.full(len(pos), -1, dtype=np.int64)
        remap[used] = np.arange(len(used))
        m = Mesh()
        m.add(pos[used], nrm[used], None, remap[t], col[used], sk[used])
        out[key] = m
    return out
