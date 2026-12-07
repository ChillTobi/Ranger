"""Cooking: what the ranger knows how to prepare at a fire, on the spit or in the pot. Opened with E
at a burning fire or with the cooking key near one; the fire's wood can be seen to there as well, and
a fire of his own can be put out. (What is made with knife and hands is crafting: see workui.py.)"""
from direct.gui.DirectGui import DirectFrame
from panda3d.core import TransparencyAttrib

import math

from .items import ITEMS, item_name
from .stats import ANY, FIRE, RECIPES, STICK, UPGRADES
from .ui import GOLD, GREY, PARCH, PARCH_DIM, RED

ROWS = 7
ROW_H = 0.128
TOP = 0.36
LEFT = -1.04
VERB = {"fire": "Roast", "pot": "Cook", "craft": "Make"}


def have(game, what):
    """How much of an ingredient the ranger has ("water": drinks in his bottle; "any hide", "any
    fur": all the kinds that will do, together)."""
    p = game.player
    if what == "water":
        return p.bottle if p.inventory.has("bottle") else 0
    if what == "fire":
        return 1 if fire_close(game) else 0
    if what == "anvil":
        return 1 if game.anvil.near(p.x, p.y) else 0
    if what == "forge":
        return 1 if game.forge.lit and game.forge.near(p.x, p.y) else 0
    if what == "hammer":
        return 1 if p.inventory.has("hammer") else 0
    if what in ANY:
        return sum(p.inventory.count(i) for i in ANY[what]["items"])
    return p.inventory.count(what)


def fire_close(game):
    """Does a fire burn right beside the ranger (to harden wood in)?"""
    p = game.player
    return any(f.lit and math.hypot(f.pos[0] - p.x, f.pos[1] - p.y) < STICK["fire_reach"] and abs(f.pos[2] - p.z) < 2.0
               for f in game.world.fires)


def need_name(what, n=1):
    """What an ingredient is called in a list of what a recipe takes."""
    if what == "water":
        return "Water"
    if what == "fire":
        return "A burning fire close by"
    if what == "anvil":
        return "The anvil at the camp close by"
    if what == "forge":
        return "The forge at the camp, lit"
    if what == "hammer":
        return "A hammer (not used up)"
    if what in ANY:
        return ANY[what]["name" if n == 1 else "plural"]
    return item_name(what, n)


def _use_up(game, what, n):
    p = game.player
    if what in ("fire", "anvil", "hammer", "forge"):
        return                                  # (the fire, the forge, the anvil and the hammer are not used up)
    if what == "water":
        p.bottle -= n
    elif what in ANY:
        for i in ANY[what]["items"]:            # (the first kinds first)
            n -= p.inventory.remove(i, n)
            if n <= 0:
                break
    else:
        p.inventory.remove(what, n)


def tool_of(key):
    """The tool a recipe that is an upgrade is done to: "bow" or "axe"."""
    return RECIPES[key].get("tool", "bow")


def done(game, key):
    """Has a thing that is done only once (to the bow or the axe) been done already?"""
    return RECIPES[key].get("upgrade") in game.player.upgrades(tool_of(key))


def make(game, key, times=1):
    """Use up what a recipe takes and give what it gives, `times` over. Returns (item, how many).
    A recipe that does something to the bow or the axe gives (that tool, 1) and is done once."""
    p = game.player
    inv = p.inventory
    r = RECIPES[key]
    if r.get("upgrade"):
        tool = tool_of(key)
        for what, n in r["needs"].items():
            _use_up(game, what, n)
        p.upgrades(tool).add(r["upgrade"])
        p.axe_changed() if tool == "axe" else p.bow_changed()
        game.flags["made_" + key] = True
        p.pack_changed()
        return tool, 1
    item, count = r["gives"]
    for what, n in r["needs"].items():
        _use_up(game, what, n * times)
    if isinstance(count, tuple):                # (at least, at most): what a hide gives depends on the hide
        made = sum(game.rng.randint(count[0], count[1]) for _ in range(times))
    else:
        made = count * times
    left = inv.add(item, made)
    if left:
        game.pickups.drop(item, left, p.feet())
    game.flags["made_" + key] = True
    p.pack_changed()
    return item, made


def upgrade_text(name, tool="bow"):
    """What something done to the bow or the axe brings, in a few words."""
    u = UPGRADES[tool][name]
    parts = []
    if tool == "axe":
        if "damage" in u:
            parts.append("its blows strike %d %% harder" % round((u["damage"] - 1.0) * 100.0))
        if "wear" in u:
            parts.append("its edge wears down %d %% slower" % round((1.0 - u["wear"]) * 100.0))
        return ", ".join(parts)
    if "damage" in u:
        parts.append("arrows strike %d %% harder" % round((u["damage"] - 1.0) * 100.0))
    if "speed" in u:
        parts.append("fly %d %% faster" % round((u["speed"] - 1.0) * 100.0))
    if "draw" in u:
        parts.append("the bow is drawn in %d %% less time" % round((1.0 - u["draw"]) * 100.0))
    if "nock" in u:
        parts.append("the next arrow is on the string %d %% sooner" % round((1.0 - u["nock"]) * 100.0))
    return ", ".join(parts)


