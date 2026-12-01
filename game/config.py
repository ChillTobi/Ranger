"""Paths, world constants and the user settings."""
import copy
import json
import os

GAME_TITLE = "Ranger"
VERSION = "0.12"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAVE_DIR = os.path.join(BASE_DIR, "saves")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

# ---------------------------------------------------------------- world
WORLD_SEED = 1407
WORLD_SIZE = 416.0          # the valley and its ring of mountains span -208 .. +208 m ...
WORLD_EAST = 208.0          # ... and the land goes on this much further east: the high country
PLAY_RADIUS = 131.0         # the valley: animals and people stay inside this circle (a cliff rings it)
ROAM_RADIUS = 190.0         # the ranger can go as far as this, wherever the mountains let him climb,
HIGH_EAST = (120.0, 404.0, -176.0, 22.0)    # and in the east anywhere between these: x from, to, y from, to
WATER_LEVEL = 0.0

LAKE_CENTER = (28.0, 18.0)
TOWER_POS = (-38.0, 48.0)
CAMP_POS = (-22.0, -62.0)
MEADOW_POS = (64.0, -40.0)
START_POS = (-27.0, -78.0)
START_YAW = -10.0           # degrees, 0 = north (+Y), positive = turn left

# the bear's cave runs into the cliff, under the mountain, in this direction (degrees from east)
CAVE_ANGLE = 30.0
CAVE_MOUTH_R = 127.0        # distance of the mouth from the middle of the valley
CAVE_BACK_R = 140.0
# the pass: a trail leaves the meadow path, crosses the wood to the eastern cliff and climbs along
# the mountainside to a lookout high in the south-east
PASS_TRAIL = [(60.0, -40.0), (80.0, -36.0), (100.0, -29.5), (114.0, -25.0), (121.7, -23.7)]
PASS_CLIMB = [(121.7, -23.7), (129.1, -45.7), (132.4, -70.4), (131.0, -97.0), (124.5, -124.5)]
LOOKOUT_POS = PASS_CLIMB[-1]
LOOKOUT_RADIUS = 7.5
PASS_HALF_WIDTH = 1.9
EYRIE_POS = (163.0, -93.0)  # the crag where the eagles have their nest
# the river: from its spring down the mountainside to the trail (which it crosses this far along the
# first leg of the climb), and from the pond under the fall across the valley floor into the lake
RIVER_UPPER = [(177.5, -55.0), (171.0, -51.0), (163.0, -47.0), (154.0, -43.5), (146.0, -40.0), (139.0, -37.0),
               (133.5, -35.2)]
RIVER_FORD = 0.36
RIVER_LOWER = [(113.0, -32.5), (110.0, -26.5), (104.0, -17.0), (97.0, -6.5), (89.0, 2.5), (80.5, 8.5), (73.0, 12.0),
               (64.0, 14.5)]

# the high country: from the lookout the trail goes on through a small canyon to the top of the pass,
# along the glacier (where the river is born) to a place that orcs hold, and down to a far meadow
HIGH_TOP = (205.0, -111.5)
HIGH_TOP_RADIUS = 12.0
HIGH_TRAIL = [(132.0, -123.8), (144.0, -122.5), (157.0, -121.0), (170.0, -119.5), (183.0, -117.0), (196.0, -114.0),
              HIGH_TOP]
