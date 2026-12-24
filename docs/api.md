# API reference

Everything lives in the `workbench` namespace. Call it from an `init python` block; `init 100 python:` is a good default.

**Every hook fails soft.** If what it hooks into doesn't exist (a game update renamed it), that one hook switches itself off, the reason goes to `workbench_log.txt`, and the Mods screen shows it. The rest of your mod keeps working.

**Hooks are applied last.** Workbench collects them and applies them at the very end of startup, so your hook lands on the final version of whatever it hooks into, even if another mod replaced it.

Contents: [Helpers](#helpers) · [Content](#content) · [Screens](#screens) · [Story](#story) · [Functions](#functions) · [Saves and lifecycle](#saves-and-lifecycle) · [Developer tools](#developer-tools) · [mod.json](#modjson)

---

## Helpers

The things most mods need, in one line each. Workbench draws them in the game's own style.

### `workbench.action_button(icon, tooltip, action, show=None, enabled=None)`

A button in the action bar at the bottom of the travel screen, next to the game's own.

```renpy
init 100 python:
    def mymod_rest():
        player.add_money(-2)
        show_notif_popup("A cheap coffee.")

    workbench.action_button("images/coffee.png", "Buy a coffee", mymod_rest,
                            show=lambda: loc_cur == loc_commercial,
                            enabled=lambda: not store.mymod_had_coffee)
```

- `icon`: 57×57 px, just the white symbol on a transparent background. Workbench draws the game's dark circle behind it, so don't add one yourself. A path relative to your mod folder, or an image name.
- `tooltip`: the text shown on hover.
- `action`: a function to call, a label name to jump to (`"mymod_scene"`), or any Ren'Py action.
- `show`: a function; the button only appears when it returns `True`.
- `enabled`: a function; when it returns `False` the button is dimmed and can't be clicked.

### Drawers: `workbench.drawer_add(drawer, icon, tooltip, action, show=None, enabled=None)`

Some of the game's action buttons have a drawer: the little arrow tab on top that opens a column of extra buttons. The hourglass has smoke/drink/eat, the bed has nap, and **every NPC's talk button** has its interactions. `drawer_add` puts your button in one of them:

```renpy
init 100 python:
    workbench.drawer_add("npc_robin", "images/gift.png", "Give Robin a gift", "mymod_robin_gift",
                         show=lambda: inv.qty(item_mymod_gift))
    workbench.drawer_add("loiter", "images/phone.png", "Scroll on your phone", mymod_scroll)
```

- `drawer`: `"loiter"` (the hourglass), `"bed"`, `"mirror"`, `"shower"`, `"passout"`, `"perversions"`, `"scav"`, an NPC like `"npc_robin"`, `"npc_dani"`, `"npc_anabel"`... `workbench.list_drawers()` lists all of them.
- The rest works like `action_button`.

If the game itself has nothing in that drawer right now, the arrow tab still appears when your button is shown.

**Your own drawer:** `action_button` returns your button; add items to it and it gets the game's arrow tab. It stays open at the location where the player opened it, like the game's.

```renpy
init 100 python:
    coffee = workbench.action_button("images/cup.png", "Buy a coffee", mymod_coffee)
    coffee.drawer_add("images/sugar.png", "Coffee with sugar", mymod_coffee_sugar)
    coffee.drawer_add("images/cake.png", "Coffee and cake", mymod_coffee_cake)
```

### `workbench.diary_stat(title, value, show=None)`

A line on the diary's Stats page. Every mod's lines are stacked in one list, so they never overlap.

```renpy
default mymod_total = 0

init 100 python:
    workbench.diary_stat("Coffees bought", "[mymod_total]")
    workbench.diary_stat("Caffeine level", lambda: "%d%%" % mymod_caffeine())
```

`value` is a string with `[variables]`, or a function returning the text.

### `workbench.hud_stat(icon, value, tooltip, action=None, show=None)`

A stat in the top bar, after the game's own (desire, mood, fitness...).

```renpy
default mymod_water = 80

init 100 python:
    workbench.hud_stat("images/water.png", "[mymod_water]", "Hydration.")
```

- `icon`: 46×46 (other sizes are scaled to fit), a path relative to your mod folder or an image name. It can be a function returning one, for an icon that changes with the value.
- `value`: a string with `[variables]` or a function returning the text. Keep it to about three characters; it's drawn over the icon's corner like the game's.
- `action`: optional, what a click does: a function, a label to jump to or an action (e.g. `workbench.open_diary_page("mymod_body")`).
- `show`: a function; the stat only shows while it returns True.
- The bar has room for two mod stats. When mods add more, the others are in a list behind a **+** next to them.
- `icon`, `value` and `show` run on every redraw: only read variables in them, never change any.

### `workbench.diary_page(id, title, screen, show=None)`

A page of your own in the diary. All mods' pages live under one **Mods** tab (a puzzle piece next to the game's tabs), with a row of page titles to switch between them.

```renpy
screen mymod_body_page():
    vbox spacing 12:
        text "Body" font "BRLNSB.TTF" size 40
        text "Hydration: [mymod_water]%" size 26

init 100 python:
    workbench.diary_page("mymod_body", "Body", "mymod_body_page")
```

- `screen`: drawn in the diary's page area, about 770×720. Fonts that match the diary: `"BRLNSB.TTF"` size 40 for headings, the default font size 26 for text.
- `show`: a function; the page is only listed while it returns True (e.g. `lambda: mymod_unlocked`).
- `workbench.open_diary_page("mymod_body")` is an action that opens the diary at your page, for a button elsewhere.
- The Mods tab only appears while at least one page is listed.

