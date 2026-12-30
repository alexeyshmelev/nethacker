"""Last-resort Castle breach after the lift and dry opening plans fail.

In NLE 1.3.0 a striking ray crosses the raised span and breaks the
portcullis. Only the doorless gateway and three west bank squares
border the resulting single moat tile. A mobile unburdened hero can
crawl back to shore, losing paper supplies. Recheck every attempt.
Try musical fear before exposing the bank. Accept only directly observed
debris or missiles over our former gate. A minor hit need not reset the
crossing, but alarm remains in force for volleys, wands or low reserves.
"""
from . import drawbridge30 as dry

HOLD = (3, 8)
EDGE = (4, 8)
BANKS = ((4, 7), EDGE, (4, 9))
SPAN = (5, 8)
GATE = (6, 8)
FLANKS = ((5, 7), (5, 9))
EAST = ((7, 7), (7, 8), (7, 9))


def weapon(g, api):
    a = g.agent
    for i in a.inventory.items:
        if (i.is_wand() and i.is_unambiguous() and i.object.name == "striking"
                and not api.power._empty(a, i) and dry.bound(a, i)):
            return "striking", i
    if g._spell("force bolt", 5):
        return "force bolt", None
    return None


def free(g, api, q, symbols):
    a = g.agent
    key = api.to_bot(*q)
    return (dry.clear(g, q, symbols, api.to_bot)
            and not a.monster_tracker.monster_mask[key]
            and not a.monster_tracker.peaceful_monster_mask[key])


def retreat(g, api):
    if (g._pos() in BANKS and g.tries["bridge_back"] < 2 and g._walkable(HOLD)
            and free(g, api, HOLD, api.G.FLOOR) and not g._nearby(HOLD)):
        return "retreat", HOLD
    return None


def named(api, glyph):
    nh = api.nh
    glyph = int(glyph)
    if nh.glyph_is_normal_object(glyph):
        return nh.objdescr.from_idx(nh.glyph_to_obj(glyph)).oc_name
    return None


def landing(g, api, q=GATE):
    """dbridge.c removes the wall and traps before scattering the chains."""
    if q in BANKS:
        if free(g, api, q, api.G.FLOOR):
            return True
        if g._sym(q) not in api.G.FLOOR or not g._walkable(q):
            return False
    elif q != GATE:
        return False
    elif free(g, api, q, (api.SS.S_ndoor,)):
        return True
    t, a = g.tries, g.agent
    glyph = int(g._glyph(q))
    if (not t["bridge_blast"] or t["bridge_seal"] not in api.UP
            or not 0 <= a.blstats.time - t["bridge_turn"] <= 14
            or g._sym(q) in api.G.TRAPS or not free(g, api, q, (glyph,))):
        return False
    # Accept only checked debris on the former wall or known dry bank. No
    # assumption about monsters, corpses, rocks, stacks or stale map data.
    specials = a.last_observation.get("specials")
    if specials is not None and int(specials[api.to_bot(*q)]) & api.nh.MG_OBJPILE:
        return False
    return named(api, glyph) in ("iron chain", "dagger", "knife", "spear", "dart",
                                 "arrow", "crossbow bolt", "javelin")


def realign(g, api, p, names):
    # A failed crawl can land us one row off the only clear beam.
    # Prove a safe centre step and an available eviction first. Recheck
    # the soldier, bystanders and wand again after we actually move.
    t, a = g.tries, g.agent
    if (p not in (BANKS[0], BANKS[2]) or not (t["bridge_hop"] or t["bridge_side"]) or t["bridge_align"] >= 2
            or t["evict"] >= 3 or t["target", GATE] >= 2 or names.get(GATE) not in api.SOLDIER_NAMES
            or g._nearby(p) or g._nearby(EDGE) or not g._walkable(EDGE)
            or not landing(g, api, EDGE) or not api.valley29._safe_beam(g, EDGE)
            or not all(free(g, api, q, (api.SS.S_pool,)) for q in FLANKS + (SPAN,))):
        return None
    wand = g._wand("teleportation")
    if wand is not None and dry.bound(a, wand):
        return "align", EDGE
    return None


