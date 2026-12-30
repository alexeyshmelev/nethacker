"""Choose a dig site by the next flood. Cross one verified Medusa channel.

M3 has four connected one-moat dig squares. A flood at either interior
square wets ALL remaining one-moat squares. A flood at an end preserves
the opposite end. Prefer it if no more than one extra move is needed.

M4 has a separate islet with no such square. At its north edge, one moat
tile has four adjacent land exits. Three lead to the hut. A conscious,
unencumbered walker can crawl to one of them (trap.c drown, hack.c
crawl_destination). Payment is real water damage, even on a return.
Only allow an observed, clear crossing when a dry dig is unavailable and
the usual ring, wand, cold, wish and protected inventory routes are absent.
"""
from collections import deque


def near(p):
    y, x = p
    for dy, dx in ((0, 1), (0, -1), (-1, 0), (1, 0), (-1, -1), (1, -1), (-1, 1), (1, 1)):
        yield y + dy, x + dx


def dist(p, q):
    return max(abs(p[0] - q[0]), abs(p[1] - q[1]))


def paths(pos, clear, limit):
    """Shortest verified routes. Never squeeze diagonally through two blockers."""
    todo = deque([pos])
    seen = {pos: ()}
    while todo:
        p = todo.popleft()
        if len(seen[p]) >= limit:
            continue
        for q in near(p):
            if q in seen or not clear(q):
                continue
            if p[0] != q[0] and p[1] != q[1]:
                if not any(r == pos or clear(r) for r in ((p[0], q[1]), (q[0], p[1]))):
                    continue
            seen[q] = seen[p] + (q,)
            todo.append(q)
    return seen


def preserve(routes, sites):
    """Return a path only when the nearest native choice ruins the second dig."""
    if len(sites) < 3 or not sites <= routes.keys():
        return None
    local = min(sites, key=lambda p: (len(routes[p]), p))
    if any(dist(q, local) > 1 for q in sites):
        return None
    # After a flood the hero crawls to a free neighboring tile. Require
    # two open tiles and a connected route from each to the reserve dig.
    options = []
    for p in sites:
        if len(routes[p]) > len(routes[local]) + 1:
            continue
        reserve = {q for q in sites if dist(q, p) > 1}
        if not reserve:
            continue
        exits = set(near(p)) & routes.keys()
        if len(exits) < 2:
            continue
        safe = routes.keys() - {p}
        for q in sorted(reserve):
            back = paths(q, safe.__contains__, 4)
            if exits <= back.keys():
                options.append((len(routes[p]), sum(len(back[r]) for r in exits) / len(exits),
                                -len(exits), p, q))
    if not options:
        return None
    p, q = min(options)[-2:]
    return routes[p], p, q


# Verified fixed-map coordinates converted to NLE (row, column).
LAUNCH = (7, 70)
CHANNEL = (6, 71)
SHORE = frozenset(((5, 71), (5, 72), (6, 72)))
PASS = (4, 72)
HUT = (3, 71)


def _blocked(a, p):
    lv, b = a.current_level(), a.blstats
    y, x = p
    h, w = lv.objects.shape
    return (not 0 <= y < h or not 0 <= x < w or lv.shop[p] or lv.shop_interior[p]
            or lv.forbidden[p] or lv.forbidden_until[p] >= b.time or lv.petrify_until[p] >= b.time
            or p in lv.sessile or p in lv.stair_destination or lv.intact_doors[p])


def _creature(a, p):
    from .glyph import G
    return (a.monster_tracker.monster_mask[p] or a.monster_tracker.peaceful_monster_mask[p]
            or a.glyphs[p] in G.PETS or a.glyphs[p] in G.MONS or a.glyphs[p] in G.INVISIBLE_MON)


def _floor(d, p):
    from .dive_logic import PLAIN_FLOOR
    a = d.agent
    lv = a.current_level()
    return (not _blocked(a, p) and not _creature(a, p) and lv.walkable[p]
            and lv.objects[p] in PLAIN_FLOOR and a.glyphs[p] in PLAIN_FLOOR
            and d._map_char(*p) == ".")


def _channel_open(d, pos):
    from .glyph import SS
    a = d.agent
    lv = a.current_level()
    wet = (SS.S_pool, SS.S_water)
    if (d._map_char(*CHANNEL) != "}" or _blocked(a, CHANNEL)
            or lv.objects[CHANNEL] not in wet or a.glyphs[CHANNEL] not in wet):
        return False
    if any(_creature(a, (y, x)) for y in range(4, 9) for x in range(69, 74)
           if (y, x) != pos):
        return False
    # A missing or transformed shore tile changes the distribution. No
    # plunge until all four exits and every other neighbor agree.
    for q in near(CHANNEL):
        if q == LAUNCH and pos == LAUNCH:
            continue
        if q in SHORE or q == LAUNCH:
            if not _floor(d, q):
                return False
        elif a.glyphs[q] not in wet or lv.objects[q] not in wet:
            return False
    return (_floor(d, PASS) and d._map_char(*HUT) == "." and not _blocked(a, HUT)
            and not _creature(a, HUT) and lv.objects[HUT] not in wet and a.glyphs[HUT] not in wet)


def _save(a):
    import nle.nethack as nh
    labels = getattr(a, "_earth29_proven", frozenset())
    for i in a.inventory.items:
        if i.category == nh.SCROLL_CLASS and any(int(g) in labels for g in i.glyphs):
            return True
        if i.is_unambiguous() and i.object.name in (
                "earth", "teleportation", "levitation", "water walking boots", "magical breathing",
                "full healing", "scare monster", "taming", "genocide", "wishing"):
            return True
    return False


