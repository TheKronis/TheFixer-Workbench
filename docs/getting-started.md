# Getting started

Your first Workbench mod: a button in the game's action bar. About ten minutes.

## What you need

- The Fixer 0.3.6.x with Workbench installed (`game/mods/00_workbench/`).
- A text editor. VS Code with the Ren'Py extension is nice, Notepad works too.

No Ren'Py SDK, no unpacking the game. The game ships with developer mode on, so **Shift+R** reloads your scripts while it runs.

## 1. Copy the template

Copy `template/game/mods/MyMod` to `TheFixer/game/mods/`, then rename:

- the folder: `MyMod` → `CoffeeBreak`
- the file: `mymod.rpy` → `coffeebreak.rpy`
- inside the file, search and replace `mymod` → `coffeebreak` and `MYMOD` → `COFFEEBREAK`
- `mod.json`: set `id`, `name`, `author`, `description`

The prefix (`coffeebreak_`) goes in front of every name your mod creates: variables, screens, labels, functions. That's what keeps your mod from clashing with the game and with other mods.

## 2. Start the game

Open the main menu → **MODS**. Your mod is in the list with your name and description. Load a save: a new **+** button is in the action bar at the bottom. Click it.

Made a change to your `.rpy`? Press **Shift+R**. Ren'Py reloads the scripts and puts you back where you were.

## 3. Make it yours

Change what the button does:

```renpy
init 100 python:
    def coffeebreak_use():
        player.add_money(-3)                        # the game's own money popup
        show_notif_popup("A coffee. Much better.")  # the game's own notification

    workbench.action_button("images/action_mymod.png", "Have a coffee", coffeebreak_use)
```

More one-liners from the template: `workbench.diary_stat(...)` puts a line in the diary, `workbench.on_day(...)` runs code every new day, `workbench.setting(...)` adds an option to the Mods screen, and `workbench.item(...)`, `perk(...)`, `location(...)` and `random_event(...)` add new things to the world.

`player`, `t` (the clock), `show_notif_popup`, `loc_cur` and the rest of the game's functions are all available.

To find your way around, press **Shift+O** in the game to open the console and try:

- `workbench.dump_screen("travel_screen")`: what's in a screen, and where you can hook in
- `workbench.find_line("some words")`: where a line of dialogue is
- `workbench.find_menu("Travel to")`: a story menu and all its choices

For the game's full code, its scripts are packed in `scripts.rpa`; tools like `unrpa` extract them for reading.

Replace `images/action_mymod.png` with your own icon: **57 × 57 px, white on transparent**, like the game's action icons.

## 4. Add a scene

Labels are scenes. Write one, end it with `return`, and hook it in:

```renpy
init 100 python:
    workbench.call_at_label("some_game_label", "coffeebreak_scene")

label coffeebreak_scene:
    "I could really use a coffee."
    return
```

When the game reaches `some_game_label`, your scene plays first, then the game continues. If the game label doesn't exist (renamed in an update), that hook switches itself off and the Mods screen tells the player. Nothing crashes.

## 5. Check and share

```
python tools/check_mod.py "TheFixer/game/mods/CoffeeBreak"
python tools/package_mod.py "TheFixer/game/mods/CoffeeBreak"
```

The checker points out common problems (see [Tools](tools.md)). The packager builds `CoffeeBreak-1.0.0.zip` with the right folder layout, so players just extract it into the game folder.

## Where next

- [API reference](api.md): every hook in detail
- [Anchors](anchors.md): every spot you can add to
- [Conventions](conventions.md) and [Save safety](save-safety.md): read these before releasing
