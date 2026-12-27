"""Spend turns and reserves according to the danger of losing the next action."""
from .glyph import G, Hunger
from .item import Item
from .level import Level
from .strategy import Strategy
from .nhmodel.prayer import TROUBLE_STARVING
from . import passage_budget, power


def quiet(a, window=3):
    """No movement, optional recovery or item test if there is an immediate threat."""
    b = a.blstats
    if (b.prop_mask or b.carrying_capacity or b.hunger_state >= Hunger.HUNGRY
            or a.character.prop.polymorph or a._hurt_recently(window)
            or a.global_logic.dive.shot_recently() or a.get_visible_monsters()):
        return False
    level = a.current_level()
    p = int(b.y), int(b.x)
    return not (level.shop[p] or level.shop_interior[p] or p in level.altars
                or p in level.stair_destination or level.forbidden[p]
                or level.forbidden_until[p] > b.time or level.petrify_until[p] > b.time)


def can_rest(a):
    b = a.blstats
    return (not a.global_logic.dive.diving and b.dungeon_number == 0 and b.depth <= 6
            and b.experience_level <= 7 and b.armor_class >= 4 and not a.prayer_failed
            and quiet(a) and not a.in_pit() and a.current_level().objects[b.y, b.x] in G.FLOOR)


@Strategy.wrap
def recover(a):
    """Recover on a quiet square between contacts with a finite food and turn cost."""
    b = a.blstats
    if (b.hitpoints * 20 > 9 * b.max_hitpoints or b.time < getattr(a,"_next_recovery",0)
            or not can_rest(a)):
        yield False
        return
    yield True
    start, hp = int(b.time), int(b.hitpoints)
    square = a.current_level().key(), int(b.y), int(b.x)
    a._next_recovery = start + 140
    a.log("RELAY quiet recovery")
    for step in range(32):
        b = a.blstats
        if (b.time - start >= 32 or 5*b.hitpoints >= 3*b.max_hitpoints
                or (b.time - start >= 16 and b.hitpoints <= hp)
                or square != (a.current_level().key(), b.y, b.x)
                or not can_rest(a)):
            break
        a.search(1)
        if a.blstats.time <= b.time:
            break


