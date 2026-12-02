"""A body from a model file (models/*.glb) for an animal that is otherwise built from code.

The animal keeps its mind, its senses and its shapes for hits; only what is drawn changes. Three ways
of moving the file's body, by what the file brings (`mode` in the spec, stats.py):

  "speed"   the file has a cycle of steps (the wolf's trot): it is played at the pace the animal's speed
            asks for, so that the feet do not slide; the head down to sniff, the bite, the alert look and
            the fall when it dies are laid over it as turns of groups of joints.
  "hop"     the file has one hop (the rabbit): each hop the animal makes plays it once, from push-off to
            landing; the rest (sitting up to look, the ears, the fall) comes from the animal's own pose.
  "mapped"  the file has no steps at all (the fox brings only an idle): standing, its idle plays; moving,
            the legs and body follow the pose the game has always computed for that animal, each joint
            of the old skeleton turning a joint of the file's (`map`).

If the file is missing or cannot be read, the animal is built from code as before.
"""
import math
import os

import numpy as np
from panda3d.core import PTA_LMatrix4f, BoundingSphere, LMatrix4f, LPoint3f, LVecBase3f, composeMatrix

from .glbmodel import GlbModel, make_node, make_texture, skin_table
from .mathutil import angle_diff, clamp, damp, ease_in_out
from .shaders import BONE4_COUNT

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_MODELS = {}
_ONE = LVecBase3f(1.0, 1.0, 1.0)
_ZERO = LVecBase3f(0.0, 0.0, 0.0)


class FileModel:
    """What every animal of one kind shares: the model, its node, its picture, the clip's measures."""

    def __init__(self, spec):
        self.spec = spec
        self.mode = spec.get("mode", "speed")
        self.model = GlbModel(os.path.join(ROOT, spec["file"]), length=spec.get("length"),
                              centre=spec.get("origin") != "file")
        m = self.model
        if m.count > BONE4_COUNT:
            raise ValueError("%d joints, the shader takes %d" % (m.count, BONE4_COUNT))
        self.clip = m.clips[spec.get("clip") or next(iter(m.clips))] if m.clips else None
        self.idle = m.clips[spec["idle"]] if spec.get("idle") else None
        self.node = make_node(m, spec["name"])
        self.texture = make_texture(m, spec["name"] + "_tex")
        self.skins = skin_table(m)
        names = m.joint_names
        node_to_joint = {j: k for k, j in enumerate(m.joint_nodes)}

        def find(part):
            return [i for i, n in enumerate(names) if part.lower() in n.lower()]

        def one(part):
            hits = find(part)
            if not hits:
                raise ValueError("no joint like %r in %s" % (part, spec["file"]))
            return hits[0]

        # joints the file hangs somewhere else than where they belong (the wolf's tongue hangs from the root
        # joint, the fox's front shin has a helper beside the leg): they go with the joint named here
        links = {}
        for owner, extra in spec.get("links", {}).items():
            links.setdefault(one(owner), []).extend(one(e) for e in extra)

        def below(roots):
            """The joints from these on down the tree (walking the file's node tree), with their links."""
            out = set()
            stack = [m.joint_nodes[r] for r in roots]
            while stack:
                n = stack.pop()
                if n in node_to_joint:
                    k = node_to_joint[n]
                    if k in out:
                        continue
                    out.add(k)
                    stack.extend(m.joint_nodes[e] for e in links.get(k, ()))
                stack.extend(m.nodes[n].get("children", []))
            return sorted(out)

        self.below = below
        # ---- "speed": the head and jaw turned by hand
        if "neck" in spec:
            self.neck = below([one(spec["neck"])])
            self.head = below([one(spec["head"])])
            self.neck_pivot = m.bind_pos[one(spec["neck"])]
            self.head_pivot = m.bind_pos[one(spec["head"])]
            jaw = [one(p) for p in spec.get("jaw", ())]
            self.jaw = below(jaw)
        # ---- "hop" and "mapped": joints of the old skeleton -> joints of the file
        #      (old name: file joint, or (file joint, the joint whose place is the pivot))
        self.map = {}
        for old, target in spec.get("map", {}).items():
            fj, pj = (target, target) if isinstance(target, str) else target
            self.map[old] = (below([one(fj)]), one(pj))
        self.ground_only = set(spec.get("ground_only", ()))
        # lying down, the old body's legs folded so; the file's need these turns more (fitted by numbers)
        self.lie_add = {k: LVecBase3f(*v) for k, v in spec.get("lie_add", {}).items()}
        # joints an arrow may be pinned to (the bigger ones: not every toe and ear tip)
        self.pins = sorted(set(one(p) for p in spec["pins"]))
        # ---- "speed": how far one cycle of the clip carries the body (the feet on the ground move back at
        #      the speed the body goes forward)
        if self.mode == "speed":
            feet = sum((find(p) for p in spec["feet"]), [])
            self.cycle = self._cycle_length(feet)
            self.clip_speed = self.cycle / self.clip.length
        # how low it may go when it falls on its side: half its width
        self.half_width = float(np.abs(m.pos[:, 0]).max()) * 0.8

    def _cycle_length(self, feet):
        clip, m = self.clip, self.model
        speeds = []
        for k in feet:
            p0 = m.rest_frame[k][:, 3]
            pts = np.array([(clip.frames[f, k] @ p0)[:3] for f in range(clip.count)])
            z = pts[:, 2]
            low = z <= z.min() + 0.25 * (z.max() - z.min())
            dt = clip.length / clip.count
            for f in range(clip.count):
                g = (f + 1) % clip.count
                if low[f] and low[g]:
                    speeds.append(-(pts[g, 1] - pts[f, 1]) / dt)
        v = float(np.median(speeds)) if speeds else 2.0
        return max(v, 0.3) * clip.length


