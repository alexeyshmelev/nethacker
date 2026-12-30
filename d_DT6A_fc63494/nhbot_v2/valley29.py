"""Walk a grounded Castle survivor to a Valley trapdoor after Portico opens.

Use only observed enemies and NetHack 3.6.6 Castle geometry. The approach
uses the existing bridge safety rules. Inside, replan around each blocker.
No control on the far bank, while lifted or during a treasure expedition.
"""
import heapq


DOORS = {(15, 8), (26, 8), (38, 8)}
SECRET = (38, 8)
DROPS = frozenset((x, 8) for x in (40, 44, 48, 52, 55))
ROOMS = frozenset((x, y) for x in (*range(7, 15), *range(27, 38)) for y in range(5, 12))
FLOOR = ROOMS | frozenset((x, 8) for x in range(6, 56))
DIRS = ((1, 0), (1, -1), (1, 1), (0, -1), (0, 1), (-1, 0), (-1, -1), (-1, 1))
MAX_ACTIONS = 104


def dist(p, q):
    return max(abs(p[0] - q[0]), abs(p[1] - q[1]))


def links(p):
    for dx, dy in DIRS:
        q = p[0] + dx, p[1] + dy
        if q not in FLOOR:
            continue
        if dx and dy and (p in DOORS or q in DOORS or p not in ROOMS or q not in ROOMS):
            continue
        yield q


def path(start, goals, blocked, danger, visits):
    """Fixed floor plan, never cut corners through an intact door."""
    cost = {start: 0}
    route = [(0, 0, start, ())]
    serial = 0
    while route:
        total, _, p, steps = heapq.heappop(route)
        if cost.get(p) != total:
            continue
        if p in goals:
            return steps
        for q in links(p):
            if q in blocked or (start[0] < 38 and q[0] < start[0]-1):
                continue
            weight = 10 + 16 * danger.get(q, 0) + 22 * visits.get(q, 0)
            weight += abs(q[1]-8) + (p[0] >= q[0])
            nxt = total + weight
            if nxt < cost.get(q, 10**8):
                serial += 1
                cost[q] = nxt
                heapq.heappush(route, (nxt, serial, q, steps + (q,)))
    return ()


def _hazard(g, q):
    from .castle_logic import to_bot
    from .glyph import G, SS
    a = g.agent
    lv, key = a.current_level(), to_bot(*q)
    if (lv.shop[key] or lv.shop_interior[key] or lv.forbidden[key] or g._boulder(q)
            or lv.petrify_until[key] > a.blstats.time or lv.forbidden_until[key] > a.blstats.time):
        return True
    raw = a.last_observation.get("glyphs")
    if raw is not None and (raw[key] in G.PETS or raw[key] in G.MONS or raw[key] in G.INVISIBLE_MON):
        return True
    for v in (g._glyph(q), g._sym(q)):
        if v in (SS.S_lava, SS.S_pool, SS.S_water):
            return True
        if v in G.TRAPS and not (q in DROPS and v == SS.S_trap_door):
            return True
    return False


def _enemy(g, q):
    """The ordinary visible iterator filters out most of the bridge."""
    from .castle_logic import to_bot
    from .glyph import G, MON
    a, glyph = g.agent, int(g._glyph(q))
    key = to_bot(*q)
    raw = a.last_observation.get("glyphs")
    if (q != g._pos() and glyph in G.MONS and raw is not None and int(raw[key]) == glyph
            and a.monster_tracker.monster_mask[key] and not a.monster_tracker.peaceful_monster_mask[key]):
        return MON.permonst(glyph).mname
    return None


def _safe_beam(g, p):
    from .castle_logic import to_bot
    from .glyph import G
    a = g.agent
    lv, tracker = a.current_level(), a.monster_tracker
    raw = a.last_observation.get("glyphs")
    for x in range(p[0]+1, p[0]+14):
        q = (x, 8)
        key = to_bot(*q)
        if (lv.shop[key] or lv.shop_interior[key] or tracker.peaceful_monster_mask[key]
                or int(g._glyph(q)) in G.PETS or (raw is not None and int(raw[key]) in G.PETS)
                or (g._busy(q) and not _enemy(g, q))):
            return False
    return True


