"""Bounded command transactions that inspect every returned public screen.

This module returns keycodes. Only ActionCodec converts them to NLE indices.
Sending a command is not evidence that its intended effect happened.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import numbers
from typing import Callable, Iterable

from .observations import InventoryEvidence, Screen


ESC = 27
MORE = 13


class ProtocolError(ValueError):
    pass


@dataclass(frozen=True)
class ActionCodec:
    keycodes: tuple[int, ...]

    @classmethod
    def from_actions(cls, actions: Iterable[int]) -> "ActionCodec":
        values = tuple(actions)
        if not values or any(isinstance(v, bool) or not isinstance(v, numbers.Integral)
                             for v in values):
            raise ProtocolError("action table must contain integer keycodes")
        return cls(tuple(int(v) for v in values))

    def encode(self, keycode: int) -> int:
        if isinstance(keycode, bool) or not isinstance(keycode, numbers.Integral):
            raise ProtocolError("a keycode must be an integer, not an action index")
        try:
            return self.keycodes.index(int(keycode))
        except ValueError as error:
            raise ProtocolError(f"keycode {keycode} is not in this runtime's ACTIONS") from error

    def decode(self, index: int) -> int:
        if isinstance(index, bool) or not isinstance(index, numbers.Integral) \
                or not 0 <= index < len(self.keycodes):
            raise ProtocolError("invalid NLE action index")
        return self.keycodes[index]


class TransactionStatus(str, Enum):
    READY = "ready"
    SELECT = "awaiting_item_prompt"
    VERIFY = "awaiting_observed_effect"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


@dataclass(frozen=True)
class Decision:
    keycode: int | None
    status: TransactionStatus
    reason: str


class InventoryTransaction:
    """One command, one exact inventory choice, and an observed postcondition.

    An unexpected prompt cancels. A moved or renamed inventory entry is
    re-resolved by semantic identity, never selected by a cached letter.
    A caller must supply a postcondition appropriate to its skill.
    """
    def __init__(self, *, keycode: int, prompt: str, item: InventoryEvidence,
                 postcondition: Callable[[Screen], bool], max_actions: int = 12,
                 max_turns: int = 3) -> None:
        if max_actions < 2 or max_turns < 0 or not prompt:
            raise ProtocolError("invalid transaction budget or prompt")
        self.keycode = keycode
        self.prompt = prompt
        self.item_identity = item.stable_identity
        self.postcondition = postcondition
        self.max_actions = max_actions
        self.max_turns = max_turns
        self.status = TransactionStatus.READY
        self.started: Screen | None = None
        self.actions = 0
        self.reason = "not started"
        self.effect_observed = False

    def _emit(self, keycode: int, reason: str) -> Decision:
        self.actions += 1
        self.reason = reason
        return Decision(keycode, self.status, reason)

    def _fail(self, screen: Screen, reason: str) -> Decision:
        self.status = TransactionStatus.FAILED
        self.reason = reason
        # ESC only cancels modal input. At a normal screen return control.
        return Decision(ESC if screen.modal else None, self.status, reason)

    def advance(self, screen: Screen) -> Decision:
        if self.status in (TransactionStatus.SUCCEEDED, TransactionStatus.FAILED):
            return Decision(None, self.status, self.reason)
        if self.status == TransactionStatus.READY:
            if screen.modal:
                return self._fail(screen, "command cannot start inside another prompt")
            self.started = screen
            self.status = TransactionStatus.SELECT
            return self._emit(self.keycode, "request inventory action")
        assert self.started is not None
        if screen.turn < self.started.turn or screen.position != self.started.position:
            return self._fail(screen, "time or position changed unexpectedly")
        if self.actions >= self.max_actions or screen.turn - self.started.turn > self.max_turns:
            return self._fail(screen, "transaction budget exhausted")
        if self.status == TransactionStatus.VERIFY and self.postcondition(screen):
            # NetHack can print an effect message before completing the effect,
            # then block on More. For invocation, mkstairs executes only after
            # the final message is acknowledged. Latch transient evidence and
            # wait for ordinary input before returning control to another skill.
            self.effect_observed = True
        if screen.more:
            return self._emit(MORE, "advance observed More prompt")
        if self.status == TransactionStatus.VERIFY and self.effect_observed:
            if screen.modal:
                return self._fail(screen, "unexpected prompt after observed effect")
            self.status = TransactionStatus.SUCCEEDED
            self.reason = "postcondition observed and command input completed"
            return Decision(None, self.status, self.reason)
        if self.status == TransactionStatus.SELECT:
            if not screen.yn or screen.text_entry or not screen.message.startswith(self.prompt):
                return self._fail(screen, "expected inventory prompt was not observed")
            matches = [item for item in screen.inventory
                       if item.stable_identity == self.item_identity]
            if len(matches) != 1:
                return self._fail(screen, "inventory target missing or ambiguous")
            self.status = TransactionStatus.VERIFY
            return self._emit(ord(matches[0].letter), "select current inventory letter")
        return self._fail(screen, "action returned without its required postcondition")
