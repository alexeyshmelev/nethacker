"""A conservative reader of PUBLIC NLE observations, without engine internals.

Source: NetHack-LE/nle@70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655,
include/botl.h, src/objnam.c, and nle/nethack/nethack.py. Unknown BUC is
deliberately not converted to uncursed, unlike the inherited item parser.
"""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
import re
from typing import Any, Mapping


class ObservationError(ValueError):
    pass


class BUC(str, Enum):
    UNKNOWN = "unknown"
    BLESSED = "blessed"
    UNCURSED = "uncursed"
    CURSED = "cursed"


def text_row(value: Any) -> str:
    if isinstance(value, str):
        return value.split("\0", 1)[0].strip()
    return bytes(value).split(b"\0", 1)[0].decode("latin-1").strip()


def map_cursor(cursor: Any) -> tuple[int, int]:
    """Convert uint8 tty coordinates before subtraction. Row zero is -1.

    The message row is outside the dungeon, not dungeon row 255. Callers
    still need their normal map bounds check before indexing terrain.
    """
    return int(cursor[0]) - 1, int(cursor[1])


@dataclass(frozen=True)
class InventoryEvidence:
    letter: str
    text: str
    glyph: int | None
    buc: BUC
    name: str
    charges: int | None
    candles: int | None
    lit: bool

    @classmethod
    def parse(cls, letter: int | str, description: Any,
              glyph: int | None = None) -> "InventoryEvidence":
        letter = chr(letter) if isinstance(letter, int) else str(letter)
        if len(letter) != 1 or not letter.isascii() or not letter.isalpha():
            raise ObservationError("inventory selection must be one ASCII letter")
        text = text_row(description)
        # Item names assigned by the player are not evidence of type or BUC.
        natural = re.split(r"\s+(?:named|called)\s+", text, maxsplit=1)[0]
        match = re.search(r"\b(blessed|uncursed|cursed)\b", natural)
        buc = BUC(match.group(1)) if match else BUC.UNKNOWN
        name = re.sub(r"^(?:a|an|the|\d+)\s+", "", natural, flags=re.I)
        name = re.sub(r"^(?:blessed|uncursed|cursed)\s+", "", name)
        name = re.sub(r"\s+\(.*", "", name).strip()
        charge = re.search(r"\((\d+):(-?\d+)\)", natural)
        candle = re.search(r"\((no|\d+) candles?(?: attached|, lit)?\)", natural)
        return cls(letter, text, glyph, buc, name,
                   int(charge.group(2)) if charge else None,
                   (0 if candle.group(1) == "no" else int(candle.group(1))) if candle else None,
                   bool(re.search(r"\((?:\d+ candles?, )?lit\)", natural)))

    @property
    def known_non_cursed(self) -> bool:
        return self.buc in (BUC.BLESSED, BUC.UNCURSED)

    @property
    def stable_identity(self) -> tuple[str, int | None]:
        # Letter, charge count and light status can change. They are not IDs.
        return self.name, self.glyph


@dataclass(frozen=True)
class Screen:
    turn: int
    position: tuple[int, int, int, int]  # dnum, dlevel, x, y
    conditions: int
    hp: int
    message: str
    lines: tuple[str, ...]
    yn: bool
    text_entry: bool
    more: bool
    inventory: tuple[InventoryEvidence, ...]
    tile: str

    @classmethod
    def read(cls, observation: Mapping[str, Any]) -> "Screen":
        try:
            bl, misc = observation["blstats"], observation["misc"]
            if len(bl) != 27 or len(misc) != 3:
                raise ObservationError("unexpected public observation dimensions")
            x, y = int(bl[0]), int(bl[1])
            letters = observation["inv_letters"]
            descriptions = observation["inv_strs"]
            glyphs = observation.get("inv_glyphs")
            items = []
            if len(letters) != len(descriptions):
                raise ObservationError("inventory arrays are misaligned")
            for index, (letter, description) in enumerate(zip(letters, descriptions)):
                if int(letter) == 0:
                    continue
                # Coin inventory is a '$' entry and is not selectable here.
                if int(letter) == ord("$"):
                    continue
                items.append(InventoryEvidence.parse(int(letter), description,
                             int(glyphs[index]) if glyphs is not None else None))
            tile = chr(int(observation["chars"][y][x])) if "chars" in observation else ""
            return cls(int(bl[20]), (int(bl[23]), int(bl[24]), x, y),
                       int(bl[25]), int(bl[10]), text_row(observation["message"]),
                       tuple(text_row(row) for row in observation.get("tty_chars", ())),
                       bool(misc[0]), bool(misc[1]), bool(misc[2]), tuple(items), tile)
        except (KeyError, TypeError, IndexError, ValueError) as error:
            if isinstance(error, ObservationError):
                raise
            raise ObservationError(f"invalid public observation: {error}") from error

    @property
    def modal(self) -> bool:
        return self.yn or self.text_entry or self.more

    def unique_item(self, name: str) -> InventoryEvidence | None:
        items = [item for item in self.inventory if item.name == name]
        return items[0] if len(items) == 1 else None
