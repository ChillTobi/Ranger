"""Screenshots of the main views, for a look by eye: menu, start, feet, weapons, bow, sun."""

from harness import place, shot, start, step

game = start()
step(game, 5)
shot(game, "view_menu")
game.new_game()
step(game, 40)
shot(game, "view_start")
p = game.player
inp = game.inp
p.pitch = -86.0
step(game, 20)
shot(game, "view_feet")
inp.duck = True
step(game, 40)
shot(game, "view_feet_ducked")
inp.duck = False
p.pitch = -5.0
for w in ("knife", "axe", "bow"):
    p.select(w)
    step(game, 40)
    shot(game, "view_" + w)
inp.rmb_held = True
step(game, 70)
shot(game, "view_bow_drawn")
inp.rmb_held = False
step(game, 60)
p.select("axe")
step(game, 40)
inp.mmb_held = True
step(game, 20)
shot(game, "view_axe_guard")
inp.mmb_held = False
place(game, 64.0, -40.0, 122.0, 34.0)
step(game, 10)
shot(game, "view_sun")
place(game, -20.0, -5.0, 300.0, -4.0)
step(game, 10)
shot(game, "view_lake")
place(game, -24.0, 34.0, 35.0, 8.0)
step(game, 10)
shot(game, "view_tower")
game.open_inventory()
step(game, 5)
shot(game, "view_pack")
print("FAILS: 0")
