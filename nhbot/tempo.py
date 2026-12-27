"""Plan the next exchange from visible attackers, available time and real escape options."""
from math import sqrt

import nle.nethack as nh
from . import journey, passage_budget
from .character import Character
from .combat.monster_utils import EXPLODING_MONSTERS, ONLY_RANGED_SLOW_MONSTERS
from .glyph import G, Hunger, MON
from .item import Item
from .level import Level
from .nhmodel import mondata
from .nhmodel.prayer import monster_turn_damage

# Each eligible tactic works with an existing action or a single search.
# Never enter a direction into an unrelated prompt. The route owns deep special levels.
PROTECTED = frozenset(EXPLODING_MONSTERS + ONLY_RANGED_SLOW_MONSTERS)
CLOSE_ATTACKS = frozenset((1,2,3,4,5,6,7,16))


def distance(p,q):
    return max(abs(p[0]-q[0]),abs(p[1]-q[1]))


def approach(a,monsters,here):
    """Build one conservative local forecast. A blocked or unseen contact vetoes overrides."""
    b = a.blstats
    mask = a.monster_tracker.peaceful_monster_mask
    attacks = []
    for steps,y,x,m,glyph in monsters:
        p = int(y),int(x)
        if distance(p,here)>4:
            continue
        name = m.mname
        if (name in PROTECTED or name not in mondata.MONS or glyph not in G.MONS or glyph in G.PETS
                or a.glyphs[p]!=glyph or mask[p] or ord(m.mlet)==MON.S_COCKATRICE):
            return ()
        avg,var,speed = monster_turn_damage(name,int(b.armor_class),int(b.depth),int(b.experience_level))
        moves = mondata.MONS[name][-1]
        pure = bool(moves) and all(t in CLOSE_ATTACKS and effect==0 for t,effect,_,_ in moves)
        attacks.append((p,avg,var,speed,pure,int(steps)))
    return attacks


def forecast(attacks,spot):
    """Expected attacks and a dispersion margin. Closing by a square costs one monster move."""
    mu = var = next_mu = next_var = 0.0
    count = 0
    for pos,m,v,speed,_,_ in attacks:
        need = max(0,distance(spot,pos)-1)
        hits = max(0.0,speed-need)
        both = max(0.0,2*speed-need)
        count += int(need==0)
        mu += m*hits
        var += v*hits + m*m*(hits%1)*(1-hits%1)
        next_mu += m*both
        next_var += v*both + m*m*(both%1)*(1-both%1)
    return mu+1.25*sqrt(var), next_mu+1.10*sqrt(next_var),count


def shelter(a,attacks,actions,here,now):
    """Only disconnect from the group onto known ground with a second safe exit."""
    level = a.current_level()
    d = a.global_logic.dive
    b = a.blstats
    if (b.time-getattr(a,"_tempo_step",-100)<6 or b.hunger_state>=Hunger.WEAK
            or b.carrying_capacity or a.in_pit() or d.shot_recently()
            or getattr(a,"_beartrap_at",None)==(*level.key(),*here)
            or level.shop[here] or level.shop_interior[here] or here in level.stair_destination):
        return None
    recent = " ".join(a._message_history[-3:])
    if any(s in recent for s in ("You are being crushed","grabs you","cannot escape from","stuck to")):
        return None
    options = []
    for pri,act in actions:
        if act[0]!="move" or pri < -2:
            continue
        pos = here[0]+act[1], here[1]+act[2]
        if not passage_budget.dry(level,a,pos,here):
            continue
        if any(distance(pos,enemy)<distance(here,enemy) and distance(pos,enemy)<=2
               for enemy,*_ in attacks):
            continue
        one,two,adj = forecast(attacks,pos)
        if (adj>=now[2] or one+2>=now[0] or two>=0.77*now[1] or one>=b.hitpoints*0.70):
            continue
        # A corridor with a clear lane behind us is worth more than a blind corner.
        exits = 0
        for dy,dx in passage_budget.CARDINAL:
            step = pos[0]+dy,pos[1]+dx
            if (step!=here and passage_budget.dry(level,a,step,pos)
                    and all(distance(step,e)>=2 for e,*_ in attacks)):
                exits += 1
        if exits:
            options.append((one+0.45*two+adj*2-min(exits,2)*0.4-pri*0.12,act))
    return min(options,key=lambda pair:pair[0])[1] if options else None


