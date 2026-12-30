"""Late mission dispatch for the public-observation controller."""
import nle.nethack as nh
from . import homeward, invocation, quest_bell, spire, tower_eggs
from .item import Item, flatten_items


def can_use_route(a):
    return not any(i.shop_status == Item.UNPAID or "amulet of yendor" in (i.text or "").lower()
                   for i in flatten_items(a.inventory.items))


def readable(a, scroll):
    from . import power_route
    p = a.character.prop
    return (not (p.blind or p.hallu or p.stun or p.confusion or p.polymorph)
            and a.blstats.carrying_capacity < 3 and scroll.shop_status == Item.NOT_SHOP
            and (not power_route.buc_known(scroll) or power_route.known_cursed(scroll))
            and bool(a.inventory.items.get_letter(scroll)) and can_use_route(a))


def keep(a, items, add):
    # Keep one copy of each invocation object. Never identify an Amulet by text alone.
    stock = a.blstats.dungeon_number == 6 or hasattr(a, "_spire")
    for item in items:
        if item.shop_status != Item.NOT_SHOP:
            continue
        if (item.category in (nh.TOOL_CLASS, nh.SPBOOK_CLASS)
                and invocation.known_name(item) in invocation.ARTIFACTS):
            add(item, count=1)
        elif item.category == nh.AMULET_CLASS and homeward.named(item.text):
            add(item, count=1)
        elif stock and tower_eggs.egg(item):
            add(item)
        elif stock and invocation.fuel(item):
            add(item, count=7)


def observe(dive, prev):
    a = dive.agent
    b = a.blstats
    dnum = int(b.dungeon_number)
    ritual = getattr(a.global_logic, "invocation", None)
    if ritual is not None:
        if dnum == 1 and b.depth >= 40:
            ritual.observe()
        elif ritual.rung is not None:
            ritual.rung = ritual.read = None
    if hasattr(a, "_shrine12"):
        a._shrine12.observe(dive, prev)
    if getattr(a, "_deep_stack", None):
        from . import handoff
        handoff.keep_continuity(a)
    if (dnum == 6 and 1 <= b.level_number <= 3 and hasattr(a, "_tower_search")
            and a.current_level().key() == (6, b.level_number)):
        a._tower_search.entered = a._tower_search.closed = True
    if (dnum == 3 and b.experience_level >= 14) or hasattr(dive, "_bell_route"):
        if dnum == 3 or (prev is not None and prev[0][0] == 3):
            quest_bell.observe(dive, prev)
    if dnum == 1 and (hasattr(a, "_book_route") or
                      (b.level_number >= 8 and quest_bell.carrying(a) and spire.has_relic(a))):
        from . import tome
        if not hasattr(a, "_book_route"):
            a._book_route = tome.Route()
        a._book_route.observe(dive, prev)


def site(dive):
    """Consider Quest training only at the actual announced portal floor."""
    b = dive.agent.blstats
    if b.dungeon_number or b.experience_level < 12 or dive.agent.current_level().key() != dive.portal_level:
        return False
    if b.experience_level >= 14:
        return quest_bell.step(dive)
    from . import quest_gain
    return quest_gain._gain_for_quest(dive)


def step(dive):
    a = dive.agent
    b = a.blstats
    if b.dungeon_number == 6 and 1 <= b.level_number <= 3:
        return spire.act(dive)
    if b.dungeon_number != 1:
        return False
    if hasattr(a, "_shrine12") and a._shrine12.step(dive):
        return True
    if hasattr(a, "_book_route") and a._book_route.step(dive):
        return True
    survey = getattr(a, "_tower_search", None)
    if (survey is None and 9 <= b.level_number <= 13 and quest_bell.carrying(a)
            and not spire.has_relic(a) and not hasattr(a, "_spire") and can_use_route(a)):
        # A normal stair descent with the Bell can also find the branch.
        # The observed stair pair is physical evidence, not a phase receipt.
        from .tower_survey import Survey
        if Survey.safe(dive) and len(a.current_level().get_stairs(up=True)) >= 2:
            survey = a._tower_search = Survey(b, int(b.depth))
            survey.requested = survey.landed = True
    if survey is not None and survey.step(dive):
        return True
    return False


def defer_jump(a):
    """Protect an actual late-game route from an outbound level teleport."""
    b = a.blstats
    if b.dungeon_number == 6 and hasattr(a, "_spire"):
        return True
    if b.dungeon_number != 1:
        return False
    if hasattr(a, "_shrine12") or hasattr(a, "_book_route"):
        return True
    if hasattr(a, "_tower_search"):
        from .tower_survey import holding
        if holding(a):
            return True
    return False
