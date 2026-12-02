"""A named controlled panel must actually use its declared native clock."""

import unittest
from tools.run_native_panel import verify_declared_clock


class ClockDeclarationTests(unittest.TestCase):
    def test_exact_bound_clock_is_accepted(self):
        verify_declared_clock({'clock_epoch': 1700000000},
                              {'clock': {'mode': 'fixed-raw-c-time', 'epoch': 1700000000}})

    def test_host_time_cannot_be_labeled_as_a_controlled_panel(self):
        with self.assertRaisesRegex(ValueError, 'does not match'):
            verify_declared_clock({'clock_epoch': 1700000000},
                                  {'clock': {'mode': 'uncontrolled-host-time'}})

    def test_wrong_epoch_or_noninteger_declaration_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'does not match'):
            verify_declared_clock({'clock_epoch': 1700000000},
                                  {'clock': {'mode': 'fixed-raw-c-time', 'epoch': 1700000001}})
        with self.assertRaisesRegex(ValueError, 'integer'):
            verify_declared_clock({'clock_epoch': True},
                                  {'clock': {'mode': 'fixed-raw-c-time', 'epoch': 1}})


if __name__ == '__main__':
    unittest.main()