def file_model(spec):
    """The shared model for a spec, or None if it cannot be had (and then the animal is built from code)."""
    if not spec or not spec.get("file"):
        return None
    key = spec["file"]
    if key not in _MODELS:
        try:
            _MODELS[key] = FileModel(spec)
        except Exception as e:                       # a missing or broken file: the old body
            print("Model %s not used: %s" % (spec["file"], e))
            _MODELS[key] = None
    return _MODELS[key]


def _turn(axis, degrees, pivot):
    """A turn about an axis through a point (column-vector 4 x 4)."""
    a = math.radians(degrees)
    c, s = math.cos(a), math.sin(a)
    x, y, z = axis
    r = np.array([[c + x * x * (1 - c), x * y * (1 - c) - z * s, x * z * (1 - c) + y * s],
                  [y * x * (1 - c) + z * s, c + y * y * (1 - c), y * z * (1 - c) - x * s],
                  [z * x * (1 - c) - y * s, z * y * (1 - c) + x * s, c + z * z * (1 - c)]])
    m = np.eye(4)
    m[:3, :3] = r
    p = np.asarray(pivot, dtype=np.float64)
    m[:3, 3] = p - r @ p
    return m


_I3 = np.eye(3)


def _hpr(v):
    """The turn of an old skeleton's joint (heading, pitch, roll as skeleton.py has them), column-vector:
    Rz(h) Rx(p) Ry(r), which is what Panda's composeMatrix makes (checked against it; plain math is ten
    times quicker than asking Panda for the cells)."""
    h, p, r = math.radians(v[0]), math.radians(v[1]), math.radians(v[2])
    ch, sh, cp, sp, cr, sr = math.cos(h), math.sin(h), math.cos(p), math.sin(p), math.cos(r), math.sin(r)
    return np.array([[ch * cr - sh * sp * sr, -sh * cp, ch * sr + sh * sp * cr],
                     [sh * cr + ch * sp * sr, ch * cp, sh * sr - ch * sp * cr],
                     [-cp * sr, sp, cp * cr]])


