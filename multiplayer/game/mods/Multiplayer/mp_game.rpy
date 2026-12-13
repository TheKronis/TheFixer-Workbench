# Multiplayer - the game side: what you send, what you receive, and gifts.
#
# Everything here runs on the game's own thread, from a timer on an overlay
# screen (mp_screens.rpy): network messages wait in a queue until then, so
# the game's data is only ever touched the normal way.

default persistent.mp_name = None
default persistent.mp_address = None
default persistent.mp_port = 47655
default persistent.mp_password = None

init 100 python in mp:

    import time, base64, hashlib, zlib, struct, threading, socket
    import __builtin__ as _bi

    S = net.S
    if "chat" not in S.ui:
        S.ui["chat"] = _bi.list()        # (time, name, text), newest last
        S.ui["toasts"] = _bi.list()      # (time, text)
        S.ui["fields"] = _bi.dict()      # text typed into the panel
        S.ui["refs"] = _bi.dict()        # gifts on their way: ref -> (kind, what, qty, to)
        S.ui["pics"] = _bi.dict()        # pid -> (hash, displayable)
        S.ui["capture"] = _bi.dict(sig=None, last=0.0, busy=False, flip=None, sent=None)
        S.ui["state"] = _bi.dict(sent=None, last=0.0)

    def esc(s):
        """Text from other players, safe to show: no Ren'Py text tags or
        [variables]."""
        s = s if isinstance(s, unicode) else (s or u"").decode("utf-8", "replace") if isinstance(s, bytes) else unicode(s)
        return s.replace(u"{", u"{{").replace(u"[", u"[[")

    def toast(text):
        S.ui["toasts"].append((time.time(), text))
        del S.ui["toasts"][:-5]

    def my_name():
        return store.persistent.mp_name or u"Player"

    def online():
        return net.online()

    def role():
        return S.role

    def players():
        """Everyone online, you first."""
        with S.lock:
            ps = [dict(p) for p in S.players.values()]
        ps.sort(key=lambda p: (p["id"] != S.my_id, p["id"]))
        return ps

    def others():
        return [p for p in players() if p["id"] != S.my_id]

    def name_of(pid):
        p = S.players.get(pid)
        return esc(p["name"]) if p else u"Someone"

    # -- where you are ---------------------------------------------------------

    def my_state():
        here = getattr(store, "loc_cur", None)
        tm = getattr(store, "t", None)
        place = getattr(here, "desc", None) or getattr(here, "name", u"?")
        when = u""
        if tm is not None:
            when = u"%s %02d:%02d" % (getattr(tm, "wkday", u""), getattr(tm, "hour", 0) or 0, getattr(tm, "minute", 0) or 0)
        return {"loc": getattr(here, "name", None), "place": unicode(place), "time": when}

    def here_with_me():
        """Other players standing in the same place as you."""
        loc = getattr(getattr(store, "loc_cur", None), "name", None)
        return [p for p in others() if (p.get("state") or {}).get("loc") == loc and loc]

    # -- your look, as a picture -------------------------------------------------
    #
    # Others see you as a picture of your character, made from the game's own
    # "pc" image: whatever you wear, from the game or any mod. It's rendered
    # twice, over black and over white, and the difference gives the
    # transparency; a small PNG is then written and sent.

    AV_ZOOM = 0.6
    AV_W, AV_H = 332, 587

    def look_sig():
        parts = []
        objs = [getattr(store, "c", None), getattr(store, getattr(store, "tab_top", u"") or u"_", None), getattr(store, "acc", None)]
        for o in objs:
            if o is not None and hasattr(o, "__dict__"):
                parts.append(repr(sorted((k, v) for k, v in vars(o).items() if isinstance(v, (int, long, float, basestring, bool)))))
        p = getattr(store, "player", None)
        if p is not None:
            parts.append(repr(sorted((k, v) for k, v in vars(p).items()
                                     if isinstance(v, (int, long, float, basestring, bool))
                                     and any(w in k for w in ("hair", "breast", "preg", "skin", "tan", "eye", "nail", "makeup", "fat", "hand", "cover", "naked", "lips")))))
        return hashlib.md5(repr(parts).encode("utf-8")).hexdigest()

    def _screenshot_bytes(disp):
        import ctypes
        d = renpy.display.draw
        r = renpy.render(renpy.easy.displayable(disp), 1920, 1080, 0, 0)
        s = d.screenshot(r)
        s.lock()
        try:
            data = ctypes.string_at(s.get_buffer(), s.get_pitch() * s.get_height())
        finally:
            s.unlock()
        return bytearray(data), s.get_pitch(), [x // 8 for x in s.get_shifts()[:3]], s.get_width(), s.get_height(), s.get_bytesize()

    def _flip():
        """Does this graphics driver give the picture upside down? Checked
        once with a white square in the top corner."""
        cap = S.ui["capture"]
        if cap["flip"] is None:
            dpv = renpy.display.draw.draw_per_virt
            sq = int(12 / dpv) + 1
            disp = store.Fixed(store.Solid("#000"), store.Solid("#fff", xysize=(sq, sq)), xysize=(sq * 3, sq * 3))
            buf, pitch, (ro, go, bo), w, h, bpp = _screenshot_bytes(disp)
            top = buf[2 * pitch + 2 * bpp + go]
            cap["flip"] = top < 128
        return cap["flip"]

    def _png(width, height, raw):
        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            return c + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(bytes(raw), 6)) + chunk(b"IEND", b""))

    def capture(force=False):
        """Picture of your character, if it changed. The two renders happen
        here; the pixel work runs in the background, then it's sent."""
        cap = S.ui["capture"]
        if cap["busy"] or getattr(store, "player", None) is None:
            return
        sig = look_sig()
        if not force and sig == cap["sig"]:
            return
        cap["sig"] = sig
        cap["busy"] = True
        try:
            dpv = renpy.display.draw.draw_per_virt
            flip = _flip()
            def shot(bg):
                return _screenshot_bytes(store.Fixed(store.Solid(bg), store.Transform("pc", zoom=AV_ZOOM / dpv),
                                                     xysize=(int(AV_W / dpv) + 8, int(AV_H / dpv) + 8)))
            B, pitch, (ro, go, bo), sw, sh, bpp = shot("#000")
            W, pitch2, _, sw2, sh2, bpp2 = shot("#fff")
            if (pitch2, sw2, sh2, bpp2) != (pitch, sw, sh, bpp) or bpp < 3:
                raise Exception("the two renders differ: %r %r" % ((pitch, sw, sh, bpp), (pitch2, sw2, sh2, bpp2)))
        except Exception:
            cap["busy"] = False
            cap["sig"] = None            # try again in a moment
            import traceback
            store.workbench.log(u"Multiplayer: could not take your picture:\n" + traceback.format_exc().decode("utf-8", "replace"))
            return
        ow, oh = min(AV_W, sw), min(AV_H, sh)

        def work():
            try:
                raw = bytearray()
                for y in xrange(oh):
                    raw.append(0)
                    base = ((sh - 1 - y) if flip else y) * pitch
                    for x in xrange(ow):
                        i = base + x * bpp
                        a = 255 - (W[i + go] - B[i + go])
                        if a <= 0:
                            raw.extend(b"\0\0\0\0")
                            continue
                        if a > 255:
                            a = 255
                        r = B[i + ro] * 255 // a
                        g = B[i + go] * 255 // a
                        b = B[i + bo] * 255 // a
                        raw.extend((r if r < 256 else 255, g if g < 256 else 255, b if b < 256 else 255, a))
                # A good picture has see-through corners and a body in the middle.
                stride = ow * 4 + 1
                corners = [raw[1 + 3], raw[1 + (ow - 1) * 4 + 3], raw[(oh - 1) * stride + 1 + 3]]
                middle = raw[(oh // 2) * stride + 1 + (ow // 2) * 4 + 3]
                if max(corners) > 0 or middle == 0:
                    cap["sig"] = None        # something else was on screen; try again
                    cap["why"] = "corners %r middle %r size %rx%r screen %rx%r bpp %r flip %r" % (corners, middle, ow, oh, sw, sh, bpp, flip)   # for workbench.log if needed
                    return
                png = _png(ow, oh, raw)
                h = hashlib.md5(png).hexdigest()
                net.send({"t": "avatar", "hash": h, "data": base64.b64encode(png).decode("ascii")})
                cap["sent"] = h
            except Exception:
                import traceback
                cap["why"] = traceback.format_exc()
            finally:
                cap["busy"] = False

        th = threading.Thread(target=work)
        th.daemon = True
        th.start()

    def avatar_of(pid):
        """The picture of another player, or None."""
        a = S.avatars.get(pid)
        if not a:
            return None
        cached = S.ui["pics"].get(pid)
        if cached and cached[0] == a["hash"]:
            return cached[1]
        try:
            data = base64.b64decode(a["data"])
        except Exception:
            return None
        if not data.startswith(b"\x89PNG\r\n\x1a\n"):
            return None
        safe_hash = u"".join(ch for ch in unicode(a["hash"] or u"") if ch.isalnum())[:16]
        pic = store.im.Data(data, u"mp_avatar_%s_%s.png" % (pid, safe_hash))
        S.ui["pics"][pid] = (a["hash"], pic)
        return pic

    # -- hosting and joining ---------------------------------------------------

    def game_info():
        mods = sorted(m.id for m in store.workbench.mods.values() if m.enabled)
        return {"version": unicode(renpy.config.version), "mods": mods}

    def local_addresses():
        try:
            names = socket.gethostbyname_ex(socket.gethostname())[2]
        except Exception:
            names = []
        return [a for a in names if not a.startswith("127.")]

    def do_host():
        port = int(store.persistent.mp_port or 47655)
        try:
            net.host(port, my_name(), game_info(), store.persistent.mp_password or u"")
        except Exception as e:
            toast(u"Couldn't host on port %d: %s" % (port, esc(unicode(e))))
            return
        _reset_sent()

    def do_join():
        addr = (S.ui["fields"].get("address") or store.persistent.mp_address or u"").strip()
        if not addr:
            toast(u"Type the host's address first.")
            return
        port = int(store.persistent.mp_port or 47655)
        if u":" in addr:
            addr, _, p = addr.rpartition(u":")
            try:
                port = int(p)
            except ValueError:
                pass
        store.persistent.mp_address = addr if port == 47655 else u"%s:%d" % (addr, port)
        net.join(addr, port, my_name(), game_info(), store.persistent.mp_password or u"")
        toast(u"Connecting to %s:%d..." % (esc(addr), port))
        _reset_sent()

    def do_leave():
        net.leave()

    def _reset_sent():
        S.ui["capture"]["sig"] = None
        S.ui["state"]["sent"] = None

    # -- chat, waves and gifts -------------------------------------------------

    def send_chat():
        text = (S.ui["fields"].get("chat") or u"").strip()[:300]
        if not text or not online():
            return
        S.ui["fields"]["chat"] = u""
        net.send({"t": "chat", "text": text})
        S.ui["chat"].append((time.time(), my_name(), text))
        del S.ui["chat"][:-40]

    def wave(pid):
        if net.send({"t": "wave", "to": pid}):
            toast(u"You wave at %s." % name_of(pid))

    def _ref():
        return hashlib.md5(repr((time.time(), id(object()))).encode("utf-8")).hexdigest()[:12]

    def giftable():
        """Items you can give: in your inventory, not quest items or clothes."""
        out = []
        for e in list(getattr(store.inv, "inv", [])):
            it, qty = e[0], e[1]
            if not isinstance(it, store.Item) or qty < 1:
                continue
            if getattr(it, "clothes", False) or getattr(it, "type", None) == "mission" or getattr(it, "locked", False):
                continue
            out.append((it, qty))
        return out

    def give_item(pid, item):
        if store.inv.qty(item) < 1:
            return
        ref = _ref()
        store.inv.drop(item, 1, notif=False)
        S.ui["refs"][ref] = ("item", item.class_name, 1, pid)
        if not net.send({"t": "gift", "to": pid, "item": item.class_name, "name": item.name, "qty": 1, "ref": ref}):
            _refund(ref, u"they're not online")
        else:
            toast(u"You give %s to %s." % (esc(item.name), name_of(pid)))
        _commit()

    def give_money(pid, amount):
        amount = int(amount)
        if amount < 1 or getattr(store.player, "cash", 0) < amount:
            return
        ref = _ref()
        store.player.remove_money(amount)
        S.ui["refs"][ref] = ("money", None, amount, pid)
        if not net.send({"t": "money", "to": pid, "amount": amount, "ref": ref}):
            _refund(ref, u"they're not online")
        else:
            toast(u"You give £%d to %s." % (amount, name_of(pid)))
        _commit()

    def _commit():
        """Make a change from a button stick. Ren'Py saves the game as it was
        when the current screen opened, so without this, saving right after
        a gift and loading would give it back. The game's own buttons do the
        same: back to the map with `jump travel`."""
        renpy.hide_screen("mp_player_menu")
        if renpy.exports.has_label("travel"):
            renpy.jump("travel")

    def on_map():
        """On the map, not in a scene: gifts can be put away now."""
        return bool(renpy.get_screen("travel_screen")) and not renpy.get_screen("say") and not renpy.get_screen("choice")

    def _refund(ref, reason):
        g = S.ui["refs"].pop(ref, None)
        if g is None:
            return
        kind, what, qty, pid = g
        if kind == "item":
            it = getattr(store, what, None)
            if isinstance(it, store.Item):
                store.inv.take(it, qty, notif=False)
            toast(u"%s couldn't take it (%s); you have it back." % (name_of(pid), esc(reason)))
        else:
            store.player.add_money(qty)
            toast(u"%s couldn't take the money (%s); you have it back." % (name_of(pid), esc(reason)))

    def _receive_gift(ev):
        pid = ev.get("from")
        reply = {"to": pid, "ref": ev.get("ref")}
        if ev["t"] == "gift":
            what = ev.get("item")
            it = getattr(store, what, None) if isinstance(what, unicode) else None
            qty = ev.get("qty")
            if not isinstance(it, store.Item) or getattr(it, "clothes", False) or not isinstance(qty, int) or not 1 <= qty <= 99:
                net.send(dict(reply, t="gift_fail", reason=u"that item isn't in their game"))
                return
            store.inv.take(it, qty)
            toast(u"%s gave you %s." % (name_of(pid), esc(it.name)))
        else:
            amount = ev.get("amount")
            if not isinstance(amount, int) or not 1 <= amount <= 100000:
                net.send(dict(reply, t="gift_fail", reason=u"bad amount"))
                return
            store.player.add_money(amount)
            toast(u"%s gave you £%d." % (name_of(pid), amount))
        net.send(dict(reply, t="gift_ok"))

    # -- the timer ---------------------------------------------------------------

    def tick():
        """Every quarter of a second while you play."""
        changed = False
        held = S.ui.setdefault("held", _bi.list())     # gifts waiting until you're on the map
        while True:
            try:
                ev = S.inbox.get_nowait()
            except Exception:
                break
            if ev["t"] in ("gift", "money", "gift_fail"):
                held.append(ev)
            else:
                try:
                    _handle(ev)
                except Exception:
                    import traceback
                    store.workbench.log(u"Multiplayer: " + traceback.format_exc().decode("utf-8", "replace"))
            changed = True
        if held and on_map():
            evs = held[:]
            del held[:]
            for ev in evs:
                try:
                    _handle(ev)
                except Exception:
                    import traceback
                    store.workbench.log(u"Multiplayer: " + traceback.format_exc().decode("utf-8", "replace"))
            _commit()
        if online() and getattr(store, "player", None) is not None:
            st = my_state()
            now = time.time()
            if st != S.ui["state"]["sent"] or now - S.ui["state"]["last"] > 20:
                if net.send({"t": "state", "state": st}):
                    S.ui["state"]["sent"] = st
                    S.ui["state"]["last"] = now
                    changed = True
            cap = S.ui["capture"]
            if now - cap["last"] > 2.0:
                cap["last"] = now
                capture()
        now = time.time()
        if S.ui["toasts"] and now - S.ui["toasts"][0][0] > 8:
            del S.ui["toasts"][0]
            changed = True
        if changed:
            renpy.restart_interaction()

    def _handle(ev):
        t = ev["t"]
        pid = ev.get("from")
        if t == "hosting":
            toast(u"You're hosting on port %d." % ev["port"])
        elif t == "welcome":
            hg = ev.get("host_game") or {}
            mine = game_info()
            toast(u"Connected. %d player(s) online." % len(S.players))
            if hg.get("version") != mine["version"]:
                toast(u"The host has The Fixer %s, you have %s." % (esc(hg.get("version")), esc(mine["version"])))
            elif sorted(hg.get("mods") or []) != mine["mods"]:
                toast(u"You and the host have different mods: some places or items may not exist for one of you.")
        elif t == "join":
            toast(u"%s joined." % name_of(pid))
            _reset_sent()        # send your state and picture again (the host keeps them for newcomers)
        elif t == "left":
            toast(u"%s left." % esc(ev.get("name") or u"Someone"))
            S.ui["pics"].pop(pid, None)
        elif t == "chat":
            S.ui["chat"].append((time.time(), S.players.get(pid, {}).get("name", u"?"), ev["text"]))
            del S.ui["chat"][:-40]
            toast(u"%s: %s" % (name_of(pid), esc(ev["text"])))
        elif t == "wave":
            toast(u"%s waves at you." % name_of(pid))
        elif t in ("gift", "money"):
            _receive_gift(ev)
        elif t == "gift_ok":
            S.ui["refs"].pop(ev.get("ref"), None)
        elif t == "gift_fail":
            _refund(ev.get("ref"), ev.get("reason") or u"no reason")
        elif t in ("error", "disconnected"):
            toast(esc(ev.get("text", u"")))
        elif t == "offline":
            toast(u"You left the multiplayer game.")

    # -- Workbench ---------------------------------------------------------------

    def _tip():
        if online():
            return u"Multiplayer (%d online)" % len(S.players)
        return u"Multiplayer"

    store.workbench.action_button("images/action_mp.png", _tip, store.Show("mp_panel"))
    store.workbench.screen_add("travel_screen", "mp_room", before="start")
    store.workbench.on_label(lambda name, abnormal: _reset_state_on_travel(name))

    def _reset_state_on_travel(name):
        if name == "travel":
            S.ui["state"]["last"] = 0     # send where you are right away

    store.workbench.on_disable(lambda: net.leave(quiet=True))    # switched off in the Mods screen: disconnect

    renpy.config.overlay_screens.append("mp_overlay")
