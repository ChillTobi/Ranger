"""Plays the sounds: single ones at places in the world, and the loops that fill the valley's air.

The game always tells this module what happens (a step, a blow, a bird); whether anything can be
heard depends on the sound card. Without one, or in the tests, nothing is played, but `log` and
`levels` still say what would be."""
import math
import os
import random

from panda3d.core import AudioSound, Filename

from . import config as cfg
from .mathutil import clamp

FX = "volume"           # ruled by the setting "Sounds"
AIR = "ambience"        # ruled by the setting "Forest, wind and water"
MUSIC = "music"         # ruled by the setting "Music"

# The music behind the title: the one thing here that is played from a file as it is (music/CREDITS.txt
# says whose it is). The first of music/title.ogg, .wav, .flac, .mp3 that is there is played.
MUSIC_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "music")
MUSIC_TYPES = (".ogg", ".wav", ".flac", ".mp3")
MUSIC_GAIN = 0.9        # how loud it is played with the setting at 100 %
MUSIC_RISE = 2.5        # seconds in which it comes up behind the title ...
MUSIC_FALL = 7.0        # ... and in which it dies away when a game begins


def title_music():
    """The file that is played behind the title, or None."""
    for ext in MUSIC_TYPES:
        path = os.path.join(MUSIC_FOLDER, "title" + ext)
        if os.path.isfile(path):
            return path
    return None

# name: how loud it is played (dB on the scale of soundgen.loudness: a sharp blow at full strength
# reads about -16, a whistle about -5), how far it carries in metres (0 = only ever played at the
# ranger's own ears), and the setting that rules it
SHOTS = {
    "step_grass": (-25.0, 40.0, FX), "step_stone": (-24.0, 44.0, FX), "step_water": (-23.0, 46.0, FX),
    "step_grass_soft": (-35.0, 16.0, FX), "step_stone_soft": (-35.0, 16.0, FX), "step_water_soft": (-32.0, 22.0, FX),
    "land": (-25.0, 28.0, FX), "jump": (-33.0, 16.0, FX),
    "swing_light": (-28.0, 22.0, FX), "swing_heavy": (-25.0, 26.0, FX), "whirl": (-30.0, 18.0, FX),
    "hit_flesh": (-19.0, 45.0, FX), "hit_wood": (-18.0, 55.0, FX), "hit_stone": (-17.0, 55.0, FX),
    "hit_ground": (-21.0, 35.0, FX), "punch": (-22.0, 30.0, FX), "clang": (-18.0, 70.0, FX),
    "hurt": (-19.0, 30.0, FX), "body_fall": (-21.0, 35.0, FX),
    "bow_draw": (-33.0, 12.0, FX), "bow_shot": (-19.0, 80.0, FX), "arrow_pass": (-22.0, 20.0, FX),
    "arrow_wood": (-20.0, 45.0, FX), "arrow_ground": (-23.0, 35.0, FX), "arrow_stone": (-20.0, 45.0, FX),
    "arrow_flesh": (-20.0, 35.0, FX),
    "splash": (-19.0, 50.0, FX), "skip": (-24.0, 40.0, FX), "pickup": (-28.0, 15.0, FX), "coins": (-26.0, 18.0, FX),
    "eat": (-27.0, 12.0, FX), "drink": (-27.0, 12.0, FX), "chest": (-23.0, 25.0, FX), "sizzle": (-27.0, 18.0, FX),
    "blast": (-12.0, 320.0, FX),
    "glass_break": (-17.0, 60.0, FX), "ignite": (-17.0, 70.0, FX), "scream": (-14.0, 110.0, FX),
    "firework": (-12.0, 700.0, FX), "rocket_launch": (-17.0, 160.0, FX), "rocket_fuse": (-26.0, 18.0, FX),
    "whet": (-25.0, 14.0, FX),
    "ui_click": (-31.0, 0.0, FX), "ui_open": (-29.0, 0.0, FX), "drum": (-19.0, 0.0, FX),
    "lute_intro": (-23.0, 0.0, FX), "lute_win": (-22.0, 0.0, FX), "flute": (-23.0, 70.0, FX),
    "bird_tit": (-19.0, 180.0, AIR), "bird_finch": (-19.0, 180.0, AIR), "bird_black": (-18.0, 180.0, AIR),
    "bird_warble": (-20.0, 180.0, AIR), "cuckoo": (-19.0, 260.0, AIR), "woodpecker": (-19.0, 260.0, AIR),
    "owl": (-19.0, 240.0, AIR), "owl_deep": (-19.0, 300.0, AIR), "owl_kewick": (-21.0, 240.0, AIR),
    "owl_tawny": (-20.0, 260.0, AIR), "owl_little": (-21.0, 220.0, AIR),
    "croak": (-19.0, 200.0, AIR), "coo": (-25.0, 40.0, AIR), "kak": (-19.0, 380.0, AIR),
    "spell": (-20.0, 40.0, FX),
    "growl": (-17.0, 95.0, FX), "eagle": (-19.0, 430.0, AIR), "howl": (-18.0, 430.0, AIR),
    "wolf_growl": (-18.0, 60.0, FX), "wolf_snarl": (-16.0, 80.0, FX), "lion_snarl": (-16.0, 90.0, FX),
    "bear_grunt": (-17.0, 80.0, FX),
    "quack": (-22.0, 110.0, AIR), "flutter": (-22.0, 70.0, FX), "song": (-24.0, 60.0, FX),
    "snore": (-27.0, 16.0, FX), "bark": (-15.0, 90.0, FX), "pant": (-30.0, 10.0, FX), "sniff": (-31.0, 8.0, FX),
    "croak": (-26.0, 40.0, AIR), "buzz": (-33.0, 5.0, FX), "heron": (-17.0, 260.0, AIR),
    "hoof": (-24.0, 26.0, FX), "paw": (-26.0, 18.0, FX),
    "grunt": (-24.0, 28.0, FX), "snort": (-21.0, 40.0, FX), "pig_snore": (-26.0, 20.0, FX),     # (the wild pigs)       # (a deer in flight; the bear walking)
}
# the loops lie well under the single sounds: a bed for them, not a rival
LOOPS = {"wind": -33.0, "crickets": -34.0, "lake": -30.0, "fire": -22.0, "underwater": -25.0, "waterfall": -21.0,
         "brook": -27.0, "rain": -27.0}
