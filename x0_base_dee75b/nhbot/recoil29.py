"""Return once to the Quest approach from a confirmed first deep arrival.

A request or a wish never proves a transition. A second receipt, including
the public live branch and level, is needed before changing any main play.
"""


from .backtrail30 import return_level, pause


def fresh(frame, b):
    raw = frame.get("blstats") if frame is not None else None
    return (raw is not None and len(raw) >= 27
            and tuple(raw[23:26]) == (b.dungeon_number, b.level_number, b.prop_mask)
            and (raw[0], raw[1], raw[12], raw[18], raw[20], raw[26])
            == (b.x, b.y, b.depth, b.experience_level, b.time, b.alignment))


def matches(a, item):
    """Require the current letter, appearance, class and exact stack text."""
    o = a._observation
    if not all(k in o for k in ("inv_letters", "inv_glyphs", "inv_oclasses", "inv_strs")):
        return False
    letter = a.inventory.items.get_letter(item)
    if not (len(letter) == 1 and letter.isascii() and letter.isalpha()):
        return False
    rows = (o["inv_letters"] == ord(letter)).nonzero()[0]
    if len(rows) != 1 or len(item.glyphs) != 1:
        return False
    r = int(rows[0])
    return (int(o["inv_glyphs"][r]) == int(item.glyphs[0])
            and int(o["inv_oclasses"][r]) == int(item.category)
            and bytes(o["inv_strs"][r]).split(b"\0", 1)[0].decode("latin-1") == item.text)


def clear(a):
    from . import homeward, invocation, mission, quest_bell, tower_survey
    from .item import flatten_items
    d, b = a.global_logic.dive, a.blstats
    if (not d.diving or d.rescue or a.resumed_game or hasattr(a, "_shrine12")
            or hasattr(a, "_book_route") or hasattr(a, "_spire") or hasattr(a, "_tower_search")
            or getattr(a, "wish_text", None) or getattr(a, "_wish_pending", None)
            or not fresh(a._observation, b) or any(a._observation.get("misc", (1,)))
            or "inv_glyphs" not in a._observation or homeward.REAL in a._observation["inv_glyphs"]
            or not quest_bell.aligned(a) or not quest_bell.ordinary(a)
            or not mission.can_use_route(a) or not tower_survey.Survey.safe(d)
            or d._in_own_pit() or a.hands_welded()):
        return False
    route = getattr(d, "_bell_route", None)
    if route is not None and (route.began is not None or route.closed or route.returning):
        return False
    return not any(invocation.known_name(i) in invocation.ARTIFACTS
                   for i in flatten_items(a.inventory.items))


def plan(a):
    from . import handoff, jf_config, power_route, tele_route, tower_survey
    from . import backtrail30
    if jf_config.LEVELPORT_DEEP and jf_config.TC_ROUTE:
        escape = backtrail30.urgent(a)
        if escape is not None:
            return escape
        if not a.global_logic.dive.diving and handoff.landed(a):
            from . import homelab30_policy
            backup = homelab30_policy.rescue(a)
            if backup is not None:
                return backup
    from .item import Item
    import re
    b = a.blstats
    if (not jf_config.LEVELPORT_DEEP or not jf_config.TC_ROUTE
            or hasattr(a, "_recoil_used") or not handoff.landed(a)
            or not getattr(a, "_tele_route_done", False) or not getattr(a, "_tele_route_gehennom", False)
            or not 0 <= b.time - getattr(a, "_deep_time", -100) <= 24
            or return_level(a) is None
            or tower_survey.site(a) is None or not clear(a)):
        return None
    stock = handoff.tickets(a)
    if stock:
        item = next((i for i in stock if i.count >= 1 and matches(a, i)), None)
        return ("recoil", item) if item is not None else None
    if getattr(a, "_deep_resupply", False) or len(list(a.inventory.items)) >= 50:
        return None
    w = tele_route.wishing_wand(a)
    if (w is None or w.shop_status != Item.NOT_SHOP or w.status == Item.CURSED or w.comment == "EMPT"
            or power_route.known_cursed(w) or tele_route._known_empty(a, w)
            or not re.search("[(][0-9]+:[1-9][0-9]*[)]$", w.text or "") or not matches(a, w)):
        return None
    # Reuse the one-shot wish, glyph proof and continuity checks from handoff.
    return "supply", w


