"""Regressions for source-backed cures, uncertain BUC, and drink prompts."""

import ast
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
import unittest

from nethacker_core.cures import (
    choose_sickness_cure,
    observed_beatitude,
    quaff_sickness_cure,
)


class NH:
    NLE_BL_CONDITION = 0
    BL_MASK_STONE = 1
    BL_MASK_SLIME = 2
    BL_MASK_STRNGL = 4
    BL_MASK_FOODPOIS = 8
    BL_MASK_TERMILL = 16
    POTION_CLASS = 8
    appearances = {10: "pink", 11: "milky", 12: "smoky"}
    objdescr = SimpleNamespace(from_idx=lambda i: SimpleNamespace(oc_descr=NH.appearances[i]))
    glyph_to_obj = staticmethod(lambda g: g)
    glyph_is_object = staticmethod(lambda g: g in NH.appearances)


class Item:
    def __init__(self, name="extra healing", text="an uncursed potion of extra healing", **kwargs):
        self.object = SimpleNamespace(name=name)
        self.text = text
        self.category = NH.POTION_CLASS
        self.glyphs = [10]
        self.count = 1
        self.shop_status = 0
        self.status = 2  # Legacy UNKNOWN -> UNCURSED coercion must not be trusted.
        self.known = True
        self.__dict__.update(kwargs)

    def is_unambiguous(self):
        return self.known


class Items:
    def __init__(self, items):
        self.all_items = items

    def __iter__(self):
        return iter(self.all_items)

    def get_letter(self, item):
        return chr(ord("a") + self.all_items.index(item))


class Agent:
    def __init__(self, items=(), conditions=NH.BL_MASK_TERMILL, prompts=None):
        self.inventory = SimpleNamespace(items=Items(list(items)))
        self.last_observation = {"blstats": [conditions]}
        self._observation = {"misc": [1, 0, 0]}
        self.blstats = SimpleNamespace(hitpoints=50, max_hitpoints=50, time=100)
        self.single_message = ""
        self.prompts = prompts or [("What do you want to drink? [a or ?*]", [1, 0, 0])]
        self.actions = []
        self.logs = []

    def atom_operation(self):
        return nullcontext()

    def log(self, message):
        self.logs.append(message)

    def step(self, command, replies):
        self.actions.append(command)
        # Model the vendored agent's callback protocol: refresh the observed
        # prompt before requesting each next input from the same generator.
        for message, misc in self.prompts:
            self.single_message = message
            self._observation = {"misc": misc}
            try:
                self.actions.append(next(replies))
            except StopIteration:
                break


