"""Tests for H85 adaptive effect-table candidate."""

from __future__ import annotations

import unittest

from src.validate_arc3_adaptive_toolkit_effect_table_candidate import validate


class AdaptiveToolkitEffectTableTests(unittest.TestCase):
    def test_candidate_passes_fail_closed_validation(self) -> None:
        report = validate()
        self.assertEqual(report["failed"], [])
        self.assertTrue(report["ok"])
        self.assertTrue(report["ready_for_dev_request"])
        self.assertEqual(
            report["changed_cell_indices"],
            [0, 22, 23, 24],
        )
        self.assertEqual(report["confirmed_delta_vs_h84"], 0.0)
        self.assertTrue(report["checks"]["runtime_behavior_check_ok"])
        self.assertTrue(report["checks"]["effect_table_read_only"])


if __name__ == "__main__":
    unittest.main()
