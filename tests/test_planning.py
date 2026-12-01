"""Strategic execution tests use observations, never a fake complete game."""

from dataclasses import replace
import unittest

from nethacker_core.planning import (
    DirectedWorldGraph, ELEMENTAL_LOCATION_FACTS, Knowledge, PlanningError,
    Requirement, Skill, StrategicPlanner, Truth, ascension_skills,
)


def skill(name="act", requires=(Requirement("ready"),), ensures=(Requirement("done"),), **kwargs):
    return Skill(name, requires, ensures, "test-only skill", **kwargs)


class KnowledgeTests(unittest.TestCase):
    def test_unknown_does_not_satisfy_positive_or_negative_requirements(self):
        state = Knowledge().observe(0, 0, {}, evidence="initial empty knowledge")
        self.assertIs(state.truth("ready"), Truth.UNKNOWN)
        self.assertFalse(Requirement("ready").satisfied(state))
        self.assertFalse(Requirement("ready", False).satisfied(state))

    def test_facts_are_immutable_and_explicitly_invalidateable(self):
        knowledge = Knowledge()
        old = knowledge.observe(0, 0, {"has.bell": True}, evidence="inventory")
        new = knowledge.observe(1, 1, {"has.bell": None}, evidence="inventory inaccessible")
        self.assertIs(old.truth("has.bell"), Truth.TRUE)
        self.assertIs(new.truth("has.bell"), Truth.UNKNOWN)
        with self.assertRaises(TypeError):
            old.facts["has.bell"] = None

    def test_monotonic_observations_and_evidence_are_required(self):
        k = Knowledge()
        k.observe(1, 4, {}, evidence="observation")
        with self.assertRaises(PlanningError):
            k.observe(1, 4, {}, evidence="reused revision")
        with self.assertRaises(PlanningError):
            k.observe(2, 3, {}, evidence="time travel")
        with self.assertRaises(PlanningError):
            k.observe(2, 4, {}, evidence="")

    def test_expired_readiness_is_not_true(self):
        k = Knowledge()
        k.observe(0, 10, {"ready": True}, evidence="old readiness")
        state = k.observe(1, 13, {}, evidence="later status")
        self.assertFalse(Requirement("ready", max_age_turns=2).satisfied(state))
        self.assertTrue(Requirement("ready", max_age_turns=3).satisfied(state))

    def test_one_plane_at_a_time_without_contradictory_observations(self):
        k = Knowledge((ELEMENTAL_LOCATION_FACTS,))
        k.observe(0, 0, {"on.earth": True}, evidence="Earth status")
        state = k.observe(1, 1, {"on.air": True}, evidence="Air transition")
        self.assertIs(state.truth("on.earth"), Truth.FALSE)
        self.assertIs(state.truth("on.air"), Truth.TRUE)
        with self.assertRaises(PlanningError):
            k.observe(2, 2, {"on.air": True, "on.fire": True}, evidence="inconsistent parser")


