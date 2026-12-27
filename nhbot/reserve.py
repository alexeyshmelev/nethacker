# A real charge receipt is stronger than an attempted recharge. Keep it
# only on the same square, for a short uninterrupted sequence of route wishes.
import re
from .glyph import Hunger
from .item import Item


def position(a):
    b = a.blstats
    return b.dungeon_number, b.level_number, b.y, b.x


def clear(a):
    p = a.character.prop
    return not (a.blstats.prop_mask or p.blind or p.confusion or p.stun or p.hallu or p.polymorph)


def home(a):
    level = getattr(a, "levels", {}).get((0,1))
    return (level is not None and level.key() == (0,1) and level.was_on.any()
            and not level.shop.any() and not level.shop_interior.any()
            and not (level.petrify_until > a.blstats.time).any())


def wand_key(a, wand):
    from . import power_route as p, tele_route as t, handoff as h
    if (wand is None or wand.shop_status != Item.NOT_SHOP or wand.status == Item.CURSED
            or wand.comment == "EMPT" or p.known_cursed(wand)
            or len(wand.glyphs) != 1 or t._known_empty(a,wand)
            or not any(i is wand for i in a.inventory.items)
            or sum(1 for i in a.inventory.items if i.is_unambiguous() and i.object == t.WISH_WAND) != 1):
        return None
    return h.identity(a,wand)


def charged(a, key, report):
    from . import tele_route as t
    a._charge_credit = None
    if (not key or not clear(a) or not home(a) or a.blstats.dungeon_number != 0
            or not re.search(r"\bglows blue for a moment[.]", report or "")):
        return
    wand = t.wishing_wand(a)
    if wand_key(a,wand) != key:
        return
    a._charge_credit = (key, position(a), int(a.blstats.time), 3)


def credit(a, wand):
    c = getattr(a,"_charge_credit",None)
    if (not c or c[3] < 1 or c[1] != position(a) or not 0 <= a.blstats.time-c[2] <= 9
            or not clear(a) or c[0] != wand_key(a,wand)):
        return None
    count = re.search("[(]([0-9]+):(-?[0-9]+)[)]", wand.text or "")
    if count and (int(count.group(1)),int(count.group(2))) != (1,c[3]):
        return None
    return c


def route_zap(a, wand, need):
    # All other zaps invalidate the allowance in Agent.zap. Only a verified
    # inventory receipt from this particular route zap restores the remainder.
    from . import tele_route as t
    c = credit(a,wand)
    a._charge_credit = None
    a._route_receipt = None
    a.zap(wand,None)
    a.inventory.items.update(force=True)
    if (not c or c[3] <= 1 or not a._route_receipt or a._route_receipt[0] != need
            or c[1] != position(a) or c[0] != wand_key(a,t.wishing_wand(a))):
        return
    a._charge_credit = c[:3] + (c[3]-1,)


def extra(a):
    from . import tele_route as t, power_route as p, passage_budget, journey, handoff
    b = a.blstats
    if (not getattr(a,"_charge_credit",None) or b.dungeon_number != 0
            or getattr(a,"_extra_spent",False) or getattr(a,"_tele_route_done",False)
            or getattr(a,"_wish_pending",None) or getattr(a,"wish_text",None)
            or b.carrying_capacity or b.hunger_state >= Hunger.HUNGRY
            or b.hitpoints*2 < b.max_hitpoints or not clear(a)
            or len(list(a.inventory.items)) >= 49 or not home(a)
            or not p.tc_active(a) or not journey.can_use_route(a)):
        return None
    wand = t.wishing_wand(a)
    if credit(a,wand) is None:
        return None
    stack = t.tele_scrolls(a)
    if (stack is None or stack.count != 2 or not stack.is_unambiguous()
            or stack.object != t.TELE_SCROLL or not passage_budget.readable(a,stack)
            or getattr(a,"_route_glyphs",{}).get(a.inventory.items.get_letter(stack)) not in stack.glyphs
            or t.route_wish(a) is not None):
        return None
    lv = a.current_level()
    pos = b.y,b.x
    d = a.global_logic.dive
    mt = a.monster_tracker
    if (lv.key() != (0,b.depth) or lv.shop[pos] or lv.shop_interior[pos]
            or a.in_pit() or a.no_free_hand() or a._hurt_recently(4) or d.shot_recently()
            or d._mino_alert() or a.get_visible_monsters()
            or (mt.monster_mask & ~mt.peaceful_monster_mask).any()):
        return None
    return wand, handoff.identity(a,stack)


def spend(a, plan):
    from . import tele_route as t, handoff
    wand, key = plan
    # Never re-enter. Preserve the two forward tickets even if the bonus
    # goes into a separate stack or the prompt never appears.
    a._extra_spent = True
    a._charge_credit = None
    old = getattr(a,"wish_text",None)
    a.wish_text = t.WISH_TELE_SCROLLS
    try:
        a.zap(wand,None)
        a.inventory.items.update(force=True)
    finally:
        a.wish_text = old
        a._tele_letter = key[0]
    stack = handoff.matching(a,key)
    if stack is not None and stack.count in (3,4):
        a.log(f"Departure stock: {stack.count} scrolls")
    return True


def hold(a):
    b = a.blstats
    return (getattr(a,"_home_attempt",False) and b.dungeon_number == 0 and b.depth < 20)


def young(a):
    b = a.blstats
    return (getattr(b,"experience_level",14) < 10 or b.hitpoints < 40
            or b.max_hitpoints < 55 or getattr(b,"armor_class",-5) > 0)


def back(a):
    from . import handoff, power_route as p, spire, journey
    b = a.blstats
    if (b.dungeon_number not in (1,6) or getattr(a,"_home_attempt",False)
            or not getattr(a,"_deep_arrival",None) or not home(a)
            or a.current_level().key() != (b.dungeon_number,b.level_number)
            or b.hunger_state >= Hunger.WEAK or b.carrying_capacity >= 3
            or not clear(a) or not p.tc_active(a) or not journey.can_use_route(a)
            or a.no_free_hand() or a.in_pit() or getattr(a,"_forward_read",None)):
        return None
    relic = spire.has_relic(a)
    if not relic and (not handoff.landed(a) or not young(a)
            or not 0 <= b.time-getattr(a,"_deep_time",-100) <= 8):
        return None
    stock = handoff.tickets(a)
    return stock[0] if stock else None


def target(a):
    from . import power_route as p, journey, spire
    pending = getattr(a,"_home_pending",None)
    if not pending or pending["asked"]:
        return None
    pending["asked"] = True
    if (pending["start"] != (position(a), a.blstats.time, a.blstats.depth)
            or not clear(a) or not p.tc_active(a) or not journey.can_use_route(a)
            or not home(a) or (pending["relic"] and not spire.has_relic(a))):
        return None
    pending["sent"] = True
    return "1"


def return_home(a, item):
    from . import power_route as p, spire
    a._home_attempt = True
    pending = {"start":(position(a),a.blstats.time,a.blstats.depth),
               "relic":spire.has_relic(a),"asked":False,"sent":False}
    a._home_pending = pending
    try:
        p._read_trigger(a,item,"Return to visited first floor")
    finally:
        a._home_pending = None
        b = a.blstats
        if (pending["sent"] and (b.dungeon_number,b.level_number,b.depth) == (0,1,1)
                and a.current_level().key() == (0,1) and "Oops..." not in (a.message or "")):
            a._home_arrived = True
            a._tele_route_done = True
            a.log("Observed return to the first floor")
    return True
