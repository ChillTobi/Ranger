"""Voices (the user's wishes, 2026-11-30): Garrick speaks his greeting and what he says when the
ranger asks what he has to trade, then the rest of his talk; Mira speaks all of hers. And the steps:
sneaking has its own soft footfalls. With the real sound library, its volume at zero: nothing is heard."""
import math
import os
import sys

from panda3d.core import AudioSound

from harness import place, start, step

from game import voices

game = start(size=(640, 360), shadows=1, grass=1, audio=True)
game.new_game()
step(game, 10)
sound = game.sound
mgr = game.sfxManagerList[0]
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def said():
    return [n for n, _s, _p in sound.log if n.startswith("voice:")]


# ---------------------------------------------------------------- the files
index = voices.load_index()
for who in voices.LINES:
    want = voices.LINES[who]
    if who in ("amara", "bram", "tiko") and not index.get(who):
        print("note  the farm folk's lines (%s) are not spoken into files yet" % who)
        continue
    check("every line of %s's has its spoken file" % who, set(index.get(who, {})) == set(want),
          str(sorted(set(want) - set(index.get(who, {})))))
    for k, e in sorted(index.get(who, {}).items()):
        words = len(want[k].split())
        check("%s %s: %.1f s for %d words, a speaking pace" % (who, k, e["seconds"], words),
              (1.6 <= words / e["seconds"] <= 5.0 if words >= 3 else e["seconds"] < 2.5) and -30.0 < e["db"] < -5.0, "%.1f dB" % e["db"])
lines = voices.LINES["garrick"]

# ---------------------------------------------------------------- talking to him
for c in game.creatures.all:
    c.sight = 0.0
game.world.sky.set_hour(10.0)
garrick = game.creatures.by_id["garrick"]
place(game, garrick.x + 1.8, garrick.y)
step(game, 5)
del sound.log[:]
game.start_dialogue(garrick)
step(game, 3)
box = game.dialogue
check("the first meeting: his words are on the screen and spoken", game.state == "dialogue"
      and box.text.getText() == lines["met"] and said() == ["voice:garrick/met"], str(said()))
live = mgr.isValid()
if live:
    check("the sound library plays it", sound.speaking())
    check("the file is the whole line", abs(sound.speech.length() - index["garrick"]["met"]["seconds"]) < 0.05,
          "%.2f s" % sound.speech.length())
first = sound.speech
box.choose(0)
step(game, 2)
check("'Go on.': the arrows, spoken; the first words stop", said()[-1] == "voice:garrick/gift"
      and (not live or (first.status() != AudioSound.PLAYING and sound.speaking())), str(said()))
box.choose(0)
step(game, 2)
check("then what he buys, spoken too", box.text.getText() == lines["after_gift"] and said()[-1] == "voice:garrick/after_gift")
box.close()
step(game, 2)

greets = []
for n in range(4):
    del sound.log[:]
    game.start_dialogue(garrick)
    step(game, 2)
    greets.append(box.text.getText())
    ok = said() and said()[0].startswith("voice:garrick/back_") and voices.line("garrick", said()[0].split("/")[1]) \
        == greets[-1]
    check("talked to again: a greeting, spoken (%d)" % (n + 1), ok and (not live or sound.speaking()),
          repr(greets[-1]))
    if n < 3:
        box.close()
        check("leaving the talk cuts him short", not sound.speaking())
        step(game, 2)
check("he does not greet the same way twice in a row", all(a != b for a, b in zip(greets, greets[1:])), str(greets))

labels = [o[0] for o in box.options]
heard = []
for n in range(3):
    box.choose([o[0] for o in box.options].index("Any advice?"))
    step(game, 2)
    heard.append(said()[-1])
check("his advice is spoken, a new piece each time", heard == ["voice:garrick/tip_01", "voice:garrick/tip_02",
                                                             "voice:garrick/tip_03"], str(heard))
for label, key in (("Can you teach me to cook?", "cook"), ("Is there a way up into the mountains?", "way_up")):
    box.choose([o[0] for o in box.options].index(label))
    step(game, 2)
    check("%r: answered aloud" % label, said()[-1] == "voice:garrick/" + key and box.text.getText() == lines[key])
