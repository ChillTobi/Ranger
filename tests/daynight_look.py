"""A look at the day: the same views at different hours (not a test)."""
import os
import sys
from harness import place, shot, start, step, OUT
from PIL import Image
game = start(size=(960, 540))
game.new_game(); step(game, 20)
game.settings["day_length"] = 0
p = game.player
sky = game.world.sky
for c in game.creatures.all:
    if c.hostile: c.sight = 0.0
game.hud.clear_messages()
hours = [float(h) for h in sys.argv[1:]] or [5.5, 6.3, 8.0, 12.5, 18.0, 19.6, 20.4, 21.5, 0.5, 4.0]
views = {"lake": (-20.0, -5.0, 300.0, 6.0), "camp": (-24.0, -70.0, 15.0, -2.0)}
for vname, (x, y, yaw, pitch) in views.items():
    ims = []
    for h in hours:
        sky.set_hour(h)
        place(game, x, y, yaw, pitch); step(game, 6)
        ims.append(Image.open(shot(game, "dn_tmp")).convert("RGB"))
    cols = 5
    rows = (len(ims) + cols - 1) // cols
    s = Image.new("RGB", (480 * cols, 270 * rows))
    for i, im in enumerate(ims):
        s.paste(im.resize((480, 270)), ((i % cols) * 480, (i // cols) * 270))
    s.save(os.path.join(OUT, "dn_%s.png" % vname))
    print("sheet", vname, hours)
