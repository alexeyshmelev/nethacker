"""One safe opportunity to attach candles before leaving the tower."""
import re
import nle.nethack as nh
from nle.nethack import actions as A
from . import spire, tele_route
from .item import Item


def plan(a, route):
    b = a.blstats
    from . import mission
    if (b.dungeon_number != 6 or a.current_level().key() != (6, b.level_number)
            or b.hitpoints < max(28, b.max_hitpoints//2) or a.get_visible_monsters()
            or a.in_pit() or a._hurt_recently(3) or not mission.can_use_route(a)
            or getattr(route,"candle_attempts",0) >= 3 or getattr(route,"candle_step",-1)==a.step_count):
        return None
    relic = next((i for i in a.inventory.items if spire.is_relic(i)), None)
    if relic is None or relic.status == Item.CURSED:
        return None
    # The game reports even a completely empty candelabrum explicitly.
    match = re.search("[(](no|[0-6]) candles? attached[)]",relic.text or "")
    if match is None:
        return None
    for i in a.inventory.items:
        if (i.category == nh.TOOL_CLASS and i.shop_status == Item.NOT_SHOP
                and i.status != Item.CURSED and not i.equipped
                and "lit" not in (i.text or "") and "partly used" not in (i.text or "")
                and ((i.comment == "SevenWax" and "candle" in (i.text or "").lower())
                     or (i.is_unambiguous() and i.object.name in ("wax candle","tallow candle")))):
            return ("attach",i)
    if getattr(route,"wax_wished",False) or getattr(a,"wish_text",None) or len(list(a.inventory.items))>=50:
        return None
    wand = tele_route.wishing_wand(a)
    if wand is None or wand.shop_status != Item.NOT_SHOP or tele_route._known_empty(a,wand):
        return None
    # Require positive observed charges. Never wrest the wand here.
    if not re.search("[(][0-9]+:[1-9][0-9]*[)]",wand.text or ""):
        return None
    return ("wish",wand)


def act(a, route, task):
    kind,item = task
    route.candle_step = int(a.step_count)
    route.candle_attempts = getattr(route,"candle_attempts",0)+1
    if kind == "wish":
        route.wax_wished = True
        previous = getattr(a,"wish_text",None)
        a.wish_text = "7 blessed wax candles named #SevenWax"
        try:
            a.zap(item,None)
        finally:
            a.wish_text = previous
    else:
        letter = a.inventory.items.get_letter(item)
        def answer():
            if "What do you want to use or apply?" not in (a.single_message or ""):
                return
            yield letter
            prompt = (a.single_message or "").lower()
            if "attach " in prompt and "candelabrum" in prompt:
                yield "y"
        with a.atom_operation():
            a.step(A.Command.APPLY,answer())
    a.inventory.items.update(force=True)
