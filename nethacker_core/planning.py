"""Observation-verified strategic planning, not a complete NetHack policy.

The catalog is an abstract dependency model. An absent executor is a missing
capability, never a successful action. A registered executor may start a prompt
transaction and return its handle. Its return value cannot establish a game's
postconditions. Only subsequent observations can do that.

Source baseline: NLE commit 70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655,
NetHack 3.6.7. The catalog cites the relevant game files. Optional equipment
preparation is deliberately separate from logically necessary victory steps.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from enum import Enum
import math
from types import MappingProxyType
from typing import Any


SOURCE_ROOT = "https://github.com/NetHack-LE/nle/blob/70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655/"


class PlanningError(ValueError):
    pass


class Truth(Enum):
    UNKNOWN = "unknown"
    FALSE = "false"
    TRUE = "true"

    @classmethod
    def from_value(cls, value: bool | None | "Truth") -> "Truth":
        if isinstance(value, cls):
            return value
        if value is True:
            return cls.TRUE
        if value is False:
            return cls.FALSE
        if value is None:
            return cls.UNKNOWN
        raise PlanningError("facts must be True, False, None, or Truth values")


@dataclass(frozen=True)
class ObservedFact:
    value: Truth
    revision: int
    turn: int
    evidence: str


@dataclass(frozen=True)
class Snapshot:
    revision: int
    turn: int
    facts: Mapping[str, ObservedFact]

    def __post_init__(self):
        # A caller cannot mutate the mapping behind a running attempt.
        object.__setattr__(self, "facts", MappingProxyType(dict(self.facts)))

    def truth(self, name: str) -> Truth:
        fact = self.facts.get(name)
        return fact.value if fact is not None else Truth.UNKNOWN


class Knowledge:
    """Persistent observations. Unknown is never promoted to false or true.

    Observers must invalidate inventory/location facts when observations show
    a change. Optional exclusive groups can enforce mutually exclusive states,
    such as being on Earth, Air, Fire, Water, or Astral. They must not combine
    overlapping facts, such as being on Astral and standing on an Astral altar.
    """

    def __init__(self, exclusive_groups: Iterable[Iterable[str]] = ()):
        self._facts: dict[str, ObservedFact] = {}
        self._revision = -1
        self._turn = -1
        self._groups = tuple(frozenset(group) for group in exclusive_groups)

    def observe(self, revision: int, turn: int, facts: Mapping[str, bool | None | Truth],
                *, evidence: str) -> Snapshot:
        if isinstance(revision, bool) or not isinstance(revision, int) or revision <= self._revision:
            raise PlanningError("observation revisions must strictly increase")
        if isinstance(turn, bool) or not isinstance(turn, int) or turn < max(0, self._turn):
            raise PlanningError("game turns must be nonnegative and cannot move backward")
        if not isinstance(evidence, str) or not evidence.strip():
            raise PlanningError("observations require nonempty source evidence")
        updates = {}
        for name, value in facts.items():
            if not isinstance(name, str) or not name:
                raise PlanningError("fact names must be nonempty strings")
            updates[name] = Truth.from_value(value)
        for group in self._groups:
            positives = [name for name in group if updates.get(name) is Truth.TRUE]
            if len(positives) > 1:
                raise PlanningError("mutually exclusive facts cannot both be observed true")
            if positives:
                for name in group - set(positives):
                    updates[name] = Truth.FALSE
        for name, value in updates.items():
            self._facts[name] = ObservedFact(value, revision, turn, evidence)
        self._revision, self._turn = revision, turn
        return Snapshot(revision, turn, self._facts)


@dataclass(frozen=True)
class Requirement:
    name: str
    expected: bool = True
    max_age_turns: int | None = None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or not isinstance(self.expected, bool):
            raise PlanningError("a requirement needs a fact name and a boolean expected value")
        if self.max_age_turns is not None and (
                isinstance(self.max_age_turns, bool) or not isinstance(self.max_age_turns, int)
                or self.max_age_turns < 0):
            raise PlanningError("max_age_turns must be nonnegative")

    @property
    def key(self) -> tuple[str, bool]:
        return self.name, self.expected

    def satisfied(self, snapshot: Snapshot, *, after_revision: int | None = None) -> bool:
        fact = snapshot.facts.get(self.name)
        desired = Truth.TRUE if self.expected else Truth.FALSE
        return (fact is not None and fact.value is desired
                and (after_revision is None or fact.revision > after_revision)
                and (self.max_age_turns is None or snapshot.turn - fact.turn <= self.max_age_turns))


@dataclass(frozen=True)
class Skill:
    name: str
    requires: tuple[Requirement, ...]
    ensures: tuple[Requirement, ...]
    description: str
    sources: tuple[str, ...] = ()
    optional: bool = False
    max_turns: int = 2000
    max_observations: int = 6000
    cooldown_turns: int = 20
    cooldown_observations: int = 5
    max_attempts: int = 3
    failure_risk_upper: float | None = None

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name or not self.ensures:
            raise PlanningError("each skill needs a name and at least one observable postcondition")
        object.__setattr__(self, "requires", tuple(self.requires))
        object.__setattr__(self, "ensures", tuple(self.ensures))
        object.__setattr__(self, "sources", tuple(self.sources))
        for name in ("max_turns", "max_observations", "max_attempts"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
                raise PlanningError(f"{name} must be a positive integer")
        for name in ("cooldown_turns", "cooldown_observations"):
            value = getattr(self, name)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise PlanningError(f"{name} must be a nonnegative integer")
        if len({condition.name for condition in self.ensures}) != len(self.ensures):
            raise PlanningError("postconditions cannot repeat or contradict the same fact")
        if self.failure_risk_upper is not None:
            _probability(self.failure_risk_upper, "failure_risk_upper")


def _probability(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
        raise PlanningError(f"{name} must be a finite number in [0, 1]")


@dataclass(frozen=True)
class PlanReport:
    goal: Requirement
    abstract_steps: tuple[str, ...]
    missing_executors: tuple[str, ...]
    unresolved_facts: tuple[tuple[str, bool], ...]
    dependency_cycles: tuple[tuple[str, ...], ...]
    currently_eligible: tuple[str, ...]
    goal_observed: bool
    # Even all registered callbacks cannot prove a full playable route.
    complete_playable_route_verified: bool = False


@dataclass(frozen=True)
class Attempt:
    skill: str
    ordinal: int
    started_revision: int
    started_turn: int


@dataclass(frozen=True)
class PlannerEvent:
    status: str
    skill: str | None
    message: str
    payload: Any = None


Executor = Callable[[Skill, Snapshot], Any]


class StrategicPlanner:
    """Dispatch one verified-capability step at a time.

    `tick` starts at most one executor and waits for observed postconditions.
    `fail_active` lets the protocol layer report a rejection immediately.
    A callback's return value is just a handle or action request, never proof.
    With a risk budget, each dispatched attempt consumes its declared bound.
    Bounds must be valid conditional on the observed history. No independence
    assumption or probability multiplication is used.
    """

    def __init__(self, skills: Iterable[Skill], *, goal: Requirement = Requirement("ascended"),
                 risk_budget: float | None = None):
        values = tuple(skills)
        self.skills = {skill.name: skill for skill in values}
        if len(self.skills) != len(values):
            raise PlanningError("duplicate skill names")
        if risk_budget is not None:
            _probability(risk_budget, "risk_budget")
        self.goal = goal
        self.risk_budget = risk_budget
        self.risk_spent = 0.0
        self.executors: dict[str, Executor] = {}
        self.active: Attempt | None = None
        self.attempts: dict[str, int] = {}
        self.cooldown_until: dict[str, tuple[int, int]] = {}
        self.last_verified: dict[str, tuple[ObservedFact, ...]] = {}
        self.events: list[PlannerEvent] = []
        self._last_revision = -1
        self._last_turn = -1

    def register(self, skill: str, executor: Executor) -> None:
        if skill not in self.skills or not callable(executor):
            raise PlanningError("register requires a known skill and a callable executor")
        if self.active is not None and self.active.skill == skill:
            raise PlanningError("cannot replace an executor during its active attempt")
        self.executors[skill] = executor

    def diagnostic_plan(self, snapshot: Snapshot, goal: Requirement | None = None) -> PlanReport:
        """A dependency DAG linearization for inspection, not an action route.

        Hypothetical effects exist only inside this diagnostic. Dispatch uses
        the actual snapshot, including all current location and readiness facts.
        Alternatives are chosen deterministically by skill name. A stronger
        planner can explicitly choose other skills after measuring them.
        """
        goal = goal or self.goal
        steps, missing, unresolved, cycles = [], set(), set(), []
        imagined: dict[str, bool] = {}
        visiting: list[tuple[str, bool]] = []
        producers: dict[tuple[str, bool], list[Skill]] = {}
        for skill in sorted(self.skills.values(), key=lambda s: s.name):
            for effect in skill.ensures:
                producers.setdefault(effect.key, []).append(skill)

        def need(requirement: Requirement):
            if requirement.satisfied(snapshot) or imagined.get(requirement.name) is requirement.expected:
                return
            if requirement.key in visiting:
                start = visiting.index(requirement.key)
                cycles.append(tuple(name for name, _ in visiting[start:] + [requirement.key]))
                unresolved.add(requirement.key)
                return
            options = producers.get(requirement.key, ())
            if not options:
                unresolved.add(requirement.key)
                return
            skill = options[0]
            visiting.append(requirement.key)
            for prereq in skill.requires:
                need(prereq)
            visiting.pop()
            if skill.name not in steps:
                steps.append(skill.name)
            if skill.name not in self.executors:
                missing.add(skill.name)
            for effect in skill.ensures:
                imagined[effect.name] = effect.expected

        need(goal)
        eligible = tuple(name for name in steps if name in self.executors and all(
            condition.satisfied(snapshot) for condition in self.skills[name].requires)
            and not all(condition.satisfied(snapshot) for condition in self.skills[name].ensures))
        return PlanReport(goal, tuple(steps), tuple(sorted(missing)), tuple(sorted(unresolved)),
                          tuple(cycles), eligible, goal.satisfied(snapshot))

    def _record(self, event: PlannerEvent) -> PlannerEvent:
        self.events.append(event)
        return event

    def _check_snapshot(self, snapshot: Snapshot) -> None:
        if snapshot.revision < self._last_revision or snapshot.turn < self._last_turn:
            raise PlanningError("planner cannot consume observations from an earlier episode or revision")
        self._last_revision, self._last_turn = snapshot.revision, snapshot.turn

    def fail_active(self, snapshot: Snapshot, reason: str) -> PlannerEvent:
        self._check_snapshot(snapshot)
        if self.active is None:
            raise PlanningError("no active attempt to fail")
        name = self.active.skill
        skill = self.skills[name]
        self.cooldown_until[name] = (snapshot.turn + skill.cooldown_turns,
                                     snapshot.revision + skill.cooldown_observations)
        self.active = None
        return self._record(PlannerEvent("failed", name, reason))

    def _blocked_reason(self, skill: Skill, snapshot: Snapshot) -> str | None:
        if self.attempts.get(skill.name, 0) >= skill.max_attempts:
            return "attempt limit reached"
        turn, revision = self.cooldown_until.get(skill.name, (-1, -1))
        if snapshot.turn < turn or snapshot.revision < revision:
            return "cooldown active"
        if self.risk_budget is not None:
            if skill.failure_risk_upper is None:
                return "risk bound unknown"
            if self.risk_spent + skill.failure_risk_upper > self.risk_budget + 1e-12:
                return "union-bound risk budget exhausted"
        return None

    def tick(self, snapshot: Snapshot) -> PlannerEvent:
        self._check_snapshot(snapshot)
        if snapshot.truth("episode.ended") is Truth.TRUE and not self.goal.satisfied(snapshot):
            if self.active is not None:
                return self.fail_active(snapshot, "episode ended before the goal was observed")
            return self._record(PlannerEvent("terminal", None, "Episode ended without the observed goal."))
        if self.active is not None:
            attempt = self.active
            skill = self.skills[attempt.skill]
            if all(condition.satisfied(snapshot, after_revision=attempt.started_revision)
                   for condition in skill.ensures):
                proof = tuple(snapshot.facts[condition.name] for condition in skill.ensures)
                self.last_verified[skill.name] = proof
                self.active = None
                return self._record(PlannerEvent("verified", skill.name,
                                                 "All postconditions observed after dispatch.", proof))
            if snapshot.turn - attempt.started_turn >= skill.max_turns or \
                    snapshot.revision - attempt.started_revision >= skill.max_observations:
                return self.fail_active(snapshot, "postconditions not verified within the attempt budget")
            return self._record(PlannerEvent("waiting", skill.name, "Awaiting fresh observed postconditions."))
        if self.goal.satisfied(snapshot):
            return self._record(PlannerEvent("goal_observed", None, "Goal supported by observation.",
                                             snapshot.facts[self.goal.name]))
        report = self.diagnostic_plan(snapshot)
        blocked = {}
        for name in report.currently_eligible:
            skill = self.skills[name]
            reason = self._blocked_reason(skill, snapshot)
            if reason:
                blocked[name] = reason
                continue
            ordinal = self.attempts.get(name, 0) + 1
            self.attempts[name] = ordinal
            self.active = Attempt(name, ordinal, snapshot.revision, snapshot.turn)
            if self.risk_budget is not None:
                self.risk_spent += skill.failure_risk_upper  # checked above, charged even if callback raises
            try:
                payload = self.executors[name](skill, snapshot)
            except Exception as error:
                return self.fail_active(snapshot, f"executor raised {type(error).__name__}: {error}")
            return self._record(PlannerEvent("dispatched", name,
                                             "Executor started. Completion still requires observations.", payload))
        return self._record(PlannerEvent("blocked", None,
                                         "No registered eligible skill can dispatch.",
                                         {"plan": report, "budget_blocks": blocked}))


@dataclass(frozen=True)
class DirectedTransition:
    source: str
    target: str
    action: str
    evidence: str


class DirectedWorldGraph:
    """Only observed directed transitions. Recording a portal adds no return edge."""

    def __init__(self):
        self._edges: dict[str, list[DirectedTransition]] = {}

    def record(self, source: str, target: str, action: str, *, evidence: str) -> None:
        if not all(isinstance(x, str) and x for x in (source, target, action, evidence)):
            raise PlanningError("a transition requires endpoints, action and observed evidence")
        edge = DirectedTransition(source, target, action, evidence)
        if edge not in self._edges.setdefault(source, []):
            self._edges[source].append(edge)

    def path(self, source: str, target: str) -> tuple[DirectedTransition, ...] | None:
        queue = deque([(source, ())])
        seen = {source}
        while queue:
            node, path = queue.popleft()
            if node == target:
                return path
            for edge in self._edges.get(node, ()):
                if edge.target not in seen:
                    seen.add(edge.target)
                    queue.append((edge.target, path + (edge,)))
        return None


ELEMENTAL_LOCATION_FACTS = ("on.earth", "on.air", "on.fire", "on.water", "on.astral")


def ascension_skills() -> tuple[Skill, ...]:
    """Normal ascension dependencies, with zero executors registered by default.

    Readiness facts are observer obligations, not guessed capabilities. Gear,
    Sokoban, Mines, Castle wishes and resistance preparation are optional means
    of making the required skills viable, rather than universal game gates.
    The invocation executor must itself enforce the <5-turn Bell window and
    seven *lit* candles while reading. Catalog readiness checks are not a
    replacement for that prompt transaction.
    """
    def make(name, requirements, effects, description, sources, **kwargs):
        return Skill(name, tuple(Requirement(x) for x in requirements),
                     tuple(Requirement(x) for x in effects), description,
                     tuple(SOURCE_ROOT + path for path in sources), **kwargs)

    skills = [
        make("reach_quest_home", (), ("at.quest_home",), "Locate and enter the Quest portal.",
             ("src/quest.c", "dat/dungeon.def")),
        make("reach_quest_level", (), ("quest.level_at_least_14",), "Acquire the experience required by the leader.",
             ("include/quest.h", "src/quest.c")),
        make("build_quest_alignment", ("quest.original_alignment_intact",),
             ("quest.alignment_record_at_least_20",), "Build alignment record without irreversible conversion.",
             ("include/quest.h", "src/quest.c")),
        make("obtain_quest_permission", ("at.quest_home", "quest.level_at_least_14",
             "quest.original_alignment_intact", "quest.alignment_record_at_least_20"),
             ("quest.permission_observed",), "Receive the leader's authorization.", ("src/quest.c",)),
        make("obtain_bell", ("quest.permission_observed", "ready.quest"), ("has.bell",),
             "Complete the role Quest and recover the Bell of Opening.", ("src/quest.c", "src/mon.c")),
        make("reach_gehennom", ("ready.gehennom",), ("visited.gehennom",),
             "Pass the Castle and enter Gehennom.", ("dat/dungeon.def", "src/dungeon.c")),
        make("obtain_candelabrum", ("visited.gehennom", "ready.vlad"), ("has.candelabrum",),
             "Find Vlad's Tower and recover the Candelabrum of Invocation.", ("src/makemon.c", "src/mon.c")),
        make("obtain_book", ("visited.gehennom", "ready.wizard"), ("has.book",),
             "Enter the Wizard's Tower and recover the Book of the Dead.", ("src/makemon.c", "src/wizard.c")),
        make("supply_seven_candles", (), ("has.seven_candles",), "Obtain seven usable candles.",
             ("src/apply.c",)),
        make("prepare_candelabrum", ("has.candelabrum", "has.seven_candles"),
             ("candelabrum.seven_attached",),
             "Attach seven candles to the Candelabrum.",
             ("src/apply.c", "src/spell.c")),
        make("uncurse_candelabrum", ("has.candelabrum",), ("candelabrum.not_cursed",),
             "Establish or restore a noncursed Candelabrum without requiring loose candles.",
             ("src/spell.c", "src/read.c")),
        make("prepare_bell", ("has.bell",), ("bell.charged", "bell.not_cursed"),
             "Verify or restore at least one Bell charge and a noncursed state.",
             ("src/apply.c", "src/read.c")),
        make("prepare_book", ("has.book",), ("book.not_cursed",),
             "Establish that the Book of the Dead is not cursed.", ("src/spell.c",)),
        make("locate_vibrating_square", ("visited.gehennom",), ("at.vibrating_square", "off.stairs"),
             "Find and stand on the vibrating square, which is not a staircase.",
             ("src/dungeon.c", "src/spell.c")),
        make("invoke", ("has.bell", "has.candelabrum", "has.book", "bell.charged", "bell.not_cursed",
             "candelabrum.seven_attached", "candelabrum.not_cursed", "book.not_cursed",
             "at.vibrating_square", "off.stairs", "can.read", "can.apply_tools"),
             ("invocation.opened",), "Light seven candles, ring the Bell, and read within the Bell window.",
             ("src/spell.c", "src/apply.c"), max_turns=20, max_observations=80),
        make("enter_sanctum", ("invocation.opened", "ready.sanctum"), ("at.sanctum",),
             "Descend the newly opened staircase and navigate the Sanctum.",
             ("src/dungeon.c", "src/pri.c")),
        make("obtain_genuine_amulet", ("at.sanctum",), ("has.genuine_amulet",),
             "Recover and positively distinguish the genuine Amulet of Yendor.",
             ("src/makemon.c", "src/pray.c", "src/objects.c")),
        make("escape_to_earth", ("has.genuine_amulet", "ready.return"), ("on.earth",),
             "Return to the surface and ascend into the Plane of Earth with the Amulet.",
             ("src/do.c", "dat/dungeon.def")),
        make("cross_earth", ("on.earth", "has.genuine_amulet", "ready.earth"), ("on.air",),
             "Find and traverse Earth's portal.", ("dat/dungeon.def", "src/trap.c")),
        make("cross_air", ("on.air", "has.genuine_amulet", "ready.air"), ("on.fire",),
             "Find and traverse Air's portal.", ("dat/dungeon.def", "src/trap.c")),
        make("cross_fire", ("on.fire", "has.genuine_amulet", "ready.fire"), ("on.water",),
             "Find and traverse Fire's portal.", ("dat/dungeon.def", "src/trap.c")),
        make("cross_water", ("on.water", "has.genuine_amulet", "ready.water"), ("on.astral",),
             "Traverse the Plane of Water to Astral.", ("dat/dungeon.def", "src/trap.c")),
        make("reach_aligned_high_altar", ("on.astral", "ready.astral"), ("at.aligned_high_altar",),
             "Inspect altar alignment and reach the high altar matching current alignment.",
             ("src/pray.c",)),
        make("offer_genuine_amulet", ("on.astral", "at.aligned_high_altar", "has.genuine_amulet"),
             ("ascended",), "Offer the genuine Amulet and verify the actual ASCENDED terminal outcome.",
             ("src/pray.c", "src/end.c"), max_turns=20, max_observations=80),
    ]
    for name, effects, description, sources in (
        ("prepare_resistances", ("prepared.resistances",), "Acquire resistances appropriate to the intended threats.", ("src/attrib.c", "src/mhitu.c")),
        ("solve_sokoban", ("prepared.sokoban_reward",), "Recover a useful Sokoban reward.", ("dat/dungeon.def",)),
        ("obtain_castle_wishes", ("prepared.castle_wishes",), "Recover and use the Castle wishing resource.", ("dat/castle.des", "src/zap.c")),
    ):
        skills.append(make(name, (), effects, description, sources, optional=True))
    return tuple(skills)