def effect_text(item):
    """What a thing does when it is eaten or used, in a few words."""
    d = ITEMS[item]
    parts = []
    if d.get("heal_now"):
        parts.append("heals %d at once" % d["heal_now"])
    if d.get("heal"):
        parts.append("heals %d over %d s" % (d["heal"], d.get("time", 8)))
    if d.get("stamina"):
        parts.append("%d stamina" % d["stamina"])
    buff = d.get("buff")
    if buff:
        what, factor, seconds = buff
        t = "%d min" % round(seconds / 60.0)
        if what == "attack":
            parts.append("blows %d %% harder for %s" % (round((factor - 1.0) * 100.0), t))
        elif what == "tough":
            parts.append("blows hurt %d %% less for %s" % (round((1.0 - factor) * 100.0), t))
        elif what == "clot":
            parts.append("no new bleeding wounds for %s" % t)
        else:
            parts.append("stamina back %d %% faster for %s" % (round((factor - 1.0) * 100.0), t))
    for c in d.get("cures", ()):
        parts.append("stops bleeding" if c == "bleeding" else "cures poison")
    w = d.get("wear", {})
    worse = {"quiet": "you are heard %d %% further", "sprint": "running costs %d %% more stamina",
             "fall": "a hard landing hurts %d %% more", "hide": "you are seen %d %% further"}
    for what, text in (("protect", "takes %d %% off every blow and arrow"), ("quiet", "you are heard %d %% less far"),
                       ("sprint", "running costs %d %% less stamina"), ("fall", "a hard landing hurts %d %% less"),
                       ("hide", "you are seen %d %% less far"), ("ward", "half of the bleeding and the poison is warded off"),
                       ("warm", "a sleep without a fire gives %d more health"),
                       ("keen", "arrows strike critically %d %% more often")):
        if what in w:
            v = w[what]
            n = {"protect": v * 100.0, "warm": v, "keen": (v - 1.0) * 100.0, "ward": 0.0}.get(what, (1.0 - v) * 100.0)
            if what in worse and v > 1.0:
                text, n = worse[what], (v - 1.0) * 100.0
            parts.append(text % round(n) if "%d" in text else text)
    if item == "fire_arrow":
        parts.append("burns what it strikes, lights wood on a fire place, gives light where it lands")
    return ", ".join(parts)