check("Garrick's whole talk has a voice: no shown words without one",
      all(voices.key_for("garrick", t) for t in [box.text.getText()] + garrick.tips))
labels = [o[0] for o in box.options]
del sound.log[:]
box.choose(labels.index("Show me what you have to trade."))
step(game, 3)
words = game.exchange.words.getText().strip('"')
check("asked what he has to trade: the window opens, he says a line of it",
      game.state == "trade" and said() and said()[0].startswith("voice:garrick/trade_")
      and voices.line("garrick", said()[0].split("/")[1]) == words and (not live or sound.speaking()), words)
first_trade = words
game.close_exchange()
step(game, 2)
game.start_dialogue(garrick)
step(game, 2)
box.choose([o[0] for o in box.options].index("Show me what you have to trade."))
step(game, 2)
check("the next time another one", game.exchange.words.getText().strip('"') != first_trade)
game.close_exchange()
step(game, 2)
game.open_chest(game.chest)
step(game, 2)
check("a chest says nothing", game.exchange.words.getText() == "")
game.close_exchange()

# ---------------------------------------------------------------- others, setting, changed words
mira = game.creatures.by_id["mira"]
place(game, mira.x + 1.8, mira.y)
step(game, 5)
del sound.log[:]
game.start_dialogue(mira)
step(game, 2)
ml = voices.LINES["mira"]
check("Mira speaks too: her first words", game.state == "dialogue" and said() == ["voice:mira/met"]
      and box.text.getText() == ml["met"], str(said()))
box.choose(0)
step(game, 2)
check("and what she would like brought", said()[-1] == "voice:mira/after_gift")
for label, key in (("What grows here?", "lore"), ("Can you teach me a remedy?", "remedies"),
                   ("Is there something for a tired man?", "tea")):
    box.choose([o[0] for o in box.options].index(label))
    step(game, 2)
    check("Mira, %r: answered aloud" % label, said()[-1] == "voice:mira/" + key)
box.close()
step(game, 2)
greet = []
for n in range(3):
    game.start_dialogue(mira)
    step(game, 2)
    greet.append(said()[-1])
    if n < 2:
        box.close()
        step(game, 2)
check("by the lake she greets with a lake line, not twice the same in a row",
      all(g.startswith("voice:mira/lake_") for g in greet) and all(a != b for a, b in zip(greet, greet[1:])),
      str(greet))
del sound.log[:]
box.choose([o[0] for o in box.options].index("Show me what you have to trade."))
step(game, 2)
check("her basket: a trade line, spoken and written", game.state == "trade" and said()[0].startswith("voice:mira/trade_")
      and game.exchange.words.getText().strip('"') == voices.line("mira", said()[0].split("/")[1]))
game.close_exchange()
step(game, 2)

# ---------------------------------------------------------------- steps
p = game.player
place(game, garrick.x + 12.0, garrick.y + 8.0)
step(game, 5)


def footfalls(ducked, frames=150):
    inp = game.inp
    del sound.log[:]
    inp.duck = ducked
    inp.move_y = 1.0
    step(game, frames)
    inp.move_y = 0.0
    inp.duck = False
    step(game, 30)
    return [n for n, _s, pos in sound.log if n.startswith("step_") and pos is None]     # the ranger's own


walk = footfalls(False)
sneak = footfalls(True)
check("walking: ordinary footfalls", walk and all(n in ("step_grass", "step_stone") for n in walk), str(walk[:4]))
check("sneaking: the soft ones, set down slowly", sneak and all(n.endswith("_soft") for n in sneak), str(sneak[:4]))
if live:
    from game import soundgen
    for name in ("step_grass", "step_stone", "step_grass_soft", "step_stone_soft", "step_water_soft"):
        e = sound.index[name]
        check("%s: %d takes in the sound set" % (name, len(e["files"])), len(e["files"]) >= 3)

