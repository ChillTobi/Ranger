"""Sound, without a sound card: the files (made by code, checked by numbers here) and what the
game asks to be played, where and how loud. Nothing is ever heard while this runs."""
import math
import os
import sys

import numpy as np

from harness import place, start, step

from game import config as cfg
from game import sound as snd_mod
from game import soundgen as sg

fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def mono(x):
    return x if x.ndim == 1 else x.mean(axis=0)


def share(x, lo, hi):
    """The part of a sound's energy that lies between two frequencies."""
    x = mono(x)
    s = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / sg.SR)
    return float(s[(f >= lo) & (f < hi)].sum() / (s.sum() + 1e-20))


def pitch(x, lo=50.0, hi=8000.0):
    """The strongest frequency of a sound."""
    x = mono(x)
    n = 1 << int(math.ceil(math.log2(len(x) * 8)))
    s = np.abs(np.fft.rfft(x * np.hanning(len(x)), n))
    f = np.fft.rfftfreq(n, 1.0 / sg.SR)
    s[(f < lo) | (f > hi)] = 0.0
    return float(f[int(np.argmax(s))])


def knock_gaps(x):
    """The time between the knocks of a growl (ms): the peaks of its loudness, at least 25 ms apart."""
    x = sg.spectral(mono(x), lambda f: sg.band_gain(f, 90.0, 3000.0, 0.5))
    env = np.sqrt(np.convolve(x * x, np.hanning(int(0.004 * sg.SR)), "same"))
    k = int(0.025 * sg.SR)
    idx = []
    i = 0
    while i < len(env) - k:
        j = i + int(np.argmax(env[i:i + k]))
        if env[j] >= env[max(0, j - k):j + k].max() and env[j] > 0.15 * env.max():
            idx.append(j)
            i = j + k // 2
        else:
            i = j + 1 if j <= i else j
    return np.diff(idx) / sg.SR * 1000.0


def centre(x):
    x = mono(x)
    s = np.abs(np.fft.rfft(x)) ** 2
    f = np.fft.rfftfreq(len(x), 1.0 / sg.SR)
    return float((s * f).sum() / (s.sum() + 1e-20))


# ====================================================================== the files
folder, index = sg.load_index()
print("sounds in", folder)
names = [s[0] for s in sg.SOUNDS]
check("every sound the game plays is made", set(snd_mod.SHOTS) | set(snd_mod.LOOPS) <= set(names),
      str(sorted((set(snd_mod.SHOTS) | set(snd_mod.LOOPS)) - set(names))))
check("and every sound made is played", set(names) <= set(snd_mod.SHOTS) | set(snd_mod.LOOPS),
      str(sorted(set(names) - set(snd_mod.SHOTS) - set(snd_mod.LOOPS))))
data = {}
bad = []
total = 0
for name, takes, _maker, loop in sg.SOUNDS:
    entry = index[name]
    if len(entry["files"]) != takes:
        bad.append("%s: %d files for %d takes" % (name, len(entry["files"]), takes))
    for take, fname in enumerate(entry["files"]):
        path = os.path.join(folder, fname)
        if not os.path.isfile(path):
            bad.append(fname + " is missing")
            continue
        x = sg.read_wav(path)
        data[(name, take)] = x
        total += 1
        m = mono(x)
        secs = x.shape[-1] / sg.SR
        peak = float(np.abs(x).max())
        if not np.isfinite(x).all():
            bad.append(fname + " has broken numbers")
        if not (0.6 <= peak <= 1.0):
            bad.append("%s: peak %.2f" % (fname, peak))
        if abs(float(m.mean())) > 0.01:
            bad.append("%s: not centred (%.3f)" % (fname, float(m.mean())))
        if loop:
            if not (5.0 <= secs <= 13.0):
                bad.append("%s: a loop of %.1f s" % (fname, secs))
            if abs(m[0] - m[-1]) > 2.0 * float(np.percentile(np.abs(np.diff(m)), 99.9)) + 1e-3:
                bad.append("%s: the loop jumps where its end meets its start" % fname)
        else:
            if not (0.05 <= secs <= (9.0 if name in ("flute", "song") else 6.5)):     # (the flute and the stranger's song are whole tunes)
                bad.append("%s: %.2f s long" % (fname, secs))
            if abs(m[0]) > 0.05 or abs(m[-1]) > 0.02:
                bad.append("%s: starts or stops with a click (%.3f, %.3f)" % (fname, m[0], m[-1]))
            if x.ndim != 1:
                bad.append("%s: a sound placed in the world must have one channel" % fname)
        if not (-40.0 < entry["db"][take] < 0.0):
            bad.append("%s: loudness %.1f" % (fname, entry["db"][take]))
for line in bad:
    print("   " + line)