def leave_ice(g, api):
    # The hero hides the terrain glyph on the ice. Only accept the
    # immediately preceding deliberate step, never an unexplained move.
    t, a = g.tries, g.agent
    b = a.blstats
    if (not t["bridge_blast"] or t["bridge_seal"] not in api.UP
            or t["bridge_ice"] != 1 or t["bridge_exit"] >= 2
            or not 0 <= b.time - t["bridge_ice_turn"] <= 4 or getattr(a, "_terrain_view", False)):
        return None
    if (dry.ready(b) and not a._hurt_recently(3) and not g.dive.shot_recently()
            and not g._nearby(GATE) and landing(g, api)
            and not any(m.mname == "minotaur" and max(abs(y-b.y), abs(x-b.x)) <= 4
                        for _, y, x, m, _ in a.get_visible_monsters())
            and all(free(g, api, q, (api.SS.S_pool,)) for q in FLANKS)):
        return "finish", GATE
    if (not g._nearby(EDGE) and landing(g, api, EDGE) and g._walkable(EDGE)
            and t["bridge_back"] < 2):
        return "withdraw", EDGE
    return None


def jumping_boots(a, api):
    # Armor appearances shuffle. Require a known worn pair and its
    # unique, current inventory slot before assuming a straight jump.
    obs = a.last_observation
    for i in a.inventory.items:
        if (i.category != api.nh.ARMOR_CLASS or not i.equipped or i.at_ready or i.count != 1
                or not i.is_unambiguous() or i.object.name != "jumping boots" or not i.text
                or "jumping boots" not in i.text.split(" named ")[0].split(" called ")[0]
                or "(being worn)" not in i.text or i.shop_status != i.NOT_SHOP
                or i.status not in (i.UNCURSED, i.BLESSED) or " cursed " in " " + i.text + " "
                or "unpaid" in i.text or len(i.glyphs) != 1):
            continue
        letter = a.inventory.items.get_letter(i)
        if not isinstance(letter, str) or len(letter) != 1:
            continue
        slots = [j for j, v in enumerate(obs["inv_letters"]) if int(v) == ord(letter)]
        if len(slots) != 1:
            continue
        k = slots[0]
        if (int(obs["inv_glyphs"][k]) == int(i.glyphs[0])
                and int(obs["inv_oclasses"][k]) == i.category
                and bytes(obs["inv_strs"][k]).split(bytes(1), 1)[0].decode("latin-1") == i.text):
            return True
    return False


def leap_plan(g, api, p):
    # apply.c requires squared distance five for a natural Knight jump.
    # walk_path visits the moat in our original row before the gate.
    a, t = g.agent, g.tries
    b, ch = a.blstats, a.character
    knight = getattr(ch, "role", None) is not None and ch.role == getattr(ch, "KNIGHT", None)
    if (t["bridge_leap"] or not t["bridge_blast"] or t["bridge_seal"] not in api.UP
            or p not in BANKS or getattr(b, "strength", 0) < 6 or b.prop_mask
            or b.hunger_state >= 2 or b.carrying_capacity or ch.prop.polymorph or ch.prop.blind
            or ch.prop.hallu or ch.prop.stun or ch.prop.confusion or ch.prop.stoned
            or getattr(a, "_no_kick_until", -1) > b.time or getattr(a, "_beartrap_at", None)
            or not g.on_castle() or g._nearby(GATE) or a.in_pit() or g.dive.castle._floating()):
        return None
    boots = jumping_boots(a, api)
    if not knight and not boots:
        return None
    from nle.nethack import actions as A
    controls = (getattr(A.Command, "JUMP", None), A.Command.ESC, A.MiscDirection.WAIT,
                A.CompassDirection.E, A.CompassDirection.N, A.CompassDirection.S)
    if any(key not in api.nh.ACTIONS for key in controls):
        return None
    if boots or p != EDGE:
        return "leap", GATE
    if not t["bridge_side"] and not a._hurt_recently(3) and not g.dive.shot_recently():
        for q in (BANKS[0], BANKS[2]):
            if (g._walkable(q) and landing(g, api, q) and not g._nearby(q)
                    and free(g, api, (5, 2*q[1]-8), (api.SS.S_pool,))):
                return "sidestep", q
    return None


