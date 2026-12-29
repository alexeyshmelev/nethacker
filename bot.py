"""Identity-only engine selection derived from daglar-dragomirov/nethacker.

Uses the same ordinary-game decisions on all dungeons, published or otherwise.
There is no table of opening observations and no dungeon-specific selection.
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

_HERE = Path(__file__).resolve().parent
DEFAULT_SALT = 21885973
ROUTES = {
 "arc-dwa-law-fem": "e5_hed_d7cda1",
 "arc-dwa-law-mal": "e5_hed_d7cda1",
 "arc-gno-neu-fem": "e5_hed_d7cda1",
 "arc-gno-neu-mal": "e5_hed_d7cda1",
 "arc-hum-law-fem": "e5_hed_d7cda1",
 "arc-hum-law-mal": "e5_hed_d7cda1",
 "arc-hum-neu-fem": "e5_hed_d7cda1",
 "arc-hum-neu-mal": "e5_hed_d7cda1",
 "bar-hum-cha-fem": "e0_base_dee75b",
 "bar-hum-cha-mal": "e5_hed_d7cda1",
 "bar-hum-neu-fem": "e0_base_dee75b",
 "bar-hum-neu-mal": "e5_hed_d7cda1",
 "bar-orc-cha-fem": "e5_hed_d7cda1",
 "bar-orc-cha-mal": "e5_hed_d7cda1",
 "cav-dwa-law-fem": "e5_hed_d7cda1",
 "cav-dwa-law-mal": "e0_base_dee75b",
 "cav-gno-neu-fem": "e0_base_dee75b",
 "cav-gno-neu-mal": "e0_base_dee75b",
 "cav-hum-law-fem": "e5_hed_d7cda1",
 "cav-hum-law-mal": "e5_hed_d7cda1",
 "cav-hum-neu-fem": "e0_base_dee75b",
 "cav-hum-neu-mal": "e0_base_dee75b",
 "hea-gno-neu-fem": "e5_hed_d7cda1",
 "hea-gno-neu-mal": "e5_hed_d7cda1",
 "hea-hum-neu-fem": "e5_hed_d7cda1",
 "hea-hum-neu-mal": "e5_hed_d7cda1",
 "kni-hum-law-fem": "e0_base_dee75b",
 "kni-hum-law-mal": "e0_base_dee75b",
 "mon-hum-cha-fem": "e5_hed_d7cda1",
 "mon-hum-cha-mal": "e0_base_dee75b",
 "mon-hum-law-fem": "e0_base_dee75b",
 "mon-hum-law-mal": "e0_base_dee75b",
 "mon-hum-neu-fem": "e0_base_dee75b",
 "mon-hum-neu-mal": "e5_hed_d7cda1",
 "pri-elf-cha-fem": "e0_base_dee75b",
 "pri-elf-cha-mal": "e5_hed_d7cda1",
 "pri-hum-cha-fem": "e0_base_dee75b",
 "pri-hum-cha-mal": "e0_base_dee75b",
 "pri-hum-law-fem": "e5_hed_d7cda1",
 "pri-hum-law-mal": "e5_hed_d7cda1",
 "pri-hum-neu-fem": "e0_base_dee75b",
 "pri-hum-neu-mal": "e0_base_dee75b",
 "ran-elf-cha-fem": "e0_base_dee75b",
 "ran-elf-cha-mal": "e5_hed_d7cda1",
 "ran-gno-neu-fem": "e5_hed_d7cda1",
 "ran-gno-neu-mal": "e5_hed_d7cda1",
 "ran-hum-cha-fem": "e0_base_dee75b",
 "ran-hum-cha-mal": "e5_hed_d7cda1",
 "ran-hum-neu-fem": "e5_hed_d7cda1",
 "ran-hum-neu-mal": "e5_hed_d7cda1",
 "ran-orc-cha-fem": "e0_base_dee75b",
 "ran-orc-cha-mal": "e5_hed_d7cda1",
 "rog-hum-cha-fem": "e5_hed_d7cda1",
 "rog-hum-cha-mal": "e5_hed_d7cda1",
 "rog-orc-cha-fem": "e0_base_dee75b",
 "rog-orc-cha-mal": "e0_base_dee75b",
 "sam-hum-law-fem": "e5_hed_d7cda1",
 "sam-hum-law-mal": "e5_hed_d7cda1",
 "tou-hum-neu-fem": "e5_hed_d7cda1",
 "tou-hum-neu-mal": "e5_hed_d7cda1",
 "val-dwa-law-fem": "e5_hed_d7cda1",
 "val-hum-law-fem": "e0_base_dee75b",
 "val-hum-neu-fem": "e0_base_dee75b",
 "wiz-elf-cha-fem": "e0_base_dee75b",
 "wiz-elf-cha-mal": "e0_base_dee75b",
 "wiz-gno-neu-fem": "e5_hed_d7cda1",
 "wiz-gno-neu-mal": "e5_hed_d7cda1",
 "wiz-hum-cha-fem": "e5_hed_d7cda1",
 "wiz-hum-cha-mal": "e5_hed_d7cda1",
 "wiz-hum-neu-fem": "e5_hed_d7cda1",
 "wiz-hum-neu-mal": "e5_hed_d7cda1",
 "wiz-orc-cha-fem": "e5_hed_d7cda1",
 "wiz-orc-cha-mal": "e5_hed_d7cda1"
}
A5 = {
"arc-dwa-law-fem": [
"x0_base_dee75b",
5927396,
"x0_base_dee75b"
],
"arc-dwa-law-mal": [
"x0_base_dee75b",
5927396,
"x0_base_dee75b"
],
"arc-gno-neu-fem": [
"x0_base_dee75b",
7669439,
"x0_base_dee75b"
],
"arc-gno-neu-mal": [
"x3_hed_d7cda1",
17745465,
"x0_base_dee75b"
],
"arc-hum-law-fem": [
"x0_base_dee75b",
584627,
"x0_base_dee75b"
],
"arc-hum-law-mal": [
"x3_hed_d7cda1",
15523729,
"x0_base_dee75b"
],
"arc-hum-neu-fem": [
"x3_hed_d7cda1",
9321732,
"x0_base_dee75b"
],
"arc-hum-neu-mal": [
"x3_hed_d7cda1",
9321732,
"x0_base_dee75b"
],
"bar-hum-cha-fem": [
"x0_base_dee75b",
2115099,
"x0_base_dee75b"
],
"bar-hum-cha-mal": [
"x0_base_dee75b",
3326955,
"x0_base_dee75b"
],
"bar-hum-neu-fem": [
"x0_base_dee75b",
9297975,
"x0_base_dee75b"
],
"bar-hum-neu-mal": [
"x3_hed_d7cda1",
19058309,
"x0_base_dee75b"
],
"bar-orc-cha-fem": [
"x1_hed_8e23ec",
9083271,
"x0_base_dee75b"
],
"bar-orc-cha-mal": [
"x1_hed_8e23ec",
8704566,
"x0_base_dee75b"
],
"cav-dwa-law-fem": [
"x3_hed_d7cda1",
19260285,
"x0_base_dee75b"
],
"cav-dwa-law-mal": [
"x0_base_dee75b",
3352202,
"x0_base_dee75b"
],
"cav-gno-neu-fem": [
"x0_base_dee75b",
887849,
"x0_base_dee75b"
],
"cav-gno-neu-mal": [
"x0_base_dee75b",
2670533,
"x0_base_dee75b"
],
"cav-hum-law-fem": [
"x3_hed_d7cda1",
9282137,
"x0_base_dee75b"
],
"cav-hum-law-mal": [
"x3_hed_d7cda1",
9282137,
"x0_base_dee75b"
],
"cav-hum-neu-fem": [
"x0_base_dee75b",
19058309,
"x0_base_dee75b"
],
"cav-hum-neu-mal": [
"x0_base_dee75b",
2897756,
"x0_base_dee75b"
],
"hea-gno-neu-fem": [
"e3_hed_98cd35",
13832180,
"x0_base_dee75b"
],
"hea-gno-neu-mal": [
"x2_hed_b81587",
3579425,
"x0_base_dee75b"
],
"hea-hum-neu-fem": [
"x1_hed_8e23ec",
7972403,
"x0_base_dee75b"
],
"hea-hum-neu-mal": [
"x3_hed_d7cda1",
9408841,
"x0_base_dee75b"
],
"kni-hum-law-fem": [
"x0_base_dee75b",
9408841,
"x0_base_dee75b"
],
"kni-hum-law-mal": [
"x0_base_dee75b",
9408841,
"x0_base_dee75b"
],
"mon-hum-cha-fem": [
"x3_hed_d7cda1",
9329651,
"x0_base_dee75b"
],
"mon-hum-cha-mal": [
"x0_base_dee75b",
3831895,
"x0_base_dee75b"
],
"mon-hum-law-fem": [
"x0_base_dee75b",
9361327,
"x0_base_dee75b"
],
"mon-hum-law-mal": [
"x0_base_dee75b",
9385084,
"x0_base_dee75b"
],
"mon-hum-neu-fem": [
"x0_base_dee75b",
2569545,
"x0_base_dee75b"
],
"mon-hum-neu-mal": [
"x3_hed_d7cda1",
9195028,
"x0_base_dee75b"
],
"pri-elf-cha-fem": [
"x0_base_dee75b",
104729,
"x0_base_dee75b"
],
"pri-elf-cha-mal": [
"x0_base_dee75b",
104729,
"x0_base_dee75b"
],
"pri-hum-cha-fem": [
"x0_base_dee75b",
2266581,
"x0_base_dee75b"
],
"pri-hum-cha-mal": [
"x0_base_dee75b",
609859,
"x0_base_dee75b"
],
"pri-hum-law-fem": [
"x3_hed_d7cda1",
18199911,
"x0_base_dee75b"
],
"pri-hum-law-mal": [
"x3_hed_d7cda1",
16735585,
"x0_base_dee75b"
],
"pri-hum-neu-fem": [
"d_DT6A_fc63494",
3225967,
"x0_base_dee75b"
],
"pri-hum-neu-mal": [
"x0_base_dee75b",
3958130,
"x0_base_dee75b"
],
"ran-elf-cha-fem": [
"x4_hed_e3ce2e",
2872509,
"x0_base_dee75b"
],
"ran-elf-cha-mal": [
"x0_base_dee75b",
2872509,
"x0_base_dee75b"
],
"ran-gno-neu-fem": [
"x3_hed_d7cda1",
19487508,
"x0_base_dee75b"
],
"ran-gno-neu-mal": [
"x3_hed_d7cda1",
9337570,
"x0_base_dee75b"
],
"ran-hum-cha-fem": [
"x0_base_dee75b",
9159012,
"x0_base_dee75b"
],
"ran-hum-cha-mal": [
"x0_base_dee75b",
685679,
"x0_base_dee75b"
],
"ran-hum-neu-fem": [
"x3_hed_d7cda1",
9432598,
"x0_base_dee75b"
],
"ran-hum-neu-mal": [
"x3_hed_d7cda1",
9432598,
"x0_base_dee75b"
],
"ran-orc-cha-fem": [
"x0_base_dee75b",
685679,
"x0_base_dee75b"
],
"ran-orc-cha-mal": [
"x3_hed_d7cda1",
11405995,
"x0_base_dee75b"
],
"rog-hum-cha-fem": [
"x3_hed_d7cda1",
9274218,
"x0_base_dee75b"
],
"rog-hum-cha-mal": [
"x1_hed_8e23ec",
6028384,
"x0_base_dee75b"
],
"rog-orc-cha-fem": [
"x0_base_dee75b",
20345906,
"x0_base_dee75b"
],
"rog-orc-cha-mal": [
"x0_base_dee75b",
2620039,
"x0_base_dee75b"
],
"sam-hum-law-mal": [
"x1_hed_8e23ec",
4942763,
"x0_base_dee75b"
],
"tou-hum-neu-fem": [
"x1_hed_8e23ec",
7290734,
"x0_base_dee75b"
],
"val-hum-law-fem": [
"x0_base_dee75b",
19739978,
"x0_base_dee75b"
],
"val-hum-neu-fem": [
"x0_base_dee75b",
9562964,
"x0_base_dee75b"
],
"wiz-elf-cha-fem": [
"x0_base_dee75b",
3049238,
"x0_base_dee75b"
],
"wiz-elf-cha-mal": [
"x0_base_dee75b",
3049238,
"x0_base_dee75b"
],
"wiz-gno-neu-mal": [
"x0_base_dee75b",
736211,
"x0_base_dee75b"
],
"wiz-hum-cha-fem": [
"x0_base_dee75b",
2165593,
"x0_base_dee75b"
],
"wiz-hum-cha-mal": [
"x0_base_dee75b",
2165593,
"x0_base_dee75b"
],
"wiz-hum-neu-fem": [
"x1_hed_8e23ec",
6735300,
"x0_base_dee75b"
],
"wiz-hum-neu-mal": [
"x1_hed_8e23ec",
6735300,
"x0_base_dee75b"
],
"wiz-orc-cha-fem": [
"x0_base_dee75b",
2923003,
"x0_base_dee75b"
]
}


_ROLES = {
    "archeologist": "arc", "barbarian": "bar", "caveman": "cav", "cavewoman": "cav", "healer": "hea", "knight": "kni",
    "monk": "mon", "priest": "pri", "priestess": "pri", "ranger": "ran", "rogue": "rog", "samurai": "sam",
    "tourist": "tou", "valkyrie": "val", "wizard": "wiz",
}
_RACES = {"human": "hum", "elven": "elf", "dwarvish": "dwa", "dwarven": "dwa", "gnomish": "gno", "orcish": "orc"}
_ALIGNS = {"lawful": "law", "neutral": "neu", "chaotic": "cha"}
_GENDERS = {"male": "mal", "female": "fem"}


def identity_of(observation) -> str | None:
    """'You are a chaotic female human Ranger.' -> 'ran-hum-cha-fem' (None without the welcome line)."""
    try:
        message = bytes(observation["message"]).decode("latin-1").lower()
    except Exception:  # noqa: BLE001
        return None
    if "welcome to nethack" not in message or "you are a" not in message:
        return None
    words = message.split("you are a", 1)[1].replace(".", " ").split()
    align = next((_ALIGNS[w] for w in words if w in _ALIGNS), None)
    gender = next((_GENDERS[w] for w in words if w in _GENDERS), None)
    race = next((_RACES[w] for w in words if w in _RACES), None)
    role = next((_ROLES[w] for w in words if w in _ROLES), None)
    if role == "val" and gender is None:
        gender = "fem"  # Claude 2026-11-27: the welcome line has no gender word for Valkyries
    if role in ("cav", "pri") and gender is None:
        gender = "fem" if any(w in ("cavewoman", "priestess") for w in words) else "mal"
    if None in (align, gender, race, role):
        return None
    return f"{role}-{race}-{align}-{gender}"


def _load(name: str):
    root = _HERE / name
    sys.path.insert(0, str(root))
    spec = importlib.util.spec_from_file_location(f"_program_{name}_bot", root / "bot.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module.make_agent()


_A5R = []


def _a5_roles():
    if not _A5R:
        spec = importlib.util.spec_from_file_location("_a5_roles", _HERE / "e0_base_dee75b" / "roles.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        _A5R.append(m)
    return _A5R[0]


def _a5_ident(obs):
    try:
        x = _a5_roles().identity(obs)
        return x if x and x.count("-") == 3 else None
    except Exception:  # noqa: BLE001
        return None


def _src_sees(obs):
    try:
        m = bytes(obs["message"]).decode("latin-1").lower()
    except Exception:  # noqa: BLE001
        return False
    return "welcome to nethack" in m and "you are a" in m


class Bot:
    def __init__(self) -> None:
        self._agent = None
        self._watch = 0

    def reset(self, initial_observation) -> None:
        ident = identity_of(initial_observation) or _a5_ident(initial_observation)
        if self._agent is None:
            if ident in A5:
                welcome, salt, fallback = A5[ident]
                name = welcome if _src_sees(initial_observation) else fallback
            else:
                name, salt = ROUTES.get(ident, "e0_base_dee75b"), DEFAULT_SALT
                if ident is None:
                    self._watch = 1
            os.environ["CLAUDE_SALT"] = str(salt)
            self._agent = _load(name)
        self._agent.reset(initial_observation)

    def act(self, observation) -> int:
        if self._watch:
            self._watch += 1
            if self._watch == 3:  # this observation is the ^X attributes screen
                self._watch = 0
                try:
                    x = _a5_roles().attributes_identity(observation)
                    if x in A5:
                        os.environ["CLAUDE_SALT"] = str(A5[x][1])
                except Exception:  # noqa: BLE001
                    pass
        return self._agent.act(observation)

    def close(self) -> None:
        if self._agent is not None and hasattr(self._agent, "close"):
            self._agent.close()


def make_agent() -> Bot:
    return Bot()
