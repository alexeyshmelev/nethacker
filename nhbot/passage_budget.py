"""A shared movement, combat and inventory policy for the main engine.

Functions used by strategy predicates are observational. Actions, retry budgets and
cooldowns are committed only by the strategy which actually takes a turn.
"""
import math
import nle.nethack as nh
from .glyph import G, Hunger, SS
from .item import Item, flatten_items
from .level import Level
from .nhmodel.prayer import monster_turn_damage

DRY = frozenset((SS.S_room, SS.S_darkroom, SS.S_corr, SS.S_litcorr))
WATER = frozenset((SS.S_pool, SS.S_water))
CARDINAL = ((0,1), (0,-1), (-1,0), (1,0))


def damage(dive, window=4):
    b = dive.agent.blstats
    now, hp = int(b.time), int(b.hitpoints)
    prev = [int(h) for t,h in dive._hp_history if now-window <= t <= now]
    return max([hp]+prev)-hp


def pressure(dive):
    """Two-turn exposure, accounting for approach cost and speed. No species overrides."""
    a = dive.agent
    b = a.blstats
    hp = int(b.hitpoints)
    if (b.depth>9 or b.dungeon_number not in (0,Level.GNOMISH_MINES)
            or b.experience_level>8 or hp>48 or 4*hp>3*b.max_hitpoints
            or b.prop_mask or b.carrying_capacity or b.hunger_state>=Hunger.WEAK
            or a.character.prop.polymorph or not a._hurt_recently(4)
            or b.time-getattr(dive,"_hurt_on_elbereth",-100)<=4 or dive.shot_recently()):
        return False
    near = dive._near_hostiles(2)
    if not near:
        return False
    level = a.current_level()
    pos = (b.y,b.x)
    if level.shop[pos] or level.shop_interior[pos] or pos in level.altars or a.in_pit():
        return False
    mean = variance = 0.0
    for _,y,x,mon,glyph in near:
        if (glyph not in G.MONS or glyph in G.PETS or a.glyphs[y,x]!=glyph
                or a.monster_tracker.peaceful_monster_mask[y,x]
                or dive._ignores_elbereth(mon) or dive._lawful_minion(mon)):
            return False
        m,v,speed = monster_turn_damage(mon.mname,int(b.armor_class),int(b.depth),int(b.experience_level))
        turns = max(0.0,2*speed-max(abs(int(y)-b.y),abs(int(x)-b.x))+1)
        mean += m*turns
        variance += v*turns + m*m*(turns%1)*(1-turns%1)
    # A cautious exposure threshold, not a calibrated probability of dying.
    return mean+1.35*math.sqrt(variance)>=hp and (len(near)>1 or damage(dive)>=3)


def readable(a,scroll):
    from . import power_route as route
    prop=a.character.prop
    if (prop.blind or prop.hallu or prop.stun or prop.confusion or prop.polymorph
            or a.blstats.carrying_capacity>=3 or scroll.shop_status!=Item.NOT_SHOP
            or (route.buc_known(scroll) and not route.known_cursed(scroll))
            or not a.inventory.items.get_letter(scroll)):
        return False
    return not any(i.shop_status==Item.UNPAID or "amulet of yendor" in (i.text or "").lower()
                   for i in flatten_items(a.inventory.items))


def prepare_jump(a):
    """A usable jump can outrank a second wish if stockpiling has become impossible."""
    from . import power_route as route, tele_route as tele
    b = a.blstats
    prop = a.character.prop
    if (b.dungeon_number!=0 or b.depth<20 or b.prop_mask or b.carrying_capacity>=3
            or prop.stun or prop.confusion or prop.blind or prop.hallu or prop.polymorph
            or not route._jump_dungeon_ok(a) or not route.tc_active(a)):
        return None
    scrolls = route.cursed_tele_scrolls(a)
    if not scrolls or not readable(a,scrolls[0]):
        return None
    first = scrolls[0]
    if getattr(a,"_tele_zaps",0)>=tele.MAX_WREST_ZAPS:
        return first
    close = route._hostiles_within(a,3)
    if not close:
        return None
    danger = b.hitpoints*2<=b.max_hitpoints or a._hurt_recently(3)
    return first if danger or len(close)>1 else None