def answer(a):
    from . import handoff
    pending = getattr(a, "_recoil_prompt", None)
    if pending is None or pending["asked"]:
        return None
    pending["asked"] = True
    from . import power_route, backtrail30
    if not backtrail30.prompt_ok(a,pending,power_route.state(a).reading):
        return None
    b = a.blstats
    if (pending["start"] != handoff.location(a) or not handoff.landed(a)
            or b.prop_mask or not handoff.active(a)
            or return_level(a)
            != pending["dest"]):
        return None
    pending["sent"] = True
    return str(pending["dest"])


def read(a, item):
    from . import handoff, power_route
    todo = plan(a)
    if todo is None or todo[0] != "recoil" or todo[1] is not item:
        return False
    b = a.blstats
    dest = return_level(a)
    start = handoff.location(a)
    a._recoil_used = True
    a._recoil_prompt = pending = dict(start=start, dest=dest, asked=False, sent=False,
        step=int(a.step_count), identity=(a.inventory.items.get_letter(item),power_route._glyph(item)))
    try:
        power_route._read_trigger(a, item, "Return for Quest training after deep landing")
    finally:
        a._recoil_prompt = None
        now = a.blstats
        if (pending["sent"] and 0 <= now.time - start[0] <= 3 and "Oops..." not in (a.message or "")
                and fresh(a._observation, now) and now.dungeon_number == 0
                and now.depth == now.level_number == dest and a.current_level().key() == (0, dest)):
            a._recoil_return = dict(start=int(now.time), step=int(a.step_count), level=dest,
                                    spent={}, dry=set(), meal=set(), dose=None, decisions=0,
                                    steps={}, sweep=0)
            a.log(f"Returned from D{start[2]} to D{dest} at XL{now.experience_level}")
    return True


def hold(a):
    """Do not have the forward jump chain undo an observed return immediately."""
    if pause(a):
        return True
    from . import homelab30_policy
    b, r = a.blstats, getattr(a, "_recoil_return", None)
    if (r is None or b.dungeon_number != 0 or not r["level"] <= b.depth <= 16
            or b.level_number != b.depth or b.experience_level < 4
            or a.current_level().key() != (0, b.depth)
            or not homelab30_policy.window(a,r) or r["decisions"] >= 1100):
        return False
    from . import mission, quest_bell
    from .glyph import Hunger
    d = a.global_logic.dive
    route = getattr(d, "_bell_route", None)
    if d.portal_level is not None and d.portal_level[0] == 0 and b.depth > d.portal_level[1]:
        return False
    return (d.diving and not d.rescue and mission.can_use_route(a)
            and b.hitpoints >= max(20, b.max_hitpoints / 2) and b.hunger_state < Hunger.WEAK
            and not b.prop_mask and not a.character.prop.polymorph and not quest_bell.nearby(a, 3)
            and not quest_bell.carrying(a)
            and not (route is not None and (route.closed or route.returning)))


def approach(a, r, points, limit, why):
    if not points:
        return False
    dis = a.bfs()
    lv, b = a.current_level(), a.blstats
    safe = [(int(dis[q]), q) for q in points if 0 < dis[q] <= limit and not lv.shop[q]
            and not lv.shop_interior[q] and not lv.forbidden[q] and not a.monster_tracker.monster_mask[q]
            and lv.forbidden_until[q] <= b.time and lv.petrify_until[q] <= b.time]
    if not safe:
        return False
    goal = min(safe)[1]
    mark = lv.key(), int(b.y), int(b.x), goal
    r["steps"][mark] = r["steps"].get(mark, 0) + 1
    if r["steps"][mark] > 2:
        return False
    before = a.step_count
    a.global_logic.dive._task(why)
    a.go_to(*goal, max_steps=1)
    return a.step_count > before


