# The wand chest has a scare scroll on top. Detect objects maps a pile
# by its top item and then paints inventory objects over it. Absence is
# uninformative. Always use the normal underfoot inventory for retrieval.
import nle.nethack as nh
from .item import Item
from .glyph import Hunger
from .castle_logic import map_char, to_bot
from .castle_treasury import TOWERS, SEARCH

CHEST = nh.GLYPH_OBJ_OFF + next(i for i in range(nh.NUM_OBJECTS)
                                if nh.objdescr.from_idx(i).oc_name == "chest")


def sites(obs):
    found = set()
    for p in TOWERS:
        cell = to_bot(*p)
        g = int(obs["glyphs"][cell])
        if g == CHEST or (nh.glyph_is_normal_object(g)
                and ord(nh.objclass(nh.glyph_to_obj(g)).oc_class) == nh.SCROLL_CLASS
                and int(obs["specials"][cell]) & nh.MG_OBJPILE):
            found.add(p)
    return found


def observe(a, obs):
    # This runs before an iterator can dismiss getpos. No direction or
    # inventory action may be sent from an observation callback.
    try:
        castle = a.global_logic.dive.castle
        b = a.blstats
        key = (int(b.dungeon_number),int(b.level_number))
        # Same BLStats layout as agent.py. During getpos a.blstats
        # can refer to an older frame, so check the live counters too.
        live = obs["blstats"]
        if (key != castle.castle_key or key[0] != 0 or not 25 <= b.depth <= 29
                or tuple(live[23:25]) != key or int(live[25]) or b.prop_mask
                or a.character.prop.hallu or a.character.prop.blind):
            return
        seen = sites(obs)
        if seen:
            if getattr(castle,"_survey_key",None) != key:
                castle._survey_key = key
                castle._survey_sites = set()
            castle._survey_sites.update(seen)
    except (AttributeError, IndexError, KeyError, TypeError, ValueError):
        return


def targets(castle):
    if castle.castle_key is None or getattr(castle,"_survey_key",None) != castle.castle_key:
        return SEARCH
    hits = castle._survey_sites
    return tuple(hits) if len(hits) == 1 else SEARCH


def detector(i):
    if (i.category != nh.POTION_CLASS or not i.is_unambiguous()
            or i.object.name != "object detection" or i.shop_status != Item.NOT_SHOP
            or i.equipped or i.at_ready or len(i.glyphs) != 1
            or i.status not in (Item.BLESSED, Item.UNCURSED) or i.count < 1):
        return False
    label = "blessed" if i.status == Item.BLESSED else "uncursed"
    start = ("a" if label == "blessed" else "an") if i.count == 1 else str(i.count)
    word = "potion" if i.count == 1 else "potions"
    if i.text != f"{start} {label} {word} of object detection":
        return False
    g = int(i.glyphs[0])
    if not nh.glyph_is_normal_object(g):
        return False
    appearance = nh.objdescr.from_idx(nh.glyph_to_obj(g)).oc_descr
    return bool(appearance) and appearance not in ("milky","smoky")


def survey(castle,state):
    a = castle.agent
    observe(a,a.last_observation)
    if state.actions != 1 or getattr(castle,"_survey_sites",None):
        return False
    b = a.blstats
    if (b.prop_mask or b.carrying_capacity or b.hunger_state >= Hunger.HUNGRY
            or b.hitpoints < 30 or b.hitpoints*10 < 7*b.max_hitpoints
            or a.no_free_hand() or a.get_visible_monsters() or a.in_pit()
            or a._hurt_recently(4) or a.global_logic.dive.shot_recently()
            or map_char(*castle._pos()) not in ("."," ","-","|")):
        return False
    potion = next((i for i in a.inventory.items if detector(i)),None)
    if potion is None:
        return False
    # ValleyWalker._quaff uses self.agent only and closes the detection
    # browser with ESC. The survey captures each frame before that ESC.
    from .valley_walk import ValleyWalker
    a._treasury_probe = True
    try:
        ValleyWalker._quaff(castle,potion)
    finally:
        a._treasury_probe = False
    known = sorted(getattr(castle,"_survey_sites",()))
    a.log(f"CASTLE survey sites {known}")
    return True


def safe_entry(castle,path):
    if path[-1] in SEARCH:
        return True
    # Never expand blind search. West is an opportunity only after
    # crossing, with a dry short route, no observed blockers or sharks.
    a = castle.agent
    b = a.blstats
    if (len(path) > 15 or b.prop_mask or b.hitpoints < 30
            or b.hitpoints*10 < 7*b.max_hitpoints or a._hurt_recently(4)):
        return False
    for x,y in path[1:]:
        if (map_char(x,y) == "}" or castle._monster_at(x,y)
                or max(abs(x-5),min(abs(y),abs(y-16))) <= 1):
            return False
    return True
