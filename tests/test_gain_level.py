"""Meaningful gate, prompt and observed-outcome regressions for gain level."""

from contextlib import contextmanager, nullcontext
from types import SimpleNamespace
import unittest

from nethacker_core.gain_level import choose_gain_level, quaff_gain_level


class NH:
    NLE_BL_XP, NLE_BL_TIME = 18, 20
    NLE_BL_HP, NLE_BL_HPMAX = 10, 11
    NLE_BL_HUNGER, NLE_BL_CAP, NLE_BL_CONDITION = 21, 22, 25
    POTION_CLASS = 8
    appearances = {10: "pink", 11: "milky", 12: "smoky"}
    glyph_to_obj = staticmethod(lambda g: g)
    glyph_is_object = staticmethod(lambda g: g in NH.appearances)
    objdescr = SimpleNamespace(from_idx=lambda i: SimpleNamespace(oc_descr=NH.appearances[i]))


class Item:
    def __init__(self, text="an uncursed potion of gain level", **kwargs):
        self.object = SimpleNamespace(name="gain level")
        self.text, self.glyphs, self.category = text, [10], NH.POTION_CLASS
        self.count, self.shop_status, self.known, self.letter = 1, 0, True, "a"
        self.__dict__.update(kwargs)

    def is_unambiguous(self):
        return self.known


class Items:
    def __init__(self, items):
        self.all_items = items

    def __iter__(self):
        return iter(self.all_items)


class Agent:
    def __init__(self, items=None, level=13, prompts=None, gain=1):
        self.inventory = SimpleNamespace(items=Items(items if items is not None else [Item()]))
        self.character = SimpleNamespace(prop=SimpleNamespace(polymorph=False))
        self.hostiles, self.hurt = [], False
        bl = [0] * 27
        bl[NH.NLE_BL_XP], bl[NH.NLE_BL_TIME] = level, 100
        bl[NH.NLE_BL_HP], bl[NH.NLE_BL_HPMAX] = 50, 50
        bl[NH.NLE_BL_HUNGER] = 1
        self._observation = {"blstats": bl, "misc": [0, 0, 0]}
        self.refresh_rows()
        self.single_message, self.actions = "", []
        self.prompts = prompts or ["What do you want to drink? [a or ?*]"]
        self.on_prompt = None
        self.gain = gain

    def refresh_rows(self):
        items = self.inventory.items.all_items
        self._observation.update({"inv_letters": [ord(x.letter) for x in items],
                                  "inv_glyphs": [x.glyphs[0] if x.glyphs else 0 for x in items],
                                  "inv_strs": [x.text for x in items],
                                  "inv_oclasses": [x.category for x in items]})

    def get_visible_monsters(self):
        return self.hostiles

    def _hurt_recently(self, turns):
        return self.hurt

    def atom_operation(self):
        return nullcontext()

    def step(self, command, replies):
        self.actions.append(command)
        for message in self.prompts:
            self.single_message = message
            self._observation["misc"] = [1, 0, 0]
            if self.on_prompt:
                self.on_prompt(self)
            try:
                response = next(replies)
            except StopIteration:
                break
            self.actions.append(response)
            if response == "\x1b":
                self._observation["misc"] = [0, 0, 0]
                break
            if message.startswith("What do you want to drink?"):
                self._observation["blstats"][NH.NLE_BL_XP] += self.gain
                self._observation["blstats"][NH.NLE_BL_TIME] += 1
                self._observation["misc"] = [0, 0, 0]
                break