def bottleneck(a,actions,here,attacks,two):
    b = a.blstats
    if (not 2<=len(attacks)<=5 or two<min(4.0,0.22*b.hitpoints)
            or b.time-getattr(a,"_tempo_step",-100)<8 or b.time-getattr(a,"_door_turn",-100)<14
            or not all(pure and 0.6<=speed<=1.0 and 2<=steps<=4
                       for _,_,_,speed,pure,steps in attacks)):
        return None
    lv = a.current_level()
    if (here in lv.stair_destination or here in lv.altars or lv.shop[here] or lv.shop_interior[here]
            or lv.objects[here] not in passage_budget.DRY or getattr(a,"_beartrap_at",None)==(*lv.key(),*here)
            or a.global_logic.dive._in_own_pit()):
        return None
    for pri,act in sorted(actions,key=lambda pair:-pair[0]):
        if act[0]!="move" or pri < -2 or (act[1],act[2]) not in passage_budget.CARDINAL:
            continue
        dy,dx = int(act[1]),int(act[2])
        y,x = dest = here[0]+dy,here[1]+dx
        rear = y+dy,x+dx
        if not (passage_budget.dry(lv,a,dest,here) and passage_budget.dry(lv,a,rear,dest)):
            continue
        if not (0<y<lv.objects.shape[0]-1 and 0<x<lv.objects.shape[1]-1):
            continue
        if not all(distance(dest,p)>distance(here,p) and distance(rear,p)>distance(dest,p)
                   for p,*_ in attacks):
            continue
        sides = [(y+i*dy+j*dx,x+i*dx-j*dy) for i in (-1,0) for j in (-1,1)]
        if all(lv.objects[p] in G.WALL and a.glyphs[p] in G.WALL for p in sides):
            return act
    return None


def choose(a,actions,best,monsters):
    """Reconsider an approach, melee tie or retreat after the standard safety filters."""
    kind = best[0]
    b = a.blstats
    if (kind not in ("move","go_to","melee","pickup") or b.prop_mask or b.carrying_capacity
            or b.dungeon_number not in (0,Level.GNOMISH_MINES) or b.depth>21
            or a.character.prop.polymorph or (a.inventory.engraving_below_me or "").lower()=="elbereth"):
        return best
    here = int(b.y),int(b.x)
    if not any(distance(here,(m[1],m[2]))<=2 for m in monsters):
        return best
    visible = a.get_visible_monsters()
    if len(visible)!=len(monsters) or len(visible)>8 or a.global_logic.dive.shot_recently():
        return best
    attacks = approach(a,visible,here)
    if not attacks:
        return best
    one,two,adj = now = forecast(attacks,here)
    hp = int(b.hitpoints)
    if not adj:
        if (kind not in ("move","go_to") or b.time-getattr(a,"_tempo_hold",-100)<5
                or len(attacks)!=len(visible) or b.hunger_state>=Hunger.WEAK
                or a.in_pit() or a._hurt_recently(2)):
            return best
        if kind=="move":
            dest = here[0]+best[1],here[1]+best[2]
            if not any(distance(p,dest)==1 for p,*_ in attacks):
                return best
        route = bottleneck(a,actions,here,attacks,two)
        if route is not None:
            a._door_turn = int(b.time)
            a._tempo_step = int(b.time)
            a.log("TEMPO defending a one-square approach")
            return route
        if (two>=min(4.0,0.28*hp) and any(distance(here,p)==steps==2 for p,_,_,_,_,steps in attacks)
                and all(pure and 0.7<=s<=1 and steps>=2 for _,m,v,s,pure,steps in attacks)):
            a._tempo_hold = int(b.time)
            a.log("TEMPO hold for first strike")
            return ("hold",)
        return best
    if one<1 or (two<0.6*hp and adj<2):
        return best
    # Leave only with a real gain. A hit is never assumed to kill its target.
    if (one>=hp*0.72 or (adj>=2 and two>=hp*0.76)) and all(pure for _,_,_,_,pure,_ in attacks):
        step = shelter(a,attacks,actions,here,now)
        if step is not None and step!=best:
            a._tempo_step = int(b.time)
            a.log(f"TEMPO retreat {adj} adjacent, forecast {one:.1f}/{two:.1f}, hp {hp}")
            return step
    if kind=="melee" and adj>1:
        # Keep high-priority special cases. Among otherwise comparable blows prefer
        # the physical danger removed per rough monster hit die.
        pressure = {}
        for m in visible:
            p = int(m[1]),int(m[2])
            if distance(p,here)==1:
                pressure[p] = max(1,int(m[3].mlevel))
        values = {p:avg*s/sqrt(pressure[p]) for p,avg,_,s,pure,_ in attacks if p in pressure and pure}
        mark = here[0]+best[1],here[1]+best[2]
        threshold = max(p for p,act in actions)
        if mark in values and threshold>=1:
            options = [(values[(here[0]+act[1],here[1]+act[2])],act) for p,act in actions
                       if p==threshold and act[0]=="melee" and (here[0]+act[1],here[1]+act[2]) in values]
            if options:
                val,act = max(options,key=lambda pair:pair[0])
                if val>values[mark]*1.7+0.35:
                    a.log("TEMPO focus the larger physical threat")
                    return act
    return best


