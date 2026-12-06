"""Tests for the H81 adaptive planning toolkit composite."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_toolkit_candidate import validate


class AdaptiveToolkitCandidateTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["inserted_cell_indices"], [22, 23])
        self.assertEqual(report["activation_cell_index"], 24)
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)
        self.assertTrue(report["checks"]["scored_memory_byte_exact"])
        self.assertTrue(report["checks"]["scored_harness_patch_byte_exact"])
        self.assertTrue(report["checks"]["scored_gameplay_policy_exact"])


if __name__ == "__main__":
    unittest.main()
