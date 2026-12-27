# Workbench UI - the MODS button in the main menu and the mod manager screen.
# The button is added to the game's own menu through screen_add, so the game's
# menu screen is not copied. If that ever fails, a fallback button is shown in
# the corner of the main menu instead.

init -999 python in workbench:

    HERE = here()
    selected = None

    def img(path):
        return HERE + "images/" + path

    def q(s):
        """Escape text for display: brackets and braces are Ren'Py markup."""
        return _u(s).replace("[", "[[").replace("{", "{{")

    def mod_list():
        return sorted(mods.values(), key=lambda m: (not m.core, m.name.lower()))

    def status(m):
        if m.core:
            return "core"
        if m.removed:
            return "removed"
        if m.fresh:
            return "new" if wanted(m.id) else "pending"
        if wanted(m.id) != m.enabled:
            return "pending"
        if not m.enabled:
            return "off"
        if m.warnings:
            return "warn"
        return "ok"

    STATUS_COLOUR = {"new": "#e066a3", "removed": "#e066a3", "core": "#9a9a9a", "pending": "#e066a3", "off": "#6a6a6a", "warn": "#ff9a6a", "ok": "#9ad48a"}
    STATUS_TEXT = {"new": u"New, press APPLY", "removed": u"Removed, press APPLY", "core": u"Core", "pending": u"Changed, press APPLY", "off": u"Off", "warn": u"Needs a look", "ok": u"Working"}

    def selected_mod():
        if selected in mods:
            return mods[selected]
        lst = [m for m in mod_list() if not m.core]
        return lst[0] if lst else mod_list()[0]

    def select(mid):
        global selected
        selected = mid
        renpy.exports.restart_interaction()

    def bubble():
        """What the mechanic says: (mood, text)."""
        active = [m for m in mods.values() if m.enabled and not m.core]
        problems = [m for m in active if m.warnings]
        fresh = [m for m in mods.values() if m.fresh and wanted(m.id)]
        if fresh:
            names = u", ".join(m.name for m in fresh)
            return "happy", u"Ooh, new parts: %s. Hit APPLY and I'll bolt %s in." % (names, u"it" if len(fresh) == 1 else u"them")
        if needs_reload():
            return "happy", u"Changes are waiting. Hit APPLY and I'll restart the engine, it only takes a few seconds."
        if missing_from_save:
            return "worried", u"Heads up: the save you loaded was made with %s, and that's off now. Things might act strange." % u", ".join(missing_from_save)
        if not mods or not active and len(mods) <= 1:
            return "neutral", u"Nothing to fix yet. Drop a mod folder into game/mods and I'll take a look at it."
        if not active:
            return "neutral", u"Every mod is switched off. Running the game stock."
        if problems:
            m = problems[0]
            more = u"" if len(problems) == 1 else u" And %d more need a look." % (len(problems) - 1)
            return "worried", u"%s: %s%s" % (m.name, m.warnings[0], more)
        n = len(active)
        return "happy", u"All %d mod%s look solid. Have fun!" % (n, u"" if n == 1 else u"s")

    # The mechanic is Alison "Ali" Vassos, the game's own mechanic (used with
    # the developer's blessing). She's built from the game's plain image layers,
    # the same ones its "ali" sprite uses, because that sprite reads her story
    # state, which doesn't exist on the main menu. Nothing is copied: the images
    # come from the player's game. If a game update renames them, she's left out.
    MECHANIC_LAYERS = ("ali_base", "ali_outfit_mech_preg_0")
    MECHANIC_FACES = {"neutral": "ali_face_neutral", "happy": "ali_face_happy", "worried": "ali_face_worried"}
    # Drawn on top when the game has them: since 0.3.6.57 her hair and beanie
    # are a layer of their own (before, they were part of ali_base).
    MECHANIC_TOP_LAYERS = ("ali_hair_mech",)
    MECHANIC_NAME = u"Ali"

    def mechanic_image(mood):
        face = MECHANIC_FACES.get(mood, MECHANIC_FACES["neutral"])
        parts = list(MECHANIC_LAYERS) + [face]
        if not all(renpy.exports.has_image(p) for p in parts):
            return None
        parts += [p for p in MECHANIC_TOP_LAYERS if renpy.exports.has_image(p)]
        args = []
        for p in parts:
            args += [(0, 0), p]
        return store.Composite((379, 980), *args)

    def open_folder():
        import subprocess, sys
        path = os.path.join(renpy.config.gamedir, "mods")
        if not os.path.isdir(path):
            os.makedirs(path)
        try:
            if renpy.windows:
                os.startfile(path)
            elif renpy.macintosh:
                subprocess.Popen(["open", path])
            else:
                subprocess.Popen(["xdg-open", path])
        except Exception as e:
            log(u"Could not open the mods folder: %s" % _u(e))

    def menu_page():
        """The menu page that's open under the Mods screen: main menu, load,
        options... None while playing. The game shows a page anew when its
        button is pressed, so the same page pressed again counts as another."""
        d = renpy.exports.get_screen("menu")
        return id(d) if d is not None else None

    def close():
        pending.clear()
        renpy.exports.hide_screen("workbench_mods")
        renpy.exports.restart_interaction()

    # The MODS button in the game's menu.
    screen_add(anchor="main_menu_buttons", use="workbench_nav_button", fallback="skip")


