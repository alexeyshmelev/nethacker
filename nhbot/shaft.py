# A shaft can drop several floors. If the hero escapes a seen shaft,
# the next explicit down command takes the plunge (do.c dodown).
from . import journey, utils
from .glyph import G, Hunger, SS

FALL = (SS.S_hole,SS.S_trap_door)


def plan(d, minos=()):
    a = d.agent
    b = a.blstats
    if (b.dungeon_number != 0 or not 22 <= b.depth <= 28 or b.level_number != b.depth
            or not d.diving or d.medusa_level is None or d.medusa_level[0] != 0
            or not d.below_medusa() or b.prop_mask or b.carrying_capacity
            or b.hunger_state >= Hunger.WEAK):
        return None
    lv = a.current_level()
    key = lv.key()
    pos = int(b.y),int(b.x)
    if (key != (0,b.depth) or key in d.undiggable or key in d._door_heard
            or key == d.castle.castle_key or key in getattr(d,"_shaft_spent",())
            or lv.shop[pos] or lv.shop_interior[pos]):
        return None
    y,x = pos
    here = lv.objects[pos] in FALL or lv.objects[pos] == SS.S_dnstair
    candidates = [pos] if here else []
    if not here:
        if (key in getattr(d,"_shaft_walked",()) or b.hitpoints < 30
                or b.hitpoints*5 < b.max_hitpoints*3):
            return None
        h,w = lv.objects.shape
        for yy,xx in ((y-1,x),(y,x-1),(y,x+1),(y+1,x)):
            if not (0 <= yy < h and 0 <= xx < w):
                continue
            tile = lv.objects[yy,xx]
            if (tile == SS.S_dnstair or tile in FALL) and a.glyphs[yy,xx] == tile:
                candidates.append((yy,xx))
    if not candidates:
        return None
    p = a.character.prop
    if (p.polymorph or p.blind or p.hallu or p.stun or p.confusion
            or d.levitating() or a.in_pit() or d._in_own_pit() or d.on_scare_scroll()
            or utils.any_in(a.glyphs,G.SWALLOW,G.INVISIBLE_MON)
            or not journey.can_use_route(a)):
        return None
    tracker = a.monster_tracker
    hostile = tracker.monster_mask & ~tracker.peaceful_monster_mask
    if here:
        # A minotaur cannot follow. Do not drag a different pursuer down.
        allowed = {(int(m[1]),int(m[2])) for m in minos}
        if any(q not in allowed for q in zip(*hostile.nonzero())):
            return None
        if not minos and (b.hitpoints < 24 or 5*b.hitpoints < 3*b.max_hitpoints):
            return None
    elif (minos or hostile.any() or a.get_visible_monsters() or d._mino_alert()
          or d.shot_recently() or a._hurt_recently(4)):
        return None
    for dest in candidates:
        mark = key,dest
        if (lv.shop[dest] or lv.shop_interior[dest] or lv.forbidden[dest]
                or lv.forbidden_until[dest] > b.time or lv.petrify_until[dest] > b.time
                or d._avoid_stairs_until.get(mark,-1) > b.time or mark in d._dead_traps):
            continue
        stairs = lv.objects[dest] == SS.S_dnstair
        link = lv.stair_destination.get(dest)
        if link is not None and (not stairs or link[0] != (0,key[1]+1)):
            continue
        # The Castle has no ordinary down stairs. Never approach its special shafts.
        if not stairs and b.depth >= 25:
            castle = d.castle.castle_key
            if castle is None or castle[0] != 0 or castle[1] <= b.depth:
                continue
        return key,pos,dest,stairs
    return None


def act(d, action):
    a = d.agent
    lv = a.current_level()
    b = a.blstats
    key,pos,dest,stairs = action
    if key != lv.key() or pos != (b.y,b.x):
        return
    if pos != dest:
        d.__dict__.setdefault("_shaft_walked",set()).add(key)
        with a.atom_operation():
            a.direction(*dest)
        return
    d.__dict__.setdefault("_shaft_spent",set()).add(key)
    if not stairs:
        with a.atom_operation():
            a.direction(">")
        return
    # Mirror Agent.move stair bookkeeping only on a real one-level transition.
    d._arrival_pending = key,pos,b.time
    try:
        with a.atom_operation():
            a.direction(">")
            after = a.current_level()
            if after.key() == (0,key[1]+1):
                arrival = a.blstats.y,a.blstats.x
                lv.stair_destination[pos] = after.key(),arrival
                after.stair_destination[arrival] = key,pos
    finally:
        if a.current_level().key() == key:
            d._arrival_pending = None
