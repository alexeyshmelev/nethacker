# The fixed Medusa-4 map has exactly one channel with three exits to the hut
# and only one back to the wet islet. Coordinates below are screen (row, column).
# No action ever goes to a tile on the strength of the template alone.
import nle.nethack as nh
from .glyph import Hunger
from .item import Item, flatten_items
from . import passage_budget, power

BANK = (7, 70)
CHANNEL = (6, 71)
LANDINGS = ((5, 71), (5, 72), (6, 72))
NECK = ((5, 72), (4, 72), (3, 72))
DRY_GOAL = (3, 71)
MAX_WALKS = 4
MAX_WET = 2


def protect(a):
    if getattr(a, "_wish_pending", None) or getattr(a, "wish_text", None):
        return True
    for i in flatten_items(a.inventory.items):
        if i.shop_status != Item.NOT_SHOP or "amulet of yendor" in (i.text or "").lower():
            return True
        if not i.is_unambiguous():
            continue
        name = i.object.name
        if i.category == nh.WAND_CLASS and name in ("digging", "wishing", "cold") and not power._empty(a,i):
            return True
        if i.category == nh.SCROLL_CLASS and name in ("teleportation", "charging", "genocide", "scare monster", "taming", "remove curse"):
            return True
        if i.category == nh.POTION_CLASS and name in ("levitation", "healing", "extra healing", "full healing", "gain level"):
            return True
        if name in ("levitation", "water walking boots", "levitation boots", "magical breathing", "amulet of magical breathing"):
            return True
    c = a.character
    for name, cost in (("dig",25), ("levitation",20), ("jumping",5), ("cone of cold",20)):
        if (getattr(c,"known_spells",{}).get(name) and a.blstats.energy >= cost
                and getattr(c,"spell_fail_chance",{}).get(name,1) <= 0.25):
            return True
    return False


def plan(d, tool, wand, wet):
    a = d.agent
    b = a.blstats
    if (tool is None or wand is not None or not d.diving or b.dungeon_number != 0
            or b.depth < 21 or not d.on_medusa_level() or wet is None or wet < 2
            or d._medusa_hops >= MAX_WET or getattr(d,"_channel_walks",0) > MAX_WALKS
            or b.prop_mask or b.carrying_capacity or b.hunger_state >= Hunger.HUNGRY
            or b.hitpoints < 36 or b.hitpoints*4 < 3*b.max_hitpoints
            or b.time < d._dig_walk_blocked_until or d._medusa_variant_name() != "medusa-4"):
        return None
    pos = int(b.y), int(b.x)
    # Approach only from the actual west islet of the eastern archipelago.
    if pos in LANDINGS or not (5 <= pos[0] <= 9 and 62 <= pos[1] <= 75):
        return None
    p = a.character.prop
    lv = a.current_level()
    if (lv.key() != (0,b.level_number) or d._in_own_pit() or a.in_pit() or d.levitating()
            or p.polymorph or p.blind or p.hallu or p.stun or p.confusion
            or a.inventory.items.total_weight > 1000 or a.no_free_hand()
            or d.shot_recently() or a._hurt_recently(4) or d._mino_alert()
            or d._deep_on_scare() or d._cold_item() is not None or d._dig_wand() is not None
            or d._lift is not None or d._lift_ring() is not None or protect(a)
            or lv.shop[pos] or lv.shop_interior[pos] or pos in lv.altars):
        return None
    threats = a.get_visible_monsters()
    avoid = d._eel_reach()

    def threatened(q):
        return q in avoid or any(max(abs(int(y)-q[0]),abs(int(x)-q[1])) <= 2
                                 for _,y,x,_,_ in threats)

    def clear(q):
        if threatened(q) or (lv.key(),q) in d._bad_dig_spots:
            return False
        return q == pos or passage_budget.dry(lv,a,q,None)

    if threatened(pos) or threatened(CHANNEL) or not clear(BANK) or BANK in lv.stair_destination:
        return None
    if pos == BANK and (lv.objects[pos] not in passage_budget.DRY and lv.objects[pos] != -1):
        return None
    if (a.glyphs[CHANNEL] not in passage_budget.WATER or lv.objects[CHANNEL] not in passage_budget.WATER
            or a.monster_tracker.monster_mask[CHANNEL] or a.monster_tracker.peaceful_monster_mask[CHANNEL]
            or lv.forbidden[CHANNEL] or lv.forbidden_until[CHANNEL] > b.time):
        return None
    # Freshly visible floor only for all three exits. The short approach to the
    # hut must still agree with its fixed layout wherever already observed.
    if not all(clear(q) for q in LANDINGS):
        return None
    for q in NECK + (DRY_GOAL,):
        if lv.objects[q] != -1 and not clear(q):
            return None
        if d._map_char(*q) != "." or (lv.key(),q) in d._bad_dig_spots:
            return None
    if d._wet_neighbours(*DRY_GOAL) != 0:
        return None
    if pos == BANK:
        return "channel", ("hop", CHANNEL)

    # Traverse only current, observed, empty floor in the same island. Only
    # the first step is returned. Recheck all threats, status and exits next turn.
    budget = MAX_WALKS - getattr(d,"_channel_walks",0)
    todo, seen = [(pos,None,0)], {pos}
    dis = a.bfs()
    for (y,x), first, dist in todo:
        if dist >= budget:
            continue
        for dy in (-1,0,1):
            for dx in (-1,0,1):
                q = y+dy,x+dx
                if q in seen or not clear(q) or dis[q] < 0:
                    continue
                if first is None and dis[q] != 1:
                    continue
                step = first or q
                if q == BANK:
                    return "channel", ("walk",step)
                seen.add(q)
                todo.append((q, step, dist+1))
    return None


def act(d, choice):
    # Counters are committed before movement so a strategy switch still costs
    # this attempt. The original hop increments the shared wet counter itself.
    kind,q = choice
    a = d.agent
    d._channel_started = True
    if kind == "hop":
        a.log("MEDUSA channel to the dry hut")
        d._medusa_hop(choice)
        return
    d._channel_walks = getattr(d,"_channel_walks",0)+1
    d._escape_act(("step",q))
