"""Recognize the Castle during a dive and rescue exposed crossings."""
import nle.nethack as nh

from .glyph import G, MON, SS
from .item import Item


def _main(castle):
    a = castle.agent
    b = a.blstats
    return (25 <= b.depth <= 29 and b.dungeon_number == 0 and
            b.level_number == b.depth and a.current_level().key() == (0, b.depth))


def observe(castle):
    """Called before note_level changes the recorded previous level. Costs no moves."""
    if castle.castle_key is not None or not _main(castle):
        return False
    a = castle.agent
    b, d = a.blstats, castle.dive
    key = (0, b.depth)
    hist = a._message_history
    if (castle._last_dnum, castle._last_depth) != key:
        castle._advance_visit = None
        if (castle._last_dnum == 0 and castle._last_depth is not None and
                0 < castle._last_depth < b.depth and b.x <= 9):
            # A dig may have produced sounds on both floors. Exclude its whole message.
            castle._advance_visit = (key, b.time, len(hist))

    # dungeon.def puts the Castle at the bottom of the main branch (25..29)
    # and Medusa one through four floors above it. Titan sightings alone
    # are ambiguous. A recognized layout is much stronger evidence.
    med = d.medusa_level
    below = bool(med and med[0] == 0 and 21 <= med[1] < b.depth <= med[1] + 4)
    layouts = getattr(d, "_medusa_variant", {})
    matched = below and layouts.get(med) in ("medusa-1", "medusa-2", "medusa-3", "medusa-4")
    reason = None
    if b.depth == 29:
        reason = "last possible main floor"
    elif matched and b.depth == med[1] + 4:
        reason = "four below a mapped Medusa"
    elif below and d.diving and b.x <= 9 and key not in layouts:
        visit = getattr(castle, "_advance_visit", None)
        if visit and visit[0] == key and 0 <= b.time - visit[1] <= 7:
            # Filler mazes do not have a garrison. Without a layout match
            # require two distinct post-arrival reports on this floor.
            sounds = sum("You hear a door open" in m or "You hear a door crash open" in m
                         for m in hist[visit[2]:] if m)
            if sounds >= 2 or (matched and sounds):
                reason = "west arrival and garrison doors below Medusa"
    if reason is None:
        return False
    d.undiggable.add(key)
    if d.medusa_level == key:
        d.medusa_level = None
    # An outstanding ring test must not undo the hard floor classification.
    pending = getattr(d, "_lift_known", {}).get(key)
    if pending and pending.get("state") in ("rings", "on", "listen"):
        pending["state"] = "done"
    castle.on_bottom(key)
    castle._log("advance: " + reason)
    return True


def _ready(castle, channel):
    a = castle.agent
    b, p = a.blstats, a.character.prop
    t = castle._tries
    return (_main(castle) and castle.castle_key == (0, b.depth) and not castle.given_up
            and not (p.polymorph or p.hallu or p.blind or p.stun or p.confusion)
            and (castle.levitating() or castle.water_walking())
            and not a.current_level().shop[b.y, b.x] and not a.in_pit()
            and t.get("advance_turn", -1) < b.time and t.get(channel, 0) < 3)


def _commit(castle, channel, why):
    t = castle._tries
    t[channel] = t.get(channel, 0) + 1
    t["advance_turn"] = castle.agent.blstats.time
    castle._set_state("advance: " + why)


def _hostile(a, y, x, name):
    g = int(a.glyphs[y, x])
    return (nh.glyph_is_monster(g) and not nh.glyph_is_pet(g)
            and not a.monster_tracker.peaceful_monster_mask[y, x]
            and MON.permonst(g).mname == name)


def _clear(a, y, x):
    """A teleport beam passes through the target. Protect the rest of the line."""
    b, lv = a.blstats, a.current_level()
    dy, dx = int(y - b.y), int(x - b.x)
    if max(abs(dy), abs(dx)) != 1:
        return False
    h, w = a.glyphs.shape
    for _ in range(13):
        if not (0 <= y < h and 0 <= x < w):
            break
        if (lv.shop[y, x] or a.monster_tracker.peaceful_monster_mask[y, x] or
                nh.glyph_is_pet(int(a.glyphs[y, x]))):
            return False
        y, x = y + dy, x + dx
    return True


def _ours(item):
    return (item is not None and item.shop_status == Item.NOT_SHOP
            and item.status != Item.CURSED and item.is_unambiguous())


