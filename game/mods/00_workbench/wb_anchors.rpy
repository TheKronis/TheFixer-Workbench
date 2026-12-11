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

    # Diary (qlog) tabs.
    "diary_bio":          ("qlog", "qlog_bio", "after"),
    "diary_stats":        ("qlog", "qlog_stats", "after"),
    "diary_people":       ("qlog", "qlog_people", "after"),
    "diary_quests":       ("qlog", "qlog_questlog", "after"),
}
