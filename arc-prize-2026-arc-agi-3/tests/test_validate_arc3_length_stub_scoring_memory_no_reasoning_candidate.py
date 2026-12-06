"""Tests for H78 winning-reasoning memory ablation."""

from __future__ import annotations

import unittest

from src.validate_arc3_length_stub_scoring_memory_no_reasoning_candidate import (
    validate,
)


class MemoryNoReasoningCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 21])
        self.assertEqual(report["memory_behavior"]["reasoning_chars"], 0)
        self.assertIn(
            "Last actions before it cleared",
            report["memory_behavior"]["block"],
        )
        self.assertNotIn(
            "private winning reasoning tail",
            report["memory_behavior"]["block"],
        )


if __name__ == "__main__":
    unittest.main()
