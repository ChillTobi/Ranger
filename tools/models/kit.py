"""Tools to build the game's animals in Blender (pip install bpy): shapes fused into one skin, a skeleton
named and placed as the game's own (so that the game moves the model as it moved the body it built from
code: `mode="mapped"` in game/filebody.py), a coat painted with nodes and baked into one picture, pictures
to look at, and the export to a .glb.

Coordinates are the game's: metres, Z up, the animal looks along +Y, its left is -X. The game reads the
file at this size (the spec's `length` is None) and keeps its origin (`origin="file"`), so the skeleton's
joints lie exactly where the game's joints lie."""
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


# ====================================================================== the scene
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def blob(co, size, rot=(0.0, 0.0, 0.0), segs=20, rings=12):
    """An ellipsoid of half-sizes `size` at `co`, turned by `rot` (degrees, XYZ)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=co)
    ob = bpy.context.active_object
    ob.scale = size
    ob.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")
    return ob


def tube(pts, radii, step=None, squash=1.0):
    """A limb through points, as overlapping balls (the remesh fuses them): radii per point; `squash`
    flattens the balls sideways (x) by that much."""
    out = []
    for i in range(len(pts) - 1):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        r0, r1 = radii[i], radii[i + 1]
        st = step or max(min(r0, r1) * 0.6, 0.002)
        n = max(2, int((b - a).length / st))
        for k in range(n + 1):
            t = k / n
            r = r0 + (r1 - r0) * t
            out.append(blob(a.lerp(b, t), (r * squash, r, r), segs=14, rings=8))
    return out


def cone(base, tip, r0, r1=0.0, segs=8):
    """A tapered stick (horn, antler tine, tusk, beard): kept out of the remesh, joined afterwards."""
    a, b = Vector(base), Vector(tip)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=segs, radius1=r0, radius2=r1, depth=d.length, location=(a + b) * 0.5)
    ob = bpy.context.active_object
    ob.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return ob


def curve_horn(pts, radii, segs=8):
    """A curved horn or antler beam: cones from point to point."""
    return [cone(pts[i], pts[i + 1], radii[i], radii[i + 1], segs) for i in range(len(pts) - 1)]


def _join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in obs:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(obs) > 1:
        bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = name
    return ob


def skin(parts, name, voxel, tris, extra=()):
    """Fuse the parts into one skin (a voxel remesh), smooth it, thin it to about `tris` triangles, and add
    the `extra` parts (horns, antlers) as they are."""
    ob = _join(parts, name)
    rm = ob.modifiers.new("remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = voxel
    sm = ob.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
    sm.iterations = 5
    sm.smooth_type = "LENGTH_WEIGHTED"
    sm.use_only_smooth = True
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    now = len(ob.data.polygons) * 2
    if now > tris:
        dc = ob.modifiers.new("decimate", "DECIMATE")
        dc.ratio = tris / now
        bpy.ops.object.modifier_apply(modifier=dc.name)
    bpy.ops.object.shade_smooth()
    rigid = None
    if extra:
        rigid = _join(list(extra), name + "_rigid")
        rigid_verts = len(rigid.data.vertices)
        bpy.ops.object.select_all(action="DESELECT")
        ob.select_set(True)
        rigid.select_set(True)
        bpy.context.view_layer.objects.active = ob
        n0 = len(ob.data.vertices)
        bpy.ops.object.join()
        ob["rigid"] = (n0, n0 + rigid_verts)
    # (which points belong to the extra parts: the coat paints them apart, see Coat.rigid)
    attr = ob.data.color_attributes.new("rigid", "FLOAT_COLOR", "POINT")
    lo, hi = ob.get("rigid", (0, 0))
    for i, d in enumerate(attr.data):
        d.color = (1.0, 1.0, 1.0, 1.0) if lo <= i < hi else (0.0, 0.0, 0.0, 1.0)
    return ob


# ====================================================================== the skeleton
def bones_from_joints(joints, tails):
    """The game's joints [(name, parent, (x, y, z))] as bones: each from its joint to the tail given for it
    (a point, or the name of another joint)."""
    pos = {n: p for n, _parent, p in joints}
    out = []
    for name, parent, p in joints:
        t = tails[name]
        t = pos[t] if isinstance(t, str) else t
        if (Vector(t) - Vector(p)).length < 1e-4:
            t = (p[0], p[1], p[2] + 0.02)
        out.append((name, p, t, parent))
    return out


def rig(mesh, bones, rigid_to=None, force=()):
    """An armature with these bones [(name, head, tail, parent)], the skin weighted to it by Blender's heat
    weights. rigid_to: the bone the joined extra parts go with wholly. force: [(bone, test(co))]: vertices
    for which test is true go wholly with that bone (eyes with the head, and the like)."""
    arm = bpy.data.armatures.new(mesh.name + "Rig")
    ob = bpy.data.objects.new(mesh.name + "Rig", arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for name, h, t, parent in bones:
        b = arm.edit_bones.new(name)
        b.head, b.tail = Vector(h), Vector(t)
        b.roll = 0.0
        if parent:
            b.parent = made[parent]
        made[name] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    groups = {g.name: g for g in mesh.vertex_groups}
    for name, _h, _t, _p in bones:
        if name not in groups:
            groups[name] = mesh.vertex_groups.new(name=name)

    def own(v, bone):
        for g in groups.values():
            if g.name != bone:
                g.remove([v.index])
        groups[bone].add([v.index], 1.0, "REPLACE")
    rigid = mesh.get("rigid")
    for v in mesh.data.vertices:
        if rigid and rigid_to and rigid[0] <= v.index < rigid[1]:
            own(v, rigid_to)
            continue
        for bone, test in force:
            if test(v.co):
                own(v, bone)
                break
        else:
            if not v.groups:                        # (heat found no bone for it: the nearest one takes it)
                own(v, min(bones, key=lambda b: (Vector(b[1]) - v.co).length)[0])
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    return ob


# ====================================================================== the coat
class Coat:
    """A coat painted with nodes: a base of two colours in fine noise (fur), and layers on top, each a colour
    where its mask is (masks multiply). Baked into one picture."""

    def __init__(self, mesh, size=512):
        self.mesh = mesh
        self.size = size
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.select_all(action="DESELECT")
        mesh.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004)
        bpy.ops.object.mode_set(mode="OBJECT")
        self.mat = bpy.data.materials.new(mesh.name + "Coat")
        self.mat.use_nodes = True
        nt = self.nt = self.mat.node_tree
        for n in list(nt.nodes):
            nt.nodes.remove(n)
        self.tc = self.N("ShaderNodeTexCoord")
        geo = self.N("ShaderNodeNewGeometry")
        self.pos = self.N("ShaderNodeSeparateXYZ")
        self.L(self.tc.outputs["Object"], self.pos.inputs[0])
        self.nrm = self.N("ShaderNodeSeparateXYZ")
        self.L(geo.outputs["Normal"], self.nrm.inputs[0])
        self.col = None

    def N(self, kind):
        return self.nt.nodes.new(kind)

    def L(self, a, b):
        self.nt.links.new(a, b)

    # ---- masks
    def ramp(self, src, a, b):
        """0 at a, 1 at b (smoothly; a > b turns it round)."""
        mr = self.N("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        self.L(src, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = a
        mr.inputs["From Max"].default_value = b
        return mr.outputs["Result"]

    def x(self, a, b):
        return self.ramp(self.pos.outputs["X"], a, b)

    def absx(self, a, b):
        m = self.N("ShaderNodeMath")
        m.operation = "ABSOLUTE"
        self.L(self.pos.outputs["X"], m.inputs[0])
        return self.ramp(m.outputs[0], a, b)

    def y(self, a, b):
        return self.ramp(self.pos.outputs["Y"], a, b)

    def z(self, a, b):
        return self.ramp(self.pos.outputs["Z"], a, b)

    def nz(self, a, b):
        return self.ramp(self.nrm.outputs["Z"], a, b)

    def ny(self, a, b):
        return self.ramp(self.nrm.outputs["Y"], a, b)

    def nx_abs(self, a, b):
        m = self.N("ShaderNodeMath")
        m.operation = "ABSOLUTE"
        self.L(self.nrm.outputs["X"], m.inputs[0])
        return self.ramp(m.outputs[0], a, b)

    def near(self, point, r0, r1, mirror=False):
        """1 within r0 of a point, 0 beyond r1 (mirror: of the point and its mirror image in x)."""
        out = None
        for sx in ((1.0, -1.0) if mirror else (1.0,)):
            d = self.N("ShaderNodeVectorMath")
            d.operation = "DISTANCE"
            self.L(self.tc.outputs["Object"], d.inputs[0])
            d.inputs[1].default_value = (point[0] * sx, point[1], point[2])
            r = self.ramp(d.outputs["Value"], r1, r0)
            out = r if out is None else self.op("MAXIMUM", out, r)
        return out

    def ellipse(self, centre, axes, sizes, r0=0.85, r1=1.0):
        """1 inside an ellipsoid (its half sizes along three axes at right angles, as parts of its size: 1 within
        r0 of the edge's way out, 0 beyond r1): an almond-shaped eye, an iris, a pupil."""
        q = self.N("ShaderNodeVectorMath")
        q.operation = "SUBTRACT"
        self.L(self.tc.outputs["Object"], q.inputs[0])
        q.inputs[1].default_value = tuple(centre)
        comb = self.N("ShaderNodeCombineXYZ")
        for k, (ax, size) in enumerate(zip(axes, sizes)):
            dot = self.N("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            self.L(q.outputs[0], dot.inputs[0])
            dot.inputs[1].default_value = tuple(a / size for a in ax)
            self.L(dot.outputs["Value"], comb.inputs[k])
        ln = self.N("ShaderNodeVectorMath")
        ln.operation = "LENGTH"
        self.L(comb.outputs[0], ln.inputs[0])
        return self.ramp(ln.outputs["Value"], r1, r0)

    def along(self, pts, r0, r1):
        """1 within r0 of a line through points, 0 beyond r1 (the distance to the nearest of its pieces)."""
        best = None
        P = self.tc.outputs["Object"]
        for a, b in zip(pts[:-1], pts[1:]):
            ab = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
            ll = ab[0] ** 2 + ab[1] ** 2 + ab[2] ** 2
            ap = self.N("ShaderNodeVectorMath")
            ap.operation = "SUBTRACT"
            self.L(P, ap.inputs[0])
            ap.inputs[1].default_value = a
            dot = self.N("ShaderNodeVectorMath")
            dot.operation = "DOT_PRODUCT"
            self.L(ap.outputs[0], dot.inputs[0])
            dot.inputs[1].default_value = ab
            t = self.N("ShaderNodeMath")
            t.operation = "DIVIDE"
            t.use_clamp = True
            self.L(dot.outputs["Value"], t.inputs[0])
            t.inputs[1].default_value = ll
            sc = self.N("ShaderNodeVectorMath")
            sc.operation = "SCALE"
            sc.inputs[0].default_value = ab
            self.L(t.outputs[0], sc.inputs["Scale"])
            q = self.N("ShaderNodeVectorMath")
            q.operation = "ADD"
            self.L(sc.outputs[0], q.inputs[0])
            q.inputs[1].default_value = a
            d = self.N("ShaderNodeVectorMath")
            d.operation = "DISTANCE"
            self.L(P, d.inputs[0])
            self.L(q.outputs[0], d.inputs[1])
            best = d.outputs["Value"] if best is None else self.op("MINIMUM", best, d.outputs["Value"])
        return self.ramp(best, r1, r0)

    def noise(self, scale, a, b, detail=3.0, seed=0.0):
        n = self.N("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        if seed:
            add = self.N("ShaderNodeVectorMath")
            add.inputs[1].default_value = (seed, seed * 0.7, seed * 1.3)
            self.L(self.tc.outputs["Object"], add.inputs[0])
            self.L(add.outputs[0], n.inputs["Vector"])
        else:
            self.L(self.tc.outputs["Object"], n.inputs["Vector"])
        return self.ramp(n.outputs["Fac"], a, b)

    def part(self):
        """The kind of a part of the mouth (the colour attribute "part", see animals.mouth_parts); 0 on the skin."""
        at = self.N("ShaderNodeAttribute")
        at.attribute_name = "part"
        sep = self.N("ShaderNodeSeparateColor")
        self.L(at.outputs["Color"], sep.inputs[0])
        return sep.outputs[0]

    def rigid(self):
        """1 on the extra parts (horns, antlers, tusks, tufts), 0 on the skin."""
        vc = self.N("ShaderNodeVertexColor")
        vc.layer_name = "rigid"
        sep = self.N("ShaderNodeSeparateColor")
        self.L(vc.outputs["Color"], sep.inputs[0])
        return sep.outputs[0]

    def skin_only(self, mask):
        """A mask kept off the extra parts."""
        return self.op("MULTIPLY", mask, self.op("SUBTRACT", 1.0, self.rigid()))

    def op(self, operation, a, b):
        m = self.N("ShaderNodeMath")
        m.operation = operation
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = float(v)
            else:
                self.L(v, m.inputs[i])
        return m.outputs[0]

    def both(self, *masks):
        out = masks[0]
        for m in masks[1:]:
            out = self.op("MULTIPLY", out, m)
        return out

    def either(self, *masks):
        out = masks[0]
        for m in masks[1:]:
            out = self.op("MAXIMUM", out, m)
        return out

    # ---- colours
    def mix(self, a, b, fac):
        m = self.N("ShaderNodeMix")
        m.data_type = "RGBA"
        if isinstance(fac, float):
            m.inputs["Factor"].default_value = fac
        else:
            self.L(fac, m.inputs["Factor"])
        for slot, v in (("A", a), ("B", b)):
            if isinstance(v, tuple):
                m.inputs[slot].default_value = tuple(v) + (1.0,)
            else:
                self.L(v, m.inputs[slot])
        return m.outputs["Result"]

    def base(self, dark, light, scale=300.0, broad=None):
        """Fur: two colours in fine streaks, and (broad) a third mottled in at large scale."""
        self.col = self.mix(dark, light, self.noise(scale, 0.30, 0.70, 4.0))
        if broad:
            colour, sc, amount = broad
            self.col = self.mix(self.col, colour, self.op("MULTIPLY", self.noise(sc, 0.40, 0.70, 2.0, 3.1), amount))
        return self

    def layer(self, colour, mask, amount=1.0):
        if amount != 1.0:
            mask = self.op("MULTIPLY", mask, amount)
        self.col = self.mix(self.col, colour, mask)
        return self

    def bake(self):
        """Into a picture; the material is then a plain one with the picture as its colour."""
        mesh = self.mesh
        img = bpy.data.images.new(mesh.name + "_coat", self.size, self.size)
        out = self.N("ShaderNodeOutputMaterial")
        emit = self.N("ShaderNodeEmission")
        gamma = self.N("ShaderNodeGamma")           # (the colours are as seen; the bake wants light)
        gamma.inputs["Gamma"].default_value = 2.2
        self.L(self.col, gamma.inputs["Color"])
        self.L(gamma.outputs[0], emit.inputs["Color"])
        self.L(emit.outputs[0], out.inputs["Surface"])
        tex = self.N("ShaderNodeTexImage")
        tex.image = img
        self.nt.nodes.active = tex
        mesh.data.materials.clear()
        mesh.data.materials.append(self.mat)
        sc = bpy.context.scene
        sc.render.engine = "CYCLES"
        sc.cycles.device = "CPU"
        sc.cycles.samples = 4
        sc.render.bake.margin = 6
        bpy.ops.object.select_all(action="DESELECT")
        mesh.select_set(True)
        bpy.context.view_layer.objects.active = mesh
        bpy.ops.object.bake(type="EMIT")
        img.pack()
        for n in list(self.nt.nodes):
            self.nt.nodes.remove(n)
        out = self.N("ShaderNodeOutputMaterial")
        bsdf = self.N("ShaderNodeBsdfPrincipled")
        bsdf.inputs["Roughness"].default_value = 0.9
        tex = self.N("ShaderNodeTexImage")
        tex.image = img
        self.L(tex.outputs["Color"], bsdf.inputs["Base Color"])
        self.L(bsdf.outputs[0], out.inputs["Surface"])
        return img


# ====================================================================== pictures and the file
def previews(folder, name, mesh, poses=()):
    """Pictures from the side, three-quarter front and three-quarter back (and of poses: [(label, {bone:
    (h, p, r) degrees})], the bones turned as the game turns them)."""
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 16
    sc.render.resolution_x, sc.render.resolution_y = 560, 380
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.80, 0.85, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = Euler((math.radians(40), 0.0, math.radians(-35)), "XYZ")
    sc.collection.objects.link(sun)
    lo = Vector(mesh.bound_box[0])
    hi = Vector(mesh.bound_box[6])
    centre = (lo + hi) * 0.5
    size = max(hi.x - lo.x, hi.y - lo.y, hi.z - lo.z)
    bpy.ops.mesh.primitive_plane_add(size=size * 6.0, location=(centre.x, centre.y, 0.0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.40, 0.22, 1.0)
    ground.data.materials.append(gm)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 50
    sc.collection.objects.link(cam)
    sc.camera = cam
    d = size * 1.9
    views = [("side", Vector((d, 0.0, size * 0.25))), ("front", Vector((d * 0.55, d * 0.8, size * 0.35))),
             ("back", Vector((-d * 0.55, -d * 0.8, size * 0.4)))]
    rig = mesh.parent
    for label, pose in [(v[0], None) for v in views] + [(p[0], p[1]) for p in poses]:
        where = dict(views).get(label, views[0][1])
        if rig is not None:
            for pb in rig.pose.bones:
                pb.rotation_mode = "XYZ"
                pb.rotation_euler = (0.0, 0.0, 0.0)
            for bone, (h, p, r) in (pose or {}).items():
                # the game's turn (heading about Z, pitch about X, roll about Y, in the world's axes at rest)
                pb = rig.pose.bones[bone]
                m = pb.bone.matrix_local.to_3x3()
                e = Euler((math.radians(p), math.radians(r), math.radians(h)), "ZXY").to_matrix()
                pb.rotation_mode = "QUATERNION"
                pb.rotation_quaternion = (m.inverted() @ e @ m).to_quaternion()
        cam.location = centre + where
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)
    if rig is not None:
        for pb in rig.pose.bones:
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = (0.0, 0.0, 0.0)
            pb.rotation_quaternion = (1.0, 0.0, 0.0, 0.0)
    for ob in (ground, sun, cam):
        bpy.data.objects.remove(ob)


def export(path, mesh, rig):
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=False,
                              export_skins=True, export_yup=True, export_def_bones=False)
    lo = Vector(mesh.bound_box[0])
    hi = Vector(mesh.bound_box[6])
    print("%s: %d triangles, %d joints, %.2f m long, %.2f m high -> %s" % (
        os.path.basename(path), sum(len(p.vertices) - 2 for p in mesh.data.polygons), len(rig.data.bones),
        hi.y - lo.y, hi.z - lo.z, path))
