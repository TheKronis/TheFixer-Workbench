# Coffee Run - an example mod for Workbench.
#
# A stranger hands the player a flyer for a new corner café. The café is a new
# place next to the commercial district; coffee there (or from the corner shop)
# gives a caffeine buzz for a few hours. Drink three to become a regular.
#
# Shows: location, item, shop_add, perk, quest, random_event, npc, job,
# action_button, on_hour, diary_stat, setting. Workbench puts the café, the coffee, the perk
# and the quest into the player's save, and takes them out again if the mod is
# switched off.
#
# PICTURES: to keep the example small, it borrows the game's own pictures by
# name (a string without a dot is an image name). A real mod ships its own:
# put them in images/ and use the paths in the comments instead.

default coffeerun_cups = 0          # coffees drunk, ever
default coffeerun_buzz_hours = 0    # hours of caffeine buzz left

init 100 python:

    COFFEERUN_PRICE = workbench.setting("price", "Price of a coffee (£)", 3, minimum=1, maximum=10)

    # --- The café ------------------------------------------------------------
    # Reached from the commercial district's main street. At the café, a tile
    # leads back there.
    workbench.location("coffeerun_cafe", "Corner café", "dis_commercial", "loc_commercial",
                       "bg_diner",          # your own: "images/cafe.png" (1920x1080)
                       tile="bg_diner",     # your own: "images/cafe_tile.png" (140x79)
                       outside=False, population=2)

    # --- The coffee ----------------------------------------------------------
    # Using it from the inventory runs `label coffeerun_coffee_action` below.
    workbench.item("coffeerun_coffee", "Takeaway coffee", "Hot, bitter, and exactly what I need.",
                   "item_energydrink",      # your own: "images/coffee.png"
                   value=3, type="consumable", stackable=True, use_notif="Drank a coffee")

    # The corner shop near home sells it too.
    workbench.shop_add("shop_corner", "coffeerun_coffee", 5)

    # The café's own counter: open 7:00-19:00, restocks every morning.
    workbench.shop("coffeerun_counter", "Corner café", "coffeerun_cafe",
                   items=[("coffeerun_coffee", 10)], hours=(7, 19), button=u"Order at the counter")

    # --- The buzz ------------------------------------------------------------
    workbench.perk("coffeerun_buzz", "Caffeine buzz", "Wide awake. For now.",
                   "perk_fresh")            # your own: "images/perk_buzz.png"

    def coffeerun_hour(hour):
        if store.coffeerun_buzz_hours > 0:
            store.coffeerun_buzz_hours -= 1
            if store.coffeerun_buzz_hours == 0:
                player.remove_perk(coffeerun_buzz)

    workbench.on_hour(coffeerun_hour)

    # --- The quest -----------------------------------------------------------
    workbench.quest("coffeerun_regular", "Regular customer",
                    "Someone handed me a flyer for a new café near the commercial district. "
                    "First coffee's on the house, apparently.",
                    ["Find the corner café near the commercial district.",
                     "Drink three coffees."],
                    tab="tasks")
                    # image="images/quest_barista.png" (500x1080) shows a picture beside it

    # It starts with a random event: someone hands the player a flyer.
    # Weight 150 while the quest hasn't started, 0 after (can't happen again).
    workbench.random_event("coffeerun_flyer",
                           lambda: 0 if workbench.quest_step("coffeerun_regular") else 150)

    # --- The barista -------------------------------------------------------
    # Works at the café from 7:00 to 19:00. His "Talk to" button shows up next
    # to the game's own talk buttons; the first time he speaks he's added to
    # the diary's people page.
    COFFEERUN_THEO = workbench.npc("coffeerun_theo", "Theo", "Lindqvist",
                                   bio="The barista at the corner café. Knows everyone's order.",
                                   # portrait="images/theo.png",   # about 450x980, for the diary
                                   where=lambda: "coffeerun_cafe" if 7 <= t.hour < 19 else None,
                                   female=False)

    # His talk button gets a drawer with one more option.
    COFFEERUN_THEO.drawer_add("action_question", "Ask about the regulars", "coffeerun_theo_regulars")

    # --- A job ---------------------------------------------------------------
    # Theo hires you (coffeerun_theo_talk below). Then a "Work a shift" button
    # shows at the café on weekdays, 7:00 to 19:00; a shift is 4 hours.
    workbench.job("coffeerun_barista", "Café barista",
                  "Theo needs help behind the counter. The pay is bad, the tips are better.",
                  "coffeerun_cafe", pay=lambda: 15 + renpy.random.randint(0, 10),
                  hours=(7, 19), days="weekdays", shift=4, scene="coffeerun_shift")

    # --- At the café ---------------------------------------------------------
    def coffeerun_buy():
        player.remove_money(COFFEERUN_PRICE.value)
        inv.take(coffeerun_coffee)              # the player gets one

    workbench.action_button("action_buy", "Buy a coffee", coffeerun_buy,
                            show=lambda: workbench.at("coffeerun_cafe"),
                            enabled=lambda: player.cash >= COFFEERUN_PRICE.value)

    workbench.diary_stat("Coffees drunk", "[coffeerun_cups]")

    # A page of its own in the diary (under the Mods tab), once the player knows the café.
    workbench.diary_page("coffeerun_page", "Café", "coffeerun_diary_page",
                         show=lambda: coffeerun_cafe.visited)


