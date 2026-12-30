"""Short-horizon escape for the Medusa islands, intervening mazes and west Castle.
All evidence is ordinary observation, inventory or persistent terrain memory.
"""
from collections import deque


def distance(p, q):
    return max(abs(int(p[0]) - int(q[0])), abs(int(p[1]) - int(q[1])))


def first_step(start, edges, goals, threats, limit):
    """Choose one step, charging time for the final descent and avoiding interceptions.

    A hole can drop the hero the instant it is entered. Stairs need another
    action. A pursuer can move faster than the hero. Prune paths that stop
    within its approach radius. Rebuild the graph after every move.
    """
    if start in goals:
        return "down", start
    frontier = deque([(start, None, 0)])
    seen = {start}
    best = None
    while frontier:
        p, first, elapsed = frontier.popleft()
        if elapsed >= limit:
            continue
        for q in sorted(edges(p)):
            if q in seen:
                continue
            seen.add(q)
            move = first if first is not None else q
            steps = elapsed + 1
            near = min((distance(q, t) for t in threats), default=99)
            is_fall = goals.get(q) == "fall"
            if near <= (3 * steps + 1) // 2 and not (is_fall and steps == 1):
                continue
            if q in goals:
                cost = steps + int(not is_fall)
                rank = (cost, not is_fall, -near, move)
                if best is None or rank < best:
                    best = rank
            else:
                frontier.append((q, move, steps))
    if best is None:
        return None
    return ("fall" if goals.get(best[-1]) == "fall" else "move"), best[-1]


def region(depth, medusa, below, bottom, west, heard, deeper_known):
    """A west landing at possible Castle depth is ambiguous. Never force a pit there."""
    if bottom or depth == 29:
        return "castle"
    if medusa:
        return "island"
    if not below:
        return "approach"
    if depth < 25 or deeper_known:
        return "maze"
    if heard or west:
        return "uncertain"
    return "maze"


def signature(get):
    """A map can reveal the two parallel moats and dry strip of the Castle.

    get returns W for water, B for a wall, D for dry floor or ? for anything
    else. Require both flanks, both long moats and central wall bands. A
    mass of ocean tiles alone often means Medusa.
    """
    for y, dy in ((1, 1), (15, -1)):
        for xs in ((10, 13, 16, 20, 24), (38, 42, 46, 49, 52)):
            if sum(get(x, y) == "W" for x in xs) < 4:
                return False
            if sum(get(x, y + dy) == "B" for x in xs) < 3:
                return False
    return sum(get(x, 0) == "D" for x in (11, 18, 30, 45, 50)) >= 3


def observe(castle):
    a, d = castle.agent, castle.dive
    b = a.blstats
    if (castle.castle_key is not None or not d.diving or b.dungeon_number != 0
            or b.level_number != b.depth or not 25 <= b.depth <= 28
            or b.x > 9 or a.character.prop.hallu or a.character.prop.blind):
        return
    lv = a.current_level()
    if lv.key() != (0, b.depth):
        return
    from .castle_logic import to_bot
    from .glyph import G, SS

    def get(x, y):
        p = to_bot(x, y)
        t = lv.objects[p]
        if t in (SS.S_pool, SS.S_water):
            return "W"
        if t in G.WALL:
            return "B"
        if t in (SS.S_room, SS.S_darkroom):
            return "D"
        return "?"

    if signature(get):
        d.undiggable.add(lv.key())
        if d.medusa_level == lv.key():
            d.medusa_level = None
        pending = getattr(d, "_lift_known", {}).get(lv.key())
        if pending and pending.get("state") in ("rings", "on", "listen"):
            pending["state"] = "done"
        castle.on_bottom(lv.key())
        castle._log("BRISK mapped double moat")


