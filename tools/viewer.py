"""A viewer for 3D models (.glb / .gltf, as Blender exports them): a gallery of a folder's models, each shown
as a small picture, and a view of one model that you turn with the mouse.

    python tools/viewer.py                    the gallery of the last folder you looked at (at first: models/)
    python tools/viewer.py FOLDER             the gallery of that folder
    python tools/viewer.py MODEL.glb          that model straight away (so it can be used to open .glb files)

Needs only panda3d and numpy (as the game does). Tkinter, where Python has it, gives the "Folder..." and
"Open..." buttons the system's own file dialogs; without it you go through the folders in the gallery itself.

In the gallery
    click a picture         view that model                 click a folder      go into it ("..": up)
    mouse wheel             scroll                          Folder... / Open...  choose a folder / a file
In the view
    left mouse drag         turn the model                  right or middle drag   move it
    mouse wheel             zoom                            F                      fit it in the window again
    Left / Right, PgUp/PgDn the previous / next model       W  wire frame    G  ground grid    B  back faces
    Esc / Tab / Backspace   back to the gallery             S  save a picture of the view"""
import base64
import json
import math
import os
import sys

import numpy as np
from panda3d.core import (AmbientLight, Camera, DirectionalLight, FrameBufferProperties, Geom, GeomNode,
                          GeomTriangles, GeomVertexArrayFormat, GeomVertexData, GeomVertexFormat, GraphicsOutput,
                          GraphicsPipe, LineSegs, NodePath, PerspectiveLens, PNMImage, StringStream, Texture,
                          TextNode, TransparencyAttrib, Vec3, WindowProperties, loadPrcFileData)

loadPrcFileData("", "window-title Model viewer\nwin-size 1280 800\nsync-video true\nframebuffer-multisample 1\n"
                    "multisamples 4\nnotify-level-glgsg error\naudio-library-name null")

from direct.gui.DirectGui import DGG, DirectButton, DirectFrame, DirectScrolledFrame  # noqa: E402
from direct.gui.OnscreenImage import OnscreenImage  # noqa: E402
from direct.gui.OnscreenText import OnscreenText  # noqa: E402
from direct.showbase.ShowBase import ShowBase  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_FOLDER = os.path.join(os.path.dirname(HERE), "models")
SETTINGS = os.path.join(os.path.expanduser("~"), ".model_viewer.json")
EXTS = (".glb", ".gltf")

BG = (0.17, 0.18, 0.20, 1.0)
PANEL = (0.11, 0.12, 0.13, 1.0)
TILE = (0.22, 0.23, 0.26, 1.0)
TILE_HOVER = (0.30, 0.32, 0.36, 1.0)
FOLDER = (0.30, 0.27, 0.18, 1.0)
TEXT = (0.92, 0.92, 0.90, 1.0)
DIM = (0.62, 0.63, 0.65, 1.0)
THUMB = 192            # pixels of a thumbnail as it is rendered
TILE_W = 172           # pixels of a tile in the gallery
TOP = 44               # the height of the bar at the top


# ====================================================================== reading glTF
_TYPES = {5120: np.int8, 5121: np.uint8, 5122: np.int16, 5123: np.uint16, 5125: np.uint32, 5126: np.float32}
_WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
_NORM = {5120: 127.0, 5121: 255.0, 5122: 32767.0, 5123: 65535.0}


