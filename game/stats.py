"""Everything about the game that is a number to be tuned, in one place: what the items are worth and
what they do, how hard the weapons hit, how the bow shoots, how often an arrow can be used again,
how well a ducking ranger is hidden, how tough the animals are, the flare and the water bottle,
what can be cooked and made, what enemies' blows do, fires, sleep, the bear, the wolves, diving
and fishing.

Change a value here and start the game again. Saved games keep working."""

# ====================================================================== items
# name / plural: how the item is called        kind: weapon, ammo, food, loot, coin, tool, bottle,
#                                              armor, amulet, boots, cloak (these four are worn),
#                                              blanket, wood, stuff, bait, remedy, bag
# worn things: wear = a dict of what wearing it does (see WEAR_EFFECTS further down)
# stack: how many fit into one place of the pack        value: what it is worth in silver
# food and remedies:  heal = points of health it gives back, spread over `time` seconds
#                     heal_now = points of health it gives at once
#                     stamina = points of stamina it gives at once
#                     buff = (what, factor, seconds): "attack" makes blows and arrows harder by the
#                            factor, "stamina" makes stamina come back faster by it
#                     cures = what it ends: "bleeding", "poison"
#                     poisons = (health lost per second, seconds): eating it poisons
ITEMS = {
    "knife": dict(name="Hunting knife", kind="weapon", stack=1, value=12,
                  desc="A keen single-edged blade. Quick to slash, deadly when it finds a gap."),
    "axe": dict(name="Woodsman's axe", kind="weapon", stack=1, value=18,
                desc="Heavy and slow, but few things stay standing after it lands."),
    "pick": dict(name="Pick", kind="weapon", stack=1, value=24,
                 desc="An ash haft with an iron head: a long point in front, a chisel behind. With it you "
                      "break iron ore out of the rock (strike the rusty lumps). Swung at a man it hurts too."),
    "crossbow": dict(name="Crossbow", kind="weapon", stack=1, value=120,
                     desc="A heavy crossbow with a steel prod, spanned with the foot in its stirrup. Slow to "
                          "load, but it hits hard, flies flat and goes through armour. It shoots crossbow "
                          "bolts from the quiver. Right button: take aim."),
    "bolt": dict(name="Crossbow bolt", plural="Crossbow bolts", kind="ammo", stack=99, value=3,
                 desc="A short, heavy bolt with a square steel head and leather vanes, for the crossbow. It "
                      "goes through mail and plate. Only bolts in the quiver can be shot."),
    "bow": dict(name="Yew longbow", kind="weapon", stack=1, value=30,
                desc="Hold the draw for a hard, true shot. A snap shot is fast but weak."),
    "arrow": dict(name="Arrow", plural="Arrows", kind="ammo", stack=99, value=1,
                  desc="Ash shaft, goose feathers, iron head. Can often be pulled out and used again. Only "
                       "arrows in the quiver can be shot."),
    # food: `heal` points of health come back over `time` seconds, not at once
    "apple": dict(name="Apple", plural="Apples", kind="food", stack=20, value=1, heal=10, time=8, stamina=20,
                  desc="Crisp and a little sour. Restores some health and stamina."),
    "bread": dict(name="Bread", plural="Loaves of bread", kind="food", stack=20, value=2, heal=22, time=16,
                  stamina=10, desc="A dark, heavy loaf. Restores health."),
    "herb": dict(name="Healing herb", plural="Healing herbs", kind="food", stack=20, value=3, heal=30, time=12,
                 desc="White starflower. Chewed, it closes wounds."),
    "mushroom": dict(name="Forest mushroom", plural="Forest mushrooms", kind="food", stack=20, value=1, heal=7,
                     time=6, desc="Edible, if not exciting. The herb woman prizes them."),
    "porcini": dict(name="Porcini", plural="Porcini", kind="food", stack=20, value=4, heal=16, time=10,
                    desc="A fat brown cap on a thick pale stem, found under oaks and pines. The best mushroom "
                         "of the forest."),
    "chanterelle": dict(name="Chanterelles", plural="Chanterelles", kind="food", stack=20, value=3, heal=8, time=6,
                        stamina=12, desc="Golden funnels that smell of apricots. They grow in the moss under "
                                     "the trees."),
    "fly_amanita": dict(name="Fly amanita", plural="Fly amanitas", kind="food", stack=20, value=2,
                        poisons=(1.2, 20.0),
                        desc="A red cap with white flecks, under birches and pines. Pretty, and poisonous: "
                             "do not eat it. The herb woman pays for them all the same."),
    # (comes up only in the flushes after rain, among the forest mushrooms it is taken for: see FLUSH)
    "panther_cap": dict(name="Panther cap", plural="Panther caps", kind="food", stack=20, value=2,
                        poisons=(1.5, 30.0),
                        desc="A brown cap strewn with small white warts, a thin ring on its white stem and a round "
                             "bulb with a rolled rim at its foot. It comes up with the forest mushrooms after rain "
                             "and is easily taken for one: it is poisonous. The herb woman buys them."),
    "raw_meat": dict(name="Raw meat", plural="Raw meat", kind="food", stack=20, value=2, heal=5, time=8,
                     desc="Better roasted: use a camp fire."),
    "roast_meat": dict(name="Roast meat", plural="Roast meat", kind="food", stack=20, value=4, heal=38, time=24,
                       stamina=30, desc="Hot from the fire. Restores much health and stamina."),
    "potion": dict(name="Healing draught", plural="Healing draughts", kind="food", stack=10, value=15, heal=75,
                   time=10, desc="Bitter and green. Heals grievous wounds."),
    "snake_hide": dict(name="Adder skin", plural="Adder skins", kind="loot", stack=20, value=6,
                       desc="The skin of an adder, the dark zigzag still bright on it. The herb woman has a use "
                            "for them; the traders pay a little."),
    "squirrel_pelt": dict(name="Squirrel pelt", plural="Squirrel pelts", kind="loot", stack=20, value=3,
                          desc="A small red pelt with its bushy tail. Soft, and worth a little silver."),
    "pelt": dict(name="Rabbit pelt", plural="Rabbit pelts", kind="loot", stack=20, value=4,
                 desc="Soft grey fur. The hunter pays for these."),
    "hide": dict(name="Deer hide", plural="Deer hides", kind="loot", stack=20, value=10,
                 desc="A fine supple hide. The hunter pays well for these."),
    "antlers": dict(name="Antlers", plural="Antlers", kind="loot", stack=10, value=14,
                    desc="A stag's crown. Worth good silver."),
    "coin": dict(name="Silver coin", plural="Silver coins", kind="coin", stack=9999, value=1,
                 desc="Worn silver pennies."),
    "amulet": dict(name="Old amulet", plural="Old amulets", kind="amulet", stack=1, value=45,
                   wear=dict(ward=0.5),
                   desc="A silver disc with a green stone, cold to the touch. Worn, it wards off half of the "
                        "bleeding wounds and the poison that blows would bring."),
    # ---- things added later
    "flare": dict(name="Flare", plural="Flares", kind="weapon", stack=5, value=6,
                  desc="A stick with a head of pitch-soaked rag. Lit with flint and steel (the right mouse "
                       "button) or at a fire, it gives light for three minutes in all, and burns whoever it "
                       "strikes. It can be stuck into a flare holder."),
    "burnt_stick": dict(name="Burnt stick", plural="Burnt sticks", kind="weapon", stack=1, value=0,
                        desc="What is left of a flare. Still good for a blow."),
    "firestriker": dict(name="Fire striker", plural="Fire strikers", kind="tool", stack=1, value=8,
                        desc="A curl of steel and a flint. Take them in your hands and strike: the sparks light a "
                             "pile of wood or the flare you carry. Not when they are wet."),
    "bottle": dict(name="Water bottle", plural="Water bottles", kind="bottle", stack=1, value=5,
                   desc="A leather bottle. Fill it at the lake; drink when you are thirsty."),
    "armor": dict(name="Leather jerkin", plural="Leather jerkins", kind="armor", stack=1, value=60,
                  wear=dict(protect=0.30, bleed=0.5),
                  desc="Boiled leather over the chest and shoulders. Worn, it takes the edge off every blow "
                       "and arrow."),
    # shields: worn on the left arm (the place "shield"); see SHIELDS for what each does
    "shield_buckler": dict(name="Iron buckler", plural="Iron bucklers", kind="shield", stack=1, value=35,
                           desc="A small round shield of oak planks with an iron boss, an iron rim and four iron plates. "
                                "Light and quick: raised with the guard it catches blows well, and an arrow now "
                                "and then."),
    "shield_round": dict(name="Round shield", plural="Round shields", kind="shield", stack=1, value=55,
                         desc="A round shield of oak planks bound with two iron bands, with an iron boss and rim. "
                              "Raised with the guard it takes most of a blow and stops many arrows. A little heavy "
                              "on the arm."),
    "shield_kite": dict(name="Kite shield", plural="Kite shields", kind="shield", stack=1, value=85,
                        desc="A tall shield of oak, rounded above and pointed below, with an iron cross, iron corners "
                             "and an iron rim. Raised with the guard hardly a blow gets through it and almost "
                             "no arrow, but it is heavy to carry."),
    "blanket": dict(name="Blanket", plural="Blankets", kind="blanket", stack=1, value=20,
                    desc="A rolled woollen blanket. With it you can sleep through the night wherever you are."),
    # plants: `water` is what eating them does against thirst
    "yarrow": dict(name="Yarrow", plural="Yarrow", kind="food", stack=20, value=2, heal=12, time=10,
                   desc="White umbels on a stiff stem. Staunches wounds."),
    "dandelion": dict(name="Dandelion", plural="Dandelions", kind="food", stack=20, value=1, heal=3, time=4,
                      desc="Bright yellow flowers on hollow stems. The leaves can be eaten."),
    "thistle": dict(name="Thistle", plural="Thistles", kind="loot", stack=20, value=2,
                    desc="A prickly purple head. Mira may have a use for it."),
    "wild_garlic": dict(name="Wild garlic", plural="Wild garlic", kind="food", stack=20, value=2, heal=6, time=6,
                        stamina=10, desc="Broad leaves that smell from afar. Good for the blood."),
    "moonshine": dict(name="Blue moonshine", plural="Blue moonshine", kind="stuff", stack=10, value=30,
                      desc="A small blue flower like a star, found only high in the mountains. In the light of "
                           "the moon it glows. Rare, and the herb woman knows potions that cannot be made "
                           "without it."),
    "hemp": dict(name="Hemp", plural="Hemp", kind="stuff", stack=20, value=2,
                 desc="Tall stalks with hand-shaped leaves. The fibres of three of them twist into a rope."),
    "duckweed": dict(name="Duckweed", plural="Duckweed", kind="food", stack=20, value=1, heal=4, time=6, water=3,
                     desc="A green skin of tiny leaves on still, shallow water. Watery, but it can be eaten."),
    "berries": dict(name="Berries", plural="Berries", kind="food", stack=40, value=1, heal=2, time=3, water=4,
                    desc="A handful of red berries, sweet and a little sour."),
    # ---- round four: the fire, the pot and what goes into it
    "wood": dict(name="Firewood", plural="Firewood", kind="wood", stack=20, value=1,
                 desc="Dry branches from the forest floor. Three make a fire, more keep it burning."),
    "pot": dict(name="Pot and spoon", plural="Pots", kind="tool", stack=1, value=25,
                desc="An iron pot on a chain, and a wooden spoon. Hung over a fire it cooks whatever you "
                     "know how to cook."),
    "potato": dict(name="Potato", plural="Potatoes", kind="food", stack=20, value=2, heal=4, time=6,
                   desc="Firm and earthy. Poor fare raw, good in a stew."),
    "oat": dict(name="Oats", plural="Oats", kind="stuff", stack=20, value=2,
                desc="A measure of rolled oats. Boiled with water it is porridge."),
    "cloth": dict(name="Linen cloth", plural="Linen cloth", kind="stuff", stack=20, value=3,
                  desc="A strip of clean linen. With the right herbs it binds a wound."),
    "stew": dict(name="Hunter's stew", plural="Hunter's stew", kind="food", stack=10, value=14, heal=40, time=5,
                 buff=("attack", 1.25, 120.0),
                 desc="Meat with wild garlic and potatoes. Puts strength into the arm for a while."),
    "porridge": dict(name="Porridge", plural="Porridge", kind="food", stack=10, value=8, heal=30, time=8,
                     buff=("stamina", 1.6, 600.0),
                     desc="Oats boiled with berries. Keeps a man going for a long time."),
    "bandage": dict(name="Healing bandage", plural="Healing bandages", kind="remedy", stack=10, value=10, heal=40,
                    time=12, cures=("bleeding",),
                    desc="Linen scalded over a fire, with yarrow and acorn. Stops a bleeding wound and heals."),
    "antidote": dict(name="Anti-poison", plural="Anti-poison", kind="remedy", stack=10, value=14,
                     cures=("poison",),
                     desc="A bitter draught strained through linen. Drives poison out of the blood."),
    # ---- brewed with blue moonshine
    "moon_draught": dict(name="Moonlight draught", plural="Moonlight draughts", kind="remedy", stack=10, value=60,
                         heal_now=50, heal=50, time=10, cures=("bleeding", "poison"),
                         desc="A healing draught with blue moonshine steeped in it: it shimmers in the bottle. "
                              "Heals at once, closes every wound and drives out poison."),
    "moon_ward": dict(name="Starlight ward", plural="Starlight wards", kind="food", stack=10, value=45, stamina=40,
                      buff=("tough", 0.6, 600.0),
                      desc="Chanterelles and honey, boiled with blue moonshine. For ten minutes blows hurt far "
                           "less, and it puts the breath back into you."),
    "javelin_worn": dict(name="Throwing spear (worn)", plural="Throwing spears (worn)", kind="weapon", stack=5,
                         value=9, desc="A throwing spear whose point has seen stone and bone. It still strikes, "
                                       "a little less hard. A whetstone makes it keen again."),
    "javelin_dull": dict(name="Throwing spear (blunt)", plural="Throwing spears (blunt)", kind="weapon", stack=5,
                         value=6, desc="A throwing spear with a blunted point: it strikes much less hard. A "
                                       "whetstone makes it keen again."),
    "javelin": dict(name="Throwing spear", plural="Throwing spears", kind="weapon", stack=5, value=12,
                    desc="A short spear of ash with a narrow iron head, balanced to be thrown. The left button "
                         "thrusts with it; hold the right one to aim, and let go to throw (a left click while "
                         "aiming lowers it again). Pick it up again where it lands."),
    # ---- fishing
    "rod": dict(name="Fishing rod", plural="Fishing rods", kind="tool", stack=1, value=15,
                desc="A hazel rod with a line, a float and a hook. It wants bait: worms are best, bread "
                     "crumbs will do."),
    "worm": dict(name="Worm", plural="Worms", kind="bait", stack=40, value=0,
                 desc="Dug out of damp earth near the water. No fish can resist one."),
    "crumbs": dict(name="Bread crumbs", plural="Bread crumbs", kind="bait", stack=40, value=0,
                   desc="Crumbled bread. Fish take it, if they are hungry enough."),
    "fish": dict(name="Fish", plural="Fish", kind="food", stack=20, value=3, heal=4, time=8,
                 desc="A silver lake trout. Better roasted over a fire."),
    "roast_fish": dict(name="Roast fish", plural="Roast fish", kind="food", stack=20, value=6, heal=26, time=16,
                       stamina=15, desc="Crisp skin, white flesh. Restores health and some stamina."),
    # ---- from the bear and the wolves
    "bear_hide": dict(name="Bear hide", plural="Bear hides", kind="loot", stack=5, value=45,
                      desc="Heavy, dark and thick. The hunter will hardly believe his eyes."),
    "wolf_pelt": dict(name="Wolf pelt", plural="Wolf pelts", kind="loot", stack=10, value=16,
                      desc="Grey and dense. Worth good silver."),
    "warg_pelt": dict(name="Warg pelt", plural="Warg pelts", kind="loot", stack=5, value=40,
                      desc="Near black, coarse and as big as a blanket. Few have one to sell."),
    "lion_pelt": dict(name="Mountain lion pelt", plural="Mountain lion pelts", kind="loot", stack=5, value=34,
                      desc="Tawny, short and soft, with a long tail tipped in black."),
    # ---- round five: things to wear
    "boots": dict(name="Ranger's boots", plural="Ranger's boots", kind="boots", stack=1, value=20,
                  wear=dict(quiet=0.8, sprint=0.8, fall=0.7),
                  desc="Soft soles, laced high. Worn, your step is quieter, running tires you less and a "
                       "hard landing hurts less."),
    "nail_boots": dict(name="Nailed boots", plural="Nailed boots", kind="boots", stack=1, value=34,
                       wear=dict(grip=1.0, fall=0.7),
                       desc="Heavy boots with iron nails in their soles. Worn, your feet find hold on ice, and a "
                            "hard landing hurts less."),
    "letter": dict(name="Frozen letter", plural="Frozen letters", kind="loot", stack=1, value=0,
                   desc="A folded sheet, stiff with frost, its seal broken. Your quest book has what it says."),
    "cloak": dict(name="Wool cloak", plural="Wool cloaks", kind="cloak", stack=1, value=18,
                  wear=dict(warm=25.0, hide=0.9),
                  desc="Grey-green wool with a hood. Worn, a night without a fire is less cold, and you are "
                       "a little harder to see."),
    "watcher_cloak": dict(name="Watcher's cloak", plural="Watcher's cloaks", kind="cloak", stack=1, value=60,
                          wear=dict(warm=40.0, hide=0.72),
                          desc="Dark, light and weatherproof; feathers are sewn into its hem. Worn, eyes "
                               "slide off you, and no night is cold."),
    "eagle_feather": dict(name="Eagle's feather", plural="Eagle's feathers", kind="amulet", stack=1, value=50,
                          wear=dict(keen=1.5),
                          desc="A long brown pinion on a leather thong. Worn, your arrows find their mark "
                               "more often."),
    # ---- tools and supplies
    "hammer": dict(name="Hammer", plural="Hammers", kind="tool", stack=1, value=14,
                   desc="A smith's hammer: an ash handle and an iron head, a flat face and a peen. At the anvil by "
                        "the camp fire it forges a cast iron bar into bodkin arrowheads or iron wire."),
    "whetstone": dict(name="Whetstone", plural="Whetstones", kind="tool", stack=1, value=8,
                      desc="A flat grey stone. Use it and the knife, the axe and the throwing spears are keen "
                           "again."),
    "herb_bag": dict(name="Herb bag", plural="Herb bags", kind="bag", stack=1, value=20,
                     desc="A linen bag for the belt with six small pockets. It holds herbs, mushrooms and "
                          "berries, so that they do not fill the pack."),
    "resin": dict(name="Pine resin", plural="Pine resin", kind="stuff", stack=20, value=2,
                  desc="A sticky amber lump from the bark of a pine. It glues, and it burns."),
    "feather": dict(name="Feather", plural="Feathers", kind="stuff", stack=40, value=1,
                    desc="A grey goose feather. Split, it guides an arrow."),
    "wire": dict(name="Wire", plural="Wire", kind="stuff", stack=20, value=2,
                 desc="A length of thin iron wire. It binds what must not burn through."),
    "blunt_arrow": dict(name="Blunt arrow", plural="Blunt arrows", kind="ammo", stack=99, value=2,
                        desc="An arrow with a blunt antler tip. For small game, or to knock a man senseless."),
    # ---- war gear (the user's wish, 2026-12-07): made in Blender, tools/models/armour.py
    "iron_helm": dict(name="Iron helmet", plural="Iron helmets", kind="hat", stack=1, value=70,
                      wear=dict(protect=0.10),
                      desc="A pointed helmet of four iron plates riveted to a brow band and four ribs, with a "
                           "nasal guard down over the nose."),
    "plate_jerkin": dict(name="Leather armour", plural="Leather armours", kind="armor", stack=1, value=140,
                         wear=dict(protect=0.42, bleed=0.4),
                         desc="Dark boiled leather, laced in front and belted, and over each shoulder a pauldron of "
                              "three overlapping iron lames."),
    "greave_boots": dict(name="Greaved boots", plural="Greaved boots", kind="boots", stack=1, value=60,
                         wear=dict(protect=0.08, fall=0.7),
                         desc="High leather boots with iron shin guards strapped over their fronts."),
    "plate_armour": dict(name="Plate armour", plural="Plate armours", kind="armor", stack=1, value=260,
                         wear=dict(protect=0.55, bleed=0.3, sprint=1.25, quiet=1.2),
                         desc="Heavy armour of iron over a padded coat: a ridged breastplate and backplate, a gorget, "
                              "lames at the hips, great pauldrons. Heavy, and it clanks."),
    "chain_jerkin": dict(name="Mail and leather", plural="Mail and leather", kind="armor", stack=1, value=190,
                         wear=dict(protect=0.48, bleed=0.35, quiet=1.1),
                         desc="A leather jerkin under a shirt of iron rings, belted, with iron pauldrons on the "
                              "shoulders. The rings chink a little."),
    "heavy_trousers": dict(name="Heavy leather trousers", plural="Heavy leather trousers", kind="legs", stack=1,
                           value=40, wear=dict(protect=0.06, warm=5.0),
                           desc="Thick dark leather, the seams stitched twice, the knees and the seat doubled."),
    "plated_trousers": dict(name="Plated leather trousers", plural="Plated leather trousers", kind="legs", stack=1,
                            value=95, wear=dict(protect=0.14),
                            desc="Leather trousers with three iron lames over each thigh and a cap on each knee, "
                                 "strapped round the leg."),
    "bycocket": dict(name="Bycocket", plural="Bycockets", kind="hat", stack=1, value=18, wear=dict(warm=6.0),
                     desc="A hat of green felted wool: a high crown with a ridge, the brim drawn out to a point "
                          "in front and turned up at the back, where it is split. A long pheasant feather, buff "
                          "with dark bars, is tucked under its cord. It keeps off rain and sun, and a little of "
                          "the night's cold."),
    "fur_hat": dict(name="Fox fur hat", plural="Fox fur hats", kind="hat", stack=1, value=30, wear=dict(warm=20.0),
                    desc="Soft red fox fur, with flaps to pull down over the ears: clothing for the winter. Worn, a "
                         "night without a fire is less cold."),
    "fire_arrow": dict(name="Fire arrow", plural="Fire arrows", kind="ammo", stack=20, value=10,
                       desc="An arrow with a head of resin-soaked linen, bound with wire. It catches fire as "
                            "the bow is drawn, sets alight what it strikes, and burns for ten seconds where it "
                            "lands. Nothing is left of it; and fire chars the meat and scorches the hide."),
    # ---- round seven: rope, the trap and its bait
    "rope": dict(name="Rope", plural="Ropes", kind="stuff", stack=20, value=3,
                 desc="A length of cord cut and twisted from a hide. The bigger the hide, the more of it."),
    "trap": dict(name="Paiute trap", plural="Paiute traps", kind="trap", stack=1, value=10, uses=4,
                 desc="A flat stone propped on three sticks, with a cord for a trigger: the deadfall of the "
                      "Paiute. Set up and baited, it catches small game. It can fall four times."),
    "trap3": dict(name="Paiute trap (3 left)", plural="Paiute traps", kind="trap", stack=1, value=7, uses=3,
                  desc="A Paiute trap that has fallen once. It can fall three more times."),
    "trap2": dict(name="Paiute trap (2 left)", plural="Paiute traps", kind="trap", stack=1, value=5, uses=2,
                  desc="A Paiute trap that has fallen twice. It can fall two more times."),
    "trap1": dict(name="Paiute trap (1 left)", plural="Paiute traps", kind="trap", stack=1, value=2, uses=1,
                  desc="A worn Paiute trap. It can fall once more."),
    "meat_bait": dict(name="Meat bait", plural="Meat baits", kind="bait", stack=20, value=1,
                      desc="Half a piece of raw meat on a peg. A fox cannot leave it alone."),
    # ---- round nine: tallow and hide glue, for the bow
    "tallow": dict(name="Tallow", plural="Tallow", kind="stuff", stack=20, value=3,
                   desc="Hard white fat. A deer has some now and then, a bear always. It keeps hide supple and "
                        "the wet out of a bowstring."),
    "hide_glue": dict(name="Hide glue", plural="Hide glue", kind="stuff", stack=10, value=12,
                      desc="Hides boiled down with resin to a brown glue that holds for good. With it a hide is "
                           "laid on the back of a bow."),
    "fox_pelt": dict(name="Fox pelt", plural="Fox pelts", kind="loot", stack=10, value=14,
                     desc="Red and thick, very soft and fluffy, with a white tip to the tail: just the thing for "
                          "winter clothing, such as a hat. The hunter pays well for it."),
    # ---- the bodkin
    "iron_tip": dict(name="Iron tip", plural="Iron tips", kind="stuff", stack=40, value=3,
                     desc="A slender, four-sided arrowhead of hardened steel on a socket: a bodkin point. Forged "
                          "from a cast iron bar at the anvil, or bought from Garrick."),
    "iron_ore": dict(name="Iron ore", plural="Iron ore", kind="stuff", stack=20, value=3,
                     desc="Red-brown, rusty stone, heavy for its size, with dark specks that shine. It shows on the "
                          "rocks round the old mine; a pick breaks it out. Three lumps smelted in the forge cast an iron bar."),
    "copper_ore": dict(name="Copper ore", plural="Copper ore", kind="loot", stack=20, value=5,
                       desc="Brown stone crusted green with malachite and blue with azurite, with specks of red "
                            "copper. It shows on the rocks not far from the old mine. Three with one tin ore make a "
                            "bar of bronze in the forge."),
    "tin_ore": dict(name="Tin ore", plural="Tin ore", kind="loot", stack=20, value=7,
                    desc="Tinstone: black-brown, greasy-looking and very heavy. Rare on the rocks of the hills. "
                         "One with three copper ore makes a bar of bronze in the forge."),
    "rock_salt": dict(name="Rock salt", plural="Rock salt", kind="loot", stack=30, value=3,
                      desc="Pale pink-white salt broken into cubes, from the low rocks where the water has "
                           "left it. Salt is worth having: Garrick buys it."),
    "ruby": dict(name="Ruby", plural="Rubies", kind="loot", stack=10, value=60,
                 desc="A cut stone, deep red and clear. Rubies grow high up in the rocks of the mountains."),
    "sapphire": dict(name="Sapphire", plural="Sapphires", kind="loot", stack=10, value=55,
                     desc="A cut stone, a deep cornflower blue."),
    "emerald": dict(name="Emerald", plural="Emeralds", kind="loot", stack=10, value=50,
                    desc="A cut stone of a clear, fresh green."),
    "amethyst": dict(name="Amethyst", plural="Amethysts", kind="loot", stack=10, value=30,
                     desc="A cut stone of violet quartz."),
    "topaz": dict(name="Topaz", plural="Topazes", kind="loot", stack=10, value=35,
                  desc="A cut stone, golden yellow."),
    "bronze_bar": dict(name="Bronze bar", plural="Bronze bars", kind="loot", stack=10, value=40,
                       desc="A golden-brown ingot of bronze: copper with a tenth part of tin, smelted together in "
                            "the forge and cast. Harder than copper, and worth far more than the ores it was made "
                            "of: Garrick pays well for it."),
    "iron_bar": dict(name="Cast iron bar", plural="Cast iron bars", kind="stuff", stack=10, value=14,
                     desc="A grey ingot of iron, smelted from ore with charcoal in the forge at the camp and "
                          "cast in a sand mould. Forged with a hammer on the anvil, hot from the "
                          "forge, it gives bodkin arrowheads or iron wire."),
    "bodkin": dict(name="Bodkin arrow", plural="Bodkin arrows", kind="ammo", stack=99, value=4,
                   desc="An arrow with a narrow steel point that goes through mail and plate where a broadhead "
                        "stops: it strikes harder at men in armour, and a shot at the head pierces a helmet "
                        "three times in ten. As sturdy as a plain arrow. Blue and white rings under the "
                        "feathers."),
    # ---- black powder, and the bomb
    "charcoal": dict(name="Charcoal", plural="Charcoal", kind="stuff", stack=20, value=1,
                     desc="Black, light lumps of burnt wood. They are left in the ashes when a fire burns down, "
                          "and lie at old fire places. Ground up, the first part of black powder."),
    "sulfur": dict(name="Sulfur", plural="Sulfur", kind="stuff", stack=20, value=6,
                   desc="Yellow crusts that grow round the steaming vents on the hot rocks of the highland. They "
                        "stink of rotten eggs and burn with a blue flame. Garrick sells it too."),
    "potassium": dict(name="Potassium salt", plural="Potassium salt", kind="stuff", stack=20, value=5,
                      desc="Saltpetre: white, bitter crystals scraped off the walls of stables and from dung pits. "
                           "With charcoal and sulfur it makes black powder. Garrick sells it too."),
    # ---- the musket (see MUSKET): it shoots lead bullets with black powder, one of each a shot
    "musket": dict(name="Musket", plural="Muskets", kind="weapon", stack=1, value=140,
                   desc="A flintlock musket: a long iron barrel in a walnut stock, a lock with a flint. It takes "
                        "one measure of black powder and one lead bullet to load, and loading takes long. The "
                        "shot carries up to 150 metres and goes through the heaviest armour and any helmet. Hold "
                        "the right mouse button to bring it to the shoulder; the left one fires. It is loud: "
                        "everything near hears it."),
    "bullet": dict(name="Lead bullet", plural="Lead bullets", kind="bullet", stack=40, value=2,
                   desc="Round balls of lead, cast in a mould, for the musket. The quiver has a pouch for "
                        "twenty of them, besides its arrows."),
    # ---- oil, bottles, ale and wine, and the incendiary bomb (the user's wish, 2026-12-06)
    "oil": dict(name="Lamp oil", plural="Lamp oil", kind="stuff", stack=20, value=4,
                desc="Thick, yellow oil pressed from seed, in a little clay flask. It burns long and hot, and "
                     "it does not wash off. Garrick sells it."),
    "bottle_empty": dict(name="Empty bottle", plural="Empty bottles", kind="stuff", stack=10, value=2,
                         desc="A bottle of green glass, thick and a little crooked. Empty; but something can be "
                              "put in it."),
    "wine": dict(name="Bottle of wine", plural="Bottles of wine", kind="food", stack=6, value=9, heal=8, time=10,
                 stamina=25, water=15, buff=("tough", 0.9, 90.0), leaves="bottle_empty",
                 desc="Dark red wine from the south, its cork sealed with wax. It warms, and for a while blows "
                      "hurt a little less. The bottle is kept."),
    "ale_bottle": dict(name="Bottle of ale", plural="Bottles of ale", kind="food", stack=6, value=5, heal=5, time=8,
                       stamina=35, water=30, leaves="bottle_empty",
                       desc="Brown ale in a stoneware bottle: bitter, strong, and it quenches thirst. Gives "
                            "stamina back. The bottle is kept."),
    "ale_mug": dict(name="Mug of ale", plural="Mugs of ale", kind="food", stack=4, value=4, heal=4, time=6,
                    stamina=30, water=35,
                    desc="A wooden tankard of ale with the foam standing over the rim. Drink it before it goes "
                         "flat."),
    "firebomb": dict(name="Incendiary bomb", plural="Incendiary bombs", kind="weapon", stack=5, value=16,
                     desc="A bottle of oil with a linen rag stuffed in its neck. Hold the right mouse button to "
                          "light the rag, let go to throw: it shatters where it strikes and the oil burns there "
                          "for eight seconds; on a wall it runs down burning. Whoever it strikes is set alight."),
    # ---- fireworks (the user's wish, 2026-12-06)
    "launcher": dict(name="Rocket tube", plural="Rocket tubes", kind="weapon", stack=1, value=120,
                     desc="An iron tube with a wooden grip and a butt to rest on the shoulder. A fireworks rocket "
                          "from your pack is slid into it, its head out of the muzzle. The right mouse button lights "
                          "the fuse and brings the tube up to aim; three seconds later the rocket goes, whether you "
                          "aim or not. The left button pinches the fuse out. It flies far and bursts where it strikes, "
                          "but where it goes is a matter of luck."),
    "black_powder": dict(name="Black powder", plural="Black powder", kind="stuff", stack=20, value=5,
                         desc="Charcoal, sulfur and saltpetre, ground fine and mixed: a grey-black powder that "
                              "smells of rotten eggs. A measure of it loads the musket; three make a "
                              "fireworks rocket. Keep it dry and away from the fire."),
    "rocket": dict(name="Fireworks rocket", plural="Fireworks rockets", kind="rocket", stack=10, value=12,
                   desc="A tube of red paper packed with black powder, a cone of stars on top, bound to a long "
                        "guide stick. Set it into the ground, light the fuse and stand back: it goes up high and "
                        "bursts in red, green, blue, yellow or violet. Too near the burst, it hurts."),
    "stone": dict(name="Stone", plural="Stones", kind="weapon", stack=10, value=0,
                  desc="A water-worn stone that fits the hand. The left button smashes with it, the right one "
                       "throws it (hold the button to aim better). It may crack and fall apart when it strikes, "
                       "on bone or on rock most often."),
    "sling": dict(name="Sling", plural="Slings", kind="weapon", stack=1, value=9,
                  desc="Two braided cords of hemp with a leather pouch between them. A stone from the pack goes "
                       "in the pouch: hold the right button to whirl it round (the longer, the steadier the aim), "
                       "let go and the stone flies far, flat and hard, much harder than from the hand."),
    "bomb": dict(name="Bomb", plural="Bombs", kind="weapon", stack=5, value=18,
                 desc="A clay pot full of black powder, sealed with resin, with a fuse of waxed cord. Hold the "
                      "right mouse button to light the fuse, let go to throw it: it bursts three seconds after "
                      "it leaves the hand, wherever it lies by then."),
    # ---- food and medicine
    "carrot": dict(name="Wild carrot", plural="Wild carrots", kind="food", stack=20, value=2, heal=5, time=6,
                   desc="A pale, sweet root. Good raw, better in a stew."),
    "acorn": dict(name="Acorns", plural="Acorns", kind="stuff", stack=40, value=1,
                  desc="A handful of acorns. Too bitter to eat raw: roast them at a fire, or brew them."),
    "walnut": dict(name="Walnuts", plural="Walnuts", kind="food", stack=40, value=2, heal=6, time=6, stamina=10,
                   desc="A handful of walnuts from under the walnut trees, cracked open with the back of the knife. "
                        "Rich and filling."),
    "cattail_root": dict(name="Cattail root", plural="Cattail roots", kind="food", stack=20, value=2, heal=6, time=7,
                         stamina=6, desc="The white rootstock of the reed mace, pulled from the swamp's mud. "
                                         "Starchy and a little sweet; eaten raw it is tough, roasted at a fire it is soft."),
    "roast_cattail": dict(name="Roasted cattail root", plural="Roasted cattail roots", kind="food", stack=20, value=3,
                          heal=12, time=8, stamina=10, desc="Roasted in the embers: soft and floury, like a potato."),
    # ---- the swamp's herbs that Selene asks for, and what she brews of them (the user's wish, 2026-12-12)
    "bog_myrtle": dict(name="Bog myrtle", plural="Bog myrtle", kind="loot", stack=20, value=4,
                       desc="A sprig of the low bush that grows on the swamp's hummocks: grey-green leaves that "
                            "smell sharp and resinous when crushed, and orange catkins. Gnats hate the smell of "
                            "it. Selene the witch has a use for it."),
    "sundew": dict(name="Sundew", plural="Sundews", kind="loot", stack=20, value=6,
                   desc="A tiny red plant from the bog moss by the swamp's pools: its round leaves are set with "
                        "sticky hairs that glisten like dew, and catch flies. Witches prize it."),
    "fen_fire": dict(name="Fen fire in a bottle", plural="Fen fire in bottles", kind="loot", stack=5, value=30,
                     desc="One of the pale lights that drift over the swamp at night, caught in a bottle and "
                          "stopped with a cork. It glows blue-green and never goes out. Only a witch knows "
                          "what it is good for."),
    "bog_salve": dict(name="Bog myrtle salve", plural="Bog myrtle salves", kind="remedy", stack=10, value=16,
                      buff=("repel", 1.0, 900.0),
                      desc="Selene's salve of bog myrtle in goose fat, in a little clay pot. Rubbed on face and "
                           "hands it smells of resin, and for a quarter of an hour the mosquitoes keep away."),
    "fen_draught": dict(name="Fen fire draught", plural="Fen fire draughts", kind="remedy", stack=10, value=40,
                        buff=("glow", 1.0, 600.0),
                        desc="Selene's draught of sundew steeped with the fen fire: it glows in the bottle. For "
                             "ten minutes a pale blue-green light hangs about you, enough to see by in the dark, "
                             "and the fen fires do not flee from you."),
    "roast_acorn": dict(name="Roasted acorns", plural="Roasted acorns", kind="food", stack=40, value=1, heal=8,
                        time=8, stamina=6, desc="Brown and nutty. Not much, but they fill the belly."),
    "acorn_brew": dict(name="Oak brew", plural="Oak brew", kind="remedy", stack=10, value=8,
                       cures=("bleeding",), buff=("clot", 0.0, 300.0),
                       desc="Acorns boiled until the water is black. It closes a bleeding wound, and for a "
                            "while no blow opens a new one."),
    "monocular": dict(name="Monocular", plural="Monoculars", kind="tool", stack=1, value=40,
                      desc="A brass spyglass with two lenses, a leather wrap round its middle. Take it in your hand "
                           "and click: it goes to your eye and brings what is far off eight times nearer. Click "
                           "again to lower it."),
    "pipe": dict(name="Pipe", plural="Pipes", kind="tool", stack=1, value=6,
                 desc="A short briar pipe, and a pouch of leaf that never seems to empty. A quiet smoke here "
                      "and there does a man good."),
    "rose_hip": dict(name="Rose hips", plural="Rose hips", kind="food", stack=40, value=1, heal=2, time=3,
                     desc="The red fruit of the wild rose. Sour and good; better still as tea."),
    "honey": dict(name="Honey", plural="Honey", kind="food", stack=20, value=4, heal=8, time=6, stamina=10,
                  desc="A piece of comb from the wild bees, dark and sweet."),
    "rose_tea": dict(name="Wild rose tea", plural="Wild rose tea", kind="food", stack=10, value=9, heal_now=10,
                     heal=10, time=10, buff=("stamina", 1.5, 120.0),
                     desc="Rose hips steeped in hot water, with honey. Warms at once, and puts the breath back "
                          "into a tired man."),
    "horn": dict(name="Goat horn", plural="Goat horns", kind="loot", stack=20, value=9,
                 desc="Ridged and curved, from a mountain goat. Carvers and knife makers pay for these."),
    "goat_hide": dict(name="Goat hide", plural="Goat hides", kind="loot", stack=20, value=8,
                      desc="White and shaggy. The hunter pays for it."),
    "silver_ore": dict(name="Silver nugget", plural="Silver nuggets", kind="loot", stack=20, value=18,
                       desc="A dull grey lump, heavy for its size. What the old mine was dug for. Veins of it "
                            "still show in white quartz, in the mine and high on the rocks: a pick breaks it out."),
    "gold_nugget": dict(name="Gold nugget", plural="Gold nuggets", kind="loot", stack=10, value=70,
                        desc="A lump of gold the size of a thumb. Somebody died without it. Gold shows as yellow "
                             "threads in white quartz, very rarely, on the highest rocks and deep in the mine."),
    "leather": dict(name="Leather", plural="Leather", kind="loot", stack=30, value=5,
                    desc="A piece of tanned leather, soft and strong: a hide that has lain in the tanning pit with "
                         "bark and acorns. Garrick pays for it."),
    "ranger_stew": dict(name="Ranger's stew", plural="Ranger's stew", kind="food", stack=10, value=12, heal=35,
                        time=6, buff=("tough", 0.8, 240.0),
                        desc="Meat with carrots and wild garlic. With it in your belly, blows hurt less for "
                             "a while."),
}

