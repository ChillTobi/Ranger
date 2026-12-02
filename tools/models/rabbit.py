"""Build the rabbit in Blender and export it to models/rabbit.glb (a model of our own, replacing the
downloaded one). Run with Blender's Python module (pip install bpy) or with Blender itself:

    python tools/models/rabbit.py                  # writes models/rabbit.glb
    python tools/models/rabbit.py --preview DIR    # ... and pictures of it, sitting and in the hop, into DIR
    python tools/models/rabbit.py --out FILE       # somewhere else

What the game needs of the file (game/filebody.py, RABBIT_MODEL in game/stats.py):
  * one skinned mesh with one material whose colour is a picture, and at most 48 joints;
  * joints named as the game looks for them: Root_M, Spine2_M, Chest_M, Neck_M, Head_M, Ear_L, Ear_R,
    backHip_L, backHip_R (the others may be named freely);
  * one clip: a single hop, from sitting (its first frame is the sitting pose, the same as the rest
    pose) through the push-off, the leap and the landing, back to sitting. The rabbit does not move
    forward in the clip: the game carries it.

Blender's axes: Z up, the rabbit looks along -Y (the exporter turns that into glTF's +Z forward, Y up).
Sizes are in metres (the game scales it to RABBIT_MODEL["length"] anyway).
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "models", "rabbit.glb")
TEX = 512
FPS = 30
HOP = 12                    # frames of the hop (0 .. HOP): 0.4 s

EYES = [(s * 0.037, -0.150, 0.198) for s in (-1.0, 1.0)]
NOSE = (0.0, -0.198, 0.178)


# ====================================================================== the scene
def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = FPS
    sc.frame_start, sc.frame_end = 0, HOP
    sc.unit_settings.system = "METRIC"


def blob(name, co, size, rot=(0.0, 0.0, 0.0), segs=24, rings=16):
    """A UV sphere scaled into an ellipsoid of half-sizes `size`, turned by `rot` (degrees, XYZ)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=segs, ring_count=rings, radius=1.0, location=co)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    ob.rotation_euler = Euler([math.radians(a) for a in rot], "XYZ")
    return ob


def tube(name, pts, radii, segs=12):
    """A smooth limb through points, as a chain of overlapping ellipsoids (the remesh fuses them)."""
    out = []
    n = len(pts) - 1
    for i in range(n):
        a, b = Vector(pts[i]), Vector(pts[i + 1])
        steps = max(2, int((b - a).length / 0.008))
        for k in range(steps + 1):
            t = k / steps
            p = a.lerp(b, t)
            r = radii[i] + (radii[i + 1] - radii[i]) * t
            out.append(blob("%s_%d_%d" % (name, i, k), p, (r, r, r), segs=segs, rings=8))
    return out