def leap(g, api):
    from nle.nethack import actions as A
    a = g.agent
    b = a.blstats
    start, target = (int(b.y), int(b.x)), api.to_bot(*GATE)
    lane = [(api.to_bot(*q), int(g._glyph(q))) for q in FLANKS + (SPAN, GATE)]

    def valid(cursor):
        # blstats is updated only after the whole iterator finishes.
        obs = a._observation
        raw = obs["blstats"]
        return (a.cursor_pos == cursor and (raw[1], raw[0]) == start
                and raw[20] == b.time and raw[23] == b.dungeon_number and raw[24] == b.level_number
                and raw[25] == 0 and not obs["misc"][2]
                and all(int(obs["glyphs"][cell]) == glyph for cell, glyph in lane))

    def select():
        if not a.single_message.startswith("Where do you want to jump?"):
            return
        y, x = start
        if not valid(start):
            yield A.Command.ESC
            return
        if y != target[0]:
            yield A.CompassDirection.S if y < target[0] else A.CompassDirection.N
            y = target[0]
        for _ in range(2):
            if not valid((y, x)):
                yield A.Command.ESC
                return
            yield A.CompassDirection.E
            x += 1
        if (y, x) != target or not valid(target):
            yield A.Command.ESC
            return
        yield A.MiscDirection.WAIT

    g.tries["bridge_leap"] += 1
    with a.atom_operation():
        a.step(A.Command.JUMP, select())
    if g.on_castle() and g._pos() == GATE and a.blstats.time > b.time:
        g.opened = True
        g._mile("bridge-leap-landed")
        g._mile("bridge-landed")
    return True


def minor(g, p):
    """One small hit since the blast, even if the hero regenerated."""
    a, d, t = g.agent, g.dive, g.tries
    b = a.blstats
    turn = t["bridge_turn"]
    if (p not in BANKS or not t["bridge_blast"] or not 0 <= b.time-turn <= 8
            or not d.shot_recently() or t["bridge_hp"] < 42 or b.hitpoints < 42 or b.armor_class > 3
            or 3*b.hitpoints < 2*b.max_hitpoints or g._nearby(p)
            or any(v in (a.message or "") for v in ("hits you", "zaps a wand", "You can move again"))):
        return False
    last, loss, hits = t["bridge_hp"], 0, 0
    history = [(stamp, hp) for stamp, hp in getattr(d, "_hp_history", ()) if turn <= stamp <= b.time]
    for _, hp in history + [(b.time, b.hitpoints)]:
        if hp < last:
            loss += last-hp
            hits += 1
        last = hp
    return hits <= 1 and loss <= 6


def horn_or_scatter(g, api, p, nearby, renew=False):
    from . import opp_items
    a, t = g.agent, g.tries
    b = a.blstats
    if (nearby and t["scatter"] < 5 and (renew or b.time >= t["quiet_until"])
            and b.hitpoints >= 30 and b.hunger_state < 2 and not a.character.prop.hallu):
        for item in a.inventory.items:
            if (item.category == api.nh.TOOL_CLASS and item.objs
                    and opp_items.TOOLED_HORN in item.objs and set(item.objs) <= opp_items.HORNS
                    and dry.bound(a, item) and named(api, item.glyphs[0]) == "tooled horn"
                    and any((x-p[0])**2 + (y-p[1])**2 < opp_items.scare_radius2(a, item)
                            for x, y in nearby)):
                return "scatter", item
    return api.valley29._scatter(g, p, nearby)


def cover(g, api):
    """A tooled horn affects soldiers and eels through the unopened wall.
    wake_nearto on destruction does not remove fear. Never use a bugle.
    """
    t, a = g.tries, g.agent
    if t["scatter"] or t["bridge_blast"] or t["bridge_edge"] or a.blstats.hitpoints < 45:
        return None
    # Check that the instrument reaches the gateway and the beam lane is safe.
    if not api.valley29._safe_beam(g, HOLD):
        return None
    scare = horn_or_scatter(g, api, HOLD, [GATE])
    if scare and dry.bound(a, scare[1]) and named(api, scare[1].glyphs[0]) == "tooled horn":
        return "cover", scare
    return None


