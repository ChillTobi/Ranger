"""Build three pieces of the ranger's war gear in Blender (pip install bpy):

    python tools/models/armour.py [--preview DIR]

- models/iron_helm.glb: an iron helmet of four plates riveted to a brow band and to four ribs that meet at
  the point, and a nasal guard down over the nose. The origin is the middle of its opening (where the head
  goes in), as for the hats; the face to +Y.
- models/plate_jerkin.glb: armour of dark boiled leather, laced in front, with a belt of straps; over each
  shoulder a pauldron of three overlapping iron lames on a leather cap. Standing as if worn, the bottom
  edge at z = 0, the front to +Y.
- models/greave_boots.glb: a pair of high leather boots, each with an iron shin guard (a ridge down its
  middle, rivets, two straps round the leg). Standing side by side, the soles at z = 0, the toes to +Y.

Metres, Z up, the wearer's left to -X."""
import math
import os
import sys

import bpy
import bmesh  # noqa: E402
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kit  # noqa: E402
from knife import noise  # noqa: E402

IRON = (0.46, 0.47, 0.50)
IRON_DARK = (0.30, 0.31, 0.33)
LEATHER = (0.30, 0.19, 0.11)
LEATHER_DARK = (0.19, 0.12, 0.07)
STRAP = (0.24, 0.15, 0.08)
BRASS = (0.70, 0.56, 0.26)


# ====================================================================== shapes
def colour(kind, base, p):
    if kind == "iron":
        k = 0.86 + 0.20 * noise(p, 240.0, 2.2)
        c = (base[0] * k, base[1] * k, base[2] * k)
        if noise(p, 70.0, 5.1) > 0.70:                  # a little rust where it is not kept polished
            c = (c[0] * 1.05 + 0.05, c[1] * 0.86, c[2] * 0.70)
        return c
    k = 0.84 + 0.24 * noise(p, 320.0, 1.3) + 0.05 * noise(p, 1500.0, 3.3)
    return (base[0] * k, base[1] * k, base[2] * k)


def make(name, verts, faces, kind, base, thick=0.0, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    if thick:
        m = ob.modifiers.new("solid", "SOLIDIFY")
        m.thickness = thick
        m.offset = 0.0
        bpy.ops.object.modifier_apply(modifier=m.name)
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        c = colour(kind, base, v.co)
        col.data[v.index].color = (min(c[0], 1.0), min(c[1], 1.0), min(c[2], 1.0), 1.0)
    bpy.ops.object.shade_smooth() if smooth else bpy.ops.object.shade_flat()
    return ob


def shell(rings, a0=0.0, a1=2.0 * math.pi, n=48, cap_top=None):
    """A surface of rings (z, rx, ry, y offset[, x offset]) round Z, from angle a0 to a1 (0 = +Y, towards +X).
    Closed round when the angles make a whole turn. cap_top: a point to close the last ring on."""
    whole = abs(a1 - a0 - 2.0 * math.pi) < 1e-6
    cols = n if whole else n + 1
    verts, faces = [], []
    for r in rings:
        z, rx, ry, yo = r[:4]
        xo = r[4] if len(r) > 4 else 0.0
        for i in range(cols):
            a = a0 + (a1 - a0) * i / n
            verts.append(Vector((xo + rx * math.sin(a), yo + ry * math.cos(a), z)))
    for k in range(len(rings) - 1):
        for i in range(n):
            j = (i + 1) % cols if whole else i + 1
            faces.append((k * cols + i, k * cols + j, (k + 1) * cols + j, (k + 1) * cols + i))
    if cap_top is not None:
        top = len(verts)
        verts.append(Vector(cap_top))
        last = (len(rings) - 1) * cols
        for i in range(n if whole else n):
            j = (i + 1) % cols if whole else i + 1
            faces.append((last + i, last + j, top))
    return verts, faces


def rivet(p, r=0.0045, base=BRASS):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=8, ring_count=5, radius=r, location=p)
    ob = bpy.context.active_object
    ob.scale = (1.0, 1.0, 1.0)
    me = ob.data
    col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    me.color_attributes.active_color = col
    for v in me.vertices:
        col.data[v.index].color = (base[0], base[1], base[2], 1.0)
    bpy.ops.object.shade_smooth()
    return ob


