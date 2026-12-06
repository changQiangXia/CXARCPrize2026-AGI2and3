"""Validation checks for the pure summary/current rescue candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_memory_v3_pure_summary_current_candidate import (
    validate,
)


class MemoryV3PureSummaryCurrentTests(unittest.TestCase):
    def test_candidate_passes_all_fail_closed_checks(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report["failed"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["extra_cell_indexes"], [7, 8, 9, 24])
        self.assertEqual(report["confirmed_delta_vs_30_23"], 0.0)


if __name__ == "__main__":
    unittest.main()
