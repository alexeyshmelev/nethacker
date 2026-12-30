"""Spend real resources to shorten a lifted Castle crossing before contact.

In NetHack 3.6.6 a maze ray opens just one wall (dig.c). The same
routine doubles cumulative digging effort after each dwarf stroke.
A normal hero carrying at most 600 can squeeze between two walls
(hack.c), unlike a large minotaur. Replan on each new observation.
"""

from collections import deque
from heapq import heappop, heappush
import re


DIRECTIONS = ((1,0),(0,1),(0,-1),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1))


def pressure(field, sources):
    """Fast ground pursuers may traverse unknown corridors but cannot squeeze."""
    reach = {p:0 for p in sources}
    queue = deque(sorted(reach))
    def open_at(p):
        return field.get(p) in ("open", "unknown", "occupied")
    while queue:
        p = x,y = queue.popleft()
        for dx,dy in DIRECTIONS:
            q = x+dx,y+dy
            if q in reach or not open_at(q):
                continue
            if dx and dy and not (open_at((x+dx,y)) or open_at((x,y+dy))):
                continue
            reach[q] = reach[p]+1
            queue.append(q)
    return reach


def route(start, field, water, wet, charges, dig, squeeze, sources=()):
    """Bounded search over location and remaining known spare charges.

    Only the first command will be used. The arrival clock keeps the
    timing of each pick or beam separate from the risk cost of a path.
    """
    danger = pressure(field, sources)
    todo = [(0.0,0,start,charges,())]
    best = {}
    winner = None
    while todo:
        cost, turns, p, left, path = heappop(todo)
        if winner is not None and cost >= winner[0]:
            break
        if best.get((p,left), (1e6,1e6)) <= (cost,turns):
            continue
        best[p,left] = cost,turns
        x,y = p
        for dx,dy in DIRECTIONS:
            q = x+dx,y+dy
            k = field.get(q)
            if q not in water and k not in ("open","wall","unknown","boulder"):
                continue
            if dx and dy and not squeeze:
                sides = ((x+dx,y),(x,y+dy))
                if not any(field.get(s) == "open" or s in water for s in sides):
                    continue
            if q in water:
                value = cost+1+water[q]
                if winner is None or value < winner[0]:
                    winner = value,turns+1,path+(("enter",q),)
                continue
            options = []
            if k == "open":
                options.append(("move",0,0))
            elif k == "unknown":
                if path:
                    options.append(("inspect", 0.5*dig if dig else 4,0))
            else:
                if dig:
                    options.append(("pick",dig,0))
                if left and k == "wall":
                    options.append(("beam",1,1))
            for action,work,use in options:
                arrive = turns+work+1
                # A 15-speed monster can cover ceil(15*t/12) cells.
                # Penalize staying still during a long dig separately.
                price = cost+work+1+int(q in wet)
                if work and p in wet:
                    price += 10
                if work and danger.get(p,1000) <= 1+(5*(turns+work)+3)//4:
                    price += 35
                if danger.get(q,1000) <= 1+(5*arrive+3)//4:
                    price += 18
                if best.get((q,left-use), (1e6,1e6)) <= (price,arrive):
                    continue
                heappush(todo,(price,arrive,q,left-use,path+((action,q),)))
    return winner


def spare(c):
    """Never assume an unidentified charge count. Reserve the back door."""
    a = c.agent
    obs = getattr(a,"_observation",None)
    if obs is None:
        obs = a.last_observation
    for it in c._items():
        if (not c._usable_wand(it,"digging") or it.shop_status != it.NOT_SHOP
                or it.status == it.CURSED or " cursed " in " "+(it.text or "")+" "):
            continue
        uses = it.uses or ""
        if not re.fullmatch("[0-9]+:[0-9]+",uses) or "("+uses+")" not in it.text:
            continue
        count = int(uses.split(":")[1])-1
        if count <= 0:
            continue
        letter = ord(a.inventory.items.get_letter(it))
        slots = (obs["inv_letters"] == letter).nonzero()[0]
        if len(slots) != 1:
            continue
        i = int(slots[0])
        if (bytes(obs["inv_strs"][i]).split(bytes(1),1)[0].decode("latin-1") != it.text
                or int(obs["inv_glyphs"][i]) not in it.glyphs):
            continue
        return it,min(count,3)
    return None,0


