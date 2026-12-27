"""Equipment-driven departure, escape and crossing decisions for the main engine."""
import re
import nle.nethack as nh
from .character import Character
from .glyph import G, Hunger, MON
from .item import Item

WEAK = (Character.HEALER, Character.TOURIST, Character.WIZARD, Character.ROGUE)
WINDOW = WEAK + (Character.PRIEST,)


def keep_kit(a,items,kept):
    """Keep distinct resources needed to escape or cross the moat before spare ammo."""
    if a.blstats.dungeon_number!=0 or not a.global_logic.dive.diving:
        return ()
    wanted={(nh.WAND_CLASS,n) for n in ("wishing","digging","cold","teleportation")}
    wanted.update((nh.RING_CLASS,n) for n in ("teleport control","levitation"))
    wanted.update((nh.SCROLL_CLASS,n) for n in ("charging","teleportation"))
    carried={id(it) for it in a.inventory.items}
    chosen={}
    for i in list(kept)+list(items):
        if i.category not in (nh.WAND_CLASS, nh.RING_CLASS, nh.SCROLL_CLASS):
            continue
        if id(i) not in carried or i.shop_status!=Item.NOT_SHOP or not i.is_unambiguous():
            continue
        key=i.category,getattr(i.object, "name", None)
        if key not in wanted or key in chosen:
            continue
        if key[0]==nh.WAND_CLASS:
            if re.search(r"[(][0-9]+:-[0-9]+[)]",i.text or ""):
                continue
            if key[1]!="wishing" and (a.inventory.is_known_empty(i) or i.comment=="EMPT"
                    or re.search(r"[(][0-9]+:0[)]",i.text or "")):
                continue
        elif i.status==Item.CURSED and key!=(nh.SCROLL_CLASS,"teleportation"):
            continue
        chosen[key]=i
    return [i for i in chosen.values() if i not in kept]


def reserve_charge(a, scroll):
    from . import tele_route
    wand=tele_route.wishing_wand(a)
    if wand is None or tele_route._recharged(a,wand) or tele_route.route_wish(a) is None:
        return False
    preferred=tele_route.charging_scroll(a)
    if preferred is scroll and scroll.count==1:
        return True
    return sum(i.count for i in a.inventory.items if i.category==nh.SCROLL_CLASS
               and i.is_unambiguous() and i.object==scroll.object and i.status!=Item.CURSED
               and i.shop_status==Item.NOT_SHOP)<=1


def remember_follower(dive,monsters):
    b=dive.agent.blstats
    adj=[m for m in monsters if max(abs(int(m[1])-b.y),abs(int(m[2])-b.x))==1]
    dive._follower=None
    if len(adj)==1 and dive._followers_only(adj):
        dive._follower=(int(b.depth),int(b.time),adj[0][3].mname)


def repeated_follower(dive,close):
    b=dive.agent.blstats
    prev=getattr(dive,"_follower",None)
    return bool(prev and len(close)==1 and b.dungeon_number==0 and 1<=b.depth-prev[0]<=3
                and 0<=b.time-prev[1]<=2 and close[0][3].mname==prev[2] and not b.prop_mask
                and b.hitpoints*10>=b.max_hitpoints*7 and dive._followers_only(close)
                and dive._wand_reserved())


def castle_release(castle):
    """The ordinary escape guard is disabled while afloat. Only act on a fresh grip."""
    a = castle.agent
    b = a.blstats
    now = int(b.time)
    msg = (a.message or "").lower()
    if (not castle.levitating() or int(b.prop_mask) & ~int(nh.BL_MASK_LEV)
            or b.dungeon_number or a.character.prop.polymorph or b.carrying_capacity >= 3
            or a.current_level().key() != castle.castle_key or "you get released" in msg
            or now-getattr(castle,"_grip_action",-100) < 3 or getattr(castle,"_grip_uses",0) >= 3):
        return False
    matches = re.findall(r"\b(giant eel|electric eel|kraken) swings itself around you|you cannot escape from the (giant eel|electric eel|kraken)\b",msg)
    if len(matches) != 1:
        return False
    name = matches[0][0] or matches[0][1]
    guard = a.global_logic.known
    if guard._unpaid() or guard._on_elbereth():
        return False
    if any(i.equipped and i.category == nh.AMULET_CLASS and i.is_unambiguous()
           and i.object.name == "amulet of magical breathing" for i in a.inventory.items):
        return False
    targets = [m for m in guard.dive._near_hostiles(1)
               if getattr(m[3],"mname","") in ("giant eel","electric eel","kraken")]
    if len(targets) != 1 or targets[0][3].mname != name:
        return False
    _,y,x,mon,glyph = targets[0]
    if (glyph not in G.MONS or glyph in G.PETS or a.glyphs[y,x] != glyph
            or a.monster_tracker.peaceful_monster_mask[y,x]
            or not a.monster_tracker.monster_mask[y,x]):
        return False
    # Prefer a controlled, non-bouncing beam to hitting the first sea monster.
    plan = displace(guard,targets,True,castle_grip=True)
    if plan is None:
        scroll = guard.mino._scroll("taming")
        if (scroll is None or scroll.status not in (Item.UNCURSED,Item.BLESSED)
                or scroll.shop_status != Item.NOT_SHOP):
            return False
        plan = ("read",scroll,"tame the holder")
    if guard._blocked.get(guard._block_key(plan),-1) >= now:
        return False
    castle._grip_action = now
    castle._grip_uses = getattr(castle,"_grip_uses",0)+1
    a.log(f"CASTLE grip {name} via {plan[2]}")
    guard._act(plan+((targets,"grip",0),))
    return True


def displace(guard,adjacent,stalker,castle_grip=False):
    """Use a horizontal teleport beam against a pursuer that would follow a hole."""
    from . import power_route
    from .combat import fight_heur
    a=guard.agent
    b=a.blstats
    if (len(adjacent)!=1 or b.dungeon_number!=0 or not 8<=b.depth<=29
            or int(b.prop_mask) & ~(int(nh.BL_MASK_LEV) if castle_grip else 0)
            or b.carrying_capacity>=3 or guard._on_elbereth() or guard._unpaid()
            or b.time-getattr(guard,"_last_displace",-100)<5):
        return None
    wand,_=guard.mino._wand(("teleportation",))
    if (wand is None or wand.shop_status!=Item.NOT_SHOP or fight_heur.missiles_risk_the_watch(a)
            or (not stalker and guard._teleport_ok() and not power_route.tc_active(a) and not a.in_pit())):
        return None
    target=adjacent[0]
    _,ty,tx,mon,glyph=target
    y,x=int(b.y),int(b.x)
    dy,dx=int(ty)-y,int(tx)-x
    level=a.current_level()
    if (max(abs(dy),abs(dx))!=1 or glyph not in G.MONS or glyph in G.PETS
            or int(a.glyphs[ty,tx])!=int(glyph) or not a.monster_tracker.monster_mask[ty,tx]
            or mon.mname in ("unknown","Death","Famine","Pestilence","shopkeeper","guard")
            or "priest" in mon.mname or guard._line_hits_peaceful(dy,dx)):
        return None
    for step in range(14):
        yy,xx=y+dy*step,x+dx*step
        if not (0<=yy<a.glyphs.shape[0] and 0<=xx<a.glyphs.shape[1]):
            break
        if (level.shop[yy,xx] or level.shop_interior[yy,xx] or a.glyphs[yy,xx] in G.PETS
                or (step>1 and a.glyphs[yy,xx] in G.INVISIBLE_MON)):
            return None
    return ("zap",(wand,a.calc_direction(y,x,int(ty),int(tx)),target),"displace pursuer")