class CureSelectionTests(unittest.TestCase):
    def test_sickness_is_treated_at_full_hp(self):
        cure = Item()
        for conditions in (NH.BL_MASK_FOODPOIS, NH.BL_MASK_TERMILL,
                           NH.BL_MASK_FOODPOIS | NH.BL_MASK_TERMILL):
            with self.subTest(conditions=conditions):
                agent = Agent([cure], conditions)
                self.assertEqual(agent.blstats.hitpoints, agent.blstats.max_hitpoints)
                self.assertIs(choose_sickness_cure(agent, NH), cure)

    def test_source_potion_and_beatitude_matrix(self):
        expected = {
            "healing": {"blessed"},
            "extra healing": {"blessed", "uncursed"},
            "full healing": {"blessed", "uncursed"},
            "fruit juice": set(),
        }
        for name, eligible in expected.items():
            for buc in ("blessed", "uncursed", "cursed", ""):
                with self.subTest(name=name, buc=buc):
                    item = Item(name, f"a {buc + ' ' if buc else ''}potion of {name}")
                    self.assertEqual(choose_sickness_cure(Agent([item]), NH) is item, buc in eligible)

    def test_unknown_coerced_to_uncursed_does_not_authorize_cure(self):
        item = Item(text="a potion of extra healing", status=2)
        self.assertIsNone(choose_sickness_cure(Agent([item]), NH))

    def test_player_names_cannot_supply_buc_evidence(self):
        for text in ("a potion of extra healing named blessed",
                     "an extra healing potion called uncursed", None,
                     "a cursed potion of extra healing named blessed"):
            with self.subTest(text=text):
                self.assertIsNone(choose_sickness_cure(Agent([Item(text=text)]), NH))

    def test_stack_and_observed_prefix_are_recognized(self):
        self.assertEqual(observed_beatitude(Item(text="3 uncursed diluted potions of extra healing")), "uncursed")
        self.assertEqual(observed_beatitude(Item(text="a blessed potion of healing")), "blessed")

    def test_faster_or_drinking_blocking_emergencies_keep_their_priority(self):
        for other in (NH.BL_MASK_STONE, NH.BL_MASK_SLIME, NH.BL_MASK_STRNGL):
            with self.subTest(other=other):
                self.assertIsNone(choose_sickness_cure(Agent([Item()], NH.BL_MASK_TERMILL | other), NH))

    def test_healthy_agent_does_not_spend_potion(self):
        self.assertIsNone(choose_sickness_cure(Agent([Item()], 0), NH))

    def test_milky_or_smoky_bottles_may_skip_the_healing_effect(self):
        for glyph in (11, 12):
            with self.subTest(glyph=glyph):
                self.assertIsNone(choose_sickness_cure(Agent([Item(glyphs=[glyph])]), NH))

    def test_uncertain_identity_appearance_or_access_is_rejected(self):
        cases = ({"known": False}, {"glyphs": []}, {"glyphs": [10, 11]},
                 {"glyphs": [999]}, {"count": 0}, {"shop_status": 1},
                 {"shop_status": 2}, {"category": 99})
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                self.assertIsNone(choose_sickness_cure(Agent([Item(**kwargs)]), NH))

    def test_bag_contents_are_not_mistaken_for_immediately_carried_cures(self):
        bag = Item(name="bag of holding", category=99, content=SimpleNamespace(items=[Item()]))
        self.assertIsNone(choose_sickness_cure(Agent([bag]), NH))

    def test_cheaper_potion_preserves_full_healing(self):
        full = Item("full healing", "a blessed potion of full healing")
        extra = Item()
        healing = Item("healing", "a blessed potion of healing")
        self.assertIs(choose_sickness_cure(Agent([full, extra, healing]), NH), healing)


class CurePromptTests(unittest.TestCase):
    def test_fountain_sink_and_water_are_declined_before_selecting_item(self):
        for prompt in ("Drink from the fountain? [yn] (n)",
                       "Drink from the sink? [yn] (n)",
                       "Drink the water around you? [yn] (n)"):
            with self.subTest(prompt=prompt):
                cure = Item()
                agent = Agent([cure], prompts=[(prompt, [1, 0, 0]),
                                               ("What do you want to drink? [a or ?*]", [1, 0, 0])])
                self.assertTrue(quaff_sickness_cure(agent, cure, "QUAFF"))
                self.assertEqual(agent.actions, ["QUAFF", "n", "a"])

    def test_refused_command_does_not_leak_inventory_letter(self):
        cure = Item()
        agent = Agent([cure], prompts=[("If you can't breathe air, how can you drink liquid?", [0, 0, 0])])
        self.assertFalse(quaff_sickness_cure(agent, cure, "QUAFF"))
        self.assertEqual(agent.actions, ["QUAFF"])

    def test_unexpected_prompt_is_cancelled(self):
        cure = Item()
        agent = Agent([cure], prompts=[("Unexpected confirmation? [yn]", [1, 0, 0])])
        self.assertFalse(quaff_sickness_cure(agent, cure, "QUAFF"))
        self.assertEqual(agent.actions, ["QUAFF", "\x1b"])

    def test_refusal_allows_other_emergency_actions_until_the_next_turn(self):
        cure = Item()
        agent = Agent([cure], prompts=[("Unexpected confirmation? [yn]", [1, 0, 0])])
        self.assertFalse(quaff_sickness_cure(agent, cure, "QUAFF"))
        self.assertIsNone(choose_sickness_cure(agent, NH))
        agent.blstats.time += 1
        self.assertIs(choose_sickness_cure(agent, NH), cure)

    def test_repeated_environment_prompt_is_bounded(self):
        cure = Item()
        agent = Agent([cure], prompts=[("Drink from the fountain?", [1, 0, 0])] * 6)
        self.assertFalse(quaff_sickness_cure(agent, cure, "QUAFF"))
        self.assertEqual(agent.actions, ["QUAFF", "n", "n", "n", "n", "\x1b"])

    def test_stale_item_reference_is_not_sent(self):
        self.assertFalse(quaff_sickness_cure(Agent(), Item(), "QUAFF"))


