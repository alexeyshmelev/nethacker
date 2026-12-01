"""Opt-in engine integration test, explicitly not a benchmark episode."""

import importlib.util
import os
import unittest


@unittest.skipUnless(os.environ.get("NETHACKER_RUN_NLE_SCENARIOS") == "1",
                     "set NETHACKER_RUN_NLE_SCENARIOS=1 for DEV wizard fixtures")
@unittest.skipUnless(importlib.util.find_spec("nle") is not None, "NLE is not installed")
class InvocationEngineTests(unittest.TestCase):
    def test_real_ritual_creates_stairs_after_final_more_is_acknowledged(self):
        from tools.ritual_scenario import run_ritual_scenario
        result = run_ritual_scenario(seed=1001)
        self.assertIn("NetHack Version 3.6.7", result["version"])
        self.assertTrue(result["dev_wizard_fixture"])
        self.assertFalse(result["benchmark_evaluation"])
        self.assertTrue(result["controller_succeeded"], result["failed_reason"])
        self.assertTrue(result["stair_look_observed"])
        self.assertTrue(result["stair_visible_in_public_map"])
        self.assertFalse(result["completion_modal"])
        self.assertGreater(result["controller_steps"], 6)
        self.assertLessEqual(result["controller_steps"], 36)
        self.assertEqual(result["controller_steps"],
                         sum(row["keycode"] is not None for row in result["trace"]))
        self.assertGreater(result["completion_turn"], result["initial_turn"])
        final_message = "You are standing at the top of a stairwell leading down!"
        messages = [row for row in result["trace"] if row["message"] == final_message]
        self.assertTrue(messages)
        self.assertTrue(messages[-1]["more"])
        self.assertEqual(messages[-1]["keycode"], 13)
        self.assertNotEqual(messages[-1]["status"], "succeeded")
        self.assertTrue(result["controller_audit"]["all_controller_keycodes_in_normal_actions"])
        self.assertTrue(result["controller_audit"]["public_observation_keys_only"])


if __name__ == "__main__":
    unittest.main()
