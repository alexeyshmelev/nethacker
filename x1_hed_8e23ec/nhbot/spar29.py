"""A single change of training ground and a readiness test before leaving it.

Ordinary faces only. No inventory experiments or movement commands here.
The existing travel, combat and prayer layers retain control.
"""


def _quiet(d, minimum):
    a = d.agent
    b = a.blstats
    if (b.dungeon_number != 0 or b.depth != b.level_number or not 1 <= b.depth <= 3
            or b.hitpoints < minimum or 10 * b.hitpoints < 9 * b.max_hitpoints
            or b.carrying_capacity or b.prop_mask or b.hunger_state >= 3
            or d.diving or d.pick_trip or d.rescue or a.prayer_failed or a._terrain_view
            or a.character.prop.polymorph or a.in_pit() or d.levitating()
            or d.shot_recently() or a._hurt_recently(6)
            or b.time < a.prayer_hold_until or not a.is_safe_to_pray(700)):
        return False
    lv = a.current_level()
    p = int(b.y), int(b.x)
    if (lv.key() != (0, b.depth) or lv.shop[p] or lv.shop_interior[p]
            or a.global_logic.known._unpaid() or a.get_visible_monsters()):
        return False
    return b.hunger_state < 2 or a.carried_food_nutrition() >= 400


def depart(d):
    """Ask the native dive gates about an earlier start with a viable kit."""
    a = d.agent
    b, c = a.blstats, a.character
    xl = int(b.experience_level)
    if c.role == c.SAMURAI:
        if xl != 5 or b.depth not in (2, 3) or b.armor_class > 4:
            return False
    else:
        return False
    if not _quiet(d, 42):
        return False
    hand = a.inventory.items.main_hand
    if hand is not None and hand.status == hand.CURSED:
        return False
    tool = d.digging_tool()
    if tool is not None and tool.status != tool.CURSED and tool.shop_status == tool.NOT_SHOP:
        # Even with a tool the parent may require 800 turns since prayer.
        return True
    kit = {}
    for it in a.inventory.items:
        if (it.status != it.CURSED and it.shop_status == it.NOT_SHOP
                and it.is_unambiguous() and it.modifier is not None and it.modifier >= 0):
            kit[it.object.name] = kit.get(it.object.name, 0) + int(it.count)
    return (b.hunger_state < 2 and kit.get("katana", 0) and kit.get("yumi", 0)
            and kit.get("ya", 0) >= 8) or False
