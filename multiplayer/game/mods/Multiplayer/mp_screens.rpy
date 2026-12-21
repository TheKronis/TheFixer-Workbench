# Multiplayer - screens.
#
#   mp_overlay      always on: runs the timer, shows notifications
#   mp_room         inside the travel screen, under its buttons: the other
#                   players standing where you are
#   mp_panel        host / join / leave, who's online and where, chat
#   mp_player_menu  click another player: wave, give an item, give money

init -10 python in mp:

    import __builtin__ as _bi
    # Text boxes are made again on every load of the code (their class is new).
    net.S.ui["field_objs"] = _bi.dict()

    PINK = "#e0458d"
    DARK = "#16131ce8"

    class Field(store.InputValue):
        """A text box in the panel. Enter runs on_enter."""
        default = False

        def __init__(self, key, on_enter=None, store_to=None, length=None):
            self.key = key
            self.on_enter = on_enter
            self.store_to = store_to

        def get_text(self):
            fields = net.S.ui.setdefault("fields", _bi.dict())
            if self.key not in fields and self.store_to:
                fields[self.key] = getattr(store.persistent, self.store_to) or u""
            return fields.get(self.key, u"")

        def set_text(self, s):
            net.S.ui.setdefault("fields", _bi.dict())[self.key] = s
            if self.store_to:
                setattr(store.persistent, self.store_to, s.strip() or None)
            renpy.restart_interaction()

        def enter(self):
            if self.on_enter is not None:
                self.on_enter()
            renpy.restart_interaction()
            raise renpy.IgnoreEvent()

    def F(key, **kw):
        cache = net.S.ui["field_objs"]
        if key not in cache:
            cache[key] = Field(key, **kw)
        return cache[key]

style mp_frame is frame:
    background Frame(Solid("#16131cee"), 0, 0)
    padding (28, 22)
style mp_title is text:
    size 34
    color "#e0458d"
    bold True
style mp_text is text:
    size 22
    color "#f2eef5"
style mp_small is text:
    size 18
    color "#b9b0c2"
style mp_button is button:
    background Solid("#2a2433")
    hover_background Solid("#e0458d")
    insensitive_background Solid("#221d29")
    padding (16, 7)
style mp_button_text is text:
    size 20
    color "#f2eef5"
    hover_color "#ffffff"
    insensitive_color "#6d6575"
style mp_input is input:
    size 22
    color "#ffffff"


screen mp_overlay():
    zorder 150
    if not main_menu:
        timer 0.25 repeat True action Function(mp.tick)
    # notifications, top right
    if mp.net.S.ui.get("toasts"):
        vbox:
            xalign 0.985 ypos 90 spacing 6
            for when, msg in mp.net.S.ui["toasts"]:
                frame:
                    background Solid("#16131cd8")
                    padding (16, 8)
                    xmaximum 640
                    text msg style "mp_text" size 20


# The other players standing where you are, on the right of the room. This is
# the first thing in the travel screen, so its buttons and bars stay on top.
screen mp_room():
    $ mp_here = mp.here_with_me()
    for mp_i, mp_p in enumerate(mp_here[:3]):
        $ mp_pic = mp.avatar_of(mp_p["id"])
        if mp_pic is not None:
            fixed:
                fit_first True
                xanchor 0.5 yanchor 1.0
                xpos 1560 - mp_i * 300 ypos 1060
                imagebutton:
                    idle Transform(mp_pic, zoom=1.55)
                    hover Transform(mp_pic, zoom=1.55, matrixcolor=BrightnessMatrix(0.08))
                    focus_mask True
                    action [workbench.tip_clear(), Show("mp_player_menu", pid=mp_p["id"])]
                    hovered workbench.tip_on(mp.name_of(mp_p["id"]))
                    unhovered workbench.tip_off()
                frame:
                    background Solid("#16131cc0")
                    padding (12, 4)
                    xalign 0.5 ypos 20
                    text mp.name_of(mp_p["id"]) style "mp_text" size 22 color "#e0458d"


screen mp_panel():
    modal True
    zorder 160
    add Solid("#00000088")
    frame style "mp_frame":
        xalign 0.5 yalign 0.45
        xsize 1100
        vbox:
            spacing 14
            hbox:
                xfill True
                text "MULTIPLAYER" style "mp_title"
                textbutton "Close" style "mp_button" xalign 1.0 action Hide("mp_panel")

            if not mp.online():
                use mp_panel_offline
            else:
                use mp_panel_online


