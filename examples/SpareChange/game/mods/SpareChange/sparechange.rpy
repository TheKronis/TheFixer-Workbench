# Spare Change - an example mod for Workbench.
#
# Adds "Check your pockets" to the travel action bar. Once per in-game day it
# finds a few pounds. The diary's Stats page shows how much you've found.
# A setting in the Mods screen controls how much you can find.
#
# Shows: action_button, diary_stat, on_day, setting, save data with `default`,
# on_disable. No screens to write: Workbench draws the button and the diary
# line in the game's style.

default sparechange_checked_today = False
default sparechange_total = 0

init 100 python:

    SPARECHANGE_MAX = workbench.setting("max", "Most coins per day", 5, minimum=1, maximum=20,
                                        description="The most you can find in one day.")

    def sparechange_check():
        store.sparechange_checked_today = True
        found = renpy.random.randint(1, SPARECHANGE_MAX.value)
        store.sparechange_total += found
        player.add_money(found)                 # the game's own "£X added" popup
        show_notif_popup("Found some coins I forgot about.")

    def sparechange_new_day(day):
        store.sparechange_checked_today = False

    def sparechange_cleanup():
        store.sparechange_checked_today = False
        store.sparechange_total = 0

    workbench.action_button("images/action_spare_change.png", "Check your pockets", sparechange_check,
                            enabled=lambda: not store.sparechange_checked_today)
    workbench.diary_stat("Spare change found", "£[sparechange_total]")
    workbench.on_day(sparechange_new_day)
    workbench.on_disable(sparechange_cleanup)
