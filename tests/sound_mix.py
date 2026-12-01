"""Records what the game sounds like, without playing it: the sound library is told to write its
output into tests/out/mix.wav instead of the sound card. A short scripted scene runs in real time
(about 40 seconds), then the recording is measured: how loud the air of the valley is, how far
footsteps and blows stand out, that nothing clips, and that a sound on the right comes from the
right. It also saves a picture of the recording (tests/out/mix.png). Not part of run_all.py."""
import math
import os
import struct
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
os.makedirs(OUT, exist_ok=True)
WAV = os.path.join(OUT, "mix.wav")
if os.path.isfile(WAV):
    os.remove(WAV)
CONF = os.path.join(OUT, "alsoft.ini")
with open(CONF, "w") as f:
    # no limiter: the file shows the bare sum of all sounds, so a mix that is too loud shows as such
    f.write("[general]\ndrivers = wave\nchannels = stereo\nfrequency = 44100\noutput-limiter = false\n\n"
            "[wave]\nfile = %s\n" % WAV.replace("\\", "/"))
# these must be set before the sound library is loaded; "wave" alone means: no sound card, ever
os.environ["ALSOFT_CONF"] = CONF
os.environ["ALSOFT_DRIVERS"] = "wave"

import numpy as np

from harness import place, start

from game import soundgen as sg

game = start(size=(640, 360), shadows=1, grass=1, audio=True)
mgr = game.sfxManagerList[0]
sound = game.sound
if not (mgr.isValid() and sound.active and os.path.isfile(WAV)):
    print("the sound library did not open the file; nothing recorded (and nothing played)")
    sys.exit(1)
game.settings["volume"] = 0.8
game.settings["ambience"] = 0.6
T0 = time.perf_counter()
frame = 0
marks = []


def run(seconds):
    """Let the game run in real time, 60 steps a second."""
    global frame
    for _ in range(int(round(seconds * 60))):
        game.taskMgr.step()
        frame += 1
        wait = T0 + frame / 60.0 - time.perf_counter()
        if wait > 0.0:
            time.sleep(wait)


def mark(name):
    marks.append((name, time.perf_counter() - T0))


game.new_game()
sound.reset()                           # no lute over the measurements
p = game.player
inp = game.inp
for c in game.creatures.all:
    c.alive = False                     # nobody else makes a noise
    c.removed = True
    c.node.hide()
game.world.sky.set_hour(12.0)
place(game, 62.0, -40.0, 0.0, 0.0)
run(0.5)
mgr.setVolume(1.0)                      # into the file, not the loudspeakers
t_on = time.perf_counter() - T0         # up to here the file holds pure silence
run(1.5)
sound.bird_t = 99.0                     # the first seconds without birds: the bare air
mark("air")
run(4.0)
mark("birds")
sound.bird_t = 0.0
run(8.0)
sound.bird_t = 99.0
run(1.5)
mark("walk")
inp.move_y = 1.0
run(4.0)
inp.move_y = 0.0
place(game, 62.0, -40.0, 0.0, 0.0)
mark("hush")
game.settings["ambience"] = 0.0         # single sounds are measured without the air around them
run(2.5)
mark("right")
sound.play("hit_wood", 1.0, (p.x + 4.0, p.y, p.z + 1.6), vary=0.0)
run(1.0)
mark("left")
sound.play("hit_wood", 1.0, (p.x - 4.0, p.y, p.z + 1.6), vary=0.0)
run(1.0)
mark("ahead")
sound.play("hit_wood", 1.0, (p.x, p.y + 4.0, p.z + 1.6), vary=0.0)
run(1.0)
mark("far")
sound.play("hit_wood", 1.0, (p.x, p.y + 30.0, p.z + 1.6), vary=0.0)
run(1.0)
mark("clang")
sound.play("clang", 1.25, vary=0.0)
run(1.5)
mark("step")
sound.step("grass", 0.7)
run(0.7)
mark("air again")
game.settings["ambience"] = 0.6
run(2.5)
mark("fight")                           # the worst case: everything at once
for k in range(6):
    sound.play("clang", 1.25)
    sound.play("hit_flesh", 1.2, (p.x + 1.0, p.y + 1.0, p.z + 1.2))
    sound.play("hurt", 1.3)
    sound.play("swing_heavy", 1.0)
    run(0.25)
