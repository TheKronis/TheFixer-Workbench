# Workbench - mod loader and modding SDK for The Fixer (Ren'Py 7.5, Python 2.7).
# https://github.com/ (to be published) - MIT licence.
#
# This file is the core: mod discovery, enable/disable, and the hook API that
# mods call. Every hook is recorded, then applied in one pass at the very end of
# init (init 9999), after every mod and every game screen has been defined. That
# way a hook survives even if another mod replaces the thing it hooks into later.
#
# Public API (call these at init time from a mod):
#   workbench.here()                              -> "mods/<YourMod>/", your folder for image paths
#   workbench.log(msg)                            -> write to workbench_log.txt, tagged with your mod
#   workbench.wrap(target, fn)                    -> wrap a game function or method, fn(original, *a, **kw)
#   workbench.screen_add(screen, use, after=..)   -> add your screen inside a game screen, no copying
#   workbench.call_at_label(label, target)        -> call your label when a game label starts
#   workbench.call_after_line(text, target)       -> call your label after a line of dialogue
#   workbench.override_label(label, replacement)  -> replace a game label (conflicts are reported)
#   workbench.screen_replace(screen, spot, use)   -> swap one element of a game screen for yours
#   workbench.screen_hide(screen, spot)           -> hide one element of a game screen
#   workbench.menu_add(near, caption, jump=..)    -> add a choice to a story menu (e.g. a bus destination)
#   workbench.menu_edit(near, choice, ...)        -> change or hide a choice in a story menu
#   workbench.menu_screen(near, screen)           -> draw a story menu with your own screen
#   (helpers in wb_helpers.rpy: action_button, drawer_add, diary_stat, on_minute/hour/day, setting)
#   workbench.on_label(fn) / on_load(fn) / on_start(fn) / on_enable(fn) / on_disable(fn)