# what the worn things do:
#   protect  the part of every blow and arrow that is taken away
#   bleed    the part of the bleeding wounds that still gets through
#   ward     the part of the bleeding wounds and of the poison that still gets through
#   quiet    how far the ranger is noticed, as a part of the usual distance (people and animals)
#   sprint   what running costs in stamina, as a part of the usual
#   fall     what a hard landing costs in health, as a part of the usual
#   warm     points of health a sleep without a fire gives on top (up to what a fire gives)
#   hide     how far enemies see the ranger, as a part of the usual distance
#   keen     how much more often an arrow is a critical hit
WEAR_SLOTS = (("hat", "Head"), ("amulet", "Amulet"), ("cloak", "Cloak"), ("armor", "Armour"), ("legs", "Legs"),
              ("boots", "Boots"), ("shield", "Shield"))

# ====================================================================== shields
# A shield worn on the left arm is held up with the guard (the middle button) while the right hand holds a
# weapon of one hand (SHIELD_HANDS; with the bow it hangs on the back and does nothing).
# A blow it catches (blocked or parried) does no harm at all, as long as he has the stamina for it (else
# the guard is beaten down, as without a shield).
#   arc    half the width, in degrees, of where the guard catches blows (and arrows) from
#   arrow  the chance that an arrow from within the arc stops in the shield
#   cost   the stamina a blocked blow takes, as a part of the usual (15)
#   speed  how fast he walks and runs while he wears it, as a part of the usual
SHIELDS = {
    "shield_buckler": dict(arc=80.0, arrow=0.35, cost=0.80, speed=1.00),
    "shield_round": dict(arc=90.0, arrow=0.70, cost=0.65, speed=0.96),
    "shield_kite": dict(arc=100.0, arrow=0.92, cost=0.55, speed=0.91),
}
SHIELD_HANDS = ("fist", "knife", "axe", "flare", "stick", "spear", "stone")

