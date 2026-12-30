"""Leave the wet raven island by a nearby stair and re-use a real floor opening.

The re-entry idea and the distinction between newly dug and existing holes
are credited to CleverShovel/nethacker d6f14e1d2c21c9b28d912a73608e11e89bc5494f,
autoascend/medusa_reentry.py and STRATEGY.md. This controller uses a local
map search, one-action observation feedback and a bounded retreat budget.
"""
from collections import deque


def dist(p, q):
    return max(abs(p[0]-q[0]), abs(p[1]-q[1]))


def observe(d, prev, key, pos):
    """Correct the fall origin before the inherited map records the old square."""
    if prev is None or prev[0] == key:
        return prev
    a = d.agent
    st = getattr(d, "_petrel", None)
    if not st:
        if (d.diving and prev[0][0] == key[0] == 0 and 21 <= key[1] <= 28
                and prev[0][1] == key[1]-1 and any(x in (a.message or "").lower()
                for x in ("hole under", "trap door opens", "you fall through"))):
            d._petrel_last_fall = prev
        return prev
    m = st["island"]
    up = m[0], m[1]-1
    t = int(a.blstats.time)
    if prev[0] == m and key == up and 0 <= t-st.get("climb", -50) <= 3:
        st["climbs"] += 1
        st["upturn"] = t
        st["climb"] = -50
        d._avoid_stairs_until[key, pos] = t+600
        a.log(f"PETREL left island climb={st['climbs']} above={pos} t={t}")
    elif prev[0] == up and key[0] == m[0] and key[1] >= m[1]:
        target = st.pop("enter", None)
        if target and 0 <= t-target[1] <= 3 and dist(target[0], prev[1]) <= 1:
            prev = (up, target[0])
            st["hole"] = target[0]
            st["fails"] = 0
            a.log(f"PETREL used existing opening {target[0]} destination={key} t={t}")
        elif any(s in (a.message or "").lower() for s in ("hole under", "trap door opens", "you fall through")):
            st["hole"] = prev[1]
            st["fails"] = 0
        st.pop("upturn", None)
    return prev


def path(a, start, goals, limit, banned, entering=False, relaxed=False):
    """Shortest walk on known safe ground. Only an intended last step may enter a trap."""
    from .glyph import G, SS
    lv = a.current_level()
    if start in goals:
        return 0, start
    h, w = lv.walkable.shape
    mon = a.monster_tracker.monster_mask
    water = (SS.S_pool, SS.S_water, SS.S_lava)
    falls = (SS.S_hole, SS.S_trap_door)
    queue = deque([(start, 0, start)])
    seen = {start}
    while queue:
        p, n, first = queue.popleft()
        if n >= limit:
            continue
        for dy, dx in ((0,1),(1,0),(0,-1),(-1,0),(-1,-1),(-1,1),(1,-1),(1,1)):
            q = p[0]+dy, p[1]+dx
            if (q in seen or q in banned or not (0 <= q[0] < h and 0 <= q[1] < w)
                    or dy and dx and (lv.intact_doors[q] or lv.intact_doors[p])):
                continue
            obj, gl = lv.objects[q], a.glyphs[q]
            last = q in goals
            shaft = last and entering
            if (obj in water or gl in water or gl in G.BOULDER or obj in G.BOULDER
                    or obj in G.TRAPS and not (shaft and obj in falls)
                    or gl in G.TRAPS and not (shaft and gl in falls)
                    or not shaft and (lv.forbidden[q] or not lv.walkable[q] and not last)
                    or not relaxed and (mon[q] or gl in G.PETS)):
                continue
            if dy and dx:
                sides = (p[0], q[1]), (q[0], p[1])
                if all(not lv.walkable[r] and lv.objects[r] not in water for r in sides):
                    continue
            step = first if n else q
            if last:
                return n+1, step
            seen.add(q)
            queue.append((q, n+1, step))
    return None


