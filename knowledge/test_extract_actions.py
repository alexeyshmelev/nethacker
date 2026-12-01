"""Meaningful checks for an exact, executable-code-free source extraction."""

import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).parent
SPEC = importlib.util.spec_from_file_location("knowledge_extractor", ROOT / "extract_actions.py")
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class ActionExtractionTests(unittest.TestCase):
    def test_ast_extraction_preserves_order_and_cross_class_aliases(self):
        source = '''import enum
class First(enum.IntEnum):
    A = ord("a")
    ALIAS = ord("a")
    ESC = C("[")
class Second(enum.IntEnum):
    A = ord("a")
    META = M("z")
ACTIONS = tuple(list(First) + list(Second))
'''
        result = MODULE.extract(source, verify_pin=False)
        self.assertEqual([x["keycode"] for x in result["actions"]], [97, 27, 97, 250])
        self.assertEqual(result["actions"][0]["same_key_indices"], [0, 2])
        self.assertEqual(result["unique_keycode_count"], 3)

    def test_arbitrary_code_is_not_executed(self):
        source = '''import enum
raise RuntimeError("must not execute")
class First(enum.IntEnum):
    A = ord("a")
ACTIONS = tuple(list(First))
'''
        self.assertEqual(MODULE.extract(source, verify_pin=False)["action_count"], 1)

    def test_nonliteral_enum_value_is_rejected(self):
        source = '''import enum
class First(enum.IntEnum):
    A = __import__("os").system("false")
ACTIONS = tuple(list(First))
'''
        with self.assertRaises(ValueError):
            MODULE.extract(source, verify_pin=False)

    def test_drifted_source_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "source blob mismatch"):
            MODULE.extract("ACTIONS = ()\n")

    def test_catalogue_counts_and_aliases(self):
        catalogue = json.loads((ROOT / "actions.json").read_text())
        self.assertEqual(catalogue["action_count"], 121)
        self.assertEqual(catalogue["unique_keycode_count"], 118)
        self.assertEqual(catalogue["command_count"], 85)
        self.assertEqual([x["index"] for x in catalogue["actions"]], list(range(121)))
        self.assertEqual(len({x["keycode"] for x in catalogue["actions"]}), 118)
        for action in catalogue["actions"]:
            expected = [x["index"] for x in catalogue["actions"] if x["keycode"] == action["keycode"]]
            self.assertEqual(action["same_key_indices"], expected)
        self.assertNotIn("unclassified", {x["category"] for x in catalogue["actions"]})

    def test_dependency_graph_is_closed_and_acyclic(self):
        rules = json.loads((ROOT / "rules.json").read_text())
        nodes = {x["id"]: x for x in rules["ascension_dependencies"]["nodes"]}
        visiting, visited = set(), set()
        def visit(name):
            self.assertIn(name, nodes)
            self.assertNotIn(name, visiting, f"cycle at {name}")
            if name in visited:
                return
            visiting.add(name)
            for dependency in nodes[name]["requires"]:
                visit(dependency)
            visiting.remove(name)
            visited.add(name)
        for name in nodes:
            visit(name)
        self.assertEqual(len(visited), len(nodes))


if __name__ == "__main__":
    unittest.main()