# ====================================================================== the rabbit stick
# A short club of fire-hardened wood with a light bend, made to be thrown (left button: a blow with it;
# right button: a throw; held, the aim grows steadier over `aim_time` seconds: `spread` degrees at the
# least and at the most, `speed` m/s). Thrown, it kills a rabbit, does `dmg_animal` (at least, at most)
# to other beasts, and `dmg_people` to a man: one who is after the ranger it holds up for a moment, one
# it strikes from behind it knocks senseless, unless he wears a helmet (see KNOCK). It stands `throws`
# throws, bound with hide `bound`; then it breaks. It is made with the knife at a burning fire (within
# `fire_reach` metres).
STICK = dict(throws=4, bound=10, fire_reach=3.0, aim_time=0.7, speed=(17.0, 25.0), spread=(6.0, 1.2), stam=6.0,
             dmg_animal=(1, 5), dmg_people=5.0, throw_time=0.5, release=0.28,
             fall=0.5,              # it falls at this part of the pace a stone falls (it spins flat: some lift)
             aim_at=12.0)           # its arc passes through the point under the crosshair this far off


# The stone: the left button smashes with it (WEAPONS["stone"]), the right one held draws the arm back
# and lets it fly (as the rabbit stick is thrown, but a stone falls as stones fall). Thrown it does
# `dmg_animal` to a beast (a rabbit, a squirrel or a duck it kills) and `dmg_people` to a person (it holds
# him up a moment). Each time it strikes it may break, and is gone: `break_throw` when thrown (on rock
# `break_rock`), `break_smash` for each blow that lands (on rock `break_rock`).
STONE = dict(aim_time=0.6, speed=(13.0, 20.0), spread=(5.0, 1.0), stam=5.0, throw_time=0.45, release=0.28,
             fall=1.0, aim_at=12.0, dmg_animal=(6, 14), dmg_people=12.0,
             break_throw=0.25, break_smash=0.12, break_rock=0.45, world=60)

# Skipping stones: a stone, thrown or slung, that meets open water (the lake, the swamp's pools, the river
# and its pond) coming down no steeper than `angle` degrees and still `speed` m/s across skips off it
# instead of going in. Each time it keeps `keep` of its pace across (between the two, by chance) and
# leaves the water again with `lift` of the pace it came down at, but at least `hop` m/s upwards; its
# way turns aside a little, up to `wobble` degrees. It skips on until it comes down too steeply or too
# slowly and sinks, or reaches the shore and lies there (on water it never breaks). A level throw from
# the bank with the arm well drawn back skips four or five times; one thrown weakly falls too steeply.
SKIP = dict(angle=26.0, speed=7.0, keep=(0.72, 0.84), lift=0.6, hop=1.0, wobble=5.0)

# The sling: it throws the stones in the pack (stats.STONE: they break as thrown stones break, and those
# that do not can be picked up again). The right button held whirls it round over the head; the aim grows
# steadier over `aim_time`, and it whirls `whirl` times a second (a whir each time round);
# let go, it is loosed after `release` of `throw_time` and the stone flies at `speed` (the faster the
# steadier it was whirled), falling as stones fall but so fast that its arc is flat; it passes through the
# point under the crosshair `aim_at` metres off. It does `dmg_animal` to a beast (a rabbit, a squirrel or a
# duck it kills) and `dmg_people` to a person (it holds him up a moment). The left button only lashes out
# with the cords (WEAPONS["sling"]).
SLING = dict(aim_time=0.8, speed=(28.0, 40.0), spread=(4.0, 0.6), stam=6.0, throw_time=0.40, release=0.30,
             whirl=2.4, aim_at=30.0, dmg_animal=(14, 26), dmg_people=22.0)


# The bomb: the right button held lights the fuse and raises the arm (the aim grows steadier over
# `aim_time`); the fuse only starts to count once it is let go: thrown like the rabbit stick, at most
# about 15 m, it bursts `fuse` seconds after it left the hand, in the air
# or where it lies; it bounces (`bounce`: what is left of its pace across and up) and rolls a little.
# Within `radius` metres it does up to `damage` (less the further off, `edge` of it at the rim); beasts
# within `fear` metres run, people within `noise` metres hear it.
BOMB = dict(fuse=3.0, aim_time=0.7, speed=(8.0, 11.6), spread=(6.0, 1.5), stam=6.0, throw_time=0.5, release=0.28,
            fall=1.0, aim_at=10.0,         # (at the most it flies some 15 m: 11.6 m/s is v*v/g = 13.7 m on level
                                           # ground, a little more from the height of the hand)
            bounce=(0.45, 0.30), roll=2.2,
            radius=6.0, damage=95.0, edge=0.15, fear=60.0, noise=90.0)


# The incendiary bomb (firepools.py): thrown as the bomb is (BOMB: aim, speed, spread), but it has no fuse:
# it shatters where it strikes. Its oil burns `burn` seconds, in a pool `radius` metres across the middle; on
# a wall it runs down to the foot in `run` seconds. Who is in the fire catches it: burns `catch` (health a
# second, seconds); a direct hit does `impact` and burns `direct`. Of those set alight, `panic` of them
# lose their heads (people scream and run about wildly, beasts bolt). The ranger in it loses `player`
# health a second. Its light: `light`, reaching `light_radius` metres; beasts within `fear` metres run.
FIREBOMB = dict(burn=8.0, radius=1.6, run=0.8, catch=(6.0, 6.0), impact=10.0, direct=(8.0, 8.0), panic=0.8,
                player=10.0, light=2.2, light_radius=14.0, fear=40.0, scream=(1.2, 2.2))


