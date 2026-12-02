"""Focused prototype tests. Not part of main candidate test discovery."""
from dataclasses import replace
import json
import unittest

from experiments.prototypes.temporary_stash import ObservedItem, StashObservation, TemporaryStash


PLATE = ObservedItem("a", "an uncursed +0 plate mail", 450, True)
CHAIN = ObservedItem("b", "an uncursed +0 chain mail", 451, True)
FOOD = ObservedItem("c", "an uncursed food ration", 452, True)
CURE = ObservedItem("d", "an uncursed potion of full healing", 453, True)
POS = (0, 3, 10, 7)


def frame(revision=1, **values):
    data = dict(revision=revision, turn=100, position=POS, encumbrance=5,
        form="were", inventory=(PLATE, FOOD, CURE), hostiles_visible=False,
        safe_floor=True, floor_items=(), floor_revision=revision)
    data.update(values)
    return StashObservation(**data)


def dropped(*, encumbrance=2):
    controller = TemporaryStash()
    assert controller.advance(frame()).keycode == ord("d")
    assert controller.advance(frame(2, modal=True, message="What do you want to drop? [a-d]" )).keycode == ord("a")
    result = controller.advance(frame(3, turn=101, inventory=(FOOD, CURE), encumbrance=encumbrance,
                                     floor_items=(replace(PLATE, letter=""),)))
    return controller, result


