"""The quest book (key Q): what the ranger has been asked to do or has set his mind on, and what is
done. The titles stand on the left; a click on one shows on the right what the book says about it."""
from direct.gui.DirectGui import DirectFrame
from panda3d.core import TransparencyAttrib

from .items import item_name
from .stats import FIRE, SELENE_HERBS, SNAKE_QUEST
from .ui import GOLD, GREY, PARCH, PARCH_DIM

# Each quest: an id, a title, and three functions of the game:
#   known(game)  -> has the ranger heard of it?
#   done(game)   -> is it finished?
#   text(game)   -> what the book says about it right now


def _tower_text(g):
    left = g.creatures.hostiles_left()
    if left:
        return ("Garrick says cut-throats sit in the old watchtower north-west of the lake. Drive them out. "
                "%d of them %s still alive." % (left, "is" if left == 1 else "are"))
    return "The watchtower is quiet. Tell Garrick at his camp."


def _caps_text(g):
    n = g.player.inventory.count("mushroom")
    return ("Mira the herb woman, on the south shore of the lake, brews a healing draught from brown-capped forest "
            "mushrooms. Bring her four. You carry %d." % n)


def _meal_text(g):
    have = "You have a pot." if g.player.inventory.has("pot") else "Garrick sells a pot and spoon."
    return ("Garrick taught you two dishes. Meat with wild garlic and potatoes: a drop of water, two pieces of "
            "meat, one of wild garlic, two potatoes. Porridge: two berries, a measure of oats, a drop of water. "
            "Hang the pot over a burning fire (%s at the fire) and cook one of them. %s" % (g.key_label("use"), have))


def _remedy_text(g):
    return ("Mira taught you two remedies. A healing bandage, made with your hands (%s) by a burning fire: "
            "linen, an acorn and two yarrow. It stops bleeding and heals. Anti-poison, boiled in the pot over a fire: linen, a drop of "
            "water, a thistle, yarrow and a dandelion. Make one of them." % g.key_label("craft"))


def _eagle_text(g):
    f = g.flags
    if f.get("stranger_gone"):
        return ("The lookout was empty when you came back: the fire burning, his cloak folded on the log, a "
                "feather on a thong beside it. Three eagles circle over the valley now. Who he was, he never said.")
    if f.get("eagle_freed"):
        return ("The eagle flies again: three of them ride the wind over the valley. Go up to the lookout and "
                "tell the stranger.")
    if f.get("eagle_bound"):
        return ("You bound the wounded eagle's wing. It is too weak to rise: bring it a fish from the lake (the "
                "spring lies where the river starts, high above the fall: follow the water up from the ford).")
    if f.get("eagle_asked"):
        return ("The stranger on the lookout watches the eagles. One of the three lies wounded by the spring where "
                "the river starts, high above the fall: follow the water up from the ford on the trail. It lets "
                "nobody near with empty hands. Bind its wing with a healing bandage, and bring it a fish.")
    return ("A stranger sits by a fire on the lookout and watches the valley. He will not say who he is, nor what "
            "he is waiting for. Perhaps he would say more if he were asked what can be done for him.")


def _arrows_text(g):
    return ("Arrows are made with the knife, wherever you are: choose the knife in your pack and craft. A branch "
            "of firewood, a feather and a lump of pine resin make three. Feathers lie by the water's edge; Garrick "
            "sells them. Resin sits on the trunks of pines, now here, now there. A fire arrow takes five lumps of "
            "resin, two strips of linen, a length of wire, a branch and a feather. Only arrows in the quiver can be "
            "shot: it holds thirty, of two kinds, and is filled from the pack while nobody is after you. The key "
            "%s changes the kind that goes on the string." % g.key_label("arrows"))


def _bow_text(g):
    done = [name for name, flag in (("the backing of hide", "made_bow_backing"), ("the reinforced string", "made_bow_string"))
            if g.flags.get(flag)]
    return ("Two things can be done to the bow, each once, with the knife (craft). A backing of hide: one pot of "
            "hide glue, two deer hides, two lumps of tallow; then its arrows strike a fifth harder and fly faster. "
            "A reinforced string: four hides, one lump of tallow, one fur; then it is drawn quicker. Hide glue is "
            "cooked in the pot: three hides, two lumps of resin, three drinks of water. Any hide but a bear's will "
            "do where no deer hide is asked for; a fur is a rabbit's, a fox's or a wolf's pelt. Tallow is found in "
            "a deer now and then (one or two lumps), in a bear always (four)."
            + (" Done so far: %s." % " and ".join(done) if done else ""))