class FileBody:
    """Mix in before the animal's class: the drawing of the body comes from a file when one is given
    (`file_spec`). Call use_file_body() at the end of __init__."""
    file_spec = None

    def use_file_body(self):
        fm = file_model(self.file_spec)
        self.fm = fm
        if fm is None:
            return
        game = self.game
        self.geom.removeNode()
        self.geom = self.node.attachNewNode(fm.node)
        self.node.setShader(game.gfx.shaders.get("skinned4"))
        if fm.texture is not None:
            self.node.setTexture(fm.texture, 1)
        self.node.setTag("shadow", "skin4")
        self.node.node().setBounds(BoundingSphere(LPoint3f(0, 0, self.height * 0.5), self.height * 1.8))
        self.cycle = self.rng.random()
        self._mats = None
        self._move = 0.0
        # the shader's joint matrices, written straight into the array's memory (making 46 LMatrix4f from
        # Python numbers cost 0.4 ms a wolf a frame; this costs 0.005 ms)
        self.bones4 = PTA_LMatrix4f.emptyArray(BONE4_COUNT)
        self._bones_np = np.asarray(memoryview(self.bones4))
        self._bones_np[:] = np.eye(4, dtype=np.float32)
        self.node.setShaderInput("bones4", self.bones4)
        self.animate(0.0)

    # ------------------------------------------------------------------ posing
    def animate(self, dt):
        fm = getattr(self, "fm", None)
        if fm is None or fm.mode != "speed":
            # (the animal's own animate computes its old pose and calls apply_pose, which turns it into
            # the file's: see _from_pose)
            if fm is not None and dt > 0.0:
                self._move = damp(self._move, clamp(self.speed / 0.3, 0.0, 1.0) if self.alive else 0.0, 6.0, dt)
            return super().animate(dt)
        self.anim_time += dt
        t = self.anim_time
        sp = self.speed
        clip = fm.clip
        # the pace: at the clip's own speed one cycle covers its own length; faster, the stride grows
        # (a little: the clip is a trot, and the run is that trot taken long), slower, it shrinks a little
        v0 = fm.clip_speed
        stride = fm.cycle * (sp / v0) ** (0.2 if sp > v0 else 0.25) if sp > 0.05 else fm.cycle
        backward = sp > 0.05 and abs(angle_diff(self.move_h, self.yaw)) > 100.0
        self.cycle += (-1.0 if backward else 1.0) * dt * sp / stride
        # standing, the bind pose; moving, the clip (blended in over the first few tenths of a m/s)
        move = clamp(sp / 0.45, 0.0, 1.0) if self.alive else 0.0
        if dt > 0.0:
            self._move = damp(self._move, move, 8.0, dt)
            self._low = damp(self._low, self.head_low, 3.0, dt)
        else:
            self._move = move
            self._low = self.head_low
        mats = clip.at(self.cycle).astype(np.float64)
        k = self._move
        if k < 0.999:
            mats = mats * k + fm.model.bind_mats * (1.0 - k)
        # the head and neck: down to sniff, up when alert, forward and up in a bite
        low = ease_in_out(self._low)
        a = self.alert
        blow = math.sin(clamp(self.strike, 0.0, 1.0) * math.pi)
        neck_p = -58.0 * low + 6.0 * a * (1.0 - low) + 2.0 * math.sin(t * 0.8) * (1.0 - k) - 14.0 * blow
        head_p = -26.0 * low + 22.0 * blow
        head_h = 9.0 * math.sin(t * 0.5) * (1.0 - a) * (1.0 - k)
        e = np.eye(4)
        if abs(neck_p) > 0.05:
            e = _turn((1.0, 0.0, 0.0), neck_p, fm.neck_pivot)
            mats[fm.neck] = np.einsum("ij,njk->nik", e, mats[fm.neck])
        if abs(head_p) > 0.05 or abs(head_h) > 0.05:
            hp = e @ np.append(fm.head_pivot, 1.0)
            e2 = _turn((1.0, 0.0, 0.0), head_p, hp[:3]) @ _turn((0.0, 0.0, 1.0), head_h, hp[:3])
            mats[fm.head] = np.einsum("ij,njk->nik", e2, mats[fm.head])
        # the jaws open for the bite (and a little in a growl)
        gape = max(blow, 0.35 * a * float(self.state == "warn"))
        if fm.jaw and gape > 0.01:
            jp = mats[fm.jaw[0]] @ fm.model.rest_frame[fm.jaw[0]][:, 3]
            mats[fm.jaw] = np.einsum("ij,njk->nik", _turn((1.0, 0.0, 0.0), -28.0 * gape, jp[:3]), mats[fm.jaw])
        # a bite: the whole body lunges a hand's breadth forward
        whole = np.eye(4)
        if blow > 0.0:
            whole[1, 3] = 0.14 * blow
        # dead: it falls on its side
        if not self.alive:
            kd = ease_in_out(self.death_anim)
            whole = _turn((0.0, 1.0, 0.0), 86.0 * kd * self.death_side, (0.0, 0.0, fm.half_width)) @ whole
        if not np.allclose(whole, np.eye(4)):
            mats = np.einsum("ij,njk->nik", whole, mats)
        self._mats = mats
        self.apply_pose()

    def _from_pose(self):
        """The file's matrices from the animal's own pose (modes "hop" and "mapped")."""
        fm = self.fm
        m = fm.model
        hopping = False
        if fm.mode == "hop":
            # one hop of the clip per hop of the animal; between hops it sits as at the start of one
            h = getattr(self, "hop", 0.0)
            hopping = h > 0.0 and self.alive
            mats = fm.clip.at(min(h, 0.999) if hopping else 0.0).astype(np.float64)
        else:
            k = self._move if self.alive else 1.0
            if fm.idle is not None and k < 0.999:
                idle = fm.idle.at(self.anim_time / fm.idle.length).astype(np.float64)
                mats = idle * (1.0 - k) + m.bind_mats * k
            else:
                mats = m.bind_mats.copy()
        # the old skeleton's joints, parents first: each turns its group of the file's joints about the
        # place its pivot joint is now, about the axes as its parent has turned them. The turns are chained
        # down the old skeleton (each group lies inside its parent's), and every joint of the file then
        # takes the chain of the deepest old joint whose group holds it: one product for all of them.
        sk = self.skeleton
        if getattr(fm, "owner_of", None) is not sk:
            fm.owner = np.full(m.count, sk.count, dtype=np.intp)        # (sk.count: no old joint: unturned)
            for j in range(sk.count):
                if sk.names[j] in fm.map:
                    fm.owner[fm.map[sk.names[j]][0]] = j
            fm.rest_pts = m.rest_frame[:, :, 3]
            fm.owner_of = sk
        cum = [None] * sk.count
        tot = np.empty((sk.count + 1, 4, 4))
        tot[sk.count] = np.eye(4)
        lie = ease_in_out(getattr(self, "_lie", 0.0)) if fm.lie_add else 0.0
        for j in range(sk.count):
            name = sk.names[j]
            p = sk.parent[j]
            rp = cum[p] if p >= 0 else _I3
            ep = tot[p] if p >= 0 else tot[sk.count]
            v = self.pose[j]
            if name in fm.ground_only and hopping:
                v = _ZERO
            if lie > 0.0 and name in fm.lie_add:
                v = v + fm.lie_add[name] * lie
            if name not in fm.map or (abs(v[0]) + abs(v[1]) + abs(v[2]) < 1e-4):
                cum[j] = rp if abs(v[0]) + abs(v[1]) + abs(v[2]) < 1e-4 else rp @ _hpr(v)
                tot[j] = ep
                continue
            r = _hpr(v)
            cum[j] = rp @ r
            pj = fm.map[name][1]
            piv = (ep @ (mats[pj] @ fm.rest_pts[pj]))[:3]
            e = np.eye(4)
            e[:3, :3] = rp @ r @ rp.T
            e[:3, 3] = piv - e[:3, :3] @ piv
            tot[j] = e @ ep
        mats = np.matmul(tot[fm.owner], mats)
        rs = self.root_shift
        if abs(rs[0]) + abs(rs[1]) + abs(rs[2]) > 1e-5:
            mats[:, :3, 3] += np.array([rs[0], rs[1], rs[2]])
        # lying down or dead it rests on the ground: the old poses were made for the old body, and the file's
        # legs fold lower (or its side is rounder), so the lowest point is measured on some of its skin
        rest = 0.0 if self.alive else ease_in_out(self.death_anim)
        rest = max(rest, ease_in_out(getattr(self, "_lie", 0.0)))
        if rest > 0.01:
            mats[:, 2, 3] -= self._lowest(mats) * rest
        return mats

    def _lowest(self, mats):
        fm = self.fm
        if not hasattr(fm, "sample"):
            m = fm.model
            fm.sample = np.arange(0, len(m.pos), max(1, len(m.pos) // 300))
            fm.sample_h = np.c_[m.pos[fm.sample], np.ones(len(fm.sample))]
        m = fm.model
        z = np.zeros(len(fm.sample))
        for s in range(4):
            j = m.joints[fm.sample, s]
            z += np.einsum("nj,nj->n", mats[j, 2, :], fm.sample_h) * m.weights[fm.sample, s]
        return float(z.min())

    def apply_pose(self):
        fm = getattr(self, "fm", None)
        if fm is None:
            return super().apply_pose()
        if fm.mode != "speed":
            self._mats = self._from_pose()
        # (Panda's matrices are row-vector ones: the transpose of these)
        self._bones_np[:len(self._mats)] = np.transpose(self._mats, (0, 2, 1))
        self.node.setShaderInput("bones4", self.bones4)
        self.carry_arrows()

    def joint_world(self):
        fm = getattr(self, "fm", None)
        if fm is None:
            return super().joint_world()
        # a joint's frame now = its skinning matrix times its frame in the bind pose; Panda's matrices are
        # the transpose (row vectors)
        out = []
        for j in fm.pins:
            w = self._mats[j] @ fm.model.rest_frame[j]
            out.append(LMatrix4f(*[float(v) for v in w.T.reshape(16)]))
        return out

    def skin(self):
        fm = getattr(self, "fm", None)
        if fm is None:
            return super().skin()
        return fm.skins, self.node, self.bones4
