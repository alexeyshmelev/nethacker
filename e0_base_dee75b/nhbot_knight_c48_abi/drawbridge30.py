"""Spend a usable Castle opener before blind teleport gambles.

Use the west courtyard as a firing lane. A successful command is never
proof of a bridge. Require the lowered span and open portcullis together,
then confirm the next dry square each turn. Reuse the observed hall route.
"""

SPAN = (5,8)
GATE = (6,8)
HOLD = (3,8)
EDGE = (4,8)
TOWERS = ((4,2), (58,2), (58,14), (4,14))


def ready(b):
    return (b.experience_level >= 6 and b.hitpoints >= 38
            and 5*b.hitpoints >= 3*b.max_hitpoints and b.hunger_state < 2
            and (b.armor_class <= 3 or (b.armor_class <= 5 and b.hitpoints >= 40
                                        and 5*b.hitpoints >= 4*b.max_hitpoints)))


def bound(a, i):
    """Match the actual command letter to the live item and its public text."""
    if (not i.text or i.count != 1 or i.equipped or i.at_ready or len(i.glyphs) != 1
            or i.shop_status != i.NOT_SHOP or i.status == i.CURSED
            or " cursed " in " "+i.text+" " or "unpaid" in i.text):
        return False
    obs = a.last_observation
    letter = a.inventory.items.get_letter(i)
    if not isinstance(letter,str) or len(letter) != 1:
        return False
    slots = [j for j, v in enumerate(obs["inv_letters"]) if int(v) == ord(letter)]
    if len(slots) != 1:
        return False
    k = slots[0]
    return (int(obs["inv_glyphs"][k]) == int(i.glyphs[0])
            and int(obs["inv_oclasses"][k]) == i.category
            and bytes(obs["inv_strs"][k]).split(bytes(1),1)[0].decode("latin-1") == i.text)


def source(g, power):
    """Keep a known opener ahead of the candidates left after engraving."""
    a, t = g.agent, g.tries
    if t["launch"] >= 3:
        return None
    tests = []
    for i in a.inventory.items:
        if not i.is_wand() or power._empty(a,i) or not bound(a,i):
            continue
        if i.is_unambiguous() and i.object.name == "opening":
            if t["known"] < 2:
                return "known", i
        elif not i.is_unambiguous() and not t["silent", i.glyphs[0]]:
            names = {o.name for o in i.objs}
            if ("opening" in names and "create monster" not in names
                    and names.issubset(a.inventory._SILENT_ENGRAVE_WANDS)):
                tests.append(i)
    if g._spell("knock", 5):
        return "knock", None
    return ("silent", tests[0]) if tests else None


def clear(g, q, symbols, coord):
    a, lv = g.agent, g.agent.current_level()
    cell = coord(*q)
    return (int(a.last_observation["glyphs"][cell]) == g._glyph(q)
            and g._glyph(q) in symbols and not g._busy(q) and not g._boulder(q)
            and not lv.shop[cell] and not lv.shop_interior[cell]
            and lv.petrify_until[cell] <= a.blstats.time and lv.forbidden_until[cell] <= a.blstats.time)


def aim(g, api):
    """zap.c sends a minimum of six squares through a clear lane."""
    x,y = g._pos()
    if not (0 <= x <= 3 and y == 8):
        return False
    if not clear(g,GATE,api.UP,api.to_bot) or not clear(g,SPAN,(api.SS.S_pool,),api.to_bot):
        return False
    return (all(clear(g,(i,8),api.G.FLOOR,api.to_bot) for i in range(x+1,5))
            and api.valley29._safe_beam(g,(x,y)))


def lower_path(g, api):
    """A monster or a missed zap is never permission to step into water."""
    p = g._pos()
    if p == SPAN:
        if not g.opened:
            return False
    elif not clear(g,SPAN,api.DOWN,api.to_bot):
        return False
    return clear(g,GATE,(api.SS.S_ndoor,),api.to_bot)


