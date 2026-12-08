"""The Esc menu (New, Save, Load, Settings, Exit) and the talk box."""
from direct.gui import DirectGuiGlobals as DGG
from direct.gui.DirectGui import DirectButton, DirectFrame, DirectScrolledFrame, DirectSlider
from panda3d.core import PGButton, TransparencyAttrib

from . import config as cfg
from . import savegame
from . import voices
from .sky import clock_text, time_name
from .ui import GOLD, GREY, PARCH, PARCH_DIM

PAGES = ("Game", "Graphics", "Sound", "Keys")


def label_of(action):
    """The name of an action as the key settings show it."""
    for a, label, _key in cfg.ACTIONS:
        if a == action:
            return label
    return action


class Menu:
    def __init__(self, game):
        self.game = game
        th = game.theme
        self.dim = DirectFrame(parent=game.render2d, frameColor=(0.02, 0.03, 0.02, 0.50), frameSize=(-1, 1, -1, 1))
        self.dim.setTransparency(TransparencyAttrib.MAlpha)
        self.root = game.aspect2d.attachNewNode("menu")
        self.title = th.label(self.root, "Ranger", (0.0, 0.60), 0.30, GOLD, "center", title=True)
        self.sub = th.label(self.root, "", (0.0, 0.47), 0.055, PARCH_DIM, "center")
        self.version = th.label(game.a2dBottomRight, "version " + cfg.VERSION, (-0.04, 0.03), 0.032, GREY, "right")
        self.screens = {}
        self.current = None
        self.came_from = "main"
        self.is_open = False
        self.slot_mode = "load"
        self.page = "Game"
        self.binding = None                 # the action that waits for its new key
        self.note = ""
        self._confirm_yes = None
        self._build_main()
        self._build_slots()
        self._build_settings()
        self._build_confirm()
        self._build_dead()
        # While a key is being chosen this plate lies over the whole screen and keeps the click away
        # from the buttons below. A mouse button pressed on a plate never arrives as a key event, so
        # the plate reports the mouse buttons itself.
        self.shield = DirectButton(parent=game.aspect2d, frameColor=(0, 0, 0, 0.60), frameSize=(-6, 6, -3, 3),
                                   relief=DGG.FLAT, pressEffect=0, rolloverSound=None, clickSound=None)
        self.shield.setTransparency(TransparencyAttrib.MAlpha)
        self.shield.setBin("gui-popup", 60)
        th.panel(self.shield, (-0.80, 0.80, -0.27, 0.27))
        self.shield_text = th.label(self.shield, "", (0.0, 0.135), 0.060, PARCH, "center")
        self.shield_key = th.label(self.shield, "", (0.0, -0.025), 0.085, GOLD, "center")
        self.shield_hint = th.label(self.shield, "Esc keeps the old one", (0.0, -0.185), 0.042, PARCH_DIM, "center")
        for name in cfg.MOUSE_KEYS:
            self.shield.bind(PGButton.getPressPrefix() + name + "-", self._shield_press, [name])
        self.shield.hide()
        self.close()

    # ------------------------------------------------------------------ screens
    def _screen(self, name):
        node = self.root.attachNewNode(name)
        node.hide()
        self.screens[name] = node
        return node

    def _build_main(self):
        th = self.game.theme
        s = self._screen("main")
        g = self.game
        self.b_continue = th.button(s, "Continue", (0, 0.27), g.resume)
        self.b_new = th.button(s, "New", (0, 0.14), self._new)
        self.b_save = th.button(s, "Save", (0, 0.01), self._open_slots, extra=["save"])
        self.b_load = th.button(s, "Load", (0, -0.12), self._open_slots, extra=["load"])
        self.b_settings = th.button(s, "Settings", (0, -0.25), self.show, extra=["settings"])
        self.b_exit = th.button(s, "Exit", (0, -0.38), self._exit)
        self.hint = th.label(s, "", (0, -0.56), 0.038, PARCH_DIM, "center")

    def _build_slots(self):
        th = self.game.theme
        s = self._screen("slots")
        self.slot_buttons = []
        for i, slot in enumerate(savegame.ALL_SLOTS):
            b = th.button(s, "", (0, 0.30 - i * 0.115), self._slot, width=1.55, scale=0.046, extra=[slot])
            self.slot_buttons.append((slot, b))
        th.button(s, "Back", (0, -0.47), self.back, width=0.5)

    def _build_settings(self):
        th = self.game.theme
        s = self._screen("settings")
        st = self.game.settings
        self.rows = {}
        self.tabs = {}
        self.pages = {}
        for i, name in enumerate(PAGES):
            x = (i - (len(PAGES) - 1) / 2.0) * 0.44
            self.tabs[name] = th.button(s, name, (x, 0.355), self._show_page, width=0.42, scale=0.046, extra=[name])
            self.pages[name] = s.attachNewNode("page_" + name)
        step = 0.096
        ypos = {}

        def row(page, text):
            y = ypos.get(page, 0.225)
            ypos[page] = y - step
            th.label(self.pages[page], text, (-0.72, y - 0.015), 0.046, PARCH)
            return y

        def slider(page, key, text, lo, hi, fmt, scale=1.0):
            y = row(page, text)
            val = th.label(self.pages[page], "", (0.72, y - 0.015), 0.044, PARCH_DIM, "right")
            sl = DirectSlider(parent=self.pages[page], range=(lo, hi), value=st[key], pageSize=(hi - lo) / 20.0,
                              scale=0.30, pos=(0.24, 0, y), command=self._slide, extraArgs=[key],
                              frameColor=(0.12, 0.10, 0.08, 0.95), thumb_frameColor=GOLD,
                              thumb_frameSize=(-0.045, 0.045, -0.085, 0.085), thumb_relief=DGG.FLAT, relief=DGG.FLAT,
                              frameSize=(-1.0, 1.0, -0.035, 0.035))
            self.rows[key] = ("slider", sl, val, fmt, scale)

        def choice(page, key, text, note=""):
            y = row(page, text)
            b = th.button(self.pages[page], "", (0.40, y), self._toggle, width=0.64, scale=0.044, extra=[key])
            self.rows[key] = ("choice", b, note)

        slider("Game", "mouse_sensitivity", "Mouse sensitivity", 0.2, 3.0, "%.2f")
        choice("Game", "invert_y", "Invert mouse up / down")
        slider("Game", "fov", "Field of view", 60.0, 100.0, "%.0f")
        choice("Game", "day_length", "A whole day lasts")
        choice("Game", "show_fps", "Show frame rate")
        choice("Graphics", "shadows", "Shadows")
        choice("Graphics", "grass", "Grass")
        choice("Graphics", "reflections", "Reflections on the lake")
        choice("Graphics", "antialias", "Anti-aliasing", " (after restart)")
        choice("Graphics", "fullscreen", "Full screen")
        choice("Graphics", "vsync", "Vertical sync", " (after restart)")
        slider("Sound", "volume", "Sounds", 0.0, 1.0, "%d %%", 100.0)
        slider("Sound", "ambience", "Forest, wind and water", 0.0, 1.0, "%d %%", 100.0)
        slider("Sound", "voices", "Voices", 0.0, 1.0, "%d %%", 100.0)
        slider("Sound", "music", "Music", 0.0, 1.0, "%d %%", 100.0)

        # the key page: two columns of actions
        kp = self.pages["Keys"]
        self.key_buttons = {}
        half = (len(cfg.ACTIONS) + 1) // 2
        for i, (action, label, _default) in enumerate(cfg.ACTIONS):
            col = i // half
            y = 0.250 - (i % half) * 0.0485
            x = -1.02 + col * 1.06
            th.label(kp, label, (x, y - 0.012), 0.035, PARCH)
            b = th.button(kp, "", (x + 0.76, y), self._bind, width=0.40, scale=0.033, extra=[action], height=0.043)
            self.key_buttons[action] = b
        self.reset_button = th.button(kp, "Reset the keys", (0.0, -0.505), self._reset_keys, width=0.52, scale=0.040,
                                      height=0.064)
        self.b_back = th.button(s, "Back", (0, -0.62), self.back, width=0.5)

    def _build_confirm(self):
        th = self.game.theme
        s = self._screen("confirm")
        self.confirm_text = th.label(s, "", (0, 0.12), 0.055, PARCH, "center", wrap=24)
        th.button(s, "Yes", (-0.22, -0.12), self._yes, width=0.36)
        th.button(s, "No", (0.22, -0.12), self.back, width=0.36)

    def _start(self):
        self.game.new_game("man")               # (the ranger is a man: no choice, the user's wish)

    def _build_dead(self):
        th = self.game.theme
        s = self._screen("dead")
        self.b_dead_load = th.button(s, "Load last save", (0, 0.10), self._load_newest)
        th.button(s, "New", (0, -0.03), self._start)
        th.button(s, "Load", (0, -0.16), self._open_slots, extra=["load"])
        th.button(s, "Exit", (0, -0.29), self.game.quit)

    # ------------------------------------------------------------------ navigation
    def open(self, screen="main"):
        self.is_open = True
        self.dim.show()
        self.root.show()
        self.version.show()
        self.show(screen)

    def close(self):
        self._end_binding()
        self.is_open = False
        self.dim.hide()
        self.root.hide()
        self.version.hide()
        self.current = None

    def show(self, screen):
        if screen in ("main", "dead"):
            self.came_from = screen
        for name, node in self.screens.items():
            if name == screen:
                node.show()
            else:
                node.hide()
        self.current = screen
        self.note = ""
        self.refresh()

    def back(self):
        """Esc: one level up, or back into the game."""
        g = self.game
        if self.current in ("slots", "settings", "confirm"):
            if self.current == "settings":
                g.settings.save()
            self.show(self.came_from)
        elif self.current == "main":
            if g.in_game and g.player.alive:
                g.resume()

    def refresh(self):
        g = self.game
        th = g.theme
        cur = self.current
        playing = g.in_game and g.player is not None and g.player.alive
        if cur == "main":
            self.title.setText("Ranger")
            self.title["fg"] = GOLD
            if playing:
                hour = g.world.sky.hour
                self.sub.setText("Paused      %s, %s" % (time_name(hour).lower(), clock_text(hour)))
            else:
                self.sub.setText("A ranger's tale of forest, lake and tower")
            th.set_enabled(self.b_continue, playing)
            th.set_enabled(self.b_save, playing)
            if playing:
                self.b_continue.show()
            else:
                self.b_continue.hide()
            self.hint.setText("Esc returns to the game" if playing else "")
        elif cur == "slots":
            self.sub.setText("Save the game" if self.slot_mode == "save" else "Load a saved game")
            for slot, b in self.slot_buttons:
                inf = savegame.info(slot)
                name = savegame.SLOT_NAMES[slot]
                b["text"] = "%s      %s" % (name, inf if inf else "empty")
                th.set_enabled(b, self.slot_mode == "save" or inf is not None)
        elif cur == "settings":
            self._refresh_settings()
        elif cur == "confirm":
            self.sub.setText("")
        elif cur == "dead":
            self.title.setText("You have fallen")
            self.title["fg"] = (0.80, 0.22, 0.16, 1.0)
            self.sub.setText("The forest keeps what it takes.")
            th.set_enabled(self.b_dead_load, savegame.newest() is not None)

    # ------------------------------------------------------------------ actions
    def confirm(self, text, yes):
        self.confirm_text.setText(text)
        self._confirm_yes = yes
        self.show("confirm")

    def _yes(self):
        fn = self._confirm_yes
        self._confirm_yes = None
        if fn is not None:
            fn()

    def _new(self):
        g = self.game
        if g.in_game and g.player.alive:
            self.confirm("Start a new game? Progress that is not saved will be lost.", self._start)
        else:
            self._start()

    def _exit(self):
        g = self.game
        if g.in_game and g.player.alive:
            self.confirm("Leave the game? Progress that is not saved will be lost.", g.quit)
        else:
            g.quit()

    def _open_slots(self, mode):
        self.slot_mode = mode
        self.show("slots")

    def _slot(self, slot):
        g = self.game
        if self.slot_mode == "save":
            def do():
                g.save_game(slot)
                self.show("slots")
            if savegame.info(slot) is not None:
                self.confirm("Overwrite %s?" % savegame.SLOT_NAMES[slot].lower(), do)
            else:
                do()
        else:
            def load():
                g.load_game(slot)
            if g.in_game and g.player.alive:
                self.confirm("Load this game? Progress that is not saved will be lost.", load)
            else:
                load()

    def _load_newest(self):
        slot = savegame.newest()
        if slot is not None:
            self.game.load_game(slot)

    # ------------------------------------------------------------------ settings
    def _show_page(self, name):
        self.page = name
        self.note = ""
        self._refresh_settings()

    def _choice_text(self, key):
        v = self.game.settings[key]
        if key == "shadows":
            return cfg.SHADOW_NAMES[v]
        if key == "grass":
            return cfg.GRASS_NAMES[v]
        if key == "antialias":
            return "Off" if v < 2 else "%d x" % v
        if key == "day_length":
            return "Time stands still" if v <= 0 else "%d minutes" % v
        return "On" if v else "Off"

    def _refresh_settings(self):
        st = self.game.settings
        self.sub.setText(self.note or "Settings")
        for name, node in self.pages.items():
            if name == self.page:
                node.show()
            else:
                node.hide()
            self.tabs[name]["text_fg"] = GOLD if name == self.page else PARCH
        for key, row in self.rows.items():
            if row[0] == "slider":
                _, sl, val, fmt, scale = row
                if abs(sl["value"] - st[key]) > 1e-4:
                    sl["value"] = st[key]
                val.setText(fmt % (st[key] * scale))
            else:
                _, b, note = row
                b["text"] = self._choice_text(key) + note
        for action, b in self.key_buttons.items():
            b["text"] = cfg.key_label(st["keys"][action])

    def _slide(self, key):
        row = self.rows.get(key)
        if row is None:
            return
        _, sl, val, fmt, scale = row
        v = float(sl["value"])
        g = self.game
        st = g.settings
        v = round(v) if key == "fov" else round(v, 2)
        moved = abs(st[key] - v) > 1e-6          # the slider also reports when it is merely set up
        st[key] = v
        val.setText(fmt % (v * scale))
        if key == "fov":
            g.gfx.set_fov(fov=v)
        elif moved and key in ("volume", "ambience") and getattr(g, "sound", None) is not None:
            g.sound.apply_volume(key)

    def _toggle(self, key):
        g = self.game
        st = g.settings
        if key == "shadows":
            st[key] = (st[key] + 1) % len(cfg.SHADOW_NAMES)
            g.gfx.apply_shadow_setting()
        elif key == "grass":
            st[key] = (st[key] + 1) % len(cfg.GRASS_NAMES)
            g.world.vegetation.apply_grass_setting()
        elif key == "antialias":
            steps = cfg.ANTIALIAS_STEPS
            st[key] = steps[(steps.index(st[key]) + 1) % len(steps)] if st[key] in steps else 4
        elif key == "day_length":
            steps = cfg.DAY_LENGTHS
            st[key] = steps[(steps.index(st[key]) + 1) % len(steps)] if st[key] in steps else 24
        elif key == "fullscreen":
            st[key] = not st[key]
            g.apply_fullscreen()
        elif key == "reflections":
            st[key] = not st[key]
            g.world.reflection.apply_setting()
        else:
            st[key] = not st[key]
        st.save()
        self._refresh_settings()

    # ------------------------------------------------------------------ keys
    def _bind(self, action):
        """Wait for the next key or mouse button and give it to this action."""
        self.binding = action
        self.shield.show()
        self.shield_text.setText("Press the key or mouse button for")
        self.shield_key.setText(label_of(action))
        self.shield_hint.show()
        self.game.capture_key = self._captured

    def _end_binding(self):
        self.binding = None
        self.game.capture_key = None
        self.shield.hide()

    def _shield_press(self, name, _param=None):
        """A mouse button went down on the plate: that button is the new key."""
        if self.binding is not None:
            self.game.capture_key = None
            self._captured(name)

    def _captured(self, key):
        g = self.game
        action = self.binding
        if action is None:
            return
        self.note = ""
        if key == "escape":
            pass
        elif key in cfg.RESERVED_KEYS:
            self.note = "%s already has a fixed job." % cfg.key_label(key)
        else:
            keys = g.settings["keys"]
            old = keys[action]
            for other, k in keys.items():
                if k == key and other != action:
                    keys[other] = old           # the two actions trade keys
                    self.note = "%s now has %s." % (label_of(other), cfg.key_label(old))
            keys[action] = key
            g.settings.save()
            g.rebuild_keymap()
        self.binding = None
        done = key != "escape" and key not in cfg.RESERVED_KEYS
        self.shield_text.setText(label_of(action) if done else "")
        self.shield_key.setText(cfg.key_label(key) if done else "")
        self.shield_hint.hide()
        # the plate stays for a moment so the same click does not press a button under it
        g.taskMgr.remove("menu_shield")
        g.taskMgr.doMethodLater(0.25, self._drop_shield, "menu_shield")
        if self.current == "settings":
            self._refresh_settings()

    def _drop_shield(self, task):
        if self.binding is None:
            self.shield.hide()
        return task.done

    def _reset_keys(self):
        g = self.game
        g.settings["keys"] = dict(cfg.DEFAULT_KEYS)
        g.settings.save()
        g.rebuild_keymap()
        self.note = "The keys are back to their first setting."
        self._refresh_settings()