def band(path, normals, width, name, kind, base, thick):
    """A flat strip along a path of points, lying on the surface whose normals are given."""
    verts, faces = [], []
    for k, (p, nrm) in enumerate(zip(path, normals)):
        t = (path[min(k + 1, len(path) - 1)] - path[max(k - 1, 0)]).normalized()
        side = t.cross(nrm).normalized()
        verts += [p - side * (width * 0.5), p + side * (width * 0.5)]
    for k in range(len(path) - 1):
        faces.append((2 * k, 2 * k + 1, 2 * k + 3, 2 * k + 2))
    return make(name, verts, faces, kind, base, thick)


# ====================================================================== the helmet
HRX, HRY = 0.112, 0.126         # its opening


def helm_ring(t):
    """The bowl's rings: t 0 at the brow, 1 at the point; rather conical, the point a little forward."""
    z = 0.200 * (1.0 - (1.0 - t) ** 1.35) if t < 1.0 else 0.200
    s = (1.0 - t) ** 0.62 * (1.0 + 0.06 * math.sin(t * math.pi))
    return z, HRX * s, HRY * s, 0.010 * t


def build_helm():
    obs = []
    rings = [helm_ring(k / 14.0) for k in range(14)]
    v, f = shell(rings, n=56, cap_top=(0.0, 0.010, 0.204))
    obs.append(make("bowl", v, f, "iron", IRON, 0.003))
    # the brow band, standing proud of the bowl
    v, f = shell([(-0.004, HRX * 1.035, HRY * 1.035, 0.0), (0.034, HRX * 1.04, HRY * 1.04, 0.0)], n=56)
    obs.append(make("brow", v, f, "iron", IRON_DARK, 0.004))
    # four ribs from the band to the point, front, back and the sides
    for a in (0.0, 0.5 * math.pi, math.pi, 1.5 * math.pi):
        path, nrm = [], []
        for k in range(13):
            t = 0.17 + 0.80 * k / 12
            z, rx, ry, yo = helm_ring(t)
            p = Vector((rx * math.sin(a) * 1.02, yo + ry * math.cos(a) * 1.02, z))
            path.append(p)
            nrm.append(Vector((math.sin(a), math.cos(a), 0.8 * t)).normalized())
        obs.append(band(path, nrm, 0.020 * 1.0, "rib", "iron", IRON_DARK, 0.004))
        for t in (0.25, 0.55):
            z, rx, ry, yo = helm_ring(t)
            obs.append(rivet((rx * math.sin(a) * 1.05, yo + ry * math.cos(a) * 1.05, z), 0.0042, IRON_DARK))
    for k in range(16):                                   # rivets round the band
        a = 2.0 * math.pi * (k + 0.5) / 16
        obs.append(rivet((HRX * 1.06 * math.sin(a), HRY * 1.06 * math.cos(a), 0.015), 0.0040, IRON_DARK))
    # the nasal: down from the band over the nose, a little narrower at its end
    path = [Vector((0.0, HRY * 1.05 + 0.002 * k, 0.030 - 0.0125 * k)) for k in range(8)]
    obs.append(band(path, [Vector((0.0, 1.0, 0.0))] * 8, 0.024, "nasal", "iron", IRON_DARK, 0.005))
    obs.append(rivet((0.0, HRY * 1.08, 0.012), 0.0045, IRON_DARK))
    return kit._join(obs, "IronHelm")


# ====================================================================== the armour
def torso_ring(z):
    """The jerkin's cross-section at a height: wider over the chest, drawn in at the waist."""
    rx = 0.172 + 0.016 * math.sin(min(1.0, z / 0.40) * math.pi * 0.5) + (0.010 if z < 0.06 else 0.0)
    ry = 0.118 + 0.014 * math.sin(min(1.0, z / 0.36) * math.pi * 0.8)
    return rx, ry