### `workbench.on_minute(fn)` · `on_hour(fn)` · `on_day(fn)`

Code that runs as game time passes.

```renpy
init 100 python:
    def mymod_hour(hour):
        if hour == 6:
            store.mymod_had_coffee = False

    workbench.on_hour(mymod_hour)
```

- `on_minute(fn)`: `fn(minutes)` every time time passes. `minutes` is how much: a 4-hour wait is one call with `240`.
- `on_hour(fn)`: `fn(hour)` once for **every** hour that passes (0-23), also when the player sleeps or waits through several.
- `on_day(fn)`: `fn(day)` once for **every** new day, also when days are skipped. `day` matches the game's `t.day`.

Use these instead of wrapping `game_tick` and working out yourself whether an hour or day passed.

### `workbench.on_location_enter(fn, where=None)` · `on_location_leave(fn, where=None)`

Code that runs when the player arrives somewhere or has left a place, however she got there (walking, the bus, a story scene).

```renpy
default mymod_met_theo = False

init 100 python:
    def mymod_enter(place, came_from):
        if not store.mymod_met_theo:
            return "mymod_theo_waves"        # play this scene first

    workbench.on_location_enter(mymod_enter, where="loc_park")
    workbench.on_location_leave(lambda place, going_to: mymod_lock_up(), where="mymod_shed")

label mymod_theo_waves:
    $ mymod_met_theo = True
    "Someone waves at me from the bench."
    return
```

- `on_location_enter`: `fn(place, came_from)`; `on_location_leave`: `fn(place, going_to)`. All are location ids like `"loc_park"`.
- `where`: one location id or a list; without it, every place.
- Return a label's name to play a scene before the map shows. End that label with `return`.
- They run when the map is about to show in the new place, leave before enter. A story scene that moves her through several places without showing the map only counts the last one.
- Not for loading a save, or going back to the map in the same place.

### `workbench.setting(key, label, default, choices=None, minimum=None, maximum=None, step=1, description="", slider=None)`

An option players change in the Mods screen, under your mod. Stored in persistent data, so it's the same in every save.

```renpy
init 100 python:
    MYMOD_PRICE = workbench.setting("price", "Coffee price", 2, minimum=1, maximum=10)
    MYMOD_SOUND = workbench.setting("sound", "Play sounds", True)
    MYMOD_MODE  = workbench.setting("mode", "Difficulty", "Normal", choices=["Easy", "Normal", "Hard"])

    def mymod_buy():
        player.add_money(-MYMOD_PRICE.value)
        if MYMOD_SOUND:
            show_notif_popup("Ka-ching.")
```

The control comes from `default`: `True`/`False` is an on/off box, a number gets `-` / `+` buttons (limited by `minimum`, `maximum`, `step`), and `choices` makes a value you click through. Read it with `.value`; a setting also works directly in an `if`.

A number with a `minimum` and `maximum` more than 20 steps apart gets a slider, with the number next to it to click and type. `slider=True` or `False` decides it yourself.

---

## Content

New things for the game's world: items, clothes, shop stock, perks, places, quests, characters and random events. Workbench creates them in the player's save (also in saves made before your mod was installed) and takes them out again when the player switches your mod off, so you don't have to write cleanup code for them.

Give every id your mod's prefix. In game code the object is available as `store.<id>`, or `workbench.get("<id>")`.

Pictures are a path in your mod folder (`"images/cookie.png"`), or the name of an image the game already has (`"item_energydrink"`, `"bg_diner"`): a name without a dot is an image name. Borrowing the game's pictures is handy while you build; ship your own when you release.

### `workbench.item(id, name, desc, icon, value=100, type="item", stackable=False, **kwargs)`

A new item.

```renpy
init 100 python:
    workbench.item("mymod_cookie", "Cookie", "A home-made cookie. Still warm.",
                   "images/cookie.png", value=3, type="consumable", stackable=True)

label mymod_cookie_action:
    $ inv.use(mymod_cookie)
    "You eat the cookie. Delicious."
    jump travel
```

- `icon`: the item's picture, path relative to your mod folder.
- `value`: the price in shops.
- `type`: `"item"`, `"consumable"`, `"junk"`... as in the game.
- `use_notif`: the message shown when one is used up with `inv.use`, e.g. `"Ate a cookie"`.
- When the player uses the item from the inventory, the label `<id>_action` runs, if you define one.
- Other keyword arguments go straight to the game's `Item` class.

The game's inventory calls, so you don't mix them up:

| | |
|---|---|
| `inv.take(mymod_cookie, 2)` | the player **gets** 2 cookies (the player "takes" them) |
| `inv.use(mymod_cookie)` | uses one up, with the item's use message |
| `inv.drop(mymod_cookie)` | the player loses one |
| `inv.qty(mymod_cookie)` | how many the player has |

If you add the `<id>_action` label in a later version of your mod, items already in players' saves pick it up too.

### `workbench.shop_add(shop, item_id, amount=1)`

Puts an item on sale in one of the game's shops.

```renpy
init 100 python:
    workbench.shop_add("shop_milk", "mymod_cookie", 3)
```

`workbench.list_shops()` in the console lists the shops. Works with the game's items too, not only your own, and with mod shops.

### `workbench.shop(id, name, place, items=(), hours=None, days="all", button="Browse the shop", icon="action_shop")`

A shop of your own: a button at `place` opens the game's shop screen with your stock, so buying, prices and the basket work like in every other shop. Closing it goes back to the map.

```renpy
init 100 python:
    workbench.shop("mymod_stall", "Flea market", "loc_market",
                   items=[("mymod_cookie", 5), "item_beer"], hours=(8, 16), days="weekend")
    workbench.shop_add("mymod_stall", "mymod_tee")       # more stock, from anywhere
```