def _rescue(castle, y, x, name, channel):
    a = castle.agent
    b = a.blstats
    m = a.global_logic.mino
    scroll = m._scroll("taming")
    if _ours(scroll) and scroll.status in (Item.BLESSED, Item.UNCURSED):
        plan = ("read", scroll, "Castle taming against " + name)
        if m._blocked.get(m._block_key(plan), -1) < b.time:
            _commit(castle, channel, "tame " + name)
            m._act(plan)
            return True

    # A wand directed at the monster uses u_teleport_mon even in the Castle.
    wand, _ = m._wand(("teleportation",))
    if _ours(wand) and _clear(a, y, x):
        direction = a.calc_direction(b.y, b.x, y, x)
        if m._blocked.get(("zap", wand.glyphs[0]), -1) < b.time:
            _commit(castle, channel, "displace " + name)
            a.zap(wand, direction)
            if "Nothing happens" in a.message or "You wrest" in a.message:
                a.inventory.empty_wands.add(wand.text)
            a.inventory.items.update(force=True)
            return True

    # An identified tooled horn frightens an MR-zero minotaur without a ray.
    # Exclude bugles (barracks) and drums (possible earthquake).
    if name == "minotaur" and not castle._tries.get("advance_horn"):
        blows = m._blows.get(castle.castle_key, [])
        if blows and b.time - blows[-1] < 6:
            return False
        for horn, r2 in m._instruments().get("scare", []):
            if not (_ours(horn) and horn.object.name == "tooled horn" and r2 > 2):
                continue
            plan = ("horn", (horn, a.calc_direction(b.y, b.x, y, x)), "Castle minotaur")
            if m._blocked.get(m._block_key(plan), -1) < b.time:
                castle._tries["advance_horn"] = 1
                _commit(castle, channel, "scare the minotaur")
                m._act(plan)
                return True
    return False


def _moat(castle, my, mx):
    """Take a directly accessible, clear route entry before swapping weapons."""
    from . import castle_cross as cross
    from .castle_logic import map_char, to_bot
    if not cross._lasting_lift(castle):
        return False
    a = castle.agent
    b, lv = a.blstats, a.current_level()
    if b.carrying_capacity > 1:
        return False
    plan = cross.cl_route(castle)
    if plan is None or len(plan[0]) != 1:
        return False
    p, half = plan[0][0], plan[1]
    y, x = to_bot(*p)
    if (map_char(*p) != "}" or abs(y - b.y) + abs(x - b.x) != 1 or
            max(abs(y - my), abs(x - mx)) <= 1 or
            a.glyphs[y, x] not in (SS.S_pool, SS.S_water) or
            lv.forbidden[y, x] or lv.forbidden_until[y, x] >= b.time or lv.shop[y, x]):
        return False
    seen = castle._tries.get("cl_sea_seen", {})
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            q = p[0] + dx, p[1] + dy
            if (y + dy, x + dx) == (b.y, b.x):
                continue
            g = int(a.glyphs[y + dy, x + dx])
            if (castle._monster_at(*q) or nh.glyph_is_pet(g) or g in G.BOULDER
                    or b.time - seen.get(q, -100) <= 12):
                return False
    _commit(castle, "advance_land", "break contact onto the moat")
    castle._half = half
    castle._step_to(*p)
    return True


def guard(castle, near):
    """The ordinary minotaur guard is disabled for every floating hero."""
    if len(near) != 1 or getattr(near[0][3], "mname", None) != "minotaur":
        return False
    if not _ready(castle, "advance_land"):
        return False
    a = castle.agent
    px, py = castle._pos()
    if not (-6 <= px <= -1 and 0 <= py <= 16 or 0 <= px <= 4 and 6 <= py <= 10):
        return False
    y, x = int(near[0][1]), int(near[0][2])
    if (max(abs(y - a.blstats.y), abs(x - a.blstats.x)) != 1 or
            not _hostile(a, y, x, "minotaur") or
            a.global_logic.mino._frozen((1, y, x, near[0][3]))):
        return False
    return _moat(castle, y, x) or _rescue(castle, y, x, "minotaur", "advance_land")


def release(castle):
    """After the engraving defense, avoid a generic attack on the wrong square."""
    from .castle_logic import map_char, to_map
    a = castle.agent
    msg = (a.message or "").lower()
    if not _ready(castle, "advance_sea") or "you get released" in msg:
        return False
    names = [name for name in ("giant eel", "kraken", "electric eel")
             if name + " swings itself around you" in msg
             or "cannot escape from the " + name in msg]
    if len(names) != 1:
        return False
    b = a.blstats
    targets = [(y, x) for y, x in a.neighbors(b.y, b.x, shuffle=False)
               if map_char(*to_map(y, x)) == "}" and _hostile(a, y, x, names[0])]
    if len(targets) != 1:
        return False
    y, x = targets[0]
    return _rescue(castle, y, x, names[0], "advance_sea")