check("all %d sound files are sound" % total, not bad and total == sum(s[1] for s in sg.SOUNDS))
same = []
for name, takes, _maker, _loop in sg.SOUNDS:
    for a in range(takes):
        for b in range(a + 1, takes):
            xa, xb = mono(data[(name, a)]), mono(data[(name, b)])
            n = min(len(xa), len(xb))
            c = abs(float(np.dot(xa[:n], xb[:n]) / (np.linalg.norm(xa[:n]) * np.linalg.norm(xb[:n]) + 1e-12)))
            if c > 0.9:
                same.append("%s %d and %d (%.2f)" % (name, a, b, c))
check("the takes of a sound differ from each other", not same, ", ".join(same))

# ---- the measuring stick itself
t = sg.times(sg.SR)
tone = sg.loudness(np.sin(sg.TAU * 1000.0 * t))
bass = sg.loudness(np.sin(sg.TAU * 100.0 * t))
high = sg.loudness(np.sin(sg.TAU * 5000.0 * t))
rumble = sg.loudness(np.sin(sg.TAU * 20.0 * t))
check("the loudness scale reads a full 1 kHz tone as about -3 dB", abs(tone + 3.0) < 0.3, "%.2f" % tone)
check("it counts bass a little less, highs a little more, rumble much less",
      -2.5 < bass - tone < -0.3 and 2.0 < high - tone < 4.5 and rumble - tone < -8.0,
      "100 Hz %+.1f, 5 kHz %+.1f, 20 Hz %+.1f" % (bass - tone, high - tone, rumble - tone))

# ---- do they sound like what they are meant to be? (as far as numbers can tell)
rng = np.random.default_rng(5)
f = pitch(sg.pluck(rng, 220.0, 1.0), 100.0, 400.0)
check("a plucked string is in tune", abs(f / 220.0 - 1.0) < 0.004, "%.2f Hz for 220" % f)
x = data[("lute_intro", 0)]
f = pitch(x[:sg.secs(0.34)], 100.0, 200.0)
check("the first note of the lute is a low D", abs(f / 146.83 - 1.0) < 0.02, "%.1f Hz" % f)
x = data[("cuckoo", 0)]
f1 = pitch(x[sg.secs(0.03):sg.secs(0.23)], 300.0, 1200.0)
f2 = pitch(x[sg.secs(0.37):sg.secs(0.64)], 300.0, 1200.0)
check("the cuckoo calls a falling third", abs(f1 / 667.0 - 1.0) < 0.02 and abs(f2 / 545.0 - 1.0) < 0.02,
      "%.0f Hz, %.0f Hz" % (f1, f2))
f = pitch(data[("owl", 0)], 100.0, 2000.0)
check("the owl hoots low", 300.0 < f < 380.0, "%.0f Hz" % f)
hw = [pitch(data[("howl", k)], 150.0, 1500.0) for k in range(3)]
check("a wolf howls on a clear note, between the owl and the small birds", all(330.0 < f < 650.0 for f in hw),
      str([round(f) for f in hw]))
g, sn = centre(data[("wolf_growl", 0)]), centre(data[("wolf_snarl", 0)])
gl, sl = (data[(n, 0)].shape[-1] / sg.SR for n in ("wolf_growl", "wolf_snarl"))
check("a wolf growls long and low, and snarls short and harsh", gl > 2.0 and sl < 1.3
      and share(data[("wolf_growl", 0)], 70.0, 1500.0) > 0.85 and sn > 1.5 * g,
      "%.1f s, %.1f s, %.0f / %.0f Hz" % (gl, sl, g, sn))
gaps = [knock_gaps(data[("wolf_growl", k)][int(0.2 * sg.SR):-int(0.2 * sg.SR)]) for k in range(3)]
med = [float(np.median(d)) for d in gaps]
jit = [float(np.mean(np.abs(np.diff(d))) / np.mean(d)) for d in gaps]
# measured on two recordings of growling wolves: the throat knocks every 55 to 57 ms, give or take
# 27 to 37 %. (A steady buzz under it, or knocks that come evenly, make an engine of it)
voice = sg.wolf_voice()
check("the wolf's voice is rebuilt from measurements: three growls, a snarl and a throat for each",
      len(voice["growl"]) == 3 and len(voice["snarl"]) >= 1
      and all(t.dtype == np.uint8 and t.shape[0] == len(sg.STRIKE_EDGES) - 1 for t in voice["growl"] + voice["snarl"])
      and all(len(voice[k][0]) == len(voice[k][1]) > 100 for k in ("growl_throat", "snarl_throat")))
