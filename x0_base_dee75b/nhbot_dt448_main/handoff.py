# Record the exact controlled request and verify its actual outcome on both read paths.
import re
from contextlib import contextmanager


def landed(a):
    b = a.blstats
    return (b.dungeon_number == 1 and getattr(a, "_deep_arrival", None)
            == (int(b.level_number), int(b.depth)))


def location(a):
    b = a.blstats
    return int(b.time), int(b.level_number), int(b.depth)


def active(a):
    from . import power_route
    p = a.character.prop
    return (a.blstats.dungeon_number == 1 and not (p.confusion or p.stun or p.blind or p.hallu)
            and a.current_level().key() == (1, a.blstats.level_number) and power_route.tc_active(a))


def answer(a, value):
    pending = getattr(a, "_forward_read", None)
    if pending is None:
        return
    pending["requested"] = value == "50" and pending["start"] == location(a) and active(a)


def identity(a, i):
    return a.inventory.items.get_letter(i), tuple(int(g) for g in i.glyphs)


def matching(a, key):
    from . import power_route
    return next((i for i in power_route.tele_scrolls(a) if identity(a, i) == key), None)


def keep_continuity(a):
    # A missing, enlarged, moved or contradicted stack must lose its provenance.
    from . import power_route
    from .item import Item
    key, quantity = a._deep_stack
    item = matching(a, key)
    if (item is None or item.shop_status != Item.NOT_SHOP or not 1 <= item.count <= quantity
            or (power_route.buc_known(item) and not power_route.known_cursed(item))):
        a._deep_stack = None
    else:
        a._deep_stack = key, int(item.count)


@contextmanager
def observe(a, item):
    b = a.blstats
    if (b.dungeon_number != 1 or b.depth >= 50 or landed(a)
            or not 25 <= b.depth-b.level_number <= 29 or not active(a)):
        yield
        return
    start = location(a)
    key, count = identity(a, item), int(item.count)
    pending = {"start": start, "requested": False}
    a._forward_read = pending
    try:
        yield
    finally:
        a._forward_read = None
        now = a.blstats
        if (pending["requested"] and now.dungeon_number == 1
                and a.current_level().key() == (1, now.level_number)
                and start[2] < now.depth and 44 <= now.depth <= 50
                and now.depth-now.level_number == start[2]-start[1]
                and "Oops..." not in (a.message or "")):
            a._deep_arrival = (int(now.level_number), int(now.depth))
            a._deep_time = int(now.time)
            a._tele_route_gehennom = a._tele_route_done = True
            a._deep_stack = None
            # An unconfused level prompt and an observed one-scroll decrement prove this stack.
            if count > 1 and key[1]:
                left = matching(a, key)
                if left is not None and left.count == count-1:
                    a._deep_stack = key, count-1
                    keep_continuity(a)
            a.log(f"Controlled Gehennom landing at depth {now.depth}")


def tickets(a):
    from . import power_route, mission
    proof = getattr(a, "_deep_stack", None)
    return [i for i in power_route.tele_scrolls(a)
            if mission.readable(a, i) and
            (power_route.known_cursed(i) or (proof and proof == (identity(a, i), int(i.count))))]


def plan(a):
    from . import tower_survey, tele_route, power_route
    from .item import Item
    if a.blstats.experience_level < 10:
        from . import recoil29
        return recoil29.plan(a)
    if 10 <= a.blstats.experience_level < 14 and landed(a):
        from . import recoil29
        d = a.global_logic.dive
        if (d.diving and not getattr(d,"visited_quest",False)
                and getattr(d,"_bell_route",None) is None and not hasattr(a,"_recoil_used")):
            # The existing return controller requires an actual deep landing,
            # a single witnessed ticket or a verified positive wand charge,
            # and validates the transition before resuming Quest preparation.
            action = recoil29.plan(a)
            if action is not None:
                return action
    if not landed(a) or tower_survey.site(a) is None:
        return None
    stock = tickets(a)
    if sum(int(i.count) for i in stock) >= 2:
        return "survey", stock[0]
    if (getattr(a, "_deep_resupply", False) or getattr(a, "wish_text", None)
            or getattr(a, "_wish_pending", None) or len(list(a.inventory.items)) >= 50
            or any(i.shop_status == Item.UNPAID for i in a.inventory.items)):
        return None
    wand = tele_route.wishing_wand(a)
    if (wand is None or wand.shop_status != Item.NOT_SHOP or wand.status == Item.CURSED
            or wand.comment == "EMPT" or power_route.known_cursed(wand) or tele_route._known_empty(a, wand)
            or not re.search("[(][0-9]+:[1-9][0-9]*[)]$", wand.text or "")):
        return None
    return "supply", wand


def act(a):
    from . import power_route, tele_route, tower_survey
    action = plan(a)
    if action is None:
        return False
    kind, item = action
    if kind == "recoil":
        from . import recoil29
        return recoil29.read(a, item)
    if kind == "survey":
        route = tower_survey.ready(a, item)
        if route is None:
            return False
        try:
            power_route._read_trigger(a, item, "Tower survey after controlled arrival")
        finally:
            route.armed = False
        return True

    # Exactly one verified charged zap. The ordinary route may never wrest for this detour.
    prior = {identity(a, i): int(i.count) for i in power_route.tele_scrolls(a)}
    old = getattr(a, "wish_text", None)
    a._deep_resupply = True
    a._deep_fresh_letter = None
    a._deep_wishing = True
    a.wish_text = tele_route.WISH_TELE_SCROLLS
    try:
        a.zap(item, None)
        a.inventory.items.update(force=True)
    finally:
        a.wish_text = old
        a._deep_wishing = False
        # The receipt is set only by power.learn_wished after the real appearance check.
        letter = a._deep_fresh_letter
        fresh = tele_route.tele_scrolls(a) if letter is not None else None
        if fresh is not None and fresh.is_unambiguous() and fresh.object == power_route.TELE_SCROLL:
            key = identity(a, fresh)
            glyph = getattr(a, "_route_glyphs", {}).get(letter)
            delta = int(fresh.count) - prior.get(key, 0)
            if key[0] == letter and glyph in key[1] and delta in (1, 2):
                a._deep_stack = key, int(fresh.count)
                keep_continuity(a)
    return True
