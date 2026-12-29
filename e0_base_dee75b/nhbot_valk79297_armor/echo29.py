"""Make the first Castle recognition attempt on level ground."""

DOORS = ("You hear a door open", "You hear a door crash open")


def reports(history, start):
    """Count separate observations. Do not mix in messages from the fall."""
    if start < 0 or start > len(history):
        return 0
    return sum(any(token in (msg or "") for token in DOORS) for msg in history[start:])


def select(elapsed, evidence, mapped, wet, ward, writable, light, near, danger, tries):
    """Pay at most three useful actions while the existing detector listens.

    The caller already proved west arrival, depth 25..28, below Medusa.
    Fast minotaurs and other immediate threats belong to the combat layers.
    An exposed hero never waits. One sound is enough if the layout matched.
    Otherwise the existing detector needs two distinct reports. Walking
    into an ordinary filler maze must never permanently suppress its dig.
    """
    if not (0 <= elapsed <= 2 and tries.get("count", 0) < 3):
        return None
    if tries.get("last") == elapsed or danger or near <= 2:
        return None
    if (not mapped and not wet and not evidence) or evidence >= (1 if mapped else 2):
        return None
    if not ward:
        if writable and tries.get("engrave", 0) < 2:
            return "engrave"
        return None
    if near <= 4:
        return None
    if light and not tries.get("illuminate"):
        return "illuminate"
    # Spend a turn on acoustic evidence only when protected and the clock
    # will still be inside the reliable door interval. Never wait beyond it.
    if elapsed >= 1 and (mapped or evidence or wet) and tries.get("listen", 0) < 2:
        return "listen"
    return None


def _light(a, start):
    from . import jf_config, power
    from .item import Item
    from .glyph import SS
    if not jf_config.LATE_FIXES:
        return None
    lv = a.current_level()
    y, x = start
    sample = lv.objects[max(0, y - 4):y + 5, max(0, x - 4):x + 5]
    if ((sample == -1) | (sample == SS.S_darkroom)).sum() < 12:
        return None
    return next((it for it in a.inventory.items
                 if it.is_wand() and it.is_unambiguous() and it.object.name == "light"
                 and it.shop_status == Item.NOT_SHOP and it.status != Item.CURSED
                 and not power._empty(a, it)), None)


def before_pick(d):
    """Called only after the normal engraving and boulder guards declined."""
    a, c = d.agent, d.castle
    b = a.blstats
    if (not d.diving or b.dungeon_number != 0 or b.depth != b.level_number
            or not 25 <= b.depth <= 28 or not 0 <= b.x <= 9 or c.castle_key is not None
            or not d.below_medusa() or not 21 <= d.medusa_level[1] < b.depth <= d.medusa_level[1] + 3):
        return False

    lv = a.current_level()
    key, pos = lv.key(), (int(b.y), int(b.x))
    visit = getattr(c, "_advance_visit", None)
    if (not visit or visit[0] != key or key != (0, b.depth) or d._visit_start != visit[:2]
            or d._visit_pos != (key, pos) or not 0 <= b.time - visit[1] <= 2
            or key in d.undiggable or d._dig_tries.get(key) or d._dig_applies.get(key)
            or d._in_own_pit() or a.in_pit()
            or getattr(d, "_lift_known", {}).get(key, {}).get("state") in ("rings", "on", "listen")):
        return False

    import nle.nethack as nh
    from . import homeward, utils
    from .glyph import G, Hunger, SS
    p = a.character.prop
    if (p.stoned or p.hallu or p.blind or p.stun or p.confusion or p.polymorph
            or b.hunger_state >= Hunger.WEAK or b.carrying_capacity > 1
            or b.hitpoints < max(20, b.max_hitpoints * 0.4) or d._hurt_since(visit[1])
            or c._floating() or lv.shop[pos] or lv.shop_interior[pos] or pos in lv.stair_destination
            or lv.objects[pos] in G.ALTAR or lv.objects[pos] in G.STAIR_DOWN or pos in lv.altars
            or not d._diggable_spot(*pos) or d.on_scare_scroll()
            or "start" in a.global_logic.homeward.tries or hasattr(a, "_shrine12")
            or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or utils.any_in(a.glyphs, G.SWALLOW) or d.mino_guard._minos()):
        return False

    med = d.medusa_level
    mapped = getattr(d, "_medusa_variant", {}).get(med) in ("medusa-1", "medusa-2", "medusa-3", "medusa-4")
    old = getattr(a, "levels", {}).get(med)
    wet = old is not None and utils.isin(old.objects, {SS.S_pool, SS.S_water}).sum() >= 30
    heard = reports(a._message_history, visit[2])
    elapsed = int(b.time - visit[1])
    tries = getattr(d, "_echo", {}).get(key, {})
    if not (mapped or wet or heard):
        return False

    y, x = pos
    local = a.glyphs[max(0, y - 3):y + 4, max(0, x - 3):x + 4]
    danger = bool(((local >= nh.GLYPH_WARNING_OFF + 3)
                   & (local < nh.GLYPH_WARNING_OFF + nh.WARNCOUNT)).any())
    near = 99
    for target in a.get_visible_monsters():
        distance = max(abs(int(target[1]) - y), abs(int(target[2]) - x))
        near = min(near, distance)
        if distance <= 6 and d._ignores_elbereth(target[3]):
            danger = True
    mark = (a.inventory.engraving_below_me or "").strip().lower()
    ward = mark == "elbereth"
    writable = not ward and (not mark or tries.get("engrave")) and a.can_engrave()
    light = _light(a, pos) if ward else None
    action = select(elapsed, heard, mapped, wet, ward, writable, light is not None, near, danger, tries)
    if action is None:
        return False

    tries = d.__dict__.setdefault("_echo", {}).setdefault(key, {})
    tries["count"] = tries.get("count", 0) + 1
    tries["last"] = elapsed
    tries[action] = tries.get(action, 0) + 1
    a.log(f"ECHO {action} D{b.depth} at {pos} +{elapsed} doors={heard} ward={ward}")
    if action == "engrave":
        a.engrave("Elbereth")
    elif action == "illuminate":
        # Agent.zap with LATE_FIXES answers only an actual direction prompt.
        a.zap(light, ".")
        a.inventory.items.update(force=True)
    else:
        a.search(1)
    return True