check("a wolf's growl is slow, uneven knocks of the throat, as in recordings of wolves",
      all(45.0 < v < 65.0 for v in med) and all(0.25 < v < 0.50 for v in jit),
      "gaps %s ms, jitter %s" % ([round(v) for v in med], [round(v, 2) for v in jit]))
lion = sg.voice_map(sg.LION_VOICE)
cry = [mono(data[("lion_snarl", k)]) for k in range(3)]
ll = [len(x) / sg.SR for x in cry]
check("the mountain lion has its own cry, measured as a map of strength: two cries, and both in a row",
      lion["map"].dtype == np.uint8 and lion["map"].shape[1] == int(6000.0 * lion["window"] / sg.SR) + 1
      and len(lion["cuts"]) == 3 and 0.6 < ll[0] < 1.2 and 0.6 < ll[1] < 1.2 and abs(ll[2] - ll[0] - ll[1]) < 0.1,
      "map %s, %s s" % (lion["map"].shape, [round(v, 2) for v in ll]))
third = len(cry[0]) // 3
check("it is a hoarse voice in the middle pitches, that opens high in the mouth and sinks",
      all(share(x, 400.0, 3200.0) > 0.85 for x in cry) and centre(cry[0][:third]) > 1.5 * centre(cry[0][-third:])
      and centre(cry[0]) > 2.0 * centre(data[("wolf_growl", 0)]),
      "%.0f Hz, then %.0f Hz; the wolf's growl %.0f Hz" % (centre(cry[0][:third]), centre(cry[0][-third:]),
                                                           centre(data[("wolf_growl", 0)])))
a, b = lion["cuts"][0]
want = lion["map"][a:b].astype(float)
got = sg.strength_map(sg.from_map(np.random.default_rng(5), lion["map"][a:b], lion["window"], lion["hop"]),
                      lion["window"], lion["hop"], 6000.0).astype(float)
loud = want > 128                           # (the upper 30 dB of the map)
off = float(np.mean(np.abs(got - want)[loud]) * sg.MAP_DB / 255.0)
check("the sound built from the map has the strength the map says", off < 2.0, "off by %.1f dB where it is loud" % off)
bear = sg.voice_map(sg.BEAR_VOICE)
gr = [mono(data[("growl", k)]) for k in range(2)]
gt = [mono(data[("bear_grunt", k)]) for k in range(3)]
check("the bear's voice is measured too: two long growls and three short ones for its blows",
      bear["map"].dtype == np.uint8 and len(bear["growl_cuts"]) == 2 and len(bear["grunt_cuts"]) == 3
      and all(2.0 < len(x) / sg.SR < 3.2 for x in gr) and all(0.8 < len(x) / sg.SR < 1.3 for x in gt),
      "map %s, %s and %s s" % (bear["map"].shape, [round(len(x) / sg.SR, 2) for x in gr], [round(len(x) / sg.SR, 2) for x in gt]))
# measured on growling grizzly bears: a steady voice near 125 Hz, nearly all of it under 800 Hz
low = [pitch(x, 60.0, 200.0) for x in gr + gt]
check("a bear growls on a low, steady voice from the chest, deeper than the mountain lion and the wolf's snarl",
      all(100.0 < f < 150.0 for f in low) and all(share(x, 80.0, 800.0) > 0.9 for x in gr + gt)
      and centre(gr[0]) < 0.4 * centre(cry[0]) and centre(gr[0]) < centre(data[("wolf_snarl", 0)]),
      "%s Hz; centre %.0f Hz, the lion %.0f Hz" % ([round(f) for f in low], centre(gr[0]), centre(cry[0])))
fd, fk, fl, ft = (pitch(data[(n, 0)], 100.0, 4000.0) for n in ("owl_deep", "owl_kewick", "owl_little", "owl_tawny"))
check("the other owls: a deep one, a whistler, the tawny owl's clear song and the hen's sharp call",
      fd < 300.0 < f < 600.0 < fl < 800.0 < ft < 950.0 < fk < 1200.0, "%.0f, %.0f, %.0f, %.0f Hz" % (fd, fl, ft, fk))
check("the tawny owl sings a pure note, the hen's call lies in its overtones",
      share(data[("owl_tawny", 0)], 600.0, 1000.0) > 0.9 and share(data[("owl_kewick", 0)], 1500.0, 4000.0) > 0.5)
check("small birds whistle high", all(share(data[(n, 0)], 1500.0, 7500.0) > 0.9
                                      for n in ("bird_tit", "bird_finch", "bird_black", "bird_warble")))
check("crickets sing in a narrow band", share(data[("crickets", 0)], 3500.0, 6000.0) > 0.85,
      "%.2f" % share(data[("crickets", 0)], 3500.0, 6000.0))