class DispatchTests(unittest.TestCase):
    def setUp(self):
        self.k = Knowledge()
        self.state = self.k.observe(0, 0, {"ready": True}, evidence="initial observation")
        self.planner = StrategicPlanner([skill()], goal=Requirement("done"))

    def test_missing_executor_is_visible_and_never_dispatched(self):
        plan = self.planner.diagnostic_plan(self.state)
        self.assertEqual(plan.abstract_steps, ("act",))
        self.assertEqual(plan.missing_executors, ("act",))
        self.assertFalse(plan.complete_playable_route_verified)
        self.assertEqual(self.planner.tick(self.state).status, "blocked")

    def test_callback_success_does_not_establish_a_postcondition(self):
        self.planner.register("act", lambda *_: {"success": True})
        event = self.planner.tick(self.state)
        self.assertEqual(event.status, "dispatched")
        self.assertEqual(self.planner.tick(self.state).status, "waiting")
        self.assertIs(self.state.truth("done"), Truth.UNKNOWN)
        self.assertEqual(self.planner.last_verified, {})
        state = self.k.observe(1, 1, {"done": True}, evidence="verified game message")
        event = self.planner.tick(state)
        self.assertEqual(event.status, "verified")
        self.assertEqual(self.planner.last_verified["act"][0].evidence, "verified game message")
        self.assertEqual(self.planner.tick(state).status, "goal_observed")

    def test_every_postcondition_needs_fresh_evidence_after_start(self):
        k = Knowledge()
        state = k.observe(0, 0, {"ready": True, "first": True}, evidence="before skill")
        planner = StrategicPlanner([skill(ensures=(Requirement("first"), Requirement("done")))],
                                   goal=Requirement("done"))
        planner.register("act", lambda *_: None)
        planner.tick(state)
        state = k.observe(1, 1, {"done": True}, evidence="second effect only")
        self.assertEqual(planner.tick(state).status, "waiting")
        state = k.observe(2, 1, {"first": True}, evidence="fresh first effect observation")
        self.assertEqual(planner.tick(state).status, "verified")

    def test_known_false_postcondition_cannot_complete(self):
        self.planner.register("act", lambda *_: True)
        self.planner.tick(self.state)
        state = self.k.observe(1, 1, {"done": False}, evidence="failed action message")
        self.assertEqual(self.planner.tick(state).status, "waiting")

    def test_unknown_precondition_blocks_registered_executor(self):
        calls = []
        self.planner.register("act", lambda *_: calls.append(1))
        state = self.k.observe(1, 1, {"ready": None}, evidence="lost readiness evidence")
        self.assertEqual(self.planner.tick(state).status, "blocked")
        self.assertEqual(calls, [])

    def test_turn_and_observation_budgets_prevent_menu_livelock(self):
        planner = StrategicPlanner([skill(max_turns=100, max_observations=2)], goal=Requirement("done"))
        planner.register("act", lambda *_: None)
        planner.tick(self.state)
        # A stuck prompt consumes observations but no game turn.
        state = self.k.observe(2, 0, {}, evidence="same unresolved prompt")
        self.assertEqual(planner.tick(state).status, "failed")
        self.assertIsNone(planner.active)

    def test_failure_cooldown_and_attempt_limit_stop_repeated_failures(self):
        planner = StrategicPlanner([skill(max_attempts=2, cooldown_turns=2, cooldown_observations=2)],
                                   goal=Requirement("done"))
        def broken(*_):
            raise RuntimeError("rejected prompt")
        planner.register("act", broken)
        self.assertEqual(planner.tick(self.state).status, "failed")
        self.assertEqual(planner.tick(self.state).status, "blocked")
        state = self.k.observe(2, 2, {}, evidence="cooldown elapsed")
        self.assertEqual(planner.tick(state).status, "failed")
        state = self.k.observe(4, 4, {}, evidence="another cooldown elapsed")
        event = planner.tick(state)
        self.assertEqual(event.status, "blocked")
        self.assertEqual(event.payload["budget_blocks"]["act"], "attempt limit reached")

    def test_episode_end_does_not_trigger_more_actions(self):
        self.planner.register("act", lambda *_: None)
        self.planner.tick(self.state)
        state = self.k.observe(1, 1, {"episode.ended": True}, evidence="DIED terminal status")
        self.assertEqual(self.planner.tick(state).status, "failed")
        self.assertEqual(self.planner.tick(state).status, "terminal")

    def test_cycles_are_diagnosed_without_recursing_forever(self):
        a = skill("a", requires=(Requirement("b"),), ensures=(Requirement("a"),))
        b = skill("b", requires=(Requirement("a"),), ensures=(Requirement("b"),))
        planner = StrategicPlanner([a, b], goal=Requirement("a"))
        report = planner.diagnostic_plan(self.state)
        self.assertTrue(report.dependency_cycles)
        self.assertFalse(report.complete_playable_route_verified)
        self.assertEqual(planner.tick(self.state).status, "blocked")

    def test_union_bound_charges_retries_and_never_multiplies_independent_probabilities(self):
        planner = StrategicPlanner([skill(failure_risk_upper=0.1, cooldown_turns=0,
                                           cooldown_observations=0)],
                                   goal=Requirement("done"), risk_budget=0.15)
        planner.register("act", lambda *_: None)
        self.assertEqual(planner.tick(self.state).status, "dispatched")
        planner.fail_active(self.state, "first attempt rejected")
        event = planner.tick(self.state)
        self.assertEqual(event.status, "blocked")
        self.assertEqual(event.payload["budget_blocks"]["act"], "union-bound risk budget exhausted")
        self.assertAlmostEqual(planner.risk_spent, 0.1)

    def test_unknown_risk_is_not_silently_zero_under_a_budget(self):
        planner = StrategicPlanner([skill()], goal=Requirement("done"), risk_budget=0.1)
        planner.register("act", lambda *_: None)
        event = planner.tick(self.state)
        self.assertEqual(event.status, "blocked")
        self.assertEqual(event.payload["budget_blocks"]["act"], "risk bound unknown")


