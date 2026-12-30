"""Preserve the ability to wield a pick while upgrading a weak starting weapon."""


def risk(a, item):
    c,b = a.character,a.blstats
    if (c.role != c.ROGUE or b.dungeon_number not in (0,2)
            or not 1<=b.depth<=12 or c.prop.polymorph or item.equipped
            or not item.is_unambiguous() or item.count!=1 or item.shop_status!=item.NOT_SHOP):
        return 0
    name=item.object.name
    if name not in ("dagger","orcish dagger","elven dagger","silver dagger","knife","stiletto"):
        return 0
    # The inventory layer maps unknown to UNCURSED. Only trust explicit
    # status or a displayed enchantment, ignoring player-assigned labels.
    raw=" "+(item.text or "").split(" named ")[0].split(" called ")[0]+" "
    if " blessed " in raw or " uncursed " in raw:
        return 0
    if " cursed " in raw:
        return 3
    if item.modifier is not None and f" {int(item.modifier):+d} " in raw:
        return 0
    # A Rogue already owns suitable weapons. A Tourist has little to
    # fight with at the start. The cost of losing a hand rises with XL.
    if c.role==c.ROGUE or b.experience_level>=5 or getattr(getattr(a.global_logic,'dive',None),'diving',False):
        return 2
    if c.role==c.HEALER or b.experience_level>=3:
        return 1
    return 0


def choose(safe, gamble):
    # Compare like with like, returning the original DPS to callers.
    # Do not impose a sacrifice if the only alternative is fighting bare.
    weapon,dps=safe
    if gamble is not None:
        candidate,power,adjusted=gamble
        if adjusted>dps or (weapon is None and dps*1.35<power and adjusted>0):
            return candidate,power
    return weapon,dps
