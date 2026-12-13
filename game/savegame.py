"""Saved games: one JSON file per slot in Ranger/saves."""
import json
import math
import os
import time

from . import config as cfg


def _camp_chest_start():
    from .stats import CAMP_CHEST
    return CAMP_CHEST

VERSION = 1
SLOTS = ("slot1", "slot2", "slot3", "slot4", "slot5")
ALL_SLOTS = ("quick",) + SLOTS
SLOT_NAMES = {"quick": "Quick save", "slot1": "Slot 1", "slot2": "Slot 2", "slot3": "Slot 3", "slot4": "Slot 4",
              "slot5": "Slot 5"}


def path(slot):
    return os.path.join(cfg.SAVE_DIR, slot + ".json")


def place_name(x, y):
    """A few words for where the ranger stands."""
    def near(p, r):
        return math.hypot(x - p[0], y - p[1]) < r
    if near(cfg.LOOKOUT_POS, 14.0):
        return "on the lookout"
    ca = math.radians(cfg.CAVE_ANGLE)
    if near((math.cos(ca) * cfg.CAVE_MOUTH_R, math.sin(ca) * cfg.CAVE_MOUTH_R), 18.0):
        return "at the bear's cave"
    ma = math.radians(cfg.MINE_ANGLE)
    if near((math.cos(ma) * 136.0, math.sin(ma) * 136.0), 17.0):
        return "at the old mine"
    if near(cfg.FAR_MEADOW, 34.0):
        return "on the far meadow"
    if near(cfg.FARM["house"], 30.0):
        return "at the farm"
    if near(cfg.MINING_YARD, 22.0):
        return "at the old diggings"
    if near(cfg.FIELDS["centre"], 44.0):
        return "at the fields"
    if x > 520.0 and x < 562.0:
        return "by the great river"
    if x > 420.0:
        return "beyond the far meadow"
    if near(cfg.ORC_POST, 16.0):
        return "at the orcs' fire"
    if near(cfg.HIGH_TOP, 16.0):
        return "on the top of the pass"
    (hx, hy), (sx, sy) = cfg.GLACIER["head"], cfg.GLACIER["snout"]
    if x > sx - 6.0 and x < hx + 6.0 and abs(y - (sy + (hy - sy) * (x - sx) / (hx - sx))) < cfg.GLACIER["width"] * 0.5 + 10.0:
        return "at the glacier"
    if x > 205.0:
        return "in the high country"
    if math.hypot(x, y) > cfg.PLAY_RADIUS:
        return "on the mountain trail"
    if near(cfg.TOWER_POS, 16.0):
        return "at the old watchtower"
    if near(cfg.CAMP_POS, 16.0):
        return "at Garrick's camp"
    if near(cfg.MEADOW_POS, 28.0):
        return "in the meadow"
    lx, ly = cfg.LAKE_CENTER
    if math.hypot((x - lx) / 1.25, y - ly) < 46.0:
        return "by the lake"
    if math.hypot(x, y) > 105.0:
        return "under the cliffs"
    return "in the forest"


def save(game, slot):
    p = game.player
    data = {
        "version": VERSION,
        "stamp": time.strftime("%d %b %Y, %H:%M"),
        "summary": {"health": int(math.ceil(p.health)), "place": place_name(p.x, p.y)},
        "clock": game.clock,
        "flags": dict(game.flags),
        "marks": [list(m) for m in game.marks],
        "fires": [bool(f.lit) for f in game.world.fires if not f.own],
        "fuel": [round(f.fuel, 1) for f in game.world.fires if not f.own],
        "own_fires": [[round(f.pos[0], 2), round(f.pos[1], 2), round(f.pos[2] - 0.1, 2), round(f.fuel, 1), bool(f.lit),
                       f.pot == "own", round(f.cold_t, 1)] for f in game.own_fires],
        "pots": [f.pot == "own" for f in game.world.fires if not f.own],
        "recipes": sorted(game.recipes),
        "traps": game.traps.to_save(),
        "rockets": game.rockets.to_save(),
        "holders": game.holders.to_save(),
        "bushes": [round(b.wait, 1) for b in game.bushes],
        "chest_items": [list(s) for s in game.chest.items],
        "camp_chest_items": [list(s) for s in game.camp_chest.items],
        "forge": game.forge.to_save(),
        "camp_chest_known": sorted({i for i, _ in _camp_chest_start()}),
        "stock": {who: [list(s) for s in stacks] for who, stacks in game.stock.items()},
        "clouds": list(game.world.sky.cloud_offset),
        "hour": game.world.sky.hour,
        "day": game.world.sky.day,
        "wet": game.weather.to_save(),
        "player": p.to_save(),
        "pickups": game.pickups.to_save(),
        "flush": game.flush.to_save(),
        "creatures": game.creatures.to_save(),
    }
    try:
        os.makedirs(cfg.SAVE_DIR, exist_ok=True)
        tmp = path(slot) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(tmp, path(slot))
        return True
    except OSError as exc:
        print("[save] failed:", exc)
        return False


