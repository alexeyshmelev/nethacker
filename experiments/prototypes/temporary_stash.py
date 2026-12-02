"""EXPERIMENTAL ONLY: observed temporary unloading in a lycanthropic form.

Not imported by any candidate runtime. The caller supplies public evidence,
including an explicit were/natural-form observation, a verified safe non-shop
floor, and an ordinary current floor inspection. Unknown is never false.

The first prototype deliberately handles only one unstacked mundane item per
transaction. The allowlist below comes from pinned NetHack 3.6.7 objects.c and
has no artifact base types in artilist.h. All food, cures, charged tools,
containers, named items and unique/unknown types are protected. Having no food
does not disable unloading. Existing food and cure reserves are never spent.

Inventory loss is recorded separately from an encumbrance improvement. The
latter is credited only after fresh inventory loss, a lower observed burden,
the same position/form, and completion of the command's modal interaction.
Recovery requires the recorded square, natural form, and newly inspected floor
evidence. This module does not navigate, infer unseen items, or issue drop-all.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import re


# Only ranks candidate items. No hidden or inferred total pack weight is used.
MUNDANE_WEIGHT = {
    "plate mail": 450, "crystal plate mail": 450, "bronze plate mail": 450,
    "splint mail": 400, "banded mail": 350, "chain mail": 300,
    "scale mail": 250, "ring mail": 250, "studded leather armor": 200,
    "dwarvish mithril-coat": 150, "elven mithril-coat": 150,
    "leather armor": 150, "dwarvish mattock": 120, "pick-axe": 100,
}
Position = tuple[int, int, int, int]
Signature = tuple[str, int]


@dataclass(frozen=True)
class ObservedItem:
    letter: str
    description: str
    glyph: int | None
    owned: bool | None = None
    complete: bool = True

    @property
    def count(self) -> int:
        match = re.match(r"^(\d+)\s", self.description)
        return int(match[1]) if match else 1

    @property
    def natural(self) -> str:
        return re.sub(r"^(?:a|an|the|\d+)\s+", "", self.description.strip())

    @property
    def kind(self) -> str:
        value = re.sub(r"^(?:blessed|uncursed|cursed)\s+", "", self.natural)
        return re.sub(r"^[+-]\d+\s+", "", value)

    @property
    def signature(self) -> Signature | None:
        return (self.natural, self.glyph) if self.glyph is not None else None

    @property
    def safe(self) -> bool:
        # Exact allowlist matching rejects equipped suffixes, artifacts,
        # erosion/identity ambiguities, named/called disguises and containers.
        return bool(self.complete and self.owned is True and self.glyph is not None
                    and self.count == 1 and self.kind in MUNDANE_WEIGHT
                    and re.match(r"^(?:blessed|uncursed)\s", self.natural))

    @property
    def selectable(self) -> bool:
        return len(self.letter) == 1 and self.letter.isascii() and self.letter.isalpha()


@dataclass(frozen=True)
class StashObservation:
    revision: int
    turn: int
    position: Position | None
    encumbrance: int | None
    form: str | None  # 'were', 'natural', or unknown. Never inferred from time.
    inventory: tuple[ObservedItem, ...] | None
    hostiles_visible: bool | None
    safe_floor: bool | None  # observed traversable non-shop, nonhazardous floor
    conditions: int = 0
    modal: bool = False
    more: bool = False
    message: str = ""
    floor_items: tuple[ObservedItem, ...] | None = None
    floor_revision: int | None = None
    pickup_menu: bool = False  # actual ordinary 'Pick up what?' menu observed
    selected_signatures: tuple[Signature, ...] = ()


@dataclass(frozen=True)
class StashDecision:
    kind: str
    reason: str
    keycode: int | None = None
    signature: Signature | None = None
    position: Position | None = None


@dataclass
class StashRecord:
    signature: Signature
    position: Position
    attempted_turn: int
    floor_count_before: int
    inventory_count_before: int
    inventory_removed: bool = False
    burden_improved: bool = False
    recovered: bool = False
    uncertain: bool = True


@dataclass
class _Pending:
    kind: str
    stage: str
    record_index: int
    before_count: int
    before_encumbrance: int
    form: str
    revision: int
    turn: int
    keys: int = 1


def _count(items, signature) -> int:
    return sum(item.count for item in items or () if item.signature == signature)


class TemporaryStash:
    def __init__(self, *, max_drop_attempts=4, max_drop_turns=20,
                 max_recovery_attempts=4, max_recovery_turns=20, max_stash_age=2000):
        if any(isinstance(v, bool) or not isinstance(v, int) or v < 1 for v in
               (max_drop_attempts, max_drop_turns, max_recovery_attempts,
                max_recovery_turns, max_stash_age)):
            raise ValueError("budgets must be positive integers")
        self.budgets = (max_drop_attempts, max_drop_turns, max_recovery_attempts,
                        max_recovery_turns, max_stash_age)
        self.drop_attempts = self.recovery_attempts = 0
        self.drop_started = self.recovery_started = None
        self.records: list[StashRecord] = []
        self.pending: _Pending | None = None
        self.last: StashObservation | None = None
        self.last_turn = -1
        self.blocked = False

    @property
    def credited_drops(self):
        return sum(row.burden_improved for row in self.records)

    def _defer(self, observation, reason, *, cancel=False):
        return StashDecision("defer", reason, 27 if cancel and observation.modal else None)

    @staticmethod
    def _known(observation):
        return (observation.position is not None and observation.inventory is not None
                and observation.encumbrance is not None and 0 <= observation.encumbrance <= 5
                and observation.form in ("were", "natural")
                and observation.hostiles_visible is False and observation.safe_floor is True
                and observation.conditions == 0)

    @staticmethod
    def _floor_fresh(observation):
        return (observation.floor_items is not None
                and observation.floor_revision == observation.revision)

    def _emit(self, pending, key, reason, signature):
        pending.keys += 1
        return StashDecision(pending.kind, reason, key, signature,
                             self.records[pending.record_index].position)

    def _transaction(self, observation):
        pending = self.pending
        record = self.records[pending.record_index]
        signature = record.signature
        current = _count(observation.inventory, signature)
        elapsed = observation.turn - pending.turn
        fresh = observation.revision > pending.revision and elapsed > 0
        same_place = observation.position == record.position
        removed = (observation.inventory is not None and fresh
                   and current == pending.before_count - 1)
        if pending.kind == "drop" and removed:
            record.inventory_removed = True
        if (not self._known(observation) or not same_place or observation.form != pending.form
                or pending.keys >= 8 or elapsed > 4):
            self.pending = None
            return self._defer(observation, "transaction interrupted or evidence/budget unavailable", cancel=True)
        if pending.stage == "select_drop":
            matches = [item for item in observation.inventory
                       if item.signature == signature and item.safe and item.selectable]
            if (not observation.modal or observation.more or
                    not observation.message.startswith("What do you want to drop?") or len(matches) != 1):
                self.pending = None
                return self._defer(observation, "expected fresh drop-item prompt was not observed", cancel=True)
            pending.stage, pending.revision = "verify", observation.revision
            return self._emit(pending, ord(matches[0].letter), "select exactly one current safe item", signature)
        if pending.kind == "pickup" and observation.pickup_menu:
            choices = [item for item in observation.floor_items or ()
                       if item.signature == signature and item.safe and item.selectable]
            if (not self._floor_fresh(observation) or len(choices) != 1 or
                    _count(observation.floor_items, signature) <= record.floor_count_before):
                self.pending = None
                return self._defer(observation, "pickup menu lacks a unique fresh stash item", cancel=True)
            if pending.stage == "verify":
                if observation.selected_signatures:
                    self.pending = None
                    return self._defer(observation, "pickup menu already has an unrequested selection", cancel=True)
                pending.stage, pending.revision = "confirm_pickup", observation.revision
                return self._emit(pending, ord(choices[0].letter), "select one observed floor-menu entry", signature)
            if pending.stage == "confirm_pickup" and observation.selected_signatures == (signature,):
                pending.stage, pending.revision = "verify_selected", observation.revision
                return self._emit(pending, 13, "confirm only the observed selected stash item", signature)
            self.pending = None
            return self._defer(observation, "pickup selection changed unexpectedly", cancel=True)
        if observation.more:
            return self._emit(pending, 32, "finish the command's observed More page", signature)
        if observation.modal:
            self.pending = None
            return self._defer(observation, "unexpected interactive prompt", cancel=True)
        self.pending = None
        if pending.kind == "drop" and removed:
            record.uncertain = not same_place
            record.burden_improved = bool(observation.form == pending.form == "were"
                                         and observation.encumbrance < pending.before_encumbrance)
            return StashDecision("drop_verified" if record.burden_improved else "drop_uncredited",
                "inventory loss observed; credit requires lower burden in the same were form",
                signature=signature, position=record.position)
        if pending.kind == "pickup" and fresh and current == pending.before_count + 1:
            record.recovered, record.uncertain = True, False
            return StashDecision("recovered", "fresh carried inventory increased at the verified stash",
                                 signature=signature, position=record.position)
        return self._defer(observation, "command completed without its required inventory change")

    def advance(self, observation: StashObservation) -> StashDecision:
        if observation.turn < self.last_turn:
            self.blocked = True
            return self._defer(observation, "time moved backwards")
        if self.last is not None and observation.revision <= self.last.revision:
            return self._defer(observation, "a fresh observation revision is required")
        self.last, self.last_turn = observation, observation.turn
        if self.blocked:
            return self._defer(observation, "checkpoint or observation history is unreliable")
        if self.pending is not None:
            return self._transaction(observation)
        if not self._known(observation) or observation.modal:
            return self._defer(observation, "known calm state outside prompts is required")
        if self.records and observation.turn - self.records[0].attempted_turn > self.budgets[4]:
            return self._defer(observation, "stash age budget expired; preserve records for review")
        if observation.form == "were":
            if observation.encumbrance < 4:
                return self._defer(observation, "severe overload ended; stop dropping")
            if self.records and observation.position != self.records[0].position:
                return self._defer(observation, "existing stash is elsewhere; do not scatter gear")
            if (self.drop_attempts >= self.budgets[0] or self.drop_started is not None
                    and observation.turn - self.drop_started >= self.budgets[1]):
                return self._defer(observation, "drop attempt or world-turn budget exhausted")
            if not self._floor_fresh(observation):
                return StashDecision("inspect_floor", "a current ordinary floor inspection is required")
            attempted = {row.signature for row in self.records}
            tools = ("pick-axe", "dwarvish mattock")
            usable_tools = sum(item.count for item in observation.inventory
                if item.complete and item.owned is True and item.glyph is not None and
                re.match(r"^(?:blessed|uncursed)\s", item.natural) and
                re.sub(r"\s*\(.*$", "", item.kind) in tools)
            choices = [item for item in observation.inventory
                if item.safe and item.selectable and item.signature not in attempted
                and (item.kind not in tools or usable_tools > 1)]
            if not choices:
                return self._defer(observation, "no unattempted safe mundane item; reserves remain protected")
            item = max(choices, key=lambda value: (MUNDANE_WEIGHT[value.kind], value.letter))
            self.drop_attempts += 1
            if self.drop_started is None:
                self.drop_started = observation.turn
            record = StashRecord(item.signature, observation.position, observation.turn,
                                 _count(observation.floor_items, item.signature),
                                 _count(observation.inventory, item.signature))
            self.records.append(record)
            self.pending = _Pending("drop", "select_drop", len(self.records) - 1,
                _count(observation.inventory, item.signature), observation.encumbrance,
                observation.form, observation.revision, observation.turn)
            return StashDecision("drop", "request one safe item drop", ord("d"), item.signature, observation.position)
        outstanding = [row for row in self.records if not row.recovered]
        if not outstanding:
            return StashDecision("complete", "no unrecovered stash records")
        if observation.position != outstanding[0].position:
            return StashDecision("defer", "return navigation is outside this prototype",
                                 position=outstanding[0].position)
        if observation.encumbrance > 1:
            return self._defer(observation, "natural form has insufficient observed burden margin")
        if (self.recovery_attempts >= self.budgets[2] or self.recovery_started is not None
                and observation.turn - self.recovery_started >= self.budgets[3]):
            return self._defer(observation, "recovery attempt or world-turn budget exhausted")
        if not self._floor_fresh(observation):
            return StashDecision("inspect_floor", "recovery requires a fresh ordinary floor inspection")
        for index, record in enumerate(self.records):
            if record.recovered:
                continue
            # A failed command is not evidence that an item left inventory.
            # On restart, reconcile the persisted pre-command count against a
            # fresh later frame. Even verified drops must still have a deficit
            # so an external pickup cannot cause a duplicate recovery action.
            if (observation.turn <= record.attempted_turn or
                    _count(observation.inventory, record.signature) != record.inventory_count_before - 1):
                continue
            matches = [item for item in observation.floor_items
                       if item.signature == record.signature and item.safe]
            if len(matches) != 1 or _count(observation.floor_items, record.signature) <= record.floor_count_before:
                continue
            record.inventory_removed = True
            self.recovery_attempts += 1
            if self.recovery_started is None:
                self.recovery_started = observation.turn
            self.pending = _Pending("pickup", "verify", index,
                _count(observation.inventory, record.signature), observation.encumbrance,
                observation.form, observation.revision, observation.turn)
            return StashDecision("pickup", "request pickup at the verified stash location", ord(","),
                                 record.signature, record.position)
        return self._defer(observation, "no fresh matching floor item above the recorded pre-drop count")

    def checkpoint(self) -> dict:
        # Pending commands are never replayed after recovery. Their already
        # counted attempts and uncertain ledger entries survive for inspection.
        return {"schema": "temporary-stash-prototype/v1", "budgets": self.budgets,
                "drop_attempts": self.drop_attempts, "recovery_attempts": self.recovery_attempts,
                "drop_started": self.drop_started, "recovery_started": self.recovery_started,
                "last_turn": self.last_turn, "blocked": self.blocked,
                "records": [asdict(record) for record in self.records]}

    @classmethod
    def restore(cls, saved: dict) -> "TemporaryStash":
        result = cls()
        try:
            if saved["schema"] != "temporary-stash-prototype/v1":
                raise ValueError("wrong schema")
            if len(saved["budgets"]) != 5:
                raise ValueError("wrong budget shape")
            result = cls(**dict(zip(("max_drop_attempts", "max_drop_turns",
                "max_recovery_attempts", "max_recovery_turns", "max_stash_age"), saved["budgets"])))
            for name in ("drop_attempts", "recovery_attempts", "last_turn"):
                if type(saved[name]) is not int or saved[name] < (-1 if name == "last_turn" else 0):
                    raise ValueError("invalid integer history")
            for name in ("drop_started", "recovery_started"):
                if saved[name] is not None and (type(saved[name]) is not int or
                        not 0 <= saved[name] <= saved["last_turn"]):
                    raise ValueError("invalid start turn")
            if type(saved["blocked"]) is not bool:
                raise ValueError("invalid blocked state")
            for row in saved["records"]:
                signature, position = row["signature"], row["position"]
                if (not isinstance(signature, (list, tuple)) or len(signature) != 2 or
                        not isinstance(signature[0], str) or type(signature[1]) is not int or signature[1] < 0 or
                        not ObservedItem("", signature[0], signature[1], True).safe or
                        not isinstance(position, (list, tuple)) or len(position) != 4 or
                        any(type(value) is not int or value < 0 for value in position)):
                    raise ValueError("invalid recorded item or position")
                for name in ("attempted_turn", "floor_count_before", "inventory_count_before"):
                    if type(row[name]) is not int or row[name] < (1 if name == "inventory_count_before" else 0):
                        raise ValueError("invalid record counter")
                if row["attempted_turn"] > saved["last_turn"]:
                    raise ValueError("record from the future")
                for name in ("inventory_removed", "burden_improved", "recovered", "uncertain"):
                    if type(row[name]) is not bool:
                        raise ValueError("invalid record flag")
                if (row["burden_improved"] or row["recovered"]) and not row["inventory_removed"]:
                    raise ValueError("success without inventory loss")
            for name in ("drop_attempts", "recovery_attempts", "drop_started",
                         "recovery_started", "last_turn", "blocked"):
                setattr(result, name, saved[name])
            result.records = [StashRecord(**{**row, "signature": tuple(row["signature"]),
                                            "position": tuple(row["position"])}) for row in saved["records"]]
            if (result.drop_attempts != len(result.records) or result.drop_attempts > result.budgets[0]
                    or result.recovery_attempts > result.budgets[2] or
                    (result.drop_started is None) != (result.drop_attempts == 0) or
                    (result.recovery_started is None) != (result.recovery_attempts == 0)):
                raise ValueError("inconsistent attempt counters")
        except (KeyError, TypeError, ValueError):
            result.blocked = True
        return result