def dry(level, a, pos, center):
    y,x=pos
    if not (0<=y<level.objects.shape[0] and 0<=x<level.objects.shape[1]):
        return False
    if (pos==center or level.objects[pos] not in DRY or not level.walkable[pos]
            or level.shop[pos] or level.shop_interior[pos] or level.forbidden[pos]
            or level.forbidden_until[pos]>a.blstats.time or level.petrify_until[pos]>a.blstats.time
            or pos in level.stair_destination or a.glyphs[pos] in WATER):
        return False
    if pos==(a.blstats.y,a.blstats.x):
        return True
    return (a.glyphs[pos] in DRY and not a.monster_tracker.monster_mask[pos]
            and not a.monster_tracker.peaceful_monster_mask[pos])


def landing(dive,pos):
    """Count escape squares with another safe step after the dig square floods."""
    a = dive.agent
    level = a.current_level()
    y,x = pos
    connected = exits = 0
    for dy,dx in CARDINAL:
        p = y+dy,x+dx
        if not dry(level,a,p,pos):
            continue
        exits += 1
        connected += int(any(dry(level,a,(p[0]+oy,p[1]+ox),pos) for oy,ox in CARDINAL))
    return connected,exits


def shore(dive):
    """Prefer an inward step or preserve a second escape square before digging."""
    a = dive.agent
    b = a.blstats
    if (b.dungeon_number!=0 or b.depth<20 or not dive.on_medusa_level() or b.prop_mask
            or b.carrying_capacity or b.hunger_state>=Hunger.WEAK or a.character.prop.polymorph
            or a.in_pit() or dive.levitating() or dive.shot_recently()
            or a._hurt_recently(3) or dive._near_hostiles(3)
            or b.time<dive._dig_walk_blocked_until):
        return None
    here = int(b.y),int(b.x)
    wet = dive._wet_neighbours(*here)
    level = a.current_level()
    if not wet or level.objects[here] not in DRY or not dive._diggable_spot(*here,max_wet=8):
        return None
    if dive._cold_item() is not None:
        return None
    prev = getattr(dive,"_shore_step",None)
    floor_wet = dive._dig_max_wet()
    current = landing(dive,here)
    best = None
    for dy,dx in CARDINAL:
        p = here[0]+dy,here[1]+dx
        if not dry(level,a,p,here) or not dive._diggable_spot(*p,max_wet=wet):
            continue
        k = dive._wet_neighbours(*p)
        if k==0:
            y,x=p
            around=level.objects[y-1:y+2,x-1:x+2]
            if around.size==9 and not (around==-1).any():
                return ("step",p)
            continue
        if prev is not None and prev[0]==level.key() and b.time-prev[1]<10:
            continue
        onward=landing(dive,p)
        if floor_wet==k and onward[0] and onward>current and not current[0]:
            rank=(k,-onward[0],-onward[1],p)
            if best is None or rank<best:
                best=rank
    if best:
        return ("step",best[-1])
    return None


def supply_radius(dive):
    """Cover missing escape or crossing options without starting a branch tour."""
    a=dive.agent
    b=a.blstats
    if (not dive.diving or dive.rescue or b.dungeon_number!=0 or not 4<=b.depth<=18
            or b.hitpoints*5<4*b.max_hitpoints or b.hunger_state>=Hunger.HUNGRY
            or b.prop_mask or b.carrying_capacity or a.character.prop.polymorph
            or dive.shot_recently() or a._hurt_recently(6)
            or a.in_pit() or a.get_visible_monsters() or dive.digging_tool() is None
            or getattr(dive,"_supply_stops",0)>=3):
        return 0
    from . import phase_plan
    have_exit,have_passage=phase_plan.supplies(a)
    if have_exit and have_passage:
        return 0
    # Up to three safe approaches if neither a crossing nor an escape is known.
    budget=14 if not (have_exit or have_passage) else 7
    remaining=budget-getattr(dive,"_supply_steps",0)
    return min((6 if budget==14 else 4) if b.depth<=10 else 3,remaining) if remaining>0 else -1  # underfoot only
