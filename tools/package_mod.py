#!/usr/bin/env python3
"""Workbench mod packager.

Builds a zip players can extract straight into the game folder:

    python package_mod.py "path/to/TheFixer/game/mods/MyMod"

produces MyMod-<version>.zip containing game/mods/MyMod/...

Runs the checker first and stops on errors (use --force to package anyway).
Leaves out compiled .rpyc files (Ren'Py rebuilds them; use --with-rpyc to keep
them), backups, caches and switched-off files.
"""

import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_mod  # noqa: E402

SKIP_DIRS = {"__pycache__", "_backups", ".git", ".vscode", ".idea"}
SKIP_EXT = (".wbdisabled", ".bak", ".orig", ".tmp", ".pyc", ".pyo")


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    force = "--force" in argv
    with_rpyc = "--with-rpyc" in argv
    if len(args) != 1:
        print(__doc__)
        return 2
    folder = os.path.abspath(args[0]).rstrip("/\\")
    name = os.path.basename(folder)

    errors = check_mod.check(folder)
    print()
    if errors and not force:
        print("Not packaging: fix the errors above, or use --force.")
        return 1

    version = "0"
    try:
        with open(os.path.join(folder, "mod.json"), encoding="utf-8") as f:
            version = json.load(f).get("version", "0")
    except Exception:
        pass

    out = os.path.join(os.getcwd(), "%s-%s.zip" % (name.replace(" ", "_"), version))
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, dirs, files in os.walk(folder):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not d.startswith("."))
            for f in sorted(files):
                if f.startswith(".") or f.endswith(SKIP_EXT) or (f.endswith(".rpyc") and not with_rpyc):
                    continue
                p = os.path.join(root, f)
                arc = "game/mods/%s/%s" % (name, os.path.relpath(p, folder).replace("\\", "/"))
                z.write(p, arc)
                count += 1
    print("Wrote %s (%d files). Players extract it into the game folder." % (out, count))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