# The fireworks rocket (rockets.py): set into the ground `sink` metres deep, leaning up to `tilt` degrees; the
# fuse burns `fuse` seconds; then it is driven up for `burn` seconds (`thrust` m/s2 along its way, shaken
# sideways by `wobble`, `drag` the part of its pace the air takes each second) and bursts `burst` seconds after
# it left the ground, some 60 m up: `stars` stars fly out at `star_speed`, slowed by `star_drag`, sinking by
# `star_grav`, living `star_life` seconds, crackling at `crackle`. Within `radius` metres of the burst it does up
# to `damage` (`edge` of it at the rim; less behind cover); what it runs into on its way up takes `strike`, and
# it bursts there. Its light: `light` strong, reaching `light_radius` metres, fading over `light_fade` seconds.
# Beasts within `fear` metres run, people within `noise` hear it.
ROCKET = dict(sink=0.12, tilt=5.0, fuse=2.5, burn=1.1, thrust=42.0, wobble=2.0, drag=0.05, burst=(2.5, 3.0),
              stars=150, star_speed=18.0, star_drag=1.3, star_grav=2.5, star_life=(1.8, 2.6), crackle=1.25,
              radius=6.0, damage=40.0, edge=0.25, strike=25.0,
              light=4.0, light_radius=200.0, light_fade=0.7, fear=90.0, noise=140.0)


# The rocket tube (the user's wish, 2026-12-07): a fireworks rocket from the pack goes in; the right button
# lights its fuse and raises the tube to the shoulder (`aim` seconds); after `fuse` seconds it goes (aimed or
# not: only the left button puts the fuse out). It leaves the tube at `speed` and burns on as a rocket does
# (ROCKET), but it is far from true: `spread` degrees aimed, `hip_spread` from the hip, and it wobbles on its
# way (`wobble`, against a standing rocket's ROCKET["wobble"]); it bursts where it strikes, or after `burst`
# seconds of flight.
LAUNCHER = dict(fuse=3.0, aim=0.45, speed=24.0, spread=5.0, hip_spread=12.0, wobble=7.0, burst=(3.0, 3.6),
                recoil=3.0, noise=60.0)


# The throwing spear, thrown: the right button held draws the arm back (`aim_time` to the steadiest aim);
# let go, it flies at `speed` (from a quick throw to a full one) and strikes for `damage`; `spread` in
# degrees, from a quick throw to a full one. It sticks where it lands, or falls by what it struck, and
# can be picked up again.
SPEAR = dict(aim_time=0.8, speed=(13.0, 17.0), damage=(22.0, 42.0), spread=(5.0, 0.9), stam=12.0, throw_time=0.55,
             release=0.30, aim_at=10.0,         # (its arc passes through the point under the crosshair this far off)
             # its point: keen, worn, blunt (SPEARS); what each still does of the damage
             edge=(1.0, 0.85, 0.65),
             # how likely a point gets one step duller: a thrust that lands, one that is warded off or meets
             # iron, and a throw that strikes stone, wood, the ground or a body (straw and water do nothing)
             wear=dict(thrust=0.04, hard=0.15, stone=0.45, tree=0.06, ground=0.03, creature=0.05),
             # and how likely a throw that strikes stone breaks it, by the state of its point (a spear is
             # stout ash: nothing else breaks it)
             break_stone=(0.0, 0.02, 0.06))
SPEARS = ("javelin", "javelin_worn", "javelin_dull")       # keen, worn, blunt


def spear_after(item, what, rng):
    """A throwing spear after it struck something (SPEAR["wear"]): the same, one step duller, or None if
    it broke on stone."""
    k = SPEARS.index(item) if item in SPEARS else 0
    if what == "stone" and rng.random() < SPEAR["break_stone"][k]:
        return None
    if k < len(SPEARS) - 1 and rng.random() < SPEAR["wear"].get(what, 0.0):
        k += 1
    return SPEARS[k]


def stick_id(bound, left):
    """The item of a rabbit stick with so many throws left in it."""
    base, full = ("hide_stick", STICK["bound"]) if bound else ("rabbit_stick", STICK["throws"])
    return base if left >= full else "%s_%d" % (base, left)


def stick_left(item):
    """(bound with hide?, throws left) of a rabbit stick; None for anything else."""
    for base, full, bound in (("rabbit_stick", STICK["throws"], False), ("hide_stick", STICK["bound"], True)):
        if item == base:
            return bound, full
        if item.startswith(base + "_") and item[len(base) + 1:].isdigit():
            return bound, int(item[len(base) + 1:])
    return None


# every rabbit stick there can be, the most worn first (it is the one taken in the hand first)
STICKS = sorted([stick_id(_b, _n) for _b, _full in ((False, STICK["throws"]), (True, STICK["bound"]))
                 for _n in range(1, _full + 1)], key=lambda _i: stick_left(_i)[1])
for _item in STICKS:
    _bound, _left = stick_left(_item)
    ITEMS[_item] = dict(
        name="Rabbit stick, bound with hide" if _bound else "Rabbit stick",
        plural="Rabbit sticks, bound with hide" if _bound else "Rabbit sticks", kind="weapon", stack=1,
        value=8 if _bound else 3,
        desc="A short club of fire-hardened wood with a light bend, made to be thrown%s. The left button strikes "
             "with it, the right one throws it (hold the button to aim better). Thrown, it kills a rabbit, knocks "
             "a man without a helmet senseless from behind, holds up one who is after you, and does little to "
             "other beasts. It will stand %d more throw%s." % (
                 ", its ends bound with strips of hide" if _bound else "", _left, "" if _left == 1 else "s"))

# the herb bag: so many extra places, for these things only
HERB_BAG = dict(places=6, holds=("herb", "yarrow", "dandelion", "thistle", "wild_garlic", "mushroom", "berries",
                                 "rose_hip", "porcini", "chanterelle", "fly_amanita", "panther_cap", "duckweed", "hemp",
                                 "moonshine", "cattail_root", "bog_myrtle", "sundew"))

# Where a recipe says "a hide" or "a fur", any of these will do (the first is used up first, so that
# deer hides are kept for what needs them; a bear's hide is too good for it and is never taken).
ANY = dict(
    any_hide=dict(name="Hide", plural="Hides", items=("goat_hide", "hide")),
    leather=dict(name="Leather (a hide)", plural="Leather (hides)", items=("goat_hide", "hide")),
    any_fur=dict(name="Fur", plural="Furs", items=("pelt", "fox_pelt", "wolf_pelt", "warg_pelt", "lion_pelt")),
    # (a worn stick is bound first: the binding makes it whole again)
    any_stick=dict(name="Rabbit stick", plural="Rabbit sticks", items=tuple(i for i in STICKS if not stick_left(i)[0])),
)

# ====================================================================== blades wear out
# The knife and the axe lose their edge with use: `hit` of it with every blow that lands on a body,
# `hard` with one that lands on wood, stone or the ground, `skin` with every animal that is skinned.
# keen 1.0 .. 0.0; a blunt blade does `dull_damage` of its damage (in between it falls evenly).
# Below `dull` the knife is called dull: skinning with it gives half the meat (rounded up), and the
# hide, pelt or antlers only `dull_hide` of the times. The whetstone makes both blades keen again.
# The grindstone by the forge: it grinds the knife and the axe razor-sharp, to `edge` (above 1, which is
# "keen"; the damage grows with it as with any edge), and while the edge is above 1 it wears only `wear`
# as fast. Turning the wheel takes `seconds`.
GRIND = dict(edge=1.35, wear=0.5, seconds=2.5)
EDGE = dict(
    knife=dict(hit=0.020, hard=0.060, skin=0.050),
    axe=dict(hit=0.016, hard=0.030),
    dull_damage=0.55,
    dull=0.35,
    dull_hide=0.25,
)

# ====================================================================== melee weapons
# reach: metres from the eye        block: part of a blow that still gets through a held guard (0 .. 1)
# for each kind of blow:  dur = seconds it takes,  hit = moment of the impact (0 .. 1 of dur),
#                         dmg = damage,  stam = stamina it costs,  arc = half width of the swing in degrees
WEAPONS = {
    "fist": dict(reach=1.65, block=0.50,
                 slash=dict(dur=0.44, hit=0.52, dmg=9.0, stam=6.0, arc=34.0),
                 stab=dict(dur=0.34, hit=0.50, dmg=7.0, stam=4.0, arc=14.0)),
    "knife": dict(reach=1.85, block=0.30,
                  slash=dict(dur=0.46, hit=0.52, dmg=18.0, stam=8.0, arc=40.0),
                  stab=dict(dur=0.50, hit=0.50, dmg=27.0, stam=10.0, arc=13.0)),
    # the axe cannot stab. Instead the right button draws it back (which costs nothing while it is
    # held) and lets it fly on release:  charge = seconds to the full blow,  dmg .. dmg_full = damage
    # from a short to a full charge. The long `dur` after an early `hit` is the slow recovery.
    # the pick: one slow downward blow with its point (and with it, ore is broken out of the rock)
    "pick": dict(reach=2.10, block=0.18,
                 slash=dict(dur=0.92, hit=0.56, dmg=34.0, stam=16.0, arc=22.0)),
    "axe": dict(reach=2.20, block=0.18,
                slash=dict(dur=0.86, hit=0.56, dmg=40.0, stam=17.0, arc=36.0),
                heavy=dict(charge=0.8, dur=1.35, hit=0.30, dmg=40.0, dmg_full=68.0, stam=24.0, arc=40.0)),
    # the flare, lit or burnt out, is a club; while it burns FLARE["fire_damage"] comes on top
    "flare": dict(reach=1.95, block=0.40,
                  slash=dict(dur=0.56, hit=0.54, dmg=14.0, stam=9.0, arc=36.0),
                  stab=dict(dur=0.48, hit=0.50, dmg=10.0, stam=7.0, arc=14.0)),
    "bow": dict(reach=0.0, block=1.0),
    "crossbow": dict(reach=0.0, block=1.0),
    # the rabbit stick: the left button is a blow with it (the right one throws it, see STICK)
    "stick": dict(reach=1.90, block=0.40,
                  slash=dict(dur=0.50, hit=0.52, dmg=11.0, stam=7.0, arc=34.0)),
    # the stone: a heavy smash with the fist that holds it (the right button throws it, see STONE)
    "stone": dict(reach=1.70, block=0.45,
                  slash=dict(dur=0.50, hit=0.52, dmg=16.0, stam=7.0, arc=30.0)),
    # the sling: the left button lashes out with its cords, a sting and no more (the right button whirls
    # it and lets a stone fly, see SLING)
    "sling": dict(reach=1.40, block=0.25,
                  slash=dict(dur=0.45, hit=0.50, dmg=3.0, stam=3.0, arc=36.0)),
    # the throwing spear in the hand: the left button thrusts with it (it reaches far); the right one
    # throws it (see SPEAR)
    "spear": dict(reach=2.45, block=0.45,
                  stab=dict(dur=0.56, hit=0.50, dmg=24.0, stam=8.0, arc=6.0)),
    # the pipe: the "blow" is a draw at it
    "pipe": dict(reach=0.0, block=1.0, slash=dict(dur=3.2, hit=0.42, dmg=0.0, stam=0.0, arc=0.0)),
    # flint and steel: the "blow" is the strike that throws the sparks
    "striker": dict(reach=0.0, block=1.0, slash=dict(dur=0.40, hit=0.48, dmg=0.0, stam=0.0, arc=0.0)),
}
# ====================================================================== the monocular
# the left button brings it to the eye (in `raise_time` seconds) and takes it down again; at the eye what is
# seen is `zoom` times as large, and the mouse turns the view that much more slowly
MONOCULAR = dict(zoom=8.0, raise_time=0.30)

# ====================================================================== the musket
# Right button held: it comes to the shoulder (in `aim` seconds) and the shot goes where the sights are
# (`spread` degrees aimed; from the hip `hip_spread`). The left button fires it if it is loaded; if it
# is not, the left button (or the key to load) loads it: `reload` seconds, one black powder and one bullet,
# taken at the end. Walking while loading is slow. The ball flies `speed` m/s, drops `fall` times as much as
# an arrow, and is spent after `range` metres. `damage` at any distance up to `full`, then less, down to
# `far_factor` of it at `range`. It goes through armour and helmets (see projectiles.py). The bang is heard
# by people `noise_people` metres away and drives off animals within `noise_animals`.
MUSKET = dict(aim=0.35, spread=0.30, hip_spread=3.0, reload=9.0, reload_walk=0.45, speed=330.0, fall=0.6,
              range=150.0, damage=120.0, full=60.0, far_factor=0.55, recoil=6.0,
              noise_people=70.0, noise_animals=60.0)
HEAD_HIT = dict(melee=1.5, arrow=2.0)       # a hit to a person's head counts this many times
SNEAK_HIT = dict(slash=2.0, stab=2.5, arrow=1.8)    # a blow or (people only) an arrow nobody saw coming

# ====================================================================== critical hits
# chance: how often a blow is a critical one        factor: what it does to the damage
# knife only: sneak_kill = how often a stab into someone who has not noticed the ranger kills outright
# bow: the chance falls from `near` (at near_dist metres or closer) to `far` (at far_dist or further)
CRIT = dict(
    fist=dict(chance=0.05, factor=1.5),
    knife=dict(chance=0.25, factor=2.0, sneak_kill=0.60),
    axe=dict(chance=0.08, factor=1.6),
    pick=dict(chance=0.10, factor=1.7),
    flare=dict(chance=0.05, factor=1.5),
    stick=dict(chance=0.06, factor=1.5),
    stone=dict(chance=0.08, factor=1.6),
    sling=dict(chance=0.02, factor=1.3),
    spear=dict(chance=0.15, factor=1.8),
    bow=dict(near=0.40, far=0.05, near_dist=8.0, far_dist=45.0, factor=1.8),
)
# a wound that goes on bleeding: every hit of the axe leaves one
BLEED = dict(axe=dict(per_second=3.0, seconds=6.0), spear=dict(per_second=2.0, seconds=6.0))
# an arrow to the head kills, unless the head wears a helmet: then it counts like any other hit. A
# helmet also always keeps its wearer from being knocked senseless (a rabbit stick or a blunt arrow
# from behind only holds him up for a moment). These kinds of people wear one:
HELMETS = ("bandit_brute", "orc", "orc_archer", "orc_brute")
# The bodkin arrow: `damage` times what a plain arrow does; of what armour (ORC["armor"]) takes away from
# an arrow it takes only `armor`; a shot that strikes a helmeted head pierces it `pierce` of the time (a
# headshot: it kills, as an arrow to a bare head does)
BODKIN = dict(damage=1.15, armor=0.30, pierce=0.30)
# The forge at the camp: lit with `charcoal` lumps its coals glow `burn` seconds (a lump more on half-spent
# coals adds half that again); the ranger works at it within `reach` metres; its light
FORGE = dict(charcoal=2, burn=600.0, reach=2.8, light=2.4, light_radius=11.0)

