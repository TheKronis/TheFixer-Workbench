# Workbench crash report: when the game crashes inside a mod's code, Ren'Py's
# error screen gets a panel at the top saying which mod it was, with a button
# that switches that mod off and reloads. Players then know it's the mod, not
# the game, and can carry on playing without it.
#
# This can't help with a mod that has a syntax error: Ren'Py stops before any
# mod (Workbench included) runs. Those show up on Ren'Py's "parse errors"
# screen, which already names the file.

init -1000 python in workbench:

    _FILE_RE = re.compile(r'File "([^"]+)", line (\d+)')

    def crash_mods(*texts):
        """Mods whose files appear in a traceback, the one closest to the
        error first. Workbench's own files are only blamed if nothing else is."""
        found = []
        for text in texts:
            if text is None:
                continue
            if not isinstance(text, basestring):
                try:
                    text = u"\n".join(_u(t) for t in text)
                except Exception:
                    text = _u(text)
            for path, line in _FILE_RE.findall(_u(text)):
                m = mod_for_file(path.replace(chr(92), "/"))
                if m is not None:
                    found.append(m)
        found.reverse()                      # the last frame is closest to the error
        out = []
        for m in found:
            if m not in out:
                out.append(m)
        blamed = [m for m in out if not m.core]
        return blamed or out

    def crash_disable(mid):
        m = mods.get(mid)
        if m is None or m.core:
            return
        _set_files(m, False)
        log(u"%s was switched off from the error screen." % m.name, m)

    screen_add("_exception", "workbench_crash_panel", before={"positional": "fmt_short"}, fallback="skip")


# Used inside Ren'Py's own error screen, so `short`, `full` and
# `reload_action` are that screen's values (no parameter list on purpose).
screen workbench_crash_panel:
    $ wb_blame = workbench.crash_mods(short, full)
    if wb_blame:
        $ wb_mod = wb_blame[0]
        frame:
            background Solid("#7d2e50")
            padding (22, 16)
            xfill False
            yfill False
            xsize 1500
            ysize None
            vbox:
                spacing 10
                text "This error comes from the mod \"[wb_mod.name!q]\"." size 32 bold True color "#ffffff" xmaximum 1450
                if wb_mod.core:
                    text "That's Workbench itself. Please report it with workbench_log.txt." size 22 color "#ffe0ee" xmaximum 1450
                else:
                    text "It's the mod, not the game. Switch it off to keep playing, and send its author this error and workbench_log.txt (next to the game's .exe)." size 22 color "#ffe0ee" xmaximum 1450
                    if len(wb_blame) > 1:
                        $ wb_also = u", ".join(m.name for m in wb_blame[1:])
                        text "Also involved: [wb_also!q]" size 20 color "#ffc0dd" xmaximum 1450
                    null height 4
                    if reload_action:
                        textbutton "Switch \"[wb_mod.name!q]\" off and reload":
                            background Solid("#ffffff") hover_background Solid("#ffd0e8")
                            padding (18, 8)
                            text_color "#5a1e3a" text_hover_color "#5a1e3a" text_size 24 text_bold True
                            action [Function(workbench.crash_disable, wb_mod.id), reload_action]
                    else:
                        textbutton "Switch \"[wb_mod.name!q]\" off (then restart the game)":
                            background Solid("#ffffff") hover_background Solid("#ffd0e8")
                            padding (18, 8)
                            text_color "#5a1e3a" text_hover_color "#5a1e3a" text_size 24 text_bold True
                            action Function(workbench.crash_disable, wb_mod.id)
        null height 16