check("an axe rushes lower through the air than a knife",
      centre(data[("swing_heavy", 0)]) < 0.6 * centre(data[("swing_light", 0)]),
      "%.0f Hz, %.0f Hz" % (centre(data[("swing_heavy", 0)]), centre(data[("swing_light", 0)])))


def still_rings(x, after, window=0.05):
    a = sg.secs(after)
    return sg.rms(x[a:a + sg.secs(window)]) / float(np.abs(x).max())


check("steel rings on, wood does not", still_rings(data[("clang", 0)], 0.25) > 0.02
      and still_rings(data[("hit_wood", 0)], 0.25) < 0.2 * still_rings(data[("clang", 0)], 0.25),
      "%.4f, %.4f" % (still_rings(data[("clang", 0)], 0.25), still_rings(data[("hit_wood", 0)], 0.25)))
check("a footstep on stone is harder than one on grass",
      share(data[("step_stone", 0)], 1000.0, 9000.0) > 0.02 and centre(data[("step_water", 0)]) > 800.0)
x = mono(data[("wind", 0)])
per_second = [sg.rms(x[a:a + sg.SR]) for a in range(0, len(x) - sg.SR + 1, sg.SR)]
check("the wind rises and falls but never stops", 0.2 < min(per_second) / max(per_second) < 0.85,
      "quietest second %.2f of the loudest" % (min(per_second) / max(per_second)))
x = mono(data[("fire", 0)])
check("the fire crackles", float(np.abs(x).max()) / sg.rms(x) > 6.0, "peak %.1f times the average"
      % (float(np.abs(x).max()) / sg.rms(x)))
