import contextlib
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import nle.nethack as nh
from nle.nethack import actions as A
import numpy as np

from nhbot import glyph as symbols
from nethacker_core.legacy_quest import QuestRoute, bell_glyph
from nethacker_core.quest import DESCENT_REFUSED


class DummyStrategy:
    def __init__(self, agent, result=False):
        self.agent, self.result = agent, result

    def run(self, return_condition=False):
        if self.result:
            self.agent.tick()
        return self.result


class DummyExplore:
    def __init__(self, dive):
        self.dive = dive

    def until(self, agent, condition):
        self.condition = condition
        self.dive.stop_condition = condition
        return self

    def run(self, return_condition=False):
        if self.condition():
            return False
        self.dive.explored += 1
        self.dive.agent.tick()
        return True


class DummyAgent:
    def __init__(self):
        self.step_count = 1
        self._observation = {
            "blstats": np.zeros(27, dtype=np.int64),
            "misc": np.zeros(3, dtype=np.int32),
            "inv_letters": np.zeros(55, dtype=np.uint8),
            "inv_strs": np.zeros((55, 80), dtype=np.uint8),
            "inv_glyphs": np.zeros(55, dtype=np.int32),
            "message": np.zeros(256, dtype=np.uint8),
            "tty_chars": np.full((24, 80), ord(" "), dtype=np.uint8),
            "chars": np.full((21, 79), ord("."), dtype=np.uint8),
        }
        bl = self._observation["blstats"]
        bl[[0, 1, 10, 11, 18, 20, 23, 24, 26]] = [10, 10, 80, 90, 14, 100, 3, 1, 1]
        self.glyphs = np.full((21, 79), symbols.SS.S_room, dtype=np.int32)
        self.character = SimpleNamespace(role=11)
        self.monster_tracker = SimpleNamespace(
            monster_mask=np.zeros((21, 79), dtype=bool),
            peaceful_monster_mask=np.zeros((21, 79), dtype=bool))
        self.levels = {}
        self.inventory = SimpleNamespace(items_below_me=[], pickup=self.pickup,
                                         get_items_below_me=lambda: None)
        self.actions, self.moves, self.pickups, self.logs = [], [], [], []
        self.popup, self.single_message = [], ""
        self.overview_lines = ["Given quest by the Norn."]
        self.chat_prompt = "Talk to whom? (in what direction)"
        self.after_direction_prompt = None
        self.chat_in_progress = False
        self.on_atom_exit = None
        self.refuse_descent = False
        self.hostiles = []
        self.distance = np.ones((21, 79), dtype=int)
        self.sync()

    def sync(self):
        b = self._observation["blstats"]
        self.blstats = SimpleNamespace(x=int(b[0]), y=int(b[1]), hitpoints=int(b[10]),
            max_hitpoints=int(b[11]), experience_level=int(b[18]), time=int(b[20]),
            dungeon_number=int(b[23]), level_number=int(b[24]), alignment=int(b[26]))
        self.last_observation = self._observation

    def tick(self):
        self.step_count += 1
        self._observation["blstats"][20] += 1
        self.sync()

    def change(self, **fields):
        indices = {"dungeon": 23, "level": 24, "xl": 18, "turn": 20, "alignment": 26}
        self.step_count += 1
        for name, value in fields.items():
            self._observation["blstats"][indices[name]] = value
        self.sync()

    def message(self, value, *, yn=False):
        raw = self._observation
        raw["message"][:] = 0
        raw["message"][:len(value)] = np.frombuffer(value.encode(), dtype=np.uint8)
        raw["misc"][:] = [int(yn), 0, 0]
        self.single_message = value

    @contextlib.contextmanager
    def atom_operation(self):
        yield
        if self.on_atom_exit:
            self.on_atom_exit()

    def step(self, action, iterator=None):
        self.step_count += 1
        self.actions.append(action)
        if action == A.Command.OVERVIEW:
            self.popup = list(self.overview_lines)
            self.message("")
        elif action == A.Command.CHAT:
            self.chat_in_progress = True
            self.message(self.chat_prompt, yn="?" in self.chat_prompt)
        elif action in A.CompassDirection and self.chat_in_progress:
            self.chat_in_progress = False
            self.message(self.after_direction_prompt or "", yn=bool(self.after_direction_prompt))
        elif action == A.Command.ESC:
            self.message("")
        elif action in (A.MiscDirection.DOWN, A.MiscDirection.UP):
            if self.refuse_descent:
                self.message(DESCENT_REFUSED)
            else:
                self._observation["blstats"][24] += 1 if action == A.MiscDirection.DOWN else -1
                self.message("")
        self.sync()
        if iterator is not None:
            try:
                reply = next(iterator)
            except StopIteration:
                return
            self.step(reply, iterator)

    def get_message_and_popup(self, raw):
        return self.single_message, [], True

    def current_level(self):
        key = self.blstats.dungeon_number, self.blstats.level_number
        if key not in self.levels:
            self.levels[key] = SimpleNamespace(key=lambda key=key: key,
                dungeon_number=key[0], level_number=key[1],
                objects=np.full((21, 79), symbols.SS.S_room), stair_destination={})
        return self.levels[key]

    def set_leader(self, *, peaceful=True):
        position = 9, 10
        self.glyphs[position] = symbols.MON.from_name("Norn")
        self.monster_tracker.monster_mask[position] = True
        self.monster_tracker.peaceful_monster_mask[position] = peaceful

    def get_visible_monsters(self):
        return self.hostiles

    def bfs(self):
        return self.distance

    def neighbors(self, y, x):
        return [(y + dy, x + dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
                if (dy or dx) and 0 <= y + dy < 21 and 0 <= x + dx < 79]

    def go_to(self, *args, **kwargs):
        self.moves.append((args, kwargs))
        self.tick()

    @staticmethod
    def calc_direction(y, x, ty, tx):
        return ("n" if ty < y else "s" if ty > y else "") + \
               ("w" if tx < x else "e" if tx > x else "")

    def pickup(self, items):
        self.pickups.extend(items)
        self.tick()

    def search(self):
        self.actions.append(A.Command.SEARCH)
        self.tick()

    def emergency_strategy(self):
        return DummyStrategy(self)

    def fight2(self):
        return DummyStrategy(self)

    def log(self, text):
        self.logs.append(text)


class DummyDive:
    def __init__(self, agent):
        self.agent, self.exited, self.explored = agent, 0, 0

    def leave_quest(self):
        self.exited += 1
        self.agent.tick()

    def exploration(self, priority):
        return DummyExplore(self)


def route():
    agent = DummyAgent()
    dive = DummyDive(agent)
    result = QuestRoute(dive)
    result._symbols = symbols
    return result


class LegacyQuestTests(unittest.TestCase):
    def test_outside_updates_capture_alignment_without_full_screen_parsing(self):
        q = route()
        q.agent.change(dungeon=0, alignment=-1)
        with patch("nethacker_core.legacy_quest.Screen.read", side_effect=AssertionError("unneeded parse")):
            q.update()
        self.assertEqual(q.controller.original_alignment, -1)

    def test_overview_evidence_is_consumed_before_callback_replaces_popup(self):
        q = route()
        q.agent.on_atom_exit = lambda: setattr(q.agent, "popup", ["unrelated callback popup"])
        q.plan_step()
        self.assertTrue(q.controller.accepted)
        self.assertEqual(q.agent.actions, [A.Command.OVERVIEW])

    def test_leader_detection_is_from_public_glyph_and_peaceful_mask(self):
        q = route()
        q.agent.set_leader()
        observed = q.observation()
        self.assertTrue(observed.leader_visible)
        self.assertTrue(observed.leader_adjacent)
        self.assertTrue(observed.leader_peaceful)

    def test_chat_uses_compass_key_only_after_the_actual_direction_prompt(self):
        q = route()
        q.agent.overview_lines = ["Home."]
        q.agent.set_leader()
        q.plan_step()
        q.plan_step()
        self.assertEqual(q.agent.actions[-2:], [A.Command.CHAT, A.CompassDirection.N])
        self.assertNotEqual(int(q.agent.actions[-1]), ord("n"))
        self.assertFalse(q.controller.accepted)

    def test_refused_chat_never_sends_direction(self):
        q = route()
        q.agent.overview_lines = ["Home."]
        q.agent.set_leader()
        q.plan_step()
        q.agent.chat_prompt = "As a silent form, you cannot speak."
        q.plan_step()
        self.assertEqual(q.agent.actions[-1], A.Command.CHAT)

    def test_unrelated_chat_prompt_is_cancelled(self):
        q = route()
        q.agent.overview_lines = ["Home."]
        q.agent.set_leader()
        q.plan_step()
        q.agent.chat_prompt = "Really attack? [yn]"
        q.plan_step()
        self.assertEqual(q.agent.actions[-2:], [A.Command.CHAT, A.Command.ESC])

    def test_unexpected_post_direction_question_does_not_reach_yes_handler(self):
        q = route()
        q.agent.overview_lines = ["Home."]
        q.agent.set_leader()
        q.plan_step()
        q.agent.after_direction_prompt = "An unexpected question? [yn]"
        q.plan_step()
        self.assertEqual(q.agent.actions[-3:], [A.Command.CHAT, A.CompassDirection.N, A.Command.ESC])

    def test_refused_descent_does_not_create_a_fake_transition(self):
        q = route()
        q.plan_step()
        q.agent.current_level().objects[10, 10] = symbols.SS.S_dnstair
        q.agent.refuse_descent = True
        q.agent.on_atom_exit = q.update
        q.plan_step()
        self.assertFalse(q.controller.accepted)
        self.assertEqual(q.agent.current_level().stair_destination, {})

    def test_successful_stair_transition_records_observed_coordinates(self):
        q = route()
        q.plan_step()
        old = q.agent.current_level()
        old.objects[10, 10] = symbols.SS.S_dnstair
        q.plan_step()
        self.assertEqual(old.stair_destination[(10, 10)], ((3, 2), (10, 10)))
        self.assertEqual(q.agent.current_level().stair_destination[(10, 10)], ((3, 1), (10, 10)))

    def test_known_unreachable_stairs_do_not_stop_exploration_immediately(self):
        q = route()
        q.plan_step()
        q.agent.current_level().objects[3, 3] = symbols.SS.S_dnstair
        q.agent.distance[3, 3] = -1
        q.plan_step()
        self.assertEqual(q.dive.explored, 1)

    def test_unreachable_bell_does_not_stop_search_for_a_route(self):
        q = route()
        q.plan_step()
        q.agent.glyphs[3, 3] = bell_glyph()
        q.agent.distance[3, 3] = -1
        q.plan_step()
        self.assertEqual(q.dive.explored, 1)

    def test_failed_floor_refresh_does_not_start_a_transaction_with_stale_frame(self):
        q = route()
        q.agent.glyphs[10, 10] = bell_glyph()
        q.agent.inventory.get_items_below_me = q.agent.tick
        q.agent.on_atom_exit = q.update
        q.plan_step()
        self.assertNotIn(A.Command.OVERVIEW, q.agent.actions)
        q.plan_step()
        self.assertIn(A.Command.OVERVIEW, q.agent.actions)
        self.assertTrue(q.controller.accepted)

    def test_bell_pickup_uses_observed_unique_appearance(self):
        q = route()
        bell = SimpleNamespace(text="a silver bell", shop_status=0)
        q.agent.inventory.items_below_me = [bell]
        q.plan_step()
        self.assertEqual(q.agent.pickups, [bell])
        self.assertEqual(q.action_log[-1]["kind"], "pickup_bell")
        self.assertEqual(bell_glyph(), nh.GLYPH_OBJ_OFF + 238)

    def test_named_or_unpaid_objects_are_not_quest_bell_pickups(self):
        for item in (SimpleNamespace(text="a bell named silver bell", shop_status=0),
                     SimpleNamespace(text="a silver bell (unpaid)", shop_status=1)):
            q = route()
            q.agent.inventory.items_below_me = [item]
            q.plan_step()
            self.assertEqual(q.agent.pickups, [])

    def test_deferred_policy_takes_a_bounded_fallback_action(self):
        q = route()
        q.agent.hostiles = [(1, 9, 10, None, 0)]
        q.plan_step()
        self.assertEqual(q.agent.actions, [A.Command.SEARCH])

    def test_underlevel_visit_exits_and_can_be_reconsidered_after_leveling(self):
        q = route()
        q.agent.change(xl=13)
        q.plan_step()
        self.assertEqual(q.dive.exited, 1)
        self.assertNotIn(A.Command.OVERVIEW, q.agent.actions)
        q.agent.change(dungeon=0)
        q.update()
        self.assertFalse(q.should_revisit())
        q.agent.change(xl=14)
        self.assertTrue(q.should_revisit())
        self.assertEqual(q.controller.admission_attempts, 0)
        self.assertEqual(q.visit_count, 1)


if __name__ == "__main__":
    unittest.main()