BARK = (-15.0, 70.0)    # a shout in a fight: louder, and heard further
SPEECH = (-17.0, 35.0)  # a spoken line: how loud (dB, as SHOTS) and how far it carries; ruled by "Voices"
SIDE = 0.56             # a sound straight to one side is played 50 degrees to that side, see _place()
FIRE_REACH = 28.0
FALL_REACH = 70.0       # the waterfall is heard from the meadow
BROOK_REACH = 15.0      # the stream only near its banks
BIRDS = ("bird_tit", "bird_finch", "bird_black", "bird_warble", "cuckoo", "woodpecker")
BIRD_WEIGHTS = (3.0, 3.0, 2.5, 3.0, 0.6, 0.7)
OWLS = ("owl", "owl_tawny", "owl_deep", "owl_kewick", "owl_little")
OWL_WEIGHTS = (2.0, 2.0, 1.5, 1.5, 1.5)


def carry(d, reach):
    """How much of a sound arrives over the distance d, if it can be heard as far as reach."""
    if d >= reach:
        return 0.0
    near = reach / 7.0
    return min(1.0, (reach - d) / (0.25 * reach)) / (1.0 + (d / near) ** 2)


def gain_for(target_db, file_db):
    return 10.0 ** ((target_db - file_db) / 20.0)


