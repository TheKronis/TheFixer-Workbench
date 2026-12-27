#!/usr/bin/env python3
"""Workbench mod checker.

Reads a mod folder and points out things that break compatibility with the
game or other mods. Nothing is changed.

    python check_mod.py "path/to/TheFixer/game/mods/MyMod"

Exit code 1 if there are errors, 0 otherwise. Needs only Python 3.
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))

ERR, WARN, TIP = "ERROR", "WARN ", "TIP  "

LIST_CALLBACKS = ("after_load_callbacks", "start_callbacks", "overlay_screens",
                  "interact_callbacks", "periodic_callbacks", "character_callback")


class Report(object):
    def __init__(self):
        self.items = []

    def add(self, level, where, msg):
        self.items.append((level, where, msg))

    def show(self):
        order = {ERR: 0, WARN: 1, TIP: 2}
        for level, where, msg in sorted(self.items, key=lambda i: (order[i[0]], i[1])):
            print("%s  %s%s" % (level, (where + ": ") if where else "", msg))
        errors = sum(1 for i in self.items if i[0] == ERR)
        warns = sum(1 for i in self.items if i[0] == WARN)
        print()
        print("%d error(s), %d warning(s), %d tip(s)." % (errors, warns, len(self.items) - errors - warns))
        return errors


def load_game_names():
    try:
        with open(os.path.join(HERE, "game_names.json"), encoding="utf-8") as f:
            data = json.load(f)
        return set(data.get("screens", [])), set(data.get("functions", [])), data.get("game_version", "?")
    except Exception:
        return set(), set(), "?"


def read_scripts(folder):
    scripts = {}
    compiled_only = []
    for root, dirs, files in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("__pycache__", "_backups")]
        names = set(files)
        for f in files:
            p = os.path.join(root, f)
            rel = os.path.relpath(p, folder).replace("\\", "/")
            if f.endswith(".rpy"):
                with open(p, encoding="utf-8", errors="replace") as fh:
                    scripts[rel] = fh.read()
            elif f.endswith(".rpyc") and f[:-1] not in names:
                compiled_only.append(rel)
    return scripts, compiled_only


def python_blocks(source):
    """(start_line, base_indent, lines, namespace) for every `init python` / `python` block.
    namespace is the X of `python in X`, or None."""
    lines = source.splitlines()
    i = 0
    while i < len(lines):
        m = re.match(r"^(\s*)(init(\s+-?\d+)?\s+)?python(\s+early)?(\s+in\s+\w+)?(\s+hide)?\s*:", lines[i])
        if m:
            head = len(m.group(1).expandtabs())
            block = []
            j = i + 1
            while j < len(lines):
                l = lines[j]
                if l.strip() and len(l) - len(l.lstrip()) <= head:
                    break
                block.append(l)
                j += 1
            body = [l for l in block if l.strip()]
            base = min(len(l) - len(l.lstrip()) for l in body) if body else head + 4
            ns = m.group(5).split()[-1] if m.group(5) else None
            yield i + 1, base, block, ns
            i = j
        else:
            i += 1


def prefixed(n, prefix):
    """mymod_x, MYMOD_X, and game-style names like loc_mymod_x / bg_mymod_x
    (the game looks some names up by their first word, so that's fine)."""
    low = n.lower()
    return low.startswith(prefix + "_") or re.match(r"^[a-z]+_%s_" % re.escape(prefix), low) is not None


def guess_prefix(scripts):
    """The prefix most of the mod's own names already use, e.g. "swiss"."""
    counts = {}
    total = 0
    for src in scripts.values():
        for m in re.finditer(r"^\s*(?:default|define|screen|label|def)\s+([A-Za-z]\w*)", src, re.M):
            n = m.group(1)
            if "_" not in n:
                continue
            total += 1
            first = n.split("_", 1)[0].lower()
            counts[first] = counts.get(first, 0) + 1
    if not counts:
        return None
    best = max(counts, key=counts.get)
    return best if counts[best] * 2 >= total else None


def check(folder):
    r = Report()
    folder = os.path.abspath(folder)
    name = os.path.basename(folder.rstrip("/\\"))
    if not os.path.isdir(folder):
        print("Not a folder: %s" % folder)
        sys.exit(2)

    game_screens, game_funcs, game_version = load_game_names()

    # --- mod.json -------------------------------------------------------------
    prefix = None
    mj = os.path.join(folder, "mod.json")
    if not os.path.exists(mj):
        r.add(WARN, "mod.json", "missing. Players will only see the folder name in the Mods screen. Copy it from the template.")
    else:
        try:
            with open(mj, encoding="utf-8") as f:
                data = json.load(f)
            for key in ("id", "name", "version", "author", "description"):
                if not data.get(key):
                    r.add(WARN, "mod.json", "no \"%s\"." % key)
            mid = data.get("id", "")
            if mid and not re.match(r"^[a-z][a-z0-9_]*$", mid):
                r.add(WARN, "mod.json", "id \"%s\" should be lowercase letters, digits and _ only (it's also your naming prefix)." % mid)
            if mid:
                prefix = mid.lower()
            if data.get("prefix"):
                prefix = str(data["prefix"]).lower()      # a shorter naming prefix than the id
            if not data.get("game_version"):
                r.add(TIP, "mod.json", "add \"game_version\" (e.g. \">=%s\") so players get a warning on other versions." % game_version)
        except ValueError as e:
            r.add(ERR, "mod.json", "is not valid JSON: %s" % e)

    # --- location -------------------------------------------------------------
    parent = os.path.basename(os.path.dirname(folder))
    if parent != "mods":
        r.add(WARN, "", "the mod is not inside game/mods/. Install it as game/mods/%s/." % name)

    scripts, compiled_only = read_scripts(folder)
    if not scripts and not compiled_only:
        r.add(ERR, "", "no .rpy files found.")
    for c in compiled_only:
        r.add(TIP, c, "compiled without its .rpy source. Shipping the .rpy lets players and other modders read it.")

    if not prefix:
        prefix = guess_prefix(scripts) or re.sub(r"[^a-z0-9_]", "", name.lower())

    uses_workbench = False
    unprefixed = {}

    for rel, src in sorted(scripts.items()):
        if "workbench." in src:
            uses_workbench = True

        # names the mod creates
        for kind, rx in (("default", r"^default\s+([\w.]+)"),       # store-level only, not screen-local
                         ("define", r"^\s*define\s+([\w.]+)"),
                         ("screen", r"^\s*screen\s+(\w+)"),
                         ("label", r"^\s*label\s+([\w.]+)"),
                         ("image", r"^\s*image\s+(\w+)"),
                         ("transform", r"^\s*transform\s+(\w+)"),
                         ("style", r"^\s*style\s+(\w+)")):
            for m in re.finditer(rx, src, re.M):
                n = m.group(1)
                if n.startswith(("config.", "gui.", "persistent.", "_")):
                    continue
                line = src.count("\n", 0, m.start()) + 1
                if kind == "screen" and n in game_screens:
                    r.add(WARN, "%s:%d" % (rel, line),
                          "replaces the game's whole screen '%s'. Other mods' changes to it are lost, and game updates to it too. "
                          "Use workbench.screen_add() to add to it instead (see docs/anchors.md)." % n)
                    continue
                if not prefixed(n, prefix):
                    unprefixed.setdefault(kind, []).append((n, "%s:%d" % (rel, line)))

        # functions
        for start, base, block, ns in python_blocks(src):
            text = "\n".join(block)
            if ns:
                continue        # `init python in <ns>`: its own namespace, can't clash
            for k, l in enumerate(block):
                m = re.match(r"^(\s*)def\s+(\w+)\s*\(", l)
                if not m or len(m.group(1).expandtabs()) != base:
                    continue
                fn = m.group(2)
                where = "%s:%d" % (rel, start + 1 + k)
                if fn in game_funcs:
                    if re.search(r"=\s*%s\s*$" % re.escape(fn), text, re.M):
                        r.add(TIP, where, "wraps the game's %s() by hand. That chains fine; workbench.wrap('%s', ...) also survives other mods redefining it." % (fn, fn))
                    else:
                        r.add(WARN, where, "replaces the game's %s() completely. Every other mod's change to it is lost. Use workbench.wrap('%s', fn)." % (fn, fn))
                elif not prefixed(fn, prefix):
                    unprefixed.setdefault("function", []).append((fn, where))

        # engine callbacks
        for m in re.finditer(r"^\s*config\.(\w+)\s*=", src, re.M):
            key = m.group(1)
            line = src.count("\n", 0, m.start()) + 1
            if key == "label_callback":
                r.add(ERR, "%s:%d" % (rel, line), "sets config.label_callback. The game and other mods use it too, and lose theirs. Use workbench.on_label(fn).")
            elif key in LIST_CALLBACKS:
                r.add(ERR, "%s:%d" % (rel, line), "assigns config.%s, which throws away the game's and other mods' entries. Use config.%s.append(...)." % (key, key))

        # hardcoded own folder (comments ignored)
        code = re.sub(r"(?m)^\s*#.*$", "", src)
        code = "\n".join(l.split("  # ")[0] for l in code.split("\n"))
        for m in re.finditer(r"[\"']((?:mods/)?%s/[^\"']*)[\"']" % re.escape(name), code):
            line = code.count("\n", 0, m.start()) + 1
            r.add(WARN, "%s:%d" % (rel, line), "hardcoded path \"%s\". Use workbench.here() + \"...\" so the folder can be renamed." % m.group(1))

        # engine internals
        for pat, what in (("renpy.display.screen.screens", "edits Ren'Py's screen registry directly"),
                          ("renpy.game.script", "edits the game script directly")):
            if pat in src:
                r.add(TIP, rel, "%s. That can break when the game or Workbench changes; ask for a hook if you need this." % what)

    for kind, items in sorted(unprefixed.items()):
        shown = ", ".join("%s (%s)" % i for i in items[:4])
        more = "" if len(items) <= 4 else " and %d more" % (len(items) - 4)
        r.add(WARN, "", "%d %s name(s) without the '%s_' prefix: %s%s." % (len(items), kind, prefix, shown, more))

    if not uses_workbench:
        r.add(TIP, "", "this mod doesn't use Workbench yet. It still works; see docs/porting.md for the benefits.")

    print("Checking %s  (prefix: %s_, game names from %s)" % (folder, prefix, game_version))
    print()
    return r.show()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(1 if check(sys.argv[1]) else 0)