GEMS = ("ruby", "sapphire", "emerald", "amethyst", "topaz")
# What the pick breaks out of the rocks. Per kind: the item it gives (count: from .. to), the model seen on
# the rock (none: the item's own), how many rocks carry it and which (`where`: near_mine = the rocks nearest
# the old mine; low, mid, high = the lowest, middling or highest rocks of the land; and `mine` more inside the
# old mine), how many blows of the pick break it out (from .. to), and the seconds before it shows again.
DEPOSITS = dict(
    iron=dict(item="iron_ore", count=(1, 2), model=None, rocks=14, where="near_mine", mine=3, strikes=(2, 4),
              wait=900.0, name="Iron ore"),
    copper=dict(item="copper_ore", count=(1, 2), model=None, rocks=10, where="near_mine", mine=0, strikes=(2, 4),
                wait=900.0, name="Copper ore"),
    tin=dict(item="tin_ore", count=(1, 1), model=None, rocks=7, where="mid", mine=0, strikes=(3, 4),
             wait=1200.0, name="Tin ore"),
    salt=dict(item="rock_salt", count=(2, 3), model=None, rocks=8, where="low", mine=0, strikes=(1, 2),
              wait=600.0, name="Rock salt"),
    silver=dict(item="silver_ore", count=(1, 2), model="vein_silver", rocks=5, where="high", mine=2, strikes=(3, 5),
                wait=1800.0, name="A vein of silver"),
    gold=dict(item="gold_nugget", count=(1, 1), model="vein_gold", rocks=3, where="top", mine=1, strikes=(4, 6),
              wait=2700.0, name="A vein of gold"),
    ruby=dict(item="ruby", count=(1, 1), model="crystals_ruby", rocks=2, where="high", mine=0, strikes=(3, 5),
              wait=3600.0, name="Red crystals"),
    sapphire=dict(item="sapphire", count=(1, 1), model="crystals_sapphire", rocks=2, where="high", mine=0,
                  strikes=(3, 5), wait=3600.0, name="Blue crystals"),
    emerald=dict(item="emerald", count=(1, 1), model="crystals_emerald", rocks=2, where="high", mine=1,
                 strikes=(3, 5), wait=3600.0, name="Green crystals"),
    amethyst=dict(item="amethyst", count=(1, 2), model="crystals_amethyst", rocks=3, where="mid", mine=0,
                  strikes=(3, 4), wait=3000.0, name="Violet crystals"),
    topaz=dict(item="topaz", count=(1, 1), model="crystals_topaz", rocks=2, where="high", mine=0, strikes=(3, 5),
               wait=3600.0, name="Yellow crystals"),
)
# how far the crack of an arrow that hit nothing alive is heard (metres)
NOISE = dict(arrow_people=14.0, arrow_animals=9.0)

# ====================================================================== the bow
BOW = dict(
    draw_time=0.85,             # seconds to a full draw
    quick_draw=0.45,            # how far a snap shot (left button) is drawn, 0 .. 1
    quick_time=0.20,            # seconds a snap shot takes
    speed=(22.0, 30.0, 43.0),   # arrow speed in m/s = a + b * draw + c * draw^3  (full draw: a + b + c)
    damage=(14.0, 44.0),        # damage = a + b * draw
    zero=20.0,                  # (no longer used for the bow's aim: see sight)
    sight=80.0,                 # metres: what is under the crosshair nearer than this, the arc passes through; with
                                # nothing there (the sky) the arrow leaves along the crosshair and drops under it
)
# The crossbow (the user's wish, 2026-12-06): it shoots bolts from the quiver. After a shot it is spanned
# again by itself (`span` seconds, the foot in the stirrup; it costs `stamina`, drawn off all through the
# spanning, and none comes back meanwhile), while there are bolts.
# A bolt leaves at `speed` m/s, strikes for `damage`; it drops less than an arrow (`fall`, of gravity). Its
# sight is set for `zero` m: nearer it strikes where it is aimed, further off it falls below the mark
# (some 1.2 m at 50 m: the user's wish, it flew too straight).
# Of what armour takes off it takes only `armor` (a bodkin: BODKIN["armor"]), and a shot at a helmeted
# head goes through `pierce` of the time. The right button takes aim: the view closes in (`aim_fov`
# degrees) and the bolt strays less (`spread`: half angles in degrees, aimed and from the hip).
CROSSBOW = dict(span=2.3, stamina=24.0, speed=64.0, damage=70.0, fall=0.70, zero=20.0, armor=0.15, pierce=0.55,
                aim_fov=-18.0, spread=(0.20, 1.6))

# What can be done to the bow, once each (see the recipes "bow_backing" and "bow_string"): a hide
# glued on its back makes it stronger (arrows strike harder and fly faster), a reinforced string
# makes it quicker (the draw, the snap shot and the next arrow on the string take less time).
BOW_UPGRADES = dict(
    backing=dict(name="a backing of hide", damage=1.20, speed=1.10),
    string=dict(name="a reinforced string", draw=0.75, nock=0.70),
)
# what can be done to the axe, once: damage = its blows strike so much harder, wear = its edge wears
# down at this part of the pace
AXE_UPGRADES = dict(
    shafting=dict(name="a bound shaft", damage=1.10, wear=0.5),
)
# (which tool a recipe with an "upgrade" is done to: its "tool", the bow if it names none)
UPGRADES = dict(bow=BOW_UPGRADES, axe=AXE_UPGRADES)
# how likely an arrow can be pulled out and used again, by what it struck
ARROW_KEEP = dict(wood=0.80, stone=0.10, creature=0.95, ground=0.50)

# ====================================================================== sneaking
# a ducking ranger compared with one who stands
SNEAK = dict(
    sight=0.40,                 # bandits see only this part as far
    hear_base=(0.6, 2.2),       # metres at which a ranger standing still is heard: ducked, upright
    hear_speed=(0.3, 1.3),      # extra metres for every m/s he moves: ducked, upright
    animals=0.40,               # animals notice him only at this part of the distance
)

# ====================================================================== animals
# health, and what skinning gives
ANIMALS = dict(
    rabbit=dict(health=8.0, loot=(("raw_meat", 1), ("pelt", 1))),
    squirrel=dict(health=5.0, loot=(("raw_meat", 1), ("squirrel_pelt", 1))),
    snake=dict(health=10.0, loot=(("raw_meat", 1), ("snake_hide", 1))),
    # (tallow: how often an animal has some, and how many lumps then)
    doe=dict(health=90.0, loot=(("raw_meat", 4), ("hide", 1)), tallow=(0.5, (1, 2))),
    stag=dict(health=115.0, loot=(("raw_meat", 6), ("hide", 1), ("antlers", 1)), tallow=(0.5, (1, 2))),
    wolf=dict(health=60.0, loot=(("raw_meat", 2), ("wolf_pelt", 1))),
    warg=dict(health=150.0, loot=(("raw_meat", 4), ("warg_pelt", 1)), tallow=(0.5, (1, 2))),
    lion=dict(health=105.0, loot=(("raw_meat", 4), ("lion_pelt", 1))),
    bear=dict(health=520.0, loot=(("raw_meat", 16), ("bear_hide", 1)), tallow=(1.0, (4, 4))),
    goat=dict(health=48.0, loot=(("raw_meat", 3), ("goat_hide", 1), ("horn", 2))),
    fox=dict(health=22.0, loot=(("fox_pelt", 1),)),            # (no meat on a fox worth the name; the pelt is the thing)
    # wild pigs: a boar is tough, a sow a little less; a piglet is soon dealt with
    # (the user's wish: a pig gives 3 meat and 3 tallow, always; and it is tough, see PIG_HIT; a piglet, a third)
    boar=dict(health=175.0, loot=(("raw_meat", 3), ("hide", 1)), tallow=(1.0, (3, 3))),
    sow=dict(health=140.0, loot=(("raw_meat", 3), ("hide", 1)), tallow=(1.0, (3, 3))),
    piglet=dict(health=40.0, loot=(("raw_meat", 1),), tallow=(1.0, (1, 1))),
    duck=dict(health=6.0, loot=(("raw_meat", 1), ("feather", 3))),
)
# foxes: shy and quick. By day they lie up near their den a good deal, from dusk to dawn they are about
# Sammy, the camp's dog (game/dog.py): his paces (m/s); how far from the fire he sniffs about; how long he lies
# (by day, from `evening` on), sits, sniffs at one place, waits for the next throw, enjoys being petted (s); a
# moment before he runs after the stick; a breath of panting every so many s; the throw (m/s, up at least / at
# most so many degrees); after so many s away the ranger is met with a bark when he comes back to the camp
DOG = dict(walk=1.2, run=6.5, camp=12.0, lie=(25.0, 60.0), lie_evening=(80.0, 180.0), evening=18.0, sit=(8.0, 20.0),
           sniff=(4.0, 10.0), wait=(8.0, 14.0), petted=4.0, react=0.35, pant_every=2.3, throw_speed=12.0,
           throw_pitch=(12.0, 45.0), greet_after=60.0,
           give=0.75)                      # how near the ranger (m) he comes to lay the stick at his feet
FOX = dict(walk=1.3, trot=2.5, run=7.8,
           sense=11.0, sense_speed=3.6,     # metres at which a ranger who stands is noticed, and more for each m/s he moves
           roam=26.0,                       # how far from its den a fox goes
           rest=(18.0, 45.0))               # seconds it lies curled up by day
# ducks on the lake
DUCK = dict(swim=0.45, fly=10.5, climb=3.2,
            height=(8.0, 13.0),             # how high over the water they fly
            sense=15.0, sense_speed=3.0,    # like the foxes' numbers
            flock=16.0,                     # when one gets up, those within this many metres go with it
            far=42.0,                       # they come down again at least this far from the ranger
            longest=45.0,                   # seconds in the air after which they come down wherever they can
            roam=13.0,                      # how far from their place on the water they paddle about
            draught=0.12,                   # the water must be this deep to swim in
            wade=0.35, drift=0.45)          # a dead duck drifts (m/s) until the water is no deeper than this
# Stalking deer (and goats). Within `look` times the distance at which a deer runs it raises its head
# soon (after `first` seconds) and then again and again (every `every` seconds after a stare), and
# stares at the ranger for `stare` seconds. A ducking ranger
# who keeps still then (slower than `still` m/s, after the `grace` seconds it takes to raise the
# head) is not made out, and it grazes on; one who moves while it stares is seen, and it runs. While
# it grazes, it runs from a ducking ranger only at `duck` of the usual distance (which ducking has
# already shortened, see SNEAK): about 6 m from one who creeps, 3.6 m from one who keeps still.
STALK = dict(look=1.6, first=(0.3, 1.2), every=(1.5, 4.0), stare=(2.5, 5.0), grace=0.7, still=0.35, duck=0.7)
# mountain goats see further than deer: they notice the ranger at so many times a deer's distance
GOAT = dict(sight=1.6, flee_speed=9.2)
# a hit on a deer counts  base + the larger of  head * closeness to the head,  heart * closeness to the heart
DEER_HIT = dict(base=0.7, head=2.3, heart=1.7, head_width=0.17, heart_width=0.28)
# a wild pig is tough (the user's wish): a thick skull and a shield of gristle over its chest. A full-drawn arrow
# through the heart no longer kills it outright (it takes two), in the belly it takes five or so
PIG_HIT = dict(base=0.6, head=1.1, heart=1.3, head_width=0.13, heart_width=0.22)
# The boar charges (the user's wish): when it is hit, and now and then when the ranger comes too near (`near`
# metres: once in so many, `near_chance`). It does not chase: it lowers its head for `windup` seconds, then
# runs in a straight line at where he stood and `overrun` metres on past it, at `speed`. If it catches him
# (within `reach`), its tusks do `damage`, he is dazed (slow: `slow` = his speed is so much of itself, for so many
# seconds) and he may bleed (FOES["boar"]). Then it turns (`turn` seconds) and comes again, `passes` times in
# all, then it runs. Parried, it is stunned for `stun` seconds. A boar further off than `charge_range` when hit
# runs instead.
BOAR = dict(near=8.0, near_chance=0.4, charge_range=35.0, windup=0.6, speed=8.5, overrun=6.0, damage=18.0,
            reach=1.25, slow=(0.45, 1.5), turn=1.0, passes=(2, 3), stun=1.2,
            mother=40.0)            # (a sow this near a piglet that the ranger hurts charges him the same way)

# ====================================================================== the flare
FLARE = dict(
    burn_seconds=180.0,         # how long it burns, all lightings together
    fire_damage=12.0,           # extra damage of a blow while it burns
    light_radius=13.0,          # metres its light reaches
    light=(1.0, 0.62, 0.30),    # colour of the light
    brightness=2.4,
)

# blood on the ground: how long a stain is seen, and how many there can be at once (the oldest go first)
BLOOD = dict(seconds=150.0, stains=220,
             # blood on the body itself: how wide a wound is (metres), by what made it; a body shows four at most
             wound=dict(arrow=0.045, knife=0.050, axe=0.085, flare=0.045, other=0.050), kill=1.25)

# a flare that stands in a holder gives this much of the light of one in the hand. In some holders a
# flare burns without end (`endless`: the camp's and the mine's), and so does one that the bandits lit:
# at `lit_at` o'clock one of `lighters` (the first who is alive and calm) goes round their holders
# (`bandits`) and lights the flares that stand in them; at `out_at` o'clock those flares go out. A
# ranger within `seen` metres of a flare that burns in a holder is seen at night as if it were day.
HOLDER = dict(light=0.9, endless=("camp", "mine_gate", "mine_1", "mine_2"),
              bandits=("tower_door", "tower_left", "tower_top"), lit_at=18.5, out_at=6.0,
              lighters=("bandit_guard", "bandit_prowler", "bandit_brute"), seen=9.0)

# ====================================================================== flint and steel
STRIKER = dict(
    chance=0.40,                # how often a strike sets the wood (or the flare) alight
    reach=2.6,                  # metres to a pile of wood that the sparks can reach
    wet_seconds=40.0,           # after wading or swimming the flint stays wet this long
)

# ====================================================================== armour and sleep
# (what worn things do stands with the things themselves: ITEMS[...]["wear"])
# A full sleep (`hours` or more) gives back `fire` points of health by a burning fire and `no_fire`
# without one (next to a fire all of it, without one half); a shorter sleep gives the same part of
# it. The ranger can lie down at any time and says until when he wants to sleep (hour of the day).
SLEEP = dict(fire=100.0, no_fire=50.0, hours=6.0,
             until=(("morning", 6.5), ("noon", 12.0), ("evening", 18.5), ("midnight", 0.0)))

# ====================================================================== stamina
# It comes back only while the ranger stands (fast) or walks (slowly): not while he runs, jumps,
# strikes, holds his guard or draws the bow. Swimming at the surface counts as walking; under water
# nothing comes back. A sleep brings all of it back. (Points per second, of 100.)
# With no stamina left he is exhausted, and stays so until `recover` points are back: an exhausted
# ranger can neither strike nor draw the bow.
STAMINA = dict(stand=22.0, walk=7.0, swim=4.0, recover=22.0)

# ====================================================================== the belt
# These small things hang on the belt and take no place in the pack (one of each).
BELT = ("knife", "firestriker", "pipe", "bottle")
# the quiver: so many kinds of arrow side by side (a place for every kind), and so many arrows in all; but
# of each kind it always takes so many (`each`), however full it is (the user's rule, 2026-12-06: twenty
# plain arrows in it, and still room for five fire arrows). Only what is in the quiver can be shot. It is
# filled from the pack, but not while somebody is after the ranger
QUIVER = dict(places=5, holds=20, each=5,
              bullets=20,       # and in a pouch of its own it holds so many musket bullets, whatever else is in it
              pack=20)          # and the pack takes no more than so many arrows (both kinds together)
# Besides these the purse hangs there (silver takes no place in the pack either), and so many
# things to eat or to tend a wound with can be kept at hand on it (a stack each; keys: see the Keys page).
QUICK_SLOTS = 2

# ====================================================================== the pipe
# (a pipe is a pleasure and nothing else: it brings no stamina back)
PIPE = dict(
    puff=3.2,                   # seconds one draw at the pipe takes
    calm_seconds=25.0,          # so long after a draw smoke hangs about him: wild bees are calm
    draws=4,                    # after so many draws in a row the game has a word for it
)