GLACIER = dict(head=(268.0, -62.0), snout=(180.0, -56.0), width=46.0, heights=(70.0, 50.0))
# The glacier above its icefall: a field of ice that stands like a table on the high country, with
# walls of ice all round. The old tongue below the icefall (west of `split`) stays as it was.
ICE = dict(
    split=229.0,                # x of the icefall across the old tongue, at its southern end (it slants a little)
    level=70.0,                 # how high the ice lies at the top of the icefall (the trail beside it: 64 m)
    rise=(0.04, 0.02),          # how the field rises to the north and to the east (metres per metre)
    west=221.0,                 # its western edge north of the old tongue,
    east=(271.0, 282.0),        # its eastern edge at the trail, and further north,
    north=60.0,                 # and how far north it reaches (y): up to the mountains
    tier=(17.0, 8.0),           # an upper icefall: at this y the field rises by so many metres (no way up there)
    corridor=3.2,               # the trail keeps this much room to the ice on either side
    south=(234.0, 268.0, -108.0, 70.6),     # the ice south of the trail: x from, to; how far south (y); its height
)
# the one way up on to the ice: a gully in the northern wall of the canyon, from the trail to the field
ICE_RAMP = [(250.5, -89.2), (257.0, -82.0), (263.5, -74.5)]
# the bridge of ice over the canyon: where it crosses the trail (x), half its length, its width
ICE_BRIDGE = dict(x=241.5, half=7.6, width=3.8)
# what lies in the ice, far up the field
ICE_MAN = (249.0, 11.5)
ORC_POST = (294.0, -80.0)
ORC_POST_RADIUS = 10.0
GLACIER_TRAIL = [HIGH_TOP, (217.0, -100.5), (231.0, -92.0), (247.0, -89.0), (263.0, -89.0), (279.0, -86.0), ORC_POST]
DESCENT = [ORC_POST, (310.0, -72.0), (326.0, -64.0), (342.0, -56.0), (358.0, -48.0), (374.0, -42.0), (390.0, -38.0),
           (410.0, -35.0)]
FAR_MEADOW = (390.0, -36.0)
FAR_MEADOW_HEIGHT = 46.0
# the old mine behind the tower: a tunnel into the cliff in this direction (degrees from east), so
# long, and at its end so far under water
MINE_ANGLE = 128.0
MINE_LENGTH = 27.0
MINE_DIP = 1.75

# ---------------------------------------------------------------- camera masks
MASK_MAIN = 1 << 0
MASK_SHADOW = 1 << 1
MASK_REFLECT = 1 << 2

# ---------------------------------------------------------------- player
EYE_STAND = 1.68
EYE_DUCK = 1.02
BODY_HEIGHT_STAND = 1.80
BODY_HEIGHT_DUCK = 1.15
PLAYER_RADIUS = 0.34
STEP_HEIGHT = 0.45
GRAVITY = 21.0

SPEED_WALK = 4.1
SPEED_SPRINT = 7.0
SPEED_DUCK = 2.0
SPEED_SWIM = 2.3
JUMP_SPEED = 6.6

MAX_HEALTH = 100.0
MAX_STAMINA = 100.0

SHADOW_SIZES = (0, 1024, 2048, 4096)
SHADOW_NAMES = ("Off", "Low", "Medium", "High")
GRASS_NAMES = ("Off", "Low", "High")
ANTIALIAS_STEPS = (0, 2, 4, 8)
DAY_LENGTHS = (0, 12, 24, 48)         # minutes for a whole day; 0 = the time stands still

# what the player can do, the label in the key settings, and the key it has at first
ACTIONS = (
    ("forward", "Walk forward", "w"),
    ("back", "Walk back", "s"),
    ("left", "Step left", "a"),
    ("right", "Step right", "d"),
    ("jump", "Jump / swim up", "space"),
    ("duck", "Duck / dive", "control"),
    ("sprint", "Sprint", "shift"),
    ("use", "Use / pick up", "e"),
    ("pack", "Pack", "i"),
    ("map", "Map", "m"),
    ("quests", "Quest book", "q"),
    ("craft", "Cook (at a fire) / craft", "c"),
    ("slash", "Slash / quick shot", "mouse1"),
    ("stab", "Stab / draw the bow", "mouse3"),
    ("parry", "Parry", "mouse2"),
    ("fist", "Fists", "1"),
    ("knife", "Knife", "2"),
    ("axe", "Axe", "3"),
    ("bow", "Bow", "4"),
    ("flare", "Flare", "5"),
    ("striker", "Flint and steel", "6"),
    ("rod", "Fishing rod", "7"),
    ("pipe", "Pipe", "8"),
    ("stick", "Rabbit stick", "g"),
    ("spear", "Throwing spear", "h"),
    ("arrows", "Other arrows from the quiver", "f"),
    ("quick1", "Belt pouch: first thing", "9"),
    ("quick2", "Belt pouch: second thing", "0"),
    ("quicksave", "Quick save", "f5"),
    ("quickload", "Quick load", "f9"),
)
DEFAULT_KEYS = {a: k for a, _, k in ACTIONS}
MOUSE_KEYS = ("mouse1", "mouse2", "mouse3", "mouse4", "mouse5")
# keys with a fixed job that cannot be given to an action
RESERVED_KEYS = ("escape", "tab", "enter", "f3", "f11", "f12", "wheel_up", "wheel_down", "arrow_up", "arrow_down",
                 "arrow_left", "arrow_right")
