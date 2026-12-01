import unittest
from dataclasses import replace

from nethacker_core.invocation import InvocationController, InvocationEvidence
from nethacker_core.observations import InventoryEvidence, Screen
from nethacker_core.protocol import TransactionStatus


POSITION = (1, 20, 40, 10)


def ritual_screen(turn=100, lit=False, charges=3, candles=7, buc="uncursed", **kwargs):
    inv = (
        InventoryEvidence.parse("a", f"the {buc} Candelabrum of Invocation ({candles} candles"
                                + (", lit)" if lit else " attached)"), 4000),
        InventoryEvidence.parse("b", f"the {buc} Bell of Opening (0:{charges})", 4001),
        InventoryEvidence.parse("c", f"the {buc} Book of the Dead", 4002),
    )
    return replace(Screen(turn, POSITION, 0, 100, "", (), False, False, False, inv, "."), **kwargs)


def controller():
    clue = ritual_screen(message="You feel a strange vibration under your feet.")
    evidence = InvocationEvidence.from_screen(clue)
    assert evidence is not None
    return InvocationController(evidence)


class InvocationTests(unittest.TestCase):
    def test_ritual_traces_light_ring_read_and_verifies_stairwell(self):
        ctl = controller()
        self.assertEqual(ctl.advance(ritual_screen()).keycode, ord("a"))
        prompt = "What do you want to use or apply? [a-c or ?*]"
        self.assertEqual(ctl.advance(ritual_screen(yn=True, message=prompt)).keycode, ord("a"))
        self.assertEqual(ctl.advance(ritual_screen(101, lit=True)).keycode, ord("a"))
        self.assertEqual(ctl.advance(ritual_screen(101, lit=True, yn=True, message=prompt)).keycode, ord("b"))
        ringing = ritual_screen(102, lit=True, charges=2,
            message="The Bell of Opening issues an unsettling shrill sound...")
        self.assertEqual(ctl.advance(ringing).keycode, ord("r"))
        self.assertEqual(ctl.rung_turn, 101)  # activation input, not turn 102 feedback
        self.assertEqual(ctl.advance(ritual_screen(102, lit=True, charges=2, yn=True,
            message="What do you want to read? [c or ?*]")).keycode, ord("c"))
        self.assertEqual(ctl.advance(ritual_screen(103, lit=True, charges=2, more=True,
            message="The floor shakes violently under you!")).keycode, 13)
        self.assertFalse(ctl.completed)
        result = ctl.advance(ritual_screen(103, lit=True, charges=2,
            message="You are standing at the top of a stairwell leading down!"))
        self.assertEqual(result.status, TransactionStatus.SUCCEEDED)
        self.assertTrue(ctl.completed)

    def test_unknown_or_cursed_artifacts_block(self):
        for buc in ("", "cursed"):
            with self.subTest(buc=buc):
                result = controller().advance(ritual_screen(buc=buc))
                self.assertEqual(result.status, TransactionStatus.FAILED)
                self.assertIsNone(result.keycode)

    def test_missing_candle_or_charge_is_not_approximately_ready(self):
        for kwargs in ({"candles": 6}, {"charges": 0}):
            self.assertEqual(controller().advance(ritual_screen(**kwargs)).status,
                             TransactionStatus.FAILED)

    def test_perception_and_wrong_location_block(self):
        for kwargs in ({"conditions": 0x200}, {"position": (0, 20, 40, 10)}, {"tile": ">"}):
            self.assertEqual(controller().advance(ritual_screen(**kwargs)).status,
                             TransactionStatus.FAILED)

    def test_unknown_altar_or_inventory_text_is_not_vibration_evidence(self):
        fake = ritual_screen(message="a scroll named You feel a strange vibration under your feet.")
        self.assertIsNone(InvocationEvidence.from_screen(fake))
        self.assertIsNone(InvocationEvidence.from_screen(replace(fake,
            position=(0, 1, 1, 1), message="You feel a strange vibration under your feet.")))

    def test_read_freshness_is_rechecked_at_item_prompt(self):
        ctl = controller()
        ctl.rung_turn = 100
        self.assertEqual(ctl.advance(ritual_screen(102, lit=True)).keycode, ord("r"))
        result = ctl.advance(ritual_screen(104, lit=True, yn=True,
            message="What do you want to read? [c or ?*]"))
        self.assertEqual(result.status, TransactionStatus.FAILED)
        self.assertEqual(result.keycode, 27)

    def test_delayed_ring_feedback_does_not_reset_bell_age(self):
        ctl = controller()
        self.assertEqual(ctl.advance(ritual_screen(100, lit=True)).keycode, ord("a"))
        prompt = "What do you want to use or apply? [a-c or ?*]"
        self.assertEqual(ctl.advance(ritual_screen(100, lit=True, yn=True,
            message=prompt)).keycode, ord("b"))
        feedback = ritual_screen(103, lit=True, charges=2,
            message="The Bell of Opening issues an unsettling shrill sound...")
        self.assertEqual(ctl.advance(feedback).keycode, ord("r"))
        self.assertEqual(ctl.rung_turn, 100)
        expired = ctl.advance(ritual_screen(104, lit=True, charges=2, yn=True,
            message="What do you want to read? [c or ?*]"))
        self.assertEqual(expired.status, TransactionStatus.FAILED)
        self.assertEqual(expired.keycode, 27)

    def test_no_success_from_attempt_or_intermediate_earthquake(self):
        ctl = controller()
        ctl.rung_turn = 100
        ctl.advance(ritual_screen(101, lit=True))
        ctl.advance(ritual_screen(101, lit=True, yn=True,
            message="What do you want to read? [c or ?*]"))
        result = ctl.advance(ritual_screen(102, lit=True, message="You raised the dead!"))
        self.assertEqual(result.status, TransactionStatus.FAILED)
        self.assertFalse(ctl.completed)

    def test_changed_artifact_state_aborts_before_selection(self):
        for kwargs in ({"buc": "cursed"}, {"candles": 6}, {"lit": False}):
            with self.subTest(kwargs=kwargs):
                ctl = controller()
                ctl.rung_turn = 100
                self.assertEqual(ctl.advance(ritual_screen(101, lit=True)).keycode, ord("r"))
                current = {"lit": True, **kwargs}
                result = ctl.advance(ritual_screen(101, yn=True,
                    message="What do you want to read? [c or ?*]", **current))
                self.assertEqual(result.status, TransactionStatus.FAILED)
                self.assertEqual(result.keycode, 27)

    def test_stairwell_message_on_more_is_not_finished_invocation(self):
        ctl = controller()
        ctl.rung_turn = 100
        ctl.advance(ritual_screen(101, lit=True))
        ctl.advance(ritual_screen(101, lit=True, yn=True,
            message="What do you want to read? [c or ?*]"))
        result = ctl.advance(ritual_screen(102, lit=True, more=True,
            message="You are standing at the top of a stairwell leading down!"))
        self.assertFalse(ctl.completed)
        self.assertEqual(result.keycode, 13)
        result = ctl.advance(ritual_screen(103, lit=True, message=""))
        self.assertTrue(ctl.completed)
        self.assertEqual(result.status, TransactionStatus.SUCCEEDED)


if __name__ == "__main__":
    unittest.main()
