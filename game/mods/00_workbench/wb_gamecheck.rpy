# Workbench game check - after a game update, finds what moved.
#
# Workbench and its anchors rely on a list of the game's screens, classes,
# labels and images. check_game() looks each of them up in the running game
# and says which are missing, so fixing Workbench for a new game version is a
# list to work through instead of a hunt.
#
#   workbench.check_game()     in the Shift+O console; also written to
#                              workbench_log.txt
#
# It also runs by itself at startup when the game's version is not the one
# Workbench was last checked against, and anything missing shows up as a
# warning on Workbench in the Mods screen.

init -1000 python in workbench:

    TESTED_GAME_VERSION = "0.3.6.57"     # also checked: 0.3.6.04

    # name -> what Workbench uses it for
    GAME_SCREENS = {
        "navigation": "the MODS button in the main menu",
        "_exception": "the crash panel",
        "travel_screen": "action buttons, location tiles",
        "travel_button": "location tiles for mod places",
        "qlog": "diary lines and pages",
        "qlog_questlog": "mod quests in the diary",
    }
    GAME_CLASSES = {
        "Item": "workbench.item",
        "PerkClass": "workbench.perk",
        "Location": "workbench.location",
        "District": "workbench.location",
        "Inventory": "shop_add, removing items",
        "Quest": "workbench.quest",
        "Goal": "workbench.quest",
        "Stage": "workbench.quest",
        "Questlog": "workbench.quest",
        "QuestClass": "workbench.quest",
        "Npc": "workbench.npc",
        "Clothes": "workbench.clothes",
    }
    GAME_FUNCTIONS = {
        "Time.minute_trigger": "on_minute / on_hour / on_day",
        "WeightedChoice": "workbench.random_event",
        "travel_walk": "walking to mod places",
        "show_notif_popup": "notifications",
        "npc_here_check": "workbench.npc (where they are)",
        "get_clothing_filename": "workbench.clothes",
        "clothing_alpha_transform": "workbench.clothes (see-through)",
        "top_primary_colour_transform": "workbench.clothes (colours)",
        "get_outfit_class": "workbench.clothes",
        "hair_cycle_front": "workbench.fringe (the mirror)",
        "get_hair_front_cg_filename": "workbench.fringe (the diary picture)",
        "accessories_primary_colour_transform": "workbench.accessory (colours)",
        "skin_base_colour_transform": "workbench.scene",
        "hair_colour_transform": "workbench.scene",
    }
    GAME_LABELS = {
        "travel": "returning to the map after mod scenes",
        "item_none_action": "using mod items",
        "random_event_picker_generic_tombola": "random_event (the generic picker)",
    }
    GAME_IMAGES = {
        "diary_ui_bg": "the Mods screen",
        "diary_ui_frame": "the Mods screen",
        "diary_button_menu_large_idle": "the Mods screen tabs",
        "diary_button_icon_return": "the Mods screen back button",
        "menuselect_hover": "the MODS menu button",
        "ali_base": "Ali in the Mods screen",
        "ali_outfit_mech_preg_0": "Ali in the Mods screen",
        "ali_face_neutral": "Ali in the Mods screen",
        "ali_face_happy": "Ali in the Mods screen",
        "ali_face_worried": "Ali in the Mods screen",
        "action_arrow": "drawer tabs on mod buttons",
        "action_talk": "talk buttons of mod characters",
        "pc": "mod clothes (the player's picture)",
        "pc_hair_fringe_layer": "workbench.fringe",
        "pc_glasses_front": "workbench.accessory",
    }
    GAME_FILES = {
        "gui/bubble_speech.webp": "Ali's speech bubble",
    }
    # Exist only once a game is started or loaded.
    GAME_SAVE_NAMES = {
        "log": "workbench.quest",
        "quests": "workbench.quest",
        "item_list": "workbench.item",
        "player": "perks",
        "inv": "items",
        "loc_cur": "workbench.at, locations",
        "dis_cur": "locations",
        "npc_all": "workbench.npc",
        "diary_people_list": "workbench.npc",
        "wardrobe": "workbench.clothes",
        "item_clothes_list": "workbench.clothes",
    }

    def _store_lookup(dotted):
        obj = store
        for part in dotted.split("."):
            obj = getattr(obj, part, None)
            if obj is None:
                return None
        return obj

    def _game_checks(in_game=None):
        """[(ok, area, name, used for)] for everything Workbench relies on."""
        if in_game is None:
            in_game = getattr(store, "item_list", None) is not None and not getattr(store, "main_menu", True)
        out = []
        def add(ok, area, name, why):
            out.append((bool(ok), area, _u(name), _u(why)))

        for name, why in sorted(GAME_SCREENS.items()):
            add(renpy.exports.get_screen(name) is not None or renpy.display.screen.get_screen_variant(name) is not None, "screen", name, why)

        for anchor, (screen, spot, where) in sorted(store.workbench_anchors.items()):
            sc = renpy.display.screen.get_screen_variant(screen)
            ok = sc is not None and getattr(sc, "ast", None) is not None and (
                _sl_find(sc.ast, spot) is not None or (screen, repr(spot)) in _replaced_spots)
            add(ok, "anchor", anchor, u"%s %s %r" % (screen, where, spot))

        # Tooltips: the screen travel_but_text (0.3.6.04) or TravelTooltip (0.3.6.57)
        add(renpy.display.screen.get_screen_variant("travel_but_text") is not None or callable(getattr(store, "TravelTooltip", None)),
            "tooltip", "travel_but_text or TravelTooltip", "tooltips of mod buttons")

        for name, why in sorted(GAME_CLASSES.items()):
            add(isinstance(getattr(store, name, None), type), "class", name, why)
        for name, why in sorted(GAME_FUNCTIONS.items()):
            add(callable(_store_lookup(name)), "function", name, why)
        for name, why in sorted(GAME_LABELS.items()):
            add(renpy.exports.has_label(name), "label", name, why)
        for name, why in sorted(GAME_IMAGES.items()):
            add(renpy.exports.has_image(name), "image", name, why)
        for name, why in sorted(GAME_FILES.items()):
            add(renpy.exports.loadable(name), "file", name, why)

        try:
            drawers = list_drawers()
        except Exception:
            drawers = []
        add(len(drawers) > 0, "drawers", u"%d found" % len(drawers), "drawer_add")
        add(any("loiter" in _u(d) for d in drawers), "drawers", "loiter (hourglass)", "drawer_add(\"loiter\", ...)")
        pickers = list_event_pickers()
        add(len(pickers) > 0, "event pickers", u"%d found" % len(pickers), "random_event")

        if in_game:
            for name, why in sorted(GAME_SAVE_NAMES.items()):
                add(getattr(store, name, None) is not None, "game data", name, why)
            shops = list_shops()
            add(len(shops) > 0, "shops", u"%d found" % len(shops), "shop_add")
        return out

    def check_game():
        """What Workbench needs from the game, and what's missing. For after a
        game update: run it in the Shift+O console."""
        checks = _game_checks()
        missing = [c for c in checks if not c[0]]
        lines = [u"Game check: The Fixer %s (Workbench last checked against %s)" % (renpy.config.version, TESTED_GAME_VERSION)]
        if missing:
            lines.append(u"%d of %d missing:" % (len(missing), len(checks)))
            for ok, area, name, why in missing:
                lines.append(u"  MISSING %-13s %s  (used for: %s)" % (area, name, why))
        else:
            lines.append(u"All %d checks found." % len(checks))
        in_game = any(c[1] == "game data" for c in checks)
        if not in_game:
            lines.append(u"Load a save and run it again to also check the game data (quest log, inventory...).")
        for l in lines:
            log(l)
        return u"\n".join(lines)

    def _startup_game_check():
        """At startup on a game version Workbench wasn't checked against."""
        if _u(renpy.config.version) == TESTED_GAME_VERSION:
            return
        core = mods.get(CORE_ID)
        try:
            missing = [c for c in _game_checks(in_game=False) if not c[0]]
        except Exception:
            log(_u(traceback.format_exc()), core)
            return
        log(u"The Fixer %s: Workbench was last checked against %s; %d thing(s) it uses are missing."
            % (renpy.config.version, TESTED_GAME_VERSION, len(missing)))
        for ok, area, name, why in missing:
            warn(core, u"Game %s: the %s '%s' is gone (used for %s)." % (renpy.config.version, area, name, why))
