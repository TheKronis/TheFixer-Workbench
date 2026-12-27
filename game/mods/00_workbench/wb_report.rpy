# Workbench report - works out what every mod changes, including mods that do
# not use Workbench at all, and which mods step on each other.
# It only reads; nothing here changes how the game or mods behave.

init -1000 python in workbench:

    report = []        # (level, text) for the whole install; level is "ok", "info" or "warn"

    def _kind(filename):
        if not filename or is_engine_file(filename):
            return "engine", None
        m = mod_for_file(filename)
        if m is not None:
            return "mod", m
        return "game", None

    def _python_nodes():
        stmts = renpy.game.script.all_stmts or renpy.game.script.namemap.values()
        for node in stmts:
            if isinstance(node, renpy.ast.Python) and getattr(node, "code", None) is not None:
                yield node

    _DEF = re.compile(r"^([ \t]*)def\s+(\w+)\s*\(", re.M)
    _ATTR_SET = re.compile(r"^[ \t]*([A-Za-z_]\w*)\.(\w+)\s*=\s*(\S+)", re.M)

    def _top_level_defs(source):
        lines = [l for l in source.splitlines() if l.strip() and not l.strip().startswith("#")]
        if not lines:
            return []
        base = len(lines[0]) - len(lines[0].lstrip())
        return [name for indent, name in _DEF.findall(source) if len(indent.expandtabs()) == base]

    def build_report():
        del report[:]

        # --- screens -----------------------------------------------------------
        for name, files in sorted(screen_defs.items()):
            if len(files) < 2:
                continue
            kinds = [_kind(f) for f in files]
            winner_kind, winner_mod = kinds[-1]
            mods_in = []
            for k, m in kinds:
                if k == "mod" and m not in mods_in:
                    mods_in.append(m)
            replaced_someone = any(m is not winner_mod for k, m in kinds[:-1])
            if winner_kind == "mod" and winner_mod is not None and not winner_mod.core and replaced_someone:
                winner_mod.hooks.append(u"replaces the whole screen '%s' (full copy)" % name)
            losers = [m for m in mods_in if m is not winner_mod and not m.core]
            for m in losers:
                if winner_kind == "mod":
                    msg = u"%s and %s both replace the screen '%s'. Only %s's version is used, so %s's changes to it are lost." % (
                        m.name, winner_mod.name, name, winner_mod.name, m.name)
                    warn(m, msg)
                    warn(winner_mod, msg)
                    report.append(("warn", msg))

        # --- images ------------------------------------------------------------
        for key, files in sorted(image_defs.items()):
            if len(files) < 2:
                continue
            kinds = [_kind(f) for f in files]
            winner_kind, winner_mod = kinds[-1]
            name = u" ".join(key)
            mods_in = []
            for k, m in kinds:
                if k == "mod" and m not in mods_in:
                    mods_in.append(m)
            if winner_kind == "mod" and winner_mod is not None and not winner_mod.core:
                if any(k != "mod" for k, m in kinds[:-1]):
                    winner_mod.hooks.append(u"replaces the image '%s'" % name)
            for m in mods_in:
                if m is not winner_mod and winner_kind == "mod" and not m.core:
                    msg = u"%s and %s both replace the image '%s'. %s's version is used." % (m.name, winner_mod.name, name, winner_mod.name)
                    warn(m, msg)
                    warn(winner_mod, msg)
                    report.append(("warn", msg))

        # --- functions and methods (from the Python source of every block) ------
        game_defs = set()
        mod_sources = {}
        for node in _python_nodes():
            k, m = _kind(node.filename)
            src = _u(node.code.source)
            if k == "game":
                game_defs.update(_top_level_defs(src))
            elif k == "mod" and not m.core:
                mod_sources.setdefault(m, []).append(src)

        label_setters = []      # (mod, keeps the one that was there before)
        replacers = {}   # function name -> [mods that replace it without chaining]
        for m, sources in mod_sources.items():
            src = u"\n".join(sources)
            for name in sorted(set(_top_level_defs(src))):
                if name not in game_defs:
                    continue
                if re.search(r"=\s*%s\s*$" % re.escape(name), src, re.M):
                    m.hooks.append(u"wraps %s() (by hand)" % name)
                else:
                    m.hooks.append(u"replaces %s() completely" % name)
                    replacers.setdefault(name, []).append(m)
            for cls, attr, value in _ATTR_SET.findall(src):
                obj = getattr(store, cls, None)
                if obj is None or not hasattr(obj, "__dict__") or cls in ("config", "store", "persistent", "renpy", "workbench", "self"):
                    continue
                import inspect
                if not inspect.isclass(obj):
                    continue
                if re.search(r"=\s*%s\.%s\s*$" % (re.escape(cls), re.escape(attr)), src, re.M):
                    m.hooks.append(u"wraps %s.%s() (by hand)" % (cls, attr))
                else:
                    m.hooks.append(u"patches %s.%s" % (cls, attr))
            if re.search(r"^\s*config\.label_callback\s*=", src, re.M):
                m.hooks.append(u"runs code at every label (config.label_callback)")
                label_setters.append((m, len(re.findall(r"config\.label_callback\b(?!\s*=[^=])", src)) > 0))
            if "renpy.display.screen.screens" in src or "renpy.game.script" in src:
                m.hooks.append(u"edits Ren'Py internals directly")

        # The game's own callback is safe (see on_label in wb_core), but of two
        # mods that both set it, one can lose its code.
        if len(label_setters) > 1:
            for m, keeps in label_setters:
                if not keeps:
                    msg = u"Sets config.label_callback, and so does %s. One of them may not work fully. For the mod's author: use workbench.on_label() instead." % (
                        u", ".join(x.name for x, k in label_setters if x is not m))
                    warn(m, msg)
                    report.append(("warn", u"%s: %s" % (m.name, msg)))

        for name, ms in replacers.items():
            if len(ms) > 1:
                msg = u"%s all replace %s() completely. Only the last one loaded works." % (u", ".join(x.name for x in ms), name)
                for x in ms:
                    warn(x, msg)
                report.append(("warn", msg))

        # --- wrapped through Workbench and replaced by hand: order matters -------
        for target, ms in _wrapped.items():
            if target in replacers:
                for x in ms:
                    if x is not None:
                        log(u"%s wraps %s(), which %s replaces by hand. The wrap is applied last, so both work." % (
                            x.name, target, u", ".join(r.name for r in replacers[target])), x)

        # --- summary -----------------------------------------------------------
        active = [m for m in mods.values() if m.enabled and not m.core]
        for m in active:
            m.hooks = _dedupe(m.hooks)
        if not active:
            report.append(("info", u"No mods active."))
        elif not any(m.warnings for m in active):
            report.append(("ok", u"%d mod%s active, no problems found." % (len(active), u"" if len(active) == 1 else u"s")))

        for m in sorted(mods.values(), key=lambda x: x.path):
            state = u"on" if m.enabled else u"off"
            log(u"%s %s (%s) %s" % (m.name, m.version, state, u"legacy" if m.legacy else u""), m)
            for h in m.hooks:
                log(u"  - " + h, m)
            for w in m.warnings:
                log(u"  ! " + w, m)

    def _dedupe(items):
        seen = set()
        out = []
        for i in items:
            if i not in seen:
                seen.add(i)
                out.append(i)
        return out