def _read_gltf(path):
    """The JSON of a .glb or .gltf and its buffers (bytes)."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] == b"glTF":
        off, doc, bins = 12, None, []
        while off + 8 <= len(data):
            size = int.from_bytes(data[off:off + 4], "little")
            kind = data[off + 4:off + 8]
            body = data[off + 8:off + 8 + size]
            if kind == b"JSON":
                doc = json.loads(body)
            elif kind == b"BIN\x00":
                bins.append(body)
            off += 8 + size
    else:
        doc, bins = json.loads(data), []
    buffers = []
    for i, b in enumerate(doc.get("buffers", [])):
        uri = b.get("uri")
        if uri is None:
            buffers.append(bins[0] if bins else b"")
        elif uri.startswith("data:"):
            buffers.append(base64.b64decode(uri.split(",", 1)[1]))
        else:
            with open(os.path.join(os.path.dirname(path), uri), "rb") as f:
                buffers.append(f.read())
    return doc, buffers


def _view_bytes(doc, buffers, index):
    v = doc["bufferViews"][index]
    start = v.get("byteOffset", 0)
    return buffers[v["buffer"]][start:start + v["byteLength"]], v.get("byteStride", 0)


def _accessor(doc, buffers, index):
    a = doc["accessors"][index]
    dtype = np.dtype(_TYPES[a["componentType"]]).newbyteorder("<")
    width = _WIDTH[a["type"]]
    count = a["count"]
    if "bufferView" not in a:
        out = np.zeros((count, width), dtype)
    else:
        raw, stride = _view_bytes(doc, buffers, a["bufferView"])
        off = a.get("byteOffset", 0)
        item = dtype.itemsize * width
        if stride and stride != item:
            rows = np.frombuffer(raw, np.uint8, count=stride * (count - 1) + item, offset=off)
            rows = np.lib.stride_tricks.as_strided(rows, (count, item), (stride, 1))
            out = np.frombuffer(rows.tobytes(), dtype).reshape(count, width)
        else:
            out = np.frombuffer(raw, dtype, count=count * width, offset=off).reshape(count, width)
    if a.get("normalized") and a["componentType"] in _NORM:
        out = np.maximum(out.astype(np.float32) / _NORM[a["componentType"]], -1.0)
    return out


def _node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], np.float64).reshape(4, 4).T
    x, y, z, w = node.get("rotation", (0.0, 0.0, 0.0, 1.0))
    r = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                  [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                  [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
    m = np.eye(4)
    m[:3, :3] = r * np.array(node.get("scale", (1.0, 1.0, 1.0)))
    m[:3, 3] = node.get("translation", (0.0, 0.0, 0.0))
    return m


def _texture(doc, buffers, folder, index, cache):
    if index in cache:
        return cache[index]
    tex = None
    try:
        src = doc["images"][doc["textures"][index]["source"]]
        if "bufferView" in src:
            data = _view_bytes(doc, buffers, src["bufferView"])[0]
        elif src.get("uri", "").startswith("data:"):
            data = base64.b64decode(src["uri"].split(",", 1)[1])
        else:
            with open(os.path.join(folder, src["uri"]), "rb") as f:
                data = f.read()
        img = PNMImage()
        if img.read(StringStream(data)):
            tex = Texture("tex%d" % index)
            tex.load(img)
            tex.setMinfilter(Texture.FT_linear_mipmap_linear)
            tex.setAnisotropicDegree(4)
    except (KeyError, IndexError, OSError):
        tex = None
    cache[index] = tex
    return tex


_FORMAT = None


def _vertex_format():
    global _FORMAT
    if _FORMAT is None:
        a = GeomVertexArrayFormat()
        a.addColumn("vertex", 3, Geom.NT_float32, Geom.C_point)
        a.addColumn("normal", 3, Geom.NT_float32, Geom.C_normal)
        a.addColumn("color", 4, Geom.NT_float32, Geom.C_color)
        a.addColumn("texcoord", 2, Geom.NT_float32, Geom.C_texcoord)
        _FORMAT = GeomVertexFormat.registerFormat(GeomVertexFormat(a))
    return _FORMAT


def load_model(path):
    """A glTF file as a NodePath in Panda's axes (Z up), and how many triangles it has. Skinned meshes are
    shown as they were bound (their rest pose)."""
    doc, buffers = _read_gltf(path)
    folder = os.path.dirname(path)
    root = NodePath("model")
    texcache = {}
    tris = 0
    to_panda = np.array([[1, 0, 0, 0], [0, 0, -1, 0], [0, 1, 0, 0], [0, 0, 0, 1]], np.float64)  # Y up -> Z up
    scene = doc.get("scenes", [{}])[doc.get("scene", 0)] if doc.get("scenes") else None
    roots = scene.get("nodes", []) if scene else range(len(doc.get("nodes", [])))
    stack = [(i, to_panda) for i in roots]
    while stack:
        i, parent = stack.pop()
        node = doc["nodes"][i]
        world = parent @ _node_matrix(node)
        for c in node.get("children", []):
            stack.append((c, world))
        if "mesh" not in node:
            continue
        m = to_panda if "skin" in node else world        # (a skinned mesh's vertices are in the scene already)
        nm = np.linalg.inv(m[:3, :3]).T
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4 or "POSITION" not in prim.get("attributes", {}):
                continue
            at = prim["attributes"]
            pos = _accessor(doc, buffers, at["POSITION"]).astype(np.float64)
            n = len(pos)
            idx = (_accessor(doc, buffers, prim["indices"]).reshape(-1).astype(np.uint32) if "indices" in prim
                   else np.arange(n, dtype=np.uint32))
            pos = pos @ m[:3, :3].T + m[:3, 3]
            if "NORMAL" in at:
                nrm = _accessor(doc, buffers, at["NORMAL"]).astype(np.float64) @ nm.T
                nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-9)
            else:                                        # flat normals, made per triangle
                tri = idx.reshape(-1, 3)
                pos = pos[tri.reshape(-1)]
                fn = np.cross(pos[1::3] - pos[0::3], pos[2::3] - pos[0::3])
                fn /= np.maximum(np.linalg.norm(fn, axis=1, keepdims=True), 1e-9)
                nrm = np.repeat(fn, 3, axis=0)
                idx = np.arange(len(pos), dtype=np.uint32)
                n = len(pos)
                at = {}
            col = np.ones((n, 4), np.float32)
            if "COLOR_0" in at:
                c = _accessor(doc, buffers, at["COLOR_0"]).astype(np.float32)
                col[:, :c.shape[1]] = c
            mat = doc["materials"][prim["material"]] if "material" in prim and doc.get("materials") else {}
            pbr = mat.get("pbrMetallicRoughness", {})
            col *= np.array(pbr.get("baseColorFactor", (1.0, 1.0, 1.0, 1.0)), np.float32)
            col[:, :3] = np.clip(col[:, :3], 0.0, 1.0) ** (1.0 / 2.2)     # linear (as glTF keeps it) -> screen
            col[:, 3] = 1.0                                               # (the game keeps other things in alpha)
            uv = (_accessor(doc, buffers, at["TEXCOORD_0"]).astype(np.float32) if "TEXCOORD_0" in at
                  else np.zeros((n, 2), np.float32))
            uv = np.stack([uv[:, 0], 1.0 - uv[:, 1]], axis=1)
            data = np.concatenate([pos.astype(np.float32), nrm.astype(np.float32), col, uv], axis=1)
            vd = GeomVertexData("v", _vertex_format(), Geom.UH_static)
            vd.uncleanSetNumRows(n)
            memoryview(vd.modifyArray(0)).cast("B")[:] = np.ascontiguousarray(data, np.float32).tobytes()
            gt = GeomTriangles(Geom.UH_static)
            gt.setIndexType(Geom.NT_uint32)
            gt.modifyVertices().uncleanSetNumRows(len(idx))
            memoryview(gt.modifyVertices()).cast("B")[:] = np.ascontiguousarray(idx, np.uint32).tobytes()
            geom = Geom(vd)
            geom.addPrimitive(gt)
            gn = GeomNode(mat.get("name", "mesh"))
            gn.addGeom(geom)
            np_ = root.attachNewNode(gn)
            tinfo = pbr.get("baseColorTexture")
            if tinfo is not None:
                tex = _texture(doc, buffers, folder, tinfo["index"], texcache)
                if tex is not None:
                    np_.setTexture(tex)
            if mat.get("alphaMode") == "BLEND":
                np_.setTransparency(TransparencyAttrib.MAlpha)
            tris += len(idx) // 3
    return root, tris


# ====================================================================== the viewer
class Viewer(ShowBase):
    def __init__(self, start):
        ShowBase.__init__(self)
        self.disableMouse()
        self.setBackgroundColor(*BG)
        self.settings = self._load_settings()
        self.folder = None
        self.files = []                 # the models of the folder
        self.current = None             # the index of the model in view
        self.thumbs = {}                # path -> Texture
        self.queue = []                 # thumbnails still to make
        self.tiles = []
        self.mode = "gallery"
        self.model = None
        self.size = (0, 0)
        try:
            import tkinter  # noqa: F401
            self.has_tk = True
        except ImportError:
            self.has_tk = False

        # the scene: the model, lights that go with the camera, and a grid on the ground
        self.scene = self.render.attachNewNode("scene")
        self.scene.setShaderAuto()
        self._lights(self.scene, self.camera)
        self.grid = self.scene.attachNewNode("grid")
        self.show_grid = True
        self.wire = False
        self.twosided = True
        self.yaw, self.pitch, self.dist = 35.0, -20.0, 3.0
        self.target = Vec3(0, 0, 0)
        self.drag = None
        self.camLens.setNearFar(0.01, 1000.0)
        self.camLens.setFov(40.0)

        self._make_thumb_buffer()
        self._make_ui()
        self.accept("window-event", self._on_window)
        self.accept("wheel_up", self._wheel, [1])
        self.accept("wheel_down", self._wheel, [-1])
        for key, fn in (("mouse1", lambda: self._press("turn")), ("mouse3", lambda: self._press("move")),
                        ("mouse2", lambda: self._press("move")), ("mouse1-up", self._release),
                        ("mouse3-up", self._release), ("mouse2-up", self._release),
                        ("escape", self.show_gallery), ("tab", self.show_gallery), ("backspace", self.show_gallery),
                        ("arrow_left", lambda: self.step(-1)), ("arrow_right", lambda: self.step(1)),
                        ("page_up", lambda: self.step(-1)), ("page_down", lambda: self.step(1)),
                        ("f", self.fit), ("w", self.toggle_wire), ("g", self.toggle_grid), ("b", self.toggle_sides),
                        ("s", self.save_picture)):
            self.accept(key, fn)
        self.taskMgr.add(self._update, "update")
        self.taskMgr.add(self._thumb_task, "thumbs")

        if start and os.path.isfile(start):
            self.open_folder(os.path.dirname(os.path.abspath(start)), show=False)
            self.view_file(os.path.abspath(start))
        else:
            folder = start if start and os.path.isdir(start) else self.settings.get("folder", DEFAULT_FOLDER)
            if not os.path.isdir(folder):
                folder = DEFAULT_FOLDER if os.path.isdir(DEFAULT_FOLDER) else os.getcwd()
            self.open_folder(folder)

    # ------------------------------------------------------------------ settings
    @staticmethod
    def _load_settings():
        try:
            with open(SETTINGS) as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def _save_settings(self):
        try:
            with open(SETTINGS, "w") as f:
                json.dump(self.settings, f)
        except OSError:
            pass

    # ------------------------------------------------------------------ scene
    @staticmethod
    def _lights(scene, cam):
        amb = AmbientLight("ambient")
        amb.setColor((0.42, 0.42, 0.45, 1))
        scene.setLight(scene.attachNewNode(amb))
        for name, colour, hpr in (("key", (0.85, 0.82, 0.76, 1), (-35, -40, 0)),
                                  ("fill", (0.28, 0.30, 0.36, 1), (60, -10, 0)),
                                  ("rim", (0.30, 0.30, 0.30, 1), (170, -30, 0))):
            d = DirectionalLight(name)
            d.setColor(colour)
            n = cam.attachNewNode(d)
            n.setHpr(*hpr)
            scene.setLight(n)

    def _make_grid(self, radius, z):
        self.grid.removeNode()
        step = 10 ** math.floor(math.log10(max(radius, 1e-3) * 0.5))
        n = int(math.ceil(radius * 1.6 / step))
        ls = LineSegs()
        ls.setThickness(1.0)
        for i in range(-n, n + 1):
            ls.setColor(0.42, 0.44, 0.48, 1) if i == 0 else ls.setColor(0.27, 0.28, 0.31, 1)
            ls.moveTo(i * step, -n * step, z)
            ls.drawTo(i * step, n * step, z)
            ls.moveTo(-n * step, i * step, z)
            ls.drawTo(n * step, i * step, z)
        self.grid = self.scene.attachNewNode(ls.create())
        self.grid.setLightOff()
        self.grid.setShaderOff()
        if not self.show_grid or self.mode != "view":
            self.grid.hide()

    def _camera(self):
        h, p = math.radians(self.yaw), math.radians(self.pitch)
        off = Vec3(math.sin(h) * math.cos(p), -math.cos(h) * math.cos(p), -math.sin(p)) * self.dist
        self.camera.setPos(self.target + off)
        self.camera.lookAt(self.target)

    def fit(self):
        if self.model is None:
            return
        lo, hi = self.model.getTightBounds() or (Vec3(-1), Vec3(1))
        self.target = (lo + hi) * 0.5
        r = max((hi - lo).length() * 0.5, 1e-3)
        self.dist = r / math.sin(math.radians(self.camLens.getFov()[1] * 0.5)) * 1.05
        self.yaw, self.pitch = 35.0, -20.0
        self._camera()

    # ------------------------------------------------------------------ the mouse
    def _over_gui(self):
        return self.mouseWatcherNode.hasMouse() and self.mouseWatcherNode.getOverRegion() is not None

    def _press(self, kind):
        if self.mode != "view" or not self.mouseWatcherNode.hasMouse() or self._over_gui():
            return
        m = self.mouseWatcherNode.getMouse()
        self.drag = (kind, m.x, m.y)

    def _release(self):
        self.drag = None

    def _wheel(self, d):
        if self.mode == "gallery":
            bar = self.gallery.verticalScroll
            span = max(1.0, self.canvas_h - self.size[1] + TOP)
            bar["value"] = min(1.0, max(0.0, bar["value"] - d * 120.0 / span))
        elif not self._over_gui():
            self.dist *= 0.88 if d > 0 else 1 / 0.88
            self._camera()

    def _update(self, task):
        if self.drag and self.mouseWatcherNode.hasMouse():
            kind, x0, y0 = self.drag
            m = self.mouseWatcherNode.getMouse()
            dx, dy = m.x - x0, m.y - y0
            if kind == "turn":
                self.yaw -= dx * 180.0
                self.pitch = max(-89.0, min(89.0, self.pitch - dy * 120.0))
            else:
                q = self.camera.getQuat(self.render)
                k = self.dist * math.tan(math.radians(self.camLens.getFov()[1] * 0.5))
                self.target -= q.getRight() * dx * k * self.getAspectRatio() + q.getUp() * dy * k
            self.drag = (kind, m.x, m.y)
            self._camera()
        return task.cont

    # ------------------------------------------------------------------ thumbnails
    def _make_thumb_buffer(self):
        fbp = FrameBufferProperties()
        fbp.setRgbColor(True)
        fbp.setRgbaBits(8, 8, 8, 8)
        fbp.setDepthBits(24)
        fbp.setMultisamples(4)
        wp = WindowProperties.size(THUMB, THUMB)
        self.tbuf = self.graphicsEngine.makeOutput(self.pipe, "thumbs", -10, fbp, wp, GraphicsPipe.BF_refuse_window,
                                                   self.win.getGsg(), self.win)
        self.ttex = Texture()
        self.tbuf.addRenderTexture(self.ttex, GraphicsOutput.RTM_copy_ram)
        self.tbuf.setClearColor(TILE)
        self.troot = NodePath("thumb_scene")
        self.troot.setShaderAuto()
        lens = PerspectiveLens()
        lens.setFov(32.0)
        lens.setNearFar(0.01, 1000.0)
        cn = Camera("thumb_cam")
        cn.setLens(lens)
        self.tcam = self.troot.attachNewNode(cn)
        self.tbuf.makeDisplayRegion().setCamera(self.tcam)
        self._lights(self.troot, self.tcam)
        self.tbuf.setActive(False)
        self.tpending = None            # (path, model, frames waited): drawn, then copied from the buffer

    def _thumb_task(self, task):
        if self.tpending is not None:
            path, node, frames = self.tpending
            if frames < 2:                      # (drawn in the frame after it is set up, in RAM the one after)
                self.tpending = (path, node, frames + 1)
                return task.cont
            tex = Texture(os.path.basename(path))
            if self.ttex.hasRamImage():
                tex.setup2dTexture(THUMB, THUMB, self.ttex.getComponentType(), self.ttex.getFormat())
                tex.setRamImage(bytes(memoryview(self.ttex.getRamImage())))      # (a copy: the buffer is reused)
                tex.setMinfilter(Texture.FT_linear)
                self.thumbs[path] = tex
                self._show_thumb(path)
            node.removeNode()
            self.tpending = None
            self.tbuf.setActive(False)
        while self.queue and self.tpending is None:
            path = self.queue.pop(0)
            if path in self.thumbs:
                continue
            try:
                node, _tris = load_model(path)
            except Exception as e:      # a file that is not a model, or that this reader cannot read
                print("cannot read %s: %s" % (path, e))
                self.thumbs[path] = None
                continue
            node.reparentTo(self.troot)
            node.setTwoSided(True)
            lo, hi = node.getTightBounds() or (Vec3(-1), Vec3(1))
            c = (lo + hi) * 0.5
            r = max((hi - lo).length() * 0.5, 1e-3)
            d = r / math.sin(math.radians(16.0)) * 1.02
            h, p = math.radians(35.0), math.radians(-20.0)
            self.tcam.setPos(c + Vec3(math.sin(h) * math.cos(p), -math.cos(h) * math.cos(p), -math.sin(p)) * d)
            self.tcam.lookAt(c)
            self.tbuf.setActive(True)
            self.tpending = (path, node, 0)
        return task.cont

    def _show_thumb(self, path):
        for tile, p in self.tiles:
            if p == path and self.thumbs.get(path) is not None:
                img = OnscreenImage(self.thumbs[path], parent=tile, pos=(TILE_W * 0.5, 0, -TILE_W * 0.5 + 2),
                                    scale=(TILE_W * 0.5 - 8, 1, TILE_W * 0.5 - 8))
                img.setTransparency(TransparencyAttrib.MAlpha)

    # ------------------------------------------------------------------ the screens
    def _make_ui(self):
        w, h = self.win.getXSize(), self.win.getYSize()
        self.size = (w, h)
        self.bar = DirectFrame(parent=self.pixel2d, frameColor=PANEL, frameSize=(0, w, -TOP, 0))
        self.title = OnscreenText(parent=self.bar, text="", pos=(12, -28), scale=17, fg=TEXT, align=TextNode.ALeft,
                                  mayChange=True)
        self.buttons = {}
        x = w - 8
        for key, label, fn in (("open", "Open...", self.choose_file), ("folder", "Folder...", self.choose_folder),
                               ("next", "Next  >", lambda: self.step(1)), ("prev", "<  Prev", lambda: self.step(-1)),
                               ("back", "Gallery", self.show_gallery)):
            bw = 96
            x -= bw + 6
            self.buttons[key] = DirectButton(parent=self.bar, text=label, text_scale=15, text_fg=TEXT,
                                             text_pos=(bw * 0.5, -23), frameSize=(0, bw, -32, 0), pos=(x, 0, -6),
                                             frameColor=(TILE, TILE_HOVER, TILE_HOVER, TILE), relief=DGG.FLAT,
                                             command=fn)
        self.help = OnscreenText(parent=self.pixel2d, text="", pos=(12, -h + 14), scale=14, fg=DIM,
                                 align=TextNode.ALeft, mayChange=True)
        self.gallery = DirectScrolledFrame(parent=self.pixel2d, frameColor=BG, frameSize=(0, w, -(h - TOP), 0),
                                           canvasSize=(0, w - 16, -(h - TOP), 0), pos=(0, 0, -TOP),
                                           scrollBarWidth=14, manageScrollBars=True, autoHideScrollBars=True,
                                           horizontalScroll_frameSize=(0, 0, 0, 0))
        self.gallery.verticalScroll["frameColor"] = PANEL
        self.gallery.verticalScroll.thumb["frameColor"] = TILE_HOVER
        self.canvas_h = h - TOP

    def _on_window(self, win):
        if win is not self.win:
            return
        size = (self.win.getXSize(), self.win.getYSize())
        if size == self.size or 0 in size:
            return
        for b in self.buttons.values():
            b.destroy()
        self.bar.destroy()
        self.help.destroy()
        self.gallery.destroy()
        self._make_ui()
        self._fill_gallery()
        self._set_mode(self.mode)

    def _set_mode(self, mode):
        self.mode = mode
        gallery = mode == "gallery"
        self.gallery.show() if gallery else self.gallery.hide()
        for k in ("next", "prev", "back"):
            self.buttons[k].hide() if gallery else self.buttons[k].show()
        if self.model is not None:
            self.model.show() if not gallery else self.model.hide()
        if self.show_grid and not gallery:
            self.grid.show()
        else:
            self.grid.hide()
        tk = "" if self.has_tk else "   (no tkinter: choose folders in the gallery)"
        if gallery:
            self.title.setText(self.folder or "")
            self.help.setText("Click a model to view it, a folder to go into it.  Mouse wheel: scroll." + tk)
        else:
            self.help.setText("Left drag: turn   Right/middle drag: move   Wheel: zoom   F: fit   W: wire   G: grid"
                              "   B: back faces   S: save picture   Left/Right: prev/next   Esc: gallery")

    def show_gallery(self):
        self._set_mode("gallery")

    def open_folder(self, folder, show=True):
        self.folder = os.path.abspath(folder)
        self.settings["folder"] = self.folder
        self._save_settings()
        try:
            names = sorted(os.listdir(self.folder), key=str.lower)
        except OSError:
            names = []
        self.subfolders = [n for n in names if os.path.isdir(os.path.join(self.folder, n)) and not n.startswith(".")]
        self.files = [os.path.join(self.folder, n) for n in names if n.lower().endswith(EXTS)]
        self._fill_gallery()
        if show:
            self._set_mode("gallery")

    def _fill_gallery(self):
        for tile, _p in self.tiles:
            tile.destroy()
        self.tiles = []
        w = self.size[0] - 16
        cols = max(1, (w - 12) // (TILE_W + 12))
        gap = (w - cols * TILE_W) / (cols + 1)
        entries = [("..", os.path.dirname(self.folder))] if os.path.dirname(self.folder) != self.folder else []
        entries += [(n, os.path.join(self.folder, n)) for n in self.subfolders]
        entries += [(None, p) for p in self.files]
        canvas = self.gallery.getCanvas()
        th = TILE_W + 26
        for i, (folder_name, path) in enumerate(entries):
            r, c = divmod(i, cols)
            x, y = gap + c * (TILE_W + gap), 12 + r * (th + 12)
            is_folder = folder_name is not None
            name = folder_name if is_folder else os.path.splitext(os.path.basename(path))[0]
            if len(name) > 22:
                name = name[:20] + "..."
            fn = (lambda p=path: self.open_folder(p)) if is_folder else (lambda p=path: self.view_file(p))
            tile = DirectButton(parent=canvas, frameSize=(0, TILE_W, -th, 0), pos=(x, 0, -y), relief=DGG.FLAT,
                                frameColor=((FOLDER if is_folder else TILE), TILE_HOVER, TILE_HOVER, TILE),
                                text=name, text_scale=14, text_fg=TEXT, text_pos=(TILE_W * 0.5, -th + 9),
                                command=fn, pressEffect=False)
            if is_folder:
                OnscreenText(parent=tile, text="[ %s ]" % ("up" if folder_name == ".." else "folder"),
                             pos=(TILE_W * 0.5, -TILE_W * 0.5), scale=16, fg=DIM)
            self.tiles.append((tile, None if is_folder else path))
        rows = (len(entries) + cols - 1) // cols
        self.canvas_h = max(self.size[1] - TOP, 12 + rows * (th + 12))
        self.gallery["canvasSize"] = (0, w, -self.canvas_h, 0)
        self.gallery.verticalScroll["value"] = 0.0
        self.queue = [p for p in self.files if p not in self.thumbs]
        for p in self.files:
            if p in self.thumbs:
                self._show_thumb(p)
        self.title.setText(self.folder)

    def view_file(self, path):
        try:
            node, tris = load_model(path)
        except Exception as e:
            self.title.setText("Cannot read %s: %s" % (os.path.basename(path), e))
            return
        if self.model is not None:
            self.model.removeNode()
        self.model = node
        node.reparentTo(self.scene)
        node.setTwoSided(self.twosided)
        if self.wire:
            node.setRenderModeWireframe()
        self.current = self.files.index(path) if path in self.files else None
        lo, hi = node.getTightBounds() or (Vec3(-1), Vec3(1))
        size = hi - lo
        self._make_grid(max(size.x, size.y, size.z) * 0.5 + 1e-3, lo.z)
        n = "" if self.current is None else "   (%d of %d)" % (self.current + 1, len(self.files))
        self.title.setText("%s   -   %d triangles   -   %.2f x %.2f x %.2f m%s" % (
            os.path.basename(path), tris, size.x, size.y, size.z, n))
        self.fit()
        self._set_mode("view")
        self.title.setText(self.title.getText())

    def step(self, d):
        if self.mode != "view" or not self.files:
            return
        i = 0 if self.current is None else (self.current + d) % len(self.files)
        self.view_file(self.files[i])

    # ------------------------------------------------------------------ toggles
    def toggle_wire(self):
        self.wire = not self.wire
        if self.model is not None:
            self.model.setRenderModeWireframe() if self.wire else self.model.setRenderModeFilled()

    def toggle_grid(self):
        self.show_grid = not self.show_grid
        self._set_mode(self.mode)
        if self.mode == "view" and self.current is not None:
            pass

    def toggle_sides(self):
        self.twosided = not self.twosided
        if self.model is not None:
            self.model.setTwoSided(self.twosided)

    def save_picture(self):
        if self.mode != "view" or self.model is None:
            return
        name = os.path.splitext(os.path.basename(self.files[self.current]))[0] if self.current is not None else "view"
        out = os.path.join(os.path.expanduser("~"), "%s_view.png" % name)
        self.bar.hide()
        self.help.hide()
        self.graphicsEngine.renderFrame()
        self.graphicsEngine.renderFrame()
        self.win.saveScreenshot(out)
        self.bar.show()
        self.help.show()
        self.help.setText("Saved " + out)

    # ------------------------------------------------------------------ dialogs
    def _tk(self):
        import tkinter
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        return root

    def choose_folder(self):
        if not self.has_tk:
            self.help.setText("Tkinter is missing from this Python: go through the folders in the gallery instead "
                              "(the 'up' tile goes up a folder), or start with:  python tools/viewer.py FOLDER")
            self.show_gallery()
            return
        from tkinter import filedialog
        root = self._tk()
        folder = filedialog.askdirectory(initialdir=self.folder, title="Choose a folder of models")
        root.destroy()
        if folder:
            self.open_folder(folder)

    def choose_file(self):
        if not self.has_tk:
            self.choose_folder()
            return
        from tkinter import filedialog
        root = self._tk()
        path = filedialog.askopenfilename(initialdir=self.folder, title="Open a model",
                                          filetypes=(("glTF models", "*.glb *.gltf"), ("All files", "*.*")))
        root.destroy()
        if path:
            path = os.path.abspath(path)
            if os.path.dirname(path) != self.folder:
                self.open_folder(os.path.dirname(path), show=False)
            self.view_file(path)


def main():
    start = sys.argv[1] if len(sys.argv) > 1 else None
    Viewer(start).run()


if __name__ == "__main__":
    main()
