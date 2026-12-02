"""Opt-in real-engine progression-gate checks, never benchmark evidence."""

import os
import unittest


@unittest.skipUnless(os.environ.get("NETHACKER_TEST_NLE") == "1",
                     "set NETHACKER_TEST_NLE=1 in pinned NLE runtime")
class NativeGainLevelTests(unittest.TestCase):
    def test_potions_cross_quest_and_sixty_percent_experience_gates(self):
        from tools.gain_level_scenario import run_gain_level_scenario

        for level in (13, 15):
            for buc in ("uncursed", "blessed"):
                with self.subTest(level=level, buc=buc):
                    result = run_gain_level_scenario(1001, level, buc)
                    self.assertTrue(result["verified_level_increase"], result)
                    self.assertEqual(result["final_experience_level"], level + 1)
                    self.assertEqual(result["world_turns"], 1)
                    self.assertEqual(len(result["normal_action_keycodes"]), 2)
                    self.assertTrue(result["public_observations_only"])
                    self.assertFalse(result["benchmark_evaluation"])

    def test_cursed_gain_level_does_not_authorize_an_experience_attempt(self):
        from tools.gain_level_scenario import run_gain_level_scenario

        result = run_gain_level_scenario(1001, 15, "cursed")
        self.assertFalse(result["selected"])
        self.assertFalse(result["verified_level_increase"])
        self.assertEqual(result["normal_action_keycodes"], [])
        self.assertEqual(result["final_experience_level"], 15)


if __name__ == "__main__":
    unittest.main()
