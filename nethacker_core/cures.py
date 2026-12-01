"""Conservative, observation-only sickness cures for the vendored agents.

Rule source: NLE 1.3.0's NetHack 3.6.7, src/potion.c, dodrink(), peffects()
and healup(). Blessed healing and noncursed extra/full healing cure both
food poisoning and terminal illness even at full HP. The potion's effect is
not applied when a milky/smoky bottle releases its occupant, so those
appearances are excluded here.

An Item.status of UNCURSED is insufficient evidence in these agents: their
legacy parser converts UNKNOWN to UNCURSED. Only an explicit BUC adjective
at the start of the observed inventory description is accepted. This
intentionally misses some valid cures rather than manufacturing knowledge.
"""

from __future__ import annotations

import re
from typing import Any


_BUC_PREFIX = re.compile(r"^(?:a |an |\d+ )?(blessed|uncursed|cursed)\b")
_POTION_ORDER = {"healing": 0, "extra healing": 1, "full healing": 2}
_ENVIRONMENT_DRINK_PROMPTS = (
    "Drink from the fountain?",
    "Drink from the sink?",
    "Drink the water around you?",
)


def observed_beatitude(item: Any) -> str | None:
    """Return BUC supported by visible text, never an inferred status field.

    Anchoring before the object name prevents a player-assigned name such
    as ``a potion named blessed`` from becoming a false safety guarantee.
    """
    text = getattr(item, "text", None)
    if not isinstance(text, str):
        return None
    match = _BUC_PREFIX.match(text.strip())
    return match.group(1) if match else None


def choose_sickness_cure(agent: Any, nh: Any) -> Any | None:
    """Select an immediately carried, known potion for observed sickness.

    The selector uses only the supplied observation and inventory. It does
    not search bags, inspect engine memory, or consume a turn. Concurrent
    stoning, sliming, or strangling retain the existing emergency policy's
    priority. In particular, strangling prevents drinking altogether.

    Among eligible potions, preserve stronger healing and blessed bottles
    when a cheaper cure is available. This is a resource heuristic, not a
    proof that this choice maximizes survival in every combat state.
    """
    observation = getattr(agent, "last_observation", None)
    if observation is None:
        return None
    turn = getattr(getattr(agent, "blstats", None), "time", None)
    if turn is not None and getattr(agent, "_sickness_cure_failed_turn", None) == int(turn):
        # A refused command can consume no game time. Let the existing
        # emergency policy act instead of selecting the same macro forever.
        return None
    conditions = int(observation["blstats"][nh.NLE_BL_CONDITION])
    if not conditions & (nh.BL_MASK_FOODPOIS | nh.BL_MASK_TERMILL):
        return None
    if conditions & (nh.BL_MASK_STONE | nh.BL_MASK_SLIME | nh.BL_MASK_STRNGL):
        return None

    candidates = []
    # InventoryItems.__iter__ contains only directly carried items.
    # Do not use flatten_items: opening a bag consumes extra time.
    for index, item in enumerate(agent.inventory.items):
        if not item.is_unambiguous() or item.category != nh.POTION_CLASS:
            continue
        name = item.object.name
        if name not in _POTION_ORDER:
            continue
        buc = observed_beatitude(item)
        if buc not in ("uncursed", "blessed"):
            continue
        if name == "healing" and buc != "blessed":
            continue
        if getattr(item, "count", 0) <= 0 or getattr(item, "shop_status", None) != 0:
            continue

        # Object identity and appearance are different after NetHack's
        # description shuffle. The observed glyph identifies appearance.
        glyphs = getattr(item, "glyphs", ())
        if len(glyphs) != 1:
            continue
        glyph = int(glyphs[0])
        if not nh.glyph_is_object(glyph):
            continue
        appearance = nh.objdescr.from_idx(nh.glyph_to_obj(glyph)).oc_descr
        if not appearance or appearance in ("milky", "smoky"):
            continue
        candidates.append((_POTION_ORDER[name], buc == "blessed", index, item))

    return min(candidates, key=lambda row: row[:3])[3] if candidates else None


def quaff_sickness_cure(agent: Any, item: Any, command: Any) -> bool:
    """Quaff one selected potion without leaking its letter into a prompt.

    The legacy inventory macro declines fountains only. This small command
    transaction also declines sinks and surrounding water. It sends the
    inventory letter only after the actual drink-item prompt appears.
    Unexpected interactive prompts are cancelled. Refused commands receive
    no inventory letter. An unsuccessful attempt suppresses retries during
    the same game turn so another emergency action can run. The return value
    means an item was selected, not that survival or the resulting game state
    has been verified.
    """
    def refused():
        turn = getattr(getattr(agent, "blstats", None), "time", None)
        if turn is not None:
            agent._sickness_cure_failed_turn = int(turn)
        return False

    if item not in agent.inventory.items.all_items:
        return refused()
    letter = agent.inventory.items.get_letter(item)
    if not isinstance(letter, str) or len(letter) != 1 or not letter.isascii() or not letter.isalpha():
        return refused()

    selected = False

    def replies():
        nonlocal selected
        for _ in range(4):
            message = agent.single_message
            if any(message.startswith(prompt) for prompt in _ENVIRONMENT_DRINK_PROMPTS):
                yield "n"
                continue
            if message.startswith("What do you want to drink?"):
                selected = True
                yield letter
                return
            misc = agent._observation.get("misc", ())
            if len(misc) >= 2 and (misc[0] or misc[1]):
                yield "\x1b"
            return
        # A repeated prompt must not fall through to the legacy automatic
        # yes-handler after exhausting this bounded transaction.
        yield "\x1b"

    with agent.atom_operation():
        agent.step(command, replies())
    return True if selected else refused()
