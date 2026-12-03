"""Two sets of things side by side: the ranger's pack and a trader's wares, or the pack and what lies
in a chest. A click moves a thing across. A trade costs or brings silver and must be accepted;
from a chest things are simply taken.

The ranger's side shows what the pack screen shows: as many places as the pack has, in the same
rows, and under them the pockets of the herb bag if he has one. (What he wears is not for sale: it
has to be taken off first.)"""
import math

from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from panda3d.core import TransparencyAttrib

from .inventory import BAG_SLOTS, COLUMNS, Inventory, SLOTS
from .items import ITEMS, item_name
from .stats import QUIVER, TANNING, TRADE
from .ui import GOLD, PARCH, PARCH_DIM, RED, SLOT, SLOT_HI

CELL = 0.172
SIZE = 0.162
BAG_CELL = CELL * COLUMNS / BAG_SLOTS
BAG_SIZE = BAG_CELL - 0.008
THEIR_COLS, THEIR_ROWS = 5, 4
MY_X, THEIR_X, TOP = -1.26, 0.37, 0.40
BAG_Y = TOP - (SLOTS // COLUMNS) * CELL - 0.045 - BAG_SIZE * 0.5
THEIR_SLOTS = THEIR_COLS * THEIR_ROWS
# the other side's places, by how many there are: (columns, cell, size) in the same room (a trader and
# the tower's chest: 20; the ranger's own chest at the camp: 30, in smaller cells)
THEIR_GRIDS = {20: (THEIR_COLS, CELL, SIZE), 30: (6, CELL * 5 / 6, CELL * 5 / 6 - 0.008)}


class Exchange:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.50), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("exchange")
        th.panel(self.root, (-1.32, 1.32, -0.80, 0.64))
        th.label(self.root, "Your pack", (MY_X, 0.50), 0.070, GOLD, title=True)
        self.their_title = th.label(self.root, "", (THEIR_X, 0.50), 0.070, GOLD, title=True)
        self.words = th.label(self.root, "", (THEIR_X, 0.445), 0.030, PARCH_DIM)     # what the trader says
        self.bag_title = th.label(self.root, "Herb bag", (MY_X, BAG_Y + BAG_SIZE * 0.5 + 0.010), 0.028, PARCH_DIM)
        self.sides = {}
        layout = [("mine", MY_X, TOP, COLUMNS, SLOTS, CELL, SIZE), ("bag", MY_X, BAG_Y + BAG_SIZE * 0.5, BAG_SLOTS,
                                                                    BAG_SLOTS, BAG_CELL, BAG_SIZE)]
        for places, (cols, cell, size) in THEIR_GRIDS.items():
            layout.append(("theirs%d" % places, THEIR_X, TOP, cols, places, cell, size))
        for key, x0, top, cols, count, cell, size in layout:
            side = "theirs" if key.startswith("theirs") else key
            cells = []
            for i in range(count):
                cx = x0 + (i % cols) * cell + size * 0.5
                cy = top - (i // cols) * cell - size * 0.5
                b = DirectButton(parent=self.root, pos=(cx, 0, cy), relief=DGG.FLAT,
                                 frameSize=(-size * 0.5, size * 0.5, -size * 0.5, size * 0.5),
                                 frameColor=(SLOT, SLOT_HI, SLOT_HI, SLOT), command=self.click, extraArgs=[side, i],
                                 pressEffect=0, rolloverSound=None, clickSound=None)
                b.setTransparency(TransparencyAttrib.MAlpha)
                b.bind(DGG.B3PRESS, self._right, extraArgs=[side, i])
                b.bind(DGG.ENTER, self._hover, extraArgs=[side, i])
                b.bind(DGG.EXIT, self._hover, extraArgs=[None, -1])
                count_label = th.label(self.root, "", (cx + size * 0.5 - 0.010, cy - size * 0.5 + 0.012),
                                       0.036 if size == SIZE else 0.028, PARCH, "right")
                cells.append([b, count_label, None, size])
            self.sides[key] = cells
        self.grids = {n: self.sides.pop("theirs%d" % n) for n in THEIR_GRIDS}
        self.places = THEIR_SLOTS
        self.sides["theirs"] = self.grids[self.places]
        self.info = th.label(self.root, "", (THEIR_X + THEIR_COLS * CELL * 0.5, -0.36), 0.040, PARCH, "center", wrap=22)
        self.money = th.label(self.root, "", (THEIR_X, -0.50), 0.038, PARCH_DIM, wrap=24)
        self.b_ok = th.button(self.root, "Accept", (0.62, -0.70), self.accept, width=0.44, scale=0.048)
        self.b_no = th.button(self.root, "Cancel", (1.08, -0.70), self.cancel, width=0.38, scale=0.048)
        self.hint = th.label(self.root, "", (MY_X, -0.745), 0.034, PARCH_DIM)
        self.mode = "trade"
        self.mine = []                  # [item, count], one entry for each kind of thing
        self.theirs = []
        self.view = {"mine": [], "bag": [], "theirs": []}       # which entries the cells of each side show
        self.has_bag = False
        self.start = {}
        self.coins = 0
        self.prices = {}
        self.on_done = None
        self.hover = (None, -1)
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    # ------------------------------------------------------------------ open / close
    def open(self, mode, title, theirs, on_done, prices=None, places=THEIR_SLOTS):
        """mode "trade": things cost silver and the whole is accepted or cancelled.
        mode "take": a chest; things change sides freely and the result stays.
        mode "pit": the tanning pit; hides and acorns go in, and are laid in with Accept.
        places: how many kinds of things the other side holds (see THEIR_GRIDS)."""
        g = self.game
        self.places = places
        self.sides["theirs"] = self.grids[places]
        for n, cells in self.grids.items():
            for b, label, _model, _size in cells:
                if n == places:
                    b.show()
                    label.show()
                else:
                    b.hide()
                    label.hide()
        inv = g.player.inventory
        self.mode = mode
        self.on_done = on_done
        self.prices = dict(prices or {})
        self.their_title.setText(title)
        self.words.setText("")
        self.theirs = [[i, c] for i, c in theirs if c > 0]
        self.mine = []
        self.has_bag = inv.bag_owned
        for s in inv.slots + (inv.bag if inv.bag_owned else []):
            if s is None or (mode == "trade" and s[0] == "coin"):
                continue
            self._put(self.mine, s[0], s[1])
        self.start = {i: c for i, c in self.mine}
        self.pack0 = [None if s is None else [s[0], s[1]] for s in inv.slots]
        self.bag0 = [None if s is None else [s[0], s[1]] for s in inv.bag] if inv.bag_owned else [None] * BAG_SLOTS
        self.coins = inv.count("coin")
        self.b_ok["text"] = {"trade": "Accept", "pit": "Lay them in"}.get(mode, "Take all")
        self.b_no["text"] = "Done" if mode == "take" else "Cancel"
        self.hint.setText("Click: move it across      Esc: done" if mode == "take"
                          else "Click: one piece      right click: five      Esc: cancel")
        if mode == "pit":
            self.words.setText("Needs: 1 to %d hides, %d acorns, %d drinks of water from your bottle" % (
                TANNING["hides"], TANNING["acorns"], TANNING["water"]))
        self.is_open = True
        self.dim.show()
        self.root.show()
        self.refresh()

    def set_words(self, text):
        """The trader's words as he lays out his wares, under his title."""
        self.words.setText('"%s"' % text)

    def close(self):
        self.is_open = False
        self.dim.hide()
        self.root.hide()
        for cells in self.sides.values():
            for cell in cells:
                if cell[2] is not None:
                    cell[2].removeNode()
                    cell[2] = None

    # ------------------------------------------------------------------ prices
    def asks(self, item):
        """Silver the trader wants for one piece."""
        if item in self.prices:
            return self.prices[item]
        return int(math.ceil(ITEMS[item]["value"] * TRADE["sell"]))

    def pays(self, item):
        """Silver the trader gives for one piece."""
        d = ITEMS[item]
        return int(math.floor(d["value"] * (TRADE["buy_goods"] if d["kind"] == "loot" else TRADE["buy_other"])))

    def cost(self):
        """Silver the ranger has to pay for the trade as it stands (negative: he is paid)."""
        if self.mode != "trade":
            return 0
        now = {i: c for i, c in self.mine}
        total = 0
        for item in set(now) | set(self.start):
            net = now.get(item, 0) - self.start.get(item, 0)
            total += net * self.asks(item) if net > 0 else net * self.pays(item)
        return total

    # ------------------------------------------------------------------ moving things
    @staticmethod
    def _put(stacks, item, count):
        for s in stacks:
            if s[0] == item:
                s[1] += count
                return
        stacks.append([item, count])

    def _bag_now(self):
        """Does the ranger have a herb bag, or is he just buying one?"""
        return self.has_bag or any(i == "herb_bag" for i, _c in self.mine)

    def _arranged(self, real):
        """The ranger's side as a pack: his pack as it was, with what went across taken out of its
        stacks (the last ones first) and what came over put in as the pack screen would put it, in
        stacks no bigger than they may be. real: the pack he walks off with (silver into the purse,
        arrows into the quiver, a herb bag on to the belt); otherwise the pack as it is shown here,
        where everything still lies in its places. Returns (pack, how many did not fit)."""
        mine = self.game.player.inventory
        trial = Inventory()
        trial.slots = [None if s is None else [s[0], s[1]] for s in self.pack0]
        trial.bag = [None if s is None else [s[0], s[1]] for s in self.bag0]
        trial.belt = dict(mine.belt)                # (what is on the belt is not traded)
        trial.quiver = [None if s is None else [s[0], s[1]] for s in mine.quiver]
        if real:
            trial.bag_owned = self.has_bag
            trial.quick = [None if s is None else [s[0], s[1]] for s in mine.quick]
            trial.coins = mine.coins
        else:
            trial.bag_owned = self._bag_now()
            trial.quick = [None] * len(mine.quick)
        rows = trial.slots + trial.bag
        was = {}
        for r in rows:
            if r is not None and not (self.mode == "trade" and r[0] == "coin"):     # (as in open)
                was[r[0]] = was.get(r[0], 0) + r[1]
        want = {i: c for i, c in self.mine}
        for item, n in was.items():
            gone = n - want.get(item, 0)
            for places in (trial.slots, trial.bag):
                for k in range(len(places) - 1, -1, -1):
                    r = places[k]
                    if gone <= 0:
                        break
                    if r is not None and r[0] == item:
                        m = min(gone, r[1])
                        r[1] -= m
                        gone -= m
                        if r[1] <= 0:
                            places[k] = None
        left = 0
        for item, count in sorted(self.mine, key=lambda e: e[0] != "herb_bag"):
            more = count - was.get(item, 0)
            if more > 0:
                left += trial.add(item, more) if real else trial._stow(item, more)
        return trial, left

    def _layout(self):
        """What each cell shows: [item, count] or None."""
        shown, _left = self._arranged(False)
        self.view = {"mine": shown.slots, "bag": shown.bag if self._bag_now() else [],
                     "theirs": [list(e) for e in self.theirs]}

    def click(self, side, index, many=False):
        own = side in ("mine", "bag")
        src = self.mine if own else self.theirs
        dst = self.theirs if own else self.mine
        shown = self.view[side]
        if index >= len(shown) or shown[index] is None:
            return
        item, have = shown[index]
        k = next(j for j, e in enumerate(src) if e[0] == item)
        if self.mode == "take":
            n = have
        else:
            n = min(5 if many else 1, have)
        if self.mode == "pit" and own:
            # only hides and acorns go into the pit, and no more of them than it takes
            if item == "acorn":
                n = min(n, TANNING["acorns"] - self._in_pit("acorn"))
            elif item in TANNING["leather"]:
                n = min(n, TANNING["hides"] - self._in_pit(None))
            else:
                self.info.setText("Only hides and acorns go into the tanning pit.")
                return
            if n <= 0:
                self.info.setText("The pit takes %d hides and %d acorns at a time." % (TANNING["hides"],
                                                                                      TANNING["acorns"]))
                return
        if own:
            if not any(s[0] == item for s in dst) and len(dst) >= self.places:
                self.info.setText("There is no room for that.")
                return
        else:
            n -= self._arranged(True)[0].add(item, n)       # no more than his pack can hold
            if n <= 0:
                self.info.setText("There is no room for that.")
                return
        src[k][1] -= n
        if src[k][1] <= 0:
            del src[k]
        self._put(dst, item, n)
        self.game.sound.play("coins" if item == "coin" else "pickup", 0.8)
        self.refresh()

    def _in_pit(self, item):
        """How many acorns (item "acorn") or hides (None) lie on the pit's side."""
        if item is not None:
            return sum(c for i, c in self.theirs if i == item)
        return sum(c for i, c in self.theirs if i in TANNING["leather"])

    def _right(self, side, index, _event=None):
        self.click(side, index, True)

    def _hover(self, side, index, _event=None):
        self.hover = (side, index)
        self._describe()

    def take_all(self):
        """Take out of the chest all that the ranger can carry; what he cannot stays in it. Returns what
        stayed, as [item, count]."""
        stayed = []
        for item, count in list(self.theirs):
            n = count - self._arranged(True)[0].add(item, count)    # (as a click does: no more than fits)
            if n > 0:
                self._put(self.mine, item, n)
            if n < count:
                stayed.append([item, count - n])
        self.theirs = stayed
        self.refresh()
        return [list(e) for e in stayed]

    def _why_left(self, stayed):
        """What stayed in the chest, and why."""
        names = ", ".join(("%d %s" % (c, item_name(i, c)) if c > 1 else item_name(i)).lower() for i, c in stayed)
        if all(ITEMS[i]["kind"] == "ammo" for i, _c in stayed):
            return ("Left in the chest: %s. You carry no more arrows than your quiver takes and %d in your pack."
                    % (names, QUIVER["pack"]))
        return "Left in the chest: %s. There is no more room in your pack." % names

    # ------------------------------------------------------------------ ending
    def _trial(self):
        """The pack he walks off with (his own pack, changed only by what went across)."""
        return self._arranged(True)

    def _fits(self):
        """Would the ranger's side fit into the pack?"""
        return self._trial()[1] == 0

    def accept(self):
        g = self.game
        if self.mode == "pit":
            bottle = g.player.bottle
            if self._in_pit(None) < 1:
                self.info.setText("Put at least one hide in.")
            elif self._in_pit("acorn") < TANNING["acorns"]:
                self.info.setText("It needs %d acorns. They lie under the oaks." % TANNING["acorns"])
            elif bottle < TANNING["water"]:
                self.info.setText("Your bottle holds %d drinks; it needs %d. Fill it at the lake or the river."
                                  % (bottle, TANNING["water"]))
            else:
                self._apply()
                return
            g.sound.play("ui_click", pitch=0.7)
            return
        if self.mode == "take":
            stayed = self.take_all()
            if stayed:                          # (the window stays open: he sees what is left, and why)
                self.info.setText(self._why_left(stayed))
                self.game.sound.play("ui_click", pitch=0.7)
                return
            self._apply()
            return
        cost = self.cost()
        if cost > self.coins:
            self.info.setText("You have not enough silver for that.")
            g.sound.play("ui_click", pitch=0.7)
            return
        if not self._fits():
            self.info.setText("Your pack cannot hold all of it.")
            return
        self._apply(cost)

    def cancel(self):
        if self.mode == "take":
            if not self._fits():
                self.info.setText("Your pack cannot hold all of it. Put something back.")
                return
            self._apply()                       # in a chest, what was moved stays moved
        else:
            self.game.close_exchange()

    def _apply(self, cost=0):
        g = self.game
        inv = g.player.inventory
        trial, _left = self._trial()
        inv.clear_carried()                     # (what he wears stays on)
        inv.slots = trial.slots
        inv.bag = trial.bag
        inv.bag_owned = trial.bag_owned
        inv.belt = trial.belt
        inv.quick = trial.quick
        inv.quiver = trial.quiver
        inv.coins = max(0, trial.coins - cost)      # (silver from a chest went into the purse in the trial)
        if trial.bag_owned and not self.has_bag:
            g.message("You hang the herb bag on your belt. Herbs, mushrooms and berries go into it from now on.")
        if self.mode == "trade":
            if cost:
                g.sound.play("coins")
                g.message("You pay %d silver." % cost if cost > 0 else "You are paid %d silver." % -cost)
        if self.on_done is not None:
            self.on_done([[i, c] for i, c in self.theirs])
        g.player.pack_changed()
        g.close_exchange()

    # ------------------------------------------------------------------ drawing
    def refresh(self):
        g = self.game
        make = g.inventory_ui._make_model
        self._layout()
        bag = self._bag_now()
        for cell in self.sides["bag"]:
            if bag:
                cell[0].show()
            else:
                cell[0].hide()
        if bag:
            self.bag_title.show()
        else:
            self.bag_title.hide()
        for side in ("mine", "bag", "theirs"):
            shown = self.view[side]
            for i, cell in enumerate(self.sides[side]):
                b, count, model, size = cell
                if model is not None:
                    model.removeNode()
                    cell[2] = None
                if i < len(shown) and shown[i] is not None:
                    item, n = shown[i]
                    node = make(item, size)
                    node.reparentTo(b)
                    cell[2] = node
                    count.setText(str(n) if (n > 1 or ITEMS[item]["stack"] > 1) else "")
                else:
                    count.setText("")
        if self.mode == "pit":
            from .tanning import leather_for
            hides = {i: c for i, c in self.theirs if i in TANNING["leather"]}
            n = leather_for(hides)
            bottle = g.player.bottle
            self.money.setText("Hides %d of %d (%d piece%s of leather)      Acorns %d of %d\nWater: %d drinks in "
                               "your bottle, %d needed" % (sum(hides.values()), TANNING["hides"], n, "" if n == 1 else "s",
                                                     self._in_pit("acorn"), TANNING["acorns"], bottle, TANNING["water"]))
            self.money["fg"] = RED if bottle < TANNING["water"] else PARCH_DIM
        elif self.mode == "trade":
            cost = self.cost()
            after = self.coins - cost
            word = "you pay %d" % cost if cost > 0 else ("you are paid %d" % -cost if cost < 0 else "nothing yet")
            self.money.setText("Your silver: %d      This trade: %s\nAfterwards: %d" % (self.coins, word, after))
            self.money["fg"] = RED if after < 0 else PARCH_DIM
        else:
            self.money.setText("")
        self._describe()

    def _describe(self):
        side, index = self.hover
        shown = self.view.get(side, [])
        if not 0 <= index < len(shown) or shown[index] is None:
            self.info.setText("")
            return
        item = shown[index][0]
        text = item_name(item)
        if self.mode == "trade":
            if side == "theirs":
                text += "      costs %d silver" % self.asks(item)
            else:
                pay = self.pays(item)
                text += "      brings %d silver" % pay if pay > 0 else "      is worth nothing here"
        elif self.mode == "pit" and item in TANNING["leather"]:
            k = TANNING["leather"][item]
            text += "      gives %d piece%s of leather" % (k, "" if k == 1 else "s")
        self.info.setText(text)