# ====================================================================== the night
# How far the eye reaches in the dark: the air swallows what lies further off (half of it is gone at
# 0.69 / fog metres: 0.024 -> 29 m, 0.015 -> 46 m). A light, however, is seen from far away.
NIGHT = dict(
    fog=0.024,              # a night without a moon
    fog_moon=0.015,         # with the moon high in the sky
    fog_tone=0.50,          # how dark the distance is, as a part of the sky's colour at the horizon
    exposure=1.12,          # how much the eye opens at night (day: 0.62)
    glow_from=18.0,         # a fire shows as a spot of light from this distance on (metres) ...
    glow_full=40.0,         # ... and in full from here
)

# ====================================================================== mist over the swamp
# Before sunrise and after dark low banks of mist lie over the swamp (swamp.SwampFog): thickest at dawn,
# gone by half past eight. Inside them the whole air is hazier (Sky.mist).
SWAMP_FOG = dict(
    banks=110,              # pale soft sheets of mist over the swamp
    width=(5.0, 9.5),       # how wide one is (m); it is a third or so as high
    alpha=0.24,             # how thick one is at the thickest
    night=0.55,             # how much of the dawn's mist lies there by night
    drift=2.6,              # how far a bank wanders to and fro (m)
    near=(1.5, 6.0),        # banks this near to the eye fade away (m): one walks through them
    scene=2.2,              # the air's fog is so many times thicker again deep in the swamp at dawn
)

# ====================================================================== the swamp's herbs and its fen fire
# Bog myrtle on the hummocks and sundew on the wet moss by the pools, to be picked (they grow again, see
# REGROW). The fen fire (swamp.Wisp) draws back from whoever comes near and goes out when he is too
# close; a ranger who comes ducked or swimming (and slower than `slow` m/s: any ducked pace) frightens it less: it draws back from so
# many metres (`shy`, ducked `shy_ducked`), at up to `flee` m/s (`flee_ducked`), and goes out within `out`
# (ducked `out_ducked`); from one who has drunk the fen fire draught it neither draws back nor goes out.
# With an empty bottle in his pack he catches it from as near as `reach` metres (from his eyes). The fen
# fire draught's light about him: its colour, how far it reaches (m), how bright, and how many seconds
# it fades at the end.
SWAMP_HERBS = dict(myrtle=12, sundew=10, myrtle_spacing=5.0, sundew_spacing=4.0)
FEN_FIRE = dict(shy=9.0, shy_ducked=4.5, out=3.5, out_ducked=1.1, flee=1.6, flee_ducked=0.5, slow=2.1, reach=2.4,
                light=(0.40, 1.0, 0.82), light_radius=7.5, brightness=0.9, fade=30.0)

# ====================================================================== rain
# Now and then a shower passes over the valley (weather.py): which ones fall on a day follows from the
# day alone, so they need no saving; only how wet the ground is does.
WEATHER = dict(
    showers=(0.30, 0.45, 0.25),     # how likely a day is to have none, one or two showers
    minutes=(20.0, 60.0),           # how long a shower lasts (minutes of the day)
    strength=(0.45, 1.0),           # how hard it rains in one
    ramp=0.15,                      # hours in which a shower comes on and passes
    soak=1.3,                       # an hour of hard rain makes the ground so much wetter (0 .. 1)
    dry=0.22,                       # it dries by so much an hour after
    mud_boost=0.45,                 # wet, the swamp's mud is so much deeper (Player._move, Sound.surface) ...
    mud_spread=0.30,                # ... and so much of the swamp's ground turns to mud that was firm
    mud_most=1.4,                   # (mud this deep at the most: MUD_SLOW of it, but never all the pace)
    streaks=2400,                   # drops seen falling round the eye at the hardest rain
    reach=10.0,                     # how far round the eye they are drawn (m)
    roofed=0.45,                    # under a roof (the houses, the tower's floor) none fall, and so much is heard
    sky_dim=0.62,                   # the sun's light is so much less in hard rain ...
    sky_grey=0.65,                  # ... the sky so much greyer ...
    fog=1.7,                        # ... the air so many times hazier again ...
    clouds=0.34,                    # ... and the clouds so much thicker
    soaked=0.5,                     # the ground is soaked through when it is this wet: mushrooms come up after (FLUSH)
)

# ====================================================================== wet clothes
# The ranger's clothes get wet (Player.clothes, 0 dry .. 1 wet through): in the rain out of doors (not under a
# roof, nor under the rock), quickly in water above the knee and at once when he swims, and a little in the
# swamp's mud. Wading wets them only so far (`wade_most`: the coat stays dry), the mud only the legs (`mud_most`).
# Out of the wet they dry by themselves, slowly by night and faster under the sun, faster again indoors and
# fastest by a fire. Wet, his stamina comes back slower; very wet at night (away from a fire and from a roof)
# he is chilled and his stamina will not fill up, less so in warm clothes. Rates are parts of 1 a second (of
# the clock on the wall, not of the game's day); the sleep's are parts of 1 an hour of the game's day.
WET = dict(
    rain=0.012,                     # in the hardest rain (so much less in lighter rain)
    wade=0.08, wade_most=0.6,       # in water deeper than `knee` metres ...
    knee=0.45,
    swim=0.5,                       # ... and swimming (up to 1)
    mud=0.006, mud_most=0.3,        # walking in the swamp's mud, as deep as it is (Player.mud)
    dry_night=1.0 / 1200.0,         # drying by itself at night ...
    dry_day=1.0 / 400.0,            # ... under the sun by day (in rain or cloud less) ...
    dry_roof=1.0 / 300.0,           # ... indoors ...
    dry_fire=1.0 / 40.0,            # ... and next to a burning fire (FIRE: sleep_reach)
    wet=0.15,                       # from here on the clothes are "Wet" ...
    soaked=0.65,                    # ... and from here on "Soaked"
    stamina=0.4,                    # wet through, stamina comes back at so much less of the usual pace
    chill_from=0.5,                 # at night, wetter than this he is chilled ...
    chill_cap=0.45,                 # ... and wet through his stamina fills only to so much less than full ...
    warm_full=80.0,                 # ... unless he wears so much warmth (ITEMS wear: warm): the cloak takes a third of it
    sleep_dry=0.18,                 # sleeping or on the road, they dry by so much an hour (by a fire at once)
    sleep_rain=3.0,                 # ... and out of doors an hour of the hardest rain wets them by so much meanwhile
    sleep=0.7,                      # a sleep in wet clothes without a fire gives so much of a cold one (and no warmth of clothes)
)

# ====================================================================== mushrooms after rain
# Some hours after a shower has soaked the ground (WEATHER: soaked), mushrooms come up in the wood: a flush (see
# flush.py), in clusters a metre or two from the foot of the trees each kind keeps to, and now and then a fairy
# ring of forest mushrooms; among those stand panther caps, which look like them and poison. They stand for a
# day or two and wither if nobody picks them. Where they come up follows from the world's seed and the number
# of the flush, so that each flush is somewhere else.
FLUSH = dict(
    chance=0.8,                     # how likely a soaking is to bring a flush
    after=(6.0, 18.0),              # hours after the soaking that the first caps come up ...
    spread=5.0,                     # ... and the others within so many hours after the first
    life=(24.0, 40.0),              # hours one stands before it withers
    rest=60.0,                      # hours after a flush came up before the next can come
    caps=(24, 40),                  # how many caps come up in one
    # the kinds of the clusters: (item, how likely, the trees it keeps to, caps in a cluster)
    groups=(("mushroom", 0.30, ("oak", "pine", "birch"), (3, 6)), ("chanterelle", 0.22, ("pine", "birch", "oak"), (3, 5)),
            ("porcini", 0.18, ("oak", "pine"), (2, 4)), ("panther_cap", 0.14, ("oak", "pine"), (2, 4)),
            ("fly_amanita", 0.12, ("birch", "pine"), (2, 3))),
    ring=0.3,                       # how likely a group of forest mushrooms is to stand in a ring (of 7 to 10)
    lookalike=0.3,                  # the part of the forest mushrooms that are panther caps
    spacing=12.0,                   # metres at the least between two groups
    far=30.0,                       # caps come up and wither only this far from the ranger, out of his sight ...
    overdue=8.0,                    # ... unless he stays by them so many hours past their time
)

# ====================================================================== fires
FIRE = dict(
    build_wood=3,               # pieces of firewood it takes to lay a fire
    seconds_per_wood=120.0,     # how long one piece burns
    max_seconds=900.0,          # more wood than burns this long does not fit on a fire
    pile_seconds=360.0,         # the wood laid ready at the two old fire places burns this long
    max_fires=3,                # fires of the ranger's own at one time (the oldest is given up for a new one)
    sleep_reach=6.5,            # "next to a fire" means within this many metres
    bare=1.2,                   # no grass grows and no plant stands this near a fire place (metres)
    douse_water=1,              # drinks of water it takes to put a fire out
    left_wood=0.35,             # how often a piece of wood is left in the ashes of a fire that burnt down
    left_wood_from=100.0,       # put out with wood for this many seconds still on it, a piece is left for sure
    remains_seconds=420.0,      # so long a fire place of the ranger's lies there cold, with its charcoal; then it is gone
)

# ====================================================================== cooking and making
# needs: what goes in ("water" is a drink from the bottle)        gives: (item, how many)
# where: "fire" = at any burning fire, "pot" = in the pot hung over a burning fire,
#        "craft" = anywhere, with the knife (the crafting of the pack: choose the knife there)
# gives: (item, how many), or (item, (at least, at most))
# known: True = every ranger knows it; the others have to be learned (from: who teaches it)
RECIPES = dict(
    roast_meat=dict(name="Roast meat", needs=dict(raw_meat=1), gives=("roast_meat", 1), where="fire", known=True),
    roast_fish=dict(name="Roast fish", needs=dict(fish=1), gives=("roast_fish", 1), where="fire", known=True),
    stew=dict(name="Meat with wild garlic and potatoes", needs=dict(water=1, raw_meat=2, wild_garlic=1, potato=2),
              gives=("stew", 1), where="pot", teacher="garrick"),
    porridge=dict(name="Porridge with berries", needs=dict(berries=2, oat=1, water=1), gives=("porridge", 1),
                  where="pot", teacher="garrick"),
    # ("fire": a burning fire close by, to scald the linen and warm the acorns)
    bandage=dict(name="Healing bandage", needs=dict(cloth=1, acorn=1, yarrow=2, fire=1), gives=("bandage", 1),
                 where="craft", teacher="mira"),
    antidote=dict(name="Anti-poison", needs=dict(cloth=1, water=1, thistle=1, yarrow=1, dandelion=1),
                  gives=("antidote", 1), where="pot", teacher="mira"),
    # (Mira teaches this one when she has been brought her four brown caps)
    potion=dict(name="Healing draught", needs=dict(mushroom=4, water=1), gives=("potion", 1), where="pot",
                teacher="mira"),
    # ---- round five
    roast_cattail=dict(name="Roasted cattail root", needs=dict(cattail_root=1), gives=("roast_cattail", 1), where="fire",
                       known=True),
    roast_acorn=dict(name="Roasted acorns", needs=dict(acorn=2), gives=("roast_acorn", 2), where="fire", known=True),
    acorn_brew=dict(name="Oak brew", needs=dict(acorn=3, water=1), gives=("acorn_brew", 1), where="pot",
                    teacher="mira"),
    ranger_stew=dict(name="Ranger's stew", needs=dict(water=1, raw_meat=2, carrot=2, wild_garlic=1),
                     gives=("ranger_stew", 1), where="pot", teacher="oswin"),
    arrows=dict(name="Arrows", needs=dict(wood=1, feather=1, resin=1), gives=("arrow", 3), where="craft", known=True),
    fire_arrow=dict(name="Fire arrow", needs=dict(resin=5, cloth=2, wire=1, wood=1, feather=1),
                    gives=("fire_arrow", 1), where="craft", known=True),
    flare=dict(name="Flare", needs=dict(cloth=2, resin=2, wire=1, wood=1), gives=("flare", 1), where="craft", known=True),
    # ---- round nine: glue from hides, and what it and tallow do for the bow ("upgrade": not a thing
    # that is made, but something done to the bow he carries, once)
    hide_glue=dict(name="Hide glue", needs=dict(water=3, any_hide=3, resin=2), gives=("hide_glue", 1), where="pot", known=True),
    bow_backing=dict(name="Bow: a backing of hide", needs=dict(hide_glue=1, hide=2, tallow=2), upgrade="backing",
                     where="craft", known=True),
    bow_string=dict(name="Bow: a reinforced string", needs=dict(any_hide=4, tallow=1, any_fur=1), upgrade="string",
                    where="craft", known=True),
    axe_shafting=dict(name="Axe: a bound shaft", needs=dict(leather=2, rope=2), upgrade="shafting", tool="axe",
                      where="craft", known=True),
    # ---- round seven: rope from hides (the bigger the hide, the more), the trap, bait for the fox
    rope_pelt=dict(name="Rope from a rabbit pelt", needs=dict(pelt=1), gives=("rope", 1), where="craft", known=True),
    rope_fox=dict(name="Rope from a fox pelt", needs=dict(fox_pelt=1), gives=("rope", 1), where="craft", known=True),
    rope_hide=dict(name="Rope from a deer hide", needs=dict(hide=1), gives=("rope", (2, 3)), where="craft",
                   known=True),
    rope_goat=dict(name="Rope from a goat hide", needs=dict(goat_hide=1), gives=("rope", 2), where="craft",
                   known=True),
    rope_wolf=dict(name="Rope from a wolf pelt", needs=dict(wolf_pelt=1), gives=("rope", 3), where="craft",
                   known=True),
    rope_hemp=dict(name="Rope from hemp", needs=dict(hemp=3), gives=("rope", 1), where="craft", known=True),
    rope_bear=dict(name="Rope from a bear hide", needs=dict(bear_hide=1), gives=("rope", 8), where="craft",
                   known=True),
    trap=dict(name="Paiute trap", needs=dict(rope=2, wood=3), gives=("trap", 1), where="craft", known=True),
    meat_bait=dict(name="Meat bait", needs=dict(raw_meat=1), gives=("meat_bait", 2), where="craft", known=True),
    blunt_arrow=dict(name="Blunt arrows", needs=dict(wood=1, feather=1, resin=1, antlers=1), gives=("blunt_arrow", 2),
                     where="craft", known=True),
    sling=dict(name="Sling", needs=dict(hemp=4, any_hide=1), gives=("sling", 1), where="craft", known=True),
    fur_hat=dict(name="Fox fur hat", needs=dict(fox_pelt=1, rope=1), gives=("fur_hat", 1), where="craft", known=True),
    # ("fire": a burning fire close by, to harden the wood)
    rabbit_stick=dict(name="Rabbit stick", needs=dict(wood=1, fire=1), gives=("rabbit_stick", 1), where="craft",
                      known=True),
    hide_stick=dict(name="Rabbit stick bound with hide", needs=dict(any_stick=1, any_hide=1), gives=("hide_stick", 1),
                    where="craft", known=True),
    bomb=dict(name="Bomb", needs=dict(charcoal=1, sulfur=1, potassium=2, cloth=1, resin=1), gives=("bomb", 1),
              where="craft", known=True),
    firebomb=dict(name="Incendiary bomb", needs=dict(bottle_empty=1, oil=2, cloth=1), gives=("firebomb", 1),
                  where="craft", known=True),
    black_powder=dict(name="Black powder", needs=dict(charcoal=1, sulfur=1, potassium=1), gives=("black_powder", 1),
                      where="craft", known=True),
    rocket=dict(name="Fireworks rocket", needs=dict(wood=1, black_powder=3), gives=("rocket", 1), where="craft",
                known=True),
    bodkin=dict(name="Bodkin arrow", needs=dict(iron_tip=1, wood=1, feather=1, resin=1), gives=("bodkin", 1),
                where="craft", known=True),
    # iron: ore from the rocks smelted with charcoal and cast into a bar, the bar forged into bodkin points
    # (in the lit forge at the camp; then on the anvil beside it, with a hammer: "forge", "anvil" and
    # "hammer" are not used up)
    iron_bar=dict(name="Cast iron bar", needs=dict(iron_ore=3, charcoal=1, forge=1), gives=("iron_bar", 1),
                  where="craft", known=True),
    bronze_bar=dict(name="Bronze bar", needs=dict(copper_ore=3, tin_ore=1, charcoal=1, forge=1), gives=("bronze_bar", 1),
                    where="craft", known=True),
    iron_tip=dict(name="Bodkin arrowheads", needs=dict(iron_bar=1, forge=1, anvil=1, hammer=1), gives=("iron_tip", 6),
                  where="craft", known=True),
    iron_wire=dict(name="Iron wire", needs=dict(iron_bar=1, forge=1, anvil=1, hammer=1), gives=("wire", 4),
                   where="craft", known=True),
    # (Mira teaches these two when she is shown a blue moonshine)
    moon_draught=dict(name="Moonlight draught", needs=dict(moonshine=1, potion=1, water=1), gives=("moon_draught", 1),
                      where="pot", teacher="mira"),
    moon_ward=dict(name="Starlight ward", needs=dict(moonshine=1, chanterelle=2, honey=1, water=1),
                   gives=("moon_ward", 1), where="pot", teacher="mira"),
    rose_tea=dict(name="Wild rose tea", needs=dict(water=1, rose_hip=2, honey=1), gives=("rose_tea", 1), where="pot",
                  teacher="mira"),
)

