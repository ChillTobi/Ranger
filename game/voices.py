"""The spoken lines. Each person who speaks has his lines here, by name; the dialogue takes its words
from this table, so what is written and what is heard cannot drift apart.

The sound files are not made from noise like the other sounds: `tools/make_voices.py` speaks them
with an offline speech engine (Piper) and writes them to Ranger/voices, together with index.json,
which keeps the words each file was spoken from. The game plays a file only while its words still
match the line here; a changed line stays silent until the script is run again."""
import json
import os
import random

from .stats import CONTEST, SELENE, TANNING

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
    "oswin": {
        "met": "Sit, if you like. Oswin. I ranged these woods for forty years, before my knees said no. Now "
               "I carve, and I watch my girl go to the lake in the morning and come back when the sun gets "
               "low. Mira: you will have met her.",
        "met_2": "I was. And I can still split a log with one blow, so mind your tongue. The hands remember "
                 "a few things. Ask.",
        "back_1": "Still on your feet, ranger? Good. What is it?",
        "back_2": "Ah, the ranger. Sit down, it hurts my neck to look up at you. What is it?",
        "back_3": "Back from the woods, and all your fingers still on. Good. What is it?",
        "stew": "What we always ate. Meat, wild carrots, wild garlic, in the pot over the fire: two pieces "
                "of meat, two carrots, a handful of garlic leaves and a cup of water. With that in your "
                "belly a blow hurts less. Carrots grow in the meadow; you know them by their white heads.",
        "fletch": "You have a knife, so you can make them wherever you are: take the knife out of your pack "
                  "and set to work. A straight dry branch, a goose feather split down the quill, and pine "
                  "resin to hold it all: that makes three arrows. The resin sits on the trunks of the "
                  "pines, now here, now there. And the other kind, a fire arrow: five lumps of resin, two "
                  "strips of linen, a length of wire, a branch and a feather. It burns as it flies and "
                  "gives light where it lands. Only what is in your quiver can be shot: fill it from your "
                  "pack while nobody is after you.",
        "trap": "The way the Paiute do it: a flat stone leaning on three sticks, a cord for a trigger. Two "
                "lengths of rope and three branches, and your knife. Rope you cut from a hide: one from a "
                "rabbit, two or three from a deer, eight from a bear. Bait it: a carrot for a rabbit, bread "
                "for a duck (down by the water, mind), a scrap of meat for a fox. Then go away, well away, "
                "or nothing comes. Not near the camp either. It falls four times before the cord gives out.",
        "bow": "Two things an old bowyer showed me. Lay a hide on its back: boil three hides with two lumps "
               "of resin and three cups of water in the pot, and you have glue. With that, two deer hides "
               "and two lumps of tallow your bow shoots a fifth harder. And twist it a better string: four "
               "hides cut fine, a fur to serve it, tallow to keep the wet out. Then it draws quicker. All "
               "knife work, but for the glue. Tallow you find in a deer now and then, in a bear always.",
        "carving": "An eagle. For the girl. There were three of them over the valley, once; I count two "
                   "these days. It is never quite done: the wings are the hard part.",
        # his tales, in the order he tells them
        "tale_01": "Wolves growl before they bite. Back away and they let you go. Stand your ground and you "
                   "had better have fire with you: a burning flare, a camp fire at your back. They will not "
                   "come near that.",
        "tale_02": "An edge wears. Every blow takes a little of it, wood and stone most of all. A dull "
                   "knife tears the meat and ruins the hide. Garrick sells whetstones; a ranger carries "
                   "one.",
        "tale_03": "The river comes down from the high snow, east of the meadow. Follow the trail to the "
                   "cliff: there is a fall, and a pond under it, and stones to cross by. The trail up the "
                   "mountain fords it above the fall.",
        "tale_04": "Nights are dark in this valley. You see as far as a stone's throw. But a light shows "
                   "from far away: a fire on the mountain, a fire in the tower. Remember that yours shows "
                   "too.",
        "tale_05": "The bear in the cliff north-east of the lake was there before the bandits, and before "
                   "me. Leave it be, or go with a keen axe, a full quiver and a place to run to.",
        "tale_06": "In my day the lookout on the mountain was where we watched for smoke. Somebody keeps a "
                   "fire up there again. He was there when we came. He watches the eagles, they say.",
        "tale_07": "Behind the watchtower an old cart track runs to a hole in the cliff: a silver mine, "
                   "older than the tower. I went in once, with a torch. It ends in black water. I did not "
                   "like it.",
        "tale_08": "The road over the mountains? It goes on behind the lookout, through a cleft, up to the "
                   "ice where the river is born. We did not go further in my day: orcs. Big ones, in iron, "
                   "with spears. If you must, take fire arrows and a keen axe, and do not let them come at "
                   "you from two sides.",
        "tale_09": "Goats live up there, white ones. They see you long before a deer would. Good meat, and "
                   "the horns sell.",
        "tale_10": "A cloak hides you, good boots make you quiet. Garrick has both. What you wear, you "
                   "wear: look into your pack and put it on.",
        "tale_11": "Breath comes back when you stand, and slowly when you walk. Not when you run, not with "
                   "a blade in the air. A man with no breath left cannot strike at all: do not let it come "
                   "to that.",
        "tale_12": "A pipe in the evening is the best of the day. Yours hangs on your belt. And the bees "
                   "like the smoke: with a pipe lit they let you take their honey.",
    },
    "lilly": {
        "met": "You are the ranger my father talks about. I am Lilly. Mira is my mother, Garrick my father, "
               "and the old man on the stump is my grandfather. I scrape their hides, and I shoot better "
               "than all three of them.",
        "met_2": "Try me. Out there stands a peg, eighteen paces from the target. Three arrows each.",
        "fire_1": "The fire is warm tonight. Sit, if you like.",
        "fire_2": "Grandfather is telling his stories again. Sit, if you like.",
        "frame_1": "Mind the hide, it is wet. What is it?",
        "frame_2": "Careful, the knife is sharp and the hide is slippery. What is it?",
        "watch_1": "Come to watch? What is it?",
        "watch_2": "Did you see that one? Right in the gold. What is it?",
        "light": "Not in this light. Tomorrow, while the sun is up.",
        "nobow": "With what? You have no bow.",
        "arrows": "You need three arrows in your quiver for that. Fill it first.",
        "start_prize": "Three arrows each, from the peg. I shoot first, then you. Beat me and %d silver is "
                       "yours. Once a day, mind. I am not made of silver." % CONTEST["prize"],
        "start_honour": "Three arrows each, from the peg. I shoot first, then you. You had my silver today "
                        "already: this one is for the honour.",
        "tan": ("Easy, if you have patience. The pit is behind the first tent, five paces back. Lay up to "
                "three hides in it, with five cups of water from your bottle and five handfuls of acorns: "
                "they turn the water brown and bitter, and that is what tans. Then leave it alone for two "
                "days. A rabbit pelt gives %d piece of leather, a fox %d, a goat or a wolf %d, a deer %d, a "
                "bear %d.")
               % tuple(TANNING["leather"][k] for k in ("pelt", "fox_pelt", "goat_hide", "hide", "bear_hide")),
        "work": "A deer hide. The flesh side has to come clean, every scrap, or it rots in the pit. My arms "
                "know this better than I want them to.",
        # her advice with the bow
        "tip_01": "Do not snatch at the string. Draw, find the gold, breathe out, and let the string go by "
                  "itself.",
        "tip_02": "From eighteen paces an arrow drops a hand's breadth. Aim a little high, or you hit the "
                  "blue.",
        "tip_03": "Hold the draw a moment longer than you want to. A hurried arrow flies wide.",
        "tip_04": "A crouching deer-hunter shoots badly. Stand up for the shot if the beast lets you.",
        "tip_05": "Fetch your arrows. Mine took me a winter to make, and yours did not grow on a tree "
                  "either.",
        "tip_06": "A fox pelt is worth more as leather than raw. So is everything else, if you have two "
                  "days.",
        # what she calls out during a contest (the scores stand in the message, not in her words)
        "call_wait": "Wait your turn!",
        "call_peg": "That one does not count. From the peg!",
        "call_turn": "Your turn: three arrows, from the peg.",
        "call_won": "Well shot, ranger. Here, your silver: you earned it.",
        "call_again": "Again! You had my silver today, though.",
        "call_draw": "Nobody wins. We shoot again some day.",
        "call_lost": "Better luck next time. Fetch your arrows.",
        "call_give_up": "Given up, have you? The contest is off.",
    },
    # Rayna, the scout on the meadow road: only the words in quotes of what is shown are spoken (see spoken())
    "rayna": {
        "met": "A ranger. Good: from the hill I took you for one of the tower's lot. I am Rayna. I scout "
               "the roads for the free towns beyond the pass.",
        "met_nareen": "A ranger. Good: from the hill I took you for one of the tower's lot. I am Rayna. I "
                      "scout the roads for the free towns beyond the pass. That is Nareen; we ride "
                      "together.",
        "back_1": "Ranger. The road is quiet, for now.",
        "back_2": "Still breathing, ranger? Good. Few are, out here.",
        "back_3": "Ranger. Speak, I am listening.",
        "news": "Orcs hold the trail beyond the glacier: three of them, in iron, and one has a bow. Wolves "
                "hunt the high meadows when it gets dark. And the men in the old tower watch the lake path "
                "by day and light their flares at night.",
        "news_light": "Orcs hold the trail beyond the glacier: three of them, in iron, and one has a bow. "
                      "Wolves hunt the high meadows when it gets dark. And the men in the old tower watch "
                      "the lake path by day and light their flares at night. One more thing. Up by the "
                      "glacier trail I saw a blue light in the grass one night, under the moon. I did not "
                      "stop to look; I had orcs behind me.",
        "scar": "An orc's blade, two winters ago, beyond the pass. He did not walk away from it. Next "
                "question.",
        "nareen": "Nareen? She reads a trail the way a priest reads a book, and throws a spear further than "
                  "I can. Six years on the roads together. Whatever she tells you about the time with the "
                  "bear, she is lying.",
        "sword": "You have an archer's hands. Keep them on your bow. A sword wants years, not an afternoon "
                 "on a meadow. But if you ever need one beside you on that pass, ask.",
        "warn": "Mind your words, ranger. I have buried men who talked like that. I will not say it twice.",
        "grudge": "Close enough, ranger. Say what you want, from there.",
        "sorry": "Sorry does not close a cut. But you came back and said it, and that is more than most. "
                 "Mind your words. And your hands.",
    },
    # Nareen, her companion (her first greeting is a nod: no words): only the words in quotes of what is shown are spoken (see spoken())
    "nareen": {
        "met": "Nareen. Rayna does the talking. I do the watching.",
        "back_2": "Ranger.",
        "back_3": "Quiet today. I do not like quiet.",
        "tracks": "Three sets of iron-shod feet on the trail beyond the glacier, one of them lighter: their "
                  "archer. Bear sign by the cave in the north-west, fresh. And somebody walks the shore of "
                  "the lake every morning, alone, in soft shoes. A woman, I think. Not my business.",
        "rayna": "Six years. She has pulled me out of trouble four times. I have pulled her out five. She "
                 "will tell you it is the other way round. She will also tell you about the bear. Do not "
                 "believe a word of it.",
        "spear": "Hold it at the balance, not at the end. Draw back until your shoulder burns, let your hip "
                 "throw it, not your arm, and let go as your hand passes your ear. Aim at the chest. A "
                 "spear forgives nothing.",
        "warn": "Mind your words. Rayna warns people. I usually do not.",
        "sorry": "Rayna forgives. I remember. But you came back to say it. Go on, ranger. Mind your words.",
    },
}