KEY_LABELS = {"mouse1": "Left mouse", "mouse2": "Middle mouse", "mouse3": "Right mouse", "mouse4": "Mouse 4",
              "mouse5": "Mouse 5", "control": "Ctrl", "shift": "Shift", "alt": "Alt", "space": "Space",
              "enter": "Enter", "backspace": "Backspace", "delete": "Del", "insert": "Ins", "home": "Home",
              "end": "End", "page_up": "Page up", "page_down": "Page down", "caps_lock": "Caps lock"}


def key_label(key):
    """How a key is written on the screen."""
    if key in KEY_LABELS:
        return KEY_LABELS[key]
    if len(key) == 1:
        return key.upper()
    return key.replace("_", " ").capitalize() if not key.startswith("f") else key.upper()


def normal_key(key):
    """Left and right Ctrl, Shift and Alt count as one key each."""
    if key in ("lcontrol", "rcontrol"):
        return "control"
    if key in ("lshift", "rshift"):
        return "shift"
    if key in ("lalt", "ralt"):
        return "alt"
    return key


DEFAULT_SETTINGS = {
    "mouse_sensitivity": 1.0,
    "invert_y": False,
    "fov": 75.0,
    "shadows": 3,
    "grass": 2,
    "antialias": 4,
    "reflections": True,
    "day_length": 24,
    "fullscreen": False,
    "vsync": True,
    "show_fps": False,
    "volume": 0.8,
    "ambience": 0.6,
    "window_size": [1600, 900],
    "keys": dict(DEFAULT_KEYS),
}


class Settings:
    """User settings, kept in settings.json next to the game."""

    def __init__(self):
        self.values = copy.deepcopy(DEFAULT_SETTINGS)
        self.load()

    def load(self):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        if not isinstance(data, dict):
            return
        for key, default in DEFAULT_SETTINGS.items():
            value = data.get(key, default)
            if isinstance(default, bool):
                value = bool(value)
            elif isinstance(default, int):
                try:
                    value = int(value)
                except (TypeError, ValueError):
                    value = default
            elif isinstance(default, float):
                try:
                    value = float(value)
                except (TypeError, ValueError):
                    value = default
            elif isinstance(default, list):
                if not (isinstance(value, list) and len(value) == len(default)):
                    value = list(default)
            elif isinstance(default, dict):
                merged = dict(default)
                if isinstance(value, dict):
                    for k, v in value.items():
                        if k in merged and isinstance(v, str) and v and v not in RESERVED_KEYS:
                            merged[k] = v
                value = merged
            self.values[key] = value
        v = self.values
        v["mouse_sensitivity"] = min(max(v["mouse_sensitivity"], 0.1), 4.0)
        v["fov"] = min(max(v["fov"], 55.0), 105.0)
        v["shadows"] = min(max(v["shadows"], 0), len(SHADOW_SIZES) - 1)
        v["grass"] = min(max(v["grass"], 0), len(GRASS_NAMES) - 1)
        if v["antialias"] not in ANTIALIAS_STEPS:
            v["antialias"] = 4
        if v["day_length"] not in DAY_LENGTHS:
            v["day_length"] = 24
        v["volume"] = min(max(v["volume"], 0.0), 1.0)
        v["ambience"] = min(max(v["ambience"], 0.0), 1.0)

    def save(self):
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(self.values, f, indent=2)
        except OSError as exc:
            print("[settings] could not save:", exc)

    def __getitem__(self, key):
        return self.values[key]

    def __setitem__(self, key, value):
        self.values[key] = value
