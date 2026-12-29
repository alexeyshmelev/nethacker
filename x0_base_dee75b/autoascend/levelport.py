"""Resupply after a successful controlled scroll jump into or within Gehennom."""

import re

from nle.nethack import actions as A


# hypothesis: Restock for a second jump in the Valley, then save remaining wishes for protection.
def on_arrival(agent, route, blank_scroll, *, from_gehennom):
    if from_gehennom:
        agent._tele_route_done = True

    prop = agent.character.prop
    if prop.blind or prop.confusion or prop.stun or prop.hallu or prop.polymorph or agent.get_visible_monsters():
        return
    if from_gehennom:
        wand = route.wishing_wand(agent)
        charging = route.charging_scroll(agent)
        if (wand is not None and not route._recharged(agent, wand) and charging is not None
                and charging.is_unambiguous() and charging.object == route.CHARGING_SCROLL
                and charging.status != charging.CURSED):
            route._read_charging(agent, wand, charging)
        return

    if route.TELE_SCROLL not in agent.inventory.item_manager.object_to_glyph:
        return

    items = agent.inventory.items
    paper = next((item for item in items if item.is_unambiguous() and item.object == blank_scroll
                  and item.status == item.CURSED), None)
    if paper is None:
        return
    for marker in items:
        if not marker.is_unambiguous() or marker.object.name != 'magic marker' or marker.status == marker.BLESSED:
            continue
        charges = re.fullmatch(r'\d+:(\d+)', marker.uses or '')
        if not charges or int(charges[1]) >= 20:
            break
    else:
        return

    marker_letter = items.get_letter(marker)
    paper_letter = items.get_letter(paper)

    def write():
        if 'What do you want to use or apply?' not in agent.single_message:
            return
        yield marker_letter
        if 'What do you want to write on?' not in agent.single_message:
            return
        yield paper_letter
        if 'What type of scroll do you want to write?' in agent.single_message:
            yield from 'teleportation\r'

    with agent.atom_operation():
        agent.step(A.Command.APPLY, write())
    items.update(force=True)
    agent.log(f'LEVELPORT resupply: {agent.single_message!r}')
