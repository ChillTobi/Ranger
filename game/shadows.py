"""Sun shadow map: an orthographic depth pass that follows the player."""
import struct

from panda3d.core import (BitMask32, ColorWriteAttrib, FrameBufferProperties, GraphicsOutput, GraphicsPipe, LColor,
                          LMatrix4f, LPoint3f, LVecBase4f, NodePath, OrthographicLens, SamplerState,
                          Texture, WindowProperties)

from . import config as cfg

# map size -> edge length (m) of the square the shadow map covers
COVERAGE = {1024: 76.0, 2048: 104.0, 4096: 132.0}
LIGHT_DISTANCE = 240.0
DEPTH_RANGE = (20.0, 430.0)


class ShadowMap:
    def __init__(self, gfx):
        self.gfx = gfx
        self.size = 0
        self.buffer = None
        self.cam = None
        self.lens = None
        self.tex = None
        # a tiny dummy map keeps the sampler valid while shadows are off
        self.dummy = Texture("shadow_off")
        self.dummy.setup2dTexture(1, 1, Texture.TFloat, Texture.FDepthComponent)
        self.dummy.setRamImage(struct.pack("f", 1.0))
        self.dummy.setMinfilter(SamplerState.FTShadow)
        self.dummy.setMagfilter(SamplerState.FTShadow)
        self._disable_inputs()

    # ------------------------------------------------------------------ setup
    def _disable_inputs(self):
        g = self.gfx
        g.set_input("u_shadow_tex", self.dummy)
        g.set_input("u_shadow_mat", LMatrix4f.identMat())
        g.set_input("u_shadow_params", LVecBase4f(1.0, 0.0, 1.0, 2.0))
        g.set_input("u_shadow_bias", LVecBase4f(0.0, 0.0, 0.0, 0.0))

    def set_size(self, size):
        """Create, resize or (size 0) remove the shadow map."""
        if size == self.size:
            return
        self.destroy()
        self.size = size
        if not size:
            return
        base = self.gfx.base
        fbp = FrameBufferProperties()
        fbp.setDepthBits(24)
        wp = WindowProperties.size(size, size)
        buf = base.graphicsEngine.makeOutput(base.pipe, "sun_shadow", -20, fbp, wp,
                                             GraphicsPipe.BFRefuseWindow, base.win.getGsg(), base.win)
        if buf is None:
            print("[shadows] could not create the shadow buffer; shadows are off")
            self.size = 0
            return
        tex = Texture("sun_shadow")
        tex.setMinfilter(SamplerState.FTShadow)
        tex.setMagfilter(SamplerState.FTShadow)
        tex.setWrapU(SamplerState.WMBorderColor)
        tex.setWrapV(SamplerState.WMBorderColor)
        tex.setBorderColor(LColor(1, 1, 1, 1))
        buf.addRenderTexture(tex, GraphicsOutput.RTMBindOrCopy, GraphicsOutput.RTPDepth)
        lens = OrthographicLens()
        extent = COVERAGE.get(size, 100.0)
        lens.setFilmSize(extent, extent)
        lens.setNearFar(*DEPTH_RANGE)
        cam = base.makeCamera(buf, lens=lens, scene=self.gfx.render, camName="sun_shadow_cam")
        cam.reparentTo(self.gfx.render)
        cam.node().setCameraMask(BitMask32(cfg.MASK_SHADOW))
        cam.node().setLodCenter(base.camera)        # what is near enough to be drawn is near to the eye

        sh = self.gfx.shaders
        st = NodePath("st")
        st.setShader(sh.get("depth"), 100)
        st.setAttrib(ColorWriteAttrib.make(ColorWriteAttrib.COff))
        st.setDepthOffset(-2)
        cam.node().setInitialState(st.getState())
        cam.node().setTagStateKey("shadow")
        for tag, name, two_sided in (("skin", "depth_skinned", False), ("skin4", "depth_skinned4", False),
                                     ("foliage", "depth_foliage", True),
                                     ("trunk", "depth_trunk", False)):
            st = NodePath("st")
            st.setShader(sh.get(name), 100)
            st.setDepthOffset(-2)
            if two_sided:
                st.setTwoSided(True)
            cam.node().setTagState(tag, st.getState())

        self.buffer = buf
        self.cam = cam
        self.lens = lens
        self.tex = tex
        self.extent = extent
        self.texel = extent / size
        g = self.gfx
        g.set_input("u_shadow_tex", tex)
        fade_end = extent * 0.5 - 2.0
        g.set_input("u_shadow_params", LVecBase4f(1.0 / size, 1.0, fade_end - 14.0, fade_end))
        g.set_input("u_shadow_bias", LVecBase4f(self.texel * 1.6 + 0.01,
                                                0.03 / (DEPTH_RANGE[1] - DEPTH_RANGE[0]), 0.0, 0.0))

    def destroy(self):
        if self.buffer is not None:
            self.gfx.base.graphicsEngine.removeWindow(self.buffer)
            self.buffer = None
        if self.cam is not None:
            self.cam.removeNode()
            self.cam = None
        self.tex = None
        self.size = 0
        self._disable_inputs()

    # ------------------------------------------------------------------ per frame
    def update(self, focus, sun_dir):
        if self.cam is None:
            return
        cam = self.cam
        render = self.gfx.render
        f = LPoint3f(focus[0], focus[1], focus[2])
        cam.setPos(f + sun_dir * LIGHT_DISTANCE)
        cam.lookAt(f)
        # move in whole texels only, so the shadow edges do not shimmer
        q = cam.getQuat(render)
        right = q.getRight()
        up = q.getUp()
        t = self.texel
        fr = f.dot(right)
        fu = f.dot(up)
        f = f + right * (round(fr / t) * t - fr) + up * (round(fu / t) * t - fu)
        cam.setPos(f + sun_dir * LIGHT_DISTANCE)
        bias = LMatrix4f.scaleMat(0.5) * LMatrix4f.translateMat(0.5, 0.5, 0.5)
        mat = LMatrix4f(render.getMat(cam)) * LMatrix4f(self.lens.getProjectionMat()) * bias
        self.gfx.set_input("u_shadow_mat", mat)
