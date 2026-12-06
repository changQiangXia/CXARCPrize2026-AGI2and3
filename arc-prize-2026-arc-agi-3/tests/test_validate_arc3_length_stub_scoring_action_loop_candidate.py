"""Tests for the deferred H73 + H74 action-loop stack."""

from __future__ import annotations

import unittest

from src.validate_arc3_length_stub_scoring_action_loop_candidate import validate


class LengthStubScoringActionLoopCandidateTests(unittest.TestCase):
    def test_candidate_is_valid_but_deferred(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertFalse(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 22])
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)


if __name__ == "__main__":
    unittest.main()