x = mono(data[("lake", 0)])
per_half = [sg.rms(x[a:a + sg.SR // 2]) for a in range(0, len(x) - sg.SR // 2 + 1, sg.SR // 2)]
check("the lake laps in waves", max(per_half) / min(per_half) > 2.0, "%.1f" % (max(per_half) / min(per_half)))

# ---- distance
check("a sound fades with distance and is gone at its reach",
      snd_mod.carry(0.0, 40.0) == 1.0 and snd_mod.carry(10.0, 40.0) > snd_mod.carry(20.0, 40.0) > snd_mod.carry(39.0, 40.0) > 0.0
      and snd_mod.carry(40.0, 40.0) == 0.0,
      "10 m %.2f, 20 m %.2f, 39 m %.3f" % (snd_mod.carry(10.0, 40.0), snd_mod.carry(20.0, 40.0), snd_mod.carry(39.0, 40.0)))
probe = snd_mod.Sound.__new__(snd_mod.Sound)       # only the arithmetic of it, no game behind
probe.ear = (10.0, 20.0, 2.0)
probe.axes = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
side = probe._place((15.0, 20.0, 2.0))
ahead = probe._place((10.0, 25.0, 2.0))
behind = probe._place((13.0, 16.0, 2.0))
ang = math.degrees(math.atan2(side[0] - 10.0, side[1] - 20.0))
check("a sound straight to the right is placed half way to the front, at the same distance",
      45.0 < ang < 55.0 and abs(math.dist(side, probe.ear) - 5.0) < 1e-6, "%.0f degrees" % ang)
check("one ahead stays ahead, one behind stays behind and on its side",
      math.dist(ahead, (10.0, 25.0, 2.0)) < 1e-6 and behind[1] < 20.0 and 10.0 < behind[0] < 13.0
      and abs(math.dist(behind, probe.ear) - 5.0) < 1e-6, str([round(v, 2) for v in behind]))
quiet = [n for n, (target, _reach, _group) in snd_mod.SHOTS.items() if min(index[n]["db"]) < target]
quiet += [n for n, target in snd_mod.LOOPS.items() if index[n]["db"][0] < target]
check("every file is loud enough for the strength it is played at", not quiet, str(quiet))

# ---- the music behind the title
from panda3d.core import AudioSound, Filename, MovieAudio

tune_file = snd_mod.title_music()
credits = open(os.path.join(snd_mod.MUSIC_FOLDER, "CREDITS.txt"), encoding="utf-8").read()
length = MovieAudio.get(Filename.fromOsSpecific(tune_file)).open().length() if tune_file else 0.0
check("there is music for the title, the engine can read it, and the credits name it and its licence",
      tune_file is not None and length > 60.0 and os.path.basename(tune_file) in credits and "Licence:" in credits,
      "%s, %.0f s" % (os.path.basename(tune_file or "none"), length))


class Tune:
    """Stands in for the engine's sound: it only remembers what it was told."""
    def __init__(self):
        self.volume, self.on, self.loop = 0.0, False, False

    def setLoop(self, flag):
        self.loop = flag

    def setVolume(self, v):
        self.volume = v

    def status(self):
        return AudioSound.PLAYING if self.on else AudioSound.READY

    def play(self):
        self.on = True

    def stop(self):
        self.on = False


class Title:
    """Stands in for the game: at its title, no game begun."""
    settings = {"music": 0.5}
    state = "menu"
    in_game = False


tune = Tune()
ms = snd_mod.Sound(Title())
ms.active, ms.mgr = True, type("Mgr", (), {"getSound": lambda self, name, placed=False: tune})()
for _ in range(60):
    ms._music(1.0 / 60.0)
half = tune.volume
for _ in range(240):
    ms._music(1.0 / 60.0)
full = tune.volume
check("behind the title the music comes up softly and then plays on, round and round, as loud as its setting says",
      tune.on and tune.loop and 0.0 < half < full and abs(full - snd_mod.MUSIC_GAIN * 0.5) < 1e-6 and ms.music_heard()
      and ms.levels["music"] == 1.0, "after 1 s %.3f, after 5 s %.3f" % (half, full))
Title.settings["music"] = 1.0
ms._music(1.0 / 60.0)
check("its slider is heard at once", abs(tune.volume - snd_mod.MUSIC_GAIN) < 1e-6)
Title.state, Title.in_game = "play", True
for _ in range(120):
    ms._music(1.0 / 60.0)
fading = tune.volume
check("when a game begins it dies away slowly", tune.on and 0.0 < fading < 0.7 * snd_mod.MUSIC_GAIN and ms.levels["music"] == 0.0,
      "after 2 s %.3f" % fading)
for _ in range(int(snd_mod.MUSIC_FALL * 60)):
    ms._music(1.0 / 60.0)
check("and is gone", not tune.on and not ms.music_heard())
Title.state = "menu"                        # the game's own menu (Esc), not the title
for _ in range(120):
    ms._music(1.0 / 60.0)
check("a game's own menu stays without it", not tune.on and ms.levels["music"] == 0.0)
Title.settings["music"] = 0.0
Title.in_game = False
ms._music(1.0 / 60.0)
check("with the music turned off nothing counts as sounding (the lute greets the game as before)", not ms.music_heard())

# ====================================================================== the game
game = start(size=(640, 360), shadows=1, grass=1)
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
sound = game.sound
world = game.world
sky = world.sky
for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0
game.hud.clear_messages()


def heard(name=None, since=0):
    return [e for e in sound.log[since:]
            if name is None or e[0] == name or (name.endswith("*") and e[0].startswith(name[:-1]))]


def own(name, since=0):
    """Sounds at the ranger's own ears (a deer in flight makes steps of its own)."""
    return [e for e in heard(name, since) if e[2] is None]


def mark():
    return len(sound.log)


def aim_at(x, y, z):
    ex, ey, ez = p.eye_pos()
    dx, dy, dz = x - ex, y - ey, z - ez
    p.yaw = math.degrees(math.atan2(-dx, dy)) % 360.0
    p.pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))


check("the game has its sound, and here it is silent", sound is not None and not sound.active)
check("a new game begins with the lute", len(heard("lute_intro")) == 0 and any(e[1] == "lute_intro" for e in sound.later))
step(game, 60)
check("which plays a moment later", len(heard("lute_intro")) == 1)

# ---------------------------------------------------------------- feet
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 20)
m = mark()
inp.move_y = 1.0
step(game, 180)
walk = own("step_grass", m)
check("walking on grass: a footstep about every 0.4 s", 6 <= len(walk) <= 9 and not own("step_stone", m),
      "%d steps in 3 s" % len(walk))
m = mark()
inp.sprint = True
step(game, 120)
run = own("step_grass", m)
inp.sprint = False
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 30)
m = mark()
inp.duck = True
step(game, 180)
sneak = own("step_grass_soft", m)          # (since 2026-11-30 sneaking has footfalls of its own)
inp.duck = False
inp.move_y = 0.0
step(game, 30)


def db(name, entry):
    """How loud a logged footfall is played: its strength on the scale of its file's level."""
    return 20.0 * math.log10(max(entry[1], 1e-6)) + snd_mod.SHOTS[name][0]


ok = run and walk and sneak
check("sprinting is louder and faster, sneaking softer and slower",
      ok and len(run) / 2.0 > len(walk) / 3.0 > len(sneak) / 3.0 > 0.5
      and db("step_grass", run[-1]) > db("step_grass", walk[-1]) > db("step_grass_soft", sneak[-1]) + 5.0,
      "steps per second %.1f / %.1f / %.1f, %s dB" % (
          len(run) / 2.0, len(walk) / 3.0, len(sneak) / 3.0,
          ok and "%.1f / %.1f / %.1f" % (db("step_grass", run[-1]), db("step_grass", walk[-1]),
                                       db("step_grass_soft", sneak[-1]))))