def _exit(d, threats, limit):
    from .glyph import G, SS
    a = d.agent
    lv, b = a.current_level(), a.blstats
    start = int(b.y), int(b.x)
    if a.in_pit() or d._in_own_pit() or b.carrying_capacity > 1:
        return None
    key = lv.key()
    goals = {}
    h, w = lv.objects.shape
    for y in range(max(start[0] - limit, 0), min(start[0] + limit + 1, h)):
        for x in range(max(start[1] - limit, 0), min(start[1] + limit + 1, w)):
            p = y, x
            t = lv.objects[p]
            if t in (SS.S_trap_door, SS.S_hole) and (key, p) not in d._dead_traps:
                goals[p] = "fall"
            elif (t in G.STAIR_DOWN and d._stairs_ok(lv, y, x)
                  and d._avoid_stairs_until.get((key, p), -1) <= b.time):
                goals[p] = "stairs"
    if not goals:
        return None
    dis = a.bfs()

    def edges(p):
        for y, x in a.neighbors(*p, shuffle=False):
            q = int(y), int(x)
            if (lv.shop[q] or lv.forbidden[q] or lv.forbidden_until[q] >= b.time
                    or a.monster_tracker.monster_mask[q] or a.glyphs[q] in G.BOULDER
                    or a.glyphs[q] in G.PETS):
                continue
            if goals.get(q) != "fall":
                if dis[q] < 0 or not lv.walkable[q]:
                    continue
                if p == start and dis[q] != 1:
                    continue
            if p[0] != y and p[1] != x:
                if lv.intact_doors[p] or lv.intact_doors[q]:
                    continue
                if not lv.walkable[p[0], x] and not lv.walkable[y, p[1]]:
                    continue
            yield q

    return first_step(start, edges, goals, threats, limit)


def _own(it):
    from .item import Item
    return it is not None and it.shop_status == Item.NOT_SHOP and it.status != Item.CURSED


def _wand(m, *names):
    for name in names:
        it, _ = m._wand((name,))
        if _own(it):
            return it
    return None


def _castable(a, name, power, max_fail):
    from .glyph import Hunger
    b, c = a.blstats, a.character
    p = c.prop
    return (getattr(c, "known_spells", {}).get(name)
            and c.spell_fail_chance.get(name, 1) <= max_fail
            and b.energy >= power and b.hunger_state < Hunger.WEAK
            and b.carrying_capacity < 2 and b.time < 19980
            and not (p.hallu or p.stun or p.confusion or p.polymorph or p.blind)
            and b.time >= getattr(a, "_cast_refused_until", -1)
            and a._last_turn - a.last_cast_fail_turn.get(name, -1000) >= 2)


