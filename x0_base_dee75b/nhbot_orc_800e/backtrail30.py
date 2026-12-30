"""Prepare a way back before a two-jump descent. Read only observed equipment."""
import re


def destination(depth, level, xl, portal):
    if not (1 <= xl <= 9 and 44 <= depth <= 50 and level > 13 and 25 <= depth-level <= 29):
        return None
    if portal is not None and not (isinstance(portal, tuple) and len(portal) == 2
                                   and portal[0] == 0 and 11 <= portal[1] <= 16):
        return None
    # Stay below the Quest approach. A low-level character has often
    # skipped all the equipment on these floors by digging or teleport.
    return 1 if xl <= 3 else min(10, int(xl) + 1)


def charged(a, wand, key):
    # A full blue flash on an empty wishing wand means three uses.
    # Require the same clock, floor and wand. Count each possible use.
    if re.search(r"[(][0-9]+:[1-9][0-9]*[)]$", wand.text or ""):
        return True
    mark = getattr(a, "_backtrail_full", None)
    if not mark or mark[0] != key or not 1 <= getattr(a, "_tele_zaps", 99) <= 2:
        return False
    # Putting on the control ring between two zaps can take another
    # turn. Count every zap and engraving, including off-route attempts.
    used = getattr(a, "_lifeline_spent", 99)
    return (used == a._tele_zaps and 0 <= a.blstats.time-mark[1] <= 4 and a.blstats.dungeon_number == 0
            and a.blstats.depth == mark[2] and 0 <= a.step_count-mark[3] <= 140)


def remember(a, wand, key):
    if ("glows blue for a moment" in (a.message or "") and not a.blstats.prop_mask
            and a.blstats.dungeon_number == 0 and key[0] and len(key[1]) == 1
            and wand.shop_status == wand.NOT_SHOP):
        a._lifeline_spent = 0
        a._backtrail_full = key, int(a.blstats.time), int(a.blstats.depth), int(a.step_count)


def training(a):
    from .global_logic import Milestone
    g = a.global_logic
    return (not g.dive.diving and not g.dive.pick_trip and not g.dive.rescue
            and not a.prayer_failed and g.milestone == Milestone.BE_ON_FIRST_LEVEL)


def return_level(a):
    b = a.blstats
    d = a.global_logic.dive
    goal = destination(b.depth,b.level_number,b.experience_level,d.portal_level)
    if goal is None:
        return None
    if not d.diving:
        return 1 if training(a) else None
    return goal


def pause(a):
    # A verified trip home resumes the regular training controller.
    # Do not let another unused scroll immediately send the hero back.
    r = getattr(a, "_recoil_return", None)
    if not r or r["level"] != 1 or not training(a):
        return False
    b = a.blstats
    return (b.dungeon_number == 0 and b.depth == b.level_number and 1 <= b.depth <= 4
            and 0 <= b.time-r["start"] <= 12000 and 0 <= a.step_count-r["step"] <= 38000
            and not a.resumed_game and b.hitpoints*3 > b.max_hitpoints and b.hunger_state<4)