class CraftScreen:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.50), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("craft")
        th.panel(self.root, (-1.12, 1.12, -0.72, 0.66))
        self.title = th.label(self.root, "", (LEFT, 0.525), 0.080, GOLD, title=True)
        self.fire_text = th.label(self.root, "", (1.04, 0.565), 0.040, PARCH_DIM, "right")
        self.b_wood = th.button(self.root, "", (0.77, 0.485), self.add_wood, width=0.54, scale=0.040, height=0.062)
        self.b_douse = th.button(self.root, "Put the fire out", (0.21, 0.485), self.douse, width=0.54, scale=0.040,
                                 height=0.062)
        self.rows = []
        for i in range(ROWS):
            y = TOP - i * ROW_H
            name = th.label(self.root, "", (LEFT, y), 0.050, GOLD)
            needs = th.label(self.root, "", (LEFT + 0.02, y - 0.050), 0.036, PARCH_DIM)
            gives = th.label(self.root, "", (0.70, y - 0.004), 0.034, PARCH_DIM, "right")
            b = th.button(self.root, "", (0.88, y - 0.018), self.make, width=0.30, scale=0.040, extra=[i], height=0.066)
            self.rows.append((name, needs, gives, b))
        self.info = th.label(self.root, "", (0.0, -0.565), 0.040, PARCH, "center")
        self.hint = th.label(self.root, "", (LEFT, -0.665), 0.034, PARCH_DIM)
        self.b_close = th.button(self.root, "Done", (0.86, -0.645), self.close_clicked, width=0.34, scale=0.044)
        self.b_page = th.button(self.root, "More", (0.43, -0.645), self.next_page, width=0.44, scale=0.040)
        self.page = 0
        self.fire = None
        self.shown = []                 # the recipes in the rows
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    # ------------------------------------------------------------------ what can be made
    def known(self, where=("fire", "pot")):
        """The recipes the ranger knows, in the order of the stats file."""
        got = self.game.recipes
        return [key for key, r in RECIPES.items() if (r.get("known") or key in got) and r["where"] in where]

    def have(self, what):
        return have(self.game, what)

    def can(self, key):
        """(True, "") if the thing can be made right now, else (False, why not)."""
        r = RECIPES[key]
        p = self.game.player
        burning = self.fire is not None and self.fire.lit
        if r["where"] in ("fire", "pot") and not burning:
            return False, "needs a burning fire" + (" and the pot" if r["where"] == "pot" else "")
        if r["where"] == "pot" and not self.fire.pot_hangs():
            return False, "needs a pot and spoon"
        for what, n in r["needs"].items():
            if self.have(what) < n:
                if what == "water":
                    if not p.inventory.has("bottle"):
                        return False, "needs a water bottle"
                    return False, "the bottle is empty" if p.bottle <= 0 else "not enough water in the bottle"
                if what in ("fire", "anvil", "hammer", "forge"):
                    return False, {"fire": "needs a burning fire close by", "anvil": "needs the anvil at the camp",
                                   "hammer": "needs a hammer",
                                   "forge": "needs the forge at the camp, lit" if not self.game.forge.lit
                                   else "stand at the forge"}[what]
                return False, "not enough %s" % need_name(what, 2).lower()
        return True, ""

    # ------------------------------------------------------------------ open / close
    def open(self, fire=None):
        g = self.game
        self.fire = fire
        self.title.setText("At the fire" if fire is not None else "Cooking")
        self.hint.setText("%s or Esc: close" % g.key_label("craft"))
        self.info.setText("" if fire is not None else "Stand by a burning fire to cook: these are what you know.")
        self.page = 0
        self.is_open = True
        self.dim.show()
        self.root.show()
        self.refresh()

    def close(self):
        self.fire = None
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    def close_clicked(self):
        self.game.close_craft()

    # ------------------------------------------------------------------ drawing
    def refresh(self):
        g = self.game
        th = g.theme
        p = g.player
        fire = self.fire
        if fire is None:
            self.fire_text.setText("")
            self.b_wood.hide()
            self.b_douse.hide()
        elif fire.kept:
            self.fire_text.setText("This fire is kept burning.")
            self.b_wood.hide()
            self.b_douse.hide()
        else:
            self.fire_text.setText("The wood will burn for %s more." % fire.time_left() if fire.lit
                                   else "The fire is out.")
            n = p.inventory.count("wood")
            self.b_wood["text"] = "Put wood on (%d)" % n
            self.b_wood.show()
            th.set_enabled(self.b_wood, n > 0 and fire.fuel + FIRE["seconds_per_wood"] <= FIRE["max_seconds"])
            self.b_douse.show()
            th.set_enabled(self.b_douse, fire.lit)
        known = self.known()
        pages = max(1, (len(known) + ROWS - 1) // ROWS)
        self.page %= pages
        self.shown = known[self.page * ROWS:(self.page + 1) * ROWS]
        if pages > 1:
            self.b_page["text"] = "More (page %d of %d)" % (self.page + 1, pages)
            self.b_page.show()
        else:
            self.b_page.hide()
        for i, (name, needs, gives, b) in enumerate(self.rows):
            if i >= len(self.shown):
                name.setText("")
                needs.setText("")
                gives.setText("")
                b.hide()
                continue
            key = self.shown[i]
            r = RECIPES[key]
            ok, why = self.can(key)
            name.setText(r["name"])
            name["fg"] = GOLD if ok else GREY
            parts = []
            for what, n in r["needs"].items():
                parts.append("%s %d/%d" % (need_name(what, n), self.have(what), n))
            text = "   ".join(parts)
            needs.setText(text if ok or not why.startswith("needs") else text + "      " + why)
            needs["fg"] = PARCH_DIM if ok else (RED if why.startswith("needs") else GREY)
            gives.setText(effect_text(r["gives"][0]))
            b.show()
            verb = VERB[r["where"]]
            if key == "roast_meat" and ok:
                verb = "Roast all"
            b["text"] = verb
            th.set_enabled(b, ok)

    # ------------------------------------------------------------------ doing
    def next_page(self):
        self.page += 1
        self.info.setText("")
        self.refresh()

    def add_wood(self):
        g = self.game
        fire = self.fire
        if fire is None or fire.kept:
            return
        if g.player.inventory.count("wood") < 1 or fire.add_wood(1) < 1:
            return
        g.player.inventory.remove("wood", 1)
        g.sound.play("hit_wood", 0.5, fire.pos, 0.8)
        self.info.setText("You lay a branch on the fire." if fire.lit else "You lay a branch on the ashes.")
        self.refresh()

    def douse(self):
        """Put the fire out (a fire of the ranger's own, or one of the old fire places)."""
        g = self.game
        fire = self.fire
        if fire is None or fire.kept or not fire.lit:
            return
        if not g.douse_fire(fire):
            self.info.setText("You need water in your bottle to put the fire out.")
            return
        g.close_craft()

    def make(self, index):
        if index >= len(self.shown):
            return
        key = self.shown[index]
        ok, why = self.can(key)
        if not ok:
            self.info.setText(why[0].upper() + why[1:] + ".")
            return
        g = self.game
        r = RECIPES[key]
        times = g.player.inventory.count("raw_meat") if key == "roast_meat" else 1   # all the meat goes on the spit at once
        item, made = make(g, key, times)
        word = {"fire": "roast", "pot": "cook"}[r["where"]]
        self.info.setText("You %s: %s%s." % (word, item_name(item, made), " (%d)" % made if made > 1 else ""))
        g.sound.play("sizzle", pos=(self.fire.pos[0], self.fire.pos[1], self.fire.pos[2] + 0.4))
        if r["where"] == "fire":
            g.flags["roasted"] = True
        elif r["where"] == "pot":
            g.flags["cooked"] = True
        self.refresh()
