"""What the ranger sees on top of the world: bars, crosshair, prompts and messages."""
import math

import numpy as np
from direct.gui.DirectGui import DirectFrame
from direct.gui.OnscreenImage import OnscreenImage
from panda3d.core import CardMaker, NodePath, TextNode, TransparencyAttrib

from . import config as cfg
from .icons import icon_look, icon_pose
from .inventory import QUICK
from .items import ITEMS, WEAPON_NAMES, WEAPON_ORDER, item_name
from .stats import MONOCULAR, SPEARS, STICKS, stick_left
from .mathutil import clamp, damp
from .sky import clock_text, time_name
from .texgen import make_texture
from .ui import EDGE, GOLD, PARCH, PARCH_DIM, RED

BAR_W = 0.56
BAR_H = 0.032
SHORT = {"fist": "Fists", "knife": "Knife", "axe": "Axe", "pick": "Pick", "bow": "Bow", "flare": "Flare", "striker": "Flint",
         "rod": "Rod", "pipe": "Pipe"}
# the row at the bottom of the picture: a small picture of each thing that has a key of its own: what
# goes in the hand, the arrows that go on the string, and what is in the belt pouch
HOT = 0.112                 # from one place of the row to the next
HOT_SIZE = 0.098
HOT_Y = 0.078
HOT_GAP = 0.035             # between the three groups
HOT_ITEM = {"knife": "knife", "axe": "axe", "pick": "pick", "bow": "bow", "crossbow": "crossbow", "flare": "flare", "striker": "firestriker", "rod": "rod",
            "pipe": "pipe", "spear": "javelin", "stone": "stone", "sling": "sling", "bomb": "bomb",
            "firebomb": "firebomb", "musket": "musket", "monocular": "monocular",
            "launcher": "launcher"}


def _disc_image(size=128):
    """A dark round plate with a bronze rim, for the compass."""
    c = (size - 1) * 0.5
    yy, xx = np.mgrid[0:size, 0:size]
    r = np.hypot(xx - c, yy - c) / c
    img = np.zeros((size, size, 4), dtype=np.float32)
    rim = np.clip((r - 0.88) / 0.03, 0.0, 1.0)
    for k in range(3):
        img[:, :, k] = 0.05 * (1.0 - rim) + EDGE[k] * rim
    img[:, :, 3] = np.clip((1.0 - r) / 0.03, 0.0, 1.0) * (0.62 + 0.38 * rim)
    return img


class _Bar:
    def __init__(self, theme, parent, x, z, color, title, width=BAR_W, height=BAR_H):
        self.width = width
        self.root = parent.attachNewNode("bar")
        self.root.setPos(x, 0, z)
        DirectFrame(parent=self.root, frameColor=(0.50, 0.39, 0.20, 0.9),
                    frameSize=(-0.005, width + 0.005, -0.005, height + 0.005))
        DirectFrame(parent=self.root, frameColor=(0.05, 0.04, 0.035, 0.85), frameSize=(0, width, 0, height))
        self.lag = DirectFrame(parent=self.root, frameColor=(0.9, 0.85, 0.7, 0.55), frameSize=(0, width, 0, height))
        # what is still to come (health from food that was eaten), paler than what is there
        self.more = DirectFrame(parent=self.root, frameColor=(color[0], color[1] + 0.25, color[2] + 0.18, 0.50),
                                frameSize=(0, width, 0, height))
        self.more.hide()
        self.fill = DirectFrame(parent=self.root, frameColor=color, frameSize=(0, width, 0, height))
        self.color = color
        self.root.setTransparency(TransparencyAttrib.MAlpha)
        self.title = theme.label(self.root, title, (0.0, height + 0.014), 0.034, PARCH_DIM)
        self.value = theme.label(self.root, "", (width, height + 0.014), 0.034, PARCH, "right")
        self.shown = -1.0
        self.lagged = 1.0
        self.flash = 0.0

    def set(self, frac, text, dt, coming=0.0):
        frac = clamp(frac, 0.0, 1.0)
        self.lagged = max(frac, self.lagged - dt * 0.45)
        self.lag.setScale(max(self.lagged, 0.0001), 1, 1)
        self.fill.setScale(max(frac, 0.0001), 1, 1)
        if coming > 0.001:
            self.more.show()
            self.more.setScale(clamp(frac + coming, 0.0001, 1.0), 1, 1)
        else:
            self.more.hide()
        if text != self.shown:
            self.shown = text
            self.value.setText(text)
        if self.flash > 0.0:
            self.flash = max(0.0, self.flash - dt * 2.5)
            k = self.flash
            c = self.color
            self.fill["frameColor"] = (c[0] + (1 - c[0]) * k, c[1] + (1 - c[1]) * k * 0.3, c[2], c[3])


