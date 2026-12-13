# Tools

Two small scripts in `tools/`. They need Python 3 and nothing else.

## check_mod.py

Reads a mod and points out what breaks compatibility. Changes nothing.

```
python tools/check_mod.py "TheFixer/game/mods/MyMod"
```

| Level | Means | Examples |
|---|---|---|
| **ERROR** | Breaks the game or other mods. Fix before releasing. | `config.label_callback = ...`, assigning instead of appending to `config.after_load_callbacks` |
| **WARN** | Works alone, breaks next to other mods or after game updates. | A copied game screen, a replaced game function, names without your prefix, hardcoded folder paths, missing `mod.json` |
| **TIP** | Worth knowing. | Hand-made function wraps, editing Ren'Py internals, `.rpyc` without source |

It works on mods that don't use Workbench too, so you can run it on an existing mod before porting it.

Your naming prefix is your mod's `id`. A long id can name a shorter one: `"prefix": "mp"` in `mod.json`. Functions inside `init python in <namespace>` blocks live in their own namespace and are never flagged.

The checker knows the game's screen and function names from `tools/game_names.json` (names only, from The Fixer 0.3.6.04). Regenerate it after a big game update.

## package_mod.py

Builds a release zip players extract straight into the game folder.

```
python tools/package_mod.py "TheFixer/game/mods/MyMod"
```

- Writes `MyMod-<version>.zip` (version from `mod.json`) in the current folder, containing `game/mods/MyMod/...`.
- Runs the checker first and stops on errors. `--force` packages anyway.
- Leaves out `.rpyc` files (Ren'Py compiles them on first start; `--with-rpyc` keeps them), backups, caches, and switched-off files.
