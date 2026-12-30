"""Stationary defense on the raven island, using only live attack messages.

A new pit deletes the old engraving. A flood can move the hero to another
unmarked square. Neither event tells us that the *next* blind engraving
worked. A fresh raven bite, miss or blinding claw is evidence against it.
"""
import re


CONTACT = re.compile(r"\b(?:The raven|It) (?:bites!|(?:just )?misses[!.]|blinds you!)")
OTHER = ("swings itself", "cannot escape", "wraps itself", "grabs you", "engulf",
         "being crushed", "swallow", "you are hit", "venom", "cobra", "you can see again")
PER_SPELL = 5
PER_LEVEL = 12


def response(msg, spell, place, turn, previous, steady):
    """Distinguish a new attack from a stale unseen-monster marker."""
    if (not 0 <= turn-spell[1] < 16 or previous.get("turn", -1) >= turn
            or any(t in msg.lower() for t in OTHER)):
        return None
    same = previous.get("spell") == spell
    if CONTACT.search(msg):
        if previous.get("total", 0) >= PER_LEVEL:
            return None
        if same and previous["n"] >= PER_SPELL:
            return None
        return "write"
    # Dust cannot be read while blind. For one quiet round after writing,
    # avoid attacking through it. Never spend an action to test the word.
    if (same and previous.get("place") == place and turn == previous["turn"] + 1
            and steady and "engraving beneath you fades" not in msg.lower()):
        return "keep"
    return None


def plan(d):
    a = d.agent
    b = a.blstats
    if (not d.diving or b.dungeon_number != 0 or not 21 <= b.depth <= 28
            or not a.character.prop.blind or d._blind_since is None or not d.on_medusa_level()):
        return None

    import nle.nethack as nh
    from . import homeward, mission, power_route, utils
    from .glyph import G, Hunger, SS

    lv, key = a.current_level(), d.medusa_level
    pos = int(b.y), int(b.x)
    if (b.prop_mask != nh.BL_MASK_BLIND or b.level_number != b.depth or key != (0, b.depth)
            or key != lv.key() or key in d.undiggable or d.castle.castle_key == key
            or d._medusa_variant.get(key) != "medusa-3" or d._map_char(*pos) != "."
            or b.hunger_state >= Hunger.WEAK or b.carrying_capacity > 1 or a.character.prop.polymorph
            or lv.shop[pos] or lv.shop_interior[pos] or pos in lv.altars or pos in lv.stair_destination
            or lv.objects[pos] in G.ALTAR or lv.objects[pos] in G.STAIR_UP or lv.objects[pos] in G.STAIR_DOWN
            or lv.objects[pos] in (SS.S_trap_door, SS.S_hole, SS.S_pool, SS.S_water)
            or d._blind_since < d._raven_arrival_turn or b.time-d._eel_hold_turn <= 3
            or d._deep_on_scare() or (d._scare_spot is not None and d._scare_spot[:2] == (key, pos))
            or d._lift is not None or d.levitating() or d.castle._floating()
            or (a.inventory.engraving_below_me or "").strip().lower() == "elbereth"):
        return None
    stamp = key, int(d._blind_since)
    place = pos, bool(d._in_own_pit())
    prev = getattr(d, "_landfall29", {})
    quiet = prev.get("spell") == stamp and b.hitpoints >= prev["hp"]
    choice = response(a.message or "", stamp, place, int(b.time), prev, quiet)
    if (not choice or not a.can_engrave() or d._dig_wand() is not None or d._cold_item() is not None
            or utils.any_in(a.glyphs, G.SWALLOW) or hasattr(a, "_shrine12")
            or "start" in a.global_logic.homeward.tries or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or not mission.can_use_route(a) or power_route._wish_route_pending(a)):
        return None
    if any(getattr(row[3], "mname", "") not in ("raven", "unknown")
           and max(abs(row[1]-pos[0]), abs(row[2]-pos[1])) <= 2 for row in a.get_visible_monsters()):
        return None
    # An unidentified bite is enough only after a real raven has been seen.
    if key not in d._raven_levels and "The raven " not in (a.message or ""):
        return None
    return choice, stamp, place


def strategy(d):
    from .strategy import Strategy

    def protect():
        choice = plan(d)
        if choice is None or choice[0] != "write":
            yield False
            return
        yield True
        a = d.agent
        # Higher priority guards (healing, prayer, escape items, a horn)
        # remain active at every update. Never return to a stale APPLY after
        # another bite without checking the new observation.
        for _ in range(PER_SPELL):
            _, stamp, place = choice
            level, _ = stamp
            (y, x), pit = place
            turn = int(a.blstats.time)
            prev = getattr(d, "_landfall29", {})
            n = 1 + (prev["n"] if prev.get("spell") == stamp else 0)
            d._landfall29 = dict(spell=stamp, place=place, n=n, total=prev.get("total", 0)+1,
                                 turn=turn, hp=int(a.blstats.hitpoints))
            # Both inherited dig phases consult these timestamps. Do not
            # charge a blind attempt against their sighted read-back limits.
            wrote = d.__dict__.setdefault("_engrave_turn", {})
            wrote[level, y, x, pit] = wrote[level, y, x, "blind"] = turn
            a.log(f"LANDFALL raven cover t={turn} pos={(y, x)} pit={pit} attempt={n}")
            if not a.engrave("Elbereth") or a.blstats.time <= turn:
                return
            choice = plan(d)
            if choice is None or choice[0] != "write" or choice[1:] != (stamp, place):
                return

    return Strategy(protect)