def _trap_text(g):
    return ("The Paiute trap: a flat stone on three sticks. It takes two lengths of rope and three branches, and "
            "the knife (craft, from the knife in your pack). Rope is cut from hides: one from a rabbit pelt, two or "
            "three from a deer hide, eight from a bear's. Set the trap up, bait it (a carrot for a rabbit, bread "
            "for a duck near the water or a pigeon by the farm, meat bait for a fox, or for a raven by the tower "
            "ruin and the orc post), and go well away: nothing comes while you stand by, "
            "and nothing comes near the camp. A trap falls four times; then it is worn out.")


def _orcs_text(g):
    left = g.creatures.orcs_left()
    if left:
        return ("Beyond the lookout the old road goes on: through a cleft in the rock to the top of the pass, and "
                "along the glacier where the river is born. Past the ice, orcs hold the trail: two with spears "
                "and one with a bow, big, strong and in iron. %d of them %s still alive. Behind them the road "
                "goes down to a far meadow." % (left, "is" if left == 1 else "are"))
    return ("The orcs on the pass are dead. The road over the mountains is open, down to the far meadow and to "
            "whatever lies beyond it.")


def _ice_text(g):
    f = g.flags
    if not f.get("ice_letter"):
        if f.get("ice_found"):
            return ("A dead man lies in the ice far up the glacier, under the upper icefall. He had things with "
                    "him. Look again: there was a letter by his hand.")
        return ("The glacier stands like a table above the trail: a wall of ice all round. In the canyon, where "
                "the trail runs between two such walls, a gully in the northern one leads up on to it. The ice is "
                "wide up there, and it gives the feet little hold. Something dark lies far up it, to the north.")
    pack = "" if "ice_flares" in g.pickups.taken else (" His pack must still lie beyond the bridge of ice, on the "
                                                       "ice south of the canyon.")
    return ("A dead man lies in the ice far up the glacier. The letter that was by his hand:\n\n"
            "\"To the captain of the watch in the valley. The road from the east is closed. The ice has come down "
            "over the old way, and orcs sit on what is left of it. We were four when we set out; I am the last. "
            "The bridge of ice held under me, so I left my pack on its far side and climbed up here to look for a "
            "way round. There is none. Send no one after us. And keep the tower manned: what drove us out of the "
            "east will come over the pass on the day the ice lets it.\"\n\n"
            "There was no captain in the tower when you came to the valley." + pack)


def _herbs_text(g):
    if g.flags.get("selene_herbs"):
        return ("You brought Selene the swamp's herbs. From them she brews a bog myrtle salve, which keeps the "
                "mosquitoes off you for a quarter of an hour, and a fen fire draught, whose pale light hangs about "
                "you for ten minutes and lets you come near the fen fire. She sells them, and brews them for you "
                "from what you bring her.")
    inv = g.player.inventory
    have = ", ".join("%s %d of %d" % (item_name(i, n), min(inv.count(i), n), n) for i, n in SELENE_HERBS["want"])
    return ("Selene wants herbs from the swamp south of her glade: three sprigs of bog myrtle, which grows on the "
            "hummocks, two sundews from the wet moss by the pools, and a bottle of fen fire. The pale lights "
            "drift over the pools at night and go out when somebody comes near: take an empty bottle, and go "
            "ducked and slowly (%s). You have: %s." % (g.key_label("duck"), have))


def _f(*names):
    return lambda g: any(g.flags.get(n) for n in names)


