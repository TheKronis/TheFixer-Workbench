# Conventions

A short list of rules. Follow them and your mod works next to everyone else's. The Mods screen and `tools/check_mod.py` point out where they're broken.

## 1. Install to `game/mods/<YourMod>/`

One folder per mod, with a `mod.json`. Not straight into `game/`, and never on top of the game's files.

## 2. Prefix everything

Every name your mod creates starts with your mod's id: `mymod_`.

```renpy
default mymod_counter = 0          # not: default counter = 0
screen mymod_panel():              # not: screen panel():
label mymod_scene:                 # not: label scene:
def mymod_helper():                # not: def helper():
```

Two mods both defining `counter` or `panel` silently break each other.

## 3. Use the helpers first

`action_button`, `diary_stat`, `on_day` / `on_hour` / `on_minute` and `setting` cover what most mods need, and they can't clash with other mods. Reach for screens and wraps when they don't.

## 4. Add to screens, don't copy them

Use `workbench.screen_add` to put your content into a game screen. Copying a whole screen (`screen travel_screen():` in your mod) means:

- only one mod's copy can win; the others' changes to that screen vanish,
- your copy freezes the screen as it was in the game version you copied, so game updates to it are lost.

If there's no anchor for your spot, use `after=` / `before=` or ask for one. If you really must replace a screen, say so in your mod's description.

## 5. Wrap functions, don't replace them

Use `workbench.wrap`. Redefining a game function (`def pc_set_outfit(...)` in your mod) throws away the game's version *and* every other mod's wrapper.

Without Workbench, the classic polite way is:

```renpy
init 100 python:
    mymod_original_game_tick = game_tick
    def game_tick():
        mymod_on_tick()
        return mymod_original_game_tick()
```

## 6. Use your folder, not a hardcoded path

`workbench.here()` instead of `"mods/My Mod/images/x.png"`.

## 7. Don't set engine callbacks directly

`config.label_callback = ...` overwrites the game's own callback. Use `workbench.on_label`. For lists like `config.after_load_callbacks`, `append`, never assign.

## 8. Fail softly

If something you hook into might be missing, check before using it, and log instead of crashing:

```renpy
init 100 python:
    if hasattr(store, "some_game_thing"):
        ...
    else:
        workbench.log("some_game_thing is missing, feature X is off")
```

Workbench's own hooks already do this for you.

## 9. Be kind to saves

See [Save safety](save-safety.md). In short: `default` your variables, register an `on_disable` cleanup, and test loading an old save.

## 10. Version your mod

Bump `version` in `mod.json` with every release, and set `game_version` to the game version you tested.