label coffeerun_flyer:
    "A guy in an apron presses a flyer into my hand. \"New café, just off the main street. First one's free!\""
    $ workbench.quest_start("coffeerun_regular")
    jump travel

# Plays the first time the player arrives at the café.
label coffeerun_cafe_visit:
    "A tiny place that smells of burnt beans and cinnamon. The barista waves me over."
    if workbench.quest_step("coffeerun_regular") == "coffeerun_regular_1":
        "\"You found us! Here, on the house.\""
        $ inv.take(coffeerun_coffee)
        $ workbench.quest_next("coffeerun_regular")
    jump travel

label coffeerun_coffee_action:
    $ inv.use(coffeerun_coffee)
    $ coffeerun_cups += 1
    $ coffeerun_buzz_hours = 3
    if not player.has_perk(coffeerun_buzz):
        $ player.add_perk(coffeerun_buzz)
    "Bitter. Hot. My eyes open a little wider."
    if workbench.quest_step("coffeerun_regular") == "coffeerun_regular_2" and coffeerun_cups >= 3:
        "Three coffees. The barista knows my order now."
        $ workbench.quest_next("coffeerun_regular")
    jump travel

label coffeerun_theo_talk:
    coffeerun_theo.name "Morning! Or afternoon. They blur together back here."
    menu:
        "Ask about work" if not workbench.quest_active("coffeerun_barista"):
            coffeerun_theo.name "You want a job? I could use someone on weekdays. Seven till seven, four-hour shifts."
            $ workbench.job_hire("coffeerun_barista")
        "Chat for a bit":
            coffeerun_theo.name "Slow day. I've been perfecting a cinnamon thing. Don't tell anyone."
            $ coffeerun_theo.add_love(2)
        "Just looking":
            coffeerun_theo.name "Take your time."
    jump travel

label coffeerun_theo_regulars:
    if coffeerun_cups >= 3:
        coffeerun_theo.name "You? You're a regular now. Same as always?"
    else:
        coffeerun_theo.name "A few faces come in every day. Stick around and you'll be one of them."
    jump travel

label coffeerun_shift:
    "Four hours of steamed milk and names spelled wrong on cups."
    if workbench.job_shifts("coffeerun_barista") >= 3:
        coffeerun_theo.name "You're getting fast at this."
    return


screen coffeerun_diary_page():
    vbox spacing 14:
        text "Corner café" font "BRLNSB.TTF" size 40
        text "Open every day. Theo is behind the counter in the mornings." size 26
        null height 10
        text "Coffees drunk: [coffeerun_cups]" size 26
        if coffeerun_buzz_hours:
            text "Caffeine buzz: [coffeerun_buzz_hours] more hour(s)" size 26
        if workbench.quest_active("coffeerun_barista") or workbench.job_shifts("coffeerun_barista"):
            text "Shifts as a barista: [workbench.job_shifts('coffeerun_barista')]" size 26
