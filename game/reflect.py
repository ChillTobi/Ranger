"""Mirror reflections on the lake: the scene above the water is drawn once more from a
camera mirrored below the surface, into a texture the water shader looks up."""
from panda3d.core import (BitMask32, BoundingVolume, CullFaceAttrib, LPlanef, LPoint3f, LVecBase4f, LVector3f,
                          NodePath, SamplerState)

from . import config as cfg

# The mirror image is small on purpose: the ripples blur it anyway, and the pass costs time by the
# pixel (at 1024 x 576 it took a quarter of the frame rate, at this size next to nothing).
SIZE = (512, 288)


class Reflection:
    def __init__(self, gfx, water):
        self.gfx = gfx
        self.water = water
        self.buffer = None
        self.cam = None
        self.active = False
        self.enabled = False
        self.plane = LPlanef(LVector3f(0, 0, 1), LPoint3f(0, 0, cfg.WATER_LEVEL))
        self.mirror = self.plane.getReflectionMat()
        self.apply_setting()

    def _create(self):
        base = self.gfx.base
        buf = base.win.makeTextureBuffer("lake_reflection", SIZE[0], SIZE[1])
        if buf is None:
            print("[reflection] could not create the buffer; the lake shows the sky only")
            return False
        buf.setSort(-30)
        buf.setClearColor((0.5, 0.62, 0.8, 1.0))
        tex = buf.getTexture()
        tex.setWrapU(SamplerState.WMClamp)
        tex.setWrapV(SamplerState.WMClamp)
        tex.setMinfilter(SamplerState.FTLinear)
        tex.setMagfilter(SamplerState.FTLinear)
        cam = base.makeCamera(buf, lens=base.camLens, scene=self.gfx.render, camName="reflection_cam")
        cam.reparentTo(self.gfx.render)
        cam.node().setCameraMask(BitMask32(cfg.MASK_REFLECT))
        cam.node().setLodCenter(base.camera)
        # everything below the surface is cut away; mirrored triangles wind the other way round
        st = NodePath("st")
        st.setShaderInput("u_clip", LVecBase4f(0.0, 0.0, 1.0, -(cfg.WATER_LEVEL - 0.04)), priority=100)
        st.setAttrib(CullFaceAttrib.makeReverse())
        cam.node().setInitialState(st.getState())
        self.buffer = buf
        self.cam = cam
        self.tex = tex
        self.water.setShaderInput("u_refl_tex", tex)
        return True

    def apply_setting(self):
        want = bool(self.gfx.settings["reflections"])
        if want and self.buffer is None:
            want = self._create()
        self.enabled = want
        if not want and self.buffer is not None:
            self.buffer.setActive(False)
            self.active = False
        self.water.setShaderInput("u_refl", LVecBase4f(1.0 if want else 0.0, 0.022, 0.0, 0.0))

    def update(self):
        """Mirror the camera; skip the extra pass while the lake is out of sight."""
        if not self.enabled:
            return
        base = self.gfx.base
        cam = base.camera
        render = self.gfx.render
        show = cam.getZ(render) > cfg.WATER_LEVEL + 0.02
        if show:
            bounds = base.camLens.makeBounds()
            bounds.xform(base.cam.getMat(render))
            show = bounds.contains(self.water.getBounds()) != BoundingVolume.IFNoIntersection
        if show != self.active:
            self.active = show
            self.buffer.setActive(show)
        if show:
            self.cam.setMat(cam.getMat(render) * self.mirror)
