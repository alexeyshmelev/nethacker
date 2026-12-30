"""Gain sight before a dark dig and use current evidence for crowd control."""


def beats(key, monsters, b, radius):
    """A warning sound without a target establishes no flight for a later arrival."""
    if key[0] != 0 or not 21 <= key[1] <= 29:
        return True
    return bool(monsters) and all((int(y)-b.y)**2+(int(x)-b.x)**2 < radius
                                  for _,y,x,_ in monsters)


def spend(kind, depth, maze, dark, lit):
    # A portable lamp follows the next fall. Spend an area light only on
    # a confirmed intervening maze, never use a scroll reserved for later.
    return (21 <= depth <= 28 and dark >= 18 and lit < 12
            and (kind == "lamp" or kind == "wand" and maze))


def before_pick(d):
    """One fresh attempt on an empty dry landing, before an occupied dig."""
    from . import hornlab30_policy as sight
    a = d.agent
    b = a.blstats
    key = 0,int(b.depth)
    pos = int(b.y),int(b.x)
    if (getattr(d,"_moatlab_lit",None) or not d.diving or b.dungeon_number != 0
            or b.level_number != b.depth or not 21 <= b.depth <= 28
            or d._visit_start[0] != key or not 0 <= b.time-d._visit_start[1] <= 6
            or d._visit_pos != (key,pos) or a.current_level().key() != key
            or d.on_medusa_level() or d.castle.castle_key == key or key in d.undiggable
            or key in d._door_heard or (b.depth >= 25 and b.x <= 9)
            or d._dig_tries.get(key) or d._dig_applies.get(key) or d._dig_wand() is not None
            or a.in_pit() or d._in_own_pit() or d._wet_neighbours(*pos) or d._mino_alert()
            or d.shot_recently() or a._hurt_recently(4) or d.on_scare_scroll()
            or b.hitpoints < max(30,0.75*b.max_hitpoints) or b.hunger_state >= 2
            or b.carrying_capacity or b.prop_mask or d.castle._floating()
            or a.no_free_hand() or a.hands_welded() or not sight.ready(a)):
        return False
    choice = sight.source(a)
    if not choice:
        return False
    kind,item = choice
    from . import jf_config, power_route, utils
    from .glyph import G, SS
    import nle.nethack as nh
    lv = a.current_level()
    y,x = pos
    box = (slice(max(0,y-5),y+6),slice(max(0,x-5),x+6))
    terrain = lv.objects[box]
    glyphs = a.glyphs[box]
    if (not spend(kind,b.depth,d._maze_below_medusa(),
                  ((terrain == -1)|(terrain == SS.S_darkroom)).sum(),(terrain == SS.S_room).sum())
            or not jf_config.LATE_FIXES or not d._diggable_spot(y,x)
            or lv.shop[pos] or lv.shop_interior[pos] or pos in lv.stair_destination
            or pos in lv.altars or d.mino_guard._minos() or a.get_visible_monsters()
            or a.monster_tracker.monster_mask[box].any()
            or utils.any_in(glyphs,G.INVISIBLE_MON,G.PETS)
            or ((glyphs >= nh.GLYPH_WARNING_OFF)&(glyphs < nh.GLYPH_WARNING_OFF+nh.WARNCOUNT)).any()
            or power_route.tc_known(a) or power_route._wish_route_pending(a)):
        return False
    if kind == "wand" and item.uses and str(item.uses).endswith(":1"):
        return False
    d._moatlab_lit = key,int(b.time),kind
    a.log(f"MOAT light {kind} D{b.depth} T{b.time}")
    if kind == "wand":
        a.zap(item,".")
    else:
        from nle.nethack import actions as A
        letter = a.inventory.items.get_letter(item)
        def keys():
            if "What do you want to use or apply?" in (a.single_message or ""):
                yield letter
        with a.atom_operation():
            a.step(A.Command.APPLY,keys())
    a.inventory.items.update(force=True)
    return True


