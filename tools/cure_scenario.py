"""DEV-ONLY real-engine sickness regression through visible wizard commands.

Wizard commands create and identify a potion and set sickness. The production
cure selector and command helper then receive only public NLE observations.
This verifies the narrow mechanic. It is not a legal benchmark episode or
evidence of an improved full-game score.

    python tools/cure_scenario.py --wizard-fixture --seed 1001
"""

from __future__ import annotations

import argparse
from contextlib import nullcontext
import json
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nethacker_core.cures import choose_sickness_cure, quaff_sickness_cure
from tools.ritual_scenario import ScenarioError, WizardFixture


class ObservedItems:
    """Minimal legacy inventory interface, constructed from public text."""

    def __init__(self, items: list[Any]) -> None:
        self.all_items = items

    def __iter__(self):
        return iter(self.all_items)

    def get_letter(self, item: Any) -> str:
        return item.letter


class PublicObservationAgent:
    """Translate the production helper's callback API to a real NLE instance."""

    def __init__(self, fixture: WizardFixture, kind: str, beatitude: str) -> None:
        self.fixture = fixture
        self.actions: list[int] = []
        items = []
        observation = fixture.observation
        # A known name in inventory text supplies identity. No engine object
        # pointer, true-item array, or wizard inspection enters the selector.
        expected = re.compile(r"^(?:a |an |\d+ )" + re.escape(beatitude)
                              + r" potions? of " + re.escape(kind) + r"(?:$| \()")
        for raw, glyph, letter, category in zip(
            observation["inv_strs"], observation["inv_glyphs"],
            observation["inv_letters"], observation["inv_oclasses"],
        ):
            text = bytes(raw).split(b"\0", 1)[0].decode("latin-1")
            if not expected.match(text):
                continue
            count = re.match(r"^\d+", text)
            items.append(SimpleNamespace(
                object=SimpleNamespace(name=kind), text=text,
                category=int(category), glyphs=[int(glyph)],
                count=int(count[0]) if count else 1, shop_status=0,
                letter=chr(int(letter)), is_unambiguous=lambda: True,
            ))
        self.inventory = SimpleNamespace(items=ObservedItems(items))

    @property
    def last_observation(self):
        return self.fixture.observation

    @property
    def _observation(self):
        return self.fixture.observation

    @property
    def single_message(self):
        return self.fixture.screen.message

    def atom_operation(self):
        return nullcontext()

    def step(self, command, replies):
        keycode = command if isinstance(command, int) else ord(command)
        self.actions.append(keycode)
        self.fixture.step(keycode)
        for reply in replies:
            keycode = reply if isinstance(reply, int) else ord(reply)
            self.actions.append(keycode)
            self.fixture.step(keycode)
        self.fixture.drain_pages()


def run_cure_scenario(seed: int = 1001, kind: str = "extra healing",
                      beatitude: str = "uncursed") -> dict[str, Any]:
    import nle
    import nle.nethack as nh

    fixture = WizardFixture(seed)
    try:
        fixture.drain_pages()
        fixture.step(ord("v"))
        version = fixture.screen.message
        fixture.drain_pages()
        fixture.wish(f"{beatitude} potion of {kind}")
        fixture.step(9)  # Ctrl-I opens debug identify.
        fixture.step(9)  # Ctrl-I permanently identifies the inventory.
        fixture.drain_pages()

        # This is NetHack's visible wizard UI, src/cmd.c wiz_intrinsic().
        # It sets one of the two sickness types for 30 turns. Do not drain
        # this selection menu before selecting its observed label.
        fixture.text("#wizintrinsic\r")
        menu = "\n".join(fixture.screen.lines)
        choice = re.search(r"^([a-zA-Z])\s+-\s+fatally sick\b", menu, re.MULTILINE)
        if choice is None:
            raise ScenarioError("sickness entry not visible in wizard intrinsic menu")
        fixture.text(choice[1] + "\r")
        fixture.drain_pages()

        before = fixture.observation["blstats"].copy()
        sickness_mask = nh.BL_MASK_FOODPOIS | nh.BL_MASK_TERMILL
        conditions_before = int(before[nh.NLE_BL_CONDITION])
        if not conditions_before & sickness_mask:
            raise ScenarioError("wizard UI did not produce observable sickness")
        if int(before[nh.NLE_BL_HP]) != int(before[nh.NLE_BL_HPMAX]):
            raise ScenarioError("full-HP regression precondition not satisfied")

        setup_steps = fixture.steps
        agent = PublicObservationAgent(fixture, kind, beatitude)
        cure = choose_sickness_cure(agent, nh)
        if cure is None:
            raise ScenarioError("selector rejected fixture potion, possibly its milky/smoky appearance")
        appearance = nh.objdescr.from_idx(nh.glyph_to_obj(cure.glyphs[0])).oc_descr
        selected = quaff_sickness_cure(agent, cure, ord("q"))
        after = fixture.observation["blstats"]
        conditions_after = int(after[nh.NLE_BL_CONDITION])
        return {
            "schema": "nethacker.dev-cure/v1", "dev_wizard_fixture": True,
            "benchmark_evaluation": False, "seed": seed,
            "nle_version": nle.__version__, "version": version,
            "potion": kind, "beatitude": beatitude,
            "observed_description": cure.text, "observed_appearance": appearance,
            "setup_steps": setup_steps, "normal_action_keycodes": agent.actions,
            "hp_before": int(before[nh.NLE_BL_HP]), "max_hp_before": int(before[nh.NLE_BL_HPMAX]),
            "conditions_before": conditions_before, "conditions_after": conditions_after,
            "game_turns_for_cure": int(after[nh.NLE_BL_TIME]) - int(before[nh.NLE_BL_TIME]),
            "item_selected": selected,
            "sickness_cleared": bool(selected and not conditions_after & sickness_mask),
        }
    finally:
        fixture.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wizard-fixture", action="store_true", required=True)
    parser.add_argument("--seed", type=int, default=1001)
    parser.add_argument("--potion", choices=("healing", "extra healing", "full healing"), default="extra healing")
    parser.add_argument("--beatitude", choices=("blessed", "uncursed"), default="uncursed")
    args = parser.parse_args()
    print(json.dumps(run_cure_scenario(args.seed, args.potion, args.beatitude), indent=2))