DIALOGUE_ANSWERS = 8          # at most so many answers are shown (the last always the way out)
DIALOGUE_STEP = 0.068         # from one answer to the next
DIALOGUE_TEXT = 0.046         # the size of the words


class DialogueBox:
    """Talking to friendly folk: their words and the answers. There is always a way out ("Farewell."); the
    answers stand at the bottom, the words above them, in a frame that scrolls when they are too long for it
    (the mouse wheel, or the bar at its right)."""

    def __init__(self, game):
        self.game = game
        th = game.theme
        self.root = game.a2dBottomCenter.attachNewNode("dialogue")
        self.panel = None
        self.name = th.label(self.root, "", (-0.98, 0.655), 0.060, GOLD)
        bar = dict(frameColor=(0.24, 0.19, 0.12, 0.9), relief=DGG.FLAT)
        thumb = dict(frameColor=((0.40, 0.30, 0.16, 1.0), (0.55, 0.42, 0.22, 1.0), (0.48, 0.36, 0.19, 1.0),
                                 (0.30, 0.25, 0.20, 1.0)), relief=DGG.FLAT)
        self.scroll = DirectScrolledFrame(parent=self.root, frameColor=(0, 0, 0, 0), frameSize=(-1.0, 1.02, -0.3, 0.0),
                                          canvasSize=(-1.0, 0.98, -0.3, 0.0), scrollBarWidth=0.032,
                                          manageScrollBars=True, autoHideScrollBars=True,
                                          verticalScroll_frameColor=bar["frameColor"],
                                          verticalScroll_relief=DGG.FLAT,
                                          verticalScroll_thumb_frameColor=thumb["frameColor"],
                                          verticalScroll_thumb_relief=DGG.FLAT,
                                          verticalScroll_incButton_frameColor=thumb["frameColor"],
                                          verticalScroll_incButton_relief=DGG.FLAT,
                                          verticalScroll_decButton_frameColor=thumb["frameColor"],
                                          verticalScroll_decButton_relief=DGG.FLAT,
                                          horizontalScroll_frameColor=(0, 0, 0, 0))
        self.text = th.label(self.scroll.getCanvas(), "", (-0.98, -DIALOGUE_TEXT * 0.95), DIALOGUE_TEXT, PARCH, wrap=41)
        self.buttons = []
        for i in range(DIALOGUE_ANSWERS):
            b = th.button(self.root, "", (0.0, 0.34 - i * DIALOGUE_STEP), self.choose, width=1.96, scale=0.040,
                          extra=[i], height=0.060)
            self.buttons.append(b)
        self.options = []
        self.npc = None
        self.is_open = False
        self.root.hide()

    def start(self, npc):
        self.npc = npc
        npc.talking = True
        npc.talk_t = 0.0
        self.is_open = True
        self.root.show()
        self._show(npc.dialogue(self.game))

    @staticmethod
    def answers(options):
        """The answers to show: always with a way out, and never so many that it is cut off."""
        options = list(options)
        if not any(act is None for _text, act in options):
            options.append(("Farewell.", None))
        if len(options) > DIALOGUE_ANSWERS:
            out = [o for o in options if o[1] is None][-1]
            options = [o for o in options if o is not out][:DIALOGUE_ANSWERS - 1] + [out]
        return options

    def _show(self, node):
        text, options = node
        self.name.setText(self.npc.name)
        self.text.setText(text)
        self.speak(text)
        self.options = self.answers(options)
        n = len(self.options)
        for i, b in enumerate(self.buttons):
            if i < n:
                b["text"] = "%d.  %s" % (i + 1, self.options[i][0])
                b.setZ(0.07 + 0.036 + (n - 1 - i) * DIALOGUE_STEP)
                b.show()
            else:
                b.hide()
        # the panel: tall enough for the answers and at least a few lines of words above them
        answers_top = 0.07 + 0.036 + (n - 1) * DIALOGUE_STEP + 0.034
        top = max(0.74, answers_top + 0.30)
        if self.panel is not None:
            self.panel.removeNode()
        self.panel = self.game.theme.panel(self.root, (-1.05, 1.05, 0.06, top))
        self.panel.reparentTo(self.root, -1)
        self.name.setPos(-0.98, top - 0.085)
        # the words: from under the name down to just above the answers, scrolling when they do not fit
        t_top, t_bottom = top - 0.120, answers_top + 0.020
        rows = max(1, self.text.textNode.getNumRows())
        need = rows * DIALOGUE_TEXT * self.text.textNode.getLineHeight() + DIALOGUE_TEXT * 0.5
        self.scroll.setPos(0.0, 0.0, t_top)
        self.scroll["frameSize"] = (-1.0, 1.02, -(t_top - t_bottom), 0.0)
        self.scroll["canvasSize"] = (-1.0, 0.98, -max(need, t_top - t_bottom), 0.0)
        self.scroll.verticalScroll.setValue(0.0)

    def scroll_text(self, step):
        """The mouse wheel: the words up or down."""
        bar = self.scroll.verticalScroll
        if not bar.isHidden():
            bar.setValue(min(1.0, max(0.0, bar.getValue() + step)))

    def choose(self, index, by_key=False):
        if not self.is_open or index >= len(self.options):
            return
        if by_key:                          # a click on an answer has made its sound already
            self.game.sound.play("ui_click")
        action = self.options[index][1]
        if action is None:
            self.close()
            return
        nxt = action()
        if nxt is None:
            self.close()
        else:
            self._show(nxt)

    def speak(self, text):
        """If these words are one of the spoken lines (voices.py), the one talking says them aloud;
        whatever he said before stops."""
        snd = self.game.sound
        who = getattr(self.npc, "id", None)
        if self.npc is not None:
            # (the face moves with the words for as long as they take to say: by the voice, when it is heard)
            self.npc.say_until = self.game.clock + 0.4 + len(voices.spoken(text).split()) / 2.6
        key = voices.key_for(who, voices.spoken(text))
        if key is None or not hasattr(self.npc, "eye"):
            snd.hush()
        else:
            snd.say(who, key, self.npc.eye())

    def hide(self):
        if self.npc is not None:
            self.npc.talking = False
            self.npc = None
            self.game.sound.hush()
        self.is_open = False
        self.root.hide()

    def close(self):
        self.hide()
        self.game.end_dialogue()
