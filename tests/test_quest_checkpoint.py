"""Restart history must not renew Quest admission or visit budgets."""

import importlib
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from nle.nethack import actions as A

from nethacker_core.quest_checkpoint import checkpoint_quest, restore_quest, transfer_quest_state
from test_legacy_quest import route


def wired_route():
    q = route()
    q.dive.quest = q
    q.agent.global_logic = SimpleNamespace(dive=q.dive)
    return q


def established_route(*, accepted=False, attempts=1):
    q = wired_route()
    q.update()
    q.agent.step_count = 900
    q.agent.change(turn=5000)
    q.update()
    ctl = q.controller
    ctl.admission_attempts = attempts
    ctl.last_attempt_turn, ctl.last_attempt_xl = 4000, 14
    ctl.visit_attempted = attempts > 0
    ctl.accepted = accepted
    ctl.admission_evidence = "ordinary overview at turn 4003: quest assigned by Norn" if accepted else None
    q.dive.portal_level, q.dive.quest_arrival = (0, 14), (4, 5)
    q.dive._quest_arrival_visit = q.visit_count
    q.dive.diving, q.dive.dive_start_turn = True, 3500
    return q


class QuestCheckpointTests(unittest.TestCase):
    def test_same_visit_retains_counts_original_alignment_and_absolute_budget(self):
        previous = established_route(accepted=True, attempts=2)
        fresh = wired_route()
        self.assertTrue(transfer_quest_state(previous.agent, fresh.agent))
        self.assertIsNone(fresh.controller.last)
        self.assertEqual(fresh.controller.admission_attempts, 2)
        self.assertEqual(fresh.controller.last_attempt_turn, 4000)
        self.assertEqual(fresh.controller.last_attempt_xl, 14)
        self.assertEqual(fresh.controller.visit_started, 100)
        self.assertEqual(fresh.visit_count, 1)
        self.assertTrue(fresh.controller.accepted)
        self.assertEqual(fresh.dive.quest_arrival, (4, 5))
        fresh.agent.change(turn=7000)
        fresh.update()
        self.assertEqual(fresh.visit_count, 1)
        self.assertEqual(fresh.controller.last.revision, fresh.agent.step_count)
        self.assertEqual(fresh.controller.visit_started, 100)
        self.assertEqual(fresh.controller.decide(fresh.observation()).kind, "exit")

    def test_current_alignment_never_replaces_original_alignment(self):
        previous = established_route(accepted=True)
        fresh = wired_route()
        transfer_quest_state(previous.agent, fresh.agent)
        fresh.agent.change(turn=5001, alignment=-1)
        fresh.update()
        self.assertEqual(fresh.original_alignment, 1)
        self.assertEqual(fresh.controller.original_alignment, 1)
        self.assertEqual(fresh.controller.decide(fresh.observation()).kind, "exit")

    def test_unfinished_overview_and_chat_are_not_reused_as_acceptance(self):
        previous = established_route()
        previous.controller.visit_started = 4500
        previous.controller._overview_request = (899, 4999)
        previous.controller._overview_last_revision = 900
        previous.controller._overview_seen = True
        previous.controller.chat_pending = True
        fresh = wired_route()
        transfer_quest_state(previous.agent, fresh.agent)
        ctl = fresh.controller
        self.assertIsNone(ctl._overview_request)
        self.assertEqual(ctl._overview_last_revision, -1)
        self.assertFalse(ctl._overview_seen)
        self.assertFalse(ctl.chat_pending)
        self.assertFalse(ctl.accepted)
        self.assertIsNone(ctl.admission_evidence)
        fresh.agent.change(turn=5001)
        fresh.update()
        self.assertEqual(ctl.decide(fresh.observation()).kind, "overview")
        fresh.agent.overview_lines = ["Home."]
        fresh.plan_step()
        self.assertEqual(ctl.decide(fresh.observation()).kind, "exit")
        self.assertEqual(ctl.admission_attempts, 1)

    def test_repeat_restart_before_first_frame_keeps_saved_context(self):
        previous = established_route(attempts=2)
        middle, last = wired_route(), wired_route()
        transfer_quest_state(previous.agent, middle.agent)
        transfer_quest_state(middle.agent, last.agent)
        last.agent.change(turn=5001)
        last.update()
        self.assertEqual(last.visit_count, 1)
        self.assertEqual(last.controller.admission_attempts, 2)
        self.assertEqual(last.controller.visit_started, 100)

    def test_departure_during_interruption_is_counted_once(self):
        previous = established_route(attempts=0)
        # A newer raw frame is outside, but the controller did not process it.
        previous.agent.change(dungeon=0, turn=5001)
        fresh = wired_route()
        transfer_quest_state(previous.agent, fresh.agent)
        fresh.agent.change(dungeon=0, turn=5001)
        fresh.update()
        self.assertEqual(fresh.visit_count, 1)
        self.assertEqual(fresh._last_departure_turn, 5001)
        self.assertEqual(fresh.controller.admission_attempts, 1)
        self.assertEqual(fresh.controller.last_attempt_xl, 14)
        fresh.update()
        self.assertEqual(fresh.controller.admission_attempts, 1)

    def test_new_portal_entry_during_recovery_counts_as_one_new_visit(self):
        previous = established_route(accepted=True)
        previous.agent.change(dungeon=0, turn=5001)
        previous.update()
        fresh = wired_route()
        transfer_quest_state(previous.agent, fresh.agent)
        fresh.agent.change(turn=7100)
        fresh.update()
        self.assertEqual(fresh.visit_count, 2)
        self.assertEqual(fresh.controller.visit_started, 7100)
        self.assertEqual(fresh.controller.admission_attempts, 1)

    def test_missing_context_blocks_admission_and_does_not_invent_alignment(self):
        fresh = wired_route()
        self.assertFalse(restore_quest(fresh.agent, None))
        fresh.agent.change(alignment=-1)
        fresh.plan_step()
        self.assertTrue(fresh._restart_blocked)
        self.assertIsNone(fresh.original_alignment)
        self.assertIsNone(fresh.controller)
        self.assertEqual(fresh.dive.exited, 1)
        self.assertFalse(fresh.should_revisit())

    def test_blocked_recovery_handles_prompts_and_combat_before_exit(self):
        for flags, expected in (((1, 0, 0), A.Command.ESC), ((0, 0, 1), A.TextCharacters.SPACE)):
            with self.subTest(prompt=flags):
                fresh = wired_route()
                restore_quest(fresh.agent, None)
                fresh.agent._observation["misc"][:] = flags
                fresh.plan_step()
                self.assertEqual(fresh.agent.actions, [expected])
                self.assertEqual(fresh.dive.exited, 0)
        for danger in ("monster", "blindness"):
            with self.subTest(danger=danger):
                fresh = wired_route()
                restore_quest(fresh.agent, None)
                if danger == "monster":
                    fresh.agent.hostiles = [(1, 9, 10, None, 0)]
                else:
                    fresh.agent._observation["blstats"][25] = 0x20
                fresh.plan_step()
                self.assertEqual(fresh.dive.exited, 0)
                self.assertEqual(fresh.agent.actions, [A.Command.SEARCH])

    def test_no_inventory_or_observation_frame_is_in_checkpoint(self):
        previous = established_route(accepted=True)
        saved = checkpoint_quest(previous.agent)
        self.assertNotIn("last", vars(saved))
        self.assertNotIn("inventory", vars(saved))
        fresh = wired_route()
        restore_quest(fresh.agent, saved)
        fresh.agent.change(turn=5001)
        fresh.update()
        self.assertEqual(fresh.controller.last.inventory, ())


