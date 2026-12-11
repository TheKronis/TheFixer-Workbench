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

    def perk(id, name, desc, icon, **kwargs):
        """A new perk. Give it with player.add_perk(store.<id>), check with
        player.has_perk(store.<id>). Keyword arguments go to the game's
        PerkClass (desire_add=..., mood_multi=..., and so on)."""
        mod = _caller_mod()
        def factory():
            return store.PerkClass(name, desc, id, **kwargs)
        _register_object(mod, id, "perk", factory, icon)
        if mod is not None:
            mod.hooks.append(u"adds the perk \"%s\"" % _u(name))
        return id

    def get(oid):
        return getattr(store, oid, None)

    def list_shops():
        """The game's shops (inventories called shop_...), for shop_add."""
        Inv = getattr(store, "Inventory", None)
        return sorted(k for k, v in vars(store).items() if Inv is not None and isinstance(v, Inv) and k.startswith(("shop_", "stall_")))

    # -- quests ----------------------------------------------------------------
    #
    # The game's quests live in its quest log (`log`, a Questlog): a Quest has
    # goals, and stages that each switch one goal on, in order. The game also
    # keeps a QuestClass object per quest (store.quest_scav...) with `.active`.
    # workbench.quest builds both the way the game does, so a mod quest shows in
    # the diary like the game's own.

    _quests = {}           # id -> dict(mod, steps)
    QUEST_TABS = {"jobs": "Jobs", "tasks": "Misc", "misc": "Misc", "missions": "Institute", "institute": "Institute"}

    def quest(id, title, description, steps, tab="tasks", image=None):
        """A new quest in the diary.
        steps:  the objectives in order, as text; or (step_id, text) pairs if
                you want to name them. Default step ids are <id>_1, <id>_2...
        tab:    "tasks" (the default), "jobs" or "missions"
        image:  a 500x1080 picture shown next to the quest in the diary, like
                the game's character art (optional)
        Start it with quest_start(id), move on with quest_next(id)."""
        mod = _caller_mod()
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
            mod.hooks.append(u"adds the quest \"%s\"" % _u(title))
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
            if eo is not None and ed is not None and (e in dis._locs or ed is dis):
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
            if oid not in d._locs:
                d._locs.append(oid)

    def _unlink_location(oid):
        obj = getattr(store, oid, None)
        for d in _districts():
            while oid in d._locs:
                d._locs.remove(oid)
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
            s, it = getattr(store, shop, None), getattr(store, iid, None)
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
        Inv = getattr(store, "Inventory", None)
        for k, v in list(vars(store).items()):
            if Inv is not None and isinstance(v, Inv):
                v.inv = [e for e in v.inv if not (isinstance(e, list) and e and e[0] is obj)]
                v.shop_list = [e for e in v.shop_list if not (e is obj or (isinstance(e, list) and e and e[0] is obj))]
        il = getattr(store, "item_list", None)
        if isinstance(il, list):
            while obj in il:
                il.remove(obj)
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

    _label_fns.append((None, _content_track))
    renpy.config.after_load_callbacks.append(_content_after_load)
    renpy.config.start_callbacks.append(lambda: _objects_ready.__setitem__(0, False))


init -999 python in workbench:
    screen_add(anchor="travel_locations", use="workbench_location_tiles")


screen workbench_location_tiles():
    for wb_loc, wb_icon in workbench.location_tiles():
        use travel_button(wb_loc, icon_image=wb_icon)


default workbench_save_objects = None
default workbench_save_places = None
