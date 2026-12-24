# Workbench

A mod loader and modding SDK for **The Fixer** (Ren'Py 7.5).

> **Beta.** Works with The Fixer 0.3.6.04, 0.3.6.57 and 0.3.7.0. After a game update, `workbench.check_game()` in the console lists anything that moved. Expect rough edges; please report them in the Issues.

- **For players:** a **MODS** button in the main menu. See every installed mod, switch them on and off without touching files, and get told when two mods step on each other.
- **For modders:** hook into the game without copying its screens or code. Your mod keeps working next to other mods, and you get a clear message instead of a crash when a game update moves something.

Workbench is free and open source (MIT). What you build with it is up to you.

---

![The Mods screen](docs/img/mods-screen.jpg)

## Install (players)

1. Download the latest release.
2. Extract it into the game folder, so you end up with `TheFixer/game/mods/00_workbench/`.
3. Start the game. **MODS** is in the main menu.

Install other mods into `game/mods/<ModName>/` (older mods that go straight into `game/` work too). Open the Mods screen while you add or remove folders and it notices them; press **APPLY** to load the changes.

**Uninstall:** delete `game/mods/00_workbench/`. Workbench changes none of the game's files.

## The Mods screen

- **Square** next to a mod: switch it on or off. Press **APPLY** to restart the scripts (a few seconds, your game stays where it was).
- **Click a mod** to see its version, author, description and *what it changes*: which game screens it replaces, which functions it wraps, which images it swaps. This works for older mods without Workbench support too.
- **Ali**, the game's own mechanic, tells you when something needs a look: two mods replacing the same screen, a mod built for another game version, a missing requirement.
- **When a mod crashes**, the error screen names the mod it came from, with a button to switch it off and reload.
- **Deleted a mod?** Saves made with it still load. Its things are taken out of the save, and you're moved back if you were standing somewhere it added.
- Problems are also written to `workbench_log.txt` next to the game's `.exe`. Include it when you report a bug to a mod author, or [open an issue](https://github.com/TheKronis/TheFixer-Workbench/issues/new/choose) for Workbench itself.

## Start modding

Copy `template/game/mods/MyMod` into your game's `game/mods/`, rename it, and start the game. The template has a working example of every hook, each one commented.

```renpy
init 100 python:
    workbench.action_button("images/icon.png", "Do the thing", mymod_do)   # a button in the action bar
    workbench.drawer_add("npc_robin", "images/gift.png", "Give a gift", mymod_gift)  # a button in Robin's drawer
    workbench.diary_stat("Things done", "[mymod_count]")                  # a line in the diary
    workbench.diary_page("mymod_page", "My mod", "mymod_page_screen")     # a whole diary page
    workbench.hairstyle("mymod_braid", "Braid", "hair/braid")              # a hairstyle at the mirror
    workbench.fringe("mymod_curtain", "Curtain bangs", "hair/curtain")     # a fringe at the mirror
    workbench.accessory("mymod_shades", "glasses", "SHADES", "...", "images/shades.png", "acc/shades")
    workbench.scene("mymod_yoga", "scenes/yoga")                           # a scene picture from a folder of layers
    workbench.on_day(mymod_new_day)                                       # code every new day
    MYMOD_PRICE = workbench.setting("price", "Price", 5, minimum=1)       # an option in the Mods screen

    workbench.item("mymod_cookie", "Cookie", "Still warm.", "images/cookie.png")        # a new item
    workbench.shop_add("shop_milk", "mymod_cookie", 3)                                   # sold in a shop
    workbench.perk("mymod_rush", "Sugar rush", "Too many cookies.", "images/rush.png")  # a new perk
    workbench.location("mymod_cafe", "Cafe", "dis_commercial", "loc_commercial", "images/cafe.png")  # a new place
    workbench.clothes("mymod_tee", "top", "BAND TEE", "Faded.", "clothes/icon.png", "clothes/tee")   # clothes
    workbench.npc("mymod_jess", "Jess", "Moreau", bio="A runner.", where=lambda: "loc_park")       # a character
    workbench.quest("mymod_errand", "An errand", "Ali needs a part.", ["Find it.", "Bring it back."])  # a quest
    workbench.job("mymod_dogs", "Dog walker", "Walk the dogs.", "loc_park", pay=12, hours=(7, 12))   # a job
    workbench.shop("mymod_stall", "Flea market", "loc_market", items=["mymod_cookie"])             # a shop
    workbench.random_event("mymod_found_wallet", 100)                                   # a random event

    workbench.menu_add("Travel to the lake", "Travel to my place", jump="mymod_place")  # a new bus stop
    workbench.call_after_line("Some words of dialogue", "mymod_scene")                  # add a scene
    workbench.wrap("game_tick", mymod_tick)                                             # hook any function
```

In the game, **Shift+O** opens the console: `workbench.dump_screen("travel_screen")`, `workbench.find_line("words")` and `workbench.find_menu("words")` show you where to hook in, no unpacking the game needed.

Read next:

| | |
|---|---|
| [Getting started](docs/getting-started.md) | Your first mod in ten minutes |
| [API reference](docs/api.md) | Every Workbench function |
| [Anchors](docs/anchors.md) | Named spots in the game's screens |
| [Conventions](docs/conventions.md) | The rules that keep mods compatible |
| [Save safety](docs/save-safety.md) | Not breaking players' saves |
| [Porting an existing mod](docs/porting.md) | Moving a classic mod onto Workbench |
| [Tools](docs/tools.md) | Mod checker and packager |

**[Multiplayer](multiplayer/)**, a full mod built on Workbench: see each other in the same places, chat, and give each other items and money while everyone plays their own story.

Example mods:

- [`examples/SpareChange`](examples/SpareChange): an action-bar button, a diary line, a daily reset and a setting, in 30 lines with no screens.
- [`examples/CoffeeRun`](examples/CoffeeRun): a new café with a barista to talk to, a coffee item sold in a shop and at the café's own counter, a perk that wears off, a quest, a random event that starts it, and a barista job.

![Coffee Run: a mod place with its own shop, job and character (action bar, right)](docs/img/coffee-run.jpg)

## Compatibility

- The Fixer 0.3.6.x (Ren'Py 7.5.3, Python 2.7).
- Classic mods (no `mod.json`, no Workbench calls) keep working exactly as before. Workbench only observes them.
- Only `wb_anchors.rpy` knows about The Fixer's screens. When an update renames one, that file gets a fix and every mod using the anchor keeps working.

## Licence

MIT, see [LICENSE](LICENSE). The Fixer, its characters and its assets belong to its developer; Workbench ships none of them. It refers to the game's own images by name (Ali, the diary frame, the speech bubble...), so they come from the player's copy of the game. Ali appears in the Mods screen with the developer's permission.