QUESTS = (
    dict(id="camp", title="Smoke over the trees",
         known=lambda g: True, done=_f("hunter_met"),
         text=lambda g: "A camp fire burns by the path, a little north of where you set out. See who keeps it."),
    dict(id="tower", title="Cut-throats in the watchtower",
         known=_f("hunter_met"), done=_f("tower_reward"), text=_tower_text),
    dict(id="roast", title="Meat on the fire",
         known=_f("hunter_met"), done=_f("roasted"),
         text=lambda g: "Garrick offered his fire. Bring down a deer or a rabbit, skin it with your knife and roast "
                        "the meat at a fire (%s at the fire)." % g.key_label("use")),
    dict(id="caps", title="Brown caps for Mira",
         known=_f("mira_met"), done=_f("mira_caps"), text=_caps_text),
    dict(id="spark", title="A fire of your own",
         known=lambda g: True, done=_f("lit_fire"),
         text=lambda g: "Dry branches lie on the forest floor. With %d of them you can lay a fire wherever there is "
                        "room (use the firewood in your pack); flint and steel or a burning flare set it alight. It "
                        "burns down unless you put more wood on. Wood also lies ready at two old fire places: on "
                        "the west shore of the lake and at the edge of the meadow." % FIRE["build_wood"]),
    dict(id="meal", title="A proper meal",
         known=lambda g: bool({"stew", "porridge"} & g.recipes), done=_f("cooked"), text=_meal_text),
    dict(id="remedy", title="Linen and herbs",
         known=lambda g: bool({"bandage", "antidote"} & g.recipes), done=_f("made_bandage", "made_antidote"),
         text=_remedy_text),
    dict(id="pass", title="A light on the mountain",
         known=_f("pass_told", "seen_lookout"), done=_f("stranger_met"),
         text=lambda g: "Garrick has seen a fire burning at night from the lake, high on the mountain in the "
                        "south-east. An old trail leads up there: follow the meadow path to its end and on "
                        "eastward to the cliff, where a cairn marks the climb. See who keeps that fire."),
    dict(id="stranger", title="The third eagle",
         known=_f("stranger_met", "eagle_bound", "eagle_freed"), done=_f("stranger_gone"), text=_eagle_text),
    dict(id="fen", title="Herbs for the witch",
         known=_f("selene_herbs_asked"), done=_f("selene_herbs"), text=_herbs_text),
    dict(id="mine", title="The old mine",
         known=_f("seen_mine", "mine_told"), done=_f("mine_found"),
         text=lambda g: "Behind the watchtower an old cart track leads to a tunnel in the cliff: a silver mine, "
                        "long given up. It is dark in there, and its end stands under water. Whoever dug there "
                        "last may still have with him what he found."),
    dict(id="ice", title="The man in the ice",
         known=_f("seen_ice", "ice_found", "ice_letter"), done=_f("ice_letter"), text=_ice_text),
    dict(id="orcs", title="Iron on the pass",
         known=_f("seen_orcs", "orcs_told", "seen_top"), done=_f("orcs_dead"), text=_orcs_text),
    dict(id="fletch", title="Shafts and feathers",
         known=_f("fletch_told", "made_arrows", "made_fire_arrow"), done=_f("made_arrows", "made_fire_arrow"),
         text=_arrows_text),
    dict(id="trap", title="A trap for small game",
         known=_f("trap_told", "trap_set", "made_trap"), done=_f("trap_caught"), text=_trap_text),
    dict(id="bow", title="A better bow",
         known=_f("bow_told", "made_hide_glue", "made_bow_backing", "made_bow_string"),
         done=lambda g: bool(g.flags.get("made_bow_backing") and g.flags.get("made_bow_string")), text=_bow_text),
    dict(id="bear", title="The bear in the rocks",
         known=_f("seen_cave", "bear_seen", "pass_told"), done=_f("bear_dead"),
         text=lambda g: "A bear has its cave in the cliff north-east of the lake. It keeps close to it, but comes "
                        "to the water to drink. It is strong, and it goes for whoever comes too near: yet it tires, "
                        "and will not follow far. Its hide would be worth a great deal to Garrick."),
    dict(id="purse", title="The pedlar's purse",
         known=_f("purse_told"), done=_f("purse_found"),
         text=lambda g: "Mira says a drowned pedlar's purse lies on the bed of the lake, where it is deepest. "
                        "Swimming, look down and swim forward to dive (%s takes you down, %s up). Mind your "
                        "breath." % (g.key_label("duck"), g.key_label("jump"))),
    dict(id="adders", title="Adders in the grass",
         known=_f("snake_told", "snake_seen"), done=_f("mira_snakes"),
         text=lambda g: "Adders lie in the warm grass of the great meadow beyond the pass. Come close and one "
                        "raises its head and hisses; closer, and it strikes: half its bites carry venom. Mira the "
                        "herb woman wants %d adder skins, for anti-poison and silver. You carry %d."
                        % (SNAKE_QUEST["hides"], g.player.inventory.count("snake_hide"))),
    dict(id="fish", title="A fish for supper",
         known=_f("has_rod"), done=_f("fish_caught"),
         text=lambda g: "Take the rod in your hands (%s). Standing at the water, the left button casts the line; "
                        "look up to cast further. When the float goes under, pull with the left button at once. "
                        "It wants bait: worms from the damp earth by the shore are best, bread crumbs will "
                        "do." % g.key_label("rod")),
)

