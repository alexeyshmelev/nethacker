"""Same-episode Quest memory across an inherited worker-thread restart.

Only completed public evidence and policy history are checkpointed. Menu
transactions, observation revisions, inventory and navigation caches belong to
the new worker. The first fresh frame resolves whether a portal transition
occurred during recovery without renewing a visit's admission or turn budget.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .quest import DESCENT_REFUSED, MIN_QUEST_LEVEL, QuestController


@dataclass(frozen=True)
class QuestCheckpoint:
    role: str
    original_alignment: int
    quest_dnum: int
    max_admission_attempts: int
    home_turn_budget: int
    quest_turn_budget: int
    retry_turn_gap: int
    admission_attempts: int
    last_attempt_turn: int | None
    last_attempt_xl: int | None
    accepted: bool
    admission_evidence: str | None
    visits: int
    last_departure_turn: int | None
    was_in_quest: bool
    observed_turn: int
    observed_xl: int
    visit_started: int | None
    visit_attempted: bool
    chat_checked: bool
    descent_refused: bool
    visit_context_known: bool
    portal_level: tuple[int, int] | None
    quest_arrival: tuple[int, int] | None
    quest_arrival_visit: int | None
    quest_sweep_visit: int | None
    sweep_started: int | None
    sweep_given_up: tuple[tuple[int, int], ...]
    diving: bool
    dive_start_turn: int | None
    rescue: bool
    mines_done: bool


def _route(agent):
    return agent.global_logic.dive.quest


def checkpoint_quest(agent) -> QuestCheckpoint | None:
    route = _route(agent)
    ctl = route.controller
    if ctl is None or getattr(route, "_restart_blocked", False):
        return None
    if route.original_alignment != ctl.original_alignment or ctl.original_alignment not in (-1, 0, 1):
        return None
    pending = getattr(route, "_restart_checkpoint", None)
    if pending is not None:
        # A second restart before the first public frame cannot erase the
        # already-saved continuity context.
        return pending
    raw = getattr(agent, "_observation", None)
    if raw is None:
        raw = getattr(agent, "last_observation", None)
    # Controller.last marks the context whose visit accounting has actually
    # finished. A newer raw frame may contain the portal transition that
    # interrupted that update. Resolve it once against the first resumed frame.
    if ctl.last is not None:
        was_in_quest = ctl.last.position[0] == ctl.quest_dnum
        turn, xl = ctl.last.turn, ctl.last.experience_level
    elif raw is not None and len(raw.get("blstats", ())) == 27:
        bl = raw["blstats"]
        was_in_quest, turn, xl = int(bl[23]) == ctl.quest_dnum, int(bl[20]), int(bl[18])
    else:
        return None
    known = not was_in_quest or (route.visit_count > 0 and ctl.visit_started is not None and
                                 ctl.last is not None and ctl.last.position[0] == ctl.quest_dnum)
    accepted = bool(ctl.accepted and ctl.admission_evidence)
    dive = route.dive
    return QuestCheckpoint(
        ctl.role, ctl.original_alignment, ctl.quest_dnum, ctl.max_admission_attempts,
        ctl.home_turn_budget, ctl.quest_turn_budget, ctl.retry_turn_gap,
        ctl.admission_attempts, ctl.last_attempt_turn, ctl.last_attempt_xl,
        accepted, ctl.admission_evidence if accepted else None,
        route.visit_count, route._last_departure_turn, was_in_quest, turn, xl,
        ctl.visit_started, ctl.visit_attempted, ctl.chat_checked, ctl.descent_refused, known,
        getattr(dive, "portal_level", None), getattr(dive, "quest_arrival", None),
        getattr(dive, "_quest_arrival_visit", None), getattr(dive, "_quest_sweep_visit", None),
        getattr(dive, "sweep_started", None), tuple(sorted(getattr(dive, "sweep_given_up", ()))),
        bool(getattr(dive, "diving", False)), getattr(dive, "dive_start_turn", None),
        bool(getattr(dive, "rescue", False)), bool(getattr(dive, "mines_done", False)))


def _fail_closed(route):
    route._restart_blocked = True
    route._restart_checkpoint = None
    route._visits = max(route.visit_count, 3)
    if route.controller is not None:
        route.controller.admission_attempts = max(route.controller.admission_attempts,
                                                  route.controller.max_admission_attempts)


def restore_quest(agent, saved: QuestCheckpoint | None) -> bool:
    route = _route(agent)
    if saved is None:
        # No original alignment or reliable visit context: never infer a new
        # starting alignment from this mid-game observation.
        _fail_closed(route)
        return False
    ctl = QuestController(saved.role, saved.original_alignment, quest_dnum=saved.quest_dnum,
                          max_admission_attempts=saved.max_admission_attempts,
                          home_turn_budget=saved.home_turn_budget,
                          quest_turn_budget=saved.quest_turn_budget,
                          retry_turn_gap=saved.retry_turn_gap)
    ctl.admission_attempts = saved.admission_attempts
    ctl.last_attempt_turn, ctl.last_attempt_xl = saved.last_attempt_turn, saved.last_attempt_xl
    ctl.accepted, ctl.admission_evidence = saved.accepted, saved.admission_evidence
    ctl.visit_started, ctl.visit_attempted = saved.visit_started, saved.visit_attempted
    ctl.chat_checked, ctl.descent_refused = saved.chat_checked, saved.descent_refused
    # Constructor defaults deliberately clear last/revision, chat_pending,
    # overview_due, _overview_request and partially observed overview text.
    route.controller, route.original_alignment = ctl, saved.original_alignment
    route._visits, route._last_departure_turn = saved.visits, saved.last_departure_turn
    route._restart_checkpoint = saved
    route._restart_blocked = False
    dive = route.dive
    dive.portal_level, dive.quest_arrival = saved.portal_level, saved.quest_arrival
    dive.visited_quest = saved.visits > 0
    dive._quest_arrival_visit, dive._quest_sweep_visit = saved.quest_arrival_visit, saved.quest_sweep_visit
    dive.sweep_started, dive.sweep_given_up = saved.sweep_started, set(saved.sweep_given_up)
    # Preserve the route that owns this Quest visit. No combat/map caches or
    # interrupted strategy generators are reused.
    dive.diving, dive.dive_start_turn = saved.diving, saved.dive_start_turn
    dive.rescue, dive.mines_done = saved.rescue, saved.mines_done
    if not saved.visit_context_known:
        _fail_closed(route)
        return False
    return True


def resume_quest_observation(route, observation) -> None:
    """Consume exactly the new worker's first frame after a restored checkpoint."""
    saved = route._restart_checkpoint
    route._restart_checkpoint = None
    ctl = route.controller
    if saved is None or ctl is None or observation.turn < saved.observed_turn:
        _fail_closed(route)
        return
    in_quest = observation.position[0] == ctl.quest_dnum
    if saved.was_in_quest and in_quest:
        # Continuing the same visit, including a changed Quest floor. This is
        # fresh evidence with the new worker's revision, not a copied frame.
        ctl.last = observation
        ctl.overview_due = not ctl.accepted and observation.position[1] == 1
    elif not saved.was_in_quest and in_quest:
        route._visits += 1
        ctl.observe(observation)
    else:
        ctl.last = observation
        if saved.was_in_quest:
            route._last_departure_turn = observation.turn
            if not ctl.accepted and not ctl.visit_attempted and saved.observed_xl >= MIN_QUEST_LEVEL:
                # The last action may have triggered automatic expulsion.
                # Preserve the same conservative accounting as observe().
                ctl.admission_attempts += 1
                ctl.last_attempt_turn, ctl.last_attempt_xl = saved.observed_turn, saved.observed_xl
                ctl.visit_attempted = True
    if in_quest and observation.position[1] == 1 and observation.message == DESCENT_REFUSED:
        ctl.accepted, ctl.admission_evidence, ctl.descent_refused = False, None, True


def transfer_quest_state(previous: Any, current: Any) -> bool:
    """Called by actual adapter _start only for a same-episode restart."""
    try:
        return restore_quest(current, checkpoint_quest(previous))
    except Exception:
        # A damaged recovery snapshot must not silently renew admission limits.
        _fail_closed(_route(current))
        return False