def plan(d):
    a = d.agent
    b = a.blstats
    if not (d.diving and b.dungeon_number == 0 and 20 <= b.depth <= 28 and d.medusa_level):
        return None
    m = d.medusa_level
    lv = a.current_level()
    key, p, t = lv.key(), (int(b.y), int(b.x)), int(b.time)
    upper = key == (m[0], m[1]-1)
    st = getattr(d, "_petrel", None)
    if key != m and not (upper and st and st["island"] == m and "upturn" in st):
        return None
    from . import mission, power_route, utils, homeward
    from .glyph import G, Hunger
    prop = a.character.prop
    if (b.depth != b.level_number or m[0] != 0 or key in d.undiggable or key == d.castle.castle_key
            or b.carrying_capacity > 1 or b.hunger_state >= Hunger.WEAK or prop.polymorph or prop.stun
            or prop.confusion or prop.hallu or t-d._eel_hold_turn <= 3 or d._in_own_pit() or d._lift is not None
            or d.levitating() or d.castle._floating() or lv.shop[p] or lv.shop_interior[p]
            or utils.any_in(a.glyphs, G.SWALLOW) or hasattr(a, "_shrine12")
            or "start" in a.global_logic.homeward.tries or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or not mission.can_use_route(a) or power_route._wish_route_pending(a)):
        return None
    if not upper:
        if (d._medusa_variant_name() != "medusa-3" or d.digging_tool() is None
                or d._known_dry_on_foot() or d._cold_item() is not None or d._lift_ring() is not None):
            return None
        if not st or st["island"] != m:
            st = dict(island=m, first=t, climbs=0, fails=0, blocked={}, writes={}, actions=0)
            d._petrel = st
    if (t-st["first"] > 6000 or st["actions"] >= 1200 or t < st.get("pause", -1)
            or not upper and st["climbs"] >= 12):
        return None
    tracker = a.monster_tracker
    foes = [(int(y), int(x)) for y, x in zip(*(tracker.monster_mask & ~tracker.peaceful_monster_mask).nonzero())
            if dist(p, (y,x)) <= 12]
    nearest = min((dist(p, q) for q in foes), default=20)
    hurt = d._hurt_since(t-3)
    hp = b.hitpoints / max(b.max_hitpoints, 1)
    bad = d._eel_reach() | {q for (k,q), expiry in st["blocked"].items() if k == key and t < expiry}
    if upper:
        age = t-st["upturn"]
        if age > 490:
            return None
        if nearest > 6 and not hurt:
            if b.hunger_state >= Hunger.HUNGRY and a.eat_from_inventory().check_condition():
                return "eat", p
            if (hp < .90 and age < 360 or prop.blind and age < 50):
                return "rest", p
        hole = st.get("hole") or getattr(d, "_dug_holes", {}).get(key)
        last = getattr(d, "_petrel_last_fall", None)
        if not hole and last and last[0] == key:
            hole = last[1]
        if not hole or st["fails"] >= 3 or t < st.get("delay", -1):
            return None
        hole = tuple(map(int, hole))
        if hole in lv.stair_destination or lv.shop[hole] or lv.shop_interior[hole]:
            return None
        danger = nearest <= 3 or hurt
        if danger and (hp < .25 or not hurt and hp < .5 and
                       not any(d._ignores_elbereth(q[3]) or getattr(q[3], "mlevel", 0) >= 3
                               for q in d._near_hostiles(radius=3))):
            return None
        road = path(a, p, {hole}, 4 if danger else 41, bad, entering=True)
        if not road:
            return None
        n, q = road
        return ("down" if not n else "enter" if n == 1 else "approach"), q
    ups = {(int(y),int(x)) for y,x in zip(*utils.isin(lv.objects, G.STAIR_UP).nonzero())}
    ups.update(q for q,(dest,_) in lv.stair_destination.items() if dest == (m[0],m[1]-1))
    if not ups or t-d._raven_arrival_turn > 200:
        return None
    if p in ups:
        return "up", p
    if hp < .29:
        return None
    way = path(a, p, ups, 8, bad)
    distance = way or path(a, p, ups, 8, bad, relaxed=True)
    if not distance:
        return None
    n, q = distance
    stamp = d._raven_arrival_turn, p
    writes = st["writes"].get(stamp, 0)
    ward = (a.inventory.engraving_below_me or "").strip().lower() == "elbereth"
    exposed = (t-d._hurt_on_elbereth <= 3 or d.shot_recently() or
               any(d._melee_ignores_elbereth(row[3]) for row in d._near_hostiles(radius=3)))
    sprint = n <= 3 and (t-st.get("walk", -20) <= 2 or prop.blind and hurt)
    clear = hp >= .70 and not prop.blind and nearest >= max(4, n+2)
    if way and (clear or sprint or exposed or n == 1 and hp >= .50):
        return "walk", q
    if exposed or t-d._raven_arrival_turn >= 100:
        return None
    if not ward and (not prop.blind or writes == 0 or hurt) and a.can_engrave():
        if writes < (12 if prop.blind else 6):
            return "ward", p
        return None
    if b.hunger_state >= Hunger.HUNGRY and nearest > 5 and not hurt and a.eat_from_inventory().check_condition():
        return "eat", p
    if not ward and not prop.blind:
        return None
    return "rest", p


def act(d, choice):
    a, st = d.agent, d._petrel
    b, key = a.blstats, a.current_level().key()
    p, t = (int(b.y), int(b.x)), int(b.time)
    action, q = choice
    st["actions"] += 1
    if action != "rest":
        a.log(f"PETREL {action} {key} {p}->{q} t={t} hp={b.hitpoints}")
    if action == "up":
        st["climb"] = t
        a.move("<")
        if a.current_level().key() == key:
            st["pause"] = t+5
        return
    if action in ("enter", "down"):
        st["enter"] = (q,t)
        st["hole"] = q
        st["fails"] += 1
        with a.atom_operation():
            if action == "down":
                a.direction(">")
            else:
                a.direction(*q)
        if a.current_level().key() == key:
            st.pop("enter", None)
            now = a.blstats.y, a.blstats.x
            if action == "down" or now != q:
                st["delay"] = t+5
        return
    if action in ("walk", "approach"):
        if action == "walk":
            st["walk"] = t
        with a.atom_operation():
            a.direction(*q)
        if a.current_level().key() == key and (a.blstats.y, a.blstats.x) == p:
            st["blocked"][key,q] = t+3
            if action == "approach":
                st["delay"] = t+10
    elif action == "eat":
        a.eat_from_inventory().run()
    elif action == "ward":
        k = d._raven_arrival_turn, p
        st["writes"][k] = st["writes"].get(k, 0)+1
        if not a.engrave("Elbereth"):
            st["pause"] = t+4
    else:
        a.search(1)


def strategy(d):
    from .strategy import Strategy
    def retreat():
        choice = plan(d)
        if not choice:
            yield False
            return
        yield True
        a = d.agent
        for _ in range(400):
            step = a.step_count
            now = a.blstats.time
            act(d, choice)
            if a.step_count == step or (a.blstats.time == now and choice[0] in ("up","down","rest","ward")):
                d._petrel["pause"] = now+3
                return
            choice = plan(d)
            if not choice:
                return
    return Strategy(retreat)