def shelter(start, sleeper, others, valid):
    """Retreat inland without moving adjacent to another visible attacker."""
    def distance(p,q):
        return max(abs(p[0]-q[0]),abs(p[1]-q[1]))
    options = []
    for dy,dx in ((0,-1),(-1,0),(1,0),(0,1)):
        q = start[0]+dy,start[1]+dx
        if distance(q,sleeper) <= 1 or not valid(q):
            continue
        closest = min((distance(q,m) for m in others),default=12)
        if closest > 1 and all(distance(q,m) >= distance(start,m) for m in others):
            options.append((closest,-q[1],q))
    return max(options)[2] if options else None


def after_sleep(m,first,start):
    """Avoid the free melee swing against a newly immobilized blocker.

    Restrict movement to the known west arrival. Leave ordinary dig exits
    to the guard and yield as soon as the crossing planner takes over.
    """
    if first[0] != "zap":
        return False
    a,d = m.agent,m.dive
    b = a.blstats
    key = 0,int(b.depth)
    if (getattr(d,"_moatlab_step",None) or not d.diving or d.castle.castle_key != key
            or not 25 <= b.depth <= 29 or b.dungeon_number or b.level_number != b.depth
            or b.x > 9 or a.current_level().key() != key
            or "sleep ray hits" not in (a.message or "")):
        return False
    from . import hornlab30_policy as sight, utils
    from .glyph import G, SS
    import nle.nethack as nh
    if (not sight.unchanged(start,sight.stamp(a)) or not sight.ready(a)
            or not m._in_scope() or d.castle.committed() or m._prayer_first()
            or a._critically_low_hp() or d.on_medusa_level() or d.on_scare_scroll()
            or b.time-d._eel_hold_turn <= 4 or d._eel_hold_escape_due()
            or d._in_own_pit() or a.in_pit() or b.carrying_capacity
            or "elbereth" in (a.inventory.engraving_below_me or "").lower()):
        return False
    targets = m._minos()
    if len(targets) != 1 or targets[0][0] != 1 or not m._frozen(targets[0]):
        return False
    asleep = tuple(targets[0][1:3])
    if asleep != tuple(first[1][2][1:3]) or m._asleep.get((key,asleep)) != b.time:
        return False
    lv = a.current_level()
    pos = int(b.y),int(b.x)
    if pos in lv.stair_destination:
        return False
    reach = a.bfs()
    mask = a.monster_tracker.monster_mask
    others = [(int(y),int(x)) for y,x in zip(*mask.nonzero()) if (y,x) not in (pos,asleep)]
    def valid(q):
        y,x = q
        if not (0 <= y < reach.shape[0] and 0 < x <= 9):
            return False
        box = a.glyphs[max(0,y-2):y+3,max(0,x-2):x+3]
        return (reach[q] == 1 and lv.walkable[q] and lv.seen[q] and not lv.forbidden[q]
                and lv.forbidden_until[q] <= b.time and lv.petrify_until[q] <= b.time
                and lv.objects[q] in (SS.S_room,SS.S_darkroom,SS.S_corr,SS.S_litcorr)
                and q not in lv.sessile and not mask[q] and not lv.shop[q] and not lv.shop_interior[q]
                and q not in lv.stair_destination and not d._wet_neighbours(y,x)
                and not utils.any_in(box,G.INVISIBLE_MON,G.PETS)
                and not ((box >= nh.GLYPH_WARNING_OFF)&(box < nh.GLYPH_WARNING_OFF+nh.WARNCOUNT)).any()
                and a.glyphs[q] not in G.MONS and a.glyphs[q] not in G.BOULDER
                and not a.monster_tracker.peaceful_monster_mask[q])
    q = shelter(pos,asleep,others,valid)
    if q is None:
        return False
    d._moatlab_step = key,int(b.time),q
    a.log(f"MOAT leave sleeping guard D{b.depth} T{b.time} to {q}")
    a.direction(*q)
    return True