def _scatter(g, p, nearby):
    """Musical fear works on soldiers, unlike Elbereth. A bugle wakes the garrison."""
    from . import opp_items
    from .portico29 import personal
    a, b = g.agent, g.agent.blstats
    if (not nearby or g.tries["scatter"] >= 5 or b.time < g.tries["quiet_until"]
            or b.hitpoints < 30 or b.hunger_state >= 2):
        return None
    for item in a.inventory.items:
        if not personal(item) or not item.objs:
            continue
        horn = (item.is_unambiguous() and item.object in (opp_items.TOOLED_HORN, opp_items.LEATHER_DRUM))
        if not horn and not (set(item.objs) <= opp_items.HORNS
                             and opp_items.instrument_kind(a, item) == "scare"):
            continue
        if any((x-p[0])**2 + (y-p[1])**2 < opp_items.scare_radius2(a, item) for x, y in nearby):
            return "scatter", item
    return None


def _open(g, q, secret):
    """A digging beam razes a secret door. Striking and force bolt break it.
    Knock and opening reveal the door first and unlock it on a second use.
    Kicking a still-hidden door may wound the hero, so prefer a manual search.
    """
    a, t = g.agent, g.tries
    hidden = q == SECRET and secret
    if not hidden and q != SECRET and t["open", q] < 1:
        return "open", q
    if _safe_beam(g, g._pos()):
        for name in ("digging", "striking", "force bolt", "opening", "knock"):
            if t["breach", name, q] >= (2 if name in ("knock", "opening") else 1):
                continue
            if name in ("knock", "force bolt"):
                if g._spell(name, 5):
                    return "breach", (name, None, q)
            elif (it := g._wand(name)) is not None:
                return "breach", (name, it, q)
    if hidden:
        return ("search", q) if t["search", q] < 14 else False
    if t["open", q] < 2:
        return "open", q
    if (a.blstats.time >= getattr(a, "_no_kick_until", -1)
            and a.blstats.hitpoints >= 24 and t["kick", q] < 9):
        return "kick", q
    return False