init -1000 python in workbench:

    import os, io, json, re, time, traceback, copy, sys
    import renpy
    import store

    VERSION = "0.10.1-beta"
    CORE_ID = "00_workbench"

    # Folders inside game/ that belong to the game or the engine, never mods.
    GAME_DIRS = set(["audio", "cache", "saves", "tl", "gui", "images", "fonts", "mods",
                     "python-packages", "libs", "lib", "renpy", "__pycache__"])
    SCRIPT_EXT = (".rpy", ".rpyc", ".rpym", ".rpymc")
    OFF_EXT = ".wbdisabled"

    # ------------------------------------------------------------------ logging

    LOG_FILE = os.path.join(renpy.config.basedir, "workbench_log.txt")
    _log_lines = []

    def _write_log(line):
        _log_lines.append(line)
        try:
            with io.open(LOG_FILE, "a", encoding="utf-8") as f:
                f.write(line + u"\n")
        except Exception:
            pass

    try:
        with io.open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write(u"Workbench %s - %s\n" % (VERSION, time.strftime("%Y-%m-%d %H:%M:%S")))
    except Exception:
        pass

    def _u(s):
        if isinstance(s, bytes):
            return s.decode("utf-8", "replace")
        return u"%s" % (s,)

    # ------------------------------------------------------------------ mods

    class Mod(object):
        def __init__(self, id, path, legacy):
            self.id = id                  # folder name, or manifest id
            self.path = path              # relative to game/, with forward slashes and a trailing slash
            self.abspath = os.path.join(renpy.config.gamedir, path)
            self.legacy = legacy          # True when there is no mod.json
            self.name = id
            self.version = u"?"
            self.author = u""
            self.description = u""
            self.url = u""
            self.game_version = u""
            self.requires = []
            self.load_after = []
            self.conflicts = []
            self.core = (id == CORE_ID)
            self.enabled = True
            self.hooks = []               # human readable lines: what this mod hooks into
            self.warnings = []            # human readable problems
            self.log = []
            self.setup = []               # on_enable functions
            self.cleanup = []             # on_disable functions
            self.fresh = False            # found on disk after startup, not loaded yet
            self.removed = False          # folder deleted after startup
            self.settings = []            # Setting objects, see wb_helpers.rpy

        def __repr__(self):
            return "<Mod %s>" % self.id

    mods = {}          # id -> Mod
    _by_path = []      # (path, mod), longest path first

    def _scan_files(absdir):
        on = off = 0
        for root, dirs, files in os.walk(absdir):
            for f in files:
                low = f.lower()
                if low.endswith(SCRIPT_EXT):
                    on += 1
                elif low.endswith(OFF_EXT) and low[:-len(OFF_EXT)].endswith(SCRIPT_EXT):
                    off += 1
        return on, off

    def _read_manifest(mod):
        p = os.path.join(mod.abspath, "mod.json")
        if not os.path.exists(p):
            return
        try:
            with io.open(p, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            mod.warnings.append(u"mod.json could not be read: %s" % _u(e))
            return
        mod.legacy = False
        mod.manifest_id = data.get("id", mod.id)
        for key in ("name", "version", "author", "description", "url", "game_version"):
            if key in data:
                setattr(mod, key, _u(data[key]))
        mod.requires = list(data.get("requires", []))
        mod.load_after = list(data.get("load_after", []))
        mod.conflicts = list(data.get("conflicts", []))

    def _scan_disk():
        """Every mod folder on disk right now: {id: Mod}. Changes nothing."""
        gamedir = renpy.config.gamedir
        found = []
        modsdir = os.path.join(gamedir, "mods")
        if os.path.isdir(modsdir):
            for d in sorted(os.listdir(modsdir)):
                if os.path.isdir(os.path.join(modsdir, d)):
                    found.append((d, "mods/%s/" % d))
        for d in sorted(os.listdir(gamedir)):
            if d.lower() in GAME_DIRS or d.startswith("."):
                continue
            if os.path.isdir(os.path.join(gamedir, d)):
                found.append((d, "%s/" % d))

        result = {}
        for d, path in found:
            on, off = _scan_files(os.path.join(gamedir, path))
            if not on and not off:
                continue                  # not a mod (no scripts at all)
            mod = Mod(_u(d), _u(path), legacy=True)
            mod.enabled = on > 0
            if on and off:
                mod.warnings.append(u"Some of this mod's files are switched off and some are not. Toggle it off and on again to fix.")
            _read_manifest(mod)
            result[mod.id] = mod
        return result

    def _discover():
        mods.clear()
        mods.update(_scan_disk())
        del _by_path[:]
        for m in mods.values():
            _by_path.append(("game/" + m.path, m))
        _by_path.sort(key=lambda x: -len(x[0]))

    _discover()

    def rescan():
        """Look at the mods folder again while the game runs (called by the Mods
        screen every couple of seconds). New folders show up as "new", deleted
        ones as "removed"; loading them needs a reload, which APPLY does."""
        try:
            disk = _scan_disk()
        except Exception:
            return
        changed = False
        for mid, m in disk.items():
            if mid not in mods:
                m.fresh = m.enabled        # switched-off copies need no reload
                mods[mid] = m
                changed = True
                log(u"New mod found: %s" % m.name)
            elif mods[mid].removed:
                mods[mid].removed = False
                changed = True
        for mid, m in list(mods.items()):
            if mid in disk or m.core:
                continue
            if m.fresh:
                del mods[mid]              # added and removed again before a reload
                pending.pop(mid, None)
                changed = True
            elif not m.removed:
                m.removed = True
                pending.pop(mid, None)
                changed = True
                log(u"Mod folder removed: %s" % m.name)
        if changed:
            renpy.exports.restart_interaction()

    def needs_reload():
        return bool(pending) or any(m.fresh or m.removed for m in mods.values())

    def mod_for_file(filename):
        """The Mod that a script file belongs to, or None for game/engine files."""
        if not filename:
            return None
        fn = _u(filename).replace("\\", "/")
        if not fn.startswith("game/"):
            fn = "game/" + fn
        for path, m in _by_path:
            if fn.startswith(path):
                return m
        return None

    def is_engine_file(filename):
        fn = _u(filename).replace("\\", "/")
        return fn.startswith("renpy/") or "/renpy/common/" in fn

    def _caller_mod():
        try:
            fn = renpy.exports.get_filename_line()[0]
        except Exception:
            return None
        return mod_for_file(fn)

    def _caller_loc():
        try:
            return renpy.exports.get_filename_line()
        except Exception:
            return ("workbench", 0)

    def _owner_name(mod):
        return mod.name if mod is not None else u"unknown"

    # ------------------------------------------------------------------ public helpers

    def here():
        """Your mod's folder relative to game/, e.g. "mods/My Mod/". Call it at init time."""
        m = _caller_mod()
        if m is not None:
            return m.path
        fn = _u(renpy.exports.get_filename_line()[0]).replace("\\", "/")
        if fn.startswith("game/"):
            fn = fn[5:]
        return fn.rsplit("/", 1)[0] + "/" if "/" in fn else ""

    def log(msg, mod=None):
        mod = mod or _caller_mod()
        tag = mod.id if mod is not None else u"workbench"
        line = u"[%s] %s" % (tag, _u(msg))
        if mod is not None:
            mod.log.append(_u(msg))
        _write_log(line)

    def warn(mod, msg):
        if mod is not None:
            if msg in mod.warnings:
                return          # already reported (e.g. checked again after every load)
            mod.warnings.append(msg)
        log(u"WARNING: " + msg, mod)

    # ------------------------------------------------------------------ hook registry

    _pending = []      # (kind, mod, loc, args) in registration order
    applied = False

    def _register(kind, args):
        mod = _caller_mod()
        _pending.append((kind, mod, _caller_loc(), args))
        if applied:
            # Registered after the final pass (from runtime code): apply right away.
            _apply_one(_pending[-1])

    def wrap(target, fn, setter=None):
        """Wrap a function or method. `target` is a name in the game's store, like
        "game_tick", or "Class.method", like "Clothes.inappropriate_check".
        `fn` is called as fn(original, *args, **kwargs) and should usually call
        original(*args, **kwargs) and return its result.
        Properties ("Time.month") work too: fn(original, self) wraps reading it,
        and setter=fn(original, self, value) wraps setting it. fn=None leaves
        reading as it is."""
        _register("wrap", (target, fn, setter))

    def screen_add(screen=None, use=None, after=None, before=None, anchor=None,
                   args=None, fallback="end"):
        """Add `use <use>` inside a game screen without copying it.
        after / before: the name of a screen the target screen already `use`s,
                        or dict(keyword=("auto", "patreon_%s")) to match a displayable.
                        before="start" puts it first, so it's drawn under the
                        rest of the screen.
        anchor:         a named anchor from anchors.rpy instead of screen + after.
        args:           list of Python expressions (strings) passed to your screen.
        fallback:       "end" adds to the end of the screen if the spot is not found,
                        "skip" does nothing (and logs it)."""
        _register("screen_add", (screen, use, after, before, anchor, args, fallback))

    def call_at_label(label, target):
        """When the game reaches `label`, call your label `target` first, then continue."""
        _register("call_label", (label, target))

    def call_after_line(text, target, file=None, nth=None):
        """After the line of dialogue containing `text`, call your label `target`."""
        _register("call_line", (text, target, file, nth))

    def override_label(label, replacement):
        """Jumps and calls to `label` go to `replacement` instead."""
        _register("override_label", (label, replacement))

    def screen_replace(screen=None, spot=None, use=None, anchor=None, args=None):
        """Swap one element of a game screen for your own screen.
        spot: the name of a screen the target `use`s, or dict(keyword=(...)).
        The rest of the game's screen stays the game's."""
        _register("screen_replace", (screen, spot, use, anchor, args))

    def screen_hide(screen=None, spot=None, anchor=None):
        """Hide one element of a game screen."""
        _register("screen_replace", (screen, spot, None, anchor, None))

    def menu_add(near, caption, jump=None, call=None, condition="True",
                 before=None, after=None, args=None, file=None):
        """Add a choice to a story menu. `near` is text from any choice of that
        menu, e.g. "Travel to the lake". Picking your choice jumps to (or calls,
        then continues after the menu) your label. `condition` is a Python
        expression; the choice only shows when it's true.
        before / after: text of an existing choice to place yours next to.
        args: dict of extra values for a custom menu screen (see menu_screen)."""
        _register("menu_add", (near, caption, jump, call, condition, before, after, args, file))

    def menu_edit(near, choice, caption=None, condition=None, hide=False, args=None, file=None):
        """Change an existing choice in a story menu: its text, its condition
        (a Python expression), or hide it. `choice` is text from that choice."""
        _register("menu_edit", (near, choice, caption, condition, hide, args, file))

    def menu_screen(near, screen, file=None, **kwargs):
        """Draw a story menu with your own screen instead of the plain choice
        buttons. Your screen gets `items` like the game's choice screen, plus
        any keyword arguments given here."""
        _register("menu_screen", (near, screen, file, kwargs))

    _label_fns = []
    _load_fns = []

    def on_label(fn):
        """fn(label_name, abnormal) runs whenever any label is reached.
        Return another label's name to go there instead."""
        _label_fns.append((_caller_mod(), fn))

    def on_load(fn):
        """fn() runs after a save is loaded. Errors are logged, never crash the game."""
        _load_fns.append((_caller_mod(), fn))

    def on_start(fn):
        """fn() runs when a new game starts."""
        mod = _caller_mod()
        renpy.config.start_callbacks.append(lambda: _safe(mod, fn))

    def on_enable(fn):
        """fn() runs once per save, the first time that save is played with
        your mod: in a new game when the map first shows, in an older save
        when it's loaded. Give starting items or change the save here.
        Switching the mod off and on again runs it again (see on_disable)."""
        mod = _caller_mod()
        if mod is not None:
            mod.setup.append(fn)
            if len(mod.setup) == 1:
                mod.hooks.append(u"sets itself up once in every save")

    def on_disable(fn):
        """fn() runs when the player switches your mod off while a game is loaded.
        Undo what your mod put into the save here (remove locations, perks, outfits...)."""
        mod = _caller_mod()
        if mod is not None:
            mod.cleanup.append(fn)

    def _safe(mod, fn, *args):
        try:
            return fn(*args)
        except Exception:
            warn(mod, u"An error happened in %s (see workbench_log.txt)." % getattr(fn, "__name__", "a callback"))
            log(_u(traceback.format_exc()), mod)

    # ------------------------------------------------------------------ applying hooks

    def _resolve(target):
        parts = target.split(".")
        obj = store
        for p in parts[:-1]:
            obj = getattr(obj, p)
        return obj, parts[-1]

    def _apply_wrap(mod, loc, target, fn, setter=None):
        try:
            owner, attr = _resolve(target)
        except AttributeError:
            warn(mod, u"wrap: '%s' does not exist in this game version. That part of the mod is off." % target)
            return
        import inspect
        if inspect.isclass(owner):
            # A class (new- or old-style): take the raw function from the class
            # dict, following the inheritance chain.
            original = None
            for klass in inspect.getmro(owner):
                if attr in getattr(klass, "__dict__", {}):
                    original = klass.__dict__[attr]
                    break
            if original is None:
                warn(mod, u"wrap: '%s' does not exist in this game version. That part of the mod is off." % target)
                return
            if isinstance(original, property):
                _wrap_property(mod, owner, attr, target, original, fn, setter)
                return
            if isinstance(original, (staticmethod, classmethod)):
                kind = type(original)
                inner = original.__func__
                def swrapper(*args, **kwargs):
                    return fn(inner, *args, **kwargs)
                setattr(owner, attr, kind(swrapper))
                _wrapped.setdefault(target, []).append(mod)
                if mod:
                    mod.hooks.append(u"wraps %s()" % target)
                return
        else:
            if not hasattr(owner, attr):
                warn(mod, u"wrap: '%s' does not exist in this game version. That part of the mod is off." % target)
                return
            original = getattr(owner, attr)

        def wrapper(*args, **kwargs):
            return fn(original, *args, **kwargs)

        wrapper.__name__ = getattr(original, "__name__", attr)
        wrapper.__doc__ = getattr(original, "__doc__", None)
        wrapper._workbench_wrap = (mod.id if mod else None, original)
        setattr(owner, attr, wrapper)
        _wrapped.setdefault(target, []).append(mod)
        if mod:
            mod.hooks.append(u"wraps %s()" % target)

    def _wrap_property(mod, owner, attr, target, prop, fn, setter):
        fget, fset, fdel = prop.fget, prop.fset, prop.fdel
        if fn is not None and fget is not None:
            inner_get = fget
            def fget(self):
                return fn(lambda: inner_get(self), self)
        if setter is not None:
            inner_set = prop.fset
            def fset(self, value):
                if inner_set is None:
                    raise AttributeError("can't set attribute")
                return setter(lambda v: inner_set(self, v), self, value)
        setattr(owner, attr, property(fget, fset, fdel, prop.__doc__))
        _wrapped.setdefault(target, []).append(mod)
        if mod:
            mod.hooks.append(u"wraps the property %s" % target)

    _wrapped = {}          # target -> [mods], for the report
    _screen_hooks = {}     # screen name -> [(mod, use)]
    _modified_screens = set()

    def _sl_match(node, spec):
        from renpy.sl2 import slast
        if isinstance(spec, basestring):
            return isinstance(node, slast.SLUse) and node.target == spec
        if isinstance(spec, dict) and "keyword" in spec:
            want_k, want_v = spec["keyword"]
            for k, v in getattr(node, "keyword", []) or []:
                if k == want_k and v and v.strip().strip("\"'") == want_v:
                    return True
        if isinstance(spec, dict) and "use" in spec:
            return isinstance(node, slast.SLUse) and node.target == spec["use"]
        if isinstance(spec, dict) and "positional" in spec:
            return any((p or "").strip() == spec["positional"] for p in (getattr(node, "positional", None) or []))
        if isinstance(spec, dict) and "loop" in spec:      # for ... in <this>
            return isinstance(node, slast.SLFor) and _u(node.expression or "").strip() == spec["loop"]
        if isinstance(spec, dict) and "text_prefix" in spec:
            # A displayable (usually text) whose first argument starts with one
            # of these, e.g. the HUD's "[t.minute:0=2] [t.wkday]...".
            prefixes = spec["text_prefix"]
            if isinstance(prefixes, basestring):
                prefixes = (prefixes,)
            return any((p or "").strip().lstrip("_(").strip("\"'u").startswith(tuple(prefixes))
                       for p in (getattr(node, "positional", None) or []))
        return False

    def _sl_insert(block, spec, new, before):
        """Find `spec` anywhere under `block` and insert `new` next to it. True if done."""
        children = getattr(block, "children", None)
        if children is not None:
            for i, child in enumerate(children):
                if _sl_match(child, spec):
                    children.insert(i if before else i + 1, new)
                    return True
                if _sl_insert(child, spec, new, before):
                    return True
        for entry in getattr(block, "entries", None) or []:
            if _sl_insert(entry[1], spec, new, before):
                return True
        sub = getattr(block, "block", None)
        if sub is not None and not isinstance(sub, list) and _sl_insert(sub, spec, new, before):
            return True
        return False

    def _make_use(loc, target, args):
        from renpy.sl2 import slast
        arginfo = None
        if args:
            arginfo = renpy.ast.ArgumentInfo([(None, a) for a in args], None, None)
        return slast.SLUse(loc, target, arginfo, None, None)

    def _apply_screen_add(mod, loc, screen, use, after, before, anchor, args, fallback):
        if anchor:
            a = store.workbench_anchors.get(anchor)
            if a is None:
                warn(mod, u"screen_add: unknown anchor '%s'." % anchor)
                return
            screen, spec, where = a
            if where == "before":
                before, after = spec, None
            else:
                after, before = spec, None
        variants = [(k, s) for k, s in renpy.display.screen.screens.items() if k[0] == screen]
        if not variants:
            warn(mod, u"screen_add: screen '%s' does not exist in this game version. That part of the mod is off." % screen)
            return
        done_any = False
        for key, scr in variants:
            ast = getattr(scr, "ast", None)
            if ast is None:
                continue                      # not an SL2 screen
            new = _make_use(loc, use, args)
            spec = before if before is not None else after
            ok = False
            if spec == "start":                 # under everything else in the screen
                ast.children.insert(0, new)
                ok = True
            elif spec is not None:
                ok = _sl_insert(ast, spec, new, before is not None)
            if not ok:
                if spec is not None and fallback == "skip":
                    warn(mod, u"screen_add: could not find the spot in '%s'. Skipped." % screen)
                    continue
                if spec is not None:
                    log(u"screen_add: spot not found in '%s', added at the end instead." % screen, mod)
                ast.children.append(new)
            done_any = True
            _modified_screens.add((key[0], key[1], ast.location))
        if done_any:
            _screen_hooks.setdefault(screen, []).append((mod, use))
            if mod:
                mod.hooks.append(u"adds '%s' to screen '%s'" % (use, screen))

    _call_serial = [0]

    def _new_call(mod, loc, target, next_node):
        _call_serial[0] += 1
        node = renpy.ast.Call(loc, target, False, None)
        node.name = ("workbench", mod.id if mod else "?", _call_serial[0])
        node.next = next_node
        renpy.game.script.namemap[node.name] = node
        return node

    def _label_exists(name):
        return name in renpy.game.script.namemap

    def _apply_call_label(mod, loc, label, target):
        nm = renpy.game.script.namemap
        node = nm.get(label)
        if node is None or not isinstance(node, renpy.ast.Label):
            warn(mod, u"call_at_label: label '%s' does not exist in this game version. That part of the mod is off." % label)
            return
        if not _label_exists(target):
            warn(mod, u"call_at_label: your label '%s' does not exist." % target)
            return
        node.next = _new_call(mod, loc, target, node.next)
        if mod:
            mod.hooks.append(u"runs '%s' at the start of label '%s'" % (target, label))

    def _apply_call_line(mod, loc, text, target, file, nth):
        if not _label_exists(target):
            warn(mod, u"call_after_line: your label '%s' does not exist." % target)
            return
        text = _u(text)
        hits = []
        for node in renpy.game.script.all_stmts or renpy.game.script.namemap.values():
            if isinstance(node, renpy.ast.Say) and text in _u(node.what):
                if file and file not in _u(node.filename):
                    continue
                if mod_for_file(node.filename) is not None:
                    continue
                hits.append(node)
        if not hits:
            warn(mod, u"call_after_line: no line containing \"%s\" found in this game version. That part of the mod is off." % text)
            return
        if len(hits) > 1 and nth is None:
            log(u"call_after_line: %d lines contain \"%s\", using the first. Pass nth= or file= to pick one." % (len(hits), text), mod)
        say = hits[(nth or 1) - 1] if (nth or 1) <= len(hits) else hits[0]
        say.next = _new_call(mod, loc, target, say.next)
        if mod:
            mod.hooks.append(u"runs '%s' after the line \"%s\"" % (target, text[:40]))

    # -- changing existing screen elements --------------------------------

    def _sl_find(block, spec):
        """(list, index) of the first element matching `spec` under `block`."""
        children = getattr(block, "children", None)
        if children is not None:
            for i, child in enumerate(children):
                if _sl_match(child, spec):
                    return children, i
                found = _sl_find(child, spec)
                if found:
                    return found
        for entry in getattr(block, "entries", None) or []:
            found = _sl_find(entry[1], spec)
            if found:
                return found
        sub = getattr(block, "block", None)
        if sub is not None and not isinstance(sub, list):
            return _sl_find(sub, spec)
        return None

    _replaced_spots = {}   # (screen, spot repr) -> mod

    def _apply_screen_replace(mod, loc, screen, spot, use, anchor, args):
        what = u"replace" if use else u"hide"
        if anchor:
            a = store.workbench_anchors.get(anchor)
            if a is None:
                warn(mod, u"screen_%s: unknown anchor '%s'." % (what, anchor))
                return
            screen, spot = a[0], a[1]
        variants = [(k, sc) for k, sc in renpy.display.screen.screens.items() if k[0] == screen]
        if not variants:
            warn(mod, u"screen_%s: screen '%s' does not exist in this game version. That part of the mod is off." % (what, screen))
            return
        key = (screen, repr(spot))
        other = _replaced_spots.get(key)
        if other is not None and other is not mod:
            msg = u"%s and %s both change the same part of the screen '%s'. %s's change wins." % (
                _owner_name(other), _owner_name(mod), screen, _owner_name(mod))
            warn(mod, msg)
            warn(other, msg)
        done = False
        for k, sc in variants:
            ast = getattr(sc, "ast", None)
            if ast is None:
                continue
            found = _sl_find(ast, spot)
            if not found:
                continue
            lst, i = found
            if use:
                lst[i] = _make_use(loc, use, args)
            else:
                del lst[i]
            done = True
            _modified_screens.add((k[0], k[1], ast.location))
        if not done:
            warn(mod, u"screen_%s: could not find that part of the screen '%s' in this game version. That part of the mod is off." % (what, screen))
            return
        _replaced_spots[key] = mod
        if mod:
            spot_name = spot if isinstance(spot, basestring) else u"an element"
            if use:
                mod.hooks.append(u"replaces %s in screen '%s' with '%s'" % (spot_name, screen, use))
            else:
                mod.hooks.append(u"hides %s in screen '%s'" % (spot_name, screen))

    # -- story menus ---------------------------------------------------------

    def _find_menu(mod, near, file, what):
        near = _u(near)
        hits = []
        for node in renpy.game.script.all_stmts or renpy.game.script.namemap.values():
            if not isinstance(node, renpy.ast.Menu):
                continue
            if file and file not in _u(node.filename):
                continue
            if mod_for_file(node.filename) is not None and mod_for_file(node.filename) is not mod:
                continue
            for caption, cond, block in node.items:
                if block is not None and near in _u(caption):
                    hits.append(node)
                    break
        if not hits:
            warn(mod, u"%s: no menu with a choice containing \"%s\" in this game version. That part of the mod is off." % (what, near))
            return None
        if len(hits) > 1:
            log(u"%s: %d menus have a choice containing \"%s\", using the first. Pass file= to pick one." % (what, len(hits), near), mod)
        return hits[0]

    def _item_index(menu, text):
        text = _u(text)
        for i, (caption, cond, block) in enumerate(menu.items):
            if block is not None and text in _u(caption):
                return i
        return None

    def _ensure_item_args(menu):
        if menu.item_arguments is None:
            menu.item_arguments = [None] * len(menu.items)

    def _kwargs_info(args):
        return renpy.ast.ArgumentInfo([(k, repr(v)) for k, v in sorted(args.items())])

    _node_serial = [0]

    def _name_node(mod, node):
        _node_serial[0] += 1
        node.name = ("workbench", mod.id if mod else "?", "n", _node_serial[0])
        renpy.game.script.namemap[node.name] = node
        return node

    def _apply_menu_add(mod, loc, near, caption, jump, call, condition, before, after, args, file):
        menu = _find_menu(mod, near, file, u"menu_add")
        if menu is None:
            return
        target = jump or call
        if not target or not _label_exists(target):
            warn(mod, u"menu_add: your label '%s' does not exist." % target)
            return
        if jump:
            node = _name_node(mod, renpy.ast.Jump(loc, jump, False))
        else:
            node = _new_call(mod, loc, call, menu.next)
        index = len(menu.items)
        if before or after:
            i = _item_index(menu, before or after)
            if i is None:
                log(u"menu_add: no choice \"%s\" to place yours next to; added at the end." % (before or after), mod)
            else:
                index = i if before else i + 1
        _ensure_item_args(menu)
        menu.items.insert(index, (_u(caption), condition or "True", [node]))
        menu.item_arguments.insert(index, _kwargs_info(args) if args else None)
        if mod:
            mod.hooks.append(u"adds the choice \"%s\" to a menu" % _u(caption))

    def _apply_menu_edit(mod, loc, near, choice, caption, condition, hide, args, file):
        menu = _find_menu(mod, near, file, u"menu_edit")
        if menu is None:
            return
        i = _item_index(menu, choice)
        if i is None:
            warn(mod, u"menu_edit: no choice \"%s\" in that menu in this game version. That part of the mod is off." % choice)
            return
        old_caption, old_cond, block = menu.items[i]
        new_cond = "False" if hide else (condition if condition is not None else old_cond)
        menu.items[i] = (_u(caption) if caption is not None else old_caption, new_cond, block)
        if args:
            _ensure_item_args(menu)
            menu.item_arguments[i] = _kwargs_info(args)
        if mod:
            if hide:
                mod.hooks.append(u"hides the choice \"%s\"" % old_caption)
            else:
                mod.hooks.append(u"changes the choice \"%s\"" % old_caption)

    _menu_screen_owner = {}

    def _apply_menu_screen(mod, loc, near, screen, file, kwargs):
        menu = _find_menu(mod, near, file, u"menu_screen")
        if menu is None:
            return
        other = _menu_screen_owner.get(id(menu))
        if other is not None and other is not mod:
            msg = u"%s and %s both restyle the same menu. %s's look wins." % (_owner_name(other), _owner_name(mod), _owner_name(mod))
            warn(mod, msg)
            warn(other, msg)
        _menu_screen_owner[id(menu)] = mod
        args = dict(kwargs)
        args["screen"] = screen
        existing = []
        if menu.arguments is not None:
            existing = [(k, v) for k, v in menu.arguments.arguments if k is not None and k not in args]
        menu.arguments = renpy.ast.ArgumentInfo(existing + [(k, repr(v)) for k, v in sorted(args.items())])
        if mod:
            mod.hooks.append(u"draws the menu with \"%s\" using its own screen '%s'" % (_u(near), screen))

    _label_owner = {}

    def _apply_override_label(mod, loc, label, replacement):
        ov = renpy.config.label_overrides
        if label in ov and _label_owner.get(label) is not mod:
            other = _label_owner.get(label)
            msg = u"Both %s and %s replace the label '%s'. Only %s wins." % (
                _owner_name(other), _owner_name(mod), label, _owner_name(mod))
            warn(mod, msg)
            if other is not None:
                warn(other, msg)
        ov[label] = replacement
        _label_owner[label] = mod
        if mod:
            mod.hooks.append(u"replaces label '%s'" % label)

    def _apply_one(item):
        kind, mod, loc, args = item
        try:
            if kind == "wrap":
                _apply_wrap(mod, loc, *args)
            elif kind == "screen_add":
                _apply_screen_add(mod, loc, *args)
            elif kind == "call_label":
                _apply_call_label(mod, loc, *args)
            elif kind == "call_line":
                _apply_call_line(mod, loc, *args)
            elif kind == "override_label":
                _apply_override_label(mod, loc, *args)
            elif kind == "screen_replace":
                _apply_screen_replace(mod, loc, *args)
            elif kind == "menu_add":
                _apply_menu_add(mod, loc, *args)
            elif kind == "menu_edit":
                _apply_menu_edit(mod, loc, *args)
            elif kind == "menu_screen":
                _apply_menu_screen(mod, loc, *args)
            elif kind == "drawer":
                _apply_drawer(mod, loc, *args)
        except Exception:
            warn(mod, u"A hook failed to install (%s). See workbench_log.txt." % kind)
            log(_u(traceback.format_exc()), mod)

    def mod_order():
        """Mod ids in the order their hooks are applied: alphabetical, except
        that a mod comes after the mods in its "load_after" and "requires"
        (so its wraps go around theirs and its screen additions come later).
        A loop between mods is broken and logged."""
        ids = sorted(mods.keys(), key=lambda k: (not mods[k].core, k.lower()))
        # Mods are named by folder; mod.json can also give an "id": accept both.
        key_of = {}
        for k, m in mods.items():
            key_of[k.lower()] = k
            key_of[_u(getattr(m, "manifest_id", k)).lower()] = k
        def keys(names):
            return [key_of[_u(n).lower()] for n in names if _u(n).lower() in key_of]
        after = dict((k, [d for d in keys(list(getattr(mods[k], "load_after", [])) + list(mods[k].requires)) if d != k]) for k in ids)
        out, state = [], {}
        def visit(k, path):
            st = state.get(k)
            if st == 2:
                return
            if st == 1:
                log(u"load_after: a loop between %s; ignoring the last step." % u" -> ".join(path + [k]))
                return
            state[k] = 1
            for d in after[k]:
                visit(d, path + [k])
            state[k] = 2
            out.append(k)
        for k in ids:
            visit(k, [])
        return out

    def apply_all():
        """Called once at init 9999."""
        global applied
        order = dict((mid, i) for i, mid in enumerate(mod_order()))
        pending = sorted(enumerate(_pending),
                         key=lambda e: (order.get(getattr(e[1][1], "id", None), -1), e[0]))
        for _i, item in pending:
            _apply_one(item)
        applied = True

        # Chain label callbacks on top of whatever the game (and old-style mods) set.
        base = renpy.config.label_callback
        if _label_fns or base is not getattr(store, "label_callback", None):
            def label_callback(name, abnormal):
                if base is not None:
                    base(name, abnormal)
                # The game's own callback does just this. A mod that set
                # config.label_callback itself may have thrown it away.
                if hasattr(store, "last_label"):
                    store.last_label = name
                went = None
                for m, fn in _label_fns:
                    to = _safe(m, fn, name, abnormal)
                    if not isinstance(to, basestring) or to == name:
                        continue
                    if not renpy.exports.has_label(to):
                        warn(m, u"on_label: there's no label '%s' to go to." % _u(to))
                    elif went is None:          # the first mod decides
                        went = to
                if went is not None:
                    context = renpy.game.context()
                    context.next_node = renpy.game.script.lookup(went)
                    context.abnormal = True
            renpy.config.label_callback = label_callback

        # Screens we modified must not be restored from Ren'Py's analysis cache,
        # which would bring back the unmodified version.
        from renpy.sl2 import slast
        def _forget_modified():
            for k in list(_modified_screens):
                slast.scache.const_analyzed.pop(k, None)
                slast.scache.not_const_analyzed.pop(k, None)
        engine_hook(slast, "load_cache", after=_forget_modified)

    # ------------------------------------------------------------------ definition tracking
    # Record which file defines each screen and image, so the report can say who
    # replaced what. This only observes; it changes nothing.

    screen_defs = {}   # name -> [filename, ...] in definition order
    image_defs = {}    # name (tuple) -> [filename, ...]

    def engine_hook(module, attr, before=None, after=None):
        """Run `before`/`after` around an engine function (module.attr).

        Ren'Py keeps its engine modules loaded across a script reload (Shift+R,
        or applying mod changes) but wipes all game code. So the engine function
        is patched only ONCE per process, and the patch uses nothing but its own
        closure. Each init just swaps in fresh before/after handlers."""
        orig_key = "_wb_orig_" + attr
        b_key = "_wb_before_" + attr
        a_key = "_wb_after_" + attr
        if orig_key not in module.__dict__:
            orig = getattr(module, attr)
            setattr(module, orig_key, orig)
            def patched(*args, **kwargs):
                h = module.__dict__.get(b_key)
                if h:
                    try:
                        h(*args, **kwargs)
                    except:
                        pass
                rv = orig(*args, **kwargs)
                h = module.__dict__.get(a_key)
                if h:
                    try:
                        h(*args, **kwargs)
                    except:
                        pass
                return rv
            setattr(module, attr, patched)
        setattr(module, b_key, before)
        setattr(module, a_key, after)

    def _record(table, key):
        fn = _u(renpy.exports.get_filename_line()[0])
        lst = table.setdefault(key, [])
        if fn in lst:
            lst.remove(fn)     # same file defining it again: keep one entry, in the latest position
        lst.append(fn)

    def _record_screen(*args, **kwargs):
        _record(screen_defs, args[0] if args else kwargs.get("name"))

    def _record_image(name, d):
        _record(image_defs, tuple(name.split()) if isinstance(name, basestring) else tuple(name))

    engine_hook(renpy.display.screen, "define_screen", before=_record_screen)
    engine_hook(renpy.exports, "image", before=_record_image)

    # ------------------------------------------------------------------ saves

    def active_mods():
        return dict((m.id, m.version) for m in mods.values() if m.enabled and not m.core)

    missing_from_save = []   # mods the loaded save was made with that are not active now

    def _after_load():
        del missing_from_save[:]
        saved = getattr(store, "workbench_save_mods", None) or {}
        now = active_mods()
        for mid in sorted(saved):
            if mid not in now:
                missing_from_save.append(mid)
        if missing_from_save:
            known = getattr(store.persistent, "workbench_mod_names", None) or {}
            names = u", ".join(_u(mods[mid].name) if mid in mods else _u(known.get(mid, mid)) for mid in missing_from_save)
            log(u"This save was made with mods that are not active now: %s" % names)
            try:
                renpy.exports.notify(u"This save used mods that are off now: %s" % names)
            except Exception:
                pass
        store.workbench_save_mods = now
        for m, fn in _load_fns:
            _safe(m, fn)

    def _on_start():
        store.workbench_save_mods = active_mods()

    renpy.config.after_load_callbacks.append(_after_load)
    renpy.config.start_callbacks.append(_on_start)

    # ------------------------------------------------------------------ enable / disable

    pending = {}       # mod id -> wanted enabled state, set from the Mods screen

    def toggle(mid):
        m = mods[mid]
        if m.core or m.removed:
            return
        want = not pending.get(mid, m.enabled)
        if want == m.enabled:
            pending.pop(mid, None)
        else:
            pending[mid] = want
        renpy.exports.restart_interaction()

    def wanted(mid):
        m = mods[mid]
        return pending.get(mid, m.enabled)

    def _set_files(mod, enable):
        problems = 0
        for root, dirs, files in os.walk(mod.abspath):
            for f in files:
                low = f.lower()
                src = os.path.join(root, f)
                if enable and low.endswith(OFF_EXT) and low[:-len(OFF_EXT)].endswith(SCRIPT_EXT):
                    dst = src[:-len(OFF_EXT)]
                elif not enable and low.endswith(SCRIPT_EXT):
                    dst = src + OFF_EXT
                else:
                    continue
                if os.path.exists(dst):
                    problems += 1
                    log(u"Not renaming %s: %s already exists." % (_u(src), _u(dst)), mod)
                    continue
                try:
                    os.rename(src, dst)
                except Exception as e:
                    problems += 1
                    log(u"Could not rename %s: %s" % (_u(src), _u(e)), mod)
        return problems

    def apply_changes():
        if not needs_reload():
            return
        in_game = not getattr(store, "main_menu", True)
        for mid, want in sorted(pending.items()):
            m = mods[mid]
            if not want and in_game:
                for fn in m.cleanup:
                    _safe(m, fn)
                _forget_enabled(m.id)      # on_enable runs again next time
                if "_purge_mod" in globals():
                    _purge_mod(m.id)       # its items and perks (wb_items.rpy)
            _set_files(m, want)
            log(u"%s switched %s" % (m.name, u"on" if want else u"off"), m)
        pending.clear()
        renpy.exports.reload_script()

    # ------------------------------------------------------------------ version checks

    def _vtuple(v):
        return tuple(int(x) for x in re.findall(r"\d+", _u(v)))

    def _check_game_version(mod):
        spec = (mod.game_version or u"").strip()
        if not spec:
            return
        cur = _vtuple(renpy.config.version)
        for part in spec.split(","):
            part = part.strip()
            m = re.match(r"(>=|<=|==|>|<)?\s*([\d.]+)", part)
            if not m:
                continue
            op, ver = m.group(1) or ">=", _vtuple(m.group(2))
            n = len(ver)
            c = cur[:n]
            ok = {">=": c >= ver, "<=": c <= ver, "==": c == ver, ">": c > ver, "<": c < ver}[op]
            if not ok:
                warn(mod, u"Made for game version %s, you have %s." % (spec, renpy.config.version))
                return

    def check_mods():
        active = set(m.id for m in mods.values() if m.enabled)
        ids = {}
        for m in mods.values():                 # by mod.json id or folder name, any case
            ids[_u(m.id).lower()] = m
            ids[_u(getattr(m, "manifest_id", m.id)).lower()] = m
        for m in mods.values():
            if not m.enabled:
                continue
            _check_game_version(m)
            for r in m.requires:
                other = ids.get(_u(r).lower())
                if other is None or not other.enabled:
                    warn(m, u"Needs the mod '%s', which is %s." % (r, u"off" if other else u"not installed"))
            for c in m.conflicts:
                other = ids.get(_u(c).lower())
                if other is not None and other.enabled:
                    warn(m, u"Does not work together with '%s', which is on." % other.name)

default workbench_save_mods = None