ROWS = 18
ROW_H = 0.068
TOP = 0.50
LEFT = -1.16
SPLIT = -0.16


class QuestBook:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.55), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("quests")
        th.panel(self.root, (-1.24, 1.24, -0.80, 0.80))
        th.label(self.root, "Quest book", (LEFT, 0.655), 0.085, GOLD, title=True)
        self.count = th.label(self.root, "", (1.16, 0.675), 0.038, PARCH_DIM, "right")
        self.hint = th.label(self.root, "", (0.0, -0.745), 0.036, PARCH_DIM, "center")
        DirectFrame(parent=self.root, frameColor=(0.50, 0.39, 0.20, 0.6), frameSize=(SPLIT, SPLIT + 0.004, -0.68, 0.56))
        self.buttons = []
        for i in range(ROWS):
            b = th.button(self.root, "", ((LEFT + SPLIT) * 0.5 - 0.02, TOP - i * ROW_H), self.select, width=0.94,
                          scale=0.040, extra=[i], height=0.074)
            self.buttons.append(b)
        self.head = th.label(self.root, "", (SPLIT + 0.06, 0.48), 0.058, GOLD)
        self.body = th.label(self.root, "", (SPLIT + 0.06, 0.385), 0.044, PARCH, wrap=29.5)
        self.entries = []
        self.selected = None            # the id of the quest whose text is shown
        self.state = {}                 # quest id -> "open" / "done", as last told to the player
        self.check_t = 0.0
        self.is_open = False
        self.dim.hide()
        self.root.hide()

    # ------------------------------------------------------------------ what is known
    def status(self):
        """[(quest, "open" or "done")] of everything the ranger has heard of, open ones first."""
        g = self.game
        out = []
        for q in QUESTS:
            if q["done"](g):
                out.append((q, "done"))
            elif q["known"](g):
                out.append((q, "open"))
        return [e for e in out if e[1] == "open"] + [e for e in out if e[1] == "done"]

    def reset(self):
        """A new or a loaded game: take things as they are, without announcing them."""
        self.state = {q["id"]: s for q, s in self.status()}
        self.selected = None

    def update(self, dt):
        """Tell the player when something new is written into the book."""
        self.check_t -= dt
        if self.check_t > 0.0:
            return
        self.check_t = 0.5
        g = self.game
        for q, s in self.status():
            old = self.state.get(q["id"])
            if old != s:
                self.state[q["id"]] = s
                if s == "done":
                    g.message("Done: %s." % q["title"])
                    g.sound.play("ui_open", pitch=1.2)
                else:
                    g.message("New in the quest book: %s. (%s)" % (q["title"], g.key_label("quests")))
                    g.sound.play("ui_open", pitch=0.9)
                    self.selected = q["id"]             # the book falls open at the newest entry

    # ------------------------------------------------------------------ the screen
    def open(self):
        g = self.game
        self.entries = self.status()[:ROWS]
        ids = [q["id"] for q, _s in self.entries]
        if self.selected not in ids:
            self.selected = ids[0] if ids else None
        self.hint.setText("Click on a title to read about it      %s or Esc: close" % g.key_label("quests"))
        self.is_open = True
        self.dim.show()
        self.root.show()
        self.refresh()

    def refresh(self):
        g = self.game
        n_open = sum(1 for _q, s in self.entries if s == "open")
        self.count.setText("%d open, %d done" % (n_open, len(self.entries) - n_open) if self.entries else "")
        for i, b in enumerate(self.buttons):
            if i >= len(self.entries):
                b.hide()
                continue
            q, s = self.entries[i]
            b.show()
            b["text"] = q["title"] + ("   (done)" if s == "done" else "")
            b["text_fg"] = GOLD if q["id"] == self.selected else (GREY if s == "done" else PARCH)
        chosen = [e for e in self.entries if e[0]["id"] == self.selected]
        if not chosen:
            self.head.setText("")
            self.body.setText("Nothing is written here yet.")
            return
        q, s = chosen[0]
        self.head.setText(q["title"])
        self.body.setText(q["text"](g) + ("\n\nThis is done." if s == "done" else ""))

    def select(self, index):
        if index < len(self.entries):
            self.selected = self.entries[index][0]["id"]
            self.refresh()

    def close(self):
        self.is_open = False
        self.dim.hide()
        self.root.hide()
