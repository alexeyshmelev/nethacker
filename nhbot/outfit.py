"""Allocate the same limited pack space and safe turns to food, a pick, armor and the next crossing."""
from . import objects as O, phase_plan, passage_budget, power, power_route, readiness, journey
from .character import Character
from .glyph import G, Hunger
from .item import Item
from .level import Level

SLOTS = {O.ARM_SUIT:"suit", O.ARM_HELM:"helm", O.ARM_BOOTS:"boots", O.ARM_CLOAK:"cloak"}
BONUS = {"speed boots":6, "water walking boots":5, "cloak of magic resistance":6,
         "cloak of displacement":4, "elven cloak":2, "robe":2}
MEALS = ("food ration","cram ration","lembas wafer","K-ration","C-ration","lump of royal jelly")


def meal(items):
    """Keep one reliable meal ahead of spare missiles, without changing weapon or tool priority."""
    return max((i for i in items if i.is_food() and i.is_unambiguous()
                and i.status != Item.CURSED and i.shop_status == Item.NOT_SHOP
                and i.object.name in MEALS),
               key=lambda i:(i.nutrition_per_weight(), i.equipped), default=None)


def extra_space(a, tool):
    """Leave slack for one lost strength point and for the tool if still needed."""
    cap = min(600, int(a.character.carrying_capacity))
    return cap - 25 - (0 if tool else 120) - a.inventory.items.total_weight


def score(a, i, passage):
    if (not i.is_armor() or i.equipped or not i.is_unambiguous() or i.shop_status != Item.NOT_SHOP
            or i.status not in (Item.UNCURSED,Item.BLESSED) or power_route.known_cursed(i)
            or power.never_wear(i) or i.count != 1):
        return 0
    slot = i.object.sub
    inv = a.inventory.items
    if (slot not in SLOTS or getattr(inv,SLOTS[slot]) is not None
            or a.blstats.time < getattr(a,"_wear_blocked_until",{}).get(slot,0)):
        return 0
    name = i.object.name
    mundane = name in ("iron shoes","high boots","dwarvish iron helm","dwarvish mithril-coat",
                        "elven mithril-coat","leather armor","studded leather armor","elven cloak")
    if not mundane and name not in BONUS:
        return 0
    # Hidden BUC on ordinary shoes is an explicit risk. Do not lock out a possible crossing pair.
    if not power_route.buc_known(i):
        if not mundane or a.blstats.armor_class < 4:
            return 0
        if slot == O.ARM_BOOTS and (any(power.is_passage_boots(it) for it in inv)
                                    or (not passage and a.blstats.armor_class < 6)):
            return 0
    if slot == O.ARM_SUIT and (inv.cloak is not None or a.character.role == Character.MONK):
        return 0
    if slot == O.ARM_CLOAK and inv.suit is None and name == "elven cloak":
        return 0
    if a.character.role in (Character.HEALER, Character.WIZARD, Character.PRIEST):
        if O.IRON <= i.object.metal <= O.MITHRIL:
            if slot == O.ARM_SUIT:
                return 0
            # Keep one metal accessory at most while healing or force bolt matters.
            worn = (inv.helm,inv.boots,inv.gloves,inv.suit)
            if any(j is not None and any(O.IRON <= obj.metal <= O.MITHRIL for obj in j.objs) for j in worn):
                return 0
    gain = -i.get_ac()
    return (gain + BONUS.get(name,0)) if gain >= 2 or (name in BONUS and gain >= 0) else 0


def choose(d):
    a = d.agent
    b = a.blstats
    if (not d.diving or d.rescue or b.dungeon_number not in (0,Level.GNOMISH_MINES)
            or not 1 <= b.depth <= 18 or b.experience_level < 4
            or b.time < getattr(d,"_fit_after",0) or getattr(d,"_fit_count",0) >= 5
            or b.hitpoints < 22 or 4*b.hitpoints < 3*b.max_hitpoints or b.hunger_state >= Hunger.HUNGRY
            or b.prop_mask or b.carrying_capacity or a.prayer_failed or d.levitating()
            or d._in_own_pit() or a.in_pit() or a.hands_welded() or a.character.prop.polymorph):
        return None
    pos = int(b.y),int(b.x)
    lv = a.current_level()
    if (lv.objects[pos] not in passage_budget.DRY or a.glyphs[pos] in G.TRAPS
            or getattr(a,"_beartrap_at",None) == (*lv.key(),*pos)
            or not readiness.quiet(a,6) or not journey.can_use_route(a)):
        return None
    inv = a.inventory.items
    carried = list(inv)
    tool = d.digging_tool() is not None
    available = extra_space(a, tool)
    # Only dress once the pick is secure. Otherwise keep the native tool search ahead of optional gear.
    if not tool:
        return None
    esc,passage = phase_plan.supplies(a)
    floor = list(a.inventory.items_below_me or ())
    if len(carried) >= 50 or len(floor) > 10 or getattr(d,"_salvaged",0) >= 2:
        floor = []
    floor = [i for i in floor if i.shop_status==Item.NOT_SHOP and i.count==1
             and not a.inventory.dropped_here(i) and (i.is_food() or i.is_armor())
             and i.weight()<=available]
    fitting_only = b.depth < 10 and a.character.role != Character.HEALER
    if not fitting_only and not journey.reserves(a):
        food = meal(floor)
        if food is not None:
            return ("take", food)
    for pool, action in ((carried,"wear"),(floor,"take")):
        options = [(score(a,i,passage),i) for i in pool if i.is_armor() and not i.equipped]
        options = [(v,i) for v,i in options if v > 0 and
                   (not fitting_only or (-i.get_ac() >= 2 and power_route.buc_known(i)))]
        if options:
            v,i = max(options, key=lambda x:(x[0],-x[1].weight()))
            if action=="wear" or v>=3 or (b.armor_class>=5 and not esc):
                return (action,i)
    return None


def act(d):
    plan = choose(d)
    if plan is None:
        return False
    kind,item = plan
    a = d.agent
    now = int(a.blstats.time)
    d._fit_count = getattr(d,"_fit_count",0)+1
    d._fit_after = now+60
    obj = item.object
    if kind=="take":
        d._salvaged = getattr(d,"_salvaged",0)+1
        a.inventory.pickup(item,1)
    else:
        a.inventory.wear(item,smart=False)
    a.inventory.items.update(force=True)
    observed = any(i.is_unambiguous() and i.object==obj and (kind=="take" or i.equipped)
                   for i in a.inventory.items)
    if observed and a.blstats.time>now:
        d._fit_after = int(a.blstats.time)
        a.log(f"OUTFIT {kind} {obj.name} AC {a.blstats.armor_class}")
    else:
        a.log(f"OUTFIT unconfirmed {kind} {obj.name}")
    return True