class Hud:
    def __init__(self, game):
        self.game = game
        th = game.theme
        base = game
        self.root = base.aspect2d.attachNewNode("hud")
        self.corner_bl = base.a2dBottomLeft.attachNewNode("hud_bl")
        self.corner_br = base.a2dBottomRight.attachNewNode("hud_br")
        self.corner_tl = base.a2dTopLeft.attachNewNode("hud_tl")
        self.corner_tr = base.a2dTopRight.attachNewNode("hud_tr")
        self.bottom = base.a2dBottomCenter.attachNewNode("hud_b")
        self.top = base.a2dTopCenter.attachNewNode("hud_t")
        self.parts = [self.root, self.corner_bl, self.corner_br, self.corner_tl, self.corner_tr, self.bottom, self.top]

        # ---- full screen layers
        self.vignette = OnscreenImage(image=game.gfx.tex.vignette, parent=base.render2d, scale=1.0)
        self.vignette.setTransparency(TransparencyAttrib.MAlpha)
        self.vignette.setColor(0.55, 0.02, 0.02, 0.0)
        self.water = DirectFrame(parent=base.render2d, frameColor=(0.05, 0.25, 0.30, 0.0), frameSize=(-1, 1, -1, 1))
        self.water.setTransparency(TransparencyAttrib.MAlpha)
        self.fade = DirectFrame(parent=base.render2d, frameColor=(0, 0, 0, 0), frameSize=(-1, 1, -1, 1))
        self.fade.setTransparency(TransparencyAttrib.MAlpha)
        self.fade.setBin("fixed", 5)
        self.hurt_a = 0.0
        self.fade_a = 0.0
        self.fade_target = 0.0
        # (a layer over the whole picture costs time even when it is clear as glass: such a one is hidden)
        self.vignette_a = 0.0
        self.water_a = 0.0
        for layer in (self.vignette, self.water, self.fade):
            layer.hide()

        # ---- bars
        self.health = _Bar(th, self.corner_bl, 0.07, 0.135, (0.70, 0.13, 0.10, 0.95), "Health")
        self.stamina = _Bar(th, self.corner_bl, 0.07, 0.045, (0.38, 0.62, 0.20, 0.95), "Stamina")
        self.water_bar = _Bar(th, self.corner_bl, 0.07, 0.225, (0.25, 0.50, 0.72, 0.95), "Water", BAR_W, 0.018)
        # what ails the ranger (bleeding, poison) and what a good meal still gives him
        self.ails = th.label(self.corner_bl, "", (0.07, 0.345), 0.040, (0.92, 0.30, 0.24, 1.0))
        self.boons = th.label(self.corner_bl, "", (0.07, 0.300), 0.038, (0.62, 0.80, 0.42, 1.0))
        self.effects_shown = None
        # air in the lungs, shown while diving and until the breath is back
        self.breath = _Bar(th, self.bottom, -0.18, 0.415, (0.62, 0.82, 0.94, 0.95), "Breath", 0.36, 0.014)
        self.breath.root.hide()

        # ---- weapon
        self.weapon_name = th.label(self.corner_br, "", (-0.07, 0.115), 0.052, PARCH, "right")
        self.weapon_note = th.label(self.corner_br, "", (-0.07, 0.058), 0.040, PARCH_DIM, "right")
        # the row of things: what goes in the hands, then the arrows of the quiver, then the belt pouch.
        # Every place drawn by itself (a plate, a picture, four labels) made some fifty small draws and
        # cost four frames a second: so the plates are one mesh, and the pictures and all the writing
        # are baked into one mesh each, anew only when the row changes (_bake_row)
        self.slots = []
        nw = len(WEAPON_ORDER)
        n = nw + 1 + QUICK
        width = (n - 1) * HOT + 2 * HOT_GAP
        h = HOT_SIZE * 0.5
        self.row = self.bottom.attachNewNode("row")
        marks = self.row.attachNewNode("marks")
        plates = self.row.attachNewNode("plates")
        cm = CardMaker("plate")
        for i in range(n):
            x = i * HOT + (HOT_GAP if i >= nw else 0.0) + (HOT_GAP if i > nw else 0.0) - width * 0.5
            cm.setFrame(-h - 0.005, h + 0.005, -h - 0.005, h + 0.005)
            cm.setColor(*GOLD)
            mark = marks.attachNewNode(cm.generate())
            mark.setPos(x, 0, HOT_Y)
            mark.hide()
            cm.setFrame(-h, h, -h, h)
            cm.setColor(0.05, 0.04, 0.035, 0.62)
            plates.attachNewNode(cm.generate()).setPos(x, 0, HOT_Y)
            self.slots.append(dict(x=x, mark=mark, item=None, key="", count="", more="", name="", chosen=False))
        plates.setTransparency(TransparencyAttrib.MAlpha)
        plates.flattenStrong()
        self.row_icons = self.row.attachNewNode("icons")
        icon_look(game.gfx, self.row_icons)
        self.row_text = self.row.attachNewNode("text")
        self.row_text.setTransparency(TransparencyAttrib.MAlpha)
        self._row_drawn = [None, None]              # the pictures and the writing as they were baked last
        self._pen = TextNode("row_pen")
        if th.text is not None:
            self._pen.setFont(th.text)
        self._pen.setShadow(0.05, 0.05)
        self._pen.setShadowColor(0.0, 0.0, 0.0, 0.85)

        # ---- crosshair
        self.cross = self.root.attachNewNode("cross")
        self.dot = OnscreenImage(image=game.gfx.tex.dot, parent=self.cross, scale=0.0075)
        self.dot.setTransparency(TransparencyAttrib.MAlpha)
        self.dot.setColor(1, 1, 1, 0.85)
        self.ticks = []
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            size = (-0.011, 0.011, -0.0022, 0.0022) if dx else (-0.0022, 0.0022, -0.011, 0.011)
            f = DirectFrame(parent=self.cross, frameColor=(1, 1, 1, 0.75), frameSize=size)
            self.ticks.append((f, dx, dz))
        self.cross.setTransparency(TransparencyAttrib.MAlpha)
        self.marker = self.root.attachNewNode("marker")
        for r in (45.0, 135.0, 225.0, 315.0):
            p = self.marker.attachNewNode("m")
            p.setR(r)
            DirectFrame(parent=p, frameColor=(1, 1, 1, 1), frameSize=(0.020, 0.042, -0.003, 0.003))
        self.marker.setTransparency(TransparencyAttrib.MAlpha)
        self.marker.hide()
        self.marker_t = 0.0
        self.gap = 0.02

        # ---- prompt, messages, target, stealth
        self.prompt = th.label(self.bottom, "", (0.0, 0.30), 0.050, PARCH, "center")
        self.prompt_text = ""
        self.lines = []
        self.target_name = th.label(self.top, "", (0.0, -0.085), 0.044, PARCH, "center")
        self.target_bar = _Bar(th, self.top, -0.16, -0.125, (0.70, 0.13, 0.10, 0.95), "", 0.32, 0.016)
        self.target_bar.root.hide()
        self.target = None
        self.target_t = 0.0
        self.stealth = th.label(self.top, "", (0.0, -0.20), 0.040, PARCH_DIM, "center")
        self.stealth_bar = _Bar(th, self.top, -0.11, -0.235, (0.86, 0.69, 0.33, 0.95), "", 0.22, 0.010)
        self.stealth_bar.root.hide()
        self.spotted_t = 0.0
        # ---- compass, with the time of day under it
        self.compass = self.corner_tr.attachNewNode("compass")
        self.compass.setPos(-0.145, 0, -0.145)
        plate = OnscreenImage(image=make_texture("compass", _disc_image(), repeat=False), parent=self.compass,
                              scale=0.105)
        plate.setTransparency(TransparencyAttrib.MAlpha)
        self.dial = self.compass.attachNewNode("dial")      # turns so that the way the ranger faces is on top
        ticks = NodePath("ticks")                           # (all twelve in one piece: one thing to draw)
        for deg in range(0, 360, 30):
            long = deg % 90 == 0
            cm = CardMaker("tick")
            cm.setFrame(-0.0022, 0.0022, 0.074 if long else 0.080, 0.090)
            cm.setColor(*(GOLD if deg == 0 else PARCH_DIM))
            ticks.attachNewNode(cm.generate()).setR(deg)
        ticks.flattenStrong()
        ticks.reparentTo(self.dial)
        self.letters = []
        for name, deg in (("N", 0.0), ("E", 90.0), ("S", 180.0), ("W", 270.0)):
            holder = self.dial.attachNewNode("letter")
            a = math.radians(deg)
            holder.setPos(math.sin(a) * 0.052, 0, math.cos(a) * 0.052)
            th.label(holder, name, (0.0, -0.013), 0.040, GOLD if name == "N" else PARCH, "center")
            self.letters.append(holder)
        DirectFrame(parent=self.compass, frameColor=GOLD, frameSize=(-0.004, 0.004, 0.092, 0.122))     # the mark
        self.compass.setTransparency(TransparencyAttrib.MAlpha)
        self.heading = None
        self.clock = th.label(self.corner_tr, "", (-0.145, -0.305), 0.036, PARCH_DIM, "center")
        self.clock_t = 0.0
        self.fps = th.label(self.corner_tr, "", (-0.145, -0.352), 0.034, PARCH_DIM, "center")
        self.fps_t = 0.0
        self.big = th.label(self.root, "", (0.0, 0.42), 0.085, GOLD, "center", title=True)
        self.big_t = 0.0
        self.visible = True
        self.weapon_changed()

    # ------------------------------------------------------------------ visibility
    def set_scope(self, w):
        """The round view through the monocular: black round a circle, as strong as w (0 .. 1)."""
        if getattr(self, "_scope", None) is None:
            if w <= 0.0:
                return
            from panda3d.core import CardMaker, PNMImage, Texture
            n = 256
            img = PNMImage(n, n, 4)
            for y in range(n):
                for x in range(n):
                    r = math.hypot((x + 0.5) / n * 2.0 - 1.0, (y + 0.5) / n * 2.0 - 1.0)
                    a = min(1.0, max(0.0, (r - 0.80) / 0.14))
                    img.setXelA(x, y, 0.0, 0.0, 0.0, a)
            tex = Texture("scope")
            tex.load(img)
            root = self.game.aspect2d.attachNewNode("scope", -10)
            cm = CardMaker("scope_round")
            cm.setFrame(-1.0, 1.0, -1.0, 1.0)
            card = root.attachNewNode(cm.generate())
            card.setTexture(tex)
            for x0, x1 in ((-6.0, -0.999), (0.999, 6.0)):
                cm = CardMaker("scope_side")
                cm.setFrame(x0, x1, -1.5, 1.5)
                side = root.attachNewNode(cm.generate())
                side.setColor(0.0, 0.0, 0.0, 1.0)
            for z0, z1 in ((-1.5, -0.999), (0.999, 1.5)):
                cm = CardMaker("scope_side")
                cm.setFrame(-1.0, 1.0, z0, z1)
                side = root.attachNewNode(cm.generate())
                side.setColor(0.0, 0.0, 0.0, 1.0)
            root.setTransparency(TransparencyAttrib.MAlpha)
            self._scope = root
        if w <= 0.001:
            self._scope.hide()
        else:
            self._scope.show()
            self._scope.setAlphaScale(w)

    def show(self, flag=True):
        if flag == self.visible:
            return
        self.visible = flag
        for p in self.parts:
            if flag:
                p.show()
            else:
                p.hide()
        if not flag:
            self._layers(0.0, 0.0)

    def _layer(self, node, alpha):
        if alpha > 0.003:
            if node.isHidden():
                node.show()
        elif not node.isHidden():
            node.hide()

    def _layers(self, red, tint):
        """The red of a wound and the tint under water: set only when they change, drawn only when
        there is something of them to see."""
        if red != self.vignette_a:
            self.vignette_a = red
            self.vignette.setColor(0.55, 0.02, 0.02, red)
            self._layer(self.vignette, red)
        if tint != self.water_a:
            self.water_a = tint
            self.water["frameColor"] = (0.05, 0.25, 0.30, tint)
            self._layer(self.water, tint)

    def set_fade(self, alpha, instant=False):
        self.fade_target = alpha
        if instant:
            self.fade_a = alpha
            self.fade["frameColor"] = (0, 0, 0, alpha)
            self._layer(self.fade, alpha)

    # ------------------------------------------------------------------ events
    def message(self, text):
        th = self.game.theme
        for line in self.lines:
            if line[2] == text and line[1] > 2.5:
                line[1] = 4.5
                return
        node = th.label(self.corner_tl, text, (0.07, -0.12), 0.043, PARCH)
        self.lines.insert(0, [node, 4.5, text])
        while len(self.lines) > 6:
            old = self.lines.pop()
            old[0].destroy()

    def banner(self, text, seconds=3.0):
        self.big.setText(text)
        self.big_t = seconds

    def clear_messages(self):
        for line in self.lines:
            line[0].destroy()
        self.lines = []
        self.big.setText("")
        self.big_t = 0.0

    def hurt(self, damage, attacker=None):
        self.hurt_a = min(0.85, self.hurt_a + 0.25 + damage / 45.0)
        self.health.flash = 1.0

    def flash_stamina(self):
        self.stamina.flash = 1.0

    def hit_marker(self, kill=False):
        self.marker_t = 0.32 if kill else 0.2
        self.marker.show()
        self.marker.setColorScale((1.0, 0.25, 0.2, 1.0) if kill else (1, 1, 1, 1))

    def spotted(self):
        self.spotted_t = 2.2

    def set_target(self, creature):
        self.target = creature
        self.target_t = 3.5
        if creature is None:
            self.target_name.setText("")
            self.target_bar.root.hide()

    def set_prompt(self, text):
        if text != self.prompt_text:
            self.prompt_text = text
            self.prompt.setText("[%s]  %s" % (self.game.key_label("use"), text) if text else "")

    def keys_changed(self):
        """The key settings changed: write the new keys into the prompt and the weapon row."""
        text = self.prompt_text
        self.prompt_text = None
        self.set_prompt(text or "")
        self.weapon_changed()

    def _crossbow_note(self, p):
        n = p.inventory.quiver_count("bolt")
        txt = "%d bolt%s%s" % (n, "" if n == 1 else "s", "" if p.xbow_spanned else ("   (spanning)" if p.wstate == "span" else
                                                                                   "   (not spanned)"))
        if txt != self.weapon_note.getText():
            self.weapon_note.setText(txt)
            self.weapon_note["fg"] = RED if n == 0 and not p.xbow_spanned else PARCH_DIM

    def weapon_changed(self):
        p = getattr(self.game, "player", None)
        if p is None:
            return
        self.weapon_name.setText(WEAPON_NAMES[p.weapon])
        if p.weapon == "bow":
            n = p.arrows()
            kind = p.nocked()
            other = p.inventory.quiver_total() - n
            more = "   (other kinds: %d)" % other if other else ""
            self.weapon_note.setText("%d %s%s" % (n, item_name(kind, n).lower(), more))
            self.weapon_note["fg"] = RED if n == 0 else PARCH_DIM
        elif p.weapon == "crossbow":
            self._crossbow_note(p)
        elif p.weapon == "pipe":
            self.weapon_note.setText("left button: a draw")
            self.weapon_note["fg"] = PARCH_DIM
        elif p.weapon == "striker":
            self.weapon_note.setText("left: wood    right: your flare")
            self.weapon_note["fg"] = PARCH_DIM
        elif p.weapon in p.edge:
            word = p.edge_word(p.weapon)
            self.weapon_note.setText({"keen": "", "razor-sharp": "razor-sharp", "worn": "its edge is worn"}.get(word, "dull"))
            self.weapon_note["fg"] = RED if word == "dull" else PARCH_DIM
        elif p.weapon == "launcher":
            n = p.inventory.count("rocket")
            if p.launch_fuse >= 0.0:
                self.weapon_note.setText("the fuse burns!  left button: pinch it out")
                self.weapon_note["fg"] = RED
            else:
                self.weapon_note.setText("rockets %d    right button: light and aim" % n)
                self.weapon_note["fg"] = PARCH_DIM if n else RED
        elif p.weapon == "monocular":
            self.weapon_note.setText("left button: to the eye (%dx)" % MONOCULAR["zoom"])
            self.weapon_note["fg"] = PARCH_DIM
        elif p.weapon == "musket":
            inv = p.inventory
            powder, balls = inv.count("black_powder"), inv.count("bullet")
            state = "loaded" if p.musket_loaded else ("loading" if p.wstate == "load" else "not loaded")
            self.weapon_note.setText("%s    powder %d, bullets %d" % (state, powder, balls))
            self.weapon_note["fg"] = PARCH_DIM if (p.musket_loaded or p.wstate == "load" or (powder and balls)) else RED
        elif p.weapon == "stone":
            n = p.inventory.count("stone")
            self.weapon_note.setText("%d stone%s    right button: throw" % (n, "" if n == 1 else "s"))
            self.weapon_note["fg"] = PARCH_DIM
        elif p.weapon == "sling":
            n = p.inventory.count("stone")
            self.weapon_note.setText("%d stone%s    right button: whirl, let go to loose" % (n, "" if n == 1 else "s")
                                     if n else "no stones")
            self.weapon_note["fg"] = PARCH_DIM if n else RED
        elif p.weapon in ("bomb", "firebomb"):
            self.weapon_note.setText("right button: light the %s and throw" % ("fuse" if p.weapon == "bomb" else "rag"))
            self.weapon_note["fg"] = PARCH_DIM
        elif p.weapon == "stick":
            item = p.stick_item()
            if item is not None:
                bound, left = stick_left(item)
                self.weapon_name.setText("Rabbit stick" + (", bound" if bound else ""))
                self.weapon_note.setText("%d throw%s left in it    right button: throw" % (left, "" if left == 1 else "s"))
                self.weapon_note["fg"] = PARCH_DIM
        elif p.weapon == "flare":
            self.weapon_name.setText("Flare" if p.flare_key() == "flare" else "Burnt stick")
            self.weapon_note["fg"] = PARCH_DIM
            self.weapon_note.setText(self._flare_note(p))
        elif p.weapon == "rod":
            inv = p.inventory
            worms, crumbs = inv.count("worm"), inv.count("crumbs")
            if p.fish is not None:
                txt = "the line is out"
            elif worms:
                txt = "%d worm%s" % (worms, "" if worms == 1 else "s")
            elif crumbs:
                txt = "bread crumbs: %d" % crumbs
            else:
                txt = "bread for crumbs" if inv.has("bread") else "no bait"
            self.weapon_note.setText(txt)
            self.weapon_note["fg"] = RED if txt == "no bait" else PARCH_DIM
        else:
            self.weapon_note.setText("")
        game = self.game
        inv = p.inventory
        for i, w in enumerate(WEAPON_ORDER):
            item = p.flare_key() if w == "flare" else HOT_ITEM.get(w)
            have = p.has_weapon(w)
            count = more = ""
            if w == "spear" and have:           # the spear in the hand (keen, worn or blunt), and how many he carries
                item = p.spear_item()
                n = sum(inv.count(s_) for s_ in SPEARS)
                count = str(n) if n > 1 else ""
            elif w in ("bomb", "firebomb", "stone") and have and inv.count(w) > 1:
                count = str(inv.count(w))
            elif w == "sling" and have:         # the sling: how many stones there are for it
                count = str(inv.count("stone"))
            elif w == "flare" and have and item == "flare" and inv.count("flare") > 1:
                count = str(inv.count("flare"))     # (flares stack: how many)
            if w == "stick":                    # the rabbit stick in the hand: the throws left in it, and the others
                item = p.stick_item() or "rabbit_stick"
                if have:
                    count = str(stick_left(item)[1])
                    others = sum(inv.count(s_) for s_ in STICKS) - 1
                    more = "+%d" % others if others > 0 else ""
            self._slot(i, game.key_label(w), item if have else None, count=count, more=more, chosen=w == p.weapon,
                       name="Fists" if w == "fist" else "")
        # the arrows that go on the string (the key changes them for the other kind in the quiver)
        k = len(WEAPON_ORDER)
        kind = "bolt" if p.weapon == "crossbow" else p.nocked()
        n = inv.quiver_count(kind)
        other = inv.quiver_total() - n
        self._slot(k, game.key_label("arrows"), kind if n else None, count=str(n) if n else "",
                   more="+%d" % other if other else "", chosen=p.weapon in ("bow", "crossbow") and n > 0)
        for q in range(QUICK):
            s = inv.quick[q]
            self._slot(k + 1 + q, game.key_label("quick%d" % (q + 1)), s[0] if s else None,
                       count=str(s[1]) if s and ITEMS[s[0]]["stack"] > 1 else "")
        self._bake_row()

    def _slot(self, i, key, item, count="", more="", chosen=False, name=""):
        """What a place of the row at the bottom shows: the key, a small picture of the thing, how many."""
        s = self.slots[i]
        s.update(key=key, item=item, count=count, more=more, chosen=chosen, name=name)
        if chosen:
            s["mark"].show()
        else:
            s["mark"].hide()

    def _write(self, parent, text, x, y, scale, color, align):
        pen = self._pen
        pen.setAlign(align)
        pen.setTextColor(*color)
        pen.setText(text)
        line = parent.attachNewNode(pen.generate())
        line.setPos(x, 0, y)
        line.setScale(scale)

    def _bake_row(self):
        """Draw the row anew where it has changed: all its pictures as one mesh, all its writing as another."""
        rows = self.slots
        h = HOT_SIZE * 0.5
        items = tuple(s["item"] for s in rows)
        if items != self._row_drawn[0]:
            self._row_drawn[0] = items
            for old in self.row_icons.getChildren():
                old.removeNode()
            baked = self.row_icons.attachNewNode("baked")
            for s in rows:
                if s["item"] is not None:
                    icon = icon_pose(s["item"], HOT_SIZE * 0.92, copy=True)
                    icon.reparentTo(baked)
                    icon.setPos(s["x"], 0, HOT_Y)
            baked.flattenStrong()
        text = tuple((s["key"], s["item"] is not None or bool(s["name"]), s["count"], s["more"], s["name"],
                      s["chosen"] and bool(s["name"])) for s in rows)
        if text != self._row_drawn[1]:
            self._row_drawn[1] = text
            for old in self.row_text.getChildren():
                old.removeNode()
            baked = self.row_text.attachNewNode("baked")
            for s, (key, there, count, more, name, gold) in zip(rows, text):
                x = s["x"]
                if key:
                    self._write(baked, key, x - h + 0.007, HOT_Y + h - 0.029, 0.028,
                                PARCH_DIM if there else (0.42, 0.40, 0.36, 0.7), TextNode.ALeft)
                if count:
                    self._write(baked, count, x + h - 0.007, HOT_Y - h + 0.009, 0.032, PARCH, TextNode.ARight)
                if more:
                    self._write(baked, more, x + h - 0.007, HOT_Y + h - 0.027, 0.024, PARCH_DIM, TextNode.ARight)
                if name:
                    self._write(baked, name, x, HOT_Y - 0.010, 0.028, GOLD if gold else PARCH_DIM, TextNode.ACenter)
            baked.flattenStrong()

    def _flare_note(self, p):
        if p.flare_key() != "flare":
            return "burnt out"
        return ("burning, %s left" if p.flare_lit else "not lit, %s of light") % p.flare_time()

    # ------------------------------------------------------------------ frame
    def update(self, dt):
        game = self.game
        p = game.player
        # fade layer runs even when the HUD is hidden
        if abs(self.fade_a - self.fade_target) > 0.002:
            self.fade_a = damp(self.fade_a, self.fade_target, 4.0, dt)
            self.fade["frameColor"] = (0, 0, 0, self.fade_a)
            self._layer(self.fade, self.fade_a)
        if not self.visible:
            return
        self.health.set(p.health / cfg.MAX_HEALTH, str(int(math.ceil(p.health))), dt,
                        p.pending_heal() / cfg.MAX_HEALTH)
        self.stamina.set(p.stamina / cfg.MAX_STAMINA, str(int(p.stamina)), dt)
        self.water_bar.set(p.water / 100.0, "%d drink%s" % (p.bottle, "" if p.bottle == 1 else "s")
                           if p.inventory.has("bottle") else "", dt)
        if p.weapon == "flare":
            txt = self._flare_note(p)
            if txt != self.weapon_note.getText():
                self.weapon_note.setText(txt)
        fx = p.effects()
        if fx != self.effects_shown:
            self.effects_shown = fx
            self.ails.setText("     ".join(t for t, bad in fx if bad))
            self.boons.setText("     ".join(t for t, bad in fx if not bad))
        if p.under or p.breath < 0.995:
            self.breath.root.show()
            self.breath.set(p.breath, "", dt)
            if p.breath < 0.25:
                self.breath.flash = 1.0
        else:
            self.breath.root.hide()
        # the compass: north is where it is in the world, so the dial turns against the ranger
        yaw = round(p.yaw, 1)
        if yaw != self.heading:
            self.heading = yaw
            self.dial.setR(yaw)
            for holder in self.letters:
                holder.setR(-yaw)                       # the letters stay upright
        if p.weapon == "crossbow":
            self._crossbow_note(p)
        if p.weapon == "bow":
            n = p.arrows()
            txt = "%d arrow%s" % (n, "" if n == 1 else "s")
            if txt != self.weapon_note.getText():
                self.weapon_note.setText(txt)
                self.weapon_note["fg"] = RED if n == 0 else PARCH_DIM

        # crosshair: opens with the arrow's spread; and while a spear or a rabbit stick is drawn back to be
        # thrown, with how far that may stray (it closes as the aim grows steadier)
        throwing = p.weapon in ("spear", "stick", "stone", "sling", "bomb", "firebomb") and p.wstate == "aim"
        if p.weapon == "bow":
            spread = p.aim_spread(max(p.draw, 0.45 if p.wstate != "draw" else p.draw))
            gap = 0.012 + spread * 0.012
        elif p.weapon == "crossbow":
            gap = 0.012 + p.xbow_spread() * 0.012
        elif throwing:
            gap = 0.012 + p.throw_spread() * 0.012
        else:
            gap = 0.0
        self.gap = damp(self.gap, gap, 14.0, dt)
        show_ticks = p.weapon in ("bow", "crossbow") or throwing
        for f, dx, dz in self.ticks:
            if show_ticks:
                f.show()
                f.setPos(dx * (self.gap + 0.011), 0, dz * (self.gap + 0.011))
            else:
                f.hide()
        if self.marker_t > 0.0:
            self.marker_t -= dt
            self.marker.setAlphaScale(clamp(self.marker_t / 0.15, 0.0, 1.0))
            if self.marker_t <= 0.0:
                self.marker.hide()

        # damage and low health
        self.hurt_a = max(0.0, self.hurt_a - dt * 0.9)
        low = clamp((35.0 - p.health) / 35.0, 0.0, 1.0)
        pulse = low * (0.28 + 0.12 * math.sin(game.clock * 4.0))
        under = game.camera.getZ() < cfg.WATER_LEVEL
        self._layers(round(clamp(self.hurt_a + pulse, 0.0, 0.9), 3), 0.38 if under else 0.0)

        # messages
        y = -0.12
        for line in list(self.lines):
            line[1] -= dt
            if line[1] <= 0.0:
                line[0].destroy()
                self.lines.remove(line)
                continue
            line[0].setPos(0.07, y)
            line[0].setAlphaScale(clamp(line[1] / 0.8, 0.0, 1.0))
            y -= 0.058
        if self.big_t > 0.0:
            self.big_t -= dt
            self.big.setAlphaScale(clamp(self.big_t / 0.8, 0.0, 1.0))
            if self.big_t <= 0.0:
                self.big.setText("")

        # the last creature that was struck
        if self.target is not None:
            self.target_t -= dt
            c = self.target
            if self.target_t <= 0.0 or c.removed:
                self.target = None
                self.target_name.setText("")
                self.target_bar.root.hide()
            else:
                self.target_name.setText(c.name)
                self.target_bar.root.show()
                self.target_bar.set(c.health / c.max_health, "", dt)

        # how close the bandits are to noticing
        self.spotted_t = max(0.0, self.spotted_t - dt)
        aware = 0.0
        hunted = False
        for c in game.creatures.all:
            if not c.hostile or not c.alive:
                continue
            if c.state in ("alert", "chase", "attack", "stagger"):
                hunted = True
            elif c.dist < 45.0:
                aware = max(aware, c.aware)
        hunted = hunted or game.hunted()                # the bear counts too
        if hunted:
            self.stealth.setText("Spotted!" if self.spotted_t > 0.0 else "Hunted")
            self.stealth["fg"] = RED
            self.stealth_bar.root.hide()
        elif aware > 0.03:
            self.stealth.setText("Noticed")
            self.stealth["fg"] = GOLD
            self.stealth_bar.root.show()
            self.stealth_bar.set(aware, "", dt)
        else:
            self.stealth.setText("")
            self.stealth_bar.root.hide()

        self.clock_t -= dt
        if self.clock_t <= 0.0:
            self.clock_t = 0.5
            hour = game.world.sky.hour
            self.clock.setText("%s  %s" % (time_name(hour), clock_text(hour)))
        if game.settings["show_fps"]:
            self.fps_t -= dt
            if self.fps_t <= 0.0:
                self.fps_t = 0.4
                self.fps.setText("%d fps" % int(round(game.fps)))
        elif self.fps.getText():
            self.fps.setText("")