# ====================================================================== the body
def body():
    """The rabbit sitting: round haunches, a smaller chest, the head up with long ears laid a little back,
    the long hind feet flat on the ground, the fore legs straight under the chest, a white scut."""
    parts = [
        blob("haunch", (0.0, 0.070, 0.092), (0.086, 0.100, 0.086)),
        blob("belly", (0.0, 0.000, 0.098), (0.070, 0.082, 0.072)),
        blob("chest", (0.0, -0.068, 0.112), (0.054, 0.058, 0.066), (12.0, 0.0, 0.0)),
        blob("neck", (0.0, -0.100, 0.150), (0.042, 0.042, 0.048)),
        blob("head", (0.0, -0.136, 0.188), (0.044, 0.062, 0.046), (-14.0, 0.0, 0.0)),
        blob("brow", (0.0, -0.128, 0.205), (0.040, 0.040, 0.034)),
        blob("muzzle", (0.0, -0.182, 0.176), (0.024, 0.024, 0.021)),
        blob("tail", (0.0, 0.168, 0.112), (0.026, 0.022, 0.026)),
    ]
    for s in (-1.0, 1.0):
        parts += [
            blob("thigh", (s * 0.052, 0.052, 0.072), (0.040, 0.068, 0.056), (-20.0, 0.0, 0.0)),
            blob("cheek", (s * 0.022, -0.158, 0.174), (0.024, 0.030, 0.024)),
            blob("eye", EYES[int(s > 0)], (0.011, 0.011, 0.011), segs=16, rings=10),
            blob("ear", (s * 0.026, -0.098, 0.276), (0.021, 0.008, 0.060), (-16.0, s * 12.0, s * -6.0)),
        ]
        parts += tube("hind_foot", [(s * 0.052, 0.085, 0.020), (s * 0.052, 0.040, 0.014), (s * 0.052, -0.020, 0.012)],
                      [0.017, 0.016, 0.012])
        parts += tube("fore_leg", [(s * 0.030, -0.080, 0.090), (s * 0.029, -0.088, 0.045), (s * 0.029, -0.094, 0.012),
                                   (s * 0.029, -0.112, 0.008)], [0.018, 0.013, 0.010, 0.009])
    for ob in parts:
        ob.select_set(True)
    bpy.context.view_layer.objects.active = parts[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    ob = bpy.context.active_object
    ob.name = "Rabbit"
    # one skin over it all: fused by a voxel remesh, smoothed, and thinned to what a game wants
    rm = ob.modifiers.new("remesh", "REMESH")
    rm.mode = "VOXEL"
    rm.voxel_size = 0.0028
    sm = ob.modifiers.new("smooth", "CORRECTIVE_SMOOTH")
    sm.iterations = 6
    sm.smooth_type = "LENGTH_WEIGHTED"
    sm.use_only_smooth = True
    dc = ob.modifiers.new("decimate", "DECIMATE")
    dc.ratio = 0.12
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    bpy.ops.object.shade_smooth()
    return ob


# ====================================================================== the skeleton
# (name, head, tail, parent), in the sitting pose
BONES = [
    ("Root_M", (0.0, 0.085, 0.095), (0.0, 0.040, 0.105), None),
    ("Spine1_M", (0.0, 0.040, 0.105), (0.0, -0.010, 0.112), "Root_M"),
    ("Spine2_M", (0.0, -0.010, 0.112), (0.0, -0.055, 0.120), "Spine1_M"),
    ("Chest_M", (0.0, -0.055, 0.120), (0.0, -0.092, 0.138), "Spine2_M"),
    ("Neck_M", (0.0, -0.092, 0.138), (0.0, -0.118, 0.180), "Chest_M"),
    ("Head_M", (0.0, -0.118, 0.180), (0.0, -0.200, 0.176), "Neck_M"),
    ("Tail0_M", (0.0, 0.145, 0.108), (0.0, 0.190, 0.122), "Root_M"),
]
for _s, _n in ((1.0, "L"), (-1.0, "R")):
    # (Blender's convention: L is +X. The rabbit looks along -Y, so its own left is +X.)
    x = _s
    BONES += [
        ("Ear_" + _n, (x * 0.020, -0.108, 0.218), (x * 0.026, -0.098, 0.268), "Head_M"),
        ("Ear1_" + _n, (x * 0.026, -0.098, 0.268), (x * 0.034, -0.084, 0.334), "Ear_" + _n),
        ("backHip_" + _n, (x * 0.052, 0.072, 0.098), (x * 0.054, 0.012, 0.052), "Root_M"),
        ("backKnee_" + _n, (x * 0.054, 0.012, 0.052), (x * 0.054, 0.082, 0.022), "backHip_" + _n),
        ("backAnkle_" + _n, (x * 0.054, 0.082, 0.022), (x * 0.054, -0.024, 0.012), "backKnee_" + _n),
        ("frontHip_" + _n, (x * 0.030, -0.075, 0.105), (x * 0.029, -0.088, 0.048), "Chest_M"),
        ("frontKnee_" + _n, (x * 0.029, -0.088, 0.048), (x * 0.029, -0.094, 0.012), "frontHip_" + _n),
        ("frontAnkle_" + _n, (x * 0.029, -0.094, 0.012), (x * 0.029, -0.118, 0.008), "frontKnee_" + _n),
    ]


def skeleton(mesh):
    arm = bpy.data.armatures.new("RabbitRig")
    rig = bpy.data.objects.new("RabbitRig", arm)
    bpy.context.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    made = {}
    for name, h, t, parent in BONES:
        b = arm.edit_bones.new(name)
        b.head, b.tail = Vector(h), Vector(t)
        b.roll = 0.0
        if parent:
            b.parent = made[parent]
            b.use_connect = (Vector(h) - made[parent].tail).length < 1e-6
        made[name] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    # the skin follows the bones by Blender's own heat weights, then the eyes go wholly with the head
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    rig.select_set(True)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    head = mesh.vertex_groups["Head_M"]
    others = [g for g in mesh.vertex_groups if g.name != "Head_M"]
    for v in mesh.data.vertices:
        if any((v.co - Vector(e)).length < 0.014 for e in EYES) or (v.co - Vector(NOSE)).length < 0.03:
            head.add([v.index], 1.0, "REPLACE")
            for g in others:
                g.remove([v.index])
    # at most four bones to a vertex (the game's shader takes four), the weights summing to one
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.select_all(action="DESELECT")
    mesh.select_set(True)
    bpy.ops.object.vertex_group_limit_total(group_select_mode="ALL", limit=4)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode="ALL", lock_active=False)
    return rig