class GainLevelTests(unittest.TestCase):
    def test_irrelevant_levels_missing_potions_and_cooldowns_do_not_run_bfs(self):
        agents = [Agent(level=7), Agent(items=[], level=13), Agent(level=13)]
        agents[2]._gain_level_retry_after = 120
        for agent in agents:
            agent.get_visible_monsters = lambda: self.fail("unnecessary threat/BFS query")
            self.assertIsNone(choose_gain_level(agent, NH))

    def test_only_immediate_quest_and_sixty_percent_gates_spend_a_potion(self):
        for level in range(1, 31):
            with self.subTest(level=level):
                agent = Agent(level=level)
                self.assertEqual(choose_gain_level(agent, NH) is not None, level in (13, 15))

    def test_legacy_uncursed_coercion_and_named_text_do_not_supply_evidence(self):
        for text in ("a potion of gain level", "a potion named blessed",
                     "an uncursed potion called cursed", "a cursed potion of gain level"):
            # The called example has an explicit uncursed adjective and is
            # allowed only because the independently known object is gain level.
            item = Item(text=text)
            expected = text.startswith("an uncursed")
            self.assertEqual(choose_gain_level(Agent([item]), NH) is item, expected)

    def test_known_identity_appearance_ownership_and_access_are_required(self):
        cases = ({"known": False}, {"glyphs": [11]}, {"glyphs": [12]},
                 {"glyphs": []}, {"glyphs": [999]}, {"count": 0},
                 {"shop_status": 1}, {"category": 9},
                 {"object": SimpleNamespace(name="gain ability")})
        for kwargs in cases:
            with self.subTest(kwargs=kwargs):
                self.assertIsNone(choose_gain_level(Agent([Item(**kwargs)]), NH))
        bag = Item(category=9, contents=[Item()])
        self.assertIsNone(choose_gain_level(Agent([bag]), NH))

    def test_unknown_current_buc_overrides_stale_known_inventory(self):
        agent = Agent()
        agent._observation["inv_strs"] = ["a potion of gain level"]
        self.assertIsNone(choose_gain_level(agent, NH))

    def test_blessed_potion_is_preserved_when_uncursed_is_available(self):
        blessed, uncursed = Item(text="a blessed potion of gain level", letter="b"), Item()
        agent = Agent([blessed, uncursed])
        self.assertIs(choose_gain_level(agent, NH), uncursed)
        result = quaff_gain_level(agent, uncursed, "q", NH)
        self.assertTrue(result.verified)
        self.assertEqual(agent.actions, ["q", "a"])

    def test_impairments_hunger_encumbrance_low_hp_and_prompts_defer_preparation(self):
        cases = ((NH.NLE_BL_CONDITION, 4), (NH.NLE_BL_CONDITION, 16),
                 (NH.NLE_BL_HUNGER, 3), (NH.NLE_BL_CAP, 1), (NH.NLE_BL_HP, 39))
        for index, value in cases:
            with self.subTest(index=index, value=value):
                agent = Agent()
                agent._observation["blstats"][index] = value
                self.assertIsNone(choose_gain_level(agent, NH))
        for misc in ([1, 0, 0], [0, 1, 0], [0, 0, 1]):
            agent = Agent()
            agent._observation["misc"] = misc
            self.assertIsNone(choose_gain_level(agent, NH))

    def test_combat_recent_hurt_and_polymorph_defer(self):
        for field, value in (("hostiles", [(7, 1, 1)]), ("hurt", True)):
            agent = Agent()
            setattr(agent, field, value)
            self.assertIsNone(choose_gain_level(agent, NH))
        agent = Agent()
        agent.character.prop.polymorph = True
        self.assertIsNone(choose_gain_level(agent, NH))

    def test_actual_level_change_is_required_not_merely_item_selection(self):
        for gain in (0, 1, 2):
            with self.subTest(gain=gain):
                agent = Agent(gain=gain)
                result = quaff_gain_level(agent, agent.inventory.items.all_items[0], "q", NH)
                self.assertTrue(result.selected)
                self.assertEqual(result.verified, gain == 1)
                self.assertEqual(result.before_level, 13)
                self.assertEqual(result.after_level, 13 + gain)

    def test_environment_questions_are_declined_before_selecting_item(self):
        agent = Agent(prompts=["Drink from the fountain? [yn]", "Drink from the sink? [yn]",
                              "Drink the water around you? [yn]", "What do you want to drink? [a]"])
        result = quaff_gain_level(agent, agent.inventory.items.all_items[0], "q", NH)
        self.assertTrue(result.verified)
        self.assertEqual(agent.actions, ["q", "n", "n", "n", "a"])

    def test_unknown_prompt_cancels_and_cooldown_prevents_no_turn_loop(self):
        agent = Agent(prompts=["Really drink this dangerous thing? [yn]"])
        result = quaff_gain_level(agent, agent.inventory.items.all_items[0], "q", NH)
        self.assertFalse(result.selected)
        self.assertEqual(agent.actions, ["q", "\x1b"])
        self.assertIsNone(choose_gain_level(agent, NH))
        agent._observation["blstats"][NH.NLE_BL_TIME] = 120
        self.assertIsNotNone(choose_gain_level(agent, NH))

    def test_item_letter_is_resolved_at_the_actual_prompt(self):
        agent = Agent()
        agent.on_prompt = lambda a: a._observation.update(inv_letters=[ord("z")])
        result = quaff_gain_level(agent, agent.inventory.items.all_items[0], "q", NH)
        self.assertTrue(result.verified)
        self.assertEqual(agent.actions, ["q", "z"])

    def test_fresh_curse_or_threat_cancels_selection(self):
        callbacks = (lambda a: a._observation.update(inv_strs=["a cursed potion of gain level"]),
                     lambda a: setattr(a, "hostiles", [(1, 1, 1)]))
        for callback in callbacks:
            agent = Agent()
            agent.on_prompt = callback
            result = quaff_gain_level(agent, agent.inventory.items.all_items[0], "q", NH)
            self.assertFalse(result.selected)
            self.assertEqual(agent.actions, ["q", "\x1b"])

    def test_preconditions_are_rechecked_before_command(self):
        agent = Agent()
        item = choose_gain_level(agent, NH)
        agent._observation["blstats"][NH.NLE_BL_XP] = 14
        result = quaff_gain_level(agent, item, "q", NH)
        self.assertFalse(result.selected)
        self.assertEqual(agent.actions, [])

    def test_result_is_recorded_before_legacy_post_action_preemption(self):
        agent = Agent()

        @contextmanager
        def preempting_exit():
            yield
            raise RuntimeError("strategy preempted after command")

        agent.atom_operation = preempting_exit
        with self.assertRaisesRegex(RuntimeError, "preempted"):
            quaff_gain_level(agent, agent.inventory.items.all_items[0], "q", NH)
        self.assertTrue(agent._gain_level_last_result.verified)


if __name__ == "__main__":
    unittest.main()
