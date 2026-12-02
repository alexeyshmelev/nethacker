import unittest
from dataclasses import replace

from nethacker_core.observations import BUC, InventoryEvidence
from nethacker_core.quest import (
    DESCENT_REFUSED, QUEST_ROLES, QuestController, QuestObservation, carries_bell,
    overview_popup_lines,
)


def frame(revision=1, turn=100, **kwargs):
    base = QuestObservation(revision, turn, (3, 1, 10, 10), 14, 1, hp=80, max_hp=90)
    return replace(base, **kwargs)


def empty_overview(ctl, obs):
    ctl.begin_overview(obs)
    ctl.observe_overview(["The Quest:", "Home 1:", "Home."],
                         obs.revision + 1, obs.turn, complete=True)


def admitted(role="val"):
    ctl = QuestController(role, 1)
    obs = frame()
    ctl.begin_overview(obs)
    ctl.observe_overview([f"Given quest by {ctl.leader}."], 2, 100, complete=True)
    return ctl


class QuestAdmissionTests(unittest.TestCase):
    def test_right_overlay_is_cropped_before_exact_admission_matching(self):
        rows = ["....}}}.... The Quest: levels 1 to 5",
                "....}}}....    Home 1:",
                "....}}}....       Given quest by the Norn.",
                "....}}}.... (end)" ]
        ctl = QuestController("val", 1)
        ctl.begin_overview(frame())
        ctl.observe_overview(overview_popup_lines(rows), 2, 100, complete=True)
        self.assertTrue(ctl.accepted)

    def test_normal_map_without_popup_marker_is_not_overview_evidence(self):
        self.assertEqual(overview_popup_lines(["Given quest by the Norn."]), ())
        self.assertEqual(overview_popup_lines(["Given quest by the Norn.", "(end)", "(end)"]), ())

    def test_experience_alone_never_proves_admission(self):
        for xl in (14, 20, 30):
            ctl = QuestController("val", 1)
            self.assertEqual(ctl.decide(frame(experience_level=xl)).kind, "overview")
            self.assertFalse(ctl.accepted)

    def test_underlevel_hero_leaves_without_requesting_leader(self):
        ctl = QuestController("val", 1)
        obs = frame(experience_level=13, leader_visible=True,
                    leader_adjacent=True, leader_peaceful=True)
        self.assertEqual(ctl.decide(obs).kind, "exit")
        with self.assertRaises(ValueError):
            ctl.begin_chat(obs)
        self.assertEqual(ctl.admission_attempts, 0)

    def test_current_alignment_mismatch_blocks_even_after_assignment(self):
        ctl = admitted()
        self.assertEqual(ctl.decide(frame(3, alignment=-1)).kind, "exit")

    def test_overview_acceptance_requires_fresh_requested_evidence(self):
        ctl = QuestController("val", 1)
        with self.assertRaises(ValueError):
            ctl.observe_overview(["Given quest by the Norn."], 1, 100, complete=True)
        ctl.begin_overview(frame())
        with self.assertRaises(ValueError):
            ctl.observe_overview(["Given quest by the Norn."], 1, 100, complete=True)
        with self.assertRaises(ValueError):
            ctl.observe_overview(["Given quest by the Norn."], 2, 99, complete=True)
        self.assertFalse(ctl.accepted)

    def test_every_role_has_its_own_exact_leader_evidence(self):
        self.assertEqual(len(QUEST_ROLES), 13)
        for role, metadata in QUEST_ROLES.items():
            with self.subTest(role=role):
                ctl = QuestController(role, 1)
                ctl.begin_overview(frame())
                ctl.observe_overview([f"    Given quest by the {metadata.leader}."],
                                     2, 100, complete=True)
                self.assertTrue(ctl.accepted)
                self.assertEqual(ctl.decide(frame(3)).kind, "descend")

    def test_wrong_role_and_embedded_item_text_do_not_assign(self):
        ctl = QuestController("tou", 1)
        ctl.begin_overview(frame())
        # Master of Thieves is the Tourist nemesis and the Rogue leader.
        ctl.observe_overview(["Given quest by the Master of Thieves.",
                              "a scroll named Given quest by Twoflower.",
                              "You read: Given quest by Twoflower."], 2, 100, complete=True)
        self.assertFalse(ctl.accepted)

    def test_more_pages_must_finish_before_acceptance(self):
        ctl = QuestController("val", 1)
        ctl.begin_overview(frame())
        ctl.observe_overview(["Given quest by the Norn."], 2, 100, complete=False)
        self.assertFalse(ctl.accepted)
        self.assertEqual(ctl.decide(frame(3, modal=True)).kind, "defer")
        ctl.observe_overview([], 4, 100, complete=True)
        self.assertTrue(ctl.accepted)
        self.assertEqual(ctl.decide(frame(5)).kind, "descend")

    def test_completed_quest_overview_also_proves_assignment(self):
        ctl = QuestController("val", 1)
        ctl.begin_overview(frame())
        ctl.observe_overview(["Completed quest for the Norn."], 2, 100, complete=True)
        self.assertTrue(ctl.accepted)

    def test_no_assignment_leads_to_exploration_then_safe_chat(self):
        ctl = QuestController("val", 1)
        empty_overview(ctl, frame())
        self.assertEqual(ctl.decide(frame(3)).kind, "explore_home")
        self.assertEqual(ctl.decide(frame(4, leader_visible=True,
                                         leader_peaceful=True)).kind, "approach_leader")
        obs = frame(5, leader_visible=True, leader_adjacent=True, leader_peaceful=True)
        self.assertEqual(ctl.decide(obs).kind, "chat")
        ctl.begin_chat(obs)
        self.assertFalse(ctl.accepted)
        self.assertEqual(ctl.admission_attempts, 1)
        self.assertEqual(ctl.decide(frame(6, 101)).kind, "overview")

    def test_unaccepted_chat_is_not_repeated_in_the_visit(self):
        ctl = QuestController("val", 1)
        empty_overview(ctl, frame())
        obs = frame(3, leader_visible=True, leader_adjacent=True, leader_peaceful=True)
        ctl.begin_chat(obs)
        empty_overview(ctl, frame(4, 101))
        self.assertEqual(ctl.decide(frame(6, 102, leader_visible=True,
                                        leader_adjacent=True, leader_peaceful=True)).kind, "exit")
        self.assertEqual(ctl.admission_attempts, 1)

    def test_chat_cannot_start_against_hostile_leader_or_distant_target(self):
        for kwargs in ({"leader_visible": True, "leader_adjacent": True},
                       {"leader_visible": True, "leader_peaceful": True},
                       {"leader_visible": True, "leader_adjacent": True,
                        "leader_peaceful": True, "hostiles_visible": True}):
            ctl = QuestController("val", 1)
            empty_overview(ctl, frame())
            with self.assertRaises(ValueError):
                ctl.begin_chat(frame(3, **kwargs))
            self.assertEqual(ctl.admission_attempts, 0)

    def test_automatic_departure_counts_conservatively_without_claiming_rejection(self):
        ctl = QuestController("val", 1)
        ctl.observe(frame())
        decision = ctl.decide(frame(2, 101, position=(0, 12, 10, 10)))
        self.assertEqual(decision.kind, "defer")
        self.assertEqual(ctl.admission_attempts, 1)
        self.assertFalse(ctl.accepted)

    def test_retry_needs_new_visit_time_gap_and_more_experience(self):
        for gap, xl, expected in ((100, 15, "exit"), (3000, 14, "exit"),
                                  (3000, 15, "chat")):
            ctl = QuestController("val", 1)
            empty_overview(ctl, frame())
            ctl.begin_chat(frame(3, leader_visible=True, leader_adjacent=True,
                                 leader_peaceful=True))
            ctl.observe(frame(4, 101, position=(0, 12, 10, 10)))
            home = frame(5, 100 + gap, experience_level=xl, leader_visible=True,
                         leader_adjacent=True, leader_peaceful=True)
            empty_overview(ctl, home)
            self.assertEqual(ctl.decide(replace(home, revision=7)).kind, expected)

    def test_episode_attempt_cap_prevents_eight_rejection_sequence(self):
        ctl = QuestController("val", 1, max_admission_attempts=1)
        empty_overview(ctl, frame())
        ctl.begin_chat(frame(3, leader_visible=True, leader_adjacent=True, leader_peaceful=True))
        ctl.observe(frame(4, 101, position=(0, 12, 10, 10)))
        home = frame(5, 5000, experience_level=20, leader_visible=True,
                     leader_adjacent=True, leader_peaceful=True)
        empty_overview(ctl, home)
        self.assertEqual(ctl.decide(replace(home, revision=7)).kind, "exit")

    def test_engine_descent_refusal_invalidates_admission(self):
        ctl = admitted()
        decision = ctl.decide(frame(3, message=DESCENT_REFUSED))
        self.assertFalse(ctl.accepted)
        self.assertIsNone(ctl.admission_evidence)
        self.assertEqual(decision.kind, "exit")