init -999:
    image workbench_mods_idle = workbench.img("mods_idle.png")
    image diary_button_icon_workbench = workbench.img("diary_button_icon_workbench.png")

    # Text styles copied from the look of the game's diary.
    style workbench_heading is default:
        font "BRLNSB.TTF"
        size 34
        color "#ffffff"
    style workbench_body is default:
        font "DejaVuSans.ttf"
        size 22
        color "#ffffff"
    style workbench_dim is workbench_body:
        size 18
        color "#9a9a9a"
    style workbench_link is default:
        background None
        padding (0, 0)
    style workbench_link_text is default:
        font "BRLNSB.TTF"
        size 22
        color "#e066a3"
        hover_color "#ffffff"


screen workbench_nav_button():
    imagebutton auto "workbench_mods_%s":
        action (Function(workbench.close) if renpy.get_screen("workbench_mods") else Show("workbench_mods"))


screen workbench_corner_button():
    # Fallback when the MODS button could not be added to the menu itself.
    textbutton "MODS":
        style "workbench_link"
        text_style "workbench_link_text"
        text_size 40
        align (0.98, 0.03)
        action Show("workbench_mods")


# A tab in the diary's style: the wide frame with a big label (like "DIARY").
screen workbench_tab(label, action=None, active=True, size=60):
    frame padding (0, 0) xysize (336, 84) background None:
        if action is None:
            add "diary_button_menu_large_idle"
        else:
            imagebutton auto "diary_button_menu_large_%s":
                sensitive active
                action action
        text label font "BRLNSB.TTF" size size anchor (0.5, 0.5) align (0.5, 0.5) yoffset 3:
            color ("#ffffff" if active else "#6a6a6a")


# A square on/off box like the wardrobe's colour squares.
screen workbench_switch(on, action, locked=False):
    fixed:
        xysize (41, 40)
        yalign 0.5
        add "button_wardrobe_colour_base":
            matrixcolor TintMatrix("#e066a3" if on else "#303030")
        if locked:
            add "button_wardrobe_colour_frame_idle"
        else:
            imagebutton auto "button_wardrobe_colour_frame_%s":
                action action