# the stranger on the lookout: a man who waits, and says little
LINES["stranger"] = {
    "met": "So you found the way up. Few do. Warm yourself at the fire, if you are cold. I am only watching.",
    "back_1": "Still here. And so are you. Good.",
    "back_2": "You again. The wind is from the west today. The eagles like that.",
    "back_3": "Sit, if you like. There is nothing to say, and that is fine too.",
    "tower": "The tower is quiet. I saw the crows leave it. That was your doing, I think.",
    "bear": "The cave in the cliff is empty now. The old one lived there long before either of us came. Well. "
            "It is done.",
    "eagle_fed": "You bound its wing? Good. But it has not eaten for days. Bring it a fish from the lake, or "
                 "it will never leave the ground.",
    "freed": "I saw it rise. Three, again. Then there is nothing more to keep me here. Go down and look at "
             "your valley, ranger. It is in good hands.",
    "who": "A man who waits. Names are for those who mean to be remembered.",
    "what": "The valley. The tower, the smoke of the hunter's fire, the water, the eagles going home. And "
            "lately, you.",
    "why": "For something to change. It usually does. Ask me what you can do, if you are the kind who asks.",
    "task": "There is one thing. Three eagles rode the wind over this valley. One has not flown for days. A "
            "bandit's arrow, I think: I saw it come down by the spring, where the river starts, high above "
            "the fall. I am too old for that slope. It lets nobody near with empty hands. Bind its wing with "
            "a healing bandage, and bring it a fish, so that it finds the strength to rise. From the ford on "
            "the trail, climb the mountainside along the water: keep to its northern bank where the rocks are "
            "too steep.",
}

