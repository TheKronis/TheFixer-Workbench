# Porting an existing mod

Classic mods work with Workbench as they are. Porting is optional; it makes your mod compatible with other mods and resistant to game updates. Do it step by step. Each step works on its own.

## Step 1: folder and mod.json (5 minutes)

Move the mod to `game/mods/<YourMod>/` and add a `mod.json` ([format](api.md#modjson)). Players now see your name, version and description in the Mods screen.

If your code has paths like `"My_Mod/images/x.png"`, replace the folder part with `workbench.here()`:

```renpy
init -1 python:
    MYMOD_DIR = workbench.here()

image bg_mymod_room = Transform(MYMOD_DIR + "images/bg_room.png", xysize=(1920, 1080))
```

## Step 2: see what Workbench says

Open the Mods screen and click your mod. "What it changes" lists every screen you replace, every function you replace or wrap, and every image you swap. That's your porting list.

## Step 3: copied screens → `screen_add`

The biggest win. A copied screen usually differs from the game's in one or two lines. Find them, move them into a small screen of your own, and delete the copy.

**Before** (copy of the whole diary screen, to add one line on the stats page):

```renpy
screen qlog():
    default stats_tab = 1
    image "diary_ui_bg"
    hbox anchor (0, 0) pos (875,100) spacing 4:
        use diary_button("bio", name, 1)
        ...
    elif stats_screen_tab == 2:
        use qlog_stats()
        use mymod_diary_stats()           # <- the only change
    ...
```

**After:**

```renpy
init 100 python:
    workbench.screen_add(anchor="diary_stats", use="mymod_diary_stats")
```

Same for the rest of the [anchors](anchors.md). For the two most common cases there are one-liners that need no screen at all: `workbench.action_button(...)` for an action-bar button and `workbench.diary_stat(...)` for a diary line.

**Tracking days by hand?** Many mods wrap `game_tick` and compare `t.day` to notice a new day. `workbench.on_day(fn)` does that for you, including when several days are skipped at once.

Some changes aren't additions, like moving or hiding something the game shows. Keep those copies for now and ask for an anchor or a hook.

## Step 4: replaced functions → `wrap`

**Before:**

```renpy
init 900 python:
    def pc_set_outfit(outfit=None, ignore_naked=False):
        ...  # the game's code, copied and changed
```

**After:** decide what you actually change: the input, the result, or something on the side.

```renpy
init 100 python:
    def mymod_set_outfit(original, outfit=None, ignore_naked=False):
        if outfit is not None:
            outfit = mymod_pick_variant(outfit)    # your change: pick another variant
        return original(outfit, ignore_naked)

    workbench.wrap("pc_set_outfit", mymod_set_outfit)
```

Hand-made wraps (`orig = game_tick; def game_tick(): ...; return orig()`, or `orig = PlayerStats.preg_day; PlayerStats.preg_day = mine`) already chain properly. Moving them to `workbench.wrap` is a nice-to-have: they're applied last, so they survive other mods redefining the function.

### Other hand-made hooks, and what replaces them

| In a classic mod | With Workbench |
|---|---|
| `Klass.method = mine` (keeping the old one to call) | `workbench.wrap("Klass.method", fn)` |
| `rent_tick = my_rent_tick` (a full replacement) | `workbench.wrap("rent_tick", fn)`, not calling `original` |
| `Time.month = property(...)` | `workbench.wrap("Time.month", fn)` (properties work) |
| `config.start_callbacks.append(fn)` / `after_load_callbacks` | `workbench.on_start(fn)` / `workbench.on_load(fn)` |
| A screen in `config.overlay_screens` with a button at a fixed spot | `workbench.action_button(...)` in the action bar |
| A status window opened from such a button | `workbench.diary_page(...)`: a page in the diary's Mods tab |
| An overlay that paints over part of the game's UI | `workbench.screen_replace(anchor=..., use=...)` |
| A constant players are told to edit in the .rpy | `workbench.setting(...)`, changed in the Mods screen |

Plain Ren'Py stays as it is: `default`, `image`, your own screens and labels work the same inside `game/mods/YourMod/`.

## Step 5: saves

Add an `on_disable` cleanup for anything your mod puts into the game's lists. See [Save safety](save-safety.md).

## Step 6: check

```
python tools/check_mod.py game/mods/YourMod
```
