"""Tests for the winner-suffix replay candidate package."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_floor_winner_suffix_candidate import validate


class AdaptiveFloorWinnerSuffixCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["ready_for_dev_request"])
        self.assertFalse(report["eligible_to_integrate"])
        self.assertIn("one scorecard run", report["rejection_reason"])
        self.assertEqual(
            report["confirmed_delta_vs_adaptive_floor_v1"],
            0.0,
        )


if __name__ == "__main__":
    unittest.main()