def plan(d, max_wet):
    """Called at the same decision point in both sides of the pick-axe dive."""
    if not max_wet or not d.diving or not d.on_medusa_level():
        return None
    from . import homeward, mission, power_route, utils
    from .glyph import G, Hunger
    a = d.agent
    lv, b, p = a.current_level(), a.blstats, a.character.prop
    pos = int(b.y), int(b.x)
    s = getattr(d, "_fjord29", {})
    if (b.dungeon_number != 0 or not 21 <= b.depth <= 28 or b.level_number != b.depth
            or lv.key() != (0, b.depth) or d.castle.castle_key == lv.key() or lv.key() in d.undiggable
            or b.prop_mask or p.blind or p.hallu or p.stoned or p.confusion or p.stun or p.polymorph
            or b.hitpoints < 18 or b.hitpoints * 2 < b.max_hitpoints or b.hunger_state >= Hunger.WEAK
            or b.carrying_capacity > 1 or d.levitating() or a.in_pit() or d._in_own_pit() or a.hands_welded()
            or _blocked(a, pos) or lv.objects[pos] in G.TRAPS or d._map_char(*pos) != "."
            or a._hurt_recently(2) or d.shot_recently() or d._near_hostiles(2) or d._deep_on_scare()
            or d.on_scare_scroll() or d._eel_hold_escape_due() or utils.any_in(a.glyphs, G.SWALLOW)
            or b.time < max(d._dig_walk_blocked_until, d._dig_blocked_until)
            or d.digging_tool() is None or d._dig_wand() is not None or d._cold_item() is not None
            or getattr(d, "_lift", None) is not None or hasattr(a, "_shrine12")
            or "start" in a.global_logic.homeward.tries or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or not mission.can_use_route(a) or power_route._wish_route_pending(a) or power_route.tc_known(a)
            or s.get("done") or s.get("level", lv.key()) != lv.key()
            or s.get("moves", 0) >= 8 or s.get("step") == a.step_count or b.time - s.get("start", b.time) > 14
            or getattr(d, "_causeway29", {}).get("cast") or d._known_dry_on_foot()):
        return None
    mark = getattr(d, "_dig_mark", None)
    if mark and mark[:2] == (lv.key(), pos):
        return None
    avoid = d._eel_reach()
    if pos in avoid:
        return None
    variant = d._medusa_variant_name()

    def clear(q):
        return q not in avoid and _floor(d, q)

    if variant == "medusa-3" and max_wet == 1 and not s.get("channel"):
        if getattr(a, "_earth29_proven", ()) or any(i.is_unambiguous() and i.object.name == "earth"
                                                   for i in a.inventory.items):
            return None
        if (a.inventory.engraving_below_me or "").lower() == "elbereth":
            return None
        routes = paths(pos, clear, 5)
        sites = {q for q in routes if d._wet_neighbours(*q) == 1 and d._diggable_spot(*q, max_wet=1)}
        keep = preserve(routes, sites)
        if keep is None:
            return None
        walk, goal, spare = keep
        if not walk or walk[0] in s.get("visited", ()):
            return None
        distmap = a.bfs()
        if distmap[walk[0]] != 1 or distmap[goal] != len(walk):
            return None
        return "edge", walk[0], goal, spare

    if variant != "medusa-4" or d._lift_ring() is not None:
        return None
    if pos in SHORE and s.get("channel"):
        # A wall can hide the hut at first. The ordinary dig logic takes
        # over as soon as it sees the dry floor.
        path = paths(pos, clear, 3).get(PASS)
        if path and a.bfs()[path[0]] == 1:
            return "north", path[0], PASS, HUT
        return None
    if (max_wet < 2 or b.carrying_capacity or b.hitpoints * 3 < 2 * b.max_hitpoints
            or s.get("channel", 0) >= 2 or _save(a) or not _channel_open(d, pos)
            or any(q in avoid for q in SHORE | {CHANNEL, LAUNCH, PASS})):
        return None
    if pos == LAUNCH:
        return "channel", CHANNEL, LAUNCH, HUT
    if s.get("channel"):
        return None
    path = paths(pos, clear, 5).get(LAUNCH)
    if path and path[0] not in s.get("visited", ()) and a.bfs()[path[0]] == 1:
        return "approach", path[0], LAUNCH, HUT
    return None


def act(d, decision):
    a, b = d.agent, d.agent.blstats
    pos = int(b.y), int(b.x)
    name, nxt, goal, reserve = decision
    s = d.__dict__.setdefault("_fjord29", dict(level=a.current_level().key(), start=int(b.time)))
    s["step"] = a.step_count
    s["moves"] = s.get("moves", 0) + 1
    s.setdefault("visited", set()).add(pos)
    a.log(f"FJORD DIVE {name} at={pos} to={nxt} goal={goal} reserve={reserve} hp={b.hitpoints} t={b.time}")
    if name == "channel":
        # There may be a return to the same bank. Agent.move would
        # interpret any unplanned landing as an error.
        before = int(b.time)
        s["channel"] = s.get("channel", 0) + 1
        with a.atom_operation():
            a.direction(a.calc_direction(*pos, *nxt))
        now = int(a.blstats.y), int(a.blstats.x)
        if now not in SHORE and (now != LAUNCH or a.blstats.time <= before
                                 or "try to crawl out" not in a.message):
            s["done"] = True
        attempt = s["channel"]
        a.log(f"FJORD DIVE landed={now} try={attempt} hp={a.blstats.hitpoints}")
    else:
        a.move(*nxt)
