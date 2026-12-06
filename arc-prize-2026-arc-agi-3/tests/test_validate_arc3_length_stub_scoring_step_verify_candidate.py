"""Tests for H71 plus the existing step-verification prompt."""

from __future__ import annotations

import unittest

from src.validate_arc3_length_stub_scoring_step_verify_candidate import validate


class LengthStubScoringStepVerifyCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 22])
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)


if __name__ == "__main__":
    unittest.main()
