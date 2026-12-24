# Workbench final pass. Runs after every mod and every game screen is defined,
# so hooks land on the final version of whatever they hook into.

init 9999 python in workbench:
    _install_time_hooks()
    _install_event_hook()
    _install_place_hooks()
    apply_all()
    _install_clothes_layers()
    _install_scenes()
    _install_scene_clothes()
    _install_hairstyles()
    _install_fringes()
    _install_accessories()

    # If the MODS button could not go into the game's menu, put one in the corner.
    if "navigation" not in _screen_hooks:
        log(u"The MODS button could not be added to the menu; using the corner button.")
        screen_add("main_menu", "workbench_corner_button")

    check_mods()
    _startup_game_check()
    _remember_mod_labels()
    build_report()
    log(u"Ready: %d mod(s) found, %d hook(s) installed." % (
        len([m for m in mods.values() if not m.core]), len(_pending)))
