"""A conservative, observation-only Invocation transaction.

Not yet connected to a complete ascension agent. This implements the ritual
after another skill has acquired and identified the artifacts and reached the
vibrating square. It does not invent an acquisition or navigation capability.

Rules: NetHack-LE/nle@70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655
src/spell.c:deadbook, src/apply.c:use_bell/use_candelabrum,
src/hack.c:invocation_message, src/mklev.c:mkinvokearea.
"""
from __future__ import annotations

from dataclasses import dataclass

from .observations import Screen
from .protocol import Decision, InventoryTransaction, TransactionStatus


CANDELABRUM = "Candelabrum of Invocation"
BELL = "Bell of Opening"
BOOK = "Book of the Dead"
BLOCKING_CONDITIONS = 0x3BF  # lethal statuses, blindness, stun, confusion, hallucination


@dataclass(frozen=True)
class InvocationEvidence:
    """An episode-scoped clue, owned and invalidated by the caller.

    Public observations contain no unique episode identifier. Create fresh
    evidence and a fresh controller on every reset, and discard this evidence
    after successful invocation. Position and turn checks cannot establish
    that evidence belongs to a different episode with identical coordinates.
    """
    vibrating_position: tuple[int, int, int, int]
    observed_turn: int

    @classmethod
    def from_screen(cls, screen: Screen) -> "InvocationEvidence | None":
        # Only the current game message, never arbitrary tty text, graffiti or
        # an inventory name. The Gehennom branch check rejects lookalike text.
        if screen.position[0] == 1 and screen.message.startswith(
                "You feel a strange vibration "):
            return cls(screen.position, screen.turn)
        return None


class InvocationController:
    def __init__(self, evidence: InvocationEvidence, max_actions: int = 36) -> None:
        self.evidence = evidence
        self.max_actions = max_actions
        self.actions = 0
        self.rung_turn: int | None = None
        self.ring_action_turn: int | None = None
        self.transaction: InventoryTransaction | None = None
        self.operation: str | None = None
        self.completed = False
        self.failed_reason: str | None = None

    def readiness(self, screen: Screen) -> tuple[str, ...]:
        missing = []
        if screen.position != self.evidence.vibrating_position or screen.position[0] != 1:
            missing.append("stand on the observed vibrating square")
        if screen.turn < self.evidence.observed_turn:
            missing.append("screen must not predate the observed vibration")
        if screen.conditions & BLOCKING_CONDITIONS:
            missing.append("clear dangerous or perception-changing conditions")
        # chars at the hero is normally '@', not the underlying terrain. The
        # fresh vibration clue is the primary evidence that this is not stairs.
        if screen.tile in ("<", ">"):
            missing.append("ritual must not start on stairs")
        for name in (CANDELABRUM, BELL, BOOK):
            item = screen.unique_item(name)
            if item is None:
                missing.append(f"carry one identified {name}")
            elif not item.known_non_cursed:
                missing.append(f"verify {name} is not cursed")
        candles = screen.unique_item(CANDELABRUM)
        if candles is not None and candles.candles != 7:
            missing.append("attach exactly seven candles")
        bell = screen.unique_item(BELL)
        if self.rung_turn is None and bell is not None and (bell.charges is None or bell.charges < 1):
            missing.append("verify at least one Bell charge")
        return tuple(missing)

    def _failed(self, reason: str) -> Decision:
        self.failed_reason = reason
        return Decision(None, TransactionStatus.FAILED, reason)

    def _new_transaction(self, screen: Screen, operation: str) -> None:
        self.operation = operation
        name = {"light": CANDELABRUM, "ring": BELL, "read": BOOK}[operation]
        item = screen.unique_item(name)
        assert item is not None
        if operation == "light":
            effect = lambda s: bool(s.unique_item(CANDELABRUM) and
                                    s.unique_item(CANDELABRUM).lit)
        elif operation == "ring":
            effect = lambda s: s.message == "The Bell of Opening issues an unsettling shrill sound..."
        else:
            effect = lambda s: s.message == "You are standing at the top of a stairwell leading down!"
        self.transaction = InventoryTransaction(
            keycode=ord("r") if operation == "read" else ord("a"),
            prompt="What do you want to read?" if operation == "read"
                   else "What do you want to use or apply?",
            item=item, postcondition=effect, max_turns=3)

    def advance(self, screen: Screen) -> Decision:
        if self.completed:
            return Decision(None, TransactionStatus.SUCCEEDED, "invocation stairwell observed")
        if self.failed_reason is not None:
            return Decision(None, TransactionStatus.FAILED, self.failed_reason)
        if self.actions >= self.max_actions:
            return self._failed("invocation action budget exhausted")
        if self.transaction is not None:
            if self.transaction.status == TransactionStatus.SELECT:
                changed = list(self.readiness(screen))
                candles = screen.unique_item(CANDELABRUM)
                if candles is not None:
                    if self.operation == "light" and candles.lit:
                        changed.append("Candelabrum is already lit; applying would snuff it")
                    elif self.operation in ("ring", "read") and not candles.lit:
                        changed.append("Candelabrum must remain lit")
                if (self.operation == "read" and self.rung_turn is not None and
                        screen.turn - self.rung_turn >= 4):
                    changed.append("Bell freshness window expired")
                if changed:
                    self.failed_reason = "ritual preconditions changed during input: " + "; ".join(changed)
                    return Decision(27 if screen.modal else None, TransactionStatus.FAILED,
                                    self.failed_reason)
            was_selecting = self.transaction.status == TransactionStatus.SELECT
            decision = self.transaction.advance(screen)
            if decision.keycode is not None:
                if (self.operation == "ring" and was_selecting and
                        decision.status == TransactionStatus.VERIFY):
                    # use_bell records age while executing this selected item.
                    # The normal post-action observation may be several world
                    # turns later for a slow or encumbered hero. Capture the
                    # input turn so such a delay never makes the Bell look newer.
                    self.ring_action_turn = screen.turn
                self.actions += 1
                return decision
            if decision.status == TransactionStatus.FAILED:
                return self._failed(decision.reason)
            if decision.status == TransactionStatus.SUCCEEDED:
                if self.operation == "ring":
                    if self.ring_action_turn is None:
                        return self._failed("Bell activation input was not observed")
                    self.rung_turn = self.ring_action_turn
                if self.operation == "read":
                    self.completed = True
                    return Decision(None, TransactionStatus.SUCCEEDED,
                                    "invocation stairwell observed")
                self.transaction = None
        missing = self.readiness(screen)
        if missing:
            return self._failed("; ".join(missing))
        if screen.modal:
            # A successful effect may precede a More screen. Do not start the
            # next command until the modal page is explicitly consumed.
            if screen.more:
                self.actions += 1
                return Decision(13, TransactionStatus.SELECT, "finish effect message")
            return self._failed("unexpected prompt between ritual commands")
        candles = screen.unique_item(CANDELABRUM)
        assert candles is not None
        if not candles.lit:
            operation = "light"
        elif self.rung_turn is None:
            operation = "ring"
        elif screen.turn - self.rung_turn >= 4:
            # deadbook requires moves - bell.age < 5. Reading starts an
            # occupation, so reserve one world turn for the Book to take effect.
            return self._failed("Bell freshness window expired, replan and recharge if needed")
        else:
            operation = "read"
        self._new_transaction(screen, operation)
        return self.advance(screen)
