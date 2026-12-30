"""Late emergency guards using only current observations and the native threat tracker."""


def note_refusal(a, observation):
    """Use the game frame, not an earlier message prefix or a guess from depth."""
    b = getattr(a, "blstats", None)
    if b is None:
        return
    key = tuple(map(int, observation["blstats"][23:25]))
    if key == (b.dungeon_number, b.level_number):
        a.__dict__.setdefault("_dg29_refused", set()).add(key)


def allow_scroll(a, d, level, item, route):
    """Called only for an identified, owned scroll of teleportation in LAST RESORT.

    A confused read, explicit curse or wished stack can change levels. A plain
    scroll cannot escape from a no-teleport map. Unmarked stacks without any
    evidence of a curse are left for the dedicated levelport planner there.
    """
    key = level.key()
    if key != (a.blstats.dungeon_number, a.blstats.level_number):
        return True
    if not (key == d.castle.castle_key or key == d.medusa_level or d.in_valley()
            or key in getattr(a, "_dg29_refused", ())
            or key in a.global_logic.mino._noteleport):
        return True
    if a.character.prop.confusion or item.status == item.CURSED:
        return True
    return any(s is item for s in route.cursed_tele_scrolls(a))


_LICHES = frozenset(("lich", "demilich", "master lich", "arch-lich"))


def before_attack(a, target, G, MON, amulet, route):
    """At Castle, replace a dangerous attack with one bounded dust ward.

    No movement, rest loop or changes to higher-priority rescue actions. Allow
    an interrupted second try for a typo, then defer to the normal planner.
    """
    b, gl = a.blstats, a.global_logic
    d, m = gl.dive, gl.mino
    if (b.dungeon_number != 0 or not 25 <= b.depth <= 29 or b.level_number != b.depth
            or d.castle.castle_key != (0, b.depth) or not d.diving or b.prop_mask
            or b.hitpoints * 3 > 2 * b.max_hitpoints or b.hunger_state > 2
            or b.carrying_capacity > 1 or a._terrain_view):
        return False
    now, here = int(b.time), (int(b.y), int(b.x))
    lost = max((h - b.hitpoints for t, h in d._hp_history if now - 2 <= t < now), default=0)
    if lost < 8 or lost * 4 < b.hitpoints:
        return False
    start, prev, count = getattr(a, "_dg29_ward", (-100, -100, 0))
    if now - prev < 0 or now == prev or count >= 6 or (now - prev < 8 and start != prev):
        return False
    lv = a.current_level()
    key = lv.key()
    if (key != d.castle.castle_key or "start" in gl.homeward.tries or hasattr(a, "_shrine12")
            or amulet in a.last_observation["inv_glyphs"] or not gl.known._in_scope()
            or d.on_scare_scroll() or d.shot_recently() or now - d._hurt_on_elbereth <= 3
            or (a.inventory.engraving_below_me or "").lower() == "elbereth"
            or here in lv.altars or lv.objects[here] in G.ALTAR or lv.objects[here] in G.FOUNTAIN
            or a.in_pit() or d._in_own_pit() or d._eel_hold_escape_due()
            or not a.can_engrave() or m._prayer_first() or route._wish_route_pending(a)):
        return False
    # A sleeping minotaur can wake on a strike. Trust only a single one on
    # the exact square and turn of its ray, never a stale LandingGuard entry.
    bulls = m._minos()
    if bulls:
        if len(bulls) != 1 or tuple(bulls[0][1:3]) != target:
            return False
        if m._asleep.get((key, target)) != now or not m._frozen(bulls[0]):
            return False
        if "The minotaur " in (a.message or ""):
            return False
    close = {}
    seen = set()
    for _, y, x, mon, glyph in d._near_hostiles(radius=2):
        pos = (int(y), int(x))
        name = getattr(mon, "mname", "")
        if (not name or name == "unknown" or glyph not in G.MONS or glyph in G.PETS
                or a.last_observation["glyphs"][pos] != glyph or a.glyphs[pos] != glyph
                or a.monster_tracker.peaceful_monster_mask[pos]):
            return False
        seen.add(pos)
        if name == "minotaur":
            if not bulls or pos != target:
                return False
            continue
        if (d._melee_ignores_elbereth(mon) or getattr(mon, "mflags2", 0) & MON.M2_MINION
                or (d._ignores_elbereth(mon) and name not in _LICHES)):
            return False
        if max(abs(pos[0] - here[0]), abs(pos[1] - here[1])) == 1:
            close[pos] = name
    if not close or target not in seen:
        return False
    # Focus on a second attacker, a contact caster or damage at a lethal pace.
    if not (set(close) - {target} or set(close.values()) & _LICHES or lost * 2 >= b.hitpoints):
        return False
    a._dg29_ward = (now if now - prev >= 8 else start, now, count + 1)
    a.log(f"DEEPGUARD Castle ward D{b.depth} T{now} hp={b.hitpoints} lost={lost} "
          f"attack={target} adjacent={sorted(close.values())}")
    a.engrave("Elbereth")
    return True
