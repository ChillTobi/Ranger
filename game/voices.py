"""The spoken lines. Each person who speaks has his lines here, by name; the dialogue takes its words
from this table, so what is written and what is heard cannot drift apart.

The sound files are not made from noise like the other sounds: `tools/make_voices.py` speaks them
with an offline speech engine (Piper) and writes them to Ranger/voices, together with index.json,
which keeps the words each file was spoken from. The game plays a file only while its words still
match the line here; a changed line stays silent until the script is run again."""
import json
import os
import random

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "voices")

# who: {line: words}
LINES = {
    "garrick": {
        "met": "Well met, ranger. Garrick's the name. These woods were quiet once. Now cut-throats sit in the "
               "old watchtower north of the lake, and honest folk keep to the south shore.",
        "gift": "Take these arrows. You'll want them more than I do.",
        "after_gift": "Bring me pelts and hides and I'll pay in silver, or fletch you more arrows. And roast your "
                      "kills on my fire whenever you like.",
        "tower": "The tower is quiet? You did that alone? Hah! The valley owes you, ranger. Here, it's little enough.",
        "after_tower": "Now then. What else do you need?",
        "back_1": "Back again, ranger. What do you need?",
        "back_2": "Ranger. Good to see you still in one piece. What do you need?",
        "back_3": "Ah, it's you. Come, warm your hands. What do you need?",
        "trade_1": "Have a look. I pay fair for good pelts, and my arrows fly straight.",
        "trade_2": "Take your time. Silver or skins, it's all the same to me.",
        "trade_3": "Whatever you see, it's for sale. Except the pot on the fire.",
        "cook": "A ranger who cannot cook is half a ranger. You need a pot over a fire; I have one to sell. Meat "
                "with wild garlic and potatoes: a drop of water, two pieces of meat, one of wild garlic, two "
                "potatoes. It puts strength into your arm. And porridge: two berries, a measure of oats, a drop of "
                "water. That keeps you on your feet all day.",
        "way_up": "There is an old trail. Follow the meadow path to its end and keep on east, to the cliff: a cairn "
                  "marks where it climbs. It leads along the mountain to a shelf of rock high in the south-east. "
                  "Some nights, down by the lake, I see a fire burning up there. I never went to ask whose it is. "
                  "You cross the river on the way, under the fall, and once more up on the climb. And mind the "
                  "cliff north-east of the lake: a bear has its cave in it.",
        # his advice, in the order he gives it
        "tip_01": "Go low and slow. A crouching ranger is heard late and seen later.",
        "tip_02": "Hold the bow drawn for a hard, true shot. A snapped arrow flies weak and wide.",
        "tip_03": "Catch a blow on your blade in the last moment and the man behind it stumbles.",
        "tip_04": "Roast your meat on my fire. Raw, it does you little good.",
        "tip_05": "Deer bolt long before you reach them. Keep the wind in your face and your knees bent.",
        "tip_06": "Arrows that miss are not lost. Look where they struck and pull them out.",
        "tip_07": "Sleep by a fire. A night in the cold gives you back half of what a warm one does.",
        "tip_08": "Dry branches lie all over the forest floor. Three make a fire; flint and steel light it.",
        "tip_09": "A wound that bleeds wants a bandage, and a cut-throat's knife is seldom clean. Ask Mira.",
        "tip_10": "Wolves growl before they bite: back away when they do, or have fire with you. The bear gives no "
                  "warning: it tires, though, if you run.",
        "tip_11": "A blade wants a whetstone now and then. I sell one. A dull knife gives half the meat and seldom "
                  "a hide.",
        "tip_12": "There are trout in the lake. A rod and a worm, and patience.",
        "tip_13": "Make yourself a rabbit stick: a straight branch, cut flat with a light bend, and hardened in the "
                  "fire. Thrown low, it takes a rabbit's legs from under it. A man it hits in the back of the head "
                  "sleeps a while, unless he wears a helmet.",
        "tip_14": "Ducks keep to the far end of the lake, and they are up and away before you are in bowshot: go "
                  "low, or lay a trap by the water with bread in it. A fox you will see at dusk, if at all. Its "
                  "pelt sells.",
    },
    "mira": {
        "met": "Oh! A ranger. I am Mira. I gather what grows by the water. The white starflower closes wounds. "
               "Here, take a few.",
        "after_gift": "If you find brown-capped mushrooms, bring them. I brew them into something stronger than "
                      "any leaf.",
        "lake_1": "The lake is kind today. What can I do for you?",
        "lake_2": "Mind your step, the bank is soft here. What can I do for you?",
        "lake_3": "Oh, it's you. I was just looking for yarrow. What can I do for you?",
        "camp_1": "The fire is good after a day by the water. What can I do for you?",
        "camp_2": "Sit with us a while, ranger. What can I do for you?",
        "trade_1": "Linen, herbs, a little honey. Take what you need.",
        "trade_2": "Everything in the basket I gathered or made myself.",
        "trade_3": "The draughts are bitter, but they work. Have a look.",
        "brew": "There. Bitter, but it will put you back on your feet. And now you have seen how it is done: four "
                "caps and a drop of water, simmered in a pot. Bring more whenever you like: I pay for them.",
        "lore": "Starflowers grow where the ground is damp, yarrow and dandelions in the open grass, thistles by "
                "the paths, wild garlic under the old trees, wild carrots in the meadow, hemp at the edges of the "
                "wood; worms where the earth is wet by the shore, and duckweed on the still water. Acorns lie under "
                "the oaks, porcini and chanterelles under the trees, and the old apple trees by the camp and in the "
                "meadow still bear. Leave the red caps with the white flecks alone: the fly amanita makes you sick. "
                "High up by the mountain paths, they say, a blue flower grows that shines under the moon. I have "
                "seldom seen it. Beyond the pass, on the great meadow, adders lie in the warm grass: half their "
                "bites carry venom. If you kill one, bring me its skin; for two I give you anti-poison and silver. "
                "And they say a drowned pedlar's purse lies on the bed of the lake, where it is deepest. I never "
                "dived for it.",
        "remedies": "Gladly. A bandage: a strip of linen scalded over a fire, an acorn and two yarrow. It stops the "
                    "bleeding and heals. Against poison: linen, a drop of water, a thistle, yarrow and a dandelion, "
                    "boiled in a pot and strained. And oak brew: three handfuls of acorns boiled in water until it "
                    "is black. It closes a wound, and for a while no blow opens a new one. I sell linen, if you "
                    "have none.",
        "tea": "Wild rose tea. Two handfuls of rose hips in a pot of hot water, and a piece of honeycomb. It warms "
               "you at once and puts the breath back into you. The roses grow by the paths and the water; you know "
               "them by their pink flowers. Honey I can sell you: or ask the wild bees in the old oaks, but light "
               "your pipe first. Smoke makes them gentle.",
        "draught": "Four brown caps and a drop of water, simmered in a pot. That is all.",
    },
}