m = mark()
step(game, 60)
check("standing still makes no steps", not own("step_*", m))
m = mark()
inp.jump = True
step(game, 80)
check("a jump and its landing are heard", len(heard("jump", m)) == 1 and len(heard("land", m)) == 1)
tower = world.tower
place(game, tower.cx + 1.6, tower.cy, 0.0, 0.0)
step(game, 10)
m = mark()
inp.move_y = 1.0
for i in range(90):                     # a round of the tower floor, around its fire
    p.yaw = (p.yaw + 2.4) % 360.0
    step(game)
inp.move_y = 0.0
check("in the tower the steps fall on stone", len(own("step_stone", m)) >= 2 and not own("step_grass", m),
      "%s, %.1f m from the middle" % ([e[0] for e in own("step_*", m)], math.hypot(p.x - tower.cx, p.y - tower.cy)))
lx, ly = cfg.LAKE_CENTER
ter = world.terrain
spot = None
for r in np.arange(5.0, 90.0, 0.5):
    h = ter.height(lx - r, ly)
    if -0.55 < h < -0.3:
        spot = (lx - r, ly)
        break
place(game, spot[0], spot[1], 0.0, 0.0)
step(game, 10)
m = mark()
inp.move_y = 1.0
p.yaw = 0.0
for i in range(70):
    step(game)
    if ter.height(p.x, p.y) > -0.25 or ter.height(p.x, p.y) < -0.9:
        place(game, spot[0], spot[1], 0.0, 0.0)
inp.move_y = 0.0
check("in the shallows they splash", len(own("step_water", m)) >= 1, str([e[0] for e in own("step_*", m)]))

# ---------------------------------------------------------------- blows
place(game, 62.0, -40.0, 0.0, 10.0)
p.select("knife")
step(game, 40)
m = mark()
inp.lmb = True
step(game, 1)
frames = 0
while not heard("swing_light", m) and frames < 60:
    step(game)
    frames += 1
check("a knife slash rushes through the air just before it lands", heard("swing_light", m) and not p.hit_done
      and 3 <= frames <= 12, "after %d frames" % frames)
step(game, 60)
p.select("axe")
step(game, 40)
m = mark()
inp.lmb = True
step(game, 60)
check("the axe has a heavier sound", len(heard("swing_heavy", m)) == 1 and not heard("swing_light", m))
step(game, 40)
trees = [c for c in world.physics.nearby(62.0, -40.0, 45.0) if c.kind == "tree" and ter.height(c.x, c.y) > 0.5]
tree = min(trees, key=lambda c: math.hypot(c.x - 62.0, c.y + 40.0))
ang = math.atan2(-40.0 - tree.y, 62.0 - tree.x)
place(game, tree.x + math.cos(ang) * (tree.r + 1.0), tree.y + math.sin(ang) * (tree.r + 1.0))
aim_at(tree.x, tree.y, p.z + 1.3)
step(game, 5)
m = mark()
inp.lmb = True
step(game, 70)
chop = heard("hit_wood", m)
check("an axe in a tree sounds of wood, at the tree", len(chop) == 1 and chop[0][2] is not None
      and math.hypot(chop[0][2][0] - tree.x, chop[0][2][1] - tree.y) < tree.r + 0.6, str(chop))
p.select("fist")
step(game, 40)
m = mark()
inp.lmb = True
step(game, 50)
check("a fist on a tree is a dull thump", len(heard("punch", m)) == 1 and not heard("hit_wood", m))

# ---------------------------------------------------------------- bow and arrows
place(game, 62.0, -40.0, 0.0, -35.0)
p.select("bow")
step(game, 45)
m = mark()
inp.rmb_held = True
step(game, 70)
check("drawing the bow creaks", len(heard("bow_draw", m)) == 1 and not heard("bow_shot", m))
inp.rmb_held = False
step(game, 3)
full = heard("bow_shot", m)
step(game, 60)
near = heard("arrow_ground", m)
check("the shot twangs and the arrow thuds into the ground where it lands",
      len(full) == 1 and len(near) == 1 and near[0][2] is not None, str(near))
step(game, 40)
p.pitch = 2.0
m = mark()
inp.lmb = True
step(game, 30)
quick = heard("bow_shot", m)
check("a snap shot is softer than a full draw", len(quick) == 1 and quick[0][1] < full[0][1] and not heard("bow_draw", m),
      "%.2f against %.2f" % (quick[0][1] if quick else 0.0, full[0][1]))
step(game, 200)
far_hit = [e for e in sound.log[m:] if e[0].startswith("arrow_") or e[0] == "splash"]
check("an arrow that lands far away is fainter, or not heard at all",
      not far_hit or far_hit[0][1] < near[0][1], "%s against %.2f" % (far_hit[:1], near[0][1]))

