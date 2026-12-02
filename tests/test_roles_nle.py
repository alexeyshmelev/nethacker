"""Opt-in ordinary-engine identity routing regression across the full catalog."""

import os
import unittest


@unittest.skipUnless(os.environ.get("NETHACKER_TEST_NLE") == "1",
                     "set NETHACKER_TEST_NLE=1 in pinned NLE/harness runtime")
class NativeIdentityTests(unittest.TestCase):
    def test_all_73_identities_route_from_public_zero_turn_attributes(self):
        from tools.identity_scenario import run_identity_scenarios

        result = run_identity_scenarios()
        self.assertEqual(result["identities_tested"], 73)
        self.assertTrue(result["full_catalog"])
        self.assertTrue(result["public_observations_only"])
        self.assertFalse(result["wizard_mode"])
        self.assertFalse(result["benchmark_evaluation"])
        for row in result["records"]:
            with self.subTest(identity=row["requested_identity"]):
                self.assertEqual(row["recovered_identity"], row["requested_identity"])
                self.assertEqual(row["engine"], row["expected_engine"])
                self.assertEqual(row["world_turns"], 0)
                self.assertTrue(row["menu_closed_before_engine"])
                self.assertTrue(row["initial_calendar_notice_preserved"])
                self.assertLessEqual(len(row["startup_action_keycodes"]), 6)


if __name__ == "__main__":
    unittest.main()