def plan(g, api):
    """Only called within the parent policy safety and Castle checks."""
    a, p, t = g.agent, g._pos(), g.tries
    b = a.blstats
    if g.opened or g.phase == "wand":
        return None
    if p == SPAN:
        return leave_ice(g, api)
    if p[0] > 4:
        return None
    if p in BANKS and (t["bridge_edge"] or t["bridge_blast"]) and any(
            text in (a.message or "") for text in ("swings itself around you", "cannot escape from")):
        return "release", None
    if not t["bridge_blast"] and not t["bridge_edge"] and not weapon(g, api):
        return None
    hit = a._hurt_recently(3) or g.dive.shot_recently()
    if (not dry.ready(b) or (hit and not minor(g, p))
            or getattr(a, "_terrain_view", False)
            or any(m.mname == "minotaur" and max(abs(y-b.y), abs(x-b.x)) <= 4
                   for _, y, x, m, _ in a.get_visible_monsters())):
        return retreat(g, api)
    if (getattr(a, "_tele_letter", None) is not None or api.power_route.tc_known(a)
            or api.power_route.tele_scrolls(a)
            or any(i.equipped and i.category == api.nh.AMULET_CLASS
                   and any(getattr(o, "name", None) == "magical breathing" for o in i.objs)
                   for i in a.inventory.items)):
        return None
    fired = t["bridge_blast"]
    if not fired and (dry.source(g, api.power) or t["bridge_back"]):
        return None
    # Give a covered, completely quiet bank two extra tries. Recheck
    # before each step. An occupied lane or a new hit ends this extension.
    extra = (fired and t["bridge_hop"] >= 4 and t["bridge_cover"] and not hit
             and b.time-t["bridge_turn"] <= 8 and b.hitpoints >= max(50, t["bridge_hp"])
             and b.armor_class <= 3
             and not any(g._busy(q) for q in EAST + FLANKS + (GATE, SPAN)))
    if fired and (not 0 <= b.time - t["bridge_turn"] <= 14
                  or t["bridge_hop"] >= (6 if extra else 4) or t["bridge_back"] >= 2
                  or p not in BANKS + (HOLD,)):
        return retreat(g, api)
    if not fired:
        shot = weapon(g, api)
        if not shot or b.hitpoints < 42 or t["bridge_path"] >= 20 or t["bridge_edge"] >= 3:
            return None
        if p not in (HOLD, EDGE):
            if (p[0] > 3 or g._nearby(p)
                    or not (p in api.WEST_COURTYARD or -7 <= p[0] < 0 and 0 <= p[1] <= 16)):
                return None
            path = g._path(p, HOLD)
            if path and len(path) <= 14 and path[0][0] <= 3 and g._walkable(path[0]):
                return "approach", HOLD
            return None
    water = ("giant eel", "electric eel", "shark", "crocodile")
    if t["bridge_ice"]:
        return retreat(g, api)
    ice = (fired and t["bridge_seal"] in api.UP and not hit
           and free(g, api, SPAN, (api.SS.S_ice,)) and g._sym(SPAN) not in api.G.TRAPS)
    if not ice and not free(g, api, SPAN, (api.SS.S_pool,)):
        # Deter a verified water monster, but never enter a covered span.
        if not fired or api.valley29._enemy(g, SPAN) not in water:
            return retreat(g, api)
    if not fired and not free(g, api, GATE, api.UP):
        return retreat(g, api)
    threats = [q for q in FLANKS + (SPAN, GATE) + EAST if g._busy(q)]
    if threats:
        names = {q: api.valley29._enemy(g, q) for q in threats}
        if any(n not in api.SOLDIER_NAMES + water for n in names.values()):
            return retreat(g, api)
        scatter = horn_or_scatter(g, api, p, threats)
        if scatter and dry.bound(a, scatter[1]):
            return "defend", scatter
        if (p in (HOLD, EDGE) and names.get(GATE) in api.SOLDIER_NAMES
                and SPAN not in threats and fired and t["evict"] < 3 and t["target", GATE] < 2
                and not g._nearby(p) and api.valley29._safe_beam(g, p)):
            wand = g._wand("teleportation")
            if wand is not None and dry.bound(a, wand):
                return "defend", ("evict", (wand, GATE))
        if fired and not ice and not hit:
            step = realign(g, api, p, names)
            if step:
                return step
            # A soldier returning after the first crawl disproves the
            # assumed quiet period. Permit one urgent repeat after cover
            # only if the direct shot and safe realignment both failed.
            if (t["bridge_hop"] and t["bridge_cover"] and t["scatter"] == 1
                    and b.time < t["quiet_until"] and b.hitpoints >= 50 and b.armor_class <= 3
                    and p in BANKS and not g._nearby(p) and not g._nearby(EDGE)
                    and names.get(GATE) in api.SOLDIER_NAMES and len(threats) <= 2
                    and all(q in EAST + (GATE,) for q in threats)
                    and all(free(g, api, q, (api.SS.S_pool,)) for q in FLANKS + (SPAN,))):
                signal = horn_or_scatter(g, api, p, threats, renew=True)
                if (signal and dry.bound(a, signal[1])
                        and named(api, signal[1].glyphs[0]) == "tooled horn"):
                    return "renew", signal
        if any(q not in EAST for q in threats) or len(threats) > 1:
            return retreat(g, api)
    if g._nearby(p):
        return retreat(g, api)
    if fired and (not landing(g, api) or not (ice or free(g, api, SPAN, (api.SS.S_pool,)))):
        return retreat(g, api)
    if p == HOLD:
        if not all(free(g, api, q, (api.SS.S_pool,)) for q in FLANKS):
            return None
        if (t["bridge_edge"] < 3 and free(g, api, EDGE, api.G.FLOOR)
                and g._walkable(EDGE) and not g._nearby(EDGE)):
            return cover(g, api) or ("edge", EDGE)
        return None
    if not fired:
        # Stand one step nearer than for a dry opening to reach the water
        # before the newly awakened soldiers plug the only east exit.
        if (p == EDGE and b.hitpoints >= 42 and api.valley29._safe_beam(g, p)
                and free(g, api, HOLD, api.G.FLOOR)):
            return "blast", shot
        return retreat(g, api)
    if ice:
        # A guard can freeze the moat. Walk only over live, visible ice
        # and retain a clear square to return to if the gate is reoccupied.
        if (p in BANKS and not g._nearby(GATE)
                and all(free(g, api, q, (api.SS.S_pool,)) for q in FLANKS)
                and (p == EDGE or (g._walkable(EDGE) and landing(g, api, EDGE)))):
            return "ice", SPAN
        return retreat(g, api)
    if (p in BANKS and any(q != p and landing(g, api, q) for q in BANKS)
            and all(free(g, api, q, (api.SS.S_pool,)) for q in FLANKS)):
        return leap_plan(g, api, p) or ("hop", SPAN)
    return retreat(g, api)


