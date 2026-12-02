"""Public-observation Quest decisions with bounded admission attempts.

Source: NetHack-LE/nle@70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655,
src/quest.c (chat_with_leader, ok_to_quest), src/dungeon.c (show_overview),
src/role.c, src/objects.c. Experience level 14 is only one admission gate.
The hidden alignment record is never inferred from experience or elapsed time.

A fresh ordinary OVERVIEW can expose ``Given quest by <leader>.`` after the
assignment pager returns. This is observed admission evidence. The controller
never treats a successful CHAT command or a guessed dialogue fragment as that
evidence. The caller owns actual navigation, combat and prompt execution.
Create a new controller on each episode reset.
"""
from __future__ import annotations

from dataclasses import dataclass
import re
from types import MappingProxyType
from typing import Iterable

from .observations import InventoryEvidence


@dataclass(frozen=True)
class QuestRole:
    leader: str
    nemesis: str


QUEST_ROLES = MappingProxyType({
    "arc": QuestRole("Lord Carnarvon", "Minion of Huhetotl"),
    "bar": QuestRole("Pelias", "Thoth Amon"),
    "cav": QuestRole("Shaman Karnov", "Chromatic Dragon"),
    "hea": QuestRole("Hippocrates", "Cyclops"),
    "kni": QuestRole("King Arthur", "Ixoth"),
    "mon": QuestRole("Grand Master", "Master Kaen"),
    "pri": QuestRole("Arch Priest", "Nalzok"),
    "ran": QuestRole("Orion", "Scorpius"),
    "rog": QuestRole("Master of Thieves", "Master Assassin"),
    "sam": QuestRole("Lord Sato", "Ashikaga Takauji"),
    "tou": QuestRole("Twoflower", "Master of Thieves"),
    "val": QuestRole("Norn", "Lord Surtur"),
    "wiz": QuestRole("Neferet the Green", "Dark One"),
})

MIN_QUEST_LEVEL = 14
# NetHack condition bits: deadly statuses, blindness, stun, confusion and
# hallucination. Other emergency policies should run before these decisions.
BLOCKING_CONDITIONS = 0x3BF
DESCENT_REFUSED = "A mysterious force prevents you from descending."


def overview_popup_lines(raw_rows: Iterable) -> tuple[str, ...]:
    """Crop a live tty overview window using its observed modal marker.

    TTY windows can overlay the right part of the dungeon. Stripping whole
    rows leaves map glyphs in front of the text. The inherited terminal parser
    identifies the popup's left column from its unique trailing page marker.
    Apply that same geometric rule here, before matching exact evidence lines.
    A normal map with no modal marker yields no overview evidence.
    """
    rows = [row if isinstance(row, str) else bytes(row).decode("latin-1")
            for row in raw_rows]
    rows = [row.replace("\0", " ") for row in rows]
    markers = []
    pattern = re.compile(r"(?:--More--|\(end\)|\(\d+ of \d+\))\s*$")
    for index, row in enumerate(rows):
        match = pattern.search(row)
        if match is not None:
            markers.append((index, match.start()))
    if len(markers) != 1:
        return ()
    line, column = markers[0]
    if column == 1:
        column = 0
    return tuple(text for row in rows[:line] if (text := row[column:].strip()))


def carries_bell(items: Iterable[InventoryEvidence]) -> bool:
    """The Bell's unique observed appearance is ``silver bell``.

    This proves object type, not blessing or remaining charges. The inventory
    parser removes player ``named`` / ``called`` text before producing name.
    Ordinary bells renamed by the player therefore do not pass this test.
    Only directly carried inventory evidence should be supplied here.
    """
    return any(item.name in ("Bell of Opening", "silver bell") for item in items)