class DormantThread:
    def __init__(self, *, target, args, **kwargs):
        self.target, self.args, self.started = target, args, False

    def start(self):
        self.started = True


class AdapterQuestRestartTests(unittest.TestCase):
    def test_actual_start_paths_transfer_all_five_engines_before_thread_start(self):
        for name in ("adapter", "adapter_pf_hg", "adapter_pf_hh", "adapter_pf_v35", "adapter_pf_pa"):
            with self.subTest(adapter=name):
                module = importlib.import_module(name)
                prior = module.autoascend_agent.Agent(module.ArenaEnvAdapter(), panic_on_errors=True)
                prepared = established_route(accepted=True, attempts=2)
                saved = checkpoint_quest(prepared.agent)
                self.assertTrue(restore_quest(prior, saved))
                driver = module.AutoAscendDriver.__new__(module.AutoAscendDriver)
                driver._agent = prior
                with patch.object(module.threading, "Thread", DormantThread):
                    # This is the actual adapter method, with only background
                    # execution suppressed. Real Agent constructors run.
                    driver._start(fresh_game=False)
                current = driver._agent.global_logic.dive.quest
                self.assertTrue(driver._thread.started)
                self.assertIs(driver._thread.args[0], driver._agent)
                self.assertEqual(current.controller.admission_attempts, 2)
                self.assertEqual(current.original_alignment, 1)
                self.assertEqual(current.controller.visit_started, 100)
                self.assertEqual(current.visit_count, 1)
                self.assertTrue(current.controller.accepted)
                self.assertIsNone(current.controller.last)
                self.assertIsNone(current.controller._overview_request)
                with patch.object(module.threading, "Thread", DormantThread):
                    driver._start(fresh_game=True)
                self.assertIsNone(driver._agent.global_logic.dive.quest.controller)
                self.assertIsNone(driver._agent.global_logic.dive.quest.original_alignment)
                driver.close()


if __name__ == "__main__":
    unittest.main()
