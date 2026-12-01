"""DEV-ONLY real-engine invocation fixture. Never use as an evaluated agent.

Setup uses NetHack's visible wizard commands to wish for ritual items, identify
them, attach seven real candles, and teleport to the invocation square. There is
no private-state access or engine mutation. Only public observations reach the
normal InvocationController. This tests that one skill, not acquisition, legal
exploration, combat, full-game performance or benchmark compatibility.

Run with the pinned NLE 1.3.0 runtime:
    python tools/ritual_scenario.py --wizard-fixture --seed 1001
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import sys
from typing import Any


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from nethacker_core.invocation import InvocationController, InvocationEvidence
from nethacker_core.observations import Screen, map_cursor
from nethacker_core.protocol import TransactionStatus


PUBLIC_KEYS = (
    "glyphs", "chars", "colors", "specials", "blstats", "message",
    "inv_glyphs", "inv_strs", "inv_letters", "inv_oclasses",
    "tty_chars", "tty_colors", "tty_cursor", "misc",
)


class ScenarioError(RuntimeError):
    pass


class WizardFixture:
    """The only class allowed to send development wizard commands."""

    def __init__(self, seed: int) -> None:
        from nle import nethack
        from nle.env.base import NLE

        options = tuple(nethack.NETHACKOPTIONS) + (
            "role:Wizard", "race:human", "align:neutral", "gender:male",
            "!autopickup", "!implicit_uncursed",
        )
        self.environment = NLE(
            wizard=True, spawn_monsters=False, actions=tuple(range(256)),
            observation_keys=PUBLIC_KEYS, allow_all_yn_questions=True,
            allow_all_modes=True, max_episode_steps=3000,
            save_ttyrec_every=0, fix_moon_phase=True, options=options,
        )
        self.environment.seed(seed, seed + 1, False, seed + 2)
        self.observation, _ = self.environment.reset()
        self.steps = 0

    @property
    def screen(self) -> Screen:
        if set(self.observation) != set(PUBLIC_KEYS):
            raise ScenarioError("fixture must supply only the public key set")
        return Screen.read(self.observation)

    def step(self, keycode: int) -> None:
        self.observation, _, terminated, truncated, info = self.environment.step(keycode)
        self.steps += 1
        if terminated or truncated:
            raise ScenarioError(f"fixture episode ended: {info}, {self.screen.message}")

    def text(self, value: str) -> None:
        for character in value:
            self.step(ord(character))

    def drain_pages(self, limit: int = 30) -> str:
        pages = []
        for _ in range(limit):
            screen = self.screen
            pages.extend(screen.lines)
            if not screen.more:
                return "\n".join(pages)
            self.step(13)
        raise ScenarioError("setup pagination budget exhausted")

    def extended(self, command: str) -> str:
        if self.screen.modal:
            raise ScenarioError("setup extended command started in a prompt")
        self.text("#" + command + "\r")
        return self.drain_pages()

    def wish(self, text: str) -> None:
        self.step(23)  # Ctrl-W, development wizard wish only.
        if not self.screen.text_entry or "wish" not in self.screen.message.lower():
            raise ScenarioError("wizard wish prompt not observed")
        self.text(text + "\r")
        self.drain_pages()

    def prepare(self) -> tuple[InvocationEvidence, str]:
        self.step(ord("v"))
        version = self.screen.message
        self.drain_pages()
        layout = self.extended("wizwhere")
        match = re.search(r"sanctum:\s*(\d+)", layout)
        if match is None:
            raise ScenarioError("wizard topology did not show Sanctum depth")
        invocation_depth = int(match.group(1)) - 1

        for item in ("uncursed Candelabrum of Invocation", "uncursed Bell of Opening",
                     "uncursed Book of the Dead", "7 uncursed wax candles"):
            self.wish(item)
        self.step(9)  # Ctrl-I opens debug identify.
        self.step(9)  # Ctrl-I in that menu permanently identifies all.
        self.drain_pages()
        candles = [item for item in self.screen.inventory if item.name == "wax candles"]
        if len(candles) != 1:
            raise ScenarioError("seven wax candles not available")
        self.step(ord("a"))
        if not self.screen.message.startswith("What do you want to use or apply?"):
            raise ScenarioError("candle apply prompt not observed")
        self.step(ord(candles[0].letter))
        if not self.screen.yn or not self.screen.message.startswith("Attach "):
            raise ScenarioError("candle attachment confirmation not observed")
        self.step(ord("y"))
        self.drain_pages()

        # A first transition from the main dungeon is intercepted at the Valley.
        for _ in range(3):
            if int(self.observation["blstats"][12]) == invocation_depth:
                break
            self.step(22)  # Ctrl-V, development level teleport only.
            if not self.screen.text_entry:
                raise ScenarioError("wizard level teleport prompt not observed")
            self.text(str(invocation_depth) + "\r")
            self.drain_pages()
        if int(self.observation["blstats"][12]) != invocation_depth:
            raise ScenarioError("could not reach invocation level")
        layout = self.extended("wizwhere")
        match = re.search(r"Invocation position @ \((\d+),(\d+)\)", layout)
        if match is None:
            raise ScenarioError("wizard topology did not show invocation coordinates")
        # Wizard UI uses engine x=1..79. Public NLE maps and tty cursor use x-1.
        target_x, target_y = int(match.group(1)) - 1, int(match.group(2))
        self.step(20)  # Ctrl-T, development controlled teleport only.
        if "Where do you want to be teleported?" not in self.screen.message:
            raise ScenarioError("controlled teleport cursor not observed")
        cursor_y, cursor_x = map_cursor(self.observation["tty_cursor"])
        self.text(("l" if target_x > cursor_x else "h") * abs(target_x - cursor_x))
        self.text(("j" if target_y > cursor_y else "k") * abs(target_y - cursor_y))
        self.step(ord("."))
        evidence = None
        for _ in range(8):
            current = InvocationEvidence.from_screen(self.screen)
            evidence = current or evidence
            if not self.screen.more:
                break
            self.step(13)
        if evidence is None or self.screen.position != evidence.vibrating_position:
            raise ScenarioError("normal vibration message was not observed on arrival")
        return evidence, version

    def close(self) -> None:
        self.environment.close()


def run_ritual_scenario(seed: int = 1001) -> dict[str, Any]:
    fixture = WizardFixture(seed)
    try:
        evidence, version = fixture.prepare()
        setup_steps = fixture.steps
        initial_turn = fixture.screen.turn
        from nle import nethack
        normal_keys = {int(key) for key in nethack.ACTIONS}
        controller = InvocationController(evidence)
        trace = []
        for _ in range(50):
            screen = fixture.screen
            decision = controller.advance(screen)
            trace.append({"turn": screen.turn, "message": screen.message,
                          "more": screen.more, "yn": screen.yn,
                          "text_entry": screen.text_entry,
                          "keycode": decision.keycode, "status": decision.status.value,
                          "reason": decision.reason})
            if decision.keycode is None:
                break
            if decision.keycode not in normal_keys:
                raise ScenarioError("normal controller attempted a non-gameplay fixture action")
            fixture.step(decision.keycode)
        success = controller.completed
        completion_turn = fixture.screen.turn
        completion_modal = fixture.screen.modal
        # Consume final messages, then move one legal square so the terrain under
        # the hero is visible in the PUBLIC map. No internal stair flags are read.
        fixture.drain_pages()
        x, y = evidence.vibrating_position[2:]
        stair_visible = False
        stair_look_observed = False
        if success:
            fixture.step(ord(":"))
            stair_look_observed = "There is a staircase down here." in fixture.screen.message
            fixture.drain_pages()
            for dx, dy, key in ((1, 0, "l"), (-1, 0, "h"), (0, 1, "j"), (0, -1, "k")):
                # The ritual creates fire traps around the square. A normal
                # gameplay step onto one is allowed in this development fixture
                # solely to expose the actual stair glyph under the hero.
                if chr(int(fixture.observation["chars"][y + dy][x + dx])) in (".", "^"):
                    fixture.step(ord(key))
                    fixture.drain_pages()
                    if fixture.screen.position[2:] != (x, y):
                        stair_visible = chr(int(fixture.observation["chars"][y][x])) == ">"
                        break
        return {"schema": "nethacker.dev-ritual/v1", "dev_wizard_fixture": True,
                "benchmark_evaluation": False, "seed": seed, "version": version,
                "setup_steps": setup_steps, "controller_steps": controller.actions,
                "initial_turn": initial_turn, "completion_turn": completion_turn,
                "completion_modal": completion_modal,
                "controller_succeeded": success, "stair_visible_in_public_map": stair_visible,
                "stair_look_observed": stair_look_observed,
                "controller_audit": {
                    "public_observation_keys_only": True,
                    "all_controller_keycodes_in_normal_actions": True,
                    "debug_topology_used_only_by_fixture_setup": True,
                    "clue_source": "current normal vibration message on arrival",
                    "artifact_state_source": "public inventory strings",
                    "implicit_uncursed_display_disabled_for_fixture": True,
                    "fresh_controller_and_evidence_for_this_episode": True,
                },
                "failed_reason": controller.failed_reason, "trace": trace}
    finally:
        fixture.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wizard-fixture", action="store_true", required=True)
    parser.add_argument("--seed", type=int, default=1001)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    result = run_ritual_scenario(args.seed)
    content = json.dumps(result, indent=2) + "\n"
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(content)
    print(content)
    if not result["controller_succeeded"] or not result["stair_visible_in_public_map"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