def plan(c):
    from . import castle_cross as cc, homeward, utils
    from .character import Character
    from .glyph import G, Hunger, SS
    a = c.agent
    b, prop, level = a.blstats, a.character.prop, a.current_level()
    start = tuple(int(v) for v in c._pos())
    x,y = start
    if (b.dungeon_number != 0 or not 25 <= b.depth <= 29 or b.level_number != b.depth
            or level.key() != (0,b.depth) or c.castle_key != level.key() or c.given_up
            or not (-6 <= x <= -1 and 0 <= y <= 16) or not (c.levitating() or c.water_walking())
            or b.carrying_capacity > 1 or b.hunger_state >= Hunger.WEAK or prop.blind
            or prop.stun or prop.confusion or prop.polymorph or prop.hallu or prop.stoned
            or a.in_pit() or c.dive._in_own_pit() or utils.any_in(a.glyphs,G.SWALLOW)
            or level.shop[b.y,b.x] or level.shop_interior[b.y,b.x]
            or level.objects[b.y,b.x] in G.TRAPS or a.glyphs[b.y,b.x] in G.TRAPS
            or hasattr(a,"_shrine12") or "start" in a.global_logic.homeward.tries
            or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or c._tries.get("approach_steps",0) >= 20 or c._tries.get("approach_failed")
            or c._tries.get("approach_stamp") == (b.time,a.step_count,start)):
        return None
    if any(c._monster_at(x+dx,y+dy) for dx,dy in DIRECTIONS):
        return None
    dig = 0
    tool = c.dive.digging_tool()
    if (tool is not None and tool.equipped and tool.shop_status == tool.NOT_SHOP
            and tool.status != tool.CURSED and cc._cl_can_dig(c)):
        dig = 3 if a.character.race == Character.DWARF else 9
    wand,charges = spare(c)
    charges = min(charges, max(0,3-c._tries.get("cl_zapdig",0)))
    squeeze = 0 < a.inventory.items.total_weight <= 600 and not a._squeeze_blocked()
    field, wet, water, sources = {start:"open"}, set(), {}, set()
    seen = c._tries.get("cl_sea_seen",{})
    distances = cc._cl_water_dist()
    for i in range(-6,1):
        for j in range(17):
            q = i,j
            loc = cc.to_bot(i,j)
            g, obj = a.glyphs[loc],level.objects[loc]
            if cc._cl_wet_adj(c,q):
                wet.add(q)
            if q == start:
                continue
            if (level.forbidden[loc] or level.forbidden_until[loc] >= b.time
                    or level.petrify_until[loc] >= b.time or level.shop[loc] or level.shop_interior[loc]
                    or level.intact_doors[loc] or obj in G.TRAPS or g in G.TRAPS):
                continue
            if c._monster_at(i,j) or g in G.INVISIBLE_MON or g in G.PETS:
                if i < 0:
                    field[q] = "occupied"
                    if g not in G.PETS and not a.monster_tracker.peaceful_monster_mask[loc]:
                        sources.add(q)
                continue
            if i == 0:
                if (cc._wet(c,i,j) and q in distances
                        and c._tries.get("cl_blocked",{}).get(q,0) < 2):
                    # Prefer the ends of the moat. A shark is a costly
                    # neighbor even when it just submerged.
                    risk = any(b.time-t <= 30 and max(abs(i-u),abs(j-v)) <= 1
                               for (u,v),t in seen.items())
                    water[q] = cc.CL_WATER * distances[q] + cc._cl_mouth(q) + 15*risk
                continue
            if g in G.WALL:
                field[q] = "wall"
            elif g in G.BOULDER:
                field[q] = "boulder"
            elif g in G.FLOOR:
                field[q] = "open"
            elif obj in G.WALL:
                field[q] = "wall"
            elif obj in G.BOULDER:
                field[q] = "boulder"
            elif obj in G.FLOOR or level.walkable[loc]:
                field[q] = "open"
            else:
                field[q] = cc._cl_kind(c,i,j)
    candidate = route(start,field,water,wet,charges,dig,squeeze,sources)
    if candidate is None:
        return None
    _,turns,path = candidate
    action,q = path[0]
    loc = cc.to_bot(*q)
    g = a.glyphs[loc]
    if action in ("pick","beam"):
        if g not in G.WALL and not (action=="pick" and g in G.BOULDER):
            return None
        if action=="pick" and (start in wet or danger_at(start,sources,dig)):
            return None
    if action=="move" and g not in G.FLOOR and (not level.walkable[loc]
            or g in (SS.S_pool,SS.S_water,SS.S_lava) or g in G.DOORS):
        return None
    if action=="enter" and g not in (SS.S_pool,SS.S_water):
        return None
    return action,q,wand,turns,path[-1][1]


def danger_at(start,sources,delay):
    return any(max(abs(x-start[0]),abs(y-start[1])) <= 1+(5*delay+3)//4
               for x,y in sources)


def advance(c):
    from . import castle_cross as cc
    move = plan(c)
    if move is None:
        return False
    action,q,wand,turns,entry = move
    a = c.agent
    before = c._pos()
    t = c._tries
    t["approach_steps"] = t.get("approach_steps",0)+1
    t["approach_stamp"] = (a.blstats.time,a.step_count,before)
    c._set_state(f"Approach {action} {q} toward {entry}, estimate {turns:g} turns")
    if action=="beam":
        direction = a.calc_direction(a.blstats.y,a.blstats.x,*cc.to_bot(*q))
        t["cl_zapdig"] = t.get("cl_zapdig",0)+1
        a.zap(wand,direction)
        if "Nothing happens" in (a.message or "") or "You wrest" in (a.message or ""):
            a.inventory.empty_wands.add(wand.text)
        a.last_bfs_step = -1
        a.inventory.items.update(force=True)
    elif action=="pick":
        cc._dig(c,q)
    else:
        if action=="enter":
            c._half = "north" if q[1] <= 8 else "south"
        c._step_to(*q)
    if c.castle_key != a.current_level().key():
        return True
    if action in ("beam","pick"):
        if a.glyphs[cc.to_bot(*q)] in cc.G.WALL or a.glyphs[cc.to_bot(*q)] in cc.G.BOULDER:
            t["approach_failed"] = True
    elif c._pos() == before:
        t["approach_failed"] = True
    return True
