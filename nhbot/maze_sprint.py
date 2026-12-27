# Resting twenty turns here can give a minotaur time to reach the landing.
# Only remove voluntary rest. Leave all movement, rescue and combat to the caller.
from . import journey, utils
from .glyph import G, Hunger, SS

WINDOW = 10


def filler(d, prev, key):
    a = d.agent
    b = a.blstats
    if (prev is None or prev[0][0] != 0 or prev[0][1] >= key[1]
            or b.dungeon_number != 0 or key != (0,b.depth) or b.level_number != b.depth
            or not 22 <= b.depth <= 28 or not d.diving or d.medusa_level is None
            or d.medusa_level[0] != 0 or not d.below_medusa()
            or d.level_first_turn.get(key) != b.time or d._visit_start != (key,b.time)
            or d._visit_pos != (key,(b.y,b.x))):
        return False
    castle = d.castle.castle_key
    if castle is not None:
        return castle[0] == 0 and castle[1] > key[1]
    if b.depth < 25:
        return True
    # Castle falls land at x <= 9. Silence and ordinary stairs are not proof.
    return b.x >= 10 and any(s in (a.message or "") for s in (
        "You fall through", "hole under you", "trap door opens up under you",
        "You dig a hole through the floor"))


def safe(d):
    a = d.agent
    b = a.blstats
    key, start = d._visit_start
    if (getattr(d,"_maze_window",None) != (key,start) or not 0 <= b.time-start < WINDOW
            or key != a.current_level().key() or key != (0,b.depth)
            or b.dungeon_number != 0 or b.level_number != b.depth
            or not d.diving or not d.below_medusa() or key in d.undiggable
            or key in d._door_heard or key == d.castle.castle_key
            or b.prop_mask or b.carrying_capacity or b.hunger_state >= Hunger.WEAK
            or b.hitpoints < 24 or 5*b.hitpoints < 2*b.max_hitpoints):
        return False
    p = a.character.prop
    t = a.monster_tracker
    if (p.polymorph or p.blind or p.hallu or p.stun or p.confusion
            or a._critically_low_hp() or a._hurt_recently(3) or d.shot_recently()
            or d._mino_alert() or (t.monster_mask & ~t.peaceful_monster_mask).any()
            or utils.any_in(a.glyphs,G.SWALLOW,G.INVISIBLE_MON)):
        return False
    return not any("You hear a door" in (msg or "")
                   for msg in a._message_history[d._visit_history:] + [a.message])


def observe(d, prev):
    key = d.agent.current_level().key()
    if prev is None or prev[0] != key:
        d._maze_window = d._visit_start if filler(d,prev,key) else None
    if getattr(d,"_maze_window",None) is not None and not safe(d):
        d._maze_window = None


def eligible(d):
    if getattr(d,"_maze_window",None) is None or not safe(d):
        return False
    a = d.agent
    b = a.blstats
    lv = a.current_level()
    pos = b.y,b.x
    if (5*b.hitpoints >= 3*b.max_hitpoints or b.time < d._dig_blocked_until
            or lv.shop[pos] or lv.shop_interior[pos] or a.in_pit() or d.levitating()
            or d.weld_hold() or d.digging_tool() is None or d._dig_wand() is not None
            or a.no_free_hand() or not journey.can_use_route(a) or a.get_visible_monsters()):
        return False
    tile = lv.objects[pos]
    return tile in G.STAIR_DOWN or tile in (SS.S_hole,SS.S_trap_door) or d._diggable_spot(*pos)