# what the bandits call out (Bandit.bark in npc.py): the same words in four voices; nothing is
# written on the screen for these
BARKS = {
    "spot_1": "There! Get him!",
    "spot_2": "Over here! Someone's sneaking about!",
    "spot_3": "A ranger! Cut him down!",
    "spot_4": "Intruder! To me, lads!",
    "noise_1": "What was that?",
    "noise_2": "Who's there? Show yourself!",
    "noise_3": "Did you hear that?",
    "lost_1": "Where did he go?",
    "lost_2": "Spread out! Find him!",
    "lost_3": "He can't have gone far.",
    "gave_up_1": "Must have been a fox.",
    "gave_up_2": "Nothing. Back to your posts.",
    "gave_up_3": "Bah. Jumping at shadows.",
    "attack_1": "Die!",
    "attack_2": "Come here!",
    "attack_3": "Hold still!",
    "attack_4": "Got you now!",
    "hurt_1": "You'll pay for that!",
    "hurt_2": "Argh! Curse you!",
    "hurt_3": "Is that all you've got?",
    "wake_1": "Ugh. My head.",
    "wake_2": "Who hit me? Where is he?",
}
for _who in ("bandit_1", "bandit_2", "brute", "cutthroat"):
    LINES[_who] = dict(BARKS)

