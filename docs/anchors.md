# Anchors

Anchors are named spots in The Fixer's screens. Use them with `screen_add`:

```renpy
init 100 python:
    workbench.screen_add(anchor="travel_actions", use="mymod_button")
```

Anchors are the only part of Workbench that knows the game's screen names. When a game update moves something, the anchor gets fixed in Workbench and every mod using it keeps working. If you hardcode a screen name instead, your mod has to be fixed by hand.

## The list

| Anchor | Where | Typical use |
|---|---|---|
| `travel_actions` | The action bar at the bottom of the travel screen, after the player's own actions (wait, search...). The game's buttons keep their places on the pink frame. | Buttons: 61 px circle, see below |
| `travel_talk` | After the game's "Talk to" buttons (Robin, Dani...), among the place's own actions. | Talk buttons; `workbench.npc` puts its buttons here |
| `travel_locations` | After the row of location tiles (Bus stop, Kitchen...). | Extra location tiles |
| `hud_date` | The minutes and date in the top bar ("37 Monday 24 Winter", after the hour and ":"). Use with `screen_replace`. | Your own calendar or date format |
| `hud_stats` | The top bar, after the last stat (intelligence). | Workbench's mod stats; use `workbench.hud_stat` |
| `perk_cheats` | The perk cheat menu, before the game's perks. | Use `workbench.perk_cheat` |
| `main_menu_buttons` | The main menu / game menu button list, after Patreon. | Menu entries (Workbench's MODS button lives here) |
| `diary_bio` | Diary, bio page. | Text about the character |
| `diary_stats` | Diary, stats page. | Your own counters |
| `diary_people` | Diary, people page. | |
| `diary_quests` | Diary, quest log page. | |
| `diary_tabs` | The diary's row of tab buttons, before the close button. | Workbench's Mods tab; use `workbench.diary_page` |
| `diary_page` | Under the diary's frame, over its background. | Workbench's mod pages; use `workbench.diary_page` |

For a line on the diary's stats page, use `workbench.diary_stat(...)`: every mod's lines are stacked together so they don't overlap. Diary pages are full screens with fixed positions, so if you add your own screen there, give it a `pos`.

## Matching the game's look

**Top-bar text:** `style "workbench_hud_text"` is the game's font, size and colour there. A different date:

```renpy
screen mymod_date():
    text "[t.minute:0=2] [mymod_date_text]" style "workbench_hud_text"

init 100 python:
    workbench.screen_replace(anchor="hud_date", use="mymod_date")
```

**Action-bar button:** use `workbench.action_button(...)` ([API](api.md#helpers)); it draws the button in the game's style for you. If you need something custom, this is what it does:

```renpy
screen mymod_button():
    frame padding (0, 0) xysize (61, 61) background None:
        add (MYMOD_DIR + "images/backdrop.png") anchor (0.5, 0.5) align (0.5, 0.5)  # dark circle: black, 75% opacity
        add (MYMOD_DIR + "images/icon.png") anchor (0.5, 0.5) align (0.5, 0.5)      # 57 px, white symbol
        imagebutton auto "action_button_%s":
            action [workbench.tip_clear(), Function(mymod_use)]
            hovered workbench.tip_on("What this does")
            unhovered workbench.tip_off()
```

**Text:** headings use `font "BRLNSB.TTF"` (Berlin Sans, size 30-42), body text is the default font at size 22-24, grey `#9a9a9a` for small print, pink `#e066a3` as the accent.

**Notifications:** `show_notif_popup("text")`: the game's pink banner.

## When there's no anchor for what you need

Use `screen` with `after` / `before` (see [API](api.md#screens)) and ask for an anchor: open an issue with the screen and spot. If it's useful to others, it gets added.

## For Workbench maintainers

Anchors live in `game/mods/00_workbench/wb_anchors.rpy`:

```renpy
"travel_actions": ("travel_screen", "travel_screen_pc_actions", "after"),
```

`(screen, spot, "after" or "before")`, where the spot is the name of a screen the target `use`s, or `{"keyword": ("property", "value")}`. After a game update, run the game with Workbench and check `workbench_log.txt` for anchors that weren't found.