def act(g, decision, api):
    a, t = g.agent, g.tries
    if plan(g, api) != decision:
        return False
    kind, arg = decision
    g._mile("bridge-" + kind)
    if kind == "leap":
        return leap(g, api)
    if kind == "release":
        return g._held_escape()
    if kind in ("cover", "defend", "renew"):
        if kind == "cover":
            t["bridge_cover"] += 1
        return api.valley29.act(g, arg)
    if kind == "approach":
        t["bridge_path"] += 1
        return g._go(HOLD, "dry approach")
    if kind == "blast":
        how, wand = arg
        t["bridge_blast"] += 1
        t["bridge_turn"] = int(a.blstats.time)
        t["bridge_hp"] = int(a.blstats.hitpoints)
        t["bridge_seal"] = int(g._glyph(GATE))
        if wand is None:
            t[how] += 1
            a.cast(how, (0, 1))
        else:
            a.zap(wand, "e")
        return True
    if kind == "edge":
        t["bridge_edge"] += 1
    elif kind == "retreat":
        t["bridge_back"] += 1
    elif kind == "sidestep":
        t["bridge_side"] += 1
    elif kind == "align":
        t["bridge_align"] += 1
    elif kind == "ice":
        t["bridge_ice"] += 1
        t["bridge_ice_turn"] = int(a.blstats.time)
    elif kind in ("finish", "withdraw"):
        t["bridge_exit"] += 1
        if kind == "withdraw":
            t["bridge_back"] += 1
    elif kind == "hop":
        t["bridge_hop"] += 1
        if g._glyph(GATE) != api.SS.S_ndoor:
            g._mile("bridge-debris")
        if a._hurt_recently(3) or g.dive.shot_recently():
            g._mile("bridge-glance")
    else:
        return False
    with a.atom_operation():
        a.direction(a.calc_direction(a.blstats.y, a.blstats.x, *api.to_bot(*arg)))
    if kind in ("hop", "finish") and g.on_castle() and g._pos() == GATE:
        g.opened = True
        g._mile("bridge-landed")
    return True
