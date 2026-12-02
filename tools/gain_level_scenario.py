"""DEV-ONLY real-engine gate regression using visible wizard setup commands.

Wizard mode sets the initial experience level and supplies an identified
potion. The production selector and executor then receive public observations
and issue normal actions only. This is not a legal benchmark episode.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys
from types import SimpleNamespace
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nethacker_core.gain_level import choose_gain_level, quaff_gain_level
from tools.cure_scenario import PublicObservationAgent
from tools.ritual_scenario import ScenarioError, WizardFixture


class GainLevelFixtureAgent(PublicObservationAgent):
    def __init__(self, fixture: WizardFixture, beatitude: str) -> None:
        super().__init__(fixture, "gain level", beatitude)
        self.character = SimpleNamespace(prop=SimpleNamespace(polymorph=False))

    def get_visible_monsters(self):
        # A conservative fixture observer excludes only the hero and pets.
        # Unknown peaceful status never becomes a permission to drink.
        import nle.nethack as nh

        observation = self.fixture.observation
        x, y = (int(observation["blstats"][index]) for index in (nh.NLE_BL_X, nh.NLE_BL_Y))
        hostiles = []
        for row, glyph_row in enumerate(observation["glyphs"]):
            for col, raw in enumerate(glyph_row):
                glyph = int(raw)
                if (row, col) == (y, x) or nh.glyph_is_pet(glyph):
                    continue
                if nh.glyph_is_monster(glyph) or glyph == nh.GLYPH_INVISIBLE:
                    hostiles.append((max(abs(row - y), abs(col - x)), row, col))
        return hostiles

    def _hurt_recently(self, turns: int) -> bool:
        # No production action precedes this isolated fixture. The setup
        # asserts full HP and the public scan above requires a quiet map.
        return False


def run_gain_level_scenario(seed: int = 1001, level: int = 13,
                            beatitude: str = "uncursed") -> dict[str, Any]:
    import nle
    import nle.nethack as nh

    if level not in (13, 15) or beatitude not in ("uncursed", "blessed", "cursed"):
        raise ValueError("fixture requires XL13/15 and a named BUC value")
    fixture = WizardFixture(seed)
    try:
        fixture.drain_pages()
        fixture.step(ord("v"))
        version = fixture.screen.message
        fixture.drain_pages()
        fixture.text("#levelchange\r")
        if not fixture.screen.text_entry or "experience level" not in fixture.screen.message:
            raise ScenarioError("visible wizard level-change prompt not observed")
        fixture.text(str(level) + "\r")
        fixture.drain_pages()
        fixture.wish(f"{beatitude} potion of gain level")
        fixture.step(9)
        fixture.step(9)
        fixture.drain_pages()

        before = fixture.observation["blstats"].copy()
        if int(before[nh.NLE_BL_XP]) != level:
            raise ScenarioError("wizard UI did not establish the requested level")
        if int(before[nh.NLE_BL_HP]) != int(before[nh.NLE_BL_HPMAX]):
            raise ScenarioError("quiet full-HP fixture precondition not satisfied")
        setup_steps = fixture.steps
        agent = GainLevelFixtureAgent(fixture, beatitude)
        item = choose_gain_level(agent, nh)
        result = quaff_gain_level(agent, item, ord("q"), nh) if item is not None else None
        after = fixture.observation["blstats"]
        if any(key not in {int(action) for action in nh.ACTIONS} for key in agent.actions):
            raise ScenarioError("production skill emitted a non-gameplay key")
        return {
            "schema": "nethacker.dev-gain-level/v1", "dev_wizard_fixture": True,
            "benchmark_evaluation": False, "seed": seed, "version": version,
            "nle_version": nle.__version__, "beatitude": beatitude,
            "initial_experience_level": int(before[nh.NLE_BL_XP]),
            "final_experience_level": int(after[nh.NLE_BL_XP]),
            "setup_steps": setup_steps, "normal_action_keycodes": agent.actions,
            "world_turns": int(after[nh.NLE_BL_TIME]) - int(before[nh.NLE_BL_TIME]),
            "observed_description": item.text if item is not None else None,
            "outcome": asdict(result) if result is not None else None,
            "selected": item is not None,
            "verified_level_increase": result.verified if result is not None else False,
            "public_observations_only": True,
        }
    finally:
        fixture.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wizard-fixture", action="store_true", required=True)
    parser.add_argument("--seed", type=int, default=1001)
    parser.add_argument("--level", type=int, choices=(13, 15), default=13)
    parser.add_argument("--beatitude", choices=("uncursed", "blessed", "cursed"), default="uncursed")
    args = parser.parse_args()
    print(json.dumps(run_gain_level_scenario(args.seed, args.level, args.beatitude), indent=2))
