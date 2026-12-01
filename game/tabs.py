"""The row of tabs over the pack, crafting, cooking, the quest book and the map: one click goes from
one of them to another without going back to the game first."""
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from panda3d.core import TransparencyAttrib

from .ui import EDGE, GOLD, PARCH

# (the state of the game the tab stands for, its name), from left to right
TABS = (("inventory", "Pack"), ("work", "Crafting"), ("craft", "Cooking"), ("quests", "Quests"), ("map", "Map"))
Y = 0.915                   # above the highest of the panels (the map's reaches 0.85)
WIDTH = 0.36
HEIGHT = 0.075
GAP = 0.02

IDLE = ((0.14, 0.11, 0.08, 0.92), (0.34, 0.25, 0.13, 0.98), (0.26, 0.20, 0.12, 0.98), (0.10, 0.09, 0.08, 0.6))
CHOSEN = ((0.36, 0.27, 0.13, 0.98),) * 4


class TabBar:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.root = game.aspect2d.attachNewNode("tabs")
        self.root.setBin("gui-popup", 10)           # (over the screens' own panels)
        n = len(TABS)
        x0 = -(n * WIDTH + (n - 1) * GAP) * 0.5 + WIDTH * 0.5
        self.buttons = {}
        for i, (state, name) in enumerate(TABS):
            kw = dict(parent=self.root, text=name, text_scale=0.042, text_fg=PARCH, text_pos=(0.0, -0.013),
                      frameSize=(-WIDTH * 0.5, WIDTH * 0.5, -HEIGHT * 0.5, HEIGHT * 0.5), frameColor=IDLE,
                      relief=DGG.FLAT, pos=(x0 + i * (WIDTH + GAP), 0, Y), command=self.clicked, extraArgs=[state],
                      pressEffect=0, rolloverSound=None, clickSound=None, text_shadow=(0, 0, 0, 0.8))
            if th.text is not None:
                kw["text_font"] = th.text
            b = DirectButton(**kw)
            b.setTransparency(TransparencyAttrib.MAlpha)
            DirectFrame(parent=b, frameColor=(EDGE[0], EDGE[1], EDGE[2], 0.75),
                        frameSize=(-WIDTH * 0.5, WIDTH * 0.5, -HEIGHT * 0.5 - 0.004, -HEIGHT * 0.5))
            self.buttons[state] = b
        self.root.hide()

    def show(self, current):
        """Show the tabs, the one of the screen that is open picked out."""
        for state, b in self.buttons.items():
            b["frameColor"] = CHOSEN if state == current else IDLE
            b["text_fg"] = GOLD if state == current else PARCH
        self.root.show()
        self._messages(False)

    def hide(self):
        self.root.hide()
        self._messages(True)

    def _messages(self, flag):
        """The messages in the top left corner would lie under the tabs: they wait while the tabs are
        shown (the screens stop the clock of the HUD, so none of them is missed)."""
        hud = getattr(self.game, "hud", None)
        if hud is None:
            return
        if flag:
            hud.corner_tl.show()
        else:
            hud.corner_tl.hide()

    def clicked(self, state):
        snd = getattr(self.game, "sound", None)
        if snd is not None:
            snd.play("ui_click")
        self.game.open_tab(state)