# ====================================================================== the Paiute trap
# A trap is set up on the ground and baited; what comes to it depends on the bait. Nothing comes while
# the ranger is near. When something has come the trap has fallen: with luck there is game under the
# stone, else only the bait is gone. A fallen trap can be baited again where it stands or taken along;
# after `uses` falls it breaks.
TRAP = dict(
    uses=4,
    baits=dict(carrot="rabbit", bread="duck", meat_bait="fox"),
    wait=(70.0, 200.0),         # seconds until something comes to a baited trap ...
    away=22.0,                  # ... which nothing does while the ranger is nearer than this (metres)
    chance=0.75,                # how often what comes is caught ...
    wary=dict(fox=0.25, raven=0.25),    # ... but the clever ones get away with the bait more often
    water=14.0,                 # a duck comes only to a trap this near the water of the lake or the river
    people=30.0,                # nothing comes to a trap this near the camp, the tower or the herb woman's shore
    pigeons=50.0,               # bread this near the farm yard brings a pigeon (before a duck)
    ravens=70.0,                # meat this near the tower ruin or the orc post brings a raven (instead of a fox)
    catch=dict(rabbit=(("raw_meat", 1), ("pelt", 1)),
               duck=(("raw_meat", 1), ("feather", 3)),
               fox=(("fox_pelt", 1),),
               pigeon=(("raw_meat", 1), ("feather", 2)),
               raven=(("feather", 5),)),
)

# ====================================================================== the practice target at the camp
# rings: radius (metres) of the gold, the red, the blue and the black; points for each
TARGET = dict(rings=(0.07, 0.16, 0.26, 0.37), points=(10, 7, 4, 1), radius=0.40)

# ====================================================================== the fire arrow
FIRE_ARROW = dict(
    damage=10.0,                # on top of the arrow's own
    burn=(3.0, 10.0),           # whoever it strikes burns: health lost per second, seconds (ten, like the arrow)
    light_seconds=10.0,         # where it lands it burns on and gives light this long, then it is out
    lit_at=0.12,                # it catches fire when the bow is drawn this far
    spoil_meat=1,               # fire chars meat: so many pieces less from an animal, for each fire arrow in it
    spoil_hide=0.5,             # ... and how likely each one is to scorch the hide so that it is worth nothing
    light_radius=9.0,
    fear=18.0,                  # animals within this many metres of where it lands run (wolves too)
    reach=2.2,                  # it sets alight wood that lies ready on a fire place this near
)

# ====================================================================== what enemies' blows do to the ranger
# crit = (how often, damage factor)        bleed = (how often, health lost per second, seconds)
# poison = (how often, health lost per second, seconds)
# A blow that is parried or blocked does none of this.
# How bandits and orcs fight a ranger who stands up to them (Bandit.engage in npc.py). Within `engage`
# metres beyond their own reach they keep `keep` metres outside it, go round him sideways (at
# `side_speed`, turning the other way every `circle` seconds), and step in to strike now and then
# (`attack_wait` seconds between two blows). His blows they ward off (`parry_time` seconds of guard) or
# spring away from (`dodge_time` seconds at `dodge_speed`), as often as FIGHT says. While he aims his
# bow at them they do not come straight on (`weave` degrees off, to and fro).
# (the user, 2026-12-06: they still hesitated too long in front of him: they step in sooner now)
FOOTWORK = dict(engage=1.9, keep=0.45, side_speed=1.15, in_speed=1.7, circle=(0.9, 2.4), attack_wait=(0.25, 0.85),
                parry_time=0.55, dodge_time=0.32, dodge_speed=4.2, weave=30.0, weave_time=0.7)
# how often they ward off a blow, and how often they spring away from one: (parry, dodge), by who they are
# How far the tower's bandits (and the orcs) follow the ranger from their post before they give up, and how
# long they go on after they have lost sight of him (the user, 2026-12-06: they gave up too soon)
CHASE = dict(leash=220.0, lost=18.0)
# The brute: no footwork, he comes straight on and strikes as soon as he can (`pause` seconds between his
# blows, against 0.25 .. 0.75 for the others); a round shield on his left arm stops an arrow or a thrown
# thing from in front of him (within `shield_arc` degrees) once in so many (`shield_arrow`)
BRUTE = dict(pause=(0.05, 0.25), shield_arc=70.0, shield_arrow=0.45)
FIGHT = dict(bandit=(0.25, 0.10), cutthroat=(0.22, 0.20), brute=(0.15, 0.05), orc=(0.30, 0.08), scout=(0.52, 0.20),
             orc_brute=(0.35, 0.0))         # (he takes a blow on his shield; too heavy to spring away)
# a blunt blow from behind (a thrown rabbit stick, a blunt arrow): how long a man lies senseless, and how
# long one who is after the ranger, or who wears a helmet (see HELMETS), is held up instead
KNOCK = dict(out=30.0, slow=0.8)
# The blunt arrow: it flies at `speed` of an arrow's speed and falls `fall` times as fast. It kills a
# rabbit or a duck; a fox it kills `fox_kill` of the time wherever it strikes, else it stuns it (for
# `stun` seconds it runs at `slow` of its pace). To bigger beasts it does `dmg_animal`, to a man
# `dmg_people` (and see KNOCK). On stone it breaks one time in so many less (`keep_stone`: kept).
BLUNT = dict(speed=0.72, fall=1.6, fox_kill=0.35, stun=4.0, slow=0.4, dmg_animal=(1, 5), dmg_people=5.0, keep_stone=0.6)
FOES = dict(
    bandit=dict(crit=(0.08, 1.6), bleed=(0.30, 1.5, 8.0)),          # an axe
    brute=dict(crit=(0.10, 1.7), bleed=(0.45, 2.0, 8.0)),
    cutthroat=dict(crit=(0.20, 1.8), poison=(0.35, 1.0, 25.0)),     # his knife is poisoned
    archer=dict(crit=(0.12, 1.6), bleed=(0.25, 1.5, 6.0)),
    bear=dict(crit=(0.15, 1.5), bleed=(0.60, 2.5, 8.0)),
    wolf=dict(crit=(0.10, 1.5), bleed=(0.35, 1.5, 6.0)),            # a bite
    boar=dict(crit=(0.10, 1.5), bleed=(0.40, 2.0, 8.0)),            # its tusks
    warg=dict(crit=(0.14, 1.6), bleed=(0.45, 2.0, 8.0)),            # a big bite
    lion=dict(crit=(0.18, 1.7), bleed=(0.55, 2.0, 8.0)),            # claws and teeth
    orc=dict(crit=(0.12, 1.6), bleed=(0.45, 2.0, 8.0)),             # a spear
    orc_archer=dict(crit=(0.14, 1.6), bleed=(0.30, 1.5, 6.0)),
    orc_brute=dict(crit=(0.12, 1.7), bleed=(0.65, 2.5, 9.0)),       # the jagged sword tears: wounds that bleed
    scout=dict(crit=(0.16, 1.7), bleed=(0.40, 2.0, 8.0)),          # Rayna's sword
    snake=dict(poison=(0.50, 1.2, 25.0)),                            # an adder's bite: half of them venomous
)

# ====================================================================== adders
# On the great meadow beyond the pass (the far meadow), in the warm grass. Within `warn` metres an adder raises its head and hisses; within `strike`
# it strikes: it draws back for `windup` seconds, bites for `damage` (and venom half the time, see
# FOES["snake"]), takes `recover` seconds to draw back and waits `cooldown` before the next strike.
ADDER = dict(count=7, warn=3.2, strike=1.35, windup=0.32, recover=0.35, cooldown=1.4, damage=6.0)
# Mira pays for adders' hides: so many, for anti-poison and silver
SNAKE_QUEST = dict(hides=2, antidotes=2, coins=20)

# ====================================================================== Rayna, the scout on the meadow road
# She is friendly until the ranger strikes her, or insults her a second time after she warned him; then
# she fights, and well: a sword she knows how to use (quick, and she wards off or springs away from many
# blows), and `spears` short spears she throws from `throw` metres away, one after the other (`rethrow`
# seconds between). If the ranger gets away she goes back to her place on the road and calms down, but does
# not forget.
# Stronger since 2026-12-05 (the user's wish): `armor` is the part of every blow and arrow her leather and
# mail take away (as the orcs'), and she carries a buckler in her left hand: while she fights, an arrow (or a
# thrown thing) from in front of her (within `shield_arc` degrees) stops in it, once in so many
# (`shield_arrow`); and it helps her ward off his blows (FIGHT["scout"]).
SCOUT = dict(health=140.0, damage=19.0, windup=0.40, recover=0.42, run_speed=5.4, attack_range=1.85,
             strike_range=2.45, throw=(7.0, 19.0), spear_damage=30.0, spear_speed=21.0, spears=2, rethrow=1.4,
             armor=0.30, shield_arc=75.0, shield_arrow=0.40)

# ====================================================================== the orcs on the pass
# Three of them hold the trail beyond the glacier: two with spears, one with a bow. They are bigger
# than men, strong, and in iron: `armor` is the part of every blow and arrow their mail takes away
# (a helmet on top: an arrow to the head does not kill outright).
ORC = dict(
    health=165.0, damage=27.0, reach=3.15,      # the spear reaches further than an axe
    windup=0.62, recover=0.60, run=5.0,
    armor=0.35, sight=30.0, size=1.12,
    archer_health=125.0, arrow_damage=21.0, arrow_speed=48.0, archer_sight=46.0,
    # their patrol on the trail: so many metres from their fire towards the glacier (they turn round
    # well before the ice), so many down towards the far meadow; how fast they walk, how long they rest
    # at the fire between two rounds (seconds), how far the second man keeps behind the first, and the
    # hours of the night they spend at the fire
    west=13.0, east=56.0, patrol_speed=1.2, rest=(45.0, 80.0), file=3.4, night=(21.5, 5.5),
)
# The orc brute (the user's wish, 2026-12-06): the biggest of the orcs, by their fire, in heavy iron armour
# (`armor`: what it takes off every blow and arrow, against the others' 0.35), with a kite shield and a heavy
# jagged sword. Like the tower's brute he does no footwork: straight at the ranger, `pause` seconds between
# his blows; his shield stops an arrow or a thrown thing from in front of him (within `shield_arc` degrees)
# once in so many (`shield_arrow`). Bodkins (BODKIN) are the answer to his iron.
ORC_BRUTE = dict(health=260.0, damage=34.0, reach=2.45, windup=0.78, recover=0.55, run=4.5, armor=0.55, sight=30.0,
                 size=1.24, pause=(0.10, 0.35), shield_arc=75.0, shield_arrow=0.60)
POISON = dict(stamina=0.5,      # while poisoned, stamina comes back at this part of the usual pace
              floor=5.0)        # poison alone does not kill: it stops at this much health

# ====================================================================== the bear
BEAR = dict(
    size=1.3,                   # how big it is (1.0: its back reaches a man's chest; 1.3: his shoulder)
    damage=38.0,                # one blow of its paw
    reach=3.0,                  # metres
    windup=0.55, recover=0.95,  # seconds before and after the blow lands
    walk=1.3, run=5.9,          # m/s (the ranger walks 4.1 and sprints 7.0)
    notice=15.0,                # metres at which it notices a ranger; ducking: times SNEAK["animals"]
    chase_seconds=16.0,         # it gives up after this long ...
    leash=62.0,                 # ... or this far from its cave
    calm_seconds=20.0,          # after giving up it leaves the ranger alone this long (unless it is struck)
    drink_every=(240.0, 420.0), # seconds between its walks to the water
    drink_seconds=14.0,
    roam=13.0,                  # how far from the cave's mouth it wanders
)

# ====================================================================== the wolves
WOLF = dict(
    walk=1.5, trot=3.6, run=8.6,
    keep_away=24.0,             # nearer than this they stop and watch the ranger
    warn=14.0,                  # nearer than this they growl at him: back off ...
    warn_seconds=5.0,           # ... within this time,
    attack_at=6.0,              # and do not come this near, or they attack
    damage=11.0,                # one bite
    reach=1.7,                  # metres
    windup=0.30, recover=0.42,  # seconds before and after the bite
    back_speed=3.8,             # after a bite it springs back, its face to him, at this speed (for back_time
    back_time=0.45,             # seconds), then turns and trots out at out_speed ...
    out_speed=5.2,
    circle_at=5.5,              # ... to about this far from him, and goes round him there,
    circle_speed=4.4,
    circle=(2.2, 4.0),          # for so many seconds, before it comes in again
    behind=115.0,               # (sooner, if he turns his back to it: so many degrees off the way he faces)
    chase_seconds=22.0,         # they give up after this long ...
    lose=46.0,                  # ... or when he is this far away
    flee_health=0.35,           # a wolf with less than this part of its health left runs
    fire_fear=8.0,              # they attack nobody who stands this near a burning fire, or holds a burning flare
    flee=11.0,                  # (a wolf that is afraid of the fire keeps this far off)
    shun=30.0,                  # they give the camp, the tower and people this wide a berth: there he is safe
    give_up=7.0,                # prowling, a wolf that comes no nearer to where it wants to go for this long goes elsewhere
)

# ====================================================================== the wargs (the user's wish)
# A pack of three up the north path beyond the far meadow: wolves half as big again, near black. They
# warn only for a moment, come from further off, bite harder, chase longer, and stand nearer a fire.
WARG = dict(WOLF, size=1.45,
            walk=1.6, trot=4.0, run=9.4,
            keep_away=34.0, warn=24.0, warn_seconds=2.5, attack_at=11.0,
            damage=16.0, reach=2.2, windup=0.36, recover=0.50,
            back_speed=3.6, back_time=0.5, out_speed=5.0, circle_at=6.5, circle_speed=4.6, circle=(1.8, 3.4),
            chase_seconds=32.0, lose=60.0, flee_health=0.20, fire_fear=5.5, flee=9.0)