if live:
    place(game, garrick.x + 1.8, garrick.y)
    step(game, 5)
    game.start_dialogue(garrick)
    step(game, 2)
    loud = sound.speech.getVolume()
    box.close()
    game.settings["voices"] = 0.0
    game.start_dialogue(garrick)
    step(game, 2)
    check("the setting 'Voices' rules how loud", loud > 0.05 and sound.speech.getVolume() == 0.0, "%.3f" % loud)
    box.close()
    game.settings["voices"] = 0.9

    place(game, garrick.x + 40.0, garrick.y)
    step(game, 5)
    del sound.log[:]
    sound.say("garrick", "back_1", garrick.eye())
    check("from 40 m away he is not heard", sound.speech is None, str(sound.log[-1:]))

# ---------------------------------------------------------------- Oswin and Lilly (2026-12-01)
oswin = game.creatures.by_id["oswin"]
ol = voices.LINES["oswin"]
place(game, oswin.x + 1.6, oswin.y + 0.4)
step(game, 5)
del sound.log[:]
game.start_dialogue(oswin)
step(game, 2)
check("Oswin speaks: his first words", game.state == "dialogue" and said() == ["voice:oswin/met"]
      and box.text.getText() == ol["met"], str(said()))
box.choose(0)
step(game, 2)
check("'You were a ranger?': answered aloud", said()[-1] == "voice:oswin/met_2")
box.choose([o[0] for o in box.options].index("Can you show me how arrows are made?"))
step(game, 2)
shown = box.text.getText()
check("the arrows: spoken up to the sentence with the player's key, which is only written",
      said()[-1] == "voice:oswin/fletch" and shown.startswith(ol["fletch"] + " The key ") and shown != ol["fletch"],
      shown[-60:])
for n in range(2):
    box.choose([o[0] for o in box.options].index("Tell me something I should know."))
    step(game, 2)
    check("a tale, spoken (%d)" % (n + 1), said()[-1] == "voice:oswin/tale_%02d" % (n + 1))
box.choose([o[0] for o in box.options].index("What are you carving?"))
step(game, 2)
check("his carving, spoken", said()[-1] == "voice:oswin/carving")
check("Oswin's whole talk has a voice", all(voices.key_for("oswin", t) for t in oswin.tales))
box.close()
step(game, 2)
greet = []
for n in range(3):
    game.start_dialogue(oswin)
    step(game, 2)
    greet.append(said()[-1])
    box.close()
    step(game, 2)
check("Oswin greets in turns, not twice the same in a row",
      all(g.startswith("voice:oswin/back_") for g in greet) and all(a != b for a, b in zip(greet, greet[1:])),
      str(greet))

lilly = game.creatures.by_id["lilly"]
ll = voices.LINES["lilly"]
place(game, lilly.x + 1.6, lilly.y + 0.4)
step(game, 5)
del sound.log[:]
game.start_dialogue(lilly)
step(game, 2)
check("Lilly speaks: her first words", game.state == "dialogue" and said() == ["voice:lilly/met"]
      and box.text.getText() == ll["met"], str(said()))
box.choose(0)
step(game, 2)
check("'Is that so?': answered aloud", said()[-1] == "voice:lilly/met_2")
box.choose([o[0] for o in box.options].index("Can you teach me to tan hides?"))
step(game, 2)
check("tanning, numbers and all, spoken", said()[-1] == "voice:lilly/tan" and "a bear 10" in box.text.getText())
box.choose([o[0] for o in box.options].index("Any advice with the bow?"))
step(game, 2)
check("her advice, spoken", said()[-1] == "voice:lilly/tip_01")
box.close()
step(game, 2)
game.start_dialogue(lilly)
step(game, 2)
kind = lilly.doing if lilly.doing in ("fire", "frame") else "watch"
check("greeted by what she is doing (%s)" % lilly.doing, said()[-1].startswith("voice:lilly/%s_" % kind), said()[-1])
box.close()
step(game, 2)
del sound.log[:]
game.contest.lilly = lilly
game.contest.call("wait")
check("in a contest she calls out: written and spoken", said() == ["voice:lilly/call_wait"]
      and any("Wait your turn!" in m for m in [line[2] for line in game.hud.lines]))
