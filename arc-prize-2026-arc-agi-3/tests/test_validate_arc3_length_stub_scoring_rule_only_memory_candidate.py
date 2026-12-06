"""Tests for the H71 rule-only memory ablation arm."""

from __future__ import annotations

import unittest

from src.validate_arc3_length_stub_scoring_rule_only_memory_candidate import (
    validate,
)


class LengthStubScoringRuleOnlyMemoryCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 21])
        self.assertEqual(report["memory_behavior"]["full_levels"], 0)
        self.assertIn(
            "Your rule:",
            report["memory_behavior"]["block"],
        )
        self.assertNotIn(
            "Last actions before it cleared",
            report["memory_behavior"]["block"],
        )
        self.assertNotIn(
            "private winning reasoning tail",
            report["memory_behavior"]["block"],
        )
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)


if __name__ == "__main__":
    unittest.main()
