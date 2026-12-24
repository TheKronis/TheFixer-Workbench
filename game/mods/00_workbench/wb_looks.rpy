# Workbench looks - fringes, accessories and whole scene pictures from mods.
# (Clothes and hairstyles are in wb_items.rpy.)
#
#   workbench.fringe(id, name, art, scene_look=3)             a new fringe at the mirror
#   workbench.accessory(id, slot, name, desc, icon, art)      glasses, chokers, masks, earrings...
#   workbench.scene(id, folder)                               a scene picture from a folder of layers

init -1000 python in workbench:

    def _art_files(mod, art):
        """{suffix: file} of the pictures called <art>_<suffix>.png / .webp."""
        art = _u(art)
        out = {}
        all_files = renpy.exports.list_files()
        if mod is not None and not any(f.startswith(art + "_") for f in all_files):
            art = mod.path + art
        for f in all_files:
            if f.startswith(art + "_") and "/" not in f[len(art):] and f.lower().endswith((".png", ".webp")):
                out[f[len(art) + 1:].rsplit(".", 1)[0]] = f
        return out

    def _tinted(fn, transform=None, *args):
        """A picture under one of the game's colour transforms, looked up when
        it's drawn, so a new hair colour or dye shows at once."""
        def show(st, at):
            d = renpy.exports.displayable(fn)
            tr = getattr(store, transform, None) if transform else None
            return (tr(*args)(child=d) if tr is not None else d), None
        return store.DynamicDisplayable(show)

    # -- fringes -----------------------------------------------------------------
    #
    # player.hair_fringe is a number, 1 to 6 (0 = hidden), and some fifty scene
    # pictures exist per number. So a mod fringe never gets a number of its own:
    # the player keeps a real one (its scene_look), and player.workbench_fringe
    # says which mod fringe to draw instead on the paper doll and in the diary.
    # Scenes, and saves after the mod is gone, just see the game's fringe.

    _fringes = []          # [(id, info)]

    def fringe(id, name, art, scene_look=3, scene_art=None):
        """A new fringe, chosen at the mirror after the game's own.
        art:        the start of your picture files, e.g. "hair/curtain" for
                    curtain_front.png   the fringe, 517x980, white/grey: the
                                        hair colour tints it
                    curtain_shadow.png  its shadow on her face, same size,
                                        tinted like her skin's shadows (optional)
                    curtain_bio.png     for the diary's picture of her, 596x1080
                                        (optional: scene_look is drawn there)
        scene_look: the game's fringe (1-6) it's drawn as in scenes.
        scene_art:  {the game's picture name without the number: your picture}
                    for scenes you drew it for."""
        mod = _caller_mod()
        id = _u(id)
        files = _art_files(mod, art)
        if "front" not in files:
            warn(mod, u"fringe '%s': no picture '%s_front.png'." % (id, _u(art)))
            return None
        if scene_look not in (1, 2, 3, 4, 5, 6):
            warn(mod, u"fringe '%s': scene_look should be a game fringe, 1 to 6." % id)
            scene_look = 3
        cg = {}
        if "bio" in files:
            cg[u"diary_bio_hair_front"] = files["bio"]
        for scene, pic in (scene_art or {}).items():
            path = _resolve_path(mod, _u(pic))
            if not renpy.exports.loadable(path):
                warn(mod, u"fringe '%s': scene picture '%s' wasn't found." % (id, path))
                continue
            cg[_u(scene)] = path
        for i, (scene, path) in enumerate(sorted(cg.items())):
            image = u"workbench_fringe_%s_%d" % (id, i)
            renpy.exports.image(image, path)
            cg[scene] = image
        _fringes.append((id, dict(mod=mod, name=name, files=files, look=scene_look, cg=cg)))
        if mod is not None:
            mod.hooks.append(u"adds the fringe \"%s\"" % _u(name))
        return id

    def fringes():
        """The mod fringes (ids), in the mirror's order."""
        own = set(style["fringe"] for sid, style in _hairstyles)
        return [id for id, info in _fringes if id not in own and (info["mod"] is None or info["mod"].enabled)]

    def _fringe_now():
        """(id, info) of the mod fringe she wears, or None."""
        p = getattr(store, "player", None)
        want = getattr(p, "workbench_fringe", None)
        if p is None or p.hair_style == "haven":
            return None
        for sid, style in _hairstyles:          # a hairstyle with a fringe of its own
            if sid == p.hair_style and style["fringe"] and p.hair_fringe > 0:
                for id, info in _fringes:
                    if id == style["fringe"] and (info["mod"] is None or info["mod"].enabled):
                        return id, info
        for id, info in _fringes:
            if id == want and (info["mod"] is None or info["mod"].enabled) and p.hair_fringe == info["look"]:
                return id, info
        return None

    def fringe_on(id):
        """True while she wears this mod fringe."""
        now = _fringe_now()
        return now is not None and now[0] == id

    def set_fringe(id):
        """Give her this fringe: a mod's id, or a game one's number (1-6)."""
        p = store.player
        for fid, info in _fringes:
            if fid == id:
                p.hair_fringe = info["look"]
                p.workbench_fringe = fid
                return
        p.workbench_fringe = None
        p.hair_fringe = int(id)

    def _fringe_namer(part):
        def named(original, *args, **kwargs):
            now = _fringe_now()
            if now is None:
                return original(*args, **kwargs)
            return u"workbench_fringe_%s_%s" % (now[0], part) if part in now[1]["files"] else u"pc_blank"
        return named

    def _install_fringes():
        if not _fringes:
            return
        last = (getattr(getattr(store, "hair_cycle_front", None), "__defaults__", None) or (6,))[0]

        def cycle(original, *args, **kwargs):
            mine, now = fringes(), _fringe_now()
            if now is not None and now[0] in mine:
                i = mine.index(now[0]) + 1
                return set_fringe(mine[i] if i < len(mine) else 1)
            if mine and store.player.hair_fringe >= last:
                return set_fringe(mine[0])
            store.player.workbench_fringe = None
            return original(*args, **kwargs)
        wrap("hair_cycle_front", cycle)

        def cg(original, name, *args, **kwargs):
            now = _fringe_now()
            if now is not None and name in now[1]["cg"]:
                return now[1]["cg"][name]
            return original(name, *args, **kwargs)
        if callable(getattr(store, "get_hair_front_cg_filename", None)):
            wrap("get_hair_front_cg_filename", cg)

        ims = renpy.display.image.images
        for part, image, func in (("front", "pc_hair_fringe_layer", "get_hair_fringe_filename"),
                                  ("shadow", "pc_hair_fringe_shadow", "get_hair_fringe_shadow_filename")):
            d = ims.get((image,))
            group = None
            if d is not None and hasattr(d, "layers"):          # 0.3.6.57: conditions
                group = next((L for L in d.layers if getattr(L, "conditions", None)), None)
            if group is not None:
                for id, info in _fringes:
                    c = copy.copy(group.conditions[0])          # keeps colour and placement
                    c.condition = u'workbench.fringe_on("%s")' % id
                    c.image = renpy.exports.displayable(info["files"][part]) if part in info["files"] else store.Null()
                    group.conditions.insert(0, c)
            elif callable(getattr(store, func, None)):          # 0.3.6.04: image names from a function
                for id, info in _fringes:
                    if part in info["files"]:
                        renpy.exports.image(u"workbench_fringe_%s_%s" % (id, part), info["files"][part])
                wrap(func, _fringe_namer(part))
            else:
                for id, info in _fringes:
                    warn(info["mod"], u"fringe '%s': the game draws fringes differently in this version; it won't show." % id)
                return

    # -- accessories ---------------------------------------------------------------
    #
    # Worn things that aren't clothes: acc.<slot> holds a number, the item is
    # item_<slot>_<number>, and the vanity (acc_screen) lists what's in the
    # wardrobe. Each slot is drawn at one or two places of the "pc" picture;
    # a mod's go in a group of their own right above the game's.

    _accessories = {}      # id -> info
    # slot: {part: images of the game's layer to go above, first one found}
    ACC_PLACES = {
        "glasses":   {"back": ("pc_glasses_back",), "front": ("pc_glasses_front",)},
        "choker":    {"front": ("choker_clasp_f_layered",)},
        "mask":      {"front": ("mask_facewrap_layer", "pc_glasses_front")},
        "earrings":  {"front": ("pc_face_cheek_stud", "pc_face_blush_layer")},
        "navelring": {"front": ("navelheart_layer",)},
    }

    def accessory(id, slot, name, desc, icon, art, value=50, **flags):
        """A new accessory for the vanity.
        slot:  "glasses", "choker", "mask", "earring" or "navelring"
        icon:  like the game's item icons
        art:   the start of your picture files, e.g. "acc/shades" for
               shades_base.png   tinted with the first colour, white/grey
               shades_trim.png   tinted with the second colour (optional)
               shades_plain.png  drawn as it is, e.g. dark glass (optional)
               517x980, like the hair pictures. Navel rings can have a picture
               per belly size: ring_base_1.png to _3.
               Glasses: shades_back_base.png... is drawn behind the hair at
               her ears (the arms of the glasses).
        flags: as in the game's items: perverted, sexual, gagged.
        She owns it once it's in the wardrobe: wardrobe.take(workbench.get(id)).
        Returns the item's name, item_<slot>_<number>."""
        mod = _caller_mod()
        if slot == "earring":
            slot = "earrings"       # see _install_earrings
        if slot not in ACC_PLACES:
            warn(mod, u"accessory '%s': slot '%s' isn't supported; use one of %s." % (id, slot, u", ".join(sorted(ACC_PLACES))))
            return None
        files = _art_files(mod, art)
        if not any(k.split("_")[0] in ("base", "trim", "plain") for k in files):
            warn(mod, u"accessory '%s': no picture '%s_base.png'." % (id, _u(art)))
        import zlib
        number = 5000 + (zlib.crc32(_nat(id)) & 0xffffffff) % 4000
        while any(i["slot"] == slot and i["number"] == number for i in _accessories.values()):
            number += 1
        item_name = u"item_%s_%d" % (slot, number)
        def factory():
            it = store.Item(name, desc, item_name, value=value, type=slot,
                            outfit=["school", "daily", "party", "sport", "home"], **flags)
            it.clothes = True
            it.clothes_tab, it.clothes_number = slot, number
            it.clothes_add_to_list()
            return it
        _register_object(mod, item_name, "clothes", factory, icon)
        _accessories[id] = dict(mod=mod, slot=slot, number=number, item=item_name, files=files)
        if mod is not None:
            mod.hooks.append(u"adds the accessory \"%s\" (%s %d)" % (_u(name), slot, number))
        return item_name

    def _accessory_pic(info, part):
        files, slot = info["files"], info["slot"]
        stem = "back_" if part == "back" else ""
        kids = []
        for layer, tr in (("plain", None), ("base", "accessories_primary_colour_transform"),
                          ("trim", "accessories_secondary_colour_transform")):
            key = stem + layer
            sized = [n for n in (1, 2, 3) if u"%s_%d" % (key, n) in files]
            if sized:
                def show(st, at, key=key, tr=tr):
                    n = getattr(getattr(store, "player", None), "pregnancy", 0) or 0
                    fn = files.get(u"%s_%d" % (key, n), files.get(key))
                    if fn is None:
                        return store.Null(), None
                    d = renpy.exports.displayable(fn)
                    t = getattr(store, tr, None) if tr else None
                    return (t(slot)(child=d) if t is not None else d), None
                kids.append(store.DynamicDisplayable(show))
            elif key in files:
                kids.append(_tinted(files[key], tr, slot) if tr else _tinted(files[key]))
        return store.Fixed(*kids, fit_first=True) if kids else None

    def _install_accessories():
        if not _accessories:
            return
        li = renpy.display.image.images.get(("pc",))
        if li is None or not hasattr(li, "layers"):
            log(u"The player's picture 'pc' wasn't found; mod accessories won't be drawn.")
            return
        LIm = sys.modules[type(li).__module__]
        def place_of(images):
            for image in images:
                for i, L in enumerate(li.layers):
                    for c in (getattr(L, "conditions", None) or []):
                        if _image_name(getattr(c, "image", None)) == image:
                            return i
            return None
        used = set(info["slot"] for info in _accessories.values())
        for slot in sorted(used):
            for part, images in ACC_PLACES[slot].items():
                conds = []
                for id, info in sorted(_accessories.items()):
                    pic = _accessory_pic(info, part) if info["slot"] == slot else None
                    if pic is not None:
                        conds.append(LIm.Condition(u"acc.%s == %d" % (slot, info["number"]), pic))
                        info.setdefault("drawn", []).append(part)
                if not conds:
                    continue
                i = place_of(images)
                if i is None:
                    for info in _accessories.values():
                        if info["slot"] == slot:
                            warn(info["mod"], u"accessories: the game doesn't draw '%s' in this version." % slot)
                    continue
                li.layers.insert(i + 1, LIm.ConditionGroup(conds))
        if "earrings" in used:
            _install_earrings(li)

    def _install_earrings(li):
        """acc.earring is the lobe piercing the tattoo parlour sells, for good,
        so mods' earrings get a slot of their own, acc.earrings, and a tab in
        the vanity. While they're worn, the game's lobe stud isn't drawn."""
        A = type(getattr(store, "acc", None)) if getattr(store, "acc", None) is not None else getattr(store, "Accessories", None)
        if A is not None:           # on the class, so every save has them
            for attr, value in (("earrings", 0), ("earrings_primary_colour", "silver"), ("earrings_secondary_colour", "silver")):
                if not hasattr(A, attr):
                    setattr(A, attr, value)
        for L in li.layers:
            for c in (getattr(L, "conditions", None) or []):
                if _image_name(getattr(c, "image", None)) == "pc_face_ear_lobestud":
                    c.condition = u"(%s) and not acc.earrings" % _u(c.condition)
        if not renpy.exports.has_image("button_wardrobe_tab_earrings"):
            renpy.exports.image("button_wardrobe_tab_earrings", img("tab_earring.png"))
        from renpy.sl2 import slast
        loc = ("workbench", 0)
        def find(node):
            kids = getattr(node, "children", None) or []
            for i, c in enumerate(kids):
                if isinstance(c, slast.SLFor) and "navelring" in (c.expression or ""):
                    return kids, i
                f = find(c)
                if f:
                    return f
            for cond, block in getattr(node, "entries", None) or []:
                f = find(block)
                if f:
                    return f
            return None
        done = False
        for k, sc in renpy.display.screen.screens.items():
            if k[0] != "acc_screen" or getattr(sc, "ast", None) is None:
                continue
            spot = find(sc.ast)
            if spot:
                spot[0].insert(spot[1] + 1, _make_use(loc, "acc_screen_left_button", ['"earrings"']))
                _modified_screens.add((k[0], k[1], sc.ast.location))
                done = True
        if not done:
            log(u"The vanity's piercing tab wasn't found; earrings can't be put on there in this version.")

    # -- scenes ----------------------------------------------------------------------
    #
    # A scene picture is a LayeredImage: background, her body tinted with her
    # skin colours, a layer per clothing slot with a picture per piece, her
    # hair, a frame. scene() builds one from the file names in a folder.

    _scenes = []           # [(id, info)]
    # Bottom to top, unless the files start with numbers.
    SCENE_ORDER = ("bg", "back", "hair_back", "body", "socks", "pants", "bra", "bsuit", "bottom", "top",
                   "outfit", "navelring", "coat", "gloves", "earrings", "choker", "hair", "mask",
                   "glasses", "hair_front", "hat", "front", "frame")

    def scene(id, folder, when=None, frame=None):
        """Build a scene picture from a folder; show it with `show <id>`.
        The file names say what each picture is (all the same size):
          bg, bg_night, bg_day, bg_<place id>   the background
          body_base, body_shad                  her skin and its shadows, tinted
          body, body_...                        lines, face: drawn as they are
          hair..., hair_back..., hair_front...  tinted with her hair colour;
              hair_front_3 = fringe 3, hair_back_pony, hair_back_loose_4
          top_19_base, top_19_trim              a game piece, dyed like hers
          top_<clothes id>_base                 a mod's piece
          top_base                              any top without its own picture
              (also bottom, outfit, socks, hat, glasses, choker...)
          front_..., frame, back_...            as they are
        Start every name with a number ("10_bg") to choose the order yourself.
        when:  {picture name: condition}: a string ("player.mood < 20") or a
               function; that picture only shows while it's true.
        frame: the name of a game picture to use as the frame."""
        mod = _caller_mod()
        _scenes.append((_u(id), dict(mod=mod, folder=_u(folder).rstrip("/"), when=dict((_u(k), v) for k, v in (when or {}).items()), frame=frame)))
        if mod is not None:
            mod.hooks.append(u"adds the scene picture '%s'" % _u(id))
        return id

    def hair_look():
        """The game hairstyle scenes draw her with ("loose", "pony"...)."""
        return _hair_scene_style()

    def _scene_when(id, name):
        for sid, info in _scenes:
            if sid == id:
                return _call_bool(info["mod"], info["when"].get(name))
        return True

    def _scene_kind(name):
        """(place in SCENE_ORDER, group or None, condition or None, how sure, tint)"""
        for slot in tuple(CLOTHES_SLOTS) + tuple(ACC_PLACES):
            if name != slot and not name.startswith(slot + "_"):
                continue
            rest, layer = name[len(slot) + 1:], None
            for l in ("base", "trim"):
                if rest == l or rest.endswith("_" + l):
                    rest, layer = rest[:-len(l)].rstrip("_"), l
            var = "acc" if slot in ACC_PLACES else "c"
            own = _accessories if var == "acc" else _clothes
            if not rest:
                cond, sure = u"%s.%s" % (var, slot), 0
            elif rest.isdigit():
                cond, sure = u"%s.%s == %s" % (var, slot, rest), 1
            elif rest in own and own[rest]["slot"] == slot:
                cond, sure = u"%s.%s == %d" % (var, slot, own[rest]["number"]), 1
            else:
                return None
            tint = None
            if layer:
                which = "primary" if layer == "base" else "secondary"
                tint = ("accessories_%s_colour_transform" % which, slot) if var == "acc" else ("%s_%s_colour_transform" % (slot, which),)
            return slot, slot, cond, sure, tint
        hair = ("hair_colour_transform",)
        if name == "hair_front" or name.startswith("hair_front_"):
            rest = name[11:]
            if not rest:
                return "hair_front", "hair_front", u"player.hair_fringe > 0", 0, hair
            if rest.isdigit():
                return "hair_front", "hair_front", u"player.hair_fringe == %s" % rest, 1, hair
            return "hair_front", "hair_front", u'workbench.fringe_on("%s")' % rest, 2, hair
        if name == "hair_back" or name.startswith("hair_back_"):
            m = re.match(r"^(.*?)_?(\d)?$", name[10:])
            style, length = m.group(1), m.group(2)
            conds = []
            if style in HAIR_GAME_STYLES:
                conds.append(u'workbench.hair_look() == "%s"' % style)
            elif style:
                conds.append(u'player.hair_style == "%s"' % style)
            if length:
                conds.append(u"player.hair_neck == %s" % length)
            sure = len(conds) + (2 if style and style not in HAIR_GAME_STYLES else 0)
            return "hair_back", "hair_back", u" and ".join(conds) or u"True", sure, hair
        if name == "hair" or name.startswith("hair_"):
            return "hair", None, None, 0, hair
        if name == "bg" or name.startswith("bg_"):
            rest = name[3:]
            cond = {"": u"True", "night": u"(t.hour < 6 or t.hour >= 20)", "day": u"6 <= t.hour < 20"}.get(rest, u'loc_cur.name == "%s"' % rest)
            return "bg", "bg", cond, 0 if not rest else 1 if rest in ("day", "night") else 2, None
        for part, tr in (("body_base", "skin_base_colour_transform"), ("body_shad", "skin_shad_colour_transform")):
            if name == part:
                return "body", None, None, 0, (tr,)
        for place in ("body", "back", "front", "frame"):
            if name == place or name.startswith(place + "_"):
                return place, None, None, 0, None
        return None

    def _install_scenes():
        if not _scenes:
            return
        pc = renpy.display.image.images.get(("pc",))
        if pc is None or not hasattr(pc, "layers"):
            log(u"The player's picture 'pc' wasn't found; scenes from mods can't be built.")
            return
        LIm = sys.modules[type(pc).__module__]
        all_files = renpy.exports.list_files()
        for id, info in _scenes:
            mod, folder = info["mod"], info["folder"] + "/"
            if mod is not None and not any(f.startswith(folder) for f in all_files):
                folder = mod.path + folder
            pics = []
            for f in all_files:
                if f.startswith(folder) and "/" not in f[len(folder):] and f.lower().endswith((".png", ".webp", ".jpg")):
                    name = f[len(folder):].rsplit(".", 1)[0]
                    m = re.match(r"^(\d+)_(.+)$", name)
                    pics.append((int(m.group(1)) if m else None, m.group(2) if m else name, f))
            if not pics:
                warn(mod, u"scene '%s': no pictures in '%s'." % (id, info["folder"]))
                continue
            numbered = all(p[0] is not None for p in pics)
            if not numbered and any(p[0] is not None for p in pics):
                warn(mod, u"scene '%s': number all the pictures or none; the numbers are ignored." % id)
            steps = {}         # key -> [order, [(sure, condition, [(layer order, picture)])]]
            info["pictures"], unknown = [], []
            for number, name, f in sorted(pics, key=lambda p: (p[1])):
                kind = _scene_kind(name)
                if kind is None:
                    unknown.append(name)
                    kind = ("front", None, None, 0, None)
                place, group, cond, sure, tint = kind
                pic = _tinted(f, *(tint or ()))
                order = number if numbered else SCENE_ORDER.index(place)
                if group is None:
                    w = info["when"].get(name)
                    cond = None if w is None else (_u(w) if isinstance(w, basestring) else u'workbench._scene_when("%s", "%s")' % (id, name))
                    sub = {"body_base": 0, "body_shad": 1}.get(name, 2)
                    steps[(order, sub, name)] = [(0, cond, [pic])]
                else:
                    entry = steps.setdefault((order, 0, group), [])
                    same = [e for e in entry if e[1] == cond]
                    if same:
                        same[0][2].append(pic)          # _base then _trim of one piece
                    else:
                        entry.append((sure, cond, [pic]))
                info["pictures"].append(name)
            if info["frame"]:
                if renpy.exports.has_image(info["frame"], exact=True):
                    steps[(10 ** 6, 0, "frame")] = [(0, None, [renpy.exports.displayable(info["frame"])])]
                else:
                    warn(mod, u"scene '%s': the game has no picture '%s' for the frame." % (id, info["frame"]))
            if unknown:
                warn(mod, u"scene '%s': don't know what these pictures are, so they're drawn on top as they are: %s." % (id, u", ".join(unknown)))
            for name in info["when"]:
                if not any(k[2] == name for k in steps):
                    warn(mod, u"scene '%s': when: there's no fixed picture called '%s'." % (id, name))
            layers = []
            for key in sorted(steps):
                conds = []
                for sure, cond, kids in sorted(steps[key], key=lambda e: -e[0]):
                    d = kids[0] if len(kids) == 1 else store.Fixed(*kids, fit_first=True)
                    if cond is None:
                        layers.append(LIm.Always(d))
                    else:
                        conds.append(LIm.Condition(cond, d))
                if conds:
                    layers.append(LIm.ConditionGroup(conds))
            renpy.exports.image(id, LIm.LayeredImage(layers, name=_nat(id)))