def exposed_faint(a):
    from .nhmodel.prayer import AT_WEAP, mondata, monster_turn_damage
    from math import erfc, sqrt
    b = a.blstats
    if (b.hunger_state != Hunger.FAINTING or b.dungeon_number not in (0,Level.GNOMISH_MINES)
            or not 1 <= b.depth <= 12 or b.prop_mask or a.prayer_failed
            or a.character.prop.polymorph or not a._prayer_model_active()
            or not a._prayer_holds_ok() or not a.is_safe_to_pray(500)
            or (b.y,b.x) in a.current_level().altars):
        return False
    d = a.global_logic.dive
    threats = d._near_hostiles(5)
    if not threats or a.edible_carried_food():
        return False
    m = a.prayer_model
    if m.troubles()[0] != TROUBLE_STARVING:
        return False
    restore = m.p_answered(200)*m.p_fix(TROUBLE_STARVING)
    if restore < 0.87:
        return False
    estimate = a.uhunger_estimate()
    horizon = 10 if estimate is None else min(30,10+max(0,-int(estimate))//10)
    ward = (a.inventory.engraving_below_me or "").strip().lower()=="elbereth"
    under_fire = d.shot_recently()
    known_hurt = a._hurt_recently(4)
    average = variance = 0.0
    pressing = False
    for steps,y,x,mon,_ in threats:
        name = mon.mname
        if name not in mondata.MONS:
            continue
        dist = max(abs(int(y)-int(b.y)),abs(int(x)-int(b.x)))
        if dist>1 and not (dist<=int(steps)<=dist+2):
            continue
        armed = any(hit[0]==AT_WEAP for hit in mondata.MONS[name][-1])
        safe = ward and not (d._ignores_elbereth(mon) or d._lawful_minion(mon))
        if safe and not ((armed and under_fire) or known_hurt):
            continue
        mu,var,speed = monster_turn_damage(name,int(b.armor_class),int(b.depth),int(b.experience_level),helpless=True)
        attacks = max(0.0,horizon*speed-max(0,int(steps)-1))
        if not attacks or not mu:
            continue
        if safe:
            attacks *= 0.4
        average += attacks*mu
        variance += attacks*var
        pressing |= armed and (under_fire or (not safe and dist<=2))
    if not average:
        return False
    estimate_loss = 0.5*erfc((b.hitpoints-0.5-average)/sqrt(2*max(1.0,variance)))
    if not ward:
        estimate_loss = max(estimate_loss,m.death_probability(turns=horizon,helpless=True))
    # A missile hit is direct evidence of a hazard the melee table cannot model.
    if pressing and under_fire and b.armor_class>=3 and (not ward or known_hurt):
        estimate_loss = max(estimate_loss,0.40)
    return restore + estimate_loss > 1.18


def before_faint(a):
    """Estimate the first helpless interval while a command can still be given."""
    b = a.blstats
    if b.hunger_state == Hunger.FAINTING:
        return exposed_faint(a)
    if (b.hunger_state != Hunger.WEAK or b.dungeon_number not in (0,Level.GNOMISH_MINES)
            or a.prayer_failed or a.character.prop.polymorph or not a._prayer_model_active()
            or not a._prayer_holds_ok() or not a.is_safe_to_pray(500)):
        return False
    from . import journey
    left = a.uhunger_weak_estimate()
    if left is None or left > 12 or journey.meal_can_replace_guard(a) or (b.y,b.x) in a.current_level().altars:
        return False
    d = a.global_logic.dive
    threats = d._near_hostiles(3)
    if not threats:
        return False
    if ((a.inventory.engraving_below_me or "").lower() == "elbereth" and not d.shot_recently()
            and not a._hurt_recently(4)
            and all(not d._ignores_elbereth(m[3]) and not d._lawful_minion(m[3]) for m in threats)):
        return False
    model = a.prayer_model
    if model.troubles()[0] != TROUBLE_STARVING:
        return False
    restore = model.p_answered(200) * model.p_fix(TROUBLE_STARVING)
    if restore < 0.84:
        return False
    loss = model.death_probability(turns=10, helpless=True)
    return restore + loss > 1.17


def emergency_dose(a, choices):
    """Only rank immediately accessible doses when defending against a burst."""
    if a.blstats.carrying_capacity >= 4 or not choices:
        return None
    if not (a._hurt_recently(3) or a.global_logic.dive._near_hostiles(2)):
        return choices[0]
    carried = {id(i) for i in a.inventory.items}
    ready = [i for i in choices if id(i) in carried and i.shop_status == Item.NOT_SHOP]
    if not ready:
        return choices[0]
    rank = {"healing":1, "extra healing":2, "full healing":3}
    return max(ready, key=lambda i:(i.status != Item.CURSED, rank[i.object.name]))


def collect_boots(d, below):
    """One free pair directly underfoot without discarding ammunition, food or tools."""
    a = d.agent
    if (not below or len(below) != 1 or not power.is_passage_boots(below[0])
            or below[0].status == Item.CURSED or below[0].shop_status != Item.NOT_SHOP
            or below[0].count != 1 or a.inventory.dropped_here(below[0])):
        return None
    carried = list(a.inventory.items)
    if len(carried) >= 50 or any(power.is_passage_boots(i) for i in carried):
        return None
    room = min(590, a.character.carrying_capacity - 10) - sum(i.weight() for i in carried)
    return below[0] if room >= below[0].weight() and quiet(a) else None


def retry_wand(passage):
    """Only a refused LOOK before a wand was used earns a second square."""
    from . import castle_power
    from .castle_logic import WEST_COURTYARD, MOAT_EDGE, to_map
    t = passage._tries
    refused = t.get("unread_wands")
    if not refused:
        return False
    a = passage.agent
    b = a.blstats
    if (b.dungeon_number != 0 or a.current_level().key() != passage.castle_key
            or b.depth < 25 or not quiet(a) or not a.can_engrave() or passage._floating()
            or b.hitpoints * 2 < b.max_hitpoints or a.inventory.engraving_below_me):
        return False
    def allowed(square):
        point = to_map(*square)
        return ((point[0] < 0 or point in WEST_COURTYARD) and point not in MOAT_EDGE
                and not passage._wet_around(*point))
    here = int(b.y),int(b.x)
    if not allowed(here):
        return False
    for wand in castle_power._untested_wands(a):
        glyph = wand.glyphs[0]
        if (glyph not in refused or wand.status == Item.CURSED or wand.shop_status != Item.NOT_SHOP
                or power._empty(a,wand) or not any(o.name in ("cold","wishing","polymorph") for o in wand.objs)):
            continue
        level = a.current_level()
        if here != refused[glyph] and not a.in_pit() and level.objects[here] in passage_budget.DRY:
            del refused[glyph]
            passage._log("RELAY rechecking unused wand on bare ground")
            castle_power._engrave_test(passage,wand)
            return True
        if t.get("wand_steps",0) >= 6:
            return False
        for dy,dx in passage_budget.CARDINAL:
            square = here[0]+dy,here[1]+dx
            if (square != refused[glyph] and passage_budget.dry(level,a,square,here)
                    and allowed(square) and not level.item_count[square]):
                t["wand_steps"] = t.get("wand_steps",0) + 1
                a.direction(*square)
                return True
    return False