# how each one sounds (for tools/make_voices.py): the Piper voice and how it is spoken
SPEAKERS = {
    "garrick": dict(model="en_GB-northern_english_male-medium", length_scale=1.10, noise_scale=0.62,
                    noise_w_scale=0.75, pause=0.22, pitch=0.94),
    "mira": dict(model="en_GB-cori-high", length_scale=1.05, noise_scale=0.6, noise_w_scale=0.75, pause=0.20,
                 pitch=1.0),
}

_rng = random.Random()


def line(who, key):
    return LINES[who][key]


def lines(who, prefix):
    """The words of all lines whose names start with prefix, in the order of their names."""
    return [LINES[who][k] for k in sorted(LINES[who]) if k.startswith(prefix + "_")]


def pick(who, prefix, last=None):
    """A line whose name starts with prefix ("back", "trade"), not the same one as last time."""
    keys = sorted(k for k in LINES[who] if k.startswith(prefix + "_"))
    if len(keys) > 1 and last in keys:
        keys.remove(last)
    return _rng.choice(keys)


def key_for(who, words):
    """The name of the line with these words, or None."""
    for k, w in LINES.get(who, {}).items():
        if w == words:
            return k
    return None


def load_index():
    """{who: {line: {"file", "text", "db", "seconds"}}} of the spoken files that still match their
    words, or {} if none have been made."""
    try:
        with open(os.path.join(FOLDER, "index.json"), "r", encoding="utf-8") as f:
            index = json.load(f)
    except (OSError, ValueError):
        return {}
    ok = {}
    for who, lines in index.items():
        for k, e in lines.items():
            if LINES.get(who, {}).get(k) == e.get("text") and os.path.isfile(os.path.join(FOLDER, e["file"])):
                ok.setdefault(who, {})[k] = e
    return ok
