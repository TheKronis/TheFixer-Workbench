# My Mod - built on Workbench.
#
# Rename the folder, this file and the "mymod" prefix to your own mod's name
# (search and replace "mymod" -> "yourmod" and "MYMOD" -> "YOURMOD"). Every name
# your mod creates should start with that prefix, so it can't clash with the
# game or other mods.
#
# Delete the parts you don't need. Each part works on its own.
# Full API: docs/api.md.   Developer tools: press Shift+O in the game and try
# workbench.dump_screen("travel_screen") or workbench.find_line("some words").

# ------------------------------------------------------------------------------
# Your mod's variables. `default` values are stored in the player's save, and
# saves made before your mod was installed get them too.
# ------------------------------------------------------------------------------

default mymod_times_used = 0

init 100 python:

    # ==========================================================================
    # THE EASY WAY: helpers for the things most mods need
    # ==========================================================================

    # A button in the action bar, in the game's style. The icon is 57x57: just
    # the white symbol on transparent (Workbench adds the dark circle behind it).
    def mymod_use():
        store.mymod_times_used += 1
        show_notif_popup("Used My Mod %d times." % store.mymod_times_used)

    MYMOD_BUTTON = workbench.action_button("images/action_mymod.png", "Use My Mod", mymod_use)

    # Give your button a drawer (the game's little arrow tab) with more buttons:
    # MYMOD_BUTTON.drawer_add("images/action_mymod.png", "Use it twice", mymod_use_twice)

    # Or put a button into one of the game's drawers: the hourglass ("loiter"),
    # the bed, or any NPC's talk button ("npc_robin"...). See list_drawers().
    # workbench.drawer_add("npc_robin", "images/action_mymod.png", "Ask Robin about My Mod", "mymod_scene")

    # A line on the diary's Stats page. [brackets] show a variable's value.
    workbench.diary_stat("My Mod used", "[mymod_times_used] times")
    # A whole page in the diary (under the "Mods" tab): workbench.diary_page("mymod_page", "My Mod", "my_screen")

    # Code that runs as time passes. on_hour / on_day run once for every
    # hour / day, even when the player sleeps through several.
    def mymod_new_day(day):
        pass

    workbench.on_day(mymod_new_day)
    # workbench.on_hour(fn)      fn(hour)
    # workbench.on_minute(fn)    fn(minutes)

    # An option players can change in the Mods screen. Read it with .value
    MYMOD_ENABLED_TEXT = workbench.setting("notify", "Show messages", True)
    # workbench.setting("amount", "Coins per day", 5, minimum=1, maximum=20)
    # workbench.setting("mode", "Difficulty", "Normal", choices=["Easy", "Normal", "Hard"])

    # New things in the game's world. Workbench adds them to the player's save
    # and removes them again if your mod is switched off. (Each needs a picture
    # in your images folder, or the name of one of the game's images; see
    # docs/api.md#content. Full example: examples/CoffeeRun.)
    # workbench.item("mymod_cookie", "Cookie", "Still warm.", "images/cookie.png", value=3)
    #     (using it from the inventory runs `label mymod_cookie_action`)
    # workbench.shop_add("shop_milk", "mymod_cookie", 3)        list_shops() shows the shops
    # workbench.perk("mymod_rush", "Sugar rush", "Too many cookies.", "images/rush.png")
    # workbench.location("mymod_cafe", "Cafe", "dis_commercial", "loc_commercial",
    #                    "images/cafe_bg.png", tile="images/cafe_tile.png")
    #     (workbench.at("mymod_cafe") is True while the player is there)
    # workbench.quest("mymod_errand", "An errand", "Ali needs a part.",
    #                 ["Find the part.", "Bring it back."])
    #     (workbench.quest_start("mymod_errand"), then quest_next(...) as each step is done)
    # workbench.npc("mymod_jess", "Jess", "Moreau", bio="A runner I keep bumping into.",
    #               where=lambda: "loc_park" if 6 <= t.hour < 9 else None)
    #     ("Talk to Jess" jumps to `label mymod_jess_talk`; in dialogue: mymod_jess.name "Hi!")
    # workbench.clothes("mymod_tee", "top", "BAND TEE", "Faded.", "clothes/tee_icon.png", "clothes/tee")
    #     add scene_look="item_top_19" so the game's scenes (dancing, jobs...) draw it like that top
    #     (pictures clothes/tee_base.png, tee_trim.png...; give it with wardrobe.take(workbench.get("mymod_tee")))
    # workbench.fringe("mymod_curtain", "Curtain bangs", "hair/curtain", scene_look=4)      curtain_front.png, curtain_shadow.png
    # workbench.accessory("mymod_shades", "glasses", "SHADES", "Dark.", "images/shades.png", "acc/shades")
    # workbench.scene("mymod_yoga", "scenes/yoga")      then: show mymod_yoga
    # workbench.hud_stat("images/water.png", "[mymod_water]", "Hydration.")      a stat in the top bar
    # workbench.on_location_enter(my_function, where="loc_park")                 my_function(place, came_from)
    # workbench.on_enable(my_function)                                           once per save: starting items...
    # workbench.hairstyle("mymod_braid", "Braid", "hair/braid", min_length=3)
    #     (pictures hair/braid_back_3.png, braid_back_4.png, braid_neck.png; the mirror at home cycles to it)
    #     hats and gloves too: "hat" (pictures hat_base.png, hat_back_base.png...), "gloves" (gloves_larm_down_base.png...)
    # workbench.random_event("mymod_found_wallet", 100)         end the label with `jump travel`
    # workbench.job("mymod_dogs", "Dog walker", "Walk the dogs.", "loc_park", pay=12, hours=(7, 12))
    #     (workbench.job_hire("mymod_dogs") puts it in the diary; then a "Work a shift" button shows up there)
    # workbench.shop("mymod_stall", "Flea market", "loc_market", items=[("mymod_cookie", 5)], hours=(8, 16))

    # ==========================================================================
    # WHEN YOU NEED MORE
    # ==========================================================================

    # Your folder, e.g. "mods/MyMod/". Use it for file paths.
    MYMOD_DIR = workbench.here()

    # Add your own screen into a game screen (see docs/anchors.md):
    # workbench.screen_add(anchor="travel_actions", use="mymod_panel")

    # Swap or hide one part of a game screen:
    # workbench.screen_replace("travel_screen", "travel_worldmap_but", "mymod_map_button")
    # workbench.screen_hide("travel_screen", "travel_worldmap_but")

    # Run code whenever the game runs one of its functions:
    def mymod_tick(original, *args, **kwargs):
        result = original(*args, **kwargs)
        # your code here
        return result

    workbench.wrap("game_tick", mymod_tick)

    # Add your own scene to the story (your label must end with `return`):
    # workbench.call_at_label("some_game_label", "mymod_scene")
    # workbench.call_after_line("Exact words from a line of dialogue", "mymod_scene")

    # Add or change choices in the game's menus, e.g. a new bus destination:
    # workbench.menu_add("Travel to the lake", "Travel to my place", jump="mymod_place", before="Never mind")
    # workbench.menu_edit("Travel to the lake", "Travel to the lake", caption="Go swimming")

    # ==========================================================================
    # SAVES
    # ==========================================================================

    # Runs after a save is loaded: fix up saves from older versions here.
    def mymod_after_load():
        pass

    # Runs when the player switches your mod off mid-game: remove what you
    # added to the save (locations, perks, items...).
    def mymod_cleanup():
        store.mymod_times_used = 0

    workbench.on_load(mymod_after_load)
    workbench.on_disable(mymod_cleanup)

    # Notes for bug reports go to workbench_log.txt next to the game's .exe
    workbench.log("loaded")


label mymod_scene:
    "This line comes from My Mod."
    return
