"""Tests for the deferred H69 plus scoring-prompt finalist stack."""

from __future__ import annotations

import unittest

from src.validate_arc3_balanced_summary_scoring_prompt_candidate import validate


class BalancedSummaryScoringPromptCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 24])
        self.assertEqual(report["confirmed_delta_vs_h69"], 0.0)


if __name__ == "__main__":
    unittest.main()