class AscensionDependencyTests(unittest.TestCase):
    def setUp(self):
        self.state = Knowledge().observe(0, 0, {}, evidence="no observations yet")
        self.planner = StrategicPlanner(ascension_skills())

    def test_full_abstract_dependencies_are_present_and_missing_execution_is_explicit(self):
        report = self.planner.diagnostic_plan(self.state)
        required = ("obtain_bell", "obtain_candelabrum", "obtain_book", "supply_seven_candles",
                    "invoke", "enter_sanctum", "obtain_genuine_amulet", "escape_to_earth",
                    "cross_earth", "cross_air", "cross_fire", "cross_water",
                    "reach_aligned_high_altar", "offer_genuine_amulet")
        for name in required:
            self.assertIn(name, report.abstract_steps)
            self.assertIn(name, report.missing_executors)
        self.assertIn(("quest.original_alignment_intact", True), report.unresolved_facts)
        self.assertIn(("ready.quest", True), report.unresolved_facts)
        self.assertFalse(report.complete_playable_route_verified)

    def test_optional_equipment_is_not_a_logically_required_victory_gate(self):
        report = self.planner.diagnostic_plan(self.state)
        for name in ("prepare_resistances", "solve_sokoban", "obtain_castle_wishes"):
            self.assertNotIn(name, report.abstract_steps)
            self.assertTrue(self.planner.skills[name].optional)

    def test_invocation_requires_all_observed_items_and_readiness(self):
        invoke = self.planner.skills["invoke"]
        facts = {condition.name: True for condition in invoke.requires}
        knowledge = Knowledge()
        facts["bell.charged"] = None
        state = knowledge.observe(0, 0, facts, evidence="incomplete inventory evidence")
        calls = []
        self.planner.register("invoke", lambda *_: calls.append("invoke"))
        self.assertNotIn("invoke", self.planner.diagnostic_plan(state).currently_eligible)
        self.assertEqual(self.planner.tick(state).status, "blocked")
        state = knowledge.observe(1, 1, {"bell.charged": True}, evidence="observed Bell charge")
        event = self.planner.tick(state)
        self.assertEqual(event.status, "dispatched")
        self.assertEqual(event.skill, "invoke")
        self.assertEqual(calls, ["invoke"])

    def test_loaded_candelabrum_does_not_require_seven_more_loose_candles(self):
        state = Knowledge().observe(0, 0, {"has.candelabrum": True, "candelabrum.seven_attached": True},
                                    evidence="loaded Candelabrum inventory")
        report = self.planner.diagnostic_plan(state, Requirement("candelabrum.not_cursed"))
        self.assertEqual(report.abstract_steps, ("uncurse_candelabrum",))

    def test_amulet_offering_is_not_itself_ascension(self):
        offer = self.planner.skills["offer_genuine_amulet"]
        k = Knowledge()
        state = k.observe(0, 0, {r.name: True for r in offer.requires}, evidence="Astral altar evidence")
        self.planner.register("offer_genuine_amulet", lambda *_: True)
        self.assertEqual(self.planner.tick(state).status, "dispatched")
        state = k.observe(1, 1, {"amulet.offered": True, "ascended": False, "episode.ended": True},
                          evidence="ESCAPED from wrong-alignment offering")
        self.assertEqual(self.planner.tick(state).status, "failed")


class DirectedTransitionTests(unittest.TestCase):
    def test_one_way_portal_is_not_reversed(self):
        graph = DirectedWorldGraph()
        graph.record("earth", "air", "enter observed portal", evidence="level transition")
        graph.record("air", "fire", "enter observed portal", evidence="level transition")
        path = graph.path("earth", "fire")
        self.assertEqual(tuple(edge.target for edge in path), ("air", "fire"))
        self.assertIsNone(graph.path("air", "earth"))
        self.assertIsNone(graph.path("fire", "earth"))

    def test_return_edge_requires_its_own_observation(self):
        graph = DirectedWorldGraph()
        graph.record("main", "mines", ">", evidence="descended into Mines")
        self.assertIsNone(graph.path("mines", "main"))
        graph.record("mines", "main", "<", evidence="ascended back to main dungeon")
        self.assertEqual(graph.path("mines", "main")[0].action, "<")


if __name__ == "__main__":
    unittest.main()
