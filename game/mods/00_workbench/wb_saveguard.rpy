# Workbench save guard - loading saves after a mod was deleted.
#
# Switching a mod off in the Mods screen is safe: the mod's code is still
# there and Workbench (and the mod's on_disable) clean the save up. Deleting a
# mod's folder is different: a save made with it can still hold things only
# that mod defined. Ren'Py then refuses to load the save at all, or crashes
# right after. This file catches those cases:
#
#   - objects of the mod's own classes (and references to its functions):
#     the save can't even be read. Workbench reads it again with stand-ins
#     for what's missing, so the rest of the save loads.
#   - the player saved in the middle of the mod's scene: the story position
#     is gone. Workbench sends the player back to the map.
#   - a screen the mod was showing: dropped.
#
# What the player sees: a short notice naming what was missing. Details go
# to workbench_log.txt.

init -1000 python in workbench:

    import sys, types
    import __builtin__ as _bi     # the store's dict/object are Ren'Py's revertable ones
    import pickle as _pickle
    try:
        import cStringIO as _sio
    except ImportError:
        import StringIO as _sio

    # Plain Python dicts: the store's {} is a rollback-aware dict, and a load
    # rolls those back.
    missing_from_save_load = _bi.dict()    # "module.name" -> times seen, for the last load
    _stubs = _bi.dict()                    # (module, name) -> stand-in class

    class MissingFromSave(_bi.object):
        """Stand-in for an object whose class came from a mod that's gone.
        Keeps the object's data, does nothing, and can be saved again."""
        def __setstate__(self, state):
            if isinstance(state, tuple) and len(state) == 2:
                d = _bi.dict(state[0] or {})
                d.update(state[1] or {})
                state = d
            if isinstance(state, _bi.dict):
                self.__dict__.update(state)
        def __call__(self, *args, **kwargs):
            return None
        def __repr__(self):
            return "<missing %s>" % type(self).__name__

    def _nat(s):
        """A native (byte) string, which Python 2's type() and modules want."""
        return s.encode("utf-8") if not isinstance(s, bytes) else s

    def _stub(module, name):
        key = "%s.%s" % (module, name)
        missing_from_save_load[key] = missing_from_save_load.get(key, 0) + 1
        # Ren'Py's store modules keep their variables in renpy.python.store_dicts;
        # that's where pickle finds store.<name>.
        target = renpy.python.store_dicts.get(module)
        if target is None:
            mod = sys.modules.get(module)
            if mod is None:
                mod = types.ModuleType(_nat(module))
                sys.modules[module] = mod
            target = mod.__dict__
        existing = target.get(name)
        if isinstance(existing, type) and issubclass(existing, MissingFromSave):
            return existing
        cls = _stubs.get((module, name))
        if cls is None:
            cls = type(_nat(name), (MissingFromSave,), {_nat("__module__"): _nat(module)})
            _stubs[(module, name)] = cls
        # Put it where pickle will look for it when the game saves again.
        # The plain dict.__setitem__ skips Ren'Py's change tracking, so the stand-in
        # isn't itself written into the save as a variable.
        _bi.dict.__setitem__(target, _u(name), cls)
        return cls

    def _restore_stubs():
        """Finishing a load resets the store, which drops the stand-ins; put
        them back so the game can save again."""
        for (module, name), cls in _stubs.items():
            target = renpy.python.store_dicts.get(module)
            if target is not None and name not in target:
                _bi.dict.__setitem__(target, _u(name), cls)

    class _TolerantUnpickler(_pickle.Unpickler):
        def find_class(self, module, name):
            try:
                return _pickle.Unpickler.find_class(self, module, name)
            except Exception:
                if not (module == "store" or module.startswith("store.")):
                    raise
                return _stub(module, name)

    def _tolerant_loads(data, orig):
        missing_from_save_load.clear()
        rv = _TolerantUnpickler(_sio.StringIO(data)).load()
        log(u"This save holds things from mods that are gone; loaded with stand-ins for: %s"
            % u", ".join(u"%s (%d)" % (k, v) for k, v in sorted(missing_from_save_load.items())))
        return rv

    def _install_save_guard():
        """Patch renpy.loadsave.loads once per process: a normal load is
        untouched; only when it fails is the save read again tolerantly."""
        ls = renpy.loadsave
        if "_wb_orig_loads" not in ls.__dict__:
            orig = ls.loads
            ls._wb_orig_loads = orig
            def loads(data):
                try:
                    return orig(data)
                except Exception:
                    fallback = ls.__dict__.get("_wb_loads_fallback")
                    if fallback is None:
                        raise
                    return fallback(data, orig)
            ls.loads = loads
        ls._wb_loads_fallback = _tolerant_loads

    _install_save_guard()

    # -- after loading: places, scenes and screens of deleted mods ---------------

    def _bg_exists(loc):
        name = _u(getattr(loc, "name", u"") or u"")
        cands = [u"bg_" + name]
        if name.startswith(u"loc_"):
            cands.append(u"bg_" + name[4:])
        return any(renpy.exports.has_image(c) for c in cands)

    def _fallback_place(bad):
        """Somewhere sensible to put the player when the place they're in is
        gone: where they came from, the area's main spot, or home."""
        for var in ("loc_from", "loc_fromfrom"):
            l = getattr(store, var, None)
            if l is not None and l is not bad and _bg_exists(l):
                return l
        hub = getattr(getattr(bad, "district", None), "_hub", None)
        hub = getattr(store, hub, None) if isinstance(hub, basestring) else hub
        if hub is not None and hub is not bad and _bg_exists(hub):
            return hub
        return getattr(store, "loc_bedroom", None)

    def _rescue_place():
        """The player is in a place whose picture is gone (a deleted mod's
        place, Workbench-made or not): move them somewhere that exists."""
        here = getattr(store, "loc_cur", None)
        if here is None or not hasattr(here, "name") or _bg_exists(here):
            return None
        back = _fallback_place(here)
        if back is None:
            return None
        for var in ("loc_cur", "loc_from", "loc_fromfrom", "loc_want"):
            if getattr(store, var, None) is here:
                setattr(store, var, back)
        if getattr(back, "district", None) is not None:
            store.dis_cur = back.district
        log(u"The player was in '%s', which no longer exists; moved to '%s'." % (_u(here.name), _u(back.name)))
        return back

    def _hide_missing_screens():
        gone = []
        ctx = renpy.game.context()
        for layer, sls in list(ctx.scene_lists.layers.items()):
            for sle in list(sls):
                d = sle.displayable
                name = getattr(d, "screen_name", None)
                if name and renpy.display.screen.get_screen_variant(name[0]) is None:
                    try:
                        renpy.exports.hide_screen(name[0], layer=layer)
                    except Exception:
                        pass
                    gone.append(_u(name[0]))
        if gone:
            log(u"Hid screen(s) from mods that are gone: %s" % u", ".join(gone))
        return gone

    def _remember_mod_labels():
        """While a mod is installed, note its labels (in persistent data, not
        the save), so a jump to one after the mod is deleted can be caught."""
        if renpy.store.persistent.workbench_mod_labels is None:
            renpy.store.persistent.workbench_mod_labels = {}
        if renpy.store.persistent.workbench_mod_names is None:
            renpy.store.persistent.workbench_mod_names = {}
        per_mod = {}
        for name, node in renpy.game.script.namemap.items():
            if not isinstance(name, basestring) or name.startswith("_"):
                continue
            m = mod_for_file(_u(getattr(node, "filename", u"")).replace(chr(92), "/"))
            if m is not None and not m.core:
                per_mod.setdefault(m.id, []).append(name)
        for m in mods.values():
            if m.core:
                continue
            renpy.store.persistent.workbench_mod_names[m.id] = _u(m.name)
            if m.id in per_mod:
                renpy.store.persistent.workbench_mod_labels[m.id] = sorted(per_mod[m.id])

    def _missing_label(name):
        """config.missing_label_callback: a jump to a label of a mod that's
        gone goes back to the map instead of crashing."""
        known = renpy.store.persistent.workbench_mod_labels or {}
        for mid, labels in known.items():
            if name in labels and mid not in mods:
                log(u"The story tried to go to '%s' from the mod '%s', which is gone; back to the map." % (name, mid))
                return "travel" if renpy.exports.has_label("travel") else None
        prev = _prev_missing_label[0]
        return prev(name) if prev else None

    _prev_missing_label = [None]
    if getattr(renpy.config, "missing_label_callback", None) is not _missing_label:
        _prev_missing_label[0] = getattr(renpy.config, "missing_label_callback", None)
        if _prev_missing_label[0] is not None and getattr(_prev_missing_label[0], "__name__", "") == "_missing_label":
            _prev_missing_label[0] = None
        renpy.config.missing_label_callback = _missing_label

    def _saveguard_after_load():
        _restore_stubs()
        _rescue_place()
        _hide_missing_screens()

    renpy.config.after_load_callbacks.append(_saveguard_after_load)

default persistent.workbench_mod_labels = None
default persistent.workbench_mod_names = None