run(1.0)
mark("fire")
fx, fy, fz = game.world.fires[0].pos
place(game, fx + 1.6, fy, 90.0, 0.0)
run(5.0)
mark("night")
place(game, 62.0, -40.0, 0.0, 0.0)
game.world.sky.set_hour(0.5)
sound.owl_t = 99.0
run(6.0)
mark("end")
real = time.perf_counter() - T0
mgr.setVolume(0.0)
run(0.3)
sound.reset()
for m in list(game.sfxManagerList) + [game.musicManager]:
    m.shutdown()                        # the library closes the file when its last user is gone
time.sleep(0.5)

# ====================================================================== measuring
def read_recording(path):
    """The library writes 32-bit floating point samples, which the wave module does not read."""
    with open(path, "rb") as fh:
        b = fh.read()
    assert b[:4] == b"RIFF" and b[8:12] == b"WAVE", "not a WAV file"
    pos = 12
    kind = chans = bits = None
    body = b""
    while pos + 8 <= len(b):
        cid = b[pos:pos + 4]
        size = struct.unpack("<I", b[pos + 4:pos + 8])[0]
        if cid == b"data":
            whole = size in (0, 0xFFFFFFFF) or pos + 8 + size > len(b)
            body = b[pos + 8:] if whole else b[pos + 8:pos + 8 + size]
            break
        chunk = b[pos + 8:pos + 8 + size]
        if cid == b"fmt ":
            kind, chans, _rate, _bps, _align, bits = struct.unpack("<HHIIHH", chunk[:16])
            if kind == 0xFFFE:
                kind = struct.unpack("<H", chunk[24:26])[0]
        pos += 8 + size + (size & 1)
    if kind == 3 and bits == 32:
        data = np.frombuffer(body[:len(body) // 4 * 4], dtype="<f4").astype(np.float64)
    elif kind == 1 and bits == 16:
        data = np.frombuffer(body[:len(body) // 2 * 2], dtype="<i2").astype(np.float64) / 32767.0
    else:
        raise ValueError("a recording of kind %s with %s bits" % (kind, bits))
    return data[:len(data) // chans * chans].reshape(-1, chans).T


x = read_recording(WAV)
secs = x.shape[1] / sg.SR
print("recorded %.1f s (the scene took %.1f s, %d frames)" % (secs, real, frame))
# the file starts when the library opens, long before the scene: find where the silence ends
first = int(np.argmax(np.abs(x).max(axis=0) > 1e-4))
shift = first / sg.SR - t_on
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def part(name, a=0.0, b=None):
    """The recording between a mark and the next one (or a .. b seconds after the mark)."""
    names = [m[0] for m in marks]
    i = names.index(name)
    t0 = marks[i][1] + shift + a
    t1 = marks[i + 1][1] + shift if b is None else marks[i][1] + shift + b
    return x[:, max(0, int(t0 * sg.SR)):max(0, int(t1 * sg.SR))]


def db(v):
    return 20.0 * math.log10(max(v, 1e-9))


def level(seg):
    return db(sg.rms(seg))


def peak(seg):
    return db(float(np.abs(seg).max()))


air = part("air", 0.5)
birds = part("birds")
walk = part("walk", 0.3, 4.0)
one = part("step", 0.0, 0.5)
air_loud = sg.loudness(air, True)       # the average
air_top = sg.loudness(air)              # its loudest tenth of a second
print("the bare air: %.1f dB (to the ear %.1f, in a gust %.1f)   the loudest bird: to the ear %.1f"
      % (level(air), air_loud, air_top, sg.loudness(birds)))
print("one footstep on grass: to the ear %.1f, peak %.1f dB   walking in the wind: %.1f dB, peak %.1f dB"
      % (sg.loudness(one), peak(one), level(walk), peak(walk)))
check("the air of the valley is quiet but there", -55.0 < level(air) < -30.0, "%.1f dB" % level(air))
check("a bird stands out of it without being loud", air_top + 3.0 < sg.loudness(birds) < -18.0,
      "%.1f against %.1f" % (sg.loudness(birds), air_top))
check("a footstep stands out of it too", air_top + 3.0 < sg.loudness(one) < -20.0,
      "%.1f against %.1f" % (sg.loudness(one), air_top))


def crisp(seg):
    """The rustle of a sound, 10 ms at a time: where footsteps show best against the wind."""
    y = sg.spectral(seg.mean(axis=0), lambda fr: sg.band_gain(fr, 1200.0, 7000.0))
    win = sg.SR // 100
    return np.sqrt(np.mean(np.square(y[:len(y) // win * win].reshape(-1, win)), axis=1))


env = crisp(walk)
floor = float(np.median(crisp(air)))
steps = 0
last = -99
for i, v in enumerate(env):
    if v > 2.5 * floor and i - last > 20:
        steps += 1
        last = i
check("walking is a row of footsteps", 7 <= steps <= 12, "%d steps in 3.7 s" % steps)
r = part("right", 0.0, 0.6)
l = part("left", 0.0, 0.6)
c = part("ahead", 0.0, 0.6)
far = part("far", 0.0, 0.6)


def sides(seg):
    return db(sg.rms(seg[0])), db(sg.rms(seg[1]))


print("a blow on the right: left %.1f, right %.1f dB   on the left: left %.1f, right %.1f dB   ahead: %.1f, %.1f dB"
      % (sides(r) + sides(l) + sides(c)))
check("a sound on the right comes from the right", sides(r)[1] > sides(r)[0] + 8.0)
check("a sound on the left comes from the left", sides(l)[0] > sides(l)[1] + 8.0)
check("but the other ear still hears a little of it", sides(r)[1] - sides(r)[0] < 30.0 and sides(l)[0] - sides(l)[1] < 30.0,
      "%.0f dB and %.0f dB apart" % (sides(r)[1] - sides(r)[0], sides(l)[0] - sides(l)[1]))
check("a sound straight ahead comes from the middle", abs(sides(c)[0] - sides(c)[1]) < 2.0)
check("the same sound 30 m away is much fainter", peak(far) < peak(c) - 12.0, "%.1f dB against %.1f dB" % (peak(far), peak(c)))
cl = part("clang", 0.0, 1.2)
fight = part("fight")
print("a parry: peak %.1f dB   a fight with everything at once: peak %.1f dB, %.1f dB on average"
      % (peak(cl), peak(fight), level(fight)))
check("a parry is far louder than a footstep", sg.loudness(cl) > sg.loudness(one) + 6.0 and peak(cl) < -3.0,
      "to the ear %.1f against %.1f" % (sg.loudness(cl), sg.loudness(one)))
whole = float(np.abs(x).max())
clipped = int((np.abs(x) > 0.985).sum())
check("nothing clips, even with everything at once", whole < 0.99 and clipped == 0, "highest sample %.3f, %d at the limit"
      % (whole, clipped))
fire = part("fire", 1.5)
night = part("night", 2.5)
print("by the fire: %.1f dB, peak %.1f dB   night: %.1f dB" % (level(fire), peak(fire), level(night)))
check("the fire is louder than the air and crackles", level(fire) > level(air) + 3.0 and peak(fire) > level(fire) + 12.0)
f = np.fft.rfftfreq(night.shape[1], 1.0 / sg.SR)
s = np.abs(np.fft.rfft(night.mean(axis=0))) ** 2
high = float(s[(f > 3500.0) & (f < 6000.0)].sum() / s.sum())
check("at night the crickets are in the air", high > 0.03, "%.0f %% of the sound lies in their band" % (high * 100.0))

# ---- a picture of it all
try:
    from PIL import Image, ImageDraw
    m = x.mean(axis=0)
    width, height, n = 1500, 256, 2048
    hop = max(1, (len(m) - n) // width)
    w = np.hanning(n)
    cols = [np.abs(np.fft.rfft(m[a:a + n] * w)) for a in range(0, len(m) - n, hop)][:width]
    spec = np.array(cols).T
    rows = np.geomspace(40.0, 12000.0, height)
    idx = np.clip(np.searchsorted(np.fft.rfftfreq(n, 1.0 / sg.SR), rows), 0, spec.shape[0] - 1)
    img = np.clip((20.0 * np.log10(spec[idx] / (n * 0.25) + 1e-7) + 96.0) / 80.0, 0.0, 1.0)[::-1]
    im = Image.fromarray((img * 255).astype(np.uint8)).convert("RGB")
    d = ImageDraw.Draw(im)
    for name, t in marks:
        px = int((t + shift) * sg.SR / hop)
        d.line((px, 0, px, height), fill=(255, 200, 60))
        d.text((px + 3, 2), name, fill=(255, 220, 120))
    im.save(os.path.join(OUT, "mix.png"))
    print("picture:", os.path.join(OUT, "mix.png"))
except Exception as exc:
    print("no picture:", exc)
print("recording:", WAV)
print("FAILS:", fails)
sys.exit(1 if fails else 0)
