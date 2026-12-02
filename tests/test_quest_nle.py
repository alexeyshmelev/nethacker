"""Opt-in mechanics fixtures. These are not legal benchmark trajectories."""
import importlib.util
import os
import unittest


@unittest.skipUnless(os.environ.get("NETHACKER_TEST_NLE") == "1",
                     "set NETHACKER_TEST_NLE=1 in the pinned NLE runtime")
@unittest.skipUnless(importlib.util.find_spec("nle") is not None, "NLE is not installed")
class QuestEngineTests(unittest.TestCase):
    def test_prepared_admission_and_real_descent_for_all_roles(self):
        from tools.quest_scenario import ROLE_OPTIONS, run_quest_scenario
        for role in ROLE_OPTIONS:
            with self.subTest(role=role):
                result = run_quest_scenario(role, 1001, 14)
                self.assertEqual(result["initial_decision"], "overview")
                self.assertTrue(result["admission_observed"])
                self.assertTrue(result["descended_to_quest_level_two"])
                self.assertEqual(result["final_decision"],
                                 "defer" if result["final_other_monsters_visible"] else "explore_quest")
                self.assertFalse(result["completion_modal"])
                self.assertEqual(result["admission_attempts"], 1)

    def test_level_thirteen_guard_and_engine_rejection(self):
        from tools.quest_scenario import run_quest_scenario
        for role in ("val", "wiz"):
            with self.subTest(role=role):
                result = run_quest_scenario(role, 1001, 13)
                self.assertEqual(result["initial_decision"], "exit")
                self.assertFalse(result["admission_observed"])
                self.assertNotEqual(result["final_position"][0], 3)
                self.assertFalse(result["completion_modal"])
                self.assertTrue(result["negative_probe_overrode_controller_exit"])

    def test_unidentified_silver_bell_is_recognized_after_normal_pickup(self):
        from tools.quest_scenario import run_bell_pickup_scenario
        result = run_bell_pickup_scenario()
        self.assertEqual(result["observed_name"], "silver bell")
        self.assertEqual(result["observed_buc"], "unknown")
        self.assertIsNone(result["observed_charges"])
        self.assertEqual(result["controller_decision"], "bell_ready")
        self.assertFalse(result["completion_modal"])

    def test_production_quest_route_drives_normal_commands_for_all_roles(self):
        from tools.quest_scenario import ROLE_OPTIONS, run_quest_route_scenario
        for role in ROLE_OPTIONS:
            with self.subTest(role=role):
                result = run_quest_route_scenario(role)
                self.assertTrue(result["admission_observed"])
                self.assertEqual(result["admission_attempts"], 1)
                self.assertTrue(result["descended_to_quest_level_two"])
                self.assertEqual([row["kind"] for row in result["action_log"]],
                                 ["overview", "chat", "overview", "descend"])
                self.assertFalse(result["completion_modal"])


if __name__ == "__main__":
    unittest.main()