screen mp_panel_offline():
    vbox:
        spacing 14
        text "Play your own story, together: see each other in the same places, chat, and give each other things." style "mp_small"
        hbox:
            spacing 12
            text "Your name" style "mp_text" yalign 0.5 min_width 170
            button style "mp_button" xsize 420 action mp.F("name", store_to="mp_name").Enable():
                input value mp.F("name", store_to="mp_name") style "mp_input" length 24
        hbox:
            spacing 12
            text "Password" style "mp_text" yalign 0.5 min_width 170
            button style "mp_button" xsize 420 action mp.F("password", store_to="mp_password").Enable():
                input value mp.F("password", store_to="mp_password") style "mp_input" length 40
            text "Optional. Host and players type the same one." style "mp_small" yalign 0.5
        null height 6
        text "HOST" style "mp_title" size 24
        hbox:
            spacing 12
            textbutton "Host a game" style "mp_button" action Function(mp.do_host) sensitive bool(persistent.mp_name)
            text "Others join you at your address, port [persistent.mp_port]." style "mp_small" yalign 0.5
        if mp.local_addresses():
            text "Your address on this network: " + ", ".join(mp.local_addresses()) style "mp_small"
        text "From outside your home network: forward port [persistent.mp_port] on your router, or use Tailscale or ZeroTier and give them that address. Set a password if you forward the port." style "mp_small"
        null height 6
        text "JOIN" style "mp_title" size 24
        hbox:
            spacing 12
            text "Address" style "mp_text" yalign 0.5 min_width 170
            button style "mp_button" xsize 420 action mp.F("address", store_to="mp_address", on_enter=mp.do_join).Enable():
                input value mp.F("address", store_to="mp_address", on_enter=mp.do_join) style "mp_input" length 60
            textbutton "Join" style "mp_button" action Function(mp.do_join) sensitive bool(persistent.mp_name)
        if not persistent.mp_name:
            text "Pick a name first." style "mp_small" color "#e0458d"


screen mp_panel_online():
    hbox:
        spacing 28
        # who's online and where
        vbox:
            xsize 470
            spacing 8
            text ("YOU ARE HOSTING" if mp.role() == "host" else "CONNECTED") style "mp_title" size 24
            for mp_p in mp.players():
                $ mp_st = mp_p.get("state") or {}
                frame:
                    background Solid("#221d29")
                    padding (12, 8)
                    xfill True
                    vbox:
                        text mp.esc(mp_p["name"]) + (" (you)" if mp_p["id"] == mp.net.S.my_id else "") style "mp_text" color "#e0458d"
                        text mp.esc(mp_st.get("place", "...")) + "   " + mp.esc(mp_st.get("time", "")) style "mp_small"
                        if mp_p["id"] != mp.net.S.my_id:
                            hbox:
                                spacing 8
                                textbutton "Wave" style "mp_button" text_size 17 action Function(mp.wave, mp_p["id"])
                                textbutton "Give..." style "mp_button" text_size 17 action Show("mp_player_menu", pid=mp_p["id"])
            null height 8
            textbutton ("Stop hosting" if mp.role() == "host" else "Leave") style "mp_button" action Function(mp.do_leave)
        # chat
        vbox:
            xsize 540
            spacing 8
            text "CHAT" style "mp_title" size 24
            frame:
                background Solid("#0f0d13")
                padding (12, 10)
                xfill True
                ysize 360
                vbox:
                    yalign 1.0
                    spacing 4
                    for mp_when, mp_who, mp_text in mp.net.S.ui["chat"][-12:]:
                        text "{color=#e0458d}" + mp.esc(mp_who) + ":{/color} " + mp.esc(mp_text) style "mp_text" size 19
            hbox:
                spacing 8
                button style "mp_button" xsize 430 action mp.F("chat", on_enter=mp.send_chat).Enable():
                    input value mp.F("chat", on_enter=mp.send_chat) style "mp_input" length 300
                textbutton "Send" style "mp_button" action Function(mp.send_chat)


screen mp_player_menu(pid):
    modal True
    zorder 170
    add Solid("#00000066")
    $ mp_items = mp.giftable()
    frame style "mp_frame":
        xalign 0.5 yalign 0.45
        xsize 760
        vbox:
            spacing 12
            hbox:
                xfill True
                text mp.name_of(pid) style "mp_title"
                textbutton "Close" style "mp_button" xalign 1.0 action Hide("mp_player_menu")
            textbutton "Wave" style "mp_button" action [Function(mp.wave, pid), Hide("mp_player_menu")]
            text "GIVE MONEY  (you have £[player.cash])" style "mp_title" size 22
            hbox:
                spacing 8
                for mp_amount in (1, 5, 10, 20, 50):
                    textbutton "£%d" % mp_amount style "mp_button" action Function(mp.give_money, pid, mp_amount) sensitive player.cash >= mp_amount
            text "GIVE AN ITEM" style "mp_title" size 22
            if not mp_items:
                text "Nothing in your bag you can give." style "mp_small"
            else:
                viewport:
                    ysize 330
                    mousewheel True
                    scrollbars "vertical"
                    vbox:
                        spacing 8
                        for mp_row in range(0, len(mp_items), 2):
                            hbox:
                                spacing 8
                                for mp_it, mp_qty in mp_items[mp_row:mp_row + 2]:
                                    button style "mp_button" xsize 340 action Function(mp.give_item, pid, mp_it):
                                        hbox:
                                            spacing 10
                                            add Transform(mp_it.class_name, zoom=0.5) yalign 0.5
                                            text mp.esc(mp_it.name) + "  x%d" % mp_qty style "mp_button_text" size 18 yalign 0.5
