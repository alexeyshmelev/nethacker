"""Phase budget for Relay 4. All predicates are read-only."""
import math
import nle.nethack as nh
from .glyph import G, Hunger
from .item import Item
from .level import Level
from .nhmodel.prayer import monster_turn_damage
from . import power


def shield(dive):
    """Use a clear square before a lethal approach. Never delay ordinary rescue."""
    a=dive.agent
    b=a.blstats
    now=int(b.time)
    if 10<=b.depth<=21 and b.dungeon_number==0 and dive.diving:
        from . import tempo
        visible = a.get_visible_monsters()
        return len(visible)==1 and tempo.can_shelter(dive,visible[0],crossing=True)
    if (b.depth>9 or b.dungeon_number not in (0,Level.GNOMISH_MINES)
            or b.experience_level>8 or b.hitpoints*5>3*b.max_hitpoints or b.hitpoints>36
            or b.prop_mask or b.carrying_capacity or b.hunger_state>=Hunger.HUNGRY
            or a.character.prop.polymorph or a.character.prop.blind or a.prayer_failed
            or dive.shot_recently() or a._hurt_recently(4)
            or now-getattr(dive,"_hurt_on_elbereth",-100)<=6):
        return False
    level=a.current_level()
    pos=int(b.y),int(b.x)
    if (level.shop[pos] or level.shop_interior[pos] or pos in level.altars or a.in_pit()
            or level.objects[pos] not in G.FLOOR or pos in level.stair_destination):
        return False
    near=dive._near_hostiles(3)
    if len(near)!=1:
        return False
    dist,y,x,mon,glyph=near[0]
    steps=max(abs(int(y)-int(b.y)),abs(int(x)-int(b.x)))
    if (steps not in (1,2) or int(dist)!=steps or glyph not in G.MONS or glyph in G.PETS
            or a.glyphs[y,x]!=glyph or not a.monster_tracker.monster_mask[y,x]
            or a.monster_tracker.peaceful_monster_mask[y,x] or dive._ignores_elbereth(mon)
            or dive._lawful_minion(mon)):
        return False
    last=getattr(dive,"_shelter_turn",-1000)
    if now-last<40:
        return (now-last<12 and getattr(dive,"_shelter_pos",None)==(level.key(),pos)
                and (a.inventory.engraving_below_me or "").lower()=="elbereth")
    if steps!=2 or a.inventory.engraving_below_me or not a.can_engrave():
        return False
    m,v,s=monster_turn_damage(mon.mname,int(b.armor_class),int(b.depth),int(b.experience_level))
    n=max(0.0,3*s-1)
    return n*m+1.35*math.sqrt(max(0,n*v+m*m*(n%1)*(1-n%1)))>=b.hitpoints


def boots(a,items,kept,weight):
    """Use spare space for at most one possible crossing pair. No shopping or detour."""
    b=a.blstats
    if (b.dungeon_number not in (0,Level.GNOMISH_MINES) or weight<1 or b.carrying_capacity
            or b.hunger_state>=Hunger.HUNGRY or b.prop_mask or b.depth>29
            or b.hitpoints*4<3*b.max_hitpoints):
        return None
    if any(n and i.category==nh.ARMOR_CLASS and power.is_passage_boots(i) for i,n in kept.items()):
        return None
    carried={id(i) for i in a.inventory.items}
    floor={id(i) for i in a.inventory.items_below_me or ()}
    available=carried|floor
    options=[]
    for i in items:
        if (i.category!=nh.ARMOR_CLASS or id(i) not in available or i.equipped
                or i.status==Item.CURSED or i.shop_status!=Item.NOT_SHOP or not i.glyphs
                or i.unit_weight(with_content=False)>weight or not power.is_passage_boots(i)):
            continue
        options.append(i)
    return max(options,key=lambda i:(id(i) in carried,power.p_of(i,power.PASSAGE_BOOTS)),default=None)


def supplies(a):
    """Exit now, cross later. Teleport control alone cannot get the hero over water."""
    escape=passage=control=trigger=False
    for i in a.inventory.items:
        if i.shop_status!=Item.NOT_SHOP or not i.is_unambiguous():
            continue
        name=getattr(i.object,"name",None)
        if i.category==nh.WAND_CLASS and not power._empty(a,i):
            escape |= name in ("teleportation","wishing","digging")
            passage |= name in ("cold","wishing")
        elif i.category==nh.SCROLL_CLASS and name=="teleportation":
            trigger |= " cursed " in (" "+(i.text or "")+" ")
        elif i.status!=Item.CURSED:
            if i.category in (nh.POTION_CLASS,nh.RING_CLASS,nh.AMULET_CLASS,nh.ARMOR_CLASS):
                passage |= name in ("levitation","amulet of magical breathing","levitation boots","water walking boots")
                control |= name=="teleport control"
    return escape,passage or (control and trigger)


def want(i):
    if i.shop_status!=Item.NOT_SHOP:
        return False
    if i.category==nh.WAND_CLASS:
        return not i.is_unambiguous() or i.object.name in ("cold","teleportation","digging","wishing","sleep","death")
    if i.category==nh.SCROLL_CLASS:
        return i.is_unambiguous() and i.object.name in ("teleportation","charging")
    return i.category in (nh.RING_CLASS,nh.POTION_CLASS,nh.AMULET_CLASS) and (
            power.is_passage_candidate(i) or (i.is_unambiguous() and i.object.name in
            ("teleport control","extra healing","full healing")))


def priority(a,y,x,dist):
    """Prioritize distinct wands and rings. Skip wandering for generic scrolls."""
    g=int(a.glyphs[y,x])
    if not nh.glyph_is_object(g):
        return None
    cat=ord(nh.objclass(nh.glyph_to_obj(g)).oc_class)
    if cat not in (nh.WAND_CLASS,nh.RING_CLASS,nh.AMULET_CLASS,nh.POTION_CLASS):
        return None
    if cat not in (nh.WAND_CLASS,nh.RING_CLASS) and dist>1:
        return None
    if cat==nh.WAND_CLASS and g in a.inventory.item_manager._already_engraved_glyphs:
        im=a.inventory.item_manager
        possible=[im.glyph_to_object[g]] if g in im.glyph_to_object else im._glyph_to_possible_wand_types.get(g,())
        if not any(getattr(i,"name",None) in ("digging","teleportation","cold","wishing","sleep","death") for i in possible):
            return None
    elif any(g in (i.glyphs or ()) for i in a.inventory.items):
        return None
    rank=0 if cat==nh.WAND_CLASS else 1 if cat==nh.RING_CLASS else 2
    return (rank,int(dist),int(y),int(x))