@dataclass(frozen=True)
class QuestObservation:
    revision: int
    turn: int
    position: tuple[int, int, int, int]
    experience_level: int
    alignment: int
    inventory: tuple[InventoryEvidence, ...] = ()
    hp: int = 1
    max_hp: int = 1
    conditions: int = 0
    leader_visible: bool = False
    leader_adjacent: bool = False
    leader_peaceful: bool = False
    hostiles_visible: bool = False
    modal: bool = False
    message: str = ""

    def __post_init__(self):
        for field in ("revision", "turn", "experience_level", "conditions"):
            value = getattr(self, field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{field} must be a nonnegative integer")
        if len(self.position) != 4 or any(isinstance(v, bool) or not isinstance(v, int)
                                          for v in self.position):
            raise ValueError("position must contain four integer public coordinates")
        if self.alignment not in (-1, 0, 1):
            raise ValueError("alignment must use raw public BL_ALIGN values -1, 0, 1")
        if isinstance(self.hp, bool) or not isinstance(self.hp, int):
            raise ValueError("hp must be an integer")
        if isinstance(self.max_hp, bool) or not isinstance(self.max_hp, int) or self.max_hp < 1:
            raise ValueError("max_hp must be a positive integer")
        object.__setattr__(self, "inventory", tuple(self.inventory))


@dataclass(frozen=True)
class QuestDecision:
    kind: str
    reason: str


class QuestController:
    """A conservative admission and progression state machine.

    One explicit admission attempt is allowed per visit, at most two per
    episode by default. A second attempt also needs more experience and a
    turn gap. These are conservative retry restrictions, never evidence that
    hidden alignment has improved. Actual leader acceptance must be observed.
    The engine can permanently seal the Quest after repeated impure requests.
    """

    def __init__(self, role: str, original_alignment: int, *, quest_dnum: int = 3,
                 max_admission_attempts: int = 2, home_turn_budget: int = 1800,
                 quest_turn_budget: int = 6000, retry_turn_gap: int = 2000):
        if role not in QUEST_ROLES:
            raise ValueError("unknown Quest role")
        if original_alignment not in (-1, 0, 1):
            raise ValueError("original_alignment must use raw public BL_ALIGN")
        for value in (max_admission_attempts, home_turn_budget, quest_turn_budget, retry_turn_gap):
            if isinstance(value, bool) or not isinstance(value, int) or value < 1:
                raise ValueError("Quest budgets must be positive integers")
        self.role = role
        self.original_alignment = original_alignment
        self.quest_dnum = quest_dnum
        self.max_admission_attempts = max_admission_attempts
        self.home_turn_budget = home_turn_budget
        self.quest_turn_budget = quest_turn_budget
        self.retry_turn_gap = retry_turn_gap
        self.accepted = False
        self.admission_evidence: str | None = None
        self.admission_attempts = 0
        self.last_attempt_turn: int | None = None
        self.last_attempt_xl: int | None = None
        self.last: QuestObservation | None = None
        self.visit_started: int | None = None
        self.visit_attempted = False
        self.overview_due = False
        self.chat_pending = False
        self.chat_checked = False
        self.descent_refused = False
        self._overview_request: tuple[int, int] | None = None
        self._overview_last_revision = -1
        self._overview_seen = False

    @property
    def leader(self) -> str:
        return QUEST_ROLES[self.role].leader

    def _in_quest(self, observation: QuestObservation) -> bool:
        return observation.position[0] == self.quest_dnum

    def _home(self, observation: QuestObservation) -> bool:
        return self._in_quest(observation) and observation.position[1] == 1

    def observe(self, observation: QuestObservation) -> None:
        previous = self.last
        if previous is not None:
            if observation.revision < previous.revision or observation.turn < previous.turn:
                raise ValueError("Quest observations cannot move backwards")
            if observation.revision == previous.revision:
                if observation != previous:
                    raise ValueError("one observation revision cannot contain two states")
                return
        if self._in_quest(observation) and (previous is None or not self._in_quest(previous)):
            self.visit_started = observation.turn
            self.visit_attempted = False
            self.chat_pending = False
            self.chat_checked = False
            self.descent_refused = False
            self.overview_due = not self.accepted
        if previous is not None and self._in_quest(previous) and not self._in_quest(observation):
            # Automatic leader speech may expel the hero before explicit CHAT.
            # Count an unexplained eligible departure conservatively. It is not
            # labeled proof of an alignment rejection or permanent banishment.
            if (not self.accepted and not self.visit_attempted and
                    previous.experience_level >= MIN_QUEST_LEVEL):
                self._record_attempt(previous)
            self._overview_request = None
            self.chat_pending = False
        if self._home(observation) and observation.message == DESCENT_REFUSED:
            self.accepted = False
            self.admission_evidence = None
            self.descent_refused = True
        self.last = observation

    def _record_attempt(self, observation: QuestObservation) -> None:
        self.admission_attempts += 1
        self.last_attempt_turn = observation.turn
        self.last_attempt_xl = observation.experience_level
        self.visit_attempted = True

    def _retry_allowed(self, observation: QuestObservation) -> bool:
        if self.admission_attempts >= self.max_admission_attempts:
            return False
        if self.last_attempt_turn is None:
            return True
        return (observation.turn - self.last_attempt_turn >= self.retry_turn_gap and
                observation.experience_level > self.last_attempt_xl)

    def begin_chat(self, observation: QuestObservation) -> None:
        decision = self.decide(observation)
        if decision.kind != "chat":
            raise ValueError("leader chat does not satisfy the current admission contract")
        self._record_attempt(observation)
        self.chat_pending = True
        self.overview_due = True

    def begin_overview(self, observation: QuestObservation) -> None:
        self.observe(observation)
        if not self._home(observation) or observation.modal:
            raise ValueError("overview verification starts on Quest home outside modal input")
        if self._overview_request is not None:
            raise ValueError("an overview verification is already active")
        self._overview_request = (observation.revision, observation.turn)
        self._overview_last_revision = observation.revision
        self._overview_seen = False

    def observe_overview(self, lines: Iterable[str], revision: int, turn: int, *,
                         complete: bool) -> None:
        """Consume only pages from the OVERVIEW requested by begin_overview.

        The caller must pass complete=True only after the actual modal display
        closes. Inventory text, a stale screen, and arbitrary messages are not
        admissible overview evidence. Exact role-scoped full lines are matched.
        """
        if self._overview_request is None:
            raise ValueError("overview evidence was not requested")
        request_revision, request_turn = self._overview_request
        if revision <= request_revision or revision < self._overview_last_revision or turn < request_turn:
            raise ValueError("overview evidence must be fresh")
        self._overview_last_revision = revision
        valid_lines = {f"Given quest by {self.leader}.", f"Given quest by the {self.leader}.",
                       f"Completed quest for {self.leader}.", f"Completed quest for the {self.leader}."}
        self._overview_seen |= any(line.strip() in valid_lines for line in lines)
        if not complete:
            return
        if self._overview_seen:
            self.accepted = True
            self.admission_evidence = f"ordinary overview at turn {turn}: quest assigned by {self.leader}"
        self.overview_due = False
        if self.chat_pending:
            self.chat_pending = False
            self.chat_checked = True
        self._overview_request = None

    def abort_overview(self) -> None:
        """Stop an interrupted verification without creating admission evidence."""
        self._overview_request = None
        self.overview_due = False
        self.chat_pending = False
        self.chat_checked = True

    def decide(self, observation: QuestObservation) -> QuestDecision:
        self.observe(observation)
        in_quest, home = self._in_quest(observation), self._home(observation)
        bell = carries_bell(observation.inventory)
        if not in_quest:
            return QuestDecision("bell_ready" if bell else "defer", "outside the Quest branch")
        if observation.modal:
            return QuestDecision("defer", "finish the current prompt before choosing a Quest action")
        if self._overview_request is not None:
            return QuestDecision("defer", "overview evidence transaction has not finished")
        if observation.hp <= 0 or observation.conditions & BLOCKING_CONDITIONS:
            return QuestDecision("defer", "emergency or perception-changing condition needs its own policy")
        if observation.hostiles_visible:
            return QuestDecision("defer", "existing combat and emergency policy has priority")
        if bell:
            return QuestDecision("exit" if home else "ascend", "Bell of Opening is observed in carried inventory")
        if observation.alignment != self.original_alignment:
            return QuestDecision("exit" if home else "ascend", "current alignment differs from starting alignment")
        if self.visit_started is not None and observation.turn - self.visit_started >= self.quest_turn_budget:
            return QuestDecision("exit" if home else "ascend", "Quest visit turn budget exhausted")
        if not home:
            if not self.accepted:
                return QuestDecision("ascend", "no observed admission evidence for this episode")
            return QuestDecision("explore_quest", "advance toward the nemesis and retrieve the observed Bell")
        if self.descent_refused:
            return QuestDecision("exit", "the engine rejected descent, so admission is not currently valid")
        if observation.experience_level < MIN_QUEST_LEVEL:
            return QuestDecision("exit", "experience level is below the source-defined admission gate")
        if self.accepted:
            return QuestDecision("descend", "Quest assignment was verified through ordinary overview")
        if self.visit_started is not None and observation.turn - self.visit_started >= self.home_turn_budget:
            return QuestDecision("exit", "Quest home search or admission budget exhausted")
        if self.chat_checked:
            return QuestDecision("exit", "one admission attempt finished without observed acceptance")
        if self.overview_due:
            return QuestDecision("overview", "verify whether automatic leader speech already assigned the Quest")
        if self.visit_attempted or not self._retry_allowed(observation):
            return QuestDecision("exit", "admission attempt limit or conservative retry gate reached")
        if not observation.leader_visible:
            return QuestDecision("explore_home", "find the role-specific Quest leader without attacking peacefuls")
        if not observation.leader_peaceful:
            return QuestDecision("exit", "the observed leader is not peaceful")
        if not observation.leader_adjacent:
            return QuestDecision("approach_leader", "approach the peaceful role-specific leader")
        return QuestDecision("chat", "request admission once, then verify the observed outcome")