# ====================================================================== the coat
def coat(mesh):
    """Paint the coat with nodes (grey-brown fur, darker along the back, cream underneath, a white scut,
    pale inside the ears and dark at their tips, dark eyes and a pink nose) and bake it into a picture."""
    bpy.context.view_layer.objects.active = mesh
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.004)
    bpy.ops.object.mode_set(mode="OBJECT")
    img = bpy.data.images.new("rabbit_coat", TEX, TEX)
    mat = bpy.data.materials.new("Coat")
    mat.use_nodes = True
    nt = mat.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    N = nt.nodes.new
    L = nt.links.new
    out = N("ShaderNodeOutputMaterial")
    emit = N("ShaderNodeEmission")
    L(emit.outputs[0], out.inputs["Surface"])
    tc = N("ShaderNodeTexCoord")
    geo = N("ShaderNodeNewGeometry")
    sep = N("ShaderNodeSeparateXYZ")
    L(tc.outputs["Object"], sep.inputs[0])
    nsep = N("ShaderNodeSeparateXYZ")
    L(geo.outputs["Normal"], nsep.inputs[0])

    def mix(a, b, fac):
        m = N("ShaderNodeMix")
        m.data_type = "RGBA"
        L(fac, m.inputs["Factor"])
        if isinstance(a, tuple):
            m.inputs["A"].default_value = a + (1.0,)
        else:
            L(a, m.inputs["A"])
        if isinstance(b, tuple):
            m.inputs["B"].default_value = b + (1.0,)
        else:
            L(b, m.inputs["B"])
        return m.outputs["Result"]

    def ramp(src, a, b):
        """0 below a, 1 above b (smoothly)."""
        mr = N("ShaderNodeMapRange")
        mr.interpolation_type = "SMOOTHSTEP"
        L(src, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = a
        mr.inputs["From Max"].default_value = b
        return mr.outputs["Result"]

    def near(point, r0, r1):
        """1 within r0 of a point, 0 beyond r1."""
        d = N("ShaderNodeVectorMath")
        d.operation = "DISTANCE"
        L(tc.outputs["Object"], d.inputs[0])
        d.inputs[1].default_value = point
        return ramp(d.outputs["Value"], r1, r0)

    def math_(op, a, b):
        m = N("ShaderNodeMath")
        m.operation = op
        for i, v in enumerate((a, b)):
            if isinstance(v, float):
                m.inputs[i].default_value = v
            else:
                L(v, m.inputs[i])
        return m.outputs[0]

    # fur: fine streaks and broad mottling of two browns
    fine = N("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 420.0
    fine.inputs["Detail"].default_value = 4.0
    L(tc.outputs["Object"], fine.inputs["Vector"])
    broad = N("ShaderNodeTexNoise")
    broad.inputs["Scale"].default_value = 18.0
    L(tc.outputs["Object"], broad.inputs["Vector"])
    fur = mix((0.40, 0.31, 0.22), (0.55, 0.46, 0.35), ramp(fine.outputs["Fac"], 0.30, 0.70))
    fur = mix(fur, (0.47, 0.41, 0.34), math_("MULTIPLY", ramp(broad.outputs["Fac"], 0.40, 0.70), 0.30))
    # darker along the back, the agouti line
    back = math_("MULTIPLY", ramp(nsep.outputs["Z"], 0.55, 0.95), 0.35)
    col = mix(fur, (0.22, 0.17, 0.12), back)
    # cream underneath, on the chest's front and inside the hind legs; white under the scut
    under = ramp(nsep.outputs["Z"], -0.05, -0.55)
    chest = math_("MULTIPLY", near((0.0, -0.11, 0.10), 0.02, 0.05), 1.0)
    cream = math_("MAXIMUM", under, chest)
    col = mix(col, (0.86, 0.82, 0.74), cream)
    col = mix(col, (0.93, 0.92, 0.88), near((0.0, 0.180, 0.110), 0.012, 0.030))
    # a pale ring round the eye
    for e in EYES:
        col = mix(col, (0.70, 0.62, 0.52), near(e, 0.012, 0.017))
    # the ears: pale pink inside (facing forward), dark at the tips
    ear_zone = ramp(sep.outputs["Z"], 0.225, 0.245)
    inside = math_("MULTIPLY", ear_zone, ramp(nsep.outputs["Y"], -0.2, -0.7))
    col = mix(col, (0.78, 0.60, 0.55), math_("MULTIPLY", inside, 0.85))
    col = mix(col, (0.16, 0.12, 0.10), ramp(sep.outputs["Z"], 0.292, 0.318))
    # eyes, nose
    for e in EYES:
        col = mix(col, (0.035, 0.025, 0.02), near(e, 0.0105, 0.0125))
    col = mix(col, (0.55, 0.36, 0.34), near(NOSE, 0.006, 0.010))
    gamma = N("ShaderNodeGamma")                    # (the colours above are as seen; the bake wants light)
    gamma.inputs["Gamma"].default_value = 2.2
    L(col, gamma.inputs["Color"])
    L(gamma.outputs[0], emit.inputs["Color"])
    tex = N("ShaderNodeTexImage")
    tex.image = img
    nt.nodes.active = tex
    mesh.data.materials.clear()
    mesh.data.materials.append(mat)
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
    # what goes into the file: a plain material with the picture as its colour
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = N("ShaderNodeOutputMaterial")
    bsdf = N("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.9
    tex = N("ShaderNodeTexImage")
    tex.image = img
    L(tex.outputs["Color"], bsdf.inputs["Base Color"])
    L(bsdf.outputs[0], out.inputs["Surface"])
    return img


# ====================================================================== the hop
def hop(rig):
    """One hop. Frame 0 and the last are the sitting pose; in between: the push-off (the hind legs
    straighten and throw the body up and forward), the leap (stretched out, the fore legs reaching), the
    landing on the fore feet with the hind feet swinging forward past them, and the sitting down."""
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="POSE")
    pb = rig.pose.bones
    for b in pb:
        b.rotation_mode = "XYZ"
    act = bpy.data.actions.new("Hop")
    rig.animation_data_create()
    rig.animation_data.action = act
    # (degrees about each bone's own X. Hip: + swings the leg back. Hind knee: - straightens it. Ankle: + points
    # the toes down and back. Fore leg: - reaches forward.)
    keys = {
        0: {},
        3: {"Root_M": dict(loc=(0.0, 0.0, 0.020), rot=-16.0), "Spine1_M": 4.0, "Chest_M": 8.0, "Neck_M": -10.0,
            "backHip_L": 40.0, "backHip_R": 40.0, "backKnee_L": -55.0, "backKnee_R": -55.0,
            "backAnkle_L": 70.0, "backAnkle_R": 70.0, "frontHip_L": -30.0, "frontHip_R": -30.0,
            "Ear_L": -15.0, "Ear_R": -15.0, "Tail0_M": 20.0},
        6: {"Root_M": dict(loc=(0.0, 0.0, 0.070), rot=2.0), "Spine1_M": 6.0, "Spine2_M": 4.0, "Chest_M": 2.0,
            "Neck_M": -14.0, "backHip_L": 92.0, "backHip_R": 92.0, "backKnee_L": -45.0, "backKnee_R": -45.0,
            "backAnkle_L": 55.0, "backAnkle_R": 55.0, "frontHip_L": -62.0, "frontHip_R": -62.0,
            "frontKnee_L": 10.0, "frontKnee_R": 10.0, "Ear_L": -32.0, "Ear_R": -32.0, "Ear1_L": -10.0,
            "Ear1_R": -10.0, "Tail0_M": 10.0},
        9: {"Root_M": dict(loc=(0.0, 0.0, 0.030), rot=14.0), "Spine1_M": -4.0, "Chest_M": -6.0, "Neck_M": 8.0,
            "backHip_L": -28.0, "backHip_R": -28.0, "backKnee_L": 20.0, "backKnee_R": 20.0, "backAnkle_L": -10.0,
            "backAnkle_R": -10.0, "frontHip_L": -10.0, "frontHip_R": -10.0, "frontKnee_L": -22.0, "frontKnee_R": -22.0,
            "Ear_L": -20.0, "Ear_R": -20.0},
        HOP: {},
    }
    for f, pose in keys.items():
        for b in pb:
            v = pose.get(b.name, 0.0)
            loc = (0.0, 0.0, 0.0)
            if isinstance(v, dict):
                loc, v = v["loc"], v["rot"]
            b.location = loc_in_bone(b, loc)
            b.rotation_euler = Euler((math.radians(v), 0.0, 0.0), "XYZ")
            b.keyframe_insert("location", frame=f)
            b.keyframe_insert("rotation_euler", frame=f)
    bpy.ops.object.mode_set(mode="OBJECT")
    return act


def loc_in_bone(pbone, world):
    """A move given in the rig's (world) axes, as the bone's own location (its rest frame)."""
    m = pbone.bone.matrix_local.to_3x3()
    return m.inverted() @ Vector(world)


# ====================================================================== pictures
def previews(folder, rig):
    os.makedirs(folder, exist_ok=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 24
    sc.render.resolution_x, sc.render.resolution_y = 640, 420
    world = bpy.data.worlds.new("w")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.80, 0.85, 1.0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
    sc.world = world
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 3.5
    sun.rotation_euler = Euler((math.radians(40), 0.0, math.radians(-35)), "XYZ")
    sc.collection.objects.link(sun)
    bpy.ops.mesh.primitive_plane_add(size=2.0, location=(0.0, 0.0, 0.0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("ground")
    gm.use_nodes = True
    gm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.32, 0.40, 0.22, 1.0)
    ground.data.materials.append(gm)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.lens = 60
    sc.collection.objects.link(cam)
    sc.camera = cam
    for name, f, pos in (("side", 0, (1.05, -0.02, 0.20)), ("front", 0, (0.45, -0.85, 0.30)),
                         ("back", 0, (-0.45, 0.85, 0.32)), ("hop3", 3, (1.05, -0.02, 0.20)),
                         ("hop6", 6, (1.05, -0.02, 0.22)), ("hop9", 9, (1.05, -0.02, 0.20))):
        sc.frame_set(f)
        cam.location = pos
        d = Vector((0.0, -0.01, 0.15)) - Vector(pos)
        cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "rabbit_%s.png" % name)
        bpy.ops.render.render(write_still=True)
    sc.frame_set(0)
    bpy.data.objects.remove(ground)
    bpy.data.objects.remove(sun)
    bpy.data.objects.remove(cam)


# ====================================================================== export
def export(path):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in bpy.data.objects:
        if ob.name in ("Rabbit", "RabbitRig"):
            ob.select_set(True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_animations=True,
                              export_skins=True, export_yup=True, export_def_bones=False,
                              export_animation_mode="ACTIONS", export_force_sampling=True)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    clear()
    mesh = body()
    rig = skeleton(mesh)
    coat(mesh)
    hop(rig)
    if "--preview" in args:
        previews(args[args.index("--preview") + 1], rig)
    path = args[args.index("--out") + 1] if "--out" in args else OUT
    export(path)
    print("rabbit: %d vertices, %d triangles, %d joints -> %s" % (
        len(mesh.data.vertices), sum(len(p.vertices) - 2 for p in mesh.data.polygons), len(rig.data.bones), path))


if __name__ == "__main__":
    main()