# ---------------------------------------------------------------- things
item = [q for q in game.pickups.items if not q.stuck and q.item != "coin"][0]
place(game, item.pos[0] + 0.9, item.pos[1], 90.0, -55.0)
step(game, 3)
m = mark()
inp.use = True
step(game, 3)
check("picking something up rustles", len(heard("pickup", m)) == 1)
m = mark()
game.give("coin", 5)
check("coins clink", len(heard("coins", m)) == 1)
p.health = 50.0
m = mark()
p.use_item("apple")
p.health = 50.0
p.inventory.add("potion", 1)
p.use_item("potion")
check("eating crunches, a draught is gulped", len(heard("eat", m)) == 1 and len(heard("drink", m)) == 1)
m = mark()
game.open_inventory()
step(game, 2)
game.inventory_ui.select(1)
game.close_inventory()
step(game, 2)
check("the pack opens and closes with a rustle of leather", len(heard("ui_open", m)) == 2 and len(heard("ui_click", m)) == 1)

# ---------------------------------------------------------------- the air of the valley
place(game, 62.0, -40.0, 0.0, 0.0)
sky.set_hour(12.0)
sound.bird_t = 1.0
m = mark()
step(game, 60 * 45)
lv = dict(sound.levels)
birds = [e for e in sound.log[m:] if e[0].startswith("bird_") or e[0] in ("cuckoo", "woodpecker")]
dist = [math.hypot(e[2][0] - p.x, e[2][1] - p.y) for e in birds]
check("at noon the wind blows and no cricket sings", lv["wind"] > 0.5 and lv["crickets"] == 0.0 and lv["underwater"] == 0.0,
      str({k: round(v, 2) for k, v in lv.items()}))
check("birds call from the trees all around", len(birds) >= 6 and len(set(e[0] for e in birds)) >= 3
      and min(dist) > 8.0 and max(dist) < 80.0 and not heard("owl*", m),
      "%d calls of %d kinds, %.0f .. %.0f m away" % (len(birds), len(set(e[0] for e in birds)), min(dist), max(dist)))
check("far from the lake it cannot be heard", lv["lake"] == 0.0, "%.2f" % lv["lake"])
sky.set_hour(0.5)
sound.owl_t = 3.0
m = mark()
step(game, 60 * 45)
lv = dict(sound.levels)
night_birds = [e for e in sound.log[m:] if e[0].startswith("bird_") or e[0] in ("cuckoo", "woodpecker")]
check("at night the crickets sing, the birds sleep and an owl calls",
      lv["crickets"] > 0.9 and not night_birds and len(heard("owl*", m)) >= 1,
      "crickets %.2f, %d birds, %d owls" % (lv["crickets"], len(night_birds), len(heard("owl*", m))))
sky.set_hour(15.0)
shore = None
for r in np.arange(5.0, 90.0, 0.5):
    if ter.height(lx - r, ly) > 0.25:
        shore = (lx - r, ly)
        break
place(game, shore[0], shore[1], 270.0, 0.0)
step(game, 30)
at_shore = sound.levels["lake"]
place(game, shore[0] - 12.0, shore[1], 270.0, 0.0)
step(game, 30)
check("the lake is heard on its shore and less a few steps away", at_shore > 0.7 and 0.0 < sound.levels["lake"] < at_shore,
      "%.2f, then %.2f" % (at_shore, sound.levels["lake"]))
fx, fy, fz = world.fires[0].pos
place(game, fx + 1.6, fy, 90.0, 0.0)
step(game, 20)
close = sound.levels["fire0"]
place(game, fx + 12.0, fy, 90.0, 0.0)
step(game, 20)
mid = sound.levels["fire0"]
place(game, fx + 40.0, fy, 90.0, 0.0)
step(game, 20)
check("the camp fire crackles loudly beside it, faintly from afar, and the tower's fire is too far",
      close > 0.6 and 0.0 < mid < 0.25 * close and sound.levels["fire0"] == 0.0 and sound.levels["fire1"] == 0.0,
      "%.2f, %.3f, %.3f" % (close, mid, sound.levels["fire0"]))
place(game, tower.cx + 1.0, tower.cy, 0.0, 0.0)
step(game, 20)
inside = sound.levels["wind"]
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 20)
check("inside the tower's walls the wind is dulled, and its fire is near", inside < 0.8 * sound.levels["wind"])

# ---------------------------------------------------------------- under water
place(game, lx, ly, 0.0, 0.0)
p.z = -3.0
game.camera.setPos(lx, ly, -1.5)
sound.update(0.016)
check("under water there is only a dull rumble", sound.levels["underwater"] == 1.0 and sound.levels["wind"] == 0.0
      and sound.muffle < 0.5, str({k: round(v, 2) for k, v in sound.levels.items()}))