# ====================================================================== the mountain lion (the user's wish)
# It lives in the mountains along the high trail, where the goats are. It does not warn: it stalks the
# ranger, crouched, and leaps on him from behind. Looked at, it freezes; stared at long enough, it slinks
# off and leaves him alone for a while. Once it has leapt it fights like a wolf (a bite and back out,
# round him, in again), and gives up sooner.
LION = dict(WOLF,
            walk=1.3, trot=3.0, run=10.5,
            roam=60.0,                  # how far from its home it goes
            notice=42.0,                # it starts to stalk him this near (less if he goes ducked)
            stalk=1.5, stalk_far=2.8,   # crouched it creeps at this speed (this one while more than 20 m away)
            eyes=28.0,                  # he looks at it: it is within so many degrees of where he faces ...
            stare_dist=30.0,            # ... and this near: it freezes
            stare=4.0,                  # stared at for this long it gives up
            calm=120.0,                 # and then it leaves him alone this long (unless he hurts it)
            pounce_at=7.0,              # this near, and not looked at, it leaps
            pounce_speed=11.0, pounce_windup=0.55, pounce_recover=0.7, pounce_damage=28.0,
            damage=15.0, reach=1.9, windup=0.26, recover=0.45,
            back_time=0.5, circle_at=5.0, circle=(1.6, 3.0),
            chase_seconds=14.0, lose=34.0, flee_health=0.5,
            keep_away=12.0, warn=-1.0, flee=14.0, shun=30.0)   # (warn: it never growls a warning)

# Animals drawn from model files (game/filebody.py). The models are made for the game in Blender
# (tools/models/animals.py) on the game's own joints: each joint of the file has the name of the game's joint
# and lies where it lies, so the game moves the model as it moved the body it built from code (mode
# "mapped", the map joint to joint) and keeps its size and place (length None, origin "file").
QUAD_JOINTS = ("body", "neck", "head", "ear_l", "ear_r", "tail", "fl_u", "fl_l", "fr_u", "fr_l", "hl_u", "hl_l",
               "hr_u", "hr_l")


BEAST_JOINTS = QUAD_JOINTS + ("jaw",)            # the wolves, the fox, the lion, the bear and the dog open their mouths


def own_model(name, joints=QUAD_JOINTS, pins=("body", "neck", "head", "fl_u", "fr_u", "hl_u", "hr_u", "tail")):
    """The spec of a model made for the game (models/<name>.glb). Without the file the animal is built from
    code, as before."""
    return dict(file="models/%s.glb" % name, name=name + "_glb", mode="mapped", length=None, origin="file",
                map={j: j for j in joints}, pins=pins)


WOLF_MODEL = own_model("wolf", BEAST_JOINTS)
WARG_MODEL = own_model("warg", BEAST_JOINTS)
LION_MODEL = own_model("lion", BEAST_JOINTS)
FOX_MODEL = own_model("fox", BEAST_JOINTS)
BEAR_MODEL = own_model("bear", BEAST_JOINTS)
DOE_MODEL = own_model("doe")
STAG_MODEL = own_model("stag")
GOAT_MODEL = own_model("goat")
DOG_MODEL = own_model("sammy", BEAST_JOINTS)                 # Sammy, the camp's dog
BOAR_MODEL = own_model("boar")
SOW_MODEL = own_model("sow")
HORSE_MODELS = dict(horse_bay=own_model("horse_bay"), horse_grey=own_model("horse_grey"))     # the farm's horses
SQUIRREL_MODEL = own_model("squirrel", ("body", "head", "front", "hind", "tail0", "tail1", "tail2"),
                           ("body", "head", "hind", "tail1"))
# the rabbit's body from a model file: the file's one hop plays once for every hop the rabbit makes
RABBIT_MODEL = dict(
    file="models/rabbit.glb",   # made in Blender by tools/models/rabbit.py (joints named as the game looks for them)
    name="rabbit_glb", mode="hop", length=0.42,
    map=dict(body="Root_M", head="Neck_M", ear_l="Ear_L", ear_r="Ear_R"),
    ground_only=("body", "head"),                       # in a hop the clip moves those itself
    pins=("Root_M", "Spine2", "Chest", "Head_M", "backHip_R", "backHip_L"),
)

# tools from model files (game/fileitems.py): turned and scaled into the frame of the tool built from code.
# file=None (or leave the item out): the tool built from code.
ITEM_MODELS = dict(
    # (the axe now comes from models/axe_ranger.glb, made in Blender: see items.build_axe. A tool from another
    # file would be named here, e.g. axe=dict(file="models/x.glb", length=0.66, foot=-0.16).)
)

# ====================================================================== diving
BREATH = dict(
    seconds=28.0,               # how long the ranger can hold his breath
    recover=6.0,                # seconds at the surface to fill the lungs again
    drown=9.0,                  # health lost per second with no air left
)

# ====================================================================== fishing
FISHING = dict(
    cast=(4.0, 15.0),           # the float lands this far away (looking down .. looking up)
    wait=dict(worm=(4.0, 10.0), crumbs=(8.0, 20.0)),    # seconds until a fish comes
    chance=dict(worm=0.70, crumbs=0.40),                # how often it takes the hook (else it eats the bait)
    slip=dict(worm=0.10, crumbs=0.15),                  # how often a hooked fish still gets off while it is pulled in
    strike=1.4,                 # seconds to pull once the float went under
    crumbs_per_bread=4,
    fish=16,                    # how many fish swim in the lake
    river_fish=10,              # and in the great river beyond the far meadow
)

# ====================================================================== things that grow again
# plants that were gathered, branches that were picked up and worms that were dug out come back
# after this many seconds, once the ranger is at least `far` metres away
REGROW = dict(seconds=480.0, far=35.0,
              items=("yarrow", "dandelion", "thistle", "wild_garlic", "mushroom", "herb", "wood", "worm", "carrot",
                     "acorn", "walnut", "feather", "honey", "porcini", "chanterelle", "fly_amanita", "hemp", "duckweed",
                     "moonshine", "charcoal", "sulfur", "potassium", "cattail_root", "stone", "bog_myrtle", "sundew"),
              apples=True)          # the apples of the apple trees grow again too (not the ones lying elsewhere)

# ====================================================================== blue moonshine
# a few single flowers beside the mountain trails, high up (at least `above` metres); they glow when the
# moon is up, seen from as far as `glow_far` metres, and come back like the other plants
MOONSHINE = dict(count=7, above=22.0, spacing=16.0, glow_far=45.0)

# ====================================================================== walnut trees
# tall old walnut trees: two by the camp, the others at the edges of the meadow and the wood; under each
# lie `piles` handfuls of walnuts (each of `nuts` walnuts) to gather; green nuts hang high in the crown
WALNUT_TREES = dict(count=5, piles=(2, 4), nuts=(2, 4))

# ====================================================================== apple trees
# a few old apple trees by the camp and in the meadow; each bears `hang` apples within reach and
# has `fallen` lying in the grass under it
APPLE_TREES = dict(count=7, hang=(3, 5), fallen=(1, 2))

# For looking at the new plants: a row of each of them close to the camp (and a mat of duckweed on
# the nearest shallow water, and one blue moonshine). Set to False to take them out again.
SHOWCASE = True

# ====================================================================== pine resin
# Lumps of resin sit on the trunks of some pines. Each such pine bears one from time to time:
# after one was taken (or at the start of a game) the next comes after `wait` seconds (a random time
# between the two numbers), and not while the ranger stands within `far` metres.
RESIN = dict(trees=38, start=0.45, wait=(240.0, 900.0), far=25.0, reach=2.6)

# ====================================================================== trade
# what a trader asks for a thing = its value * sell (rounded up), unless his list names a price;
# what he pays for goods (pelts, hides, ...) = value * buy_goods, for anything else value * buy_other
TRADE = dict(sell=1.5, buy_goods=1.0, buy_other=0.5)
# wares at the start of a game: (item, how many, price each)
TRADERS = dict(
    garrick=dict(title="Garrick's wares",
                 stock=(("arrow", 40, 1), ("flare", 3, 6), ("roast_meat", 5, 5), ("armor", 1, 60), ("plate_jerkin", 1, 140),
                        ("iron_helm", 1, 70), ("greave_boots", 1, 60),
                        ("plate_armour", 1, 260), ("chain_jerkin", 1, 190), ("heavy_trousers", 1, 40),
                        ("plated_trousers", 1, 95), ("launcher", 1, 120), ("pick", 1, 24), ("hammer", 1, 14), ("blanket", 1, 20),
                        ("pot", 1, 25), ("rod", 1, 15), ("potato", 10, 2), ("oat", 8, 2), ("carrot", 8, 2),
                        ("black_powder", 10, 5), ("bullet", 10, 3), ("whetstone", 1, 12), ("shield_buckler", 1, 35), ("shield_round", 1, 55),
                        ("shield_kite", 1, 85), ("boots", 1, 30), ("cloak", 1, 28), ("feather", 12, 1), ("wire", 6, 3),
                        ("sulfur", 6, 9), ("potassium", 8, 8), ("iron_tip", 12, 4), ("oil", 8, 4),
                        ("bottle_empty", 4, 2), ("wine", 3, 9), ("ale_bottle", 4, 5), ("ale_mug", 3, 4))),
    mira=dict(title="Mira's basket",
              stock=(("potion", 3, 12), ("herb", 6, 4), ("yarrow", 4, 3), ("cloth", 8, 3), ("bandage", 1, 10),
                     ("antidote", 1, 14), ("herb_bag", 1, 30), ("honey", 3, 6))),
    selene=dict(title="Selene's potions",
                stock=(("potion", 4, 14), ("antidote", 2, 16), ("rose_tea", 3, 9), ("acorn_brew", 2, 9),
                       ("moon_ward", 1, 55), ("moon_draught", 1, 75)),
                # (what she has to sell, and brews again, once the ranger has brought her the swamp's herbs)
                later=(("bog_salve", 2, 24), ("fen_draught", 1, 60))),
)
# Selene's spells and her cauldron: silver for her mending (all health, no poison, no bleeding) and for a hex
# on the ranger's weapons (blows this much harder, for so many seconds); how long she casts; what is sold
# she brews again, one potion every so many hours of the game's day
SELENE = dict(heal_price=12, hex_price=18, hex=(1.4, 300.0), cast=2.2, brew_hours=3.0)
# What she asks the ranger to bring her from the swamp (the user's wish, 2026-12-12), and what she gives for
# it: silver, and one of each of the two potions she then brews of them (and sells, see TRADERS: later).
# Afterwards she brews them for him from what he brings: (what goes in, silver for her work).
SELENE_HERBS = dict(want=(("bog_myrtle", 3), ("sundew", 2), ("fen_fire", 1)), coins=35,
                    gifts=(("bog_salve", 1), ("fen_draught", 1)),
                    brew=(("bog_salve", (("bog_myrtle", 2),), 4), ("fen_draught", (("sundew", 1), ("fen_fire", 1)), 8)))
# what lies in the tower's chest
CHEST = (("arrow", 16), ("coin", 34), ("bread", 2), ("potion", 1), ("amulet", 1), ("wire", 2), ("wine", 1),
         ("ale_bottle", 2), ("oil", 2))
# what lies in the ranger's own chest at the camp at the start
CAMP_CHEST = (("bomb", 3), ("bodkin", 10), ("fire_arrow", 5), ("rocket", 5), ("firebomb", 5), ("shield_round", 1),
              ("crossbow", 1), ("bolt", 20), ("musket", 1), ("black_powder", 20), ("bullet", 20),
              ("launcher", 1), ("pick", 1), ("hammer", 1),
              ("charcoal", 10), ("iron_bar", 5), ("iron_ore", 5))     # (for the forge: the user's wish)

# ====================================================================== Mira's day
# (hours of the day; the sun rises at 6 and sets at 20)
MIRA = dict(
    to_camp=18.0,               # the hour she is back at the camp (she leaves the lake early enough for that)
    sleep=20.0,                 # she goes into the tent
    wake=6.5,                   # she comes out again and sits by the fire
    to_lake=8.0,                # in the morning she leaves the camp for the lake
    walk=1.7,                   # m/s on the way
)
# Garrick's evening: he hangs the camp's pot over the fire and cooks, then sits down on the log next
# to Mira and eats; at `sleep` he goes into his tent, at `wake` he comes out again
GARRICK = dict(cook=18.5, eat=19.25, rest=20.5, sleep=22.0, wake=6.5)
# Oswin goes into his tent (the one he shares with Mira) at `sleep`; Lilly into hers at hers. Both men
# snore now and then while they sleep (every so many seconds; heard from so many metres)
OSWIN = dict(sleep=23.0, wake=6.5)
LILLY = dict(sleep=21.0, wake=6.5,
             fire=19.0,                                         # from then on she sits on her stump at the fire
             practice=((8.0, 9.5), (12.5, 14.0), (16.0, 17.5)),   # hours she shoots at the target; else the frame
             volley=3, pause=(3.0, 5.0),                        # arrows before she fetches them; seconds between
             draw=1.1, speed=46.0)                              # seconds to full draw; her arrows' speed, m/s
SNORE = dict(every=(6.0, 15.0), reach=16.0)
# A shooting contest with Lilly at the practice target: so many arrows each from the peg, which stands
# `distance` metres in front of the target; her arrows stray about `spread` metres from where she aims
# (the middle); the winner of the day gets `prize` silver from her (once a day). `range`: how near the
# peg he has to stand when he shoots for it to count.
CONTEST = dict(arrows=3, distance=18.0, spread=0.10, prize=10, range=2.0)
# Tanning (Lilly teaches it): up to `hides` hides at a time go into the tanning pit with `water` drinks of
# water and `acorns` acorns; after `hours` (of the game's day) the leather can be taken out: so many
# pieces from each kind of hide.
TANNING = dict(hides=3, water=5, acorns=5, hours=48.0,
               leather=dict(pelt=1, fox_pelt=2, goat_hide=3, wolf_pelt=3, lion_pelt=4, warg_pelt=5, hide=5, bear_hide=10))
# the stranger on the lookout: from `fire` on he sits by his fire with his pipe and sings now and then
# (every so many seconds), at `sleep` he lies down on his bed, at `wake` he is up again
STRANGER = dict(fire=19.5, sleep=23.0, wake=6.0, song=(15.0, 24.0))

# ====================================================================== plants and berries
BERRIES = dict(handful=(3, 5), regrow_seconds=300.0)    # berries from one bush, and when it bears again
ROSES = dict(handful=(2, 4), regrow_seconds=360.0)      # rose hips from one wild rose bush
# wild bees live in a few old oaks. Taking their honey with bare hands costs `sting` points of
# health, unless pipe smoke hangs about the ranger (see PIPE): then they are calm.
# (without smoke the bees drive him off at first: only the second or third try gets the honey)
BEES = dict(nests=4, honey=(1, 2), sting=7.0, tries=(2, 3))

# ====================================================================== water
WATER = dict(
    bottle_drinks=6,            # drinks in a full bottle
    drink=40.0,                 # points of thirst one drink takes away (of 100)
    minutes=18.0,               # a ranger at rest goes from quenched to parched in this time
    sprint_factor=2.5,          # running makes thirsty faster
    thirsty_below=25.0,         # below this stamina comes back more slowly
    thirsty_stamina=0.6,        # ... at this part of the usual pace
    parched_stamina=0.3,        # with no water left
    parched_harm=0.25,          # health lost per second with no water left
    parched_floor=15.0,         # ... but thirst alone does not kill: it stops here
)

# ====================================================================== what the ranger sets out with
START_WORN = ("bycocket",)          # and what he wears from the start (it comes with him, out of the pack)
START_PACK = (("knife", 1), ("axe", 1), ("bow", 1), ("monocular", 1), ("arrow", 14), ("apple", 2), ("bread", 1), ("bottle", 1),
              ("firestriker", 1), ("flare", 1), ("pipe", 1))

# items that were renamed: a saved game that still knows them by the old name gets the new one
RENAMED = {"blowball": "dandelion"}