# how each one sounds (for tools/make_voices.py): the Piper voice and how it is spoken
# the farm east of the fields (the user's wish): Amara at her kitchen fire, Bram and their son Tiko in the
# garden. Friendly folk, but the ranger is a stranger to them.
LINES["amara"] = {
    "met": "Oh! I did not hear you come in. You gave me a start. We see few strangers out here, past the river. "
           "You look like you have walked a long way. Come in, then, sit by the fire if you like.",
    "who": "I am Amara. This is our farm, mine and Bram's. He is out in the garden with our boy, Tiko, getting the "
           "potatoes in before the frost does.",
    "pot": "Potatoes and beetroot with a bit of smoked bacon, and sauerkraut beside it. The cabbages out there go "
           "into the crock with salt in autumn. By midwinter they are sour and good, and they keep us well all "
           "through the cold.",
    "food": "You are thin as a fence rail. Here: a few potatoes and a loaf. No, don't say no. The garden gave more "
            "than three mouths can eat this year.",
    "hair": "My mother wore it like this, and hers before her. I tie it up when I bake. Mostly.",
    "back_1": "Welcome back, ranger. Warm your hands.",
    "back_2": "It is you again. Mind the pot, it spits.",
    "back_3": "Come in, come in. Bram will be glad you stopped by, though he won't say so.",
}
LINES["bram"] = {
    "met": "Good day to you. You are not from around here, are you? Not many come over the bridge. I am Bram, and "
           "this is my land. If you come in peace, you are welcome to the well and the shade.",
    "farm": "My father cleared these fields, and I keep them. Grain on the fields, hemp for rope and cloth, and the "
            "garden for our own table. Potatoes, cabbage, beetroot, pumpkins. Hard work, but it feeds us.",
    "hemp": "We cut it in late summer, soak the stalks in the river and beat the fibres out. It makes the best rope "
            "there is, and good sacking. The hens get the seed.",
    "orcs": "Orcs? Up on the pass, they say, by the ice. They have never come down this far. Maybe the river keeps "
            "them off. Maybe they have no taste for turnips.",
    "diggings": "There is an old digging in the mountains north of the pass, along the glacier. My grandfather said "
                "men dug for silver there, long ago, until the roof came down on them. Nobody goes there now.",
    "horses": "Two horses in the stable. Bess is the brown mare, she pulls the plough and the cart. Hob is old and "
              "grey and stubborn as a stone. Don't stand behind him.",
    "back_1": "Ah, the ranger. Back again.",
    "back_2": "Good to see you. Mind where you step, the rows are dug.",
    "back_3": "You again. Come to dig? No? Well, a man can hope.",
}
LINES["tiko"] = {
    "met": "Pa! Somebody is here! Oh. Hello. Are you a ranger? Is that a real bow? Have you ever fought a wolf?",
    "who": "I am Tiko. I am fourteen. Pa says that next year I can have a bow of my own, if the harvest is good.",
    "wolves": "There are wolves in the forest over the river. In winter you can hear them at night. Ma won't let me "
              "cross the bridge alone.",
    "work": "We are getting the potatoes in. Pa digs, and I pick them up. My back hurts. Don't tell Pa I said that.",
    "hat": "I made it myself, from the straw off the long field. Ma says it looks like a bird's nest. It keeps the "
           "sun off, though.",
    "back_1": "You came back! Did you see any wolves?",
    "back_2": "Hello again, ranger!",
}
# Selene, the witch in the western wood (the user's wish): only the words in quotes of what is shown are
# spoken (see spoken()); low and unhurried, amused
LINES["selene"] = {
    "met": "A ranger, this deep in the wood. Few find their way to my fire, and fewer come back. I am Selene. "
           "I mend what is torn, I put a little fire into the arms of those who fight, and I brew. Sit, if you "
           "like. The wolves keep away from here.",
    "back_1": "Back again, ranger? The cauldron has not cooled since you left.",
    "back_2": "The candles told me someone was coming.",
    "back_3": "Mind the smoke. It is not all wood smoke.",
    "back_4": "What is it you need? Mending, a hex, or something in a bottle?",
    "whole": "There is nothing to mend. Come back when something has bitten you.",
    "heal_cost": "Mending costs %d silver, ranger. Even a witch has to eat." % SELENE["heal_price"],
    "healed": "There. Whole again.",
    "hex_cost": "A hex costs %d silver. Blood magic is not cheap." % SELENE["hex_price"],
    "hexed": "Whatever you strike now will feel it the more. It wears off, by and by.",
    "who": "Who am I? A woman who did not want to live in a village where they count your candles, and ask "
           "whom you burn them for. I learned the herbs from my mother, and the rest from the dark. The "
           "draughts are honest. The red one heals, the green one draws poison, and the blue ones are moonshine "
           "work, and dear. What you buy, I brew again.",
    "trade_1": "Look, but do not uncork them here.",
    "trade_2": "Everything on the stump is fresh. Well. Fresh enough.",
    "trade_3": "Silver for a bottle, and the bottle back when you are done with it.",
    # the swamp's herbs (the user's wish, 2026-12-12)
    "herbs_ask": "Need? My cauldron wants what does not grow in a glade. Go south, into the swamp. Bring me three "
                 "sprigs of bog myrtle from the hummocks, two sundews from the wet moss by the pools, the little "
                 "red ones that eat flies, and a bottle of fen fire. Go at night, with an empty bottle, and go "
                 "low and slow, or the light goes out before you reach it.",
    "herbs_short": "Not all of it yet. Three sprigs of bog myrtle, two sundews, and the fen fire in its bottle.",
    "herbs_done": "You found it all, and the light still burning in the glass. Not many could. Here, silver, and "
                  "the first of what I brew from them. The salve keeps the gnats off your skin. The draught lets "
                  "you carry a little of the fen fire about with you.",
    "brew": "Bring me two sprigs of bog myrtle for a salve, or a sundew and a bottle of fen fire for a draught, "
            "and a little silver for the fire, and I brew it while you wait.",
    "brewed": "There. Rub the one on, drink the other. Do not mix them up.",
    "brew_short": "With what? Bring me the herbs first, ranger.",
}
# Bjorn, the barbarian on the pass trail (the user's wish, 2026-12-06)
LINES["bjorn"] = {
    "met": "Ha! A ranger, alone on the road to the pass. I am Bjorn, Halvar's son, from the cold coasts north of "
           "the mountains. Do not fear the axe, little hunter. It only bites those who ask for it.",
    "back_1": "Ranger! Still alive? Good. Speak.",
    "back_2": "Ha, the little hunter again. What is it?",
    "back_3": "Bjorn is listening. Say what you want.",
    "who": "I sailed south with my brothers to trade, and stayed to fight. My brothers went home. I did not. Now "
           "I walk where I please, and my axe works for silver and ale.",
    "marks": "Every line is a fight I walked away from. The left side is full. The right side waits for the next "
             "one.",
    "tower": "The men in the old tower? Cut-throats and cowards. Only the big one is worth the trouble. Mind his "
             "shield: he hides behind it like a turtle, and then the axe comes.",
    "tower_done": "You cleared the tower, alone? Ha! Then you are no little hunter. I will drink to you, when I find "
                  "ale worth the name.",
    "pass": "Beyond the pass the land is hard and the people harder. Orcs hold the trail by the glacier. If you go, "
            "go with arrows enough, and do not stop to talk.",
    "bye": "Go well, ranger. If you find good ale, you know where I stand.",
}
SPEAKERS = {
    # Bjorn: deep, slow and heavy, a big man's voice
    "bjorn": dict(model="en_GB-northern_english_male-medium", length_scale=1.06, noise_scale=0.55,
                  noise_w_scale=0.70, pause=0.26, pitch=0.78),
    # Selene: a woman's voice, low and slow, a little amused
    "selene": dict(model="en_GB-southern_english_female-low", length_scale=1.10, noise_scale=0.55,
                   noise_w_scale=0.70, pause=0.30, pitch=0.94),
    # (not yet spoken into files: tools/make_voices.py speaks them once their models can be fetched)
    "amara": dict(model="en_US-kristin-medium", length_scale=1.06, noise_scale=0.60, noise_w_scale=0.75,
                  pause=0.22, pitch=0.96),
    "bram": dict(model="en_US-ryan-medium", length_scale=1.10, noise_scale=0.62, noise_w_scale=0.75,
                 pause=0.25, pitch=0.90),
    "tiko": dict(model="en_US-joe-medium", length_scale=0.98, noise_scale=0.62, noise_w_scale=0.75,
                 pause=0.16, pitch=1.10),
    # the stranger: deep, slow, older than anyone in the valley would guess
    "stranger": dict(model="en_US-norman-medium", length_scale=1.22, noise_scale=0.55, noise_w_scale=0.70,
                     pause=0.38, pitch=0.90),
    # the bandits: rough men; the brute deep and slow, the cut-throat quick and thin
    "bandit_1": dict(model="en_US-john-medium", length_scale=0.95, noise_scale=0.70, noise_w_scale=0.80,
                     pause=0.15, pitch=0.92),
    "bandit_2": dict(model="en_US-bryce-medium", length_scale=0.95, noise_scale=0.70, noise_w_scale=0.80,
                     pause=0.15, pitch=0.94),
    "brute": dict(model="en_US-ryan-high", length_scale=1.08, noise_scale=0.65, noise_w_scale=0.80,
                  pause=0.20, pitch=0.80),
    "cutthroat": dict(model="en_US-kusal-medium", length_scale=0.90, noise_scale=0.70, noise_w_scale=0.80,
                      pause=0.12, pitch=1.02),
    "garrick": dict(model="en_GB-northern_english_male-medium", length_scale=1.10, noise_scale=0.62,
                    noise_w_scale=0.75, pause=0.22, pitch=0.94),
    "oswin": dict(model="en_GB-alan-medium", length_scale=1.18, noise_scale=0.70, noise_w_scale=0.85,
                  pause=0.30, pitch=0.90),
    "lilly": dict(model="en_GB-jenny_dioco-medium", length_scale=0.98, noise_scale=0.62, noise_w_scale=0.75,
                  pause=0.18, pitch=1.05),
    # the scouts: tough, both of them (the user, 2026-12-01): lower, clipped and steady
    "rayna": dict(model="en_GB-alba-medium", length_scale=0.96, noise_scale=0.50, noise_w_scale=0.60,
                  pause=0.20, pitch=0.91),
    "nareen": dict(model="en_US-hfc_female-medium", length_scale=1.00, noise_scale=0.48, noise_w_scale=0.55,
                   pause=0.28, pitch=0.88),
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


def spoken(text):
    """What of a shown text is said aloud. Where it tells what someone does and quotes what she says
    (the scouts), only the words in quotes, one after the other; otherwise all of it."""
    if '"' not in text:
        return text
    return " ".join(part.strip() for part in text.split('"')[1::2])


def key_for(who, words):
    """The name of the line with these words, or None. Words that go on after a whole line (a
    sentence naming the player's own key, which cannot be spoken ahead) count as that line."""
    best = None
    for k, w in LINES.get(who, {}).items():
        if w == words:
            return k
        if len(w) > 30 and words.startswith(w + " ") and (best is None or len(w) > len(LINES[who][best])):
            best = k
    return best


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