def rescue(guard,danger):
    """Spend a known exit before the second burst, or use safe control before a losing heal loop."""
    a,d = guard.agent,guard.dive
    b = a.blstats
    hp = int(b.hitpoints)
    # On a quiet step this predicate is called by the strategy stack. Keep it cheap.
    if (b.dungeon_number not in (0,Level.GNOMISH_MINES) or b.depth>21 or b.prop_mask
            or hp*5>4*b.max_hitpoints or b.time-getattr(guard,"_tempo_rescue",-100)<5
            or a.character.prop.polymorph or b.carrying_capacity>=2 or not a._hurt_recently(3)):
        return None
    loss = passage_budget.damage(d,3)
    if loss<max(2,hp*0.20) or guard._on_elbereth() or d.shot_recently():
        return None
    here = int(b.y),int(b.x)
    visible = a.get_visible_monsters()
    near = [m for m in visible if distance(here,(m[1],m[2]))==1]
    if not near or len(visible)>8 or guard._unpaid() or not journey.can_use_route(a):
        return None
    attacks = approach(a,visible,here)
    one,two,adj = forecast(attacks,here)
    if not adj or two<hp*0.88 or (one<0.63*hp and loss<0.5*hp):
        return None
    if not d.diving and (a.in_pit() or d.levitating() or d.castle._floating()):
        return None
    if a.current_level().shop[here] or a.current_level().shop_interior[here]:
        return None
    threat = near,"tempo",loss
    for plan in guard._candidates(*threat):
        kind,item,why = plan
        if guard._blocked.get(guard._block_key(plan),-1)>=b.time:
            continue
        if kind in ("read","zapself") or why=="displace pursuer":
            return plan+(threat,)
        if kind=="climb" and b.depth>1 and d.diving:
            return plan+(threat,)
        if (kind=="zapdown" and d.diving and not d._wand_reserved()
                and d._wet_neighbours(*here)==0 and not a.in_pit()):
            return plan+(threat,)
        if kind=="zap" and why.startswith("known sleep at "):
            # The normal ray planner has already excluded a peaceful, a shop and innate resistance.
            wand,_,target = item
            enemy = int(target[1]),int(target[2])
            biggest = max(attacks,key=lambda row:row[1]*row[3] if distance(row[0],here)==1 else -1)
            if (enemy!=biggest[0] or not wand.is_unambiguous()
                    or wand.status==Item.CURSED or wand.shop_status!=Item.NOT_SHOP
                    or guard._free_run_behind(target,enemy[0]-here[0],enemy[1]-here[1])<7):
                continue
            # Avoid collateral damage or waking a pet behind the target.
            dy,dx = enemy[0]-here[0],enemy[1]-here[1]
            if any(a.glyphs[here[0]+k*dy,here[1]+k*dx] in G.PETS for k in range(2,14)
                   if 0<=here[0]+k*dy<a.glyphs.shape[0] and 0<=here[1]+k*dx<a.glyphs.shape[1]):
                continue
            if danger is None or one>=14 or loss>=17:
                return plan+(threat,)
    return None