def train(d):
    from . import quest_gain, quest_bell
    from .glyph import G, Hunger, MON
    from .item import Item
    a = d.agent
    if not hold(a):
        return False
    r, b, lv = a._recoil_return, a.blstats, a.current_level()
    key, p = lv.key(), quest_bell.here(a)
    if (b.hitpoints < max(30, b.max_hitpoints * 0.75) or b.hunger_state != Hunger.NOT_HUNGRY
            or b.prop_mask or b.carrying_capacity or not clear(a)
            or lv.shop[p] or lv.shop_interior[p] or lv.forbidden[p] or lv.objects[p] not in G.FLOOR):
        return False
    r["decisions"] += 1
    if b.experience_level<14:
        from . import kedge30
        if kedge30.equip(d):
            return True
    if b.experience_level < 14:
        # Only a single witnessed fresh wraith, never stale corpses or a mixed pile.
        mid = MON.id_from_name("wraith")
        age = lv.corpses_to_eat.get(p, {}).get(mid)
        below = a.inventory.items_below_me or ()
        if (age is not None and len(below) == 1 and (key, p, age) not in r["meal"]
                and 0 <= b.time - age <= 20 and a._is_corpse_editable(mid, age)
                and below[0].is_corpse() and below[0].monster_id == mid and below[0].count == 1
                and below[0].shop_status == Item.NOT_SHOP and not d.levitating()):
            r["meal"].add((key, p, age))
            a.inventory.eat(below[0])
            return True
        body = MON.body_from_name("wraith")
        points = [q for q, corpses in lv.corpses_to_eat.items()
                  if mid in corpses and 0 <= b.time - corpses[mid] <= 12
                  and int(a.glyphs[q]) == body and lv.objects[q] in G.FLOOR
                  and a._is_corpse_editable(mid, corpses[mid])]
        if points and not d.levitating() and approach(a, r, points, 6, "Fresh wraith for Quest"):
            return True
        doses = quest_gain._gain_doses(a)
        count = sum(int(i.count) for i in doses)
        if doses and (r["dose"] is None or r["dose"] == (int(b.experience_level), count)):
            r["dose"] = int(b.experience_level) + 1, count - 1
            a.inventory.quaff(doses[0], smart=False)
            return True
    elif key == d.portal_level and quest_bell.qualify(a):
        # The existing mission.site has already attempted the visible portal.
        # Only search when none is known. Never infer admission from the return.
        from .glyph import SS
        if not (lv.objects == SS.S_magic_portal).any() and r["sweep"] < 100:
            r["sweep"] += 1
            points = [q for q in zip(*d.portal_candidates().nonzero()) if lv.objects[q] in G.FLOOR]
            return approach(a, r, points, 28, "Quest portal search after return")
        return False
    if b.experience_level >= 14 or key in r["dry"]:
        return False
    first = r["spent"].setdefault(key, int(b.time))
    if b.time - first >= (580 if key == d.portal_level else 360):
        return False
    before, turn, xl = a.step_count, int(b.time), int(b.experience_level)
    d._task("Quest preparation after deep return")

    def stop():
        return (a.current_level().key() != key or a.blstats.time - turn >= 6
                or a.step_count - before >= 32 or a.blstats.experience_level != xl
                or a.blstats.hunger_state != Hunger.NOT_HUNGRY or bool(a.get_visible_monsters())
                or a._hurt_recently(2))

    d.exploration(0).until(a, stop).run()
    if a.step_count == before:
        r["dry"].add(key)
        return False
    return True
