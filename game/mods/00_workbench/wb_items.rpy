# Workbench content - new items, shop stock and perks, done save-safely.
#
# The game keeps items and perks as objects inside the save (in item_list, in
# inventories, in shops, in the player's perk list). A mod that just creates
# them breaks saves the moment it's switched off: the save still holds the
# objects, but their pictures are gone. Workbench handles that:
#
#   - creates the mod's items/perks when they're first needed, in new games
#     and in old saves alike;
#   - stocks shops with them;
#   - remembers in the save which mod made what;
#   - when a save is loaded with that mod off or uninstalled (or the player
#     switches it off mid-game), removes them from inventories, shops and the
#     perk list.
#
#   workbench.item(id, name, desc, icon, ...)     a new item
#   workbench.shop_add(shop, item_id, amount)     put an item on sale
#   workbench.perk(id, name, desc, icon, ...)     a new perk
#   workbench.location(id, name, district, entry, background, ...)   a new place
#   workbench.quest(id, title, description, steps, ...)   a new quest
#   workbench.npc(id, first, last, bio, portrait, where, ...)  a new character
#   workbench.job(id, title, description, place, pay, hours, days, shift, scene)  a job
#   workbench.shop(id, name, place, items, hours, days)  a shop
#   workbench.clothes(id, slot, name, desc, icon, art, ...)   a new piece of clothing
#   workbench.hairstyle(id, name, art, min_length=2, neck="tied")  a new hairstyle
#   workbench.get(id)                             the item/perk object (or None)

