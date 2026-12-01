"""Opt-in real NLE mechanic regressions. Wizard setup is never score evidence."""

import os
import unittest


@unittest.skipUnless(os.environ.get("NETHACKER_TEST_NLE") == "1", "set NETHACKER_TEST_NLE=1 in pinned NLE runtime")
class NativeCureTests(unittest.TestCase):
    def test_sickness_clears_at_full_hp_using_each_source_valid_potion(self):
        from tools.cure_scenario import run_cure_scenario

        for kind, beatitude in (("healing", "blessed"), ("extra healing", "uncursed"),
                               ("full healing", "uncursed")):
            with self.subTest(potion=kind, beatitude=beatitude):
                result = run_cure_scenario(1001, kind, beatitude)
                self.assertEqual(result["nle_version"], "1.3.0")
                self.assertEqual(result["hp_before"], result["max_hp_before"])
                self.assertIn(result["conditions_before"] & 24, (8, 16, 24))
                self.assertTrue(result["sickness_cleared"], result)
                self.assertEqual(result["game_turns_for_cure"], 1)
                self.assertFalse(result["benchmark_evaluation"])

    def test_food_poisoning_also_clears_at_full_hp(self):
        from tools.cure_scenario import run_cure_scenario

        result = run_cure_scenario(1002, "extra healing", "uncursed")
        self.assertEqual(result["conditions_before"] & 24, 8)
        self.assertTrue(result["sickness_cleared"], result)
        self.assertEqual(result["hp_before"], result["max_hp_before"])
        self.assertEqual(result["game_turns_for_cure"], 1)


if __name__ == "__main__":
    unittest.main()
