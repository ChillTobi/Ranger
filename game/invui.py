"""The pack: a grid of places with small 3D models, the four places for what the ranger wears, the
herb bag if he has one, the belt with its small things, the purse and the belt pouch (two things to
eat or to tend a wound with, used with a key of their own), the quiver, and details and actions for
the chosen thing."""
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame
from panda3d.core import TransparencyAttrib

from .icons import icon_model
from .inventory import BAG_SLOTS, BULLETS, COLUMNS, QUICK, QUIVER_PLACES, SLOTS, WORN, quick_fits
from .stats import BELT
from .craftui import effect_text
from .items import HELD_AS, ITEMS, item_name
from .stats import AXE_UPGRADES, BOW_UPGRADES, FIRE, QUIVER, WATER, WEAR_SLOTS
from .ui import GOLD, PARCH, PARCH_DIM, SLOT, SLOT_HI

CELL = 0.160
SIZE = 0.150
GRID_X = -1.24
GRID_Y = 0.40
WORN_X = -0.12              # the middle of the column of worn things
WORN_SIZE = 0.118            # (smaller than the pack's places: seven of them stand above the belt)
WORN_PITCH = 0.127
BAG_CELL = 0.096
BAG_SIZE = 0.090
BAG_Y = -0.505
# every place has a number: first the pack, then the herb bag, then what is worn, then the belt
# (the small things, the purse), the two places of the belt pouch, and the places of the quiver
BELT_UI = BELT + ("coin",)
BAG0 = SLOTS
WORN0 = SLOTS + BAG_SLOTS
BELT0 = WORN0 + len(WORN)
QUICK0 = BELT0 + len(BELT_UI)
QUIVER0 = QUICK0 + QUICK
PLACES = QUIVER0 + QUIVER_PLACES
WEARABLE = WORN
BELT_CELL = 0.100
BELT_SIZE = 0.092
BELT_X = -0.15              # the middle of the first place on the belt
BELT_Y = -0.545
QUICK_X = BELT_X + len(BELT_UI) * BELT_CELL + 0.06
QUIVER_X = QUICK_X + QUICK * BELT_CELL + 0.06