init -1000 python in workbench:

    _objects = []          # [(mod, id, kind, factory)] in registration order
    _shop_stock = []       # [(mod, shop name, item id, amount)]
    _objects_ready = [False]

    def _register_object(mod, oid, kind, factory, icon):
        if any(o[1] == oid for o in _objects):
            warn(mod, u"%s: the id '%s' is used twice." % (kind, oid))
            return
        if icon is not None:
            path = _resolve_path(mod, icon)
            try:
                renpy.exports.image(oid, path)        # the game looks icons up by the item's id
            except Exception:
                warn(mod, u"%s '%s': could not use the picture '%s'." % (kind, oid, _u(icon)))
        _objects.append((mod, oid, kind, factory))

    def item(id, name, desc, icon, value=100, type="item", stackable=False, **kwargs):
        """A new item. `id` is your prefixed name (e.g. "mymod_cookie"); the
        object is available as store.<id> (and workbench.get(id)) in game.
        icon:  the item's picture, path relative to your mod folder.
        type:  "item", "consumable" (stacks, used up), "junk" (stacks, sells)...
        When the player uses it from the inventory, the label <id>_action runs
        if you define one.
        Other keyword arguments go straight to the game's Item class."""
        mod = _caller_mod()
        def factory():
            return store.Item(name, desc, id, value=value, type=type, stackable=stackable, **kwargs)
        _register_object(mod, id, "item", factory, icon)
        if mod is not None:
            mod.hooks.append(u"adds the item \"%s\"" % _u(name))
        return id

    def shop_add(shop, item_id, amount=1):
        """Put an item on sale in one of the game's shops, e.g.
        shop_add("shop_milk", "mymod_cookie", 3). list_shops() shows the shops."""
        mod = _caller_mod()
        _shop_stock.append((mod, shop, item_id, amount))
        if mod is not None:
            mod.hooks.append(u"sells '%s' in %s" % (item_id, shop))

    _auto_perks = []        # [mod, perk id, when]

    def _sync_perks():
        """Give or take the perks that have a when=."""
        p = getattr(store, "player", None)
        if not _auto_perks or getattr(store, "main_menu", False) or not _game_ready() or not hasattr(p, "perk_list"):
            return
        for entry in list(_auto_perks):
            mod, oid, when = entry
            it = getattr(store, oid, None)
            if it is None or (mod is not None and not mod.enabled):
                continue
            try:
                on = bool(when())
            except Exception:
                _auto_perks.remove(entry)       # once is enough: this runs all the time
                warn(mod, u"perk '%s': when= failed, so it's no longer checked (see workbench_log.txt)." % oid)
                log(_u(traceback.format_exc()), mod)
                continue
            if on and it not in p.perk_list:
                p.add_perk(it, check=False)
            elif not on and it in p.perk_list:
                p.remove_perk(it, check=False)
                if getattr(store, "selected_perk", None) is it:
                    store.selected_perk = None

    def perk(id, name, desc, icon, when=None, **kwargs):
        """A new perk. Give it with player.add_perk(store.<id>), check with
        player.has_perk(store.<id>). Keyword arguments go to the game's
        PerkClass (desire_add=..., mood_multi=..., and so on).
        when:  a function; she has the perk exactly while it returns True."""
        mod = _caller_mod()
        if when is not None:
            _auto_perks.append([mod, id, when])
        def factory():
            return store.PerkClass(name, desc, id, **kwargs)
        _register_object(mod, id, "perk", factory, icon)
        if mod is not None:
            mod.hooks.append(u"adds the perk \"%s\"" % _u(name))
        return id

    def get(oid):
        if oid in _clothes:
            oid = _clothes[oid]["item"]
        elif oid in _accessories:
            oid = _accessories[oid]["item"]
        return getattr(store, oid, None)

    def list_shops():
        """The game's shops (inventories called shop_...) and mods' shops, for shop_add."""
        Inv = getattr(store, "Inventory", None)
        return sorted(k for k, v in vars(store).items() if Inv is not None and isinstance(v, Inv) and (k.startswith(("shop_", "stall_")) or k in _shops))

    # -- shops -----------------------------------------------------------------
    #
    # A game shop is an Inventory: what it sells is its shop_list, what's in
    # stock now its inv; stock() restocks it from the list. The game opens one
    # with the screen inventory_itemshop_screen(what_inv=<the shop>).

    _shops = {}

    def shop(id, name, place, items=(), hours=None, days="all", button=u"Browse the shop", icon="action_shop"):
        """A shop of your own, with a button at `place`. It's the game's shop
        screen, so buying works like everywhere else.
        name:   the shop's name, shown in the shop screen
        place:  where it is: a location id
        items:  what it sells: item ids, or (item id, how many) pairs; your
                items and clothes or the game's ("item_beer"). More with
                shop_add(id, ...).
        hours:  (open, close), e.g. (8, 20); None = always open
        days:   "all", "weekdays", "weekend" or a list of day names
        It restocks every morning, like the game's shops."""
        mod = _caller_mod()
        if isinstance(days, basestring):
            days = DAY_SETS.get(days.lower(), (days,))
        _shops[id] = dict(mod=mod, place=place, hours=hours, days=tuple(days), name=name)
        def factory():
            return store.Inventory(name)
        _register_object(mod, id, "shop", factory, None)
        for entry in items:
            iid, amount = (entry if isinstance(entry, (tuple, list)) else (entry, 1))
            _shop_stock.append((mod, id, iid, amount))
        b = action_button(icon, button, [store.SetVariable("workbench_shop_id", id), store.Jump("workbench_shop_open")],
                          show=lambda: at(place) and getattr(store, id, None) is not None and shop_open(id))
        b.mod = mod
        if mod is not None:
            mod.hooks.append(u"adds the shop \"%s\"" % _u(name))
        return id

    def shop_open(id):
        """True while the shop is open (its hours and days)."""
        info = _shops.get(id)
        if not info:
            return False
        tm = store.t
        if info["days"] and tm.wkday not in info["days"]:
            return False
        if info["hours"]:
            a, b = int(info["hours"][0]), int(info["hours"][1])
            h = tm.hour
            return (a <= h < b) if a < b else (h >= a or h < b)
        return True

    def _open_shop(id):
        """What the shop button does: open the shop, then back to the map."""
        store.workbench_shop_id = id
        renpy.exports.jump("workbench_shop_open")

    def _shop_begin():
        tc = tip_clear()
        for a in (tc if isinstance(tc, list) else [tc]):
            try:
                a()
            except Exception:
                pass
        renpy.exports.hide_screen("travel_screen")

    def _restock_shops(day):
        for id in _shops:
            s = getattr(store, id, None)
            if s is not None:
                try:
                    s.stock()
                except Exception:
                    log(_u(traceback.format_exc()), _shops[id]["mod"])

    # -- quests ----------------------------------------------------------------
    #
    # The game's quests live in its quest log (`log`, a Questlog): a Quest has
    # goals, and stages that each switch one goal on, in order. The game also
    # keeps a QuestClass object per quest (store.quest_scav...) with `.active`.
    # workbench.quest builds both the way the game does, so a mod quest shows in
    # the diary like the game's own.

    _quests = {}           # id -> dict(mod, steps)
    QUEST_TABS = {"jobs": "Jobs", "tasks": "Misc", "misc": "Misc", "missions": "Institute", "institute": "Institute"}

    def quest(id, title, description, steps, tab="tasks", image=None, _job=None):
        """A new quest in the diary.
        steps:  the objectives in order, as text; or (step_id, text) pairs if
                you want to name them. Default step ids are <id>_1, <id>_2...
        tab:    "tasks" (the default), "jobs" or "missions"
        image:  a 500x1080 picture shown next to the quest in the diary, like
                the game's character art (optional)
        Start it with quest_start(id), move on with quest_next(id)."""
        mod = _job["mod"] if _job is not None else _caller_mod()
        steps = [(s if isinstance(s, (tuple, list)) else (u"%s_%d" % (id, n + 1), s)) for n, s in enumerate(steps)]
        tabname = QUEST_TABS.get(_u(tab).lower(), tab)
        if not steps:
            warn(mod, u"quest '%s' has no steps." % id)
            return
        def factory():
            # Built like the game's own quests: one goal per step, and one
            # stage per goal that switches it on (the Quest numbers and chains
            # the stages). QuestClass.quest_name can't be used: it passes its
            # lists to Quest one place off.
            qc = store.QuestClass()
            qc.questname, qc.questdesc, qc.faction = title, description, tabname
            if _job is not None:                  # a job: the game's own job fields
                qc.quest_job(_job["pay_now"](), tuple(_job["starts"]), tuple(_job["days"]))
            goals = [store.Goal(sid, text) for sid, text in steps]
            stages = [store.Stage(sid) for sid, _ in steps]
            # The quest log names quests by their id and shows the id as the
            # heading, so (like the game) the log id is the title; Workbench
            # finds the quest through store.<id>.quest instead.
            ql = getattr(store, "quests", None) or []
            if any(getattr(x, "_id", None) == title for x in ql):
                warn(mod, u"quest '%s': the game already has a quest called \"%s\"; give yours another title." % (id, _u(title)))
            q = store.Quest(title, description, tabname, qc, goals, stages, id=title,
                            image=(id if image is not None else None))
            qc.quest = q
            if isinstance(getattr(store, "quests", None), list):
                store.quests.append(q)
            store.log.addquest(q)
            return qc
        if image is not None:
            try:   # the diary shows the picture called diary_quest_<image>
                renpy.exports.image("diary_quest_" + id, _resolve_path(mod, image))
            except Exception:
                warn(mod, u"quest '%s': could not use the picture '%s'." % (id, _u(image)))
        _register_object(mod, id, "quest", factory, None)
        _quests[id] = dict(mod=mod, steps=[sid for sid, _ in steps])
        if mod is not None:
            mod.hooks.append((u"adds the job \"%s\"" if _job is not None else u"adds the quest \"%s\"") % _u(title))
        return id

    def _quest(id):
        qc = getattr(store, id, None)
        q = getattr(qc, "quest", None)
        if q is None:
            raise Exception(u"workbench: no quest '%s' in this save. Is the mod that adds it on?" % id)
        return qc, q

    def quest_start(id, notify=True):
        """Show the quest in the diary at its first step."""
        _ensure_objects()
        qc, q = _quest(id)
        if qc.active:
            return
        popup = store.show_notif_popup
        if not notify:
            store.show_notif_popup = lambda *a, **k: None
        try:
            store.log.assign(q._id)
        finally:
            store.show_notif_popup = popup

    def quest_next(id):
        """The current step is done: move to the next one, or complete the
        quest after the last step."""
        qc, q = _quest(id)
        if not qc.active:
            quest_start(id)
            return
        if qc.active != 1:
            return
        st = q.stage()
        if st is None:
            return
        store.log.markdone(st.triggers(), q)

    def quest_complete(id):
        """Complete the quest now, whatever step it's at."""
        qc, q = _quest(id)
        if not qc.active:
            quest_start(id, notify=False)
        if qc.active == 1:
            store.log.complete_quest(quest=q)

    def quest_step(id):
        """The id of the step the quest is at: None before it starts,
        "done" once completed."""
        qc = getattr(store, id, None)
        if qc is None or not getattr(qc, "active", 0):
            return None
        if qc.active == 2:
            return "done"
        st = qc.quest.stage()
        return st.triggers() if st is not None else None

    def quest_active(id):
        """True while the quest is started and not completed."""
        qc = getattr(store, id, None)
        return getattr(qc, "active", 0) == 1

    def quest_done(id):
        qc = getattr(store, id, None)
        return getattr(qc, "active", 0) == 2

    def _unlink_quest(qc):
        q = getattr(qc, "quest", None)
        lg = getattr(store, "log", None)
        if q is None or lg is None:
            return
        for tab, lst in list(lg._quests.items()):
            while q in lst:
                lst.remove(q)
        ql = getattr(store, "quests", None)
        if isinstance(ql, list):
            while q in ql:
                ql.remove(q)
        if lg.qvar is q:
            first = lg._firstquest()
            lg.qvar = first
            if first is not None:
                lg.tvar = first.tab()
        if getattr(lg, "_tracked", None) is q:
            lg._tracked = None

    # -- NPCs ------------------------------------------------------------------
    #
    # The game's characters are Npc objects (love, lust, a diary bio) kept in
    # lists like npc_all. Each has a function <name>_here() saying whether
    # they're at a place right now; the diary uses it for "Location - ...",
    # and the travel screen shows their "Talk to" button when it's true.
    # workbench.npc builds all of that the same way.

    _npcs = {}             # id -> dict(mod, where, button)
    NPC_LISTS = ("npc_all", "npc_unique", "npc_girls", "npc_girls_pregnant", "npc_girls_whore", "diary_people_list")

    def npc(id, first, last="", bio="", portrait=None, where=None, talk=None,
            group="other", colour="#ffffff", female=True, love=10, **kwargs):
        """A new character.
        first, last: their name ("Jess", "Moreau"); `first` is what they're
                     called in dialogue
        bio:         the line under their name in the diary
        portrait:    picture for the diary's people page, about 450x980
                     (they face right; the diary flips it)
        where:       a function returning where they are right now: a
                     location id ("loc_park"), or None for nowhere. Called
                     whenever the game asks.
        talk:        label the "Talk to" button jumps to (default <id>_talk)
        group:       the diary group they're listed under
        love:        starting love (0-100); kwargs go to the game's Npc class
        In dialogue, use <id>.name: `mymod_jess.name "Hi!"`. The first time
        they speak, they're added to the diary like the game's characters.
        Returns their talk button; give it a drawer with .drawer_add(...)."""
        mod = _caller_mod()
        portrait_name = None
        if portrait is not None:
            portrait_name = id + "_portrait"
            try:
                renpy.exports.image(portrait_name, _resolve_path(mod, portrait))
            except Exception:
                warn(mod, u"npc '%s': could not use the picture '%s'." % (id, _u(portrait)))
                portrait_name = None
        def factory():
            n = store.Npc(fname=first, sname=last, bio_image=portrait_name or u"", bio_text=bio,
                          bio_group=group, colour=colour, is_female=female, love=love, **kwargs)
            n._original_name = id                 # the diary looks up <id>_here
            n.classname = store.Character(first, color=colour)
            n.add_to_list()
            return n
        _register_object(mod, id, "npc", factory, None)

        def here(location=None, where=False, class_loc=False):
            """Like the game's <name>_here(): is the character at `location`
            (default: where the player is)? where=True gives a description
            of where they are; class_loc=True gives the place itself."""
            n = getattr(store, id, None)
            cur = _npc_place(id) if n is not None and n.active and not n.dead else None
            if class_loc:
                return cur
            if cur is None and not where:
                return False
            if location is None:
                location = getattr(store, "loc_cur", None)
            return store.npc_here_check(location, cur, where)
        here.__name__ = _nat(id + "_here")
        setattr(store, id + "_here", here)

        talk_label = talk or (id + "_talk")
        b = action_button("action_talk",
                          lambda: u"Talk to " + _u(getattr(getattr(store, id, None), "setname", first)),
                          talk_label, show=lambda: bool(here()))
        b.group = "talk"
        b.mod = mod
        _npcs[id] = dict(mod=mod, where=where, button=b)
        if mod is not None:
            mod.hooks.append(u"adds the character %s" % _u(first))
        return b

    def _npc_place(id):
        info = _npcs.get(id)
        if not info or info["where"] is None:
            return None
        try:
            p = info["where"]()
        except Exception:
            warn(info["mod"], u"npc '%s': its where() failed (see workbench_log.txt)." % id)
            log(_u(traceback.format_exc()), info["mod"])
            return None
        if isinstance(p, basestring):
            p = getattr(store, p, None)
        return p

    def _unlink_npc(obj):
        for name in NPC_LISTS:
            lst = getattr(store, name, None)
            if isinstance(lst, list):
                while obj in lst:
                    lst.remove(obj)
        for other in list(getattr(store, "npc_all", None) or []):
            for attr in ("sex_who_class", "preg_who", "babies_who"):
                d = getattr(other, attr, None)
                if isinstance(d, dict) and obj in d:
                    del d[obj]
            if getattr(other, "pregnant_who", None) is obj:
                other.pregnant_who = None

    # -- clothes ---------------------------------------------------------------
    #
    # The player's picture is one LayeredImage, "pc". Each clothing slot has a
    # group of conditions in it ("c.top == 25" -> that top's picture). An outfit
    # (Clothes) stores a number per slot, and reads a piece's flags (skirt,
    # cleavage...) from the item called item_<slot>_<number>. The game draws a
    # piece from images named pc_<slot>_<name>_base / _trim, tinted with the
    # wardrobe's colours (<slot>_primary_colour_transform...).
    # workbench.clothes builds all of that for a mod's piece.

    _clothes = {}          # id -> dict(mod, slot, number, item, art)
    CLOTHES_SLOTS = ("top", "bottom", "outfit", "pants", "bra", "socks", "coat", "bsuit", "hat", "gloves")
    # Pieces drawn in several places (a hat behind and in front of the hair,
    # a glove on each hand). Since 0.3.6.57 the game draws numbers >= 1000
    # from images called <slot>_<number>_<part>_layer, so there the parts are
    # found in the picture itself. For older versions: which game piece each
    # part is drawn with, as (text in its condition, its image name).
    CLOTHES_OLD_ANCHORS = {
        "hat": {"back": ("", "witch_back_layered"), "onhair": ("", "hat_maid_layered"),
                "front": ("", "hat_ghost_layered")},
        "gloves": {"larm": ("", "fingerless_gloves_l_layer"), "rarm": ("", "fingerless_gloves_r_layer"),
                   "larm_hold": ("left_hand", "fingerless_gloves_l_above_layer"),
                   "larm_cover": ("cover_breast", "fingerless_gloves_l_above_layer")},
    }
    # What a piece's main picture (<art>_base.png) is, for slots without one.
    CLOTHES_MAIN_PART = {"hat": "front"}
    _clothes_layers_done = set()

    def _clothes_number(id, slot):
        import zlib
        n = 5000 + (zlib.crc32(_nat(id)) & 0xffffffff) % 4000
        taken = set(info["number"] for info in _clothes.values() if info["slot"] == slot)
        while n in taken:
            n += 1
        return n

    def clothes(id, slot, name, desc, icon, art, value=50, outfits=("daily",), scene_look=None, scene_art=None, **flags):
        """A new piece of clothing for the wardrobe.
        slot:    "top", "bottom", "outfit", "pants", "bra", "socks", "coat",
                 "bsuit", "hat" or "gloves"
        name, desc, value: as for items (shown in the wardrobe and shops)
        icon:    the wardrobe/shop icon, like the game's item icons
        art:     the start of your picture files, e.g. "clothes/tee" for
                 clothes/tee_base.png (and optionally tee_trim.png, and the
                 variants tee_base_1.png..._3.png for pregnancy). 554x980, the
                 size of the player's body picture, drawn in white/grey: the
                 wardrobe's colours tint _base (primary) and _trim (secondary).
                 Parts drawn elsewhere: tee_<part>_base.png / _trim.png.
                 hat: back, onhair, front (tee_base.png = front)
                 gloves: larm, rarm, larm_hold (holding something),
                         larm_cover (covering her chest)
                 tops, outfits, coats (0.3.6.57+): larm, rarm, larm_above,
                         rarm_above, neck, under, larm_cover...
        outfits: the outfit tabs it suits: "school", "daily", "party",
                 "sport", "swim", "home"
        scene_look: in the game's scene pictures (dancing, the beach, jobs...),
                 draw it like this game piece of the same slot, e.g.
                 "item_top_19". Without it, scenes don't draw it at all.
        scene_art: your own pictures for scenes: {scene image: picture file},
                 e.g. {"activity_sweep_layeredimage": "clothes/tee_sweep.png"},
                 drawn in the layer where that scene draws this slot and tinted
                 like _base. Overrides scene_look in those scenes.
        flags:   what it shows, as in the game's items: skirt, clevage, belly,
                 ass, thong, slutty, braless, pantsless, pokenips,
                 exposed_nips ("pri"...), covers_top, covers_bottom...
        The player owns it once it's in the wardrobe: wardrobe.take(...).
        Returns the item's name, item_<slot>_<number>."""
        mod = _caller_mod()
        if slot not in CLOTHES_SLOTS:
            warn(mod, u"clothes '%s': slot '%s' isn't supported; use one of %s." % (id, slot, u", ".join(CLOTHES_SLOTS)))
            return None
        number = _clothes_number(id, slot)
        item_name = u"item_%s_%d" % (slot, number)
        # Register the picture files under the game's names.
        files = []
        try:
            all_files = renpy.exports.list_files()
            prefix = _u(art)
            if mod is not None and not any(f.startswith(prefix + "_") for f in all_files):
                prefix = mod.path + prefix          # relative to the mod's folder
            folder, stem = prefix.rsplit("/", 1) if "/" in prefix else ("", prefix)
            for f in all_files:
                if f.startswith((folder + "/" if folder else "") + stem + "_") and f.lower().endswith((".png", ".webp")):
                    suffix = f[len((folder + "/" if folder else "") + stem + "_"):].rsplit(".", 1)[0]
                    renpy.exports.image(u"pc_%s_%s_%s" % (slot, id, suffix), f)
                    files.append(suffix)
        except Exception:
            log(_u(traceback.format_exc()), mod)
        if not any("base" in f.split("_") for f in files):
            warn(mod, u"clothes '%s': no picture '%s_base.png' (or '%s_<part>_base.png')." % (id, _u(art), _u(art)))
        def factory():
            it = store.Item(name, desc, item_name, value=value, type=slot, outfit=list(outfits), **flags)
            it.clothes_add_to_list()
            return it
        _register_object(mod, item_name, "clothes", factory, icon)
        look = None
        if scene_look is not None:
            m = re.match(r"^item_(\w+?)_(\d+)$", _u(scene_look))
            if not m or m.group(1) != slot:
                warn(mod, u"clothes '%s': scene_look should be a game %s, like 'item_%s_1'." % (id, slot, slot))
            else:
                look = int(m.group(2))
        arts = {}
        for scene, pic in (scene_art or {}).items():
            pic = _u(pic)
            if mod is not None and not renpy.exports.loadable(pic):
                pic = mod.path + pic
            if not renpy.exports.loadable(pic):
                warn(mod, u"clothes '%s': scene picture '%s' wasn't found." % (id, pic))
                continue
            arts[_u(scene)] = pic
        _clothes[id] = dict(mod=mod, slot=slot, number=number, item=item_name, files=files,
                            scene_look=look, scene_art=arts)
        if mod is not None:
            mod.hooks.append(u"adds the clothes \"%s\" (%s %d)" % (_u(name), slot, number))
        return item_name

    # Arm parts follow the arm's pose, like the game's: <part>_<pose>_base,
    # with poses down, beer (holding a drink/flyer), cover (covering her
    # chest); the right arm also umb (umbrella), coverb, coverv; a glove's
    # hand around a bottle or jar: larm_beerb / larm_wine / larm_jar.
    ARM_PARTS = {"larm": ("larm", False), "rarm": ("rarm", False),
                 "larm_hold": ("larm", True), "larm_cover": ("larm", True)}

    def _clothes_file(info, slot, id, part, layer):
        """The image name for one picture (layer "base"/"trim") of a part."""
        preg = getattr(getattr(store, "player", None), "pregnancy", 0) or 0
        files = info["files"]
        if part in ARM_PARTS:
            arm, gloves = ARM_PARTS[part]
            gcf = getattr(store, "get_clothing_filename", None)
            if gcf is not None:
                try:
                    fn = gcf(id, slot, layer == "base", False, False, arm, gloves)
                    suffix = fn[len(u"pc_%s_%s_" % (slot, id)):]
                    if suffix in files:
                        return fn
                except Exception:
                    pass
            for suffix in (u"%s_down_%s" % (arm, layer), u"%s_%s" % (part, layer)):
                if suffix in files:
                    return u"pc_%s_%s_%s" % (slot, id, suffix)
            return None
        stem = (part + u"_" + layer) if part else layer
        for suffix in (u"%s_%s" % (stem, preg), stem):
            if suffix in files:
                return u"pc_%s_%s_%s" % (slot, id, suffix)
        return None

    def _clothes_part(id, slot, part, layer="base"):
        """One picture of a part of the piece (layer "base" = primary colour,
        "trim" = secondary), picked again whenever the body or pose changes."""
        info = _clothes[id]
        def show(st, at):
            fn = _clothes_file(info, slot, id, part, layer)
            if fn is None:
                return store.Null(), None
            d = renpy.exports.displayable(fn)
            if layer == "base":
                # The game's see-through setting; it draws the piece from its
                # name, so it goes first and the colour goes on top.
                cat = getattr(store, "clothing_alpha_transform", None)
                if cat is not None:
                    try:
                        d = cat(fn, slot, True)(child=d)
                    except Exception:
                        pass
            which = "primary" if layer == "base" else "secondary"
            tr = getattr(store, u"%s_%s_colour_transform" % (slot, which), None)
            if tr is not None:
                d = tr()(child=d)
            return d, None
        return store.DynamicDisplayable(show)

    def _clothes_breasts(id, slot):
        info = _clothes[id]
        def show(st, at):
            b = getattr(getattr(store, "player", None), "breasts", 0) or 0
            suffix = u"breasts_base_%s" % b
            if suffix not in info["files"]:
                return store.Null(), None
            d = renpy.exports.displayable(u"pc_%s_%s_%s" % (slot, id, suffix))
            tr = getattr(store, u"%s_primary_colour_transform" % slot, None)
            return (tr()(child=d) if tr is not None else d), None
        return store.DynamicDisplayable(show)

    def _image_name(d):
        n = getattr(d, "name", None)
        if isinstance(n, tuple):
            return u" ".join(_u(x) for x in n)
        return _u(n or u"")

    def _clothes_has(info, part):
        if not part:
            return any(f in ("base", "trim") or (f.startswith("base_") and f[5:].isdigit()) for f in info["files"])
        if part in ARM_PARTS:
            arm = ARM_PARTS[part][0]
            if part == "larm_hold":
                return any(f.startswith(("larm_beerb_", "larm_wine_", "larm_jar_", "larm_hold_")) for f in info["files"])
            if part == "larm_cover":
                return any(f.startswith(("larm_cover_",)) for f in info["files"])
            return any(f.startswith(arm + "_") for f in info["files"])
        pfx = part + "_"
        return any(f == pfx + "base" or f == pfx + "trim" or f.startswith(pfx + "base_") for f in info["files"])

    def _clothes_pic(id, slot, part):
        """The picture of one part ("" = the main one) of a mod piece."""
        info = _clothes[id]
        if not part and not _clothes_has(info, ""):
            return None
        if part and not _clothes_has(info, part):
            if part == CLOTHES_MAIN_PART.get(slot) and _clothes_has(info, ""):
                part = ""
            else:
                return None
        kids = [_clothes_part(id, slot, part, "base"), _clothes_part(id, slot, part, "trim")]
        if not part:
            kids.append(_clothes_breasts(id, slot))
        return store.Fixed(*kids, fit_first=True)

    def _install_clothes_layers():
        """Add each mod piece to the player's picture.
        0.3.6.57+: the game draws numbers >= 1000 itself, from images named
        <slot>_<number>_<part>_layer; define those. Older: add a condition in
        the group where the game draws that slot (the one with the most pieces
        of it), and for hats and gloves next to a game piece of the same part."""
        li = renpy.display.image.images.get(("pc",))
        if li is None or not hasattr(li, "layers"):
            if _clothes:
                log(u"The player's picture 'pc' wasn't found; mod clothes won't be drawn.")
            return
        LIm = sys.modules[type(li).__module__]
        groups, hooks = {}, {}
        for i, L in enumerate(li.layers):
            for cnd in (getattr(L, "conditions", None) or []):
                text = _u(getattr(cnd, "condition", "") or "").strip()
                m = re.match(r"^c\.(\w+) == (\d+)$", text)
                if m:
                    groups.setdefault(m.group(1), {}).setdefault(i, 0)
                    groups[m.group(1)][i] += 1
                m = re.match(r"^(\w+)_\[c\.(\w+)\]_(\w*?)_?layer$", _image_name(getattr(cnd, "image", None)))
                if m and m.group(1) == m.group(2) and ">= 1000" in text:
                    hooks.setdefault(m.group(1), set()).add(m.group(3))
        for id, info in _clothes.items():
            if (id, info["number"]) in _clothes_layers_done:
                continue
            slot, num = info["slot"], info["number"]
            drawn = []
            if slot in hooks:
                # The game's own way: one image per part it asks for.
                for part in sorted(hooks[slot]):
                    pic = _clothes_pic(id, slot, part)
                    renpy.exports.image(u"%s_%d_%s" % (slot, num, (part + "_layer") if part else "layer"),
                                        pic if pic is not None else store.Null())
                    if pic is not None:
                        drawn.append(part or u"main")
            else:
                pic = _clothes_pic(id, slot, "") if slot not in CLOTHES_MAIN_PART and slot not in CLOTHES_OLD_ANCHORS else None
                if pic is not None:
                    g = groups.get(slot)
                    if not g:
                        warn(info["mod"], u"clothes '%s': the game has no '%s' layer in this version." % (id, slot))
                        continue
                    li.layers[max(g, key=lambda i: g[i])].conditions.append(LIm.Condition(u"c.%s == %d" % (slot, num), pic))
                    drawn.append(u"main")
                for part, (needs, image) in CLOTHES_OLD_ANCHORS.get(slot, {}).items():
                    pic = _clothes_pic(id, slot, part)
                    if pic is None:
                        continue
                    placed = False
                    for L in li.layers:
                        for cnd in (getattr(L, "conditions", None) or []):
                            if _image_name(getattr(cnd, "image", None)) == image:
                                text = _u(cnd.condition or "")
                                if needs and needs not in text:
                                    continue
                                new = re.sub(r"c\.%s == \d+" % slot, u"c.%s == %d" % (slot, num), text)
                                L.conditions.append(LIm.Condition(new, pic))
                                placed = True
                                break
                        if placed:
                            break
                    if placed:
                        drawn.append(part)
                    else:
                        warn(info["mod"], u"clothes '%s': can't draw the part '%s' in this game version." % (id, part))
            if not drawn:
                warn(info["mod"], u"clothes '%s': nothing to draw (check the picture names)." % id)
            info["drawn"] = drawn
            _clothes_layers_done.add((id, num))

    def _install_scene_clothes():
        """Mod clothes in the game's scene pictures: every layered image other
        than the player's own picture that draws clothes by number."""
        wanted = [(id, info) for id, info in _clothes.items() if info.get("scene_look") is not None or info.get("scene_art")]
        if not wanted:
            return
        LIm = None
        scenes = []
        for key, d in list(renpy.display.image.images.items()):
            if type(d).__name__ != "LayeredImage" or not hasattr(d, "layers"):
                continue
            name = u" ".join(key)
            if name == "pc" or name.startswith("pc_"):
                continue        # the player's own picture: done by _install_clothes_layers
            scenes.append((name, d))
            if LIm is None:
                LIm = sys.modules[type(d).__module__]
        for id, info in wanted:
            slot, num, look = info["slot"], info["number"], info.get("scene_look")
            arts = dict(info.get("scene_art") or {})
            done = []
            for name, d in scenes:
                if name in arts:
                    pic = _scene_pic(slot, arts.pop(name))
                    layer = _scene_layer(d, slot)
                    if layer is None:
                        warn(info["mod"], u"clothes '%s': the scene '%s' doesn't draw clothes." % (id, name))
                        continue
                    _insert_condition(layer, LIm.Condition(u"c.%s == %d" % (slot, num), pic))
                    done.append(name)
                    continue
                if look is None:
                    continue
                pat = re.compile(r"\bc\.%s == %d\b" % (slot, look))
                own = u"c.%s == %d" % (slot, num)
                if any(_u(getattr(c, "condition", None) or u"") == own for L in d.layers for c in (getattr(L, "conditions", None) or [])):
                    done.append(name)       # a mod's scene that has this piece's own picture
                    continue
                hit = False
                for L in d.layers:
                    conds = getattr(L, "conditions", None) or []
                    for i, cnd in list(enumerate(conds)):
                        text = _u(getattr(cnd, "condition", None) or u"")
                        if pat.search(text):
                            new = copy.copy(cnd)
                            new.condition = pat.sub(u"c.%s == %d" % (slot, num), text)
                            conds.insert(conds.index(cnd) + 1, new)
                            hit = True
                if hit:
                    done.append(name)
            for name in arts:
                warn(info["mod"], u"clothes '%s': there's no scene picture called '%s'." % (id, name))
            info["scenes"] = done

    def list_scenes(slot):
        """For the console: the game's scene pictures that draw clothes of
        this slot, and which game pieces each one draws (by number, as in
        item_<slot>_<number>). Pick a scene_look that many scenes know."""
        out = {}
        pat = re.compile(r"\bc\.%s == (\d+)\b" % slot)
        for key, d in list(renpy.display.image.images.items()):
            name = u" ".join(key)
            if type(d).__name__ != "LayeredImage" or name == "pc" or name.startswith("pc_"):
                continue
            nums = set()
            for L in getattr(d, "layers", []):
                for c in (getattr(L, "conditions", None) or []):
                    nums.update(int(n) for n in pat.findall(_u(getattr(c, "condition", None) or u"")))
            nums = sorted(n for n in nums if n < 1000)      # the game's own pieces only
            if nums:
                out[name] = nums
        return out

    def _scene_pic(slot, fn):
        d = renpy.exports.displayable(fn)
        tr = getattr(store, u"%s_primary_colour_transform" % slot, None)
        if tr is not None:
            try:
                d = tr()(child=d)
            except Exception:
                pass
        return d

    def _scene_layer(d, slot):
        """The layer of a scene where it draws this slot (the most pieces of it;
        on a tie the top one), or else where it draws any clothes."""
        best, best_n, any_layer = None, 0, None
        for L in d.layers:
            texts = [_u(getattr(c, "condition", None) or u"") for c in (getattr(L, "conditions", None) or [])]
            n = sum(1 for t in texts if re.search(r"\bc\.%s\b" % slot, t))
            if n and n >= best_n:
                best, best_n = L, n
            if any(re.search(r"\bc\.(top|bottom|outfit|coat|bra|pants|socks|bsuit|hat|gloves)\b", t) for t in texts):
                any_layer = L
        return best or any_layer

    def _insert_condition(layer, cond):
        # First: before the layer's "else", and a mod scene's "any top" picture.
        layer.conditions.insert(0, cond)

    # -- hairstyles ---------------------------------------------------------------
    #
    # The game draws hair from settings, not items: player.hair_style ("loose",
    # "pony", "bun", "pig"; "haven" in the story), the length player.hair_neck
    # (1-4, it grows: 10 days a step) and the fringe. Two parts depend on the
    # style: the back (ponytail, bun... behind her: image pc_hair_pony_layer)
    # and the neck (hair around the face: pc_hair_loose_layer). The fringe is
    # the same for every style. Scenes don't look at the style.
    # The mirror at home cycles the styles (hair_cycle); outfits pick one
    # (set_hair: sport = pony, swim/work = bun, home = loose), else the last
    # one chosen at the mirror.

    HAIR_GAME_STYLES = ("loose", "pony", "bun", "pig", "haven")
    HAIR_LAST_IN_CYCLE = "pig"
    _hairstyles = []           # [(id, info)] in the order mods made them

    def hairstyle(id, name, art, min_length=2, neck="tied", scene_look="loose",
                  fringe=None, scene_art=None):
        """A new hairstyle, chosen at the mirror like the game's.
        name:       what the player sees ("My hair in a braid" style messages use it)
        art:        the start of your picture files, e.g. "hair/braid" for
                    hair/braid_back_3.png: the part behind her, for length 3.
                    Parts: back (behind her) and neck (around her face and
                    neck); lengths 1-4, or no number for every length
                    (hair/braid_neck.png). 517x980 like the game's, drawn in
                    white/grey: the player's hair colour tints it.
        min_length: the shortest hair it can be done with (2 = past the ears)
        neck:       without neck pictures: "tied" (hair pulled back, like a
                    ponytail) or "loose" (the game's loose hair)
        scene_look: the game's style it's drawn as in scenes and the diary's
                    picture of her, which have pictures only for the game's
                    styles: "loose", "pony", "bun" or "pig".
        fringe:     the id of a workbench.fringe that belongs to this style:
                    worn with it whatever fringe she has, and not offered at
                    the mirror by itself.
        scene_art:  your own back hair for scenes: {the game's picture name
                    without style and length: your picture}. With _2, _3 and
                    _4 versions of the file next to it, one per hair length.
        """
        mod = _caller_mod()
        id = _u(id)
        if id in HAIR_GAME_STYLES:
            warn(mod, u"hairstyle '%s': that's one of the game's styles; pick another id." % id)
            return None
        files = {}
        try:
            all_files = renpy.exports.list_files()
            prefix = _u(art)
            if mod is not None and not any(f.startswith(prefix + "_") for f in all_files):
                prefix = mod.path + prefix
            for f in all_files:
                if f.startswith(prefix + "_") and f.lower().endswith((".png", ".webp")):
                    files[f[len(prefix) + 1:].rsplit(".", 1)[0]] = f
        except Exception:
            log(_u(traceback.format_exc()), mod)
        if not any(k.split("_")[0] in ("back", "neck") for k in files):
            warn(mod, u"hairstyle '%s': no pictures '%s_back_<length>.png' or '%s_neck_<length>.png'." % (id, _u(art), _u(art)))
        if neck not in ("tied", "loose"):
            warn(mod, u"hairstyle '%s': neck should be \"tied\" or \"loose\"." % id)
            neck = "tied"
        if scene_look not in ("loose", "pony", "bun", "pig"):
            warn(mod, u"hairstyle '%s': scene_look should be \"loose\", \"pony\", \"bun\" or \"pig\"." % id)
            scene_look = "loose"
        cg = {}
        for scene, pic in sorted((scene_art or {}).items()):
            stem, ext = os.path.splitext(_u(pic))
            for n in (0, 1, 2, 3, 4):               # 0: for every length
                path = _resolve_path(mod, stem + (u"_%d" % n if n else u"") + ext)
                if renpy.exports.loadable(path):
                    image = u"workbench_hair_cg_%s_%s_%d" % (id, _u(scene), n)
                    renpy.exports.image(image, path)
                    cg[(_u(scene), n)] = image
            if not any(k[0] == _u(scene) for k in cg):
                warn(mod, u"hairstyle '%s': scene picture '%s' wasn't found." % (id, _u(pic)))
        _hairstyles.append((id, dict(mod=mod, name=name, files=files, min_length=int(min_length), neck=neck,
                                     scene_look=scene_look, fringe=fringe, cg=cg)))
        if mod is not None:
            mod.hooks.append(u"adds the hairstyle \"%s\"" % _u(name))
        return id

    def hairstyles(available=True):
        """The mod hairstyles (ids), in cycle order. available: only those the
        player's hair is long enough for."""
        out = []
        for id, info in _hairstyles:
            if info["mod"] is not None and not info["mod"].enabled:
                continue
            if available:
                try:
                    if store.player.hair_neck < info["min_length"]:
                        continue
                except Exception:
                    pass
            out.append(id)
        return out

    def set_hairstyle(id):
        """Do the player's hair in this style (and keep it as her usual one)."""
        store.player.hair_style = id
        store.player.hair_style_default = id

    def _hair_scene_style():
        """The game style scenes should draw: a mod style's scene_look, loose
        for a style nobody knows (a removed mod), else the style itself."""
        style = store.player.hair_style
        if style in HAIR_GAME_STYLES:
            return style
        for id, info in _hairstyles:
            if id == style:
                return info["scene_look"]
        return "loose"

    def _hair_as_game_style(original, *args, **kwargs):
        # Scenes and the diary picture only have the game's styles: draw a
        # mod style as its scene_look. (Without this the game finds no
        # picture for a new style and stops with "Not a displayable: None".)
        p = store.player
        real = p.hair_style
        if args and real not in HAIR_GAME_STYLES:
            for id, info in _hairstyles:
                if id == real and (info["mod"] is None or info["mod"].enabled):
                    for n in (p.hair_neck, 0):
                        if (args[0], n) in info["cg"]:
                            return info["cg"][(args[0], n)]
        look = _hair_scene_style()
        if look == real:
            return original(*args, **kwargs)
        p.hair_style = look
        try:
            return original(*args, **kwargs)
        finally:
            p.hair_style = real

    def _install_hairstyles():
        # Scenes: always, so a save with a removed mod's style can't break them.
        for fn in ("get_hair_back_cg_filename", "get_hair_front_cg_filename"):
            if callable(getattr(store, fn, None)):
                wrap(fn, _hair_as_game_style)
        if not _hairstyles:
            return
        ims = renpy.display.image.images
        back, neck = ims.get(("pc_hair_pony_layer",)), ims.get(("pc_hair_loose_layer",))
        if back is None or neck is None or not hasattr(back, "layers") or not hasattr(neck, "layers"):
            # 0.3.6.04: the pictures come from functions returning image names.
            if callable(getattr(store, "get_hair_pony_filename", None)) and callable(getattr(store, "get_hair_back_filename", None)):
                _install_hairstyles_by_name()
            else:
                for id, info in _hairstyles:
                    warn(info["mod"], u"hairstyle '%s': the game draws hair differently in this version; it won't show." % id)
            return
        def first_cond(li, pred=lambda c: True):
            for L in li.layers:
                for c in (getattr(L, "conditions", None) or []):
                    if getattr(c, "condition", None) and pred(c):
                        return L, c
            return None, None
        back_layer, back_tpl = first_cond(back)
        neck_layer, neck_tpl = first_cond(neck)
        _, loose_tpl = first_cond(neck, lambda c: u'hair_style == "loose"' in _u(c.condition))
        for id, info in _hairstyles:
            files = info["files"]
            for layer, tpl, part in ((back_layer, back_tpl, "back"), (neck_layer, neck_tpl, "neck")):
                if layer is None:
                    continue
                new = []
                for n in (1, 2, 3, 4):
                    if part + "_" + str(n) in files:
                        new.append((u'player.hair_style == "%s" and player.hair_neck == %d' % (id, n), files[part + "_" + str(n)]))
                if part in files:
                    new.append((u'player.hair_style == "%s"' % id, files[part]))
                for cond_text, fn in reversed(new):
                    c = copy.copy(tpl)          # keeps the game's colour and placement
                    c.condition = cond_text
                    c.image = renpy.exports.displayable(fn)
                    layer.conditions.insert(0, c)
            if not any(k.startswith("neck") for k in files) and info["neck"] == "loose" and loose_tpl is not None:
                c = copy.copy(loose_tpl)
                c.condition = u'player.hair_style == "%s"' % id
                neck_layer.conditions.insert(0, c)
        wrap("hair_cycle", _hair_cycle)

    def _install_hairstyles_by_name():
        for id, info in _hairstyles:
            for key, fn in info["files"].items():
                renpy.exports.image(u"workbench_hair_%s_%s" % (id, key), fn)
        def pick(part, fallback):
            p = store.player
            style = p.hair_style
            for id, info in _hairstyles:
                if id != style or (info["mod"] is not None and not info["mod"].enabled):
                    continue
                files, n = info["files"], p.hair_neck
                for key in (u"%s_%d" % (part, n), part):
                    if key in files:
                        return u"workbench_hair_%s_%s" % (id, key)
                return fallback(info, n)
            return None
        def back(original, *args, **kwargs):
            return pick("back", lambda info, n: u"pc_blank") or original(*args, **kwargs)
        def neck(original, *args, **kwargs):
            return pick("neck", lambda info, n: (u"pc_hair_loose_%d" % n) if info["neck"] == "loose" else u"pc_hair_tied") \
                or original(*args, **kwargs)
        wrap("get_hair_pony_filename", back)
        wrap("get_hair_back_filename", neck)
        wrap("hair_cycle", _hair_cycle)

    def _hair_restart_cycle():
        # The game's cycle goes on from its last style, back to its first.
        # (0.3.6.57 reads hair_style, 0.3.6.04 hair_style_default: set both.)
        store.player.hair_style = HAIR_LAST_IN_CYCLE
        store.player.hair_style_default = HAIR_LAST_IN_CYCLE

    def _hair_cycle(original, *args, **kwargs):
        """The mirror: after the game's styles come the mods' ones."""
        p = store.player
        mine = hairstyles()
        cur = p.hair_style
        if p.hair_neck == 1 or not mine:
            if cur not in HAIR_GAME_STYLES:
                _hair_restart_cycle()
            return original(*args, **kwargs)
        if cur in mine:
            i = mine.index(cur)
            if i + 1 < len(mine):
                return set_hairstyle(mine[i + 1])
            _hair_restart_cycle()
            return original(*args, **kwargs)
        if cur == HAIR_LAST_IN_CYCLE:
            return set_hairstyle(mine[0])
        if cur not in HAIR_GAME_STYLES:
            _hair_restart_cycle()
        return original(*args, **kwargs)

    def _hair_after_load():
        """A style from a mod that's gone (or off) goes back to loose hair."""
        try:
            p = store.player
        except Exception:
            return
        known = set(HAIR_GAME_STYLES) | set(hairstyles(available=False))
        for attr in ("hair_style", "hair_style_default"):
            v = getattr(p, attr, None)
            if v is not None and v not in known:
                setattr(p, attr, "loose")
                log(u"The hairstyle '%s' isn't there any more; back to loose hair." % _u(v))

    def export_hair_template():
        """Copy the game's hair pictures into workbench_templates/hair/ next to
        the game's .exe, to draw a hairstyle over: back pictures (pc_hair_pony_*,
        bun, pig: behind her), neck pictures (pc_hair_loose_*, tied, pig), and
        for a fringe pc_hair_fringe_*, their shadows and diary_bio_hair_front_*.
        Shift+O console."""
        out_dir = os.path.join(renpy.config.basedir, "workbench_templates", "hair")
        if not os.path.isdir(out_dir):
            os.makedirs(out_dir)
        done = []
        for f in renpy.exports.list_files():
            b = f.rsplit("/", 1)[-1]
            if b.startswith(("pc_hair_", "diary_bio_hair_front_")) and b.lower().endswith((".png", ".webp")):
                with open(os.path.join(out_dir, b), "wb") as out:
                    out.write(renpy.exports.file(f).read())
                done.append(b)
        log(u"Exported %d hair picture(s) to %s" % (len(done), out_dir))
        return u"%d picture(s) in %s:\n%s" % (len(done), out_dir, u"\n".join(sorted(done)))

    def export_clothes_template(slot, name):
        """Copy the game's own pictures of one piece (e.g. "top", "croptop")
        into workbench_templates/ next to the game's .exe (as the game stores them, usually .webp), to draw
        your own piece over: same size, same position. Shift+O console."""
        out_dir = os.path.join(renpy.config.basedir, "workbench_templates", "%s_%s" % (slot, name))
        if not os.path.isdir(out_dir):
            os.makedirs(out_dir)
        stem = u"pc_%s_%s_" % (slot, name)
        done = []
        for key, d in list(renpy.display.image.images.items()):
            n = u" ".join(key)
            if not n.startswith(stem):
                continue
            fn = getattr(d, "filename", None)
            if not fn:
                continue
            try:
                data = renpy.exports.file(fn).read()
            except Exception:
                continue
            ext = os.path.splitext(fn)[1]
            target = os.path.join(out_dir, n + ext)
            with open(target, "wb") as f:
                f.write(data)
            done.append(n + ext)
        if not done:
            return u"No pictures named %s... (check the slot and name: dump the wardrobe item, e.g. item_top_5)." % stem
        log(u"Exported %d template picture(s) to %s" % (len(done), out_dir))
        return u"%d picture(s) in %s:\n%s" % (len(done), out_dir, u"\n".join(sorted(done)))

    def _undress(item):
        """Take a piece off every outfit that wears it."""
        slot = getattr(item, "clothes_tab", None)
        worn = getattr(store, "acc", None)
        if slot in ACC_PLACES and getattr(worn, slot, 0) == item.clothes_number:
            setattr(worn, slot, 0)
        num = getattr(item, "clothes_number", None)
        if not slot or num is None:
            return
        C = getattr(store, "Clothes", None)
        for k, v in list(vars(store).items()):
            if C is not None and isinstance(v, C) and getattr(v, "_" + slot, None) == num:
                setattr(v, "_" + slot, 0)
                log(u"Took %s %s off the outfit '%s'." % (slot, num, k))

    # -- jobs ------------------------------------------------------------------
    #
    # The game's jobs (barmaid, flyers...) are quests in the diary's Jobs list,
    # set up with QuestClass.quest_job(pay, start hours, days); can_work() says
    # whether a shift can start now, work() and pay() count and pay one.

    _jobs = {}
    DAY_NAMES = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
    DAY_SETS = {"all": DAY_NAMES, "weekdays": DAY_NAMES[:5], "weekend": DAY_NAMES[5:]}

    def job(id, title, description, place, pay, hours=(9, 17), days="all", shift=4,
            scene=None, image=None, hired=False, tired=10, button=u"Work a shift"):
        """A job: in the diary's Jobs list, with a "Work a shift" button at
        `place` during work hours.
        place:  where you work: a location id ("loc_pub", or one of yours)
        pay:    money per shift: a number, or a function returning one (tips)
        hours:  (start, end) of the working day, e.g. (9, 17) or (20, 2);
                a shift can start any hour that leaves time to finish it
        days:   "all", "weekdays", "weekend", or a list ("Monday", ...)
        shift:  hours a shift takes; they pass when you work
        scene:  your label played during the shift (end it with `return`);
                without one the shift just passes with the game's popups
        hired:  True: the job is in the diary from the start. Otherwise
                hire the player with workbench.job_hire(id) (in your scene
                where they get the job)
        tired:  how much a shift tires the player
        One shift a day, like the game's jobs."""
        mod = _caller_mod()
        start, end = int(hours[0]), int(hours[1])
        span = (end - start) % 24 or 24
        starts = [(start + i) % 24 for i in range(max(1, span - int(shift) + 1))]
        if isinstance(days, basestring):
            days = DAY_SETS.get(days.lower(), (days,))
        pay_now = pay if callable(pay) else (lambda: pay)
        info = dict(mod=mod, place=place, pay_now=pay_now, starts=starts, days=list(days),
                    shift=float(shift), scene=scene, hired=hired, tired=tired, title=title)
        _jobs[id] = info
        when = u"%02d:00-%02d:00, %s" % (start, end, _u(days if isinstance(days, basestring) else (
            u"every day" if tuple(days) == DAY_NAMES else u"weekdays" if tuple(days) == DAY_NAMES[:5]
            else u"weekends" if tuple(days) == DAY_NAMES[5:] else u", ".join(days))))
        quest(id, title, description, [u"Work shifts: %s, %s hours, pay per shift." % (when, _u(shift))],
              tab="jobs", image=image, _job=info)
        b = action_button("action_work", lambda: u"%s (£%d)" % (button, int(pay_now())),
                          [store.SetVariable("workbench_job_id", id), store.Jump("workbench_job_shift")],
                          show=lambda: at(place) and quest_active(id) and _job_can_start(id),
                          enabled=lambda: _job_free_today(id))
        b.mod = mod
        return id

    def _job_obj(id):
        return getattr(store, id, None)

    def _job_can_start(id):
        qc = _job_obj(id)
        try:
            return bool(qc is not None and qc.can_work())
        except Exception:
            return False

    def _job_free_today(id):
        qc = _job_obj(id)
        return qc is not None and getattr(qc, "workedtoday", None) != store.t.day

    def job_hire(id, notify=True):
        """The player gets the job: it appears in the diary's Jobs list."""
        quest_start(id, notify=notify)

    def job_quit(id):
        """The player leaves the job: it goes from the Jobs list."""
        qc = _job_obj(id)
        if qc is not None and getattr(qc, "quest", None) is not None:
            qc.active = 0
            qc.quest.hidden(True)

    def job_shifts(id):
        """How many shifts the player has worked there."""
        return getattr(_job_obj(id), "timesworked", 0) or 0

    def _job_begin(id):
        info = _jobs.get(id)
        return info["scene"] if info and info["scene"] and renpy.exports.has_label(info["scene"]) else None

    def _job_end(id):
        info = _jobs.get(id)
        qc = _job_obj(id)
        if not info or qc is None:
            return
        store.t.minute = int(info["shift"] * 60)       # the shift's time passes (with its effects)
        qc.work()
        qc.reward = int(info["pay_now"]())
        qc.pay()                                     # pays, with the game's money popup
        if info["tired"] and hasattr(store.player, "add_tired"):
            store.player.add_tired(info["tired"])

    def _job_hire_at_start():
        for id, info in _jobs.items():
            if info["hired"] and not quest_active(id) and not quest_done(id):
                try:
                    quest_start(id, notify=False)
                except Exception:
                    pass

    # -- locations -------------------------------------------------------------

    _locations = {}        # id -> dict(mod, district, entry, tile)

    def location(id, name, district, entry, background, tile=None, outside=True, population=1, **kwargs):
        """A new place the player can walk to.
        id:         your prefixed name, e.g. "mymod_cafe" (store.<id> in game)
        name:       the name on its tile, e.g. "Cafe"
        district:   the district it belongs to, e.g. "dis_commercial"
        entry:      the game location(s) whose travel screen shows a tile to it,
                    e.g. "loc_commercial" or ["loc_commercial", "loc_pub"];
                    at your place, tiles lead back to these
        background: 1920x1080 picture shown while there (path in your mod folder)
        tile:       140x79 picture for the travel tile (optional)
        outside / population and other keyword arguments go to the game's
        Location class (population 0 = private, 1 = quiet, 2 = busy street).
        A label called <id>_visit plays on the first visit, if you define one.
        Use workbench.at(id) in show= conditions for buttons that belong there."""
        mod = _caller_mod()
        entries = [entry] if isinstance(entry, basestring) else list(entry)
        try:
            renpy.exports.image("bg_" + id, store.Transform(_resolve_path(mod, background), xysize=(1920, 1080)))
            if tile:
                renpy.exports.image(id + "_wbtile", store.Transform(_resolve_path(mod, tile), xysize=(140, 79)))
        except Exception:
            warn(mod, u"location '%s': could not use its pictures." % id)
        def factory():
            return store.Location(name, id, outside=outside, population=population, **kwargs)
        _register_object(mod, id, "location", factory, None)
        _locations[id] = dict(mod=mod, district=district, entry=entries, tile=(id + "_wbtile") if tile else None)
        if mod is not None:
            mod.hooks.append(u"adds the location \"%s\" (from %s)" % (_u(name), u", ".join(entries)))
        return id

    def at(id):
        """True while the player is at your location."""
        return getattr(store, "loc_cur", None) is not None and getattr(store, "loc_cur", None) is getattr(store, id, False)

    def _districts():
        D = getattr(store, "District", None)
        return [v for v in vars(store).values() if D is not None and isinstance(v, D)]

    def _home_district(dis, info):
        """The district the game should treat the place as being in. Districts
        are nested (dis_commercial is part of dis_revel) and the game's places
        point at the top one: music, the map and events look that up. Use the
        entry place's district when it's in the same area, else the top
        parent of `dis`."""
        for e in info.get("entry", []):
            eo = getattr(store, e, None)
            ed = getattr(eo, "district", None)
            if eo is not None and ed is not None and (e in dis._locs or eo in dis._locs or ed is dis):
                return ed
        top, seen = dis, set()
        while id(top) not in seen:
            seen.add(id(top))
            parent = getattr(top, "parent_district", None)
            if parent is None:
                parents = [d for d in _districts() if top in (getattr(d, "sub_districts", None) or [])]
                parent = parents[0] if parents else None
            if parent is None or parent is top:
                break
            top = parent
        return top

    def _link_location(oid):
        info = _locations.get(oid)
        loc = getattr(store, oid, None)
        dis = getattr(store, info["district"], None) if info else None
        if loc is None or dis is None:
            if info and dis is None:
                warn(info["mod"], u"location '%s': there is no district '%s' in this game version." % (oid, info["district"]))
            return
        loc.district = _home_district(dis, info)
        # Kept in the save, so the way out is known even after the mod is deleted.
        if getattr(store, "workbench_save_places", None) is None:
            store.workbench_save_places = {}
        store.workbench_save_places[oid] = list(info["entry"])
        targets = [dis] + [d for d in _districts() if dis in (getattr(d, "sub_districts", None) or [])]
        for d in targets:
            # 0.3.6.04 lists places by name, 0.3.6.57 by object: match the list.
            if any(isinstance(x, basestring) for x in d._locs) or not d._locs:
                entry = oid
            else:
                entry = loc
            if not any(x == oid or x is loc for x in d._locs):
                d._locs.append(entry)

    def _unlink_location(oid):
        obj = getattr(store, oid, None)
        for d in _districts():
            keep = [x for x in d._locs if not (x == oid or x is obj or getattr(x, "name", None) == oid)]
            if len(keep) != len(d._locs):
                d._locs[:] = keep
        info = _locations.get(oid) or {}
        saved = (getattr(store, "workbench_save_places", None) or {})
        back = None
        for e in list(info.get("entry", [])) + list(saved.get(oid, [])):
            back = getattr(store, e, None)
            if back is not None:
                break
        if back is None and obj is not None:
            back = _fallback_place(obj)
        saved.pop(oid, None)
        if obj is not None and back is not None:
            for var in ("loc_cur", "loc_from", "loc_fromfrom", "loc_want"):
                if getattr(store, var, None) is obj:
                    setattr(store, var, back)
            if getattr(store, "dis_cur", None) is getattr(obj, "district", None) and getattr(store, "loc_cur", None) is back:
                store.dis_cur = back.district

    def location_tiles():
        """(location, icon image or None) tiles for the travel screen right now."""
        here = getattr(store, "loc_cur", None)
        out = []
        for oid, info in _locations.items():
            loc = getattr(store, oid, None)
            if loc is None or (info["mod"] is not None and not info["mod"].enabled):
                continue
            entries = [getattr(store, e, None) for e in info["entry"]]
            if here is loc:
                for e in entries:
                    if e is not None:
                        out.append((e, None))
            elif here is not None and here in entries:
                out.append((loc, info["tile"]))
        return out

    # -- keeping saves in step ------------------------------------------------

    def _game_ready():
        return hasattr(store, "player") and hasattr(store, "item_list") and isinstance(getattr(store, "item_list", None), list)

    def _refresh_item_action(oid):
        """The game picks an item's use label (<id>_action) when the item is
        created, so an item already in a save would miss a label added in a
        later version of the mod. Point it at the label if it exists now."""
        it = getattr(store, oid, None)
        act = getattr(it, "act", None)
        target = oid + "_action"
        if not isinstance(act, list) or not renpy.exports.has_label(target):
            return
        for i, a in enumerate(act):
            if isinstance(a, store.Jump) and a.label == "item_none_action":
                act[i] = store.Jump(target)

    def _ensure_objects():
        """Create missing mod objects and stock shops. Cheap after the first run."""
        if _objects_ready[0] or not _objects or not _game_ready():
            return
        record = getattr(store, "workbench_save_objects", None)
        if record is None:
            record = store.workbench_save_objects = {}
        for mod, oid, kind, factory in _objects:
            if mod is not None and not mod.enabled:
                continue
            if getattr(store, oid, None) is None:
                try:
                    setattr(store, oid, factory())
                except Exception:
                    warn(mod, u"%s '%s' could not be created (see workbench_log.txt)." % (kind, oid))
                    log(_u(traceback.format_exc()), mod)
                    continue
            ids = record.setdefault(mod.id if mod else u"?", [])
            if oid not in ids:
                ids.append(oid)
            if kind == "location":
                _link_location(oid)
            elif kind == "item":
                _refresh_item_action(oid)
        for mod, shop, iid, amount in _shop_stock:
            if mod is not None and not mod.enabled:
                continue
            s, it = getattr(store, shop, None), get(iid)
            if s is None:
                warn(mod, u"shop_add: there is no shop '%s' in this game version." % shop)
                continue
            if it is None:
                continue
            listed = any((e is it) or (isinstance(e, list) and e and e[0] is it) for e in s.shop_list)
            if not listed:
                try:
                    s.add_to_stock(it, amount)
                except Exception:
                    log(_u(traceback.format_exc()), mod)
        _objects_ready[0] = True

    def _purge(oid):
        """Take one object out of everything in the save that can hold it."""
        obj = getattr(store, oid, None)
        if obj is None:
            return
        if oid in _locations or type(obj).__name__ == "Location":
            _unlink_location(oid)
        if oid in _quests or type(obj).__name__ == "QuestClass":
            _unlink_quest(obj)
        if oid in _npcs or type(obj).__name__ == "Npc":
            _unlink_npc(obj)
        Inv = getattr(store, "Inventory", None)
        for k, v in list(vars(store).items()):
            if Inv is not None and isinstance(v, Inv):
                v.inv = [e for e in v.inv if not (isinstance(e, list) and e and e[0] is obj)]
                v.shop_list = [e for e in v.shop_list if not (e is obj or (isinstance(e, list) and e and e[0] is obj))]
        for lname in ("item_list", "item_clothes_list"):
            il = getattr(store, lname, None)
            if isinstance(il, list):
                while obj in il:
                    il.remove(obj)
        if getattr(obj, "clothes", False):
            _undress(obj)
        p = getattr(store, "player", None)
        if p is not None and obj in getattr(p, "perk_list", []):
            try:
                p.remove_perk(obj, check=False, notif=False)
            except Exception:
                p.perk_list.remove(obj)
        try:
            delattr(store, oid)
        except Exception:
            setattr(store, oid, None)

    def _purge_mod(mid):
        record = getattr(store, "workbench_save_objects", None) or {}
        ids = record.pop(mid, [])
        for oid in ids:
            _purge(oid)
        if ids:
            log(u"Removed %d object(s) of '%s' from the save: %s" % (len(ids), mid, u", ".join(ids)))

    def _content_after_load_jobs():
        _job_hire_at_start()

    def _content_after_load():
        _objects_ready[0] = False
        record = getattr(store, "workbench_save_objects", None) or {}
        active = set(m.id for m in mods.values() if m.enabled)
        for mid in list(record.keys()):
            if mid not in active:
                _purge_mod(mid)
        _ensure_objects()

    def _content_track(name, abnormal):
        if not _objects_ready[0]:
            _ensure_objects()
            _job_hire_at_start()

    # -- on_enable -------------------------------------------------------------
    # The save remembers which mods have set themselves up in it.

    def _forget_enabled(mid):
        store.workbench_enabled_mods = [i for i in store.workbench_enabled_mods if i != mid]

    def _run_enable():
        for mid in mod_order():
            m = mods.get(mid)
            if m is None or not m.enabled or not m.setup or mid in store.workbench_enabled_mods:
                continue
            store.workbench_enabled_mods = store.workbench_enabled_mods + [mid]
            for fn in m.setup:
                _safe(m, fn)

    def _enable_after_load():
        # Mods that are gone or off: forget them, so they set up again if they
        # come back.
        store.workbench_enabled_mods = [i for i in store.workbench_enabled_mods if i in mods and mods[i].enabled]
        # A save made during the opening waits for the map: the game is still
        # setting the player up.
        if store.workbench_map_seen or getattr(getattr(store, "t", None), "day", 0) > 1:
            _run_enable()

    def _enable_track(name, abnormal):
        if name in TRAVEL_LABELS and _game_ready():
            store.workbench_map_seen = True
            _run_enable()

    _label_fns.append((None, _content_track))
    _label_fns.append((None, _enable_track))
    on_day(_restock_shops)
    renpy.config.after_load_callbacks.append(_content_after_load)
    renpy.config.after_load_callbacks.append(_content_after_load_jobs)
    renpy.config.after_load_callbacks.append(_hair_after_load)
    renpy.config.after_load_callbacks.append(_enable_after_load)
    renpy.config.interact_callbacks.append(_sync_perks)
    renpy.config.start_callbacks.append(lambda: _objects_ready.__setitem__(0, False))


init -999 python in workbench:
    screen_add(anchor="travel_locations", use="workbench_location_tiles")


screen workbench_location_tiles():
    for wb_loc, wb_icon in workbench.location_tiles():
        use travel_button(wb_loc, icon_image=wb_icon)


default workbench_save_objects = None
default workbench_enabled_mods = []
default workbench_map_seen = False
default workbench_job_id = None
default workbench_shop_id = None

label workbench_shop_open:
    $ workbench._shop_begin()
    if getattr(store, workbench_shop_id or "", None) is not None:
        call screen inventory_itemshop_screen(what_inv=getattr(store, workbench_shop_id))
    jump travel


label workbench_job_shift:
    $ _wb_scene = workbench._job_begin(workbench_job_id)
    if _wb_scene:
        call expression _wb_scene
    $ workbench._job_end(workbench_job_id)
    jump travel
default workbench_save_places = None
