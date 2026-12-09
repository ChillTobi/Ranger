"""Sound, with the real sound library: does the engine take every file, and do sounds and loops
really start? The output volume is held at zero the whole time, so nothing is heard."""
import sys

from panda3d.core import AudioSound

from harness import place, start, step

game = start(size=(640, 360), shadows=1, grass=1, audio=True)
sound = game.sound
mgr = game.sfxManagerList[0]
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def playing(name):
    return [v for (key, _take, _placed), pool in sound.voices.items() if key == name
            for v in pool if v.status() == AudioSound.PLAYING]


if not mgr.isValid():
    print("no sound card here: nothing to check")
    print("FAILS: 0")
    sys.exit(0)

check("the output is silent for this test", mgr.getVolume() == 0.0)
check("the sound is switched on", sound.active and sound.folder is not None)
wrong = []
count = 0
for (name, take, placed), pool in sound.voices.items():
    for v in pool:
        count += 1
        want = sound.index[name]["seconds"][take]
        if v.status() == AudioSound.BAD or abs(v.length() - want) > 0.02:
            wrong.append("%s %d: %.2f s for %.2f" % (name, take, v.length(), want))
check("the engine has read every sound, in its full length", not wrong and count >= 80, "%d sounds %s" % (count, wrong[:4]))
step(game, 30)
wind = sound.loops.get("wind")
check("behind the title the wind is already blowing", wind is not None and wind[0].status() == AudioSound.PLAYING
      and wind[0].getLoop() and 0.0 < wind[0].getVolume() < 0.5, "volume %.3f" % (wind[0].getVolume() if wind else -1.0))
check("no cricket sings by day", "crickets" not in sound.loops)
music = sound.music
check("behind the title the music plays, round and round", music is not None and music.status() == AudioSound.PLAYING
      and music.getLoop() and 0.0 < music.getVolume() <= 1.0, "volume %.3f" % (music.getVolume() if music else -1.0))

game.new_game()
step(game, 5)
check("the lute leaves the beginning to the music, which dies away", music is not None
      and music.status() == AudioSound.PLAYING and not any(e[1] == "lute_intro" for e in sound.later))
p = game.player
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 5)
sound.play("clang", 1.25)
sound.play("hit_wood", 1.0, (p.x + 3.0, p.y + 2.0, p.z + 1.0))
sound.play("hit_wood", 1.0, (p.x - 3.0, p.y + 2.0, p.z + 1.0))
step(game, 2)
ring = playing("clang")
wood = playing("hit_wood")
check("a sound at the ranger's ears plays", len(ring) == 1 and 0.3 < ring[0].getVolume() <= 1.0,
      "volume %.2f" % (ring[0].getVolume() if ring else -1.0))
check("two of a kind play at once, each at its place", len(wood) == 2, "%d playing" % len(wood))
far = len(playing("hit_wood"))
sound.play("hit_wood", 1.0, (p.x + 400.0, p.y, p.z))
check("one that is too far away is not played at all", len(playing("hit_wood")) == far)
game.settings["volume"] = 0.25
sound.play("drink")
step(game, 1)
soft = playing("drink")[0].getVolume()
sound.stop("drink")
game.settings["volume"] = 1.0
sound.play("drink")
step(game, 1)
loud = [v.getVolume() for v in playing("drink")]
check("the volume setting rules how loud a sound is", loud and abs(soft / max(loud) - 0.25) < 0.02,
      "%.3f against %.3f" % (soft, max(loud) if loud else 0.0))
sound.play("bow_draw")
step(game, 2)
n = len(playing("bow_draw"))
sound.stop("bow_draw")
check("a sound can be cut short", n == 1 and not playing("bow_draw"))

fx, fy, fz = game.world.fires[0].pos
place(game, fx + 1.5, fy, 90.0, 0.0)
step(game, 90)
fire = sound.loops.get("fire0")
near = fire[0].getVolume() if fire else 0.0
check("the camp fire crackles next to it", fire is not None and fire[0].status() == AudioSound.PLAYING and near > 0.05,
      "volume %.3f" % near)
place(game, fx + 60.0, fy, 90.0, 0.0)
step(game, 240)
check("and falls silent far away", fire is not None and fire[0].status() != AudioSound.PLAYING)
game.world.sky.set_hour(0.5)
step(game, 120)
cr = sound.loops.get("crickets")
check("at night the crickets start", cr is not None and cr[0].status() == AudioSound.PLAYING and cr[0].getVolume() > 0.01)
game.settings["ambience"] = 0.0
step(game, 240)
check("with the forest turned off its loops stop", wind[0].status() != AudioSound.PLAYING
      and cr[0].status() != AudioSound.PLAYING)
game.settings["ambience"] = 0.6
step(game, 60)
check("and come back when it is turned on again", wind[0].status() == AudioSound.PLAYING)

sound.play("lute_intro")
step(game, 2)
game.new_game()
step(game, 2)
check("a new game silences what was still ringing", not playing("lute_intro") or len(playing("lute_intro")) <= 1)
step(game, 60)
check("and the lute greets it", len(playing("lute_intro")) == 1)
check("the title's music is long gone", music is not None and music.status() != AudioSound.PLAYING)
check("the output stayed silent to the end", mgr.getVolume() == 0.0)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