def build_jerkin():
    obs = []
    rings = []
    for z in (0.0, 0.04, 0.10, 0.16, 0.22, 0.28, 0.34, 0.38):
        rx, ry = torso_ring(z)
        rings.append((z, rx, ry, 0.0))
    # over the shoulders to the neck
    rings += [(0.415, 0.180, 0.118, -0.004), (0.445, 0.150, 0.104, -0.008), (0.468, 0.110, 0.090, -0.010),
              (0.480, 0.082, 0.074, -0.010)]
    v, f = shell(rings, n=56)
    obs.append(make("body", v, f, "leather", LEATHER, 0.008))
    # the collar
    v, f = shell([(0.478, 0.084, 0.076, -0.010), (0.505, 0.080, 0.072, -0.012)], n=40)
    obs.append(make("collar", v, f, "leather", LEATHER_DARK, 0.006))
    # straps round the waist and a buckle
    for z in (0.07, 0.13):
        rx, ry = torso_ring(z)
        v, f = shell([(z - 0.011, rx + 0.006, ry + 0.006, 0.0), (z + 0.011, rx + 0.006, ry + 0.006, 0.0)], n=56)
        obs.append(make("strap", v, f, "leather", STRAP, 0.004))
        obs.append(rivet((0.0, ry + 0.012, z), 0.008, BRASS))
    # the lacing down the front
    for k in range(6):
        z = 0.20 + 0.038 * k
        rx, ry = torso_ring(z)
        for s in (-1.0, 1.0):
            obs.append(rivet((s * 0.016, ry + 0.006, z), 0.0035, BRASS))
        path = [Vector((-0.016, ry + 0.008, z)), Vector((0.0, ry + 0.009, z + 0.019)), Vector((0.016, ry + 0.008, z + 0.038))]
        obs.append(band(path, [Vector((0, 1, 0))] * 3, 0.004, "lace", "leather", LEATHER_DARK, 0.002))
    # the pauldrons: a dome over each shoulder, in three iron lames that overlap from the top down; on the
    # outside (over the arm) they reach far down, towards the neck only a little way
    for s in (-1.0, 1.0):
        centre = Vector((s * 0.172, -0.006, 0.392))
        R = Vector((0.080, 0.098, 0.082))

        def reach(psi):
            out = math.cos(psi)                         # 1 towards the arm, -1 towards the neck
            return math.radians(38.0 + 74.0 * (0.5 + 0.5 * out))

        def point(psi, phi, grow):
            d = Vector((s * math.cos(psi) * math.sin(phi), math.sin(psi) * math.sin(phi), math.cos(phi)))
            return centre + Vector((d.x * R.x, d.y * R.y, d.z * R.z)) * grow

        M, U = 40, 5
        for k in range(3):
            u0, u1 = max(0.0, k / 3.0 - 0.06), (k + 1) / 3.0 + 0.02
            grow = 1.0 + 0.045 * k                      # each lower lame lies over the edge of the one above
            verts, faces = [], []
            for j in range(U + 1):
                u = u0 + (u1 - u0) * j / U
                for i in range(M):
                    psi = 2.0 * math.pi * i / M
                    verts.append(point(psi, reach(psi) * u, grow))
            for j in range(U):
                for i in range(M):
                    i2 = (i + 1) % M
                    faces.append((j * M + i, j * M + i2, (j + 1) * M + i2, (j + 1) * M + i))
            obs.append(make("lame", verts, faces, "iron", IRON if k != 1 else IRON_DARK, 0.004))
            for psi in (-0.9, -0.45, 0.0, 0.45, 0.9):     # rivets along its lower edge, on the outer side
                obs.append(rivet(point(psi, reach(psi) * (u1 - 0.05), grow * 1.03), 0.0040, BRASS))
        # the leather lining showing under the lowest lame
        verts, faces = [], []
        for j in range(2):
            for i in range(M):
                psi = 2.0 * math.pi * i / M
                verts.append(point(psi, reach(psi) * (1.0 + 0.10 * j), 0.98))
        for i in range(M):
            i2 = (i + 1) % M
            faces.append((i, i2, M + i2, M + i))
        obs.append(make("lining", verts, faces, "leather", LEATHER_DARK, 0.004))
    return kit._join(obs, "PlateJerkin")


