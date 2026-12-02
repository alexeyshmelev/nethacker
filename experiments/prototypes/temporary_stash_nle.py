"""Prepared NLE mechanic fixture for the isolated stash prototype.

Wizard setup removes unrelated actors, creates an infectious opponent, supplies
known gear and reserves, and forces were/natural forms. Only ordinary
drop/pickup keys come from the prototype. This does not test naturally acquired
resources, infection encounters, food search, navigation or performance.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from experiments.prototypes.temporary_stash import ObservedItem, StashObservation, TemporaryStash
from tools.quest_scenario import QuestFixture
from tools.ritual_scenario import ScenarioError


def _items(fixture):
    return tuple(ObservedItem(row.letter, row.text, row.glyph,
                             owned="unpaid" not in row.text, complete=len(row.text) < 79)
                 for row in fixture.screen.inventory)


def _form(fixture):
    import nle.nethack as nh
    x, y = fixture.screen.position[2:]
    glyph = int(fixture.observation["glyphs"][y, x])
    if not nh.glyph_is_monster(glyph):
        return None
    name = nh.permonst(nh.glyph_to_mon(glyph)).mname
    return "were" if name == "wererat" else "natural" if name == "wizard" else None


def _frame(fixture, floor=None):
    import nle.nethack as nh
    screen = fixture.screen
    x, y = screen.position[2:]
    hostiles = any(nh.glyph_is_monster(int(glyph)) and not nh.glyph_is_pet(int(glyph))
        and (col, row) != (x, y) for row, values in enumerate(fixture.observation["glyphs"])
        for col, glyph in enumerate(values))
    return StashObservation(fixture.steps, screen.turn, screen.position,
        int(fixture.observation["blstats"][nh.NLE_BL_CAP]), _form(fixture), _items(fixture),
        hostiles, screen.position == fixture.stash_position, screen.conditions,
        screen.modal, screen.more, screen.message, floor,
        fixture.steps if floor is not None else None)


def _inspect_floor(fixture):
    import nle.nethack as nh
    fixture.step(ord(":"))
    messages = [fixture.screen.message]
    while fixture.screen.more:
        fixture.step(32)
        messages.append(fixture.screen.message)
    text = " ".join(messages)
    match = re.search(r"You (?:see|feel) here (.+?)\.(?: |$)", text)
    if match:
        description = match[1]
        if "plate mail" not in description:
            raise ScenarioError(f"unexpected fixture floor object: {text}")
        index = next(i for i in range(nh.NUM_OBJECTS)
                     if nh.objdescr.from_idx(i).oc_name == "plate mail")
        return (ObservedItem("", description, nh.GLYPH_OBJ_OFF + index, True),), text
    if "no objects here" in text or "nothing here" in text:
        return (), text
    raise ScenarioError(f"ordinary LOOK did not provide complete floor evidence: {text}")


def _polymorph(fixture, name):
    fixture.text("#polyself\r")
    if not fixture.screen.message.startswith("Become what kind of monster?"):
        raise ScenarioError("wizard polymorph prompt was not observed")
    fixture.text(name + "\r")
    if fixture.screen.yn:
        if "change into" not in fixture.screen.message:
            raise ScenarioError(f"unexpected development polymorph question: {fixture.screen.message}")
        fixture.step(ord("y"))
    fixture.last_polymorph_dialogue = fixture.drain_pages()


def _prepare_lycanthropy(fixture):
    # Declared wizard setup creates a real infectious opponent. In this engine,
    # wishing for wererat meat resolves the noninfectious animal form, so use
    # the observed fever message from ordinary bites instead of assuming it.
    fixture.text("#levelchange\r")
    if "To what experience level" not in fixture.screen.message:
        raise ScenarioError("wizard experience prompt was not observed")
    fixture.text("30\r")
    fixture.drain_pages()
    fixture.create_monster("hostile wererat")
    dialogue = []
    for _ in range(160):
        message = fixture.screen.message
        if message and (not dialogue or dialogue[-1] != message):
            dialogue.append(message)
        if "feel feverish" in message:
            fixture.drain_pages()
            fixture.clear_fixture_level()
            return dialogue
        if fixture.screen.more:
            fixture.step(32)
        elif fixture.screen.modal:
            raise ScenarioError(f"unexpected infectious-bite setup prompt: {dialogue}")
        else:
            fixture.step(ord("."))
    raise ScenarioError(f"lycanthropy setup never observed infection: {dialogue}")


def run_stash_scenario(seed=1001):
    fixture = QuestFixture("wiz", seed)
    try:
        fixture.clear_fixture_level()
        # All inventory manipulation here is declared development setup.
        for item in tuple(fixture.screen.inventory):
            if "being worn" in item.text:
                fixture.step(ord("T"))
                fixture.step(ord(item.letter))
                fixture.drain_pages()
        fixture.step(ord("w"))
        if "What do you want to wield?" not in fixture.screen.message:
            raise ScenarioError("setup unwield prompt was not observed")
        fixture.step(ord("-"))
        fixture.drain_pages()
        for item in tuple(fixture.screen.inventory):
            fixture.step(ord("d"))
            if "What do you want to drop?" not in fixture.screen.message:
                raise ScenarioError("setup drop prompt was not observed")
            fixture.step(ord(item.letter))
            fixture.drain_pages()
        # Move onto one actually observed empty room tile, away from setup gear.
        px, py = fixture.screen.position[2:]
        target = next(((dx, dy, key) for dx, dy, key in
            ((1, 0, "l"), (-1, 0, "h"), (0, 1, "j"), (0, -1, "k"))
            if 0 <= px + dx < 79 and 0 <= py + dy < 21
            and int(fixture.observation["chars"][py + dy][px + dx]) == ord(".")), None)
        if target is None:
            raise ScenarioError("no observed adjacent empty room tile in fixture")
        fixture.step(ord(target[2]))
        fixture.drain_pages()
        fixture.stash_position = fixture.screen.position
        lycanthropy_setup = _prepare_lycanthropy(fixture)
        for name in ("uncursed +0 plate mail", "uncursed lembas wafer", "uncursed sprig of wolfsbane"):
            fixture.wish(name)
        fixture.identify_all()
        _polymorph(fixture, "wererat")
        if _form(fixture) != "were":
            raise ScenarioError(f"public hero glyph did not show a wererat: {fixture.screen.message}; "
                                f"{getattr(fixture, 'last_polymorph_dialogue', '')}")
        floor, floor_before = _inspect_floor(fixture)
        observation = _frame(fixture, floor)
        if observation.encumbrance < 4:
            raise ScenarioError("prepared were form was not severely overloaded")
        initial_encumbrance = observation.encumbrance
        controller = TemporaryStash()
        trace = []
        fixture.record_normal = True
        for _ in range(10):
            decision = controller.advance(observation)
            trace.append({"phase": "unload", "kind": decision.kind, "keycode": decision.keycode,
                          "turn": observation.turn, "encumbrance": observation.encumbrance})
            if decision.keycode is None:
                break
            fixture.step(decision.keycode)
            observation = _frame(fixture)
        if controller.credited_drops != 1 or not controller.records[0].inventory_removed:
            raise ScenarioError(f"prototype did not verify actual relief: {trace}")
        relieved_encumbrance = observation.encumbrance
        after_drop_names = [item.name for item in fixture.screen.inventory]
        if not any("lembas" in name for name in after_drop_names) or not any("wolfsbane" in name for name in after_drop_names):
            raise ScenarioError("food or cure reserve was not preserved")
        fixture.record_normal = False
        _polymorph(fixture, "human")
        if _form(fixture) != "natural":
            raise ScenarioError("public hero glyph did not show natural form")
        fixture.record_normal = True
        floor, floor_recovery = _inspect_floor(fixture)
        observation = _frame(fixture, floor)
        for _ in range(10):
            decision = controller.advance(observation)
            trace.append({"phase": "recover", "kind": decision.kind, "keycode": decision.keycode,
                          "turn": observation.turn, "encumbrance": observation.encumbrance})
            if decision.keycode is None:
                break
            fixture.step(decision.keycode)
            observation = _frame(fixture)
        if not controller.records[0].recovered or fixture.screen.modal:
            raise ScenarioError(f"prototype did not verify recovery: {trace}")
        import nle
        source_paths = (Path(__file__), Path(__file__).with_name("temporary_stash.py"),
                        Path(__file__).resolve().parents[2] / "tools/quest_scenario.py")
        return {"schema": "nethacker.experimental-stash-fixture/v1", "experimental": True,
            "dev_wizard_fixture": True, "benchmark_evaluation": False,
            "candidate_runtime_modified": False, "seed": seed,
            "setup": "wizard level30, created hostile wererat and observed infectious bite, clear/wishes/identification, forced were/natural forms; unrelated gear removed",
            "engine": {"nle_version": nle.__version__,
                       "nle_source_commit": "70cb9b5260d05b38ee1ee1b0228d5f6f8ca54655",
                       "python_version": sys.version.split()[0], "wizard": True,
                       "spawn_monsters": False, "fix_moon_phase": True,
                       "seed_arguments": [seed, seed + 1, False, seed + 2],
                       "raw_time_frozen": False},
            "source_sha256": {path.name: hashlib.sha256(path.read_bytes()).hexdigest()
                              for path in source_paths},
            "reproduce": "python experiments/prototypes/temporary_stash_nle.py --wizard-fixture --out experiments/prototypes/stash_nle_evidence.json",
            "lycanthropy_setup_dialogue": lycanthropy_setup,
            "scope": "ordinary one-item drop, observed encumbrance relief, and normal pickup at observed stash",
            "limitations": ["wizard prepared resources, infection encounter and transformation timing", "not navigation or food search",
                            "one prepared case", "no performance claim"],
            "initial_encumbrance": initial_encumbrance, "after_drop_encumbrance": relieved_encumbrance,
            "credited_drops": controller.credited_drops, "drop_attempts": controller.drop_attempts,
            "recovery_attempts": controller.recovery_attempts, "recovered": controller.records[0].recovered,
            "stash_position": list(fixture.stash_position), "floor_before": floor_before,
            "floor_recovery": floor_recovery, "food_and_cure_preserved": True,
            "ordinary_keycodes": fixture.normal_keys, "trace": trace,
            "checkpoint": controller.checkpoint(), "completion_modal": fixture.screen.modal}
    finally:
        fixture.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wizard-fixture", action="store_true", required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    result = run_stash_scenario()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
