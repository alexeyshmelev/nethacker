"""Take a limited ranged opportunity against an isolated visible eel from dry land.

Eels and krakens give a large experience award for a player kill in NLE 1.3.
This policy never walks to the water, chases a disappearing monster or
guesses at a target in the fog. It checks the entire line past the target.
"""
from .glyph import G, Hunger, MON, SS
from .strategy import Strategy

_WRAPPERS=frozenset(MON.from_name(n) for n in ("giant eel","electric eel","kraken"))
_WATER=frozenset((SS.S_pool,SS.S_water))
_PASS=G.FLOOR | _WATER
_HARD=G.WALL | G.DOOR_CLOSED | G.BOULDER

def near(y,x):
    for dy in (-1,0,1):
        for dx in (-1,0,1):
            if dy or dx:
                yield y+dy,x+dx

def clear(a,lv,sy,sx,dist,limit):
    """Treat water as traversable by missiles. Actors and shop stock block the line."""
    from .combat import fight_heur
    y,x=a.blstats.y,a.blstats.x
    h,w=a.glyphs.shape
    for n in range(1,limit+1):
        y,x=y+sy,x+sx
        if not (0<=y<h and 0<=x<w):
            return n>dist
        g=int(a.glyphs[y,x])
        if (lv.shop[y,x] or lv.shop_interior[y,x] or g in G.PETS or g in G.INVISIBLE_MON
                or a.monster_tracker.peaceful_monster_mask[y,x]):
            return False
        if n==dist:
            if g not in _WRAPPERS or not a.monster_tracker.monster_mask[y,x]:
                return False
            continue
        if g in _HARD:
            return n>dist and g in G.WALL
        if (g not in _PASS or a.monster_tracker.monster_mask[y,x]
                or fight_heur.unseen_pet_may_be_at(a,y,x)):
            return False
    return True

def choose(a,sy,sx,r):
    from .combat import fight_heur
    lv=a.current_level()
    b=a.blstats
    if (r<=5 and b.energy>=12 and a.character.spell_fail_chance.get("force bolt",1)<=0.15
            and fight_heur._fb_castable(a) and clear(a,lv,sy,sx,r,13)):
        return ("cast",sy,sx,None)
    launcher,ammo=a.inventory.get_best_ranged_set()
    if (ammo is None or ammo.count<4 or ammo.equipped or ammo.shop_status!=ammo.NOT_SHOP
            or ammo.status==ammo.CURSED or not any(i is ammo for i in a.inventory.items)
            or (launcher is not None and not launcher.equipped)):
        return None
    # Leave an ammunition reserve and avoid sacrificing the primary weapon.
    if not (ammo.is_thrown_projectile() or (launcher is not None and ammo.is_fired_projectile(launcher))):
        return None
    strength=int(b.strength)
    if r>min(6,max(2,strength//2-1)) or not clear(a,lv,sy,sx,r,12):
        return None
    return ("throw",sy,sx,ammo)

def plan(d):
    a=d.agent
    b=a.blstats
    if (not d.diving or b.dungeon_number not in (0,3) or not 21<=b.depth<=28
            or not 5<=b.experience_level<=12 or b.hunger_state>=Hunger.HUNGRY
            or b.hitpoints<35 or 4*b.hitpoints<3*b.max_hitpoints or b.prop_mask or b.carrying_capacity
            or a.character.prop.polymorph or d.rescue):
        return None
    y,x=int(b.y),int(b.x)
    h,w=a.glyphs.shape
    if not (0<y<h-1 and 0<x<w-1):
        return None
    lv=a.current_level()
    ledger=getattr(d,"_harpoon",{})
    if (ledger.get("last",-1)>=b.time or ledger.get("shots",0)>=16 or ledger.get(lv.key(),0)>=9
            or lv.shop[y,x] or lv.shop_interior[y,x] or not lv.walkable[y,x]):
        return None
    # The first check is a cheap directional scan. Attack only an actually visible monster.
    targets=[]
    for sy,sx in ((-1,0),(1,0),(0,1),(0,-1),(-1,-1),(-1,1),(1,-1),(1,1)):
        for r in range(2,7):
            yy,xx=y+r*sy,x+r*sx
            if not (0<=yy<h and 0<=xx<w):
                break
            if int(a.glyphs[yy,xx]) in _WRAPPERS:
                targets.append((r,sy,sx))
                break
    if not targets:
        return None
    from . import mission,power_route,utils
    from .combat import fight_heur
    if (d._wet_neighbours(y,x) or a.in_pit() or a._hurt_recently(6) or d.shot_recently()
            or d.levitating() or d._deep_on_scare() or d._eel_hold_escape_due() or a.hands_welded()
            or (a.inventory.engraving_below_me or "").strip().lower()=="elbereth"
            or any(lv.objects[p]<0 or a.glyphs[p] in _WATER or a.glyphs[p] in G.INVISIBLE_MON for p in near(y,x))
            or utils.any_in(a.glyphs,G.SWALLOW) or fight_heur.missiles_risk_the_watch(a)
            or not mission.can_use_route(a) or power_route._wish_route_pending(a)
            or a.global_logic.known._unpaid() or a.prayer_failed):
        return None
    for yy,xx in zip(*a.monster_tracker.monster_mask.nonzero()):
        if (yy,xx)==(y,x) or a.monster_tracker.peaceful_monster_mask[yy,xx]:
            continue
        if a.glyphs[yy,xx] not in _WRAPPERS or max(abs(yy-y),abs(xx-x))<2:
            return None
    for r,sy,sx in sorted(targets):
        if a.last_observation["glyphs"][y+r*sy,x+r*sx]!=a.glyphs[y+r*sy,x+r*sx]:
            continue
        option=choose(a,sy,sx,r)
        if option:
            return option
    return None

def strategy(d):
    def fire():
        decision=plan(d)
        if decision is None:
            yield False
            return
        yield True
        a=d.agent
        b=a.blstats
        key=a.current_level().key()
        kind,sy,sx,item=decision
        ledger=d.__dict__.setdefault("_harpoon",{})
        ledger["shots"]=ledger.get("shots",0)+1
        ledger[key]=ledger.get(key,0)+1
        ledger["last"]=int(b.time)
        xp=int(b.experience_points)
        if kind=="cast":
            a.cast("force bolt",direction=(sy,sx))
        else:
            a.fire(item,a.calc_direction(b.y,b.x,b.y+sy,b.x+sx))
        a.log(f"XP-BANK {kind} level={key} shots={ledger[key]} xp={xp}->{a.blstats.experience_points}")
    return Strategy(fire)