def departure(a, stack):
    b = a.blstats
    if (getattr(a, "_backtrail_spent", False) or b.dungeon_number != 0
            or b.level_number != b.depth or b.hunger_state > 1 or stack.count != 2
            or not 1 <= b.experience_level <= 9 or b.hitpoints < min(30, 8+4*b.experience_level) or b.prop_mask
            or b.hitpoints*4 < 3*b.max_hitpoints or b.carrying_capacity or a.resumed_game
            or not getattr(a, "_tele_letter", None) or getattr(a, "_tele_route_done", False)
            or getattr(a, "_forward_read", None) or getattr(a, "_wish_pending", None)
            or getattr(a, "wish_text", None) or a._terrain_view or a._is_reading_message_or_popup):
        return False
    from . import handoff, mission, power_route, recoil29, tele_route, quest_bell
    d = a.global_logic.dive
    if not d.diving and not (b.depth<=3 and training(a)):
        return False
    if (d.rescue or a.current_level().key() != (0,b.depth)
            or not quest_bell.aligned(a) or not quest_bell.ordinary(a)
            or not mission.readable(a, stack) or not power_route.tc_active(a)
            or not recoil29.fresh(a._observation, b) or any(a._observation.get("misc", (1,)))
            or a.in_pit() or a.hands_welded() or a.no_free_hand() or a._hurt_recently(6)
            or d.shot_recently() or a.get_visible_monsters() or len(list(a.inventory.items)) >= 49
            or stack is not tele_route.tele_scrolls(a) or not recoil29.matches(a, stack)
            or stack is not handoff.matching(a, handoff.identity(a,stack))):
        return False
    wand = tele_route.wishing_wand(a)
    if (wand is None or wand.shop_status != wand.NOT_SHOP or wand.status == wand.CURSED
            or wand.comment == "EMPT" or tele_route._known_empty(a, wand)
            or power_route.known_cursed(wand) or not recoil29.matches(a, wand)
            or not charged(a, wand, handoff.identity(a, wand))):
        return False
    # A one-shot request. Never wrest or recharge for this detour. Keep
    # the original two out-bound scrolls even if the new stack is separate.
    old = getattr(a, "wish_text", None)
    key = handoff.identity(a, stack)
    a._backtrail_spent = True
    a.wish_text = tele_route.WISH_TELE_SCROLLS
    try:
        a.zap(wand, None)
        a.inventory.items.update(force=True)
    finally:
        a.wish_text = old
        left = handoff.matching(a,key)
        if left is not None and left.count >= 2 and mission.readable(a,left) and recoil29.matches(a,left):
            a._tele_letter = key[0]
    return True


def urgent(a):
    # A spare from a witnessed successful scroll read is immediately
    # useful even if a hostile is in view. Do not spend a turn wishing.
    from . import handoff, mission, quest_bell, recoil29
    b = a.blstats
    d = a.global_logic.dive
    if not d.diving and not training(a):
        return None
    if (not handoff.landed(a) or not 0 <= b.time - getattr(a, "_deep_time", -100) <= 5
            or not handoff.active(a) or d.rescue or a.resumed_game
            or not getattr(a, "_tele_route_done", False) or not getattr(a, "_tele_route_gehennom", False)
            or not getattr(a, "_deep_stack", None) or getattr(a, "_wish_pending", None)
            or getattr(a, "wish_text", None) or b.prop_mask or b.hunger_state >= 4
            or any(hasattr(a, k) for k in ("_recoil_used","_shrine12","_tower_search","_spire","_book_route"))
            or getattr(d,"_bell_route",None) is not None or not quest_bell.aligned(a)
            or not quest_bell.ordinary(a) or quest_bell.carrying(a) or not mission.can_use_route(a)
            or not recoil29.fresh(a._observation,b) or any(a._observation.get("misc",(1,)))
            or destination(b.depth,b.level_number,b.experience_level,d.portal_level) is None):
        return None
    from . import homeward, invocation
    from .item import flatten_items
    if ("inv_glyphs" not in a._observation or homeward.REAL in a._observation["inv_glyphs"]
            or any(invocation.known_name(i) in invocation.ARTIFACTS for i in flatten_items(a.inventory.items))):
        return None
    for item in handoff.tickets(a):
        if a._deep_stack == (handoff.identity(a,item), int(item.count)) and recoil29.matches(a,item):
            return "recoil", item
    return None


def prompt_ok(a, pending, reading):
    return bool(reading and reading.get("why") == "Return for Quest training after deep landing"
                and reading.get("key") == (1, pending["start"][1], pending["start"][2])
                and (reading.get("letter"), reading.get("glyph")) == pending["identity"]
                and reading.get("turn") == pending["start"][0] and reading.get("step") == pending["step"]
                and 1 <= a.step_count-pending["step"] <= 8)