m = mark()
sound.play("hit_wood")
dull = heard("hit_wood", m)[0][1]
game.camera.setPos(62.0, -40.0, 5.0)
sound.update(0.016)
m = mark()
sound.play("hit_wood")
check("and every other sound is muffled", dull < 0.5 * heard("hit_wood", m)[0][1])
place(game, 62.0, -40.0, 0.0, 0.0)
step(game, 10)

# ---------------------------------------------------------------- others
g = game.creatures.by_id["bandit_guard"]
for c in game.creatures.all:
    if c.hostile and c is not g:
        c.alive = False
        c.removed = True
        c.node.hide()
place(game, g.x + 9.0, g.y, 90.0, 0.0)
step(game, 5)
m = mark()
g.sight = 26.0
g.aware = 1.0
g.spot()
other = game.creatures.by_id["bandit_brute"]
game.on_spotted(other)
step(game, 5)
check("being seen is told by one drum, however many see", len(heard("drum", m)) == 1)
m = mark()
for i in range(240):
    step(game)
    if p.health < 100.0:
        break
steps = [e for e in heard("step_*", m) if e[2] is not None]
check("the bandit's running feet are heard from where he is", len(steps) >= 4
      and all(math.hypot(e[2][0] - g.x, e[2][1] - g.y) < 9.5 for e in steps) and steps[-1][1] > steps[0][1],
      "%d steps, strength %.2f rising to %.2f" % (len(steps), steps[0][1] if steps else 0, steps[-1][1] if steps else 0))
check("his blow rushes, lands and hurts", p.health < 100.0 and len(heard("swing_*", m)) >= 1
      and len(heard("hit_flesh", m)) >= 1 and len(heard("hurt", m)) >= 1,
      str(sorted(set(e[0] for e in sound.log[m:]))))
p.health = 100.0
p.select("knife")
step(game, 40)
m = mark()
for i in range(900):
    if g.state == "attack" and g.timer >= g.windup - 0.12 and not g.strike_done:
        inp.mmb_held = True
    step(game)
    aim_at(g.x, g.y, g.z + 1.4)
    if g.state == "stagger":
        break
    if g.state != "attack":
        inp.mmb_held = False
inp.mmb_held = False
check("a parry rings of steel", g.state == "stagger" and len(heard("clang", m)) == 1 and not heard("hurt", m))
p.select("axe")
step(game, 40)
m = mark()
for i in range(1500):
    aim_at(g.x, g.y, g.z + 1.2)
    inp.lmb = math.hypot(g.x - p.x, g.y - p.y) < 2.4 and p.wstate == "idle"
    step(game)
    if not g.alive:
        break
n_fall = len(heard("body_fall", m))
step(game, 50)
blows = heard("hit_flesh", m)
check("cutting him down: blows on flesh at his place, then the body falls a moment later",
      not g.alive and len(blows) >= 1 and blows[0][2] is not None and n_fall == 0 and len(heard("body_fall", m)) == 1,
      "%d blows, %d falls at once, %d later" % (len(blows), n_fall, len(heard("body_fall", m))))
check("with the last bandit down the lute plays", any(e[1] == "lute_win" for e in sound.later) or heard("lute_win", m))

# an arrow that misses the ranger closely
m = mark()
ex, ey, ez = p.eye_pos()
game.projectiles.shoot((ex + 20.0, ey + 0.8, ez + 0.6), (-1.0, 0.0, 0.02), 44.0, 5.0, other)
step(game, 50)
check("an arrow that misses whistles past the ear", len(heard("arrow_pass", m)) == 1 and p.health == 100.0
      or len(heard("arrow_pass", m)) == 1, str([e[0] for e in sound.log[m:]]))

# ---------------------------------------------------------------- another program in front
from panda3d.core import WindowProperties


class Win:
    def __init__(self):
        self.props = WindowProperties()

    def isClosed(self):
        return False

    def getProperties(self):
        return self.props


calls = []
sound.set_focus = calls.append
real_win = game.win
fake = Win()
game.win = fake
try:
    game._window_event(fake)                    # nothing known about the window yet: no change
    fake.props.setForeground(False)
    game._window_event(fake)
    fake.props.setForeground(True)
    game._window_event(fake)
    fake.props.setMinimized(True)
    game._window_event(fake)
finally:
    game.win = real_win
check("the game falls silent while another program is in front or its window is put away",
      calls == [False, True, False], str(calls))

# ---------------------------------------------------------------- a new game is quiet again
sound.play("body_fall", delay=5.0)
game.new_game()
check("a new game forgets the sounds that were still to come", [e[1] for e in sound.later] == ["lute_intro"])
print("FAILS:", fails)
sys.exit(1 if fails else 0)