class InventoryScreen:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.45), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("inventory")
        th.panel(self.root, (-1.30, 1.26, -0.68, 0.60))
        th.label(self.root, "Pack", (GRID_X, 0.475), 0.085, GOLD, title=True)
        self.coins = th.label(self.root, "", (GRID_X + COLUMNS * CELL - 0.01, 0.495), 0.046, PARCH_DIM, "right")
        self.buttons = []
        self.models = [None] * PLACES
        self.counts = []
        self.marks = []
        self.sizes = []
        for i in range(PLACES):
            if i < BAG0:
                size = SIZE
                cx = GRID_X + (i % COLUMNS) * CELL + SIZE * 0.5
                cy = GRID_Y - (i // COLUMNS) * CELL - SIZE * 0.5
            elif i < WORN0:
                size = BAG_SIZE
                cx = GRID_X + (i - BAG0) * BAG_CELL + BAG_SIZE * 0.5
                cy = BAG_Y
            elif i < BELT0:
                size = WORN_SIZE
                cx = WORN_X
                cy = GRID_Y - WORN_SIZE * 0.5 - (i - WORN0) * WORN_PITCH
            elif i < QUICK0:
                size = BELT_SIZE
                cx = BELT_X + (i - BELT0) * BELT_CELL
                cy = BELT_Y
            elif i < QUIVER0:
                size = BELT_SIZE
                cx = QUICK_X + (i - QUICK0) * BELT_CELL
                cy = BELT_Y
            else:
                size = BELT_SIZE
                cx = QUIVER_X + (i - QUIVER0) * BELT_CELL
                cy = BELT_Y
            self.sizes.append(size)
            h = size * 0.5
            mark = DirectFrame(parent=self.root, frameColor=GOLD, pos=(cx, 0, cy),
                               frameSize=(-h - 0.006, h + 0.006, -h - 0.006, h + 0.006))
            mark.hide()
            self.marks.append(mark)
            b = DirectButton(parent=self.root, pos=(cx, 0, cy), relief=DGG.FLAT, frameSize=(-h, h, -h, h),
                             frameColor=(SLOT, SLOT_HI, SLOT_HI, SLOT), command=self.select, extraArgs=[i],
                             pressEffect=0, rolloverSound=None, clickSound=None)
            b.setTransparency(TransparencyAttrib.MAlpha)
            b.bind(DGG.B3PRESS, self._right_click, extraArgs=[i])
            b.bind(DGG.ENTER, self._hover, extraArgs=[i])
            b.bind(DGG.EXIT, self._hover, extraArgs=[-1])
            self.buttons.append(b)
            self.counts.append(th.label(self.root, "", (cx + h - 0.010, cy - h + 0.012), 0.040 if size == SIZE else 0.030,
                                        PARCH, "right"))
        # what is worn where
        self.worn_names = []
        for k, (_place, label) in enumerate(WEAR_SLOTS):
            cy = GRID_Y - WORN_SIZE * 0.5 - k * WORN_PITCH
            self.worn_names.append(th.label(self.root, label, (WORN_X, cy - 0.012), 0.030, (0.50, 0.46, 0.38, 1.0),
                                            "center", shadow=False))
        th.label(self.root, "Worn", (WORN_X, 0.495), 0.046, PARCH_DIM, "center")
        top = BELT_Y + BELT_SIZE * 0.5 + 0.012
        th.label(self.root, "Belt", (BELT_X - BELT_SIZE * 0.5, top), 0.030, PARCH_DIM)
        self.quick_title = th.label(self.root, "Belt pouch", (QUICK_X - BELT_SIZE * 0.5, top), 0.030, PARCH_DIM)
        self.quiver_title = th.label(self.root, "Quiver", (QUIVER_X - BELT_SIZE * 0.5, top), 0.030, PARCH_DIM)
        self.bag_title = th.label(self.root, "Herb bag", (GRID_X, BAG_Y + BAG_SIZE * 0.5 + 0.012), 0.030, PARCH_DIM)
        # ---- details
        dx = 0.04
        self.d_name = th.label(self.root, "", (dx, 0.36), 0.060, GOLD)
        self.d_kind = th.label(self.root, "", (dx, 0.30), 0.038, PARCH_DIM)
        self.d_text = th.label(self.root, "", (dx, 0.22), 0.042, PARCH, wrap=18.5)
        self.d_stats = th.label(self.root, "", (dx, -0.08), 0.040, PARCH_DIM, wrap=27.0)
        self.b_use = th.button(self.root, "Use", (dx + 0.21, -0.265), self.use, width=0.40, scale=0.046)
        self.b_drop = th.button(self.root, "Drop", (dx + 0.63, -0.265), self.drop, width=0.36, scale=0.046)
        # two more buttons for what only some things offer: the knife opens the crafting, food and
        # remedies can be put into the belt pouch
        self.b_more = [th.button(self.root, "", (dx + 0.21 + k * 0.42, -0.375), self.more, width=0.40, scale=0.042,
                                 extra=[k]) for k in range(2)]
        self.more_does = [None, None]
        self.preview_holder = self.root.attachNewNode("preview")
        self.preview_holder.setPos(1.04, 0, 0.40)
        self.preview = None
        self.hint = th.label(self.root, "", (-0.02, -0.640), 0.034, PARCH_DIM, "center")
        self.selected = 0
        self.hovered = -1
        self.is_open = False
        self.spin = 0.0
        self._fit = {}
        self.dim.hide()
        self.root.hide()

    # ------------------------------------------------------------------ item models in 2D
    def _make_model(self, item, size):
        """A small lit 3D model of an item, scaled to fit a square of `size`."""
        return icon_model(self.game.gfx, item, size)

    # ------------------------------------------------------------------ the places
    def entry(self, i):
        """What lies in place i: [item, count] or None."""
        inv = self.game.player.inventory
        if i < BAG0:
            return inv.slots[i]
        if i < WORN0:
            return inv.bag[i - BAG0] if inv.bag_owned else None
        if i >= QUIVER0:
            return inv.quiver[i - QUIVER0]
        if i >= QUICK0:
            return inv.quick[i - QUICK0]
        if i >= BELT0:
            item = BELT_UI[i - BELT0]
            if item == "coin":
                return ["coin", inv.coins] if inv.coins else None
            return [item, 1] if inv.belt[item] else None
        item = inv.worn[WORN[i - WORN0]]
        return None if item is None else [item, 1]

    # ------------------------------------------------------------------ open / close
    def open(self):
        g = self.game
        self.is_open = True
        self.dim.show()
        self.root.show()
        self.hint.setText("Click to choose   %s or right click: use / wield / wear   R: drop   %s or Esc: close" % (
            g.key_label("use"), g.key_label("pack")))
        self.quick_title.setText("Belt pouch  (%s, %s)" % (g.key_label("quick1"), g.key_label("quick2")))
        if self.entry(self.selected) is None:
            for i in range(PLACES):
                if self.entry(i) is not None:
                    self.selected = i
                    break
        self.refresh()

    def close(self):
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    def refresh(self):
        g = self.game
        inv = g.player.inventory
        for i in range(BAG0, WORN0):
            if inv.bag_owned:
                self.buttons[i].show()
            else:
                self.buttons[i].hide()
        if inv.bag_owned:
            self.bag_title.show()
        else:
            self.bag_title.hide()
        for i in range(PLACES):
            s = self.entry(i)
            old = self.models[i]
            if old is not None:
                old[1].removeNode()
                self.models[i] = None
            if WORN0 <= i < BELT0:
                if s is None:
                    self.worn_names[i - WORN0].show()
                else:
                    self.worn_names[i - WORN0].hide()
            if s is None:
                self.counts[i].setText("")
                self.marks[i].hide()
                continue
            item, count = s
            node = self._make_model(item, self.sizes[i])
            node.reparentTo(self.buttons[i])
            self.models[i] = (item, node)
            self.counts[i].setText(str(count) if ITEMS[item]["stack"] > 1 else "")
            if ITEMS[item]["kind"] == "ammo":        # (the arrows that go on the string: those in the quiver)
                held = i >= QUIVER0 and item == g.player.nocked()
            else:
                held = HELD_AS.get(item, item) == g.player.weapon and (i < WORN0 or BELT0 <= i < QUICK0)
            if held:
                self.marks[i].show()
                self.marks[i]["frameColor"] = GOLD
            else:
                self.marks[i].hide()
        self.coins.setText("Silver: %d" % inv.count("coin"))
        t, h = inv.quiver_total(), QUIVER["holds"]
        self.quiver_title.setText("Quiver  (%d of %d)" % (t, h) if t <= h else "Quiver  (%d, full)" % t)
        self._show_details()

    def _current(self):
        i = self.hovered if self.hovered >= 0 else self.selected
        return i, self.entry(i)

    def _more(self, *does):
        """Set the two extra buttons: (label, what it does) each, or nothing."""
        for k, b in enumerate(self.b_more):
            if k < len(does) and does[k] is not None:
                b["text"] = does[k][0]
                self.more_does[k] = does[k][1]
                b.show()
            else:
                self.more_does[k] = None
                b.hide()

    def _show_details(self):
        self._details()
        self._fit_details()

    # where the text of the details may go: from the description's first line down to above the buttons
    TEXT_TOP, TEXT_BOTTOM, STATS_Y = 0.22, -0.215, -0.08

    def _fit_details(self):
        """The description, and the stats below it (where they were, or lower when the description is long),
        made smaller step by step until both end above the buttons: a long text never runs over them."""
        def rows(lab):
            return lab.textNode.getNumRows() if lab.textNode.getText() else 0

        for k in (1.0, 0.92, 0.85, 0.78, 0.72, 0.66, 0.60):
            self.d_text.setScale(0.042 * k)
            self.d_text.setWordwrap(18.5 / k)
            self.d_stats.setScale(0.040 * k)
            self.d_stats.setWordwrap(27.0 / k)
            lh_d = self.d_text.textNode.getLineHeight() * 0.042 * k
            lh_s = self.d_stats.textNode.getLineHeight() * 0.040 * k
            end = self.TEXT_TOP - (rows(self.d_text) - 1) * lh_d     # the description's last line
            y = min(self.STATS_Y, end - lh_d * 1.25) if rows(self.d_text) else self.STATS_Y
            bottom = y - max(rows(self.d_stats) - 1, 0) * lh_s - lh_s * 0.3
            if bottom >= self.TEXT_BOTTOM:
                break
        self.d_stats.setPos(self.d_stats.getPos()[0], y)

    def _details(self):
        g = self.game
        th = g.theme
        inv = g.player.inventory
        for i, b in enumerate(self.buttons):
            b["frameColor"] = ((0.26, 0.20, 0.13, 0.96) if i == self.selected else SLOT, SLOT_HI, SLOT_HI, SLOT)
        i, s = self._current()
        if self.preview is not None:
            self.preview.removeNode()
            self.preview = None
        if s is None:
            self.d_name.setText("")
            self.d_kind.setText("")
            if i == QUIVER0 + QUIVER_PLACES - 1:
                self.d_text.setText("The quiver's pouch for musket bullets is empty. It holds %d bullets, whatever "
                                    "arrows are in the quiver: choose bullets in your pack and put them in."
                                    % QUIVER["bullets"])
            elif i >= QUIVER0:
                self.d_text.setText("This place of the quiver is empty. Only arrows in the quiver can be shot: choose "
                                    "arrows in your pack and put them in. It holds %d arrows in all, but always %d of "
                                    "each kind, however full it is; and in a pouch of its own %d musket bullets. It "
                                    "cannot be filled while somebody is after you."
                                    % (QUIVER["holds"], QUIVER["each"], QUIVER["bullets"]))
            elif i >= QUICK0:
                self.d_text.setText("This place of the belt pouch is empty. Choose something to eat or a remedy in "
                                    "your pack and put it in the pouch: the key %s then uses it without opening "
                                    "the pack." % g.key_label("quick%d" % (i - QUICK0 + 1)))
            elif i >= BELT0:
                self.d_text.setText("Your purse is empty." if BELT_UI[i - BELT0] == "coin" else
                                    "Nothing hangs here. A knife, flint and steel, a pipe and a water bottle go on "
                                    "the belt: they take no place in the pack.")
            elif i >= WORN0:
                self.d_text.setText("Nothing is worn here. Choose a thing in your pack that can be worn, and put it on.")
            elif i >= BAG0:
                self.d_text.setText("An empty pocket of the herb bag: for herbs, berries, resin and linen.")
            else:
                self.d_text.setText("An empty place in your pack." if inv.free_slots() < SLOTS else "Your pack is empty.")
            self.d_stats.setText("")
            th.set_enabled(self.b_use, False)
            th.set_enabled(self.b_drop, False)
            self.b_use["text"] = "Use"
            self._more()
            return
        item, count = s
        d = ITEMS[item]
        kind = d["kind"]
        self.d_name.setText(d["name"])
        kinds = {"weapon": "Weapon", "ammo": "Ammunition", "bullet": "Ammunition", "food": "Food and remedies", "loot": "Goods",
                 "coin": "Coin", "tool": "Tool", "bottle": "Drink", "armor": "Armour", "amulet": "Amulet",
                 "boots": "Boots", "cloak": "Cloak", "shield": "Shield", "hat": "Headgear", "legs": "Legs", "blanket": "Gear", "wood": "Firewood", "stuff": "Supplies",
                 "bait": "Bait", "remedy": "Remedy", "trap": "Trap", "rocket": "Fireworks"}
        worn = WORN0 <= i < BELT0
        on_belt = i >= BELT0
        in_quiver = i >= QUIVER0
        where = ", worn" if worn else (", in the quiver" if in_quiver else (
            ", in the belt pouch" if i >= QUICK0 else (", on the belt" if on_belt else "")))
        self.d_kind.setText(kinds.get(kind, "") + where + ("   x %d" % count if count > 1 else ""))
        self.d_text.setText(d["desc"])
        stats = []
        does = effect_text(item)
        if does:
            stats.append(does[0].upper() + does[1:])
        if kind in ("loot",):
            stats.append("Worth %d silver each" % d["value"])
        p = g.player
        if item == "bottle":
            stats.append("%d of %d drinks" % (p.bottle, WATER["bottle_drinks"]))
        if item == "flare":
            stats.append("%s of light left" % p.flare_time())
        if item == "wood":
            stats.append("A fire takes %d" % FIRE["build_wood"])
        if item in p.edge:
            stats.append("Its edge is %s (%d %%)" % (p.edge_word(item), round(p.edge[item] * 100)))
        if item == "bow" and p.bow_ups:
            stats.append("It has " + " and ".join(BOW_UPGRADES[u]["name"] for u in sorted(p.bow_ups)))
        if item == "axe" and p.axe_ups:
            stats.append("It has " + " and ".join(AXE_UPGRADES[u]["name"] for u in sorted(p.axe_ups)))
        held = HELD_AS.get(item, item)
        if held == g.player.weapon:
            stats.append("In your hand")
        if kind == "ammo":
            if not in_quiver:
                stats.append("In the pack: only arrows in the quiver can be shot")
            elif item == p.nocked():
                stats.append("These go on the string")
            else:
                stats.append("%s puts them on the string" % g.key_label("arrows"))
        if kind == "bullet":
            stats.append("In the quiver's pouch: %d of %d" % (inv.bullets(), QUIVER["bullets"]))
        if item == "musket":
            stats.append("Loaded" if p.musket_loaded else "Not loaded")
        if on_belt and i < QUICK0:
            stats.append("What is on the belt cannot be dropped")
        self.d_stats.setText("     ".join(stats))
        can_use = (kind in ("weapon", "food", "tool", "bottle", "blanket", "wood", "remedy", "trap", "rocket") and item not in ("pot", "hammer")) \
            or kind in WEARABLE or (kind == "ammo" and not (in_quiver and item == p.nocked())) \
            or (kind == "bullet" and not in_quiver)
        text = {"weapon": "Wield" if held != g.player.weapon else "Put away",
                "food": "Eat" if item not in ("potion", "rose_tea", "moon_ward", "wine", "ale_bottle", "ale_mug") else "Drink",
                "tool": "Take in hand" if held != g.player.weapon else "Put away",
                "bottle": "Drink", "blanket": "Sleep", "wood": "Lay a fire", "trap": "Set it up", "rocket": "Set it in the ground",
                "remedy": "Drink" if item in ("antidote", "acorn_brew", "fen_draught") else
                ("Rub it on" if item == "bog_salve" else "Use")}.get(kind, "Use")
        if kind in WEARABLE:
            text = "Take off" if worn else "Put on"
        elif item == "whetstone":
            text = "Sharpen blades"
        elif item == "pipe":
            text = "Take in hand" if held != g.player.weapon else "Put away"
        elif kind == "ammo":
            text = ("On the string" if item == p.nocked() else "Shoot these") if in_quiver else "Into the quiver"
        elif kind == "bullet":
            text = "In the quiver" if in_quiver else "Into the quiver"
        self.b_use["text"] = text
        th.set_enabled(self.b_use, can_use)
        th.set_enabled(self.b_drop, not on_belt)
        # what only some things offer
        if item == "knife":
            self._more(("Craft", "craft"))
        elif in_quiver:
            self._more(("Into the pack", "unquiver"))
        elif i >= QUICK0:
            self._more(("Into the pack", "unquick"), ("Change places", "swap") if QUICK > 1 else None)
        elif i < WORN0 and quick_fits(item):
            self._more(*[("Belt pouch: %s" % g.key_label("quick%d" % (k + 1)), "quick%d" % k) for k in range(QUICK)])
        else:
            self._more()
        self.preview = self._make_model(item, 0.30)
        self.preview.reparentTo(self.preview_holder)

    # ------------------------------------------------------------------ input
    def _hover(self, index, event=None):
        self.hovered = index
        self._show_details()

    def _right_click(self, index, event=None):
        self.selected = index
        self.use()

    def select(self, index):
        self.selected = index
        self._show_details()
        self.game.sound.play("ui_click")

    def key(self, name):
        if name in ("use", "enter"):
            self.use()
        elif name == "r":
            self.drop()
        else:
            step = {"left": -1, "right": 1, "up": -COLUMNS, "down": COLUMNS}.get(name)
            if step is not None:
                self.hovered = -1
                self.selected = (self.selected + step) % SLOTS if self.selected < SLOTS else 0
                self._show_details()

    def use(self):
        g = self.game
        p = g.player
        inv = p.inventory
        i = self.selected
        s = self.entry(i)
        if s is None:
            return
        item = s[0]
        kind = ITEMS[item]["kind"]
        if QUICK0 <= i < QUIVER0:
            p.use_quick(i - QUICK0)
        elif WORN0 <= i < BELT0:
            if inv.take_off(WORN[i - WORN0]) is None:
                g.message("There is no room in your pack for it.")
            else:
                g.message("You take off the %s." % ITEMS[item]["name"].lower())
                g.sound.play("pickup", 0.8, pitch=0.85)
                p.pack_changed()
        elif kind in WEARABLE:
            if inv.wear(i) is not None:
                g.message("You put on the %s." % ITEMS[item]["name"].lower())
                g.sound.play("pickup", 0.8, pitch=1.1)
                p.pack_changed()
        elif kind == "ammo":
            if i >= QUIVER0:
                p.set_arrow(item)
            else:
                self._fill_quiver(i)
        elif kind == "bullet" and i < QUIVER0:
            self._fill_quiver(i)
        elif kind == "weapon" or item in ("firestriker", "rod", "pipe", "monocular"):
            w = HELD_AS.get(item, item)
            p.select("fist" if p.weapon == w else w)
        elif kind in ("food", "tool", "bottle", "blanket", "wood", "remedy", "trap", "rocket"):
            p.use_item(item)
            if g.state != "inventory":
                return                          # the blanket, a fire, a trap: the pack was closed for it
        self.refresh()
        g.hud.weapon_changed()

    def _fill_quiver(self, i):
        """Arrows from the pack into the quiver: not while somebody is after the ranger."""
        g = self.game
        inv = g.player.inventory
        s = self.entry(i)
        if g.hunted():
            g.message("Not now: somebody is after you. There is no time to fill the quiver.")
            return
        n = inv.fill_quiver(i)
        if n <= 0:
            if ITEMS[s[0]]["kind"] == "bullet":
                g.message("The quiver's pouch is full of bullets.")
            else:
                g.message("The quiver is full." if any(q is None or q[0] == s[0] for q in inv.quiver[:BULLETS])
                          else "All places of the quiver hold other arrows.")
            return
        g.message("%d %s into the quiver." % (n, item_name(s[0], n).lower()))
        g.sound.play("pickup", 0.8, pitch=1.2)
        g.player.pack_changed()

    def more(self, k):
        """One of the two extra buttons."""
        g = self.game
        inv = g.player.inventory
        does = self.more_does[k]
        i = self.selected
        if does is None or self.entry(i) is None:
            return
        if does == "craft":
            g.close_inventory()
            g.open_work()
            return
        if does == "swap":
            inv.swap_quick()
            self.selected = QUICK0 + (QUICK - 1 - (i - QUICK0))
        elif does == "unquick":
            if not inv.from_quick(i - QUICK0):
                g.message("There is no room in your pack for it.")
        elif does == "unquiver":
            if not inv.from_quiver(i - QUIVER0):
                g.message("There is no room in your pack for them.")
        elif does.startswith("quick"):
            n = int(does[5:])
            rows = inv.slots if i < BAG0 else inv.bag
            if inv.to_quick(n, i if i < BAG0 else i - BAG0, rows):
                g.sound.play("pickup", 0.8, pitch=1.15)
                self.selected = QUICK0 + n
        g.player.pack_changed()
        self.refresh()

    def drop(self):
        g = self.game
        p = g.player
        inv = p.inventory
        i = self.selected
        if self.entry(i) is None:
            return
        if i >= BELT0:
            g.message("Put it into the pack first." if i >= QUICK0 else "What is on your belt stays there.")
            return
        if i >= WORN0:
            place = WORN[i - WORN0]
            item = inv.worn[place]
            if item is None:
                return
            inv.worn[place] = None
            taken = (item, 1)
        else:
            taken = inv.take_slot(i) if i < BAG0 else (inv.take_slot(i - BAG0, rows=inv.bag) if inv.bag_owned else None)
        if taken is None:
            return
        item, count = taken
        g.pickups.drop(item, count, p.feet())
        g.message("Dropped: %s" % (item_name(item, count) + (" (%d)" % count if count > 1 else "")))
        g.sound.play("pickup", 0.9, pitch=0.8)
        p.check_weapon()
        p.pack_changed()
        self.refresh()
        g.hud.weapon_changed()

    def update(self, dt):
        """The chosen item turns slowly in the preview."""
        if self.preview is not None:
            self.spin = (self.spin + dt * 40.0) % 360.0
            self.preview.setH(self.spin)
