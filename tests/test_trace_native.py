import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest

import numpy as np

from tools.trace_native import compare_traces, observation_record, xlog_starttime


class TraceTests(unittest.TestCase):
    def observation(self):
        return {"blstats": np.zeros(27, dtype=np.int64),
                "misc": np.zeros(3, dtype=np.int32),
                "message": np.zeros(256, dtype=np.uint8)}

    def record(self, action=1):
        row = observation_record(self.observation(), 0)
        row.update(action=action, action_seconds=0.1)
        return row

    def compare(self, left, right):
        with tempfile.TemporaryDirectory() as directory:
            a, b = Path(directory) / "a.jsonl", Path(directory) / "b.jsonl"
            a.write_text("".join(json.dumps(row) + "\n" for row in left))
            b.write_text("".join(json.dumps(row) + "\n" for row in right))
            return compare_traces(a, b)

    def test_hash_covers_dtype_and_shape_and_bytes(self):
        observation = self.observation()
        observation["extra"] = np.zeros(27, dtype=np.int64)
        original = observation_record(observation, 0)["observation_sha256"]
        for value in (np.zeros(27, dtype=np.float64),
                      np.zeros((1, 27), dtype=np.int64)):
            changed = dict(observation, extra=value)
            self.assertNotEqual(original, observation_record(changed, 0)["observation_sha256"])
        observation["blstats"][10] = 1
        self.assertNotEqual(original, observation_record(observation, 0)["observation_sha256"])

    def test_dictionary_order_and_runtime_do_not_change_equality(self):
        observation = self.observation()
        reversed_observation = dict(reversed(list(observation.items())))
        self.assertEqual(observation_record(observation, 0), observation_record(reversed_observation, 0))
        first = self.record()
        second = dict(first, action_seconds=9.0)
        self.assertTrue(self.compare([first], [second])["equal"])

    def test_first_action_change_with_equal_inputs(self):
        result = self.compare([self.record(), self.record(2)], [self.record(), self.record(3)])
        self.assertEqual(result["kind"], "action")
        self.assertEqual(result["matching_records"], 1)

    def test_first_observation_change_identifies_component(self):
        original = self.record()
        observation = self.observation()
        observation["blstats"][20] = 1
        changed = observation_record(observation, 0)
        changed["action"] = 1
        result = self.compare([original], [changed])
        self.assertEqual(result["kind"], "observation")
        self.assertEqual(result["changed_keys"], ["blstats"])

    def test_different_length_is_not_equal(self):
        result = self.compare([self.record()], [self.record(), self.record()])
        self.assertEqual(result["kind"], "length")
        self.assertTrue(result["left_ended"])

    def test_terminal_birthday_uses_last_xlog_record(self):
        with tempfile.TemporaryDirectory() as directory:
            environment = SimpleNamespace(_env=SimpleNamespace(
                nethack=SimpleNamespace(_vardir=directory)))
            self.assertIsNone(xlog_starttime(environment))
            Path(directory, "xlogfile").write_text(
                "starttime=7\tdeath=quit\nstarttime=1700000000\tdeath=killed by an ant\n")
            self.assertEqual(xlog_starttime(environment), 1700000000)


if __name__ == "__main__":
    unittest.main()