def _line(a, q):
    """No pet, peaceful, shop or intervening body on an aimed beam."""
    from .glyph import G
    b, lv = a.blstats, a.current_level()
    start = int(b.y), int(b.x)
    n = distance(start, q)
    dy, dx = q[0] - start[0], q[1] - start[1]
    if not 1 <= n <= 6 or (dx and dy and abs(dx) != abs(dy)):
        return None
    dy, dx = int(dy // n), int(dx // n)
    h, w = lv.objects.shape
    for k in range(1, 14):
        y, x = start[0] + k * dy, start[1] + k * dx
        if not (0 <= y < h and 0 <= x < w):
            break
        if (lv.shop[y, x] or a.monster_tracker.peaceful_monster_mask[y, x]
                or a.glyphs[y, x] in G.PETS):
            return None
        if k < n and (a.monster_tracker.monster_mask[y, x] or not lv.walkable[y, x]):
            return None
    return dy, dx


def _scare(m, zone, positions):
    """Through walls, before a hidden monster can interrupt the first dig."""
    from . import opp_items
    a = m.agent
    b = a.blstats
    key = a.current_level().key()
    if m._blows.get(key) or key in getattr(m.dive, "_deep_blows", {}):
        return None
    for it, radius in m._instruments().get("scare", []):
        if not _own(it):
            continue
        # Avoid any possible drum of earthquake and the Castle garrison.
        if not it.is_unambiguous() and not set(it.objs) <= opp_items.HORNS:
            continue
        if it.is_unambiguous() and it.object.name not in ("tooled horn", "leather drum"):
            if it.object.name != "bugle" or zone != "maze":
                continue
        if any((y - b.y)**2 + (x - b.x)**2 < radius for y, x in positions):
            return "horn", it
    return None


def _support(a, m, used):
    import nle.nethack as nh
    from .character import Character
    c = a.character
    b = a.blstats
    items = list(a.inventory.items)
    wrapped = any(it.equipped and "mummy wrapping" in (it.text or "") for it in items)
    invisible = wrapped or getattr(a, "_cfp_invis", False)
    if not invisible and "hide" not in used:
        item = _wand(m, "make invisible")
        if item is not None:
            return "hide", item
    if "quick" not in used and c.role not in (Character.MONK, Character.SAMURAI, Character.BARBARIAN,
                                             Character.VALKYRIE, Character.ARCHEOLOGIST):
        item = _wand(m, "speed monster")
        if item is not None:
            return "quick", item
    for it in items:
        if not (_own(it) and it.is_unambiguous() and it.category == nh.POTION_CLASS):
            continue
        if it.object.name == "speed" and "haste" not in used:
            return "haste", it
        if it.object.name == "invisibility" and not invisible and "vanish" not in used:
            return "vanish", it
    if ("protect" not in used and c.role == Character.MONK and b.armor_class >= -2
            and _castable(a, "protection", 5, 0.20)):
        return "protect", None
    return None



def narrow_freeze(d, cold, done):
    """Prioritize one real flood source over unseen terrain hidden by a raven."""
    if d._medusa_variant_name() != "medusa-3":
        return None
    from .glyph import SS
    a = d.agent
    lv, b = a.current_level(), a.blstats
    wet = []
    for y, x in a.neighbors(b.y, b.x, shuffle=False):
        if (lv.objects[y, x] in (SS.S_pool, SS.S_water)
                or a.glyphs[y, x] in (SS.S_pool, SS.S_water)
                or (lv.objects[y, x] == -1 and d._map_char(y, x) == "}")):
            wet.append((y, x))
    if len(wet) != 1:
        return None
    y, x = wet[0]
    delta = (int(y - b.y), int(x - b.x))
    if delta in done:
        return None
    return "freeze", (cold, a.calc_direction(b.y, b.x, y, x), delta)


def _ray(d, m, target, mino, counts):
    """Use targeted displacement or sleep. Never aim at a warning."""
    from .character import Character
    a = d.agent
    y, x = int(target[1]), int(target[2])
    if a.monster_tracker.peaceful_monster_mask[y, x]:
        return None
    delta = _line(a, (y, x))
    if delta is None:
        return None
    if not mino:
        wand = _wand(m, "teleportation")
        if wand is not None and counts.get("evict", 0) < 2:
            return "evict", (wand, delta)
    # A reflected sleep ray is safe for a Monk, who has intrinsic sleep resistance.
    if (a.character.role == Character.MONK and counts.get("sleep", 0) < 3
            and not (int(getattr(target[3], "mresists", 0) or 0) & 4)
            and _castable(a, "sleep", 5, 0.35)):
        return "sleep", delta
    if mino and target[0] >= 3 and not counts.get("slow"):
        if _wand(m, "teleportation", "sleep", "polymorph") is None:
            slow = _wand(m, "slow monster")
            if slow is not None:
                return "slow", (slow, delta)
    return None


def plan(d):
    a = d.agent
    b = a.blstats
    if not (d.diving and b.dungeon_number == 0 and b.level_number == b.depth and 21 <= b.depth <= 29):
        return None
    visit, turn = d._visit_start
    if visit != (0, b.depth) or not 0 <= b.time - turn <= 38:
        return None
    from . import utils
    from .glyph import G, Hunger
    from . import homeward
    import nle.nethack as nh
    m = d.mino_guard
    p, lv = a.character.prop, a.current_level()
    key = lv.key()
    if (key != (0, b.depth) or b.hunger_state >= Hunger.WEAK or p.hallu or p.stun or p.blind
            or p.confusion or p.polymorph or p.stoned or d.castle._floating()
            or utils.any_in(a.glyphs, G.SWALLOW) or lv.shop[b.y, b.x] or lv.shop_interior[b.y, b.x]
            or hasattr(a, "_shrine12") or "start" in a.global_logic.homeward.tries
            or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or d._eel_hold_escape_due() or m._prayer_first()):
        return None
    state = getattr(d, "_brisk", {})
    counts = state.get(key, {})
    if counts.get("total", 0) >= 10 or state.get("stamp") == (key, b.time, b.y, b.x):
        return None
    start = int(b.y), int(b.x)
    vk, pos = d._visit_pos
    west = vk != key or pos is None or pos[1] <= 9
    bottom = d.castle.castle_key
    zone = region(b.depth, d.on_medusa_level(), d.below_medusa(),
                  bottom == key or key in d.undiggable, west, key in d._door_heard,
                  bottom and bottom[0] == 0 and bottom[1] > key[1])
    if zone == "castle" and b.x > 12:
        return None
    # Stay off other floors unless the appearance of a strong monster or a
    # high-level warning makes even an unclassified landing urgent.
    high = nh.GLYPH_WARNING_OFF + 3
    warnings = [(int(y), int(x)) for y, x in zip(*((a.glyphs >= high)
                & (a.glyphs < nh.GLYPH_WARNING_OFF + nh.WARNCOUNT)).nonzero())
                if distance(start, (y, x)) <= 6]
    minos = m._minos()
    if minos:
        m._note()
    awake = [row for row in minos if not m._frozen(row)]
    if minos and not awake:
        return None
    if zone == "approach" and not (awake or warnings):
        return None
    monsters = sorted((distance(start, (row[1], row[2])), i, row)
                      for i, row in enumerate(a.get_visible_monsters())
                      if not a.monster_tracker.peaceful_monster_mask[row[1], row[2]]
                      and a.glyphs[row[1], row[2]] not in G.PETS)
    danger = warnings + [(int(t[1]), int(t[2])) for _, _, t in monsters]
    danger += [(int(t[1]), int(t[2])) for t in awake]
    near = min((distance(start, q) for q in danger), default=99)
    is_maze = zone == "maze"
    if is_maze or zone == "approach":
        escape = _exit(d, danger, 3)
        if escape and escape[0] in ("down", "fall"):
            return escape if counts.get(escape[0], 0) < 2 else None
    else:
        escape = None

    # A single-action hole beats blind fighting. A known Castle, ambiguous
    # west landing, wet square or staircase is never force-drilled.
    dig = d._dig_wand()
    if (is_maze and _own(dig) and d._wand_escape(dig) is not None
            and not d._wet_neighbours(*start) and counts.get("zap", 0) < 2):
        return "zap", dig
    if awake:
        # Keep the older guard in control of most visible encounters.
        if (len(awake) != 1 or d.on_scare_scroll() or d._dig_wand() is not None and not m._castle_evidence()
                or (awake[0][0] <= 1 and _own(m._scroll("taming")))):
            return None
        if _wand(m, "teleportation", "sleep") is not None:
            return None
        return _ray(d, m, awake[0], True, counts)

    if escape and counts.get("move", 0) < 3:
        return escape
    if b.hitpoints < max(12, b.max_hitpoints // 4):
        return None
    ward = (a.inventory.engraving_below_me or "").lower() == "elbereth"
    if zone == "island" and d._dig_wand() is not None and d._medusa_zap_ready():
        return None
    if d.on_scare_scroll():
        return None

    if monsters and monsters[0][0] <= 2 and (zone in ("castle", "uncertain") or a._hurt_recently(2)):
        dist, _, t = monsters[0]
        if (not ward or d._melee_ignores_elbereth(t[3])) and getattr(t[3], "mlevel", 0) >= 6:
            # At the Castle the level is no-teleport for the hero, but
            # teleporting the attacker itself can still work.
            beam = _ray(d, m, t, False, counts)
            if beam is not None:
                return beam
    if danger and not ward and not counts.get("horn") and not minos and (warnings or near <= 4):
        scare = _scare(m, zone, danger)
        if scare:
            return scare

    if near <= 2 or a._hurt_recently(2) or a.in_pit() or d._in_own_pit():
        return None
    if zone == "uncertain" and b.x <= 9 and not counts.get("map") and b.time - turn <= 4:
        for it in a.inventory.items:
            if (_own(it) and it.is_unambiguous() and it.category == nh.SCROLL_CLASS
                    and it.object.name == "magic mapping" and key not in getattr(d, "_magic_mapped", set())):
                return "map", it

    # Last opportunity for known protection before a long dig or a ring trial.
    # Do this once per run, with a second layer only on a different floor.
    if (not counts.get("support") and b.time - turn <= 3 and zone != "approach"
            and not d.levitating() and not (zone == "island" and d._wet_neighbours(*start) == 1
                                          and d._cold_item() is not None)):
        support = _support(a, m, state.get("used", set()))
        if support:
            return support

    # Once on a filler floor, spending dozens of turns resting gives even
    # distant pursuers time to arrive. Once hurt, get out on a dry square.
    if (is_maze and not monsters and b.hitpoints < 0.60 * b.max_hitpoints
            and b.time >= d._dig_blocked_until and not d.weld_hold() and counts.get("drill", 0) < 3
            and d._diggable_spot(*start) and not d._wet_neighbours(*start)):
        tool = d.digging_tool()
        if tool is not None and tool.equipped and _own(tool):
            return "drill", tool
    return None


def act(d, choice):
    from nle.nethack import actions as A
    a, m = d.agent, d.mino_guard
    key, b = a.current_level().key(), a.blstats
    state = d.__dict__.setdefault("_brisk", {})
    counts = state.setdefault(key, {})
    kind, arg = choice
    counts["total"] = counts.get("total", 0) + 1
    counts[kind] = counts.get(kind, 0) + 1
    state["stamp"] = key, b.time, b.y, b.x
    if kind in ("hide", "quick", "protect", "vanish", "haste"):
        counts["support"] = True
        state.setdefault("used", set()).add(kind)
    a.log(f"BRISK {kind} D{b.depth} T{b.time} at {(b.y, b.x)} hp {b.hitpoints}/{b.max_hitpoints}")
    if kind == "move":
        a.move(*arg)
    elif kind in ("fall", "down"):
        with a.atom_operation():
            a.direction(">" if kind == "down" else a.calc_direction(b.y, b.x, *arg))
    elif kind == "zap":
        d._escape_act(("zap", arg))
    elif kind in ("hide", "quick", "evict", "slow"):
        if kind in ("hide", "quick"):
            wand, direction = arg, "."
        else:
            wand, (dy, dx) = arg
            direction = a.calc_direction(b.y, b.x, b.y + dy, b.x + dx)
        a.zap(wand, direction)
        if "Nothing happens" in (a.message or "") or "You wrest" in (a.message or ""):
            a.inventory.empty_wands.add(wand.text)
        a.inventory.items.update(force=True)
    elif kind == "horn":
        m._act(("horn", (arg, "e"), "warning before a long dig"))
    elif kind in ("haste", "vanish"):
        a.inventory.quaff(arg)
    elif kind == "map":
        d.__dict__.setdefault("_magic_mapped", set()).add(key)
        m._act(("read", arg, "resolve an uncertain west landing"))
    elif kind == "drill":
        d.dig_with_tool(arg)
    elif kind == "sleep":
        a.cast("sleep", arg)
        m._note()
    elif kind == "protect":
        def answer():
            letter = a.character.known_spells["protection"]
            lines = a.single_popup or []
            if any(row.startswith(letter + " - ") and "protection" in row for row in lines):
                yield letter
            elif lines:
                yield A.Command.ESC
        with a.atom_operation():
            a.step(A.Command.CAST, answer())


def strategy(d):
    from .strategy import Strategy

    def f():
        choice = plan(d)
        if choice is None:
            yield False
            return
        yield True
        key = d.agent.current_level().key()
        # A step onto a hole sometimes evades the trap. If still on it,
        # request descent instead of stepping off and back on repeatedly.
        for _ in range(4):
            step = d.agent.step_count
            act(d, choice)
            if (choice[0] not in ("move", "fall") or d.agent.step_count == step
                    or d.agent.current_level().key() != key):
                return
            choice = plan(d)
            if not choice or choice[0] not in ("move", "fall", "down"):
                return

    return Strategy(f)
