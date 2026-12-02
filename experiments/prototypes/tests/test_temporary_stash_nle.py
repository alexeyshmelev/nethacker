"""One opt-in prepared mechanic fixture, isolated from candidate test counts."""
import os
import unittest


@unittest.skipUnless(os.environ.get("NETHACKER_TEST_STASH_NLE") == "1",
                     "set NETHACKER_TEST_STASH_NLE=1 in the pinned NLE environment")
class TemporaryStashEngineTest(unittest.TestCase):
    def test_prepared_were_drop_and_natural_form_recovery(self):
        from experiments.prototypes.temporary_stash_nle import run_stash_scenario

        result = run_stash_scenario()
        self.assertEqual(result["initial_encumbrance"], 5)
        self.assertEqual(result["after_drop_encumbrance"], 0)
        self.assertEqual(result["drop_attempts"], 1)
        self.assertEqual(result["credited_drops"], 1)
        self.assertEqual(result["recovery_attempts"], 1)
        self.assertTrue(result["recovered"])
        self.assertTrue(result["food_and_cure_preserved"])
        self.assertFalse(result["completion_modal"])
        self.assertFalse(result["benchmark_evaluation"])
        self.assertFalse(result["candidate_runtime_modified"])


if __name__ == "__main__":
    unittest.main()