- `items`: item ids (yours, your clothes, or the game's like `"item_beer"`), or `(id, how many)` pairs.
- `hours`: `(open, close)`, e.g. `(8, 20)` or `(20, 2)`; `None` = always open.
- `days`: `"all"`, `"weekdays"`, `"weekend"` or a list (`["Monday", "Friday"]`).
- It restocks every morning, like the game's shops. The shop is `workbench.get("mymod_stall")` (an `Inventory`); `workbench.shop_open(id)` says whether it's open now.

Switching the mod off removes the shop; what the player bought stays theirs.

### `workbench.perk(id, name, desc, icon, when=None, **kwargs)`

A new perk. Keyword arguments go to the game's `PerkClass` (`desire_add=...`, `mood_multi=...` and so on).

```renpy
init 100 python:
    workbench.perk("mymod_sugar_rush", "Sugar rush", "Too many cookies.", "images/perk_sugar.png")

label mymod_cookie_action:
    $ inv.use(mymod_cookie)
    $ player.add_perk(mymod_sugar_rush)
    jump travel
```

Check it with `player.has_perk(mymod_sugar_rush)`; take it away with `player.remove_perk(mymod_sugar_rush)`.

For a perk that depends on something, give it a `when`: she has it exactly while the function returns `True`, and Workbench gives and takes it.

```renpy
    workbench.perk("mymod_hungry", "Hungry", "Eat something.", "images/perk_hungry.png",
                   when=lambda: player.hunger <= 5, mood_add=-5)
```

Keep `when` quick, and don't change anything in it: it runs all the time. Adding or removing such a perk in the cheat menu doesn't last, so use `perk_cheat` to change what it depends on.

The perk cheat menu lists your perk by itself, like all the game's.

### `workbench.perk_cheat(name, add, remove, active=None)`

A row in the perk cheat menu with your own code behind **+** and **-**, for perks that need more than `add_perk` and `remove_perk`. No need to copy the menu's screen.

```renpy
init 100 python:
    def mymod_addict_on():
        store.mymod_debt = 100
        player.add_perk(mymod_addict)

    def mymod_addict_off():
        store.mymod_debt = 0
        player.remove_perk(mymod_addict)

    workbench.perk_cheat("Gambling addict", mymod_addict_on, mymod_addict_off,
                         active=lambda: player.has_perk(mymod_addict))
```

With `active`, only the button that makes sense can be clicked. If the perk was made with `workbench.perk` it's also in the game's own list below, where + and - skip your code.

### `workbench.location(id, name, district, entry, background, tile=None, outside=True, population=1, **kwargs)`

A new place the player can walk to.

```renpy
init 100 python:
    workbench.location("mymod_cafe", "Cafe", "dis_commercial", "loc_commercial",
                       "images/cafe_bg.png", tile="images/cafe_tile.png",
                       outside=False, population=2)

    workbench.action_button("images/coffee.png", "Order a coffee", mymod_coffee,
                            show=lambda: workbench.at("mymod_cafe"))

label mymod_cafe_visit:
    "A small cafe that smells of burnt beans."
    jump travel
```

- `name`: the name on its travel tile.
- `district`: the district it belongs to, e.g. `"dis_commercial"`, `"dis_residential"`. Districts are nested (the commercial district is part of Revel); Workbench files your place the way the game files its own, so music, the map and events work there.
- `entry`: the game location (or a list of them) whose travel screen shows a tile to your place. At your place, tiles lead back there.
- `background`: a 1920×1080 picture shown while the player is there.
- `tile`: a 140×79 picture for the travel tile.
- `outside`, `population` (0 = private, 1 = quiet, 2 = busy) and other keyword arguments go to the game's `Location` class.
- The label `<id>_visit` plays the first time the player arrives, if you define one.
- `workbench.at("mymod_cafe")` is `True` while the player is there. Use it as the `show=` of your buttons.

If the player switches your mod off while standing in your place, Workbench moves them back to the first `entry` location.

Don't start your id with `loc_`: the game strips it when it looks for the background.

### `workbench.quest(id, title, description, steps, tab="tasks", image=None)`

A new quest in the diary's quest log, with objectives that tick off one by one, like the game's own.

```renpy
init 100 python:
    workbench.quest("mymod_errand", "A small errand", "Ali needs a spare part from the junkyard.",
                    ["Find the part at the junkyard.",
                     ("mymod_errand_back", "Bring it back to Ali.")],
                    tab="tasks", image="images/quest_ali.png")

label mymod_junkyard_search:
    "Under a pile of tyres: the part."
    $ workbench.quest_next("mymod_errand")
    jump travel
```

- `steps`: the objectives in order. Plain text gets the step ids `<id>_1`, `<id>_2`...; give `(step_id, text)` pairs to name them yourself.
- `tab`: `"tasks"`, `"jobs"` or `"missions"`, the diary's three lists.
- `image`: a 500×1080 picture shown beside the quest, like the game's character art. Optional.
- `[variables]` in the text work, e.g. `[ali.name]`.

Then, from your labels or code:

| | |
|---|---|
| `workbench.quest_start(id)` | the quest appears in the diary at its first step, with the game's "You have received" popup (`notify=False` for none) |
| `workbench.quest_next(id)` | the current step is done; the next one shows, or the quest completes after the last |
| `workbench.quest_complete(id)` | completes it now, whatever step it's at |
| `workbench.quest_step(id)` | the current step id; `None` before it starts, `"done"` after |
| `workbench.quest_active(id)` / `quest_done(id)` | started and not finished / finished |

The quest's title must not be the same as one of the game's quests; Workbench warns if it is.

### `workbench.job(id, title, description, place, pay, hours=(9, 17), days="all", shift=4, scene=None, image=None, hired=False, tired=10, button="Work a shift")`

A job like the game's own (barmaid, flyers): it's in the diary's Jobs list, and during work hours a "Work a shift (£15)" button is at the workplace. A shift passes the hours, pays, and tires the player; one shift a day.

```renpy
init 100 python:
    workbench.job("mymod_dogs", "Dog walker", "Mrs Patel pays me to walk her dogs.",
                  "loc_park", pay=lambda: 12 + renpy.random.randint(0, 6),
                  hours=(7, 12), days="weekdays", shift=2, scene="mymod_dogs_shift")

label mymod_meet_patel:
    "She hands me two leads. Just like that, I have a job."
    $ workbench.job_hire("mymod_dogs")
    jump travel

label mymod_dogs_shift:
    "Two hours of being dragged around the park."
    return
```

- `place`: where you work: a location id (the game's or yours).
- `pay`: per shift, a number or a function returning one (for tips).
- `hours`: the working day, e.g. `(9, 17)` or overnight `(20, 2)`. A shift can start any hour that leaves time to finish it.
- `days`: `"all"`, `"weekdays"`, `"weekend"` or a list of day names.
- `shift`: hours a shift takes. They pass with the game's usual effects (hunger, events on the hour...).
- `scene`: your label shown during the shift. End it with `return`, not `jump travel`. Without one the shift just passes.
- `hired`: `True` puts the job in the diary from the start. Otherwise the button shows up after `workbench.job_hire(id)`.
- `workbench.job_quit(id)` ends the job; `workbench.job_shifts(id)` counts shifts worked (for promotions, a raise...).

### `workbench.hairstyle(id, name, art, min_length=2, neck="tied", scene_look="loose", fringe=None, scene_art=None)`

A new hairstyle. The mirror at home cycles through the game's styles (loose, ponytail, bun, pigtails) and then the mods' ones.

```renpy
init 100 python:
    workbench.hairstyle("mymod_braid", "Braid", "hair/braid", min_length=3)
```

The game draws hair in three parts. Two of them change with the style, so those are what you draw:

| Picture | What it is |
|---|---|
| `hair/braid_back_3.png`, `_back_4.png` | Behind her: the braid itself, for hair length 3 and 4 |
| `hair/braid_neck.png` | Around her face and neck, for every length (or `_neck_2.png`... per length) |

- Lengths go 1 to 4 and hair grows a step about every 10 days; a number-less picture (`braid_back.png`) is for every length. 517×980 like the game's hair pictures, drawn in white/grey: the player's hair colour tints it.
- Without neck pictures she gets the game's tied-back hair, or with `neck="loose"` the loose hair of her length.
- `min_length`: the mirror skips your style while her hair is shorter.
- The fringe is separate (the mirror's other button): see `workbench.fringe`.
- `scene_look`: the diary's picture of her and about 36 scenes draw the back hair with their own pictures, which exist only for the game's styles. There your style is drawn as this one: `"loose"`, `"pony"`, `"bun"` or `"pig"`.
- `fringe`: the id of a `workbench.fringe` that belongs to the style. She wears it with this style whatever her own fringe is, and the mirror doesn't offer it by itself.
- `scene_art`: your own back hair for those scenes, by the game's picture name without style and length: `{"diary_bio_hair_back": "hair/braid_bio.png"}`. Put `braid_bio_2.png`, `_3` and `_4` next to it for each hair length, or just the one.
- `workbench.set_hairstyle("mymod_braid")` does her hair from your code; `workbench.hairstyles()` lists the mod styles her hair is long enough for.
- Outfits still pick their own style (sport: ponytail, swim and work: bun, home: loose); otherwise she wears the one last chosen at the mirror, yours included.
- If your mod is removed, saves with your style go back to loose hair.
- `workbench.export_hair_template()` in the console copies the game's hair pictures to draw over.

### `workbench.fringe(id, name, art, scene_look=3, scene_art=None)`

A new fringe. The mirror's fringe button goes through the game's six and then the mods' ones.

```renpy
init 100 python:
    workbench.fringe("mymod_curtain", "Curtain bangs", "hair/curtain", scene_look=4)
```

| Picture | Size | What it is |
|---|---|---|
| `hair/curtain_front.png` | 517×980 | The fringe, white/grey: her hair colour tints it |
| `hair/curtain_shadow.png` | 517×980 | Its shadow on her face, one flat white shape: tinted like her skin's shadows. Optional |
| `hair/curtain_bio.png` | 596×1080 | For the diary's picture of her. Optional |

- `scene_look`: the game's fringe (1-6) that scenes draw instead; there are some fifty scene pictures per fringe.
- `scene_art`: your own picture for some of those: `{"sb_layblow_pc_hair_front": "hair/curtain_layblow.png"}`, by the game's picture name without the number.
- `workbench.set_fringe("mymod_curtain")` sets it from code (a number sets a game fringe), `workbench.fringe_on(id)` tells whether she wears it, `workbench.fringes()` lists them.
- Without your mod, a save goes on with the `scene_look` fringe.
- `workbench.export_hair_template()` copies the game's pictures to draw over.

### `workbench.npc(id, first, last="", bio="", portrait=None, where=None, talk=None, group="other", colour="#ffffff", female=True, love=10, **kwargs)`

A new character, built like the game's own: love and lust, a page in the diary, a "Talk to" button where they are, and a `<id>_here()` function like `robin_here()`.

```renpy
init 100 python:
    JESS = workbench.npc("mymod_jess", "Jess", "Moreau",
                         bio="A runner I keep bumping into at the park.",
                         portrait="images/jess_portrait.png",
                         where=lambda: "loc_park" if 6 <= t.hour < 9 else None)
    JESS.drawer_add("action_gift", "Give Jess a drink", "mymod_jess_drink",
                    show=lambda: inv.qty(item_energydrink))

label mymod_jess_talk:
    mymod_jess.name "Morning! You run too?"
    $ mymod_jess.add_love(1)
    jump travel
```

- `first`, `last`: their name. `first` shows on their dialogue box.
- `bio`: the line under their name in the diary's people page.
- `portrait`: about 450×980, for the people page. Draw them facing right; the diary flips it.
- `where`: a function returning where they are right now: a location id (`"loc_park"`, or one of your own places), or `None` for nowhere. Use `t.hour`, `t.wkday` (`"Monday"`...), or your own variables.
- `talk`: the label their "Talk to" button jumps to. Default: `<id>_talk`.
- `female`, `love`, `group` and other keyword arguments go to the game's `Npc` class.

In dialogue, write `mymod_jess.name "..."`, the way the game writes `robin.name "..."`. The first time they speak they're added to the diary, with the game's "added to the biography" popup. (Ren'Py's lint says it "could not evaluate" these lines, because the character is only created when a game starts or loads; it says the same about the game's own characters. It's fine.)

`npc` returns their talk button; `.drawer_add(...)` gives it a drawer, like the game's characters have. `mymod_jess_here()` works like the game's: `mymod_jess_here()` is true when they're where the player is, `mymod_jess_here(loc_park)` checks a place.

Switching the mod off takes them out of the game's character lists and the diary.

### `workbench.clothes(id, slot, name, desc, icon, art, value=50, outfits=("daily",), **flags)`

A new piece of clothing: it's in the wardrobe once the player owns it, can be sold in shops, is drawn on the player in the wardrobe's colours, and counts for the game's rules on what's appropriate where.

```renpy
init 100 python:
    workbench.clothes("mymod_tee", "top", "BAND TEE", "A faded tee from a band nobody remembers.",
                      "clothes/tee_icon.png", "clothes/tee",
                      value=25, outfits=("daily", "home"), belly=False)
    workbench.shop_add("shop_funwear", "mymod_tee")

label mymod_found_tee:
    "A box of old clothes. There's a band tee in it."
    $ wardrobe.take(workbench.get("mymod_tee"))     # into the player's wardrobe
    jump travel
```

- `slot`: `"top"`, `"bottom"`, `"outfit"` (one-piece), `"pants"`, `"bra"`, `"socks"`, `"coat"`, `"bsuit"`, `"hat"` or `"gloves"`.
- `icon`: 119×72, like the game's clothing icons.
- `outfits`: which outfit tabs it suits: `"school"`, `"daily"`, `"party"`, `"sport"`, `"swim"`, `"home"`.
- `flags`: what it shows, as the game's own items say it: `skirt`, `clevage`, `belly`, `ass`, `thong`, `slutty`, `braless`, `pantsless`, `pokenips`, `exposed_nips`, `covers_top`, `covers_bottom`... The game uses these to decide whether an outfit is fine to wear outside, at school and so on.

**The pictures.** `art` is the start of your file names, relative to your mod folder. Workbench picks the right file the way the game does for its own clothes:

| File | What it is |
|---|---|
| `tee_base.png` | The piece, drawn in white and greys. The wardrobe's **first colour** tints it. Required. |
| `tee_trim.png` | Details (hems, stripes, print). The **second colour** tints it. |
| `tee_base_1.png` ... `tee_base_3.png` | The piece over a pregnant belly, stages 1 to 3. Optional; without them `tee_base.png` is used. |
| `tee_breasts_base_1.png` ... `_3.png` | Tops: the part over the breasts, for each breast size. The game draws tops in two parts like this. |

**Parts drawn elsewhere on the body.** Hats and gloves, and sleeves of tops, outfits and coats, are drawn in more than one place (behind the hair and in front of it, on each arm). Name those pictures `<art>_<part>_base.png` / `_trim.png`:

| Slot | Parts |
|---|---|
| `hat` | `back` (behind the head), `onhair` (on top of the hair), `front`. `<art>_base.png` alone is the front. |
| `gloves` | `larm` and `rarm`, the left and right hand. |
| `top`, `outfit`, `coat` | `larm`, `rarm` (sleeves); tops and outfits also `larm_above`, `rarm_above`, `neck`; tops `under`. Sleeves need The Fixer 0.3.6.57 or later. |

Arms change pose, and arm pictures follow the pose like the game's: `<art>_larm_<pose>_base.png`, with poses `down` (the usual one), `beer` (holding something), `cover` (covering her chest), and for a gloved hand around a bottle or jar `beerb`, `wine`, `jar`; the right arm has `down`, `beer`, `umb` (umbrella), `coverb`, `coverv`. Missing poses fall back to `down`. `workbench.export_clothes_template("gloves", "fingerless")` shows a full set.

Draw over the game's own pictures so size and position match.

**Scenes.** Many of the game's scene pictures (dancing, the beach, the pub, the cleaning job, photo shoots) draw the player's clothes again, from pictures made for that scene, and only for the pieces the game expects there. A mod piece isn't drawn there unless you say how:

```renpy
init 100 python:
    workbench.clothes("mymod_tee", "top", "Band tee", "...", "clothes/tee_icon.png", "clothes/tee",
                      scene_look="item_top_19",                                         # draw it like this game top in scenes
                      scene_art={"activity_sweep_layeredimage": "clothes/tee_sweep.png"})  # or your own picture for one scene
```

- `scene_look`: a game piece of the same slot. In every scene that knows that piece, yours is drawn with its pictures. `workbench.list_scenes("top")` in the console lists the scenes and the pieces each one draws, to pick one that many scenes know.
- `scene_art`: `{scene picture: your picture}`, drawn in the layer where that scene draws this slot, tinted with the primary colour like `_base`. Draw it over a screenshot of the scene so it fits. It wins over `scene_look` in that scene.
- Scenes that check only *whether* pants or socks are worn draw yours as the game's generic pair, with nothing to set. `workbench.export_clothes_template("top", "croptop")` in the Shift+O console copies the game's pictures of a piece into `workbench_templates/` next to the game's .exe (the croptop's are 517×980). Any piece works: the name is the part after `pc_<slot>_` in the game's picture names.

`workbench.get("mymod_tee")` is the item (for `wardrobe.take`, `inv.qty`...). Its game name is `item_<slot>_<number>`; Workbench picks the number from your id, so it's the same every time and in every save.

Switching the mod off takes the piece off every outfit, out of the wardrobe and out of the shops.

Since 0.3.6.57 the game has its own way to draw clothes numbered 1000 or more (pictures named `<slot>_<number>_<part>_layer`); Workbench uses it there, and draws the pieces itself on older versions. The diary's body picture shows no clothes, so there's nothing to draw for it.

### `workbench.accessory(id, slot, name, desc, icon, art, value=50, **flags)`

Glasses, a choker, a mask, earrings or a navel ring for the vanity, dyed there like the game's.

```renpy
init 100 python:
    workbench.accessory("mymod_shades", "glasses", "HEART SHADES", "Love is blind.", "images/shades_icon.png", "acc/shades", value=120)
    workbench.shop_add("shop_corner", "mymod_shades")
```

- `slot`: `"glasses"`, `"choker"`, `"mask"`, `"earring"` or `"navelring"`. The game only has the lobe stud from the tattoo parlour, so mods' earrings get their own tab on the vanity's piercing page (and `acc.earrings`); the stud comes back when they're taken off.
- Pictures, 517×980 like the hair's: `acc/shades_base.png` (tinted with the first colour), `shades_trim.png` (the second colour, optional) and `shades_plain.png` (drawn as it is, under the other two: dark glass, for instance).
- Glasses can have a part behind the front hair, for the arms: `shades_back_base.png`, `_back_trim`, `_back_plain`.
- Navel rings can have a picture per belly size: `ring_base.png`, `ring_base_1.png` to `ring_base_3.png`.
- Give it with `wardrobe.take(workbench.get("mymod_shades"))`, or sell it in a shop. `flags` as in the game's items: `perverted`, `sexual`, `gagged`.
- Scenes don't draw accessories, the game's neither, except scenes of your own.

### `workbench.scene(id, folder, when=None, frame=None)`

A whole new scene picture, built from a folder of layers. It shows the player as she is: her skin, hair, fringe, clothes and their colours.

```renpy
init 100 python:
    workbench.scene("mymod_yoga", "scenes/yoga", when={"front_sweat": "player.tired > 60"}, frame="activity_sweep_frame")

label mymod_yoga_class:
    show mymod_yoga at truecenter
    "Breathe in. Breathe out. Don't fall over."
    hide mymod_yoga
    return
```

All pictures are the same size (the game's scenes are 1100×1080), and the name says what each one is:

| Name | What it is |
|---|---|
| `bg`, `bg_day`, `bg_night`, `bg_loc_park` | The background; the most exact one that fits is drawn |
| `body_base`, `body_shad` | Her skin and its shadows, white: tinted with her skin colour |
| `body_lines`, `body_face`, `body_...` | Drawn as they are, over the skin |
| `top_10_base`, `top_10_trim` | Game top 10 (`item_top_10`), tinted with its two colours. Without `_base`/`_trim` it isn't tinted |
| `top_mymod_tee_base` | A mod's clothes, by their id |
| `top_base` | Any other top. Without it, a top you didn't draw isn't shown |
| `bottom_...`, `outfit_...`, `socks_...`, `hat_...`, `glasses_...` | The same for every clothing and accessory slot |
| `hair_back`, `hair_back_pony`, `hair_back_loose_4`, `hair_back_mymod_braid` | Hair behind her: any, a style, a style at a length, a mod's style |
| `hair_front`, `hair_front_3`, `hair_front_mymod_curtain` | The fringe: any, a game one, a mod's |
| `hair_...` (anything else) | Hair that's always there |
| `front_...` | On top of everything, as it is |
| `back_...` | Right above the background |
| `frame` | The frame, last. Or use one of the game's with `frame=` |

- From bottom to top: background, back, hair_back, body, underwear, clothes, hair, glasses, hair_front, hat, front, frame. To choose it yourself, start **every** name with a number: `10_bg`, `20_body_base`.
- `when`: conditions for `body_`, `hair_`, `back_` and `front_` pictures: `{name: "expression" or function}`.
- A minimal scene is `bg`, `body_base`, `body_shad`, `hair` and `outfit_base`: five pictures.
- Other mods can add their clothes to your scene with `scene_art={"mymod_yoga": ...}`.
- Names Workbench doesn't know are drawn on top and listed in the log.

### `workbench.random_event(label, weight, picker="generic", where=None)`

Adds your label to the game's random events, the ones that sometimes happen when the player arrives somewhere.

```renpy
init 100 python:
    workbench.random_event("mymod_lost_wallet", 100)
    workbench.random_event("mymod_school_prank", lambda: 200 if store.mymod_pranks_on else 0, picker="school")

label mymod_lost_wallet:
    "You find a wallet on the pavement."
    $ player.add_money(10)
    jump travel
```

- `weight`: how likely it is, a number or a function returning one (0 = can't happen now). For scale: "nothing happens" is 1000, most of the game's events are 50 to 500.
- `where`: only at these places, a location id or a list (`where="coffeerun_cafe"`, `where=["loc_park", "loc_lake"]`). The game must still run that picker there: `"generic"` runs where there are people (population 1 or more).
- `picker`: where it can happen. `"generic"` is any place with people around; there are also `"school"`, `"home"`, `"haven"`, `"bus"`... `workbench.list_event_pickers()` lists all of them.
- The game jumps to your label like to its own events, so end it with `jump travel`.

---

## Screens

### `workbench.screen_add(screen, use, after=None, before=None, anchor=None, args=None, fallback="end")`

Adds `use <your screen>` inside a game screen, without copying it.

```renpy
init 100 python:
    workbench.screen_add(anchor="travel_locations", use="mymod_tile")

screen mymod_tile():
    textbutton "Secret place" action Jump("mymod_secret")
```

- `anchor`: a named spot from [Anchors](anchors.md). Prefer this; anchors are kept up to date when the game changes.
- `screen` + `after` / `before`: a spot by hand. The name of a screen the target screen `use`s (`after="qlog_stats"`), or `dict(keyword=("auto", "patreon_%s"))` to match an element by one of its properties, or `dict(loop="perk_list")` for the `for ... in perk_list`. `workbench.dump_screen()` shows you both.
- `before="start"`: your screen goes first in the target screen, so the rest of it is drawn on top. Multiplayer uses this to put other players in the room under the action bar.
- `args`: Python expressions (as strings) passed to your screen: `args=["loc_cur"]`.
- `fallback`: if the spot isn't found, `"end"` adds your screen at the end of the target screen, `"skip"` adds nothing. Either way it's logged.

Your screen is inserted where the spot is, so it inherits the layout: inside an `hbox`, your buttons line up with the game's. Several mods can add to the same spot.

### `workbench.screen_replace(screen, spot, use, anchor=None, args=None)`

Swaps one element of a game screen for your own screen. The rest of the screen stays the game's.

```renpy
init 100 python:
    workbench.screen_replace("travel_screen", "travel_worldmap_but", "mymod_bus_button")
```

`spot` is the same as `after=` above. If two mods replace the same element, both are warned and the last one wins.

### `workbench.screen_hide(screen, spot, anchor=None)`

Hides one element of a game screen.

---

## Story

### `workbench.call_at_label(label, target)`

When the game reaches `label`, your label `target` plays first, then the game continues with its own. `target` must end with `return`.

### `workbench.call_after_line(text, target, file=None, nth=None)`

Calls your label `target` right after the line of dialogue containing `text`. Find lines with `workbench.find_line()`. If several lines match, the first is used and a note is logged; narrow it with `file=` or `nth=`. Only the game's own lines are searched. Doesn't apply when the player uses a translation.

### `workbench.menu_add(near, caption, jump=None, call=None, condition="True", before=None, after=None, args=None, file=None)`

Adds a choice to one of the game's story menus.

```renpy
init 100 python:
    workbench.menu_add("Travel to the lake", "Travel to the docks",
                       jump="mymod_docks", condition="mymod_docks_found",
                       before="Never mind")
```

- `near`: text from any choice of that menu, to find it. `workbench.find_menu()` lists menus and their choices.
- `jump` a label, or `call` a label (your label ends with `return` and the story continues after the menu).
- `condition`: a Python expression; the choice only shows when it's true.
- `before` / `after`: text of an existing choice to put yours next to. Default: the end.
- `args`: a dict of extra values for a custom menu screen (see `menu_screen`).

Several mods can add to the same menu.

### `workbench.menu_edit(near, choice, caption=None, condition=None, hide=False, args=None, file=None)`

Changes an existing choice: its text, its condition, or hides it.

```renpy
init 100 python:
    workbench.menu_edit("Travel to the lake", "Travel to the lake", caption="Go swimming at the lake")
    workbench.menu_edit("Travel to the lake", "Travel to the checkpoint", hide=True)
```

### `workbench.menu_screen(near, screen, **kwargs)`

Draws a story menu with your own screen instead of the plain choice buttons. Your screen receives `items` like the game's `choice` screen (each with `.caption`, `.action`, `.kwargs`), plus the keyword arguments given here. The game's logic for each choice stays the game's.

### `workbench.override_label(label, replacement)`

Every jump and call to `label` goes to `replacement` instead. This replaces a whole scene; prefer `call_at_label` or `call_after_line` when you can. If two mods override the same label, both are warned.

### `workbench.on_label(fn)`

`fn(label_name, abnormal)` runs whenever any label is reached. Return another label's name to go there instead, before anything in the first one happens: `return "mymod_too_tired"`. If several mods do, the first one decides. Use this instead of setting `config.label_callback`: the game uses that callback too.

---

## Functions

### `workbench.wrap(target, fn, setter=None)`

Wraps a game function or method. `fn(original, *args, **kwargs)` runs instead; call `original` to run the game's version.

```renpy
init 100 python:
    def mymod_tick(original, *args, **kwargs):
        result = original(*args, **kwargs)
        mymod_after_tick()
        return result

    workbench.wrap("game_tick", mymod_tick)
```

- `target`: a name in the game's store (`"game_tick"`), or `"Class.method"` (`"Clothes.inappropriate_check"`). For methods, `self` comes after `original`: `def fn(original, self, ...)`.
- Several mods can wrap the same function; each one's `original` is the previous wrapper, so all of them run.
- Change the arguments or the return value to change behaviour. Only skip calling `original` when you really mean to replace the game's code, because the wrappers of mods before yours are skipped too.

**Properties.** Some of the game's values are properties: they look like plain values (`t.month`, `t.wkday`, `t.minute`) but run code. Wrap them the same way; `original()` gives the game's value:

```renpy
init 100 python:
    # Every Winter is Spring now.
    workbench.wrap("Time.month", lambda original, self: "Spring" if original() == "Winter" else original())

    # Setting the value: setter=fn(original, self, value); original(value) sets it the game's way.
    def mymod_slow_clock(original, self, minutes):
        original(minutes // 2)
    workbench.wrap("Time.minute", None, setter=mymod_slow_clock)     # None: reading stays as it is
```

Careful with values the story checks: `t.wkday` decides school days and shop hours. To only *show* something else, change the screen instead (for the date in the top bar: the `hud_date` [anchor](anchors.md)).

---

## Saves and lifecycle

### `workbench.on_load(fn)`

`fn()` runs after a save is loaded. Fix up saves from older versions of your mod here. Errors are logged and never stop the save loading.

### `workbench.on_start(fn)`

`fn()` runs when a new game starts.

### `workbench.on_enable(fn)`

`fn()` runs **once per save**, the first time that save is played with your mod: in a new game when the map first shows, in an older save right after it's loaded. For starting items, or anything else your mod sets up in the save.

```renpy
init 100 python:
    workbench.on_enable(lambda: inv.take(mymod_phone))
```

It runs again after your mod was switched off and on, so it's the counterpart of `on_disable`: undo there what you do here. (For variables, a plain `default mymod_x = 0` is enough.)

### `workbench.on_disable(fn)`

`fn()` runs when the player switches your mod off in the Mods screen while a game is loaded, before the scripts reload. Remove what your mod put into the save. See [Save safety](save-safety.md).

### When your mod crashes

When an error happens, Workbench reads the traceback and shows a panel on the game's error screen naming the mod it comes from, with a button that switches that mod off and reloads. Players can get back into their game, and they know whose mod to report. Keep your code in your own mod folder and it will be named correctly.

### Files and logging

- `workbench.here()`: your mod's folder relative to `game/`, e.g. `"mods/My Mod/"`. Use it for file paths instead of hardcoding the folder name.
- `workbench.log(message)`: a line in `workbench_log.txt`, tagged with your mod.

---

## Developer tools

The game ships with developer mode on, so **Shift+O** opens Ren'Py's console in the game. Type these there; the results are also written to `workbench_log.txt`.

| | |
|---|---|
| `workbench.dump_screen("travel_screen")` | The structure of a screen: every `use` spot and button, so you can pick `after=` / `before=` / `spot=` values. Shows which file (game or mod) the screen comes from. |
| `workbench.find_line("words")` | Dialogue lines containing the words, with file and line. For `call_after_line`. |
| `workbench.find_menu("words")` | Story menus with a matching choice, with all their choices. For `menu_add` / `menu_edit`. |
| `workbench.list_anchors()` | Every named anchor and where it points. |
| `workbench.list_drawers()` | Every game button with a drawer, for `drawer_add`. |
| `workbench.list_shops()` | The game's shops, for `shop_add`. |
| `workbench.list_event_pickers()` | The places random events are picked for, for `random_event`. |
| `workbench.export_clothes_template(slot, name)` | Copies the game's pictures of a clothing piece into `workbench_templates/`, to draw yours over. |
| `workbench.tip_on(text)` / `tip_off()` / `tip_clear()` | Tooltip actions for your own buttons (`hovered` / `unhovered` / first in `action`), the way the game's buttons show them, on any game version. |
| `workbench.check_game()` | After a game update: every screen, class, label and image Workbench relies on, and which are missing. Load a save first to also check the game data. Also runs by itself when the game version changes, and anything missing shows on Workbench in the Mods screen. |
| `workbench.mods` | Every mod found: `name`, `version`, `enabled`, `hooks`, `warnings`. |

**Shift+R** reloads all scripts, so you can edit your mod and see the change without restarting.

---

## mod.json

Put a `mod.json` in your mod's folder. Without it your mod still works; it just shows up in the Mods screen with its folder name and no details.

```json
{
  "id": "mymod",
  "name": "My Mod",
  "version": "1.0.0",
  "author": "Your Name",
  "description": "What it adds, in a sentence or two.",
  "url": "https://where-players-find-updates",
  "game_version": ">=0.3.6",
  "requires": ["othermod"],
  "load_after": ["anothermod"],
  "conflicts": ["incompatiblemod"],
  "prefix": "mm"
}
```

- `id`: short, lowercase, no spaces. Also your naming prefix.
- `game_version`: conditions, comma separated: `">=0.3.6"`, `">=0.3.6, <0.4"`. A mismatch shows a warning; the mod still loads.
- `requires` / `conflicts`: other mods' `id`s (or folder names), shown as warnings in the Mods screen.
- `load_after`: mods whose hooks must be applied before yours. Workbench applies every mod's hooks in one pass at the end of startup: alphabetically by folder, except that a mod goes after the mods in its `load_after` and `requires`. So if you wrap a function another mod also wraps, `load_after` puts your wrap around theirs (yours runs first and calls theirs), and your screen additions come after theirs. Mods missing from the game are skipped.
- `prefix`: a shorter naming prefix than the id, for the checker.
