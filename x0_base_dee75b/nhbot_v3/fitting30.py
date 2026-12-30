def quiet(d):
    a=d.agent
    b=a.blstats
    if (b.dungeon_number not in (0,2) or b.prop_mask or b.carrying_capacity
            or b.hunger_state>=2 or 4*b.hitpoints<3*b.max_hitpoints
            or d.rescue or d.pick_trip or a.resumed_game or a.character.prop.polymorph
            or a._terrain_view or a._is_reading_message_or_popup or a.in_pit()
            or d.levitating() or d.shot_recently() or a._hurt_recently(6)
            or d._mino_alert() or a.get_visible_monsters() or a.hands_welded()):
        return False
    lv=a.current_level()
    p=(int(b.y),int(b.x))
    if lv.shop[p] or lv.shop_interior[p] or lv.forbidden[p] or lv.petrify_until[p]>b.time:
        return False
    from .glyph import G
    return (not any(g in G.INVISIBLE_MON for g in a.glyphs[max(0,p[0]-6):p[0]+7,max(0,p[1]-6):p[1]+7].flat)
            and not (a.monster_tracker.monster_mask & ~a.monster_tracker.peaceful_monster_mask).any()
            and not any(i.shop_status==i.UNPAID for i in a.inventory.items))


def known(i):
    if i is None or i.shop_status!=i.NOT_SHOP or i.status not in (i.UNCURSED,i.BLESSED):
        return False
    words=(i.text or "").split(" named ")[0].split(" called ")[0].split()
    return "blessed" in words or "uncursed" in words


def gear(d):
    from . import objects as O
    a=d.agent
    b=a.blstats
    bag=a.inventory.items
    returned=bool(getattr(a,"_kedge_armored",False) and getattr(a,"_recoil_return",None))
    if (not d.diving or not 1<=b.depth<=23 or b.time<getattr(d,"_bastion_next",0)
            or not returned
            or not quiet(d) or a.no_free_hand() or len(list(bag))>=51):
        return None
    blocked=getattr(a,"_wear_blocked_until",{})
    # The only multi-layer change permitted is putting on the actual
    # gray dragon scale mail after an observed return. Recheck position
    # and danger between every operation. Keep the original cloak.
    if returned:
        dragon=next((i for i in bag if i.is_armor() and i.is_unambiguous()
                     and i.object.name=="gray dragon scale mail" and known(i)),None)
        restore=getattr(d,"_bastion_cloak",None)
        if (dragon is not None and not dragon.equipped and b.time>=blocked.get(O.ARM_SUIT,0)
                and getattr(d,"_bastion_changes",0)<4
                and (bag.suit is None or (known(bag.suit) and bag.suit.is_unambiguous()
                     and bag.suit.object.metal!=O.DRAGON_HIDE and bag.suit.get_ac()>dragon.get_ac()))
                and b.hitpoints==b.max_hitpoints):
            if bag.cloak is not None:
                if (known(bag.cloak) and bag.cloak.is_unambiguous()
                        and b.time>=blocked.get(O.ARM_CLOAK,0) and restore is None):
                    return "uncloak",bag.cloak
            elif bag.suit is not None:
                return "remove",bag.suit
            else:
                return "dress",dragon
        if restore and bag.cloak is None and b.time>=blocked.get(O.ARM_CLOAK,0):
            for i in bag:
                if (known(i) and i.is_armor() and i.is_unambiguous() and not i.equipped
                        and i.object==restore[0] and bag.get_letter(i)==restore[1]):
                    return "restore",i
    return None


def prepare(d):
    choice=gear(d)
    if choice is None:
        yield False
        return
    yield True
    a=d.agent
    inv=a.inventory
    op,i=choice
    letter=inv.items.get_letter(i)
    d._bastion_next=int(a.blstats.time)+24
    if op in ("uncloak","remove"):
        d._bastion_changes=getattr(d,"_bastion_changes",0)+1
        if op=="uncloak":
            d._bastion_cloak=(i.object,letter)
        if inv.takeoff(i):
            d._bastion_next=int(a.blstats.time)
    else:
        if op=="dress":
            d._bastion_changes=getattr(d,"_bastion_changes",0)+1
        if inv.wear(i,smart=False) and op=="dress":
            d._bastion_next=int(a.blstats.time)
