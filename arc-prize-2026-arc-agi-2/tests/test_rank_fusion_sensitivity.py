"""Tests for the rank-fusion threshold sensitivity audit."""

from __future__ import annotations

import unittest

from src.audit_rank_fusion_sensitivity import nested_quantile_selection


class RankFusionSensitivityTests(unittest.TestCase):
    def test_nested_selection_uses_only_each_training_split(self) -> None:
        tasks = [f"task-{index}" for index in range(20)]
        weights = {f"{task}_0": 1.0 for task in tasks}
        by_quantile = {
            0.4: set(weights),
            0.5: {f"{task}_0" for task in tasks[:18]},
        }
        report = nested_quantile_selection(
            by_quantile,
            weights,
            tasks,
        )
        self.assertEqual(len(report["folds"]), 5)
        self.assertGreater(report["nested_oof_score"], 90.0)
        self.assertTrue(
            all(
                row["selected_quantile"] == 0.4
                for row in report["folds"]
            )
        )


if __name__ == "__main__":
    unittest.main()
