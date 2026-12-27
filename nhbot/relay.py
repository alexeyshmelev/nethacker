"""Keep exit items identifiable and break contact before the next burst."""
import nle.nethack as nh
from .character import Character
from .glyph import Hunger
from .item import Item
from . import passage_budget


def wished_scroll(a, letter, expected):
    # The game can reuse inventory letters. Associate route resources with their actual appearance.
    if letter is None:
        return None
    glyph=getattr(a,"_route_glyphs",{}).get(letter)
    for it in a.inventory.items:
        if it.category!=nh.SCROLL_CLASS or it.shop_status!=Item.NOT_SHOP or a.inventory.items.get_letter(it)!=letter:
            continue
        if glyph is not None and glyph not in it.glyphs:
            continue
        if it.is_unambiguous():
            return it if it.object==expected else None
        if glyph is not None and expected in it.objs:
            return it
    return None


def get_charging(a, remembered):
    """Never charge by letter alone when an item was dropped and that letter got reused."""
    from . import tele_route as t
    wished=wished_scroll(a,remembered,t.CHARGING_SCROLL)
    if wished is not None and wished.status!=Item.CURSED:
        return wished
    natural=None
    for i in a.inventory.items:
        if i.category!=nh.SCROLL_CLASS or i.shop_status!=Item.NOT_SHOP or i.status==Item.CURSED:
            continue
        if not i.is_unambiguous() or i.object!=t.CHARGING_SCROLL:
            continue
        if i.status==Item.BLESSED and " blessed " in (" "+(i.text or "")+" "):
            natural=i
    return natural


def break_contact(guard):
    """Detect a losing exchange before a second full burst. Only spend a real exit."""
    a=guard.agent
    b=a.blstats
    hp=int(b.hitpoints)
    if (b.dungeon_number or not 8<=b.depth<=29 or b.prop_mask
            or hp*4>3*b.max_hitpoints or b.time-getattr(guard,"_relay_turn",-100)<7
            or guard._on_elbereth() or b.carrying_capacity>=3):
        return None
    # A substantial hit followed by a crowd, fast enemy or pursuer warrants a real exit.
    loss=passage_budget.damage(guard.dive)
    if loss<6 or (20*loss<3*b.max_hitpoints and 2*loss<hp) or guard._unpaid():
        return None
    near=[m for m in a.get_visible_monsters() if max(abs(m[1]-b.y),abs(m[2]-b.x))==1]
    if not near or any(not hasattr(m[3],"mflags2") or m[3].mname=="unknown" for m in near):
        return None
    from .glyph import MON
    stalker=any(m[3].mflags2 & MON.M2_STALK for m in near)
    if not stalker and len(near)==1 and near[0][3].mmove<=12 and not guard.dive._melee_ignores_elbereth(near[0][3]):
        return None
    if b.depth<10 and (2*loss<hp or not passage_budget.pressure(guard.dive)):
        return None
    danger=near,"withdraw",loss
    for plan in guard._candidates(*danger):
        kind,item,why=plan
        key=guard._block_key(plan)
        if guard._blocked.get(key,-1)>=b.time:
            continue
        if kind in ("read","zapself","climb") or why=="displace pursuer":
            return plan+(danger,)
        if (kind=="zapdown" and not guard.dive._wand_reserved()
                and guard.dive._wet_neighbours(b.y,b.x)==0):
            return plan+(danger,)
    return None
