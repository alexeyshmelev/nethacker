import nle.nethack as nh
from .item import Item

def safe_named_potion(item, name):
    if (item.category != nh.POTION_CLASS or not item.is_unambiguous()
            or item.object.name != name or item.shop_status != Item.NOT_SHOP
            or item.equipped or item.at_ready or len(item.glyphs) != 1
            or item.status not in (Item.BLESSED, Item.UNCURSED) or item.count < 1):
        return False

    # ItemManager promotes UNKNOWN to UNCURSED. Require the game to say it.
    blessed = item.status == Item.BLESSED
    label = "blessed" if blessed else "uncursed"
    if item.count == 1:
        expected = ("a" if blessed else "an") + f" {label} potion of {name}"
    else:
        expected = f"{item.count} {label} potions of {name}"
    if item.text != expected:
        return False

    # The appearance glyph, not the identified name, determines ghost/djinni risk.
    glyph = int(item.glyphs[0])
    if not nh.glyph_is_object(glyph):
        return False
    appearance = nh.objdescr.from_idx(nh.glyph_to_obj(glyph)).oc_descr
    return bool(appearance) and appearance not in ("milky", "smoky")


from collections import deque


def first_step(start, target, clear, remaining):
    """Shortest route over the visible safe tiles. Do not cut door corners."""
    if target == start or remaining <= 0:
        return None
    work = deque([(start, None, 0)])
    seen = {start}
    while work:
        (y, x), first, distance = work.popleft()
        if distance >= remaining:
            continue
        for pos in ((y-1, x), (y, x-1), (y, x+1), (y+1, x)):
            if pos in seen or not clear(pos):
                continue
            if pos == target:
                return first or pos
            seen.add(pos)
            work.append((pos, first or pos, distance+1))
    return None


def _gain_doses(a):
    # InventoryItems may include inferred identities or a default UNCURSED.
    # Require explicit game text and recheck the letter, glyph and count on
    # the current observation before considering a carried stack.
    import nle.nethack as nh
    obs = getattr(a, "_observation", None)
    if obs is None or any(k not in obs for k in ("misc", "inv_strs", "inv_glyphs", "inv_letters", "inv_oclasses")):
        return []
    if any(obs["misc"]):
        return []
    doses = []
    letters = set()
    for item in a.inventory.items:
        if not safe_named_potion(item, "gain level") or item.naming or item.comment:
            continue
        letter = a.inventory.items.get_letter(item)
        if len(letter) != 1 or letter in letters or not letter.isascii() or not letter.isalpha():
            return []
        rows = (obs["inv_letters"] == ord(letter)).nonzero()[0]
        if len(rows) != 1:
            return []
        r = int(rows[0])
        glyph = int(obs["inv_glyphs"][r])
        if (glyph != item.glyphs[0] or int(obs["inv_oclasses"][r]) != nh.POTION_CLASS
                or nh.objdescr.from_idx(nh.glyph_to_obj(glyph)).oc_descr == "clear"
                or bytes(obs["inv_strs"][r]).split(b"\0", 1)[0] != item.text.encode("ascii")):
            return []
        letters.add(letter)
        doses.append(item)
    return doses


def _gain_for_quest(dive):
    # The normal XL14 Quest route runs before this approach. The game must
    # actually advance us to XL14 before that route can ask for admission.
    from . import quest_bell as quest, utils
    from .glyph import G, Hunger, SS
    from .item import Item, flatten_items
    a = dive.agent
    b, lv = a.blstats, a.current_level()
    key, pos = lv.key(), quest.here(a)
    route = getattr(dive, "_bell_route", None)
    if (b.experience_level not in (12, 13) or not dive.diving or dive.visited_quest
            or key != dive.portal_level or key != (0, b.level_number) or b.dungeon_number != 0
            or not 11 <= b.depth <= 16 or b.time < 2000 or a.resumed_game
            or b.carrying_capacity or b.hunger_state != Hunger.NOT_HUNGRY
            or b.hitpoints < 50 or b.hitpoints * 4 < b.max_hitpoints * 3 or b.armor_class > 0
            or (route is not None and (route.closed or route.returning or route.began is not None
                or route.approach is not None or route.audience or route.tried_stairs))):
        return False

    needed = 14 - int(b.experience_level)
    doses = _gain_doses(a)
    available = sum(i.count for i in doses)
    if available < needed:
        return False
    # A missing gain, an interrupted action or a stale inventory cannot
    # authorize another drink. At most two doses are attempted in a game.
    previous = getattr(dive, "_quest_gain", None)
    if previous is not None:
        old_xl, old_step, old_count, old_key, old_pos = previous
        if (old_xl != 12 or b.experience_level != 13 or a.step_count <= old_step
                or available != old_count - 1 or old_key != key or old_pos != pos):
            return False

    model = getattr(a, "prayer_model", None)
    if (not quest.aligned(a) or not quest.ordinary(a) or quest.carrying(a)
            or getattr(model, "disabled", True) or getattr(model, "record", None) is None or model.record < 20
            or any(i.shop_status != Item.NOT_SHOP or "Amulet of Yendor" in (i.text or "")
                   for i in flatten_items(a.inventory.items))
            or getattr(a, "_wish_pending", None) or getattr(a, "wish_text", None)
            or getattr(a, "_is_reading_message_or_popup", False)
            or a.in_pit() or dive._in_own_pit() or a.no_free_hand()
            or getattr(a.character.prop, "confusion", False) or getattr(a.character.prop, "stun", False)
            or getattr(a, "_beartrap_at", None) == (*key, *pos)
            or a._hurt_recently(4) or dive.shot_recently() or dive._mino_alert()
            or a.get_visible_monsters() or utils.any_in(a.glyphs, G.INVISIBLE_MON)):
        return False
    tracker = a.monster_tracker
    if (tracker.monster_mask & ~tracker.peaceful_monster_mask).any():
        return False
    portals = list(zip(*(lv.objects == SS.S_magic_portal).nonzero()))
    if len(portals) != 1 or a.glyphs[portals[0]] != SS.S_magic_portal or pos == portals[0]:
        return False
    target = portals[0]
    # Require a short, witnessed approach. No guesses through fog, doors,
    # shops or other traps, and never drink on a sink or fountain.
    def clear(p):
        y, x = p
        return (0 <= y < lv.objects.shape[0] and 0 <= x < lv.objects.shape[1]
                and (p == target or (lv.objects[p] in G.FLOOR and (p == pos or a.glyphs[p] in G.FLOOR)))
                and not (lv.shop[p] or lv.shop_interior[p] or lv.forbidden[p]
                         or lv.forbidden_until[p] > b.time or lv.petrify_until[p] > b.time
                         or tracker.monster_mask[p] or tracker.peaceful_monster_mask[p]))
    if not clear(pos) or first_step(pos, target, clear, 12) is None:
        return False
    if quest.distance(pos, target) > 1:
        dis = a.bfs()
        if not any(clear(q) and 0 < dis[q] <= 12 for q in a.neighbors(*target, shuffle=False)):
            return False

    item = min(doses, key=lambda i: (i.status, i.count, a.inventory.items.get_letter(i)))
    dive._quest_gain = (int(b.experience_level), int(a.step_count), available, key, pos)
    a.log(f"QUEST consuming one known gain level potion at XL{b.experience_level}")
    a.inventory.quaff(item, smart=False)
    return True