screen workbench_mods():
    modal True
    zorder 300
    key "K_ESCAPE" action Function(workbench.close)
    key "game_menu" action Function(workbench.close)

    # The menu's buttons work while this is open. When one of them goes to
    # another page (Load, Options...), this closes.
    default wb_page = workbench.menu_page()
    if workbench.menu_page() != wb_page:
        timer 0.01 action Hide("workbench_mods")
    else:
        # All of it stays in this screen: mods hook into it.
        # Notice mods being added to or removed from the folder while this is open.
        on "show" action Function(workbench.rescan)
        timer 2.0 repeat True action Function(workbench.rescan)

        $ wb_sel = workbench.selected_mod()
        $ wb_mood, wb_say = workbench.bubble()
        $ wb_img = workbench.mechanic_image(wb_mood)

        # Dim the menu page behind; its buttons go on top. (Without a menu, the
        # player stays visible on the left, just like in the diary.)
        if wb_page is not None:
            add Solid("#000000b0")
            if renpy.has_screen("navigation"):
                use navigation
        add "diary_ui_bg"

        # The mechanic, cut by the stripe like the characters in the diary.
        if wb_img:
            add AlphaMask(Fixed(Transform(wb_img, xpos=620, xanchor=0.5, yalign=1.0), xysize=(1920, 1080)), workbench.img("stripe_mask.png"))

        # ---- tabs
        hbox anchor (0, 0) pos (875, 100) spacing 4:
            use workbench_tab("MODS")
            use workbench_tab("APPLY", Function(workbench.apply_changes), workbench.needs_reload(), size=48)
            frame padding (0, 0) xysize (84, 84) background None:
                add "diary_button_icon_return" anchor (0.5, 0.5) align (0.5, 0.5)
                imagebutton auto "diary_button_menu_small_%s":
                    action Function(workbench.close)

        # ---- what she says, in the game's own speech bubble
        frame:
            anchor (0.0, 0.0) pos (880, 205)
            padding (29, 8, 10, 24)
            xmaximum 870
            background Frame("gui/bubble_speech.webp", 24, 7, 0, 19)
            text workbench.q(wb_say) font "BRLNSB.TTF" size 25 color "#ffffff"

        # ---- mod list
        viewport:
            pos (875, 345) xysize (330, 640)
            scrollbars "vertical"
            vscrollbar_unscrollable "hide"
            mousewheel True
            draggable True
            vbox:
                spacing 14
                for m in workbench.mod_list():
                    $ st = workbench.status(m)
                    hbox:
                        spacing 14
                        use workbench_switch(workbench.wanted(m.id) and not m.removed, Function(workbench.toggle, m.id), locked=(m.core or m.removed))
                        button:
                            style "workbench_link"
                            xsize 260
                            action Function(workbench.select, m.id)
                            vbox:
                                text workbench.q(m.name):
                                    font "BRLNSB.TTF" size 26
                                    color ("#ffffff" if m is wb_sel else "#b4b4b4")
                                    hover_color "#e066a3"
                                text workbench.STATUS_TEXT[st] style "workbench_dim" color workbench.STATUS_COLOUR[st]
                null height 10
                textbutton "OPEN MODS FOLDER":
                    style "workbench_link"
                    text_style "workbench_link_text"
                    action Function(workbench.open_folder)

        # ---- details of the selected mod
        viewport:
            pos (1235, 345) xysize (560, 640)
            scrollbars "vertical"
            vscrollbar_unscrollable "hide"
            mousewheel True
            draggable True
            vbox:
                spacing 6
                xsize 530
                text workbench.q(wb_sel.name) style "workbench_heading" size 42
                text workbench.q(u"Version %s%s" % (wb_sel.version, (u"  ·  " + wb_sel.author) if wb_sel.author else u"")) style "workbench_dim"
                text workbench.q(u"game/" + wb_sel.path) style "workbench_dim"
                if wb_sel.description:
                    null height 10
                    text workbench.q(wb_sel.description) style "workbench_body"
                elif wb_sel.legacy:
                    null height 10
                    text "A classic mod without a mod.json, so there's no description. It works as usual." style "workbench_body"
                if wb_sel.warnings:
                    null height 16
                    text "Needs a look" style "workbench_heading" color "#e066a3"
                    for w in wb_sel.warnings:
                        text workbench.q(w) style "workbench_body" size 20
                if wb_sel.fresh:
                    null height 16
                    text "Just arrived." style "workbench_heading" size 28
                    text "Press APPLY to load it. Workbench will then show what it changes." style "workbench_body" size 20
                elif wb_sel.removed:
                    null height 16
                    text "Folder removed." style "workbench_heading" size 28
                    text "Press APPLY to unload it." style "workbench_body" size 20
                elif not wb_sel.enabled:
                    null height 16
                    text "Switched off." style "workbench_heading" size 28
                    text "Switch it on and press APPLY to see what it changes." style "workbench_body" size 20
                if wb_sel.settings and wb_sel.enabled:
                    null height 16
                    text "Settings" style "workbench_heading"
                    for st in wb_sel.settings:
                        hbox:
                            spacing 14
                            xfill True
                            text workbench.q(st.label) style "workbench_body" size 21 yalign 0.5 xsize 300
                            if st.kind == "toggle":
                                use workbench_switch(bool(st.value), Function(st.toggle))
                            elif st.kind == "number":
                                hbox spacing 10 yalign 0.5:
                                    textbutton "-" style "workbench_link" text_style "workbench_link_text" text_size 30 action Function(st.nudge, -1)
                                    text workbench.q(st.value) style "workbench_body" min_width 60 text_align 0.5 yalign 0.5
                                    textbutton "+" style "workbench_link" text_style "workbench_link_text" text_size 30 action Function(st.nudge, 1)
                            elif st.kind == "slider":
                                $ wb_typed = st.typed()
                                button:
                                    xysize (90, 36)
                                    padding (4, 0)
                                    yalign 0.5
                                    background Solid("#ffffff14")
                                    hover_background Solid("#e066a355")
                                    selected_background Solid("#ffffff40")
                                    selected renpy.get_editable_input_value() == (wb_typed, True)
                                    action Function(wb_typed.start)
                                    input value wb_typed allow "-.0123456789" length 8 size 22 color "#ffffff" align (0.5, 0.5)
                            else:
                                textbutton workbench.q(st.value) style "workbench_link" text_style "workbench_link_text" yalign 0.5 action Function(st.cycle)
                        if st.kind == "slider":
                            bar value st.slide():
                                xysize (480, 20)
                                left_bar Solid("#e066a3")
                                right_bar Solid("#584759")
                                thumb Solid("#ffffff", xsize=12, ysize=20)
                                thumb_offset 0
                                left_gutter 0
                                right_gutter 0
                        if st.description:
                            text workbench.q(st.description) style "workbench_dim"
                if wb_sel.enabled and not wb_sel.fresh and not wb_sel.removed and (wb_sel.hooks or not wb_sel.core):
                    null height 16
                    text "What it changes" style "workbench_heading"
                    for h in wb_sel.hooks or [None]:
                        text (workbench.q(u"·  " + h) if h else "Only adds its own content.") style "workbench_body" size 20

        # The stripe goes on top, like in the diary.
        add "diary_ui_frame"


init 9999 python in workbench:
    # Hover image: the game's own purple brush stroke under our text, like the
    # other menu buttons. Without that image, hover just shows the text.
    if renpy.exports.has_image("menuselect_hover"):
        renpy.exports.image("workbench_mods_hover",
            store.Composite((345, 67), (0, 0), "menuselect_hover", (0, 0), "workbench_mods_idle"))
    else:
        renpy.exports.image("workbench_mods_hover", "workbench_mods_idle")
