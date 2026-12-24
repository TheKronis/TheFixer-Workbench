# Workbench helpers - the things almost every mod needs, so modders don't have
# to write screens or wrap game functions for them:
#
#   workbench.on_minute(fn) / on_hour(fn) / on_day(fn)   time passing
#   workbench.action_button(...)                         a button in the action bar
#   workbench.diary_stat(...)                            a line on the diary's stats page
#   workbench.hud_stat(...)                              a stat in the top bar
#   workbench.perk_cheat(...)                            a row in the perk cheat menu
#   workbench.on_location_enter(fn) / on_location_leave(fn)
#   workbench.setting(...)                               an option in the Mods screen
#   workbench.dump_screen(name) / find_line(text) / find_menu(text) / list_anchors()
#                                                        developer tools (use them in the
#                                                        Shift+O console)

init -1000 python in workbench:

    # ------------------------------------------------------------------ time

    _time_fns = {"minute": [], "hour": [], "day": []}

    def on_minute(fn):
        """fn(minutes) runs every time game time passes. `minutes` is how much:
        a 4-hour wait is one call with minutes=240."""
        _time_fns["minute"].append((_caller_mod(), fn))

    def on_hour(fn):
        """fn(hour) runs once for every hour that passes (hour is 0-23), also
        when the player waits or sleeps through several hours at once."""
        _time_fns["hour"].append((_caller_mod(), fn))

    def on_day(fn):
        """fn(day) runs once for every new day, also when several days are
        skipped at once."""
        _time_fns["day"].append((_caller_mod(), fn))

    MAX_CATCHUP = 24 * 14       # never replay more than two weeks of hours in one go

    def _run_time(kind, *args):
        for m, fn in _time_fns[kind]:
            _safe(m, fn, *args)

    def _time_passed(clock, minutes):
        """Called after the game's clock has moved forward by `minutes`."""
        if _time_fns["minute"]:
            _run_time("minute", minutes)
        if minutes <= 0 or not (_time_fns["hour"] or _time_fns["day"]):
            return
        try:
            per_hour = clock._hourlength
            per_day = clock._hourlength * clock._hours
            after = clock._minutes
        except AttributeError:
            return
        before = after - minutes
        first_hour, last_hour = before // per_hour + 1, after // per_hour
        if _time_fns["hour"]:
            hours = range(first_hour, last_hour + 1)[-MAX_CATCHUP:]
            for h in hours:
                _run_time("hour", h % clock._hours)
        if _time_fns["day"]:
            for d in range(before // per_day + 1, after // per_day + 1)[-MAX_CATCHUP:]:
                _run_time("day", d + 1)      # the game counts days from 1

    def _install_time_hooks():
        """Called from the final pass. One wrap on the game's clock covers
        minutes, hours and days, whichever way time moves (waiting, sleeping,
        skipping days). Only installed if a mod asked for it."""
        if not any(_time_fns.values()):
            return
        core = mods.get(CORE_ID)
        def _minute(original, self, minutes, *a, **k):
            rv = original(self, minutes, *a, **k)
            _time_passed(self, minutes)
            return rv
        _pending.append(("wrap", core, ("workbench", 0), ("Time.minute_trigger", _minute)))
        names = {"minute": u"every time time passes", "hour": u"every hour", "day": u"every day"}
        for kind, fns in _time_fns.items():
            for m, fn in fns:
                if m is not None and not m.core:
                    m.hooks.append(u"runs code %s" % names[kind])

    # ------------------------------------------------------------------ action bar buttons

    _buttons = []

    class _Button(object):
        """Returned by action_button. Call .drawer_add(...) to give your button
        a drawer of extra buttons, opened with the game's little arrow tab."""

        def drawer_add(self, icon, tooltip, action, show=None, enabled=None):
            b = _make_button(self.mod, icon, tooltip, action, show, enabled)
            self.items.append(b)
            return b

    def _make_button(mod, icon, tooltip, action, show, enabled):
        b = _Button()
        b.mod = mod
        b.icon = _resolve_path(mod, icon)
        b.tooltip = tooltip
        b.action = _as_action(action)
        b.show = show
        b.enabled = enabled
        b.items = []
        b.group = "action"      # "action": the action bar; "talk": with the game's talk buttons
        return b

    def _as_action(action):
        if action is None:
            return None
        if isinstance(action, basestring):
            return store.Jump(action)
        if isinstance(action, (list, tuple)):
            return list(action)
        if isinstance(action, renpy.ui.Action) or isinstance(action, renpy.ui.BarValue):
            return action
        if callable(action):
            return store.Function(action)
        return action

    def _resolve_path(mod, path):
        if path is None:
            return None
        if mod is not None and not renpy.exports.loadable(path) and renpy.exports.loadable(mod.path + path):
            return mod.path + path
        return path

    def action_button(icon, tooltip, action, show=None, enabled=None):
        """A button in the game's action bar, in the game's own style.
        icon:    57x57 white-on-transparent image, path relative to your mod
                 folder ("images/icon.png") or an image name.
        tooltip: the text shown on hover.
        action:  a function to call, a label name to jump to, or a Ren'Py action.
        show:    optional function; the button only appears when it returns True.
        enabled: optional function; when it returns False the button is shown
                 dimmed and can't be clicked."""
        b = _make_button(_caller_mod(), icon, tooltip, action, show, enabled)
        _buttons.append(b)
        if b.mod is not None and not callable(tooltip):
            b.mod.hooks.append(u"adds the action button \"%s\"" % _u(tooltip))
        return b

    # -- tooltips: the game changed how it shows them --------------------------
    #
    # 0.3.6.04: show/hide the screen travel_but_text.
    # 0.3.6.57: the TravelTooltip action (it hides itself on unhover).
    # Use these and a mod's tooltips work on both.

    def tip_on(text, stat_image=None):
        """`hovered` action showing a tooltip like the game's buttons do."""
        TT = getattr(store, "TravelTooltip", None)
        if TT is not None:
            return TT(text=text, stat_image=stat_image or [])
        return store.Show("travel_but_text", text=text, stat_image=stat_image or False)

    def tip_off():
        """`unhovered` action for a tooltip from tip_on."""
        if getattr(store, "TravelTooltip", None) is not None:
            return store.NullAction()          # TravelTooltip hides itself
        return store.Hide("travel_but_text")

    def tip_clear():
        """Put first in a button's `action`: hides the tooltip when clicked."""
        TT = getattr(store, "TravelTooltip", None)
        if TT is not None:
            return [store.Function(TT.reset), store.Hide("travel_tooltip")]
        return store.Hide("travel_but_text")

    def tip(b):
        """A button's tooltip; it may be a function (e.g. "Talk to " + a name
        that changes)."""
        t = b.tooltip
        if callable(t):
            try:
                return _u(t())
            except Exception:
                return u""
        return t

    def _call_bool(mod, fn, default=True):
        if fn is None:
            return default
        try:
            return bool(fn())
        except Exception:
            warn(mod, u"A show/enabled check failed (see workbench_log.txt).")
            log(_u(traceback.format_exc()), mod)
            return False

    def visible_buttons(group="action"):
        return [b for b in _buttons if b.group == group and (b.mod is None or b.mod.enabled and _call_bool(b.mod, b.show))]

    # ------------------------------------------------------------------ drawers
    # Some of the game's action buttons have a drawer: a little arrow tab that
    # opens a column of extra buttons (wait -> smoke/drink, bed -> nap, and
    # every NPC's talk button). drawer_add puts mod buttons into those.

    _drawer_items = {}     # drawer screen name -> [_Button]
    _drawer_open = {}      # id of a mod button with its own drawer -> location name

    def _drawer_screen(drawer):
        return drawer if drawer.startswith("action_button_") else "action_button_" + drawer

    def drawer_add(drawer, icon, tooltip, action, show=None, enabled=None):
        """Add a button to one of the game's drawers.
        drawer: "loiter" (the hourglass), "bed", "mirror", "shower", "passout",
                "perversions", "scav", or an NPC's talk button: "npc_robin",
                "npc_dani", ... (any game screen called action_button_<name>
                that has a drawer). list_drawers() shows them all.
        The rest works like action_button."""
        mod = _caller_mod()
        screen = _drawer_screen(drawer)
        b = _make_button(mod, icon, tooltip, action, show, enabled)
        first = screen not in _drawer_items
        _drawer_items.setdefault(screen, []).append(b)
        if first:
            _register("drawer", (screen,))
        if mod is not None:
            mod.hooks.append(u"adds \"%s\" to the %s drawer" % (_u(tooltip), drawer))
        return b

    def visible_drawer_items(screen):
        return [b for b in _drawer_items.get(screen, []) if (b.mod is None or b.mod.enabled) and _call_bool(b.mod, b.show)]

    def drawer_count(screen):
        return len(visible_drawer_items(screen))

    def _find_drawer_block(ast):
        """The block holding the drawer's extra buttons: either
        `showif expand_button:` or `if action_<x>_var:`."""
        from renpy.sl2 import slast
        def walk(node):
            for child in getattr(node, "children", None) or []:
                if isinstance(child, (slast.SLShowIf, slast.SLIf)):
                    for cond, block in child.entries:
                        c = (cond or u"").strip()
                        if c == u"expand_button" or re.match(r"^action_\w+_var$", c):
                            return block
                found = walk(child)
                if found is not None:
                    return found
            for cond, block in getattr(node, "entries", None) or []:
                found = walk(block)
                if found is not None:
                    return found
            return None
        return walk(ast)

    def _sl_python(loc, source):
        from renpy.sl2 import slast
        code = renpy.ast.PyCode(source, loc, "exec")
        code.bytecode = renpy.python.py_compile(source, "exec", filename=loc[0], lineno=loc[1])
        return slast.SLPython(loc, code)

    def _apply_drawer(mod, loc, screen):
        owners = set(b.mod for b in _drawer_items.get(screen, []))
        def fail(msg):
            for m in owners:
                warn(m, msg)
        variants = [(k, sc) for k, sc in renpy.display.screen.screens.items() if k[0] == screen]
        if not variants:
            fail(u"drawer_add: there is no drawer '%s' in this game version. That part of the mod is off." % screen)
            return
        done = False
        for k, sc in variants:
            ast = getattr(sc, "ast", None)
            block = _find_drawer_block(ast) if ast is not None else None
            if block is None:
                continue
            # Our buttons, positioned from the game's running counter...
            block.children.append(_make_use(loc, "workbench_drawer_items", None))
            block.children[-1].args = renpy.ast.ArgumentInfo([("wb_drawer", repr(screen))])
            # ...then move the game's counter past them, so its arrow tab shows
            # up even when only mods have something in the drawer.
            block.children.append(_sl_python(loc, "amount_total += amount * workbench.drawer_count(%r)" % screen))
            _modified_screens.add((k[0], k[1], ast.location))
            done = True
        if not done:
            fail(u"drawer_add: '%s' has no drawer in this game version. That part of the mod is off." % screen)

    def list_drawers():
        """The game's action buttons that have a drawer."""
        out = []
        for (name, variant), sc in sorted(renpy.display.screen.screens.items()):
            if name.startswith("action_button_") and getattr(sc, "ast", None) is not None and _find_drawer_block(sc.ast) is not None:
                out.append(name[len("action_button_"):])
        return out

    def toggle_own_drawer(b):
        here = getattr(getattr(store, "loc_cur", None), "name", None)
        if _drawer_open.get(id(b)) == here:
            _drawer_open.pop(id(b), None)
        else:
            _drawer_open[id(b)] = here
        renpy.exports.restart_interaction()

    def own_drawer_open(b):
        return _drawer_open.get(id(b)) == getattr(getattr(store, "loc_cur", None), "name", None)

    def visible_items(b):
        return [i for i in b.items if _call_bool(i.mod, i.show)]

    # ------------------------------------------------------------------ random events
    # The game picks random events in labels called random_event_picker_<x>_tombola
    # with WeightedChoice([(label, weight), ...]). random_event adds mod events
    # to those lists, with weights worked out at the moment of picking.

    _events = {}           # picker label -> [(mod, label, weight)]
    _current_label = [None]

    def _track_label(name, abnormal):
        _current_label[0] = name

    _label_fns.append((None, _track_label))

    def _picker_label(picker):
        if picker.startswith("random_event_picker_"):
            return picker
        return "random_event_picker_%s_tombola" % picker

    def random_event(label, weight, picker="generic", where=None):
        """Add your label to the game's random events.
        weight: a number, or a function returning one (0 = can't happen now).
                For scale: "nothing happens" is 1000, most game events are 50-500.
        picker: where it can happen. "generic" is any place with people around;
                also "school", "home", "home_location", "haven", "dance_party".
                list_event_pickers() shows all of them.
        where:  only at these places: a location id ("loc_park", or one of
                yours) or a list of them. Elsewhere the weight is 0.
        Your label is jumped to like the game's events, so end it with
        `jump travel` to go back to the map."""
        mod = _caller_mod()
        if where is not None:
            places = [where] if isinstance(where, basestring) else list(where)
            base = weight
            def weight():
                here = getattr(getattr(store, "loc_cur", None), "name", None)
                if here not in places:
                    return 0
                return base() if callable(base) else base
        key = _picker_label(picker)
        _events.setdefault(key, []).append((mod, label, weight))
        if mod is not None:
            mod.hooks.append(u"adds the random event '%s' (%s)" % (label, picker))

    def _event_weight(mod, weight):
        if callable(weight):
            try:
                return float(weight() or 0)
            except Exception:
                warn(mod, u"A random event's weight function failed (see workbench_log.txt).")
                log(_u(traceback.format_exc()), mod)
                return 0
        return float(weight or 0)

    def _install_event_hook():
        if not _events:
            return
        for key, evs in _events.items():
            if key not in renpy.game.script.namemap:
                for m, label, w in evs:
                    warn(m, u"random_event: there is no event picker '%s' in this game version. That event is off." % key)
            for m, label, w in evs:
                if label not in renpy.game.script.namemap:
                    warn(m, u"random_event: your label '%s' does not exist." % label)

        def _weighted_choice(original, choices, *a, **k):
            evs = _events.get(_current_label[0])
            if evs:
                choices = list(choices)
                for m, label, w in evs:
                    if m is not None and not m.enabled:
                        continue
                    if label not in renpy.game.script.namemap:
                        continue
                    weight = _event_weight(m, w)
                    if weight > 0:
                        choices.append((label, weight))
            return original(choices, *a, **k)

        _pending.append(("wrap", mods.get(CORE_ID), ("workbench", 0), ("WeightedChoice", _weighted_choice)))

    def list_event_pickers():
        """The game's random event pickers, for random_event(picker=...)."""
        out = []
        for name in renpy.game.script.namemap:
            if isinstance(name, basestring) and re.match(r"^random_event_picker_\w+_tombola$", name):
                out.append(name[len("random_event_picker_"):-len("_tombola")])
        return sorted(out)

    # ------------------------------------------------------------------ diary stats

    _stats = []

    class _Stat(object):
        pass

    def diary_stat(title, value, show=None):
        """A line on the diary's Stats page. All mods' lines are stacked
        together, so they never overlap.
        value: a function returning the text, or a string with [variables]
               like "£[mymod_total]"."""
        s = _Stat()
        s.mod = _caller_mod()
        s.title = title
        s.value = value
        s.show = show
        _stats.append(s)
        if s.mod is not None:
            s.mod.hooks.append(u"adds \"%s\" to the diary's stats page" % _u(title))

    # ------------------------------------------------------------------ top bar stats
    # The bar has room for three more icons. Up to HUD_SLOTS mod stats sit in
    # it; with more, the rest go in a list opened by a "+" after them.

    HUD_SLOTS = 2

    class _HudStat(object):
        pass

    _hud_stats = []

    def hud_stat(icon, value, tooltip, action=None, show=None):
        """A stat in the top bar, after the game's own (desire, mood, ...).
        icon:    46x46 image, path relative to your mod folder or an image
                 name; or a function returning one (an icon that changes).
        value:   a function returning what to show, or a string with
                 [variables]. Keep it short: "87".
        tooltip: the text shown on hover.
        action:  optional; what a click does (function, label or action).
        show:    optional function; only shown while it returns True."""
        h = _HudStat()
        h.mod = _caller_mod()
        h.icon, h.value, h.tooltip, h.show = icon, value, tooltip, show
        h.action = _as_action(action)
        _hud_stats.append(h)
        if h.mod is not None:
            h.mod.hooks.append(u"adds \"%s\" to the top bar" % _u(tooltip))
        return h

    def _hud_log_once(h):
        # Runs on every redraw: log an error once, not sixty times a second.
        if not getattr(h, "failed", False):
            h.failed = True
            warn(h.mod, u"hud_stat '%s' failed (see workbench_log.txt)." % _u(h.tooltip))
            log(_u(traceback.format_exc()), h.mod)

    def visible_hud_stats():
        """[(icon, text, tooltip, action)] of the stats to show now."""
        out = []
        for h in _hud_stats:
            if h.mod is not None and not h.mod.enabled:
                continue
            try:
                if h.show is not None and not h.show():
                    continue
                icon = _resolve_path(h.mod, h.icon() if callable(h.icon) else h.icon)
                text = _u(h.value()) if callable(h.value) else renpy.exports.substitute(h.value)
            except Exception:
                _hud_log_once(h)
                continue
            out.append((icon, text, _u(h.tooltip), h.action))
        return out

    def hud_tip_on(text):
        """`hovered` action for a tooltip under the top bar (0.3.6.57; older
        versions use the button's `tooltip` property)."""
        HT = getattr(store, "HeaderTooltip", None)
        return HT(text=text) if HT is not None else store.NullAction()

    # ------------------------------------------------------------------ perk cheats
    # The cheat menu lists every perk of the game by itself, workbench.perk
    # ones too. This is for perks that need their own code to switch on or off.

    _perk_cheats = []

    def perk_cheat(name, add, remove, active=None):
        """A row in the perk cheat menu with your own + and - code.
        add, remove: functions
        active:      optional function, True while the player has it; then
                     only the button that makes sense can be clicked.
        Perks made with workbench.perk are in the menu already."""
        mod = _caller_mod()
        _perk_cheats.append((mod, name, add, remove, active))
        if mod is not None:
            mod.hooks.append(u"adds \"%s\" to the perk cheats" % _u(name))

    def visible_perk_cheats():
        """[(name, add action, remove action, can add, can remove)]"""
        out = []
        for mod, name, add, remove, active in _perk_cheats:
            if mod is not None and not mod.enabled:
                continue
            on = None if active is None else _call_bool(mod, active)
            out.append((_u(name), store.Function(_safe, mod, add), store.Function(_safe, mod, remove),
                        on is not True, on is not False))
        return out

    # ------------------------------------------------------------------ entering and leaving places
    # Checked whenever the map is about to be shown (the game's travel labels),
    # by comparing the place with the one the map last showed. So it works
    # however the player got there: walking, the bus, a story scene.

    TRAVEL_LABELS = ("travel", "travel_arrival", "travel_dis")
    _place_fns = {"enter": [], "leave": []}

    def _on_place(kind, fn, where):
        mod = _caller_mod()
        if where is not None:
            where = [where] if isinstance(where, basestring) else list(where)
        _place_fns[kind].append((mod, fn, where))
        if mod is not None:
            mod.hooks.append(u"runs code when %s %s" % (
                u"entering" if kind == "enter" else u"leaving", u", ".join(_u(w) for w in where) if where else u"any place"))

    def on_location_enter(fn, where=None):
        """fn(place, came_from) runs when the player arrives somewhere, before
        the map is drawn. Both are location ids ("loc_park").
        where: only for this location id, or a list of them.
        Return the name of a label to play a scene first; end it with `return`."""
        _on_place("enter", fn, where)

    def on_location_leave(fn, where=None):
        """fn(place, going_to) runs when the player has left a place, before
        the on_location_enter functions of the new one. Otherwise the same."""
        _on_place("leave", fn, where)

    def _place_check():
        here = getattr(getattr(store, "loc_cur", None), "name", None)
        last = store.workbench_last_place
        if here is None or here == last:
            return
        store.workbench_last_place = here
        if last is None:
            return          # a new game, or a save from before Workbench 0.9
        for kind, place, other in (("leave", last, here), ("enter", here, last)):
            for mod, fn, where in _place_fns[kind]:
                if (mod is not None and not mod.enabled) or (where is not None and place not in where):
                    continue
                label = _safe(mod, fn, place, other)
                if not isinstance(label, basestring):
                    continue
                if renpy.exports.has_label(label):
                    store.workbench_place_scenes = store.workbench_place_scenes + [label]
                else:
                    warn(mod, u"on_location_%s: there is no label '%s'." % (kind, _u(label)))

    def _install_place_hooks():
        """From the final pass; only when a mod asked for it."""
        if not any(_place_fns.values()):
            return
        core = mods.get(CORE_ID)
        for label in TRAVEL_LABELS:
            _pending.append(("call_label", core, ("workbench", 0), (label, "workbench_place_check")))

    # ------------------------------------------------------------------ diary pages
    # Mods' own diary pages all live under one "Mods" tab (the diary's tab row
    # only has room for one more button), with a title row to pick the page.

    DIARY_TAB = 1000       # stats_screen_tab value of the Mods tab

    class _Page(object):
        pass

    _pages = []

    def diary_page(id, title, screen, show=None):
        """A page of your own in the diary, under its "Mods" tab.
        title:  the page's name in the row of mod pages
        screen: your screen, drawn in the diary's page area (about 770x720,
                its top left corner is where the game's page headings start)
        show:   a function; the page is only listed while it returns True"""
        pg = _Page()
        pg.mod = _caller_mod()
        pg.id, pg.title, pg.screen, pg.show = id, title, screen, show
        _pages.append(pg)
        if pg.mod is not None:
            pg.mod.hooks.append(u"adds the diary page \"%s\"" % _u(title))
        return id

    def visible_diary_pages():
        return [pg for pg in _pages
                if (pg.mod is None or pg.mod.enabled) and _call_bool(pg.mod, pg.show)
                and renpy.exports.has_screen(pg.screen)]

    def diary_page_current():
        pages = visible_diary_pages()
        want = getattr(store, "workbench_diary_page", None)
        for pg in pages:
            if pg.id == want:
                return pg
        return pages[0] if pages else None

    def open_diary_page(id):
        """An action that opens the diary at your page."""
        return [store.SetVariable("workbench_diary_page", id), store.SetVariable("stats_screen_tab", DIARY_TAB),
                store.Show("qlog")]

    def visible_stats():
        rv = []
        for s in _stats:
            if s.mod is not None and not s.mod.enabled:
                continue
            if not _call_bool(s.mod, s.show):
                continue
            try:
                if callable(s.value):
                    v = _u(s.value())
                else:
                    v = renpy.exports.substitute(s.value)
            except Exception:
                v = u"?"
                log(_u(traceback.format_exc()), s.mod)
            rv.append((_u(s.title), v))
        return rv

    # ------------------------------------------------------------------ settings

    class Setting(object):
        """One option in the Mods screen. Read it with `.value` (or use it
        directly in an `if`). Stored in persistent data, so it's the same
        across all saves."""

        def __init__(self, mod, key, label, default, kind, choices, minimum, maximum, step, description):
            self._typed = None
            self.mod = mod
            self.key = key
            self.label = label
            self.default = default
            self.kind = kind
            self.choices = choices
            self.minimum = minimum
            self.maximum = maximum
            self.step = step
            self.description = description

        def _store(self):
            data = store.persistent.workbench_settings
            if data is None:
                data = store.persistent.workbench_settings = {}
            return data.setdefault(self.mod.id if self.mod else u"?", {})

        @property
        def value(self):
            return self._store().get(self.key, self.default)

        @value.setter
        def value(self, v):
            self._store()[self.key] = v
            renpy.exports.restart_interaction()

        def __nonzero__(self):
            return bool(self.value)

        def toggle(self):
            self.value = not self.value

        def cycle(self):
            if self.choices:
                i = self.choices.index(self.value) if self.value in self.choices else -1
                self.value = self.choices[(i + 1) % len(self.choices)]

        def nudge(self, direction):
            v = self.value + direction * self.step
            if self.minimum is not None:
                v = max(self.minimum, v)
            if self.maximum is not None:
                v = min(self.maximum, v)
            self.value = v

        def reset(self):
            self._store().pop(self.key, None)
            renpy.exports.restart_interaction()

        def slide(self):
            """The slider's bar."""
            whole = not any(isinstance(n, float) for n in (self.default, self.minimum, self.maximum, self.step))
            return store.FieldValue(self, "value", self.maximum - self.minimum, offset=self.minimum,
                                    step=self.step, force_step=whole, action=store.DisableAllInputValues())

        def typed(self):
            """The slider's number, to type in."""
            if self._typed is None:
                self._typed = _TypedSetting(self)
            return self._typed

    class _TypedSetting(store.InputValue):
        default = False

        def __init__(self, st):
            self.st = st
            self.text = None        # what's being typed; None: show the value

        def get_text(self):
            active = renpy.exports.get_editable_input_value() == (self, True)
            if not active:
                self.text = None
            return _u(self.st.value) if self.text is None else self.text

        def set_text(self, text):
            self.text = text
            try:
                v = float(text) if isinstance(self.st.default, float) else int(text)
            except ValueError:          # empty, "-", "1.": not a number yet
                return
            if self.st.minimum <= v <= self.st.maximum:
                self.st.value = v

        def enter(self):
            self.text = None
            self.Disable()()

        def start(self):
            self.Enable()()
            self.text = u""             # typing replaces the number
            renpy.exports.restart_interaction()

    def setting(key, label, default, choices=None, minimum=None, maximum=None, step=1, description=u"", slider=None):
        """Declare an option for your mod. It appears in the Mods screen when
        your mod is selected. The kind is picked from `default`:
          True/False          -> an on/off box
          a number            -> - value + buttons (use minimum, maximum, step),
                                 or a slider you can also type in: slider=True,
                                 or by itself with more than 20 steps
          anything + choices  -> click to cycle through `choices`
        Returns a Setting; read it with `.value`."""
        mod = _caller_mod()
        if choices:
            kind = "choice"
        elif isinstance(default, bool):
            kind = "toggle"
        elif isinstance(default, (int, float)):
            kind = "number"
            if minimum is not None and maximum is not None and maximum > minimum:
                if slider or (slider is None and (maximum - minimum) / float(step or 1) > 20):
                    kind = "slider"
            elif slider:
                warn(mod, u"setting '%s': a slider needs minimum= and maximum=." % _u(key))
        else:
            kind = "choice"
            choices = [default]
        s = Setting(mod, key, label, default, kind, choices, minimum, maximum, step, description)
        if mod is not None:
            mod.settings.append(s)
        return s

    # ------------------------------------------------------------------ developer tools

    def _short(v, n=60):
        v = _u(v).replace(u"\n", u" ")
        return v if len(v) <= n else v[:n - 3] + u"..."

    def _describe(node):
        from renpy.sl2 import slast
        cls = type(node).__name__
        if isinstance(node, slast.SLUse):
            return u"use %s" % node.target
        if isinstance(node, slast.SLFor):
            return u"for %s in %s" % (node.variable, _short(node.expression, 40))
        if isinstance(node, slast.SLDisplayable):
            name = getattr(node, "name", u"") or getattr(node.displayable, "__name__", cls)
            pos = u" ".join(_short(p, 30) for p in (node.positional or []))
            kws = u"  ".join(u"%s %s" % (k, _short(v, 40)) for k, v in (node.keyword or [])
                             if k in ("auto", "idle", "action", "pos", "xpos", "ypos", "id", "style", "style_prefix"))
            return (u"%s %s  %s" % (name, pos, kws)).strip()
        if isinstance(node, slast.SLPython):
            return u"$ python"
        if isinstance(node, slast.SLDefault):
            return u"default %s" % node.variable
        return cls.replace(u"SL", u"").lower()

    def dump_screen(name):
        """The structure of a screen as text, so you can see what to hook
        into: the names after `use` work as after=/before= spots, and
        `auto "x_%s"` values work as dict(keyword=("auto", "x_%s")).
        Also written to workbench_log.txt."""
        scr = renpy.display.screen.get_screen_variant(name)
        if scr is None or getattr(scr, "ast", None) is None:
            return u"No screen called '%s'." % name
        lines = [u"screen %s   (defined in %s)" % (name, (screen_defs.get(name) or [u"?"])[-1])]

        from renpy.sl2 import slast

        def walk(node, depth):
            for child in getattr(node, "children", None) or []:
                if isinstance(child, slast.SLIf):
                    walk(child, depth)          # its branches print themselves
                    continue
                lines.append(u"    " * depth + _describe(child))
                walk(child, depth + 1)
            for cond, block in getattr(node, "entries", None) or []:
                lines.append(u"    " * depth + (u"if %s:" % _short(cond, 60) if cond else u"else:"))
                walk(block, depth + 1)

        walk(scr.ast, 1)
        text = u"\n".join(lines)
        log(u"\n" + text)
        return text

    def find_line(text, limit=20):
        """Lines of the game's dialogue containing `text`: (file:line, line).
        Use the result with call_after_line."""
        text = _u(text)
        hits = []
        for node in renpy.game.script.all_stmts or renpy.game.script.namemap.values():
            if isinstance(node, renpy.ast.Say) and text in _u(node.what):
                hits.append(u"%s:%d  %s" % (node.filename, node.linenumber, _short(node.what, 100)))
                if len(hits) >= limit:
                    break
        log(u"find_line(%r):\n  " % text + u"\n  ".join(hits))
        return hits

    def find_menu(text):
        """Story menus with a choice containing `text`, with all their choices.
        Use the result with menu_add / menu_edit / menu_screen."""
        text = _u(text)
        out = []
        for node in renpy.game.script.all_stmts or renpy.game.script.namemap.values():
            if not isinstance(node, renpy.ast.Menu):
                continue
            caps = [c for c, cond, block in node.items if block is not None]
            if any(text in _u(c) for c in caps):
                out.append(u"%s:%d\n    " % (node.filename, node.linenumber) + u"\n    ".join(_short(c, 80) for c in caps))
        log(u"find_menu(%r):\n" % text + u"\n".join(out))
        return out

    def list_anchors():
        """Every named anchor and where it points."""
        return [u"%s -> %s %s %s" % (k, v[0], v[2], v[1]) for k, v in sorted(store.workbench_anchors.items())]


init -999 python in workbench:
    # The shared action-bar buttons and diary lines live in one Workbench
    # screen each, added once through the normal anchors.
    screen_add(anchor="travel_actions", use="workbench_action_buttons")
    screen_add(anchor="travel_talk", use="workbench_talk_buttons")
    screen_add(anchor="diary_stats", use="workbench_diary_stats")
    screen_add(anchor="hud_stats", use="workbench_hud_stats", fallback="skip")
    screen_add(anchor="perk_cheats", use="workbench_perk_cheats", fallback="skip")
    screen_add(anchor="diary_tabs", use="workbench_diary_tab", fallback="skip")
    screen_add(anchor="diary_page", use="workbench_diary_pages", fallback="skip")


# One button in the game's style: dark circle, white icon, pink ring.
screen workbench_one_button(b, wb_pos=(0, 0)):
    $ ok = workbench._call_bool(b.mod, b.enabled)
    frame padding (0, 0) xysize (61, 61) pos wb_pos background None:
        # The game's icons have a dark circle baked in; mod icons are just
        # the white symbol, so Workbench draws the circle behind them.
        add workbench.img("action_backdrop.png") anchor (0.5, 0.5) align (0.5, 0.5)
        if b.icon:
            add b.icon anchor (0.5, 0.5) align (0.5, 0.5):
                if not ok:
                    alpha 0.35
        imagebutton auto "action_button_%s":
            sensitive ok
            action [workbench.tip_clear(), b.action]
            hovered workbench.tip_on(workbench.tip(b))
            unhovered workbench.tip_off()


screen workbench_action_buttons():
    use workbench_button_row(workbench.visible_buttons())


# Talk buttons of mod NPCs, next to the game's own talk buttons.
screen workbench_talk_buttons():
    use workbench_button_row(workbench.visible_buttons("talk"))


screen workbench_button_row(wb_list):
    for b in wb_list:
        $ wb_items = workbench.visible_items(b)
        frame padding (0, 0) xysize (61, 61) background None:
            use workbench_one_button(b)
            if wb_items:
                if workbench.own_drawer_open(b):
                    $ wb_y = -65
                    for i in wb_items:
                        use workbench_one_button(i, (0, wb_y))
                        $ wb_y -= 65
                else:
                    # the game's "more actions" arrow tab
                    frame padding (0, 0) xysize (61, 25) pos (0, -20) background None:
                        add "action_arrow" anchor (0.5, 0.5) align (0.5, 0.5)
                        imagebutton auto "action_button_arrow_%s" anchor (0.5, 0.5) align (0.5, 0.5):
                            action [workbench.tip_clear(), Function(workbench.toggle_own_drawer, b)]
                            hovered workbench.tip_on("More actions")
                            unhovered workbench.tip_off()


# Mod buttons inside one of the game's drawers. Used from inside the game's
# drawer screen, so `amount_total` / `amount` are the game's own counters.
# No parentheses on purpose: a screen without a parameter list shares the
# using screen's variables (and accepts wb_drawer); `()` would refuse both.
screen workbench_drawer_items:
    $ wb_y = amount_total
    for b in workbench.visible_drawer_items(wb_drawer):
        use workbench_one_button(b, (0, wb_y))
        $ wb_y += amount


default workbench_last_place = None      # where the map was last shown
default workbench_place_scenes = []      # labels still to play on arrival

label workbench_place_check:
    $ workbench._place_check()
label workbench_place_next:
    if workbench_place_scenes:
        $ _wb_scene = workbench_place_scenes[0]
        $ workbench_place_scenes = workbench_place_scenes[1:]
        call expression _wb_scene
        jump workbench_place_next
    return

screen workbench_hud_icon(wb_icon, wb_text, wb_tip, wb_action):
    frame padding (0, 0) xysize (46, 46) background None:
        imagebutton:
            idle Transform(wb_icon, xysize=(46, 46), fit="contain")
            hover Transform(wb_icon, xysize=(46, 46), fit="contain", matrixcolor=BrightnessMatrix(0.2))
            tooltip wb_tip
            hovered workbench.hud_tip_on(wb_tip)
            action (wb_action or NullAction())
        text workbench.q(wb_text) font "BRLNSB.TTF" size 24 color "#f7f7f7" align (1.0, 1.0)

screen workbench_hud_stats():
    $ wb_huds = workbench.visible_hud_stats()
    if wb_huds:
        hbox spacing 14:
            for wb_icon, wb_text, wb_tip, wb_action in wb_huds[:workbench.HUD_SLOTS]:
                use workbench_hud_icon(wb_icon, wb_text, wb_tip, wb_action)
            if len(wb_huds) > workbench.HUD_SLOTS:
                button:
                    padding (0, 0)
                    xysize (34, 46)
                    background None
                    tooltip "More stats from mods."
                    hovered workbench.hud_tip_on("More stats from mods.")
                    action ToggleScreen("workbench_hud_more")
                    text "+" font "BRLNSB.TTF" size 42 color "#b23f73" hover_color "#e066a3" align (0.5, 0.5)

screen workbench_hud_more():
    zorder 50
    $ wb_huds = workbench.visible_hud_stats()[workbench.HUD_SLOTS:]
    if wb_huds and renpy.get_screen("right_menu"):
        frame:
            pos (1180, 58)
            padding (16, 12)
            background "#000000d0"
            vbox spacing 8:
                for wb_icon, wb_text, wb_tip, wb_action in wb_huds:
                    hbox spacing 14:
                        use workbench_hud_icon(wb_icon, wb_text, wb_tip, wb_action)
                        text workbench.q(wb_tip) size 22 color "#f7f7f7" yalign 0.5

screen workbench_perk_cheats():
    $ wb_rows = workbench.visible_perk_cheats()
    if wb_rows:
        vbox:
            for wb_name, wb_add, wb_remove, wb_can_add, wb_can_remove in wb_rows:
                hbox:
                    text workbench.q(wb_name) size 20
                    textbutton "+" text_size 20 sensitive wb_can_add action wb_add
                    textbutton "-" text_size 20 sensitive wb_can_remove action wb_remove

default workbench_diary_page = None

screen workbench_diary_tab():
    if workbench.visible_diary_pages():
        use diary_button("workbench", "Mods", workbench.DIARY_TAB)

screen workbench_diary_pages():
    if stats_screen_tab == workbench.DIARY_TAB:
        $ wb_pages = workbench.visible_diary_pages()
        $ wb_cur = workbench.diary_page_current()
        fixed pos (875, 200) xysize (780, 820):
            if wb_cur is None:
                text "No mod has a diary page." font "BRLNSB.TTF" size 30 color "#9a9a9a"
            else:
                hbox spacing 30:
                    for wb_pg in wb_pages:
                        textbutton workbench.q(wb_pg.title):
                            padding (0, 0)
                            text_font "BRLNSB.TTF"
                            text_size 40
                            text_color ("#ffffff" if wb_pg is wb_cur else "#7a7a7a")
                            text_hover_color "#e066a3"
                            action SetVariable("workbench_diary_page", wb_pg.id)
                fixed pos (0, 80) xysize (780, 720):
                    use expression wb_cur.screen

screen workbench_diary_stats():
    $ wb_rows = workbench.visible_stats()
    if wb_rows:
        vbox pos (875, 845) spacing 2:
            for title, value in wb_rows:
                hbox spacing 14:
                    text workbench.q(title) font "BRLNSB.TTF" size 26
                    text workbench.q(value) size 22 yalign 0.7
