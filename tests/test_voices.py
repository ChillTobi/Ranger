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
              1.6 <= words / e["seconds"] <= 5.0 and -30.0 < e["db"] < -8.0, "%.1f dB" % e["db"])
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

old = voices.LINES["garrick"]["back_1"]
voices.LINES["garrick"]["back_1"] = "Something else entirely."
check("a line whose words changed loses its file until spoken again", "back_1" not in voices.load_index()["garrick"])
voices.LINES["garrick"]["back_1"] = old

print("FAILS:", fails)
sys.exit(1 if fails else 0)
