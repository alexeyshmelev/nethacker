"""Change the dig site once if a visible hostile has a clear shot.

Only the actual dig worker calls this module, after all preemptions. No waiting,
blind movement, counterfire, or attempts to walk out of a pit. An observed
ranged hit with real same-floor damage can release one native escape instead.
"""

# In addition to breath attacks in the native 3.6.6 data, these are the
# common armed groups. This is potential fire, never proof of ammunition.
ARCHERS = frozenset(("Woodland-elf", "Green-elf", "Grey-elf", "elf-lord", "Elvenking",
                     "soldier", "sergeant", "lieutenant", "captain", "Uruk-hai",
                     "forest centaur", "plains centaur", "mountain centaur"))
STEPS = tuple((y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x)


def distance(a, b):
    return max(abs(a[0] - b[0]), abs(a[1] - b[1]))


def aligned(a, b):
    dy, dx = abs(a[0] - b[0]), abs(a[1] - b[1])
    return 0 < max(dy, dx) <= 7 and (not dx or not dy or dy == dx)


def _lane(pos, target, lv, G):
    if not aligned(pos, target):
        return False
    n = distance(pos, target)
    dy, dx = (target[0]-pos[0]) // n, (target[1]-pos[1]) // n
    for i in range(1, n):
        v = lv.objects[pos[0]+i*dy, pos[1]+i*dx]
        if v in G.WALL or v in G.DOOR_CLOSED:
            return False
    return True


def _armed(name, recent, data):
    row = data.get(name)
    if not row:
        return False
    # AT_BREA, AT_SPIT and, only after an actual hit, AT_WEAP.
    return name in ARCHERS or any(at[0] in (12, 10) or (recent and at[0] == 254) for at in row[-1])


def _possible_step(d, q, G, reach):
    a = d.agent
    lv, b = a.current_level(), a.blstats
    y, x = q
    h, w = lv.objects.shape
    return (0 <= y < h and 0 <= x < w and reach[q] == 1
            and lv.walkable[q] and not lv.forbidden[q] and not lv.intact_doors[q]
            and q not in lv.stair_destination and q not in lv.altars and q not in lv.sessile
            and not lv.shop[q] and not lv.shop_interior[q] and lv.petrify_until[q] < b.time
            and lv.forbidden_until[q] < b.time and not a.monster_tracker.monster_mask[q]
            and not a.monster_tracker.peaceful_monster_mask[q]
            and lv.objects[q] in G.VISIBLE_FLOOR and a.glyphs[q] == lv.objects[q]
            and a.glyphs[q] == a.last_observation["glyphs"][q] and d._diggable_spot(y, x))


def _choose(pos, shooters, threats, allowed):
    """Clear every current line, keep at least three squares and favor angles
    that are still safe after a pursuer's likely step towards the new site."""
    choices = []
    for dy, dx in STEPS:
        q = pos[0] + dy, pos[1] + dx
        if (any(aligned(q, t) for t in shooters)
                or any(distance(q, t) < min(5, distance(pos, t)) for t in threats)
                or not allowed(q)):
            continue
        def closer(t):
            y, x = t
            return y + int(q[0] > y) - int(q[0] < y), x + int(q[1] > x) - int(q[1] < x)
        future = sum(aligned(q, closer(t)) for t in shooters)
        # For a diagonal shot, moving along the other diagonal can leave
        # two squares of clearance, taking more than one step to line up.
        margin = min(min(abs(q[0]-y), abs(q[1]-x), abs(abs(q[0]-y)-abs(q[1]-x))) for y, x in shooters)
        choices.append((future, -margin, -min(distance(q, t) for t in threats), q))
    return min(choices)[-1] if choices else None


def _escape(d, route, power, pos, near, loss):
    """Use only the existing safe one-turn actions under damaging fire."""
    a = d.agent
    gl, b = a.global_logic, a.blstats
    k = gl.known
    if (not k._in_scope() or route._wish_route_pending(a)
            or (loss < 12 and 2*b.hitpoints > b.max_hitpoints)):
        return None
    def owned(it):
        return (it is not None and it.status != it.CURSED and it.shop_status == it.NOT_SHOP
                and it.is_unambiguous() and any(o is it for o in a.inventory.items)
                and (not it.is_wand() or not power._empty(a, it)))
    def usable(kind, item):
        return owned(item) and k._blocked.get(k._block_key((kind, item, "")), -1) < b.time
    # Do not bring an adjacent stalker down with us.
    if not near and gl.mino._diggable() and d._wet_neighbours(*pos) == 0:
        wand = d._dig_wand()
        if usable("zapdown", wand) and d._wand_escape(wand) is not None:
            return "zapdown", wand
    if (2*b.hitpoints > b.max_hitpoints and 2*loss < b.hitpoints
            or not k._teleport_ok() or getattr(a, "_tele_letter", None) is not None
            or route.tc_known(a)):
        return None
    wand, kind = gl.mino._wand(("teleportation",))
    if kind == "teleportation" and usable("zapself", wand):
        return "zapself", wand
    scroll = k._tele_scroll()
    if usable("read", scroll):
        return "read", scroll
    return None


def before_pick(d, G, amulet, data, route, power):
    a = d.agent
    b, gl, lv = a.blstats, a.global_logic, a.current_level()
    pos = int(b.y), int(b.x)
    key, now = lv.key(), int(b.time)
    state = getattr(d, "_cover29", {})
    if (not d.diving or b.dungeon_number != 0 or not 10 <= b.depth <= 20
            or key != (0, b.depth) or b.level_number != b.depth or d._visit_start[0] != key
            or state.get("turn", -1) >= now or state.get("total", 0) >= 5
            or key in d.undiggable or d._wand_zone() or d.castle.castle_key == key
            or b.prop_mask or b.carrying_capacity > 1 or b.hunger_state >= 3
            or a.character.prop.polymorph or a._terrain_view or d.levitating()
            or d.on_scare_scroll() or a.hands_welded() or lv.shop[pos] or lv.shop_interior[pos]
            or pos in lv.altars or pos in lv.stair_destination or lv.objects[pos] in G.ALTAR
            or "start" in gl.homeward.tries or hasattr(a, "_shrine12")
            or amulet in a.last_observation["inv_glyphs"]):
        return False
    start = int(d._visit_start[1])
    recent = (d.shot_recently() and start < d._ranged_hit_turn <= now
              and now - d._ranged_hit_turn <= 3)
    pit = a.in_pit() or d._in_own_pit() or lv.objects[pos] in G.TRAPS
    moved = (key, "step") in state
    if (pit or moved) and not recent:
        return False
    foes = a.get_visible_monsters()
    if not foes and not recent:
        return False
    if gl.known._unpaid() or gl.mino._prayer_first():
        return False
    threats = [(int(m[1]), int(m[2])) for m in foes]
    near = [m for m, t in zip(foes, threats) if distance(pos, t) <= 1]
    loss = max([int(b.hitpoints)] + [int(h) for t, h in d._hp_history
               if max(start, now-4) <= t <= now]) - int(b.hitpoints)
    if (recent and loss > 0 and (key, "escape") not in state and state.get("items", 0) < 2):
        escape = _escape(d, route, power, pos, near, loss)
        if escape is not None:
            kind, item = escape
            state["turn"] = now
            state["total"] = state.get("total", 0) + 1
            state["items"] = state.get("items", 0) + 1
            state[key, "escape"] = now
            d._cover29 = state
            gl.known._act((kind, item, "COVER ranged hit at dig", (near, "ranged", loss)))
            return True

    if (pit or moved or not threats or now < d._dig_walk_blocked_until
            or b.carrying_capacity or b.hitpoints < 12 or not a.can_engrave()
            or getattr(a, "_beartrap_at", None) == (*key, *pos)
            or any(distance(pos, t) <= 2 for t in threats) or gl.mino._minos()):
        return False
    # If digging has already begun, give up that effort only after an actual
    # hit. Preserve the faster pit-to-hole phase unconditionally.
    mark = getattr(d, "_dig_mark", None)
    if mark and mark[:2] == (key, pos) and not (recent and loss):
        return False
    shooters = []
    for m, t in zip(foes, threats):
        if (m[3].mname == "unknown" or a.glyphs[t] != m[4] or a.glyphs[t] not in G.MONS
                or a.glyphs[t] != a.last_observation["glyphs"][t]
                or not a.monster_tracker.monster_mask[t] or a.monster_tracker.peaceful_monster_mask[t]):
            return False
        if _armed(m[3].mname, recent, data):
            shooters.append(t)
    if not any(_lane(pos, t, lv, G) for t in shooters):
        return False
    # An untracked, unreachable hostile, especially in the dark, is still
    # a reason to keep the current ward. Avoid all such uncertain moves.
    mask = a.monster_tracker
    if int((mask.monster_mask & ~mask.peaceful_monster_mask).sum()) != len(threats):
        return False
    reach = a.bfs()
    q = _choose(pos, shooters, threats, lambda p: _possible_step(d, p, G, reach))
    if q is None:
        return False
    state["turn"] = now
    state["total"] = state.get("total", 0) + 1
    state[key, "step"] = now
    d._cover29 = state
    a.log(f"COVER move before digging D{b.depth} {pos} to {q}, threats {shooters[:4]}, loss {loss}")
    a.move(*q)
    return True
