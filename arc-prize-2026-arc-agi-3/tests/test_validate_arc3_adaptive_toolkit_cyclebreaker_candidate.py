"""Tests for H82 adaptive toolkit plus level-1 cycle breaker."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_toolkit_cyclebreaker_candidate import validate


class AdaptiveToolkitCyclebreakerTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 24])
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)
        self.assertTrue(report["checks"]["guard_scope_level1_once"])
        self.assertTrue(report["checks"]["manifest_exposure_exact"])


if __name__ == "__main__":
    unittest.main()