class Sound:
    def __init__(self, game):
        self.game = game
        self.rng = random.Random(4711)
        self.log = []                   # the last sounds: (name, strength 0 .. 1, position or None)
        self.levels = {}                # how strong each loop is meant to be right now (0 .. 1)
        self.later = []                 # [seconds left, name, volume, position, pitch, vary]
        self.ear = (0.0, 0.0, 0.0)
        self.axes = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))    # right, forward, up of the head
        self.muffle = 1.0               # under water everything is dull
        self.time = 0.0
        self.bird_t = 2.5
        self.owl_t = 9.0
        self.shore_t = 0.0
        self.shore = 0.0
        self.drum_time = -99.0
        self.click_time = -99.0
        self.fire_slots = 0
        self.brook_t = 0.0
        self.brook_pos = (0.0, 0.0, 0.0)
        self.folder = None
        self.index = {}
        self.voices = {}                # (name, take, placed in the world) -> [AudioSound, ...]
        self.last_take = {}
        self.loops = {}                 # key -> [AudioSound, strength now]
        self.music = None               # the music behind the title: AudioSound ...
        self.music_now = 0.0            # ... and how far it is faded in (0 .. 1)
        self.music_file = title_music()
        self.speech = None              # the line someone is speaking: AudioSound
        self.shouts = []                # bandits' shouts still sounding
        self.speech_who = None          # ... who speaks it, and how loud it is, moment by moment (see voice_level)
        self.speech_env = None
        self._envelopes = {}
        self.spoken = {}                # who -> {line: entry of voices/index.json}, see voices.py
        self.active = False
        mgrs = getattr(game, "sfxManagerList", None)
        self.mgr = mgrs[0] if (mgrs and mgrs[0].isValid()) else None

    # ------------------------------------------------------------------ loading
    def load_steps(self):
        """Make the sound files if they are not there yet, then read them. Yields progress 0 .. 1."""
        if self.mgr is None:
            return
        from . import soundgen
        try:
            if not soundgen.cache_ready():
                for done, total in soundgen.build_steps():
                    yield 0.9 * done / total
            self.folder, self.index = soundgen.load_index()
            mgr = self.mgr
            mgr.audio3dSetDropOffFactor(0.0)        # distance is worked out here, see carry()
            mgr.audio3dSetDopplerFactor(0.0)
            for name in SHOTS:
                entry = self.index[name]
                for take in range(len(entry["files"])):
                    self._voice(name, take, SHOTS[name][1] > 0.0)
            from . import voices
            self.spoken = voices.load_index()
            self.active = True
        except Exception as exc:                    # no sound is no reason not to play
            print("[sound] off: %r" % (exc,))
            self.active = False
        yield 1.0

    def _file(self, name, take):
        return Filename.fromOsSpecific(os.path.join(self.folder, self.index[name]["files"][take]))

    def _voice(self, name, take, placed):
        """A player for this file that is free right now."""
        pool = self.voices.setdefault((name, take, placed), [])
        for v in pool:
            if v.status() != AudioSound.PLAYING:
                return v
        if len(pool) < (3 if placed else 2):
            v = self.mgr.getSound(self._file(name, take), placed)
            pool.append(v)
            return v
        v = max(pool, key=lambda s: s.getTime())    # all busy: the one that is furthest along
        v.stop()
        return v

    # ------------------------------------------------------------------ single sounds
    def play(self, name, volume=1.0, pos=None, pitch=1.0, vary=0.06, delay=0.0):
        """Play a sound once. Without pos it is heard at the ranger's own ears; with pos it comes
        from that place in the world, quieter with distance and from the proper side."""
        target, reach, group = SHOTS[name]
        if delay > 0.0:
            self.later.append([delay, name, volume, pos, pitch, vary])
            return
        strength = volume * self.muffle
        if pos is not None:
            ex, ey, ez = self.ear
            d = math.sqrt((pos[0] - ex) ** 2 + (pos[1] - ey) ** 2 + (pos[2] - ez) ** 2)
            strength *= carry(d, reach)
        if strength < 0.004:
            return
        self.log.append((name, strength, pos))
        del self.log[:-400]
        if not self.active:
            return
        entry = self.index[name]
        takes = len(entry["files"])
        take = self.rng.randrange(takes)
        if takes > 1 and take == self.last_take.get(name):
            take = (take + 1) % takes
        self.last_take[name] = take
        placed = pos is not None and reach > 0.0
        v = self._voice(name, take, placed)
        v.setVolume(min(1.0, strength * gain_for(target, entry["db"][take])) * self.game.settings[group])
        v.setPlayRate(pitch * (1.0 + self.rng.uniform(-vary, vary)))
        if placed:
            x, y, z = self._place(pos)
            v.set3dAttributes(x, y, z, 0.0, 0.0, 0.0)
        v.play()

    def _place(self, pos):
        """Where a sound is put for the sound library. The library plays a sound that is straight to
        one side into one ear only, which is hard on the ears with headphones; so the angle to the
        side is made smaller here (90 degrees become 50), and the other ear always hears a little."""
        ex, ey, ez = self.ear
        right, fwd, up = self.axes
        dx, dy, dz = pos[0] - ex, pos[1] - ey, pos[2] - ez
        d = math.sqrt(dx * dx + dy * dy + dz * dz)
        if d < 1e-4:
            return pos
        r = dx * right[0] + dy * right[1] + dz * right[2]
        f = dx * fwd[0] + dy * fwd[1] + dz * fwd[2]
        u = dx * up[0] + dy * up[1] + dz * up[2]
        angle = math.asin(clamp(r / d, -1.0, 1.0)) * SIDE
        rest = math.hypot(f, u)
        k = d * math.cos(angle) / rest if rest > 1e-6 else 0.0
        r = d * math.sin(angle)
        f, u = (f * k, u * k) if rest > 1e-6 else (d * math.cos(angle), 0.0)
        return (ex + r * right[0] + f * fwd[0] + u * up[0], ey + r * right[1] + f * fwd[1] + u * up[1],
                ez + r * right[2] + f * fwd[2] + u * up[2])

    def stop(self, name):
        """Cut a sound short (the creak of the bow when the arrow flies)."""
        self.later = [e for e in self.later if e[1] != name]
        for (key, _take, _placed), pool in self.voices.items():
            if key == name:
                for v in pool:
                    if v.status() == AudioSound.PLAYING:
                        v.stop()

    # ------------------------------------------------------------------ spoken lines
    def say(self, who, key, pos):
        """Someone speaks a line of voices.py from pos (his mouth). What he was saying before is cut
        off. Lines that have no sound file (yet) stay silent."""
        self.hush()
        self.speech_who = None
        target, reach = SPEECH
        ex, ey, ez = self.ear
        d = math.sqrt((pos[0] - ex) ** 2 + (pos[1] - ey) ** 2 + (pos[2] - ez) ** 2)
        strength = self.muffle * carry(d, reach)
        name = "voice:%s/%s" % (who, key)
        self.log.append((name, strength, pos))
        del self.log[:-400]
        entry = self.spoken.get(who, {}).get(key)
        if not self.active or entry is None or strength < 0.004:
            return
        from . import voices
        v = self.mgr.getSound(Filename.fromOsSpecific(os.path.join(voices.FOLDER, entry["file"])), True)
        v.setVolume(min(1.0, strength * gain_for(target, entry["db"])) * self.game.settings["voices"])
        x, y, z = self._place(pos)
        v.set3dAttributes(x, y, z, 0.0, 0.0, 0.0)
        v.play()
        self.speech = v
        self.speech_who = who
        self.speech_env = self._envelope(os.path.join(voices.FOLDER, entry["file"]))

    def bark(self, who, key, pos):
        """A shout in a fight (a bandit's): like say(), but it cuts nobody off, and it carries further."""
        target, reach = BARK
        ex, ey, ez = self.ear
        d = math.sqrt((pos[0] - ex) ** 2 + (pos[1] - ey) ** 2 + (pos[2] - ez) ** 2)
        strength = self.muffle * carry(d, reach)
        self.log.append(("voice:%s/%s" % (who, key), strength, pos))
        del self.log[:-400]
        entry = self.spoken.get(who, {}).get(key)
        if not self.active or entry is None or strength < 0.004:
            return
        from . import voices
        self.shouts = [v for v in self.shouts if v.status() == AudioSound.PLAYING][-2:]
        v = self.mgr.getSound(Filename.fromOsSpecific(os.path.join(voices.FOLDER, entry["file"])), True)
        v.setVolume(min(1.0, strength * gain_for(target, entry["db"])) * self.game.settings["voices"])
        x, y, z = self._place(pos)
        v.set3dAttributes(x, y, z, 0.0, 0.0, 0.0)
        v.play()
        self.shouts.append(v)

    def hush(self):
        """Whoever was speaking stops (the talk is over)."""
        if self.speech is not None:
            self.speech.stop()
            self.speech = None

    ENV_RATE = 50.0                     # loudness measured so many times a second

    def _envelope(self, path):
        """How loud a spoken line is, moment by moment (0 .. 1, its loudest syllables near 1): what moves the
        speaker's jaw (Humanoid.speech). Read once from the file and kept."""
        if path in self._envelopes:
            return self._envelopes[path]
        env = None
        try:
            import wave
            import numpy as np
            with wave.open(path, "rb") as w:
                rate, width, chans = w.getframerate(), w.getsampwidth(), w.getnchannels()
                raw = w.readframes(w.getnframes())
            a = np.frombuffer(raw, dtype={1: np.int8, 2: np.int16, 4: np.int32}[width]).astype(np.float32)
            a = a.reshape(-1, chans).mean(axis=1)
            hop = max(1, int(rate / self.ENV_RATE))
            n = len(a) // hop
            rms = np.sqrt((a[:n * hop].reshape(n, hop) ** 2).mean(axis=1))
            top = float(np.percentile(rms, 95)) if n else 0.0
            env = np.clip(rms / top, 0.0, 1.0) if top > 0 else np.zeros(n)
        except Exception:                   # (no file, or one it cannot read: the face moves by the words)
            env = None
        self._envelopes[path] = env
        return env

    def voice_level(self, who):
        """How wide who's mouth is open right now, by the line he is speaking (0 .. 1), or None when no line of
        his is being heard."""
        v = self.speech
        if v is None or self.speech_who != who or self.speech_env is None or v.status() != AudioSound.PLAYING:
            return None
        i = int(v.getTime() * self.ENV_RATE)
        env = self.speech_env
        return float(env[i]) if 0 <= i < len(env) else 0.0

    def speaking(self):
        return self.speech is not None and self.speech.status() == AudioSound.PLAYING

    def reset(self):
        """A new game or a loaded one: nothing of the old one rings on (but the click of the button
        that started it is left alone)."""
        self.later = []
        self.hush()
        for (name, _take, _placed), pool in self.voices.items():
            if name.startswith("ui_"):
                continue
            for v in pool:
                if v.status() == AudioSound.PLAYING:
                    v.stop()

    def spotted(self):
        """The drum that says: you have been seen. Not for every bandit that joins in."""
        if self.time - self.drum_time > 6.0:
            self.drum_time = self.time
            self.play("drum", vary=0.02)

    def step(self, surface, volume, pos=None, pitch=1.0, soft=False):
        """A footfall on grass, stone or water; soft: set down slowly, when sneaking."""
        self.play("step_" + surface + ("_soft" if soft else ""), volume, pos, pitch, 0.08)

    def surface(self, x, y, z):
        """What the feet meet at this place: grass, stone or water."""
        ter = self.game.world.terrain
        ground = ter.height(x, y)
        if z > ground + 0.12:
            return "stone"                          # standing on the tower's stairs or floors
        if ground < ter.water_level(x, y) - 0.08:
            return "water"
        if self.game.weather.mud(x, y) > 0.4:
            return "water"                          # the swamp's mud squelches like a shallow pool (more of it after rain)
        if self.game.world.tower.inside(x, y):
            return "stone"
        return "grass"

    # ------------------------------------------------------------------ settings and window
    def apply_volume(self, key=None):
        """A volume slider moved: let the player hear the new strength."""
        if key == FX and self.time - self.click_time > 0.12:
            self.click_time = self.time
            self.play("ui_click", 1.6, vary=0.0)

    def set_focus(self, flag):
        """Silence while another program is in front."""
        if self.mgr is not None:
            self.mgr.setVolume(1.0 if flag else 0.0)

    # ------------------------------------------------------------------ music
    def music_heard(self):
        """Is the title's music sounding right now (so that the lute need not greet a new game)?"""
        return bool(self.active and self.music is not None and self.music_now > 0.0
                    and self.game.settings[MUSIC] > 0.0)

    def _music(self, dt):
        """The music plays behind the title, from the start of the game until a game begins; then it
        dies away. (A game's own menus are quiet: only the first title has it.)"""
        game = self.game
        want = 1.0 if (game.state == "menu" and not game.in_game) else 0.0
        self.levels["music"] = want
        if not self.active or self.music_file is None:
            return
        if self.music is None:
            if want <= 0.0:
                return
            self.music = self.mgr.getSound(Filename.fromOsSpecific(self.music_file), False)
            self.music.setLoop(True)
            self.music_now = 0.0
        if want > self.music_now:
            self.music_now = min(want, self.music_now + dt / MUSIC_RISE)
        else:
            self.music_now = max(want, self.music_now - dt / MUSIC_FALL)
        playing = self.music.status() == AudioSound.PLAYING
        if self.music_now <= 0.0:
            if playing:
                self.music.stop()
            return
        self.music.setVolume(self.music_now ** 2 * MUSIC_GAIN * game.settings[MUSIC])    # (squared: even to the ear)
        if not playing:
            self.music.play()

    # ------------------------------------------------------------------ loops
    def _loop(self, key, name, level, dt, pos=None):
        self.levels[key] = level
        if not self.active:
            return
        target = min(1.0, level * gain_for(LOOPS[name], self.index[name]["db"][0])) * self.game.settings[AIR]
        slot = self.loops.get(key)
        if slot is None:
            if target < 0.0008:
                return
            snd = self.mgr.getSound(self._file(name, 0), pos is not None)
            snd.setLoop(True)
            slot = self.loops[key] = [snd, 0.0]
        snd, now = slot
        if pos is not None:
            x, y, z = self._place(pos)
            snd.set3dAttributes(x, y, z, 0.0, 0.0, 0.0)
        now += (target - now) * min(1.0, dt * 2.5)
        if abs(target - now) < 0.0004:
            now = target
        slot[1] = now
        playing = snd.status() == AudioSound.PLAYING
        if now < 0.0008 and target < 0.0008:
            if playing:
                snd.stop()
            return
        snd.setVolume(now)
        if not playing:
            snd.play()

    def _near_water(self, x, y):
        """1 at the water's edge, falling to 0 some thirty metres from it."""
        ter = self.game.world.terrain
        level = cfg.WATER_LEVEL - 0.05
        if ter.height(x, y) < level:
            return 1.0
        for r in (3.0, 6.0, 10.0, 15.0, 21.0, 28.0):
            for k in range(8):
                a = k * math.pi / 4.0 + r
                if ter.height(x + math.cos(a) * r, y + math.sin(a) * r) < level:
                    return (1.0 - r / 32.0) ** 1.5
        return 0.0

    # ------------------------------------------------------------------ every frame
    def update(self, dt):
        game = self.game
        world = game.world
        if world is None:
            return
        self.time += dt
        self._music(dt)
        cam = game.camera
        p = cam.getPos(game.render)
        ex, ey, ez = p[0], p[1], p[2]
        self.ear = (ex, ey, ez)
        q = cam.getQuat(game.render)
        r, f, u = q.getRight(), q.getForward(), q.getUp()
        self.axes = ((r[0], r[1], r[2]), (f[0], f[1], f[2]), (u[0], u[1], u[2]))
        ter = world.terrain
        ground = ter.height(ex, ey)
        under = ez < cfg.WATER_LEVEL and ground < cfg.WATER_LEVEL
        self.muffle = 0.3 if under else 1.0
        out = 0.0 if under else 1.0
        day = world.sky.daylight
        tower = world.tower
        walled = tower.inside(ex, ey) and ez - tower.base < 4.6
        shelter = 0.55 if walled else 1.0
        high = clamp((ez - max(ground, cfg.WATER_LEVEL) - 4.0) / 14.0, 0.0, 1.0)

        # ---- the air
        self._loop("wind", "wind", (0.7 + 0.3 * high) * shelter * out, dt)
        self._loop("crickets", "crickets", (1.0 - day) ** 1.5 * shelter * out, dt)
        self.shore_t -= dt
        if self.shore_t <= 0.0:
            self.shore_t = 0.3
            self.shore = self._near_water(ex, ey)
        self._loop("lake", "lake", self.shore * shelter * out, dt)
        self._loop("underwater", "underwater", 1.0 - out, dt)
        weather = getattr(game, "weather", None)          # (a shower: muffled within the tower's walls)
        self._loop("rain", "rain", (weather.heard if weather is not None else 0.0) * (0.6 + 0.4 * shelter) * out, dt)
        fires = world.fires
        for i, fire in enumerate(fires):
            fx, fy, fz = fire.pos
            d = math.sqrt((fx - ex) ** 2 + (fy - ey) ** 2 + (fz + 0.3 - ez) ** 2)
            self._loop("fire%d" % i, "fire", carry(d, FIRE_REACH) * self.muffle if fire.lit else 0.0, dt,
                       (fx, fy, fz + 0.3))
        for i in range(len(fires), self.fire_slots):        # fires that are no more fall silent
            self._loop("fire%d" % i, "fire", 0.0, dt)
        self.fire_slots = max(self.fire_slots, len(fires))
        # ---- the river: the fall is heard from afar, the stream only near its banks
        river = world.river
        fx, fy, fz = river.fall_pos
        d = math.sqrt((fx - ex) ** 2 + (fy - ey) ** 2 + (fz - ez) ** 2)
        self._loop("waterfall", "waterfall", carry(d, FALL_REACH) * self.muffle, dt, (fx, fy, fz))
        self.brook_t -= dt
        if self.brook_t <= 0.0:
            self.brook_t = 0.25
            self.brook_pos = river.nearest_brook(ex, ey)
        bx, by, bz = self.brook_pos
        d = math.sqrt((bx - ex) ** 2 + (by - ey) ** 2 + (bz - ez) ** 2)
        self._loop("brook", "brook", carry(d, BROOK_REACH) * self.muffle, dt, (bx, by, bz + 0.2))

        # ---- birds by day, the owls by night
        rng = self.rng
        self.bird_t -= dt
        if self.bird_t <= 0.0:
            self.bird_t = 2.0
            if day > 0.3 and not under:
                chorus = 1.7 if 5.0 <= world.sky.hour < 9.0 else 1.0       # they are loudest in the morning
                self.bird_t = rng.uniform(2.0, 6.5) / (day * chorus)
                name = rng.choices(BIRDS, BIRD_WEIGHTS)[0]
                d = rng.uniform(35.0, 75.0) if name in ("cuckoo", "woodpecker") else rng.uniform(9.0, 42.0)
                self.play(name, rng.uniform(0.6, 1.0) * day * shelter, self._around(d, rng.uniform(5.0, 13.0)),
                          vary=0.04)
        self.owl_t -= dt
        if self.owl_t <= 0.0:
            self.owl_t = rng.uniform(12.0, 30.0)
            if day < 0.1 and not under:
                self.play(rng.choices(OWLS, OWL_WEIGHTS)[0], rng.uniform(0.7, 1.0) * shelter, self._around(rng.uniform(28.0, 70.0), 9.0),
                          vary=0.03)

        # ---- sounds that were told to wait a moment
        if self.later:
            due = []
            for e in self.later:
                e[0] -= dt
                if e[0] <= 0.0:
                    due.append(e)
            for e in due:
                self.later.remove(e)
                self.play(e[1], e[2], e[3], e[4], e[5])

        # ---- where the ears are
        if self.active:
            _right, fwd, up = self.axes
            self.mgr.audio3dSetListenerAttributes(ex, ey, ez, 0.0, 0.0, 0.0, fwd[0], fwd[1], fwd[2],
                                                  up[0], up[1], up[2])

    def _around(self, dist, height):
        """A place somewhere around the listener, up in the trees."""
        a = self.rng.uniform(0.0, math.tau)
        x = self.ear[0] + math.cos(a) * dist
        y = self.ear[1] + math.sin(a) * dist
        return x, y, max(self.game.world.terrain.height(x, y), cfg.WATER_LEVEL) + height
