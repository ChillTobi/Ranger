"""Rendering set-up: window configuration, the scene roots, cameras and global shader inputs."""
import math
import os

from panda3d.core import (AntialiasAttrib, BitMask32, Camera, Filename, FrameBufferProperties, LMatrix4f,
                          LVecBase3f, LVecBase4f, NodePath, PerspectiveLens, PNMImage, SamplerState, Shader,
                          Texture, loadPrcFileData)

from . import config as cfg
from .shaders import BONE_COUNT, ShaderLib
from .shadows import ShadowMap

_BLIT_VS = """#version 330
uniform mat4 p3d_ModelViewProjectionMatrix;
in vec4 p3d_Vertex;
in vec2 p3d_MultiTexCoord0;
out vec2 v_uv;
void main() {
    v_uv = p3d_MultiTexCoord0;
    gl_Position = p3d_ModelViewProjectionMatrix * p3d_Vertex;
}
"""
_BLIT_FS = """#version 330
uniform sampler2D u_scene;
in vec2 v_uv;
out vec4 frag_color;
void main() {
    frag_color = vec4(texture(u_scene, v_uv).rgb, 1.0);
}
"""

NEAR = 0.09
FAR = 1600.0
VIEWMODEL_FOV = 50.0        # vertical, fixed so the hands look the same at any setting


def screen_size():
    """Width and height of the screen in pixels, or None if that cannot be found out."""
    try:
        from panda3d.core import GraphicsPipeSelection
        pipe = GraphicsPipeSelection.getGlobalPtr().makeDefaultPipe()
        w, h = pipe.getDisplayWidth(), pipe.getDisplayHeight()
        if w > 0 and h > 0:
            return w, h
    except Exception:
        pass
    return None


def configure(settings, offscreen=False, size=None, audio=None):
    """Engine configuration; must run before the ShowBase is created.
    Without a window there is no sound either, unless audio says otherwise."""
    w, h = size or settings["window_size"]
    if audio is None:
        audio = not offscreen
    if settings["fullscreen"] and not offscreen and size is None:
        # full screen means the screen as it is: asking for the window's size instead makes the
        # screen switch to another mode, which many screens show stretched or squeezed
        w, h = screen_size() or (w, h)
    lines = [
        "window-title Ranger",
        "win-size %d %d" % (int(w), int(h)),
        # the window itself is not multisampled: the scene is drawn into its own render target
        # with exactly the requested number of samples (drivers hand a window far more than asked)
        "framebuffer-multisample 0",
        "multisamples 0",
        "sync-video %d" % (1 if settings["vsync"] else 0),
        "audio-library-name %s" % ("p3openal_audio" if audio else "null"),
        "audio-preload-threshold 6000000",     # the loops are kept in memory, not read from disk bit by bit
        "texture-anisotropic-degree 4",
        "show-frame-rate-meter 0",
        "textures-power-2 none",
        "garbage-collect-states-rate 0.5",
        "notify-level-glgsg warning",
        "vfs-case-sensitive 0",
    ]
    if offscreen:
        lines.append("window-type offscreen")
    elif settings["fullscreen"]:
        lines.append("fullscreen 1")
    loadPrcFileData("ranger", "\n".join(lines))