# ====================================================================== the boots
def build_greave_boots():
    obs = []
    for sx in (-0.075, 0.075):
        shaft = [(0.040, 0.050, 0.056, 0.012), (0.080, 0.048, 0.052, 0.004), (0.160, 0.047, 0.050, 0.0),
                 (0.260, 0.054, 0.056, 0.0), (0.320, 0.058, 0.060, 0.0), (0.335, 0.060, 0.062, 0.0)]
        v, f = shell([(z, rx, ry, yo, sx) for z, rx, ry, yo in shaft], n=32)
        obs.append(make("shaft", v, f, "leather", LEATHER, 0.006))
        # the foot: half a squashed egg forward from the heel, and the sole
        foot = [(0.000, 0.054, 0.120, 0.050), (0.030, 0.056, 0.122, 0.052), (0.060, 0.050, 0.110, 0.045),
                (0.085, 0.036, 0.075, 0.030), (0.095, 0.010, 0.030, 0.012)]
        v, f = shell([(z, rx, ry, yo, sx) for z, rx, ry, yo in foot], n=32, cap_top=(sx, 0.010, 0.096))
        obs.append(make("foot", v, f, "leather", LEATHER, 0.004))
        v, f = shell([(-0.006, 0.058, 0.126, 0.050, sx), (0.006, 0.058, 0.126, 0.050, sx)], n=32)
        obs.append(make("sole", v, f, "leather", LEATHER_DARK, 0.0))
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=1.0, depth=0.012, location=(sx, 0.050, 0.0))
        cap = bpy.context.active_object
        cap.scale = (0.058, 0.126, 1.0)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obs.append(cap)
        me = cap.data
        col = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = col
        for vv in me.vertices:
            col.data[vv.index].color = LEATHER_DARK + (1.0,)
        # the turned-down cuff
        v, f = shell([(0.300, 0.064, 0.066, 0.0, sx), (0.342, 0.066, 0.068, 0.0, sx)], n=32)
        obs.append(make("cuff", v, f, "leather", LEATHER_DARK, 0.005))
        # the shin guard: the front of the leg from the instep to below the knee, with a ridge
        rings = []
        for k in range(9):
            z = 0.085 + 0.205 * k / 8
            r = 0.060 + 0.006 * (z - 0.085) / 0.205
            rings.append((z, r, r + 0.004, 0.0, sx))
        v, f = shell(rings, a0=-1.15, a1=1.15, n=22)
        for i, p in enumerate(v):                       # the ridge down the middle
            a = math.atan2(p.x - sx, p.y)
            bump = 0.008 * max(0.0, 1.0 - abs(a) / 0.35)
            p.y += bump
        obs.append(make("greave", v, f, "iron", IRON, 0.004))
        for z in (0.12, 0.25):
            v, f = shell([(z - 0.010, 0.068, 0.072, 0.0, sx), (z + 0.010, 0.068, 0.072, 0.0, sx)], n=32)
            obs.append(make("strap", v, f, "leather", STRAP, 0.003))
            obs.append(rivet((sx + 0.066 * math.sin(1.3), 0.070 * math.cos(1.3), z), 0.006, BRASS))
        for z in (0.100, 0.280):
            for a in (-0.85, 0.85):
                obs.append(rivet((sx + 0.066 * math.sin(a), 0.070 * math.cos(a), z), 0.0038, IRON_DARK))
    return kit._join(obs, "GreaveBoots")


# ====================================================================== out
def preview(folder, ob, name, aim, dist):
    from mathutils import Euler
    from people import preview_material
    os.makedirs(folder, exist_ok=True)
    preview_material(ob)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.samples = 20
    sc.render.resolution_x, sc.render.resolution_y = 480, 420
    if sc.world is None:
        world = bpy.data.worlds.new("w")
        world.use_nodes = True
        world.node_tree.nodes["Background"].inputs[0].default_value = (0.25, 0.25, 0.27, 1.0)
        sc.world = world
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        sun.data.energy = 2.5
        sun.rotation_euler = Euler((math.radians(35), math.radians(20), math.radians(30)), "XYZ")
        sc.collection.objects.link(sun)
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        cam.data.lens = 50
        sc.collection.objects.link(cam)
        sc.camera = cam
    cam = sc.camera
    for o in bpy.data.objects:
        if o.type == "MESH":
            o.hide_render = o is not ob
    a = Vector(aim)
    for label, d in (("front", (0.45, 1.0, 0.35)), ("back", (-0.6, -0.9, 0.45))):
        pos = a + Vector(d).normalized() * dist
        cam.location = pos
        cam.rotation_euler = (a - pos).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = os.path.join(folder, "%s_%s.png" % (name, label))
        bpy.ops.render.render(write_still=True)


def export(ob, name):
    bpy.ops.object.select_all(action="DESELECT")
    ob.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40.0))
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)
    out = os.path.join(kit.ROOT, "models", name + ".glb")
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", use_selection=True, export_animations=False,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False)
    print("%s.glb: %d triangles" % (name, sum(len(p.vertices) - 2 for p in ob.data.polygons)))


def main():
    args = sys.argv[1:]
    kit.clear()
    parts = (("iron_helm", build_helm(), (0.0, 0.0, 0.08), 0.75),
             ("plate_jerkin", build_jerkin(), (0.0, 0.0, 0.25), 1.6),
             ("greave_boots", build_greave_boots(), (0.0, 0.03, 0.15), 1.1))
    for name, ob, aim, dist in parts:
        export(ob, name)
    if "--preview" in args:
        for name, ob, aim, dist in parts:
            preview(args[args.index("--preview") + 1], ob, name, aim, dist)


if __name__ == "__main__":
    main()
