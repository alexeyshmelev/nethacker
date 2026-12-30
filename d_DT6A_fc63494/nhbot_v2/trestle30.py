"""Look for a second way past the Castle during a quiet arrival, before contact."""


def select(route, a, tried):
    """Keep the other finger free for levitation and avoid repeating a label."""
    state = route.state(a)
    def fresh(it):
        g = route._glyph(it)
        return (it.shop_status == it.NOT_SHOP and not it.equipped and it.count >= 1
                and g is not None and g not in tried and g not in state.read_glyphs
                and g not in state.confuse_glyphs and bool(a.inventory.items.get_letter(it)))
    ids = [it for it in route.known_identify(a) if fresh(it)]
    if ids and route._worth_identifying(a):
        return "identify", ids[0]
    active = route.tc_active(a)
    labels = [i for i in route.unknown_scrolls(a)
              if fresh(i) and (active or not route.known_cursed(i))
              and (route.TELE_SCROLL in i.objs or route.IDENTIFY_SCROLL in i.objs)]
    ring_on = any(route.may_be_tc(a,r) for r in route.worn_rings(a))
    if (not active and not route.worn_rings(a) and not a.hands_welded()
            and a.blstats.time >= state.puton_block_until and (labels or route.tele_scrolls(a))):
        for ring in route._gamble_rings(a):
            if fresh(ring) and not route.known_cursed(ring):
                return "ring", ring
    if not labels or not (active or ring_on or route._worth_identifying(a)):
        return None
    def utility(i):
        identify = route._p(i,{route.IDENTIFY_SCROLL})
        levelport = route._p(i,{route.TELE_SCROLL})
        # At a confirmed no-teleport site the game reveals ordinary teleport
        # scrolls. A cursed one requires control for a directed descent.
        if active and route.known_cursed(i):
            return 10 * levelport
        return min(3,i.count) * identify + (2 if active or ring_on else 0) * levelport
    best = max(labels,key=utility)
    if utility(best) <= 0 or (not active and not ring_on and tried):
        return None
    return "scroll", best


def plan(route, a, mission, tele, floor):
    b = a.blstats
    if (b.dungeon_number != 0 or not 25 <= b.depth <= 29 or b.level_number != b.depth
            or b.x > 12 or b.prop_mask or b.carrying_capacity > 1 or b.hunger_state > 1
            or b.hitpoints < 36 or b.hitpoints * 3 < 2 * b.max_hitpoints):
        return None
    dive = route._dive(a)
    if dive is None or not dive.diving or dive.castle.castle_key != (0,b.depth) or dive.castle.given_up:
        return None
    lv = a.current_level()
    last, tried = getattr(a,"_trestle30",(-1,()))
    here = int(b.y),int(b.x)
    if (len(tried) >= 4 or b.time == last or lv.key() != dive.castle.castle_key
            or lv.objects[here] not in floor or lv.shop[here] or lv.shop_interior[here]
            or dive.castle.committed() or dive.castle._floating() or dive.castle._cold_source() is not None
            or dive.on_medusa_level() or a.character.prop.polymorph or a.in_pit() or dive._in_own_pit()
            or dive._eel_hold_escape_due() or dive.shot_recently() or a._hurt_recently(5)
            or dive._mino_alert() or a.get_visible_monsters() or a._terrain_view
            or a._is_reading_message_or_popup or any(a.last_observation["misc"])
            or tele.wishing_wand(a) is not None or not mission.can_use_route(a)
            or getattr(a,"_wish_pending",None) or getattr(a,"wish_text",None)
            or any(rank <= 1 for rank,kind,item in dive.castle._candidates())):
        return None
    for it in a.inventory.items:
        if it.is_unambiguous() and it.is_wand() and it.object.name in ("opening","striking"):
            if not a.inventory.is_known_empty(it) and it.comment != "EMPT":
                return None
    return select(route,a,tried)


def act(route, a, proposal):
    action, item = proposal
    _, tried = getattr(a,"_trestle30",(-1,()))
    a._trestle30 = int(a.blstats.time), (*tried,route._glyph(item))
    if action == "ring":
        route._put_on(a,item,"Castle control or levitation before contact")
    else:
        route._read(a,item,"check an escape resource on a quiet Castle floor")
    return True
