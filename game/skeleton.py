"""A tiny skeleton for GPU skinned characters.

Every joint's bind frame is aligned with the model axes, so a pose is simply one
(heading, pitch, roll) triple per joint, in degrees:
    heading = turn about Z (left positive), pitch = about X (forward / up positive for a
    limb that hangs down), roll = about Y (top tilts to the right).
"""
from panda3d.core import LMatrix4f, LVecBase3f, PTA_LMatrix4f, composeMatrix

from .shaders import BONE_COUNT

_ONE = LVecBase3f(1.0, 1.0, 1.0)
_ZERO = LVecBase3f(0.0, 0.0, 0.0)


class Skeleton:
    def __init__(self, joints):
        """joints: list of (name, parent name or None, (x, y, z) bind position in model space).
        Parents must come before their children."""
        self.names = [j[0] for j in joints]
        self.index = {n: i for i, n in enumerate(self.names)}
        self.count = len(joints)
        assert self.count <= BONE_COUNT, "too many joints"
        self.parent = []
        self.bind = []
        self.offset = []
        self.inv_bind = []
        for name, parent, pos in joints:
            p = -1 if parent is None else self.index[parent]
            self.parent.append(p)
            bp = LVecBase3f(*pos)
            self.bind.append(bp)
            if p < 0:
                self.offset.append(LVecBase3f(bp))
            else:
                self.offset.append(bp - self.bind[p])
            self.inv_bind.append(LMatrix4f.translateMat(-bp))

    def new_pose(self):
        return [LVecBase3f(0.0, 0.0, 0.0) for _ in range(self.count)]

    def new_bones(self):
        pta = PTA_LMatrix4f()
        for _ in range(BONE_COUNT):
            pta.pushBack(LMatrix4f.identMat())
        return pta

    def solve(self, pose, world, root_shift=None):
        """Fill `world` (list of LMatrix4f, model space) from a pose.
        root_shift moves the root joint (e.g. the hips dropping in a crouch)."""
        parent = self.parent
        offset = self.offset
        tmp = LMatrix4f()
        for i in range(self.count):
            p = parent[i]
            if p < 0:
                off = offset[i] if root_shift is None else offset[i] + root_shift
                composeMatrix(world[i], _ONE, _ZERO, pose[i], off)
            else:
                composeMatrix(tmp, _ONE, _ZERO, pose[i], offset[i])
                world[i].assign(tmp * world[p])
        return world

    def skin(self, world, bones):
        """Write the skinning matrices for the shader."""
        inv = self.inv_bind
        for i in range(self.count):
            bones.setElement(i, inv[i] * world[i])
        return bones


def pose_from(skel, mapping):
    """Build a pose list from {joint name: (h, p, r)}."""
    pose = skel.new_pose()
    for name, hpr in mapping.items():
        pose[skel.index[name]] = LVecBase3f(*hpr)
    return pose


def blend_into(dst, a, b, t):
    """dst = a + (b - a) * t for whole poses."""
    for i in range(len(dst)):
        dst[i] = a[i] + (b[i] - a[i]) * t
    return dst
