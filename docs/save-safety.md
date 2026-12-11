# Save safety

Players load old saves with new mods, and new saves with mods switched off. Ren'Py stores everything in the game's store (variables, objects, lists) in the save. That's where mods break things.

## Variables: use `default`

```renpy
default mymod_counter = 0
```

`default` gives the variable a value in new games **and** in old saves made before your mod was installed. `define` and `$ x = ...` in `init` don't: old saves won't have the variable.

## Objects you put into the game's lists

The risky part. If your mod adds a location, a perk, an item or an outfit to the game's own lists, that object is in the save. Switch the mod off, and the save still points at it, but your images and functions are gone.

**The easy way: let Workbench do it.** Items, shop stock, perks, places and quests made with `workbench.item`, `shop_add`, `perk`, `location` and `quest` are added to every save that loads with your mod on, and removed from inventories, shops, the perk list, the districts and the quest log when it's switched off (or when a save made with your mod is loaded without it). A player standing in your place is moved back to its entry. See [Content](api.md#content).

**Anything else** you put into the game's lists yourself, clean up in `on_disable`. It runs when the player switches your mod off while a game is loaded, before the scripts reload; the save the game reloads into no longer has your objects.

```renpy
init 100 python:
    def mymod_cleanup():
        if store.mymod_location in store.loc_list_all:
            store.loc_list_all.remove(store.mymod_location)
        if store.mymod_perk in store.player.perk_list:
            store.player.remove_perk(store.mymod_perk, check=False, notif=False)
        store.mymod_location = None

    workbench.on_disable(mymod_cleanup)
```

## Create objects lazily

Create your objects the first time they're needed (or in `on_load`), not at init. Then saves made without your mod pick them up when the player first uses it, and your `on_load` can upgrade objects from older versions of your mod.

```renpy
default mymod_location = None

init 100 python:
    def mymod_get_location():
        if store.mymod_location is None:
            store.mymod_location = Location(...)
        return store.mymod_location
```

A good pattern for new locations: create the location on the first visit, and re-register it with its district in `on_load`.

## What Workbench does for you

- Every save remembers which mods were active. Loading a save made with a mod that's now off shows a warning to the player and in the Mods screen.
- `on_load` errors are caught and logged instead of breaking the load.

## Test this before releasing

1. Load a save made **without** your mod. Use the mod.
2. Save. Switch the mod off in the Mods screen. Load that save.
3. Switch it back on and load again.