class TemporaryStashTests(unittest.TestCase):
    def test_one_item_at_a_time_and_stop_after_observed_relief(self):
        controller, result = dropped()
        self.assertEqual(result.kind, "drop_verified")
        self.assertEqual(controller.credited_drops, 1)
        self.assertEqual(controller.drop_attempts, 1)

    def test_failed_drop_does_not_pick_up_an_unrelated_identical_item(self):
        controller = TemporaryStash()
        controller.advance(frame())
        controller.advance(frame(2, modal=True, message="What do you want to drop?"))
        controller.advance(frame(3))
        decision = controller.advance(frame(4, turn=800, form="natural", encumbrance=0,
            floor_items=(replace(PLATE, letter=""),)))
        self.assertEqual(decision.kind, "defer")
        self.assertEqual(controller.recovery_attempts, 0)
        self.assertFalse(controller.records[0].inventory_removed)

    def test_external_recovery_cannot_cause_duplicate_pickup(self):
        controller, _ = dropped()
        decision = controller.advance(frame(4, turn=800, form="natural", encumbrance=0,
            floor_items=(replace(PLATE, letter=""),)))
        self.assertEqual(decision.kind, "defer")
        self.assertEqual(controller.recovery_attempts, 0)
        self.assertEqual(controller.records[0].position, POS)
        self.assertEqual(controller.advance(frame(4, turn=101, inventory=(FOOD, CURE), encumbrance=2)).kind, "defer")
        self.assertIsNone(controller.pending)

    def test_unchanged_bucket_still_records_and_recovers_removed_item(self):
        controller, result = dropped(encumbrance=5)
        self.assertEqual(result.kind, "drop_uncredited")
        self.assertEqual(controller.credited_drops, 0)
        self.assertTrue(controller.records[0].inventory_removed)
        decision = controller.advance(frame(4, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), floor_items=(replace(PLATE, letter=""),)))
        self.assertEqual(decision.keycode, ord(","))
        result = controller.advance(frame(5, turn=801, form="natural", encumbrance=0))
        self.assertEqual(result.kind, "recovered")
        self.assertTrue(controller.records[0].recovered)

    def test_failed_drop_is_not_success_and_same_item_is_not_retried(self):
        controller = TemporaryStash()
        controller.advance(frame())
        controller.advance(frame(2, modal=True, message="What do you want to drop?"))
        self.assertEqual(controller.advance(frame(3)).kind, "defer")
        self.assertEqual(controller.credited_drops, 0)
        self.assertFalse(controller.records[0].inventory_removed)
        self.assertEqual(controller.advance(frame(4)).kind, "defer")
        self.assertEqual(controller.drop_attempts, 1)

    def test_drop_letter_is_resolved_only_at_fresh_exact_prompt(self):
        controller = TemporaryStash()
        controller.advance(frame())
        self.assertIsNone(controller.advance(frame()).keycode)
        decision = controller.advance(frame(2, inventory=(replace(PLATE, letter="z"), FOOD, CURE),
            modal=True, message="What do you want to drop?"))
        self.assertEqual(decision.keycode, ord("z"))

    def test_unrelated_prompt_cancels_without_an_inventory_letter(self):
        controller = TemporaryStash()
        controller.advance(frame())
        result = controller.advance(frame(2, modal=True, message="Really attack? [yn]"))
        self.assertEqual(result.kind, "defer")
        self.assertEqual(result.keycode, 27)
        self.assertIsNone(controller.pending)

    def test_missing_knowledge_hostile_or_prompt_never_starts_drop(self):
        for field in (dict(form=None), dict(hostiles_visible=None), dict(hostiles_visible=True),
                      dict(position=None), dict(encumbrance=None), dict(safe_floor=None),
                      dict(inventory=None), dict(modal=True), dict(conditions=32)):
            with self.subTest(field=field):
                controller = TemporaryStash()
                self.assertEqual(controller.advance(frame(**field)).kind, "defer")
                self.assertEqual(controller.drop_attempts, 0)

    def test_unknown_cursed_equipped_named_unique_and_reserve_items_are_protected(self):
        descriptions = ["a +0 plate mail", "a cursed +0 plate mail",
            "an uncursed +0 plate mail (being worn)", "an uncursed +0 plate mail named spare",
            "the uncursed Bell of Opening", "an uncursed silver bell",
            "the uncursed Candelabrum of Invocation", "the uncursed Book of the Dead",
            FOOD.description, CURE.description, "an uncursed bag of holding"]
        for description in descriptions:
            with self.subTest(description=description):
                item = replace(PLATE, description=description)
                self.assertFalse(item.safe)
                self.assertEqual(TemporaryStash().advance(frame(inventory=(item,))).kind, "defer")
        for item in (replace(PLATE, owned=None), replace(PLATE, owned=False),
                     replace(PLATE, complete=False), replace(PLATE, glyph=None)):
            self.assertFalse(item.safe)

    def test_no_food_does_not_repeat_the_old_food_gate(self):
        decision = TemporaryStash().advance(frame(inventory=(PLATE,)))
        self.assertEqual(decision.keycode, ord("d"))

    def test_last_known_usable_digging_tool_is_protected(self):
        pick = ObservedItem("p", "an uncursed +0 pick-axe", 460, True)
        mattock = ObservedItem("m", "an uncursed +0 dwarvish mattock", 461, True)
        self.assertEqual(TemporaryStash().advance(frame(inventory=(pick, FOOD))).kind, "defer")
        self.assertEqual(TemporaryStash().advance(frame(inventory=(pick, mattock))).signature, mattock.signature)
        self.assertEqual(TemporaryStash().advance(frame(inventory=(pick, replace(mattock, owned=None)))).kind, "defer")
        self.assertEqual(TemporaryStash().advance(frame(inventory=(pick, replace(mattock, glyph=None)))).kind, "defer")

    def test_inventory_loss_during_interruption_remains_uncertain_recoverable_evidence(self):
        controller = TemporaryStash()
        controller.advance(frame())
        controller.advance(frame(2, modal=True, message="What do you want to drop?"))
        result = controller.advance(frame(3, turn=101, inventory=(FOOD, CURE), hostiles_visible=True))
        self.assertEqual(result.kind, "defer")
        self.assertTrue(controller.records[0].inventory_removed)
        self.assertEqual(controller.credited_drops, 0)

    def test_rehumanization_does_not_fake_drop_relief(self):
        controller = TemporaryStash()
        controller.advance(frame())
        controller.advance(frame(2, modal=True, message="What do you want to drop?"))
        result = controller.advance(frame(3, turn=101, form="natural", encumbrance=0,
                                          inventory=(FOOD, CURE)))
        self.assertEqual(result.kind, "defer")
        self.assertEqual(controller.credited_drops, 0)
        self.assertTrue(controller.records[0].inventory_removed)

    def test_recovery_requires_exact_location_form_and_fresh_matching_floor(self):
        controller, _ = dropped()
        for revision, change in enumerate((dict(position=(0, 3, 11, 7)),
                dict(position=(0, 4, 10, 7)), dict(floor_revision=3),
                dict(floor_items=()), dict(hostiles_visible=True), dict(form="were")), start=4):
            observation = frame(revision, turn=800, form="natural", encumbrance=0,
                inventory=(FOOD, CURE), floor_items=(replace(PLATE, letter=""),))
            result = controller.advance(replace(observation, **change))
            self.assertNotEqual(result.kind, "pickup")
            self.assertIsNone(result.keycode)
        self.assertFalse(controller.records[0].recovered)

    def test_selective_recovery_uses_observed_menu_and_rejects_lifting_question(self):
        controller, _ = dropped()
        controller.advance(frame(4, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), floor_items=(PLATE, CHAIN)))
        selected = controller.advance(frame(5, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), modal=True, pickup_menu=True,
            floor_items=(replace(PLATE, letter="f"), CHAIN)))
        self.assertEqual(selected.keycode, ord("f"))
        confirmed = controller.advance(frame(6, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), modal=True, pickup_menu=True,
            floor_items=(replace(PLATE, letter="f"), CHAIN), selected_signatures=(PLATE.signature,)))
        self.assertEqual(confirmed.keycode, 13)
        refused = controller.advance(frame(7, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), modal=True, message="You have much trouble lifting it. Continue?"))
        self.assertEqual(refused.keycode, 27)
        self.assertFalse(controller.records[0].recovered)

    def test_drop_and_recovery_attempt_world_turn_budgets_are_absolute(self):
        controller = TemporaryStash(max_drop_attempts=1)
        controller.advance(frame())
        controller.advance(frame(2, message="Nothing happens."))
        self.assertEqual(controller.advance(frame(3, inventory=(CHAIN, FOOD))).kind, "defer")
        controller = TemporaryStash(max_drop_turns=2)
        controller.advance(frame())
        controller.advance(frame(2, message="Nothing happens."))
        self.assertEqual(controller.advance(frame(3, turn=103, inventory=(CHAIN, FOOD))).kind, "defer")
        controller, _ = dropped()
        controller.recovery_attempts = controller.budgets[2]
        self.assertEqual(controller.advance(frame(4, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), floor_items=(PLATE,))).kind, "defer")

    def test_checkpoint_retains_uncertain_items_and_budgets_not_pending_keys_or_revisions(self):
        controller = TemporaryStash()
        controller.advance(frame(revision=900))
        saved = json.loads(json.dumps(controller.checkpoint()))
        fresh = TemporaryStash.restore(saved)
        self.assertIsNone(fresh.pending)
        self.assertIsNone(fresh.last)
        self.assertEqual(fresh.drop_attempts, 1)
        self.assertEqual(fresh.drop_started, 100)
        self.assertTrue(fresh.records[0].uncertain)
        decision = fresh.advance(frame(1, turn=800, form="natural", encumbrance=0,
            inventory=(FOOD, CURE), floor_items=(replace(PLATE, letter=""),)))
        self.assertEqual(decision.keycode, ord(","))
        self.assertEqual(fresh.credited_drops, 0)
        self.assertEqual(TemporaryStash.restore({}).advance(frame()).kind, "defer")

    def test_checkpoint_flags_counts_and_shapes_fail_closed(self):
        controller, _ = dropped()
        for field, value in (("recovered", "false"), ("inventory_removed", 1),
                ("signature", ["uncursed Bell of Opening", 450]),
                ("position", [0, 3, 10]), ("inventory_count_before", True),
                ("attempted_turn", 99999)):
            with self.subTest(field=field):
                saved = json.loads(json.dumps(controller.checkpoint()))
                saved["records"][0][field] = value
                restored = TemporaryStash.restore(saved)
                self.assertTrue(restored.blocked)
                self.assertIsNone(restored.advance(frame(turn=800)).keycode)
        for field, value in (("blocked", "false"), ("drop_attempts", True),
                             ("budgets", [4, 20]), ("drop_started", None)):
            with self.subTest(field=field):
                saved = json.loads(json.dumps(controller.checkpoint()))
                saved[field] = value
                self.assertTrue(TemporaryStash.restore(saved).blocked)

    def test_repeated_menu_confirmation_is_not_replayed(self):
        controller, _ = dropped()
        base = dict(turn=800, form="natural", encumbrance=0, inventory=(FOOD, CURE),
            floor_items=(PLATE, CHAIN))
        controller.advance(frame(4, **base))
        controller.advance(frame(5, modal=True, pickup_menu=True, **base))
        self.assertEqual(controller.advance(frame(6, modal=True, pickup_menu=True,
            selected_signatures=(PLATE.signature,), **base)).keycode, 13)
        duplicate = controller.advance(frame(7, modal=True, pickup_menu=True,
            selected_signatures=(PLATE.signature,), **base))
        self.assertEqual(duplicate.keycode, 27)
        self.assertEqual(controller.recovery_attempts, 1)


if __name__ == "__main__":
    unittest.main()
