"""Look and feel of the interface: fonts, colours and small widget helpers."""
import os

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from panda3d.core import Filename, TextNode, TransparencyAttrib

PARCH = (0.93, 0.87, 0.72, 1.0)
PARCH_DIM = (0.72, 0.66, 0.54, 1.0)
GOLD = (0.86, 0.69, 0.33, 1.0)
INK = (0.055, 0.045, 0.035, 0.90)
INK_SOFT = (0.055, 0.045, 0.035, 0.62)
SLOT = (0.16, 0.13, 0.10, 0.92)
SLOT_HI = (0.30, 0.24, 0.16, 0.96)
EDGE = (0.50, 0.39, 0.20, 1.0)
RED = (0.72, 0.13, 0.10, 1.0)
GREEN = (0.36, 0.62, 0.22, 1.0)
GREY = (0.45, 0.43, 0.40, 1.0)

_FONT_DIRS = [os.path.join(os.environ.get("WINDIR", "C:\\Windows"), "Fonts"), "/usr/share/fonts/truetype",
              "/Library/Fonts"]
_TITLE_FONTS = ["OLDENGL.TTF", "pala.ttf", "georgiab.ttf", "timesbd.ttf"]
_TEXT_FONTS = ["pala.ttf", "BKANT.TTF", "GOUDOS.TTF", "georgia.ttf", "constan.ttf", "times.ttf",
               "dejavu/DejaVuSerif.ttf"]


def _find_font(loader, names):
    for d in _FONT_DIRS:
        for n in names:
            path = os.path.join(d, n)
            if os.path.isfile(path):
                path = os.path.realpath(path)          # the engine insists on the exact spelling
                try:
                    font = loader.loadFont(Filename.fromOsSpecific(path).getFullpath())
                except Exception:
                    font = None
                if font is not None and font.isValid():
                    font.setPixelsPerUnit(72)
                    font.setPageSize(1024, 1024)
                    return font
    return None


class Theme:
    def __init__(self, base):
        self.base = base
        self.text = _find_font(base.loader, _TEXT_FONTS)
        self.title = _find_font(base.loader, _TITLE_FONTS) or self.text

    # ------------------------------------------------------------------ widgets
    def label(self, parent, text="", pos=(0.0, 0.0), scale=0.05, color=PARCH, align="left", title=False,
              shadow=True, wrap=None, mayChange=True):
        al = {"left": TextNode.ALeft, "center": TextNode.ACenter, "right": TextNode.ARight}[align]
        kw = dict(text=text, pos=pos, scale=scale, fg=color, align=al, parent=parent, mayChange=mayChange)
        font = self.title if title else self.text
        if font is not None:
            kw["font"] = font
        if shadow:
            kw["shadow"] = (0.0, 0.0, 0.0, 0.85)
            kw["shadowOffset"] = (0.05, 0.05)
        if wrap:
            kw["wordwrap"] = wrap
        return OnscreenText(**kw)

    def panel(self, parent, size, pos=(0.0, 0.0), color=INK, edge=EDGE, border=0.006):
        """A dark plate with a thin bronze edge. size = (left, right, bottom, top)."""
        l, r, b, t = size
        root = DirectFrame(parent=parent, frameColor=(0, 0, 0, 0), frameSize=size, pos=(pos[0], 0, pos[1]))
        if edge is not None:
            DirectFrame(parent=root, frameColor=edge,
                        frameSize=(l - border, r + border, b - border, t + border))
        DirectFrame(parent=root, frameColor=color, frameSize=size)
        root.setTransparency(TransparencyAttrib.MAlpha)
        return root

    def button(self, parent, text, pos, command, width=0.62, scale=0.058, extra=None, height=None):
        h = height or scale * 1.75
        base = self.base

        def clicked(*args):
            snd = getattr(base, "sound", None)
            if snd is not None:
                snd.play("ui_click")
            command(*args)

        kw = dict(parent=parent, text=text, text_scale=scale, text_fg=PARCH, text_pos=(0.0, -scale * 0.30),
                  frameSize=(-width * 0.5, width * 0.5, -h * 0.5, h * 0.5),
                  frameColor=((0.14, 0.11, 0.08, 0.92), (0.34, 0.25, 0.13, 0.98), (0.26, 0.20, 0.12, 0.98),
                              (0.10, 0.09, 0.08, 0.6)),
                  relief=DGG.FLAT, pos=(pos[0], 0, pos[1]), command=clicked, pressEffect=0, rolloverSound=None,
                  clickSound=None, text_shadow=(0, 0, 0, 0.8))
        if self.text is not None:
            kw["text_font"] = self.text
        if extra is not None:
            kw["extraArgs"] = extra
        b = DirectButton(**kw)
        b.setTransparency(TransparencyAttrib.MAlpha)
        # a thin edge under the button
        DirectFrame(parent=b, frameColor=(EDGE[0], EDGE[1], EDGE[2], 0.75),
                    frameSize=(-width * 0.5, width * 0.5, -h * 0.5 - 0.004, -h * 0.5))
        return b

    def set_enabled(self, button, flag):
        button["state"] = DGG.NORMAL if flag else DGG.DISABLED
        button["text_fg"] = PARCH if flag else GREY
