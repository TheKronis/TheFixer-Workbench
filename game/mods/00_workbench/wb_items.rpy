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

    def _link_location(oid):
        info = _locations.get(oid)
        loc = getattr(store, oid, None)
        dis = getattr(store, info["district"], None) if info else None
        if loc is None or dis is None:
            if info and dis is None:
                warn(info["mod"], u"location '%s': there is no district '%s' in this game version." % (oid, info["district"]))
            return
        loc.district = dis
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
        back = None
        for e in info.get("entry", []):
            back = getattr(store, e, None)
            if back is not None:
                break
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
            log(u"Removed %d item(s)/perk(s) of '%s' from the save: %s" % (len(ids), mid, u", ".join(ids)))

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
