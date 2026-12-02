"""Guarded use of a known gain-level potion at a valuable XP gate.

Source: NetHack-LE/nle@70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655,
src/potion.c POT_GAIN_LEVEL and src/exper.c pluslvl()/newuexp(). A noncursed
potion raises experience level. A cursed one instead attempts dungeon ascent.
Milky/smoky bottles can produce occupants without applying the potion effect.

Default gates are XL 13 -> 14 (Quest admission prerequisite) and 15 -> 16
(the benchmark's first XP milestone above 60% progression). This conserves
rare potions while earlier XP is cheaper. It is an engineering policy, not
a measured optimal allocation or evidence of an improved mean score.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from .cures import observed_beatitude
from .observations import text_row


TARGET_LEVELS = (14, 16)
RETRY_TURNS = 20
_ENVIRONMENT_PROMPTS = (
    "Drink from the fountain?", "Drink from the sink?",
    "Drink the water around you?",
)


@dataclass(frozen=True)
class GainLevelResult:
    selected: bool
    verified: bool
    before_level: int
    after_level: int
    reason: str


def _observation(agent: Any) -> Any:
    current = getattr(agent, "_observation", None)
    return current if current is not None else getattr(agent, "last_observation", None)


def _modal(observation: Any) -> bool:
    misc = observation.get("misc", ())
    return len(misc) != 3 or any(bool(value) for value in misc)


def _calm(agent: Any, nh: Any, *, allow_prompt: bool = False) -> bool:
    observation = _observation(agent)
    if observation is None or "blstats" not in observation:
        return False
    bl = observation["blstats"]
    if len(bl) != 27 or (not allow_prompt and _modal(observation)):
        return False
    # Opportunistic preparation yields to every observed impairment, hunger
    # emergency, encumbrance, combat or recent unexplained damage.
    if int(bl[nh.NLE_BL_CONDITION]) or int(bl[nh.NLE_BL_CAP]) != 0:
        return False
    if int(bl[nh.NLE_BL_HUNGER]) >= 3 or int(bl[nh.NLE_BL_HPMAX]) <= 0:
        return False
    if 5 * int(bl[nh.NLE_BL_HP]) < 4 * int(bl[nh.NLE_BL_HPMAX]):
        return False
    prop = getattr(getattr(agent, "character", None), "prop", None)
    if prop is None or getattr(prop, "polymorph", True):
        return False
    hostiles = getattr(agent, "get_visible_monsters", None)
    if hostiles is None or hostiles():
        return False
    hurt = getattr(agent, "_hurt_recently", None)
    if hurt is not None and hurt(5):
        return False
    return True


def _eligible_item(item: Any, nh: Any) -> bool:
    if not item.is_unambiguous() or item.category != nh.POTION_CLASS:
        return False
    if item.object.name != "gain level" or observed_beatitude(item) not in ("uncursed", "blessed"):
        return False
    if getattr(item, "count", 0) <= 0 or getattr(item, "shop_status", None) != 0:
        return False
    glyphs = getattr(item, "glyphs", ())
    if len(glyphs) != 1 or not nh.glyph_is_object(int(glyphs[0])):
        return False
    appearance = nh.objdescr.from_idx(nh.glyph_to_obj(int(glyphs[0]))).oc_descr
    return bool(appearance and appearance not in ("milky", "smoky"))


def _current_letter(agent: Any, item: Any, nh: Any) -> str | None:
    """Re-resolve the current letter and BUC from fresh public inventory rows."""
    if item not in tuple(agent.inventory.items) or not _eligible_item(item, nh):
        return None
    observation = _observation(agent)
    arrays = [observation.get(key) for key in
              ("inv_letters", "inv_glyphs", "inv_strs", "inv_oclasses")]
    if any(array is None for array in arrays) or len({len(a) for a in arrays}) != 1:
        return None
    for letter, glyph, raw, category in zip(*arrays):
        letter = chr(int(letter))
        if not letter.isascii() or not letter.isalpha():
            continue
        if int(glyph) != int(item.glyphs[0]) or int(category) != nh.POTION_CLASS:
            continue
        text = text_row(raw)
        if "unpaid" in text or observed_beatitude(SimpleNamespace(text=text)) != observed_beatitude(item):
            continue
        return letter
    return None


def choose_gain_level(agent: Any, nh: Any, *, targets: tuple[int, ...] = TARGET_LEVELS) -> Any | None:
    """Return a safe, directly carried potion immediately below a target XL."""
    observation = _observation(agent)
    if observation is None or "blstats" not in observation or len(observation["blstats"]) != 27:
        return None
    bl = observation["blstats"]
    if int(bl[nh.NLE_BL_XP]) + 1 not in targets:
        return None
    if int(bl[nh.NLE_BL_TIME]) < getattr(agent, "_gain_level_retry_after", -1):
        return None
    candidates = []
    for index, item in enumerate(agent.inventory.items):
        if _eligible_item(item, nh) and _current_letter(agent, item, nh) is not None:
            candidates.append((observed_beatitude(item) == "blessed", index, item))
    # This selector is checked frequently by the legacy strategy scheduler.
    # Avoid its map/BFS threat query until both a target gate and an actual
    # usable potion have been found.
    if not candidates or not _calm(agent, nh):
        return None
    return min(candidates, key=lambda row: row[:2])[2] if candidates else None


def quaff_gain_level(agent: Any, item: Any, command: Any, nh: Any,
                     *, targets: tuple[int, ...] = TARGET_LEVELS) -> GainLevelResult:
    """Execute a guarded quaff and verify XL in the resulting public state.

    The outcome is stored before leaving the legacy atomic section, because
    its exit can preempt this strategy. Selection alone is never success.
    """
    observation = _observation(agent)
    before = int(observation["blstats"][nh.NLE_BL_XP])
    turn = int(observation["blstats"][nh.NLE_BL_TIME])
    chosen = choose_gain_level(agent, nh, targets=targets)
    if chosen is not item:
        result = GainLevelResult(False, False, before, before, "preconditions changed")
        agent._gain_level_last_result = result
        agent._gain_level_retry_after = turn + RETRY_TURNS
        return result

    agent._gain_level_retry_after = turn + RETRY_TURNS
    selected = False

    def replies():
        nonlocal selected
        for _ in range(4):
            message = agent.single_message
            if any(message.startswith(prompt) for prompt in _ENVIRONMENT_PROMPTS):
                yield "n"
                continue
            if message.startswith("What do you want to drink?"):
                letter = _current_letter(agent, item, nh)
                if letter is None or not _calm(agent, nh, allow_prompt=True):
                    yield "\x1b"
                    return
                selected = True
                yield letter
                return
            if _modal(_observation(agent)):
                yield "\x1b"
            return
        yield "\x1b"

    with agent.atom_operation():
        agent.step(command, replies())
        after_observation = _observation(agent)
        after = int(after_observation["blstats"][nh.NLE_BL_XP])
        after_turn = int(after_observation["blstats"][nh.NLE_BL_TIME])
        verified = bool(selected and after == before + 1 and after_turn > turn
                        and not _modal(after_observation))
        result = GainLevelResult(selected, verified, before, after,
                                 "observed experience level increased" if verified else
                                 "selected without verified level increase" if selected else
                                 "quaff refused or cancelled")
        agent._gain_level_last_result = result
    return result