def clear_guard(g, api):
    """The ordinary hostile iterator can omit the forbidden bank tiles."""
    p = g._pos()
    v = api.valley29
    if (p != HOLD or g.tries["launch"] == 0 or g.tries["evict"] >= 3
            or g._glyph(GATE) in api.UP or not clear(g,EDGE,api.G.FLOOR,api.to_bot)
            or not v._safe_beam(g,p)):
        return None
    target = next((q for q in (SPAN,GATE,(7,8)) if g._busy(q)),None)
    if (target is None or g.tries["target",target] >= 2
            or v._enemy(g,target) not in api.SOLDIER_NAMES):
        return None
    if target != SPAN and not clear(g,SPAN,api.DOWN,api.to_bot):
        return None
    wand = g._wand("teleportation")
    if wand is None or not bound(g.agent,wand):
        return None
    return "valley", ("evict",(wand,target))


def tower(g, api):
    """A uniquely observed chest or scroll pile is a positive clue only."""
    a, nh = g.agent, api.nh
    obs = a.last_observation
    hits = []
    if "specials" not in obs:
        return None
    for index, q in enumerate(TOWERS):
        k = api.to_bot(*q)
        glyph = int(obs["glyphs"][k])
        if glyph != g._glyph(q) or not nh.glyph_is_normal_object(glyph):
            continue
        obj = nh.glyph_to_obj(glyph)
        category = nh.objclass(obj).oc_class
        if not isinstance(category,int):
            category = ord(category)
        if (nh.objdescr.from_idx(obj).oc_name == "chest"
                or (category == nh.SCROLL_CLASS
                    and int(obs["specials"][k]) & nh.MG_OBJPILE)):
            hits.append(index)
    return hits[0] if len(hits) == 1 else None