def plan(g):
    """Called after the original Castle, status, lift, wish and teleport checks.
    None keeps the original plan, False hands control back to defense.
    """
    from .castle_logic import to_bot
    from .glyph import G, SS
    from .portico29 import ZAP_SPOT, BANK, SOLDIER_NAMES
    a, p, t = g.agent, g._pos(), g.tries
    b = a.blstats
    x, y = p
    if g.phase == "wand" or g.loot.acquired or t["valley"] >= MAX_ACTIONS:
        return None
    approach = p in BANK + (ZAP_SPOT, (4, 8), (5, 8))
    if not approach and p not in FLOOR:
        return None
    if p in DROPS:
        return False
    if approach:
        if (g.done or not g._open_now() or b.hitpoints < 38 or g._hp_frac() < 0.6
                or b.armor_class > 3 or b.experience_level < 6 or b.hunger_state >= 2
                or g.dive.shot_recently() or a._hurt_recently(3)
                or "swings itself around you" in (a.message or "") or "cannot escape from" in (a.message or "")):
            return None
        if p in BANK + (ZAP_SPOT,) and g._close():
            return None
        landing = {(i, j) for i in range(5, 10) for j in range(6, 11)}
        danger = {q for q in landing if _enemy(g, q) in SOLDIER_NAMES + ("giant eel", "shark")}
        scattered = _scatter(g, p, danger)
        if scattered:
            return scattered
        if (p == ZAP_SPOT and t["quiet_until"] > b.time + 5 and not g._nearby(p)
                and any(dist(q, (5, 8)) <= 1 for q in danger) and t["wait", p] < 2):
            return "wait", p
        return None
    # Enter the corridor only from a Castle position supported by the map.
    if p == (6, 8) and not g.opened:
        return None
    if b.hunger_state >= 3 or b.hitpoints < 1:
        return False
    if x < 38 and (b.hitpoints < 24 or g._hp_frac() < 0.32 or b.experience_level < 6):
        return False
    if any(v in (a.message or "") for v in ("swings itself around you", "cannot escape from")):
        return False
    close = sorted((i, j) for i in range(x-3, x+5) for j in range(y-3, y+4))
    enemies = {q: name for q in close if (name := _enemy(g, q))}
    if x < 38 and any(name == "minotaur" for name in enemies.values()):
        return False
    current = sum(dist(p, q) <= 1 for q in enemies)
    if x < 38 and (current or sum(dist(p, q) <= 3 for q in enemies) >= 2):
        if (action := _scatter(g, p, enemies)) is not None:
            return action
    # Navigate one room at a time. An occupied far doorway cannot prevent
    # us taking the first step from the bridge to the antechamber.
    if x >= 38:
        goals = {q for q in DROPS if g.dive.castle._tries.get(("lift_plunge", q), 0) < 12}
    else:
        door = next(i for i in (15, 26, 38) if i > x)
        goals = {(door-1, 8)} if p != (door-1, 8) else {(door, 8)}
    if not goals:
        return False
    low = 38 if x >= 38 else x-1
    high = max(x, max(r[0] for r in goals))
    local = {q for q in FLOOR if low <= q[0] <= high}
    blocked = {q for q in local if q != p and (g._busy(q) or _hazard(g, q))}
    visits = {q: t["walk", q] for q in local}
    risk = {q: sum(dist(q, k) <= 1 for k in enemies) for q in local}
    steps = path(p, goals, blocked | (FLOOR - local), risk, visits)
    if not steps:
        # Human soldiers and the court can block a one-square lane. Teleport
        # the hostile, never ourselves. u_teleport_mon works on this level.
        ahead = next((q for q in ((x+i, 8) for i in range(1, 4)) if q in enemies), None)
        if (y == 8 and ahead and t["evict"] < 4 and t["target", ahead] < 2
                and all(g._walkable((i, 8)) for i in range(x+1, ahead[0]))
                and _safe_beam(g, p) and (it := g._wand("teleportation")) is not None):
            return "evict", (it, ahead)
        return False
    nxt = steps[0]
    target = to_bot(*nxt)
    v = g._glyph(nxt)
    if (t["walk", nxt] >= 3 or t["fail", p, nxt] >= 2 or g._busy(nxt)
            or _hazard(g, nxt) or (nxt not in DROPS and risk[nxt] > min(current, 1))):
        return False
    hidden = v in G.WALL and nxt == SECRET
    if nxt in DOORS and (hidden or v in G.DOOR_CLOSED):
        return False if current else _open(g, nxt, hidden)
    visible = (v in G.FLOOR or v in G.DOOR_OPENED or v in G.FOUNTAIN or v == SS.S_throne
               or (v in G.OBJECTS and a.current_level().walkable[target])
               or (nxt in DROPS and v == SS.S_trap_door))
    if not visible or (current and risk[nxt] and nxt[0] <= x):
        return False
    return "walk", nxt


def act(g, action):
    from . import opp_items
    from .castle_logic import to_bot
    a, p, t = g.agent, g._pos(), g.tries
    kind, arg = action
    t["valley"] += 1
    g._mile("valley-" + kind)
    if kind == "scatter":
        t["scatter"] += 1
        t["quiet_until"] = a.blstats.time + 10
        opp_items.play(a, arg, ">")
    elif kind == "evict":
        item, target = arg
        t["evict"] += 1
        t["target", target] += 1
        a.zap(item, "e")
    elif kind == "breach":
        name, item, q = arg
        t["breach", name, q] += 1
        if item is None:
            t[name] += 1
            a.cast(name, (0, 1))
        else:
            a.zap(item, "e")
    else:
        t[kind, arg] += 1
        if kind in ("wait", "search"):
            a.search()
        elif kind == "kick":
            a.kick(*to_bot(*arg))
        elif kind in ("walk", "open"):
            with a.atom_operation():
                a.direction(a.calc_direction(a.blstats.y, a.blstats.x, *to_bot(*arg)))
            if kind == "walk" and g._pos() == p:
                t["fail", p, arg] += 1
        else:
            raise ValueError(kind)
    return True
