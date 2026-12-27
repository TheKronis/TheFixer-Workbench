# Changelog

## 0.10.1-beta

Suggested by Swiss:

- The menu's buttons (New Game, Load, Options...) work while the Mods screen is open, and **MODS** closes it again.

Fixes:

- A mod that sets `config.label_callback` itself no longer breaks the game's own use of it, so it isn't marked "Needs a look" for that anymore. Only two such mods together still are.

## 0.10.0-beta

- Works with The Fixer 0.3.7.0 (Honey update, part 1).
- `fringe`: new fringes at the mirror, with their shadow and a picture for the diary. Scenes draw a game fringe of your choice (`scene_look`), or your own (`scene_art`). Also `set_fringe`, `fringe_on`, `fringes`.
- `accessory`: glasses, chokers, masks, earrings and navel rings for the vanity. Earrings get their own tab, and leave the tattoo parlour's piercings alone.
- `scene`: a new scene picture from a folder of layers, matched to her skin, hair, fringe, clothes and accessories by file name.
- `hairstyle`: `fringe=` for a style with a fringe of its own, `scene_art=` for your own back hair in scenes and the diary.
- `perk(..., when=fn)`: a perk she has exactly while your function says so.
- `setting`: numbers with a wide range get a slider, and can be typed. Settings are now at the top of a mod's page, above what it changes.
- `on_label`: return a label's name to go there instead.
- `export_hair_template` also exports the fringes.
- Fix: with a mod that brings its own perk cheat menu, `perk_cheat` rows of other mods showed in the corner of the screen.
- Fix: a mod's `scene_art` could be hidden behind the scene's own fallback picture.

## 0.9.0-beta

Suggested by Swiss:

- `hud_stat`: a mod's own stat in the top bar, with icon, value, tooltip and an optional click. Two fit in the bar; more go in a list behind a **+**.
- `perk_cheat`: a row in the perk cheat menu with your own + and - code, without copying the screen. (Perks made with `perk` were in the menu already.)
- `on_location_enter`, `on_location_leave`: code when the player arrives at or leaves a place, optionally playing a scene first.
- `on_enable`: code that runs once per save, the first time it's played with the mod. The counterpart of `on_disable`.

Also:

- New anchors `hud_stats` and `perk_cheats`.
- Docs: hairstyle pictures are 517x980, not 554x980.

## 0.8.1-beta

- Fix: with a mod hairstyle, the diary's picture of her and about 36 scenes stopped with "Not a displayable: None" (they only have hair pictures for the game's styles). A mod style is now drawn there as its `scene_look` (`hairstyle(..., scene_look="bun")`, loose by default), and a removed mod's style as loose.

## 0.8.0-beta

- Clothes in scenes: `clothes(..., scene_look="item_top_19")` draws a mod piece like a game piece in every scene picture that knows it (dancing, the beach, jobs, photo shoots...); `scene_art={scene: picture}` gives a scene your own picture. `list_scenes(slot)` lists the scenes and what they draw.
- Hairstyles: `hairstyle(id, name, art)` adds a style to the mirror's cycle, drawn from back and neck pictures per hair length and tinted with her hair colour. `set_hairstyle`, `hairstyles()`, `export_hair_template()`. A save with a removed mod's style goes back to loose hair. Works on 0.3.6.04 and 0.3.6.57.

## 0.7.0-beta

- Diary pages: `diary_page` gives a mod its own page in the diary, under a new **Mods** tab next to the game's tabs (only there while a mod has a page). `open_diary_page(id)` opens it from a button.
- `wrap` works on properties (`"Time.month"`, `"Time.wkday"`...): `fn(original, self)` for reading, `setter=fn(original, self, value)` for setting.
- New anchor `hud_date`: the minutes and date in the top bar, for `screen_replace`. The style `workbench_hud_text` matches the game's top-bar text on 0.3.6.04 and 0.3.6.57.
- New text matcher for screen spots: `{"text_prefix": ...}`.
- `check_game()` no longer reports an anchor as missing after a mod replaced it.
- Porting guide: a table of hand-made hooks (method swaps, overlays, start callbacks) and their Workbench versions.
- Coffee Run example 1.2.0: a "Café" diary page.
- Fix: on The Fixer 0.3.6.57, Ali in the Mods screen was missing her hair and beanie (they're a separate layer there now).

## 0.6.0-beta

- Jobs: `job` adds a job to the diary's Jobs list with a "Work a shift" button at the workplace during work hours: pay (fixed or with tips), hours passing, tiredness, one shift a day, an optional scene. `job_hire`, `job_quit`, `job_shifts`.
- Shops: `shop` adds a shop of your own at a place, opened in the game's shop screen, with opening hours and days, restocked every morning. `shop_add` works on mod shops and with mod clothes.
- Clothes: hats and gloves, and parts drawn elsewhere on the body (behind the hair, sleeves on each arm), with the game's arm poses. On 0.3.6.57 Workbench uses the game's own drawing of clothes numbered 1000 and up.
- Coffee Run example: the barista job and the café counter.
- Multiplayer 0.1.1: works with The Fixer 0.3.6.57 (tooltips). Needs Workbench 0.5.2 or newer.

## 0.5.2-beta

- Works with The Fixer 0.3.6.57 (dev) as well as 0.3.6.04:
  - Tooltips: the game now shows them with `TravelTooltip`. New helpers `tip_on(text)`, `tip_off()`, `tip_clear()` use whichever the game has; Workbench's own buttons and Multiplayer use them.
  - Districts now list places as objects instead of names; mod places are added and removed in whichever form the game uses.
- `check_game()` is checked against 0.3.6.57.
- `random_event(..., where="loc_park")`: an event only at one place (or a list of places).
- `"load_after"` in `mod.json`: your hooks are applied after those mods' (wraps go around theirs). `requires` implies it. `workbench.mod_order()` shows the order. `requires`, `conflicts` and `load_after` accept folder names as well as ids.

## 0.5.1-beta

- `screen_add(..., before="start")` puts a screen first in the target screen, under the rest of it.
- check_mod: `"prefix"` in `mod.json` for a shorter naming prefix; functions inside `init python in <namespace>` aren't flagged.
- New: the **Multiplayer** mod (`multiplayer/`), built on Workbench.

## 0.5.0-beta

- Characters: `npc` adds a character built like the game's own: love and lust, a diary page with portrait and "Location", a "Talk to" button where they are (with a drawer), `<id>_here()`, and `<id>.name "..."` dialogue that adds them to the diary.
- Clothes: `clothes` adds a wardrobe piece (top, bottom, outfit, pants, bra, socks, coat, bodysuit), drawn on the player in the wardrobe's colours from your pictures, with pregnancy and breast-size variants, and counted by the game's appropriateness rules. `export_clothes_template` copies the game's pictures of a piece to draw over.
- Both are save-safe: switching the mod off takes them out of the diary, the character lists, every outfit, the wardrobe and the shops.
- New anchor `travel_talk` (after the game's talk buttons). Button tooltips can be functions.
- Coffee Run example: Theo the barista.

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