class Gfx:
    """Owns everything every renderable shares."""

    def __init__(self, base, settings):
        self.base = base
        self.settings = settings
        self.render = base.render
        self.shaders = ShaderLib()
        self.vm_root = NodePath("viewmodel_root")
        self.tex = None
        self.sky = None
        self.fov = float(settings["fov"])
        self.fov_offset = 0.0
        self._batch = None                  # inputs gathered during a frame, see begin_frame()

        base.disableMouse()
        base.setBackgroundColor(0.5, 0.62, 0.8, 1.0)
        self.render.setAntialias(AntialiasAttrib.MMultisample)
        self.vm_root.setAntialias(AntialiasAttrib.MMultisample)
        base.cam.node().setCameraMask(BitMask32(cfg.MASK_MAIN))

        # the first person arms get their own scene, camera and depth range
        self.vm_lens = PerspectiveLens()
        self.vm_lens.setNearFar(0.02, 12.0)
        cam = Camera("viewmodel_cam", self.vm_lens)
        self.vm_cam = self.vm_root.attachNewNode(cam)
        target = self._scene_target() or base.win
        dr = target.makeDisplayRegion()
        dr.setSort(5)
        dr.setClearDepthActive(True)
        dr.setCamera(self.vm_cam)
        self.vm_region = dr

        # defaults for inputs every world shader declares
        self.set_input("u_clip", LVecBase4f(0.0, 0.0, 0.0, 1.0))
        self.set_input("u_cam_pos", LVecBase3f(0.0, 0.0, 0.0))
        self.set_input("u_plight_pos", LVecBase4f(0.0, 0.0, -1000.0, 1.0))
        self.set_input("u_plight_color", LVecBase3f(0.0, 0.0, 0.0))
        self.set_input("u_plight2_pos", LVecBase4f(0.0, 0.0, -1000.0, 1.0))
        self.set_input("u_plight2_color", LVecBase3f(0.0, 0.0, 0.0))
        self.set_input("u_plight3_pos", LVecBase4f(0.0, 0.0, -1000.0, 1.0))
        self.set_input("u_plight3_color", LVecBase3f(0.0, 0.0, 0.0))
        self.set_input("u_cave_a", LVecBase4f(0.0, 0.0, -5000.0, 1.0))
        self.set_input("u_cave_b", LVecBase4f(0.0, 0.0, -5010.0, 1.0))
        self.set_input("u_grass", LVecBase4f(40.0, 55.0, 0.9, 0.0))
        self.bare_spots([])
        from panda3d.core import PTA_LVecBase4f
        self.no_wounds = PTA_LVecBase4f()           # a body without a wound (see Creature.wound)
        for _ in range(4):
            self.no_wounds.pushBack(LVecBase4f(0.0, 0.0, 0.0, 0.0))
        self.set_input("u_wound", self.no_wounds)
        self.set_input("u_terrain", LVecBase4f(1.0 / cfg.WORLD_SIZE, 0.0, 0.0, 0.0))
        self.set_input("u_mine_a", LVecBase4f(0.0, 0.0, -1000.0, 1.0))
        self.set_input("u_mine_b", LVecBase4f(1.0, 0.0, -1000.0, 1.0))
        self.shadow = ShadowMap(self)
        self.apply_lens()
        base.accept("aspectRatioChanged", self.apply_lens)

    def _scene_target(self):
        """Draw the 3D scene into an offscreen target with the chosen anti-aliasing and show the
        result on the window. Returns the target, or None if the driver refuses (then the scene
        is drawn straight to the window, without anti-aliasing)."""
        self.samples = max(0, int(os.environ.get("RANGER_MSAA", self.settings["antialias"])))
        self.scene_tex = None
        self.filters = None
        try:
            from direct.filter.FilterManager import FilterManager
            base = self.base
            fbp = FrameBufferProperties()
            fbp.setRgbColor(True)
            fbp.setRgbaBits(8, 8, 8, 8)
            fbp.setDepthBits(24)
            if self.samples > 1:
                fbp.setMultisamples(self.samples)
            mgr = FilterManager(base.win, base.cam)
            tex = Texture("scene")
            tex.setWrapU(SamplerState.WMClamp)
            tex.setWrapV(SamplerState.WMClamp)
            tex.setMinfilter(SamplerState.FTLinear)
            tex.setMagfilter(SamplerState.FTLinear)
            quad = mgr.renderSceneInto(colortex=tex, fbprops=fbp)
            if quad is None:
                return None
            quad.setColorOff()
            quad.setShader(Shader.make(Shader.SL_GLSL, _BLIT_VS, _BLIT_FS))
            quad.setShaderInput("u_scene", tex)
            self.filters = mgr
            self.scene_tex = tex
            self.scene_quad = quad
            return mgr.buffers[-1]
        except Exception as exc:
            print("[gfx] no offscreen scene target (%r); drawing straight to the window" % (exc,))
            return None

    # ------------------------------------------------------------------ inputs
    def bare_spots(self, spots):
        """Places where no grass stands: [(x, y, radius)], four at the most (fire places)."""
        from panda3d.core import PTA_LVecBase4f
        pta = PTA_LVecBase4f()
        for k in range(4):
            x, y, r = spots[k] if k < len(spots) else (1e6, 1e6, 0.01)
            pta.pushBack(LVecBase4f(x, y, r, 0.0))
        self.set_input("u_bare", pta)

    def set_input(self, name, value):
        """An input every shader can read. Inside a frame it is only noted and set at the end."""
        if self._batch is not None:
            self._batch[name] = value
        else:
            self.render.setShaderInput(name, value)
            self.vm_root.setShaderInput(name, value)

    def begin_frame(self):
        """From here until update() has run, inputs are gathered and then set in one go. With day
        and night some thirty of them change in every frame; set one by one, each makes the engine
        build a new state for the whole scene."""
        self._batch = {}

    def _flush(self):
        batch, self._batch = self._batch, None
        if batch:
            self.render.setShaderInputs(**batch)
            self.vm_root.setShaderInputs(**batch)

    def load_textures(self, tex):
        self.tex = tex
        self.set_input("u_noise_tex", tex.noise)

    # ------------------------------------------------------------------ cameras
    def apply_lens(self):
        base = self.base
        aspect = base.getAspectRatio()
        lens = base.camLens
        # the setting is the horizontal field of view of a 16:9 screen
        hfov = self.fov + self.fov_offset
        vfov = 2.0 * math.degrees(math.atan(math.tan(math.radians(hfov) * 0.5) * 9.0 / 16.0))
        lens.setNearFar(NEAR, FAR)
        lens.setAspectRatio(aspect)
        lens.setFov(2.0 * math.degrees(math.atan(math.tan(math.radians(vfov) * 0.5) * aspect)), vfov)
        self.vm_lens.setAspectRatio(aspect)
        self.vm_lens.setFov(2.0 * math.degrees(math.atan(math.tan(math.radians(VIEWMODEL_FOV) * 0.5) * aspect)),
                            VIEWMODEL_FOV)

    def set_fov(self, fov=None, offset=None):
        changed = False
        if fov is not None and fov != self.fov:
            self.fov = float(fov)
            changed = True
        if offset is not None and abs(offset - self.fov_offset) > 0.01:
            self.fov_offset = offset
            changed = True
        if changed:
            self.apply_lens()

    def apply_shadow_setting(self):
        self.shadow.set_size(cfg.SHADOW_SIZES[self.settings["shadows"]])

    def update(self, dt, focus):
        """Per frame: global inputs that follow the camera."""
        cam = self.base.camera
        pos = cam.getPos(self.render)
        self.set_input("u_cam_pos", LVecBase3f(pos))
        self.vm_root.setMat(cam.getMat(self.render))
        if self.sky is not None:
            self.sky.update(dt, pos)
            self.shadow.update(focus, self.sky.sun_dir)
        self._flush()

    # ------------------------------------------------------------------ tools
    def screenshot(self, path):
        img = PNMImage()
        if not self.base.win.getScreenshot(img):
            return False
        img.removeAlpha()
        return img.write(Filename.fromOsSpecific(path))


def identity_bones():
    from panda3d.core import PTA_LMatrix4f
    pta = PTA_LMatrix4f()
    for _ in range(BONE_COUNT):
        pta.pushBack(LMatrix4f.identMat())
    return pta
