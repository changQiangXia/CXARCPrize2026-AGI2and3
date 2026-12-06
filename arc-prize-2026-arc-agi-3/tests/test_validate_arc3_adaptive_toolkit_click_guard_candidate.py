"""Tests for H84 adaptive toolkit plus click-coordinate guard."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_toolkit_click_guard_candidate import validate


class AdaptiveToolkitClickGuardTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(report["changed_cell_indices"], [0, 23, 24])
        self.assertEqual(report["confirmed_delta_vs_h71"], 0.0)
        self.assertTrue(report["checks"]["runtime_behavior_check_ok"])
        self.assertTrue(report["checks"]["manifest_exposure_exact"])


if __name__ == "__main__":
    unittest.main()
