# Workbench anchors - named spots in The Fixer's screens that mods can hook into.
#
# This is the ONLY game-specific file in Workbench. When a game update renames a
# screen, fix the entry here and every mod that uses the anchor keeps working.
#
# Format: "anchor name": (screen, spot, "after" or "before")
#   spot = the name of a screen the target screen `use`s,
#          or dict(keyword=("property", "value")) to match a displayable.
#
# Usage in a mod:
#   workbench.screen_add(anchor="travel_actions", use="my_mod_button")

define workbench_anchors = {
    # Main menu and game menu button list (New Game, Load, Options...).
    "main_menu_buttons":  ("navigation", {"keyword": ("auto", "patreon_%s")}, "after"),

    # The action bar at the bottom of the travel screen. The pink frame is a
    # fixed image: location actions sit inside it (x=655), and the player's own
    # actions start at x=980 with the hourglass on the frame's curved end. Mod
    # buttons go after the player's actions, where the row already runs past the
    # frame, so the game's buttons stay where the frame expects them.
    "travel_actions":     ("travel_screen", "travel_screen_pc_actions", "after"),

    # The game's NPC talk buttons (Robin, Dani...): mod NPCs' buttons go after them.
    "travel_talk":        ("travel_screen_actions", "travel_screen_talk_actions", "after"),

    # The row of location tiles (Bus stop, Kitchen...).
    "travel_locations":   ("travel_screen", "travel_screen_locs", "after"),

    # The minutes and date in the top bar ("37 Monday 24 Winter", after the
    # hour and ":"). Replace it to show your own date: screen_replace(anchor=
    # "hud_date", use="my_date"). In the cell at the Haven the game shows
    # "??" instead and your screen isn't used. Style your text with
    # style "workbench_hud_text" to look like the game's.
    "hud_date":           ("right_menu", {"text_prefix": ("[t.minute", "[currMinutes]")}, "after"),

    # The top bar's stats, after the last one (intelligence): hud_stat.
    "hud_stats":          ("right_menu", "right_menu_button_int", "after"),

    # The perk cheat menu, before the game's list of perks: perk_cheat. The
    # loop is also there in mods' own versions of this screen (Swiss Food).
    "perk_cheats":        ("perk_cheats_screen", {"loop": "perk_list"}, "before"),

    # Diary (qlog) tabs.
    "diary_bio":          ("qlog", "qlog_bio", "after"),
    "diary_stats":        ("qlog", "qlog_stats", "after"),
    "diary_people":       ("qlog", "qlog_people", "after"),
    "diary_quests":       ("qlog", "qlog_questlog", "after"),

    # The row of diary tab buttons, before the close button: Workbench puts
    # its "Mods" tab here (see workbench.diary_page).
    "diary_tabs":         ("qlog", "diary_button_close", "before"),
    # Under the diary's frame, over its background: where a diary page goes.
    "diary_page":         ("qlog", {"positional": '"diary_ui_frame"'}, "before"),
}

# The top bar's text, as the game draws the time and date.
style workbench_hud_text:
    font "BRLNSB.TTF"
    size 42
    color "#f7f7f7"
    yalign 0.5
