"""Tests for the H71 solved-level memory-off attribution arm."""

from __future__ import annotations

import unittest

from src.validate_arc3_length_stub_scoring_memory_off_candidate import validate


class LengthStubScoringMemoryOffCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 21])
        self.assertFalse(report["memory_behavior"]["off_enabled"])
        self.assertFalse(report["memory_behavior"]["off_patched"])
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)


if __name__ == "__main__":
    unittest.main()