def read(slot):
    try:
        with open(path(slot), "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or "player" not in data:
        return None
    return _renamed(data)


def _renamed(v):
    """A saved game with the old names of renamed items (stats.RENAMED) in it, with the new ones."""
    from .stats import RENAMED
    if isinstance(v, dict):
        return {RENAMED.get(k, k) if isinstance(k, str) else k: _renamed(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_renamed(x) for x in v]
    if isinstance(v, str):
        return RENAMED.get(v, v)
    return v


def info(slot):
    """One line describing a slot, or None if it is empty."""
    data = read(slot)
    if data is None:
        return None
    s = data.get("summary", {})
    return "%s   %s, health %s" % (data.get("stamp", "?"), s.get("place", "somewhere"), s.get("health", "?"))


def newest():
    """The most recently written slot, or None."""
    best = None
    best_t = 0.0
    for slot in ALL_SLOTS:
        try:
            t = os.path.getmtime(path(slot))
        except OSError:
            continue
        if t > best_t and read(slot) is not None:
            best, best_t = slot, t
    return best


def apply(game, data):
    """Put a freshly reset world into the saved state."""
    game.flags = dict(data.get("flags", {}))
    game.stranger_bed.sync()
    game.marks = [[float(m[0]), float(m[1])] for m in data.get("marks", []) if len(m) == 2]
    game.clock = float(data.get("clock", 0.0))
    fixed = [f for f in game.world.fires if not f.own]
    for f in fixed:
        f.set_lit(f.kept)
    for f, lit in zip(fixed, data.get("fires", [])):
        f.set_lit(bool(lit))
    for f, fuel in zip(fixed, data.get("fuel", [])):
        if not f.kept:
            f.fuel = float(fuel)
            if f.fuel <= 0.0 and not f.lit:
                f.wood_np.hide()
                f.coal_np.show()
    for f, pot in zip(fixed, data.get("pots", [])):
        if pot:
            f.hang_pot("own")
    for x, y, z, fuel, lit, *more in data.get("own_fires", []):
        f = game.add_fire(float(x), float(y), float(z), float(fuel), bool(lit))
        if more and more[0]:
            f.hang_pot("own")
        if len(more) > 1:
            f.cold_t = float(more[1])
    from .stats import RECIPES
    game.recipes = set(k for k in data.get("recipes", []) if k in RECIPES)
    game.traps.from_save(data.get("traps"))
    game.rockets.from_save(data.get("rockets"))
    game.holders.from_save(data.get("holders"))
    for item, count in game.player.inventory.spill:     # (what an older game's herb bag held, with the pack full)
        game.pickups.drop(item, count, game.player.feet())
    game.player.inventory.spill = []
    for b, wait in zip(game.bushes, data.get("bushes", [])):
        b.set_wait(float(wait))
    for c in game.chests:
        c.set_open(False, instant=True)
    from .stats import ITEMS
    game.camp_chest.items = [[str(i), int(c)] for i, c in data.get("camp_chest_items", []) if i in ITEMS and int(c) > 0]
    game.forge.from_save(data.get("forge", 0.0))
    # what was put into the chest at the start after this save was made (a new weapon) is laid in it now
    known = set(data.get("camp_chest_known", [i for i, _ in _camp_chest_start() if i not in ("launcher", "pick", "hammer")]))
    for i, n in _camp_chest_start():
        if i not in known:
            game.camp_chest.items.append([i, n])
    if "chest_items" in data:
        game.chest.items = [[str(i), int(c)] for i, c in data["chest_items"]]
    elif data.get("chest"):
        game.chest.items = []                   # an older save in which the chest had been emptied
    for who, stacks in data.get("stock", {}).items():
        game.stock[who] = [[str(i), int(c)] for i, c in stacks]
    clouds = data.get("clouds")
    if clouds and len(clouds) == 2:
        game.world.sky.cloud_offset = [float(clouds[0]), float(clouds[1])]
    game.world.sky.set_hour(float(data.get("hour", 16.5)))
    game.world.sky.day = int(data.get("day", 0))
    game.weather.from_save(data.get("wet", 0.0))
    game.player.from_save(data["player"])
    game.pickups.from_save(data.get("pickups", {}))
    game.flush.from_save(data.get("flush"))
    game.creatures.from_save(data.get("creatures", {}))
