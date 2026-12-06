"""Tests for rolling-summary interval exposure estimates."""

from __future__ import annotations

import unittest

from src.audit_arc3_summary_intervals import _triggers


class SummaryIntervalAuditTests(unittest.TestCase):
    def test_counter_resets_after_each_threshold(self) -> None:
        self.assertEqual(_triggers([0, 8_000, 16_000, 16_001], 8_192), 1)
        self.assertEqual(
            _triggers([0, 8_200, 16_400], 8_192),
            2,
        )

    def test_drops_do_not_add_context(self) -> None:
        self.assertEqual(_triggers([10_000, 5_000, 9_000], 8_192), 0)


if __name__ == "__main__":
    unittest.main()