game.contest.call("won", "14 to 9. ")
check("a score is written in front of her words, not spoken", said()[-1] == "voice:lilly/call_won"
      and any(m.endswith("14 to 9. " + ll["call_won"] + "”") for m in [line[2] for line in game.hud.lines]))
game.contest.reset()

# ---------------------------------------------------------------- the scouts (2026-12-01)
# what they say is told with what they do; only the words in quotes are spoken
check("only the words in quotes are spoken", voices.spoken('She nods. "Ranger." A pause. "Go on."') == "Ranger. Go on."
      and voices.spoken("No quotes at all.") == "No quotes at all.")


def talk_through(who, labels):
    """Start a talk, answer with each label in turn; returns [(shown text, what was said)]."""
    c = game.creatures.by_id[who]
    place(game, c.x + 1.8, c.y + 0.6)
    step(game, 5)
    seen = []
    del sound.log[:]
    game.start_dialogue(c)
    step(game, 2)
    seen.append((box.text.getText(), said()[-1] if said() else None))
    for label in labels:
        del sound.log[:]
        box.choose([o[0] for o in box.options].index(label))
        step(game, 2)
        seen.append((box.text.getText(), said()[-1] if said() else None))
    box.close()
    step(game, 2)
    return seen


for c in game.creatures.all:
    c.sight = 0.0
rayna, nareen = game.creatures.by_id["rayna"], game.creatures.by_id["nareen"]
rl, nl = voices.LINES["rayna"], voices.LINES["nareen"]
seen = talk_through("rayna", ["What news from the roads?", "How did you come by that scar?", "Who is your companion?",
                              "Could you teach me the sword?", "Out of my way, girl. Go home to your mother."])
want = ["met_nareen", "news_light", "scar", "nareen", "sword", "warn"]
check("Rayna: every answer spoken, her words only", [s for _t, s in seen] == ["voice:rayna/" + k for k in want],
      str([s for _t, s in seen]))
check("the narration around her words is shown, not spoken", seen[0][0].startswith("A woman in scout's leathers")
      and voices.spoken(seen[0][0]) == rl["met_nareen"])
seen = talk_through("nareen", ["What have you seen on the trails?", "How long have you ridden with Rayna?",
                               "How do you throw a spear?", "Stand aside, girl, and let a ranger pass."])
want = ["met", "tracks", "rayna", "spear", "warn"]
check("Nareen: every answer spoken", [s for _t, s in seen] == ["voice:nareen/" + k for k in want],
      str([s for _t, s in seen]))
greets = []
for n in range(4):
    seen = talk_through("nareen", [])
    greets.append(seen[0])
check("Nareen's nod says nothing, her other greetings are spoken",
      all((s is None) == ('"' not in t) for t, s in greets) and all(a[0] != b[0] for a, b in zip(greets, greets[1:])),
      str([s for _t, s in greets]))
greets = [talk_through("rayna", [])[0][1] for n in range(3)]
check("Rayna greets in turns, spoken", all(g and g.startswith("voice:rayna/back_") for g in greets)
      and all(a != b for a, b in zip(greets, greets[1:])), str(greets))
rayna.grudge = True
seen = talk_through("rayna", ["I am sorry for what happened."])
check("after a fight: her warning and her forgiving, spoken", [s for _t, s in seen] == ["voice:rayna/grudge",
                                                                                       "voice:rayna/sorry"])
nareen.grudge = True
seen = talk_through("nareen", ["I am sorry for what happened."])
check("Nareen's silent look stays silent, her answer is spoken", [s for _t, s in seen] == [None, "voice:nareen/sorry"],
      str(seen))

old = voices.LINES["garrick"]["back_1"]
voices.LINES["garrick"]["back_1"] = "Something else entirely."
check("a line whose words changed loses its file until spoken again", "back_1" not in voices.load_index()["garrick"])
voices.LINES["garrick"]["back_1"] = old

print("FAILS:", fails)
sys.exit(1 if fails else 0)
