# Changelog

## 0.4.0-beta

- Saves survive a deleted mod: a save made with a mod whose folder is now gone loads instead of failing (the mod's own classes become stand-ins that keep their data), the player is moved out of places that no longer exist, the mod's screens are hidden, and jumps to its labels go back to the map. Re-saving and reinstalling the mod both work.
- Quests: `quest` adds a quest to the diary's quest log, with objectives that tick off one by one; `quest_start`, `quest_next`, `quest_complete`, `quest_step`, `quest_active`, `quest_done`. Removed cleanly when the mod is switched off.
- `check_game()` lists every screen, class, label and image Workbench relies on and which are missing; runs by itself when the game version changes.
- New example mod: Coffee Run (place, item, shop, perk, quest, random event).
- Locations: mod places are filed under the district the game expects (e.g. Revel for the commercial district), so walking there works with the game's music and map.
- Items: if a mod adds the `<id>_action` label in an update, items already in saves pick it up.
- Pictures for items, perks, places and quests can be the name of an image the game has.
- Fixes: warnings no longer repeat after each load; the "mods that are off now" notice shows mod names.
- Docs: the inventory calls (`take` gives, `use` / `drop` remove) were the wrong way round in the examples.

## 0.3.0-beta

First public beta.

- Content: `item`, `shop_add`, `perk` and `location` create new items, shop stock, perks and walkable places. Workbench adds them to saves (old ones too) and removes them cleanly when the mod is switched off; a player standing in a removed place is moved back to its entry.
- `random_event` adds your labels to the game's random events, with a fixed or changing weight, at any of the game's event pickers.
- Crash panel: the error screen names the mod an error comes from, with a button to switch that mod off and reload.
- Console: `list_shops()`, `list_event_pickers()`, `get(id)`, `at(id)`.

## 0.2.0

- Drawers: `drawer_add` puts buttons into the game's drawers (hourglass, bed, every NPC's talk button...), and `action_button(...).drawer_add(...)` gives a mod button its own drawer. `list_drawers()` in the console.

- Action-bar buttons from mods go after the player's own actions (the game's buttons keep their places on the pink frame), and get the game's dark circle behind their icon.

- Helpers: `action_button`, `diary_stat`, `on_minute` / `on_hour` / `on_day` (once per hour/day passed, also when time is skipped), `setting` (options in the Mods screen, saved in persistent data).
- Change existing UI: `screen_replace`, `screen_hide`, `menu_add`, `menu_edit`, `menu_screen` (story menus such as the bus destinations).
- Developer tools for the Shift+O console: `dump_screen`, `find_line`, `find_menu`, `list_anchors`.
- The Mods screen notices mods added or removed while it's open.
- Ali, the game's mechanic, reports on your mods (game assets used by name, with the developer's permission).
- Spare Change example rewritten with the helpers; template updated.

## 0.1.0 - first version

- Mods screen in the main menu, styled like the game's diary, with Ali (the game's mechanic) reporting on your mods.
- Switch mods on and off in-game; new and removed mod folders are noticed while the screen is open.
- Report of what every mod changes (screens, functions, images), including classic mods, and conflicts between mods.
- Hooks: `screen_add`, `wrap`, `call_at_label`, `call_after_line`, `override_label`, `on_label`, `on_load`, `on_start`, `on_disable`.
- Anchors for the travel action bar, location tiles, main menu, and diary pages.
- Template mod, example mod (Spare Change), docs, mod checker and packager.
