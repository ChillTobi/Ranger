"""Crafting: what the ranger makes with his knife and his hands, wherever he is: arrows, rope from
hides, the Paiute trap and its bait, a bandage. Opened from the knife in the pack (or with the
cooking key away from a fire). On the left the things that can be made, on the right the chosen one:
what it takes, how much of that he has, what comes of it."""
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from panda3d.core import TransparencyAttrib

from .craftui import done, effect_text, have, make, need_name, tool_of, upgrade_text
from .items import ITEMS, item_name
from .stats import QUIVER, RECIPES, UPGRADES
from .ui import GOLD, GREY, PARCH, PARCH_DIM, RED, SLOT, SLOT_HI

ROWS = 18
ROW_H = 0.0545
TOP = 0.375
LEFT = -1.04
LIST_W = 0.82
RIGHT = -0.10               # where the chosen thing's side begins
TEACHERS = {"mira": "Mira", "garrick": "Garrick", "oswin": "Oswin"}
GREEN = (0.62, 0.80, 0.42, 1.0)


class WorkScreen:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.50), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("work")
        th.panel(self.root, (-1.12, 1.12, -0.72, 0.66))
        th.label(self.root, "Crafting", (LEFT, 0.525), 0.080, GOLD, title=True)
        th.label(self.root, "with knife and hands", (LEFT + 0.50, 0.535), 0.038, PARCH_DIM)
        self.rows = []
        for i in range(ROWS):
            y = TOP - i * ROW_H
            b = DirectButton(parent=self.root, pos=(LEFT + LIST_W * 0.5, 0, y), relief=DGG.FLAT,
                             frameSize=(-LIST_W * 0.5, LIST_W * 0.5, -ROW_H * 0.46, ROW_H * 0.46),
                             frameColor=(SLOT, SLOT_HI, SLOT_HI, SLOT), command=self.choose, extraArgs=[i],
                             pressEffect=0, rolloverSound=None, clickSound=None)
            b.setTransparency(TransparencyAttrib.MAlpha)
            name = th.label(self.root, "", (LEFT + 0.025, y - 0.011), 0.035, PARCH)
            self.rows.append((b, name))
        # ---- the chosen thing
        self.icon_holder = self.root.attachNewNode("icon")
        self.icon_holder.setPos(0.88, 0, 0.33)
        self.icon = None
        self.d_name = th.label(self.root, "", (RIGHT, 0.385), 0.058, GOLD)
        self.d_gives = th.label(self.root, "", (RIGHT, 0.325), 0.038, PARCH_DIM, wrap=18.0)
        th.label(self.root, "It takes", (RIGHT, 0.175), 0.036, PARCH_DIM)
        self.needs = [th.label(self.root, "", (RIGHT + 0.03, 0.115 - k * 0.058), 0.044, PARCH) for k in range(5)]
        self.d_text = th.label(self.root, "", (RIGHT, -0.215), 0.038, PARCH, wrap=28.0)
        self.b_make = th.button(self.root, "Make", (RIGHT + 0.20, -0.445), self.make_one, width=0.40, scale=0.046)
        self.b_all = th.button(self.root, "Make all", (RIGHT + 0.70, -0.445), self.make_all, width=0.54, scale=0.046)
        self.info = th.label(self.root, "", (RIGHT, -0.545), 0.040, PARCH)
        self.hint = th.label(self.root, "", (LEFT, -0.665), 0.034, PARCH_DIM)
        self.b_close = th.button(self.root, "Done", (0.86, -0.645), self.close_clicked, width=0.34, scale=0.044)
        x = LEFT + LIST_W - 0.01
        self.more_up = th.label(self.root, "", (x, TOP + ROW_H * 0.62), 0.030, PARCH_DIM, "right")
        self.more_down = th.label(self.root, "", (x, TOP - ROWS * ROW_H + ROW_H * 0.30), 0.030, PARCH_DIM, "right")
        self.shown = []                 # every recipe of the list (more than there are rows: it scrolls)
        self.selected = 0               # which of them is chosen
        self.first = 0                  # which of them is in the top row
        self.spin = 0.0
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    # ------------------------------------------------------------------ what can be made
    def listed(self):
        """Everything that is crafted, in the order of the stats file: what the ranger knows first."""
        got = self.game.recipes
        keys = [k for k, r in RECIPES.items() if r["where"] == "craft"]
        return [k for k in keys if self.knows(k, got)] + [k for k in keys if not self.knows(k, got)]

    def knows(self, key, got=None):
        got = self.game.recipes if got is None else got
        return bool(RECIPES[key].get("known")) or key in got

    def times(self, key):
        """How many times over the ranger could make a thing with what he carries. (What is done to
        the bow or the axe is done once, and he must have that tool.)"""
        if not self.knows(key):
            return 0
        n = min(have(self.game, what) // n for what, n in RECIPES[key]["needs"].items())
        if RECIPES[key].get("upgrade"):
            return min(n, 1) if (self.game.player.inventory.has(tool_of(key)) and not done(self.game, key)) else 0
        if self.full(key):
            return 0
        item, count = RECIPES[key]["gives"]
        if ITEMS[item]["kind"] == "ammo":           # (no more than he can carry)
            n = min(n, self.game.player.inventory.arrow_room(item) // count)
        return n

    def full(self, key):
        """Can he not carry what a recipe gives? (Arrows: the quiver and the pack take so many and no more.)"""
        r = RECIPES[key]
        if r.get("upgrade"):
            return False
        item, count = r["gives"]
        return ITEMS[item]["kind"] == "ammo" and self.game.player.inventory.arrow_room(item) < count

    # ------------------------------------------------------------------ open / close
    def open(self):
        g = self.game
        self.hint.setText("Click a thing to see what it takes (the wheel scrolls)      %s or Esc: close" % g.key_label("craft"))
        self.info.setText("")
        self.is_open = True
        self.dim.show()
        self.root.show()
        self.shown = self.listed()
        ready = [i for i, k in enumerate(self.shown) if self.times(k) > 0]
        if self.selected >= len(self.shown) or (ready and self.times(self.shown[self.selected]) == 0):
            self.selected = ready[0] if ready else 0
        self._keep_in_view()
        self.refresh()

    def _keep_in_view(self):
        """Scroll the list so that the chosen thing is in it."""
        if self.selected < self.first:
            self.first = self.selected
        elif self.selected >= self.first + ROWS:
            self.first = self.selected - ROWS + 1
        self.first = max(0, min(self.first, len(self.shown) - ROWS))

    def scroll(self, step):
        """The mouse wheel over the list: move it by a few rows."""
        self.first = max(0, min(self.first + step, len(self.shown) - ROWS))
        self.refresh()

    def close(self):
        self.is_open = False
        self.dim.hide()
        self.root.hide()
        if self.icon is not None:
            self.icon.removeNode()
            self.icon = None

    def close_clicked(self):
        self.game.close_work()

    # ------------------------------------------------------------------ drawing
    def refresh(self):
        g = self.game
        th = g.theme
        self.shown = self.listed()
        self.selected = min(self.selected, max(0, len(self.shown) - 1))
        self.first = max(0, min(self.first, len(self.shown) - ROWS))
        for i, (b, name) in enumerate(self.rows):
            k = self.first + i
            if k >= len(self.shown):
                b.hide()
                name.setText("")
                continue
            key = self.shown[k]
            n = self.times(key)
            b.show()
            b["frameColor"] = ((0.26, 0.20, 0.13, 0.96) if k == self.selected else SLOT, SLOT_HI, SLOT_HI, SLOT)
            name.setText(RECIPES[key]["name"] + ("   x %d" % n if n > 1 else "") + ("   (done)" if done(g, key) else ""))
            name["fg"] = (GOLD if k == self.selected else PARCH) if n > 0 else GREY
        self.more_up.setText("%d more above" % self.first if self.first > 0 else "")
        below = len(self.shown) - self.first - ROWS
        self.more_down.setText("%d more below" % below if below > 0 else "")
        if self.icon is not None:
            self.icon.removeNode()
            self.icon = None
        if not self.shown:
            return
        key = self.shown[self.selected]
        r = RECIPES[key]
        up = r.get("upgrade")
        tool = tool_of(key)
        item, count = (tool, 1) if up else r["gives"]
        self.d_name.setText(r["name"])
        if up:
            does = upgrade_text(up, tool)
            self.d_gives.setText("Your %s gets %s:\n%s" % (tool, UPGRADES[tool][up]["name"], does[0].upper() + does[1:]))
        else:
            if isinstance(count, tuple):
                many = "%d to %d %s" % (count[0], count[1], item_name(item, 2).lower())
            else:
                many = "%d %s" % (count, item_name(item, count).lower()) if count > 1 else item_name(item, 1)
            does = effect_text(item)
            self.d_gives.setText("Gives: " + many + ("\n" + does[0].upper() + does[1:] if does else ""))
        knows = self.knows(key)
        k = 0
        for what, n in r["needs"].items():
            got = have(g, what)
            if what == "fire":
                self.needs[k].setText("%s   %s" % (need_name(what, n), "(here)" if got else "(none)"))
            else:
                self.needs[k].setText("%s   %d / %d" % (need_name(what, n), got, n))
            self.needs[k]["fg"] = (GREEN if got >= n else RED) if knows else GREY
            k += 1
        for label in self.needs[k:]:
            label.setText("")
        if up:
            self.d_text.setText("It is done already." if done(g, key) else (
                "This is done to the %s you carry, once." % tool if g.player.inventory.has(tool) else
                "You carry no %s." % tool))
        elif knows and self.full(key):
            self.d_text.setText("You cannot carry more arrows: the quiver takes %d, the pack %d more." % (
                QUIVER["holds"], QUIVER["pack"]))
        elif knows:
            self.d_text.setText(ITEMS[item]["desc"])
        else:
            who = TEACHERS.get(r.get("teacher"), "Somebody")
            self.d_text.setText("You do not know how this is made. %s can show you." % who)
        n = self.times(key)
        th.set_enabled(self.b_make, n > 0)
        th.set_enabled(self.b_all, n > 1)
        self.b_all["text"] = "Make all (%d)" % n if n > 1 else "Make all"
        self.icon = g.inventory_ui._make_model(item, 0.26)
        self.icon.reparentTo(self.icon_holder)

    # ------------------------------------------------------------------ doing
    def choose(self, index):
        if self.first + index < len(self.shown):
            self.selected = self.first + index
            self.info.setText("")
            self.game.sound.play("ui_click")
            self.refresh()

    def _make(self, times):
        g = self.game
        if not self.shown:
            return
        key = self.shown[self.selected]
        times = min(times, self.times(key))
        up = RECIPES[key].get("upgrade")
        tool = tool_of(key)
        if times <= 0:
            if up and done(g, key):
                self.info.setText("That is done already.")
            elif up and not g.player.inventory.has(tool):
                self.info.setText("You carry no %s." % tool)
            elif self.full(key):
                self.info.setText("You cannot carry more arrows.")
            else:
                self.info.setText("You do not have what it takes." if self.knows(key) else "You do not know how.")
            return
        item, made = make(g, key, times)
        if up:
            self.info.setText("Done: your %s has %s now." % (tool, UPGRADES[tool][up]["name"]))
            g.message("Your %s has %s now." % (tool, UPGRADES[tool][up]["name"]))
        else:
            self.info.setText("You make: %s%s." % (item_name(item, made), " (%d)" % made if made > 1 else ""))
        g.sound.play("pickup", 0.9, pitch=0.9)
        g.flags["crafted"] = True
        self.refresh()

    def make_one(self):
        self._make(1)

    def make_all(self):
        self._make(9999)

    def key(self, name):
        step = {"up": -1, "down": 1}.get(name)
        if step is not None and self.shown:
            self.selected = (self.selected + step) % len(self.shown)
            self._keep_in_view()
            self.info.setText("")
            self.refresh()
        elif name in ("use", "enter"):
            self.make_one()

    def update(self, dt):
        if self.icon is not None:
            self.spin = (self.spin + dt * 40.0) % 360.0
            self.icon.setH(self.spin)