def plan(g, api):
    a, d, p = g.agent, g.dive, g._pos()
    c, b = d.castle, a.blstats
    route, valley = api.power_route, api.valley29
    if (g.done or g.n >= 180 or b.time-g.start > 420 or not g.on_castle()
            or not c.given_up or not d.diving or d.rescue or a.resumed_game
            or b.dungeon_number != 0 or not 25 <= b.depth <= 29 or b.level_number != b.depth
            or b.prop_mask or a.character.prop.hallu or a.character.prop.stun
            or a.character.prop.blind or a.character.prop.stoned or a.character.prop.confusion
            or a.character.prop.polymorph or a.hands_welded() or a.in_pit()
            or b.carrying_capacity or c._floating() or d._deep_on_scare()
            or d._scare_spot == (a.current_level().key(), (b.y, b.x))
            or hasattr(a,"_shrine12") or hasattr(a,"_recoil_return")
            or any(i.shop_status == i.UNPAID or "amulet of yendor" in (i.text or "").lower()
                   for i in api.flatten_items(a.inventory.items))
            or route._wish_route_pending(a) or route._jump_ready(a)
            or any(api.castle_treasury._is_wishing(i) for i in a.inventory.items)
            or c._cold_source() is not None or c._plan()):
        return None
    if not g.n and not (p in api.WEST_COURTYARD or -7 <= p[0] < 0 and 0 <= p[1] <= 16):
        return None
    if g.n and p in (EDGE,SPAN,GATE) and any(m in (a.message or "") for m in (
            "swings itself around you", "cannot escape from")):
        return "release", None
    hurt = d.shot_recently() or a._hurt_recently(3)
    if g.opened and (p[0] >= 6 or g.phase == "wand"):
        if g.phase == "wand":
            if (not g.loot.done and not g._nearby(p) and g.tower_i == g.target_tower
                    and b.hitpoints >= 32 and b.hunger_state < 2 and not hurt):
                return "tower", g.tower_i
            return None
        if (p in api.THRONE_ROOM and not hurt and b.hitpoints >= 50 and b.armor_class <= 0
                and ready(b) and not a.get_visible_monsters() and a.inventory.items.free_slots()):
            idx = tower(g,api)
            if idx is not None:
                return "tower", idx
        route_plan = valley.plan(g)
        return ("valley", route_plan) if route_plan else None
    if not g.opened and (g.tries["bridge_edge"] or g.tries["bridge_blast"]):
        from . import bridgelab30_policy
        choice = bridgelab30_policy.plan(g, api)
        if choice:
            return "bridge30", choice
        if g.tries["bridge_blast"]:
            return None
    # When the drawbridge lowers, a soldier can hide the gate in one
    # turn. Use a confirmed crowd deterrent or displace only a verified
    # hostile on a friendly-free line. Never walk onto a covered span.
    if (p in (HOLD,EDGE,SPAN) and g.tries["launch"] and ready(b)
            and b.time-getattr(g,"opened_at",-100) <= 12
            and g._glyph(GATE) not in api.UP and not g._nearby(p)
            and not any(mon.mname=="minotaur" and max(abs(my-b.y),abs(mx-b.x))<=4
                        for _,my,mx,mon,_ in a.get_visible_monsters())):
        seen = [(x,8) for x in range(p[0]+1,9) if g._busy((x,8))]
        if seen and valley._enemy(g,seen[0]) in api.SOLDIER_NAMES:
            target=seen[0]
            scare=valley._scatter(g,p,[target])
            if scare and bound(a,scare[1]):
                return "valley",scare
            if (g.tries["evict"]<3 and g.tries["target",target]<2
                    and target[0]<=7 and valley._safe_beam(g,p)):
                wand=g._wand("teleportation")
                if wand is not None and bound(a,wand):
                    return "valley",("evict",(wand,target))
    if not ready(b) or hurt or g._nearby(p):
        return None
    if p == HOLD:
        action = clear_guard(g,api)
        if action:
            return action
    if any(max(abs(my-b.y),abs(mx-b.x)) <= (4 if mon.mname == "minotaur" else 2)
           for _,my,mx,mon,_ in a.get_visible_monsters()):
        return None
    if lower_path(g,api):
        if p in (HOLD,EDGE,SPAN):
            nxt = (p[0]+1,8)
            if g._nearby(nxt):
                action = valley.plan(g)
                return ("valley",action) if action else None
            if nxt == EDGE and not clear(g,nxt,api.G.FLOOR,api.to_bot):
                return None
            return "cross", nxt
        if (p in api.WEST_COURTYARD and p[0] <= 3 and g.tries["stage"] < 24
                and g._walkable(HOLD)):
            return "stage", HOLD
        return None
    if g.opened or p[0] > 3 or g.tries["stage"] >= 24:
        return None
    opener = source(g,api.power)
    if not opener:
        from . import bridgelab30_policy
        choice = bridgelab30_policy.plan(g, api)
        return ("bridge30", choice) if choice else None
    if aim(g,api):
        if (p[0] < HOLD[0] and g.tries["stage"] < 15 and g._walkable(HOLD)
                and not g._nearby(HOLD)):
            return "stage", HOLD
        return "open", opener
    if p == HOLD:
        return None
    path = g._path(p,HOLD)
    if path and g._walkable(path[0]) and path[0][0] <= 3 and len(path) <= 14:
        return "stage", HOLD
    if p[0] < 0 and d.digging_tool() is not None:
        row = max(7,min(9,p[1]))
        nxt = (p[0],p[1]+(1 if row > p[1] else -1)) if p[1] != row else (p[0]+1,row)
        if g._passable(nxt):
            return "dig", (0,row)
    return None


def act(g, decision, api):
    a = g.agent
    kind, data = decision
    g.n += 1
    g._mile(kind)
    if kind == "bridge30":
        from . import bridgelab30_policy
        return bridgelab30_policy.act(g, data, api)
    if kind == "open":
        how, item = data
        if not aim(g,api):
            return False
        if item is not None and not bound(a,item):
            return False
        g.opened_at=int(a.blstats.time)
        g.tries["launch"] += 1
        g.tries[how] += 1
        if how == "silent":
            g.tries["silent",item.glyphs[0]] += 1
        if item is None:
            a.cast("knock",(0,1))
        else:
            a.zap(item,"e")
        return True
    if kind == "release":
        return g._held_escape()
    if kind == "stage":
        g.tries["stage"] += 1
        return g._go(data,"dry approach")
    if kind == "dig":
        g.tries["stage"] += 1
        return g.dive.castle._dig_toward(data)
    if kind == "cross":
        if not lower_path(g,api) or g._nearby(data):
            return False
        g.opened = True
        return g._go(data,"dry crossing")
    if kind == "valley":
        return api.valley29.act(g,data)
    if kind == "tower":
        if g.phase != "wand":
            g.tower_i = g.target_tower = data
            g.phase = "wand"
        return g._tower()
    return False
