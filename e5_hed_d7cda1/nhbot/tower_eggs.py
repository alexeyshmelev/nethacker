"""Use observed branch depth, available equipment and one opportunistic wish.

The egg hit check is DEX > rnd(25) in dothrow.c, independent of enemy
armor. A hit can petrify Vlad while he is in his true form. The controller
must still locate the object and actually pick it up after any such hit.
"""
from . import spire, tele_route
from .glyph import G, MON, Hunger
from .item import Item
from .strategy import Strategy
import nle.nethack as nh
import numpy as np

VLAD = MON.from_name("Vlad the Impaler")
STATUE = nh.GLYPH_STATUE_OFF + VLAD - nh.GLYPH_MON_OFF
EGG_WISH = "3 blessed cockatrice eggs named #VladEgg"


def egg(i):
    return (i.category == nh.FOOD_CLASS and i.is_unambiguous() and i.object.name=="egg"
            and i.shop_status == Item.NOT_SHOP and not i.equipped
            and "greased" not in (i.text or "") and
            (i.comment == "VladEgg" or "cockatrice egg" in (i.text or "")
             or "chickatrice egg" in (i.text or "")))


def aim(a):
    b = a.blstats
    if b.dexterity < 8 or (a.inventory.engraving_below_me or "").lower() == "elbereth":
        return None
    level = a.current_level()
    for _,y,x,mon,_ in a.get_visible_monsters():
        if mon.mname != "Vlad the Impaler" or int(a.glyphs[y,x]) != VLAD:
            continue
        dy,dx = int(y)-int(b.y),int(x)-int(b.x)
        dist = max(abs(dy),abs(dx))
        if not 1 <= dist <= min(5,int(b.strength_percentage)//2) or (dx and dy and abs(dx)!=abs(dy)):
            continue
        dy,dx = dy//dist,dx//dist
        for k in range(1,dist+1):
            p = int(b.y)+dy*k,int(b.x)+dx*k
            if (a.monster_tracker.peaceful_monster_mask[p] or level.shop[p] or level.shop_interior[p]
                    or (k < dist and (a.monster_tracker.monster_mask[p]
                        or int(a.glyphs[p]) not in G.VISIBLE_FLOOR | G.DOOR_OPENED | G.STAIR_DOWN))):
                break
        else:
            return a.calc_direction(0,0,dy,dx)
    return None


@Strategy.wrap
def action(a):
    b = a.blstats
    if (b.dungeon_number != 6 or not 1 <= b.level_number <= 3 or b.prop_mask or a.character.prop.polymorph or b.carrying_capacity
            or b.hunger_state >= Hunger.WEAK or b.hitpoints < 12 or a.no_free_hand()
            or a.current_level().key() != (6,b.level_number)):
        yield False
        return
    if not hasattr(a, "_spire"):
        a._spire = spire.Spire(b)
    route = a._spire
    returning = spire.has_relic(a)
    if returning:
        route.looted = True
    if b.time-route.start > 650:
        yield False
        return
    if not returning and not a.global_logic.dive.levitating():
        item = next((i for i in a.inventory.items_below_me if spire.is_relic(i)), None)
        if item is not None and getattr(route,"picks",0)<2:
            yield True
            route.picks = getattr(route,"picks",0)+1
            a.inventory.pickup(item)
            return
    if returning:
        from . import wax
        todo = wax.plan(a,route)
        if todo is not None:
            yield True
            wax.act(a,route,todo)
            return
    dest = 0 if returning else 1
    if route.ticket(a,dest):
        yield True
        route.lift(a,dest)
        return
    if returning or b.level_number != 1 or route.looted:
        yield False
        return
    ammo = next((i for i in a.inventory.items if egg(i)),None)
    if ammo is not None:
        direction = aim(a)
        if direction and getattr(route,"throws",0)<5 and getattr(route,"last_throw",-1)!=b.time:
            yield True
            route.throws = getattr(route,"throws",0)+1
            route.last_throw = int(b.time)
            a.fire(ammo,direction)
            return
    elif (not getattr(route,"wished",False) and not getattr(a,"wish_text",None)
            and not np.any(a.glyphs == STATUE) and not np.any(a.glyphs == spire.GLYPH)
            and b.hitpoints >= max(40,b.max_hitpoints//2) and b.dexterity >= 12):
        wand = tele_route.wishing_wand(a)
        if (wand is not None and wand.shop_status == Item.NOT_SHOP and not tele_route._known_empty(a,wand)
                and len(list(a.inventory.items)) < 50):
            yield True
            route.wished = True
            previous = getattr(a,"wish_text",None)
            a.wish_text = EGG_WISH
            try:
                a.zap(wand,None)
                a.inventory.items.update(force=True)
            finally:
                a.wish_text = previous
            return
    yield False
