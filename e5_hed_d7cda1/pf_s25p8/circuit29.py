"""Avoid repeated detours to hidden, passive monsters during shallow training.

Only optional item checks and exploration use this memory. Neither move nor
combat consumes an action here. Counters survive an ordinary policy restart.
"""

WINDOW = 180
REPEATS = 6
LIMIT = 12


def _training(a):
    b = a.blstats
    return (b.dungeon_number == 0 and 1 <= b.depth <= 4
            and not a.global_logic.dive.diving and not a._terrain_view
            and not a.character.prop.blind and not a.character.prop.hallu)


def bump(a, y, x, monsters, ranged_only):
    """Count blocked steps per square, including when goals alternate."""
    if not _training(a):
        return
    pos = int(y), int(x)
    glyph = a.glyphs[pos]
    if (a.monster_tracker.peaceful_monster_mask[pos] or monsters.is_pet(glyph)
            or not monsters.is_monster(glyph)):
        return
    mon = monsters.permonst(glyph)
    if mon.mname not in ranged_only or mon.mname == "Oracle":
        return
    key = a.current_level().key(), pos
    memory = getattr(a, "_circuit29", None)
    if memory is None:
        memory = a._circuit29 = {}
    now = int(a.blstats.time)
    xp = int(a.blstats.experience_points)
    prior = memory.pop(key, None)
    first, count, until = now, 0, 0
    if prior and prior[0] == mon.mname:
        _, start, old_xp, hits, held = prior
        if held > now:
            memory[key] = prior
            return
        if not held and xp == old_xp and 0 <= now - start <= WINDOW:
            first, count = start, hits
    count += 1
    if count >= REPEATS:
        until = now + (240 if mon.mmove == 0 else 45)
        a.log(f"CIRCUIT {mon.mname} at {key} after {count} blocked walks until {until}")
    if len(memory) >= LIMIT:
        del memory[next(iter(memory))]
    memory[key] = mon.mname, first, xp, count, until


def detours(a, monsters):
    """Short-lived planning exclusions. Clear one as soon as the square is free."""
    memory = getattr(a, "_circuit29", None)
    if not memory or not _training(a):
        return ()
    b = a.blstats
    now = int(b.time)
    level = a.current_level().key()
    result = []
    for key, entry in tuple(memory.items()):
        name, start, _, _, held = entry
        floor, pos = key
        if now < start or now >= (held or start + WINDOW + 1):
            del memory[key]
            continue
        if floor != level:
            continue
        glyph = a.glyphs[pos]
        adjacent = max(abs(pos[0] - int(b.y)), abs(pos[1] - int(b.x))) <= 1
        visible = monsters.is_monster(glyph)
        if (pos == (b.y, b.x) or a.monster_tracker.peaceful_monster_mask[pos]
                or monsters.is_pet(glyph) or (adjacent and not visible)
                or (visible and monsters.permonst(glyph).mname != name)):
            del memory[key]
        elif held:
            result.append(pos)
    return tuple(result)