def meal(a):
    """Use a real meal on a safe turn before hunger takes the next action away."""
    b = a.blstats
    if (b.hunger_state!=Hunger.HUNGRY or b.dungeon_number not in (0,Level.GNOMISH_MINES)
            or b.depth>21 or b.prop_mask or b.carrying_capacity or a.character.prop.polymorph
            or b.time-getattr(a,"_tempo_meal",-100)<12 or a._hurt_recently(4)
            or a.global_logic.dive.shot_recently() or a.get_visible_monsters() or a.in_pit()):
        return None
    level = a.current_level()
    if level.shop[b.y,b.x] or level.shop_interior[b.y,b.x]:
        return None
    choices = journey.reserves(a)
    if a.character.race==Character.ORC:
        choices += [i for i in a.inventory.items if i.category==nh.FOOD_CLASS and i.is_unambiguous()
                    and i.object.name=="tripe ration" and i.status!=Item.CURSED and i.shop_status==Item.NOT_SHOP]
    if not choices:
        return None
    # Do not spend the last ration on ordinary safe training. A short prayer gap,
    # low record, or missing HP is a reason to bank the next prayer for combat.
    if (not a.global_logic.dive.diving and not a.prayer_failed
            and b.hitpoints*5>=4*b.max_hitpoints and b.experience_level>=5
            and a.is_safe_to_pray(1200) and sum(int(i.count) for i in choices)==1):
        return None
    preferred = ("lembas wafer","cram ration","food ration","K-ration","C-ration","tripe ration")
    return min(choices,key=lambda i:preferred.index(i.object.name) if i.object.name in preferred else 10)


def can_shelter(d, enemy, crossing=False):
    """Treat a single low-level attacker by projected exposure, including fast multi-hit turns."""
    a = d.agent
    b = a.blstats
    now = int(b.time)
    pos = (int(b.y),int(b.x))
    if crossing:
        if (not d.diving or d.rescue or not 10<=b.depth<=21 or d.on_medusa_level()
                or d._in_own_pit() or getattr(a,"_beartrap_at",None)==(*a.current_level().key(),*pos)
                or a.glyphs[pos] in G.TRAPS or a.prayer_failed or d.digging_wand() is not None
                or b.hitpoints*5 < 2*b.max_hitpoints or a.global_logic.known._unpaid()
                or any(word in " ".join(a._message_history[-3:]) for word in
                       ("grabs you","being crushed","cannot escape","stuck to","continue digging"))):
            return False
    elif d.diving or not 1<=b.depth<=4 or not 5<=b.experience_level<=8:
        return False
    if (b.dungeon_number != 0
            or b.prop_mask or b.carrying_capacity or b.hunger_state>=Hunger.WEAK or a.in_pit()
            or d.shot_recently() or a.character.prop.blind or a.character.prop.polymorph
            or d.levitating() or not a._prayer_model_active() or now-d._hurt_on_elbereth<=6
            or len(a.get_visible_monsters())!=1):
        return False
    steps,y,x,m,g = enemy
    q = int(y),int(x)
    level = a.current_level()
    if (distance(pos,q)!=1 or steps!=1 or a.glyphs[q]!=g or g not in G.MONS or g in G.PETS
            or not a.monster_tracker.monster_mask[q] or a.monster_tracker.peaceful_monster_mask[q]
            or d._ignores_elbereth(m) or d._lawful_minion(m)
            or level.objects[pos] not in passage_budget.DRY or pos in level.stair_destination
            or pos in level.altars or level.shop[pos] or level.shop_interior[pos]):
        return False
    if crossing:
        when,where = getattr(d,"_shelter_turn",-1000),getattr(d,"_shelter_pos",None)
        if now-when<40:
            return (0<=now-when<12 and where==(level.key(),pos)
                    and (a.inventory.engraving_below_me or "").lower()=="elbereth")
    when,where = getattr(d,"_train_write",(-100,None))
    if now-when<45:
        return (0<=now-when<=14 and where==(level.key(),pos)
                and (a.inventory.engraving_below_me or "").lower()=="elbereth")
    if a.inventory.engraving_below_me or not a.can_engrave():
        return False
    attacks = approach(a,[enemy],pos)
    if not attacks or not attacks[0][4] or not (m.mflags1 & MON.M1_NOHANDS):
        return False
    # Accept a free attack only if the next one is much safer than fighting through three.
    model = a.prayer_model
    return model.death_probability(turns=3)>=0.20 and model.death_probability(turns=1)<=0.05
