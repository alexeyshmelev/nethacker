"""Exercise the new preparation entry point in every actual engine method."""

import ast
from pathlib import Path
from types import SimpleNamespace
import unittest

from test_gain_level import Agent, NH


ROOT = Path(__file__).resolve().parents[1]
ENGINES = ("nhbot", "pf_hg", "pf_hh", "pf_v35", "pf_pa", "pf_v25")


def emergency_method(engine):
    tree = ast.parse((ROOT / engine / "agent.py").read_text())
    owner = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                 and node.name == "Agent")
    method = next(node for node in owner.body if isinstance(node, ast.FunctionDef)
                  and node.name == "emergency_strategy")
    method.decorator_list = []
    module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
    namespace = {"nh": NH, "A": SimpleNamespace(Command=SimpleNamespace(QUAFF="q"))}
    exec(compile(module, str(ROOT / engine / "agent.py"), "exec"), namespace)
    return namespace["emergency_strategy"]


class ProgressionIntegrationTests(unittest.TestCase):
    def test_all_six_engines_execute_the_observed_gain_level_skill(self):
        for engine in ENGINES:
            for level in (13, 15):
                with self.subTest(engine=engine, level=level):
                    agent = Agent(level=level)
                    agent.log = lambda message: None
                    strategy = emergency_method(engine)(agent)
                    self.assertTrue(next(strategy))
                    with self.assertRaises(StopIteration):
                        next(strategy)
                    self.assertEqual(agent.actions, ["q", "a"])
                    self.assertTrue(agent._gain_level_last_result.verified)
                    self.assertEqual(agent._gain_level_last_result.after_level, level + 1)


class QuestEngineIntegrationTests(unittest.TestCase):
    def portal_method(self, engine):
        import numpy as np
        tree = ast.parse((ROOT / engine / 'dive_logic.py').read_text())
        owner = next(node for node in tree.body if isinstance(node, ast.ClassDef)
                     and node.name == 'DiveLogic')
        method = next(node for node in owner.body if isinstance(node, ast.FunctionDef)
                      and node.name == 'should_sweep_portal')
        module = ast.fix_missing_locations(ast.Module(body=[method], type_ignores=[]))
        namespace = {'utils': SimpleNamespace(isin=np.isin), 'PORTAL': [99],
                     'SWEEP_WITH_TOOL': False, 'PORTAL_SWEEP_TURNS': 30}
        exec(compile(module, str(ROOT / engine / 'dive_logic.py'), 'exec'), namespace)
        return namespace['should_sweep_portal']

    def test_known_portal_revisit_has_one_budget_and_ignores_digging_tool(self):
        import numpy as np
        for engine in ENGINES[:-1]:
            with self.subTest(engine=engine):
                level = SimpleNamespace(key=lambda: (0, 12), objects=np.array([[99]]))
                agent = SimpleNamespace(current_level=lambda: level,
                    blstats=SimpleNamespace(time=100), log=lambda message: None)
                quest = SimpleNamespace(visit_count=1, should_revisit=lambda: True)
                dive = SimpleNamespace(agent=agent, visited_quest=True, portal_level=(0, 12),
                    sweep_started=0, sweep_given_up={(0, 12)}, quest=quest,
                    digging_tool=lambda: object())
                method = self.portal_method(engine)
                self.assertTrue(method(dive))
                self.assertEqual(dive.sweep_started, 100)
                agent.blstats.time = 131
                self.assertFalse(method(dive))
                self.assertEqual(dive.sweep_started, 100)
                self.assertFalse(method(dive))
                quest.visit_count = 2
                self.assertTrue(method(dive))
                self.assertEqual(dive.sweep_started, 131)
                quest.should_revisit = lambda: False
                self.assertFalse(method(dive))
                quest.should_revisit = lambda: True
                level.objects[:] = 0
                self.assertFalse(method(dive))


class RitualRetentionTests(unittest.TestCase):
    def test_unique_ritual_dependencies_survive_full_weight_budget_in_all_engines(self):
        import importlib
        import nle.nethack as nh
        names = ('Bell of Opening', 'Candelabrum of Invocation', 'Book of the Dead', 'bell')
        glyphs = {name: nh.GLYPH_OBJ_OFF + next(i for i in range(nh.NUM_OBJECTS)
                  if nh.objdescr.from_idx(i).oc_name == name) for name in names}
        for engine in ENGINES:
            with self.subTest(engine=engine):
                module = importlib.import_module(engine + '.global_logic')
                agent = SimpleNamespace(blstats=SimpleNamespace(time=1),
                    global_logic=SimpleNamespace(dive=None, squeeze_cap=False),
                    inventory=SimpleNamespace(get_best_melee_weapon=lambda **kw: None,
                        get_best_armorset=lambda **kw: [], items=SimpleNamespace(all_items=[])),
                    character=SimpleNamespace(role=0, alignment=0))
                items = [module.Item([module.O.from_name(name)], [glyphs[name]],
                         status=module.Item.UNCURSED) for name in names]
                # Naming an ordinary bell must not turn it into a protected object.
                items[-1].naming = 'Bell of Opening'
                items[-1].text = 'an uncursed bell named Bell of Opening'
                self.assertEqual(module.ItemPriority(agent)._split(items, [], 0)[None],
                                 [1, 1, 1, 0])


if __name__ == "__main__":
    unittest.main()