class QuestProgressTests(unittest.TestCase):
    def test_bell_unique_appearance_does_not_invent_buc_or_charges(self):
        bell = InventoryEvidence.parse("b", "a silver bell")
        self.assertTrue(carries_bell((bell,)))
        self.assertEqual(bell.buc, BUC.UNKNOWN)
        self.assertIsNone(bell.charges)

    def test_player_named_ordinary_bell_is_not_the_quest_bell(self):
        for text in ("a bell named silver bell", "a bell called Bell of Opening",
                     "a potion named Bell of Opening"):
            self.assertFalse(carries_bell((InventoryEvidence.parse("b", text),)))

    def test_bell_recovery_routes_up_then_out_then_reports_ready(self):
        ctl = admitted()
        item = InventoryEvidence.parse("b", "an uncursed silver bell")
        self.assertEqual(ctl.decide(frame(3, 101, position=(3, 5, 10, 10),
                                         inventory=(item,))).kind, "ascend")
        self.assertEqual(ctl.decide(frame(4, 102, inventory=(item,))).kind, "exit")
        self.assertEqual(ctl.decide(frame(5, 103, position=(0, 12, 10, 10),
                                         inventory=(item,))).kind, "bell_ready")

    def test_deep_quest_without_admission_returns_to_home(self):
        ctl = QuestController("val", 1)
        self.assertEqual(ctl.decide(frame(position=(3, 2, 10, 10))).kind, "ascend")

    def test_admitted_deep_quest_can_explore(self):
        self.assertEqual(admitted().decide(frame(3, 101, position=(3, 2, 10, 10))).kind,
                         "explore_quest")

    def test_urgent_conditions_and_hostiles_defer_to_existing_policy(self):
        for kwargs in ({"conditions": 1}, {"conditions": 0x200},
                       {"hostiles_visible": True}, {"hp": 0}, {"modal": True}):
            self.assertEqual(admitted().decide(frame(3, **kwargs)).kind, "defer")

    def test_home_and_total_turn_budgets_are_bounded(self):
        ctl = QuestController("val", 1, home_turn_budget=20)
        ctl.observe(frame())
        self.assertEqual(ctl.decide(frame(2, 120)).kind, "exit")
        ctl = admitted()
        self.assertEqual(ctl.decide(frame(3, 6100, position=(3, 2, 10, 10))).kind, "ascend")

    def test_stale_and_conflicting_revisions_are_rejected(self):
        ctl = QuestController("val", 1)
        obs = frame(2, 110)
        ctl.observe(obs)
        ctl.observe(obs)
        for stale in (frame(1, 110), frame(3, 109), replace(obs, experience_level=15)):
            with self.assertRaises(ValueError):
                ctl.observe(stale)

    def test_constructor_rejects_mixed_alignment_conventions_and_invalid_budgets(self):
        for kwargs in ({"original_alignment": 2}, {"original_alignment": 1, "role": "invalid"},
                       {"original_alignment": 1, "max_admission_attempts": 0}):
            params = {"role": "val", **kwargs}
            with self.assertRaises(ValueError):
                QuestController(**params)
        with self.assertRaises(ValueError):
            frame(alignment=2)


if __name__ == "__main__":
    unittest.main()
