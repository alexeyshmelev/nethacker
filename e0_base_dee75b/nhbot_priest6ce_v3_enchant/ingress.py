"""Route a witnessed moat, including one real horizontal breach when needed.

All coordinates come from the current public terrain. Unknown cells never
become path segments. A candidate inner floor is only a place to investigate.
"""
from functools import lru_cache
from heapq import heappop, heappush
import re

DIRS = ((0, 1), (0, -1), (-1, 0), (1, 0))
DRY = frozenset(("dry", "board", "ladder", "portal"))


def next_action(start, chart, explicit, visited, can_lift, can_dig, survey):
    """Pure weighted path search. Return the next edge and the intended goal."""
    wet = {p for p, k in chart.items() if k == "water"}
    if not explicit and (not survey or len(wet) < 8):
        return None

    @lru_cache(None)
    def surrounded(p):
        # A cell can be a candidate on any observed island bounded by
        # three or more independently seen sides. This is not a map match.
        n = 0
        for dy, dx in DIRS:
            for i in range(1, 6):
                q = p[0] + dy * i, p[1] + dx * i
                if q in wet:
                    n += 1
                    break
        return n

    heap = [(0, start, start, False)]
    dist = {(start, False): 0}
    answers = []
    while heap:
        cost, pos, first, dug = heappop(heap)
        if cost > 95 or cost != dist[pos, dug]:
            continue
        if pos != start:
            if pos in explicit:
                return first, pos
            kind = chart.get(pos)
            if (survey and not explicit and kind in ("dry", "board") and pos not in visited
                    and surrounded(pos) >= 3):
                answers.append((4 - surrounded(pos), int(kind == "board"), cost, first, pos))
        for dy, dx in DIRS:
            q = pos[0] + dy, pos[1] + dx
            kind = chart.get(q)
            edge = q if pos == start else first
            breach = False
            if kind == "wall":
                # Never attempt a boundary wall from the wrong side of a
                # pool. A dry far side or an unknown frontier is permissible,
                # never a second wall, denied cell, trap or further water.
                far = q[0] + dy, q[1] + dx
                back = chart.get(far)
                if (dug or not can_dig or not can_lift or len(wet) < 8 or pos not in wet
                        or back not in DRY | {"unknown"} or surrounded(q) < 3):
                    continue
                if back == "unknown":
                    if survey and not explicit:
                        answers.append((2, 0, cost + 10, edge, q))
                    continue
                breach = True
                weight = 10
            elif kind in ("water", "board"):
                if not can_lift:
                    continue
                weight = 3
            elif kind in ("dry", "ladder") or (kind == "portal" and q in explicit):
                weight = 1
            else:
                continue
            new = cost + weight
            state = q, dug or breach
            if new < dist.get(state, 999):
                dist[state] = new
                heappush(heap, (new, q, edge, state[1]))
    return min(answers)[-2:] if answers else None


def remember(route, dive, prev):
    # A quiet ordinary floor can conceal a portal. An attempted step is
    # never enough. Require fresh native activation and an actual transition.
    from . import tome
    a = dive.agent
    pending = getattr(route, "probing", None)
    if pending is None:
        return
    old, pos, target, tick, steps, history = pending
    b, key = a.blstats, a.current_level().key()
    if (key == old and tome.here(a) == pos and a.step_count <= steps + 12 and b.time <= tick + 3):
        return
    route.probing = None
    if (key == old or old[0] != 1 or key[0] != 1 or not 1 <= key[1] < old[1]
            or prev != (old, pos) or route.entry or not 0 < a.step_count - steps <= 12
            or not 0 <= b.time - tick <= 3 or tome.gap(pos, target) != 1 or not tome.ready(a)):
        return
    text = " ".join(list(a._message_history[history:]) + [a.message or ""])
    if "You activated a magic portal!" in text and "fall through" not in text:
        route.entry = key, tome.here(a), old
        a.log("BOOK previously hidden portal activated and transition observed")


