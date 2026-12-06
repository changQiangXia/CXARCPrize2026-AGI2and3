"""Validation checks for the H63 handoff-summary candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_floor_handoff_summary_candidate import (
    validate,
)


class HandoffSummaryCandidateTests(unittest.TestCase):
    def test_candidate_passes_all_fail_closed_checks(self) -> None:
        report = validate()
        self.assertTrue(report["ok"], report["failed"])
        self.assertEqual(
            report["differing_cells"],
            [0, report["activation_cell_index"]],
        )
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["confirmed_delta_vs_compact_summary"], 0.0)


if __name__ == "__main__":
    unittest.main()
