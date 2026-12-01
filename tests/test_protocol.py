import unittest
from dataclasses import replace

from nethacker_core.observations import BUC, InventoryEvidence, Screen, map_cursor
from nethacker_core.protocol import ActionCodec, InventoryTransaction, ProtocolError, TransactionStatus


def item(letter="a", text="an uncursed potion of full healing", glyph=4000):
    return InventoryEvidence.parse(letter, text, glyph)


def screen(**kwargs):
    base = Screen(100, (0, 4, 20, 10), 0, 30, "", (), False, False, False,
                  (item(),), ".")
    return replace(base, **kwargs)


class ObservationTests(unittest.TestCase):
    def test_unknown_buc_remains_unknown(self):
        self.assertEqual(item(text="a potion of full healing").buc, BUC.UNKNOWN)

    def test_player_assigned_names_do_not_supply_type_or_buc(self):
        observed = item(text="a smoky potion called blessed Bell of Opening")
        self.assertEqual(observed.buc, BUC.UNKNOWN)
        self.assertEqual(observed.name, "smoky potion")

    def test_candelabrum_and_charges_follow_actual_objnam_format(self):
        candles = item(text="the uncursed Candelabrum of Invocation (7 candles, lit)")
        self.assertEqual(candles.candles, 7)
        self.assertTrue(candles.lit)
        self.assertEqual(candles.name, "Candelabrum of Invocation")
        bell = item(text="the blessed Bell of Opening (0:3)")
        self.assertEqual(bell.charges, 3)
        self.assertTrue(bell.known_non_cursed)
        empty = item(text="the uncursed Candelabrum of Invocation (no candles attached)")
        self.assertEqual(empty.candles, 0)
        # Bell self-identification can reveal charges without BUC knowledge.
        # Default implicit_uncursed also suppresses known uncursed text, so
        # absence is ambiguous and must not silently become safe.
        ambiguous = item(text="the Bell of Opening (0:3)")
        self.assertEqual(ambiguous.buc, BUC.UNKNOWN)

    def test_uint8_message_cursor_is_outside_map(self):
        import numpy as np
        self.assertEqual(map_cursor(np.array([0, 79], dtype=np.uint8)), (-1, 79))
        self.assertEqual(map_cursor(np.array([1, 1], dtype=np.uint8)), (0, 1))
        self.assertEqual(map_cursor(np.array([21, 79], dtype=np.uint8)), (20, 79))


class CodecTests(unittest.TestCase):
    def test_keycode_is_not_action_index(self):
        codec = ActionCodec.from_actions([107, 108, 13, 108])
        self.assertEqual(codec.encode(108), 1)
        self.assertEqual(codec.decode(3), 108)
        with self.assertRaises(ProtocolError):
            codec.encode(1)
        with self.assertRaises(ProtocolError):
            codec.decode(True)
        with self.assertRaises(ProtocolError):
            codec.decode(-1)


class TransactionTests(unittest.TestCase):
    def transaction(self, **kwargs):
        return InventoryTransaction(keycode=ord("q"), prompt="What do you want to drink?",
                                    item=item(), postcondition=lambda s: s.hp > 30, **kwargs)

    def prompt(self, **kwargs):
        return screen(yn=True, message="What do you want to drink? [a or ?*]", **kwargs)

    def test_resolves_current_letter_and_requires_observed_effect(self):
        tx = self.transaction()
        self.assertEqual(tx.advance(screen()).keycode, ord("q"))
        self.assertEqual(tx.advance(self.prompt(inventory=(item(letter="z"),))).keycode, ord("z"))
        result = tx.advance(screen(hp=50, turn=101, inventory=()))
        self.assertEqual(result.status, TransactionStatus.SUCCEEDED)
        self.assertIsNone(tx.advance(screen()).keycode)

    def test_delivered_command_without_effect_is_failure(self):
        tx = self.transaction()
        tx.advance(screen())
        tx.advance(self.prompt())
        self.assertEqual(tx.advance(screen(turn=101)).status, TransactionStatus.FAILED)

    def test_effect_is_latched_but_more_must_finish_before_success(self):
        tx = self.transaction()
        tx.advance(screen())
        tx.advance(self.prompt())
        effect = tx.advance(screen(hp=50, more=True, turn=101))
        self.assertEqual(effect.keycode, 13)
        self.assertEqual(effect.status, TransactionStatus.VERIFY)
        result = tx.advance(screen(hp=30, turn=102))
        self.assertEqual(result.status, TransactionStatus.SUCCEEDED)
        self.assertIsNone(result.keycode)

    def test_unrelated_confirmation_never_receives_item_letter(self):
        tx = self.transaction()
        tx.advance(screen())
        decision = tx.advance(screen(yn=True, message="Really attack the watchman? [yn]"))
        self.assertEqual(decision.keycode, 27)
        self.assertEqual(decision.status, TransactionStatus.FAILED)

    def test_ambiguous_item_cancels(self):
        tx = self.transaction()
        tx.advance(screen())
        decision = tx.advance(self.prompt(inventory=(item(), item(letter="b"))))
        self.assertEqual(decision.status, TransactionStatus.FAILED)

    def test_modal_start_does_not_send_new_command(self):
        self.assertEqual(self.transaction().advance(self.prompt()).keycode, 27)

    def test_more_is_bounded_even_without_turn_progress(self):
        tx = self.transaction(max_actions=3)
        tx.advance(screen())
        self.assertEqual(tx.advance(screen(more=True)).keycode, 13)
        self.assertEqual(tx.advance(screen(more=True)).keycode, 13)
        self.assertEqual(tx.advance(screen(more=True)).status, TransactionStatus.FAILED)

    def test_position_change_aborts(self):
        tx = self.transaction()
        tx.advance(screen())
        self.assertEqual(tx.advance(self.prompt(position=(0, 5, 20, 10))).status,
                         TransactionStatus.FAILED)


if __name__ == "__main__":
    unittest.main()
