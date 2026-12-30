"""Spend a timed Castle lift only before the first speculative self-polymorph."""

from math import ceil
import re


def chance(turns, blessed):
    """Fraction of base lift durations reaching the budget. No assumed speed bonus.

    potion.c first sets a timeout of one and then adds 250..299 (blessed)
    or 10..149 (uncursed). Charge the initial turn to drinking.
    """
    low, high = (250,299) if blessed else (10,149)
    return max(0, high-max(low,ceil(turns))+1)/(high-low+1)


def budget(path_cost, west_water, rock, unknown, dwarf):
    """Estimate turns to dry ground beyond the east channel.

    Native cl_route includes its own danger penalties and 0.75 per water
    step to x=9. Restore a full step and price non-dwarf digs at nine
    turns instead of three. Past x=9 allow 44 across the dry strip,
    nine to the east corner, six to land and five for interruptions.
    """
    extra = 0 if dwarf else 6*rock + 3*unknown
    return ceil(path_cost + .25*west_water + extra + 44 + 9 + 6 + 5)


def observed(a, item):
    obs = getattr(a,"_observation",None)
    if obs is None:
        obs = a.last_observation
    letter = ord(a.inventory.items.get_letter(item))
    rows = (obs["inv_letters"] == letter).nonzero()[0]
    if len(rows) != 1:
        return False
    i = int(rows[0])
    text = bytes(obs["inv_strs"][i]).split(bytes(1),1)[0].decode("latin-1")
    return (text == item.text and int(obs["inv_oclasses"][i]) == item.category
            and int(obs["inv_glyphs"][i]) in item.glyphs)


def select(c):
    from . import castle_cross as cc, castle_power, homeward, jf_config, power, power_route, tele_route, utils
    from .character import Character
    from .glyph import G, Hunger, SS
    import nle.nethack as nh
    a, t = c.agent, c._tries
    # A previous zap may be part of a purposeful chain. Never intervene
    # between zaps, during a transformed life or after a failed drink.
    if (t.get("pw_polyzaps") or t.get("liftlab_used") or t.get("cfp_stuck",0) >= 3
            or not jf_config.CL_ROUTE or not jf_config.CASTLE_POLY
            or getattr(a,"_poly_control_turn",None) is not None
            or getattr(a,"_cfp_form",None) or getattr(a,"_wish_pending",None)
            or getattr(a,"wish_text",None) or hasattr(a,"_shrine12")):
        return None
    choices = []
    for it in c._items():
        if (it.category != nh.POTION_CLASS or not it.is_unambiguous()
                or it.object != power.LEV_POTION or it.shop_status != it.NOT_SHOP
                or it.equipped or it.count < 1 or it.status not in (it.BLESSED,it.UNCURSED)):
            continue
        # The inventory manager may coerce unknown beatitude to UNCURSED.
        m = re.match(r"^(?:an?|[0-9]+) (blessed|uncursed) ",it.text or "")
        if m and (m.group(1) == "blessed") == (it.status == it.BLESSED) and observed(a,it):
            choices.append(it)
    if not choices:
        return None
    wand = castle_power._poly_wand(a)
    if wand is None or wand.shop_status != wand.NOT_SHOP or not observed(a,wand):
        return None
    b, prop, level = a.blstats, a.character.prop, a.current_level()
    if (b.dungeon_number != 0 or not 25 <= b.depth <= 29 or b.level_number != b.depth
            or level.key() != (0,b.depth) or c.castle_key != level.key() or c.given_up
            or not cc._west_phase(c) or c._floating() or cc.form_permonst(a) is not None
            or b.carrying_capacity or b.hunger_state >= Hunger.WEAK or prop.blind or prop.stun
            or prop.confusion or prop.polymorph or prop.hallu or prop.stoned
            or b.hitpoints < max(25,cc.CL_HP_KNOWN*b.max_hitpoints)
            or a.in_pit() or c.dive._in_own_pit() or cc._cl_webbed(c)
            or level.objects[b.y,b.x] in G.TRAPS or level.objects[b.y,b.x] == SS.S_sink
            or utils.any_in(a.glyphs,G.SWALLOW) or level.shop[b.y,b.x] or level.shop_interior[b.y,b.x]
            or "start" in a.global_logic.homeward.tries
            or (a.last_observation["inv_glyphs"] == homeward.REAL).any()
            or c._wet_around(*c._pos()) or cc._hostile_glyphs_within(c,2)):
        return None
    # Leave all lasting options, proven control and credible narrow
    # control identifications to the existing planners. A broad ring
    # appearance by itself does not establish control.
    for i in c._items():
        if i.category == nh.RING_CLASS and len(i.objs) <= 5 and "polymorph control" in cc._names(i):
            return None
    if (cc.lift_candidates(c) or cc.mb_test_pending(c) or tele_route.wishing_wand(a) is not None
            or power_route.tc_known(a) or getattr(a.character,"teleport_control",False)
            or c._cold_source() is not None or b.time < t.get("cl_route_off_until",-1)):
        return None
    route = cc.cl_route(c)
    if route is None:
        return None
    path, half, cost = route
    if not path or path[-1] not in cc._cl_water_dist():
        return None
    kinds = [cc._cl_kind(c,*q) for q in path[:-1]]
    if ("unknown" in kinds and not cc._cl_can_dig(c)) or any(c._monster_at(*q) for q in path):
        return None
    turns = budget(cost,cc._cl_water_dist()[path[-1]],kinds.count("wall")+kinds.count("boulder"),
                   kinds.count("unknown"),a.character.race == Character.DWARF)
    it = max(choices,key=lambda p:p.status == p.BLESSED)
    # A heuristic gate on the duration draw only. Combat and replanning
    # can add turns, and a milky or smoky bottle may not grant a lift.
    if chance(turns,it.status == it.BLESSED) < 1/3:
        return None
    return it,turns


def use(c):
    # Recheck after Strategy has yielded. The actual quaff and lift
    # observation are the same ones used by the normal crossing.
    action = select(c)
    if action is None:
        return False
    item, turns = action
    c._tries["liftlab_used"] = True
    c._log(f"lift before speculative polymorph, estimated {turns} turns")
    c._try("potion",item)
    return True