def step(route, dive, have):
    from . import power, power_route, tome, utils
    from .glyph import G, SS
    from .item import Item
    import nle.nethack as nh
    a = dive.agent
    b, lv = a.blstats, a.current_level()
    key, pos = lv.key(), tome.here(a)
    if (key[0] != 1 or (not route.entry and (have or not 15 <= key[1] <= 22))
            or route.pending or getattr(route, "probing", None)
            or route.budgets.get(("island", key), 0) >= 120 or a.hands_welded() or a.no_free_hand()
            or b.carrying_capacity or a.get_visible_monsters() or a._hurt_recently(4) or a.in_pit()
            or b.hitpoints < max(65, b.max_hitpoints * 0.75) or not tome.ready(a)):
        return False

    water = utils.isin(lv.objects, tome.WET)
    annulus = int(water.sum()) >= 8
    outward = route.entry and have and key == route.entry[0]
    if route.entry:
        if not route.entry[0][1] - 2 <= key[1] <= route.entry[0][1]:
            return False
        marker = SS.S_dnladder if have else SS.S_upladder
        goals = {route.entry[1]} if outward else set(zip(*(lv.objects == marker).nonzero()))
    else:
        goals = {p for p in zip(*(lv.objects == SS.S_magic_portal).nonzero()) if (key, p) not in route.failed}
    if pos in goals or (not annulus and not goals) or (outward and tome.gap(pos, route.entry[1]) <= 1):
        return False

    def proper(i):
        return (i.shop_status == Item.NOT_SHOP and i.is_unambiguous()
                and i.status in (Item.BLESSED, Item.UNCURSED)
                and power_route.buc_known(i) and not power_route.known_cursed(i))

    items = list(a.inventory.items)
    rings = [i for i in items if i.category == nh.RING_CLASS and i.is_unambiguous()
             and i.object.name == "levitation" and i.shop_status == Item.NOT_SHOP
             and i.status in (Item.BLESSED, Item.UNCURSED)]
    floating = bool(b.prop_mask & nh.BL_MASK_LEV)
    ring = next((i for i in rings if bool(i.equipped) == floating), None)
    can_lift = bool(ring and proper(ring))
    tool = next((i for i in items if proper(i) and i.object.name == "pick-axe"), None)

    def wand(name):
        return next((i for i in items if i.is_wand() and proper(i) and i.object.name == name
                     and re.search(r"[(][0-9]+:[1-9][0-9]*[)]$", i.text or "") and not power._empty(a, i)), None)

    ray = wand("digging")
    can_dig = ((tool is not None or ray is not None) and b.time >= getattr(dive, "_dig_blocked_until", 0)
               and route.budgets.get(("dig", key), 0) < 6)
    allowed = (~lv.shop & ~lv.shop_interior & ~lv.forbidden & (lv.forbidden_until <= b.time)
               & (lv.petrify_until <= b.time) & ~a.monster_tracker.monster_mask
               & ~utils.isin(a.glyphs, G.PETS, G.BOULDER, G.INVISIBLE_MON))
    chart = {}
    visited = set()
    for y, x in zip(*allowed.nonzero()):
        p = int(y), int(x)
        tile = int(lv.objects[p])
        if lv.was_on[p]:
            visited.add(p)
        if tile in tome.WET:
            chart[p] = "water"
        elif tile in G.FLOOR or tile in G.DOOR_OPENED:
            chart[p] = "dry"
        elif tile in G.STAIR_UP or tile in G.STAIR_DOWN:
            chart[p] = "ladder"
        elif tile == SS.S_magic_portal:
            chart[p] = "portal"
        elif tile == SS.S_squeaky_board:
            chart[p] = "board"
        elif tile == -1:
            chart[p] = "unknown"
        elif tile in G.WALL and int(a.glyphs[p]) in G.WALL and route.budgets.get(("break", key, p), 0) < 3:
            chart[p] = "wall"
    if outward and chart.get(route.entry[1]) in ("dry", "portal", "unknown"):
        chart[route.entry[1]] = "portal"
    if chart.get(pos) == "water" and not (can_lift and floating):
        return False
    result = next_action(pos, chart, goals, visited, can_lift, can_dig, not have)
    if not result:
        return False
    q, goal = result
    kind = chart[q]
    if not route.spend(("island", key), 120):
        return False
    if kind == "portal":
        return route.portal(a, q, bool(outward))
    if kind in ("water", "board", "wall") and not floating:
        return a.global_logic.homeward._ring(True) if can_lift else False
    if kind == "wall":
        if (not can_dig or not can_lift or int(a.glyphs[q]) not in G.WALL
                or not route.spend(("break", key, q), 3) or not route.spend(("dig", key), 6)):
            return False
        if tool is not None:
            dive._dig_at_boulder(tool, q)
        else:
            a.zap(ray, a.calc_direction(*pos, *q))
        if "wall is too hard to dig into" in (a.message or "").lower():
            route.budgets["break", key, q] = 3
        return True
    if not goals and q == goal and route.entry is None:
        detector = wand("secret door detection")
        if detector and route.spend(("detector", key), 1):
            a.zap(detector, ".")
            return True
    if not route.spend(("island_move", key, pos, q), 3):
        return False
    if not route.entry and kind == "dry" and q not in visited:
        route.probing = key, pos, q, int(b.time), int(a.step_count), len(a._message_history)
    with a.atom_operation():
        a.direction(a.calc_direction(*pos, *q))
    return True