class VendoredIntegrationTests(unittest.TestCase):
    def test_all_emergency_strategies_prioritize_a_full_hp_sickness_cure(self):
        # Extract the actual method body without importing the heavyweight
        # packages. Executing its first branch checks real integration,
        # including the strategy generator's eligibility/execution split.
        root = Path(__file__).resolve().parents[1]
        methods = []
        for path in sorted(root.glob("*/agent.py")):
            tree = ast.parse(path.read_text())
            for node in ast.walk(tree):
                if isinstance(node, ast.FunctionDef) and node.name == "emergency_strategy":
                    methods.append((path, node))
        self.assertTrue(methods, "No vendored emergency strategies discovered")
        self.assertEqual(len(methods), len(list(root.glob("*/agent.py"))))
        for path, node in methods:
            with self.subTest(engine=path.parent.name):
                node.decorator_list = []
                namespace = {"nh": NH, "A": SimpleNamespace(Command=SimpleNamespace(QUAFF="QUAFF"))}
                exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
                cure = Item()
                agent = Agent([cure])
                decision = namespace["emergency_strategy"](agent)
                self.assertIs(next(decision), True)
                self.assertEqual(agent.actions, [])
                with self.assertRaises(StopIteration):
                    next(decision)
                self.assertEqual(agent.actions, ["QUAFF", "a"])


class StoningFallbackTests(unittest.TestCase):
    def strategy(self, agent):
        root = Path(__file__).resolve().parents[1]
        path = root / "nhbot" / "agent.py"
        node = next(n for n in ast.walk(ast.parse(path.read_text()))
                    if isinstance(n, ast.FunctionDef) and n.name == "emergency_strategy")
        node.decorator_list = []
        nh = SimpleNamespace(**{key: getattr(NH, key) for key in (
            "NLE_BL_CONDITION", "BL_MASK_STONE", "BL_MASK_SLIME", "BL_MASK_STRNGL",
            "BL_MASK_FOODPOIS", "BL_MASK_TERMILL", "POTION_CLASS")}, GLYPH_MON_OFF=0)
        namespace = {"nh": nh, "MON": SimpleNamespace(from_name=lambda name: {"lizard": 1, "acid blob": 2}[name])}
        exec(compile(ast.Module(body=[node], type_ignores=[]), str(path), "exec"), namespace)
        return namespace["emergency_strategy"](agent)

    def agent(self, dungeon=1, carried=()):
        class ContinueExistingPolicy(Exception):
            pass

        agent = Agent(carried, NH.BL_MASK_STONE)
        agent.character = SimpleNamespace(prop=SimpleNamespace(stoned=True))
        agent.current_level = lambda: SimpleNamespace(dungeon_number=dungeon)
        agent.last_prayer_turn = None
        agent.blstats.time = 100
        agent.pray = lambda: agent.actions.append("PRAY")
        agent.inventory.eat = lambda item, smart: agent.actions.append(("EAT", item.monster_id, smart))

        def reached_fallback():
            raise ContinueExistingPolicy

        agent.should_cast_extra_heal = reached_fallback
        return agent, ContinueExistingPolicy

    def test_stoning_does_not_pray_in_gehennom(self):
        agent, fallback = self.agent()
        with self.assertRaises(fallback):
            next(self.strategy(agent))
        self.assertEqual(agent.actions, [])

    def test_direct_lizard_cure_still_runs_in_gehennom(self):
        lizard = SimpleNamespace(is_corpse=lambda: True, monster_id=1)
        agent, _ = self.agent(carried=[lizard])
        decision = self.strategy(agent)
        self.assertTrue(next(decision))
        with self.assertRaises(StopIteration):
            next(decision)
        self.assertEqual(agent.actions, [("EAT", 1, False)])

    def test_bagged_lizard_is_not_passed_to_direct_only_eat(self):
        lizard = SimpleNamespace(is_corpse=lambda: True, monster_id=1)
        bag = SimpleNamespace(is_corpse=lambda: False, content=SimpleNamespace(items=[lizard]))
        agent, fallback = self.agent(carried=[bag])
        with self.assertRaises(fallback):
            next(self.strategy(agent))
        self.assertEqual(agent.actions, [])

    def test_existing_prayer_fallback_remains_outside_gehennom(self):
        agent, _ = self.agent(dungeon=0)
        decision = self.strategy(agent)
        self.assertTrue(next(decision))
        with self.assertRaises(StopIteration):
            next(decision)
        self.assertEqual(agent.actions, ["PRAY"])


if __name__ == "__main__":
    unittest.main()
