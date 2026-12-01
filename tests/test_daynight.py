"""Day and night: the clock, the light, sleeping, the lake's mirror image, saving the hour."""
import math
import sys

from harness import place, shot, start, step

game = start(size=(960, 540))
game.new_game()
step(game, 10)
p = game.player
inp = game.inp
sky = game.world.sky
st = game.settings
fails = 0


def check(name, cond, info=""):
    global fails
    print(("ok   " if cond else "FAIL ") + name, info)
    if not cond:
        fails += 1


def brightness(name):
    """Mean brightness of the upper half of a screenshot (0 .. 255)."""
    from PIL import Image
    im = Image.open(shot(game, name)).convert("L")
    w, h = im.size
    px = list(im.crop((0, 0, w, h // 2)).getdata())
    return sum(px) / len(px)


for c in game.creatures.all:
    if c.hostile:
        c.sight = 0.0
game.hud.clear_messages()

# ---------------------------------------------------------------- the clock runs
check("a new game starts in the afternoon", abs(sky.hour - 16.5) < 0.05 and sky.daylight > 0.95,
      "%.2f" % sky.hour)
st["day_length"] = 24
h0 = sky.hour
step(game, 600)
gone = (sky.hour - h0) % 24.0
check("with a 24 minute day, ten seconds are ten minutes", abs(gone - 10.0 / 60.0) < 0.01, "%.3f h" % gone)
st["day_length"] = 0
h0 = sky.hour
step(game, 120)
check("the time can be made to stand still", sky.hour == h0)

# ---------------------------------------------------------------- light through the day
place(game, -20.0, -5.0, 300.0, 10.0)
levels = {}
for hour in (12.0, 20.4, 0.5, 6.4):
    sky.set_hour(hour)
    step(game, 6)
    levels[hour] = brightness("view_hour_%04d" % int(hour * 100))
print("   brightness:", {k: round(v) for k, v in levels.items()})
check("noon is bright, midnight is dark, dusk and dawn lie between",
      levels[12.0] > 80 and levels[0.5] < 50 and levels[0.5] < levels[20.4] < levels[12.0]
      and levels[0.5] < levels[6.4] < levels[12.0])
sky.set_hour(12.0)
sun_noon = sky.sun_dir[2]
sky.set_hour(0.5)
check("at night the light comes from the moon", sky.daylight < 0.05 and sky.sun_dir[2] > 0.3 and sky.is_night())
sky.set_hour(19.99)
west = sky.sun_dir[0] < -0.5
sky.set_hour(6.01)
east = sky.sun_dir[0] > 0.5
check("the sun rises in the east and sets in the west", east and west and sun_noon > 0.8)

# ---------------------------------------------------------------- bandits see less far in the dark
g = game.creatures.by_id["bandit_guard"]
g.sight = 26.0
game.holders.next_round = 1e9               # (no bandit goes round the tower's flares meanwhile: see test_round12)
fx, fy = -math.sin(math.radians(g.yaw)), math.cos(math.radians(g.yaw))
times = {}
for hour in (12.0, 0.5):
    sky.set_hour(hour)
    g.state = "guard"
    g.aware = 0.0
    place(game, g.x + fx * 19.0, g.y + fy * 19.0)
    for i in range(600):
        step(game)
        if g.aware >= 1.0 or g.state != "guard":
            break
    times[hour] = i
    g.state = "guard"
    g.aware = 0.0
    place(game, 60.0, -60.0)
    step(game, 5)
check("a ranger 19 m in front of a guard is seen by day but not by night",
      times[12.0] < 200 and times[0.5] >= 599, str(times))
g.sight = 0.0
game.holders.next_round = 0.0
for c in game.creatures.all:                # (the guard's shout at noon called the others: they give up again)
    if c.hostile and c.alive and c.hunting() or c.state == "search":
        c.state = "return"
        c.aware = 0.0
        c.last_seen = None

# ---------------------------------------------------------------- sleeping
bed = game.bed
bx, by, bz = bed.focus()
cx, cy = game.world.camp.fire_pos[0], game.world.camp.fire_pos[1]
place(game, bx + (cx - bx) * 0.42, by + (cy - by) * 0.42)
ex, ey, ez = p.eye_pos()
p.yaw = math.degrees(math.atan2(-(bx - ex), by - ey)) % 360.0
p.pitch = math.degrees(math.atan2(bz - ez, math.hypot(bx - ex, by - ey)))
sky.set_hour(14.0)
step(game, 5)
check("the bedroll is offered by day as well: the ranger can sleep at any hour", "Sleep" in game.hud.prompt_text, repr(game.hud.prompt_text))
sky.set_hour(22.0)
step(game, 5)
check("and at night", "Sleep" in game.hud.prompt_text, repr(game.hud.prompt_text))
p.health = 30.0
inp.use = True
step(game, 5)
labels = [o[0] for o in game.dialogue.options] if game.state == "dialogue" else []
check("he is asked until when he wants to sleep", len(labels) == 5 and labels[0].startswith("Until morning")
      and labels[-1] == "Not now.", str(labels))
game.dialogue.choose(0)
step(game, 5)
check("sleeping starts", game.state == "sleep")
step(game, 200)
check("the ranger wakes at dawn, rested (the tent stands by the fire)", game.state == "play" and abs(sky.hour - 6.5) < 0.2 and p.health == 100.0,
      "state %s hour %.2f health %.0f" % (game.state, sky.hour, p.health))
shot(game, "view_morning_camp")

# ---------------------------------------------------------------- the hour is saved
sky.set_hour(21.25)
check("saving", game.save_game("slot3"))
sky.set_hour(9.0)
check("loading", game.load_game("slot3"))
step(game, 3)
check("the hour comes back with the save", abs(sky.hour - 21.25) < 0.01, "%.2f" % sky.hour)
game.new_game()
step(game, 3)
check("a new game is in the afternoon again", abs(sky.hour - 16.5) < 0.05)

# ---------------------------------------------------------------- the lake's mirror image
refl = game.world.reflection
place(game, -20.0, -5.0, 300.0, -4.0)
step(game, 6)
check("the mirror image is drawn while the lake is in view", refl.enabled and refl.active)
place(game, -27.0, -78.0, 180.0, 0.0)
step(game, 6)
check("and not while it is out of sight", not refl.active)
st["reflections"] = False
refl.apply_setting()
place(game, -20.0, -5.0, 300.0, -4.0)
step(game, 6)
check("it can be switched off", not refl.enabled and not refl.active)
st["reflections"] = True
refl.apply_setting()
step(game, 6)
check("and on again", refl.enabled and refl.active)

# ---------------------------------------------------------------- both fires
fires = game.world.fires
check("fires burn at the camp, in the tower, on the lookout and where the orcs sit; two more are laid ready",
      len(fires) == 6 and [f.lit for f in fires] == [True, True, False, False, True, True]
      and game.world.tower.inside(fires[1].pos[0], fires[1].pos[1]))
inv = p.inventory
inv.add("raw_meat", 2)
fxp, fyp, fzp = fires[1].pos
place(game, fxp + 1.3, fyp + 0.2)
p.z = fzp
ex, ey, ez = p.eye_pos()
p.yaw = math.degrees(math.atan2(-(fxp - ex), fyp - ey)) % 360.0
p.pitch = -30.0
step(game, 5)
check("the tower fire is one to cook at as well", game.hud.prompt_text == "Cook at the fire", repr(game.hud.prompt_text))
print("FAILS:", fails)
sys.exit(1 if fails else 0)
